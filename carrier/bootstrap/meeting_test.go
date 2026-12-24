package bootstrap

import (
	"context"
	"errors"
	"os"
	"path/filepath"
	"slices"
	"testing"
	"time"

	"github.com/Joker20380/family_connect/carrier/familysession"
	"github.com/Joker20380/family_connect/carrier/internal/disposable"
	"github.com/Joker20380/family_connect/carrier/meeting/meetingtest"
	"github.com/Joker20380/family_connect/carrier/packetstream"
	"github.com/Joker20380/family_connect/carrier/roombroker"
)

const (
	meetingLink  = "https://my.mts-link.ru/j/700/1"
	anotherLink  = "https://my.mts-link.ru/j/700/2"
	telemostRoom = "https://telemost.yandex.ru/j/test-only"
)

func TestWhatADeviceAccepts(test *testing.T) {
	plan := roombroker.UsualPackets()
	told := func(links ...string) *roombroker.Meetings { return &roombroker.Meetings{Links: links} }
	usual := request{features: []string{featurePackets, featureMeetings}}
	inside := request{meeting: meetingLink, features: usual.features}
	for _, item := range []struct {
		name       string
		request    request
		descriptor roombroker.Descriptor
		accepted   bool
		told       bool
	}{
		{"a room", usual, roombroker.Descriptor{Transport: "telemost-webrtc", JoinURL: telemostRoom}, true, false},
		{"a room and meetings", usual, roombroker.Descriptor{Transport: "telemost-webrtc", JoinURL: telemostRoom, Meetings: told(meetingLink)}, true, true},
		{"meetings without a question", request{}, roombroker.Descriptor{Transport: "telemost-webrtc", JoinURL: telemostRoom, Meetings: told(meetingLink)}, true, false},
		{"meetings that are none", usual, roombroker.Descriptor{Transport: "telemost-webrtc", JoinURL: telemostRoom, Meetings: told(meetingLink, telemostRoom)}, true, false},
		{"a room of another service", usual, roombroker.Descriptor{Transport: roombroker.MeetingTransport, JoinURL: meetingLink, Packets: &plan}, false, false},
		{"a room that is none", usual, roombroker.Descriptor{Transport: "telemost-webrtc", JoinURL: meetingLink}, false, false},
		{"the meeting", inside, roombroker.Descriptor{Transport: roombroker.MeetingTransport, JoinURL: meetingLink, Packets: &plan, Meetings: told(anotherLink)}, true, true},
		{"the meeting without a plan", inside, roombroker.Descriptor{Transport: roombroker.MeetingTransport, JoinURL: meetingLink}, false, false},
		{"the meeting with a bad plan", inside, roombroker.Descriptor{Transport: roombroker.MeetingTransport, JoinURL: meetingLink, Packets: &roombroker.PacketPlan{}}, false, false},
		{"another meeting", inside, roombroker.Descriptor{Transport: roombroker.MeetingTransport, JoinURL: anotherLink, Packets: &plan}, false, false},
		{"a room instead of the meeting", inside, roombroker.Descriptor{Transport: "telemost-webrtc", JoinURL: telemostRoom, Packets: &plan}, false, false},
	} {
		if accepted := item.request.accepts(&item.descriptor); accepted != item.accepted || (item.descriptor.Meetings != nil) != item.told {
			test.Errorf("%s: %v, meetings %v", item.name, accepted, item.descriptor.Meetings)
		}
	}
}

// introduction is a device and a gateway that meet in a standing meeting.
func introduction(test *testing.T, ctx context.Context, device, path string, broker *roombroker.Broker) (roombroker.Descriptor, []string, error) {
	test.Helper()
	hall := meetingtest.New()
	open := func(gateway bool) *packetstream.Stream {
		link, err := hall.Door(gateway)(ctx, meetingLink)
		if err != nil {
			test.Fatal(err)
		}
		stream, err := packetstream.New(ctx, link, roombroker.UsualPackets().Stream(1000))
		if err != nil {
			test.Fatal(err)
		}
		return stream
	}
	gatewayEnd, deviceEnd := open(true), open(false)
	staying := roombroker.WithPlace(ctx, roombroker.Place{Transport: roombroker.MeetingTransport, Link: meetingLink, Packets: roombroker.UsualPackets(),
		Gateway: starterFunc(func(context.Context, context.Context, roombroker.Room, string, roombroker.Identity) (roombroker.Gateway, error) {
			return &gateway{closed: make(chan struct{})}, nil
		})})
	served := make(chan struct{})
	go func() {
		defer close(served)
		OpenServer(staying, gatewayEnd, path, broker, func(string) {})
	}()
	var events []string
	descriptor, err := IntroduceIn(ctx, meetingLink, deviceEnd, []byte(device), func(event string) { events = append(events, event) })
	deviceEnd.Close()
	<-served
	gatewayEnd.Close()
	return descriptor, events, err
}

