package tcpforward

import (
	"bytes"
	"context"
	"fmt"
	"testing"
	"time"
)

// handMux is a mux without workers: the test fills the stream queues and asks
// the scheduler for one DATA frame after another.
func handMux(batch bool, queues ...[]int) *Mux {
	mux := &Mux{streams: make(map[uint32]*MuxStream)}
	if batch {
		mux.batchSend = func(context.Context, [][]byte) error { return nil }
	}
	for index, sizes := range queues {
		stream := &MuxStream{mux: mux, id: uint32(index + 1)}
		for _, size := range sizes {
			stream.send = append(stream.send, muxFrame{dataFrame, stream.id, make([]byte, size)})
		}
		mux.streams[stream.id] = stream
		mux.order = append(mux.order, stream.id)
	}
	return mux
}

func pickAll(mux *Mux) string {
	var picked string
	for {
		frame, ok := mux.pickLocked(true)
		if !ok {
			return picked
		}
		picked += fmt.Sprintf(" %d:%d", frame.id, len(frame.payload))
	}
}

func TestMuxSchedulerSendsShortFramesAhead(test *testing.T) {
	const whole, half = MaxData, MaxData / 2
	for _, sample := range []struct {
		name     string
		batch    bool
		queues   [][]int
		expected string
	}{
		// Two short frames leave ahead of the whole ones. The third would make
		// more than one frame's worth, so a whole frame goes first.
		{"short first", false, [][]int{{whole, whole, whole}, {whole, whole}, {300}, {half, half, 100}},
			fmt.Sprintf(" 3:300 4:%d 1:%d 4:%d 4:100 2:%d 1:%d 2:%d 1:%d", half, whole, half, whole, whole, whole, whole)},
		// Short frames take turns among themselves. With no whole frame between
		// them, the round-robin order is all that is left after one frame's worth.
		{"short only", false, [][]int{{5000, 5000, 5000}, {5000, 5000}, {5000, 5000}}, " 1:5000 2:5000 3:5000 1:5000 2:5000 3:5000 1:5000"},
		{"half a frame is short", false, [][]int{{half + 1}, {half}}, fmt.Sprintf(" 2:%d 1:%d", half, half+1)},
		{"half a batch frame is short", true, [][]int{{batchFrame/2 + 1}, {batchFrame / 2}}, fmt.Sprintf(" 2:%d 1:%d", batchFrame/2, batchFrame/2+1)},
		{"whole frames keep their order", true, [][]int{{batchFrame, batchFrame}, {batchFrame}, {batchFrame, batchFrame}},
			fmt.Sprintf(" 1:%[1]d 2:%[1]d 3:%[1]d 1:%[1]d 3:%[1]d", batchFrame)},
	} {
		test.Run(sample.name, func(test *testing.T) {
			if picked := pickAll(handMux(sample.batch, sample.queues...)); picked != sample.expected {
				test.Fatalf("picked%s, expected%s", picked, sample.expected)
			}
		})
	}
}

// A short frame behind a FIN or behind another frame of its stream does not
// overtake it, and nothing but DATA leaves on a DATA turn.
func TestMuxSchedulerKeepsStreamOrder(test *testing.T) {
	mux := handMux(false, []int{MaxData}, []int{MaxData, 10})
	mux.streams[1].send = append(mux.streams[1].send, muxFrame{finFrame, 1, nil})
	mux.streams[3] = &MuxStream{mux: mux, id: 3, send: []muxFrame{{finFrame, 3, nil}, {dataFrame, 3, make([]byte, 10)}}}
	mux.order = append(mux.order, 3)
	if picked := pickAll(mux); picked != fmt.Sprintf(" 1:%[1]d 2:%[1]d 2:10", MaxData) {
		test.Fatalf("picked%s", picked)
	}
	if frame, ok := mux.pickLocked(false); !ok || frame.kind != finFrame {
		test.Fatal("FIN lost its turn")
	}
}

// settle waits until the mux has reached the state a test needs.
func settle(test *testing.T, mux *Mux, reached func() bool) {
	test.Helper()
	for deadline := time.Now().Add(5 * time.Second); ; time.Sleep(time.Millisecond) {
		mux.mu.Lock()
		ready := reached()
		mux.mu.Unlock()
		if ready {
			return
		}
		if time.Now().After(deadline) {
			test.Fatal("the mux did not reach the expected state")
		}
	}
}

