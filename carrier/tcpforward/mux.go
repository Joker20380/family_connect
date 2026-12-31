package tcpforward

import (
	"context"
	"encoding/binary"
	"encoding/json"
	"errors"
	"io"
	"net"
	"strings"
	"sync"
	"time"

	"github.com/Joker20380/family_connect/carrier/familysession"
)

type MuxConfig struct {
	Lifecycle         bool
	MaxStreams        int
	WaitForSlot       bool
	Policy            Policy
	DNSUpstream       string
	LeaseRenewal      func(context.Context, *MuxStream)
	CredentialRenewal func(context.Context, *MuxStream)
}

const LeaseRenewalHost = "lease-renewal.family-connect.invalid"
const CredentialRenewalPort = 2

type ProtocolErrorCounts struct {
	OpenReplay    uint64 `json:"open_replay"`
	UnknownStream uint64 `json:"unknown_stream"`
	OpenState     uint64 `json:"open_state"`
	DataState     uint64 `json:"data_state"`
	CreditState   uint64 `json:"credit_state"`
	FINState      uint64 `json:"fin_state"`
	CloseState    uint64 `json:"close_state"`
	FrameKind     uint64 `json:"frame_kind"`
	DNSReplay     uint64 `json:"dns_replay"`
	DNSRole       uint64 `json:"dns_role"`
	DNSUnmatched  uint64 `json:"dns_unmatched"`
}

func (mux *Mux) protocolErrorLocked(counter *uint64) {
	mux.stats.ProtocolErrors++
	*counter++
}

type MuxStats struct {
	Lifecycle            *MuxLifecycle
	ProtocolErrorReasons ProtocolErrorCounts
	Window               int
	Profile              string
	Destination          DestinationStats
	ActiveSockets        int
	FreshSockets         uint64 // targets that got a new connection for a late first request
	ActiveStreams        int
	MaxActiveStreams     int
	Opened               uint64
	OpenOK               uint64
	OpenErrors           uint64
	AdmissionWaits       uint64
	AdmissionRejected    uint64
	AdmissionTimeouts    uint64
	AdmissionCancelled   uint64
	AdmissionWaiting     int
	LeaseRejected        uint64
	Resets               uint64
	ProtocolErrors       uint64
	SentBytes            uint64
	ReceivedBytes        uint64
	FlowStalls           uint64
	RetainedBytes        int
	RetainedHighWater    int
	SendHighWater        int
	ReceiveHighWater     int
	QueueHighWater       int
	SchedulerFrames      uint64
	SchedulerWaitMaxMS   float64
	DNSRequests          uint64
	DNSResponses         uint64
	DNSErrors            uint64
	DNSTimeouts          uint64
}

type Mux struct {
	life          muxLifeBuffer
	window        int  // of a stream when it begins
	wide          bool // it can grow
	mu            sync.Mutex
	ctx           context.Context
	cancel        context.CancelFunc
	endpoint      familysession.PacketEndpoint
	batchSend     func(context.Context, [][]byte) error
	server        bool
	config        MuxConfig
	streams       map[uint32]*MuxStream
	order         []uint32
	cursor        int
	ahead         int // bytes of short DATA frames sent ahead since the last longer one
	aheadCursor   int
	nextID        uint32
	lastID        uint32
	control       []muxFrame
	priorityBurst int
	changed       chan struct{}
	done          chan struct{}
	workers       sync.WaitGroup
	jobs          chan struct{}
	leaseJobs     chan struct{}
	admission     []*admissionWaiter
	err           error
	failureAt     time.Time
	stats         MuxStats
	lookup        resolver
	dial          dialer
	dns           map[uint32]*dnsCall
	dnsNext       uint32
	dnsLast       uint32
	dnsJobs       chan struct{}
	exchange      func(context.Context, []byte) ([]byte, error)
	leaseOpen     bool
	freshAfter    time.Duration // for tests; freshAfter when zero
}

