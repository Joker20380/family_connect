// Command mesh-speed compares the ways in which MESH can send through rooms of
// a conference service. Both ends are in this program, so it measures the way
// from here to the service and back. It sends nothing but zeros under the veil
// and prints no address. Telemost gives it new rooms for each way unless it is
// told one, МТС Линк has one meeting for all.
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
)

// head names the columns of the table.
var head = fmt.Sprintf("%-16s %8s %8s %8s %8s %8s %8s %8s %8s %8s %8s\n%-16s %8s %8s %8s %8s %8s %8s %8s %8s %8s %8s\n",
	"way", "joined", "down", "worst", "up", "worst", "delay", "loaded", "longest", "lost", "repeated",
	"", "s", "Mbit/s", "second", "Mbit/s", "second", "ms", "ms", "ms", "%", "%")

// way is one of those to compare, without a plan the messages of today.
type way struct {
	name  string
	plan  *roombroker.PacketPlan
	rooms int
}

// ways differ in one thing each from the one before.
func ways() []way {
	plain, estimate, keys, usual := roombroker.UsualPackets(), roombroker.UsualPackets(), roombroker.UsualPackets(), roombroker.UsualPackets()
	plain.KeyFrames, plain.Estimate, plain.Refresh = false, 0, 0
	estimate.KeyFrames, estimate.Refresh = false, 0
	keys.Refresh = 0
	return []way{{"messages", nil, 1}, {"packets", &plain, 1}, {"+ estimate", &estimate, 1}, {"+ key frames", &keys, 1}, {"+ refresh (ON)", &usual, 1}, {"in 3 rooms", &usual, 3}}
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
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()
	if err := run(ctx, os.Stdout, os.Args[1:]); err != nil {
		fmt.Fprintln(os.Stderr, "mesh-speed:", err)
		os.Exit(1)
	}
}

func run(ctx context.Context, output io.Writer, arguments []string) error {
	flags := flag.NewFlagSet("mesh-speed", flag.ContinueOnError)
	address := flags.String("room", "", "link of an empty call to use for everything that needs one room; without it YANDEX_TELEMOST_OAUTH_TOKEN creates the rooms")
	meeting := flags.String("mts", "", "link of an empty permanent meeting of МТС Линк, to measure there instead")
	down := flags.Duration("down", 40*time.Second, "how long to send towards the device; the service may stop a video after half a minute")
	up := flags.Duration("up", 15*time.Second, "how long to send towards the gateway")
	own := flags.String("plan", "", "one more way: fields of mesh-packets that differ from ON, as JSON")
	if err := flags.Parse(arguments); err != nil {
		return err
	}
	if flags.NArg() != 0 || *down < 3*time.Second || *up < 3*time.Second || *down+*up > 10*time.Minute || *address != "" && !roombroker.ValidJoinURL(*address) {
		return errors.New("unusable arguments")
	}
	if *meeting != "" {
		if _, known := mtslink.ParseRoom(*meeting); !known || *address != "" || *own != "" {
			return errors.New("unusable arguments")
		}
		return compareMeeting(ctx, output, mtslink.Config{Room: *meeting}, meetingWays(), *down, *up)
	}
	compared := ways()
	if *own != "" {
		plan := roombroker.UsualPackets()
		if json.Unmarshal([]byte(*own), &plan) != nil || !plan.Valid() {
			return errors.New("unusable plan")
		}
		compared = append(compared, way{"own plan", &plan, 1})
	}
	var provider roombroker.RoomProvider
	if *address == "" {
		var err error
		if provider, err = roombroker.NewTelemostRoomProvider(); err != nil {
			return err
		}
	}
	fmt.Fprint(output, head)
	for _, way := range compared {
		if provider == nil && way.rooms > 1 {
			continue
		}
		rooms := make([]roombroker.Room, way.rooms)
		for index := range rooms {
			rooms[index].JoinURL = *address
			if provider != nil {
				var err error
				if rooms[index], err = provider.CreateRoom(ctx); err != nil {
					return err
				}
			}
		}
		secret := newSecret()
		for index := range rooms {
			rooms[index].Secret, rooms[index].Packets = secret, way.plan
		}
		enter := func(ctx context.Context) (familysession.ReliableEndpoint, error) { return join(ctx, rooms) }
		if _, err := fmt.Fprintf(output, "%-16s %s\n", way.name, measure(ctx, enter, enter, *down, *up)); err != nil || ctx.Err() != nil {
			return errors.Join(err, ctx.Err())
		}
	}
	return nil
}

