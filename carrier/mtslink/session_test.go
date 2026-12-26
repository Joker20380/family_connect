package mtslink

import (
	"bytes"
	"context"
	"crypto/rand"
	"crypto/sha256"
	"errors"
	"fmt"
	"io"
	"net"
	"net/http"
	"runtime"
	"slices"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
	"time"

	"github.com/Joker20380/family_connect/carrier/mtslink/mtslinktest"
	"github.com/Joker20380/family_connect/carrier/packetstream"
	"github.com/Joker20380/family_connect/carrier/underlay"
	"github.com/pion/rtp"
	"github.com/pion/rtp/codecs"
)

var ways = []Media{{}, {Stream: true}, {Alone: true}, {Repair: true}}

func join(test testing.TB, service *mtslinktest.Service, secret string, media Media) *Session {
	test.Helper()
	session, err := Join(test.Context(), Config{Room: mtslinktest.Link, Secret: secret, Media: media, HTTPClient: service.Client()})
	if err != nil {
		test.Fatal(err)
	}
	test.Cleanup(func() { session.Close() })
	return session
}

// receive returns what arrives within a while.
func receive(test testing.TB, session *Session) []byte {
	test.Helper()
	ctx, cancel := context.WithTimeout(test.Context(), 5*time.Second)
	defer cancel()
	packet, err := session.Recv(ctx)
	if err != nil {
		test.Fatal(err)
	}
	return packet
}

// meet waits until what one guest sends arrives at the other. What comes before
// the server knows both is lost.
func meet(test testing.TB, from, to *Session) {
	test.Helper()
	eventually(test, "nothing arrives", func() bool {
		if err := from.Send(0, []byte("hello"), false); err != nil {
			test.Fatal(err)
		}
		time.Sleep(20 * time.Millisecond)
		return len(to.arrived) > 0
	})
	for quiet := time.Now(); time.Since(quiet) < 50*time.Millisecond; time.Sleep(time.Millisecond) {
		for ; len(to.arrived) > 0; quiet = time.Now() {
			<-to.arrived
		}
	}
}

func eventually(test testing.TB, what string, happened func() bool) {
	test.Helper()
	for limit := time.Now().Add(5 * time.Second); !happened(); time.Sleep(5 * time.Millisecond) {
		if time.Now().After(limit) {
			test.Fatal(what)
		}
	}
}

func TestPacketsReachTheOtherGuest(test *testing.T) {
	for _, way := range ways {
		test.Run(fmt.Sprintf("%+v", way), func(test *testing.T) {
			service := mtslinktest.New(test, mtslinktest.Network{Delay: 5 * time.Millisecond})
			gateway, device := join(test, service, "one", Media{}), join(test, service, "one", way)
			for _, ends := range [][2]*Session{{gateway, device}, {device, gateway}} {
				from, to := ends[0], ends[1]
				meet(test, from, to)
				for size := 1; size <= MaxPacket; size += 85 {
					sent := bytes.Repeat([]byte{byte(size)}, size)
					if err := from.Send(0, sent, size%2 == 0); err != nil {
						test.Fatal(err)
					}
					if got := receive(test, to); !bytes.Equal(got, sent) {
						test.Fatalf("%d bytes became %d", len(sent), len(got))
					}
				}
			}
			for _, size := range []int{0, MaxPacket + 1} {
				if err := device.Send(0, make([]byte, size), false); !errors.Is(err, ErrTooLong) {
					test.Error(size, err)
				}
			}
			for _, end := range []*Session{gateway, device} {
				if stats := end.Stats(); stats.Foreign != 0 || stats.Dropped != 0 {
					test.Errorf("%+v", stats)
				}
			}
		})
	}
}

