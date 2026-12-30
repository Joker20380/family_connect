package wholedevice

import (
	"bytes"
	"context"
	"encoding/binary"
	"encoding/json"
	"errors"
	"io"
	"net"
	"sync"
	"sync/atomic"
	"time"

	"github.com/Joker20380/family_connect/carrier/bootstrap"
	"github.com/Joker20380/family_connect/carrier/familysession"
	"github.com/Joker20380/family_connect/carrier/meeting"
	"github.com/Joker20380/family_connect/carrier/mtslink"
	"github.com/Joker20380/family_connect/carrier/roombroker"
	"github.com/Joker20380/family_connect/carrier/sessiondiag"
	"github.com/Joker20380/family_connect/carrier/sessionprofile"
	"github.com/Joker20380/family_connect/carrier/sessiontrace"
	"github.com/Joker20380/family_connect/carrier/startupdiag"
	"github.com/Joker20380/family_connect/carrier/tcpforward"
	"github.com/Joker20380/family_connect/carrier/telemost"
	"github.com/Joker20380/family_connect/carrier/underlay"
)

var ErrClosed = errors.New("restricted session unavailable")

type Stream interface {
	io.ReadWriteCloser
	CloseWrite() error
	Reset() error
}

type DataPlane interface {
	Open(context.Context, string, uint16) (Stream, error)
	QueryDNS(context.Context, []byte) ([]byte, error)
	Close() error
	Wait() error
}

type muxPlane struct{ *tcpforward.Mux }

func (plane muxPlane) Open(ctx context.Context, host string, port uint16) (Stream, error) {
	return plane.OpenTCP(ctx, tcpforward.OpenRequest{Host: host, Port: int(port)})
}

type Counters struct {
	TCP         atomic.Uint64
	DNS         atomic.Uint64
	UDPDenied   atomic.Uint64
	IPv6Denied  atomic.Uint64
	LimitDenied atomic.Uint64
	Active      atomic.Int64
	Peak        atomic.Int64
	TCPActive   atomic.Int64
	TCPPeak     atomic.Int64
}

type Session struct {
	ctx          context.Context
	cancel       context.CancelFunc
	plane        DataPlane
	closeCarrier func()
	mu           sync.Mutex
	closed       bool
	workers      sync.WaitGroup
	maintenance  sync.WaitGroup
	closeOnce    sync.Once
	tcpSlots     chan struct{}
	dnsSlots     chan struct{}
	serviceSlots chan struct{}
	metrics      func() map[string]any
	diagnostic   func() sessiondiag.Report
	terminal     string
	fell         bool          // it has ended while nobody here wanted it to
	watched      chan struct{} // closed when the end of a session on one of two ways is remembered
	credentials  *roombroker.SessionMaintenance
	meetings     *roombroker.Meetings
	Counters     Counters
}

func Attach(parent context.Context, plane DataPlane, closeCarrier func()) *Session {
	ctx, cancel := context.WithCancel(parent)
	session := &Session{ctx: ctx, cancel: cancel, plane: plane, closeCarrier: closeCarrier,
		tcpSlots: make(chan struct{}, tcpforward.MuxMaxStreams+tcpforward.MuxMaxPendingOpens), dnsSlots: make(chan struct{}, 16), serviceSlots: make(chan struct{}, 4)}
	go func() {
		reason := sessiondiag.Reason(plane.Wait())
		session.mu.Lock()
		session.terminal, session.fell = reason, !session.closed && parent.Err() == nil
		session.mu.Unlock()
		cancel()
	}()
	return session
}

func (session *Session) Failed() bool { return session.ctx.Err() != nil }

// cutOff reports whether the session has ended because the other end was not
// heard any more, and not because either of them wanted it.
func (session *Session) cutOff() bool {
	session.mu.Lock()
	fell := session.fell
	session.mu.Unlock()
	if !fell || session.diagnostic == nil {
		return false
	}
	end := session.diagnostic().ReliableTerminal
	return end == "recovery_exhausted" || end == "carrier_closed"
}

// Meetings is where the gateway waits for this device from now on, or nothing.
// It takes the place of what the device knew before.
func (session *Session) Meetings() *roombroker.Meetings { return session.meetings }

