package packetstream

import (
	"bytes"
	"errors"
	"fmt"
	"os"
	"testing"
	"time"

	"github.com/Joker20380/family_connect/carrier/reliablestream"
)

const second = time.Second

// road is a path with a little jitter that holds each packet until the next
// one, as the conference service does.
func road(megabits float64, trip time.Duration, loss float64) *path {
	return &path{rate: constant(megabits), depth: 16 * 1200, delay: trip / 2, jitter: 3 * time.Millisecond, loss: loss, holds: true}
}

func roads(count int, megabits float64, trip time.Duration, loss float64) []*path {
	var paths []*path
	for range count {
		paths = append(paths, road(megabits, trip, loss))
	}
	return paths
}

// between runs the world and returns the megabits a second that an end read.
func (world *world) between(end int, from, to time.Duration) float64 {
	world.test.Helper()
	world.run(from)
	before := world.read[end]
	world.run(to)
	return float64(world.read[end]-before) * 8 / 1e6 / (to - from).Seconds()
}

func (world *world) alive() {
	world.test.Helper()
	for end, engine := range world.ends {
		if engine.err != nil {
			world.test.Fatalf("end %d: %v", end, engine.err)
		}
	}
}

func (world *world) dropped() float64 {
	lost, passed := 0, 0
	for _, path := range world.paths[0] {
		lost, passed = lost+path.lost, passed+path.passed
	}
	return float64(lost) / float64(max(1, lost+passed))
}

// FC_PACKET_GRID=1 tries many more paths, which takes ten seconds.
func TestEachPathIsUsedToTheFull(test *testing.T) {
	speeds, trips, shares := []float64{0.6, 16}, []time.Duration{40, 200}, []float64{0, 0.06, 0.12}
	if os.Getenv("FC_PACKET_GRID") != "" {
		speeds, trips, shares = []float64{0.6, 2, 5, 16}, []time.Duration{40, 120, 300}, []float64{0, 0.02, 0.06, 0.12}
	}
	for _, queues := range []bool{false, true} {
		for _, megabits := range speeds {
			for _, trip := range trips {
				for _, loss := range shares {
					test.Run(fmt.Sprintf("queues=%v/%vMbit/%dms/loss=%v", queues, megabits, trip, loss), func(test *testing.T) {
						test.Parallel()
						forward := road(megabits, trip*time.Millisecond, loss)
						if queues {
							forward.queues, forward.depth = true, 0.3*forward.rate(0)
						}
						world := newWorld(test, 1, usual, []*path{forward}, roads(1, megabits, trip*time.Millisecond, loss))
						world.want[0] = always
						got := world.between(1, 4*second, 11*second)
						world.alive()
						best := megabits * (1 - loss) * float64(usual.Packet-headerSize-dataSize) / float64(usual.Packet+45)
						least := 0.85
						if megabits < 1 {
							least = 0.55
						}
						if got < least*best {
							test.Errorf("%.2f of %.2f Mbit/s", got, best)
						}
						if excess := world.dropped() - loss; excess > 0.12 && megabits >= 1 || excess > 0.25 {
							test.Errorf("%.0f%% of the packets were dropped, %.0f%% without us", 100*world.dropped(), 100*loss)
						}
					})
				}
			}
		}
	}
}

func TestSpeedFollowsThePath(test *testing.T) {
	for _, queues := range []bool{false, true} {
		for _, trip := range []time.Duration{60, 150} {
			test.Run(fmt.Sprintf("queues=%v/%dms", queues, trip), func(test *testing.T) {
				test.Parallel()
				forward := road(16, trip*time.Millisecond, 0.02)
				forward.rate = func(at time.Duration) float64 {
					if at > 8*second && at < 16*second {
						return 3e6 / 8
					}
					return 16e6 / 8
				}
				if queues {
					forward.queues, forward.depth = true, 300_000
				}
				world := newWorld(test, 2, usual, []*path{forward}, roads(1, 16, trip*time.Millisecond, 0.02))
				world.want[0] = always
				for _, part := range []struct {
					from, to time.Duration
					least    float64
				}{{4 * second, 8 * second, 12}, {11 * second, 16 * second, 2.2}, {23 * second, 27 * second, 12}} {
					if got := world.between(1, part.from, part.to); got < part.least {
						test.Errorf("%.1f Mbit/s from %v to %v", got, part.from, part.to)
					}
				}
				world.alive()
			})
		}
	}
}

