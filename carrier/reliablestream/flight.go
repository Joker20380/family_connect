package reliablestream

import "time"

// A sender that counts only blocks keeps as many bytes in flight on a slow path
// as on a fast one. On the slow path they wait in the carrier's queue: every new
// request waits behind them, and Telemost discards a queue that is still long
// when a key frame arrives. flightBound measures what the path delivers, so that
// the engine keeps in flight no more than the path delivers in one round trip
// plus Config.FlightSlack, and never less than it may send before the first
// acknowledgement.
//
// The rate is the bytes acknowledged between the sending of a block and its
// acknowledgement, over the longer of the two intervals in which they were sent
// and acknowledged. Acknowledgements that arrive together after a pause are
// therefore not read as a fast path. Only a block sent with at least the floor
// in flight measures the rate: a sender with less to send says nothing about
// what the path delivers, and until it has that much in flight the block windows
// alone decide, as they did before there was a bound.
//
// The round trip is the shortest one measured lately. While the bound is in
// force every block waits in the queue the bound allows, so no block measures
// the path alone: the shortest round trip would grow by FlightSlack every
// period, and the bound with it. A period whose round trips are all longer than
// the earlier ones therefore gets one hold: nothing more is sent until what is
// in flight has left the queue, and the next block measures the path.
const (
	flightRatePeriod = 2 * time.Second  // the highest rate of the last one to two periods counts
	flightTripPeriod = 10 * time.Second // the shortest round trip of the last one to two periods counts
	flightHoldLimit  = time.Second      // a hold ends when nothing has been acknowledged for this long
)

// flightMark is what a block remembers of the moment it was sent.
type flightMark struct {
	delivered   uint64    // bytes acknowledged until then
	deliveredAt time.Time // when the last of them was acknowledged
	sentAt      time.Time // when the block acknowledged last had been sent
	loaded      bool      // at least the floor was in flight with the block
}

type flightBound struct {
	bytes     int // sent and not acknowledged
	mark      flightMark
	rate      [2]float64 // bytes per second: this period and the one before
	rateSince time.Time
	trip      [2]time.Duration
	tripSince time.Time
	hold      bool      // nothing more is sent until the queue has emptied
	held      time.Time // when the last hold began
}

func (bound *flightBound) sent(size, floor int, now time.Time) flightMark {
	if bound.bytes == 0 {
		bound.mark.deliveredAt, bound.mark.sentAt = now, now
	}
	bound.bytes += size
	bound.hold = false
	mark := bound.mark
	mark.loaded = bound.bytes >= floor
	return mark
}

func (bound *flightBound) acknowledged(block *pending, now time.Time) {
	bound.bytes -= len(block.data)
	bound.mark.delivered += uint64(len(block.data))
	bound.mark.deliveredAt = now
	if block.first.After(bound.mark.sentAt) {
		bound.mark.sentAt = block.first
	}
}

func (bound *flightBound) shortestTrip() time.Duration {
	if bound.trip[0] == 0 || bound.trip[1] != 0 && bound.trip[1] < bound.trip[0] {
		return bound.trip[1]
	}
	return bound.trip[0]
}

// expire forgets what was measured more than one to two periods ago, so that a
// path that has been idle is measured again, and begins or ends a hold.
func (bound *flightBound) expire(now time.Time, slack time.Duration) {
	if elapsed := now.Sub(bound.rateSince); elapsed >= flightRatePeriod {
		bound.rate[1], bound.rate[0], bound.rateSince = bound.rate[0], 0, now
		if elapsed >= 2*flightRatePeriod {
			bound.rate[1] = 0
		}
	}
	if elapsed := now.Sub(bound.tripSince); elapsed >= flightTripPeriod {
		bound.trip[1], bound.trip[0], bound.tripSince = bound.trip[0], 0, now
		if elapsed >= 2*flightTripPeriod {
			bound.trip[1] = 0
		}
	}
	if bound.hold {
		progress := bound.held
		if bound.mark.deliveredAt.After(progress) {
			progress = bound.mark.deliveredAt
		}
		bound.hold = bound.bytes > 0 && now.Sub(progress) < flightHoldLimit
		return
	}
	// The period is half over and its shortest round trip is well above the
	// one before: the blocks of this period have been waiting in a queue.
	earlier := bound.trip[1]
	if slack > 0 && max(bound.rate[0], bound.rate[1]) > 0 && earlier > 0 && bound.trip[0] > earlier+min(earlier/4, slack/2) && now.Sub(bound.tripSince) >= flightTripPeriod/2 && now.Sub(bound.held) >= flightTripPeriod/2 {
		bound.hold, bound.held = true, now
	}
}

// observe takes one acknowledgement: the shortest round trip among the blocks
// it acknowledged for the first time, and the last sent of those that had the
// floor in flight. Both are zero when it acknowledged no such block that was
// sent only once.
func (bound *flightBound) observe(latest *pending, trip time.Duration, now time.Time, slack time.Duration) {
	bound.expire(now, slack)
	if trip > 0 && (bound.trip[0] == 0 || trip < bound.trip[0]) {
		bound.trip[0] = trip
	}
	if latest == nil {
		return
	}
	interval := max(latest.first.Sub(latest.mark.sentAt), now.Sub(latest.mark.deliveredAt))
	if interval <= 0 {
		return
	}
	bound.rate[0] = max(bound.rate[0], float64(bound.mark.delivered-latest.mark.delivered)/interval.Seconds())
}

// limit is how many bytes may be in flight before another block is sent, and
// zero while the path has not been measured. During a hold it is half of what
// the path carries without a queue, and one block at least.
func (bound *flightBound) limit(block, floor int, slack time.Duration) int {
	rate, trip := max(bound.rate[0], bound.rate[1]), bound.shortestTrip()
	if rate == 0 || trip == 0 {
		return 0
	}
	if bound.hold {
		return max(block+1, int(rate*trip.Seconds()/2))
	}
	return max(floor, int(rate*(trip+slack).Seconds()))
}
