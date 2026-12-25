package packetstream

import (
	"math"
	"time"
)

// A controller finds how fast one lane may send. The conference service drops
// what is above its limit, a phone's radio queues it instead, and both lose
// some packets at any speed. So neither a loss nor a longer round trip is a
// verdict alone. The controller sends in intervals of about one round trip and
// asks of each how much of it was carried:
//
//	carried = sent * share that arrived / how much longer it took to arrive
//	          / share that arrives at a speed known to work
//
// A probe sends one interval faster. If all of it was carried, its speed is on
// trial until the next intervals have shown that it was no lucky moment. While
// a probe is on its way the lane settles a little slower, which empties the
// queue it may have built and measures the loss that has nothing to do with
// speed. When more is lost than that for long enough, or a queue stays, the
// speed goes back to what was carried. If that helps nothing, the speed was not
// the reason, and the lane returns to it.
//
// A conference service also passes on no more than about twice what the sender
// gave it lately. To a lane that was silent the path looks narrow, and it opens
// while the lane sends. So while the lane looks for its speed, a probe that was
// not carried says how wide the path is at that moment, not how wide it gets:
// the lane keeps the speed it has unless packets were lost, and looks on for as
// long as each probe is carried much faster than the one before.
const (
	slowest     = 12 << 10 // bytes a second
	restDivisor = 2        // a lane that was silent starts from this part of its speed

	shortInterval = 40 * time.Millisecond
	longInterval  = 250 * time.Millisecond
	mostInterval  = time.Second
	fewPackets    = 12 // that an interval needs while the lane looks for its speed
	usualPackets  = 24 // and later

	shortPause = 250 * time.Millisecond
	longPause  = 3 * time.Second

	tripPeriod = 10 * time.Second // the shortest round trip of one to two of them counts

	usualLoss       = 0.02 // assumed before any is measured
	usualLossWeight = 20   // packets that the assumption is worth
	lossMemory      = 300  // packets that decide what is usual
	largestLoss     = 0.3  // more is never put down to a bad radio
	allowedLoss     = 0.06 // more than usual that does not matter yet
	allowedRuns     = 0.1  // the same when every packet of a long run counts
	manyRuns        = 60   // lost packets above it that are too many
	countedRun      = 2    // packets lost in a row that say something about the speed
	smallLoss       = 0.05 // more than this is checked at half the speed now and then
	checkPeriod     = 2 * time.Second
	longCheckPeriod = 10 * time.Second

	drainPeriod = 300 * time.Millisecond // a queue must become shorter within it

	// longestQueue is the most that the packets of a lane may wait on a long
	// path before that counts as a queue. The service throws away at the next
	// key frame what has waited longer than about a third of a second.
	longestQueue = 250 * time.Millisecond
)

type phase uint8

const (
	cruising phase = iota
	probing
	settling
	resting
)

type tripSample struct {
	sent time.Time
	trip time.Duration
}

// interval is a stretch of sending at one speed.
type interval struct {
	phase   phase
	rate    float64
	first   time.Time
	last    time.Time
	length  time.Duration // how long it should be
	enough  int           // and how many packets it needs
	ended   bool
	judged  bool
	starved bool // there was not always something to send
	packets int
	bytes   int
	tail    int // bytes of the last packet
	open    int // packets whose fate is unknown
	lost    int
	run     int // the longest run of lost ones
	trips   []tripSample
}

func (i *interval) losses() losses {
	return losses{i.lost, i.lost - max(0, min(i.run, i.lost)-countedRun)}
}

// losses counts lost packets. A radio loses many in a row now and then, which
// says little about the speed. So the longest run of an interval is forgiven
// but for its beginning.
type losses struct{ all, counted int }

func (value *losses) add(other losses) {
	value.all += other.all
	value.counted += other.counted
}

// suspicion adds up the packets lost beyond the usual share. It returns to
// nothing by itself when the share is usual.
type suspicion struct {
	excess   float64 // counted losses
	runs     float64 // all of them
	packets  int
	losses   losses
	bytes    float64
	duration time.Duration
}

