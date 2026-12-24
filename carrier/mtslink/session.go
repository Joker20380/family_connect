package mtslink

import (
	"context"
	"errors"
	"io"
	"net"
	"net/http"
	"net/netip"
	"strings"
	"sync"
	"sync/atomic"
	"time"

	"github.com/Joker20380/family_connect/carrier/underlay"
	"github.com/Joker20380/family_connect/carrier/veil"
	"github.com/pion/ice/v4"
	"github.com/pion/interceptor"
	"github.com/pion/interceptor/pkg/nack"
	"github.com/pion/logging"
	"github.com/pion/rtcp"
	"github.com/pion/rtp"
	"github.com/pion/rtp/codecs"
	"github.com/pion/webrtc/v4"
)

const (
	joinTime = 45 * time.Second
	callTime = 15 * time.Second // of one step
	// silence is how long nothing at all may come from the media server, which
	// answers the session every second. Over UDP nothing else tells that it is
	// gone. The streams above wait for twenty seconds, so there is time left to
	// come back.
	silence = 8 * time.Second
	// slots is how many videos of others the server shows a guest at most.
	slots = 9
	// packetQueue is how many packets wait for the reader. A reader that is
	// further behind loses them like any other packet.
	packetQueue = 1024
)

var (
	ErrClosed  = errors.New("mtslink: session closed")
	ErrTooLong = errors.New("mtslink: no packet for a session")

	errSetup = errors.New("mtslink: a session needs a link and a secret")
	errRoute = errors.New("no way to the media")
	errEnded = errors.New("mtslink: the connection to the meeting has ended")
)

// Media tells how a session uses the meeting. What suits the service best can
// only be measured, so all of it is a choice.
type Media struct {
	// Stream takes the media through one TCP connection. Some networks let UDP
	// to the service starve for many seconds, and TCP not.
	Stream bool
	// Alone gives every packet a frame of its own. Frames of one RTP packet cost
	// less, but the service does not take them for key frames, and passes on
	// nothing after a loss before it has asked for one.
	Alone bool
	// Repair asks the service again for packets lost on the way from it.
	Repair bool
}

// Config tells a session where to go and how.
type Config struct {
	Room   string // the link of the meeting
	Secret string // what both ends know and the service does not
	// Others is the secret of the guests that this one hears, if it is not its
	// own. Many devices can share a meeting with one gateway that way, and each
	// hears nobody but the gateway.
	Others string
	Media  Media
	// Underlay opens the sockets past the VPN. It may be nothing on a server.
	Underlay   *underlay.Network
	HTTPClient *http.Client // instead of one of its own
}

// Stats counts what is not as it should be.
type Stats struct {
	Requests uint64 // times the service asked for a key frame
	Foreign  uint64 // RTP packets that somebody else has made
	Dropped  uint64 // packets that the reader or the network did not take in time
}

// Session is one guest of a meeting. It carries single packets, which may be
// lost, repeated or late, to all other guests that know the secret.
type Session struct {
	media      Media
	others     *veil.Veil // opens what they send
	video      *video
	stream     *stream // unless the media travel over UDP
	connection *webrtc.PeerConnection
	arrived    chan []byte
	requests   chan struct{}

	ctx    context.Context
	cancel context.CancelCauseFunc
	done   chan struct{}

	asked, foreign, dropped atomic.Uint64
}

// Join enters the meeting. It returns once the server passes the media on;
// ctx limits only the time until then.
func Join(ctx context.Context, config Config) (*Session, error) {
	room, known := ParseRoom(config.Room)
	if !known {
		return nil, errSetup
	}
	own, err := veil.New(config.Secret, room.String())
	if err != nil {
		return nil, errSetup
	}
	others := own
	if config.Others != "" {
		if others, err = veil.New(config.Others, room.String()); err != nil {
			return nil, errSetup
		}
	}
	session := &Session{media: config.Media, others: others, arrived: make(chan []byte, packetQueue), requests: make(chan struct{}, 1), done: make(chan struct{})}
	session.ctx, session.cancel = context.WithCancelCause(context.Background())
	if config.Media.Stream {
		session.stream = newStream(func(error) { session.cancel(errEnded) })
	}
	player, err := session.prepare(own, config.Underlay)
	if err != nil {
		session.cancel(err)
		session.end()
		return nil, err
	}
	go session.end()
	ctx, cancel := context.WithTimeout(ctx, joinTime)
	defer cancel()
	if err := session.join(ctx, config, room, player); err != nil {
		session.Close()
		return nil, err
	}
	go session.keep()
	return session, nil
}

