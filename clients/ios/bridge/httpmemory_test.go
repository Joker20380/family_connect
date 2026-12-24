package bridge

import (
	"context"
	"io"
	"runtime"
	"sync/atomic"
	"testing"
	"time"

	"github.com/Joker20380/family_connect/carrier/wholedevice"
)

// The packet tunnel is ended by the system at about 50 MiB, whatever the device was
// doing. These tests measure what the streams of a session hold in the cases that
// decide it: a download nobody reads, an upload the network does not take, and
// connections that came and went.

// liveHeap is what is still in use after a collection, in bytes.
func liveHeap() int64 {
	runtime.GC()
	runtime.GC()
	var stats runtime.MemStats
	runtime.ReadMemStats(&stats)
	return int64(stats.HeapAlloc)
}

// settled waits until the gateway has stopped sending, and tells how much it sent.
func settled(lab *lab) int64 {
	sent := int64(-1)
	for {
		time.Sleep(400 * time.Millisecond)
		now := lab.gateway.counts().Bytes
		if now == sent {
			return sent
		}
		sent = now
	}
}

// An application that stops reading a download leaves it in the tunnel. The gateway
// may send what the receive window allows and no more; without the limits of
// httpSettings that is 4 MiB a stream over HTTP/2 and 2 MiB and more over HTTP/3.
func TestHTTPStalledStreamsHoldBoundedMemory(t *testing.T) {
	for _, kind := range labKinds {
		t.Run(kind.http+"/"+kind.mode, func(t *testing.T) {
			lab := newLab(t, kind.http, kind.mode, labOptions{})
			lab.gateway.target("198.51.100.9:443", "source", 16<<20)
			plane := started(t, lab)
			before, sent := liveHeap(), lab.gateway.counts().Bytes
			const count = 8
			for index := 0; index < count; index++ {
				stream, err := plane.Open(context.Background(), "198.51.100.9", 443)
				if err != nil {
					t.Fatal(err)
				}
				defer stream.Reset()
				var first [1]byte
				if _, err := io.ReadFull(stream, first[:]); err != nil {
					t.Fatal(err)
				}
			}
			each := (settled(lab) - sent) / count
			held := (liveHeap() - before) / count
			t.Logf("a stream nobody reads: the gateway sent %d KiB, the tunnel holds %d KiB", each>>10, held>>10)
			if each > httpWindow+(64<<10) {
				t.Fatalf("the gateway could send %d KiB into a stream nobody reads", each>>10)
			}
			if held > httpWindow*2 {
				t.Fatalf("a stream nobody reads holds %d KiB", held>>10)
			}
		})
	}
}

// An upload that the gateway does not take stops the device: what the tunnel accepts
// from it stays small in every mode, also in packet-up, which collects what it sends
// into requests.
func TestHTTPBlockedUploadsHoldBoundedMemory(t *testing.T) {
	for _, kind := range labKinds {
		t.Run(kind.http+"/"+kind.mode, func(t *testing.T) {
			lab := newLab(t, kind.http, kind.mode, labOptions{})
			lab.gateway.target("198.51.100.9:443", "stuck", 0)
			plane := started(t, lab)
			before := liveHeap()
			const count = 6
			block := make([]byte, 16<<10)
			progress := make(chan int, 1024)
			for index := 0; index < count; index++ {
				stream, err := plane.Open(context.Background(), "198.51.100.9", 443)
				if err != nil {
					t.Fatal(err)
				}
				defer stream.Reset()
				go func() {
					for {
						written, err := stream.Write(block)
						if err != nil {
							return
						}
						progress <- written
					}
				}()
			}
			// The device is stopped when nothing was accepted for a while.
			taken, quiet := 0, time.NewTimer(time.Second)
			for waiting := true; waiting; {
				select {
				case written := <-progress:
					taken += written
					quiet.Reset(time.Second)
					if taken > count*(256<<20) {
						t.Fatal("uploads are never stopped")
					}
				case <-quiet.C:
					waiting = false
				}
			}
			held := (liveHeap() - before) / count
			t.Logf("an upload nobody takes: %d KiB accepted from the device, the tunnel holds %d KiB", taken/count>>10, held>>10)
			// Measured: 0.1 MiB with one request for the whole upload, 0.5 MiB with many.
			if held > httpPost*6 {
				t.Fatalf("an upload nobody takes holds %d KiB", held>>10)
			}
		})
	}
}

