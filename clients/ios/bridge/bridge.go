package bridge

import (
	"context"
	"encoding/binary"
	"errors"
	"sync"
	"time"

	"github.com/Joker20380/family_connect/carrier/wholedevice"
	"github.com/Joker20380/family_connect/restrictedandroid/packet"
	"gvisor.dev/gvisor/pkg/buffer"
	"gvisor.dev/gvisor/pkg/tcpip/header"
	"gvisor.dev/gvisor/pkg/tcpip/link/channel"
	"gvisor.dev/gvisor/pkg/tcpip/stack"
)

const MTU = 1280
const QueueSize = 64

const (
	Starting = 1
	Ready    = 2
	Failed   = 3
	Stopped  = 4
)

const (
	OK              = 0
	Invalid         = -1
	Closed          = -2
	Full            = -3
	Unsupported     = -4
	Timeout         = -5
	StartupFailed   = -6
	TransportFailed = -7
	UnderlayDenied  = -8
)

var ErrUnderlay = errors.New("iOS underlay denied")

type Opener func(context.Context) (*wholedevice.Session, error)

type Bridge struct {
	ctx       context.Context
	cancel    context.CancelFunc
	done      chan struct{}
	mu        sync.Mutex
	state     int
	failure   int
	incoming  chan []byte
	endpoint  *channel.Endpoint
	session   *wholedevice.Session
	committed bool
	report    *Report
	cleanup   []func()
}

type cleanupKey struct{}

func New(open Opener) *Bridge { return NewReported(open, NewReport("")) }

// NewReported starts a session whose opener publishes stages, reasons and the state
// the application has to store in the given report.
func NewReported(open Opener, report *Report) *Bridge {
	ctx, cancel := context.WithCancel(context.Background())
	bridge := &Bridge{ctx: ctx, cancel: cancel, done: make(chan struct{}), state: Starting, report: report,
		incoming: make(chan []byte, QueueSize), endpoint: channel.New(QueueSize, MTU, "")}
	bridge.ctx = context.WithValue(ctx, cleanupKey{}, bridge)
	go bridge.run(open)
	return bridge
}

// Cleanup registers work an opener leaves behind, such as its underlay network. The
// bridge runs it after the packet engine and the session are closed and before Stop
// returns. Outside a bridge it runs when the context ends.
func Cleanup(ctx context.Context, release func()) {
	if bridge, ok := ctx.Value(cleanupKey{}).(*Bridge); ok {
		bridge.mu.Lock()
		bridge.cleanup = append(bridge.cleanup, release)
		bridge.mu.Unlock()
		return
	}
	context.AfterFunc(ctx, release)
}

func (bridge *Bridge) Report() *Report { return bridge.report }

func (bridge *Bridge) fail(code int, detail string) {
	bridge.mu.Lock()
	defer bridge.mu.Unlock()
	if bridge.failure == 0 && bridge.ctx.Err() == nil {
		bridge.failure, bridge.state = code, Failed
		bridge.report.fail(code, detail)
	}
}

func (bridge *Bridge) run(open Opener) {
	defer close(bridge.done)
	defer func() {
		bridge.cancel()
		bridge.endpoint.Close()
		bridge.mu.Lock()
		cleanup := bridge.cleanup
		bridge.cleanup = nil
		bridge.mu.Unlock()
		for index := len(cleanup) - 1; index >= 0; index-- {
			cleanup[index]()
		}
		bridge.mu.Lock()
		defer bridge.mu.Unlock()
		for len(bridge.incoming) > 0 {
			clear(<-bridge.incoming)
		}
		if bridge.failure == 0 {
			bridge.state = Stopped
			bridge.report.stopped()
		}
	}()
	session, err := open(bridge.ctx)
	if err != nil || session == nil {
		if session != nil {
			session.Close()
		}
		code, detail := StartupFailed, ""
		if errors.Is(err, ErrUnderlay) {
			code = UnderlayDenied
		} else if reason, text, ok := reasonOf(err); ok {
			code, detail = reason, text
		}
		bridge.fail(code, detail)
		return
	}
	defer session.Close()
	if bridge.ctx.Err() != nil {
		return
	}
	engine, err := packet.Start(bridge.ctx, bridge.endpoint, session)
	if err != nil {
		bridge.fail(StartupFailed, "PACKET_ENGINE")
		return
	}
	joined, ok := engine.(interface{ Wait() })
	if !ok {
		engine.Close()
		bridge.fail(StartupFailed, "PACKET_ENGINE")
		return
	}
	defer func() {
		engine.Close()
		joined.Wait()
	}()
	bridge.mu.Lock()
	bridge.session = session
	if bridge.ctx.Err() == nil && !session.Failed() {
		bridge.state = Ready
		bridge.report.stage("routes")
	}
	bridge.mu.Unlock()
	ticker := time.NewTicker(10 * time.Millisecond)
	defer ticker.Stop()
	for {
		if session.Failed() {
			bridge.fail(TransportFailed, terminal(session))
			return
		}
		select {
		case <-bridge.ctx.Done():
			return
		case <-ticker.C:
		case data := <-bridge.incoming:
			incoming := stack.NewPacketBuffer(stack.PacketBufferOptions{Payload: buffer.MakeWithData(data)})
			bridge.endpoint.InjectInbound(header.IPv4ProtocolNumber, incoming)
			incoming.DecRef()
		}
	}
}

