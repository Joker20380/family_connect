// Package mtslinktest imitates МТС Линк for tests: the calls that a guest makes
// before a meeting, and a media server that passes the video of every guest on
// to all others under the rules that others have measured. It never touches the
// real service.
package mtslinktest

import (
	"bytes"
	"context"
	"encoding/json"
	"fmt"
	"io"
	"net"
	"net/http"
	"net/http/httptest"
	"net/url"
	"slices"
	"strconv"
	"strings"
	"sync"
	"testing"
	"time"

	"github.com/pion/ice/v4"
	"github.com/pion/interceptor"
	"github.com/pion/interceptor/pkg/nack"
	"github.com/pion/logging"
	"github.com/pion/rtcp"
	"github.com/pion/rtp"
	"github.com/pion/rtp/codecs"
	"github.com/pion/webrtc/v4"
)

// Link leads to the only meeting of the service.
const Link = "https://my.mts-link.ru/j/7001/9002"

const session = "80030004"

// Service is the imitation. Its fields may be changed before anybody joins.
type Service struct {
	// Patience is how long the server waits for a repair of what a guest has
	// lost on the way to it. With nothing it does not ask for one.
	Patience time.Duration
	// Seen gets every RTP packet of the guests and every call of theirs.
	Seen func(packet *rtp.Packet)
	// Answer may answer a call instead of the service.
	Answer func(writer http.ResponseWriter, request *http.Request) bool

	test  testing.TB
	http  *httptest.Server
	udp   ice.UDPMux
	tcp   ice.TCPMux
	quiet logging.LoggerFactory

	mu     sync.Mutex
	last   int
	guests map[string]*guest // by the number of their login
	calls  []string
}

// guest is one login, and what it has got since then.
type guest struct {
	service    *Service
	user       string
	cookie     string
	ticket     string
	conference string
	key        string
	connection *webrtc.PeerConnection
	slots      []*slot
	camera     *camera
}

// slot is a video line of a guest, on which it sees another one.
type slot struct {
	track    *webrtc.TrackLocalStaticRTP
	shows    *camera
	waiting  bool // for a key frame
	sequence uint16
}

// camera is the video of a guest.
type camera struct {
	owner    *guest
	track    *webrtc.TrackRemote
	started  bool
	next     uint16
	early    map[uint16]*rtp.Packet // behind a gap
	gapSince time.Time
	broken   bool // something is lost, so nothing goes on before a key frame
	asked    time.Time
}

// New starts a service whose guests reach it through the network.
func New(test testing.TB, network Network) *Service {
	test.Helper()
	quiet := logging.NewDefaultLoggerFactory()
	quiet.Writer = io.Discard
	service := &Service{test: test, guests: map[string]*guest{}, quiet: quiet}
	address := ownAddress()
	socket, err := net.ListenPacket("udp4", net.JoinHostPort(address, "0"))
	if err != nil {
		test.Fatal(err)
	}
	listener, err := (&net.ListenConfig{Control: ordinarySegments}).Listen(context.Background(), "tcp4", net.JoinHostPort(address, "0"))
	if err != nil {
		test.Fatal(err)
	}
	datagrams := newDatagrams(socket, network)
	service.udp = ice.NewUDPMuxDefault(ice.UDPMuxParams{UDPConn: datagrams, Logger: quiet.NewLogger("udp")})
	service.tcp = ice.NewTCPMuxDefault(ice.TCPMuxParams{Listener: connections{listener, network}, Logger: quiet.NewLogger("tcp"), ReadBufferSize: 512, WriteBufferSize: 256 << 10})
	service.http = httptest.NewServer(http.HandlerFunc(service.serve))
	test.Cleanup(func() {
		service.http.Close()
		service.mu.Lock()
		guests := service.guests
		service.guests = map[string]*guest{}
		service.mu.Unlock()
		for _, guest := range guests {
			if guest.connection != nil {
				guest.connection.Close()
			}
		}
		service.udp.Close()
		service.tcp.Close()
		datagrams.Close()
	})
	return service
}

// ownAddress is one that a guest on this machine can reach from outside of the
// loopback, as it would the real server.
func ownAddress() string {
	addresses, _ := net.InterfaceAddrs()
	for _, address := range addresses {
		if network, ok := address.(*net.IPNet); ok && network.IP.To4() != nil && !network.IP.IsLoopback() {
			return network.IP.String()
		}
	}
	return "127.0.0.1"
}

// Client reaches the service under the names of the real one.
func (service *Service) Client() *http.Client {
	return &http.Client{Transport: redirected{service}, Timeout: 15 * time.Second}
}

type redirected struct{ service *Service }

