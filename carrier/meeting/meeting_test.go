package meeting

import (
	"bytes"
	"context"
	"errors"
	"slices"
	"sync"
	"testing"
	"testing/synctest"
	"time"

	"github.com/Joker20380/family_connect/carrier/familysession"
	"github.com/Joker20380/family_connect/carrier/meeting/meetingtest"
	"github.com/Joker20380/family_connect/carrier/packetstream"
	"github.com/Joker20380/family_connect/carrier/roombroker"
)

const (
	firstLink  = "https://my.mts-link.ru/j/100/1"
	secondLink = "https://my.mts-link.ru/j/100/2"
)

// stand is a gateway in meetings. Its exchange tells the device the name of a
// session, which echoes everything.
type stand struct {
	*Host
	test *testing.T
	hall *meetingtest.Hall // unless it is elsewhere
	door Join              // of the devices
	stop func()

	mu       sync.Mutex
	order    *roombroker.MeetingOrder // that wants the meetings first
	failure  error
	events   []string
	troubles int
	silent   bool // the gateway asks nobody who they are
	sessions int
}

func (stand *stand) wants(links ...string) {
	stand.mu.Lock()
	defer stand.mu.Unlock()
	plan := roombroker.UsualPackets()
	stand.order = &roombroker.MeetingOrder{Meetings: roombroker.Meetings{Links: links, First: true}, Devices: 2, Packets: &plan}
}

func (stand *stand) seen() []string {
	stand.mu.Lock()
	defer stand.mu.Unlock()
	events := stand.events
	stand.events = nil
	return events
}

// served counts the devices that have been introduced.
func (stand *stand) served() int {
	stand.mu.Lock()
	defer stand.mu.Unlock()
	return stand.sessions
}

// introduce is what the broker does without all that has to do with trust.
func (stand *stand) introduce(ctx context.Context, endpoint familysession.PacketEndpoint) {
	stand.mu.Lock()
	silent := stand.silent
	stand.sessions++
	id := string(rune('a' + stand.sessions))
	stand.mu.Unlock()
	if silent {
		<-ctx.Done()
		return
	}
	if hello, err := endpoint.Recv(ctx); err != nil || string(hello) != "hello" {
		return
	}
	place := roombroker.PlaceOf(ctx)
	line, err := place.Gateway.(seats).board.seat(id, place.Gateway.(seats).order.Devices)
	if err != nil {
		_ = endpoint.SendContext(ctx, []byte("full"))
		_, _ = endpoint.Recv(ctx)
		return
	}
	session, err := roombroker.OpenPackets(context.Background(), place.Packets, line)
	if err != nil {
		stand.test.Error(err)
		return
	}
	go func() {
		defer session.Close()
		for {
			word, err := session.Recv(context.Background())
			if err != nil || session.SendContext(context.Background(), word) != nil {
				return
			}
		}
	}()
	_ = endpoint.SendContext(ctx, []byte(id))
	_, _ = endpoint.Recv(ctx)
}

// open starts the gateway. It enters its meetings through a door of its own.
func (stand *stand) open(ctx context.Context, door Join) {
	stand.Host = NewHost(HostConfig{Join: door, Introduce: stand.introduce,
		Order: func() (*roombroker.MeetingOrder, error) {
			stand.mu.Lock()
			defer stand.mu.Unlock()
			return stand.order, stand.failure
		},
		Event: func(event string) {
			stand.mu.Lock()
			defer stand.mu.Unlock()
			stand.events = append(stand.events, event)
		},
		Trouble: func(error) {
			stand.mu.Lock()
			defer stand.mu.Unlock()
			stand.troubles++
		}})
	ctx, cancel := context.WithCancel(ctx)
	done := make(chan struct{})
	go func() {
		defer close(done)
		stand.Run(ctx)
	}()
	stand.stop = func() { cancel(); <-done }
}

// standsIn runs a gateway in virtual time.
func standsIn(test *testing.T, run func(ctx context.Context, stand *stand), links ...string) {
	test.Helper()
	synctest.Test(test, func(test *testing.T) {
		hall := meetingtest.New()
		stand := &stand{test: test, hall: hall, door: hall.Door(false)}
		stand.wants(links...)
		stand.open(test.Context(), hall.Door(true))
		defer stand.stop()
		synctest.Wait()
		run(test.Context(), stand)
	})
}

