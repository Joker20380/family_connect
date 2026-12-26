package qualification

import (
	"context"
	"crypto/rand"
	"encoding/json"
	"errors"
	"io"
	"slices"
	"sync"
	"sync/atomic"
	"testing"
	"time"

	"github.com/Joker20380/family_connect/carrier/familysession"
	"github.com/Joker20380/family_connect/carrier/gatewayruntime"
	"github.com/Joker20380/family_connect/carrier/internal/disposable"
	"github.com/Joker20380/family_connect/carrier/meeting"
	"github.com/Joker20380/family_connect/carrier/meeting/meetingtest"
	"github.com/Joker20380/family_connect/carrier/mtslink"
	"github.com/Joker20380/family_connect/carrier/mtslink/mtslinktest"
	"github.com/Joker20380/family_connect/carrier/roombroker"
	"github.com/Joker20380/family_connect/carrier/startupdiag"
	"github.com/Joker20380/family_connect/carrier/underlay"
	"github.com/Joker20380/family_connect/carrier/wholedevice"
)

const (
	firstMeeting  = "https://my.mts-link.ru/j/100/1"
	secondMeeting = "https://my.mts-link.ru/j/100/2"
)

// waiting is a gateway that also waits for its devices in standing meetings.
type waiting struct {
	*host
	hall *meetingtest.Hall
	door meeting.Join // of the devices
	asks atomic.Int32 // in Telemost, for a way in

	mu    sync.Mutex
	order *roombroker.MeetingOrder
}

func ordered(devices int, links ...string) *roombroker.MeetingOrder {
	plan := roombroker.UsualPackets()
	return &roombroker.MeetingOrder{Meetings: roombroker.Meetings{Links: links, First: true}, Devices: devices, Packets: &plan}
}

func (gateway *waiting) wants(order *roombroker.MeetingOrder) {
	gateway.mu.Lock()
	defer gateway.mu.Unlock()
	gateway.order = order
}

func waits(test *testing.T, profile []byte, order *roombroker.MeetingOrder) *waiting {
	test.Helper()
	hall := meetingtest.New()
	gateway := &waiting{hall: hall, door: hall.Door(false), order: order}
	gateway.host = prepared(test, profile)
	gateway.veiled = true
	gateway.extend = func(config *gatewayruntime.Config) {
		config.Meeting = hall.Door(true)
		config.Meetings = func() (*roombroker.MeetingOrder, error) {
			gateway.mu.Lock()
			defer gateway.mu.Unlock()
			return gateway.order, nil
		}
	}
	gateway.run(test)
	for _, link := range order.Links {
		for present, _ := gateway.hall.Present(link); present != 1; present, _ = gateway.hall.Present(link) {
			time.Sleep(time.Millisecond)
		}
	}
	return gateway
}

// start is one attempt of a device.
type start struct {
	session *wholedevice.Session
	events  []string
	result  *startupdiag.Result
	took    time.Duration
}

// reach lets a device try both ways. Telemost may be closed for it.
func (gateway *waiting) reach(test *testing.T, profile []byte, known *roombroker.Meetings, telemost bool) (start, error) {
	test.Helper()
	ctx, cancel := context.WithCancel(startupdiag.Start(context.Background(), 1))
	test.Cleanup(cancel)
	network, err := underlay.New(ctx, "127.0.0.1:53", func(int) bool { return true })
	if err != nil {
		test.Fatal(err)
	}
	test.Cleanup(func() { network.Close() })
	device := Provider{Address: gateway.provider.Address, DialContext: network.DialContext}
	seed := gateway.seed(device)
	transport := wholedevice.PacketTransport{Dedicated: device.Gateway, Meeting: gateway.door, Meetings: known,
		Seed: func(lifetime, ready context.Context, room roombroker.Room) (familysession.PacketEndpoint, error) {
			gateway.asks.Add(1)
			return seed(lifetime, ready, room)
		}}
	if !telemost {
		transport.Seed = func(_, ready context.Context, _ roombroker.Room) (familysession.PacketEndpoint, error) {
			<-ready.Done()
			return nil, ready.Err()
		}
	}
	var lock sync.Mutex
	var result start
	began := time.Now()
	result.session, err = wholedevice.OpenProvisionedWithTransport(ctx, profile, gateway.known(test), network, func(event string) {
		lock.Lock()
		defer lock.Unlock()
		result.events = append(result.events, event)
	}, transport)
	result.took = time.Since(began)
	startupdiag.Complete(ctx, err)
	result.result = startupdiag.Snapshot(ctx)
	if err == nil {
		test.Cleanup(result.session.Close)
	}
	return result, err
}

