package bridge

import (
	"bytes"
	"context"
	"crypto/ed25519"
	"encoding/binary"
	"errors"
	"io"
	"net"
	"testing"
	"time"
)

// startLab is a device with signed profiles for laboratory gateways: what the
// application holds when the owner has imported activation files.
type startLab struct {
	t         *testing.T
	signing   *activationLab
	authority *labAuthority
	identity  []byte
	timing    httpTiming
	deny      bool
	bound     int
}

func newStartLab(t *testing.T) *startLab {
	t.Helper()
	identity, err := NewIdentity()
	if err != nil {
		t.Fatal(err)
	}
	device, err := openIdentity(identity)
	if err != nil {
		t.Fatal(err)
	}
	defer device.close()
	signing := newActivationLab(t)
	signing.device = device.wireguardText()
	return &startLab{t: t, signing: signing, authority: newLabAuthority(t), identity: identity, timing: labTiming}
}

func (lab *startLab) gateway(http, mode string) *labGateway {
	return newLabGateway(lab.t, lab.authority, http, mode, labOptions{})
}

// record is the kept form of a signed profile for a gateway on the given port.
func (lab *startLab) record(http, mode string, port int) []byte {
	lab.t.Helper()
	grant := lab.signing.grant(http, 1)
	grant["port"], grant["xhttpMode"] = port, mode
	_, record, err := lab.signing.accept(lab.signing.file(grant), nil)
	if err != nil {
		lab.t.Fatal(err)
	}
	return record
}

func (lab *startLab) environment() httpEnvironment {
	return httpEnvironment{settings: trusting(lab.authority.pem), now: time.Now, timing: lab.timing,
		resolvers: [2]string{"1.1.1.1", "9.9.9.9"}, anchor: func() ed25519.PublicKey { return lab.signing.anchor },
		// A signed profile never names this computer; the laboratory gateway is here.
		endpoint: func(profile *HTTPProfile) (net.IP, int) { return net.IPv4(127, 0, 0, 1).To4(), profile.Port },
		bind: func(string) (func(int) bool, error) {
			lab.bound++
			return func(int) bool { return !lab.deny }, nil
		}}
}

func (lab *startLab) start(transport string, profile, spare []byte) Start {
	return Start{Transport: transport, Interface: "en0", Identity: bytes.Clone(lab.identity), Profile: bytes.Clone(profile),
		Spare: bytes.Clone(spare), Version: "0.2.0", Build: 4, Attempt: 1}
}

func silentPort(t *testing.T, network string) int {
	t.Helper()
	if network == "udp" {
		socket, err := net.ListenPacket("udp4", "127.0.0.1:0")
		if err != nil {
			t.Fatal(err)
		}
		t.Cleanup(func() { socket.Close() })
		return socket.LocalAddr().(*net.UDPAddr).Port
	}
	listener, err := net.Listen("tcp4", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { listener.Close() })
	return listener.Addr().(*net.TCPAddr).Port
}

// dnsDatagram is the IPv4 packet of a DNS question from the tunnel address to the
// tunnel resolver.
func dnsDatagram(query []byte) []byte {
	packet := make([]byte, 28+len(query))
	copy(packet, []byte{0x45, 0, 0, 0, 0, 1, 0, 0, 64, 17})
	binary.BigEndian.PutUint16(packet[2:], uint16(len(packet)))
	copy(packet[12:20], []byte{198, 18, 0, 2, 198, 18, 0, 1})
	binary.BigEndian.PutUint16(packet[20:], 49200)
	binary.BigEndian.PutUint16(packet[22:], 53)
	binary.BigEndian.PutUint16(packet[24:], uint16(8+len(query)))
	copy(packet[28:], query)
	var checksum uint32
	for offset := 0; offset < 20; offset += 2 {
		checksum += uint32(binary.BigEndian.Uint16(packet[offset:]))
	}
	for checksum > 0xffff {
		checksum = checksum&0xffff + checksum>>16
	}
	binary.BigEndian.PutUint16(packet[10:], ^uint16(checksum))
	return packet
}