func NewMux(ctx context.Context, session *familysession.Session, server bool, config MuxConfig) (*Mux, error) {
	if session == nil {
		return nil, familysession.ErrRejected
	}
	if err := validateMuxConfig(config); err != nil {
		return nil, err
	}
	if server {
		var err error
		config.Policy, err = gatewayPolicy(config.Policy)
		if err != nil {
			return nil, err
		}
	}
	if err := session.ClaimTCP(server); err != nil {
		return nil, err
	}
	window, err := session.MuxWindow()
	if err != nil {
		return nil, err
	}
	return newMuxWindow(ctx, session, server, config, window), nil
}

func validateMuxConfig(config MuxConfig) error {
	if config.MaxStreams < 0 || config.MaxStreams > MuxMaxStreams {
		return ErrProtocol
	}
	if config.DNSUpstream != "" {
		host, port, err := net.SplitHostPort(config.DNSUpstream)
		if err != nil || net.ParseIP(host) == nil || port != "53" {
			return ErrProtocol
		}
	}
	return nil
}

func newMux(parent context.Context, endpoint familysession.PacketEndpoint, server bool, config MuxConfig) *Mux {
	return newMuxWindow(parent, endpoint, server, config, MuxWindow)
}

func newMuxWindow(parent context.Context, endpoint familysession.PacketEndpoint, server bool, config MuxConfig, window int) *Mux {
	if config.MaxStreams == 0 {
		config.MaxStreams = 16
	}
	ctx, cancel := context.WithCancel(parent)
	mux := &Mux{ctx: ctx, cancel: cancel, endpoint: endpoint, server: server, config: config, streams: make(map[uint32]*MuxStream), nextID: 1, changed: make(chan struct{}), done: make(chan struct{}), jobs: make(chan struct{}, config.MaxStreams), lookup: net.DefaultResolver, dns: make(map[uint32]*dnsCall), dnsNext: 1, dnsJobs: make(chan struct{}, MuxMaxDNS)}
	mux.leaseJobs = make(chan struct{}, 1)
	mux.window = window
	mux.stats.Profile = "LEGACY64"
	switch window {
	case 131072:
		mux.stats.Profile = "CREDIT128"
	case familysession.MuxWideWindow:
		mux.window, mux.wide = MuxWindow, true
		mux.stats.Profile = "WIDE"
	}
	mux.stats.Window = mux.window
	if batch, ok := endpoint.(interface {
		SendBatchContext(context.Context, [][]byte) error
	}); ok {
		mux.batchSend = batch.SendBatchContext
	}
	mux.dial = func(ctx context.Context, network, address string) (socket, error) {
		connection, err := (&net.Dialer{KeepAlive: 30 * time.Second}).DialContext(ctx, network, address)
		if err != nil {
			return nil, err
		}
		return connection.(*net.TCPConn), nil
	}
	mux.exchange = mux.exchangeDNS
	go mux.run()
	return mux
}

func (mux *Mux) signalLocked() { close(mux.changed); mux.changed = make(chan struct{}) }

func (mux *Mux) run() {
	stop := context.AfterFunc(mux.ctx, func() { mux.endpoint.Close() })
	defer stop()
	written := make(chan struct{})
	go func() { defer close(written); mux.writeLoop() }()
	for {
		encoded, err := mux.endpoint.Recv(mux.ctx)
		if err != nil {
			mux.fail(err)
			break
		}
		frame, err := decodeMuxWindow(encoded, mux.widest())
		if err != nil {
			mux.fail(err)
			break
		}
		mux.mu.Lock()
		mux.dispatchLocked(frame)
		mux.measureLocked()
		mux.signalLocked()
		mux.mu.Unlock()
		if mux.ctx.Err() != nil {
			break
		}
	}
	mux.cancel()
	mux.endpoint.Close()
	<-written
	mux.workers.Wait()
	mux.mu.Lock()
	for _, stream := range mux.streams {
		stream.finishLocked(ErrReset)
	}
	for _, call := range mux.dns {
		call.cancel()
	}
	clear(mux.streams)
	clear(mux.dns)
	mux.order, mux.control = nil, nil
	mux.measureLocked()
	mux.signalLocked()
	mux.mu.Unlock()
	close(mux.done)
}

