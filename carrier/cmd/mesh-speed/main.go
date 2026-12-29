// Command mesh-speed compares the ways in which MESH can send through rooms of
// a conference service. Both ends are in this program, so it measures the way
// from here to the service and back, and the gateway that serves the phones is
// not part of it. It sends nothing but zeros under the veil and prints no
// address. Telemost gives it new rooms for each run unless it is told one, МТС
// Линк has one meeting for all. Each run ends with both ends leaving, also when
// the program is interrupted or its terminal is closed. The rooms themselves
// stay, empty: the service has no way to remove one.
package main

import (
	"context"
	"crypto/rand"
	"encoding/binary"
	"encoding/hex"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"os"
	"os/signal"
	"slices"
	"strings"
	"syscall"
	"time"

	"github.com/Joker20380/family_connect/carrier/familysession"
	"github.com/Joker20380/family_connect/carrier/mtslink"
	"github.com/Joker20380/family_connect/carrier/packetstream"
	"github.com/Joker20380/family_connect/carrier/reliablestream"
	"github.com/Joker20380/family_connect/carrier/roombroker"
	"github.com/Joker20380/family_connect/carrier/sessionprofile"
	"github.com/Joker20380/family_connect/carrier/telemost"
	"github.com/Joker20380/family_connect/carrier/veil"
)

const (
	blockSize   = 8192
	joinTimeout = time.Minute
	silence     = 30 * time.Second // after which nothing more is expected
	calm        = 3 * time.Second  // of single blocks before the load
	around      = 20 * time.Second // that a run takes besides: entering, and the last blocks on their way
)

// head names the columns of the table. Every number is the middle one of the
// runs, from..to are the slowest and the fastest of them, and worst is the
// slowest second of all.
var head = fmt.Sprintf("%-16s %4s %6s %7s %11s %7s %7s %11s %7s %6s %7s %8s %7s %9s %7s %9s\n%-16s %4s %6s %7s %11s %7s %7s %11s %7s %6s %7s %8s %7s %9s %7s %9s\n",
	"way", "runs", "joined", "down", "from..to", "worst", "up", "from..to", "worst", "delay", "loaded", "longest", "lost dn", "repeat dn", "lost up", "repeat up",
	"", "", "s", "Mbit/s", "Mbit/s", "second", "Mbit/s", "Mbit/s", "second", "ms", "ms", "ms", "%", "%", "%", "%")

// way is one of those to compare, without a plan the messages of today.
type way struct {
	key   string // for -ways
	name  string
	plan  *roombroker.PacketPlan
	rooms int
}

// ways differ in one thing each from the one before.
func ways() []way {
	plain, estimate, keys, usual := roombroker.UsualPackets(), roombroker.UsualPackets(), roombroker.UsualPackets(), roombroker.UsualPackets()
	plain.KeyFrames, plain.Estimate, plain.Refresh = false, 0, 0
	estimate.KeyFrames, estimate.Refresh = false, 0
	keys.KeyFrames, keys.Refresh = true, 0
	return []way{{"messages", "messages", nil, 1}, {"packets", "packets", &plain, 1}, {"estimate", "+ estimate", &estimate, 1}, {"keys", "+ key frames", &keys, 1},
		{"on", "+ refresh (ON)", &usual, 1}, {"rooms", "in 3 rooms", &usual, 3}}
}

// usualWays are compared unless others are named: what phones use today, the
// packets alone, and what ON in mesh-packets turns on.
const usualWays = "messages,packets,on"

// chosen returns the named ways in the order of their names.
func chosen(all []way, names string) ([]way, error) {
	var compared []way
	for name := range strings.SplitSeq(names, ",") {
		index := slices.IndexFunc(all, func(way way) bool { return way.key == strings.TrimSpace(name) })
		if index < 0 || slices.ContainsFunc(compared, func(way way) bool { return way.key == all[index].key }) {
			return nil, errors.New("unusable ways")
		}
		compared = append(compared, all[index])
	}
	return compared, nil
}

// meetingWay is one through a meeting of МТС Линк: how the device uses it. The
// gateway stays where UDP passes.
type meetingWay struct {
	name  string
	media mtslink.Media
}

func meetingWays() []meetingWay {
	return []meetingWay{{"UDP", mtslink.Media{}}, {"TCP", mtslink.Media{Stream: true}}, {"UDP + repair", mtslink.Media{Repair: true}}, {"UDP, one a frame", mtslink.Media{Alone: true}}}
}

