package telemost

import (
	"context"
	"crypto/rand"
	"encoding/binary"
	"errors"
	"fmt"
	"io"
	"math/bits"
	"net"
	"net/http"
	"sync"
	"sync/atomic"
	"time"

	"github.com/Joker20380/family_connect/carrier/localwrite"
	"github.com/Joker20380/family_connect/carrier/sessiontrace"
	"github.com/Joker20380/family_connect/carrier/underlay"
	"github.com/Joker20380/family_connect/carrier/veil"
	"github.com/gorilla/websocket"
	"github.com/pion/interceptor"
	"github.com/pion/logging"
	"github.com/pion/webrtc/v4"
)

// guestName is what every participant is called. A room shows the service
// nothing about who meets in it.
const guestName = "Гость"

const (
	defaultSTUNURL = "stun:stun.rtc.yandex.net:3478"

	wsReadTimeout          = 60 * time.Second
	wsWriteTimeout         = 15 * time.Second
	wsHandshakeTimeout     = 15 * time.Second
	wsReadLimit            = 8 << 20
	iceDisconnectedTimeout = 5 * time.Second
	iceFailedTimeout       = 25 * time.Second
	iceKeepaliveInterval   = 2 * time.Second

	// vp8SendInterval paces consecutive data frames so the SFU is not
	// overwhelmed by back-to-back writes.
	vp8SendInterval = 2 * time.Millisecond
	// vp8KeepaliveInterval injects a decodable VP8 keyframe on a steady
	// cadence so the SFU decoder never times out and stops forwarding.
	vp8KeepaliveInterval = 2 * time.Second
	// vp8KeyframeLatest bounds how long steady data may postpone that keyframe.
	// It stays below the 20 s a reliable message may wait for its delivery.
	vp8KeyframeLatest = 10 * time.Second
	// vp8KeyframeSpacing separates a requested keyframe from the previous one.
	vp8KeyframeSpacing = 300 * time.Millisecond
	// The SFU sends at least vp8DrainRate bytes per second to the subscriber
	// and holds nothing longer than vp8DrainLimit after the last frame.
	vp8DrainRate  = 300_000 / 8
	vp8DrainLimit = 500 * time.Millisecond
	// vp8FrameDuration is the nominal duration reported for each VP8 sample.
	vp8FrameDuration = 33 * time.Millisecond

	// dcBufferedHighWaterMark pauses the data-channel writer when the buffered
	// amount crosses this threshold, providing simple backpressure.
	dcBufferedHighWaterMark = 1 << 20

	sendQueueSize    = 256
	receiveQueueSize = 64
)

// VideoSlots is how many other participants a session asks the service to show
// it, and so the most that it can ever hear at once.
const VideoSlots = 8

// Mode selects the carrier transport.
type Mode int

const (
	// ModeVP8 carries bytes as VP8 video frames (primary Telemost path).
	ModeVP8 Mode = iota
	// ModeDataChannel carries bytes over a native data channel.
	ModeDataChannel
	// ModePackets carries single packets of at most MaxPacket bytes, each in a
	// video frame of its own. They may be lost, repeated or late. See Packets.
	ModePackets
)

// String returns a stable, machine-readable mode name.
func (m Mode) String() string {
	switch m {
	case ModeVP8:
		return "vp8"
	case ModeDataChannel:
		return "datachannel"
	case ModePackets:
		return "packets"
	default:
		return "unknown"
	}
}

// Config configures a Telemost carrier session.
type Config struct {
	Trace       *sessiontrace.Recorder
	RoomURL     string
	DisplayName string // empty means guestName
	Mode        Mode
	HTTPClient  *http.Client
	Underlay    *underlay.Network
	// Secret is what both ends of the room know and the service does not. With
	// it everything the session carries is sealed, and what is not is refused.
	Secret string
	// Bilingual also takes the open format of versions without the veil and
	// sends it when asked, for rooms where both kinds of versions meet.
	Bilingual bool
	// Packets is how ModePackets uses the video. That mode needs a Secret.
	Packets PacketMedia
	// Timeouts, zero means default.
	ConnectTimeout time.Duration
	MaxVideoTracks int
}

