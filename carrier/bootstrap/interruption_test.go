package bootstrap

import (
	"context"
	"encoding/json"
	"errors"
	"io"
	"testing"
	"time"

	"github.com/Joker20380/family_connect/carrier/familysession"
	"github.com/Joker20380/family_connect/carrier/roombroker"
	"github.com/Joker20380/family_connect/carrier/startupdiag"
)

func TestGatewayLostInTheOpeningRefusesNobody(test *testing.T) {
	raw := fixture(test, "valid")
	for name, meet := range map[string]func(familysession.PacketEndpoint){
		"it goes away":  func(endpoint familysession.PacketEndpoint) { endpoint.Close() },
		"it falls mute": func(familysession.PacketEndpoint) {},
	} {
		test.Run(name, func(test *testing.T) {
			ctx, cancel := context.WithTimeout(startupdiag.Start(context.Background(), 1), 2*time.Second)
			defer cancel()
			device, gateway := pair()
			finished := make(chan struct{})
			go func() {
				defer close(finished)
				ServeCarrier(ctx, gateway, func(ctx context.Context, endpoint familysession.PacketEndpoint) {
					endpoint.Recv(ctx)
					meet(gateway)
					<-ctx.Done()
				})
			}()
			_, err := recoverCarrier(ctx, device, raw, func(string) {})
			cancel()
			<-finished
			if startupdiag.Legacy(err) != roombroker.Code("bootstrap_interrupted") || !errors.Is(err, familysession.ErrInterrupted) || errors.Is(err, familysession.ErrRejected) {
				test.Fatalf("told as %v", err)
			}
			result := startupdiag.Snapshot(ctx)
			switch result.Cause {
			case "DEADLINE", "CLOSED_PIPE", "EOF":
			default:
				test.Fatalf("%+v", result)
			}
			if result.Stage != "FAMILY_AUTH" || result.Status != "FAILED" {
				test.Fatalf("%+v", result)
			}
		})
	}
}

func TestGatewayThatGivesUpIsNotAProtocolFault(test *testing.T) {
	id := "00112233445566778899aabbccddeeff00112233445566778899aabbccddeeff"
	say := func(value any) []byte { raw, _ := json.Marshal(value); return raw }
	hello, sorry := say(message{Type: "HELLO", SetupID: id}), say(message{Type: gaveUp})
	for _, item := range []struct {
		name         string
		words        [][]byte
		stage, cause string
	}{
		{"instead of the hello", [][]byte{sorry}, "HELLO_RECEIVE", "EXCHANGE_CLOSED"},
		{"instead of a room", [][]byte{hello, sorry}, "DESCRIPTOR_RECEIVE", "EXCHANGE_CLOSED"},
		{"with a reason of a later version", [][]byte{hello, []byte(`{"type":"ERROR","why":"full"}`)}, "DESCRIPTOR_RECEIVE", "EXCHANGE_CLOSED"},
		{"unknown word", [][]byte{say(message{Type: "BYE", SetupID: id})}, "HELLO_RECEIVE", "PROTOCOL_REJECTED"},
		{"hello of another exchange", [][]byte{hello, hello}, "DESCRIPTOR_RECEIVE", "PROTOCOL_REJECTED"},
		{"silence after the hello", [][]byte{hello}, "DESCRIPTOR_RECEIVE", "EOF"},
	} {
		test.Run(item.name, func(test *testing.T) {
			ctx := startupdiag.Start(bounded(test), 1)
			_, err := requestTransport(ctx, &script{words: item.words})
			result := startupdiag.Snapshot(ctx)
			if startupdiag.Legacy(err) != roombroker.Code("bootstrap_protocol_rejected") || result.Stage != item.stage || result.Cause != item.cause {
				test.Fatalf("%v %+v", err, result)
			}
		})
	}
}

// script is a gateway that says what it is told to and then is gone.
type script struct{ words [][]byte }

func (gateway *script) SendContext(context.Context, []byte) error { return nil }
func (gateway *script) Recv(context.Context) ([]byte, error) {
	if len(gateway.words) == 0 {
		return nil, io.EOF
	}
	word := gateway.words[0]
	gateway.words = gateway.words[1:]
	return word, nil
}
func (gateway *script) Close() error { return nil }