// send carries a stream from one guest to the other and compares it.
func carry(test testing.TB, from, to *Session, size int) time.Duration {
	test.Helper()
	open := func(session *Session) *packetstream.Stream {
		stream, err := packetstream.New(test.Context(), session, packetstream.Config{Packet: MaxPacket, Window: 4 << 20, Start: 1500e3 / 8, Ceiling: 20000e3 / 8, MaxAge: 10 * time.Second})
		if err != nil {
			test.Fatal(err)
		}
		return stream
	}
	source, target := open(from), open(to)
	defer source.Close()
	defer target.Close()
	data := make([]byte, size)
	rand.Read(data)
	started := time.Now()
	go func() {
		for rest := data; len(rest) > 0; {
			count := min(len(rest), 16<<10)
			if source.SendContext(test.Context(), rest[:count]) != nil {
				return
			}
			rest = rest[count:]
		}
	}()
	got := sha256.New()
	for count := 0; count < size; {
		block, err := target.Recv(test.Context())
		if err != nil {
			test.Fatal("after ", count, " bytes: ", err)
		}
		got.Write(block)
		count += len(block)
	}
	if want := sha256.Sum256(data); !bytes.Equal(got.Sum(nil), want[:]) {
		test.Fatal("something else has arrived")
	}
	return time.Since(started)
}

func TestStreamSurvivesLoss(test *testing.T) {
	for _, way := range []Media{{}, {Stream: true}} {
		test.Run(fmt.Sprintf("%+v", way), func(test *testing.T) {
			test.Parallel()
			service := mtslinktest.New(test, mtslinktest.Network{Loss: .03, Delay: 10 * time.Millisecond, Speed: 2e6, Queue: 100 * time.Millisecond})
			gateway, device := join(test, service, "one", Media{}), join(test, service, "one", way)
			test.Log("down ", carry(test, gateway, device, 1<<20))
		})
	}
}

func TestOnlyThoseWithTheSecretUnderstand(test *testing.T) {
	service := mtslinktest.New(test, mtslinktest.Network{})
	gateway, device, stranger := join(test, service, "one", Media{}), join(test, service, "one", Media{}), join(test, service, "two", Media{})
	meet(test, gateway, device)
	for count := range 10 {
		for _, session := range []*Session{gateway, stranger} {
			if err := session.Send(0, []byte{byte(count)}, false); err != nil {
				test.Fatal(err)
			}
		}
		if got := receive(test, device); !bytes.Equal(got, []byte{byte(count)}) {
			test.Fatal(got)
		}
	}
	eventually(test, "nothing foreign has come", func() bool { return device.Stats().Foreign >= 10 && stranger.Stats().Foreign >= 10 })
	if len(stranger.arrived) != 0 || len(device.arrived) != 0 {
		test.Error("a guest got what was for others")
	}
}

// One gateway may have many devices in a meeting. They do not hear each other.
func TestDevicesHearNobodyButTheGateway(test *testing.T) {
	service := mtslinktest.New(test, mtslinktest.Network{})
	enter := func(own, others string) *Session {
		session, err := Join(test.Context(), Config{Room: mtslinktest.Link, Secret: own, Others: others, HTTPClient: service.Client()})
		if err != nil {
			test.Fatal(err)
		}
		test.Cleanup(func() { session.Close() })
		return session
	}
	gateway, first, second := enter("gateway", "device"), enter("device", "gateway"), enter("device", "gateway")
	for _, device := range []*Session{first, second} {
		meet(test, gateway, device)
		meet(test, device, gateway)
	}
	for _, session := range []*Session{gateway, first, second} {
		for len(session.arrived) != 0 {
			<-session.arrived
		}
	}
	for count := range 10 {
		for index, device := range []*Session{first, second} {
			if err := device.Send(0, []byte{byte(index), byte(count)}, false); err != nil {
				test.Fatal(err)
			}
			if got := receive(test, gateway); !bytes.Equal(got, []byte{byte(index), byte(count)}) {
				test.Fatal(got)
			}
		}
		if err := gateway.Send(0, []byte{byte(count)}, false); err != nil {
			test.Fatal(err)
		}
		for _, device := range []*Session{first, second} {
			if got := receive(test, device); !bytes.Equal(got, []byte{byte(count)}) {
				test.Fatal(got)
			}
		}
	}
	eventually(test, "the devices are not in one meeting", func() bool { return first.Stats().Foreign >= 10 && second.Stats().Foreign >= 10 })
}

