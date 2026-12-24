package roombroker

import (
	"context"
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"reflect"
	"slices"
	"strings"
	"testing"
)

func meetingLink(number int) string { return fmt.Sprintf("https://my.mts-link.ru/j/700/%d", number) }

func TestMeetingOrders(test *testing.T) {
	directory := test.TempDir()
	os.Chmod(directory, 0700)
	test.Setenv("FC_DIAGNOSTIC_CONTROL_DIR", directory)
	path := filepath.Join(directory, "mesh-meetings")
	if order, err := OrderedMeetings(); order != nil || err != nil {
		test.Fatal("an order without a file")
	}
	one, two := meetingLink(1), meetingLink(2)
	owner, other := Identity{PublicKey: [32]byte{42}}, Identity{PublicKey: [32]byte{43}}
	usual := UsualPackets()
	slower := usual
	slower.Ceiling = 6000
	for _, item := range []struct {
		order string
		want  *MeetingOrder
		told  []string // the owner of the first key
		other bool     // whether somebody else is told as well
	}{
		{order: "\n"},
		{order: "OFF\n"},
		{order: `{"links":["` + one + `"]}`, want: &MeetingOrder{Meetings: Meetings{Links: []string{one}}, Devices: 3, Packets: &usual}, told: []string{one}, other: true},
		{order: `{"links":["` + one + `/session/5","` + two + `"],"first":true,"udp":true,"devices":5,"packets":{"ceiling":6000}}`,
			want: &MeetingOrder{Meetings: Meetings{Links: []string{one, two}, First: true, UDP: true}, Devices: 5, Packets: &slower}, told: []string{one, two}, other: true},
		{order: `{"links":["` + one + `"],"only":["` + deviceTag(owner) + `"]}`,
			want: &MeetingOrder{Meetings: Meetings{Links: []string{one}}, Devices: 3, Only: []string{deviceTag(owner)}, Packets: &usual}, told: []string{one}},
	} {
		if err := os.WriteFile(path, []byte(item.order), 0600); err != nil {
			test.Fatal(err)
		}
		order, err := OrderedMeetings()
		if err != nil || !reflect.DeepEqual(order, item.want) {
			test.Errorf("%s: %+v, %v", item.order, order, err)
			continue
		}
		if told := order.For(owner); (told == nil) != (item.told == nil) || told != nil && (!slices.Equal(told.Links, item.told) || told.First != item.want.First || told.UDP != item.want.UDP) {
			test.Errorf("%s: the device hears of %v", item.order, told)
		}
		if told := order.For(other); (told != nil) != item.other {
			test.Errorf("%s: somebody else hears of %v", item.order, told)
		}
	}
	for _, order := range []string{"ON", "{}", `{"links":[]}`, `{"links":["https://my.mts-link.ru/"]}`, `{"links":["https://example.org/j/700/1"]}`,
		`{"links":["` + one + `","` + one + `"]}`, `{"links":["` + one + `"],"devices":0}`, `{"links":["` + one + `"],"devices":257}`,
		`{"links":["` + one + `"],"packets":null}`, `{"links":["` + one + `"],"packets":{"ceiling":1}}`, `{"links":["` + one + `"],"lanes":3}`,
		`{"links":["` + one + `"]} {}`, `{"links":["` + strings.Join([]string{one, two, meetingLink(3), meetingLink(4), meetingLink(5)}, `","`) + `"]}`} {
		if err := os.WriteFile(path, []byte(order), 0600); err != nil {
			test.Fatal(err)
		}
		if got, err := OrderedMeetings(); got != nil || err != Code("meetings_configuration") {
			test.Errorf("%s: %+v, %v", order, got, err)
		}
	}
}

func TestDevicesSpreadOverTheMeetings(test *testing.T) {
	order := MeetingOrder{Meetings: Meetings{Links: []string{meetingLink(1), meetingLink(2), meetingLink(3)}}}
	first := map[string]int{}
	for number := range 30 {
		told := order.For(Identity{PublicKey: [32]byte{byte(number)}})
		if first[told.Links[0]]++; len(told.Links) != 3 || !told.Valid() {
			test.Fatal(told.Links)
		}
	}
	if len(first) != 3 || first[meetingLink(1)] != 10 || !slices.Equal(order.Links, []string{meetingLink(1), meetingLink(2), meetingLink(3)}) {
		test.Fatal(first)
	}
}