// Stats is a point-in-time snapshot of carrier metrics.
type Stats struct {
	Delivery          *sessiontrace.Delivery
	SendQueueDepth    int
	ReceiveQueueDepth int
	Mode              string
	SetupMs           int64
	BytesSent         uint64
	BytesReceived     uint64
	MessagesSent      uint64
	MessagesRecv      uint64
	ReconnectCount    uint32
	Disconnects       uint32
	SubscriberState   string
	PublisherState    string
	Evidence          []Evidence
	EvidenceDropped   uint64
	Media             MediaStats
	ApplicationPongs  uint64
	ApplicationPings  uint64
	SignalingACKs     uint64
	HeardAt           time.Time // when the last whole message of others arrived
}

// Session owns one Telemost conference join and one carrier direction.
// It is not safe for concurrent Send; callers must serialise sends or use the
// isolated IPC process which already does.
type Session struct {
	cfg      Config
	mode     Mode
	senderID uint32

	auth *Auth

	peerID      string
	roomID      string
	credentials string
	wsURL       string

	// atomic generation handles for the two peer connections and data channel.
	pcSub         atomic.Pointer[webrtc.PeerConnection]
	pcPub         atomic.Pointer[webrtc.PeerConnection]
	dc            atomic.Pointer[webrtc.DataChannel]
	track         *webrtc.TrackLocalStaticSample
	packets       *packetVideo // instead of track in ModePackets
	ctx           context.Context
	cancel        context.CancelFunc
	initMu        sync.Mutex
	workersMu     sync.Mutex
	started       atomic.Bool
	cleanupOnce   sync.Once
	cleanupDone   chan struct{}
	connectedOnce sync.Once
	errMu         sync.Mutex
	recvQueue     chan receiveMessage
	arrived       chan []byte // instead of recvQueue in ModePackets
	overrun       atomic.Uint64
	slotsKey      atomic.Uint32
	disconnects   atomic.Uint32
	pendingICE    map[string][]webrtc.ICECandidateInit

	wsMu sync.Mutex
	ws   *websocket.Conn

	msgID       atomic.Uint32
	rtpWrites   atomic.Uint64
	rxTracks    atomic.Uint32
	subSequence atomic.Uint32
	reassembler *reassembler
	veil        *veil.Veil
	older       *reassembler // messages in the open format, if both are taken
	newcomers   newcomers

	sendQueue        chan outboundFrame
	keyframeRequests chan struct{}
	closeCh          chan struct{}
	closeOnce        sync.Once
	closed           atomic.Bool

	subReady   atomic.Bool
	pubReady   atomic.Bool
	connected  chan struct{}
	connectErr error

	reconnects    atomic.Uint32
	videoTracks   atomic.Int32
	refusedTracks atomic.Uint32

	statsMu          sync.Mutex
	bytesSent        uint64
	bytesRecv        uint64
	msgsSent         uint64
	msgsRecv         uint64
	heardAt          time.Time
	setupStarted     time.Time
	setupDone        time.Time
	evidence         []Evidence
	evidenceDropped  uint64
	mediaStats       MediaStats
	liveTracks       uint64 // one bit for each track, modulo 64, that carried video
	queued           *sessiontrace.Fragment
	written          *sessiontrace.Fragment
	applicationPongs uint64
	applicationPings uint64
	signalingACKs    uint64

	wg sync.WaitGroup
}

func NewOwned(ctx context.Context, cfg Config) (*Session, error) {
	if err := ctx.Err(); err != nil {
		return nil, err
	}
	return New(context.WithoutCancel(ctx), cfg)
}