func main() {
	// A terminal that is closed and an output that nobody reads any more
	// count as well: the program must not go without leaving its rooms.
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM, syscall.SIGHUP, syscall.SIGPIPE)
	defer stop()
	// The first signal lets the ends leave their rooms, the second one ends
	// the program at once.
	go func() {
		<-ctx.Done()
		stop()
	}()
	if err := run(ctx, os.Stdout, os.Args[1:]); err != nil {
		fmt.Fprintln(os.Stderr, "mesh-speed:", err)
		os.Exit(1)
	}
}

// task says how to measure every way.
type task struct {
	down, up time.Duration
	runs     int
	upFirst  bool
	seconds  bool          // tell what every second was like
	limit    time.Duration // for all of it
}

// length is how long one run takes if nothing is wrong.
func (task task) length() time.Duration { return around + calm + task.down + task.up }

func run(ctx context.Context, output io.Writer, arguments []string) error {
	flags := flag.NewFlagSet("mesh-speed", flag.ContinueOnError)
	address := flags.String("room", "", "link of an empty call to use for everything that needs one room; without it YANDEX_TELEMOST_OAUTH_TOKEN creates the rooms")
	meeting := flags.String("mts", "", "link of an empty permanent meeting of МТС Линк, to measure there instead")
	down := flags.Duration("down", 40*time.Second, "how long to send towards the device; the service may stop a video after half a minute")
	up := flags.Duration("up", 15*time.Second, "how long to send towards the gateway")
	own := flags.String("plan", "", "one more way, named plan: fields of mesh-packets that differ from ON, as JSON")
	names := flags.String("ways", "", "the ways to compare, in this order: messages, packets, estimate, keys, on, rooms, plan (default "+usualWays+", and plan if there is one)")
	runs := flags.Int("runs", 2, "how often to measure each way; the table shows the middle run and how far the runs are apart")
	order := flags.String("order", "down,up", "which direction is loaded first: down,up or up,down")
	seconds := flags.Bool("seconds", true, "tell for every second what the sending end knew: the speed it has found, its ceiling, what it does, losses and repeats")
	limit := flags.Duration("limit", 10*time.Minute, "how long all of it may take; a run that no longer fits is left out")
	if err := flags.Parse(arguments); err != nil {
		return err
	}
	task := task{down: *down, up: *up, runs: *runs, upFirst: *order == "up,down", seconds: *seconds, limit: *limit}
	if flags.NArg() != 0 || *down < 3*time.Second || *up < 3*time.Second || *down+*up > 10*time.Minute || *address != "" && !roombroker.ValidJoinURL(*address) ||
		*runs < 1 || *runs > 20 || *order != "down,up" && *order != "up,down" || *limit > 2*time.Hour || task.length() > *limit {
		return errors.New("unusable arguments")
	}
	if *meeting != "" {
		if _, known := mtslink.ParseRoom(*meeting); !known || *address != "" || *own != "" || *names != "" {
			return errors.New("unusable arguments")
		}
		return compareMeeting(ctx, output, mtslink.Config{Room: *meeting}, meetingWays(), task)
	}
	all, wanted := ways(), usualWays
	if *own != "" {
		plan := roombroker.UsualPackets()
		if json.Unmarshal([]byte(*own), &plan) != nil || !plan.Valid() {
			return errors.New("unusable plan")
		}
		all, wanted = append(all, way{"plan", "own plan", &plan, 1}), wanted+",plan"
	}
	if *names != "" {
		wanted = *names
	}
	compared, err := chosen(all, wanted)
	if err != nil {
		return err
	}
	var provider roombroker.RoomProvider
	if *address == "" {
		if provider, err = roombroker.NewTelemostRoomProvider(); err != nil {
			return err
		}
	}
	var entries []entry
	for _, way := range compared {
		if provider == nil && way.rooms > 1 {
			continue
		}
		entries = append(entries, entry{name: way.name, prepare: func(ctx context.Context) (gateway, device entrance, err error) {
			rooms, secret := make([]roombroker.Room, way.rooms), newSecret()
			for index := range rooms {
				rooms[index].JoinURL = *address
				if provider != nil {
					if rooms[index], err = provider.CreateRoom(ctx); err != nil {
						return nil, nil, err
					}
				}
				rooms[index].Secret, rooms[index].Packets = secret, way.plan
			}
			both := func(ctx context.Context) (familysession.ReliableEndpoint, error) { return join(ctx, rooms) }
			return both, both, nil
		}})
	}
	return compare(ctx, output, entries, task)
}

