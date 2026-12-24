package tcpforward

import (
	"bytes"
	"context"
	"encoding/binary"
	"errors"
	"io"
	"math/rand/v2"
	"net"
	"sync"
	"testing"
	"testing/synctest"
	"time"

	"github.com/Joker20380/family_connect/carrier/familysession"
	"github.com/Joker20380/family_connect/carrier/reliablestream"
)

// farEnd is one end of a link without a speed limit on which everything takes
// the same time to arrive.
type farEnd struct {
	delay  time.Duration
	out    chan<- farMessage
	in     <-chan farMessage
	closed chan struct{}
	once   *sync.Once
}

type farMessage struct {
	due  time.Time
	data []byte
}

func farPair(delay time.Duration) (*farEnd, *farEnd) {
	closed, once := make(chan struct{}), &sync.Once{}
	there, back := make(chan farMessage, 1<<12), make(chan farMessage, 1<<12)
	return &farEnd{delay, there, back, closed, once}, &farEnd{delay, back, there, closed, once}
}

func (end *farEnd) SendContext(ctx context.Context, data []byte) error {
	select {
	case end.out <- farMessage{time.Now().Add(end.delay), bytes.Clone(data)}:
		return nil
	case <-end.closed:
		return net.ErrClosed
	case <-ctx.Done():
		return ctx.Err()
	}
}

func (end *farEnd) Recv(ctx context.Context) ([]byte, error) {
	select {
	case message := <-end.in:
		time.Sleep(time.Until(message.due))
		return message.data, nil
	case <-end.closed:
		return nil, net.ErrClosed
	case <-ctx.Done():
		return nil, ctx.Err()
	}
}

func (end *farEnd) Close() error {
	end.once.Do(func() { close(end.closed) })
	return nil
}

// target stands for the socket of the gateway to a site.
type target struct{ net.Conn }

func (target) CloseWrite() error { return nil }

// farMuxes connects two ends whose sites are played by serve.
func farMuxes(test *testing.T, window int, serve func(net.Conn)) (*Mux, *Mux) {
	left, right := farPair(100 * time.Millisecond)
	ctx := context.Background()
	client := newMuxWindow(ctx, left, false, MuxConfig{MaxStreams: MuxMaxStreams, Lifecycle: true}, window)
	server := newMuxWindow(ctx, right, true, MuxConfig{MaxStreams: MuxMaxStreams, Lifecycle: true, Policy: Policy{TestOnlyLoopbackPort: 1}}, window)
	server.dial = func(context.Context, string, string) (socket, error) {
		near, far := net.Pipe()
		go serve(far)
		return target{near}, nil
	}
	test.Cleanup(func() {
		client.Close()
		server.Close()
	})
	return client, server
}

func (mux *Mux) windows() (sum, least, most int) {
	mux.mu.Lock()
	defer mux.mu.Unlock()
	least = 1 << 30
	for _, stream := range mux.streams {
		sum, least, most = sum+stream.window, min(least, stream.window), max(most, stream.window)
	}
	return
}

func checkQuiet(test *testing.T, muxes ...*Mux) {
	test.Helper()
	for _, mux := range muxes {
		if stats := mux.Stats(); stats.ProtocolErrors != 0 || stats.Lifecycle.Violations != 0 || stats.Lifecycle.Unclassified != 0 {
			test.Errorf("protocol errors: %+v", stats.ProtocolErrorReasons)
		}
	}
}

