//go:build fc_owner_diagnostic

package telemost

import (
	"context"
	"github.com/Joker20380/family_connect/carrier/sessiontrace"
)

type receiveMessage struct {
	payload  []byte
	open     bool
	identity sessiontrace.ReceiveIdentity
}

func packReceive(payload []byte, point sessiontrace.Boundary, open bool) receiveMessage {
	return receiveMessage{payload: payload, open: open, identity: sessiontrace.NewReceiveIdentity(point)}
}
func unpackReceive(ctx context.Context, message receiveMessage) []byte {
	sessiontrace.ObserveReceived(ctx, message.identity)
	return message.payload
}
func (session *Session) configureReceiveObservation() {
	session.reassembler.onMessage = session.deliverObserved
}
