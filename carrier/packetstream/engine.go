package packetstream

import (
	"math"
	"time"

	"github.com/Joker20380/family_connect/carrier/reliablestream"
	"github.com/Joker20380/family_connect/carrier/sessiontrace"
)

const (
	openInterval    = 200 * time.Millisecond // between the calls of an end that has not been answered
	refreshInterval = 2 * time.Second        // an idle end still says where it stands
	shortAckDelay   = 5 * time.Millisecond
	longAckDelay    = 20 * time.Millisecond
	reordered       = 3 // later packets that must arrive before one counts as lost
	silent          = 2 // timeouts after which a lane is out of use until something arrives
	calmPeriod      = 5 * time.Second
	firstProbe      = 400 * time.Millisecond
	longestProbe    = time.Second
	queueTime       = 25 * time.Millisecond // of unsent bytes, so that a short message soon has its turn
	leastQueue      = 4 << 10
	soon            = 4 * time.Millisecond // a packet that follows within it pushes the one before
	leastPiece      = 256                  // bytes on average that pieces behind a gap must have to fill the window
)

// Config bounds one stream.
type Config struct {
	Packet  int           // the longest packet that the link takes
	Window  int           // bytes kept for the reader and behind a gap
	Start   int           // bytes a second that a lane begins with
	Ceiling int           // and never exceeds
	MaxAge  time.Duration // how long nothing may arrive
}

func (config Config) valid() bool {
	return config.Packet >= 256 && config.Packet <= 1400 && config.Window >= 64<<10 && config.Window <= maxWindow &&
		config.Start >= slowest && config.Ceiling >= config.Start && config.MaxAge >= time.Second && config.MaxAge <= time.Minute
}

// segment is a piece of the stream as it was cut for its first packet.
type segment struct {
	offset  uint64
	data    []byte
	first   time.Time // when it was sent for the first time
	copies  int       // packets on their way that carry it
	queued  bool      // waits to be sent again
	arrived bool
}

type fate uint8

const (
	unknown fate = iota
	missing
	delivered
)

type sentPacket struct {
	at       time.Time
	size     int
	fate     fate
	run      int // packets lost in a row up to this one
	segment  *segment
	interval *interval
}

// lane is the sending side of one path.
type lane struct {
	control   controller
	sent      []sentPacket // in the order of their numbers
	first     uint32       // the number of sent[0]
	largest   uint32       // that has arrived
	inflight  int
	smoothed  time.Duration
	variation time.Duration
	latest    time.Duration
	pace      time.Time     // when the next packet may leave
	last      time.Time     // when the last packet that wants an answer left
	suspect   time.Time     // when the oldest doubtful packet counts as lost
	patience  time.Duration // how much later than others a packet may come
	calm      time.Time     // when to try with less of it
	probes    int           // timeouts since the last answer
	proven    bool          // something has come over the lane or was answered on it
	owed      int           // packets to send although no answer comes
	repeated  uint64
	packets   uint64
	losses    uint64
}

// engine is the state of one end. Every call carries the time, so that a
// simulation can run it as fast as it likes.
type engine struct {
	config    Config
	local     uint32
	remote    uint32
	confirmed bool // the peer has used our name
	proven    bool // one of the lanes is
	asked     bool // the lanes that were not have been asked
	started   time.Time
	heard     time.Time
	lanes     []*lane
	buffer    []byte
	err       error
	lost      sessiontrace.Event // tells more about ErrExhausted

	unsent   []byte // lies at the end of storage
	storage  []byte
	next     uint64 // offset of unsent
	base     uint64 // everything before it has arrived
	limit    uint64 // the peer takes nothing beyond it
	segments []*segment
	repeats  []*segment // in the order of the stream

	received uint64
	consumed uint64
	told     uint64
	waiting  map[uint64][]byte
	ready    [][]byte
	seen     [maxLanes]arrivals
	due      [maxLanes]bool

	openAt    time.Time
	calls     int // packets that only told our name
	ackAt     time.Time
	refreshAt time.Time
	announce  bool // the news in the next acknowledgement must arrive

	stats reliablestream.Stats
}