func (mux *Mux) fail(err error) {
	mux.mu.Lock()
	if mux.err == nil {
		mux.lifeLocked("failure", 0, 0, lifeReason(err))
		mux.err = err
		mux.failureAt = time.Now()
	}
	mux.cancel()
	for _, stream := range mux.streams {
		stream.finishLocked(ErrReset)
	}
	for _, call := range mux.dns {
		call.cancel()
	}
	mux.signalLocked()
	mux.mu.Unlock()
}

func (mux *Mux) Close() error {
	mux.mu.Lock()
	mux.lifeLocked("close", 0, 0, "caller")
	mux.mu.Unlock()
	mux.cancel()
	mux.endpoint.Close()
	<-mux.done
	return nil
}
func (mux *Mux) Wait() error { <-mux.done; mux.mu.Lock(); defer mux.mu.Unlock(); return mux.err }
func (mux *Mux) Terminal() (error, time.Time) {
	mux.mu.Lock()
	defer mux.mu.Unlock()
	return mux.err, mux.failureAt
}
func (mux *Mux) Stats() MuxStats {
	mux.mu.Lock()
	defer mux.mu.Unlock()
	mux.measureLocked()
	stats := mux.stats
	stats.Lifecycle = mux.lifeSnapshotLocked()
	return stats
}

func (mux *Mux) measureLocked() {
	mux.stats.Destination = mux.config.Policy.Metrics.Snapshot()
	retained, queue := 0, len(mux.control)
	for _, frame := range mux.control {
		retained += len(frame.payload)
	}
	for _, stream := range mux.streams {
		retained += len(stream.receive)
		mux.stats.ReceiveHighWater = max(mux.stats.ReceiveHighWater, stream.used)
		for _, frame := range stream.send {
			retained += len(frame.payload)
		}
		queue += len(stream.send)
	}
	for _, call := range mux.dns {
		retained += len(call.query) + len(call.response)
	}
	mux.stats.ActiveStreams = len(mux.streams)
	mux.stats.AdmissionWaiting = len(mux.admission)
	mux.stats.MaxActiveStreams = max(mux.stats.MaxActiveStreams, len(mux.streams))
	mux.stats.RetainedBytes = retained
	mux.stats.RetainedHighWater = max(mux.stats.RetainedHighWater, retained)
	mux.stats.QueueHighWater = max(mux.stats.QueueHighWater, queue)
}

func (mux *Mux) controlLocked(frame muxFrame) {
	mux.lifeLocked("enqueue", frame.id, frame.kind, "control")
	if mux.ctx.Err() != nil {
		return
	}
	if len(mux.control) >= 2*MuxMaxStreams+2*MuxMaxDNS {
		if mux.err == nil {
			mux.err = ErrProtocol
			mux.failureAt = time.Now()
		}
		mux.cancel()
		return
	}
	mux.control = append(mux.control, frame)
	mux.signalLocked()
}

func (mux *Mux) pickLocked(dataOnly bool) (muxFrame, bool) {
	// A DATA frame of at most half a frame is a request, a handshake or the
	// trickle of a stream that is not sending in bulk. In the round-robin it
	// would wait for a whole frame of every stream that is, and each of those
	// takes a ReliableStream block of its own. It leaves ahead of them
	// instead. For every longer frame that leaves, at most one frame's worth of
	// short ones does, so a stream that sends whole frames keeps its turn.
	for count := 0; dataOnly && count < len(mux.order); count++ {
		index := (mux.aheadCursor + count) % len(mux.order)
		stream := mux.streams[mux.order[index]]
		if stream == nil || len(stream.send) == 0 || stream.send[0].kind != dataFrame {
			continue
		}
		if size := len(stream.send[0].payload); size <= mux.frameSize()/2 && mux.ahead+size <= mux.frameSize() {
			mux.ahead, mux.aheadCursor = mux.ahead+size, index+1
			return mux.takeLocked(stream), true
		}
	}
	for count := 0; count < len(mux.order); count++ {
		mux.cursor %= len(mux.order)
		id := mux.order[mux.cursor]
		mux.cursor++
		stream := mux.streams[id]
		if stream == nil {
			continue
		}
		if !dataOnly && stream.creditPending > 0 && stream.terminal == nil && (!mux.wide || stream.creditPending >= stream.window/4) {
			credit := make([]byte, 4)
			binary.BigEndian.PutUint32(credit, uint32(stream.creditPending))
			stream.creditPending = 0
			mux.lifeLocked("enqueue", id, muxWindowUpdate, "control")
			return muxFrame{muxWindowUpdate, id, credit}, true
		}
		if len(stream.send) == 0 || dataOnly != (stream.send[0].kind == dataFrame) {
			continue
		}
		frame := mux.takeLocked(stream)
		if dataOnly && len(frame.payload) > mux.frameSize()/2 {
			mux.ahead = 0
		}
		return frame, true
	}
	return muxFrame{}, false
}

