package reliablestream

import (
	"bytes"
	"testing"
	"time"
)

// flightPath is a carrier with a bottleneck: blocks pass it one after another
// at a fixed rate and then travel for a fixed time, as acknowledgements do on
// the way back.
type flightPath struct {
	rate  int           // bytes per second
	delay time.Duration // one way
	// The carrier takes nothing for pause out of every cycle, as the Telemost
	// writer does while it lets the queue empty before a key frame.
	cycle, pause time.Duration
	// Acknowledgements due within hold arrive after it, ten times closer
	// together than they were sent.
	hold [2]time.Duration
}

type flightRun struct {
	finished  time.Duration // when the last byte was acknowledged
	delivered []byte
	blocks    int           // most blocks outstanding
	bytes     int           // most bytes in flight after the warm-up
	queue     time.Duration // longest wait at the bottleneck after the warm-up
	limit     int           // highest bound after the warm-up
	holds     int
	sender    *engine
}

func runFlight(test *testing.T, config Config, path flightPath, size int, warm, length time.Duration) flightRun {
	test.Helper()
	started := time.Unix(100, 0)
	sender, receiver := newEngine(config, epoch{1}, started), newEngine(config, epoch{2}, started)
	sender.remote, sender.remoteWindow, sender.remoteSize = receiver.local, config.ReceiveWindow, config.Payload
	receiver.remote, receiver.remoteWindow, receiver.remoteSize = sender.local, config.ReceiveWindow, config.Payload
	source := make([]byte, size)
	for index := range source {
		source[index] = byte(index*37 + index/1009)
	}
	type transit struct {
		packet frame
		due    time.Duration
	}
	var forward, backward []transit
	var free time.Duration
	run := flightRun{sender: sender}
	position, holding := 0, false
	for elapsed := time.Duration(0); elapsed <= length; elapsed += time.Millisecond {
		now := started.Add(elapsed)
		carry := func(packet frame) {
			free = max(free, elapsed) + time.Duration(len(encode(packet)))*time.Second/time.Duration(path.rate)
			forward = append(forward, transit{packet, free + path.delay})
			if elapsed >= warm {
				run.queue = max(run.queue, free-elapsed)
			}
		}
		answer := func(packet frame) {
			due := elapsed + path.delay
			if due >= path.hold[0] && due < path.hold[1] {
				due = path.hold[1] + (due-path.hold[0])/10
			}
			backward = append(backward, transit{packet, due})
		}
		kept := backward[:0]
		for _, item := range backward {
			if item.due > elapsed {
				kept = append(kept, item)
			} else if _, err := sender.input(item.packet, now); err != nil {
				test.Fatal(err)
			}
		}
		backward = kept
		remaining := forward[:0]
		for _, item := range forward {
			if item.due > elapsed {
				remaining = append(remaining, item)
				continue
			}
			answers, err := receiver.input(item.packet, now)
			if err != nil {
				test.Fatal(err)
			}
			for _, packet := range answers {
				answer(packet)
			}
		}
		forward = remaining
		for receiver.buffer[receiver.receive] != nil {
			data, packet := receiver.consume()
			run.delivered = append(run.delivered, data...)
			answer(packet)
		}
		open := path.cycle == 0 || elapsed%path.cycle >= path.pause
		for open && sender.writable() && position < size {
			end := min(position+config.Payload, size)
			packet, err := sender.send(source[position:end], now)
			if err != nil {
				test.Fatal(err)
			}
			carry(packet)
			position = end
		}
		for index, state := range []*engine{sender, receiver} {
			packets, err := state.tick(now)
			if err != nil {
				test.Fatal(err)
			}
			for _, packet := range packets {
				if index == 0 {
					carry(packet)
				} else {
					answer(packet)
				}
			}
		}
		if sender.flight.hold && !holding {
			run.holds++
		}
		holding = sender.flight.hold
		run.blocks = max(run.blocks, len(sender.sent))
		if elapsed >= warm {
			run.bytes = max(run.bytes, sender.flight.bytes)
			run.limit = max(run.limit, sender.flightLimit())
		}
		if run.finished == 0 && position == size && len(sender.sent) == 0 {
			run.finished = elapsed
		}
	}
	if !bytes.Equal(run.delivered, source[:len(run.delivered)]) {
		test.Fatal("delivered bytes differ")
	}
	return run
}

func flightConfig(window int, slack time.Duration) Config {
	config := DefaultConfig()
	config.SendWindow, config.ReceiveWindow, config.FlightSlack = window, window, slack
	return config
}

