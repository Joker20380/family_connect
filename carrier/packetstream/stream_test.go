package packetstream

import (
	"bytes"
	"context"
	"errors"
	"io"
	"math/rand/v2"
	"net"
	"runtime"
	"sync"
	"testing"
	"testing/synctest"
	"time"

	"github.com/Joker20380/family_connect/carrier/reliablestream"
)

// memory is a link inside the process.
type memory struct {
	lanes  int
	delay  time.Duration
	loss   float64
	mu     sync.Mutex
	random *rand.Rand
	in     chan []byte
	peer   *memory
	done   chan struct{}
	once   sync.Once
	fail   error
}

func link(lanes int, delay time.Duration, loss float64) (*memory, *memory) {
	one := &memory{lanes: lanes, delay: delay, loss: loss, random: rand.New(rand.NewPCG(1, 1)), in: make(chan []byte, 4096), done: make(chan struct{})}
	two := &memory{lanes: lanes, delay: delay, loss: loss, random: rand.New(rand.NewPCG(2, 2)), in: make(chan []byte, 4096), done: make(chan struct{}), peer: one}
	one.peer = two
	return one, two
}

func (link *memory) Lanes() int { return link.lanes }

func (link *memory) Send(_ int, packet []byte, _ bool) error {
	select {
	case <-link.done:
		return net.ErrClosed
	default:
	}
	link.mu.Lock()
	failure, lost := link.fail, link.random.Float64() < link.loss
	link.mu.Unlock()
	if failure != nil {
		return failure
	}
	if lost {
		return nil
	}
	packet = bytes.Clone(packet)
	time.AfterFunc(link.delay, func() {
		select {
		case link.peer.in <- packet:
		default:
		}
	})
	return nil
}

func (link *memory) Recv(ctx context.Context) ([]byte, error) {
	select {
	case packet := <-link.in:
		return packet, nil
	case <-link.done:
		return nil, net.ErrClosed
	case <-ctx.Done():
		return nil, ctx.Err()
	}
}

func (link *memory) Close() error {
	link.once.Do(func() { close(link.done) })
	return nil
}

func pair(test *testing.T, ctx context.Context, lanes int, delay time.Duration, loss float64) (*Stream, *Stream, *memory) {
	test.Helper()
	one, two := link(lanes, delay, loss)
	client, err := New(ctx, one, usual)
	if err != nil {
		test.Fatal(err)
	}
	server, err := New(ctx, two, usual)
	if err != nil {
		test.Fatal(err)
	}
	return client, server, one
}

func read(ctx context.Context, stream *Stream, size int) ([]byte, error) {
	var all []byte
	for len(all) < size {
		data, err := stream.Recv(ctx)
		if err != nil {
			return all, err
		}
		all = append(all, data...)
	}
	return all, nil
}

func TestStreamCarriesBothWays(test *testing.T) {
	synctest.Test(test, func(test *testing.T) {
		ctx := context.Background()
		client, server, _ := pair(test, ctx, 2, 30*time.Millisecond, 0.05)
		payload := make([]byte, 3<<20)
		rand.NewChaCha8([32]byte{1}).Read(payload)
		var group sync.WaitGroup
		for _, way := range []struct{ from, to *Stream }{{client, server}, {server, client}} {
			group.Add(2)
			go func() {
				defer group.Done()
				for rest := payload; len(rest) > 0; {
					size := min(len(rest), 40_000)
					if err := way.from.SendContext(ctx, rest[:size]); err != nil {
						test.Error(err)
						return
					}
					rest = rest[size:]
				}
			}()
			go func() {
				defer group.Done()
				got, err := read(ctx, way.to, len(payload))
				if err != nil || !bytes.Equal(got, payload) {
					test.Errorf("%d bytes, %v", len(got), err)
				}
			}()
		}
		group.Wait()
		stats := client.Stats()
		if stats.DeliveredBytes != uint64(len(payload)) || stats.DataSent < uint64(len(payload)/usual.Packet) || stats.Retransmissions == 0 || stats.Terminal != "" {
			test.Errorf("%+v", stats)
		}
		for index, lane := range client.Lanes() {
			if lane.Packets < 500 || lane.Lost == 0 || lane.Speed < usual.Start || lane.Trip < 60*time.Millisecond || lane.Trip > 90*time.Millisecond {
				test.Errorf("lane %d: %+v", index, lane)
			}
		}
		client.Close()
		server.Close()
	})
}

// TestSpeedGrowsWithAnOrdinaryWriter: a writer that wakes up after every packet
// never lets much wait, and the lane still has to look for a higher speed.
func TestSpeedGrowsWithAnOrdinaryWriter(test *testing.T) {
	synctest.Test(test, func(test *testing.T) {
		ctx, cancel := context.WithCancel(context.Background())
		client, server, _ := pair(test, ctx, 1, 40*time.Millisecond, 0)
		go func() {
			for client.SendContext(ctx, make([]byte, 16<<10)) == nil {
			}
		}()
		go func() {
			for {
				if _, err := server.Recv(ctx); err != nil {
					return
				}
			}
		}()
		time.Sleep(5 * time.Second)
		before := server.Stats().DeliveredBytes
		time.Sleep(5 * time.Second)
		if speed := float64(server.Stats().DeliveredBytes-before) / 5; speed < 0.9*float64(usual.Ceiling) {
			test.Errorf("%.1f Mbit/s of %.1f, lane at %.1f", speed*8/1e6, float64(usual.Ceiling)*8/1e6, float64(client.Lanes()[0].Speed)*8/1e6)
		}
		cancel()
		client.Close()
		server.Close()
	})
}