// What the service can see of a session is a guest without a name that shows a
// grey picture again and again.
func TestWhatTheServiceSees(test *testing.T) {
	service := mtslinktest.New(test, mtslinktest.Network{})
	type frame struct {
		packets, size int
		whole         bool
	}
	var mu sync.Mutex
	last, long := map[uint32]*frame{}, 0 // of each guest
	secret := []byte("family connect")
	service.Seen = func(packet *rtp.Packet) {
		mu.Lock()
		defer mu.Unlock()
		var descriptor codecs.VP9Packet
		data, err := descriptor.Unmarshal(packet.Payload)
		if err != nil || !descriptor.I || descriptor.P || !descriptor.F || packet.MarshalSize() > 1200 || packet.Marker != descriptor.E || bytes.Contains(data, secret) {
			test.Errorf("unusual packet: %+v %v", descriptor, err)
		}
		if descriptor.B {
			if !bytes.HasPrefix(data, picture[:]) || !descriptor.V || descriptor.Width[0] != 320 || descriptor.Height[0] != 180 {
				test.Errorf("a frame begins with %x", data[:min(len(data), 60)])
			}
			if before := last[packet.SSRC]; before != nil && (before.packets != 2 || !before.whole) {
				test.Errorf("%+v is not a frame that the service takes for a key frame", *before)
			}
			last[packet.SSRC] = &frame{}
		}
		current := last[packet.SSRC]
		if current == nil || current.whole {
			test.Error("a packet outside of a frame")
			return
		}
		current.packets++
		current.size += len(packet.Payload)
		if current.whole = descriptor.E; current.whole && current.size >= 1400 {
			long++
		}
	}
	gateway, device := join(test, service, "one", Media{}), join(test, service, "one", Media{})
	meet(test, gateway, device)
	for count := range 20 {
		if err := gateway.Send(0, bytes.Repeat(secret, 1+count*3), count%3 != 1); err != nil {
			test.Fatal(err)
		}
		receive(test, device)
	}
	for _, call := range service.Calls() {
		if strings.Contains(strings.ToLower(call), "family") {
			test.Error(call)
		}
	}
	mu.Lock()
	defer mu.Unlock()
	if len(last) != 2 || long < 2 {
		test.Error("only ", long, " frames were as long as those that others have seen taken")
	}
}

// The server passes frames in one RTP packet on only after a key frame, and has
// to ask for one after a loss.
func TestKeyFramesOnRequest(test *testing.T) {
	service := mtslinktest.New(test, mtslinktest.Network{})
	gateway := join(test, service, "one", Media{Alone: true})
	for range 5 {
		if err := gateway.Send(0, []byte("nobody is there"), false); err != nil {
			test.Fatal(err)
		}
		time.Sleep(20 * time.Millisecond)
	}
	device := join(test, service, "one", Media{})
	eventually(test, "the server asks for a key frame, and nothing comes", func() bool {
		_ = gateway.Send(0, []byte("now"), false)
		return len(device.arrived) > 0
	})
	if asked := gateway.Stats().Requests; asked == 0 || asked > 5 {
		test.Error("asked ", asked, " times")
	}
}

func TestNetworkWithoutUDP(test *testing.T) {
	service := mtslinktest.New(test, mtslinktest.Network{Dark: true})
	ctx, cancel := context.WithTimeout(test.Context(), time.Second)
	defer cancel()
	session, err := Join(ctx, Config{Room: mtslinktest.Link, Secret: "one", HTTPClient: service.Client()})
	var failure *Failure
	if session != nil || !errors.As(err, &failure) || failure.Step != "MEDIA" || !errors.Is(err, context.DeadlineExceeded) {
		test.Fatal(err)
	}
	eventually(test, "the conference stays", func() bool { return service.Conferences() == 0 })
	meet(test, join(test, service, "one", Media{Stream: true}), join(test, service, "one", Media{Stream: true}))
}

// running returns what goes on apart from the imitation of the service.
func running() []string {
	http.DefaultTransport.(*http.Transport).CloseIdleConnections()
	stacks := make([]byte, 1<<20)
	routines := strings.Split(string(stacks[:runtime.Stack(stacks, true)]), "\n\n")
	return slices.DeleteFunc(routines, func(stack string) bool {
		return strings.Contains(stack, "mtslinktest.") || strings.Contains(stack, "net/http")
	})
}