// A 32-block window keeps four seconds of data queued on a path that carries
// 1 Mbit/s and one second on a path that carries 4 Mbit/s. The bound keeps the
// queue near FlightSlack for as long as the transfer lasts and costs no speed.
func TestFlightBoundFollowsPath(test *testing.T) {
	const slack = 250 * time.Millisecond
	for _, path := range []flightPath{
		{rate: 128 << 10, delay: 80 * time.Millisecond},
		{rate: 512 << 10, delay: 80 * time.Millisecond},
		{rate: 512 << 10, delay: 80 * time.Millisecond, cycle: 10500 * time.Millisecond, pause: 500 * time.Millisecond},
	} {
		block := time.Duration(16384+HeaderSize) * time.Second / time.Duration(path.rate)
		size := 64 * path.rate
		bounded := runFlight(test, flightConfig(32, slack), path, size, 5*time.Second, 100*time.Second)
		open := runFlight(test, flightConfig(32, 0), path, size, 5*time.Second, 100*time.Second)
		if bounded.finished == 0 || open.finished == 0 {
			test.Fatalf("%+v: transfer did not finish", path)
		}
		expected := max(4*16384, int(float64(path.rate)*(2*path.delay+block+slack).Seconds()))
		if bounded.limit > expected+expected/20 || bounded.bytes >= bounded.limit+16384 {
			test.Fatalf("%+v: bound rose to %d with %d bytes in flight, %d expected", path, bounded.limit, bounded.bytes, expected)
		}
		if most := time.Duration(bounded.limit/16384+1)*block + 2*time.Millisecond; bounded.queue > most {
			test.Fatalf("%+v: queue reached %v, at most %v expected", path, bounded.queue, most)
		}
		if open.queue < 2*bounded.queue {
			test.Fatalf("%+v: the path does not show the bound: queue %v against %v", path, open.queue, bounded.queue)
		}
		if bounded.finished > open.finished+open.finished/50 || bounded.sender.stats.Retransmissions != 0 {
			test.Fatalf("%+v: bound cost speed: %v against %v, %d retransmissions", path, bounded.finished, open.finished, bounded.sender.stats.Retransmissions)
		}
		// A carrier that pauses lets the queue empty by itself.
		if path.cycle == 0 && (bounded.holds < 4 || bounded.holds > 8) || path.cycle != 0 && bounded.holds != 0 {
			test.Fatalf("%+v: %d holds in %v", path, bounded.holds, bounded.finished)
		}
		test.Logf("%d KiB/s: in flight %d KiB, queue %v, finished %v with %d holds; without the bound queue %v, finished %v", path.rate>>10, bounded.bytes>>10, bounded.queue, bounded.finished, bounded.holds, open.queue, open.finished)
	}
}

// A path that delivers faster than the windows allow is left to the windows.
func TestFlightBoundLeavesFastPathItsWindow(test *testing.T) {
	for _, window := range []int{8, 32} {
		path := flightPath{rate: 16 << 20, delay: 80 * time.Millisecond}
		size := window * 3 << 20
		bounded := runFlight(test, flightConfig(window, 250*time.Millisecond), path, size, 0, 60*time.Second)
		open := runFlight(test, flightConfig(window, 0), path, size, 0, 60*time.Second)
		if bounded.finished < 25*time.Second || bounded.finished != open.finished || bounded.blocks != window || bounded.holds != 0 {
			test.Fatalf("window %d: finished %v against %v with %d blocks outstanding and %d holds", window, bounded.finished, open.finished, bounded.blocks, bounded.holds)
		}
	}
}

// However little the path delivers, the bound stays at what the engine may send
// before the first acknowledgement.
func TestFlightBoundKeepsFirstAllowance(test *testing.T) {
	for _, window := range []int{4, 32} {
		path := flightPath{rate: 48 << 10, delay: 80 * time.Millisecond}
		bounded := runFlight(test, flightConfig(window, 250*time.Millisecond), path, 4<<20, 5*time.Second, 60*time.Second)
		open := runFlight(test, flightConfig(4, 0), path, 4<<20, 5*time.Second, 60*time.Second)
		if bounded.limit != 4*16384 || bounded.bytes != 4*16384 {
			test.Fatalf("window %d: %d bytes in flight under a bound of %d", window, bounded.bytes, bounded.limit)
		}
		if len(bounded.delivered) < len(open.delivered)-len(open.delivered)/50 {
			test.Fatalf("window %d: %d bytes delivered, %d by four blocks without the bound", window, len(bounded.delivered), len(open.delivered))
		}
	}
}