func (client redirected) RoundTrip(request *http.Request) (*http.Response, error) {
	if request.URL.Scheme != "https" || request.URL.Host != "gw.mts-link.ru" && request.URL.Host != "sfu.mts-link.ru" {
		return nil, fmt.Errorf("a call to %s", request.URL.Host)
	}
	copied := request.Clone(request.Context())
	copied.Header.Set("X-Name", request.URL.Host)
	copied.URL.Scheme, copied.URL.Host, copied.Host = "http", strings.TrimPrefix(client.service.http.URL, "http://"), ""
	return http.DefaultTransport.RoundTrip(copied)
}

// Calls returns what the guests have called, in this order.
func (service *Service) Calls() []string {
	service.mu.Lock()
	defer service.mu.Unlock()
	return slices.Clone(service.calls)
}

// Conferences is the number of guests that the service believes to publish.
func (service *Service) Conferences() int {
	service.mu.Lock()
	defer service.mu.Unlock()
	count := 0
	for _, guest := range service.guests {
		if guest.conference != "" {
			count++
		}
	}
	return count
}

// Drop ends the connections of all guests, as a restart of the server does. Over
// UDP they hear nothing of it.
func (service *Service) Drop() {
	service.mu.Lock()
	defer service.mu.Unlock()
	for _, guest := range service.guests {
		if guest.connection != nil {
			go guest.connection.Close()
		}
	}
}

func (service *Service) number() string {
	service.last++
	return strconv.Itoa(5000 + service.last)
}

func (service *Service) serve(writer http.ResponseWriter, request *http.Request) {
	host, path := request.Header.Get("X-Name"), request.URL.Path
	body, _ := io.ReadAll(request.Body)
	request.Body = io.NopCloser(bytes.NewReader(body))
	service.mu.Lock()
	service.calls = append(service.calls, request.Method+" "+host+path)
	service.mu.Unlock()
	if service.Answer != nil && service.Answer(writer, request) {
		return
	}
	form, _ := url.ParseQuery(string(body))
	service.mu.Lock()
	defer service.mu.Unlock()
	reply := func(status int, answer any) {
		writer.Header().Set("Content-Type", "application/json")
		writer.WriteHeader(status)
		_ = json.NewEncoder(writer).Encode(answer)
	}
	if host == "sfu.mts-link.ru" {
		peer, pinned := strings.CutSuffix(strings.TrimPrefix(path, "/rtc/peer/"), "/pin")
		switch {
		case request.Method == http.MethodPost && path == "/rtc/room/"+session+"/join":
			answer, err := service.join(request.URL.Query(), string(body))
			if err != nil {
				http.Error(writer, err.Error(), http.StatusBadRequest)
				return
			}
			_, _ = io.WriteString(writer, answer)
		case request.Method == http.MethodPost && pinned && service.guests[peer] != nil:
			reply(http.StatusOK, map[string]any{})
		default:
			http.NotFound(writer, request)
		}
		return
	}
	var known *guest
	for _, guest := range service.guests {
		if cookie, err := request.Cookie("sessionId"); err == nil && cookie.Value == guest.cookie && request.Header.Get("Cookie") == "sessionId="+guest.cookie+"; route=a1" {
			known = guest
		}
	}
	switch call := request.Method + " " + path; {
	case call == "GET /api/event/9002":
		reply(http.StatusOK, map[string]any{"id": 9002, "eventSessions": []any{map[string]any{"id": 80030004}}})
	case call == "POST /api/eventsessions/"+session+"/guestlogin":
		if form.Get("nickname") == "" || !form.Has("name") || !form.Has("secondName") || !form.Has("phone") {
			reply(http.StatusBadRequest, map[string]any{"error": "ERROR_BAD_REQUEST"})
			return
		}
		user := service.number()
		known = &guest{service: service, user: user, cookie: "cookie-" + user}
		service.guests[user] = known
		http.SetCookie(writer, &http.Cookie{Name: "sessionId", Value: known.cookie, Domain: ".mts-link.ru", Path: "/"})
		http.SetCookie(writer, &http.Cookie{Name: "route", Value: "a1"})
		id, _ := strconv.Atoi(user)
		reply(http.StatusOK, map[string]any{"isAccepted": true, "user": map[string]any{}, "participation": map[string]any{"user": map[string]any{"id": id}}})
	case known == nil:
		reply(http.StatusUnauthorized, map[string]any{})
	case call == "GET /api/eventsession/"+session+"/configuration":
		reply(http.StatusOK, map[string]any{"rtcServer": "sfu.mts-link.ru"})
	case call == "POST /api/eventsessions/"+session+"/conferences" && form.Get("hasVideo") == "true":
		known.conference, known.key = service.number(), "key-"+known.user
		id, _ := strconv.Atoi(known.conference)
		reply(http.StatusCreated, map[string]any{"id": id, "privateKey": known.key})
	case call == "GET /api/eventsessions/"+session+"/join-token":
		known.ticket = "ticket-" + known.user
		reply(http.StatusOK, map[string]any{"data": map[string]any{"joinToken": known.ticket}})
	case call == "DELETE /api/conferences/"+known.conference:
		known.conference = ""
		writer.WriteHeader(http.StatusNoContent)
	default:
		reply(http.StatusNotFound, map[string]any{})
	}
}