func (mux *Mux) takeLocked(stream *MuxStream) muxFrame {
	frame := stream.send[0]
	stream.send[0] = muxFrame{}
	stream.send = stream.send[1:]
	mux.stats.SchedulerWaitMaxMS = max(mux.stats.SchedulerWaitMaxMS, float64(time.Since(stream.queuedAt))/float64(time.Millisecond))
	return frame
}

func (mux *Mux) nextLocked() (muxFrame, bool) {
	if mux.priorityBurst >= 8 {
		if frame, ok := mux.pickLocked(true); ok {
			mux.priorityBurst = 0
			return frame, true
		}
	}
	mux.priorityBurst++
	if len(mux.control) > 0 {
		frame := mux.control[0]
		mux.control[0] = muxFrame{}
		mux.control = mux.control[1:]
		return frame, true
	}
	if frame, ok := mux.pickLocked(false); ok {
		return frame, true
	}
	mux.priorityBurst = 0
	return mux.pickLocked(true)
}

func (mux *Mux) writeLoop() {
	var pending *muxFrame
	for mux.ctx.Err() == nil {
		mux.mu.Lock()
		var frame muxFrame
		ok := pending != nil
		if ok {
			frame, pending = *pending, nil
		} else {
			frame, ok = mux.nextLocked()
		}
		var frames []muxFrame
		if ok {
			frames = append(frames, frame)
			budget := familysession.BatchMessageHeaderSize + headerSize + len(frame.payload)
			for mux.batchSend != nil && len(frames) < familysession.MaxBatchMessages && budget < familysession.MaxBatchPlaintext {
				next, ready := mux.nextLocked()
				if !ready {
					break
				}
				cost := familysession.BatchMessageHeaderSize + headerSize + len(next.payload)
				if budget+cost > familysession.MaxBatchPlaintext {
					pending = &next
					break
				}
				frames = append(frames, next)
				budget += cost
			}
		}
		for _, current := range frames {
			mux.lifeLocked("send_start", current.id, current.kind, "batch")
		}
		changed := mux.changed
		mux.mu.Unlock()
		if !ok {
			select {
			case <-changed:
			case <-mux.ctx.Done():
			}
			continue
		}
		var err error
		if len(frames) == 1 {
			err = mux.endpoint.SendContext(mux.ctx, frame.encode())
		} else {
			payloads := make([][]byte, len(frames))
			for index, current := range frames {
				payloads[index] = current.encode()
			}
			err = mux.batchSend(mux.ctx, payloads)
		}
		if err != nil {
			mux.fail(err)
			return
		}
		mux.mu.Lock()
		mux.stats.SchedulerFrames += uint64(len(frames))
		for _, current := range frames {
			mux.lifeLocked("send_done", current.id, current.kind, "local")
			terminal := current.kind == resetFrame || current.kind == closeFrame || current.kind == openError
			if stream := mux.streams[current.id]; terminal && stream != nil && stream.terminal != nil && len(stream.send) == 0 {
				mux.removeLocked(current.id)
			}
		}
		mux.measureLocked()
		mux.signalLocked()
		mux.mu.Unlock()
	}
}