func (session *Session) Close() {
	session.stop()
	session.maintenance.Wait()
}

func (session *Session) stop() {
	session.closeOnce.Do(func() {
		sessiontrace.From(session.ctx).Add("LOCAL_CLOSE", "STARTED", "NONE")
		session.mu.Lock()
		session.closed = true
		session.cancel()
		session.mu.Unlock()
		session.plane.Close()
		if session.closeCarrier != nil {
			session.closeCarrier()
		}
		session.workers.Wait()
	})
}

func (session *Session) Allow(protocol, host string, port uint16) bool {
	if session.Failed() {
		return false
	}
	ip := net.ParseIP(host)
	if ip == nil || ip.To4() == nil {
		session.Counters.IPv6Denied.Add(1)
		return false
	}
	if protocol == "tcp" {
		return true
	}
	if protocol == "udp" && port == 53 {
		return true
	}
	session.Counters.UDPDenied.Add(1)
	return false
}

func (session *Session) admitFlow(slots chan struct{}) bool {
	session.mu.Lock()
	defer session.mu.Unlock()
	if session.closed || session.Failed() {
		return false
	}
	select {
	case slots <- struct{}{}:
	default:
		session.Counters.LimitDenied.Add(1)
		return false
	}
	session.workers.Add(1)
	active := session.Counters.Active.Add(1)
	for peak := session.Counters.Peak.Load(); active > peak; peak = session.Counters.Peak.Load() {
		if session.Counters.Peak.CompareAndSwap(peak, active) {
			break
		}
	}
	return true
}

func (session *Session) releaseFlow(slots chan struct{}) {
	session.Counters.Active.Add(-1)
	<-slots
	session.workers.Done()
}

func (session *Session) Handle(connection net.Conn, protocol, host string, port uint16) {
	defer connection.Close()
	if !session.Allow(protocol, host, port) {
		return
	}
	slots := session.tcpSlots
	if protocol == "udp" || port == 53 {
		slots = session.dnsSlots
	}
	if !session.admitFlow(slots) {
		return
	}
	defer session.releaseFlow(slots)
	ctx, cancel := context.WithCancel(session.ctx)
	defer cancel()
	stop := context.AfterFunc(ctx, func() { connection.Close() })
	defer stop()
	if protocol == "udp" || port == 53 {
		bounded, finish := context.WithTimeout(ctx, 10*time.Second)
		defer finish()
		closeDNS := context.AfterFunc(bounded, func() { connection.Close() })
		defer closeDNS()
		buffer := make([]byte, 4097)
		for {
			var count int
			var err error
			if protocol == "tcp" {
				var prefix [2]byte
				if _, err = io.ReadFull(connection, prefix[:]); err != nil {
					return
				}
				count = int(binary.BigEndian.Uint16(prefix[:]))
				if count < 12 || count > 4096 {
					return
				}
				_, err = io.ReadFull(connection, buffer[:count])
			} else {
				count, err = connection.Read(buffer)
			}
			if err != nil || count < 12 || count > 4096 {
				return
			}
			session.Counters.DNS.Add(1)
			answer, err := session.plane.QueryDNS(bounded, buffer[:count])
			if err != nil {
				return
			}
			if protocol == "tcp" {
				framed := make([]byte, 2+len(answer))
				binary.BigEndian.PutUint16(framed, uint16(len(answer)))
				copy(framed[2:], answer)
				answer = framed
			}
			if _, err = io.Copy(connection, bytes.NewReader(answer)); err != nil {
				return
			}
		}
	}
	stream, err := session.plane.Open(ctx, host, port)
	if err != nil {
		return
	}
	defer stream.Close()
	closeStream := context.AfterFunc(ctx, func() { stream.Reset() })
	defer closeStream()
	session.Counters.TCP.Add(1)
	tcpActive := session.Counters.TCPActive.Add(1)
	defer session.Counters.TCPActive.Add(-1)
	for peak := session.Counters.TCPPeak.Load(); tcpActive > peak; peak = session.Counters.TCPPeak.Load() {
		if session.Counters.TCPPeak.CompareAndSwap(peak, tcpActive) {
			break
		}
	}
	done := make(chan error, 1)
	go func() {
		_, err := io.CopyBuffer(stream, connection, make([]byte, 16<<10))
		if err == nil {
			err = stream.CloseWrite()
		}
		if err != nil {
			cancel()
		}
		done <- err
	}()
	_, err = io.CopyBuffer(connection, stream, make([]byte, 16<<10))
	if err == nil {
		if half, ok := connection.(interface{ CloseWrite() error }); ok {
			half.CloseWrite()
		} else {
			cancel()
		}
	} else {
		cancel()
	}
	select {
	case <-done:
	case <-ctx.Done():
		connection.Close()
		stream.Reset()
		<-done
	}
}

