package meeting

import (
	"context"
	"errors"
	"net/http"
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
			// The gateways are there over UDP, and only the silence tells them
			// that the server is gone.
			service.Drop()
			one.check(ctx, 15*time.Second, first, second)
			other.check(ctx, 15*time.Second, third)
		})
	}
}

// A device tells why it has not got to its gateway, and nothing about where.
func TestReasonsOfADevice(test *testing.T) {
	const hangs = 0
	for _, value := range []struct {
		call   string
		status int
		reason string
	}{
		{"GET /api/event/9002", http.StatusNotAcceptable, "MEETING_406"},
		{"GET /api/event/9002", hangs, "MEETING_TIMEOUT"},
		{"POST /api/eventsessions/80030004/guestlogin", http.StatusForbidden, "LOGIN_403"},
		{"POST /api/eventsessions/80030004/guestlogin", http.StatusOK, "LOGIN_200"}, // without an answer that makes sense
		{"POST /rtc/room/80030004/join", hangs, "JOIN_TIMEOUT"},
		{"", 0, "SILENT"},
	} {
		test.Run(value.reason, func(test *testing.T) {
			test.Parallel()
			service := mtslinktest.New(test, mtslinktest.Network{})
			service.Answer = func(writer http.ResponseWriter, request *http.Request) bool {
				if request.Method+" "+request.URL.Path != value.call {
					return false
				}
				if value.status == hangs {
					<-request.Context().Done()
					return true
				}
				writer.WriteHeader(value.status)
				return true
			}
			ready, cancel := context.WithTimeout(test.Context(), 2*time.Second)
			defer cancel()
			join := Door(mtslink.Config{HTTPClient: service.Client(), Media: mtslink.Media{Stream: true}}, "family", "gateway", false)
			visit, err := NewSearch(roombroker.Meetings{Links: []string{mtslinktest.Link}}, join).Round(test.Context(), ready)
			if visit != nil || Reason(err) != value.reason {
				test.Fatal(Reason(err), ": ", err)
			}
		})
	}
	for want, err := range map[string]error{
		"BUSY":         errNowhere,
		"UNKNOWN":      errors.New("https://my.mts-link.ru/j/100/1"),
		"MEDIA_FAILED": &mtslink.Failure{Step: "MEDIA"},
	} {
		if got := Reason(err); got != want {
			test.Error(got, " instead of ", want)
		}
	}
	if got := Reason(roombroker.Code("exchange_closed")); got != "BUSY" {
		test.Error(got)
	}
}