// entrance lets one end into its rooms.
type entrance func(context.Context) (familysession.ReliableEndpoint, error)

// entry is one way to compare. prepare makes what a run needs and returns how
// both ends enter.
type entry struct {
	name    string
	prepare func(context.Context) (gateway, device entrance, err error)
	after   func(output io.Writer) // tells more about the run that has ended
}

// compare measures every way so often, one after the other and then again, so
// that an hour that is better or worse is the same for all. It ends with the
// table, also when it is interrupted or out of time.
func compare(ctx context.Context, output io.Writer, entries []entry, task task) error {
	ctx, cancel := context.WithTimeout(ctx, task.limit)
	defer cancel()
	started := time.Now()
	results := make([][]result, len(entries))
	left := 0
measuring:
	for run := 1; run <= task.runs; run++ {
		for index, entry := range entries {
			if ctx.Err() != nil {
				break measuring
			}
			if task.limit-time.Since(started) < task.length() {
				left++
				continue
			}
			title := fmt.Sprintf("%s, run %d", entry.name, run)
			var log io.Writer
			if task.seconds {
				log = output
			}
			gateway, device, err := entry.prepare(ctx)
			if err != nil {
				results[index] = append(results[index], result{failure: "no room: " + err.Error()})
				fmt.Fprintf(output, "%s: no room: %v\n", title, err)
				continue
			}
			value := measure(ctx, gateway, device, task, title, log)
			results[index] = append(results[index], value)
			if entry.after != nil && task.seconds {
				entry.after(output)
			}
			fmt.Fprintf(output, "%s: %s\n", title, value.brief())
		}
	}
	fmt.Fprint(output, head)
	for index, entry := range entries {
		fmt.Fprintf(output, "%-16s %s\n", entry.name, row(results[index]))
	}
	if left > 0 {
		fmt.Fprintf(output, "%d runs were left out: they did not fit into %s\n", left, task.limit)
	}
	if err := context.Cause(ctx); err != nil && !errors.Is(err, context.DeadlineExceeded) {
		return err
	}
	return nil
}

// compareMeeting goes through the ways of a meeting. After each run it tells
// what both ends have counted, as the service asks for a key frame after a loss
// and may change a packet on its way.
func compareMeeting(ctx context.Context, output io.Writer, config mtslink.Config, ways []meetingWay, task task) error {
	usual := roombroker.UsualPackets()
	limits := packetstream.Config{Packet: mtslink.MaxPacket, Window: usual.Window << 10, Start: usual.Start * 1000 / 8, Ceiling: usual.Ceiling * 1000 / 8, MaxAge: silence}
	var entries []entry
	for _, way := range ways {
		var sessions []*mtslink.Session
		enter := func(media mtslink.Media, secret string) entrance {
			return func(ctx context.Context) (familysession.ReliableEndpoint, error) {
				config := config
				config.Media, config.Secret = media, secret
				session, err := mtslink.Join(ctx, config)
				if err != nil {
					return nil, err
				}
				sessions = append(sessions, session)
				stream, err := packetstream.New(ctx, session, limits)
				if err != nil {
					session.Close()
					return nil, err
				}
				return end{stream, []io.Closer{session}}, nil
			}
		}
		entries = append(entries, entry{name: way.name,
			prepare: func(context.Context) (gateway, device entrance, err error) {
				sessions = nil
				secret := newSecret()
				return enter(mtslink.Media{}, secret), enter(way.media, secret), nil
			},
			after: func(output io.Writer) {
				for index, session := range sessions {
					stats := session.Stats()
					fmt.Fprintf(output, "  the %s: %d key frames asked for, %d packets changed, %d dropped\n", []string{"gateway", "device"}[index], stats.Requests, stats.Foreign, stats.Dropped)
				}
			}})
	}
	return compare(ctx, output, entries, task)
}

func newSecret() string {
	var known [32]byte
	rand.Read(known[:])
	return veil.Secret("mesh-speed", hex.EncodeToString(known[:]))
}

