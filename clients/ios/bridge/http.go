package bridge

import (
	"context"
	"crypto/ed25519"
	"crypto/x509"
	"encoding/binary"
	"encoding/hex"
	"errors"
	"io"
	"net"
	"net/http/httptrace"
	"os"
	"regexp"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"syscall"
	"time"

	xctx "github.com/xtls/xray-core/common/ctx"
	xlog "github.com/xtls/xray-core/common/log"
	xnet "github.com/xtls/xray-core/common/net"
	"github.com/xtls/xray-core/transport/internet"
	"github.com/xtls/xray-core/transport/internet/splithttp"

	"github.com/Joker20380/family_connect/carrier/wholedevice"
)

// The HTTP/2 and HTTP/3 modes carry VLESS over the XHTTP transport of the pinned
// Xray, like the other clients. Only the transport is Xray's: its client side is used
// as a library, one stream at a time. The proxy layer above it, which the other
// clients run as a whole Xray process, is the small amount of code in this file: a
// VLESS request in front of each stream and the timeouts of Xray's default policy.

// httpTiming holds every wait of the mode. The values of liveHTTPTiming are the
// product ones; tests shorten them.
type httpTiming struct {
	connect   time.Duration // TCP connect to the gateway
	open      time.Duration // from asking for a stream to the gateway's HTTP answer
	header    time.Duration // how long a VLESS request waits for the first payload
	idle      time.Duration // a stream with no traffic in either direction
	halfOpen  time.Duration // one direction finished, the other one silent
	linger    time.Duration // between the end of a stream and the end of its sockets
	slot      time.Duration // waiting for a free stream when all are in use
	window    time.Duration // how long the gateway may stay silent while streams fail
	failures  int           // failed streams in a row that end the session with it
	probe     time.Duration // the check through the tunnel at start
	hedge     time.Duration // before a DNS question also goes to the second resolver
	resolving time.Duration // a DNS channel without questions
}

// The connect, idle and half-open values are the ones of an Xray client: 300 seconds
// of silence end a connection, and once one direction has finished the other one has
// a second of silence left. The first payload of the device travels with the VLESS
// request when it comes within half a second.
var liveHTTPTiming = httpTiming{connect: 10 * time.Second, open: 12 * time.Second, header: 500 * time.Millisecond,
	idle: 300 * time.Second, halfOpen: time.Second, linger: time.Second, slot: 10 * time.Second,
	window: 45 * time.Second, failures: 6, probe: 14 * time.Second, hedge: 1500 * time.Millisecond, resolving: 240 * time.Second}

// httpStreams bounds the streams of a session. Each one has its own TLS or QUIC
// connection, and the packet tunnel has about 50 MiB for everything.
const httpStreams = 64

// httpDesktopStreams is the bound on a computer. macOS gives a packet tunnel no
// memory limit, and a computer keeps more connections open than a phone: a browser
// alone may hold more than 64, and the 65th would wait ten seconds and fail. What a
// stream holds stays bounded as on the phone (see httpSettings), so all of them
// stalled at once hold about 180 MiB at most.
const httpDesktopStreams = 256

const (
	vlessTCP = 1
	vlessUDP = 2
)

var (
	errGate       = errors.New("socket outside the XHTTP session")
	errHTTPBusy   = errors.New("no free XHTTP stream")
	errHTTPTarget = errors.New("XHTTP target unsupported")
	errHTTPAnswer = errors.New("gateway did not answer the stream")
	errHTTPLost   = errors.New("transport lost the stream")
	errHTTPQuiet  = errors.New("stream idle")
	errVLESS      = errors.New("unexpected VLESS answer")
)

// gatewayLost ends a session whose gateway stopped answering.
type gatewayLost struct{}

func (gatewayLost) Error() string   { return "gateway stopped answering" }
func (gatewayLost) Timeout() bool   { return true }
func (gatewayLost) Temporary() bool { return false }

type flowKey struct{}

// httpFlows names the streams that are being opened, so that what the transport
// logs about one of them reaches it. Xray reports a failed request only in its log.
var httpFlows = struct {
	sync.Mutex
	next  uint32
	items map[uint32]*httpFlow
	count atomic.Int32
}{items: make(map[uint32]*httpFlow)}

var httpGate sync.Once