// New creates an unconnected Session.
func New(ctx context.Context, cfg Config) (*Session, error) {
	if cfg.Trace == nil {
		cfg.Trace = sessiontrace.From(ctx)
	}
	if cfg.Underlay != nil {
		cfg.HTTPClient = cfg.Underlay.HTTPClient()
	}
	if cfg.MaxVideoTracks < 0 || cfg.MaxVideoTracks > VideoSlots {
		return nil, errors.New("telemost: invalid track limit")
	}
	if !validRoom(cfg.RoomURL) {
		return nil, errors.New("telemost: invalid room URL")
	}
	if cfg.Mode != ModeVP8 && cfg.Mode != ModeDataChannel && cfg.Mode != ModePackets {
		return nil, errors.New("telemost: unsupported mode")
	}
	if cfg.Mode == ModePackets && (cfg.Secret == "" || cfg.Bilingual || !cfg.Packets.valid()) {
		return nil, errors.New("telemost: invalid packet mode")
	}
	if cfg.ConnectTimeout <= 0 {
		cfg.ConnectTimeout = 60 * time.Second
	}
	if cfg.DisplayName == "" {
		cfg.DisplayName = guestName
	}
	var cover *veil.Veil
	if cfg.Secret != "" {
		var err error
		if cover, err = veil.New(cfg.Secret, cfg.RoomURL); err != nil {
			return nil, errors.New("telemost: invalid room secret")
		}
	}
	s := &Session{
		veil:             cover,
		cfg:              cfg,
		mode:             cfg.Mode,
		senderID:         randomUint32(),
		auth:             NewAuth(cfg.HTTPClient),
		sendQueue:        make(chan outboundFrame, sendQueueSize),
		keyframeRequests: make(chan struct{}, 1),
		closeCh:          make(chan struct{}),
		connected:        make(chan struct{}),
		setupStarted:     time.Now(),
	}
	s.msgID.Store(randomUint32())
	s.subSequence.Store(1)
	s.ctx, s.cancel = context.WithCancel(ctx)
	s.cleanupDone = make(chan struct{})
	s.recvQueue = make(chan receiveMessage, receiveQueueSize)
	if cfg.Mode == ModePackets {
		s.arrived = make(chan []byte, packetQueue)
	}
	s.pendingICE = make(map[string][]webrtc.ICECandidateInit)
	s.reassembler = newReassembler(s.senderID, s.deliver)
	s.reassembler.trace, s.reassembler.onSender = cfg.Trace, s.newcomers.heard
	if cover != nil && cfg.Bilingual {
		s.older = newReassembler(s.senderID, s.deliverOpen)
		s.older.trace, s.older.onSender = cfg.Trace, s.newcomers.heard
	}
	s.configureReceiveObservation()
	go func() {
		<-s.ctx.Done()
		source := "PARENT_CANCELLED"
		if errors.Is(context.Cause(s.ctx), context.DeadlineExceeded) {
			source = "PARENT_DEADLINE"
		}
		_ = s.closeFrom(source)
	}()
	return s, nil
}

func (s *Session) deliver(payload []byte) {
	s.deliverObserved(payload, sessiontrace.Boundary{})
}

func (s *Session) deliverObserved(payload []byte, point sessiontrace.Boundary) {
	s.enqueue(packReceive(payload, point, s.veil == nil))
}

func (s *Session) deliverOpen(payload []byte) {
	s.enqueue(packReceive(payload, sessiontrace.Boundary{}, true))
}

func (s *Session) enqueue(message receiveMessage) {
	s.statsMu.Lock()
	s.bytesRecv += uint64(len(message.payload))
	s.msgsRecv++
	s.heardAt = time.Now()
	s.statsMu.Unlock()
	select {
	case s.recvQueue <- message:
	case <-s.closeCh:
	default:
		s.signalClosedAt(errors.New("telemost: receive queue full"), "RECEIVE_QUEUE_FULL")
	}
}

func (s *Session) Recv(ctx context.Context) ([]byte, error) {
	payload, _, err := s.RecvAs(ctx)
	return payload, err
}

// RecvAs also tells whether the message came in the open format.
func (s *Session) RecvAs(ctx context.Context) (payload []byte, open bool, err error) {
	if s.mode == ModePackets {
		return nil, false, errNoMessages
	}
	select {
	case <-s.closeCh:
		return nil, false, s.failure()
	default:
	}
	select {
	case message := <-s.recvQueue:
		return unpackReceive(ctx, message), message.open, nil
	case <-ctx.Done():
		return nil, false, ctx.Err()
	case <-s.closeCh:
		return nil, false, s.failure()
	}
}

// Bilingual reports whether the session speaks the sealed and the open format.
func (s *Session) Bilingual() bool { return s.older != nil }