func profile(path, cachePath string) ([]byte, *bootstrap.Cache, error) {
	raw, err := roombroker.LoadCredentials(path)
	if err != nil {
		return nil, nil, err
	}
	var credentials familysession.Credentials
	if json.Unmarshal(raw, &credentials) != nil {
		clear(raw)
		return nil, nil, ErrClosed
	}
	return raw, &bootstrap.Cache{Path: cachePath, Family: credentials.Family, Gateway: credentials.Gateway}, nil
}

func Refresh(ctx context.Context, path, cachePath, control string, network *underlay.Network) error {
	if network == nil {
		return ErrClosed
	}
	raw, cache, err := profile(path, cachePath)
	if err != nil {
		return err
	}
	defer clear(raw)
	client, err := roombroker.NewClient(control, raw, network)
	if err != nil {
		return err
	}
	directory, err := client.BootstrapDirectory(ctx)
	if err != nil {
		return err
	}
	return cache.Store(directory, time.Now())
}

func Open(ctx context.Context, path, cachePath string, network *underlay.Network, event func(string)) (*Session, error) {
	if network == nil || event == nil {
		return nil, ErrClosed
	}
	raw, _, err := profile(path, cachePath)
	if err != nil {
		return nil, err
	}
	defer clear(raw)
	client, err := roombroker.NewClient("https://127.0.0.1:1", raw, network)
	if err != nil {
		return nil, err
	}
	probe, cancel := context.WithTimeout(ctx, 2*time.Second)
	_, err = client.BootstrapDirectory(probe)
	cancel()
	if err != roombroker.Code("control_unavailable") {
		return nil, ErrClosed
	}
	event("bootstrap_normal_control_unavailable")
	return OpenCached(ctx, path, cachePath, network, event)
}

func OpenCached(ctx context.Context, path, cachePath string, network *underlay.Network, event func(string)) (*Session, error) {
	if network == nil || event == nil {
		return nil, ErrClosed
	}
	raw, cache, err := profile(path, cachePath)
	if err != nil {
		startupdiag.Failure(ctx, "PROFILE", err)
		return nil, err
	}
	defer clear(raw)
	directory, err := cache.Load(time.Now())
	if err != nil {
		startupdiag.Failure(ctx, "DIRECTORY", err)
		return nil, err
	}
	return openDirectory(ctx, raw, directory, network, event)
}

func OpenProvisioned(ctx context.Context, raw, directoryRaw []byte, network *underlay.Network, event func(string)) (*Session, error) {
	return openProvisioned(ctx, raw, directoryRaw, network, event, nil)
}

// OpenProvisionedThrough is for a device that keeps what Meetings of a session
// returns, for its next session with the same gateway. It goes there if Telemost
// does not lead to the gateway. In the beginning there are no meetings.
func OpenProvisionedThrough(ctx context.Context, raw, directoryRaw []byte, meetings *roombroker.Meetings, network *underlay.Network, event func(string)) (*Session, error) {
	return openProvisioned(roombroker.WithMeetings(ctx), raw, directoryRaw, network, event, &PacketTransport{Meetings: meetings})
}

func OpenProvisionedWithTransport(ctx context.Context, raw, directoryRaw []byte, network *underlay.Network, event func(string), transport PacketTransport) (*Session, error) {
	if transport.Seed == nil || transport.Dedicated == nil {
		return nil, ErrClosed
	}
	if transport.Meeting != nil {
		ctx = roombroker.WithMeetings(ctx)
	}
	return openProvisioned(ctx, raw, directoryRaw, network, event, &transport)
}