// What a device has kept is as strange to it as what it hears.
func TestKeptMeetings(test *testing.T) {
	good := Meetings{Links: []string{meetingLink(2), meetingLink(1)}, First: true}
	raw, _ := json.Marshal(good)
	if kept, err := ParseMeetings(raw); err != nil || !reflect.DeepEqual(*kept, good) {
		test.Fatal(kept, err)
	}
	for _, raw := range []string{"", "null", "{}", `{"links":["http://my.mts-link.ru/j/700/1"]}`, `{"links":["` + meetingLink(1) + `"],"later":1}`, string(raw) + strings.Repeat(" ", maxOrder)} {
		if kept, err := ParseMeetings([]byte(raw)); kept != nil || err != Code("meetings_rejected") {
			test.Errorf("%.60q: %v", raw, kept)
		}
	}
	for _, text := range []string{fmt.Sprint(good), fmt.Sprintf("%+v", good), fmt.Sprintf("%#v", good), fmt.Sprint(&good), fmt.Sprintf("%+v", MeetingOrder{Meetings: good})} {
		if strings.Contains(text, "mts-link") {
			test.Error("a log would show the links: ", text)
		}
	}
}

// A setup where a device has met its gateway needs no room, and the starter of
// the place takes the session.
func TestSetupStaysInItsPlace(test *testing.T) {
	joined := make(chan Room, 1)
	place := gatewayFunc(func(_, _ context.Context, room Room, _ string, identity Identity) (Gateway, error) {
		if identity != testIdentity {
			test.Error("another device")
		}
		joined <- room
		return &fakeGateway{run: waiting}, nil
	})
	broker := makeBroker(test, providerFunc(func(context.Context) (Room, error) {
		test.Error("a room for a session that stays")
		return Room{}, Code("provider_response")
	}), gatewayFunc(func(context.Context, context.Context, Room, string, Identity) (Gateway, error) {
		test.Error("the usual gateway for a session that stays")
		return nil, Code("gateway_failed")
	}), shortLimits())
	told := &Meetings{Links: []string{meetingLink(1)}}
	broker.TellMeetings(func(identity Identity) *Meetings {
		if identity != testIdentity {
			test.Error("another device")
		}
		return told
	})
	plan := UsualPackets()
	staying := WithPlace(test.Context(), Place{Transport: MeetingTransport, Link: meetingLink(1), Packets: plan, Gateway: place})
	for _, ctx := range []context.Context{staying, WithMeetings(staying)} {
		id, err := broker.Challenge(ctx, allow)
		if err != nil {
			test.Fatal(err)
		}
		descriptor, err := broker.Create(ctx, id, allow)
		if err != nil {
			test.Fatal(err)
		}
		if descriptor.Transport != MeetingTransport || descriptor.JoinURL != meetingLink(1) || *descriptor.Packets != plan || (descriptor.Meetings == told) != TakesMeetings(ctx) {
			test.Fatalf("%+v", descriptor)
		}
		if room := <-joined; room.JoinURL != meetingLink(1) || *room.Packets != plan {
			test.Fatal("the gateway is somewhere else")
		}
		if err := broker.Cancel(ctx, id, allow); err != nil {
			test.Fatal(err)
		}
		waitEmpty(test, broker)
	}
}

func TestOnlyWhoAsksHearsOfMeetings(test *testing.T) {
	broker := makeBroker(test, providerFunc(fresh), gatewayFunc(func(context.Context, context.Context, Room, string, Identity) (Gateway, error) {
		return &fakeGateway{run: waiting}, nil
	}), shortLimits())
	broker.TellMeetings(func(Identity) *Meetings { return &Meetings{Links: []string{meetingLink(1)}} })
	for _, ctx := range []context.Context{test.Context(), WithMeetings(test.Context())} {
		id, err := broker.Challenge(ctx, allow)
		if err != nil {
			test.Fatal(err)
		}
		descriptor, err := broker.Create(ctx, id, allow)
		if err != nil || descriptor.Transport != "telemost-webrtc" {
			test.Fatal(descriptor.Transport, err)
		}
		raw, _ := json.Marshal(descriptor)
		if strings.Contains(string(raw), "meetings") != TakesMeetings(ctx) {
			test.Fatal(string(raw))
		}
		if err := broker.Cancel(ctx, id, allow); err != nil {
			test.Fatal(err)
		}
		waitEmpty(test, broker)
	}
}
