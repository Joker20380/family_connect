package bootstrap

import (
	"context"
	"fmt"
	"os"
	"path/filepath"
	"slices"
	"sync/atomic"
	"testing"
	"time"

	"github.com/Joker20380/family_connect/carrier/familysession"
	"github.com/Joker20380/family_connect/carrier/internal/disposable"
	"github.com/Joker20380/family_connect/carrier/roombroker"
)

// Several rooms take a device that enters them and an operator who wants them.
// A device of a version before them gets one room and a plan that it knows.
func TestSeveralRoomsTakeBothEndsAndTheOperator(test *testing.T) {
	three := &roombroker.PacketPlan{Start: 1000, Ceiling: 2000, Window: 1024, Rooms: 3}
	one := &roombroker.PacketPlan{Start: 1000, Ceiling: 2000, Window: 1024}
	for _, item := range []struct {
		name           string
		packets, rooms bool // what the device can do
		plan           *roombroker.PacketPlan
		expected       int // rooms of the session
	}{
		{"all of them", true, true, three, 3},
		{"a device of a version before them", true, false, three, 1},
		{"a device without packets", false, true, three, 1},
		{"an operator who wants one room", true, true, one, 1},
		{"switched off", true, true, nil, 1},
	} {
		test.Run(item.name, func(test *testing.T) {
			test.Parallel()
			ctx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
			defer cancel()
			deviceProfile, gatewayProfile := disposable.Profiles(test)
			path := filepath.Join(test.TempDir(), "gateway.json")
			if err := os.WriteFile(path, gatewayProfile, 0600); err != nil {
				test.Fatal(err)
			}
			hosted := make(chan roombroker.Room, 1)
			var created atomic.Int32
			broker, err := roombroker.New(providerFunc(func(context.Context) (roombroker.Room, error) {
				number := created.Add(1)
				return roombroker.Room{ID: fmt.Sprint(number), JoinURL: fmt.Sprintf("https://telemost.yandex.ru/j/dedicated-%d", number)}, nil
			}), planningStarter{func(_, _ context.Context, room roombroker.Room, _ string, _ roombroker.Identity) (roombroker.Gateway, error) {
				hosted <- room
				return &gateway{closed: make(chan struct{})}, nil
			}, item.plan}, roombroker.DefaultLimits(), nil)
			if err != nil {
				test.Fatal(err)
			}
			defer broker.Close()
			shared, served := &meeting{}, make(chan struct{})
			device := veiledSeat{shared.enter()}
			var service familysession.PacketEndpoint = veiledSeat{shared.enter()}
			go func() {
				defer close(served)
				ServeCarrier(ctx, service, func(ctx context.Context, endpoint familysession.PacketEndpoint) {
					OpenServer(ctx, endpoint, path, broker, func(string) {})
				})
			}()
			defer func() { cancel(); <-served }()
			asking := ctx
			if item.packets {
				asking = roombroker.WithPackets(asking)
			}
			if item.rooms {
				asking = roombroker.WithRooms(asking)
			}
			descriptor, err := recoverCarrier(asking, device, deviceProfile, func(string) {})
			if err != nil {
				test.Fatal(err)
			}
			ours, theirs := descriptor.Room(), <-hosted
			if int(created.Load()) != item.expected || len(ours.Each()) != item.expected || len(theirs.Each()) != item.expected {
				test.Fatal("rooms:", created.Load(), len(ours.Each()), len(theirs.Each()))
			}
			if ours.JoinURL != theirs.JoinURL || !slices.Equal(ours.More, theirs.More) || ours.Secret != theirs.Secret {
				test.Fatal("the ends are in different rooms")
			}
			for _, each := range ours.Each() {
				if each.Secret != ours.Secret || each.Packets != ours.Packets {
					test.Fatal("a room of another kind")
				}
			}
			if item.plan == nil || !item.packets {
				if ours.Packets != nil || theirs.Packets != nil {
					test.Fatal("packets nobody asked for")
				}
				return
			}
			rooms := 0
			if item.expected > 1 {
				rooms = item.expected
			}
			if ours.Packets == nil || theirs.Packets == nil || ours.Packets.Rooms != rooms || theirs.Packets.Rooms != rooms {
				test.Fatal("the plan:", ours.Packets, theirs.Packets)
			}
		})
	}
}

// A device follows further rooms only if it asked for them and each is a room
// of its own.
func TestWhichRoomsADeviceEnters(test *testing.T) {
	plan := roombroker.PacketPlan{Start: 1000, Ceiling: 2000, Window: 1024}
	many := plan
	many.Rooms = 3
	second, third := "https://telemost.yandex.ru/j/second", "https://telemost.yandex.ru/j/third"
	entering := request{features: []string{featurePackets, featureRooms}}
	before := request{features: []string{featurePackets}}
	for _, item := range []struct {
		name     string
		request  request
		plan     *roombroker.PacketPlan
		more     []string
		accepted bool
	}{
		{"one room", entering, &plan, nil, true},
		{"three rooms", entering, &many, []string{second, third}, true},
		{"fewer rooms than the plan names", entering, &many, []string{second}, true},
		{"rooms nobody asked for", before, &plan, []string{second}, false},
		{"a plan with rooms nobody asked for", before, &many, nil, false},
		{"rooms without packets", entering, nil, []string{second}, false},
		{"too many rooms", entering, &many, []string{second, third, second + "2", third + "2"}, false},
		{"the same room twice", entering, &many, []string{second, second}, false},
		{"the first room again", entering, &many, []string{telemostRoom}, false},
		{"a room somewhere else", entering, &many, []string{"https://example.com/j/second"}, false},
		{"rooms in a standing meeting", request{meeting: meetingLink, features: entering.features}, &many, []string{second}, false},
	} {
		descriptor := roombroker.Descriptor{Transport: "telemost-webrtc", JoinURL: telemostRoom, Packets: item.plan, More: item.more}
		if item.request.meeting != "" {
			descriptor.Transport, descriptor.JoinURL = roombroker.MeetingTransport, meetingLink
		}
		if accepted := item.request.accepts(&descriptor); accepted != item.accepted {
			test.Error(item.name, accepted)
		}
	}
}