// installHTTPGate makes this package the only maker of sockets for Xray's transports
// in this process, and the reader of their log. Both are process-wide in Xray. A
// socket is made only for a stream of a running session, only to the gateway of its
// profile, and only if it could be bound to the physical interface.
func installHTTPGate() {
	httpGate.Do(func() {
		internet.UseAlternativeSystemDialer(gate{})
		xlog.RegisterHandler(gate{})
	})
}

type gate struct{}

func (gate) DestIpAddress() net.IP { return nil }

func (gate) Dial(ctx context.Context, _ xnet.Address, destination xnet.Destination, _ *internet.SocketConfig) (net.Conn, error) {
	flow, _ := ctx.Value(flowKey{}).(*httpFlow)
	if flow == nil {
		return nil, errGate
	}
	return flow.dial(destination)
}

var httpStatus = regexp.MustCompile(`: unexpected status ([0-9]{3})$`)

func (gate) Handle(message xlog.Message) {
	general, ok := message.(*xlog.GeneralMessage)
	if !ok || general.Severity == xlog.Severity_Debug || httpFlows.count.Load() == 0 {
		return
	}
	failure, ok := general.Content.(error)
	if !ok {
		return
	}
	// "[7] transport/internet/splithttp: failed to POST https://…": the number is the
	// one this package gave the stream. The text names the gateway and its secret path
	// and goes nowhere from here.
	text := failure.Error()
	end := strings.IndexByte(text, ']')
	if end < 2 || text[0] != '[' {
		return
	}
	number, err := strconv.ParseUint(text[1:end], 10, 32)
	if err != nil {
		return
	}
	httpFlows.Lock()
	flow := httpFlows.items[uint32(number)]
	httpFlows.Unlock()
	if flow == nil {
		return
	}
	// Xray says two things about a stream at this level, and both end it: a request
	// that failed, with its cause, and an answer that is not 200.
	if status := httpStatus.FindStringSubmatch(text); status != nil {
		code, _ := strconv.Atoi(status[1])
		flow.refuse(code)
	} else if inner := errors.Unwrap(failure); inner != nil {
		flow.blame(inner)
	} else {
		return
	}
	flow.lose()
}

// httpPlane is the data plane of one HTTP/2 or HTTP/3 session.
type httpPlane struct {
	ctx      context.Context
	cancel   context.CancelCauseFunc
	kind     string
	user     [16]byte
	settings *internet.MemoryStreamConfig
	target   xnet.Destination
	network  xnet.Network
	address  string
	remote   *net.UDPAddr
	protect  func(int) bool
	timing   httpTiming
	now      func() time.Time
	event    func(string)
	slots    chan struct{}
	received atomic.Uint64
	sent     atomic.Uint64
	dropped  atomic.Uint64
	heard    atomic.Int64
	reached  atomic.Bool
	closing  sync.Once
	done     chan struct{}

	mu       sync.Mutex
	flows    map[*httpFlow]struct{}
	released bool
	failures int
	since    time.Time
	last     flowVerdict
	names    [2]*dnsChannel
}

// httpEnvironment is everything of the mode that a test replaces: the binding to the
// physical interface, the trust and the key a profile is checked with, the clock, the
// waits, the guard of the memory, the resolvers behind the gateway and where the
// gateway of a profile is.
type httpEnvironment struct {
	bind      func(string) (func(int) bool, error)
	settings  func(*HTTPProfile) *internet.MemoryStreamConfig
	anchor    func() ed25519.PublicKey
	endpoint  func(*HTTPProfile) (net.IP, int)
	now       func() time.Time
	timing    httpTiming
	memory    httpMemory
	streams   int // how many streams a session may have; httpStreams when zero
	resolvers [2]string
}

func profileEndpoint(profile *HTTPProfile) (net.IP, int) {
	return net.ParseIP(profile.Server).To4(), profile.Port
}

func liveHTTP() httpEnvironment {
	return httpEnvironment{bind: boundInterface, settings: httpSettings, now: time.Now, timing: liveHTTPTiming,
		memory: liveHTTPMemory, streams: httpStreams, anchor: activationAnchor, endpoint: profileEndpoint,
		resolvers: [2]string{"1.1.1.1", "9.9.9.9"}}
}

// desktopHTTP is liveHTTP for a computer: more streams, and no guard of the memory,
// because nothing ends a packet tunnel there for the memory it uses. Everything else,
// the bounds of a single stream included, is what the phone has.
func desktopHTTP() httpEnvironment {
	environment := liveHTTP()
	environment.streams = httpDesktopStreams
	environment.memory = httpMemory{}
	return environment
}