func newEngine(config Config, lanes int, local uint32, now time.Time) *engine {
	engine := &engine{config: config, local: local, started: now, heard: now, openAt: now, refreshAt: now.Add(refreshInterval),
		buffer: make([]byte, 0, config.Packet), waiting: make(map[uint64][]byte), told: uint64(config.Window)}
	for range lanes {
		engine.lanes = append(engine.lanes, &lane{control: newController(config.Start, config.Ceiling), first: 1})
	}
	return engine
}

func (engine *engine) segmentSize() int {
	if !engine.confirmed {
		return engine.config.Packet - headerSize - openSize - dataSize
	}
	return engine.config.Packet - headerSize - dataSize
}

// begin writes the header of a packet to the peer, and who we are as long as
// it may not know.
func (engine *engine) begin(lane int, number uint32) []byte {
	raw := appendHeader(engine.buffer[:0], engine.remote, lane, number)
	if !engine.confirmed {
		raw = appendOpen(raw, engine.local, engine.config.Window)
	}
	return raw
}

// queueLimit is how many unsent bytes are taken from the writer.
func (engine *engine) queueLimit() int {
	var rate float64
	for _, lane := range engine.lanes {
		rate += lane.control.rate
	}
	return max(leastQueue, int(rate*queueTime.Seconds()))
}

func (engine *engine) writable() bool {
	return engine.remote != 0 && len(engine.unsent) < engine.queueLimit()
}

func (engine *engine) write(data []byte) {
	if len(engine.unsent)+len(data) > cap(engine.unsent) {
		// Start again from the beginning, which has been sent long ago.
		if size := len(engine.unsent) + len(data); size > cap(engine.storage) {
			engine.storage = make([]byte, 0, 2*size)
		}
		engine.unsent = append(engine.storage[:0], engine.unsent...)
	}
	engine.unsent = append(engine.unsent, data...)
}

// read returns the next bytes that are ready, or nothing.
func (engine *engine) read(now time.Time) []byte {
	if len(engine.ready) == 0 {
		return nil
	}
	data := engine.ready[0]
	engine.ready[0] = nil
	engine.ready = engine.ready[1:]
	engine.consumed += uint64(len(data))
	engine.stats.BufferedBytes -= len(data)
	if engine.consumed+uint64(engine.config.Window)-engine.told >= uint64(engine.config.Window/4) {
		engine.announce = true
		engine.hasten(now)
	}
	return data
}

func (engine *engine) hasten(at time.Time) {
	if engine.ackAt.IsZero() || at.Before(engine.ackAt) {
		engine.ackAt = at
	}
}

func (engine *engine) fail(err error) {
	if engine.err == nil {
		engine.err = err
	}
}

// exhausted ends a stream whose peer cannot be reached any more. The phone
// connects again by itself only after a loss that is told like this.
func (engine *engine) exhausted(reason string, now time.Time) {
	if engine.err != nil {
		return
	}
	engine.err = reliablestream.ErrExhausted
	age := func(since time.Time) uint64 { return uint64(max(0, now.Sub(since).Milliseconds())) }
	flow := engine.flow()
	engine.lost = sessiontrace.Event{Stage: "CARRIER", State: "FAILED", Reason: reason, CloseSource: "RELIABLE_EXHAUSTION",
		ReliablePending: uint64(len(engine.segments)), ReliableACKAgeMS: age(engine.heard), Delivery: &sessiontrace.Delivery{Flow: &flow}}
	if len(engine.segments) > 0 {
		engine.lost.ReliableAgeMS = age(engine.segments[0].first)
	}
}

func (engine *engine) flow() sessiontrace.Flow {
	return sessiontrace.Flow{SendBase: engine.base, SendNext: engine.next, ReceiveNext: engine.received,
		Pending: uint32(len(engine.segments)), Buffered: uint32(len(engine.waiting))}
}