// Acknowledgements held back and then released ten times closer together do not
// make the path look faster than it is, whether the blocks they acknowledge
// were sent once or, after a longer wait, twice.
func TestFlightBoundIgnoresAcknowledgementsArrivingTogether(test *testing.T) {
	const rate = 512 << 10
	block := time.Duration(16384+HeaderSize) * time.Second / rate
	for _, held := range []time.Duration{600 * time.Millisecond, time.Second} {
		path := flightPath{rate: rate, delay: 80 * time.Millisecond, hold: [2]time.Duration{6 * time.Second, 6*time.Second + held}}
		run := runFlight(test, flightConfig(32, 250*time.Millisecond), path, 8<<20, 6*time.Second, 12*time.Second)
		expected := int(float64(rate) * (2*path.delay + block + 250*time.Millisecond).Seconds())
		if run.limit > expected+expected/4 || held == time.Second && run.sender.stats.Retransmissions < 8 {
			test.Fatalf("held %v: bound rose to %d, %d expected; %d retransmissions", held, run.limit, expected, run.sender.stats.Retransmissions)
		}
	}
}

// What was measured during a transfer does not outlive it.
func TestFlightBoundForgetsIdlePath(test *testing.T) {
	path := flightPath{rate: 4 << 20, delay: 80 * time.Millisecond}
	run := runFlight(test, flightConfig(32, 250*time.Millisecond), path, 4<<20, 0, 5*time.Second)
	if run.finished < 3*time.Second || run.finished > 4*time.Second || run.limit < 16*16384 {
		test.Fatalf("nothing was measured: finished %v, bound %d", run.finished, run.limit)
	}
	if limit := run.sender.flightLimit(); limit < 16*16384 {
		test.Fatalf("bound fell to %d a second after the transfer", limit)
	}
	run = runFlight(test, flightConfig(32, 250*time.Millisecond), path, 4<<20, 0, 8*time.Second)
	if limit := run.sender.flightLimit(); limit != 0 {
		test.Fatalf("idle path kept a bound of %d", limit)
	}
}

// A sender with little in flight measures nothing, however long it runs and even
// when it fills its window with small blocks: the first burst after it has the
// whole window, as it had before there was a bound.
func TestFlightBoundNeedsLoadedPath(test *testing.T) {
	states := connectedEngines()
	sender, receiver := states[0], states[1]
	now := sender.started
	burst := func(size int) int {
		var packets []frame
		for sender.writable() {
			packet, err := sender.send(make([]byte, size), now)
			if err != nil {
				test.Fatal(err)
			}
			packets = append(packets, packet)
		}
		now = now.Add(20 * time.Millisecond)
		for _, packet := range packets {
			answers, err := receiver.input(packet, now)
			if err != nil {
				test.Fatal(err)
			}
			for receiver.buffer[receiver.receive] != nil {
				_, answer := receiver.consume()
				answers = append(answers, answer)
			}
			for _, answer := range answers {
				if _, err = sender.input(answer, now); err != nil {
					test.Fatal(err)
				}
			}
		}
		return len(packets)
	}
	for range 6 {
		if blocks := burst(8191); blocks != 8 {
			test.Fatalf("burst of %d small blocks", blocks)
		}
	}
	if limit := sender.flightLimit(); limit != 0 || sender.flight.shortestTrip() != 20*time.Millisecond {
		test.Fatalf("less than the floor in flight measured a bound of %d", limit)
	}
	// Eight whole blocks are twice the floor: the last of them measures eight
	// blocks in 20 ms, and FlightSlack more of that may be in flight.
	if blocks := burst(16384); blocks != 8 || sender.stats.FlightHighWater != 8*16384 {
		test.Fatalf("first whole burst was %d blocks", blocks)
	}
	if limit, expected := sender.flightLimit(), 8*16384*(20+250)/20; limit < expected-expected/100 || limit > expected {
		test.Fatalf("a loaded path measured a bound of %d, %d expected", limit, expected)
	}
}