func newHTTPPlane(parent context.Context, profile *HTTPProfile, protect func(int) bool, environment httpEnvironment, event func(string)) (*httpPlane, error) {
	user, err := hex.DecodeString(strings.ReplaceAll(profile.ID, "-", ""))
	address, port := environment.endpoint(profile)
	if err != nil || len(user) != 16 || address == nil || port < 1 || port > 65535 || protect == nil {
		return nil, errHTTPTarget
	}
	streams := environment.streams
	if streams <= 0 {
		streams = httpStreams
	}
	installHTTPGate()
	ctx, cancel := context.WithCancelCause(parent)
	plane := &httpPlane{ctx: ctx, cancel: cancel, kind: profile.Kind(), settings: environment.settings(profile),
		target:  xnet.TCPDestination(xnet.IPAddress(address), xnet.Port(port)),
		network: xnet.Network_TCP, address: net.JoinHostPort(address.String(), strconv.Itoa(port)),
		remote: &net.UDPAddr{IP: address, Port: port}, protect: protect, timing: environment.timing, now: environment.now,
		event: event, slots: make(chan struct{}, streams), done: make(chan struct{}), flows: make(map[*httpFlow]struct{})}
	copy(plane.user[:], user)
	clear(user)
	if plane.kind == "http3" {
		plane.network = xnet.Network_UDP
	}
	plane.heard.Store(plane.now().UnixNano())
	for index, resolver := range environment.resolvers {
		plane.names[index] = &dnsChannel{plane: plane, resolver: resolver, pending: make(map[uint16]*dnsQuestion)}
	}
	context.AfterFunc(ctx, plane.release)
	if environment.memory.heap != nil {
		go plane.guard(environment.memory)
	}
	return plane, nil
}

// release ends every stream at once when the session is over. Nothing is sent for
// them any more, not even the farewell of httpStream.shut: over QUIC the gateway
// lets go of what was open after its idle timeout.
func (plane *httpPlane) release() {
	plane.mu.Lock()
	plane.released = true
	flows := make([]*httpFlow, 0, len(plane.flows))
	for flow := range plane.flows {
		flows = append(flows, flow)
	}
	plane.mu.Unlock()
	for _, flow := range flows {
		flow.end()
		flow.lose()
	}
	plane.closing.Do(func() { close(plane.done) })
}

func (plane *httpPlane) Close() error {
	plane.cancel(nil)
	return nil
}

func (plane *httpPlane) Wait() error {
	<-plane.done
	if cause := context.Cause(plane.ctx); cause != nil && !errors.Is(cause, context.Canceled) {
		return cause
	}
	return nil
}

func (plane *httpPlane) traffic() (uint64, uint64) { return plane.received.Load(), plane.sent.Load() }

func (plane *httpPlane) Open(ctx context.Context, host string, port uint16) (wholedevice.Stream, error) {
	stream, err := plane.open(ctx, vlessTCP, host, port, plane.timing.idle)
	if err != nil {
		return nil, err
	}
	stream.device.Store(true)
	return stream, nil
}

// flowVerdict is what became of one stream, for the reason shown to the owner.
type flowVerdict struct {
	reason int
	detail string
}

// httpFlow owns everything one stream needs below the transport: its number in the
// log, its sockets and what was learnt while it was opened.
type httpFlow struct {
	plane   *httpPlane
	id      uint32
	ctx     context.Context
	cancel  context.CancelFunc
	started time.Time

	mu       sync.Mutex
	sockets  []io.Closer
	ended    bool
	settled  bool
	secured  bool // the transport has a connection to the gateway
	heard    bool // the gateway answered the HTTP request
	served   bool // the gateway sent data of the VLESS stream
	denied   bool // the gateway answered and then ended the stream without a word
	lost     bool // the transport reported that a request of the stream failed
	status   int
	cause    error
	deferred *time.Timer
	answer   func()
	loss     func()
	stream   atomic.Pointer[httpStream]
}

// flow registers a new stream. Nil once the session is over: nothing may reach the
// network after its sockets were closed.
func (plane *httpPlane) flow() *httpFlow {
	ctx, cancel := context.WithCancel(plane.ctx)
	flow := &httpFlow{plane: plane, ctx: ctx, cancel: cancel, started: plane.now()}
	plane.mu.Lock()
	if plane.released {
		plane.mu.Unlock()
		cancel()
		return nil
	}
	plane.flows[flow] = struct{}{}
	plane.mu.Unlock()
	httpFlows.Lock()
	for flow.id == 0 || httpFlows.items[flow.id] != nil {
		httpFlows.next++
		flow.id = httpFlows.next
	}
	httpFlows.items[flow.id] = flow
	httpFlows.count.Store(int32(len(httpFlows.items)))
	httpFlows.Unlock()
	return flow
}