// device is one with a session in a meeting.
type device struct {
	visit   *Visit
	session *packetstream.Stream
}

func (device *device) close() {
	if device.session != nil {
		device.session.Close()
	}
	device.visit.Close()
}

var errFullHere = errors.New("the gateway has no place here")

// visit brings a device to the gateway. Without a place there it is an error.
func (stand *stand) visit(ctx context.Context, search *Search) (*device, error) {
	ready, cancel := context.WithTimeout(ctx, 30*time.Second)
	defer cancel()
	visit, err := search.Round(ctx, ready)
	if err != nil {
		return nil, err
	}
	if err := visit.Stream.SendContext(ready, []byte("hello")); err != nil {
		visit.Close()
		return nil, err
	}
	id, err := visit.Stream.Recv(ready)
	if err == nil && string(id) == "full" {
		err = errFullHere
	}
	if err != nil {
		visit.Close()
		return nil, err
	}
	carrier, err := visit.Session(roombroker.Descriptor{SetupID: string(id)})
	if err != nil {
		visit.Close()
		return nil, err
	}
	visit.Stream.Close()
	plan := roombroker.UsualPackets()
	session, err := roombroker.OpenPackets(ctx, plan, carrier)
	if err != nil {
		visit.Close()
		return nil, err
	}
	return &device{visit, session}, nil
}

func (stand *stand) device(ctx context.Context, links ...string) *device {
	stand.test.Helper()
	device, err := stand.visit(ctx, NewSearch(roombroker.Meetings{Links: links}, stand.door))
	if err != nil {
		stand.test.Fatal(err)
	}
	return device
}

// works sends a word through the session, and tells how long it was away.
func (device *device) works(ctx context.Context) (time.Duration, error) {
	ctx, cancel := context.WithTimeout(ctx, time.Minute)
	defer cancel()
	began, word := time.Now(), bytes.Repeat([]byte("still here "), 1000)
	if err := device.session.SendContext(ctx, word); err != nil {
		return 0, err
	}
	for got := 0; got < len(word); {
		part, err := device.session.Recv(ctx)
		if err != nil {
			return 0, err
		}
		if !bytes.Equal(part, word[got:got+len(part)]) {
			return 0, errors.New("another word")
		}
		got += len(part)
	}
	return time.Since(began), nil
}

func (stand *stand) check(ctx context.Context, limit time.Duration, devices ...*device) {
	stand.test.Helper()
	for index, device := range devices {
		if took, err := device.works(ctx); err != nil || took > limit {
			stand.test.Fatal("device ", index, ": ", err, " after ", took)
		}
	}
}

func TestDevicesShareAMeeting(test *testing.T) {
	standsIn(test, func(ctx context.Context, stand *stand) {
		if gateways, _ := stand.hall.Present(firstLink); gateways != 1 || !slices.Equal(stand.seen(), []string{"meeting_entered"}) {
			test.Fatal("the gateway is not there")
		}
		first, second := stand.device(ctx, firstLink), stand.device(ctx, firstLink)
		stand.check(ctx, time.Second, first, second)
		// The third one finds no place, and not even in vain a second time.
		search := NewSearch(roombroker.Meetings{Links: []string{firstLink}}, stand.door)
		if _, err := stand.visit(ctx, search); err != errFullHere {
			test.Fatal(err)
		}
		if _, err := stand.visit(ctx, search); err != errNowhere {
			test.Fatal(err)
		}
		first.close()
		stand.check(ctx, time.Second, second)
		third := stand.device(ctx, firstLink)
		stand.check(ctx, time.Second, second, third)
		time.Sleep(10 * time.Minute)
		stand.check(ctx, time.Second, second, third)
		second.close()
		third.close()
		if _, devices := stand.hall.Present(firstLink); devices != 0 {
			test.Fatal("a device is still there")
		}
	}, firstLink)
}