// Connect performs the join and blocks until the carrier is ready, ctx is
// cancelled, or the connect deadline expires.
func (s *Session) Connect(ctx context.Context) (connectError error) {
	s.cfg.Trace.Add("CARRIER", "STARTED", "NONE")
	stage, reason := "GATEWAY_JOIN", "RECOVERY_JOIN_FAILED"
	if !s.started.CompareAndSwap(false, true) {
		return errors.New("telemost: connect already attempted")
	}
	s.initMu.Lock()
	connectionStep := "HTTP_CONNECT"
	defer func() {
		s.initMu.Unlock()
		if connectError != nil {
			var classified *ConnectionFailure
			if !errors.As(connectError, &classified) {
				connectError = connectionFailure(connectionStep, "CARRIER_ERROR", 0, connectError)
			}
			if ctx.Err() != context.Canceled {
				s.cfg.Trace.Add(stage, "FAILED", reason)
			}
			_ = s.Close()
		}
	}()
	if s.closed.Load() {
		return ErrClosed
	}
	connCtx, cancel := context.WithTimeout(ctx, s.cfg.ConnectTimeout)
	defer cancel()
	stopCancel := context.AfterFunc(s.ctx, cancel)
	defer stopCancel()

	info, err := s.auth.FetchConnection(connCtx, s.cfg.RoomURL, s.cfg.DisplayName)
	if err != nil {
		return err
	}
	s.recordEvidence(Evidence{Stage: "ROOM_RESOLVED"})
	s.peerID = info.PeerID
	s.roomID = info.RoomID
	s.credentials = info.Credentials
	s.wsURL = info.ClientConfig.MediaServerURL
	connectionStep = "PEER_SETUP"

	if err := s.setupPeerConnections(webrtc.Configuration{
		ICEServers:   []webrtc.ICEServer{{URLs: []string{defaultSTUNURL}}},
		SDPSemantics: webrtc.SDPSemanticsUnifiedPlan,
	}); err != nil {
		return err
	}

	connectionStep = "TRANSPORT_SETUP"
	if err := s.setupTransport(); err != nil {
		return err
	}
	connectionStep = "SIGNAL_CONNECT"
	if err := s.dialWebSocket(connCtx); err != nil {
		return err
	}
	s.recordEvidence(Evidence{Stage: "SIGNALING_CONNECTED"})
	s.setupICEHandlers()

	s.startWorker(s.signalingLoop)
	s.startWorker(s.writerLoop)
	if s.mode == ModePackets && s.cfg.Packets.Refresh > 0 {
		s.startWorker(s.refreshSlots)
	}
	s.startWorker(s.heartbeatLoop)
	s.startWorker(func() {
		ticker := time.NewTicker(time.Second)
		defer ticker.Stop()
		for {
			select {
			case <-s.closeCh:
				return
			case <-ticker.C:
				s.reassembler.prune()
				if s.older != nil {
					s.older.prune()
				}
			}
		}
	})

	connectionStep = "SIGNAL_HELLO"
	if err := s.sendHello(); err != nil {
		return err
	}
	stage, reason = "CARRIER", "RECOVERY_CARRIER_FAILED"
	connectionStep = "MEDIA_READY"

	select {
	case <-s.connected:
		if s.closed.Load() {
			return s.failure()
		}
		s.statsMu.Lock()
		s.setupDone = time.Now()
		s.statsMu.Unlock()
		return nil
	case <-connCtx.Done():
		if connCtx.Err() == context.DeadlineExceeded {
			return connectionFailure(connectionStep, "DEADLINE", 0, connCtx.Err())
		}
		return connCtx.Err()
	case <-s.closeCh:
		return s.failure()
	}
}

// Send delivers one application message to the remote peer.
func (s *Session) Send(payload []byte) error {
	ctx, cancel := context.WithTimeout(s.ctx, 10*time.Second)
	defer cancel()
	return s.SendContext(ctx, payload)
}

func (s *Session) SendContext(ctx context.Context, payload []byte) error {
	return s.SendAs(ctx, payload, false)
}

// SendAs delivers one message, open for an end without the veil. A session
// without a secret knows the open format only, any other refuses to use it.
func (s *Session) SendAs(ctx context.Context, payload []byte, open bool) error {
	if s.mode == ModePackets {
		return errNoMessages
	}
	if open && s.veil != nil && s.older == nil {
		return errors.New("telemost: open message in a veiled room")
	}
	if s.closed.Load() {
		return ErrClosed
	}
	if err := ctx.Err(); err != nil {
		return err
	}
	if len(payload) > MaxMessageSize {
		return ErrMessageTooLarge
	}
	if !s.established() && (!s.subReady.Load() || !s.pubReady.Load()) || (s.mode == ModeDataChannel && s.dcOpen() == nil) {
		return errNotReady
	}
	msgID := s.msgID.Add(1)
	frames, err := encodeFragments(s.senderID, msgID, payload)
	if err != nil {
		return err
	}
	local, err := localwrite.Register(ctx, len(frames))
	if err != nil {
		return err
	}
	for _, frag := range frames {
		out := frag
		if s.mode == ModeVP8 {
			out = encodeVP8DataFrame(frag)
		}
		point := fragmentBoundary(frag)
		point.CaptureACK(ctx)
		attempt := sessiontrace.AttemptFrom(ctx)
		if attempt.AttemptKnown {
			point.DataKnown, point.DataSequence, point.AttemptKnown, point.Attempt = attempt.DataKnown, attempt.DataSequence, true, attempt.Attempt
		}
		point.Stage, point.Direction, point.Result = "carrier_queued", "tx", "ok"
		select {
		case s.sendQueue <- outboundFrame{data: out, point: point, local: local, open: open}:
			s.cfg.Trace.Boundary(point)
			s.statsMu.Lock()
			s.queued = advanceFragment(s.queued, frag)
			s.statsMu.Unlock()
		case <-ctx.Done():
			return ctx.Err()
		case <-s.closeCh:
			return ErrClosed
		}
	}
	s.statsMu.Lock()
	s.bytesSent += uint64(len(payload))
	s.msgsSent++
	s.statsMu.Unlock()
	return nil
}

