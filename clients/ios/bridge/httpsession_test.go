package bridge

import (
	"bytes"
	"context"
	"encoding/binary"
	"errors"
	"io"
	"net"
	"sync"
	"testing"
	"time"

	xnet "github.com/xtls/xray-core/common/net"

	"github.com/Joker20380/family_connect/carrier/sessiondiag"
	"github.com/Joker20380/family_connect/carrier/wholedevice"
)

func started(t *testing.T, lab *lab) *httpPlane {
	t.Helper()
	plane := lab.plane(t)
	if err := plane.probe(context.Background()); err != nil {
		t.Fatalf("start check: %v", err)
	}
	return plane
}

// A gateway that is gone ends the session. A tunnel nobody uses, and targets that
// refuse or stay silent behind a gateway that works, do not.
func TestHTTPSessionEndsOnlyWhenTheGatewayIsLost(t *testing.T) {
	for _, http := range []string{"h2", "h3"} {
		t.Run(http, func(t *testing.T) {
			lab := newLab(t, http, "stream-one", labOptions{})
			lab.timing.open = 300 * time.Millisecond
			plane := started(t, lab)
			for attempt := 0; attempt < 2*lab.timing.failures; attempt++ {
				stream, err := plane.Open(context.Background(), "198.51.100.9", 443)
				if err != nil {
					t.Fatalf("a refusing target failed the stream itself: %v", err)
				}
				if data, _ := io.ReadAll(stream); len(data) != 0 {
					t.Fatalf("a refusing target sent %d bytes", len(data))
				}
				stream.Close()
				time.Sleep(lab.timing.window / 4)
			}
			if plane.ctx.Err() != nil {
				t.Fatal("targets that refuse ended the session")
			}
			lab.gateway.kill()
			time.Sleep(2 * lab.timing.window)
			if plane.ctx.Err() != nil {
				t.Fatal("an idle session ended")
			}
			attempts := 0
			for deadline := time.Now().Add(15 * time.Second); plane.ctx.Err() == nil && time.Now().Before(deadline); attempts++ {
				if stream, err := plane.Open(context.Background(), "198.51.100.7", 443); err == nil {
					stream.Read(make([]byte, 1))
					stream.Close()
				}
				time.Sleep(lab.timing.window / 8)
			}
			if reason := sessiondiag.Reason(plane.Wait()); reason != "NETWORK_TIMEOUT" || attempts < lab.timing.failures {
				t.Fatalf("session ended with %s after %d streams", reason, attempts)
			}
			if _, err := plane.Open(context.Background(), "198.51.100.7", 443); !errors.Is(err, net.ErrClosed) {
				t.Fatalf("a stream after the end: %v", err)
			}
		})
	}
}

// A gateway that stops knowing the device answers every stream and ends it without a
// word. Streams of the device look the same when their target refuses, so it is the
// refused DNS that ends the session.
func TestHTTPSessionEndsWhenTheGatewayForgetsTheDevice(t *testing.T) {
	lab := newLab(t, "h2", "stream-one", labOptions{})
	plane := started(t, lab)
	lab.gateway.forget()
	rounds := 0
	for deadline := time.Now().Add(15 * time.Second); plane.ctx.Err() == nil && time.Now().Before(deadline); rounds++ {
		if answer, err := plane.QueryDNS(context.Background(), dnsQuery(7, "example.org")); err == nil {
			t.Fatalf("a forgotten device got an answer: %x", answer)
		}
		if stream, err := plane.Open(context.Background(), "198.51.100.7", 443); err == nil {
			io.ReadAll(stream)
			stream.Close()
		}
		time.Sleep(lab.timing.window / 8)
	}
	verdict := plane.lastVerdict()
	if reason := sessiondiag.Reason(plane.Wait()); reason != "NETWORK_TIMEOUT" || verdict.reason != ReasonAccessDenied || verdict.detail != "REFUSED" {
		t.Fatalf("session ended with %s, last stream %d %q, after %d rounds", reason, verdict.reason, verdict.detail, rounds)
	}
}