// end is one side of a way in the rooms that carry it. Close returns when it
// has left them all, so that no run begins while the one before is still there.
type end struct {
	familysession.ReliableEndpoint
	rooms []io.Closer
}

func (end end) Close() error {
	err := end.ReliableEndpoint.Close()
	for _, room := range end.rooms {
		err = errors.Join(err, room.Close())
	}
	return err
}

func (end end) Lanes() []packetstream.Lane {
	if stream, ok := end.ReliableEndpoint.(interface{ Lanes() []packetstream.Lane }); ok {
		return stream.Lanes()
	}
	return nil
}

// result is one run of one way.
type result struct {
	joined          time.Duration
	quiet, down, up flow
	failure         string
}

// measure lets both ends enter and sends in one direction after the other. Both
// have left when it returns, whatever happened.
func measure(ctx context.Context, enterGateway, enterDevice entrance, task task, title string, log io.Writer) (value result) {
	ctx, cancel := context.WithCancel(ctx)
	defer cancel()
	started := time.Now()
	gateway, err := enterGateway(ctx)
	if err != nil {
		return result{failure: "the gateway cannot join: " + err.Error()}
	}
	defer gateway.Close()
	device, err := enterDevice(ctx)
	if err != nil {
		return result{failure: "the device cannot join: " + err.Error()}
	}
	defer device.Close()
	value.quiet = pass(ctx, gateway, device, calm, 200*time.Millisecond)
	value.joined = time.Since(started) - calm
	towards := func() error {
		value.down = pass(ctx, gateway, device, task.down, 0)
		value.down.tell(log, title+", towards the device")
		return value.down.err
	}
	back := func() error {
		value.up = pass(ctx, device, gateway, task.up, 0)
		value.up.tell(log, title+", from the device")
		return value.up.err
	}
	directions := []func() error{towards, back}
	if task.upFirst {
		slices.Reverse(directions)
	}
	err = value.quiet.err
	for _, direction := range directions {
		// What has failed once is not waited for again.
		if err == nil {
			err = direction()
		}
	}
	if err != nil {
		value.failure = "failed: " + err.Error()
	}
	return value
}

// brief is one run in a line.
func (value result) brief() string {
	if value.failure != "" {
		return value.failure
	}
	return fmt.Sprintf("%.2f Mbit/s towards the device, %.2f from it", value.down.speed(), value.up.speed())
}

// join is one end, which enters all rooms at once.
func join(ctx context.Context, rooms []roombroker.Room) (_ familysession.ReliableEndpoint, err error) {
	var carriers []roombroker.GatewayCarrier
	var left []io.Closer
	defer func() {
		if err != nil {
			for _, carrier := range carriers {
				carrier.Close()
			}
		}
	}()
	ready, cancel := context.WithTimeout(ctx, joinTimeout)
	defer cancel()
	entered := make(chan error, len(rooms))
	for _, room := range rooms {
		session, err := telemost.New(ctx, room.Telemost())
		if err != nil {
			return nil, err
		}
		carriers, left = append(carriers, session), append(left, session)
		go func() { entered <- session.Connect(ready) }()
	}
	for range rooms {
		err = errors.Join(err, <-entered)
	}
	if err != nil {
		return nil, err
	}
	var stream familysession.ReliableEndpoint
	if plan := rooms[0].Packets; plan != nil {
		stream, err = roombroker.OpenPackets(ctx, *plan, carriers...)
	} else {
		stream, err = reliablestream.New(ctx, carriers[0], sessionprofile.P1.Reliable())
	}
	if err != nil {
		return nil, err
	}
	return end{stream, left}, nil
}

// known is what the sending end tells about itself.
type known struct {
	paths   []reliablestream.Path
	lanes   []packetstream.Lane // of a stream of packets
	repeats uint64              // packets or blocks sent again
	bytes   uint64              // in them
}

func know(from familysession.ReliableEndpoint) known {
	stats := from.Stats()
	value := known{paths: stats.Paths, repeats: stats.Retransmissions, bytes: stats.RetransmittedBytes}
	if stream, ok := from.(interface{ Lanes() []packetstream.Lane }); ok {
		value.lanes = stream.Lanes()
	}
	return value
}

// packets returns how many the lanes have sent and lost.
func (value known) packets() (sent, lost uint64) {
	for _, lane := range value.lanes {
		sent, lost = sent+lane.Packets, lost+lane.Lost
	}
	return
}