// Stats returns a metrics snapshot.
func (s *Session) Stats() Stats {
	s.statsMu.Lock()
	bs, br, ms, mr := s.bytesSent, s.bytesRecv, s.msgsSent, s.msgsRecv
	setupDone, heardAt := s.setupDone, s.heardAt
	evidence := append([]Evidence(nil), s.evidence...)
	for index := range evidence {
		evidence[index].ReasonKeywords = append([]string(nil), evidence[index].ReasonKeywords...)
		if evidence[index].TURNUsed != nil {
			relay := *evidence[index].TURNUsed
			evidence[index].TURNUsed = &relay
		}
	}
	evidenceDropped := s.evidenceDropped
	mediaStats := s.mediaStats
	applicationPongs := s.applicationPongs
	applicationPings := s.applicationPings
	signalingACKs := s.signalingACKs
	delivery := sessiontrace.CloneDelivery(&sessiontrace.Delivery{Queued: s.queued, Written: s.written})
	s.statsMu.Unlock()
	if s.reassembler != nil {
		received := s.reassembler.delivery()
		delivery.Assembly, delivery.Pending, delivery.Received = received.Assembly, received.Pending, received.Received
		delivery.Assembly.RTP, delivery.Assembly.RTPGaps, delivery.Assembly.VP8Frames = mediaStats.RTPReceived, mediaStats.SequenceGaps, mediaStats.BinaryFrames
	}

	var setupMs int64
	if !setupDone.IsZero() {
		setupMs = setupDone.Sub(s.setupStarted).Milliseconds()
	}
	sub := "closed"
	if subPC := s.pcSub.Load(); subPC != nil {
		sub = subPC.ConnectionState().String()
	}
	pub := "closed"
	if pubPC := s.pcPub.Load(); pubPC != nil {
		pub = pubPC.ConnectionState().String()
	}
	return Stats{
		Delivery:          delivery,
		SendQueueDepth:    len(s.sendQueue),
		ReceiveQueueDepth: len(s.recvQueue) + len(s.arrived),
		Mode:              s.mode.String(),
		SetupMs:           setupMs,
		BytesSent:         bs,
		BytesReceived:     br,
		MessagesSent:      ms,
		MessagesRecv:      mr,
		ReconnectCount:    s.reconnects.Load(),
		Disconnects:       s.disconnects.Load(),
		SubscriberState:   sub,
		PublisherState:    pub,
		Evidence:          evidence,
		EvidenceDropped:   evidenceDropped,
		Media:             mediaStats,
		ApplicationPongs:  applicationPongs,
		ApplicationPings:  applicationPings,
		SignalingACKs:     signalingACKs,
		HeardAt:           heardAt,
	}
}

// Audience counts what this session has met in the room since it joined: tracks
// of other participants that carried video, tracks refused above MaxVideoTracks
// and the frames received.
func (s *Session) Audience() (tracks, refused, frames uint64) {
	s.statsMu.Lock()
	tracks, frames = uint64(bits.OnesCount64(s.liveTracks)), s.mediaStats.FramesReceived
	s.statsMu.Unlock()
	if tracks > 0 && (s.reassembler.echoed.Load() || s.older != nil && s.older.echoed.Load()) {
		tracks-- // The room also returns our own video.
	}
	return tracks, uint64(s.refusedTracks.Load()), frames
}

// Close tears down the session. It is idempotent.
func (s *Session) Close() error {
	return s.closeFrom("UPPER_CLOSE")
}