// join answers an offer. The caller holds the lock.
func (service *Service) join(query url.Values, offer string) (string, error) {
	guest := service.guests[query.Get("userId")]
	if guest == nil || guest.connection != nil || guest.ticket == "" || query.Get("joinToken") != guest.ticket || guest.key == "" || query.Get("publishToken") != guest.key ||
		len(query.Get("did")) != 16 || len(query.Get("pid")) != 16 || query.Get("userName") == "" {
		return "", fmt.Errorf("access denied")
	}
	players, player := 0, ""
	for _, section := range strings.Split(offer, "\r\nm=")[1:] {
		if strings.HasPrefix(section, "audio ") && strings.Contains(section, "a=recvonly") {
			players++
			_, after, _ := strings.Cut(section, "a=mid:")
			player, _, _ = strings.Cut(after, "\r\n")
		}
	}
	switch {
	case players != 1:
		return "", fmt.Errorf("SDP validation error: exceeded maximal audio players value 1")
	case player != query.Get("originMid"):
		return "", fmt.Errorf("SDP validation error: no player %q", query.Get("originMid"))
	case strings.Contains(offer, "a=candidate") || !strings.Contains(offer, " VP9/90000"):
		return "", fmt.Errorf("SDP validation error: not the offer of a guest")
	}
	engine, registry, settings := &webrtc.MediaEngine{}, &interceptor.Registry{}, webrtc.SettingEngine{LoggerFactory: service.quiet}
	settings.SetLite(true)
	settings.SetICEMulticastDNSMode(ice.MulticastDNSModeDisabled)
	settings.SetICEUDPMux(service.udp)
	settings.SetICETCPMux(service.tcp)
	settings.SetIncludeLoopbackCandidate(true)
	settings.SetNetworkTypes([]webrtc.NetworkType{webrtc.NetworkTypeUDP4, webrtc.NetworkTypeTCP4})
	settings.SetICETimeouts(2*time.Second, 5*time.Second, time.Second)
	if err := engine.RegisterDefaultCodecs(); err != nil {
		return "", err
	}
	responder, err := nack.NewResponderInterceptor()
	if err != nil {
		return "", err
	}
	registry.Add(responder)
	if service.Patience > 0 {
		generator, err := nack.NewGeneratorInterceptor(nack.GeneratorInterval(20 * time.Millisecond))
		if err != nil {
			return "", err
		}
		registry.Add(generator)
	}
	if err := webrtc.ConfigureTWCCSender(engine, registry); err != nil {
		return "", err
	}
	api := webrtc.NewAPI(webrtc.WithMediaEngine(engine), webrtc.WithInterceptorRegistry(registry), webrtc.WithSettingEngine(settings))
	connection, err := api.NewPeerConnection(webrtc.Configuration{})
	if err != nil {
		return "", err
	}
	guest.connection = connection
	connection.OnTrack(func(track *webrtc.TrackRemote, _ *webrtc.RTPReceiver) { service.publish(guest, track) })
	connection.OnConnectionStateChange(func(state webrtc.PeerConnectionState) {
		switch state {
		case webrtc.PeerConnectionStateConnected:
			service.mu.Lock()
			for _, other := range service.guests {
				if other != guest && other.camera != nil {
					guest.watch(other.camera)
				}
			}
			service.mu.Unlock()
		case webrtc.PeerConnectionStateFailed, webrtc.PeerConnectionStateClosed:
			service.forget(guest)
		}
	})
	if err := connection.SetRemoteDescription(webrtc.SessionDescription{Type: webrtc.SDPTypeOffer, SDP: offer}); err != nil {
		return "", err
	}
	for _, transceiver := range connection.GetTransceivers() {
		if transceiver.Kind() != webrtc.RTPCodecTypeVideo || transceiver.Direction() != webrtc.RTPTransceiverDirectionSendonly {
			continue
		}
		track, err := webrtc.NewTrackLocalStaticRTP(webrtc.RTPCodecCapability{MimeType: webrtc.MimeTypeVP9, ClockRate: 90000, SDPFmtpLine: "profile-id=0"}, "slot"+strconv.Itoa(len(guest.slots)), "room")
		if err != nil {
			return "", err
		}
		sender, err := api.NewRTPSender(track, connection.SCTP().Transport())
		if err != nil {
			return "", err
		}
		if err := transceiver.SetSender(sender, track); err != nil {
			return "", err
		}
		go func() {
			for buffer := make([]byte, 1500); ; {
				if _, _, err := sender.Read(buffer); err != nil {
					return
				}
			}
		}()
		guest.slots = append(guest.slots, &slot{track: track})
	}
	answer, err := connection.CreateAnswer(nil)
	if err != nil {
		return "", err
	}
	gathered := webrtc.GatheringCompletePromise(connection)
	if err := connection.SetLocalDescription(answer); err != nil {
		return "", err
	}
	<-gathered
	return strings.Replace(connection.LocalDescription().SDP, "s=-", "s="+guest.user, 1), nil
}