// flow is what one end has sent to the other.
type flow struct {
	sent    int
	seconds []int           // bytes that arrived in each
	waits   []time.Duration // of every block on its way
	rest    time.Duration   // that the last blocks needed after the sending ended
	before  known           // what the sender knew at the start,
	each    []known         // at the end of every second
	after   known           // and when all had arrived
	err     error
}

// pass sends blocks for so long, one each time or as many as go. Each begins
// with the time it was sent at, the last one with nothing.
func pass(ctx context.Context, from, to familysession.ReliableEndpoint, length, pause time.Duration) flow {
	ctx, cancel := context.WithCancel(ctx)
	defer cancel()
	started := time.Now()
	received := flow{seconds: make([]int, length/time.Second), before: know(from)}
	sending := make(chan flow, 1)
	go func() {
		var result flow
		for block := make([]byte, blockSize); result.err == nil; result.sent += len(block) {
			at := max(1, time.Since(started))
			if at >= length {
				at = 0
			}
			binary.BigEndian.PutUint64(block, uint64(at))
			if result.err = from.SendContext(ctx, block); at == 0 {
				break
			}
			if pause > 0 {
				time.Sleep(pause)
			}
		}
		if result.err != nil {
			cancel()
		}
		sending <- result
	}()
	watching := make(chan []known, 1)
	go func() {
		var each []known
		ticker := time.NewTicker(time.Second)
		defer ticker.Stop()
		for len(each) < len(received.seconds) {
			select {
			case <-ticker.C:
				each = append(each, know(from))
				continue
			case <-ctx.Done():
			}
			break
		}
		watching <- each
	}()
	quiet := time.AfterFunc(silence, cancel)
	defer quiet.Stop()
	for pending, last := []byte(nil), false; !last; {
		data, err := to.Recv(ctx)
		if err != nil {
			received.err = err
			cancel()
			break
		}
		quiet.Reset(silence)
		now := time.Since(started)
		if second := int(now / time.Second); second < len(received.seconds) {
			received.seconds[second] += len(data)
		}
		for pending = append(pending, data...); len(pending) >= blockSize; pending = pending[blockSize:] {
			at := time.Duration(binary.BigEndian.Uint64(pending))
			if last = at == 0; !last {
				received.waits = append(received.waits, now-at)
			}
		}
	}
	received.rest = max(0, time.Since(started)-length)
	result := <-sending
	received.after = know(from)
	cancel()
	received.each = <-watching
	received.sent, received.err = result.sent, errors.Join(result.err, received.err)
	if len(received.waits) == 0 {
		received.err = errors.Join(received.err, errors.New("nothing has arrived"))
	}
	return received
}

// speed is the average in Mbit/s, without the first second.
func (value flow) speed() float64 {
	sum := 0
	for _, bytes := range value.seconds[1:] {
		sum += bytes
	}
	return float64(sum) * 8 / 1e6 / float64(len(value.seconds)-1)
}

func (value flow) worst() float64 { return float64(slices.Min(value.seconds[1:])) * 8 / 1e6 }

// lost is the share of its packets that the sender counts as lost, in percent.
func (value flow) lost() (float64, bool) {
	sent, lost := value.after.packets()
	sentBefore, lostBefore := value.before.packets()
	if sent > sentBefore {
		return 100 * float64(lost-lostBefore) / float64(sent-sentBefore), true
	}
	if len(value.after.paths) == 0 {
		return 0, false
	}
	sum := 0
	for _, path := range value.after.paths {
		sum += path.Lost
	}
	return float64(sum) / 10 / float64(len(value.after.paths)), true
}

// repeated is the share of what was sent that had to be sent again, in percent.
func (value flow) repeated() float64 {
	return 100 * float64(value.after.bytes-value.before.bytes) / float64(max(1, value.sent))
}