// blame is what the speed was taken back for.
type blame struct {
	rate    float64
	lost    float64
	long    bool          // with every packet of a long run
	trip    time.Duration // the shortest since then, set when the reason was a queue
	at      time.Time     // when a packet took it
	packets int
	losses  losses
}

type controller struct {
	rate      float64 // bytes a second that the lane is known to carry
	start     float64
	ceiling   float64
	gain      float64 // of the next probe
	searching bool    // the path may carry much more than the lane has found
	reach     float64 // what it carried of the last probe while the lane looked for its speed
	lossy     float64 // counted losses while the lane settled
	runs      float64 // all of them
	settled   float64 // of so many packets
	trips     [2]time.Duration
	tripSince time.Time
	stale     bool          // the shortest round trip must be measured again
	check     time.Time     // when to see whether half the speed loses as much
	checks    time.Duration // and how long until the next time

	current   *interval
	intervals []*interval // that have not been judged
	probe     *interval   // that has not been judged
	hurry     bool        // the current interval has nothing left to tell
	pause     time.Duration
	resume    time.Time // when to probe again
	trial     float64   // the speed before the last rise, until the new one is proven
	rose      time.Time // the last rise
	doubt     suspicion
	blamed    *blame
	reduced   time.Time // when the speed was last taken back
}

func newController(start, ceiling int) controller {
	return controller{rate: float64(start), start: float64(start), ceiling: float64(ceiling), gain: 2, searching: true, pause: shortPause, checks: checkPeriod}
}

// state names what the lane does about its speed: it looks for it after a
// start or a silence, it has taken it back and waits to see whether that
// helped, it sends one interval faster, slower to empty a queue, at half the
// speed to see what is lost anyway, or it keeps the speed it has found.
func (control *controller) state() string {
	switch current := control.current; {
	case control.blamed != nil:
		return "back"
	case current != nil && !current.ended && current.phase == probing:
		return "probe"
	case control.searching:
		return "search"
	case current != nil && !current.ended && current.phase == settling:
		return "settle"
	case current != nil && !current.ended && current.phase == resting:
		return "check"
	}
	return "keep"
}

func (control *controller) share(lost float64) float64 {
	return min(largestLoss, (lost+usualLoss*usualLossWeight)/(control.settled+usualLossWeight))
}

// base is the share of packets lost at a speed the lane is known to carry.
func (control *controller) base() float64 { return control.share(control.lossy) }

func (control *controller) learn(packets int, lost losses) {
	if float64(lost.counted) > largestLoss*float64(max(packets, usualPackets)) {
		return
	}
	keep := max(0, 1-float64(packets)/lossMemory)
	control.lossy, control.runs = control.lossy*keep+float64(lost.counted), control.runs*keep+float64(lost.all)
	control.settled = control.settled*keep + float64(packets)
}

// relearn takes what these packets say for the whole truth.
func (control *controller) relearn(packets int, lost losses) {
	control.lossy, control.runs, control.settled = 0, 0, 0
	control.learn(packets, lost)
}

// speed is the pace of the current interval in bytes a second.
func (control *controller) speed() float64 {
	if control.current == nil {
		return control.rate
	}
	return control.current.rate
}

// trip is the shortest round trip measured lately, zero before the first.
func (control *controller) trip() time.Duration {
	if control.trips[0] == 0 || control.trips[1] != 0 && control.trips[1] < control.trips[0] {
		return control.trips[1]
	}
	return control.trips[0]
}

func (control *controller) observeTrip(trip time.Duration, now time.Time) {
	if elapsed := now.Sub(control.tripSince); elapsed >= tripPeriod {
		// A queue that never empties would pass for a longer way.
		control.stale = control.trips[1] != 0 && control.trips[0] > control.trips[1]+control.trips[1]/8+5*time.Millisecond
		control.trips[1], control.trips[0], control.tripSince = control.trips[0], 0, now
		if elapsed >= 2*tripPeriod {
			control.trips[1], control.stale = 0, false
		}
	}
	if control.trips[0] == 0 || trip < control.trips[0] {
		control.trips[0] = trip
	}
}