// traced is the context the transport works in for this stream. Xray drops its
// cancellation and keeps its values: the stream for the gate, the number for the log
// and the trace that tells when the gateway has answered.
func (flow *httpFlow) traced() context.Context {
	ctx := xctx.ContextWithID(context.WithValue(flow.ctx, flowKey{}, flow), xctx.ID(flow.id))
	return httptrace.WithClientTrace(ctx, &httptrace.ClientTrace{
		GotConn: func(httptrace.GotConnInfo) {
			flow.mu.Lock()
			flow.secured = true
			flow.mu.Unlock()
		},
		GotFirstResponseByte: func() {
			flow.mu.Lock()
			first, answer := !flow.heard, flow.answer
			flow.heard = true
			flow.mu.Unlock()
			if !first {
				return
			}
			if plane := flow.plane; plane.ctx.Err() == nil && plane.reached.CompareAndSwap(false, true) && plane.event != nil {
				plane.event("answered")
			}
			if answer != nil {
				answer()
			}
		},
	})
}

// whenAnswered runs `answer` once the gateway has answered the stream, at once if it
// already has.
func (flow *httpFlow) whenAnswered(answer func()) {
	flow.mu.Lock()
	heard := flow.heard
	flow.answer = answer
	flow.mu.Unlock()
	if heard {
		answer()
	}
}

// lose notes that the transport gave the stream up, and tells the stream.
func (flow *httpFlow) lose() {
	flow.mu.Lock()
	first, loss := !flow.lost, flow.loss
	flow.lost = true
	flow.mu.Unlock()
	if first && loss != nil {
		loss()
	}
}

// whenLost runs `loss` once the transport has given the stream up, at once if it
// already has.
func (flow *httpFlow) whenLost(loss func()) {
	flow.mu.Lock()
	lost := flow.lost
	flow.loss = loss
	flow.mu.Unlock()
	if lost {
		loss()
	}
}

func (flow *httpFlow) gone() bool {
	flow.mu.Lock()
	defer flow.mu.Unlock()
	return flow.lost
}

func (flow *httpFlow) dial(destination xnet.Destination) (net.Conn, error) {
	plane := flow.plane
	if destination.Network != plane.network || destination.NetAddr() != plane.address {
		return nil, errGate
	}
	control := func(_, _ string, raw syscall.RawConn) error {
		bound := false
		if err := raw.Control(func(descriptor uintptr) { bound = plane.protect(int(descriptor)) }); err != nil || !bound {
			return ErrUnderlay
		}
		return nil
	}
	if plane.network == xnet.Network_UDP {
		listener := net.ListenConfig{Control: control}
		socket, err := listener.ListenPacket(flow.ctx, "udp4", "0.0.0.0:0")
		if err != nil {
			flow.blame(err)
			return nil, err
		}
		if !flow.adopt(socket) {
			return nil, net.ErrClosed
		}
		return &internet.PacketConnWrapper{PacketConn: socket, Dest: plane.remote}, nil
	}
	// The first probe after 45 seconds of silence, as in the Xray dialer, which follows
	// Chrome; on a path that works nothing else of this is seen. A probe that gets no
	// answer is repeated three times, 15 seconds apart, and then the connection is
	// lost: this is all that tells a dead path from a quiet one, since HTTP/2 sends no
	// PING here (see httpSettings).
	dialer := net.Dialer{Timeout: plane.timing.connect, Control: control,
		KeepAliveConfig: net.KeepAliveConfig{Enable: true, Idle: 45 * time.Second, Interval: 15 * time.Second, Count: 3}}
	connection, err := dialer.DialContext(flow.ctx, "tcp4", plane.address)
	if err != nil {
		flow.blame(err)
		return nil, err
	}
	if !flow.adopt(connection) {
		return nil, net.ErrClosed
	}
	return connection, nil
}

func (flow *httpFlow) adopt(socket io.Closer) bool {
	flow.mu.Lock()
	defer flow.mu.Unlock()
	if flow.ended {
		socket.Close()
		return false
	}
	flow.sockets = append(flow.sockets, socket)
	return true
}