// The waits an Xray client applies to a connection apply to a stream here.
func TestHTTPStreamFollowsTheTimersOfAnXrayClient(t *testing.T) {
	for _, kind := range labKinds {
		t.Run(kind.http+"/"+kind.mode, func(t *testing.T) {
			lab := newLab(t, kind.http, kind.mode, labOptions{})
			lab.timing.idle = 400 * time.Millisecond
			lab.gateway.target("198.51.100.7:443", "greeting", 0)
			lab.gateway.target("198.51.100.8:443", "echo", 0)
			lab.gateway.target("198.51.100.9:443", "silent", 0)
			plane := started(t, lab)

			// Nothing is written: the request leaves by itself and the target is reached.
			stream, err := plane.Open(context.Background(), "198.51.100.7", 443)
			if err != nil {
				t.Fatal(err)
			}
			greeting := make([]byte, 5)
			if _, err := io.ReadFull(stream, greeting); err != nil || string(greeting) != "hello" {
				t.Fatalf("greeting %q, %v", greeting, err)
			}
			// The device has finished sending: the answer has a moment of silence left.
			begun := time.Now()
			if err := stream.CloseWrite(); err != nil {
				t.Fatal(err)
			}
			if count, err := stream.Read(greeting); err == nil || count != 0 {
				t.Fatalf("read after the end: %d, %v", count, err)
			}
			if waited := time.Since(begun); waited < lab.timing.halfOpen/2 || waited > lab.timing.halfOpen+time.Second {
				t.Fatalf("half-open stream ended after %s", waited)
			}
			stream.Close()

			// Traffic keeps a stream; silence ends it.
			busy, err := plane.Open(context.Background(), "198.51.100.8", 443)
			if err != nil {
				t.Fatal(err)
			}
			quiet, err := plane.Open(context.Background(), "198.51.100.9", 443)
			if err != nil {
				t.Fatal(err)
			}
			begun = time.Now()
			ended := make(chan time.Duration, 1)
			go func() {
				quiet.Write([]byte("x"))
				quiet.Read(make([]byte, 1))
				ended <- time.Since(begun)
			}()
			for round := 0; round < 8; round++ {
				if _, err := busy.Write([]byte("ping")); err != nil {
					t.Fatalf("round %d: %v", round, err)
				}
				if _, err := io.ReadFull(busy, greeting[:4]); err != nil {
					t.Fatalf("round %d: %v", round, err)
				}
				time.Sleep(lab.timing.idle / 4)
			}
			select {
			case waited := <-ended:
				if waited < lab.timing.idle/2 || waited > lab.timing.idle+time.Second {
					t.Fatalf("idle stream ended after %s", waited)
				}
			case <-time.After(3 * time.Second):
				t.Fatal("idle stream never ended")
			}
			busy.Close()
			quiet.Close()
		})
	}
}

// A session has as many streams as its environment allows, the phone 64 and a
// computer 256, and one more waits for a free one.
func TestHTTPStreamsAreBounded(t *testing.T) {
	phone, desktop := liveHTTP(), desktopHTTP()
	if phone.streams != httpStreams || desktop.streams != httpDesktopStreams || httpDesktopStreams <= httpStreams {
		t.Fatalf("streams of the phone %d and of a computer %d", phone.streams, desktop.streams)
	}
	// A computer has no guard of the memory; everything else is what the phone has.
	if phone.memory.heap == nil || desktop.memory.heap != nil || desktop.timing != phone.timing || desktop.resolvers != phone.resolvers {
		t.Fatal("a computer must differ from the phone in streams and guard only")
	}
	for name, allowed := range map[string]int{"phone": 0, "desktop": desktop.streams} {
		t.Run(name, func(t *testing.T) {
			lab := newLab(t, "h2", "stream-one", labOptions{})
			lab.streams = allowed
			if allowed == 0 {
				// An environment that names no bound has the one of the phone.
				allowed = httpStreams
			}
			lab.gateway.target("198.51.100.9:443", "silent", 0)
			plane := started(t, lab)
			// The DNS channels of the start check hold streams too; end them first.
			for _, channel := range plane.names {
				channel.mu.Lock()
				stream := channel.stream
				channel.mu.Unlock()
				if stream != nil {
					channel.drop(stream, false)
				}
			}
			var streams []wholedevice.Stream
			for index := 0; index < allowed; index++ {
				stream, err := plane.Open(context.Background(), "198.51.100.9", 443)
				if err != nil {
					t.Fatalf("stream %d: %v", index, err)
				}
				streams = append(streams, stream)
			}
			begun := time.Now()
			if _, err := plane.Open(context.Background(), "198.51.100.9", 443); !errors.Is(err, errHTTPBusy) || time.Since(begun) < lab.timing.slot {
				t.Fatalf("one stream too many: %v after %s", err, time.Since(begun))
			}
			streams[0].Close()
			extra, err := plane.Open(context.Background(), "198.51.100.9", 443)
			if err != nil {
				t.Fatalf("a freed stream was not given out: %v", err)
			}
			extra.Close()
			for _, stream := range streams {
				stream.Reset()
			}
		})
	}
}

