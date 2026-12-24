package roombroker

import (
	"context"
	"encoding/json"
	"io"
	"slices"
	"strings"

	"github.com/Joker20380/family_connect/carrier/mtslink"
)

// MeetingTransport is the transport of a session that stays in the meeting
// where the device has found its gateway.
const MeetingTransport = "mts-link"

const (
	maxMeetings = 4
	// meetingDevices is how many devices may have a session in one meeting,
	// unless the operator says otherwise. Each of them receives what the gateway
	// sends to all.
	meetingDevices = 3
	maxOrder       = 4096
)

// Meetings tells a device where its gateway waits for it all the time, for the
// case that Telemost does not let it in.
type Meetings struct {
	Links []string `json:"links"`           // the one to try first comes first
	First bool     `json:"first,omitempty"` // before Telemost
	UDP   bool     `json:"udp,omitempty"`   // the media travel in datagrams instead of one TCP connection
}

func (Meetings) String() string   { return "[meetings redacted]" }
func (Meetings) GoString() string { return "[meetings redacted]" }

// Valid also gives every link the form in which both ends compare it.
func (meetings *Meetings) Valid() bool {
	for index, link := range meetings.Links {
		room, known := mtslink.ParseRoom(link)
		if meetings.Links[index] = room.String(); !known || slices.Contains(meetings.Links[:index], room.String()) {
			return false
		}
	}
	return len(meetings.Links) >= 1 && len(meetings.Links) <= maxMeetings
}

// ParseMeetings reads what a device has kept since its gateway told it.
func ParseMeetings(raw []byte) (*Meetings, error) {
	var meetings Meetings
	if len(raw) > maxOrder || strictly(string(raw), &meetings) != nil || !meetings.Valid() {
		return nil, Code("meetings_rejected")
	}
	return &meetings, nil
}

// MeetingOrder is what the operator wants of the standing meetings.
type MeetingOrder struct {
	Meetings
	Devices int         `json:"devices,omitempty"` // with a session in one meeting at once
	Only    []string    `json:"only,omitempty"`    // these devices, named as for packets
	Packets *PacketPlan `json:"packets,omitempty"` // instead of the usual plan
}

// OrderedMeetings returns the order as it is now, or nothing without one.
func OrderedMeetings() (*MeetingOrder, error) {
	value, err := muxOperatorValueLimit("mesh-meetings", maxOrder)
	if err != nil {
		return nil, Code("meetings_configuration")
	}
	return parseOrder(value)
}

func parseOrder(value string) (*MeetingOrder, error) {
	if value == "" || value == "OFF" {
		return nil, nil
	}
	plan := UsualPackets()
	order := MeetingOrder{Devices: meetingDevices, Packets: &plan}
	if strictly(value, &order) != nil || !order.Valid() || order.Devices < 1 || order.Devices > MaxOutstanding || order.Packets == nil || !order.Packets.Valid() {
		return nil, Code("meetings_configuration")
	}
	return &order, nil
}

// For is what the order says to a device, with its own meeting first, so that
// the devices spread over all of them. It is nothing for a device that the
// order is not for.
func (order *MeetingOrder) For(identity Identity) *Meetings {
	if order == nil || order.Only != nil && !slices.Contains(order.Only, deviceTag(identity)) {
		return nil
	}
	meetings := order.Meetings
	first := int(identity.PublicKey[0]) % len(order.Links)
	meetings.Links = append(slices.Clone(order.Links[first:]), order.Links[:first]...)
	return &meetings
}

func strictly(value string, target any) error {
	decoder := json.NewDecoder(strings.NewReader(value))
	decoder.DisallowUnknownFields()
	if decoder.Decode(target) != nil || decoder.Decode(new(any)) != io.EOF {
		return Code("invalid_message")
	}
	return nil
}

type meetingsKey struct{}

// WithMeetings marks a setup whose device keeps what it is told of meetings.
func WithMeetings(ctx context.Context) context.Context {
	return context.WithValue(ctx, meetingsKey{}, true)
}

// TakesMeetings reports whether the setup is marked.
func TakesMeetings(ctx context.Context) bool {
	marked, _ := ctx.Value(meetingsKey{}).(bool)
	return marked
}

// Place is where a device and its gateway have met and stay for the session,
// so that no room of its own is needed.
type Place struct {
	Transport, Link string // what the descriptor says
	Packets         PacketPlan
	Gateway         GatewayStarter
}

type placeKey struct{}

// WithPlace makes a setup stay in the place.
func WithPlace(ctx context.Context, place Place) context.Context {
	return context.WithValue(ctx, placeKey{}, &place)
}

// PlaceOf returns the place where a setup shall stay, or nothing.
func PlaceOf(ctx context.Context) *Place {
	place, _ := ctx.Value(placeKey{}).(*Place)
	return place
}
