package packetstream

import (
	"bytes"
	"container/heap"
	"math/rand/v2"
	"slices"
	"sync"
	"testing"
	"time"
)

// A path is one direction of one lane as the conference service and the radio
// make it. It either drops what is above its rate or lets it wait.
type path struct {
	rate   func(at time.Duration) float64 // bytes a second, nil for any
	depth  float64                        // bytes let through at once, or that may wait
	queues bool
	delay  time.Duration
	jitter time.Duration
	loss   float64
	order  bool          // nothing overtakes
	clump  time.Duration // the radio wakes up so often
	latest time.Duration
	burst  float64                       // average length of a loss, 1 or less for single packets
	curve  func(packets float64) float64 // share lost at so many packets a second
	out    func(at time.Duration) bool   // nothing passes
	holds  bool                          // a packet waits for the next one unless it was the last
	free   time.Duration
	tokens float64
	last   time.Duration
	pace   float64 // packets a second, smoothed
	losing bool
	held   []byte
	passed int
	lost   int
}

type arrival struct {
	at    time.Duration
	order int
	end   int
	lane  int
	raw   []byte
}

type arrivalQueue []arrival

func (queue arrivalQueue) Len() int { return len(queue) }
func (queue arrivalQueue) Less(i, j int) bool {
	return queue[i].at < queue[j].at || queue[i].at == queue[j].at && queue[i].order < queue[j].order
}
func (queue arrivalQueue) Swap(i, j int)   { queue[i], queue[j] = queue[j], queue[i] }
func (queue *arrivalQueue) Push(value any) { *queue = append(*queue, value.(arrival)) }
func (queue *arrivalQueue) Pop() any {
	last := len(*queue) - 1
	value := (*queue)[last]
	*queue = (*queue)[:last]
	return value
}

// world runs two ends without waiting for the clock.
type world struct {
	test    *testing.T
	random  *rand.Rand
	base    time.Time
	now     time.Duration
	ends    [2]*engine
	paths   [2][]*path // paths[0] leads from ends[0]
	queue   arrivalQueue
	order   int
	late    time.Duration // how late a goroutine may wake up
	wake    [2]time.Duration
	want    [2]func(now time.Duration) int // how many bytes an end wants to write now
	written [2]uint64
	read    [2]uint64
	marks   [2][]mark
	ages    [2][]time.Duration // from each write until all of it is read
	paused  [2]bool
	each    func(now time.Duration)
	idle    int    // wake-ups that had nothing to do
	sent    [2]int // bytes on the wire
}

// mark is one write.
type mark struct {
	end uint64
	at  time.Duration
}

func constant(megabits float64) func(time.Duration) float64 {
	return func(time.Duration) float64 { return megabits * 1e6 / 8 }
}

func newWorld(test *testing.T, seed uint64, config Config, forward, back []*path) *world {
	world := &world{test: test, random: rand.New(rand.NewPCG(seed, 7)), base: time.Unix(1_000_000, 0), late: time.Millisecond}
	world.paths = [2][]*path{forward, back}
	for end := range world.ends {
		world.ends[end] = newEngine(config, len(forward), uint32(end+1)*1000+uint32(seed), world.base)
		for _, path := range world.paths[end] {
			path.tokens = path.depth
		}
	}
	return world
}

func (world *world) clock() time.Time { return world.base.Add(world.now) }

// pattern is what the stream holds at the offset.
func pattern(offset uint64, size int) []byte {
	const period = 65521
	noise.once.Do(func() {
		noise.bytes = make([]byte, period)
		rand.NewChaCha8([32]byte{7}).Read(noise.bytes)
		noise.bytes = append(noise.bytes, noise.bytes...)
	})
	start := int(offset % period)
	return noise.bytes[start : start+size]
}

var noise struct {
	once  sync.Once
	bytes []byte
}

func (world *world) forward(end, lane int, raw []byte, more bool) {
	path := world.paths[end][lane]
	world.sent[end] += len(raw) + 45
	raw = append([]byte(nil), raw...)
	if !path.holds {
		world.carry(path, end, lane, raw)
		return
	}
	if path.held != nil {
		world.carry(path, end, lane, path.held)
		path.held = nil
	}
	if more || world.random.Float64() < path.loss {
		path.held = raw // The empty frame that follows may be lost as well.
		return
	}
	world.carry(path, end, lane, raw)
}