func openProvisioned(ctx context.Context, raw, directoryRaw []byte, network *underlay.Network, event func(string), transport *PacketTransport) (*Session, error) {
	if network == nil || event == nil {
		return nil, ErrClosed
	}
	var credentials familysession.Credentials
	if json.Unmarshal(raw, &credentials) != nil {
		startupdiag.Failure(ctx, "PROFILE", ErrClosed)
		return nil, ErrClosed
	}
	directory, err := bootstrap.ParseDirectory(directoryRaw, credentials.Family, credentials.Gateway, time.Now())
	if err != nil {
		startupdiag.Failure(ctx, "DIRECTORY", err)
		return nil, err
	}
	if transport != nil && transport.Meetings != nil && transport.Meeting == nil {
		transport.Meeting = meeting.Door(mtslink.Config{Media: mtslink.Media{Stream: !transport.Meetings.UDP}, Underlay: network}, credentials.Family, credentials.Gateway, false)
	}
	return openDirectoryWithTransport(ctx, raw, directory, network, event, transport)
}

func openDirectory(ctx context.Context, raw []byte, directory bootstrap.Directory, network *underlay.Network, event func(string)) (*Session, error) {
	return openDirectoryWithTransport(ctx, raw, directory, network, event, nil)
}

func openDirectoryWithTransport(ctx context.Context, raw []byte, directory bootstrap.Directory, network *underlay.Network, event func(string), transport *PacketTransport) (*Session, error) {
	event("bootstrap_cache_loaded")
	usual := &rooms{raw: raw, directory: directory, network: network, transport: transport}
	if transport == nil || transport.Meetings == nil {
		return alone(ctx, usual, event)
	}
	second := &visits{raw: raw, meetings: *transport.Meetings, join: transport.Meeting, network: network}
	return race(ctx, usual, second, transport.Meetings.First, event)
}