func (mux *Mux) removeLocked(id uint32) {
	mux.lifeLocked("remove", id, 0, "terminal")
	delete(mux.streams, id)
	for index, current := range mux.order {
		if current == id {
			mux.order = append(mux.order[:index], mux.order[index+1:]...)
			break
		}
	}
}

func (mux *Mux) dispatchLocked(frame muxFrame) {
	mux.lifeLocked("receive", frame.id, frame.kind, "wire")
	if frame.id == 0 {
		mux.dnsFrameLocked(frame)
		return
	}
	stream := mux.streams[frame.id]
	if mux.wide && (frame.kind == muxWindowUpdate || frame.kind == muxBlocked) && (stream == nil || stream.terminal != nil) {
		return // It was on its way when the stream ended.
	}
	if frame.kind == openFrame && mux.server && stream == nil {
		if frame.id <= mux.lastID {
			mux.protocolErrorLocked(&mux.stats.ProtocolErrorReasons.OpenReplay)
			return
		}
		mux.lastID = frame.id
		var request OpenRequest
		if decodeJSON(frame.payload, &request) != nil || validate(request) != nil {
			mux.controlLocked(muxFrame{openError, frame.id, []byte(`{"code":"malformed_request"}`)})
			return
		}
		lease := mux.renewalHandler(request) != nil
		jobs := mux.jobSlots(lease)
		if !mux.awaitReleasedSlotLocked(lease) {
			return
		}
		if !mux.slotAvailableLocked(lease) || len(jobs) >= cap(jobs) {
			mux.stats.OpenErrors++
			mux.rejectAdmissionLocked(lease)
			mux.controlLocked(muxFrame{openError, frame.id, []byte(`{"code":"stream_limit"}`)})
			return
		}
		stream = mux.makeStreamLocked(frame.id)
		stream.lease = lease
		jobs <- struct{}{}
		mux.workers.Add(1)
		go mux.forward(stream, request)
		return
	}
	if stream == nil {
		mux.lifeLocked("unknown", frame.id, frame.kind, "missing")
		mux.lifeFrameLocked(frame, false)
		mux.protocolErrorLocked(&mux.stats.ProtocolErrorReasons.UnknownStream)
		return
	}
	if stream.terminal != nil {
		mux.lifeFrameLocked(frame, false)
		return
	}
	invalid := false
	reason := &mux.stats.ProtocolErrorReasons.FrameKind
	switch frame.kind {
	case openOK:
		reason = &mux.stats.ProtocolErrorReasons.OpenState
		if mux.server || stream.opened {
			invalid = true
		} else {
			stream.opened = true
			mux.lifeLocked("opened", stream.id, openOK, "peer")
			mux.stats.OpenOK++
		}
	case openError:
		reason = &mux.stats.ProtocolErrorReasons.OpenState
		var failure OpenError
		if mux.server || stream.opened || decodeJSON(frame.payload, &failure) != nil || (!validError(failure.Code) && failure.Code != "stream_limit") {
			invalid = true
		} else {
			mux.stats.OpenErrors++
			stream.finishLocked(&failure)
			mux.removeLocked(frame.id)
		}
	case dataFrame:
		reason = &mux.stats.ProtocolErrorReasons.DataState
		if !stream.opened || stream.remoteFIN || len(frame.payload) > stream.receiveCredit {
			invalid = true
		} else {
			stream.receiveCredit -= len(frame.payload)
			stream.storeLocked(frame.payload)
			stream.received += uint64(len(frame.payload))
			stream.receiveHighWater = max(stream.receiveHighWater, stream.used)
			mux.stats.ReceivedBytes += uint64(len(frame.payload))
		}
	case muxWindowUpdate:
		reason = &mux.stats.ProtocolErrorReasons.CreditState
		credit := int(binary.BigEndian.Uint32(frame.payload))
		if !stream.opened && !mux.wide || credit > mux.widest()-stream.sendCredit {
			invalid = true
		} else {
			stream.sendCredit += credit
			stream.blocked = false
		}
	case muxBlocked:
		reason = &mux.stats.ProtocolErrorReasons.CreditState
		if !stream.opened || stream.remoteFIN {
			invalid = true
		} else {
			stream.wanted = time.Now()
			stream.growLocked()
		}
	case finFrame:
		reason = &mux.stats.ProtocolErrorReasons.FINState
		if !stream.opened || stream.remoteFIN {
			invalid = true
		} else {
			stream.remoteFIN = true
			stream.remoteFINCount++
		}
	case closeFrame:
		reason = &mux.stats.ProtocolErrorReasons.CloseState
		if !stream.localFIN || !stream.remoteFIN {
			invalid = true
		} else if !mux.server && stream.closing {
			stream.finishLocked(io.EOF)
			mux.removeLocked(frame.id)
		} else {
			stream.closeRequested = true
		}
	case resetFrame:
		stream.life.PeerTerminal = true
		mux.stats.Resets++
		stream.finishLocked(ErrReset)
		mux.removeLocked(frame.id)
	default:
		invalid = true
	}
	if invalid {
		mux.lifeFrameLocked(frame, true)
		mux.protocolErrorLocked(reason)
		stream.resetLocked(ErrProtocol)
	}
}

