package roombroker

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"os"
	"path/filepath"
	"reflect"
	"strings"
	"testing"
	"time"

	"github.com/Joker20380/family_connect/carrier/familysession"
	"github.com/Joker20380/family_connect/carrier/reliablestream"
	"github.com/Joker20380/family_connect/carrier/telemost"
)

func TestPacketOrders(test *testing.T) {
	directory := test.TempDir()
	os.Chmod(directory, 0700)
	test.Setenv("FC_DIAGNOSTIC_CONTROL_DIR", directory)
	path := filepath.Join(directory, "mesh-packets")
	owner, other := Identity{PublicKey: [32]byte{42}}, Identity{PublicKey: [32]byte{43}}
	key := sha256.Sum256(owner.PublicKey[:])
	name := hex.EncodeToString(key[:16])
	usual := UsualPackets()
	slower := usual
	slower.Ceiling, slower.KeyFrames, slower.Estimate = 6000, false, 0
	for _, item := range []struct {
		order    string
		owner    *PacketPlan
		other    *PacketPlan
		rejected bool
	}{
		{order: ""},
		{order: "OFF\n"},
		{order: "ON\n", owner: &usual, other: &usual},
		{order: `{"only":["` + name + `"]}`, owner: &usual},
		{order: `{"only":[]}`},
		{order: `{"ceiling":6000,"key_frames":false,"estimate":0}`, owner: &slower, other: &slower},
		{order: "on", rejected: true},
		{order: `{"ceiling":1000}`, rejected: true},
		{order: `{"window":1000000}`, rejected: true},
		{order: `{"lanes":3}`, rejected: true},
		{order: `{} {}`, rejected: true},
		{order: strings.Repeat(" ", 1100), rejected: true},
	} {
		if err := os.WriteFile(path, []byte(item.order), 0600); err != nil {
			test.Fatal(err)
		}
		var events []string
		starter := TelemostGateway{Event: func(event string) { events = append(events, event) }}
		for identity, expected := range map[Identity]*PacketPlan{owner: item.owner, other: item.other} {
			if plan := starter.PacketPlan(identity); !reflect.DeepEqual(plan, expected) {
				test.Errorf("%.40q: %+v, expected %+v", item.order, plan, expected)
			}
		}
		if rejected := len(events) == 2 && events[0] == "packet_plan_rejected"; rejected != item.rejected || !rejected && len(events) != 0 {
			test.Errorf("%.40q: %v", item.order, events)
		}
	}
	os.Remove(path)
	if plan := (TelemostGateway{}).PacketPlan(owner); plan != nil {
		test.Error("packets without an order")
	}
	if !usual.Valid() {
		test.Error("the usual plan is not valid")
	}
}

type planningGateway struct {
	gatewayFunc
	plan *PacketPlan
}

func (gateway planningGateway) PacketPlan(Identity) *PacketPlan { return gateway.plan }

func TestPacketsOnlyForADeviceThatTakesThem(test *testing.T) {
	joined := make(chan Room, 1)
	plan := UsualPackets()
	broker := makeBroker(test, providerFunc(fresh), planningGateway{func(_, _ context.Context, room Room, _ string, _ Identity) (Gateway, error) {
		joined <- room
		return &fakeGateway{run: waiting}, nil
	}, &plan}, shortLimits())
	for _, item := range []struct {
		name   string
		ctx    context.Context
		veiled bool
		mode   telemost.Mode
	}{
		{"new", WithPackets(WithVeil(context.Background())), true, telemost.ModePackets},
		{"before packets", WithVeil(context.Background()), true, telemost.ModeVP8},
		{"before the veil", context.Background(), false, telemost.ModeVP8},
	} {
		id, err := broker.Challenge(item.ctx, allow)
		if err != nil {
			test.Fatal(err)
		}
		issued, err := broker.Create(item.ctx, id, allow)
		if err != nil {
			test.Fatal(err)
		}
		raw, err := json.Marshal(issued)
		if err != nil || strings.Contains(string(raw), "packets") != (item.mode == telemost.ModePackets) {
			test.Fatal(item.name, "gets", string(raw), err)
		}
		var descriptor Descriptor
		if err := json.Unmarshal(raw, &descriptor); err != nil {
			test.Fatal(err)
		}
		descriptor.Veiled = item.veiled
		gateway, device := (<-joined).Telemost(), descriptor.Room().Telemost()
		if gateway != device || gateway.Mode != item.mode || (gateway.Secret != "") != item.veiled {
			test.Fatal(item.name, "the ends would meet in different formats")
		}
		if device.Mode == telemost.ModePackets {
			if *descriptor.Packets != plan || device.Packets.Estimate != 20_000_000 || device.Packets.Refresh != 20*time.Second {
				test.Fatal("the plan has changed on its way")
			}
			descriptor.Packets = nil
			if messages := descriptor.Room(); messages.Secret == "" || messages.Secret == device.Secret {
				test.Fatal("packets and messages share a secret")
			}
		}
		if err := broker.Cancel(item.ctx, id, allow); err != nil {
			test.Fatal(err)
		}
		waitEmpty(test, broker)
	}
}

func TestOtherCarriersKeepMessages(test *testing.T) {
	var starter GatewayStarter = PacketGateway{}
	if planner, ok := starter.(PacketPlanner); !ok || planner.PacketPlan(testIdentity) != nil {
		test.Fatal("a carrier without packets has got a plan")
	}
	plan := UsualPackets()
	room := dedicatedRoom(Room{}, "setup", true, &plan)
	if _, err := OpenSession(test.Context(), nil, room, nil, true, false, reliablestream.DefaultConfig()); err == nil {
		test.Fatal("a session in packets over a carrier that has none")
	}
}

// surePackets is a link that loses nothing, as packetstream is.
type surePackets struct{ packets }

func (surePackets) Stats() reliablestream.Stats { return reliablestream.Stats{} }

func TestAccessIsCheckedAgainInEverySession(test *testing.T) {
	profiles := newRotationProfiles(test, false)
	device, gateway := rotationRaw(test, profiles.client), rotationRaw(test, profiles.server)
	path := filepath.Join(test.TempDir(), "gateway.json")
	if err := os.WriteFile(path, gateway, 0600); err != nil {
		test.Fatal(err)
	}
	for name, open := range map[string]func(context.Context, packets, []byte, bool) (*familysession.Session, error){
		"messages": func(ctx context.Context, pipe packets, raw []byte, server bool) (*familysession.Session, error) {
			return familysession.OpenMux(ctx, pipe, raw, server, false)
		},
		"more credit": func(ctx context.Context, pipe packets, raw []byte, server bool) (*familysession.Session, error) {
			return familysession.OpenMux(ctx, pipe, raw, server, true)
		},
		"packets": func(ctx context.Context, pipe packets, raw []byte, server bool) (*familysession.Session, error) {
			return familysession.OpenMuxStream(ctx, surePackets{pipe}, raw, server)
		},
	} {
		test.Run(name, func(test *testing.T) {
			_, secured := openPair(test, test.Context(), device, gateway, open)
			var known Identity
			if err := sessionAccess(path, secured)(test.Context(), func(identity Identity, deadline time.Time) error {
				known = identity
				return nil
			}); err != nil {
				test.Fatal("the gateway refuses a session that it has just let in: ", err)
			}
			if identity, err := SessionAuthorizer(path, secured.ConnectionState())(test.Context()); err != nil || identity != known || known.Family != profiles.client.Family {
				test.Fatal(identity, known, err)
			}
		})
	}
}