// end takes the session down once it is over.
func (session *Session) end() {
	<-session.ctx.Done()
	if session.connection != nil {
		session.connection.Close()
	}
	if session.stream != nil {
		session.stream.Close()
	}
	close(session.done)
}

// prepare lays out the media as the page of the service does, less what a
// session has no use for. It returns the line for the sound of the meeting, of
// which the server wants exactly one.
func (session *Session) prepare(own *veil.Veil, network *underlay.Network) (*webrtc.RTPTransceiver, error) {
	settings, err := session.settings(network)
	if err != nil {
		return nil, err
	}
	engine, registry := &webrtc.MediaEngine{}, &interceptor.Registry{}
	picture := webrtc.RTPCodecCapability{MimeType: webrtc.MimeTypeVP9, ClockRate: 90000, SDPFmtpLine: "profile-id=0",
		RTCPFeedback: []webrtc.RTCPFeedback{{Type: "goog-remb"}, {Type: "ccm", Parameter: "fir"}, {Type: "nack"}, {Type: "nack", Parameter: "pli"}}}
	sound := webrtc.RTPCodecCapability{MimeType: webrtc.MimeTypeOpus, ClockRate: 48000, Channels: 2, SDPFmtpLine: "minptime=10;useinbandfec=1"}
	err = errors.Join(
		engine.RegisterCodec(webrtc.RTPCodecParameters{RTPCodecCapability: picture, PayloadType: 98}, webrtc.RTPCodecTypeVideo),
		engine.RegisterCodec(webrtc.RTPCodecParameters{RTPCodecCapability: webrtc.RTPCodecCapability{MimeType: webrtc.MimeTypeRTX, ClockRate: 90000, SDPFmtpLine: "apt=98"}, PayloadType: 99}, webrtc.RTPCodecTypeVideo),
		engine.RegisterCodec(webrtc.RTPCodecParameters{RTPCodecCapability: sound, PayloadType: 111}, webrtc.RTPCodecTypeAudio),
		session.media.register(engine, registry))
	if err != nil {
		return nil, err
	}
	connection, err := webrtc.NewAPI(webrtc.WithSettingEngine(settings), webrtc.WithMediaEngine(engine), webrtc.WithInterceptorRegistry(registry)).NewPeerConnection(webrtc.Configuration{})
	if err != nil {
		return nil, err
	}
	session.connection = connection
	if session.video, err = newVideo(picture, own, session.media.Alone); err != nil {
		return nil, err
	}
	silence, err := webrtc.NewTrackLocalStaticRTP(sound, hexadecimal(16), hexadecimal(16))
	if err != nil {
		return nil, err
	}
	sending := webrtc.RTPTransceiverInit{Direction: webrtc.RTPTransceiverDirectionSendonly}
	watching := webrtc.RTPTransceiverInit{Direction: webrtc.RTPTransceiverDirectionRecvonly}
	camera, err := connection.AddTransceiverFromTrack(session.video, sending)
	if err != nil {
		return nil, err
	}
	if _, err := connection.AddTransceiverFromTrack(silence); err != nil {
		return nil, err
	}
	player, err := connection.AddTransceiverFromKind(webrtc.RTPCodecTypeAudio, watching)
	if err != nil {
		return nil, err
	}
	for range slots {
		if _, err := connection.AddTransceiverFromKind(webrtc.RTPCodecTypeVideo, watching); err != nil {
			return nil, err
		}
	}
	connection.OnTrack(func(track *webrtc.TrackRemote, _ *webrtc.RTPReceiver) { session.read(track) })
	go session.listen(camera.Sender())
	return player, nil
}

func (media Media) register(engine *webrtc.MediaEngine, registry *interceptor.Registry) error {
	responder, err := nack.NewResponderInterceptor()
	if err != nil {
		return err
	}
	registry.Add(responder)
	if media.Repair {
		generator, err := nack.NewGeneratorInterceptor()
		if err != nil {
			return err
		}
		registry.Add(generator)
	}
	return errors.Join(webrtc.ConfigureRTCPReports(registry), webrtc.ConfigureSimulcastExtensionHeaders(engine), webrtc.ConfigureTWCCSender(engine, registry))
}

