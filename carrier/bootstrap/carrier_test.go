package bootstrap

import (
	"bytes"
	"context"
	"crypto/rand"
	"sync/atomic"
	"testing"
	"time"

	"github.com/Joker20380/family_connect/carrier/familysession"
	"github.com/Joker20380/family_connect/carrier/startupdiag"
	"github.com/Joker20380/family_connect/carrier/telemost"
)

func TestCarrierExclusiveLeaseIsolationAndShutdown(test *testing.T) {
	ctx, cancel := context.WithCancel(bounded(test))
	defer cancel()
	client, server := pair()
	finished := make(chan error, 1)
	var active, peak atomic.Int32
	go func() {
		finished <- ServeCarrier(ctx, server, func(ctx context.Context, endpoint familysession.PacketEndpoint) {
			count := active.Add(1)
			peak.Store(max(peak.Load(), count))
			defer active.Add(-1)
			for {
				raw, err := endpoint.Recv(ctx)
				if err != nil {
					return
				}
				if endpoint.SendContext(ctx, raw) != nil {
					return
				}
			}
		})
	}()
	lease, err := connectLease(ctx, client)
	if err != nil {
		test.Fatal(err)
	}
	var stranger [32]byte
	_, _ = rand.Read(stranger[:])
	for index := 0; index < 32; index++ {
		_ = client.SendContext(ctx, encodePacket(packet{kind: 'O', client: stranger}))
		_ = client.SendContext(ctx, encodePacket(packet{kind: 'C', client: stranger, server: lease.server, data: []byte("wrong client")}))
		_ = client.SendContext(ctx, encodePacket(packet{kind: 'C', client: lease.client, server: stranger, data: []byte("old lease")}))
	}
	if err := lease.SendContext(ctx, []byte("only owner")); err != nil {
		test.Fatal(err)
	}
	for answered := false; !answered; {
		raw, err := client.Recv(ctx)
		message, ok := decodePacket(raw)
		if err != nil || !ok || message.kind != 'A' && message.kind != 'S' {
			test.Fatal("no answer", err)
		}
		if answered = message.kind == 'S'; answered && (message.client != lease.client || message.server != lease.server || string(message.data) != "only owner") {
			test.Fatal("mixed clients")
		}
	}
	cancel()
	<-finished
	if active.Load() != 0 || peak.Load() > 2 {
		test.Fatal("one client has got more than one exchange")
	}
}

func TestCarrierBusyTimeoutAndCancellation(test *testing.T) {
	client, server := pair()
	defer client.Close()
	defer server.Close()
	ctx, cancel := context.WithTimeout(context.Background(), 20*time.Millisecond)
	defer cancel()
	if _, err := connectLease(ctx, client); err == nil {
		test.Fatal("unavailable seed accepted")
	}
	ctx, cancel = context.WithCancel(context.Background())
	cancel()
	if _, err := connectLease(ctx, client); err == nil {
		test.Fatal("cancel ignored")
	}
}

func TestCarrierParser(test *testing.T) {
	var nonce [32]byte
	nonce[0] = 1
	valid := encodePacket(packet{kind: 'C', client: nonce, server: nonce, data: []byte("hello")})
	for _, raw := range [][]byte{nil, []byte("OPEN"), valid[:68], bytes.Repeat([]byte("x"), packetLimit+envelopeSize+1), encodePacket(packet{kind: 'O', client: nonce, server: nonce}), encodePacket(packet{kind: 'C', client: nonce, data: []byte("bad")})} {
		if _, ok := decodePacket(raw); ok {
			test.Fatal("invalid envelope")
		}
	}
	if _, ok := decodePacket(valid); !ok {
		test.Fatal("valid envelope")
	}
}

func FuzzCarrier(fuzz *testing.F) {
	fuzz.Add([]byte("FCB1"))
	fuzz.Fuzz(func(test *testing.T, raw []byte) { _, _ = decodePacket(raw) })
}

type dropFirst struct {
	familysession.PacketEndpoint
	kind    byte
	dropped bool
}

func (endpoint *dropFirst) SendContext(ctx context.Context, raw []byte) error {
	message, ok := decodePacket(raw)
	if ok && message.kind == endpoint.kind && !endpoint.dropped {
		endpoint.dropped = true
		return nil
	}
	return endpoint.PacketEndpoint.SendContext(ctx, raw)
}

