package packetstream

import (
	"bytes"
	"context"
	"errors"
	"io"
	"math/rand/v2"
	"net"
	"runtime"
	"strings"
	"sync"
	"testing"
	"testing/synctest"
	"time"

	"github.com/Joker20380/family_connect/carrier/reliablestream"
	"github.com/Joker20380/family_connect/carrier/sessiontrace"
)

// memory is a link inside the process.
type memory struct {
	lanes  int
	delay  time.Duration
	loss   float64
	limit  int // longer packets get lost, 0 for none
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
	failure, lost := link.fail, link.random.Float64() < link.loss || link.limit > 0 && len(packet) > link.limit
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

func (link *memory) change(loss float64, limit int) {
	link.mu.Lock()
	defer link.mu.Unlock()
	link.loss, link.limit = loss, limit
}

func TestLossOfThePeerIsTold(test *testing.T) {
	for _, item := range []struct {
		reason string
		pend   bool // the bytes that went last did not arrive
		cause  func(client, server *Stream, there, back *memory)
	}{
		{"RELIABLE_HANDSHAKE_TIMEOUT", false, nil},
		{"RELIABLE_IDLE_TIMEOUT", false, func(_, _ *Stream, there, back *memory) { there.change(1, 0); back.change(1, 0) }},
		{"RELIABLE_FRAME_TIMEOUT", true, func(client, _ *Stream, there, _ *memory) {
			there.change(0, 300)
			client.SendContext(context.Background(), make([]byte, 600))
		}},
		{"", false, func(client, _ *Stream, _, _ *memory) { client.Close() }},
		{"", false, func(_, server *Stream, _, _ *memory) { server.Close() }},
	} {
		synctest.Test(test, func(test *testing.T) {
			trace := sessiontrace.New(strings.Repeat("ab", 32), nil)
			one, two := link(1, 30*time.Millisecond, 0)
			client, err := New(sessiontrace.With(context.Background(), trace), one, usual)
			if err != nil {
				test.Fatal(err)
			}
			if item.cause != nil {
				server, err := New(context.Background(), two, usual)
				if err != nil {
					test.Fatal(err)
				}
				defer server.Close()
				time.Sleep(time.Second)
				item.cause(client, server, one, two)
			}
			// The upper layer closes as soon as it hears about the end, and that is not what happened first.
			reading, stop := context.WithTimeout(context.Background(), time.Minute)
			defer stop()
			if _, err := client.Recv(reading); err == nil {
				test.Fatal("the stream goes on")
			}
			trace.Add("LOCAL_CLOSE", "STARTED", "NONE")
			client.Close()
			first := trace.Snapshot().FirstFailure
			if item.reason == "" {
				if first != nil {
					test.Fatalf("told as a loss: %+v", first)
				}
				return
			}
			if terminal := client.Stats().Terminal; terminal != "recovery_exhausted" || first == nil || first.Stage != "CARRIER" || first.State != "FAILED" ||
				first.Reason != item.reason || first.CloseSource != "RELIABLE_EXHAUSTION" || (first.ReliablePending > 0) != item.pend || (first.ReliableAgeMS >= 20000) != item.pend {
				test.Fatalf("wanted %s, got %s and %+v", item.reason, terminal, first)
			}
		})
	}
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

// living counts the goroutines that have not ended. NumGoroutine is no measure here: a goroutine that has just ended
// is counted until the runtime has put it away, and on a busy machine that takes a while.
func living() int {
	synctest.Wait()
	stacks := make([]byte, 1<<20)
	return strings.Count("\n"+string(stacks[:runtime.Stack(stacks, true)]), "\ngoroutine ")
}

// An idle stream wakes the processor now and then only.
func TestIdleStreamSleeps(test *testing.T) {
	synctest.Test(test, func(test *testing.T) {
		client, server, _ := pair(test, context.Background(), 1, 30*time.Millisecond, 0)
		time.Sleep(10 * time.Second)
		before := living()
		sent, answers := client.Stats().ACKSent, server.Stats().ACKSent
		time.Sleep(10 * time.Minute)
		if grown := living() - before; grown > 0 {
			test.Errorf("%d more goroutines", grown)
		}
		if sent, answers = client.Stats().ACKSent-sent, server.Stats().ACKSent-answers; sent > 10 || answers > 10 {
			test.Errorf("%d and %d answers", sent, answers)
		}
		client.Close()
		server.Close()
	})
}
