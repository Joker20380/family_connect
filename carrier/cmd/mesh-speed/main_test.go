package main

import (
	"context"
	"errors"
	"io"
	"regexp"
	"strconv"
	"strings"
	"sync/atomic"
	"testing"
	"testing/synctest"
	"time"

	"github.com/Joker20380/family_connect/carrier/familysession"
	"github.com/Joker20380/family_connect/carrier/mtslink"
	"github.com/Joker20380/family_connect/carrier/mtslink/mtslinktest"
	"github.com/Joker20380/family_connect/carrier/packetstream"
	"github.com/Joker20380/family_connect/carrier/reliablestream"
)

// pipe is one end of a line that carries a block at a time.
type pipe struct {
	in, out chan []byte
	pause   time.Duration
}

func (end pipe) SendContext(ctx context.Context, data []byte) error {
	time.Sleep(end.pause)
	select {
	case end.out <- append([]byte(nil), data...):
		return nil
	case <-ctx.Done():
		return ctx.Err()
	}
}

func (end pipe) Recv(ctx context.Context) ([]byte, error) {
	select {
	case data := <-end.in:
		return data, nil
	case <-ctx.Done():
		return nil, ctx.Err()
	}
}

func (pipe) Close() error                { return nil }
func (pipe) Stats() reliablestream.Stats { return reliablestream.Stats{} }

// guest is an end that counts what it sends the way a stream of packets does
// and tells when it has left.
type guest struct {
	pipe
	blocks *atomic.Uint64
	left   *atomic.Int32
}

func (guest guest) SendContext(ctx context.Context, data []byte) error {
	guest.blocks.Add(1)
	return guest.pipe.SendContext(ctx, data)
}

func (guest guest) Close() error {
	guest.left.Add(1)
	return nil
}

// Every hundredth block is sent again.
func (guest guest) Stats() reliablestream.Stats {
	repeats := guest.blocks.Load() / 100
	return reliablestream.Stats{Retransmissions: repeats, RetransmittedBytes: repeats * blockSize}
}

// A block is eight packets, and one packet in forty is lost.
func (guest guest) Lanes() []packetstream.Lane {
	blocks := guest.blocks.Load()
	return []packetstream.Lane{{Speed: 1_500_000 / 8, Ceiling: 20_000_000 / 8, State: "search", Trip: 40 * time.Millisecond, Packets: 8 * blocks, Lost: blocks / 5}}
}

// rooms makes ways whose ends are guests: the gateway sends a block in ten
// milliseconds, the device in twenty. It counts who entered and who left.
type rooms struct {
	entered, left atomic.Int32
}

func (rooms *rooms) entry(name string) entry {
	return entry{name: name, prepare: func(context.Context) (gateway, device entrance, err error) {
		down, up := make(chan []byte), make(chan []byte)
		enter := func(end pipe) entrance {
			return func(context.Context) (familysession.ReliableEndpoint, error) {
				rooms.entered.Add(1)
				return guest{end, new(atomic.Uint64), &rooms.left}, nil
			}
		}
		return enter(pipe{in: up, out: down, pause: 10 * time.Millisecond}), enter(pipe{in: down, out: up, pause: 20 * time.Millisecond}), nil
	}}
}

func TestWhatOneEndSends(test *testing.T) {
	synctest.Test(test, func(test *testing.T) {
		line := make(chan []byte)
		from, to := pipe{out: line, pause: 10 * time.Millisecond}, pipe{in: line}
		value := pass(test.Context(), from, to, 5*time.Second, 0)
		if value.err != nil || value.speed() < 6.4 || value.speed() > 6.6 || value.worst() < 6.4 || middle(value.waits) != 10*time.Millisecond || len(value.each) != 5 {
			test.Fatal(value.speed(), value.worst(), middle(value.waits), len(value.each), value.err)
		}
		if quiet := pass(test.Context(), from, to, 3*time.Second, 200*time.Millisecond); quiet.err != nil || len(quiet.waits) > 15 {
			test.Fatal(len(quiet.waits), quiet.err)
		}
		// A service that stops passing anything on must not hold the program up.
		if value := pass(test.Context(), pipe{out: make(chan []byte, 1<<20)}, to, 5*time.Second, 100*time.Millisecond); !errors.Is(value.err, context.Canceled) {
			test.Fatal(value.err)
		}
	})
}

