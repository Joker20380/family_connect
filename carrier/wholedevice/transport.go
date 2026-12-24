package wholedevice

import (
	"context"

	"github.com/Joker20380/family_connect/carrier/bootstrap"
	"github.com/Joker20380/family_connect/carrier/meeting"
	"github.com/Joker20380/family_connect/carrier/roombroker"
)

// PacketTransport takes the place of the conference services. What it does not
// name is done by the services themselves.
type PacketTransport struct {
	Seed      bootstrap.SeedConnector
	Dedicated func(context.Context, context.Context, roombroker.Room) (roombroker.GatewayCarrier, error)
	// Meeting is how a device that keeps its Meetings enters one of them.
	Meeting  meeting.Join
	Meetings *roombroker.Meetings
}