// tell writes what every second of one direction was like. It names no room
// and no address.
func (value flow) tell(output io.Writer, title string) {
	if output == nil {
		return
	}
	fmt.Fprintf(output, "%s\n  %6s %8s %8s %8s %-14s %6s %10s %8s\n  %6s %8s %8s %8s %-14s %6s %10s %8s\n", title,
		"second", "arrived", "found", "ceiling", "state", "trip", "lost", "repeated",
		"", "Mbit/s", "kbit/s", "kbit/s", "", "ms", "of packets", "")
	last := value.before
	for second, now := range value.each {
		found, ceiling, state, trip := "-", "-", "-", "-"
		if len(now.lanes) > 0 {
			var speed, most int
			var longest time.Duration
			var states []string
			for _, lane := range now.lanes {
				speed, most, longest, states = speed+lane.Speed, most+lane.Ceiling, max(longest, lane.Trip), append(states, lane.State)
			}
			found, ceiling, state, trip = fmt.Sprint(speed*8/1000), fmt.Sprint(most*8/1000), strings.Join(states, "+"), fmt.Sprint(longest.Milliseconds())
		} else if len(now.paths) > 0 {
			speed, longest := 0, 0
			for _, path := range now.paths {
				speed, longest = speed+path.Speed, max(longest, path.Trip)
			}
			found, trip = fmt.Sprint(speed), fmt.Sprint(longest)
		}
		lost := "-"
		if sent, gone := now.packets(); len(now.lanes) > 0 {
			sentBefore, goneBefore := last.packets()
			lost = fmt.Sprintf("%d/%d", gone-goneBefore, sent-sentBefore)
		}
		fmt.Fprintf(output, "  %6d %8.2f %8s %8s %-14s %6s %10s %8d\n", second+1, float64(value.seconds[second])*8/1e6, found, ceiling, state, trip, lost, now.repeats-last.repeats)
		last = now
	}
	switch {
	case value.err != nil:
		fmt.Fprintf(output, "  failed: %v\n", value.err)
	case len(value.each) > 0:
		fmt.Fprintf(output, "  the last block arrived %.1f s after the end\n", value.rest.Seconds())
	}
}

// row is the line of the table for the runs of one way.
func row(results []result) string {
	var good []result
	failure := ""
	for _, value := range results {
		if value.failure == "" {
			good = append(good, value)
		} else if failure == "" {
			failure = value.failure
		}
	}
	if len(good) == 0 {
		if failure == "" {
			failure = "not measured"
		}
		return fmt.Sprintf("%4d %s", 0, failure)
	}
	column := func(of func(result) float64) []float64 {
		values := make([]float64, len(good))
		for index, value := range good {
			values[index] = of(value)
		}
		slices.Sort(values)
		return values
	}
	spread := func(values []float64) string { return fmt.Sprintf("%.2f..%.2f", values[0], values[len(values)-1]) }
	share := func(of func(result) (float64, bool)) string {
		var values []float64
		for _, value := range good {
			if percent, ok := of(value); ok {
				values = append(values, percent)
			}
		}
		if len(values) == 0 {
			return "-"
		}
		slices.Sort(values)
		return fmt.Sprintf("%.1f", centre(values))
	}
	down, up := column(func(value result) float64 { return value.down.speed() }), column(func(value result) float64 { return value.up.speed() })
	var waits []time.Duration
	for _, value := range good {
		waits = append(waits, slices.Concat(value.down.waits, value.up.waits)...)
	}
	line := fmt.Sprintf("%4d %6.1f %7.2f %11s %7.2f %7.2f %11s %7.2f %6.0f %7d %8d %7s %9s %7s %9s", len(good),
		centre(column(func(value result) float64 { return value.joined.Seconds() })),
		centre(down), spread(down), column(func(value result) float64 { return value.down.worst() })[0],
		centre(up), spread(up), column(func(value result) float64 { return value.up.worst() })[0],
		centre(column(func(value result) float64 { return float64(middle(value.quiet.waits).Milliseconds()) })),
		middle(waits).Milliseconds(), slices.Max(waits).Milliseconds(),
		share(func(value result) (float64, bool) { return value.down.lost() }), share(func(value result) (float64, bool) { return value.down.repeated(), true }),
		share(func(value result) (float64, bool) { return value.up.lost() }), share(func(value result) (float64, bool) { return value.up.repeated(), true }))
	if failure != "" {
		line += fmt.Sprintf("  and %d %s", len(results)-len(good), failure)
	}
	return line
}

// centre is the middle one of sorted numbers, between the two if they are even.
func centre(sorted []float64) float64 {
	half := len(sorted) / 2
	if len(sorted)%2 == 0 {
		return (sorted[half-1] + sorted[half]) / 2
	}
	return sorted[half]
}

func middle(waits []time.Duration) time.Duration {
	sorted := slices.Sorted(slices.Values(waits))
	return sorted[len(sorted)/2]
}
