//go:build android && fc_local_core

package main

import (
	"context"

	"github.com/Joker20380/family_connect/carrier/qualificationtransport"
	"github.com/Joker20380/family_connect/carrier/roombroker"
	"github.com/Joker20380/family_connect/carrier/underlay"
	"github.com/Joker20380/family_connect/carrier/wholedevice"
)

var openProvisionedSession = qualificationtransport.Open

// openSessionThrough has only the relay, which stands for Telemost.
func openSessionThrough(ctx context.Context, profile, directory []byte, _ *roombroker.Meetings, network *underlay.Network, event func(string)) (*wholedevice.Session, error) {
	return openProvisionedSession(ctx, profile, directory, network, event)
}