func openDedicated(ctx context.Context, raw []byte, descriptor roombroker.Descriptor, network *underlay.Network, event func(string), transport *PacketTransport) (*Session, error) {
	trace := sessiontrace.From(ctx)
	if trace == nil {
		trace = sessiontrace.New(descriptor.SetupID, nil)
		sessiontrace.Publish(ctx, trace)
		trace.Add("DESCRIPTOR", "ISSUED", "NONE")
	}
	ctx = sessiontrace.With(ctx, trace)
	sessiontrace.StartDiagnosticControl(ctx, trace, "client")
	trace.Add("GATEWAY_JOIN", "STARTED", "NONE")
	connect, finish := context.WithTimeout(ctx, dedicatedJoin)
	defer finish()
	var carrier roombroker.GatewayCarrier
	var err error
	if transport == nil || transport.Dedicated == nil {
		carrier, err = connectTelemost(ctx, connect, descriptor, network)
	} else {
		carrier, err = transport.Dedicated(ctx, connect, descriptor.Room())
	}
	if err != nil || carrier == nil {
		if carrier != nil {
			carrier.Close()
		}
		if err == nil {
			err = ErrClosed
		}
		startupdiag.Failure(ctx, "DEDICATED_CONNECT", err)
		trace.Add("GATEWAY_JOIN", "FAILED", "RECOVERY_JOIN_FAILED")
		return nil, err
	}
	success := false
	defer func() {
		if !success {
			carrier.Close()
		}
	}()
	trace.Add("GATEWAY_JOIN", "ESTABLISHED", "NONE")
	stopHandshake := context.AfterFunc(connect, func() { carrier.Close() })
	defer stopHandshake()
	trace.Add("FAMILY_TLS", "STARTED", "NONE")
	profile := sessionprofile.From(ctx)
	secured, err := roombroker.OpenSession(profile.LocalWrite(ctx), carrier, descriptor.Room(), raw, false, true, profile.Reliable())
	if err != nil {
		startupdiag.Failure(ctx, "DEDICATED_AUTH", err)
		trace.Add("FAMILY_TLS", "FAILED", "FAMILY_TLS_ERROR")
		return nil, err
	}
	trace.Add("FAMILY_TLS", "ESTABLISHED", "NONE")
	defer func() {
		if !success {
			secured.Close()
		}
	}()
	if err = roombroker.BindClient(connect, secured, descriptor, raw); err != nil {
		startupdiag.Failure(ctx, "DEDICATED_BIND", err)
		trace.Add("GATEWAY_SESSION", "FAILED", "GATEWAY_CLOSE")
		return nil, err
	}
	mux, err := tcpforward.NewMux(ctx, secured, false, tcpforward.MuxConfig{MaxStreams: roombroker.DedicatedMaxStreams, WaitForSlot: true, Lifecycle: true})
	if err != nil {
		startupdiag.Failure(ctx, "DEDICATED_MUX", err)
		trace.Add("GATEWAY_SESSION", "FAILED", "UNKNOWN_INTERNAL")
		return nil, err
	}
	event("dedicated_data_ready")
	trace.Add("GATEWAY_SESSION", "ESTABLISHED", "NONE")
	success = true
	stopSample := sessiondiag.Sample(ctx, trace, func() (uint64, uint64) { stats := carrier.Stats(); return stats.BytesSent, stats.BytesReceived },
		func() *sessiontrace.Delivery {
			return sessiondiag.Delivery(secured.ReliabilityStats(), carrier.Stats())
		})
	session := Attach(ctx, muxPlane{mux}, func() {
		trace.Add("LOCAL_CLOSE", "STARTED", "NONE")
		stopSample()
		secured.Close()
		carrier.Close()
		trace.Add("CLEANUP", "COMPLETED", "NONE")
	})
	session.meetings = descriptor.Meetings
	session.startMaintenance(secured, mux, descriptor.SetupID)
	session.diagnostic = func() sessiondiag.Report {
		failure, failedAt := mux.Terminal()
		report := sessiondiag.Capture(descriptor.SetupID, failure, failedAt, secured.ReliabilityStats(), carrier.Stats(), mux.Stats())
		snapshot := trace.Snapshot()
		report.Trace = &snapshot
		report.SpeedProfile = profile.Name()
		return report
	}
	session.metrics = func() map[string]any {
		reliable, media := secured.ReliabilityStats(), carrier.Stats()
		rooms, entered := roombroker.Rooms(carrier)
		return map[string]any{"carrier_rooms": rooms, "carrier_rooms_entered": entered, "carrier_packets": descriptor.Packets != nil,
			"reliable_buffered": reliable.BufferedBytes, "reliable_peak": reliable.MaxBufferedBytes,
			"reliable_send_depth": reliable.SendDepth, "carrier_send_queue": media.SendQueueDepth,
			"carrier_receive_queue": media.ReceiveQueueDepth}
	}
	return session, nil
}

func connectTelemost(ctx, ready context.Context, descriptor roombroker.Descriptor, network *underlay.Network) (roombroker.GatewayCarrier, error) {
	var sessions []roombroker.Joining
	for _, room := range descriptor.Room().Each() {
		config := room.Telemost()
		config.Underlay = network
		session, err := telemost.NewOwned(ctx, config)
		if err != nil {
			for _, session := range sessions {
				session.Close()
			}
			startupdiag.Failure(ctx, "DEDICATED_CREATE", err)
			return nil, err
		}
		sessions = append(sessions, session)
	}
	return roombroker.Enter(ready, dedicatedJoin, roomsGrace, sessions...)
}

func (session *Session) Snapshot() map[string]any {
	stats := map[string]any{"tcp": session.Counters.TCP.Load(), "dns": session.Counters.DNS.Load(),
		"udp_denied": session.Counters.UDPDenied.Load(), "ipv6_denied": session.Counters.IPv6Denied.Load(),
		"limit_denied": session.Counters.LimitDenied.Load(), "active": session.Counters.Active.Load(), "peak": session.Counters.Peak.Load(), "failed": session.Failed()}
	stats["tcp_active"], stats["tcp_peak"] = session.Counters.TCPActive.Load(), session.Counters.TCPPeak.Load()
	session.mu.Lock()
	stats["terminal_reason"] = session.terminal
	session.mu.Unlock()
	if session.diagnostic != nil {
		stats["diagnostic"] = session.diagnostic()
	}
	if session.metrics != nil {
		stats["resources"] = session.metrics()
	}
	if plane, ok := session.plane.(muxPlane); ok {
		stats["mux"] = plane.Stats()
	}
	return stats
}