// input takes one packet that the veil has opened.
func (engine *engine) input(raw []byte, now time.Time) {
	value, ok := decode(raw)
	if !ok || value.open && value.from == engine.local || value.to != engine.local && !(value.open && value.to == 0) ||
		value.open && engine.remote != 0 && value.from != engine.remote {
		engine.stats.Stale++
		return
	}
	if value.open {
		if engine.remote == 0 {
			engine.remote, engine.limit = value.from, uint64(value.window)
			engine.openAt = now
		}
		if value.to == 0 {
			engine.openAt = now // The peer has not heard us yet.
		} else {
			engine.hasten(now)
		}
	}
	if engine.remote == 0 {
		engine.stats.Stale++ // It will be repeated once we know its sender.
		return
	}
	engine.heard = now
	if value.lane < len(engine.lanes) {
		engine.lanes[value.lane].proven, engine.proven = true, true
	}
	if value.to == engine.local {
		engine.confirmed = true
	}
	if value.reset {
		engine.fail(reliablestream.ErrReset)
		return
	}
	if value.state {
		if value.received > engine.next {
			engine.fail(reliablestream.ErrProtocol)
			return
		}
		engine.limit = max(engine.limit, value.limit)
		for _, segment := range engine.segments {
			if segment.offset+uint64(len(segment.data)) > value.received {
				break
			}
			segment.arrived = true
		}
	}
	for _, ack := range value.acks {
		engine.acknowledged(ack, now)
	}
	engine.release()
	if len(value.data) > 0 && value.offset > engine.received && len(engine.waiting) >= engine.config.Window/leastPiece {
		engine.stats.Stale++ // As if it was lost: many tiny pieces cost more than their bytes.
		return
	}
	if value.number != 0 {
		engine.stats.DataReceived++
		if !engine.seen[value.lane].add(value.number, now) {
			engine.stats.Duplicates++
		}
		engine.due[value.lane] = true
		engine.hasten(now.Add(engine.ackDelay()))
	}
	if len(value.data) > 0 {
		engine.accept(value.offset, value.data)
	}
}

func (engine *engine) ackDelay() time.Duration {
	delay := longAckDelay
	for _, lane := range engine.lanes {
		delay = min(delay, lane.smoothed/8)
	}
	return max(delay, shortAckDelay)
}

func (engine *engine) accept(offset uint64, data []byte) {
	end := offset + uint64(len(data))
	switch _, held := engine.waiting[offset]; {
	case end <= engine.received || held:
		engine.stats.Duplicates++
		return
	case offset < engine.received || end > engine.told:
		engine.fail(reliablestream.ErrProtocol)
		return
	}
	engine.stats.BufferedBytes += len(data)
	engine.stats.MaxBufferedBytes = max(engine.stats.MaxBufferedBytes, engine.stats.BufferedBytes)
	data = append([]byte(nil), data...)
	if offset > engine.received {
		if len(engine.waiting) == 0 {
			engine.stats.Gaps++
		}
		engine.waiting[offset] = data
		engine.stats.Reordered++
		engine.stats.WithheldBytes += uint64(len(data))
		engine.stats.ReorderHighWater = max(engine.stats.ReorderHighWater, len(engine.waiting))
		return
	}
	for ok := true; ok; data, ok = engine.waiting[engine.received] {
		delete(engine.waiting, engine.received)
		if last := len(engine.ready) - 1; last >= 0 && len(engine.ready[last])+len(data) <= readSize {
			engine.ready[last] = append(engine.ready[last], data...)
		} else {
			engine.ready = append(engine.ready, data)
		}
		engine.received += uint64(len(data))
		engine.stats.DeliveredBytes += uint64(len(data))
	}
}