func (world *world) carry(path *path, end, lane int, raw []byte) {
	size := float64(len(raw) + 45)
	elapsed := (world.now - path.last).Seconds()
	path.last = world.now
	path.pace += (1/max(elapsed, 1e-4) - path.pace) * min(1, elapsed/0.2)
	lost := path.out != nil && path.out(world.now)
	if path.burst > 1 {
		// Two states: a loss lasts burst packets, and the share stays the same.
		if path.losing {
			path.losing = world.random.Float64() >= 1/path.burst
		} else {
			path.losing = world.random.Float64() < path.loss/(1-path.loss)/path.burst
		}
		lost = lost || path.losing
	} else {
		lost = lost || world.random.Float64() < path.loss
	}
	if path.curve != nil {
		lost = lost || world.random.Float64() < path.curve(path.pace)
	}
	at := world.now
	if path.rate != nil {
		rate := path.rate(world.now)
		if path.queues {
			path.free = max(path.free, world.now)
			if (path.free-world.now).Seconds()*rate > path.depth {
				lost = true
			} else {
				path.free += time.Duration(size / rate * float64(time.Second))
				at = path.free
			}
		} else {
			path.tokens = min(path.depth, path.tokens+elapsed*rate)
			if path.tokens < size {
				lost = true
			} else if !lost {
				path.tokens -= size
			}
		}
	}
	if lost {
		path.lost++
		return
	}
	path.passed++
	at += path.delay
	if path.jitter > 0 {
		at += time.Duration(world.random.Float64() * float64(path.jitter))
	}
	if path.clump > 0 {
		at = (at + path.clump - 1) / path.clump * path.clump
	}
	if path.order {
		at = max(at, path.latest)
		path.latest = at
	}
	world.order++
	heap.Push(&world.queue, arrival{at: at, order: world.order, end: 1 - end, lane: lane, raw: raw})
}

// work lets an end write, read and send all it can at this moment.
func (world *world) work(end int) {
	engine := world.ends[end]
	for engine.err == nil {
		if want := world.want[end]; want != nil {
			for engine.writable() {
				size := min(want(world.now), 16<<10)
				if size == 0 {
					break
				}
				data := pattern(world.written[end], size)
				world.written[end] += uint64(size)
				world.marks[end] = append(world.marks[end], mark{world.written[end], world.now})
				engine.write(data)
			}
		}
		for !world.paused[end] {
			data := engine.read(world.clock())
			if data == nil {
				break
			}
			if !bytes.Equal(data, pattern(world.read[end], len(data))) {
				world.test.Fatalf("%v: end %d read something wrong from %d on", world.now, end, world.read[end])
			}
			world.read[end] += uint64(len(data))
			for other := 1 - end; len(world.marks[other]) > 0 && world.marks[other][0].end <= world.read[end]; {
				world.ages[end] = append(world.ages[end], world.now-world.marks[other][0].at)
				world.marks[other] = world.marks[other][1:]
			}
		}
		lane, raw, more, ok := engine.poll(world.clock())
		if !ok {
			break
		}
		if len(raw) > engine.config.Packet {
			world.test.Fatalf("a packet of %d bytes", len(raw))
		}
		world.forward(end, lane, raw, more)
	}
}

func (world *world) run(until time.Duration) {
	world.test.Helper()
	for world.now < until {
		next := until
		if len(world.queue) > 0 {
			next = min(next, world.queue[0].at)
		}
		for end, engine := range world.ends {
			if engine.err != nil {
				continue
			}
			at := engine.deadline().Sub(world.base)
			if world.want[end] != nil {
				at = min(at, world.now+20*time.Millisecond) // the writer looks again
			}
			if at <= world.wake[end] {
				at = world.wake[end]
			}
			next = min(next, max(at, world.now))
		}
		if next == world.now && world.now > 0 {
			next += 10 * time.Microsecond
			if world.idle++; world.idle > 1000 {
				world.test.Fatalf("%v: an end wakes up again and again", world.now)
			}
		} else {
			world.idle = 0
		}
		world.now = next
		for end := range world.ends {
			world.wake[end] = world.now + time.Duration(world.random.Float64()*float64(world.late))
		}
		for len(world.queue) > 0 && world.queue[0].at <= world.now {
			arrival := heap.Pop(&world.queue).(arrival)
			if engine := world.ends[arrival.end]; engine.err == nil {
				engine.input(arrival.raw, world.clock())
			}
		}
		for end := range world.ends {
			world.work(end)
		}
		if world.each != nil {
			world.each(world.now)
		}
	}
}

func always(time.Duration) int { return 16 << 10 }

func percentile(values []time.Duration, share float64) time.Duration {
	if len(values) == 0 {
		return 0
	}
	sorted := slices.Clone(values)
	slices.Sort(sorted)
	return sorted[int(share*float64(len(sorted)-1))]
}

var usual = Config{Packet: 1136, Window: 4 << 20, Start: 1_500_000 / 8, Ceiling: 20_000_000 / 8, MaxAge: 20 * time.Second}
