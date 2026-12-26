package telemost

import (
	"context"
	"fmt"
	mathrand "math/rand"
	"os"
	"sync"
	"testing"
	"time"

	"github.com/Joker20380/family_connect/carrier/sessiontrace"
	"github.com/pion/interceptor"
	"github.com/pion/rtp"
	"github.com/pion/rtp/codecs"
	"github.com/pion/webrtc/v4"
)

// mediaPath describes one publisher-to-subscriber direction of the Telemost
// media server the way the recorded runs of 27 September and 20 October show it:
//
//   - the latest frame is forwarded only once the publisher's next frame
//     arrives, so the end of every burst waits;
//   - packets leave towards the subscriber at about twice the average rate of
//     the publisher, between a floor and a ceiling;
//   - a key frame discards the frames still queued for the subscriber when that
//     queue is long, and the sequence numbers of those packets stay missing.
//
// Like any service that passes video on, it shows a subscriber nothing before
// the first key frame after its coming. No record tells that of Telemost.
type mediaPath struct {
	uplink, downlink time.Duration
	floor, ceiling   float64       // bytes per second
	patience         time.Duration // longest queue that survives a key frame
	loss             float64       // share of packets lost on the way to the subscriber
	repair           time.Duration // when a lost packet is sent again, zero for never
}

const (
	megabit      = 1e6 / 8
	pacingFactor = 2
	pacingWindow = 2 * time.Second
)

// steadyPath is a warmed-up conference, slowPath the first seconds of a load.
var (
	steadyPath = mediaPath{uplink: 38 * time.Millisecond, downlink: 38 * time.Millisecond, floor: .3 * megabit, ceiling: 6 * megabit, patience: 330 * time.Millisecond}
	slowPath   = mediaPath{uplink: 38 * time.Millisecond, downlink: 38 * time.Millisecond, floor: .3 * megabit, ceiling: 1.07 * megabit, patience: 330 * time.Millisecond}
)

// mediaServer replaces the network only. The writer loop, Pion packetizer,
// reorder buffer, frame assembly and everything above them are the real ones.
type mediaServer struct {
	mediaPath

	mu        sync.Mutex
	held      []*rtp.Packet
	queue     []mediaDeparture
	busyUntil time.Time
	arrived   []mediaVolume
	volume    int
	changed   chan struct{}
	discarded int
	keyframes []time.Time
	joined    bool // the subscriber is there
	shown     bool // and has got a key frame since

	ingress  chan mediaArrival
	packets  chan []byte
	done     <-chan struct{}
	deadline time.Time
	seen     func(*rtp.Packet) // what the service itself can read
}

type mediaArrival struct {
	at     time.Time
	packet *rtp.Packet
}

type mediaVolume struct {
	at    time.Time
	bytes int
}

type mediaDeparture struct {
	start, arrival time.Time
	raw            []byte
}

func newMediaServer(ctx context.Context, path mediaPath) *mediaServer {
	server := &mediaServer{mediaPath: path, changed: make(chan struct{}, 1),
		ingress: make(chan mediaArrival, 8192), packets: make(chan []byte, 8192), done: ctx.Done()}
	go server.accept()
	go server.depart()
	return server
}

func (server *mediaServer) String() string {
	server.mu.Lock()
	defer server.mu.Unlock()
	return fmt.Sprintf("%d key frames, %d packets discarded", len(server.keyframes), server.discarded)
}

func waitUntil(done <-chan struct{}, at time.Time) bool {
	timer := time.NewTimer(time.Until(at))
	defer timer.Stop()
	select {
	case <-timer.C:
		return true
	case <-done:
		return false
	}
}

func (server *mediaServer) join() {
	server.mu.Lock()
	defer server.mu.Unlock()
	server.joined, server.shown = true, false
}

func (server *mediaServer) accept() {
	for {
		select {
		case <-server.done:
			return
		case arrival := <-server.ingress:
			if !waitUntil(server.done, arrival.at) {
				return
			}
			server.receive(arrival.packet)
		}
	}
}

func (server *mediaServer) receive(packet *rtp.Packet) {
	server.mu.Lock()
	defer server.mu.Unlock()
	now := time.Now()
	if startsKeyframe(packet) {
		server.keyframes = append(server.keyframes, now)
		if server.busyUntil.Sub(now) > server.patience {
			kept := server.queue[:0]
			for _, departure := range server.queue {
				if departure.start.After(now) {
					server.discarded++
					continue
				}
				kept = append(kept, departure)
			}
			server.queue, server.busyUntil = kept, now
		}
	}
	server.arrived = append(server.arrived, mediaVolume{now, packet.MarshalSize()})
	server.volume += packet.MarshalSize()
	for now.Sub(server.arrived[0].at) > pacingWindow {
		server.volume -= server.arrived[0].bytes
		server.arrived = server.arrived[1:]
	}
	if len(server.held) > 0 && server.held[0].Timestamp != packet.Timestamp {
		server.shown = server.shown || server.joined && startsKeyframe(server.held[0])
		for _, held := range server.held {
			if server.shown {
				server.schedule(held, now)
			}
		}
		server.held = server.held[:0]
	}
	server.held = append(server.held, packet)
}

func startsKeyframe(packet *rtp.Packet) bool {
	var descriptor codecs.VP8Packet
	payload, err := descriptor.Unmarshal(packet.Payload)
	return err == nil && descriptor.S == 1 && len(payload) > 0 && payload[0]&1 == 0
}

