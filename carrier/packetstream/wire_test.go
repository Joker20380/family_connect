package packetstream

import (
	"math/rand/v2"
	"slices"
	"testing"
	"time"
)

func TestPacketsAreReadAsWritten(test *testing.T) {
	data := []byte("bytes of the stream")
	raw := appendHeader(nil, 7, 2, 9)
	raw = appendOpen(raw, 5, 1<<20)
	raw = appendState(raw, 100, 1<<20)
	raw = appendAck(raw, 1, 1234*time.Microsecond, []span{{40, 50}, {30, 38}, {1, 28}}, 1000)
	raw = append(raw, pingPart)
	raw = appendData(raw, 777, data)
	value, ok := decode(raw)
	if !ok || value.to != 7 || value.lane != 2 || value.number != 9 || !value.open || value.from != 5 || value.window != 1<<20 ||
		!value.state || value.received != 100 || value.limit != 1<<20 || !value.ping || value.reset || value.offset != 777 || string(value.data) != string(data) {
		test.Fatalf("%+v", value)
	}
	if len(value.acks) != 1 || value.acks[0].lane != 1 || value.acks[0].delay != 1200*time.Microsecond || !slices.Equal(value.acks[0].spans, []span{{40, 50}, {30, 38}, {1, 28}}) {
		test.Fatalf("%+v", value.acks)
	}
	for size := range raw[:len(raw)-len(data)] {
		if value, ok := decode(raw[:size]); ok && value.data != nil {
			test.Fatalf("%d bytes were read as data", size)
		}
	}
}

// What a receiver remembers is what it was given, and an acknowledgement that
// has little room tells the newest part of it.
func TestAcknowledgementsNameWhatHasArrived(test *testing.T) {
	random := rand.New(rand.NewPCG(1, 2))
	for range 300 {
		var seen arrivals
		given, forgotten := make(map[uint32]bool), uint32(0) // below it nothing is certain
		for range 1 + random.IntN(400) {
			number := uint32(1 + random.IntN(500))
			if fresh := seen.add(number, time.Time{}); fresh == given[number] && number >= forgotten {
				test.Fatalf("%d is new: %v", number, fresh)
			}
			if len(seen.spans) == maxSpans {
				forgotten = max(forgotten, seen.spans[maxSpans-1].first)
			}
			given[number] = true
		}
		for index, run := range seen.spans {
			if run.last < run.first || index > 0 && run.last+1 >= seen.spans[index-1].first {
				test.Fatal(seen.spans)
			}
			for number := run.first; number <= run.last; number++ {
				if !given[number] {
					test.Fatalf("%d has not arrived", number)
				}
			}
		}
		limit := 40 + random.IntN(200)
		raw := appendAck(appendHeader(nil, 1, 0, 0), 0, 0, seen.spans, limit)
		value, ok := decode(raw)
		if !ok || len(raw) > limit || len(value.acks) != 1 || !slices.Equal(value.acks[0].spans, seen.spans[:len(value.acks[0].spans)]) {
			test.Fatalf("%d of %d bytes, %v, %v", len(raw), limit, ok, value.acks)
		}
		if len(value.acks[0].spans) < len(seen.spans) && len(raw) < limit-10 {
			test.Fatalf("%d of %d runs in %d of %d bytes", len(value.acks[0].spans), len(seen.spans), len(raw), limit)
		}
	}
}

func FuzzDecode(fuzz *testing.F) {
	raw := appendState(appendOpen(appendHeader(nil, 7, 2, 9), 5, 1<<20), 100, 1<<20)
	fuzz.Add(appendData(appendAck(raw, 1, time.Millisecond, []span{{40, 50}, {1, 28}}, 1000), 5, []byte("data")))
	fuzz.Fuzz(func(test *testing.T, raw []byte) {
		value, ok := decode(raw)
		if !ok {
			return
		}
		for _, ack := range value.acks {
			for index, run := range ack.spans {
				if run.first == 0 || run.last < run.first || index > 0 && run.last+1 >= ack.spans[index-1].first {
					test.Fatalf("%v", ack.spans)
				}
			}
		}
	})
}