func TestStreamSurvivesDifficultPaths(test *testing.T) {
	change := func(road *path, change func(*path)) []*path {
		change(road)
		return []*path{road}
	}
	for _, trip := range []time.Duration{60, 150} {
		for _, kind := range []struct {
			name          string
			forward, back []*path
			least         float64 // megabits a second
		}{
			// What the live service was seen to do: more packets a second, more loss.
			{"curve", change(road(0, trip*time.Millisecond, 0), func(path *path) {
				path.rate, path.curve = nil, func(packets float64) float64 {
					switch {
					case packets < 1000:
						return 0.05 * packets / 1000
					case packets < 1200:
						return 0.05 + 0.03*(packets-1000)/200
					case packets < 1400:
						return 0.08 + 0.12*(packets-1200)/200
					}
					return min(0.9, 0.2+0.6*(packets-1400)/600)
				}
			}), roads(1, 16, trip*time.Millisecond, 0.02), 8.5},
			{"lost answers", roads(1, 10, trip*time.Millisecond, 0.03), roads(1, 10, trip*time.Millisecond, 0.3), 8},
			{"bursts", change(road(10, trip*time.Millisecond, 0.05), func(path *path) { path.burst = 8 }), roads(1, 10, trip*time.Millisecond, 0.03), 6.5},
			{"overtaking", change(road(10, trip*time.Millisecond, 0.02), func(path *path) { path.jitter = 25 * time.Millisecond }), roads(1, 10, trip*time.Millisecond, 0.02), 8},
			{"jitter", change(road(10, trip*time.Millisecond, 0.02), func(path *path) { path.jitter, path.order = 40*time.Millisecond, true }), roads(1, 10, trip*time.Millisecond, 0.02), 8},
			{"radio wakes now and then", change(road(10, trip*time.Millisecond, 0.02), func(path *path) { path.clump, path.order = 20*time.Millisecond, true }),
				change(road(10, trip*time.Millisecond, 0.02), func(path *path) { path.clump, path.order = 20*time.Millisecond, true }), 8},
		} {
			test.Run(fmt.Sprintf("%s/%dms", kind.name, trip), func(test *testing.T) {
				test.Parallel()
				world := newWorld(test, 3, usual, kind.forward, kind.back)
				world.want[0] = always
				got := world.between(1, 4*second, 12*second)
				world.alive()
				if got < kind.least {
					test.Errorf("%.1f Mbit/s", got)
				}
			})
		}
	}
}

func TestBothWaysAtOnce(test *testing.T) {
	world := newWorld(test, 4, usual, roads(1, 10, 100*time.Millisecond, 0.03), roads(1, 10, 100*time.Millisecond, 0.03))
	world.want[0], world.want[1] = always, always
	there := world.between(1, 5*second, 15*second)
	back := float64(world.read[0]) * 8 / 1e6 / 15
	world.alive()
	if there < 7.5 || back < 6 {
		test.Fatalf("%.1f there, %.1f back", there, back)
	}
}

func TestSilenceIsSurvivedUntilItIsTooLong(test *testing.T) {
	for _, silence := range []time.Duration{second, 3 * second, 10 * second, 25 * second} {
		test.Run(silence.String(), func(test *testing.T) {
			test.Parallel()
			forward, back := road(16, 80*time.Millisecond, 0.02), road(16, 80*time.Millisecond, 0.02)
			out := func(at time.Duration) bool { return at > 6*second && at < 6*second+silence }
			forward.out, back.out = out, out
			world := newWorld(test, 5, usual, []*path{forward}, []*path{back})
			world.want[0] = always
			world.run(6*second + silence)
			if silence > usual.MaxAge {
				world.run(6*second + usual.MaxAge + second)
				for end, engine := range world.ends {
					if !errors.Is(engine.err, reliablestream.ErrExhausted) {
						test.Fatalf("end %d: %v", end, engine.err)
					}
				}
				return
			}
			if got := world.between(1, world.now+3*second, world.now+6*second); got < 11 {
				test.Errorf("%.1f Mbit/s after the silence", got)
			}
			world.alive()
		})
	}
}

func TestSeveralLanesAddUp(test *testing.T) {
	const trip = 80 * time.Millisecond
	dead := func(from time.Duration) func(time.Duration) bool {
		return func(at time.Duration) bool { return at >= from }
	}
	for _, kind := range []struct {
		name  string
		spoil func(forward, back *path)
		least float64
	}{
		{"three good", func(_, _ *path) {}, 38},
		{"one loses most", func(forward, back *path) { forward.loss, back.loss = 0.64, 0.64 }, 24},
		{"one never works", func(forward, back *path) { forward.out, back.out = dead(0), dead(0) }, 25},
		{"one is silent later", func(forward, back *path) { forward.out, back.out = dead(2*second), dead(2*second) }, 25},
		{"one hears nothing", func(_, back *path) { back.out = dead(0) }, 25},
	} {
		test.Run(kind.name, func(test *testing.T) {
			test.Parallel()
			forward, back := roads(3, 16, trip, 0.02), roads(3, 16, trip, 0.02)
			kind.spoil(forward[1], back[1])
			world := newWorld(test, 6, usual, forward, back)
			world.want[0] = always
			got := world.between(1, 3*second, 7*second)
			world.alive()
			if got < kind.least {
				test.Errorf("%.1f Mbit/s", got)
			}
			if longest := percentile(world.ages[1], 1); longest > 2*second {
				test.Errorf("something was %v on its way", longest)
			}
		})
	}
}

