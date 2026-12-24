package bridge

import (
	"errors"
	"runtime/debug"
	"runtime/metrics"
	"sort"
	"time"
)

// The system ends a packet tunnel whose process uses too much memory, about 50 MiB,
// and with it the VPN of every application. What a stream may hold is bounded (see
// httpSettings): about 0.7 MiB of a download that the device does not read, about
// 0.5 MiB of an upload that the gateway does not take. That is safe for the
// connections a phone has, and not for the worst case: all 64 streams held at once
// would need the whole process. The guard is for that case. It looks at the heap, and
// while it is too large it ends the connections that have been holding data longest:
// their applications see a reset and connect again, the tunnel and everyone else's
// connections stay.

// httpMemory is the guard's measure. A test replaces all of it.
type httpMemory struct {
	high     uint64        // heap in use from which streams that hold data are ended
	critical uint64        // heap in use from which every stream that holds any is
	every    time.Duration // how often the heap is looked at
	settle   time.Duration // the least time between two forced collections
	stalled  time.Duration // how long a stream has held data before `high` ends it
	brief    time.Duration // the same for `critical`
	heap     func() uint64 // bytes of objects, used and not yet collected
	collect  func()        // collects, and gives what is free back to the system
}

// The process as a whole gets 36 MiB from the Go runtime before the collector works
// at any price (sessionMemoryLimit in the native package). A session with all of its
// streams open and idle needs about 12 MiB of heap, so `high` leaves room for a dozen
// held streams, and `critical` is where there is no room left.
var liveHTTPMemory = httpMemory{high: 20 << 20, critical: 28 << 20, every: 250 * time.Millisecond, settle: 2 * time.Second,
	stalled: time.Second, brief: 100 * time.Millisecond, heap: heapInUse, collect: debug.FreeOSMemory}

var errHTTPMemory = errors.New("stream ended to free memory")

func heapInUse() uint64 {
	sample := []metrics.Sample{{Name: "/memory/classes/heap/objects:bytes"}}
	metrics.Read(sample)
	if sample[0].Value.Kind() != metrics.KindUint64 {
		return 0
	}
	return sample[0].Value.Uint64()
}

// guard runs for the life of the session.
func (plane *httpPlane) guard(memory httpMemory) {
	ticker := time.NewTicker(memory.every)
	defer ticker.Stop()
	var collected time.Time
	for {
		select {
		case <-plane.ctx.Done():
			return
		case <-ticker.C:
		}
		// Most of the time this is all: one number read. What it counts includes
		// what the collector has not looked at yet, so before anything is ended a
		// collection is forced and the number read again.
		if memory.heap() < memory.high {
			continue
		}
		now := plane.now()
		if now.Sub(collected) < memory.settle {
			continue
		}
		memory.collect()
		collected = now
		used := memory.heap()
		if used < memory.high {
			continue
		}
		if plane.shed(now, used >= memory.critical, memory) > 0 && plane.event != nil {
			plane.event("memory")
		}
	}
}

// shed ends streams of the device that hold data: a quarter of those that have held
// it for a while, longest first, or all that hold any when memory is critical. A
// stream holds data while the device does not take what was read for it, or while
// the gateway does not take what the device sent.
func (plane *httpPlane) shed(now time.Time, critical bool, memory httpMemory) int {
	type held struct {
		stream *httpStream
		since  int64
	}
	least := memory.stalled
	if critical {
		least = memory.brief
	}
	var holding []held
	plane.mu.Lock()
	for flow := range plane.flows {
		stream := flow.stream.Load()
		if stream == nil || !stream.device.Load() {
			continue
		}
		if since := stream.holding(); since != 0 && now.Sub(time.Unix(0, since)) >= least {
			holding = append(holding, held{stream, since})
		}
	}
	plane.mu.Unlock()
	sort.Slice(holding, func(first, second int) bool { return holding[first].since < holding[second].since })
	count := len(holding)
	if !critical {
		count = (count + 3) / 4
	}
	for _, entry := range holding[:count] {
		entry.stream.fail(errHTTPMemory)
	}
	plane.dropped.Add(uint64(count))
	return count
}

// holding tells since when the stream has held data in either direction, as Unix
// nanoseconds, or 0.
func (stream *httpStream) holding() int64 {
	away, sending := stream.away.Load(), stream.sending.Load()
	if away == 0 || (sending != 0 && sending < away) {
		return sending
	}
	return away
}