// blame and refuse keep the first thing reported about a stream that is still
// running. What comes after its end is the echo of its own teardown.
func (flow *httpFlow) blame(cause error) {
	flow.mu.Lock()
	defer flow.mu.Unlock()
	if flow.cause == nil && !flow.settled {
		flow.cause = cause
	}
}

func (flow *httpFlow) refuse(status int) {
	flow.mu.Lock()
	defer flow.mu.Unlock()
	if flow.status == 0 && !flow.settled {
		flow.status = status
	}
}

// healthy: the gateway answered this stream and did not refuse it.
func (flow *httpFlow) healthy() bool {
	flow.mu.Lock()
	defer flow.mu.Unlock()
	return flow.heard && flow.status == 0 && !flow.denied
}

func (flow *httpFlow) serve() {
	flow.mu.Lock()
	flow.served = true
	flow.mu.Unlock()
}

func (flow *httpFlow) deny() {
	flow.mu.Lock()
	flow.denied = !flow.served
	flow.mu.Unlock()
}

// end closes the sockets of the stream. Nothing of it reaches the network afterwards.
func (flow *httpFlow) end() {
	flow.cancel()
	flow.mu.Lock()
	sockets, timer := flow.sockets, flow.deferred
	flow.sockets, flow.deferred, flow.ended = nil, nil, true
	flow.mu.Unlock()
	if timer != nil {
		timer.Stop()
	}
	for _, socket := range sockets {
		socket.Close()
	}
	httpFlows.Lock()
	delete(httpFlows.items, flow.id)
	httpFlows.count.Store(int32(len(httpFlows.items)))
	httpFlows.Unlock()
	flow.plane.mu.Lock()
	delete(flow.plane.flows, flow)
	flow.plane.mu.Unlock()
}

// finish settles the stream once: the session learns whether the gateway served it,
// and its sockets end now or after the transport had a moment to say goodbye.
func (flow *httpFlow) finish(failure error, linger time.Duration) {
	flow.mu.Lock()
	if flow.settled {
		flow.mu.Unlock()
		if linger <= 0 {
			flow.end()
		}
		return
	}
	flow.settled = true
	if linger > 0 && !flow.ended {
		flow.deferred = time.AfterFunc(linger, flow.end)
	}
	flow.mu.Unlock()
	outcome, verdict := flow.outcome(failure)
	if linger <= 0 {
		flow.end()
	}
	flow.plane.settle(outcome, verdict)
	<-flow.plane.slots
}

// What a finished stream says about the gateway.
const (
	flowServed  = iota // it carried data: the gateway is there and knows this device
	flowNeutral        // nothing to learn: the device gave up first, or the target was silent
	flowFailed         // the gateway did not answer, or refused
)

// outcome judges a finished stream. `failure` is what the stream itself saw; what the
// gate and the transport reported about it is more precise.
func (flow *httpFlow) outcome(failure error) (int, flowVerdict) {
	flow.mu.Lock()
	secured, heard, served, denied, status, cause := flow.secured, flow.heard, flow.served, flow.denied, flow.status, flow.cause
	flow.mu.Unlock()
	switch {
	case served:
		return flowServed, flowVerdict{}
	case errors.Is(cause, ErrUnderlay):
		return flowFailed, flowVerdict{UnderlayDenied, "UNDERLAY"}
	case status >= 400 && status < 500:
		return flowFailed, flowVerdict{ReasonAccessDenied, "HTTP_" + strconv.Itoa(status)}
	case status != 0:
		return flowFailed, flowVerdict{ReasonGatewayTimeout, "HTTP_" + strconv.Itoa(status)}
	case denied:
		return flowFailed, flowVerdict{ReasonAccessDenied, "REFUSED"}
	case heard:
		return flowNeutral, flowVerdict{}
	case cause == nil && (errors.Is(failure, context.Canceled) || errors.Is(failure, net.ErrClosed)), errors.Is(failure, errHTTPMemory):
		return flowNeutral, flowVerdict{}
	}
	stage := "CONNECT"
	if secured {
		stage = "REQUEST"
	}
	if cause == nil {
		cause = failure
	}
	reason, code := transportReason(cause)
	return flowFailed, flowVerdict{reason, stage + "/" + code}
}