func (bridge *Bridge) Status() (int, int) {
	bridge.mu.Lock()
	defer bridge.mu.Unlock()
	return bridge.state, bridge.failure
}

func (bridge *Bridge) Write(data []byte, family int) int {
	if len(data) == 0 || len(data) > MTU {
		return Invalid
	}
	if family == 6 && data[0]>>4 == 6 && len(data) >= 40 {
		return Unsupported
	}
	if family != 4 || data[0]>>4 != 4 || len(data) < 20 {
		return Invalid
	}
	headerSize := int(data[0]&15) * 4
	if headerSize < 20 || headerSize > len(data) || int(binary.BigEndian.Uint16(data[2:4])) != len(data) {
		return Invalid
	}
	bridge.mu.Lock()
	defer bridge.mu.Unlock()
	if bridge.failure != 0 {
		return bridge.failure
	}
	if bridge.ctx.Err() != nil {
		return Closed
	}
	select {
	case bridge.incoming <- append([]byte(nil), data...):
		return OK
	default:
		return Full
	}
}

func (bridge *Bridge) Read(wait time.Duration) ([]byte, int, int) {
	if wait <= 0 || wait > time.Second {
		return nil, 0, Invalid
	}
	ctx, cancel := context.WithTimeout(bridge.ctx, wait)
	defer cancel()
	outgoing := bridge.endpoint.ReadContext(ctx)
	if outgoing != nil {
		defer outgoing.DecRef()
		if bridge.ctx.Err() == nil {
			view := outgoing.ToView()
			defer view.Release()
			data := append([]byte(nil), view.AsSlice()...)
			if len(data) == 0 || len(data) > MTU || data[0]>>4 != 4 {
				return nil, 0, Invalid
			}
			return data, 4, OK
		}
	}
	_, failure := bridge.Status()
	if failure != 0 {
		return nil, 0, failure
	}
	if bridge.ctx.Err() != nil {
		return nil, 0, Closed
	}
	return nil, 0, Timeout
}

func (bridge *Bridge) CommitStart() int {
	bridge.mu.Lock()
	defer bridge.mu.Unlock()
	if bridge.failure != 0 {
		return bridge.failure
	}
	if bridge.ctx.Err() != nil {
		return Closed
	}
	if bridge.session != nil && bridge.session.Failed() {
		bridge.failure, bridge.state = TransportFailed, Failed
		bridge.report.fail(TransportFailed, terminal(bridge.session))
		return TransportFailed
	}
	if bridge.state != Ready || bridge.committed {
		return Invalid
	}
	bridge.committed = true
	bridge.report.stage("on")
	return OK
}

// terminal names why a session ended, in the words of the session diagnostics.
func terminal(session *wholedevice.Session) string {
	reason, _ := session.Snapshot()["terminal_reason"].(string)
	return reason
}

func (bridge *Bridge) Cancel() {
	bridge.mu.Lock()
	defer bridge.mu.Unlock()
	if bridge.failure == 0 && bridge.ctx.Err() == nil && bridge.session != nil && bridge.session.Failed() {
		bridge.failure, bridge.state = TransportFailed, Failed
		bridge.report.fail(TransportFailed, terminal(bridge.session))
	}
	bridge.cancel()
}
func (bridge *Bridge) Stop() { bridge.Cancel(); <-bridge.done }