// From the start request of the packet tunnel to packets: the signed record is
// opened, the gateway reached and checked, and a DNS question of the device is
// answered through it.
func TestHTTPStartReachesPacketsAndCleansUp(t *testing.T) {
	for _, kind := range []struct{ http, mode, transport string }{{"h2", "stream-one", "http2"}, {"h3", "packet-up", "http3"}} {
		t.Run(kind.transport, func(t *testing.T) {
			lab := newStartLab(t)
			gateway := lab.gateway(kind.http, kind.mode)
			report := NewReport(kind.transport)
			bridge := NewReported(httpOpener(lab.start(kind.transport, lab.record(kind.http, kind.mode, gateway.port), nil), report, lab.environment()), report)
			defer bridge.Stop()
			waitState(t, bridge, Ready)
			if info := report.Snapshot(); info.Stage != "routes" || info.Transport != kind.transport || info.Fallback || info.Detail != "" || info.Reason != 0 {
				t.Fatalf("status before routes: %+v", info)
			}
			if bridge.CommitStart() != OK || report.Snapshot().Stage != "on" {
				t.Fatalf("commit: %+v", report.Snapshot())
			}
			query := dnsQuery(0x7711, "family.example.org")
			if bridge.Write(dnsDatagram(query), 4) != OK {
				t.Fatal("write")
			}
			answer, family, code := bridge.Read(time.Second)
			if code != OK || family != 4 || len(answer) < 28+len(query) || !bytes.Equal(answer[12:16], []byte{198, 18, 0, 1}) ||
				binary.BigEndian.Uint16(answer[28:]) != 0x7711 || answer[30]&0x80 == 0 || answer[len(answer)-1] != 7 {
				t.Fatalf("answer packet: %d %d %x", code, family, answer)
			}
			if info := report.Snapshot(); info.Received == 0 || info.Sent == 0 {
				t.Fatalf("counters: %+v", info)
			}
			bridge.Stop()
			if info := report.Snapshot(); info.Stage != "stopped" || info.Reason != 0 {
				t.Fatalf("after stop: %+v", info)
			}
			if httpFlows.count.Load() != 0 {
				t.Fatalf("%d streams outlived the session", httpFlows.count.Load())
			}
			if kind.http == "h2" {
				eventually(t, "the gateway sees the session end", func() bool { return gateway.counts().Open == 0 })
			}
		})
	}
}

// A TCP connection of the device, as the packet engine hands it to the session.
func TestHTTPSessionCarriesAConnectionOfTheDevice(t *testing.T) {
	lab := newStartLab(t)
	gateway := lab.gateway("h2", "packet-up")
	gateway.target("198.51.100.8:443", "echo", 0)
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()
	report := NewReport("http2")
	session, err := httpOpener(lab.start("http2", lab.record("h2", "packet-up", gateway.port), nil), report, lab.environment())(ctx)
	if err != nil {
		t.Fatal(err)
	}
	defer session.Close()
	device, engine := net.Pipe()
	done := make(chan struct{})
	go func() {
		defer close(done)
		session.Handle(engine, "tcp", "198.51.100.8", 443)
	}()
	message := bytes.Repeat([]byte("0123456789abcdef"), 4096)
	go device.Write(message)
	got := make([]byte, len(message))
	if _, err := io.ReadFull(device, got); err != nil || !bytes.Equal(got, message) {
		t.Fatalf("echo through the session: %v", err)
	}
	device.Close()
	select {
	case <-done:
	case <-time.After(3 * time.Second):
		t.Fatal("the connection of the device never ended")
	}
	eventually(t, "the stream of the connection ends at the gateway", func() bool { return gateway.counts().Open <= 2 })
	if session.Failed() {
		t.Fatal("a finished connection ended the session")
	}
}

// What the packet tunnel passes is checked again before anything touches the network.
func TestHTTPStartRefusesWhatIsNotAProfileOfThisDevice(t *testing.T) {
	lab := newStartLab(t)
	port := silentPort(t, "tcp")
	good := lab.record("h2", "stream-one", port)
	stranger := newStartLab(t)
	stranger.signing.anchor, stranger.signing.signing = lab.signing.anchor, lab.signing.signing
	forged := newStartLab(t)
	forged.signing.device = lab.signing.device
	cases := map[string]Start{
		"no profile":                lab.start("http2", nil, nil),
		"not a record":              lab.start("http2", []byte(`{"payload":"e30=","signature":"AAAA"}`), nil),
		"a profile of another kind": lab.start("http3", good, nil),
		"another device":            lab.start("http2", stranger.record("h2", "stream-one", port), nil),
		"another signer":            lab.start("http2", forged.record("h2", "stream-one", port), nil),
		"a damaged identity":        {Transport: "http2", Interface: "en0", Identity: bytes.Clone(lab.identity[:95]), Profile: bytes.Clone(good), Version: "0.2.0", Build: 4, Attempt: 1},
		"an unknown transport":      lab.start("tcp", good, nil),
	}
	for name, start := range cases {
		report := NewReport(start.Transport)
		session, err := httpOpener(start, report, lab.environment())(context.Background())
		if reason, _ := reasonAndDetail(err); session != nil || reason != ReasonNotActivated {
			t.Fatalf("%s: %v", name, err)
		}
	}
	if lab.bound != 0 || httpFlows.count.Load() != 0 {
		t.Fatalf("a refused start reached the network layer: %d", lab.bound)
	}
	// The record itself is good: the same start with it gets as far as the gateway.
	lab.timing.open, lab.timing.probe = 200*time.Millisecond, 600*time.Millisecond
	_, err := httpOpener(lab.start("http2", good, nil), NewReport("http2"), lab.environment())(context.Background())
	if reason, detail := reasonAndDetail(err); reason != ReasonGatewayTimeout || detail != "CONNECT/NO_ANSWER" || lab.bound != 1 {
		t.Fatalf("a good record against a silent gateway: %d %q", reason, detail)
	}
}