// A connection that has ended leaves nothing behind, however it ended. A phone opens
// thousands of them in a day.
func TestHTTPClosedStreamsLeaveNothing(t *testing.T) {
	for _, kind := range labKinds {
		t.Run(kind.http+"/"+kind.mode, func(t *testing.T) {
			lab := newLab(t, kind.http, kind.mode, labOptions{})
			lab.gateway.target("198.51.100.8:443", "greeting", 0)
			plane := started(t, lab)
			const count = 40
			round := func() {
				var streams []wholedevice.Stream
				for index := 0; index < count; index++ {
					stream, err := plane.Open(context.Background(), "198.51.100.8", 443)
					if err != nil {
						t.Fatal(err)
					}
					streams = append(streams, stream)
					var answer [5]byte
					if _, err := stream.Write([]byte("hello")); err != nil {
						t.Fatal(err)
					}
					if _, err := io.ReadFull(stream, answer[:]); err != nil {
						t.Fatal(err)
					}
				}
				for index, stream := range streams {
					switch index % 3 {
					case 0: // the device or the session gave the connection up
						stream.Reset()
					case 1: // it ran its course
						stream.Close()
					default: // the device finished sending first
						stream.CloseWrite()
						stream.Close()
					}
				}
				time.Sleep(lab.timing.linger + lab.timing.halfOpen + 200*time.Millisecond)
			}
			round() // what the first connections of a session set up stays
			before := liveHeap()
			round()
			round()
			// Before the limits of httpSettings an HTTP/2 connection left about 50 KiB
			// for 45 to 300 seconds. What a transport still does for a connection in its
			// last moments is given a few seconds to end.
			var left int64
			var open int32
			for deadline := time.Now().Add(6 * time.Second); ; time.Sleep(200 * time.Millisecond) {
				left, open = (liveHeap()-before)/(2*count), httpFlows.count.Load()
				if (left <= 8<<10 && open <= 2) || time.Now().After(deadline) {
					break
				}
			}
			t.Logf("%d connections came and went: each leaves %d bytes", 2*count, left)
			if left > 8<<10 {
				t.Fatalf("a closed connection leaves %d KiB", left>>10)
			}
			if open > 2 {
				t.Fatalf("%d streams outlived their connections", open)
			}
		})
	}
}