// When the session is over its sockets are closed, and nothing can open another one.
func TestHTTPNothingReachesTheNetworkAfterTheSessionEnded(t *testing.T) {
	for _, http := range []string{"h2", "h3"} {
		t.Run(http, func(t *testing.T) {
			lab := newLab(t, http, "stream-one", labOptions{})
			lab.gateway.target("198.51.100.8:443", "echo", 0)
			lab.gateway.target("198.51.100.9:443", "silent", 0)
			plane := started(t, lab)
			var streams []wholedevice.Stream
			for _, target := range []string{"198.51.100.8", "198.51.100.9", "198.51.100.9"} {
				stream, err := plane.Open(context.Background(), target, 443)
				if err != nil {
					t.Fatal(err)
				}
				stream.Write([]byte("data"))
				streams = append(streams, stream)
			}
			eventually(t, "streams reach the gateway", func() bool { return lab.gateway.counts().Open >= 4 })
			blocked := make(chan error, 1)
			go func() {
				_, err := streams[1].Read(make([]byte, 1))
				blocked <- err
			}()
			plane.Close()
			<-plane.done
			select {
			case err := <-blocked:
				if err == nil {
					t.Fatal("a read survived the session")
				}
			case <-time.After(3 * time.Second):
				t.Fatal("a read of an ended session never returned")
			}
			sockets, accepted := lab.protects.Load(), lab.gateway.counts().Accepted
			if _, err := plane.Open(context.Background(), "198.51.100.8", 443); !errors.Is(err, net.ErrClosed) {
				t.Fatalf("a stream after the end: %v", err)
			}
			if _, err := plane.QueryDNS(context.Background(), dnsQuery(1, "example.org")); err == nil {
				t.Fatal("DNS after the end")
			}
			if _, err := streams[0].Write([]byte("more")); err == nil {
				t.Fatal("a write after the end")
			}
			time.Sleep(200 * time.Millisecond)
			plane.mu.Lock()
			left := len(plane.flows)
			plane.mu.Unlock()
			httpFlows.Lock()
			for _, flow := range httpFlows.items {
				if flow.plane == plane {
					left++
				}
			}
			httpFlows.Unlock()
			if left != 0 || lab.protects.Load() != sockets || lab.gateway.counts().Accepted != accepted {
				t.Fatalf("after the end: %d streams kept, sockets %d to %d, gateway streams %d to %d", left, sockets,
					lab.protects.Load(), accepted, lab.gateway.counts().Accepted)
			}
			if http == "h2" {
				// A closed TCP connection is seen at once; a QUIC one is missed only after the
				// idle timeout of the gateway.
				eventually(t, "the gateway sees every stream end", func() bool { return lab.gateway.counts().Open == 0 })
			}
		})
	}
}

// The gate is the only maker of sockets for Xray's transports in the process.
func TestHTTPGateMakesSocketsOnlyForAStreamAndItsGateway(t *testing.T) {
	lab := newLab(t, "h2", "stream-one", labOptions{})
	plane := lab.plane(t)
	if _, err := (gate{}).Dial(context.Background(), nil, plane.target, nil); !errors.Is(err, errGate) {
		t.Fatalf("a socket outside any stream: %v", err)
	}
	plane.slots <- struct{}{}
	flow := plane.flow()
	defer flow.finish(nil, 0)
	address := xnet.IPAddress(net.IPv4(127, 0, 0, 1))
	for name, destination := range map[string]xnet.Destination{
		"another port":    xnet.TCPDestination(address, plane.target.Port+1),
		"another address": xnet.TCPDestination(xnet.IPAddress(net.IPv4(127, 0, 0, 2)), plane.target.Port),
		"another network": xnet.UDPDestination(address, plane.target.Port),
		"a name":          xnet.TCPDestination(xnet.DomainAddress("localhost"), plane.target.Port),
	} {
		if connection, err := flow.dial(destination); !errors.Is(err, errGate) || connection != nil {
			t.Fatalf("%s: %v", name, err)
		}
	}
	if lab.protects.Load() != 0 {
		t.Fatal("a refused destination got a socket")
	}
	lab.deny.Store(true)
	if connection, err := flow.dial(plane.target); !errors.Is(err, ErrUnderlay) || connection != nil {
		t.Fatalf("a socket that could not be bound: %v", err)
	}
	lab.deny.Store(false)
	connection, err := flow.dial(plane.target)
	if err != nil || lab.protects.Load() != 2 {
		t.Fatalf("the gateway of the stream: %v, bound %d", err, lab.protects.Load())
	}
	flow.end()
	if _, err := connection.Write([]byte("x")); err == nil {
		t.Fatal("the socket of an ended stream still writes")
	}
	if late, err := flow.dial(plane.target); err == nil {
		late.Close()
		t.Fatal("an ended stream got a socket")
	}
}