func (s *Session) closeFrom(source string) error {
	s.cfg.Trace.Add("LOCAL_CLOSE", "STARTED", "NONE")
	defer s.cfg.Trace.Add("CLEANUP", "COMPLETED", "NONE")
	s.signalClosedAt(ErrClosed, source)
	s.cleanupOnce.Do(func() {
		s.initMu.Lock()
		defer s.initMu.Unlock()
		s.workersMu.Lock()
		s.workersMu.Unlock()
		s.wsMu.Lock()
		ws := s.ws
		s.ws = nil
		s.wsMu.Unlock()
		if ws != nil {
			_ = ws.WriteControl(websocket.CloseMessage,
				websocket.FormatCloseMessage(websocket.CloseNormalClosure, ""),
				time.Now().Add(time.Second))
			_ = ws.Close()
		}
		if dc := s.dc.Load(); dc != nil {
			_ = dc.Close()
		}
		for _, pc := range []*webrtc.PeerConnection{s.pcPub.Load(), s.pcSub.Load()} {
			if pc != nil {
				_ = pc.Close()
			}
		}
		s.wg.Wait()
		s.auth.closeIdleConnections()
		close(s.cleanupDone)
	})
	<-s.cleanupDone
	return nil
}

func (s *Session) startWorker(work func()) {
	s.workersMu.Lock()
	defer s.workersMu.Unlock()
	if s.closed.Load() {
		return
	}
	s.wg.Add(1)
	go func() { defer s.wg.Done(); work() }()
}

func (s *Session) failure() error {
	s.errMu.Lock()
	defer s.errMu.Unlock()
	if s.connectErr != nil {
		return s.connectErr
	}
	return ErrClosed
}

func (s *Session) dcOpen() *webrtc.DataChannel {
	if s.mode != ModeDataChannel {
		return nil
	}
	dc := s.dc.Load()
	if dc == nil || dc.ReadyState() != webrtc.DataChannelStateOpen {
		return nil
	}
	return dc
}

func (s *Session) setupPeerConnections(config webrtc.Configuration) error {
	api, err := s.webRTCAPI()
	if err != nil {
		return err
	}
	sub, err := api.NewPeerConnection(config)
	if err != nil {
		return fmt.Errorf("telemost: subscriber pc: %w", err)
	}
	sub.OnConnectionStateChange(s.onSubscriberState)
	sub.OnICEConnectionStateChange(func(state webrtc.ICEConnectionState) { s.traceICE("SUBSCRIBER", state) })
	sub.OnTrack(s.onSubscriberTrack)
	sub.OnDataChannel(s.onSubscriberDataChannel)
	s.pcSub.Store(sub)

	pub, err := api.NewPeerConnection(config)
	if err != nil {
		_ = sub.Close()
		return fmt.Errorf("telemost: publisher pc: %w", err)
	}
	pub.OnConnectionStateChange(s.onPublisherState)
	pub.OnICEConnectionStateChange(func(state webrtc.ICEConnectionState) { s.traceICE("PUBLISHER", state) })
	s.pcPub.Store(pub)
	return nil
}

func (s *Session) webRTCAPI() (*webrtc.API, error) {
	if s.mode == ModePackets {
		return registeredWebRTCAPI(s.ctx, s.cfg.Underlay, s.cfg.Packets.register)
	}
	return diagnosticWebRTCAPI(s.ctx, s.cfg.Underlay, &boundaryFactory{trace: s.cfg.Trace, writes: &s.rtpWrites})
}

func newWebRTCAPI(networks ...*underlay.Network) (*webrtc.API, error) {
	var network *underlay.Network
	if len(networks) > 0 {
		network = networks[0]
	}
	return diagnosticWebRTCAPI(context.Background(), network, nil)
}

func diagnosticWebRTCAPI(ctx context.Context, network *underlay.Network, diagnostic interceptor.Factory) (*webrtc.API, error) {
	return registeredWebRTCAPI(ctx, network, func(engine *webrtc.MediaEngine, registry *interceptor.Registry) error {
		if diagnostic != nil {
			registry.Add(diagnostic)
		}
		return webrtc.RegisterDefaultInterceptors(engine, registry)
	})
}