func (mux *Mux) forward(stream *MuxStream, request OpenRequest) {
	defer mux.workers.Done()
	defer func() {
		mux.mu.Lock()
		<-mux.jobSlots(stream.lease)
		mux.signalLocked()
		mux.mu.Unlock()
	}()
	if handler := mux.renewalHandler(request); handler != nil {
		mux.mu.Lock()
		for mux.leaseOpen && stream.terminal == nil && stream.ctx.Err() == nil {
			changed := mux.changed
			mux.mu.Unlock()
			select {
			case <-changed:
			case <-stream.ctx.Done():
			}
			mux.mu.Lock()
		}
		if stream.terminal != nil || stream.ctx.Err() != nil {
			stream.resetLocked(ErrProtocol)
			mux.mu.Unlock()
			return
		}
		mux.leaseOpen = true
		stream.opened = true
		mux.lifeLocked("opened", stream.id, openOK, "lease")
		stream.send = append(stream.send, muxFrame{openOK, stream.id, nil})
		mux.stats.OpenOK++
		mux.signalLocked()
		mux.mu.Unlock()
		defer func() { mux.mu.Lock(); mux.leaseOpen = false; mux.signalLocked(); mux.mu.Unlock(); stream.Reset() }()
		handler(stream.ctx, stream)
		return
	}
	connection, err := connect(stream.ctx, request, mux.config.Policy, mux.lookup, mux.dial)
	mux.mu.Lock()
	if stream.terminal != nil {
		mux.mu.Unlock()
		if connection != nil {
			connection.Close()
		}
		return
	}
	if err != nil {
		var failure *OpenError
		if !errors.As(err, &failure) {
			failure = &OpenError{Code: "connect_failed"}
		}
		payload, _ := json.Marshal(failure)
		stream.finishLocked(failure)
		stream.send = []muxFrame{{openError, stream.id, payload}}
		mux.stats.OpenErrors++
		mux.signalLocked()
		mux.mu.Unlock()
		return
	}
	stream.opened = true
	mux.lifeLocked("opened", stream.id, openOK, "socket")
	mux.stats.ActiveSockets++
	stream.send = append(stream.send, muxFrame{openOK, stream.id, nil})
	mux.stats.OpenOK++
	mux.signalLocked()
	mux.mu.Unlock()
	connection, early := mux.freshTarget(stream, request, connection, time.Now())
	defer connection.Close()
	stop := context.AfterFunc(stream.ctx, func() { connection.Close() })
	defer stop()
	reverse := make(chan error, 1)
	go func() {
		first := <-early
		var err error
		if len(first.data) > 0 {
			_, err = stream.Write(first.data)
		}
		if err == nil && first.err != nil && first.err != io.EOF {
			err = first.err
		}
		if err == nil && first.err == nil {
			_, err = stream.ReadFrom(connection)
		}
		if err == nil {
			err = stream.CloseWrite()
		}
		if err != nil {
			stream.Reset()
		}
		reverse <- err
	}()
	buffer := make([]byte, MaxData)
	_, err = io.CopyBuffer(&muxTargetWriter{target: connection}, struct{ io.Reader }{stream}, buffer)
	if err == nil {
		err = connection.CloseWrite()
	}
	if err != nil {
		stream.Reset()
	}
	<-reverse
	connection.Close()
	mux.mu.Lock()
	mux.stats.ActiveSockets--
	for stream.terminal == nil && !stream.closeRequested && mux.ctx.Err() == nil {
		changed := mux.changed
		mux.mu.Unlock()
		select {
		case <-changed:
		case <-stream.ctx.Done():
		}
		mux.mu.Lock()
	}
	if stream.terminal == nil {
		stream.finishLocked(io.EOF)
		stream.send = []muxFrame{{closeFrame, stream.id, nil}}
		mux.signalLocked()
	}
	mux.mu.Unlock()
}