func TestHTTPDNSChannel(t *testing.T) {
	question := func(answer []byte) []byte { return questionOf(answer) }
	t.Run("questions get their own answers under their own numbers", func(t *testing.T) {
		lab := newLab(t, "h2", "stream-one", labOptions{})
		plane := started(t, lab)
		before := lab.gateway.counts().Accepted
		var group sync.WaitGroup
		for index := 0; index < 12; index++ {
			group.Add(1)
			go func() {
				defer group.Done()
				// Every question carries the same number, as different applications may.
				query := dnsQuery(0x4242, string(rune('a'+index))+".example.org")
				answer, err := plane.QueryDNS(context.Background(), query)
				if err != nil || binary.BigEndian.Uint16(answer) != 0x4242 || !bytes.Equal(question(answer), question(query)) {
					t.Errorf("question %d: %x, %v", index, answer, err)
				}
			}()
		}
		group.Wait()
		if opened := lab.gateway.counts().Accepted - before; opened != 0 {
			t.Fatalf("%d streams were opened for questions that had a channel", opened)
		}
	})
	t.Run("an answer to another question is not an answer", func(t *testing.T) {
		lab := newLab(t, "h2", "stream-one", labOptions{})
		plane := started(t, lab)
		lab.gateway.resolver("1.1.1.1", "question")
		begun := time.Now()
		answer, err := plane.QueryDNS(context.Background(), dnsQuery(5, "example.org"))
		if err != nil || !bytes.Equal(question(answer), question(dnsQuery(5, "example.org"))) || time.Since(begun) < lab.timing.hedge {
			t.Fatalf("%x, %v after %s", answer, err, time.Since(begun))
		}
	})
	t.Run("a silent resolver is not waited for", func(t *testing.T) {
		lab := newLab(t, "h3", "packet-up", labOptions{})
		plane := started(t, lab)
		lab.gateway.resolver("1.1.1.1", "silent")
		begun := time.Now()
		if _, err := plane.QueryDNS(context.Background(), dnsQuery(5, "example.org")); err != nil || time.Since(begun) < lab.timing.hedge ||
			time.Since(begun) > lab.timing.hedge+time.Second {
			t.Fatalf("%v after %s", err, time.Since(begun))
		}
		lab.gateway.resolver("9.9.9.9", "silent")
		timed, cancel := context.WithTimeout(context.Background(), 500*time.Millisecond)
		defer cancel()
		if _, err := plane.QueryDNS(timed, dnsQuery(6, "example.org")); !errors.Is(err, context.DeadlineExceeded) {
			t.Fatalf("two silent resolvers: %v", err)
		}
		if plane.ctx.Err() != nil {
			t.Fatal("silent resolvers ended the session")
		}
	})
	t.Run("a channel that ended is opened again", func(t *testing.T) {
		lab := newLab(t, "h2", "stream-one", labOptions{})
		plane := started(t, lab)
		lab.gateway.resolver("1.1.1.1", "leave")
		if _, err := plane.QueryDNS(context.Background(), dnsQuery(5, "example.org")); err != nil {
			t.Fatalf("the second resolver did not take over: %v", err)
		}
		lab.gateway.resolver("1.1.1.1", "answer")
		before := lab.gateway.counts().Accepted
		begun := time.Now()
		if _, err := plane.QueryDNS(context.Background(), dnsQuery(6, "example.org")); err != nil || time.Since(begun) >= lab.timing.hedge {
			t.Fatalf("%v after %s", err, time.Since(begun))
		}
		if lab.gateway.counts().Accepted != before+1 || plane.ctx.Err() != nil {
			t.Fatalf("streams opened: %d", lab.gateway.counts().Accepted-before)
		}
	})
	t.Run("an idle channel is closed and comes back", func(t *testing.T) {
		lab := newLab(t, "h2", "stream-one", labOptions{})
		lab.timing.resolving = 300 * time.Millisecond
		plane := started(t, lab)
		eventually(t, "idle channels end", func() bool { return lab.gateway.counts().Open == 0 })
		if _, err := plane.QueryDNS(context.Background(), dnsQuery(5, "example.org")); err != nil || plane.ctx.Err() != nil {
			t.Fatalf("after the pause: %v", err)
		}
	})
	t.Run("what is not a question is refused", func(t *testing.T) {
		lab := newLab(t, "h2", "stream-one", labOptions{})
		plane := lab.plane(t)
		for _, query := range [][]byte{nil, make([]byte, 11), make([]byte, dnsMessage+1)} {
			if _, err := plane.QueryDNS(context.Background(), query); !errors.Is(err, errDNS) {
				t.Fatalf("%d bytes: %v", len(query), err)
			}
		}
		if lab.protects.Load() != 0 {
			t.Fatal("a refused question opened a socket")
		}
	})
}