func TestEveryoneComesBackIntoAMeeting(test *testing.T) {
	standsIn(test, func(ctx context.Context, stand *stand) {
		first, second := stand.device(ctx, firstLink), stand.device(ctx, firstLink)
		defer first.close()
		defer second.close()
		// All are thrown out.
		stand.hall.End(firstLink)
		stand.check(ctx, 3*time.Second, first, second)
		// The meeting is away for a while.
		stand.hall.Shut(firstLink, true)
		stand.hall.End(firstLink)
		time.Sleep(10 * time.Second)
		stand.hall.Shut(firstLink, false)
		stand.check(ctx, 10*time.Second, first, second)
		if stand.troubles == 0 {
			test.Fatal("the gateway has not told that it was out")
		}
		// It is away for too long.
		stand.hall.Shut(firstLink, true)
		stand.hall.End(firstLink)
		if _, err := first.works(ctx); err == nil {
			test.Fatal("the session has outlived everything")
		}
		time.Sleep(time.Hour)
		stand.hall.Shut(firstLink, false)
		time.Sleep(longestPause)
		if gateways, _ := stand.hall.Present(firstLink); gateways != 1 {
			test.Fatal("the gateway did not come back")
		}
		// So the last hour took a few attempts, and not thousands.
		if stand.troubles > 60 {
			test.Fatal(stand.troubles, " attempts")
		}
		third := stand.device(ctx, firstLink)
		defer third.close()
		stand.check(ctx, time.Second, third)
	}, firstLink)
}

// A connection may die without a word to anybody.
func TestSilenceBringsADeviceBack(test *testing.T) {
	standsIn(test, func(ctx context.Context, stand *stand) {
		device := stand.device(ctx, firstLink)
		defer device.close()
		stand.hall.DeafenDevices(firstLink)
		stand.check(ctx, 14*time.Second, device)
		if stand.hall.Visits(firstLink) != 2 {
			test.Fatal(stand.hall.Visits(firstLink), " visits")
		}
		// A gateway that is deaf comes anew when it has had no device for long.
		device.close()
		stand.hall.Deafen(firstLink)
		if _, err := stand.visit(ctx, NewSearch(roombroker.Meetings{Links: []string{firstLink}}, stand.door)); !errors.Is(err, context.DeadlineExceeded) {
			test.Fatal(err)
		}
		time.Sleep(hostIdle)
		next := stand.device(ctx, firstLink)
		defer next.close()
		stand.check(ctx, time.Second, next)
	}, firstLink)
}

func TestGatewayFollowsTheOrder(test *testing.T) {
	standsIn(test, func(ctx context.Context, stand *stand) {
		present := func(links ...string) {
			test.Helper()
			for _, link := range []string{firstLink, secondLink} {
				if gateways, _ := stand.hall.Present(link); (gateways == 1) != slices.Contains(links, link) {
					test.Fatal("the gateway is not where it should be")
				}
			}
		}
		first := stand.device(ctx, firstLink)
		defer first.close()
		stand.wants(firstLink, secondLink)
		time.Sleep(orderTime + time.Second)
		present(firstLink, secondLink)
		stand.check(ctx, time.Second, first)
		second := stand.device(ctx, secondLink)
		defer second.close()
		// An order that makes no sense changes nothing and is told once.
		stand.mu.Lock()
		stand.failure = errors.New("no sense")
		stand.mu.Unlock()
		stand.seen()
		time.Sleep(5 * time.Minute)
		if events := stand.seen(); !slices.Equal(events, []string{"meetings_order_rejected"}) {
			test.Fatal(events)
		}
		present(firstLink, secondLink)
		stand.mu.Lock()
		stand.failure = nil
		stand.mu.Unlock()
		// The devices of a meeting that is given up hear it, the others go on.
		stand.wants(secondLink)
		time.Sleep(orderTime)
		began := time.Now()
		if _, err := first.works(ctx); err == nil || time.Since(began) > time.Second {
			test.Fatal(err, time.Since(began))
		}
		present(secondLink)
		stand.check(ctx, time.Second, second)
		stand.mu.Lock()
		stand.order = nil
		stand.mu.Unlock()
		time.Sleep(orderTime + time.Second)
		present()
		if stand.Meetings(roombroker.Identity{}) != nil {
			test.Fatal("devices are told of meetings that are over")
		}
	}, firstLink)
}