// transportReason names why the gateway could not be reached, as a reason for the
// owner and a code for diagnostics. Neither holds an address or a name.
func transportReason(err error) (int, string) {
	var authority x509.UnknownAuthorityError
	var hostname x509.HostnameError
	var invalid x509.CertificateInvalidError
	var network net.Error
	var system syscall.Errno
	switch {
	case err == nil, errors.Is(err, errHTTPAnswer):
		return ReasonGatewayTimeout, "NO_ANSWER"
	case errors.Is(err, ErrUnderlay):
		return UnderlayDenied, "UNDERLAY"
	case errors.As(err, &invalid) && invalid.Reason == x509.Expired:
		return ReasonClock, "CERTIFICATE_TIME_INVALID"
	case errors.As(err, &hostname):
		return ReasonTrust, "CERTIFICATE_HOSTNAME"
	case errors.As(err, &authority):
		return ReasonTrust, "CERTIFICATE_AUTHORITY"
	case errors.As(err, &invalid), strings.Contains(err.Error(), "failed to verify certificate"):
		return ReasonTrust, "CERTIFICATE_INVALID"
	case errors.Is(err, context.DeadlineExceeded), errors.Is(err, os.ErrDeadlineExceeded),
		errors.As(err, &network) && network.Timeout():
		return ReasonGatewayTimeout, "TIMEOUT"
	case errors.As(err, &system):
		switch system {
		case syscall.ECONNREFUSED:
			return ReasonNetwork, "CONNECTION_REFUSED"
		case syscall.ECONNRESET, syscall.EPIPE, syscall.ECONNABORTED:
			return ReasonNetwork, "CONNECTION_RESET"
		case syscall.ENETUNREACH, syscall.EHOSTUNREACH, syscall.ENETDOWN, syscall.EADDRNOTAVAIL:
			return ReasonNetwork, "UNREACHABLE"
		}
		return ReasonNetwork, "SOCKET"
	case errors.Is(err, io.EOF), errors.Is(err, io.ErrUnexpectedEOF):
		return ReasonNetwork, "EOF"
	default:
		return ReasonNetwork, "FAILED"
	}
}

// settle keeps the health of the session. It ends the session when streams keep
// failing and nothing at all has come from the gateway for a while: an idle tunnel
// is not a broken one, a single refused connection is not a lost gateway, and a
// target that does not answer says nothing about the gateway.
func (plane *httpPlane) settle(outcome int, verdict flowVerdict) {
	if plane.ctx.Err() != nil {
		return
	}
	now := plane.now()
	plane.mu.Lock()
	defer plane.mu.Unlock()
	switch outcome {
	case flowServed:
		plane.failures = 0
		return
	case flowNeutral:
		return
	}
	plane.last = verdict
	if plane.failures == 0 {
		plane.since = now
	}
	plane.failures++
	silent := now.Sub(time.Unix(0, plane.heard.Load()))
	if plane.failures >= plane.timing.failures && now.Sub(plane.since) >= plane.timing.window && silent >= plane.timing.window {
		plane.cancel(gatewayLost{})
	}
}

func (plane *httpPlane) lastVerdict() flowVerdict {
	plane.mu.Lock()
	defer plane.mu.Unlock()
	return plane.last
}

func (plane *httpPlane) open(ctx context.Context, command byte, host string, port uint16, idle time.Duration) (*httpStream, error) {
	address := net.ParseIP(host).To4()
	if address == nil || port == 0 {
		return nil, errHTTPTarget
	}
	wait := time.NewTimer(plane.timing.slot)
	defer wait.Stop()
	select {
	case plane.slots <- struct{}{}:
	case <-ctx.Done():
		return nil, ctx.Err()
	case <-plane.ctx.Done():
		return nil, net.ErrClosed
	case <-wait.C:
		return nil, errHTTPBusy
	}
	flow := plane.flow()
	if flow == nil {
		<-plane.slots
		return nil, net.ErrClosed
	}
	type dialed struct {
		connection net.Conn
		err        error
	}
	result := make(chan dialed, 1)
	go func() {
		// Returns when the transport has a connection for the request or has failed.
		connection, err := splithttp.Dial(flow.traced(), plane.target, plane.settings)
		result <- dialed{connection, err}
	}()
	budget := time.NewTimer(plane.timing.open)
	defer budget.Stop()
	var failure error
	select {
	case outcome := <-result:
		// The transport returns a connection even for a request that has already failed.
		if outcome.err == nil && outcome.connection != nil && !flow.gone() {
			return plane.stream(flow, outcome.connection, command, address, port, idle), nil
		}
		flow.finish(errHTTPAnswer, 0)
		if outcome.connection != nil {
			go outcome.connection.Close()
		}
		return nil, errHTTPAnswer
	case <-budget.C:
		failure = errHTTPAnswer
	case <-ctx.Done():
		failure = ctx.Err()
	case <-plane.ctx.Done():
		failure = net.ErrClosed
	}
	// Closing the sockets is what makes the transport give up; whatever it returns
	// after that is closed as well.
	flow.finish(failure, 0)
	go func() {
		if outcome := <-result; outcome.connection != nil {
			outcome.connection.Close()
		}
	}()
	return nil, failure
}

