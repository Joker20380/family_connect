package meeting

import (
	"testing"
	"time"

	"github.com/Joker20380/family_connect/carrier/mtslink"
	"github.com/Joker20380/family_connect/carrier/mtslink/mtslinktest"
	"github.com/Joker20380/family_connect/carrier/roombroker"
)

// The same over an imitation of the real service, where a family with two
// gateways has only one meeting.
func TestMeetingOfMTSLink(test *testing.T) {
	for name, media := range map[string]mtslink.Media{"TCP": {Stream: true}, "UDP": {}} {
		test.Run(name, func(test *testing.T) {
			test.Parallel()
			ctx := test.Context()
			service := mtslinktest.New(test, mtslinktest.Network{Loss: .01, Delay: 10 * time.Millisecond})
			door := func(family, gateway string, server bool) Join {
				config := mtslink.Config{HTTPClient: service.Client()}
				if !server {
					config.Media = media
				}
				return Door(config, family, gateway, server)
			}
			opened := func(gateway string) *stand {
				stand := &stand{test: test, door: door("family", gateway, false)}
				stand.wants(mtslinktest.Link)
				stand.open(ctx, door("family", gateway, true))
				test.Cleanup(stand.stop)
				return stand
			}
			one, other := opened("one"), opened("other")
			first, second, third := one.device(ctx, mtslinktest.Link), one.device(ctx, mtslinktest.Link), other.device(ctx, mtslinktest.Link)
			for _, device := range []*device{first, second, third} {
				defer device.close()
			}
			one.check(ctx, 5*time.Second, first, second)
			other.check(ctx, 5*time.Second, third)
			if one.served() != 2 || other.served() != 1 {
				test.Fatal("a device has come to the wrong gateway")
			}
			search := NewSearch(roombroker.Meetings{Links: []string{mtslinktest.Link}}, door("strangers", "one", false))
			if _, err := one.visit(ctx, search); err == nil {
				test.Fatal("the gateway talks to strangers")
			}
			if media.Stream {
				// The end of a connection over UDP may stay unnoticed for longer
				// than a session waits, unless its last datagram arrives.
				service.Drop()
				one.check(ctx, 15*time.Second, first, second)
				other.check(ctx, 15*time.Second, third)
			}
		})
	}
}