func person(number int) roombroker.Identity {
	return roombroker.Identity{PublicKey: [32]byte{byte(number), byte(number >> 8)}}
}

// While there are enough meetings each device has one for itself.
func TestDevicesSpreadOverTheMeetings(test *testing.T) {
	links := []string{firstLink, secondLink, "https://my.mts-link.ru/j/100/3"}
	standsIn(test, func(ctx context.Context, stand *stand) {
		homes := func(from, to int) (count map[string]int) {
			test.Helper()
			count = map[string]int{}
			for number := from; number < to; number++ {
				told := stand.Meetings(person(number))
				if again := stand.Meetings(person(number)); !told.First || !told.Valid() || len(told.Links) != len(links) || !slices.Equal(again.Links, told.Links) {
					test.Fatal(told.Links, again.Links)
				}
				count[told.Links[0]]++
			}
			return count
		}
		evenly := func(count map[string]int, each int) {
			test.Helper()
			for _, link := range links {
				if count[link] != each {
					test.Fatal(count)
				}
			}
		}
		evenly(homes(0, 3), 1)
		evenly(homes(0, 30), 10)
		// Those of the first meeting are here day after day, and the others not.
		// So new ones do not go there.
		regular := []int{0, 3, 6, 9, 12, 15}
		for range 3 {
			time.Sleep(homeTime / 2)
			for _, number := range regular {
				if stand.Meetings(person(number)).Links[0] != links[0] {
					test.Fatal("a device has lost its home")
				}
			}
		}
		if count := homes(30, 36); count[links[0]] != 0 || count[links[1]] != 3 {
			test.Fatal(count)
		}
		// The operator's order is as it was.
		if !slices.Equal(stand.order.Links, links) {
			test.Fatal(stand.order.Links)
		}
	}, links...)
}

// Devices are not sent first to where the gateway does not get in itself.
func TestDevicesAreToldWhereTheGatewayIs(test *testing.T) {
	standsIn(test, func(ctx context.Context, stand *stand) {
		told := func(first bool, links ...string) {
			test.Helper()
			for number := range 2 {
				if meetings := stand.Meetings(person(number)); meetings.First != first || !slices.Equal(meetings.Links, links) {
					test.Fatal(number, meetings.First, meetings.Links)
				}
			}
		}
		apart := func() {
			test.Helper()
			one, other := stand.Meetings(person(0)), stand.Meetings(person(1))
			if !one.First || !other.First || one.Links[0] != firstLink || other.Links[0] != secondLink {
				test.Fatal(one.Links, other.Links)
			}
		}
		shut := func(link string, shut bool) {
			stand.hall.Shut(link, shut)
			stand.hall.End(link)
		}
		apart()
		// A moment does not matter.
		shut(firstLink, true)
		time.Sleep(outTime / 2)
		apart()
		time.Sleep(outTime)
		told(true, secondLink, firstLink)
		shut(secondLink, true)
		time.Sleep(outTime + 2*time.Second)
		told(false, firstLink, secondLink)
		shut(firstLink, false)
		time.Sleep(longestPause)
		told(true, firstLink, secondLink)
		// What the order no longer names is new when it is there again.
		stand.wants(firstLink)
		time.Sleep(orderTime + time.Second)
		stand.wants(firstLink, secondLink)
		time.Sleep(orderTime)
		stand.device(ctx, firstLink).close()
		if stand.Meetings(person(2)).Links[0] != secondLink {
			test.Fatal("the gateway has not forgotten that it was out")
		}
	}, firstLink, secondLink)
}