func TestLostOpenAndAcceptDoNotAllocateExtraSessions(test *testing.T) {
	ctx, cancel := context.WithTimeout(context.Background(), 4*time.Second)
	defer cancel()
	client, server := pair()
	var sessions atomic.Int32
	done := make(chan error, 1)
	go func() {
		done <- ServeCarrier(ctx, &dropFirst{PacketEndpoint: server, kind: 'A'}, func(ctx context.Context, endpoint familysession.PacketEndpoint) {
			sessions.Add(1)
			_, _ = endpoint.Recv(ctx)
		})
	}()
	lease, err := connectLease(ctx, &dropFirst{PacketEndpoint: client, kind: 'O'})
	if err != nil || lease == nil {
		test.Fatal("lease did not survive loss", err)
	}
	cancel()
	<-done
	if sessions.Load() != 1 {
		test.Fatal("duplicate lease after control packet loss")
	}
}

var _ audience = (*telemost.Session)(nil)

// watchedPipe is a carrier that also tells what video it sees in the room.
type watchedPipe struct {
	*pipe
	tracks, refused, frames uint64
}

func (endpoint *watchedPipe) Audience() (tracks, refused, frames uint64) {
	return endpoint.tracks, endpoint.refused, endpoint.frames
}

func TestUnansweredSeedTellsWhoWasInTheRoom(test *testing.T) {
	device, other, server := [32]byte{1}, [32]byte{2}, [32]byte{3}
	for _, item := range []struct {
		name            string
		tracks, refused uint64
		heard           []packet
		state           string
		devices         uint64
		replies         uint64
	}{
		{name: "nobody", state: "ABSENT"},
		{name: "gateway without an answer", tracks: 1, state: "SILENT"},
		{name: "only other devices", tracks: 2, heard: []packet{{kind: 'O', client: device}, {kind: 'O', client: other}, {kind: 'O', client: other}}, state: "ABSENT", devices: 2},
		{name: "other device and gateway", tracks: 2, heard: []packet{{kind: 'O', client: other}}, state: "SILENT", devices: 1},
		{name: "gateway serves another device", tracks: 2, heard: []packet{{kind: 'A', client: other, server: server},
			{kind: 'C', client: other, server: server, data: []byte("hello")}, {kind: 'S', client: other, server: server, data: []byte("hello")}}, state: "BUSY", devices: 1, replies: 2},
		{name: "more video than the device accepts", refused: 1, state: "UNKNOWN"},
	} {
		test.Run(item.name, func(test *testing.T) {
			ctx, cancel := context.WithTimeout(startupdiag.Start(context.Background(), 1), 60*time.Millisecond)
			defer cancel()
			client, room := pair()
			for _, message := range item.heard {
				if err := room.SendContext(ctx, encodePacket(message)); err != nil {
					test.Fatal(err)
				}
			}
			if _, err := connectLease(ctx, &watchedPipe{pipe: client, tracks: item.tracks, refused: item.refused, frames: 7}); err == nil {
				test.Fatal("answer without a gateway")
			}
			result := startupdiag.Snapshot(ctx)
			expected := startupdiag.SeedRoom{State: item.state, Requests: 1, Devices: item.devices, Replies: item.replies, Tracks: item.tracks, Refused: item.refused, Frames: 7}
			if result.Stage != "SEED_ADMISSION" || result.Cause != "DEADLINE" || result.SeedRoom == nil || *result.SeedRoom != expected {
				test.Fatalf("stage=%s cause=%s room=%+v expected=%+v", result.Stage, result.Cause, result.SeedRoom, expected)
			}
		})
	}
}

func TestSeedRoomWithoutVideoFactsAndWithAnswer(test *testing.T) {
	ctx, cancel := context.WithTimeout(startupdiag.Start(context.Background(), 1), 20*time.Millisecond)
	defer cancel()
	client, _ := pair()
	if _, err := connectLease(ctx, client); err == nil {
		test.Fatal("answer without a gateway")
	}
	if room := startupdiag.Snapshot(ctx).SeedRoom; room == nil || room.State != "UNKNOWN" {
		test.Fatalf("a carrier without video facts proves nothing: %+v", room)
	}

	ctx, stop := context.WithCancel(startupdiag.Start(bounded(test), 2))
	client, server := pair()
	finished := make(chan struct{})
	go func() {
		defer close(finished)
		_ = ServeCarrier(ctx, server, func(ctx context.Context, _ familysession.PacketEndpoint) { <-ctx.Done() })
	}()
	if _, err := connectLease(ctx, &watchedPipe{pipe: client, tracks: 1, frames: 3}); err != nil {
		test.Fatal(err)
	}
	if room := startupdiag.Snapshot(ctx).SeedRoom; room == nil || room.State != "ANSWERED" || room.Requests == 0 {
		test.Fatalf("answered admission recorded as %+v", room)
	}
	stop()
	<-finished
}