// room is how many bytes may be on their way. The pace alone decides while the
// path keeps up. When it does not, this ends the sending.
func (control *controller) room() int {
	trip := control.trip()
	if trip == 0 {
		trip = longInterval
	}
	return int(control.speed()*(2*trip+100*time.Millisecond).Seconds()) + 8<<10
}

func (control *controller) over(now time.Time) bool {
	i := control.current
	elapsed := now.Sub(i.first)
	return control.hurry || i.starved || elapsed >= i.length && i.packets >= i.enough || elapsed >= mostInterval
}

// next returns the interval that a packet sent now belongs to. backlog says
// that there is enough to send for a probe.
func (control *controller) next(now time.Time, backlog bool) *interval {
	if control.current != nil {
		if !control.over(now) {
			return control.current
		}
		control.current.ended = true
		control.settle(now)
	}
	control.hurry = false
	trip := control.trip()
	i := &interval{first: now, rate: control.rate, length: min(max(trip, shortInterval), longInterval), enough: usualPackets}
	switch {
	case control.probe != nil || control.blamed != nil:
		i.phase = settling
		switch {
		case control.blamed != nil && control.blamed.trip != 0:
			i.rate *= 0.5 // The path is busy with the queue all the same.
		case !control.searching:
			i.rate *= 0.8
		}
	case control.stale || !control.searching && control.base() > smallLoss && !now.Before(control.check):
		control.stale, control.check = false, now.Add(control.checks)
		i.phase, i.rate, i.length = resting, 0.5*i.rate, i.length+shortInterval
	case backlog && !now.Before(control.resume) && (control.searching || control.doubt.excess == 0):
		i.phase = probing
		control.probe = i
		i.rate = min(i.rate*control.gain, control.ceiling)
		if control.searching {
			i.length, i.enough = max(i.length/2, shortInterval), fewPackets
		}
	}
	i.rate = max(i.rate, slowest)
	control.current = i
	control.intervals = append(control.intervals, i)
	return i
}

func (i *interval) sent(size int, now time.Time) {
	i.packets++
	i.open++
	i.bytes += size
	i.tail, i.last = size, now
}

// starve notes that the lane could have sent more and had nothing.
func (control *controller) starve() {
	if control.current != nil {
		control.current.starved = true
	}
}

// arrived notes a packet that has arrived, though it may have passed for lost.
func (control *controller) arrived(i *interval, missing bool) {
	switch {
	case i.judged:
	case missing:
		i.lost--
	default:
		i.open--
	}
}

// missed notes a lost packet, the last of so many in a row.
func (control *controller) missed(i *interval, run int) {
	if !i.judged {
		i.open--
		i.lost++
		i.run = max(i.run, run)
	}
}

// measured takes one round trip of a packet of the interval.
func (control *controller) measured(i *interval, sent time.Time, trip time.Duration, now time.Time) {
	control.observeTrip(trip, now)
	if !i.judged {
		i.trips = append(i.trips, tripSample{sent, trip})
	}
}

// interrupted forgets what the lane was doing when it fell silent.
func (control *controller) interrupted(now time.Time) {
	for _, i := range control.intervals {
		i.judged = true
	}
	control.intervals, control.current, control.probe, control.blamed = nil, nil, nil, nil
	control.rate = max(min(control.rate, control.start), control.rate/restDivisor)
	control.searching, control.reach, control.gain, control.pause, control.resume = true, 0, 2, shortPause, now
	control.trial, control.doubt = 0, suspicion{}
}

// settle judges the intervals whose every packet has arrived or is lost.
func (control *controller) settle(now time.Time) {
	for len(control.intervals) > 0 && control.intervals[0].ended && control.intervals[0].open == 0 {
		i := control.intervals[0]
		control.intervals = control.intervals[1:]
		i.judged = true
		control.judge(i, now)
		i.trips = nil
	}
}

func least(trips []tripSample) time.Duration {
	var value time.Duration
	for _, sample := range trips {
		if value == 0 || sample.trip < value {
			value = sample.trip
		}
	}
	return value
}