// Whoever knows the secrets of the meeting may say what it likes there, also
// under the names of others, and does not get in between a device and the
// gateway.
func TestSessionsAreSafeFromTheOthers(test *testing.T) {
	standsIn(test, func(ctx context.Context, stand *stand) {
		device := stand.device(ctx, firstLink)
		defer device.close()
		busy, stop := context.WithCancel(ctx)
		var workers sync.WaitGroup
		defer func() { stop(); workers.Wait() }()
		var voices [2]packetstream.Link // one hears what devices say, the other the gateway
		for index := range voices {
			voices[index], _ = stand.hall.Door(index == 0)(ctx, firstLink)
			defer voices[index].Close()
		}
		var mu sync.Mutex
		var heard [2]int
		said := map[string]bool{} // by the voices, which hear each other as well
		for index, voice := range voices {
			workers.Add(1)
			go func() {
				defer workers.Done()
				for {
					packet, err := voice.Recv(busy)
					if err != nil {
						return
					}
					mu.Lock()
					if !said[string(packet)] {
						heard[index]++
						words := [][]byte{packet, append(packet[:nameSize:nameSize], "hello, this is me"...)}
						for at := nameSize; at < min(len(packet), 32); at++ { // wherever the numbers are
							forged := bytes.Clone(packet)
							forged[at] ^= 0x10
							words = append(words, forged)
						}
						for _, word := range words {
							said[string(word)] = true
							for _, other := range voices { // to the device and to the gateway
								other.Send(0, word, false)
							}
						}
					}
					mu.Unlock()
				}
			}()
		}
		for range 5 {
			stand.check(ctx, time.Second, device)
			time.Sleep(time.Second)
		}
		mu.Lock()
		defer mu.Unlock()
		if heard[0] == 0 || heard[1] == 0 {
			test.Fatal("nobody was disturbed")
		}
	}, firstLink)
}

// Devices that are cut off in the introduction hold up the others only for as
// long as they have a place.
func TestIntroductionsAreLimited(test *testing.T) {
	standsIn(test, func(ctx context.Context, stand *stand) {
		stand.silent = true
		var visits []*Visit
		for range introductions + 1 {
			visit, err := NewSearch(roombroker.Meetings{Links: []string{firstLink}}, stand.door).Round(ctx, ctx)
			if len(visits) == introductions {
				if err == nil {
					test.Fatal("the gateway has answered too many")
				}
				break
			}
			if err != nil {
				test.Fatal(err)
			}
			visits = append(visits, visit)
		}
		stand.stop()
		for _, visit := range visits {
			visit.Close()
		}
	}, firstLink)
}

// What is still on its way when a line ends does not begin a new one.
func TestNameOfALineIsNotUsedAgain(test *testing.T) {
	synctest.Test(test, func(test *testing.T) {
		hall := meetingtest.New()
		var called []*line
		board := newSwitchboard(func(line *line) bool { called = append(called, line); return true })
		gateway, _ := hall.Door(true)(test.Context(), firstLink)
		device, _ := hall.Door(false)(test.Context(), firstLink)
		done := make(chan struct{})
		go func() { defer close(done); board.pass(test.Context(), gateway) }()
		calls := &recorder{}
		stream, err := packetstream.New(test.Context(), calls, roombroker.UsualPackets().Stream(MaxPacket))
		if err != nil {
			test.Fatal(err)
		}
		time.Sleep(time.Second)
		stream.Close()
		call := append([]byte("name"), calls.packets[0]...)
		if !packetstream.Calls(calls.packets[0]) || device.Send(0, call, false) != nil {
			test.Fatal("no call")
		}
		synctest.Wait()
		if len(called) != 1 || called[0].name != name([]byte("name")) {
			test.Fatal(len(called), " lines")
		}
		called[0].Close()
		device.Send(0, call, false)
		device.Send(0, []byte("othernothing that calls"), false)
		synctest.Wait()
		if len(called) != 1 {
			test.Fatal("a line that is over is there again")
		}
		time.Sleep(quarantine)
		device.Send(0, call, false)
		synctest.Wait()
		if len(called) != 2 {
			test.Fatal("the name is never free again")
		}
		gateway.Close()
		<-done
	})
}

// recorder keeps what a stream says to nobody.
type recorder struct{ packets [][]byte }

func (*recorder) Lanes() int { return 1 }
func (recorder *recorder) Send(_ int, packet []byte, _ bool) error {
	recorder.packets = append(recorder.packets, bytes.Clone(packet))
	return nil
}
func (*recorder) Recv(ctx context.Context) ([]byte, error) { <-ctx.Done(); return nil, ctx.Err() }
func (*recorder) Close() error                             { return nil }