func (engine *engine) acknowledged(news ack, now time.Time) {
	if news.lane >= len(engine.lanes) {
		engine.fail(reliablestream.ErrProtocol)
		return
	}
	lane, largest := engine.lanes[news.lane], news.spans[0].last
	lane.proven, engine.proven = true, true
	if largest >= lane.first+uint32(len(lane.sent)) {
		engine.fail(reliablestream.ErrProtocol)
		return
	}
	engine.stats.ACKReceived++
	if len(news.spans) > 1 {
		engine.stats.SACKReceived++
	}
	if largest >= lane.first {
		if packet := &lane.sent[largest-lane.first]; packet.fate == unknown {
			lane.measure(max(now.Sub(packet.at)-news.delay, 100*time.Microsecond))
			if lane.probes < 2 {
				lane.control.measured(packet.interval, packet.at, lane.latest, now)
			}
		}
	}
	for _, span := range news.spans {
		if span.last < lane.first {
			break
		}
		for number := max(span.first, lane.first); number <= span.last; number++ {
			packet := &lane.sent[number-lane.first]
			if packet.fate == delivered {
				continue
			}
			if lane.probes >= silent {
				lane.control.interrupted(now)
			}
			lane.control.arrived(packet.interval, packet.fate == missing)
			if packet.fate == unknown {
				lane.inflight -= packet.size
				if packet.segment != nil {
					packet.segment.copies--
				}
			} else if lane.probes < silent {
				// It was only late. The next ones may be, too.
				late := now.Sub(packet.at) - lane.smoothed
				lane.patience = min(max(lane.patience, late+late/4), lane.smoothed)
				lane.calm = now.Add(calmPeriod)
			}
			lane.probes, lane.owed = 0, 0
			packet.fate = delivered
			if packet.segment != nil {
				packet.segment.arrived = true
			}
		}
	}
	lane.largest = max(lane.largest, largest)
	engine.detect(lane, now, false)
	lane.control.settle(now)
}

func (lane *lane) measure(trip time.Duration) {
	lane.latest = trip
	if lane.smoothed == 0 {
		lane.smoothed, lane.variation = trip, trip/2
		return
	}
	lane.variation = (3*lane.variation + (lane.smoothed - trip).Abs()) / 4
	lane.smoothed = (7*lane.smoothed + trip) / 8
}

// detect finds packets that are lost: enough later ones have arrived, or one
// later has and they are overdue. Where packets overtake each other it waits
// longer. all gives up everything that is on its way.
func (engine *engine) detect(lane *lane, now time.Time, all bool) {
	lane.suspect = time.Time{}
	if lane.patience > 0 && now.After(lane.calm) {
		lane.patience, lane.calm = lane.patience/2, now.Add(calmPeriod)
		if lane.patience < time.Millisecond {
			lane.patience = 0
		}
	}
	trip := max(lane.smoothed, lane.latest)
	overdue := max(trip+max(trip/8, lane.patience), 2*time.Millisecond)
	run := 0
	for index := range lane.sent {
		number := lane.first + uint32(index)
		packet := &lane.sent[index]
		if number >= lane.largest && !all {
			break
		}
		if packet.fate != unknown {
			if run = 0; packet.fate == missing {
				run = packet.run
			}
			continue
		}
		due := packet.at.Add(overdue)
		if !all && now.Before(due) && (lane.largest-number < reordered || lane.patience > 0) {
			if lane.suspect.IsZero() {
				lane.suspect = due
			}
			run = 0
			continue
		}
		run++
		packet.fate, packet.run = missing, run
		lane.inflight -= packet.size
		lane.losses++
		lane.control.missed(packet.interval, run)
		if segment := packet.segment; segment != nil {
			segment.copies--
			engine.again(segment)
		} else {
			engine.announce = true
			engine.hasten(now)
		}
	}
	keep, count := max(time.Second, 4*lane.smoothed), 0
	for _, packet := range lane.sent {
		if packet.fate == unknown || packet.fate == missing && now.Sub(packet.at) < keep {
			break
		}
		count++
	}
	clear(lane.sent[:count])
	lane.sent, lane.first = lane.sent[count:], lane.first+uint32(count)
}