func (session *Session) settings(network *underlay.Network) (webrtc.SettingEngine, error) {
	settings := webrtc.SettingEngine{}
	settings.SetICETimeouts(silence/2, silence/2, time.Second) // The first two add up.
	settings.SetICEMulticastDNSMode(ice.MulticastDNSModeDisabled)
	settings.SetNetworkTypes([]webrtc.NetworkType{webrtc.NetworkTypeUDP4})
	logger := logging.NewDefaultLoggerFactory()
	logger.Writer = io.Discard
	settings.LoggerFactory = logger
	if network != nil {
		settings.SetNet(network.During(session.ctx))
	}
	if session.stream != nil {
		settings.SetICEUDPMux(session.stream)
	} else if network != nil {
		route, err := network.RouteIPv4()
		if err != nil {
			return settings, &Failure{Step: stepMedia, cause: err}
		}
		settings.SetIPFilter(route.Equal)
	}
	return settings, nil
}

// client calls the service over the same sockets as the media, and follows it
// nowhere else.
func (config Config) client(dial func(context.Context, string, string) (net.Conn, error)) *http.Client {
	client := http.Client{Timeout: callTime, Transport: &http.Transport{DialContext: dial, ForceAttemptHTTP2: true, IdleConnTimeout: callTime}}
	if config.HTTPClient != nil {
		client = *config.HTTPClient
	}
	client.CheckRedirect = func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse }
	return &client
}

// join goes through the steps of an entry and waits for the media.
func (session *Session) join(ctx context.Context, config Config, room Room, player *webrtc.RTPTransceiver) (err error) {
	dial := (&net.Dialer{Timeout: callTime}).DialContext
	if config.Underlay != nil {
		dial = config.Underlay.DialContext
	}
	connected := make(chan struct{})
	var once sync.Once
	session.connection.OnConnectionStateChange(func(state webrtc.PeerConnectionState) {
		switch state {
		case webrtc.PeerConnectionStateConnected:
			once.Do(func() { close(connected) })
		case webrtc.PeerConnectionStateFailed, webrtc.PeerConnectionStateClosed:
			session.cancel(errEnded)
		}
	})
	guest, err := enter(ctx, config.client(dial), room)
	if err != nil {
		return err
	}
	defer func() {
		if err != nil {
			guest.leave()
		}
	}()
	// The offer goes out before any way to this end is known. The server learns
	// it from the first packet, and the service nothing about the device.
	offer, err := session.connection.CreateOffer(nil)
	if err != nil {
		return &Failure{Step: stepJoin, cause: err}
	}
	if err := session.connection.SetLocalDescription(offer); err != nil {
		return &Failure{Step: stepJoin, cause: err}
	}
	answer, err := guest.join(ctx, offer.SDP, player.Mid())
	if err != nil {
		return err
	}
	answer, server := route(answer, session.stream != nil)
	if server == nil {
		return &Failure{Step: stepMedia, cause: errRoute}
	}
	if session.stream != nil {
		if err := session.stream.dial(ctx, dial, server); err != nil {
			return &Failure{Step: stepMedia, cause: err}
		}
	}
	if err := session.connection.SetRemoteDescription(webrtc.SessionDescription{Type: webrtc.SDPTypeAnswer, SDP: answer}); err != nil {
		return &Failure{Step: stepMedia, cause: errAnswer}
	}
	select {
	case <-connected:
	case <-session.ctx.Done():
		return &Failure{Step: stepMedia, cause: errEnded}
	case <-ctx.Done():
		return &Failure{Step: stepMedia, cause: context.Cause(ctx)}
	}
	guest.settle()
	return nil
}

