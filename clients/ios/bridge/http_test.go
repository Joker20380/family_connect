package bridge

import (
	"bytes"
	"context"
	"encoding/binary"
	"encoding/hex"
	"errors"
	"io"
	"net"
	"strings"
	"testing"
	"time"
)

var labKinds = []struct{ http, mode string }{{"h2", "stream-one"}, {"h2", "packet-up"}, {"h3", "stream-one"}, {"h3", "packet-up"}}

// The whole path against the listener of the pinned Xray: the start check, a TCP
// connection of the device and its DNS, in both transports and both modes.
func TestHTTPCarriesTCPAndDNSThroughThePinnedXrayListener(t *testing.T) {
	for _, kind := range labKinds {
		t.Run(kind.http+"/"+kind.mode, func(t *testing.T) {
			lab := newLab(t, kind.http, kind.mode, labOptions{})
			lab.gateway.target("198.51.100.7:443", "echo", 0)
			plane := lab.plane(t)
			if err := plane.probe(context.Background()); err != nil {
				t.Fatalf("start check: %v", err)
			}
			stream, err := plane.Open(context.Background(), "198.51.100.7", 443)
			if err != nil {
				t.Fatalf("open: %v", err)
			}
			message := bytes.Repeat([]byte("family connect "), 9000) // more than one frame, less than a window
			go func() {
				stream.Write(message[:100])
				stream.Write(message[100:])
			}()
			got := make([]byte, len(message))
			if _, err := io.ReadFull(stream, got); err != nil || !bytes.Equal(got, message) {
				t.Fatalf("echo: %v", err)
			}
			stream.Close()
			answer, err := plane.QueryDNS(context.Background(), dnsQuery(0x1234, "example.org"))
			if err != nil || len(answer) < 12 || binary.BigEndian.Uint16(answer) != 0x1234 || answer[len(answer)-1] != 7 {
				t.Fatalf("DNS: %x, %v", answer, err)
			}
			// What the gateway was sent in front of each stream is the VLESS request of
			// Xray: version, the device, no options, the command, port and IPv4 address.
			user, _ := hex.DecodeString(strings.ReplaceAll(labUser, "-", ""))
			wantDNS := append(append([]byte{0}, user...), 0, vlessUDP, 0, 53, 1, 1, 1, 1, 1)
			wantTCP := append(append([]byte{0}, user...), 0, vlessTCP, 1, 187, 1, 198, 51, 100, 7)
			var sawDNS, sawTCP bool
			for _, request := range lab.gateway.seen() {
				sawDNS = sawDNS || bytes.Equal(request, wantDNS)
				sawTCP = sawTCP || bytes.Equal(request, wantTCP)
			}
			if !sawDNS || !sawTCP {
				t.Fatalf("requests seen by the gateway: %x", lab.gateway.seen())
			}
			received, sent := plane.traffic()
			if received < uint64(len(message)) || sent < uint64(len(message)) || lab.protects.Load() == 0 {
				t.Fatalf("counters %d/%d, sockets bound %d", received, sent, lab.protects.Load())
			}
		})
	}
}

func reasonAndDetail(err error) (int, string) {
	if errors.Is(err, ErrUnderlay) {
		return UnderlayDenied, ""
	}
	reason, detail, _ := reasonOf(err)
	return reason, detail
}