// compareMeeting goes through the ways of a meeting. Below each it tells what
// both ends have counted, as the service asks for a key frame after a loss and
// may change a packet on its way.
func compareMeeting(ctx context.Context, output io.Writer, config mtslink.Config, ways []meetingWay, down, up time.Duration) error {
	usual := roombroker.UsualPackets()
	limits := packetstream.Config{Packet: mtslink.MaxPacket, Window: usual.Window << 10, Start: usual.Start * 1000 / 8, Ceiling: usual.Ceiling * 1000 / 8, MaxAge: silence}
	fmt.Fprint(output, head)
	for _, way := range ways {
		config.Secret = newSecret()
		var ends []*mtslink.Session
		enter := func(media mtslink.Media) func(context.Context) (familysession.ReliableEndpoint, error) {
			return func(ctx context.Context) (familysession.ReliableEndpoint, error) {
				config := config
				config.Media = media
				session, err := mtslink.Join(ctx, config)
				if err != nil {
					return nil, err
				}
				ends = append(ends, session)
				return packetstream.New(ctx, session, limits)
			}
		}
		fmt.Fprintf(output, "%-16s %s\n", way.name, measure(ctx, enter(mtslink.Media{}), enter(way.media), down, up))
		for index, end := range ends {
			stats := end.Stats()
			fmt.Fprintf(output, "%-16s the %s: %d key frames asked for, %d packets changed, %d dropped\n", "", []string{"gateway", "device"}[index], stats.Requests, stats.Foreign, stats.Dropped)
		}
		if ctx.Err() != nil {
			return ctx.Err()
		}
	}
	return nil
}

func newSecret() string {
	var known [32]byte
	rand.Read(known[:])
	return veil.Secret("mesh-speed", hex.EncodeToString(known[:]))
}

// measure lets both ends enter and sends in one direction after the other. It
// returns the columns of the table.
func measure(ctx context.Context, enterGateway, enterDevice func(context.Context) (familysession.ReliableEndpoint, error), down, up time.Duration) string {
	ctx, cancel := context.WithCancel(ctx)
	defer cancel()
	started := time.Now()
	gateway, err := enterGateway(ctx)
	if err != nil {
		return "the gateway cannot join: " + err.Error()
	}
	defer gateway.Close()
	device, err := enterDevice(ctx)
	if err != nil {
		return "the device cannot join: " + err.Error()
	}
	defer device.Close()
	quiet := pass(ctx, gateway, device, 3*time.Second, 200*time.Millisecond)
	joined := time.Since(started) - 3*time.Second
	towards, back := pass(ctx, gateway, device, down, 0), pass(ctx, device, gateway, up, 0)
	speeds := fmt.Sprintf("%8.1f %8.2f %8.2f %8.2f %8.2f", joined.Seconds(), towards.speed(), towards.worst(), back.speed(), back.worst())
	if err := errors.Join(quiet.err, towards.err, back.err); err != nil {
		return speeds + " failed: " + err.Error()
	}
	stats, lost := gateway.Stats(), "-"
	if len(stats.Paths) > 0 {
		sum := 0
		for _, path := range stats.Paths {
			sum += path.Lost
		}
		lost = fmt.Sprintf("%.1f", float64(sum)/10/float64(len(stats.Paths)))
	}
	waits := slices.Concat(towards.waits, back.waits)
	return fmt.Sprintf("%s %8d %8d %8d %8s %8.1f", speeds, middle(quiet.waits).Milliseconds(), middle(waits).Milliseconds(), slices.Max(waits).Milliseconds(),
		lost, 100*float64(stats.RetransmittedBytes)/float64(max(1, quiet.sent+towards.sent)))
}

// join is one end, which enters all rooms at once.
func join(ctx context.Context, rooms []roombroker.Room) (end familysession.ReliableEndpoint, err error) {
	var carriers []roombroker.GatewayCarrier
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
		carriers = append(carriers, session)
		go func() { entered <- session.Connect(ready) }()
	}
	for range rooms {
		err = errors.Join(err, <-entered)
	}
	if err != nil {
		return nil, err
	}
	if plan := rooms[0].Packets; plan != nil {
		return roombroker.OpenPackets(ctx, *plan, carriers...)
	}
	return reliablestream.New(ctx, carriers[0], sessionprofile.P1.Reliable())
}

// flow is what one end has sent to the other.
type flow struct {
	sent    int
	seconds []int           // bytes that arrived in each
	waits   []time.Duration // of every block on its way
	err     error
}

// pass sends blocks for so long, one each time or as many as go. Each begins
// with the time it was sent at, the last one with nothing.
func pass(ctx context.Context, from, to familysession.ReliableEndpoint, length, pause time.Duration) flow {
	ctx, cancel := context.WithCancel(ctx)
	defer cancel()
	started := time.Now()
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
	received := flow{seconds: make([]int, length/time.Second)}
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
	result := <-sending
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

func middle(waits []time.Duration) time.Duration {
	sorted := slices.Sorted(slices.Values(waits))
	return sorted[len(sorted)/2]
}