// A lane that comes back is used again.
func TestLaneReturns(test *testing.T) {
	const trip = 80 * time.Millisecond
	forward, back := roads(2, 16, trip, 0.02), roads(2, 16, trip, 0.02)
	out := func(at time.Duration) bool { return at > 4*second && at < 8*second }
	forward[1].out, back[1].out = out, out
	world := newWorld(test, 7, usual, forward, back)
	world.want[0] = always
	if got := world.between(1, 5*second, 8*second); got < 12 {
		test.Errorf("%.1f Mbit/s over one lane", got)
	}
	if got := world.between(1, 12*second, 16*second); got < 25 {
		test.Errorf("%.1f Mbit/s after the lane has returned", got)
	}
	world.alive()
}

// A short message among nothing else takes half a round trip, and when a part
// of it is lost, the sender finds out without the help of later packets. The
// service holds the last packet of each lane until something follows it.
func TestShortMessagesAreQuick(test *testing.T) {
	for _, message := range []struct {
		lanes, size int
		half        time.Duration // of the messages arrive within it
	}{{1, 200, 53 * time.Millisecond}, {1, 8192, 75 * time.Millisecond}, {3, 200, 53 * time.Millisecond}, {3, 1200, 53 * time.Millisecond}, {3, 8192, 60 * time.Millisecond}} {
		for _, loss := range []struct {
			share      float64
			most, last time.Duration // 95 and 99.5 % arrive within it
		}{{0, message.half + 5*time.Millisecond, message.half + 5*time.Millisecond}, {0.03, 260 * time.Millisecond, 500 * time.Millisecond}, {0.12, 700 * time.Millisecond, 1500 * time.Millisecond}} {
			test.Run(fmt.Sprintf("lanes=%d/bytes=%d/loss=%v", message.lanes, message.size, loss.share), func(test *testing.T) {
				test.Parallel()
				var ages []time.Duration
				for seed := range uint64(6) {
					world := newWorld(test, seed, usual, roads(message.lanes, 16, 100*time.Millisecond, loss.share), roads(message.lanes, 16, 100*time.Millisecond, loss.share))
					next := second
					world.want[0] = func(now time.Duration) int {
						if now < next {
							return 0
						}
						next += 300 * time.Millisecond
						return message.size
					}
					world.run(61 * second)
					world.alive()
					if len(world.ages[1]) < 190 {
						test.Fatalf("%d messages arrived", len(world.ages[1]))
					}
					ages = append(ages, world.ages[1]...)
				}
				half, most, last := percentile(ages, 0.5), percentile(ages, 0.95), percentile(ages, 0.995)
				test.Logf("half within %v, most within %v, nearly all within %v", half, most, last)
				if loss.share < 0.1 && half > message.half+2*time.Millisecond || most > loss.most || last > loss.last {
					test.Error("too slow")
				}
			})
		}
	}
}

// An idle stream says that it is alive and little else.
func TestIdleStreamStaysOpen(test *testing.T) {
	world := newWorld(test, 9, usual, roads(3, 16, 100*time.Millisecond, 0.1), roads(3, 16, 100*time.Millisecond, 0.1))
	world.run(600 * second)
	world.alive()
	for end, sent := range world.sent {
		if sent > 600*200 {
			test.Errorf("end %d sent %d bytes in ten idle minutes", end, sent)
		}
	}
}

func TestSlowReaderHoldsTheSenderBack(test *testing.T) {
	world := newWorld(test, 10, usual, roads(1, 50, 60*time.Millisecond, 0.02), roads(1, 50, 60*time.Millisecond, 0.02))
	world.want[0] = always
	world.run(3 * second)
	world.paused[1] = true
	world.run(15 * second)
	world.alive()
	receiver := world.ends[1]
	if receiver.stats.MaxBufferedBytes > usual.Window {
		test.Fatalf("%d bytes were kept", receiver.stats.MaxBufferedBytes)
	}
	if receiver.stats.BufferedBytes < usual.Window*9/10 {
		test.Fatalf("only %d bytes were kept", receiver.stats.BufferedBytes)
	}
	world.paused[1] = false
	if got := world.between(1, 17*second, 20*second); got < 10 {
		test.Errorf("%.1f Mbit/s after the pause", got)
	}
	world.alive()
}

