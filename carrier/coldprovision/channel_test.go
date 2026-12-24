package coldprovision

import (
	"bytes"
	"context"
	"encoding/binary"
	"io"
	"strings"
	"testing"
	"time"

	"github.com/Joker20380/family_connect/carrier/bootstrap"
	"github.com/Joker20380/family_connect/carrier/familysession"
	"github.com/Joker20380/family_connect/carrier/roombroker"
)

func TestFramingRejectsAmbiguousOversizedAndTruncatedInput(test *testing.T) {
	for _, raw := range [][]byte{[]byte(`{"path":"one","path":"two"}`), []byte(`{"unknown":1}`), []byte(`{"path":"one"} {}`), bytes.Repeat([]byte("x"), MaxMessage+1)} {
		var request Request
		if strict(raw, &request) == nil {
			test.Fatal("unsafe JSON accepted")
		}
	}
	for _, size := range []uint32{0, MaxMessage + 1, 10} {
		var header [4]byte
		binary.BigEndian.PutUint32(header[:], size)
		var request Request
		if read(bytes.NewReader(header[:]), &request) == nil {
			test.Fatal("unsafe frame accepted")
		}
	}
}

func TestAdapterCannotBecomeProxyOrDataPlane(test *testing.T) {
	for _, address := range []string{"example.com:8443", "192.0.2.1:8443", "https://127.0.0.1:8443", "127.0.0.1:0", "127.0.0.1:65536"} {
		if _, err := LoopbackBackend(address); err == nil {
			test.Fatalf("unsafe backend accepted: %s", address)
		}
	}
	backend, err := LoopbackBackend("127.0.0.1:1")
	if err != nil {
		test.Fatal(err)
	}
	for _, path := range []string{"/friends/activate", "/friends/configuration/nl", "/dns-query", "/tcp", "https://example.com", "/friends/restricted-readiness/ack"} {
		if _, err := backend(context.Background(), Request{Path: path, ID: "00000000000000000000000000000001", Body: []byte(`{}`)}); err == nil {
			test.Fatal("unsafe operation accepted")
		}
	}
}

func TestBothEndsTakeTheRoomSecretFromTheLocator(test *testing.T) {
	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()
	joined := make(chan string, 2)
	join := func(_, _ context.Context, room roombroker.Room) (familysession.PacketEndpoint, error) {
		joined <- room.Secret
		return nil, io.EOF
	}
	provider := roomProvider(func(context.Context) (roombroker.Room, error) {
		return roombroker.Room{ID: "test", JoinURL: "https://telemost.yandex.ru/j/synthetic-local-test"}, nil
	})
	seen := map[string]bool{}
	for range 2 {
		locator, anchor, identity := diagnosticFixture(test)
		Open(ctx, locator, anchor, "nl-amsterdam-1", join)
		Run(ctx, Config{Anchor: anchor, Node: "nl-amsterdam-1", Family: strings.Repeat("1", 32), Gateway: strings.Repeat("2", 32), Lifetime: 2 * time.Minute, Identity: identity,
			Publish: func(bootstrap.Directory) ([]byte, error) { return locator, nil }}, provider, join, func(context.Context, Request) (Reply, error) { return Reply{}, nil })
		if len(joined) != 2 {
			test.Fatalf("%d ends joined", len(joined))
		}
		device, gateway := <-joined, <-joined
		if device == "" || device != gateway || seen[device] {
			test.Fatal("the ends do not share a secret of their own")
		}
		seen[device] = true
	}
}

type roomProvider func(context.Context) (roombroker.Room, error)

func (provider roomProvider) CreateRoom(ctx context.Context) (roombroker.Room, error) {
	return provider(ctx)
}