func TestWideWindowOutgrowsTheRoundTrip(test *testing.T) {
	const size = 4 << 20
	took := func(window int) (down, up time.Duration) {
		synctest.Test(test, func(test *testing.T) {
			received := make(chan int64, 1)
			client, server := farMuxes(test, window, func(site net.Conn) {
				defer site.Close()
				kind := make([]byte, 1)
				if _, err := io.ReadFull(site, kind); err != nil {
					return
				}
				if kind[0] == 'd' {
					site.Write(make([]byte, size))
					return
				}
				count, _ := io.CopyN(io.Discard, site, size)
				received <- count
			})
			started := time.Now()
			stream, err := client.OpenTCP(test.Context(), OpenRequest{Host: "127.0.0.1", Port: 1})
			if err != nil {
				test.Fatal(err)
			}
			stream.Write([]byte("d"))
			if count, err := io.Copy(io.Discard, stream); count != size || err != nil {
				test.Fatal(count, err)
			}
			down = time.Since(started)
			started = time.Now()
			if stream, err = client.OpenTCP(test.Context(), OpenRequest{Host: "127.0.0.1", Port: 1}); err != nil {
				test.Fatal(err)
			}
			stream.Write([]byte("u"))
			stream.Write(make([]byte, size))
			if count := <-received; count != size {
				test.Fatal(count)
			}
			up = time.Since(started)
			checkQuiet(test, client, server)
		})
		return
	}
	for _, run := range []struct {
		window        int
		least, slower time.Duration
	}{{MuxWindow, 12 * time.Second, 14 * time.Second}, {131072, 6 * time.Second, 7 * time.Second}, {familysession.MuxWideWindow, time.Second, 1700 * time.Millisecond}} {
		down, up := took(run.window)
		test.Logf("window %d: down %v, up %v", run.window, down, up)
		if min(down, up) < run.least || max(down, up) > run.slower {
			test.Errorf("window %d: down %v, up %v", run.window, down, up)
		}
	}
}

func TestWideWindowsShareTheMemory(test *testing.T) {
	synctest.Test(test, func(test *testing.T) {
		client, server := farMuxes(test, familysession.MuxWideWindow, func(site net.Conn) {
			site.Write(make([]byte, 4<<20))
			site.Close()
		})
		var streams []*MuxStream
		open := func(count int) {
			for range count {
				stream, err := client.OpenTCP(test.Context(), OpenRequest{Host: "127.0.0.1", Port: 1})
				if err != nil {
					test.Fatal(err)
				}
				streams = append(streams, stream)
			}
		}
		open(4)
		if sum, least, _ := client.windows(); sum != 4*wideStart || least != wideStart {
			test.Fatal("the first streams are narrow", sum, least)
		}
		// Nobody reads, so no window grows however long the peer waits.
		time.Sleep(5 * time.Second)
		if _, _, most := client.windows(); most != wideStart {
			test.Fatal("the window of a slow reader has grown", most)
		}
		if used := client.Stats().ReceiveHighWater; used != wideStart {
			test.Fatal("the peer did not fill the window", used)
		}
		open(MuxMaxStreams - 4)
		sum, least, _ := client.windows()
		if sum > wideMemory || least != MuxWindow {
			test.Fatal("many streams", sum, least)
		}
		// The first ones read now, and one after the other needs more.
		var readers sync.WaitGroup
		for _, stream := range streams {
			readers.Add(1)
			go func() {
				defer readers.Done()
				if count, err := io.Copy(io.Discard, stream); count != 4<<20 || err != nil {
					test.Error(count, err)
				}
			}()
		}
		grown := 0
		for range 40 {
			time.Sleep(100 * time.Millisecond)
			now, _, _ := client.windows()
			if now > wideMemory {
				test.Fatal("more than the memory is promised", now)
			}
			grown = max(grown, now)
		}
		readers.Wait()
		if grown <= sum {
			test.Fatal("no window has grown", grown)
		}
		checkQuiet(test, client, server)
	})
}

func TestCreditForAStreamThatEndedIsNoError(test *testing.T) {
	synctest.Test(test, func(test *testing.T) {
		client, server := farMuxes(test, familysession.MuxWideWindow, func(site net.Conn) {
			io.Copy(site, site)
		})
		server.dial = func(context.Context, string, string) (socket, error) { return nil, errors.New("refused") }
		if _, err := client.OpenTCP(test.Context(), OpenRequest{Host: "127.0.0.1", Port: 1}); err == nil {
			test.Fatal("connected")
		}
		time.Sleep(time.Second)
		checkQuiet(test, client, server)
	})
}