// Every way a gateway can be wrong for this device ends the start with the reason
// the owner is shown, never with a session.
func TestHTTPStartCheckNamesWhatIsWrong(t *testing.T) {
	for _, http := range []string{"h2", "h3"} {
		cases := []struct {
			name   string
			build  func(t *testing.T) *lab
			reason int
			detail string
		}{
			{"authority", func(t *testing.T) *lab {
				lab := newLab(t, http, "stream-one", labOptions{})
				lab.trust = newLabAuthority(t).pem
				return lab
			}, ReasonTrust, "CONNECT/CERTIFICATE_AUTHORITY"},
			{"name", func(t *testing.T) *lab { return newLab(t, http, "stream-one", labOptions{name: "other.example.org"}) },
				ReasonTrust, "CONNECT/CERTIFICATE_HOSTNAME"},
			{"expired", func(t *testing.T) *lab { return newLab(t, http, "stream-one", labOptions{expired: true}) },
				ReasonClock, "CONNECT/CERTIFICATE_TIME_INVALID"},
			{"path", func(t *testing.T) *lab {
				return newLab(t, http, "stream-one", labOptions{path: "/another-path-0123456789/"})
			}, ReasonAccessDenied, "HTTP_404"},
			{"device", func(t *testing.T) *lab {
				lab := newLab(t, http, "stream-one", labOptions{})
				lab.profile.ID = "11111111-2222-4333-8444-555555555555"
				return lab
			}, ReasonAccessDenied, "REFUSED"},
			{"resolver", func(t *testing.T) *lab {
				lab := newLab(t, http, "stream-one", labOptions{})
				lab.gateway.resolver("", "silent")
				lab.timing.probe = 700 * time.Millisecond
				return lab
			}, ReasonNoTraffic, "PROBE/NO_ANSWER"},
			{"underlay", func(t *testing.T) *lab {
				lab := newLab(t, http, "stream-one", labOptions{})
				lab.deny.Store(true)
				return lab
			}, UnderlayDenied, ""},
		}
		for _, item := range cases {
			t.Run(http+"/"+item.name, func(t *testing.T) {
				lab := item.build(t)
				plane := lab.plane(t)
				started := time.Now()
				err := plane.probe(context.Background())
				reason, detail := reasonAndDetail(err)
				if err == nil || reason != item.reason || detail != item.detail {
					t.Fatalf("got %d %q (%v), want %d %q", reason, detail, err, item.reason, item.detail)
				}
				if elapsed := time.Since(started); elapsed > lab.timing.probe+time.Second {
					t.Fatalf("the check took %s", elapsed)
				}
			})
		}
	}
}

// A gateway that is not there: nothing listens, or what listens never answers.
func TestHTTPStartCheckWithoutAGateway(t *testing.T) {
	t.Run("h2/refused", func(t *testing.T) {
		lab := newLab(t, "h2", "stream-one", labOptions{})
		lab.gateway.close()
		err := lab.plane(t).probe(context.Background())
		if reason, detail := reasonAndDetail(err); reason != ReasonNetwork || detail != "CONNECT/CONNECTION_REFUSED" {
			t.Fatalf("got %d %q", reason, detail)
		}
	})
	t.Run("h2/silent", func(t *testing.T) {
		silent, err := net.Listen("tcp4", "127.0.0.1:0")
		if err != nil {
			t.Fatal(err)
		}
		defer silent.Close()
		lab := newLab(t, "h2", "stream-one", labOptions{})
		lab.profile.Port = silent.Addr().(*net.TCPAddr).Port
		lab.timing.open, lab.timing.probe = 400*time.Millisecond, time.Second
		err = lab.plane(t).probe(context.Background())
		if reason, detail := reasonAndDetail(err); reason != ReasonGatewayTimeout || detail != "CONNECT/NO_ANSWER" {
			t.Fatalf("got %d %q", reason, detail)
		}
	})
	t.Run("h3/silent", func(t *testing.T) {
		silent, err := net.ListenPacket("udp4", "127.0.0.1:0")
		if err != nil {
			t.Fatal(err)
		}
		defer silent.Close()
		lab := newLab(t, "h3", "stream-one", labOptions{})
		lab.profile.Port = silent.LocalAddr().(*net.UDPAddr).Port
		lab.timing.open, lab.timing.probe = 400*time.Millisecond, time.Second
		err = lab.plane(t).probe(context.Background())
		if reason, detail := reasonAndDetail(err); reason != ReasonGatewayTimeout || detail != "CONNECT/NO_ANSWER" {
			t.Fatalf("got %d %q", reason, detail)
		}
	})
}