// A hold lasts while the queue empties. It ends when the next block is sent, or
// when nothing has been acknowledged for a second, and is not tried again at
// once. There is none while nothing bounds what is in flight.
func TestFlightHoldEnds(test *testing.T) {
	started := time.Unix(100, 0)
	const slack, rate = 250 * time.Millisecond, 128 << 10
	loaded := func() *flightBound {
		bound := &flightBound{bytes: 5 * 16384, tripSince: started}
		bound.trip = [2]time.Duration{600 * time.Millisecond, 200 * time.Millisecond}
		bound.mark.deliveredAt = started.Add(4900 * time.Millisecond)
		return bound
	}
	// The path keeps being measured at rate bytes per second.
	expire := func(bound *flightBound, elapsed time.Duration, slack time.Duration) int {
		bound.rate[0], bound.rateSince = rate, started.Add(elapsed)
		bound.expire(started.Add(elapsed), slack)
		return bound.limit(16384, 4*16384, slack)
	}
	bound := loaded()
	if limit := expire(bound, 4999*time.Millisecond, slack); bound.hold || limit != 4*16384 {
		test.Fatalf("hold began before half of the period: bound %d", limit)
	}
	if limit := expire(bound, 5*time.Second, slack); !bound.hold || limit != 16385 {
		test.Fatalf("no hold at half of the period: bound %d", limit)
	}
	bound.acknowledged(&pending{data: make([]byte, 16384), first: started.Add(4 * time.Second)}, started.Add(5500*time.Millisecond))
	if expire(bound, 6499*time.Millisecond, slack); !bound.hold {
		test.Fatal("hold ended while the queue was emptying")
	}
	if limit := expire(bound, 6500*time.Millisecond, slack); bound.hold || limit != 4*16384 {
		test.Fatal("hold outlived a second without acknowledgements")
	}
	if expire(bound, 9999*time.Millisecond, slack); bound.hold {
		test.Fatal("hold tried again within half a period")
	}

	bound = loaded()
	expire(bound, 5*time.Second, slack)
	bound.bytes = 16384
	bound.sent(16384, 4*16384, started.Add(5400*time.Millisecond))
	if bound.hold || bound.bytes != 2*16384 {
		test.Fatal("hold outlived the block that measures the path")
	}

	bound = loaded()
	bound.trip[0] = 240 * time.Millisecond
	if expire(bound, 5*time.Second, slack); bound.hold {
		test.Fatal("hold on a path whose round trips did not grow")
	}
	bound = loaded()
	if expire(bound, 5*time.Second, 0); bound.hold {
		test.Fatal("hold without a bound")
	}
	bound = loaded()
	bound.expire(started.Add(5*time.Second), slack)
	if bound.hold || bound.limit(16384, 4*16384, slack) != 0 {
		test.Fatal("hold on a path that was not measured")
	}
}

// A selectively acknowledged block has arrived: it no longer counts as in
// flight, and it is not counted again when the cumulative acknowledgement
// passes it.
func TestFlightBoundCountsSelectiveAcknowledgements(test *testing.T) {
	states := connectedEngines()
	sender, receiver := states[0], states[1]
	now := sender.started
	var packets []frame
	for sender.writable() {
		packet, err := sender.send(make([]byte, 16384), now)
		if err != nil {
			test.Fatal(err)
		}
		packets = append(packets, packet)
	}
	if len(packets) != 8 || sender.flight.bytes != 8*16384 {
		test.Fatalf("%d blocks and %d bytes before any acknowledgement", len(packets), sender.flight.bytes)
	}
	now = now.Add(100 * time.Millisecond)
	for _, packet := range packets[1:] {
		answers, err := receiver.input(packet, now)
		if err != nil {
			test.Fatal(err)
		}
		for _, answer := range answers {
			if _, err = sender.input(answer, now); err != nil {
				test.Fatal(err)
			}
		}
	}
	if sender.flight.bytes != 16384 || len(sender.sent) != 8 {
		test.Fatalf("%d bytes in flight after seven selective acknowledgements", sender.flight.bytes)
	}
	answers, err := receiver.input(packets[0], now)
	if err != nil {
		test.Fatal(err)
	}
	for receiver.buffer[receiver.receive] != nil {
		_, answer := receiver.consume()
		answers = append(answers, answer)
	}
	for _, answer := range answers {
		if _, err = sender.input(answer, now); err != nil {
			test.Fatal(err)
		}
	}
	if sender.flight.bytes != 0 || len(sender.sent) != 0 || sender.flight.mark.delivered != 8*16384 || sender.stats.FlightHighWater != 8*16384 {
		test.Fatalf("%d bytes in flight and %d delivered after everything was acknowledged", sender.flight.bytes, sender.flight.mark.delivered)
	}
}

func TestFlightSlackValidation(test *testing.T) {
	config := DefaultConfig()
	if config.FlightSlack != 250*time.Millisecond || config.validate() != nil {
		test.Fatal("default bound changed")
	}
	config.FlightSlack = 0
	if config.validate() != nil {
		test.Fatal("the bound cannot be switched off")
	}
	config.FlightSlack = -time.Millisecond
	if config.validate() == nil {
		test.Fatal("negative slack accepted")
	}
}