// HTTP/3 needs UDP to reach the gateway. A start that gets nothing through goes on
// over HTTP/2 when the application passed that profile too, and says so.
func TestHTTPStartFallsBackFromHTTP3ToTheSpareProfile(t *testing.T) {
	lab := newStartLab(t)
	lab.timing.open, lab.timing.probe = 250*time.Millisecond, 700*time.Millisecond
	gateway := lab.gateway("h2", "stream-one")
	third := lab.record("h3", "stream-one", silentPort(t, "udp"))
	second := lab.record("h2", "stream-one", gateway.port)
	refused := lab.record("h2", "stream-one", silentPort(t, "tcp"))
	open := func(start Start) (*Report, error) {
		ctx, cancel := context.WithCancel(context.Background())
		t.Cleanup(cancel)
		report := NewReport(start.Transport)
		session, err := httpOpener(start, report, lab.environment())(ctx)
		if session != nil {
			t.Cleanup(session.Close)
		}
		return report, err
	}

	report, err := open(lab.start("http3", third, second))
	if info := report.Snapshot(); err != nil || !info.Fallback || info.Transport != "http2" || info.Stage != "check" || gateway.counts().Accepted == 0 {
		t.Fatalf("fallback: %v, %+v", err, info)
	}
	for name, spare := range map[string][]byte{"no spare": nil, "a spare that does not open": []byte("{}"), "a spare of the same kind": third} {
		report, err := open(lab.start("http3", third, spare))
		if reason, detail := reasonAndDetail(err); reason != ReasonGatewayTimeout || detail != "CONNECT/NO_ANSWER" || report.Snapshot().Fallback ||
			report.Snapshot().Transport != "http3" {
			t.Fatalf("%s: %d %q %+v", name, reason, detail, report.Snapshot())
		}
	}
	// Both fail: the owner is told about the last attempt.
	report, err = open(lab.start("http3", third, refused))
	if reason, detail := reasonAndDetail(err); reason != ReasonGatewayTimeout || detail != "CONNECT/NO_ANSWER" || !report.Snapshot().Fallback {
		t.Fatalf("both fail: %d %q %+v", reason, detail, report.Snapshot())
	}
	// HTTP/2 was chosen: there is nothing to fall back to, whatever is passed along.
	accepted := gateway.counts().Accepted
	report, err = open(lab.start("http2", refused, second))
	if reason, _ := reasonAndDetail(err); reason != ReasonGatewayTimeout || report.Snapshot().Fallback || gateway.counts().Accepted != accepted {
		t.Fatalf("HTTP/2 with a spare: %d %+v", reason, report.Snapshot())
	}
	// A socket that cannot be bound to the physical interface says nothing about UDP.
	lab.deny = true
	report, err = open(lab.start("http3", third, second))
	if !errors.Is(err, ErrUnderlay) || report.Snapshot().Fallback || gateway.counts().Accepted != accepted {
		t.Fatalf("underlay: %v %+v", err, report.Snapshot())
	}
}

func TestHTTPStartCancelledLeavesNothing(t *testing.T) {
	lab := newStartLab(t)
	record := lab.record("h2", "stream-one", silentPort(t, "tcp"))
	ctx, cancel := context.WithCancel(context.Background())
	result := make(chan error, 1)
	go func() {
		_, err := httpOpener(lab.start("http2", record, nil), NewReport("http2"), lab.environment())(ctx)
		result <- err
	}()
	eventually(t, "the start reaches the gateway", func() bool { return httpFlows.count.Load() > 0 })
	begun := time.Now()
	cancel()
	select {
	case err := <-result:
		if !errors.Is(err, context.Canceled) || time.Since(begun) > time.Second {
			t.Fatalf("cancelled start: %v after %s", err, time.Since(begun))
		}
	case <-time.After(3 * time.Second):
		t.Fatal("a cancelled start never returned")
	}
	if httpFlows.count.Load() != 0 {
		t.Fatalf("%d streams outlived a cancelled start", httpFlows.count.Load())
	}
}