func TestCloseEndsThePeerAtOnce(test *testing.T) {
	synctest.Test(test, func(test *testing.T) {
		ctx := context.Background()
		client, server, _ := pair(test, ctx, 1, 30*time.Millisecond, 0)
		if err := client.SendContext(ctx, []byte("hello")); err != nil {
			test.Fatal(err)
		}
		if data, err := server.Recv(ctx); err != nil || string(data) != "hello" {
			test.Fatal(string(data), err)
		}
		started := time.Now()
		client.Close()
		if _, err := server.Recv(ctx); !errors.Is(err, reliablestream.ErrReset) {
			test.Fatal(err)
		}
		if waited := time.Since(started); waited > 200*time.Millisecond {
			test.Fatalf("the peer waited for %v", waited)
		}
		if client.Stats().Terminal != "cancelled" || server.Stats().Terminal != "remote_reset" {
			test.Fatal(client.Stats().Terminal, server.Stats().Terminal)
		}
		if err := server.SendContext(ctx, []byte("late")); !errors.Is(err, reliablestream.ErrReset) {
			test.Fatal(err)
		}
	})
}

func TestCancelledCallEndsTheStream(test *testing.T) {
	synctest.Test(test, func(test *testing.T) {
		client, server, _ := pair(test, context.Background(), 1, 30*time.Millisecond, 0)
		defer server.Close()
		ctx, cancel := context.WithTimeout(context.Background(), time.Second)
		defer cancel()
		if _, err := client.Recv(ctx); !errors.Is(err, context.DeadlineExceeded) {
			test.Fatal(err)
		}
		client.Close()
		if err := client.SendContext(context.Background(), []byte("x")); !errors.Is(err, context.Canceled) {
			test.Fatal(err)
		}
	})
}

func TestCarrierThatFailsEndsTheStream(test *testing.T) {
	synctest.Test(test, func(test *testing.T) {
		client, server, carrier := pair(test, context.Background(), 1, 30*time.Millisecond, 0)
		defer server.Close()
		time.Sleep(time.Second)
		carrier.mu.Lock()
		carrier.fail = io.ErrClosedPipe
		carrier.mu.Unlock()
		if _, err := client.Recv(context.Background()); !errors.Is(err, io.ErrClosedPipe) {
			test.Fatal(err)
		}
		if terminal := client.Stats().Terminal; terminal != "carrier_closed" {
			test.Fatal(terminal)
		}
	})
}

func TestNobodyThere(test *testing.T) {
	synctest.Test(test, func(test *testing.T) {
		one, _ := link(1, 0, 1)
		stream, err := New(context.Background(), one, usual)
		if err != nil {
			test.Fatal(err)
		}
		started := time.Now()
		if err := stream.SendContext(context.Background(), []byte("anyone?")); !errors.Is(err, reliablestream.ErrExhausted) {
			test.Fatal(err)
		}
		if waited := time.Since(started); waited < usual.MaxAge || waited > usual.MaxAge+time.Second {
			test.Fatal(waited)
		}
	})
}

func TestUnusableConfigurationsAreRefused(test *testing.T) {
	carrier, _ := link(1, 0, 0)
	many, _ := link(maxLanes+1, 0, 0)
	for _, change := range []func(*Config){func(config *Config) { config.Packet = 100 }, func(config *Config) { config.Window = 1000 },
		func(config *Config) { config.Start = 0 }, func(config *Config) { config.Ceiling = config.Start - 1 }, func(config *Config) { config.MaxAge = time.Hour }} {
		config := usual
		change(&config)
		if _, err := New(context.Background(), carrier, config); !errors.Is(err, reliablestream.ErrProtocol) {
			test.Errorf("%+v", config)
		}
	}
	if _, err := New(context.Background(), many, usual); !errors.Is(err, reliablestream.ErrProtocol) {
		test.Error("too many lanes")
	}
}

// An idle stream wakes the processor now and then only.
func TestIdleStreamSleeps(test *testing.T) {
	synctest.Test(test, func(test *testing.T) {
		client, server, _ := pair(test, context.Background(), 1, 30*time.Millisecond, 0)
		time.Sleep(10 * time.Second)
		before := runtime.NumGoroutine()
		sent, answers := client.Stats().ACKSent, server.Stats().ACKSent
		time.Sleep(10 * time.Minute)
		if grown := runtime.NumGoroutine() - before; grown > 0 {
			test.Errorf("%d more goroutines", grown)
		}
		if sent, answers = client.Stats().ACKSent-sent, server.Stats().ACKSent-answers; sent > 10 || answers > 10 {
			test.Errorf("%d and %d answers", sent, answers)
		}
		client.Close()
		server.Close()
	})
}