// freshAfter is how long a target may have waited for the first bytes of the
// client before the gateway connects to it once more. Many servers close a
// connection that has carried no request for some seconds (15 on the sites
// that the checks use), and they count from the connection, while the first
// bytes of a client that has just joined can take ten seconds to arrive.
const freshAfter = 3 * time.Second

type targetRead struct {
	data []byte
	err  error
}

// freshTarget waits for the first bytes of either side. When the client is the
// first and the target has been waiting for longer than freshAfter, the client
// gets a new connection to the same address, so that the patience of the target
// starts when the request does. A target that speaks first keeps its
// connection, and so does the client when the new one cannot be made. The
// channel yields what has been read from the returned connection already, once.
func (mux *Mux) freshTarget(stream *MuxStream, request OpenRequest, connection socket, since time.Time) (socket, <-chan targetRead) {
	early := make(chan targetRead, 1)
	go func(source socket) {
		buffer := make([]byte, mux.frameSize())
		count, err := source.Read(buffer)
		early <- targetRead{buffer[:count], err}
	}(connection)
	after := mux.freshAfter
	if after == 0 {
		after = freshAfter
	}
	mux.mu.Lock()
	for stream.used == 0 && !stream.remoteFIN && stream.terminal == nil && stream.ctx.Err() == nil {
		changed := mux.changed
		mux.mu.Unlock()
		select {
		case first := <-early:
			early <- first
			return connection, early
		case <-changed:
		case <-stream.ctx.Done():
		}
		mux.mu.Lock()
	}
	waiting := stream.used > 0 && stream.terminal == nil && stream.ctx.Err() == nil
	mux.mu.Unlock()
	address := connection.RemoteAddr()
	if !waiting || time.Since(since) < after || address == nil || strings.HasSuffix(canonicalHost(request.Host), ".family-connect.invalid") {
		return connection, early
	}
	attempt, cancel := context.WithTimeout(stream.ctx, 3*time.Second)
	fresh, err := mux.dial(attempt, "tcp", address.String())
	cancel()
	if err != nil {
		return connection, early
	}
	// The read of the old connection ends now. Whatever it has got in the
	// meantime means that the target has answered there.
	connection.SetReadDeadline(time.Now())
	first := <-early
	var timeout net.Error
	if len(first.data) > 0 {
		fresh.Close()
		connection.SetReadDeadline(time.Time{})
		if errors.As(first.err, &timeout) && timeout.Timeout() {
			first.err = nil
		}
		early <- first
		return connection, early
	}
	connection.Close()
	mux.mu.Lock()
	mux.stats.FreshSockets++
	mux.mu.Unlock()
	go func() {
		buffer := make([]byte, mux.frameSize())
		count, err := fresh.Read(buffer)
		early <- targetRead{buffer[:count], err}
	}()
	return fresh, early
}

type muxTargetWriter struct {
	target  io.Writer
	metrics Metrics
}

func (writer *muxTargetWriter) Write(payload []byte) (int, error) {
	before := writer.metrics.Snapshot().ToTarget
	err := writeTarget(writer.target, payload, &writer.metrics)
	return int(writer.metrics.Snapshot().ToTarget - before), err
}