// When memory runs short all the same, the guard ends connections instead of letting
// the system end the tunnel: first those that have held data longest, and when it is
// critical every one that holds any. A connection that is being used, and one that is
// merely idle, hold nothing and stay.
func TestHTTPGuardEndsTheStreamsThatHoldData(t *testing.T) {
	lab := newLab(t, "h2", "stream-one", labOptions{})
	lab.gateway.target("198.51.100.9:443", "source", 256<<20)
	lab.gateway.target("198.51.100.8:443", "silent", 0)
	lab.gateway.target("198.51.100.7:443", "stuck", 0)
	// The heap the guard sees: 60 units and 20 for every stream that holds data, or
	// whatever the test says.
	var plane *httpPlane
	var armed atomic.Bool
	var forced atomic.Uint64
	var collections atomic.Int32
	lab.memory = httpMemory{high: 190, critical: 500, every: 5 * time.Millisecond, settle: 40 * time.Millisecond,
		stalled: 150 * time.Millisecond, brief: 20 * time.Millisecond,
		collect: func() { collections.Add(1) },
		heap: func() uint64 {
			if !armed.Load() {
				return 0
			}
			if used := forced.Load(); used != 0 {
				return used
			}
			holding := uint64(0)
			plane.mu.Lock()
			for flow := range plane.flows {
				if stream := flow.stream.Load(); stream != nil && stream.holding() != 0 {
					holding++
				}
			}
			plane.mu.Unlock()
			return 60 + 20*holding
		}}
	events := make(chan string, 64)
	lab.event = func(name string) { events <- name }
	plane = started(t, lab)
	open := func(host string) *httpStream {
		stream, err := plane.Open(context.Background(), host, 443)
		if err != nil {
			t.Fatal(err)
		}
		t.Cleanup(func() { stream.Reset() })
		return stream.(*httpStream)
	}
	// A connection in use: its application takes everything, a little at a time.
	used := open("198.51.100.9")
	go func() {
		buffer := make([]byte, 4<<10)
		for {
			if _, err := used.Read(buffer); err != nil {
				return
			}
			time.Sleep(time.Millisecond)
		}
	}()
	// An idle one: nothing comes, and its application waits.
	idle := open("198.51.100.8")
	if _, err := idle.Write([]byte("hello")); err != nil {
		t.Fatal(err)
	}
	go idle.Read(make([]byte, 16))
	// Six downloads that their applications stopped reading, one after the other.
	var held []*httpStream
	for index := 0; index < 6; index++ {
		stream := open("198.51.100.9")
		var first [1]byte
		if _, err := io.ReadFull(stream, first[:]); err != nil {
			t.Fatal(err)
		}
		held = append(held, stream)
		time.Sleep(30 * time.Millisecond)
	}
	// And an upload that the gateway stopped taking.
	upload := open("198.51.100.7")
	go func() {
		block := make([]byte, 16<<10)
		for {
			if _, err := upload.Write(block); err != nil {
				return
			}
		}
	}()
	eventually(t, "the upload is held back", func() bool {
		since := upload.sending.Load()
		return since != 0 && time.Since(time.Unix(0, since)) > 200*time.Millisecond
	})
	ended := func() (count int) {
		for _, stream := range append([]*httpStream{used, idle, upload}, held...) {
			if stream.over() {
				count++
			}
		}
		return count
	}
	if ended() != 0 || collections.Load() != 0 || plane.dropped.Load() != 0 {
		t.Fatal("the guard acted on a heap that is small")
	}

	// Seven streams hold data: 200 units, over the mark. A quarter of them goes, the
	// two that have held longest, and that brings the heap under the mark.
	armed.Store(true)
	eventually(t, "the two oldest held streams are ended", func() bool { return held[0].over() && held[1].over() })
	time.Sleep(4 * lab.memory.settle)
	if ended() != 2 || plane.dropped.Load() != 2 || collections.Load() == 0 {
		t.Fatalf("%d streams ended, %d counted, %d collections", ended(), plane.dropped.Load(), collections.Load())
	}
	if _, err := held[0].Read(make([]byte, 1)); err == nil {
		t.Fatal("an ended stream still reads")
	}
	select {
	case name := <-events:
		for name == "answered" {
			name = <-events
		}
		if name != "memory" {
			t.Fatalf("event %q", name)
		}
	case <-time.After(time.Second):
		t.Fatal("ending streams for memory was not reported")
	}

	// Critical: everything that holds data goes at once. What is in use or idle stays.
	forced.Store(1000)
	eventually(t, "every held stream is ended", func() bool { return ended() == 7 })
	forced.Store(1)
	time.Sleep(4 * lab.memory.settle)
	if used.over() || idle.over() || plane.dropped.Load() != 7 {
		t.Fatalf("streams that hold nothing were ended: %v %v, %d counted", used.over(), idle.over(), plane.dropped.Load())
	}
	// None of this says anything about the gateway, and the session goes on.
	plane.mu.Lock()
	failures := plane.failures
	plane.mu.Unlock()
	if failures != 0 || plane.ctx.Err() != nil {
		t.Fatalf("ending streams for memory counted against the gateway: %d", failures)
	}
	open("198.51.100.8")
}