func (gateway *waiting) reached(test *testing.T, profile []byte, known *roombroker.Meetings, telemost bool) start {
	test.Helper()
	result, err := gateway.reach(test, profile, known, telemost)
	if err != nil {
		test.Fatal(err)
	}
	works(test, result.session)
	return result
}

// forgotten makes a device begin with Telemost, as after a long pause.
func (gateway *waiting) forgotten(test *testing.T, profile []byte) {
	test.Helper()
	for _, link := range gateway.order.Links {
		gateway.hall.Shut(link, true)
	}
	gateway.reached(test, profile, &gateway.order.Meetings, true).session.Close()
	for _, link := range gateway.order.Links {
		gateway.hall.Shut(link, false)
	}
}

func TestDeviceLearnsWhereTheGatewayWaits(test *testing.T) {
	devices, profile := disposable.Family(test, 1)
	gateway := waits(test, profile, ordered(3, firstMeeting, secondMeeting))
	visits := func() int { return gateway.hall.Visits(firstMeeting) + gateway.hall.Visits(secondMeeting) }
	usual := gateway.reached(test, devices[0], nil, true)
	if usual.result.Meeting != "" {
		test.Fatal("a device that knows no meeting tells of one")
	}
	session := usual.session
	told := session.Meetings()
	if told == nil || len(told.Links) != 2 || !slices.Contains(told.Links, firstMeeting) || !slices.Contains(told.Links, secondMeeting) {
		test.Fatal("the device does not know the meetings")
	}
	session.Close()
	// One of a version that does not ask hears nothing.
	session = gateway.connect(test, devices[0], gateway.known(test))
	if session.Meetings() != nil || visits() != 0 {
		test.Fatal("the meetings have mattered to a device that does not need them")
	}
	session.Close()
	// Telemost is closed for the device from now on. It has kept the meetings as text.
	raw, err := json.Marshal(told)
	if err != nil {
		test.Fatal(err)
	}
	kept, err := roombroker.ParseMeetings(raw)
	if err != nil {
		test.Fatal(err)
	}
	gateway.reached(test, devices[0], kept, false).session.Close()
	if visits() != 1 {
		test.Fatal(visits(), " visits")
	}
}

// Telemost is for a device that does not know the meeting yet, for one that does
// not get to its gateway there, and for one whose sessions do not last there.
func TestDeviceBeginsInTheMeeting(test *testing.T) {
	devices, profile := disposable.Family(test, 1)
	gateway := waits(test, profile, ordered(3, firstMeeting))
	first := gateway.reached(test, devices[0], nil, true)
	known := first.session.Meetings()
	first.session.Close()
	gateway.reached(test, devices[0], known, true).session.Close()
	gateway.expect(test, "meeting_session")
	gateway.asks.Store(0)
	begun := gateway.reached(test, devices[0], known, true)
	if begun.took > 2*time.Second || begun.result.Meeting != "USED" || begun.result.MeetingFailure != "" || gateway.asks.Load() != 0 {
		test.Fatal(begun.took, *begun.result, gateway.asks.Load())
	}
	begun.session.Close()
	gateway.hall.Shut(firstMeeting, true)
	begun = gateway.reached(test, devices[0], known, true)
	if begun.took > 3*time.Second || begun.result.Meeting != "TRIED" || begun.result.MeetingFailure == "" || begun.result.Status != "SUCCEEDED" {
		test.Fatal(begun.took, *begun.result)
	}
	begun.session.Close()
	gateway.hall.Shut(firstMeeting, false)
	begun = gateway.reached(test, devices[0], known, true)
	if begun.result.Meeting != "USED" {
		test.Fatal("the device has not come back into the meeting: ", *begun.result)
	}
	gateway.hall.Shut(firstMeeting, true)
	gateway.hall.End(firstMeeting)
	for fell := time.Now(); !begun.session.Failed(); time.Sleep(100 * time.Millisecond) {
		if time.Since(fell) > 30*time.Second {
			test.Fatal("the session goes on without its meeting")
		}
	}
	begun.session.Close()
	gateway.hall.Shut(firstMeeting, false)
	begun = gateway.reached(test, devices[0], known, true)
	if begun.result.Meeting != "KNOWN" {
		test.Fatal("the device begins where its session did not last: ", *begun.result)
	}
}