func (server *mediaServer) schedule(packet *rtp.Packet, now time.Time) {
	raw, err := packet.Marshal()
	if err != nil {
		return
	}
	if mathrand.Float64() < server.loss {
		if server.repair > 0 {
			time.AfterFunc(server.repair, func() {
				server.mu.Lock()
				defer server.mu.Unlock()
				server.enqueue(raw, time.Now())
			})
		}
		return
	}
	server.enqueue(raw, now)
}

func (server *mediaServer) enqueue(raw []byte, now time.Time) {
	start := now
	if server.busyUntil.After(start) {
		start = server.busyUntil
	}
	rate := min(server.ceiling, max(server.floor, pacingFactor*float64(server.volume)/pacingWindow.Seconds()))
	finish := start.Add(time.Duration(float64(len(raw)) / rate * float64(time.Second)))
	server.busyUntil = finish
	server.queue = append(server.queue, mediaDeparture{start: start, arrival: finish.Add(server.downlink), raw: raw})
	select {
	case server.changed <- struct{}{}:
	default:
	}
}

func (server *mediaServer) depart() {
	for {
		server.mu.Lock()
		var next time.Time
		var ready [][]byte
		now := time.Now()
		for len(server.queue) > 0 && !server.queue[0].arrival.After(now) {
			ready = append(ready, server.queue[0].raw)
			server.queue = server.queue[1:]
		}
		if len(server.queue) > 0 {
			next = server.queue[0].arrival
		}
		server.mu.Unlock()
		for _, raw := range ready {
			select {
			case server.packets <- raw:
			case <-server.done:
				return
			}
		}
		if len(ready) > 0 {
			continue
		}
		if next.IsZero() {
			select {
			case <-server.changed:
			case <-server.done:
				return
			}
			continue
		}
		if !waitUntil(server.done, next) {
			return
		}
	}
}

func (server *mediaServer) WriteRTP(header *rtp.Header, payload []byte) (int, error) {
	packet := (&rtp.Packet{Header: *header, Payload: payload}).Clone()
	if server.seen != nil {
		server.seen(packet)
	}
	select {
	case server.ingress <- mediaArrival{time.Now().Add(server.uplink), packet}:
		return header.MarshalSize() + len(payload), nil
	case <-server.done:
		return 0, ErrClosed
	}
}

// Read and SetReadDeadline are the subscriber side used by readVP8Track.
func (server *mediaServer) SetReadDeadline(deadline time.Time) error {
	server.deadline = deadline
	return nil
}

func (server *mediaServer) Read(buffer []byte) (int, interceptor.Attributes, error) {
	var expired <-chan time.Time
	if !server.deadline.IsZero() {
		timer := time.NewTimer(time.Until(server.deadline))
		defer timer.Stop()
		expired = timer.C
	}
	select {
	case raw := <-server.packets:
		return copy(buffer, raw), nil, nil
	case <-expired:
		return 0, nil, os.ErrDeadlineExceeded
	case <-server.done:
		return 0, nil, context.Canceled
	}
}

// mediaPair connects two real sessions through two modelled directions. The
// second side joins later, so that the two keepalive timers are not in phase.
func mediaPair(test testing.TB, ctx context.Context, path mediaPath, phase time.Duration) (*Session, *Session, *mediaServer, *mediaServer) {
	test.Helper()
	return mediaPairOf(test, ctx, path, phase, [2]Config{}, [2]func(*rtp.Packet){})
}

// mediaPairOf connects two sessions that may differ. The service reads every
// packet of a session with the function of the same index.
func mediaPairOf(test testing.TB, ctx context.Context, path mediaPath, phase time.Duration, configs [2]Config, seen [2]func(*rtp.Packet)) (*Session, *Session, *mediaServer, *mediaServer) {
	test.Helper()
	sessions, servers, enter := mediaRoom(test, ctx, path, configs, seen)
	enter(0)
	time.Sleep(phase)
	enter(1)
	return sessions[0], sessions[1], servers[0], servers[1]
}

// mediaRoom prepares two sessions and the two directions between them. Each is
// in the room once it has entered.
func mediaRoom(test testing.TB, ctx context.Context, path mediaPath, configs [2]Config, seen [2]func(*rtp.Packet)) (sessions [2]*Session, servers [2]*mediaServer, enter func(int)) {
	test.Helper()
	for index, config := range configs {
		config.RoomURL = "local-test"
		session, err := New(ctx, config)
		if err != nil {
			test.Fatal(err)
		}
		test.Cleanup(func() { session.Close() })
		track, err := session.newTrack()
		if err != nil {
			test.Fatal(err)
		}
		server := newMediaServer(ctx, path)
		server.seen = seen[index]
		boundary, _ := (&boundaryFactory{trace: sessiontrace.New("", nil), writes: &session.rtpWrites}).NewInterceptor("")
		writer := boundary.BindLocalStream(&interceptor.StreamInfo{MimeType: webrtc.MimeTypeVP8}, interceptor.RTPWriterFunc(func(header *rtp.Header, payload []byte, _ interceptor.Attributes) (int, error) {
			return server.WriteRTP(header, payload)
		}))
		if _, err := track.Bind(lossTrackContext{writer: lossTrackWriter{writer}}); err != nil {
			test.Fatal(err)
		}
		sessions[index], servers[index] = session, server
	}
	return sessions, servers, func(index int) {
		session, incoming := sessions[index], servers[1-index]
		incoming.join()
		read := session.readVP8Track
		if session.mode == ModePackets {
			read = session.readPackets
		}
		session.startWorker(func() { read(incoming) })
		session.startWorker(session.writerLoop)
		session.pubReady.Store(true)
		session.subReady.Store(true)
		session.maybeConnected()
	}
}