func registeredWebRTCAPI(ctx context.Context, network *underlay.Network, register func(*webrtc.MediaEngine, *interceptor.Registry) error) (*webrtc.API, error) {
	settings, err := webRTCSettings(ctx, network)
	if err != nil {
		return nil, err
	}
	mediaEngine := &webrtc.MediaEngine{}
	if err := mediaEngine.RegisterDefaultCodecs(); err != nil {
		return nil, fmt.Errorf("telemost: register codecs: %w", err)
	}
	registry := &interceptor.Registry{}
	if err := register(mediaEngine, registry); err != nil {
		return nil, fmt.Errorf("telemost: interceptors: %w", err)
	}
	return webrtc.NewAPI(
		webrtc.WithSettingEngine(settings),
		webrtc.WithMediaEngine(mediaEngine),
		webrtc.WithInterceptorRegistry(registry),
	), nil
}

func webRTCSettings(ctx context.Context, network *underlay.Network) (webrtc.SettingEngine, error) {
	settings := webrtc.SettingEngine{}
	settings.SetICETimeouts(iceDisconnectedTimeout, iceFailedTimeout, iceKeepaliveInterval)
	if network != nil {
		settings.SetNet(network.During(ctx))
	}
	logger := logging.NewDefaultLoggerFactory()
	logger.Writer = io.Discard
	settings.LoggerFactory = logger
	settings.SetNetworkTypes([]webrtc.NetworkType{webrtc.NetworkTypeUDP4})
	settings.SetIPFilter(func(ip net.IP) bool { return ip.To4() != nil })
	if network != nil {
		route, err := network.RouteIPv4()
		if err != nil {
			return settings, fmt.Errorf("telemost: protected ICE route: %w", err)
		}
		settings.SetIPFilter(func(ip net.IP) bool { return ip.To4() != nil && ip.Equal(route) })
	}

	return settings, nil
}

// setupTransport attaches the mode-specific local media/data to the publisher.
func (s *Session) setupTransport() error {
	pub := s.pcPub.Load()
	if s.video() {
		track, err := s.newTrack()
		if err != nil {
			return fmt.Errorf("telemost: new vp8 track: %w", err)
		}
		sender, err := pub.AddTrack(track)
		if err != nil {
			return fmt.Errorf("telemost: add vp8 track: %w", err)
		}
		s.startWorker(func() {
			buffer := make([]byte, 1500)
			for {
				count, _, err := sender.Read(buffer)
				if err != nil {
					s.traceCarrierReadEnd("PUBLISHER", err)
					return
				}
				if requestsKeyframe(buffer[:count]) {
					select {
					case s.keyframeRequests <- struct{}{}:
					default:
					}
				}
			}
		})
		return nil
	}

	dc, err := pub.CreateDataChannel("data", &webrtc.DataChannelInit{})
	if err != nil {
		return fmt.Errorf("telemost: create data channel: %w", err)
	}
	dc.OnOpen(func() {
		s.pubReady.Store(true)
		s.maybeConnected()
	})
	dc.OnClose(func() {
		s.pubReady.Store(false)
	})
	dc.OnMessage(s.onDataChannelMessage)
	s.dc.Store(dc)
	return nil
}

// video reports whether the session carries its bytes as video.
func (s *Session) video() bool { return s.mode != ModeDataChannel }

func (s *Session) newTrack() (webrtc.TrackLocal, error) {
	var err error
	if s.mode == ModePackets {
		s.packets, err = newPacketVideo(s.cfg.Packets, s.veil, &s.newcomers)
		return s.packets, err
	}
	s.track, err = newVP8Track()
	return s.track, err
}

func (s *Session) onSubscriberTrack(track *webrtc.TrackRemote, receiver *webrtc.RTPReceiver) {
	if s.cfg.MaxVideoTracks > 0 {
		if track.Kind() != webrtc.RTPCodecTypeVideo || track.Codec().MimeType != webrtc.MimeTypeVP8 || s.videoTracks.Add(1) > int32(s.cfg.MaxVideoTracks) {
			if track.Kind() == webrtc.RTPCodecTypeVideo && track.Codec().MimeType == webrtc.MimeTypeVP8 {
				s.videoTracks.Add(-1)
				s.refusedTracks.Add(1)
			}
			_ = receiver.Stop()
			return
		}
		s.startWorker(func() { defer s.videoTracks.Add(-1); s.readTrack(track) })
		return
	}
	if !s.video() || track.Kind() != webrtc.RTPCodecTypeVideo || track.Codec().MimeType != webrtc.MimeTypeVP8 {
		s.startWorker(func() { drainTrack(track) })
		return
	}
	s.recordEvidence(Evidence{Stage: "VP8_MEDIA_ACTIVE", Target: "SUBSCRIBER"})
	s.startWorker(func() { s.readTrack(track) })
}