// The operator may still want it the other way round.
func TestDeviceFindsTheGatewayInAMeeting(test *testing.T) {
	devices, profile := disposable.Family(test, 2)
	order := ordered(3, firstMeeting)
	order.First = false
	gateway := waits(test, profile, order)
	known := &roombroker.Meetings{Links: []string{firstMeeting}}
	gateway.forgotten(test, devices[0])
	first := gateway.reached(test, devices[0], known, false)
	if first.took < 5*time.Second || first.took > 7*time.Second {
		test.Fatal("the first start took ", first.took)
	}
	steps := []string{"bootstrap_cache_loaded", "bootstrap_meeting_entered", "bootstrap_carrier_connected", "bootstrap_family_auth", "bootstrap_descriptor_received", "bootstrap_closed_before_dedicated", "dedicated_data_ready"}
	if !slices.Equal(first.events, steps) {
		test.Fatal(first.events)
	}
	if first.result.Status != "SUCCEEDED" || first.result.Cause != "NONE" || first.result.Meeting != "USED" || first.session.Meetings() == nil {
		test.Fatal(*first.result)
	}
	// Another device shares the meeting, and the next start does not wait.
	second := gateway.reached(test, devices[1], known, false)
	if second.took > 2*time.Second {
		test.Fatal("the second start took ", second.took)
	}
	works(test, first.session)
	first.session.Close()
	works(test, second.session)
	again := gateway.reached(test, devices[0], known, false)
	works(test, second.session)
	again.session.Close()
	second.session.Close()
	if _, present := gateway.hall.Present(firstMeeting); present != 0 {
		test.Fatal("a device has stayed behind")
	}
	// Telemost is open again. Both ways are tried at once, and either will do.
	works(test, gateway.reached(test, devices[0], known, true).session)
}

func TestSessionOutlivesTheMeeting(test *testing.T) {
	devices, profile := disposable.Family(test, 2)
	gateway := waits(test, profile, ordered(3, firstMeeting))
	known := &roombroker.Meetings{Links: []string{firstMeeting}, First: true}
	first, second := gateway.reached(test, devices[0], known, false), gateway.reached(test, devices[1], known, false)
	for range 2 {
		gateway.hall.End(firstMeeting)
		works(test, first.session)
		works(test, second.session)
	}
	if gateway.hall.Visits(firstMeeting) < 6 {
		test.Fatal("the devices were not thrown out")
	}
	// Nobody notices a connection that is dead but the devices, after a while.
	gateway.hall.Shut(firstMeeting, true)
	gateway.hall.End(firstMeeting)
	time.Sleep(3 * time.Second)
	gateway.hall.Shut(firstMeeting, false)
	works(test, first.session)
	works(test, second.session)
}

func TestFullMeetingSendsTheDeviceToTheNextOne(test *testing.T) {
	devices, profile := disposable.Family(test, 3)
	gateway := waits(test, profile, ordered(1, firstMeeting, secondMeeting))
	known := &roombroker.Meetings{Links: []string{firstMeeting, secondMeeting}, First: true}
	first := gateway.reached(test, devices[0], known, false)
	second := gateway.reached(test, devices[1], known, false)
	for _, link := range known.Links {
		if _, present := gateway.hall.Present(link); present != 1 {
			test.Fatal("the devices are not where they should be")
		}
	}
	third, err := gateway.reach(test, devices[2], known, true)
	if err != nil {
		test.Fatal("no place in a meeting has kept the device from Telemost: ", err)
	}
	works(test, third.session)
	works(test, first.session)
	works(test, second.session)
	first.session.Close()
	third.session.Close()
	works(test, gateway.reached(test, devices[2], known, false).session)
}