// growth is how much longer the last packets of the interval took than the
// first ones. The shortest of several round trips tells: a radio that sends
// now and then makes some longer, a queue makes all of them longer.
func (i *interval) growth() time.Duration {
	third := len(i.trips) / 3
	growth := least(i.trips[len(i.trips)-third:]) - least(i.trips[:third])
	if growth < 5*time.Millisecond {
		return 0
	}
	return growth
}

func (control *controller) judge(i *interval, now time.Time) {
	if i == control.probe {
		control.probe = nil
		control.probed(i, now)
		return
	}
	if i.first.Before(control.reduced) {
		return // It was sent at a speed already taken back.
	}
	if blamed := control.blamed; blamed != nil && blamed.trip != 0 {
		control.drained(i, now)
		return
	} else if blamed != nil {
		control.acquit(i, now)
		return
	}
	if i.phase == resting {
		control.compare(i, now)
		return
	}
	if i.phase == settling && !control.searching {
		control.learn(i.packets, i.losses())
	}
	control.suspect(i, now)
	if control.trial > 0 && control.blamed == nil && i.phase == cruising && control.doubt.excess == 0 {
		// The new speed holds.
		control.trial, control.resume = 0, now
		control.pause = max(control.pause/2, shortPause)
	}
}

// speeds returns how fast the interval was sent and how much of that was
// carried, when the base share is lost anyway.
func (i *interval) speeds(base float64) (sent, carried float64) {
	duration := i.last.Sub(i.first).Seconds()
	if duration <= 0 {
		return 0, 0
	}
	sent = float64(i.bytes-i.tail) / duration
	return sent, sent * (1 - float64(i.losses().counted)/float64(i.packets)) / (1 + i.growth().Seconds()/duration) / (1 - base)
}

func (control *controller) probed(i *interval, now time.Time) {
	sent, carried := i.speeds(control.base())
	reach := control.reach
	if control.searching {
		control.reach = carried
	}
	switch {
	case i.starved || i.packets < fewPackets/2 || sent < 1.1*control.rate:
		// Nothing was tested. The next probe waits for enough to send.
		control.resume, control.reach = now, reach
	case carried >= 0.9*sent:
		control.hurry, control.rose, control.resume = true, now, now
		if !control.searching {
			control.gain = min(control.gain+0.25, 2)
			control.trial = control.rate
			control.resume = now.Add(longPause) // unless it is proven sooner
		}
		control.rate = min(sent, control.ceiling)
		if control.rate >= control.ceiling/1.05 {
			control.resume = now.Add(longPause)
		}
	case control.searching && carried >= 1.5*control.rate:
		control.rate, control.resume, control.hurry = carried, now, true
	case control.searching && carried >= 1.5*reach:
		// Less than the lane sent, but much more than the last time: the path
		// is opening, and the next probe tells more.
		control.rate, control.resume, control.hurry = i.lowered(control.rate, carried), now, true
	default:
		if control.searching {
			control.searching = false
			control.rate = i.lowered(control.rate, carried)
		} else {
			// The fewer packets, the less the number says.
			better := max(0.97*min(carried, sent)-control.rate, 0)
			control.rate += better * min(1, float64(i.packets)/100)
			control.pause = min(2*control.pause, longPause)
		}
		control.gain, control.resume = 1.25, now.Add(control.pause)
	}
	control.rate = max(control.rate, slowest)
}

// lowered is the speed of a lane after a probe that was not carried while it
// looked for its speed. Only lost packets say that the speed it had was too
// much. A queue alone may be the service that has not followed the lane yet,
// and if it stays, the intervals after the probe show it.
func (i *interval) lowered(rate, carried float64) float64 {
	if i.losses().counted == 0 {
		return rate
	}
	return min(rate, max(carried, 0.5*rate))
}

// compare tells whether what passes for the usual loss is one. If half the
// speed loses much less, the lane has been too fast all the time.
func (control *controller) compare(i *interval, now time.Time) {
	base, packets := control.base(), float64(i.packets)
	if i.packets < fewPackets || float64(i.losses().counted) >= base*packets-1.5*math.Sqrt(base*(1-base)*packets) {
		control.checks = min(2*control.checks, longCheckPeriod)
		return
	}
	control.relearn(i.packets, i.losses())
	control.checks = checkPeriod
	control.back(0.95*control.rate*(1-base)/(1-control.base()), now)
}