// again queues a segment that no packet carries any more.
func (engine *engine) again(value *segment) {
	if value.arrived || value.queued || value.copies > 0 {
		return
	}
	value.queued = true
	index := len(engine.repeats)
	for index > 0 && engine.repeats[index-1].offset > value.offset {
		index--
	}
	engine.repeats = append(engine.repeats, nil)
	copy(engine.repeats[index+1:], engine.repeats[index:])
	engine.repeats[index] = value
}

// release forgets the beginning of the stream that has arrived.
func (engine *engine) release() {
	count := 0
	for count < len(engine.segments) && engine.segments[count].arrived {
		engine.base += uint64(len(engine.segments[count].data))
		engine.segments[count] = nil
		count++
	}
	engine.segments = engine.segments[count:]
}

// probeAt is when the lane stops waiting for an answer.
func (lane *lane) probeAt() time.Time {
	if lane.inflight == 0 && lane.probes == 0 {
		return time.Time{}
	}
	wait := firstProbe
	if lane.smoothed > 0 {
		wait = max(lane.smoothed, lane.latest) + max(4*lane.variation, 10*time.Millisecond) + longAckDelay + 5*time.Millisecond
	}
	return lane.last.Add(min(wait<<min(lane.probes, 6), max(wait, longestProbe)))
}

func reached(at, now time.Time) bool { return !at.IsZero() && !now.Before(at) }

// tick does what is due by the clock alone.
func (engine *engine) tick(now time.Time) {
	switch gone := now.Sub(engine.heard) >= engine.config.MaxAge; {
	case gone && engine.remote == 0:
		engine.exhausted("RELIABLE_HANDSHAKE_TIMEOUT", now)
	case gone:
		engine.exhausted("RELIABLE_IDLE_TIMEOUT", now)
	case len(engine.segments) > 0 && now.Sub(engine.segments[0].first) >= engine.config.MaxAge:
		engine.exhausted("RELIABLE_FRAME_TIMEOUT", now)
	}
	if engine.err != nil || engine.remote == 0 {
		return
	}
	for _, lane := range engine.lanes {
		if reached(lane.suspect, now) {
			engine.detect(lane, now, false)
			lane.control.settle(now)
		}
		if reached(lane.probeAt(), now) {
			engine.stats.Timeouts++
			lane.last = now
			lane.probes++
			lane.owed = 2
			if lane.probes >= silent {
				// Another lane may bring it.
				engine.detect(lane, now, true)
			}
		}
	}
	if reached(engine.refreshAt, now) {
		engine.hasten(now)
	}
}

// pending reports whether there is anything of the stream to send.
func (engine *engine) pending() bool { return engine.waits(1) }

// waits reports whether there are as many packets to send.
func (engine *engine) waits(count int) bool {
	for _, segment := range engine.repeats {
		if segment.arrived {
			continue
		}
		if count--; count == 0 {
			return true
		}
	}
	return engine.next < engine.limit && min(uint64(len(engine.unsent)), engine.limit-engine.next) > uint64((count-1)*engine.segmentSize())
}

// usable reports whether the lane may carry something new. The first timeout
// often means a short loss, so a lane that is alone goes on. A lane that has
// never brought or delivered anything waits while another one has: the peer
// may not be in its room, and what is sent there would be waited for.
func (engine *engine) usable(lane *lane) bool {
	return lane.inflight < lane.control.room() && (lane.probes == 0 || lane.probes < silent && len(engine.lanes) == 1) &&
		(lane.proven || !engine.proven)
}

// follows reports whether another packet leaves on the lane soon. The other
// lanes take theirs first.
func (engine *engine) follows(index int, now time.Time) bool {
	lane, count := engine.lanes[index], 1
	if !engine.usable(lane) || lane.pace.Sub(now) > soon {
		return false
	}
	for other, rival := range engine.lanes {
		if other == index || !engine.usable(rival) {
			continue
		}
		next := rival.pace
		if earliest := now.Add(-soon); next.Before(earliest) {
			next = earliest
		}
		if ahead := lane.pace.Sub(next); ahead >= 0 {
			count += 1 + int(ahead.Seconds()*rival.control.speed())/engine.config.Packet
		}
	}
	return engine.waits(count)
}