func (service *Service) forget(guest *guest) {
	service.mu.Lock()
	defer service.mu.Unlock()
	go guest.connection.Close()
	guest.conference = "" // It was on the server and has left.
	delete(service.guests, guest.user)
	for _, other := range service.guests {
		for _, slot := range other.slots {
			if slot.shows != nil && slot.shows.owner == guest {
				slot.shows = nil
			}
		}
	}
}

// watch shows the camera to the guest if there is a line left for it.
func (guest *guest) watch(camera *camera) {
	for _, slot := range guest.slots {
		if slot.shows == camera {
			return
		}
	}
	for _, slot := range guest.slots {
		if slot.shows == nil {
			slot.shows, slot.waiting = camera, true
			return
		}
	}
}

// publish passes the video of a guest on until it ends.
func (service *Service) publish(owner *guest, track *webrtc.TrackRemote) {
	if track.Kind() != webrtc.RTPCodecTypeVideo {
		return
	}
	camera := &camera{owner: owner, track: track, early: map[uint16]*rtp.Packet{}}
	service.mu.Lock()
	owner.camera = camera
	for _, other := range service.guests {
		if other != owner && other.connection != nil {
			other.watch(camera)
		}
	}
	service.mu.Unlock()
	for {
		packet, _, err := track.ReadRTP()
		if err != nil {
			return
		}
		service.mu.Lock()
		if service.Seen != nil {
			service.Seen(packet)
		}
		camera.receive(packet, service.Patience)
		service.mu.Unlock()
	}
}

// receive puts the packets in order and gives up what is not repaired in time.
func (camera *camera) receive(packet *rtp.Packet, patience time.Duration) {
	if !camera.started {
		camera.started, camera.next = true, packet.SequenceNumber
	}
	if packet.SequenceNumber-camera.next >= 1<<15 {
		return
	}
	camera.early[packet.SequenceNumber] = packet
	for len(camera.early) > 0 {
		next := camera.early[camera.next]
		if next == nil {
			if camera.gapSince.IsZero() {
				camera.gapSince = time.Now()
			}
			if time.Since(camera.gapSince) < patience {
				return
			}
			camera.broken = true
			camera.next++
			continue
		}
		camera.gapSince = time.Time{}
		delete(camera.early, camera.next)
		camera.next++
		camera.forward(next)
	}
}

// forward passes a packet on to those who see the camera.
func (camera *camera) forward(packet *rtp.Packet) {
	start := startsPicture(packet)
	if start {
		camera.broken = false
	}
	wanted := camera.broken
	for _, watcher := range camera.owner.service.guests {
		for _, slot := range watcher.slots {
			if slot.shows != camera {
				continue
			}
			if slot.waiting = slot.waiting && !start; slot.waiting || camera.broken {
				wanted = wanted || slot.waiting
				continue
			}
			slot.sequence++
			copied := packet.Clone()
			copied.Header.Extension, copied.Header.Extensions = false, nil
			copied.SequenceNumber = slot.sequence
			_ = slot.track.WriteRTP(copied)
		}
	}
	if now := time.Now(); wanted && now.Sub(camera.asked) > 300*time.Millisecond {
		camera.asked = now
		_ = camera.owner.connection.WriteRTCP([]rtcp.Packet{&rtcp.PictureLossIndication{MediaSSRC: uint32(camera.track.SSRC())}})
	}
}

// startsPicture reports whether the server takes the packet for the first one of
// a key frame: it begins with a whole one, and the frame goes on in another.
func startsPicture(packet *rtp.Packet) bool {
	var descriptor codecs.VP9Packet
	data, err := descriptor.Unmarshal(packet.Payload)
	return err == nil && descriptor.B && !descriptor.E && len(data) > 45 && bytes.HasPrefix(data, []byte{0x82, 0x49, 0x83, 0x42})
}