func (s *Session) readTrack(track *webrtc.TrackRemote) {
	if s.mode != ModePackets {
		s.readVP8Track(track)
		return
	}
	if s.cfg.Packets.Estimate > 0 {
		ended := make(chan struct{})
		defer close(ended)
		s.startWorker(func() { s.claimSpeed(uint32(track.SSRC()), ended) })
	}
	s.readPackets(track)
}

func (s *Session) onSubscriberDataChannel(dc *webrtc.DataChannel) {
	if s.mode != ModeDataChannel {
		_ = dc.Close()
		return
	}
	dc.OnMessage(s.onDataChannelMessage)
	dc.OnOpen(func() {
		s.subReady.Store(true)
		s.maybeConnected()
	})
}

func (s *Session) onDataChannelMessage(msg webrtc.DataChannelMessage) {
	if s.mode != ModeDataChannel || msg.IsString || len(msg.Data) == 0 {
		return
	}
	if fragment, target := s.unveil(nil, msg.Data); target != nil {
		target.ingest(fragment)
	}
}

// unveil returns the fragment that was sent and the reassembler of its format.
// Bytes that are neither sealed for this room nor allowed to be open have none.
func (s *Session) unveil(buffer, sent []byte) ([]byte, *reassembler) {
	if s.veil == nil {
		return sent, s.reassembler
	}
	if fragment, sealed := s.veil.Open(buffer, sent); sealed {
		return fragment, s.reassembler
	}
	if s.older == nil {
		s.reassembler.malformed()
	}
	return sent, s.older
}

func drainTrack(track *webrtc.TrackRemote) {
	buf := make([]byte, 1500)
	for {
		if _, _, err := track.Read(buf); err != nil {
			return
		}
	}
}

func (s *Session) established() bool {
	select {
	case <-s.connected:
		return true
	default:
		return false
	}
}

func (s *Session) maybeConnected() {
	switch s.mode {
	case ModeVP8, ModePackets:
		if s.subReady.Load() && s.pubReady.Load() {
			s.connectedOnce.Do(func() { close(s.connected) })
		}
	case ModeDataChannel:
		if s.dcOpen() != nil && s.subReady.Load() {
			s.connectedOnce.Do(func() { close(s.connected) })
		}
	}
}

func (s *Session) onSubscriberState(state webrtc.PeerConnectionState) {
	s.recordEvidence(Evidence{Stage: "CONNECTION_STATE", Target: "SUBSCRIBER", State: state.String()})
	switch state {
	case webrtc.PeerConnectionStateConnected:
		s.recordEvidence(Evidence{Stage: "SUBSCRIBER_CONNECTED"})
		s.subReady.Store(true)
		s.maybeConnected()
	case webrtc.PeerConnectionStateDisconnected:
		s.subReady.Store(false)
		if !s.closed.Load() {
			s.disconnects.Add(1)
		}
	case webrtc.PeerConnectionStateFailed,
		webrtc.PeerConnectionStateClosed:
		s.subReady.Store(false)
		if !s.closed.Load() {
			s.disconnects.Add(1)
			s.signalClosedAt(errors.New("telemost: subscriber disconnected"), "SUBSCRIBER_DISCONNECTED")
		}
	}
}

func (s *Session) onPublisherState(state webrtc.PeerConnectionState) {
	s.recordEvidence(Evidence{Stage: "CONNECTION_STATE", Target: "PUBLISHER", State: state.String()})
	switch state {
	case webrtc.PeerConnectionStateConnected:
		s.recordEvidence(Evidence{Stage: "PUBLISHER_CONNECTED"})
		s.pubReady.Store(true)
		s.maybeConnected()
	case webrtc.PeerConnectionStateDisconnected:
		s.pubReady.Store(false)
		if !s.closed.Load() {
			s.disconnects.Add(1)
		}
	case webrtc.PeerConnectionStateFailed,
		webrtc.PeerConnectionStateClosed:
		s.pubReady.Store(false)
		if !s.closed.Load() {
			s.disconnects.Add(1)
			s.signalClosedAt(errors.New("telemost: publisher disconnected"), "PUBLISHER_DISCONNECTED")
		}
	}
}

func randomUint32() uint32 {
	var b [4]byte
	if _, err := rand.Read(b[:]); err != nil {
		return uint32(time.Now().UnixNano())
	}
	v := binary.BigEndian.Uint32(b[:])
	if v == 0 {
		v = 1
	}
	return v
}