func TestNothingGoesOnAfterTheEnd(test *testing.T) {
	for _, way := range []Media{{}, {Stream: true}} {
		test.Run(fmt.Sprintf("%+v", way), func(test *testing.T) {
			service := mtslinktest.New(test, mtslinktest.Network{})
			before := len(running())
			device, other := join(test, service, "one", way), join(test, service, "one", way)
			meet(test, device, other)
			device.Close()
			device.Close()
			if _, err := device.Recv(test.Context()); !errors.Is(err, ErrClosed) {
				test.Error(err)
			}
			if err := device.Send(0, []byte("late"), false); !errors.Is(err, ErrClosed) {
				test.Error(err)
			}
			other.Close()
			service.Drop() // It may not have noticed yet that they are gone.
			defer func() {
				if test.Failed() {
					test.Log(strings.Join(running(), "\n\n"))
				}
			}()
			eventually(test, "something goes on after the end", func() bool { return len(running()) <= before })
		})
	}
}

// Over TCP the end is noticed at once, over UDP only the silence tells of it, and
// that before the half a minute that the library would wait. The limits are far
// from the usual times, so that a busy machine does not look like a fault.
func TestEndOfTheConnection(test *testing.T) {
	for way, limit := range map[Media]time.Duration{{Stream: true}: silence - 2*time.Second, {}: 3 * silence} {
		test.Run(fmt.Sprintf("%+v", way), func(test *testing.T) {
			test.Parallel()
			service := mtslinktest.New(test, mtslinktest.Network{})
			device := join(test, service, "one", way)
			service.Drop()
			ctx, cancel := context.WithTimeout(test.Context(), limit)
			defer cancel()
			if _, err := device.Recv(ctx); err != errEnded {
				test.Error("the end of the connection stays unnoticed: ", err, ", ICE is ", device.connection.ICEConnectionState())
			}
			if err := device.Send(0, []byte("late"), false); err != errEnded {
				test.Error(err)
			}
		})
	}
}

// ownAddress is one of this machine to which a socket has the same address.
func ownAddress(test testing.TB) string {
	addresses, err := net.InterfaceAddrs()
	if err != nil {
		test.Fatal(err)
	}
	for _, address := range addresses {
		if network, ok := address.(*net.IPNet); ok && network.IP.To4() != nil && !network.IP.IsLoopback() {
			return network.IP.String()
		}
	}
	test.Skip("no network")
	return ""
}

func TestSocketsStayOutOfTheVPN(test *testing.T) {
	for _, way := range []Media{{}, {Stream: true}} {
		service := mtslinktest.New(test, mtslinktest.Network{})
		var allowed atomic.Bool
		network, err := underlay.New(test.Context(), net.JoinHostPort(ownAddress(test), "53"), func(int) bool { return allowed.Load() })
		if err != nil {
			test.Fatal(err)
		}
		config := Config{Room: mtslinktest.Link, Secret: "one", Media: way, HTTPClient: service.Client(), Underlay: network}
		if _, err := Join(test.Context(), config); !errors.Is(err, underlay.ErrDenied) {
			test.Errorf("%+v: %v", way, err)
		}
		allowed.Store(true)
		session, err := Join(test.Context(), config)
		if err != nil {
			test.Fatalf("%+v: %v", way, err)
		}
		if network.Protected.Load() == 0 {
			test.Errorf("%+v: a socket was not protected", way)
		}
		session.Close()
	}
}