func TestOnlyWideSessionsKnowBlockedStreams(test *testing.T) {
	update := func(credit uint32) []byte {
		return (muxFrame{muxWindowUpdate, 1, binary.BigEndian.AppendUint32(nil, credit)}).encode()
	}
	blocked := (muxFrame{muxBlocked, 1, nil}).encode()
	for _, window := range []int{MuxWindow, 131072} {
		if _, err := decodeMuxWindow(blocked, window); err == nil {
			test.Error("an old session took the frame of a new one", window)
		}
	}
	for _, frame := range [][]byte{blocked, update(familysession.MuxWideWindow)} {
		if _, err := decodeMuxWindow(frame, familysession.MuxWideWindow); err != nil {
			test.Error(err)
		}
	}
	for _, frame := range [][]byte{update(familysession.MuxWideWindow + 1), (muxFrame{muxBlocked, 1, []byte{0}}).encode(), (muxFrame{muxBlocked, 0, nil}).encode()} {
		if _, err := decodeMuxWindow(frame, familysession.MuxWideWindow); err == nil {
			test.Error("accepted", frame)
		}
	}
}

func TestReceiveRingKeepsTheOrder(test *testing.T) {
	random := rand.New(rand.NewPCG(1, 2))
	mux := &Mux{ctx: context.Background(), window: 131072, streams: make(map[uint32]*MuxStream), changed: make(chan struct{})}
	stream := mux.makeStreamLocked(1)
	var expected []byte
	for range 20000 {
		if data := make([]byte, 1+random.IntN(MaxData)); random.IntN(2) == 0 && len(data) <= stream.receiveCredit {
			for index := range data {
				data[index] = byte(random.Uint32())
			}
			expected = append(expected, data...)
			stream.receiveCredit -= len(data)
			stream.storeLocked(data)
		} else if len(expected) > 0 {
			buffer := make([]byte, 1+random.IntN(3*MaxData))
			count, err := stream.Read(buffer)
			if err != nil || !bytes.Equal(buffer[:count], expected[:count]) {
				test.Fatal("wrong bytes", count, err)
			}
			expected = expected[count:]
		}
		if stream.used != len(expected) || len(stream.receive) > stream.window || stream.used+stream.receiveCredit != stream.window {
			test.Fatal("wrong size", stream.used, len(expected), len(stream.receive))
		}
	}
}

func TestWideMuxOverAProtectedStream(test *testing.T) {
	ctx, cancel := context.WithTimeout(test.Context(), 20*time.Second)
	defer cancel()
	port := muxFixture(test, muxEcho)
	clientJSON, serverJSON := testCredentials(test)
	left, right := pipePair()
	secured := func(point *packetPipe, raw []byte, server bool) (*familysession.Session, error) {
		stream, err := reliablestream.New(ctx, point, reliablestream.DefaultConfig())
		if err != nil {
			return nil, err
		}
		return familysession.OpenMuxStream(ctx, stream, raw, server)
	}
	accepted := make(chan *Mux, 1)
	go func() {
		defer close(accepted)
		session, err := secured(right, serverJSON, true)
		if err != nil {
			test.Error(err)
			return
		}
		mux, err := NewMux(ctx, session, true, MuxConfig{Policy: Policy{TestOnlyLoopbackPort: port}})
		if err != nil {
			test.Error(err)
			return
		}
		accepted <- mux
	}()
	session, err := secured(left, clientJSON, false)
	if err != nil {
		test.Fatal(err)
	}
	client, err := NewMux(ctx, session, false, MuxConfig{})
	if err != nil {
		test.Fatal(err)
	}
	server := <-accepted
	if server == nil {
		test.FailNow()
	}
	defer server.Close()
	defer client.Close()
	payload := make([]byte, 3<<20)
	for index := range payload {
		payload[index] = byte(index * 7 >> 3)
	}
	if err := exactMux(muxOpen(test, ctx, client, port), payload); err != nil {
		test.Fatal(err)
	}
	for _, mux := range []*Mux{client, server} {
		if stats := mux.Stats(); stats.Profile != "WIDE" || stats.Window < wideStart || stats.ProtocolErrors != 0 {
			test.Error(stats.Profile, stats.Window, stats.ProtocolErrors)
		}
	}
}