func TestIntroductionInAMeeting(test *testing.T) {
	devices, profile := disposable.Family(test, 2)
	path := filepath.Join(test.TempDir(), "gateway.json")
	if err := os.WriteFile(path, profile, 0600); err != nil {
		test.Fatal(err)
	}
	limits := roombroker.DefaultLimits()
	limits.Outstanding = 1
	broker, err := roombroker.New(providerFunc(func(context.Context) (roombroker.Room, error) {
		test.Error("a room for a session that stays in the meeting")
		return roombroker.Room{}, roombroker.Code("provider_response")
	}), starterFunc(func(context.Context, context.Context, roombroker.Room, string, roombroker.Identity) (roombroker.Gateway, error) {
		return nil, roombroker.Code("gateway_failed")
	}), limits, nil)
	if err != nil {
		test.Fatal(err)
	}
	defer broker.Close()
	broker.TellMeetings(func(roombroker.Identity) *roombroker.Meetings {
		return &roombroker.Meetings{Links: []string{meetingLink, anotherLink}}
	})
	ctx := bounded(test)
	descriptor, events, err := introduction(test, roombroker.WithMeetings(ctx), string(devices[0]), path, broker)
	if err != nil {
		test.Fatal(err)
	}
	if descriptor.Transport != roombroker.MeetingTransport || descriptor.JoinURL != meetingLink || descriptor.Packets == nil || descriptor.Meetings == nil || len(descriptor.Meetings.Links) != 2 {
		test.Fatal("not what the gateway has said")
	}
	if !slices.Equal(events, []string{"bootstrap_family_auth", "bootstrap_descriptor_received"}) {
		test.Fatal(events)
	}
	// The gateway is full and says so at once.
	began := time.Now()
	if _, events, err := introduction(test, ctx, string(devices[1]), path, broker); !errors.Is(err, roombroker.Code("bootstrap_protocol_rejected")) || time.Since(began) > time.Second {
		test.Fatal(events, err, " after ", time.Since(began))
	}
	// A device of another family gets no answer that it would believe.
	strangers, _ := disposable.Family(test, 1)
	if _, events, err := introduction(test, ctx, string(strangers[0]), path, broker); !errors.Is(err, roombroker.Code("bootstrap_auth_failed")) || len(events) != 0 {
		test.Fatal(events, err)
	}
}

// Both ends of an ordinary introduction may know about meetings. The device
// hears of them if it asks, and nobody else in the room does.
func TestMeetingsAreToldUnderTheVeil(test *testing.T) {
	for _, item := range []struct {
		name          string
		asks, gateway bool
	}{{"asked", true, true}, {"not asked", false, true}, {"older gateway", true, false}} {
		test.Run(item.name, func(test *testing.T) {
			test.Parallel()
			ctx, cancel := context.WithTimeout(context.Background(), olderGateway+10*time.Second)
			defer cancel()
			deviceProfile, gatewayProfile := disposable.Profiles(test)
			path := filepath.Join(test.TempDir(), "gateway.json")
			if err := os.WriteFile(path, gatewayProfile, 0600); err != nil {
				test.Fatal(err)
			}
			broker, err := roombroker.New(providerFunc(func(context.Context) (roombroker.Room, error) {
				return roombroker.Room{ID: "test", JoinURL: telemostRoom}, nil
			}), starterFunc(func(context.Context, context.Context, roombroker.Room, string, roombroker.Identity) (roombroker.Gateway, error) {
				return &gateway{closed: make(chan struct{})}, nil
			}), roombroker.DefaultLimits(), nil)
			if err != nil {
				test.Fatal(err)
			}
			defer broker.Close()
			broker.TellMeetings(func(roombroker.Identity) *roombroker.Meetings {
				return &roombroker.Meetings{Links: []string{meetingLink}}
			})
			shared, served := &meeting{}, make(chan struct{})
			device := veiledSeat{shared.enter()}
			var service familysession.PacketEndpoint = shared.enter()
			if item.gateway {
				service = veiledSeat{service.(*seat)}
			}
			go func() {
				defer close(served)
				ServeCarrier(ctx, service, func(ctx context.Context, endpoint familysession.PacketEndpoint) {
					OpenServer(ctx, endpoint, path, broker, func(string) {})
				})
			}()
			defer func() { cancel(); <-served }()
			asking := ctx
			if item.asks {
				asking = roombroker.WithMeetings(ctx)
			}
			descriptor, err := recoverCarrier(asking, device, deviceProfile, func(string) {})
			if err != nil {
				test.Fatal(err)
			}
			if told := descriptor.Meetings != nil; told != (item.asks && item.gateway) {
				test.Fatal("told: ", told)
			}
		})
	}
}