// take returns the segment to send next.
func (engine *engine) take(now time.Time) *segment {
	for len(engine.repeats) > 0 {
		segment := engine.repeats[0]
		engine.repeats[0] = nil
		engine.repeats = engine.repeats[1:]
		segment.queued = false
		if !segment.arrived {
			engine.stats.Retransmissions++
			engine.stats.RetransmittedBytes += uint64(len(segment.data))
			return segment
		}
	}
	size := min(len(engine.unsent), engine.segmentSize())
	if engine.next < engine.limit {
		size = int(min(uint64(size), engine.limit-engine.next))
	} else {
		size = 0
	}
	if size == 0 {
		return nil
	}
	value := &segment{offset: engine.next, data: append([]byte(nil), engine.unsent[:size]...), first: now}
	engine.unsent = engine.unsent[size:]
	engine.next += uint64(size)
	engine.segments = append(engine.segments, value)
	engine.stats.DataSent++
	engine.stats.SendHighWater = max(engine.stats.SendHighWater, len(engine.segments))
	return value
}

// poll returns the next packet to send now and its lane. more says that
// another one follows soon on the same lane.
func (engine *engine) poll(now time.Time) (index int, raw []byte, more, ok bool) {
	engine.tick(now)
	if engine.err != nil {
		return 0, nil, false, false
	}
	if reached(engine.openAt, now) {
		engine.openAt = time.Time{}
		if !engine.confirmed {
			engine.openAt = now.Add(openInterval)
		}
		engine.calls++
		index := engine.calls % len(engine.lanes)
		return index, appendOpen(appendHeader(engine.buffer[:0], engine.remote, index, 0), engine.local, engine.config.Window), false, true
	}
	if engine.remote == 0 {
		return 0, nil, false, false
	}
	if reached(engine.ackAt, now) {
		index, raw := engine.answer(now)
		return index, raw, false, true
	}
	if !engine.asked && engine.proven && engine.pending() {
		// With the first bytes every lane that has brought nothing yet asks
		// once, so that it is known before it has to carry anything.
		engine.asked = true
		for _, lane := range engine.lanes {
			if !lane.proven && lane.owed == 0 {
				lane.owed = 1
			}
		}
	}
	for index, lane := range engine.lanes {
		if lane.owed > 0 {
			lane.owed--
			var segment *segment
			if lane.probes < silent || len(engine.lanes) == 1 {
				segment = engine.oldest(lane.owed, now)
			}
			raw := engine.send(index, segment, now)
			return index, raw, lane.owed > 0, true
		}
	}
	best := -1
	for index, lane := range engine.lanes {
		if now.Before(lane.pace) || !engine.usable(lane) {
			continue
		}
		if best < 0 || lane.pace.Before(engine.lanes[best].pace) {
			best = index
		}
	}
	if best < 0 {
		return 0, nil, false, false
	}
	segment := engine.take(now)
	if segment == nil {
		for _, lane := range engine.lanes {
			lane.control.starve()
		}
		return 0, nil, false, false
	}
	raw = engine.send(best, segment, now)
	return best, raw, engine.follows(best, now), true
}

// oldest returns the segment that has waited longest for its arrival, or the
// one after it, or none.
func (engine *engine) oldest(skip int, now time.Time) *segment {
	if len(engine.repeats) > 0 {
		return engine.take(now)
	}
	for _, segment := range engine.segments {
		if segment.arrived || segment.queued {
			continue
		}
		if skip == 0 {
			engine.stats.Retransmissions++
			engine.stats.RetransmittedBytes += uint64(len(segment.data))
			return segment
		}
		skip--
	}
	return nil
}