// Three downloads are waiting with whole frames when a request arrives on a
// fourth stream. It is the next frame on the wire, not the fourth.
func TestMuxShortFrameOvertakesWaitingBulk(test *testing.T) {
	for _, mode := range []struct {
		name  string
		batch bool
		frame int
	}{{"plain", false, MaxData}, {"batch", true, batchFrame}} {
		test.Run(mode.name, func(test *testing.T) {
			ctx, client, peer := scriptedClient(test, mode.batch, MuxWindow)
			var bulk []*MuxStream
			for range 3 {
				bulk = append(bulk, scriptedOpen(test, ctx, client, peer))
			}
			quick := scriptedOpen(test, ctx, client, peer)
			written := make(chan error, 4)
			write := func(stream *MuxStream, payload []byte) {
				go func() {
					_, err := stream.Write(payload)
					written <- err
				}()
			}
			// The session writer takes the first frame of the first stream and
			// waits for the peer to read it. The other two streams then queue a
			// whole frame each, and the request arrives last.
			write(bulk[0], pattern(2*mode.frame))
			settle(test, client, func() bool {
				waiting := 0
				for _, frame := range bulk[0].send {
					waiting += len(frame.payload)
				}
				return int(bulk[0].sent)-waiting == mode.frame
			})
			write(bulk[1], pattern(2*mode.frame))
			write(bulk[2], pattern(2*mode.frame))
			settle(test, client, func() bool { return len(bulk[1].send) == 1 && len(bulk[2].send) == 1 })
			request := pattern(300)
			write(quick, request)
			settle(test, client, func() bool { return len(quick.send) == 1 })
			if first := peer.recv(); first.kind != dataFrame || first.id != bulk[0].id || len(first.payload) != mode.frame {
				test.Fatalf("frame on the wire: stream %d, %d bytes", first.id, len(first.payload))
			}
			if second := peer.recv(); second.id != quick.id || !bytes.Equal(second.payload, request) {
				test.Fatalf("stream %d sent %d bytes ahead of the request", second.id, len(second.payload))
			}
			for range 5 {
				if frame := peer.recv(); frame.kind != dataFrame || len(frame.payload) != mode.frame {
					test.Fatalf("stream %d sent %d bytes", frame.id, len(frame.payload))
				}
			}
			for range 4 {
				if err := <-written; err != nil {
					test.Fatal(err)
				}
			}
		})
	}
}

// Three streams that never stop sending short frames do not stop a download:
// for every whole frame at most one frame's worth of short ones leaves ahead,
// and each of them has its own turn besides.
func TestMuxShortFramesDoNotStarveBulk(test *testing.T) {
	for _, mode := range []struct {
		name  string
		batch bool
		frame int
	}{{"plain", false, MaxData}, {"batch", true, batchFrame}} {
		test.Run(mode.name, func(test *testing.T) {
			ctx, client, peer := scriptedClient(test, mode.batch, MuxWindow)
			bulk := scriptedOpen(test, ctx, client, peer)
			var chatty []*MuxStream
			for range 3 {
				chatty = append(chatty, scriptedOpen(test, ctx, client, peer))
			}
			go bulk.Write(pattern(64 * mode.frame))
			for _, stream := range chatty {
				go func() {
					for payload := pattern(2000); ; {
						if _, err := stream.Write(payload); err != nil {
							return
						}
					}
				}()
			}
			whole, short, ahead := 0, 0, false
			for since := 0; whole < 48; {
				// The download always has a frame waiting or on the wire, so
				// it never misses its turn because its writer was not running.
				settle(test, client, func() bool {
					waiting := 0
					for _, frame := range bulk.send {
						waiting += len(frame.payload)
					}
					return waiting > 0 || int(bulk.sent)-waiting > whole*mode.frame
				})
				frame := peer.recv()
				if frame.kind != dataFrame {
					test.Fatalf("unexpected frame kind %d", frame.kind)
				}
				peer.credit(frame.id, len(frame.payload))
				if frame.id != bulk.id {
					short, since = short+len(frame.payload), since+len(frame.payload)
					if since > mode.frame+3*2000 {
						test.Fatalf("%d bytes of short frames after %d whole frames", since, whole)
					}
					continue
				}
				// More than the three turns of the round-robin came between two
				// whole frames: short frames did leave ahead.
				ahead = ahead || since > 3*2000
				whole, since = whole+1, 0
			}
			// With batching the three streams have one frame each to offer per
			// batch, which is no more than their turns.
			if !ahead && !mode.batch {
				test.Fatal("no short frame left ahead of its turn")
			}
		})
	}
}
