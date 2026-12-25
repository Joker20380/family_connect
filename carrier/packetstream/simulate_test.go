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
	// A conference service passes the packets of a sender on at about twice
	// the speed that the sender had on average lately, so its speed follows
	// the sender: follows times what arrived within memory, at least floor and
	// at most rate. What is faster waits, as with queues.
	follows float64
	memory  time.Duration
	floor   float64
	recent  []offered
	volume  float64
	free    time.Duration
	tokens  float64
	last    time.Duration
	pace    float64 // packets a second, smoothed
	losing  bool
	held    []byte
	passed  int
	lost    int
}

// offered is what a path was given to carry.
type offered struct {
	at   time.Duration
	size float64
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
		if path.follows > 0 {
			path.recent, path.volume = append(path.recent, offered{world.now, size}), path.volume+size
			for world.now-path.recent[0].at > path.memory {
				path.volume -= path.recent[0].size
				path.recent = path.recent[1:]
			}
			rate = min(rate, max(path.floor, path.follows*path.volume/path.memory.Seconds()))
		}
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

// followed is a path through a conference service the way the model of
// Telemost in carrier/telemost has it: the service passes on twice what the
// sender gave it within the last two seconds, at least 0.3 and at most 6
// Mbit/s, and what is faster waits.
func followed(oneWay time.Duration) *path {
	return &path{rate: constant(6), queues: true, depth: 30 * 6e6 / 8, delay: oneWay, jitter: 3 * time.Millisecond, holds: true,
		follows: 2, memory: 2 * second, floor: 0.3e6 / 8}
}

// limited is a path that drops what is above so many Mbit/s.
func limited(megabits float64, oneWay time.Duration) *path {
	return &path{rate: constant(megabits), depth: 16 * 1200, delay: oneWay, jitter: 3 * time.Millisecond, holds: true}
}

// measured loads two ends in the order of mesh-speed: single blocks for three
// seconds, then all that goes towards the device for so long, and when the
// last of it has arrived, all that goes back. It returns the Mbit/s of both,
// without the first second of each, as the program counts them.
func measured(test *testing.T, seed uint64, towards, back *path, first, then time.Duration) (down, up float64) {
	world := newWorld(test, seed, usual, []*path{towards}, []*path{back})
	quiet, turned := 3*second, time.Duration(0)
	next := time.Duration(0)
	world.want[0] = func(now time.Duration) int {
		switch {
		case now >= quiet+first:
			return 0
		case now >= quiet:
			return 16 << 10
		case now < next:
			return 0
		}
		next += 200 * time.Millisecond
		return 8192
	}
	world.want[1] = func(now time.Duration) int {
		if turned == 0 || now >= turned+then {
			return 0
		}
		return 16 << 10
	}
	var counted [2]uint64
	world.each = func(now time.Duration) {
		if turned == 0 && now >= quiet+first && world.read[1] == world.written[0] {
			turned = now
		}
		if now <= quiet+second {
			counted[1] = world.read[1]
		}
		if turned == 0 || now <= turned+second {
			counted[0] = world.read[0]
		}
	}
	world.run(quiet + first)
	down = float64(world.read[1]-counted[1]) * 8 / 1e6 / (first - second).Seconds()
	for turned == 0 && world.now < quiet+first+time.Minute {
		world.run(world.now + second)
	}
	if turned == 0 {
		test.Fatal("what was sent towards the device never arrived")
	}
	world.run(turned + then)
	return down, float64(world.read[0]-counted[0]) * 8 / 1e6 / (then - second).Seconds()
}

// TestTheWayBackIsFoundInTime is the measurement of 25 December, where a room
// of Telemost carried 3.91 Mbit/s towards the device and then 0.39 from it:
// forty seconds one way and fifteen the other, with half a second on the way.
// The lane that sends second meets a service that has heard nothing from it
// but acknowledgements, so it passes little on at first. That must not look
// like the limit of the path.
func TestTheWayBackIsFoundInTime(test *testing.T) {
	const oneWay = 480 * time.Millisecond // an 8 KB block alone takes 500 ms then
	for seed := uint64(1); seed <= 8; seed++ {
		// The service opens as fast as the lane sends, so fifteen seconds are
		// enough for more than half of what the path carries in the end.
		down, up := measured(test, seed, followed(oneWay), followed(oneWay), 40*second, 15*second)
		test.Logf("a service that follows the sender, seed %d: %.2f Mbit/s towards the device, %.2f back", seed, down, up)
		if down < 4.5 || up < 3 || up < 0.66*down {
			test.Errorf("seed %d: %.2f Mbit/s towards the device and %.2f back through a service that follows the sender", seed, down, up)
		}
		// Where the limit is the same at any time, both ways are alike.
		down, up = measured(test, seed, limited(4.2, oneWay), limited(4.2, oneWay), 40*second, 15*second)
		test.Logf("a path of 4.2 Mbit/s, seed %d: %.2f Mbit/s towards the device, %.2f back", seed, down, up)
		if down < 0.8*4.2 || up < 0.7*4.2 {
			test.Errorf("seed %d: %.2f Mbit/s towards the device and %.2f back on a path of 4.2", seed, down, up)
		}
	}
}