func TestDevicesHearAtOnceThatTheMeetingIsOver(test *testing.T) {
	devices, profile := disposable.Family(test, 1)
	gateway := waits(test, profile, ordered(3, firstMeeting))
	known := &roombroker.Meetings{Links: []string{firstMeeting}, First: true}
	session := gateway.reached(test, devices[0], known, false).session
	stopped := time.Now()
	if err := gateway.stop(); err != nil {
		test.Fatal(err)
	}
	for !session.Failed() {
		if time.Since(stopped) > 2*time.Second {
			test.Fatal("the device still waits for a gateway that has stopped")
		}
		time.Sleep(10 * time.Millisecond)
	}
	if present, _ := gateway.hall.Present(firstMeeting); present != 0 {
		test.Fatal("the gateway has stayed behind")
	}
}

func TestDeviceFailsLikeWithoutMeetingsIfNothingAnswers(test *testing.T) {
	devices, profile := disposable.Family(test, 1)
	gateway := waits(test, profile, ordered(3, firstMeeting))
	gateway.hall.Shut(secondMeeting, true)
	ctx, cancel := context.WithTimeout(startupdiag.Start(context.Background(), 1), 7*time.Second)
	defer cancel()
	network, err := underlay.New(ctx, "127.0.0.1:53", func(int) bool { return true })
	if err != nil {
		test.Fatal(err)
	}
	defer network.Close()
	broken := errors.New("no way to Telemost")
	session, err := wholedevice.OpenProvisionedWithTransport(ctx, devices[0], gateway.known(test), network, func(string) {}, wholedevice.PacketTransport{
		Seed: func(context.Context, context.Context, roombroker.Room) (familysession.PacketEndpoint, error) {
			return nil, broken
		},
		Dedicated: gateway.provider.Gateway, Meeting: gateway.hall.Door(false), Meetings: &roombroker.Meetings{Links: []string{secondMeeting}}})
	if session != nil || err != roombroker.Code("bootstrap_connect_timeout") || ctx.Err() != nil {
		test.Fatal(session, err)
	}
	if result := startupdiag.Snapshot(ctx); result.Status != "FAILED" || result.Stage != "SEED_CONNECT" {
		test.Fatal(*result)
	}
}

// A whole session over an imitation of the real service, which passes on 16
// Mbit/s each way, as the video of a guest.
func TestSessionThroughMTSLink(test *testing.T) {
	for name, media := range map[string]mtslink.Media{"TCP": {Stream: true}, "UDP": {}} {
		test.Run(name, func(test *testing.T) {
			test.Parallel()
			devices, profile := disposable.Family(test, 1)
			var names familysession.Credentials
			if err := json.Unmarshal(profile, &names); err != nil {
				test.Fatal(err)
			}
			service := mtslinktest.New(test, mtslinktest.Network{Delay: 20 * time.Millisecond, Speed: 2e6, Queue: 100 * time.Millisecond, Loss: .005})
			config := mtslink.Config{HTTPClient: service.Client()}
			gateway := &waiting{host: prepared(test, profile)}
			gateway.extend = func(options *gatewayruntime.Config) {
				options.Meeting = meeting.Door(config, names.Family, names.Gateway, true)
				options.Meetings = func() (*roombroker.MeetingOrder, error) { return ordered(3, mtslinktest.Link), nil }
			}
			gateway.run(test)
			gateway.expect(test, "meeting_entered")
			config.Media = media
			gateway.door = meeting.Door(config, names.Family, names.Gateway, false)
			started := gateway.reached(test, devices[0], &roombroker.Meetings{Links: []string{mtslinktest.Link}, First: true}, false)
			defer started.session.Close()
			stream, err := started.session.OpenService(test.Context(), "chat-mailbox")
			if err != nil {
				test.Fatal(err)
			}
			defer stream.Reset()
			const size = 4 << 20
			began, sent := time.Now(), make(chan error, 1)
			go func() {
				_, err := io.Copy(stream, io.LimitReader(rand.Reader, size))
				sent <- err
			}()
			if _, err := io.CopyN(io.Discard, stream, size); err != nil {
				test.Fatal(err)
			}
			took := time.Since(began)
			if err := <-sent; err != nil {
				test.Fatal(err)
			}
			test.Logf("open after %v, %.1f Mbit/s there and back", started.took.Round(10*time.Millisecond), size*8/took.Seconds()/1e6)
			if took > 30*time.Second {
				test.Fatal("too slow")
			}
		})
	}
}