// httpStream is one VLESS stream: a TCP connection of the device, or the DNS channel.
type httpStream struct {
	plane      *httpPlane
	flow       *httpFlow
	connection net.Conn
	idle       time.Duration

	writing   sync.Mutex
	request   []byte
	broken    error
	reading   sync.Mutex
	responded bool

	state     sync.Mutex
	watchdog  *time.Timer
	header    *time.Timer
	uplinked  bool
	downlined bool
	closed    bool
	active    atomic.Int64
	failure   error

	// For the guard of the memory: whether this is a connection of the device, since
	// when the device has not come back for more of what was read for it, and since
	// when the gateway has not taken what the device sent.
	device  atomic.Bool
	away    atomic.Int64
	sending atomic.Int64
}

func vlessRequest(user [16]byte, command byte, address net.IP, port uint16) []byte {
	request := make([]byte, 0, 26)
	request = append(request, 0)
	request = append(request, user[:]...)
	request = append(request, 0, command)
	request = binary.BigEndian.AppendUint16(request, port)
	request = append(request, 1)
	return append(request, address...)
}

func (plane *httpPlane) stream(flow *httpFlow, connection net.Conn, command byte, address net.IP, port uint16, idle time.Duration) *httpStream {
	stream := &httpStream{plane: plane, flow: flow, connection: connection, idle: idle,
		request: vlessRequest(plane.user, command, address, port)}
	stream.active.Store(plane.now().UnixNano())
	stream.state.Lock()
	stream.header = time.AfterFunc(plane.timing.header, func() {
		if _, err := stream.send(nil); err != nil {
			stream.fail(err)
		}
	})
	stream.watchdog = time.AfterFunc(time.Millisecond, stream.watch)
	stream.state.Unlock()
	flow.stream.Store(stream)
	flow.whenAnswered(stream.rearm)
	flow.whenLost(func() { stream.fail(errHTTPLost) })
	return stream
}

// send writes payload behind the VLESS request, if that is still to be sent.
func (stream *httpStream) send(payload []byte) (int, error) {
	stream.writing.Lock()
	defer stream.writing.Unlock()
	if stream.broken != nil {
		return 0, stream.broken
	}
	if stream.over() {
		return 0, net.ErrClosed
	}
	if stream.request != nil {
		first := append(stream.request, payload...)
		stream.request = nil
		_, err := stream.connection.Write(first)
		clear(first[1:17])
		if err != nil {
			// Without its request the stream means nothing to the gateway.
			stream.broken = err
			return 0, err
		}
		stream.plane.sent.Add(uint64(len(first)))
		return len(payload), nil
	}
	if len(payload) == 0 {
		return 0, nil
	}
	count, err := stream.connection.Write(payload)
	stream.plane.sent.Add(uint64(count))
	if err != nil {
		stream.broken = err
	}
	return count, err
}

func (stream *httpStream) Write(payload []byte) (int, error) {
	if len(payload) != 0 {
		stream.sending.Store(stream.plane.now().UnixNano())
	}
	count, err := stream.send(payload)
	stream.sending.Store(0)
	if err != nil {
		stream.fail(err)
		return count, err
	}
	stream.active.Store(stream.plane.now().UnixNano())
	return count, nil
}

func (stream *httpStream) Read(buffer []byte) (int, error) {
	stream.reading.Lock()
	defer stream.reading.Unlock()
	stream.away.Store(0)
	if !stream.responded {
		// The answer begins with the version of the request and the length of options
		// this client never asks for.
		var prefix [2]byte
		if _, err := io.ReadFull(stream.connection, prefix[:]); err != nil {
			return 0, stream.ended(err)
		}
		if prefix[0] != 0 {
			return 0, stream.ended(errVLESS)
		}
		if _, err := io.CopyN(io.Discard, stream.connection, int64(prefix[1])); err != nil {
			return 0, stream.ended(err)
		}
		stream.responded = true
		stream.flow.serve()
		stream.plane.heard.Store(stream.plane.now().UnixNano())
		stream.plane.received.Add(uint64(2 + int(prefix[1])))
	}
	count, err := stream.connection.Read(buffer)
	if count > 0 {
		now := stream.plane.now().UnixNano()
		stream.active.Store(now)
		stream.plane.heard.Store(now)
		stream.plane.received.Add(uint64(count))
		stream.away.Store(now)
	}
	if err != nil {
		return count, stream.ended(err)
	}
	return count, nil
}