// back lowers the speed.
func (control *controller) back(rate float64, now time.Time) {
	control.rate = max(min(control.rate, rate), control.rate/5, slowest)
	if now.Sub(control.rose) < 2*longPause {
		// The last probe was mistaken.
		control.pause = min(2*control.pause, longPause)
	}
	control.searching, control.gain, control.trial = false, 1.25, 0
	control.reduced, control.resume, control.hurry = now, now.Add(control.pause), true
	control.doubt = suspicion{}
}

// suspect takes the speed back when the lane loses more than usual for some
// time or a queue has built up.
func (control *controller) suspect(i *interval, now time.Time) {
	base, usual, doubt := control.base(), control.share(control.runs), &control.doubt
	doubt.excess = max(0, doubt.excess+float64(i.losses().counted)-float64(i.packets)*(base+allowedLoss))
	doubt.runs = max(0, doubt.runs+float64(i.lost)-float64(i.packets)*(usual+allowedRuns))
	doubt.packets += i.packets
	doubt.losses.add(i.losses())
	doubt.bytes += float64(i.bytes)
	doubt.duration += i.last.Sub(i.first) + time.Duration(float64(i.tail)/i.rate*float64(time.Second))
	trip, shortest := control.trip(), least(i.trips)
	queue := i.phase == cruising && !i.starved && shortest > trip+max(50*time.Millisecond, min(trip/2, longestQueue))
	crowded, long := doubt.excess > 2+3*math.Sqrt(50*base*(1-base)), doubt.runs > manyRuns
	if !queue && !crowded && !long {
		if doubt.excess == 0 && doubt.runs == 0 {
			*doubt = suspicion{}
		}
		return
	}
	blamed := &blame{rate: control.rate, at: now}
	var reduced float64
	if crowded || long {
		if blamed.lost = float64(doubt.losses.counted) / float64(doubt.packets); !crowded {
			blamed.long, blamed.lost, base = true, float64(doubt.losses.all)/float64(doubt.packets), usual
		}
		reduced = 0.95 * doubt.bytes / doubt.duration.Seconds() * (1 - blamed.lost) / (1 - base)
	} else {
		_, carried := i.speeds(base)
		reduced = 0.95 * carried
		blamed.trip = time.Hour
	}
	control.blamed = blamed
	control.back(reduced, now)
}

// drained waits until the queue is gone.
func (control *controller) drained(i *interval, now time.Time) {
	shortest, trip := least(i.trips), control.trip()
	switch blamed := control.blamed; {
	case shortest == 0:
		return
	case shortest <= trip+max(10*time.Millisecond, trip/4):
	case shortest < blamed.trip-5*time.Millisecond:
		blamed.trip, blamed.at = shortest, i.first
		return
	case i.first.Sub(blamed.at) < drainPeriod:
		return
	default:
		// At half the speed it does not shrink: the way itself has become longer.
		control.trips, control.tripSince = [2]time.Duration{shortest}, now
		control.resume = now
	}
	control.blamed, control.hurry = nil, true
}

// acquit decides whether the lower speed has helped against the losses.
func (control *controller) acquit(i *interval, now time.Time) {
	blamed := control.blamed
	blamed.packets += i.packets
	blamed.losses.add(i.losses())
	if blamed.packets < usualPackets {
		return
	}
	control.blamed, control.hurry = nil, true
	base, lost := control.base(), float64(blamed.losses.counted)/float64(blamed.packets)
	if blamed.long {
		base, lost = control.share(control.runs), float64(blamed.losses.all)/float64(blamed.packets)
	}
	if lost > largestLoss || lost < base+0.7*(blamed.lost-base) {
		control.learn(blamed.packets, blamed.losses)
		return
	}
	// As much is lost at the lower speed.
	control.relearn(blamed.packets, blamed.losses)
	control.rate, control.resume = max(control.rate, blamed.rate), now
}