func TestArguments(test *testing.T) {
	test.Setenv("YANDEX_TELEMOST_OAUTH_TOKEN", "")
	for _, arguments := range [][]string{
		{"-room", "https://example.org/j/1"},
		{"-down", "1s"},
		{"-down", "20m"},
		{"-plan", `{"ceiling":1}`},
		{"-plan", "ON"},
		{"-ways", "messages,walk"},
		{"-ways", "packets,packets"},
		{"-ways", "plan"},
		{"-runs", "0"},
		{"-runs", "21"},
		{"-order", "up"},
		{"-limit", "30s"},
		{"-limit", "3h"},
		{"-down", "5m", "-up", "5m"},
		{"-mts", "https://example.org/j/9001/9002"},
		{"-mts", mtslinktest.Link, "-plan", "{}"},
		{"-mts", mtslinktest.Link, "-ways", "packets"},
		{"-mts", mtslinktest.Link, "-room", "https://telemost.yandex.ru/j/12345678901234"},
		{"left"},
		{},
	} {
		var output strings.Builder
		if err := run(test.Context(), io.MultiWriter(&output), arguments); err == nil || output.Len() != 0 {
			test.Error(arguments, "went on:", output.String())
		}
	}
	for _, way := range ways() {
		if way.plan != nil && !way.plan.Valid() || way.plan == nil && way.rooms != 1 {
			test.Error(way.name, "cannot be followed")
		}
	}
}

func TestOnlyNamedWaysAreMeasured(test *testing.T) {
	names := func(list string) string {
		compared, err := chosen(ways(), list)
		if err != nil {
			return err.Error()
		}
		var found []string
		for _, way := range compared {
			found = append(found, way.name)
		}
		return strings.Join(found, "|")
	}
	for list, want := range map[string]string{
		usualWays:        "messages|packets|+ refresh (ON)",
		"on, packets":    "+ refresh (ON)|packets",
		"rooms":          "in 3 rooms",
		"estimate,keys":  "+ estimate|+ key frames",
		"":               "unusable ways",
		"messages,":      "unusable ways",
		"on,on":          "unusable ways",
		"+ refresh (ON)": "unusable ways",
	} {
		if got := names(list); got != want {
			test.Errorf("%q measures %q, not %q", list, got, want)
		}
	}
	// The default run must fit into ten minutes.
	usual := task{down: 40 * time.Second, up: 15 * time.Second, runs: 2}
	if compared, _ := chosen(ways(), usualWays); time.Duration(len(compared)*usual.runs)*usual.length() > 10*time.Minute {
		test.Error("the usual run takes", time.Duration(len(compared)*usual.runs)*usual.length())
	}
}

// numbers returns the fields of the row of a way.
func numbers(test *testing.T, output, way string) []string {
	for line := range strings.SplitSeq(output, "\n") {
		if strings.HasPrefix(line, way+" ") && !strings.Contains(line, "run") {
			return strings.Fields(strings.TrimPrefix(line, way))
		}
	}
	test.Fatalf("no row for %q in\n%s", way, output)
	return nil
}

func TestEveryWayIsMeasuredSoOftenAndLeft(test *testing.T) {
	synctest.Test(test, func(test *testing.T) {
		var made rooms
		var output strings.Builder
		entries := []entry{made.entry("first"), made.entry("second")}
		if err := compare(test.Context(), &output, entries, task{down: 5 * time.Second, up: 4 * time.Second, runs: 3, seconds: true, limit: 10 * time.Minute}); err != nil {
			test.Fatal(err)
		}
		test.Log("\n" + output.String())
		if made.entered.Load() != 12 || made.left.Load() != 12 {
			test.Error(made.entered.Load(), "ends entered and", made.left.Load(), "left")
		}
		for _, way := range []string{"first", "second"} {
			// runs, joined, down, from..to, worst, up, from..to, worst, delay, loaded, longest and four shares
			row := numbers(test, output.String(), way)
			if len(row) != 15 || row[0] != "3" || row[2] != "6.55" || row[3] != "6.55..6.55" || row[5] != "3.28" || row[6] != "3.28..3.28" || row[11] != "2.5" || row[12] != "1.0" || row[13] != "2.5" || row[14] != "1.0" {
				test.Error(way, row)
			}
		}
		// The ways take turns, so that a worse hour is the same for all of them.
		text := output.String()
		if first, second, again := strings.Index(text, "first, run 1"), strings.Index(text, "second, run 1"), strings.Index(text, "first, run 2"); first < 0 || second < first || again < second {
			test.Error("the runs are not in turns")
		}
		// Every second of each direction tells what the sender knew.
		if !regexp.MustCompile(`(?m)^first, run 1, towards the device\n +second +arrived +found +ceiling +state +trip +lost +repeated\n.*\n +1 +6\.\d\d +1500 +20000 +search +40 +20/80\d +1$`).MatchString(text) {
			test.Error("the seconds of a direction are not told")
		}
		if strings.Count(text, "towards the device\n") != 6 || strings.Count(text, "from the device\n") != 6 || strings.Count(text, "the last block arrived") != 12 {
			test.Error("not every direction is told")
		}
	})
}

