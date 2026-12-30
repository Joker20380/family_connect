package roombroker

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"slices"
	"time"

	"github.com/Joker20380/family_connect/carrier/familysession"
	"github.com/Joker20380/family_connect/carrier/packetstream"
	"github.com/Joker20380/family_connect/carrier/reliablestream"
	"github.com/Joker20380/family_connect/carrier/telemost"
)

// PacketPlan makes both ends of a dedicated room carry their session in single
// packets instead of messages, and tells them how. The gateway decides, so what
// suits the service best can be measured and changed without a new application.
type PacketPlan struct {
	Start     int  `json:"start"`                // kbit/s that each end begins with
	Ceiling   int  `json:"ceiling"`              // and never exceeds
	Window    int  `json:"window"`               // KB that may wait for a lost packet
	KeyFrames bool `json:"key_frames,omitempty"` // this and the rest: telemost.PacketMedia
	Estimate  int  `json:"estimate,omitempty"`   // in kbit/s
	Repair    bool `json:"repair,omitempty"`
	Refresh   int  `json:"refresh,omitempty"` // in seconds
	// Rooms is how many rooms of its own one session takes, for a device that
	// has said that it enters several. The service limits every video by
	// itself, so more of them carry more. None is one.
	Rooms int `json:"rooms,omitempty"`
}

// MaxRooms is the most rooms that one session takes: a stream of packets has
// as many lanes.
const MaxRooms = 4

// packetSilence is how long the packets of a session may all be lost.
const packetSilence = 20 * time.Second

// UsualPackets is the plan of an operator who asks for nothing special. Others
// have measured in rooms of the service that it passes on more when it is told
// to and stops after half a minute unless it is asked again. Key frames are not
// in it: on 28 December 2026 the service carried nothing of a video in which
// every packet is one, in seven runs of seven.
func UsualPackets() PacketPlan {
	return PacketPlan{Start: 1500, Ceiling: 20000, Window: 4096, Estimate: 20000, Refresh: 20}
}

// Valid reports whether an end can follow the plan.
func (plan PacketPlan) Valid() bool {
	return plan.Start >= 100 && plan.Start <= plan.Ceiling && plan.Ceiling <= 100_000 && plan.Window >= 64 && plan.Window <= 16<<10 &&
		(plan.Estimate == 0 || plan.Estimate >= 100) && plan.Estimate <= 100_000 && plan.Refresh >= 0 && plan.Refresh <= 600 &&
		plan.Rooms >= 0 && plan.Rooms <= MaxRooms
}

// Stream is how an end carries bytes as the plan says, in packets of the size.
func (plan PacketPlan) Stream(size int) packetstream.Config {
	return packetstream.Config{Packet: size, Window: plan.Window << 10, Start: plan.Start * 1000 / 8, Ceiling: plan.Ceiling * 1000 / 8, MaxAge: packetSilence}
}

// Telemost is how an end joins the room.
func (room Room) Telemost() telemost.Config {
	config := telemost.Config{RoomURL: room.JoinURL, Secret: room.Secret, Mode: telemost.ModeVP8}
	if plan := room.Packets; plan != nil {
		config.Mode = telemost.ModePackets
		config.Packets = telemost.PacketMedia{KeyFrames: plan.KeyFrames, Estimate: plan.Estimate * 1000, Repair: plan.Repair, Refresh: time.Duration(plan.Refresh) * time.Second}
	}
	return config
}

// PacketLine is a carrier that knows nothing but single packets.
type PacketLine interface {
	GatewayCarrier
	packetstream.Link
	MaxPacket() int
}

