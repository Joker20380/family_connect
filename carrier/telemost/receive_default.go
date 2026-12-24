//go:build !fc_owner_diagnostic

package telemost

import (
	"context"
	"github.com/Joker20380/family_connect/carrier/sessiontrace"
)

type receiveMessage struct {
	payload []byte
	open    bool
}

func packReceive(payload []byte, _ sessiontrace.Boundary, open bool) receiveMessage {
	return receiveMessage{payload, open}
}
func unpackReceive(_ context.Context, message receiveMessage) []byte { return message.payload }
func (*Session) configureReceiveObservation()                        {}