func TestTheDeviceMaySendFirst(test *testing.T) {
	synctest.Test(test, func(test *testing.T) {
		for _, upFirst := range []bool{false, true} {
			var made rooms
			var output strings.Builder
			if err := compare(test.Context(), &output, []entry{made.entry("way")}, task{down: 4 * time.Second, up: 4 * time.Second, runs: 1, upFirst: upFirst, seconds: true, limit: time.Minute}); err != nil {
				test.Fatal(err)
			}
			towards, back := strings.Index(output.String(), "towards the device"), strings.Index(output.String(), "from the device")
			if towards < 0 || back < 0 || upFirst != (back < towards) {
				test.Error("the device first:", upFirst, "but\n"+output.String())
			}
			if row := numbers(test, output.String(), "way"); row[2] != "6.55" || row[5] != "3.28" {
				test.Error(row)
			}
		}
	})
}

func TestInterruptedProgramLeavesItsRooms(test *testing.T) {
	synctest.Test(test, func(test *testing.T) {
		var made rooms
		var output strings.Builder
		ctx, interrupt := context.WithCancel(test.Context())
		// In the middle of the second run.
		time.AfterFunc(20*time.Second, interrupt)
		err := compare(ctx, &output, []entry{made.entry("first"), made.entry("second")}, task{down: 5 * time.Second, up: 4 * time.Second, runs: 3, limit: 10 * time.Minute})
		test.Log("\n" + output.String())
		if !errors.Is(err, context.Canceled) || made.entered.Load() != 4 || made.left.Load() != 4 {
			test.Error(err, made.entered.Load(), "ends entered and", made.left.Load(), "left")
		}
		// What was measured before is in the table all the same.
		if row := numbers(test, output.String(), "first"); row[0] != "1" || row[2] != "6.55" {
			test.Error(row)
		}
		if row := numbers(test, output.String(), "second"); row[0] != "0" || !strings.Contains(strings.Join(row, " "), "failed") {
			test.Error(row)
		}
	})
}

func TestRunsThatDoNotFitAreLeftOut(test *testing.T) {
	// A run is expected to take 32 seconds, and the guests need twelve.
	for limit, runs := range map[time.Duration]int{100 * time.Second: 6, time.Minute: 3} {
		synctest.Test(test, func(test *testing.T) {
			var made rooms
			var output strings.Builder
			err := compare(test.Context(), &output, []entry{made.entry("first"), made.entry("second")}, task{down: 5 * time.Second, up: 4 * time.Second, runs: 3, limit: limit})
			test.Log("\n" + output.String())
			if err != nil || int(made.entered.Load()) != 2*runs || int(made.left.Load()) != 2*runs {
				test.Error(err, made.entered.Load(), "ends entered and", made.left.Load(), "left")
			}
			first, second := numbers(test, output.String(), "first"), numbers(test, output.String(), "second")
			if first[0] != strconv.Itoa((runs+1)/2) || second[0] != strconv.Itoa(runs/2) {
				test.Error(first, second)
			}
			if told := strings.Contains(output.String(), strconv.Itoa(6-runs)+" runs were left out"); told != (runs < 6) {
				test.Error("left out:", told)
			}
		})
	}
}

func TestMeeting(test *testing.T) {
	service := mtslinktest.New(test, mtslinktest.Network{Delay: 5 * time.Millisecond, Speed: 1e6, Queue: 100 * time.Millisecond})
	var output strings.Builder
	config := mtslink.Config{Room: mtslinktest.Link, HTTPClient: service.Client()}
	if err := compareMeeting(test.Context(), &output, config, []meetingWay{{"over TCP", mtslink.Media{Stream: true}}}, task{down: 2 * time.Second, up: 2 * time.Second, runs: 1, seconds: true, limit: time.Minute}); err != nil {
		test.Fatal(err)
	}
	test.Log("\n" + output.String())
	if row := numbers(test, output.String(), "over TCP"); len(row) != 15 || row[0] != "1" {
		test.Error("incomplete:", row)
	}
	if !strings.Contains(output.String(), "  the gateway: ") || !strings.Contains(output.String(), "  the device: ") || !strings.Contains(output.String(), "over TCP, run 1, from the device") {
		test.Error("incomplete")
	}
}