// ended notes that nothing more comes from the gateway on this stream. What the
// device still sends has a moment left, as in an Xray client.
func (stream *httpStream) ended(err error) error {
	stream.state.Lock()
	first := !stream.downlined
	stream.downlined = true
	stream.state.Unlock()
	if !errors.Is(err, io.EOF) {
		stream.fail(err)
		return err
	}
	if first {
		stream.active.Store(stream.plane.now().UnixNano())
		stream.rearm()
	}
	return io.EOF
}

// CloseWrite: the device has finished sending. An Xray client does not pass that on;
// it gives the answer a second of silence and then ends the stream.
func (stream *httpStream) CloseWrite() error {
	if _, err := stream.send(nil); err != nil {
		stream.fail(err)
		return err
	}
	stream.state.Lock()
	stream.uplinked = true
	stream.state.Unlock()
	stream.active.Store(stream.plane.now().UnixNano())
	stream.rearm()
	return nil
}

func (stream *httpStream) limit() time.Duration {
	if !stream.flow.healthy() {
		return stream.plane.timing.open
	}
	if stream.uplinked || stream.downlined {
		return stream.plane.timing.halfOpen
	}
	return stream.idle
}

func (stream *httpStream) rearm() {
	stream.state.Lock()
	defer stream.state.Unlock()
	if stream.closed || stream.watchdog == nil {
		return
	}
	stream.watchdog.Reset(time.Millisecond)
}

func (stream *httpStream) watch() {
	stream.state.Lock()
	if stream.closed {
		stream.state.Unlock()
		return
	}
	healthy := stream.flow.healthy()
	limit, since := stream.limit(), time.Unix(0, stream.active.Load())
	if !healthy {
		since = stream.flow.started
	}
	left := limit - stream.plane.now().Sub(since)
	if left > 0 {
		stream.watchdog.Reset(left)
		stream.state.Unlock()
		return
	}
	stream.state.Unlock()
	if healthy {
		stream.fail(errHTTPQuiet)
	} else {
		stream.fail(errHTTPAnswer)
	}
}

func (stream *httpStream) fail(err error) {
	stream.state.Lock()
	if stream.failure == nil {
		stream.failure = err
	}
	stream.state.Unlock()
	stream.shut(0)
}

func (stream *httpStream) shut(linger time.Duration) {
	// Over TCP the gateway learns of the end from the socket. The transport may be
	// waiting on a connection that no longer moves; with the sockets gone it cannot,
	// so an aborted stream loses them first.
	//
	// Over QUIC a closed socket tells the gateway nothing: it keeps the stream, the
	// connection to the target and what it has buffered until 30 seconds have passed
	// in silence. So there the transport ends the connection, which sends the packet
	// that says so (see xray-xhttp-client.patch), and the socket goes right after it,
	// or after `linger` when the transport does not get that far.
	farewell := stream.plane.network == xnet.Network_UDP
	stream.state.Lock()
	if stream.closed {
		stream.state.Unlock()
		if linger <= 0 && !farewell {
			stream.flow.end()
		}
		return
	}
	stream.closed = true
	stream.header.Stop()
	stream.watchdog.Stop()
	failure := stream.failure
	stream.state.Unlock()
	if farewell && linger <= 0 {
		linger = stream.plane.timing.linger
	}
	stream.flow.finish(failure, linger)
	// Closing the transport's side never holds the caller.
	go func() {
		stream.connection.Close()
		if farewell {
			stream.flow.end()
		}
	}()
}

// over: this side has ended the stream.
func (stream *httpStream) over() bool {
	stream.state.Lock()
	defer stream.state.Unlock()
	return stream.closed
}

// Close ends a stream that has run its course; the transport gets a moment to end
// the request properly before the sockets go.
func (stream *httpStream) Close() error {
	stream.shut(stream.plane.timing.linger)
	return nil
}

func (stream *httpStream) Reset() error {
	stream.shut(0)
	return nil
}