// send makes a numbered packet of the segment, or a question without one.
func (engine *engine) send(index int, segment *segment, now time.Time) []byte {
	lane := engine.lanes[index]
	number := lane.first + uint32(len(lane.sent))
	if number == math.MaxUint32 {
		engine.exhausted("RELIABLE_RETRY_EXHAUSTED", now)
	}
	raw := engine.begin(index, number)
	if segment == nil {
		raw = engine.appendNews(append(raw, pingPart), engine.config.Packet, now)
	} else {
		if !engine.ackAt.IsZero() && len(raw)+stateSize+20+dataSize+len(segment.data) <= engine.config.Packet {
			raw = engine.appendNews(raw, engine.config.Packet-dataSize-len(segment.data), now)
		}
		raw = appendData(raw, segment.offset, segment.data)
		segment.copies++
	}
	interval := lane.control.next(now, engine.pending())
	interval.sent(len(raw), now)
	lane.sent = append(lane.sent, sentPacket{at: now, size: len(raw), segment: segment, interval: interval})
	lane.inflight += len(raw)
	lane.packets++
	lane.last = now
	engine.stats.FlightHighWater = max(engine.stats.FlightHighWater, lane.inflight)
	engine.spend(lane, len(raw), now)
	return raw
}

// spend delays the next packet of the lane by the time this one takes at its
// speed. What a late wake-up has cost is made up for, up to a few packets.
func (engine *engine) spend(lane *lane, size int, now time.Time) {
	if earliest := now.Add(-soon); lane.pace.Before(earliest) {
		lane.pace = earliest
		if lane.inflight == size {
			lane.pace = now
		}
	}
	lane.pace = lane.pace.Add(time.Duration(float64(size) / lane.control.speed() * float64(time.Second)))
	engine.refreshAt = now.Add(refreshInterval)
}

func (engine *engine) tell() uint64 {
	engine.told = engine.consumed + uint64(engine.config.Window)
	return engine.told
}

// appendNews writes what has arrived and how much more may come.
func (engine *engine) appendNews(raw []byte, limit int, now time.Time) []byte {
	raw = appendState(raw, engine.received, engine.tell())
	for index := range engine.due {
		if engine.due[index] {
			seen := &engine.seen[index]
			before := len(raw)
			raw = appendAck(raw, index, now.Sub(seen.at), seen.spans, limit)
			engine.due[index] = len(raw) == before
			engine.stats.ACKSent++
			if len(seen.spans) > 1 {
				engine.stats.SACKSent++
			}
		}
	}
	engine.ackAt = time.Time{}
	return raw
}

// answer makes a packet of news alone, on the lane that loses least. It has no
// number unless it must arrive.
func (engine *engine) answer(now time.Time) (int, []byte) {
	best := 0
	for index, lane := range engine.lanes {
		if chosen := engine.lanes[best]; lane.probes < chosen.probes || lane.probes == chosen.probes && lane.control.base() < chosen.control.base() {
			best = index
		}
	}
	if engine.announce {
		engine.announce = false
		engine.ackAt = time.Time{}
		return best, engine.send(best, nil, now)
	}
	raw := engine.appendNews(engine.begin(best, 0), engine.config.Packet, now)
	engine.spend(engine.lanes[best], len(raw), now)
	return best, raw
}

// farewell tells the peer that the session is over.
func (engine *engine) farewell() []byte {
	return append(appendHeader(engine.buffer[:0], engine.remote, 0, 0), resetPart)
}

// deadline is when poll has something to do if nothing happens before.
func (engine *engine) deadline() time.Time {
	at := engine.heard.Add(engine.config.MaxAge)
	sooner := func(other time.Time) {
		if !other.IsZero() && other.Before(at) {
			at = other
		}
	}
	sooner(engine.openAt)
	if engine.remote == 0 {
		return at
	}
	if len(engine.segments) > 0 {
		sooner(engine.segments[0].first.Add(engine.config.MaxAge))
	}
	sooner(engine.ackAt)
	sooner(engine.refreshAt)
	pending := engine.pending()
	for _, lane := range engine.lanes {
		sooner(lane.suspect)
		sooner(lane.probeAt())
		if pending && engine.usable(lane) {
			sooner(lane.pace)
		}
	}
	return at
}