// The memory of an end does not grow with the length of the session.
func TestMemoryIsBounded(test *testing.T) {
	world := newWorld(test, 11, usual, roads(1, 16, 60*time.Millisecond, 0.05), roads(1, 16, 60*time.Millisecond, 0.05))
	world.want[0] = always
	world.each = func(time.Duration) {
		for _, engine := range world.ends {
			lane := engine.lanes[0]
			if len(lane.sent) > 10000 || len(engine.segments) > 2*usual.Window/engine.segmentSize() || len(engine.seen[0].spans) > maxSpans || len(lane.control.intervals) > 200 {
				test.Fatalf("%d packets, %d segments, %d runs, %d intervals", len(lane.sent), len(engine.segments), len(engine.seen[0].spans), len(lane.control.intervals))
			}
		}
	}
	world.run(25 * second)
	world.alive()
}

// A peer that cuts the stream into single bytes cannot make an end keep much
// more than the bytes themselves.
func TestTinyPiecesCostLittle(test *testing.T) {
	world := newWorld(test, 15, usual, roads(1, 16, 60*time.Millisecond, 0), roads(1, 16, 60*time.Millisecond, 0))
	world.run(second)
	engine, number := world.ends[0], uint32(1<<20)
	start := engine.received
	piece := func(offset uint64) {
		number += 2
		engine.input(appendData(appendHeader(nil, engine.local, 0, number), offset, pattern(offset, 1)), world.clock())
	}
	const count = 100_000
	for offset := start + 1; offset < start+count; offset += 2 {
		piece(offset)
	}
	if len(engine.waiting) != usual.Window/leastPiece || engine.err != nil {
		test.Fatal(len(engine.waiting), engine.err)
	}
	for offset := start; offset < start+count; offset++ {
		piece(offset)
	}
	if engine.received != start+count || len(engine.waiting) != 0 || len(engine.ready) > count/readSize+1 || engine.err != nil {
		test.Fatal(engine.received-start, len(engine.waiting), len(engine.ready), engine.err)
	}
	for offset := start; offset < start+count; {
		data := engine.read(world.clock())
		if len(data) == 0 || len(data) > readSize || !bytes.Equal(data, pattern(offset, len(data))) {
			test.Fatal("wrong bytes at ", offset-start)
		}
		offset += uint64(len(data))
	}
}

func TestEndIsTold(test *testing.T) {
	world := newWorld(test, 12, usual, roads(1, 16, 60*time.Millisecond, 0), roads(1, 16, 60*time.Millisecond, 0))
	world.run(second)
	world.ends[1].input(world.ends[0].farewell(), world.clock())
	if !errors.Is(world.ends[1].err, reliablestream.ErrReset) {
		test.Fatal(world.ends[1].err)
	}
}

// Packets of others and of earlier sessions change nothing.
func TestForeignPacketsAreIgnored(test *testing.T) {
	world := newWorld(test, 13, usual, roads(1, 16, 60*time.Millisecond, 0), roads(1, 16, 60*time.Millisecond, 0))
	world.run(second)
	engine := world.ends[0]
	own := appendOpen(appendHeader(nil, 0, 0, 0), engine.local, 1<<20)
	other := appendOpen(appendHeader(nil, 0, 0, 0), 77, 1<<20)
	otherToUs := append(appendHeader(nil, 78, 0, 5), resetPart)
	garbage := []byte{9, 9, 9, 9}
	for _, raw := range [][]byte{own, other, otherToUs, garbage, nil} {
		stale := engine.stats.Stale
		engine.input(raw, world.clock())
		if engine.stats.Stale != stale+1 || engine.err != nil || engine.remote != world.ends[1].local {
			test.Fatalf("%x: %v", raw, engine.err)
		}
	}
}

func TestImpossibleNewsEndsTheSession(test *testing.T) {
	for name, raw := range map[string]func(to uint32) []byte{
		"an answer to a packet never sent": func(to uint32) []byte {
			return appendAck(appendHeader(nil, to, 0, 0), 0, 0, []span{{1, 1 << 30}}, 1000)
		},
		"more of the stream than there is": func(to uint32) []byte {
			return appendState(appendHeader(nil, to, 0, 0), 1<<40, 1<<40)
		},
		"data beyond the window": func(to uint32) []byte {
			return appendData(appendHeader(nil, to, 0, 1), 1<<40, []byte("x"))
		},
		"an unknown lane": func(to uint32) []byte {
			return appendAck(appendHeader(nil, to, 0, 0), 3, 0, []span{{1, 1}}, 1000)
		},
	} {
		world := newWorld(test, 14, usual, roads(1, 16, 60*time.Millisecond, 0), roads(1, 16, 60*time.Millisecond, 0))
		world.run(second)
		engine := world.ends[0]
		if engine.input(raw(engine.local), world.clock()); !errors.Is(engine.err, reliablestream.ErrProtocol) {
			test.Errorf("%s: %v", name, engine.err)
		}
	}
}