// Whatever goes wrong on the way into the meeting is told by its step, without
// anything that belongs to the guest, and leaves nothing behind.
func TestStepsOfAnEntry(test *testing.T) {
	type answer struct {
		status int
		body   string
	}
	for _, value := range []struct {
		call   string
		answer answer
		step   string
	}{
		{"GET /api/event/9002", answer{404, ""}, "MEETING"},
		{"GET /api/event/9002", answer{200, "<html>"}, "MEETING"},
		{"GET /api/event/9002", answer{200, `{"eventSessions":[]}`}, "MEETING"},
		{"GET /api/event/9002", answer{200, `{"eventSessions":[{"id":"a/b"}]}`}, "MEETING"},
		{"POST /api/eventsessions/80030004/guestlogin", answer{403, ""}, "LOGIN"},
		{"POST /api/eventsessions/80030004/guestlogin", answer{200, `{"isAccepted":false}`}, "LOGIN"},
		{"POST /api/eventsessions/80030004/guestlogin", answer{200, `{"isAccepted":true}`}, "LOGIN"},
		{"GET /api/eventsession/80030004/configuration", answer{500, ""}, "SERVER"},
		{"GET /api/eventsession/80030004/configuration", answer{200, `{"rtcServer":"example.org"}`}, "SERVER"},
		{"GET /api/eventsession/80030004/configuration", answer{200, `{"rtcServer":"example.org/.mts-link.ru"}`}, "SERVER"},
		{"POST /api/eventsessions/80030004/conferences", answer{429, ""}, "CONFERENCE"},
		{"POST /api/eventsessions/80030004/conferences", answer{201, `{"id":1}`}, "CONFERENCE"},
		{"GET /api/eventsessions/80030004/join-token", answer{200, `{}`}, "TICKET"},
		{"GET /api/eventsessions/80030004/join-token", answer{302, ""}, "TICKET"},
		{"POST /rtc/room/80030004/join", answer{400, "SDP validation error:\x1b[31m broken"}, "JOIN"},
		{"POST /rtc/room/80030004/join", answer{200, "<html>"}, "JOIN"},
		{"POST /rtc/room/80030004/join", answer{200, "v=0\r\ns=1\r\na=candidate:1 1 udp 1 fe80::1 443 typ host\r\n"}, "MEDIA"},
		{"POST /rtc/room/80030004/join", answer{200, "v=0\r\ns=1\r\na=candidate:1 1 udp 1 192.0.2.1 443 typ host\r\n"}, "MEDIA"},
	} {
		service := mtslinktest.New(test, mtslinktest.Network{})
		service.Answer = func(writer http.ResponseWriter, request *http.Request) bool {
			if request.Method+" "+request.URL.Path != value.call {
				return false
			}
			writer.WriteHeader(value.answer.status)
			_, _ = io.WriteString(writer, value.answer.body)
			return true
		}
		session, err := Join(test.Context(), Config{Room: mtslinktest.Link, Secret: "one", HTTPClient: service.Client()})
		var failure *Failure
		if session != nil || !errors.As(err, &failure) || failure.Step != value.step || value.answer.status >= 300 && failure.Status != value.answer.status {
			test.Errorf("%s with %+v: %v", value.call, value.answer, err)
			continue
		}
		for _, private := range []string{"key-", "ticket-", "cookie-", "5001", "9002", "\x1b"} {
			if strings.Contains(err.Error(), private) {
				test.Errorf("%s: %q", value.call, err)
			}
		}
		if value.answer.status == 400 && !strings.HasSuffix(err.Error(), "JOIN failed with 400: SDP validation error:[31m broken") {
			test.Error(err)
		}
		eventually(test, value.call+": the conference stays", func() bool { return service.Conferences() == 0 })
	}
}

func TestOrderOfAnEntry(test *testing.T) {
	service := mtslinktest.New(test, mtslinktest.Network{})
	join(test, service, "one", Media{}).Close()
	eventually(test, "the page's last call is missing", func() bool { return len(service.Calls()) == 7 })
	calls := service.Calls()
	slices.Sort(calls[2:5])
	if want := []string{
		"GET gw.mts-link.ru/api/event/9002",
		"POST gw.mts-link.ru/api/eventsessions/80030004/guestlogin",
		"GET gw.mts-link.ru/api/eventsession/80030004/configuration",
		"GET gw.mts-link.ru/api/eventsessions/80030004/join-token",
		"POST gw.mts-link.ru/api/eventsessions/80030004/conferences",
		"POST sfu.mts-link.ru/rtc/room/80030004/join",
		"POST sfu.mts-link.ru/rtc/peer/5001/pin",
	}; !slices.Equal(calls, want) {
		test.Errorf("%q", calls)
	}
}

func TestSessionNeedsALinkAndASecret(test *testing.T) {
	for _, config := range []Config{{Room: "https://example.org", Secret: "one"}, {Room: mtslinktest.Link}} {
		if session, err := Join(test.Context(), config); session != nil || err != errSetup {
			test.Error(session, err)
		}
	}
}