// OpenPackets carries bytes in single packets, as the plan says, over one
// session or over several in rooms of their own.
func OpenPackets(ctx context.Context, plan PacketPlan, carriers ...GatewayCarrier) (*packetstream.Stream, error) {
	if len(carriers) == 1 {
		if many, ok := carriers[0].(*several); ok {
			carriers = many.carriers
		}
	}
	if len(carriers) == 1 {
		if line, ok := carriers[0].(PacketLine); ok {
			return packetstream.New(ctx, line, plan.Stream(line.MaxPacket()))
		}
	}
	var lanes []*telemost.Packets
	for _, carrier := range carriers {
		point, ok := carrier.(interface{ Packets() *telemost.Packets })
		if !ok || point.Packets() == nil {
			return nil, familysession.ErrRejected
		}
		lanes = append(lanes, point.Packets())
	}
	var link packetstream.Link
	switch len(lanes) {
	case 0:
		return nil, familysession.ErrRejected
	case 1:
		link = lanes[0]
	default:
		link = telemost.JoinLanes(lanes...)
	}
	return packetstream.New(ctx, link, plan.Stream(telemost.MaxPacket))
}

// OpenSession protects the session in a dedicated room. The arguments after
// server only matter without a plan for packets.
func OpenSession(ctx context.Context, carrier GatewayCarrier, room Room, raw []byte, server, credit128 bool, reliability reliablestream.Config) (*familysession.Session, error) {
	if room.Packets == nil {
		return familysession.OpenMuxReliable(ctx, carrier, raw, server, credit128, reliability)
	}
	stream, err := OpenPackets(ctx, *room.Packets, carrier)
	if err != nil {
		return nil, err
	}
	return familysession.OpenMuxStream(ctx, stream, raw, server)
}

type packetsKey struct{}

// WithPackets marks a setup whose device can follow a PacketPlan.
func WithPackets(ctx context.Context) context.Context {
	return context.WithValue(ctx, packetsKey{}, true)
}

type roomsKey struct{}

// WithRooms marks a setup whose device can enter several rooms for one session.
func WithRooms(ctx context.Context) context.Context {
	return context.WithValue(ctx, roomsKey{}, true)
}

// TakesRooms reports whether the setup is marked.
func TakesRooms(ctx context.Context) bool {
	marked, _ := ctx.Value(roomsKey{}).(bool)
	return marked
}

// TakesPackets reports whether the setup is marked.
func TakesPackets(ctx context.Context) bool {
	marked, _ := ctx.Value(packetsKey{}).(bool)
	return marked
}

// PacketPlanner is a GatewayStarter whose gateways can follow a PacketPlan.
type PacketPlanner interface {
	// PacketPlan returns nothing if the device shall go on with messages.
	PacketPlan(identity Identity) *PacketPlan
}

// PacketPlan is what the operator wants for this device. Without an order of
// theirs, or with one that makes no sense, everything stays as it was.
func (starter TelemostGateway) PacketPlan(identity Identity) *PacketPlan {
	value, err := muxOperatorValueLimit("mesh-packets", 1024)
	if err == nil {
		var plan *PacketPlan
		if plan, err = orderedPackets(value, identity); err == nil {
			return plan
		}
	}
	if starter.Event != nil {
		starter.Event("packet_plan_rejected")
	}
	return nil
}

// PacketPlan is nothing, because other carriers than a room of Telemost know
// only messages.
func (PacketGateway) PacketPlan(Identity) *PacketPlan { return nil }

// orderedPackets reads the operator's order: ON, OFF or a plan that differs
// from the usual one. Only names the devices it is for by a hash of their keys.
func orderedPackets(value string, identity Identity) (*PacketPlan, error) {
	order := struct {
		Only []string `json:"only"`
		PacketPlan
	}{PacketPlan: UsualPackets()}
	switch value {
	case "", "OFF":
		return nil, nil
	case "ON":
	default:
		if strictly(value, &order) != nil || !order.Valid() {
			return nil, Code("packet_plan_configuration")
		}
	}
	if order.Only != nil && !slices.Contains(order.Only, deviceTag(identity)) {
		return nil, nil
	}
	return &order.PacketPlan, nil
}

// deviceTag is how an operator names a device without telling its key.
func deviceTag(identity Identity) string {
	key := sha256.Sum256(identity.PublicKey[:])
	return hex.EncodeToString(key[:16])
}