// route leaves the ways in the answer that the session can go, and returns the
// first. The server offers each over UDP and over TCP. A stream takes only one,
// which the library shall believe to be UDP.
func route(answer string, stream bool) (string, *net.UDPAddr) {
	var first *net.UDPAddr
	var kept strings.Builder
	for line := range strings.Lines(answer) {
		line = strings.TrimRight(line, "\r\n")
		if fields := strings.Fields(line); strings.HasPrefix(line, "a=candidate:") {
			if len(fields) < 8 {
				continue
			}
			address, err := netip.ParseAddrPort(fields[4] + ":" + fields[5])
			if err != nil || !address.Addr().Is4() {
				continue
			}
			if stream {
				if !strings.EqualFold(fields[2], "tcp") || !strings.Contains(line, "tcptype passive") || first != nil && first.AddrPort() != address {
					continue
				}
				fields[2] = "udp"
				line = strings.Join(fields[:8], " ")
			} else if !strings.EqualFold(fields[2], "udp") {
				continue
			}
			if first == nil {
				first = net.UDPAddrFromAddrPort(address)
			}
		}
		kept.WriteString(line + "\r\n")
	}
	return kept.String(), first
}

// listen hears what the server says about the video.
func (session *Session) listen(sender *webrtc.RTPSender) {
	buffer := make([]byte, 1500)
	for {
		count, _, err := sender.Read(buffer)
		if err != nil {
			return
		}
		reports, err := rtcp.Unmarshal(buffer[:count])
		if err != nil {
			continue
		}
		for _, report := range reports {
			switch report.(type) {
			case *rtcp.PictureLossIndication, *rtcp.FullIntraRequest:
				session.asked.Add(1)
				select {
				case session.requests <- struct{}{}:
				default:
				}
			}
		}
	}
}

// keep shows the server the key frames that it asks for, and one now and then
// without a request, so that it takes the guest for present.
func (session *Session) keep() {
	timer := time.NewTimer(0)
	defer timer.Stop()
	for requested := false; ; {
		select {
		case <-session.ctx.Done():
			return
		case <-session.requests:
			requested = true
		case <-timer.C:
		}
		shown, due, err := session.video.show(requested, time.Now())
		if err != nil {
			session.cancel(errEnded)
			return
		}
		requested = requested && !shown
		timer.Reset(time.Until(due))
	}
}

// read takes the packets out of what one line of the meeting shows. Their order
// does not matter, so none waits for another.
func (session *Session) read(track *webrtc.TrackRemote) {
	buffer := make([]byte, 1500)
	var packet rtp.Packet
	var descriptor codecs.VP9Packet
	for {
		// All of it has to be read, or the server believes that it was lost.
		count, _, err := track.Read(buffer)
		if err != nil {
			return
		}
		if track.Kind() != webrtc.RTPCodecTypeVideo || packet.Unmarshal(buffer[:count]) != nil || len(packet.Payload) == 0 {
			continue
		}
		content, ours := unpack(session.others, &descriptor, packet.Payload)
		if !ours {
			session.foreign.Add(1)
		}
		if content == nil {
			continue
		}
		select {
		case session.arrived <- content:
		default:
			session.dropped.Add(1)
		}
	}
}

// Lanes is one: a session is one video, and has the methods that a
// packetstream wants of its link.
func (session *Session) Lanes() int { return 1 }

// Send publishes a packet at once.
func (session *Session) Send(_ int, packet []byte, more bool) error {
	if session.ctx.Err() != nil {
		return context.Cause(session.ctx)
	}
	if len(packet) == 0 || len(packet) > MaxPacket {
		return ErrTooLong
	}
	if err := session.video.send(packet, more); err != nil {
		session.cancel(errEnded)
		return errEnded
	}
	return nil
}

// Recv returns a packet of another end in the order of arrival. It belongs to
// the caller.
func (session *Session) Recv(ctx context.Context) ([]byte, error) {
	select {
	case <-session.ctx.Done():
		return nil, context.Cause(session.ctx)
	default:
	}
	select {
	case packet := <-session.arrived:
		return packet, nil
	case <-ctx.Done():
		return nil, ctx.Err()
	case <-session.ctx.Done():
		return nil, context.Cause(session.ctx)
	}
}

func (session *Session) Stats() Stats {
	stats := Stats{Requests: session.asked.Load(), Foreign: session.foreign.Load(), Dropped: session.dropped.Load()}
	if session.stream != nil {
		stats.Dropped += session.stream.dropped.Load()
	}
	return stats
}

// Close leaves the meeting.
func (session *Session) Close() error {
	session.cancel(ErrClosed)
	<-session.done
	return nil
}
