package telemost

import (
	"context"
	"errors"
	"fmt"
	"io"
	"net"
	"net/http"
	"runtime"
	"strings"
	"time"

	"github.com/Joker20380/family_connect/carrier/sessiontrace"
	"github.com/Joker20380/family_connect/carrier/veil"
	"github.com/gorilla/websocket"
	"github.com/pion/interceptor"
	"github.com/pion/rtp"
	"github.com/pion/webrtc/v4"
	"github.com/pion/webrtc/v4/pkg/media"
)

func (s *Session) dialWebSocket(ctx context.Context) error {
	dialer := websocket.Dialer{
		HandshakeTimeout: wsHandshakeTimeout,
		Proxy:            http.ProxyFromEnvironment,
	}
	if s.cfg.Underlay != nil {
		dialer.NetDialContext = s.cfg.Underlay.DialContext
		dialer.Proxy = nil
	}
	header := http.Header{}
	header.Set("Origin", DefaultOrigin)
	conn, resp, err := dialer.DialContext(ctx, s.wsURL, header)
	if resp != nil && resp.Body != nil {
		_ = resp.Body.Close()
	}
	if err != nil {
		return connectionFailure("SIGNAL_CONNECT", "SIGNAL_TRANSPORT", 0, err)
	}
	conn.SetReadLimit(wsReadLimit)
	conn.SetPongHandler(func(string) error {
		_ = conn.SetReadDeadline(time.Now().Add(wsReadTimeout))
		s.cfg.Trace.Record(sessiontrace.Event{Stage: "HEARTBEAT", State: "RX", Reason: "NONE", HeartbeatKind: "WEBSOCKET"})
		return nil
	})
	_ = conn.SetReadDeadline(time.Now().Add(wsReadTimeout))
	s.wsMu.Lock()
	s.ws = conn
	s.wsMu.Unlock()
	return nil
}

func (s *Session) writeJSON(v any) error {
	s.wsMu.Lock()
	defer s.wsMu.Unlock()
	if s.ws == nil {
		return errorsTelemost("signaling websocket closed")
	}
	_ = s.ws.SetWriteDeadline(time.Now().Add(wsWriteTimeout))
	if err := s.ws.WriteJSON(v); err != nil {
		s.cfg.Trace.Record(sessiontrace.Event{Stage: "WEBSOCKET", State: "FAILED", Reason: "SIGNAL_WS_CLOSE", CloseReason: "WRITE_ERROR"})
		s.signalClosedAt(errors.New("telemost: signaling write failed"), "SIGNAL_WRITE")
		return errors.New("telemost: signaling write failed")
	}
	return nil
}

func errorsTelemost(msg string) error { return fmt.Errorf("telemost: %s", msg) }

func (s *Session) sendHello() error {
	sendVideo := s.video()
	hello := map[string]any{
		"uid": newUUID(),
		"hello": map[string]any{
			"participantMeta": map[string]any{
				"name":        s.cfg.DisplayName,
				"role":        "SPEAKER",
				"description": "",
				"sendAudio":   false,
				"sendVideo":   sendVideo,
			},
			"participantAttributes": map[string]any{
				"name":        s.cfg.DisplayName,
				"role":        "SPEAKER",
				"description": "",
			},
			"sendAudio":         false,
			"sendVideo":         sendVideo,
			"sendSharing":       false,
			"participantId":     s.peerID,
			"roomId":            s.roomID,
			"serviceName":       "telemost",
			"credentials":       s.credentials,
			"capabilitiesOffer": capabilitiesOffer(),
			"sdkInfo": map[string]any{
				"implementation": "browser",
				"version":        "5.27.0",
				"userAgent":      s.auth.UserAgent,
				"hwConcurrency":  runtime.NumCPU(),
			},
			"sdkInitializationId": newUUID(),
			// Both carriers need the publisher peer connection, so never
			// advertise disablePublisher.
			"disablePublisher":       false,
			"disableSubscriber":      false,
			"disableSubscriberAudio": true,
		},
	}
	return s.writeJSON(hello)
}

func (s *Session) signalingLoop() {
	conn := s.wsConn()
	if conn == nil {
		return
	}
	pubOfferSent := false
	for {
		var msg map[string]any
		if err := conn.ReadJSON(&msg); err != nil {
			if !s.closed.Load() {
				s.recordSignalingReadFailure(err)
				s.signalClosedAt(errors.New("telemost: signaling closed or invalid JSON"), "SIGNAL_READ")
			}
			return
		}
		_ = conn.SetReadDeadline(time.Now().Add(wsReadTimeout))

		uid, _ := msg["uid"].(string)

		if _, ok := msg["ack"]; ok {
			s.statsMu.Lock()
			s.signalingACKs++
			s.statsMu.Unlock()
		}
		if serverHello, ok := msg["serverHello"].(map[string]any); ok {
			s.recordEvidence(Evidence{Stage: "SERVER_HELLO"})
			s.applyServerHello(serverHello)
			s.sendAck(uid)
		}
		if isEndMessage(msg) {
			s.cfg.Trace.Add("REMOTE_CLOSE", "CLOSED", "REMOTE_CLOSE")
			s.signalClosedAt(fmt.Errorf("telemost: conference ended"), "CONFERENCE_ENDED")
			return
		}
		if offer, ok := msg["subscriberSdpOffer"].(map[string]any); ok {
			if err := s.handleSubscriberOffer(offer, uid, !pubOfferSent); err != nil {
				s.signalClosedAt(errors.New("telemost: subscriber negotiation failed"), "SUBSCRIBER_NEGOTIATION")
				return
			}
			pubOfferSent = true
		}
		if answer, ok := msg["publisherSdpAnswer"].(map[string]any); ok {
			s.handlePublisherAnswer(answer)
			s.sendAck(uid)
		}
		if cand, ok := msg["webrtcIceCandidate"].(map[string]any); ok {
			s.handleRemoteICE(cand)
		}
		s.handleHousekeeping(msg, uid)
	}
}

func (s *Session) wsConn() *websocket.Conn {
	s.wsMu.Lock()
	defer s.wsMu.Unlock()
	return s.ws
}

func (s *Session) signalClosed(err error) {
	s.signalClosedAt(err, "UNKNOWN")
}

func (s *Session) signalClosedAt(err error, source string) {
	s.closeOnce.Do(func() {
		reason := "CARRIER_ERROR"
		if errors.Is(err, io.EOF) {
			reason = "CARRIER_EOF"
		}
		if errors.Is(err, ErrClosed) {
			reason = "NONE"
		}
		s.cfg.Trace.Record(sessiontrace.Event{Stage: "CARRIER", State: "CLOSED", Reason: reason, CloseSource: source})
		s.errMu.Lock()
		s.connectErr = err
		s.errMu.Unlock()
		s.closed.Store(true)
		close(s.closeCh)
		s.cancel()
	})
}

func (s *Session) applyServerHello(serverHello map[string]any) {
	rawCfg, ok := serverHello["rtcConfiguration"].(map[string]any)
	if !ok {
		return
	}
	rawServers, ok := rawCfg["iceServers"].([]any)
	if !ok || len(rawServers) == 0 {
		return
	}
	var servers []webrtc.ICEServer
	for _, raw := range rawServers {
		sv, ok := raw.(map[string]any)
		if !ok {
			continue
		}
		var urls []string
		switch u := sv["urls"].(type) {
		case []any:
			for _, x := range u {
				if str, ok := x.(string); ok {
					urls = append(urls, str)
				}
			}
		case string:
			urls = []string{u}
		}
		if len(urls) == 0 {
			continue
		}
		ice := webrtc.ICEServer{URLs: urls}
		if user, ok := sv["username"].(string); ok {
			ice.Username = user
		}
		if cred, ok := sv["credential"].(string); ok {
			ice.Credential = cred
		}
		servers = append(servers, ice)
	}
	if len(servers) == 0 {
		return
	}
	cfg := webrtc.Configuration{
		ICEServers:   servers,
		SDPSemantics: webrtc.SDPSemanticsUnifiedPlan,
	}
	if sub := s.pcSub.Load(); sub != nil {
		if err := sub.SetConfiguration(cfg); err != nil {
			s.signalClosedAt(errors.New("telemost: invalid subscriber ICE configuration"), "SUBSCRIBER_ICE_CONFIG")
		}
	}
	if pub := s.pcPub.Load(); pub != nil {
		if err := pub.SetConfiguration(cfg); err != nil {
			s.signalClosedAt(errors.New("telemost: invalid publisher ICE configuration"), "PUBLISHER_ICE_CONFIG")
		}
	}
	if !s.closed.Load() {
		s.recordEvidence(Evidence{Stage: "ICE_CONFIGURED"})
	}
}

func (s *Session) handleSubscriberOffer(offer map[string]any, uid string, sendPub bool) error {
	if sequence, ok := offer["pcSeq"].(float64); ok {
		if sequence < 0 || sequence > float64(^uint32(0)) || sequence != float64(uint32(sequence)) {
			return errors.New("telemost: invalid subscriber sequence")
		}
		s.subSequence.Store(uint32(sequence))
	}
	sub := s.pcSub.Load()
	if sub == nil {
		return errorsTelemost("subscriber pc missing")
	}
	sdp, _ := offer["sdp"].(string)
	if sdp == "" || len(sdp) > 256*1024 || strings.Count(sdp, "\nm=") > 32 {
		return errorsTelemost("empty subscriber offer")
	}
	if err := sub.SetRemoteDescription(webrtc.SessionDescription{Type: webrtc.SDPTypeOffer, SDP: sdp}); err != nil {
		return fmt.Errorf("telemost: set subscriber remote: %w", err)
	}
	s.flushICE("SUBSCRIBER")
	answer, err := sub.CreateAnswer(nil)
	if err != nil {
		return fmt.Errorf("telemost: create subscriber answer: %w", err)
	}
	if err := sub.SetLocalDescription(answer); err != nil {
		return fmt.Errorf("telemost: set subscriber local: %w", err)
	}
	if err := s.writeJSON(map[string]any{
		"uid": newUUID(),
		"subscriberSdpAnswer": map[string]any{
			"pcSeq": s.subSequence.Load(),
			"sdp":   answer.SDP,
		},
	}); err != nil {
		return err
	}
	s.sendAck(uid)

	if s.video() {
		s.sendSetSlots()
	}

	if !sendPub {
		return nil
	}

	// Give the SFU time to apply the subscriber answer before the publisher
	// offer lands on the same channel; SEPARATE offer/answer mode drops an
	// early publisher offer.
	select {
	case <-s.closeCh:
		return ErrClosed
	case <-time.After(300 * time.Millisecond):
	}
	return s.sendPublisherOffer()
}

func (s *Session) sendPublisherOffer() error {
	pub := s.pcPub.Load()
	if pub == nil {
		return errorsTelemost("publisher pc missing")
	}
	offer, err := pub.CreateOffer(nil)
	if err != nil {
		return fmt.Errorf("telemost: create publisher offer: %w", err)
	}
	if err := pub.SetLocalDescription(offer); err != nil {
		return fmt.Errorf("telemost: set publisher local: %w", err)
	}
	return s.writeJSON(map[string]any{
		"uid": newUUID(),
		"publisherSdpOffer": map[string]any{
			"pcSeq":  1,
			"sdp":    offer.SDP,
			"tracks": s.publisherTrackDescriptions(),
		},
	})
}

func (s *Session) handlePublisherAnswer(answer map[string]any) {
	pub := s.pcPub.Load()
	if pub == nil {
		return
	}
	sdp, _ := answer["sdp"].(string)
	if sdp == "" || len(sdp) > 256*1024 || strings.Count(sdp, "\nm=") > 32 {
		s.signalClosedAt(errors.New("telemost: empty publisher answer"), "PUBLISHER_ANSWER")
		return
	}
	if err := pub.SetRemoteDescription(webrtc.SessionDescription{Type: webrtc.SDPTypeAnswer, SDP: sdp}); err != nil {
		s.signalClosedAt(errors.New("telemost: publisher negotiation failed"), "PUBLISHER_NEGOTIATION")
		return
	}
	s.flushICE("PUBLISHER")
}

func (s *Session) publisherTrackDescriptions() []map[string]any {
	pub := s.pcPub.Load()
	if pub == nil {
		return []map[string]any{}
	}
	tracks := make([]map[string]any, 0)
	for _, tr := range pub.GetTransceivers() {
		sender := tr.Sender()
		if sender == nil || sender.Track() == nil {
			continue
		}
		kind := "VIDEO"
		if sender.Track().Kind() == webrtc.RTPCodecTypeAudio {
			kind = "AUDIO"
		}
		tracks = append(tracks, map[string]any{
			"mid":            tr.Mid(),
			"transceiverMid": tr.Mid(),
			"kind":           kind,
			"priority":       0,
			"label":          sender.Track().ID(),
			"codecs":         map[string]any{},
			"groupId":        1,
			"description":    "",
		})
	}
	return tracks
}

func (s *Session) sendSetSlots() {
	// The number of the request grows where it is repeated on purpose.
	key := uint32(1)
	if s.mode == ModePackets {
		key = s.slotsKey.Add(1)
	}
	slots := make([]map[string]int, 0, VideoSlots)
	for range VideoSlots {
		slots = append(slots, map[string]int{"width": 1280, "height": 720})
	}
	_ = s.writeJSON(map[string]any{
		"uid": newUUID(),
		"setSlots": map[string]any{
			"slots":              slots,
			"audioSlotsCount":    0,
			"key":                key,
			"shutdownAllVideo":   nil,
			"withSelfView":       false,
			"selfViewVisibility": "ON_LOADING_THEN_SHOW",
			"gridConfig":         map[string]any{},
		},
	})
}

func (s *Session) setupICEHandlers() {
	if sub := s.pcSub.Load(); sub != nil {
		sub.OnICECandidate(s.iceHandler("SUBSCRIBER"))
	}
	if pub := s.pcPub.Load(); pub != nil {
		pub.OnICECandidate(s.iceHandler("PUBLISHER"))
	}
	for _, target := range []string{"SUBSCRIBER", "PUBLISHER"} {
		peer := s.icePeer(target)
		if peer != nil && peer.SCTP() != nil {
			peer.SCTP().Transport().ICETransport().OnSelectedCandidatePairChange(func(pair *webrtc.ICECandidatePair) {
				s.observePair(target, pair)
			})
		}
	}
}

func (s *Session) iceHandler(target string) func(*webrtc.ICECandidate) {
	return func(c *webrtc.ICECandidate) {
		if c == nil {
			return
		}
		s.recordEvidence(Evidence{Stage: "ICE_CANDIDATE", Target: target, LocalType: c.Typ.String(), Protocol: c.Protocol.String()})
		init := c.ToJSON()
		sequence := uint32(1)
		if target == "SUBSCRIBER" {
			sequence = s.subSequence.Load()
		}
		_ = s.writeJSON(map[string]any{
			"uid": newUUID(),
			"webrtcIceCandidate": map[string]any{
				"candidate":     init.Candidate,
				"sdpMid":        init.SDPMid,
				"sdpMlineIndex": init.SDPMLineIndex,
				"target":        target,
				"pcSeq":         sequence,
			},
		})
	}
}

func (s *Session) handleRemoteICE(cand map[string]any) {
	candidate, _ := cand["candidate"].(string)
	target, _ := cand["target"].(string)
	sdpMid, _ := cand["sdpMid"].(string)
	idx, _ := cand["sdpMlineIndex"].(float64)
	if candidate == "" || len(candidate) > 4096 || len(strings.Fields(candidate)) < 8 || idx < 0 || idx > 65535 || idx != float64(uint16(idx)) || len(sdpMid) > 64 {
		return
	}
	mlIndex := uint16(idx)
	init := webrtc.ICECandidateInit{
		Candidate:     candidate,
		SDPMid:        &sdpMid,
		SDPMLineIndex: &mlIndex,
	}
	peer := s.icePeer(target)
	if peer == nil {
		return
	}
	if peer.RemoteDescription() == nil {
		if len(s.pendingICE[target]) >= 128 {
			s.signalClosedAt(errors.New("telemost: too many pending ICE candidates"), "ICE_PENDING_LIMIT")
			return
		}
		s.pendingICE[target] = append(s.pendingICE[target], init)
		return
	}
	if err := peer.AddICECandidate(init); err != nil {
		s.signalClosedAt(errors.New("telemost: invalid remote ICE"), "REMOTE_ICE")
	}
}

func (s *Session) icePeer(target string) *webrtc.PeerConnection {
	switch target {
	case "SUBSCRIBER":
		return s.pcSub.Load()
	case "PUBLISHER":
		return s.pcPub.Load()
	}
	return nil
}

func (s *Session) flushICE(target string) {
	peer := s.icePeer(target)
	if peer == nil {
		return
	}
	for _, candidate := range s.pendingICE[target] {
		if err := peer.AddICECandidate(candidate); err != nil {
			s.signalClosedAt(errors.New("telemost: invalid queued ICE"), "QUEUED_ICE")
			break
		}
	}
	delete(s.pendingICE, target)
}

func (s *Session) heartbeatLoop() {
	ticker := time.NewTicker(20 * time.Second)
	defer ticker.Stop()
	applicationTicker := time.NewTicker(5 * time.Second)
	defer applicationTicker.Stop()
	for {
		select {
		case <-s.closeCh:
			return
		case <-applicationTicker.C:
			if err := s.writeJSON(map[string]any{"uid": newUUID(), "ping": map[string]any{}}); err != nil {
				return
			}
			s.statsMu.Lock()
			s.applicationPings++
			s.statsMu.Unlock()
			s.cfg.Trace.Record(sessiontrace.Event{Stage: "HEARTBEAT", State: "TX", Reason: "NONE", HeartbeatKind: "APPLICATION"})
		case <-ticker.C:
			connection := s.wsConn()
			if connection == nil {
				return
			}
			if err := connection.WriteControl(websocket.PingMessage, nil, time.Now().Add(time.Second)); err != nil {
				s.cfg.Trace.Record(sessiontrace.Event{Stage: "WEBSOCKET", State: "FAILED", Reason: "SIGNAL_WS_CLOSE", CloseReason: "WRITE_ERROR"})
				s.signalClosedAt(errors.New("telemost: signaling heartbeat failed"), "HEARTBEAT_WRITE")
				return
			}
			s.cfg.Trace.Record(sessiontrace.Event{Stage: "HEARTBEAT", State: "TX", Reason: "NONE", HeartbeatKind: "WEBSOCKET"})
		}
	}
}

func (s *Session) sendAck(uid string) {
	if uid == "" {
		return
	}
	_ = s.writeJSON(map[string]any{
		"uid": uid,
		"ack": map[string]any{
			"status": map[string]any{"code": "OK"},
		},
	})
}

func (s *Session) handleHousekeeping(msg map[string]any, uid string) {
	switch {
	case hasKey(msg, "pong"):
		s.statsMu.Lock()
		s.applicationPongs++
		s.statsMu.Unlock()
		s.cfg.Trace.Record(sessiontrace.Event{Stage: "HEARTBEAT", State: "RX", Reason: "NONE", HeartbeatKind: "APPLICATION"})
		s.sendAck(uid)
	case hasKey(msg, "ping"):
		_ = s.writeJSON(map[string]any{"uid": uid, "pong": map[string]any{}})
	case hasKey(msg, "updateDescription"),
		hasKey(msg, "upsertDescription"),
		hasKey(msg, "removeDescription"),
		hasKey(msg, "slotsConfig"),
		hasKey(msg, "slotsMeta"),
		hasKey(msg, "vadActivity"):
		s.sendAck(uid)
	}
}

func hasKey(m map[string]any, k string) bool {
	_, ok := m[k]
	return ok
}

func isEndMessage(msg map[string]any) bool {
	for _, k := range []string{"conferenceClosed", "conferenceEnded", "roomClosed", "roomEnded", "callEnded"} {
		if hasKey(msg, k) {
			return true
		}
	}
	if raw, ok := msg["conference"].(map[string]any); ok {
		if st, _ := raw["state"].(string); isEndedState(st) {
			return true
		}
	}
	if raw, ok := msg["conferenceState"].(map[string]any); ok {
		if st, _ := raw["state"].(string); isEndedState(st) {
			return true
		}
	}
	return false
}

func isEndedState(st string) bool {
	switch strings.ToLower(st) {
	case "closed", "ended", "finished", "terminated":
		return true
	default:
		return false
	}
}

// writerLoop drains the send queue into the active transport.
func (s *Session) writerLoop() {
	switch s.mode {
	case ModeVP8:
		s.writeVP8Frames()
		return
	case ModePackets:
		s.keepPackets()
		return
	}

	for {
		select {
		case <-s.closeCh:
			return
		case frame, ok := <-s.sendQueue:
			if !ok {
				return
			}
			if !frame.local.Begin() {
				continue
			}
			written := s.writeDCMessage(frame)
			if written {
				frame.local.Complete(nil)
			} else {
				frame.local.Complete(ErrClosed)
			}
			if !written {
				s.signalClosedAt(errors.New("telemost: data channel write failed"), "DATA_CHANNEL_WRITE")
				return
			}
		}
	}
}

// writeVP8Frames publishes the send queue as VP8 frames and injects decodable
// keepalive keyframes so the SFU keeps forwarding the track. Three properties of
// the Telemost SFU shape it:
//
//   - a frame is forwarded only once the next one arrives, so an empty
//     interframe follows whenever the queue runs dry. Without it the end of
//     every message burst waits for the next keepalive;
//   - a keyframe discards what is still queued for the subscriber, so it waits
//     until that queue has drained. Steady data postpones it for at most
//     vp8KeyframeLatest, then new data pauses for the drain time;
//   - like any SFU it shows a participant the track from its next keyframe on,
//     so one goes before the first message and before the first answer to
//     somebody new. New data pauses for it as well.
//
// A keyframe the SFU asks for does not wait: nothing is forwarded without it.
// Repeated requests are answered no more often than idle keepalives.
func (s *Session) writeVP8Frames() {
	lastKeyframe := time.Now()
	var lastAnswer, drained time.Time
	requested, held := false, false
	keepalive := time.NewTimer(vp8KeepaliveInterval)
	defer keepalive.Stop()
	for {
		queue, due := s.sendQueue, lastKeyframe.Add(vp8KeepaliveInterval)
		if due.Before(drained) {
			due = drained
		}
		if requested {
			due = lastKeyframe.Add(vp8KeyframeSpacing)
			if next := lastAnswer.Add(vp8KeepaliveInterval); due.Before(next) {
				due = next
			}
		}
		if time.Since(lastKeyframe) >= vp8KeyframeLatest {
			queue = nil
		}
		if held && len(queue) == 0 {
			s.writeVP8Sample(vp8Interframe)
			held = false
		}
		keepalive.Reset(time.Until(due))
		select {
		case <-s.closeCh:
			return
		case <-s.keyframeRequests:
			requested = true
		case <-keepalive.C:
			s.writeVP8Sample(vp8Keepalive)
			lastKeyframe = time.Now()
			if requested {
				requested, held, lastAnswer = false, true, lastKeyframe
			}
			time.Sleep(vp8SendInterval)
		case frame, ok := <-queue:
			if !ok {
				return
			}
			if s.newcomers.need(time.Now()) {
				if !s.pause(time.Until(drained)) {
					return
				}
				s.writeVP8Sample(vp8Keepalive)
				lastKeyframe = time.Now()
				if requested {
					requested, lastAnswer = false, lastKeyframe
				}
				time.Sleep(vp8SendInterval)
			}
			if !frame.local.Begin() {
				continue
			}
			written := s.writeVP8Frame(frame)
			if written {
				frame.local.Complete(nil)
			} else {
				frame.local.Complete(ErrClosed)
			}
			if frame.local != nil && !written {
				s.signalClosedAt(ErrClosed, "VP8_WRITE")
				return
			}
			drained, held = drainedAfter(drained, time.Now(), len(frame.data)), true
			time.Sleep(vp8SendInterval)
		}
	}
}

// pause waits and reports whether the session is still open.
func (s *Session) pause(wait time.Duration) bool {
	timer := time.NewTimer(wait)
	defer timer.Stop()
	select {
	case <-timer.C:
		return true
	case <-s.closeCh:
		return false
	}
}

// drainedAfter estimates when the SFU has sent everything to the subscriber,
// given the previous estimate and a frame of size bytes written now.
func drainedAfter(previous, now time.Time, size int) time.Time {
	if previous.Before(now) {
		previous = now
	}
	drained := previous.Add(time.Duration(size) * time.Second / vp8DrainRate)
	if limit := now.Add(vp8DrainLimit); drained.After(limit) {
		return limit
	}
	return drained
}

// writeVP8Frame publishes a data frame, sealed unless it is meant to be open.
func (s *Session) writeVP8Frame(frame outboundFrame) bool {
	sent := frame.data
	if s.veil != nil && !frame.open {
		sent = make([]byte, len(vp8Interframe), len(frame.data)+veil.Overhead)
		copy(sent, vp8Interframe)
		sent = s.veil.Seal(sent, frame.data[len(vp8Interframe):])
	}
	return s.writeVP8Bytes(sent, frame.data, frame.point)
}

func (s *Session) writeVP8Sample(data []byte, queued ...sessiontrace.Boundary) bool {
	return s.writeVP8Bytes(data, data, queued...)
}

// writeVP8Bytes publishes sent, which carries data in the format on the wire.
func (s *Session) writeVP8Bytes(sent, data []byte, queued ...sessiontrace.Boundary) bool {
	point := sessiontrace.Boundary{Stage: "carrier_written", Direction: "tx", Result: "no_rtp"}
	if fragment, valid := decodeVP8Frame(data); valid {
		point = s.cfg.Trace.MessageAttempt(fragmentBoundary(fragment))
		point.Stage, point.Direction, point.Result = "carrier_written", "tx", "no_rtp"
	}
	if len(queued) > 0 {
		point = queued[0]
		point.Stage, point.Direction, point.Result = "carrier_written", "tx", "incomplete"
		s.cfg.Trace.Boundary(point)
		point.Result = "no_rtp"
	}
	if s.track == nil {
		s.cfg.Trace.Boundary(point)
		return false
	}
	before := s.rtpWrites.Load()
	if err := s.track.WriteSample(media.Sample{Data: sent, Duration: vp8FrameDuration}); err != nil {
		point.Result = "write_error"
		s.cfg.Trace.Boundary(point)
		s.signalClosedAt(errors.New("telemost: VP8 write failed"), "VP8_WRITE")
		return false
	}
	if s.rtpWrites.Load() != before {
		point.Result = "ok"
	}
	s.cfg.Trace.Boundary(point)
	s.statsMu.Lock()
	s.mediaStats.SamplesWritten++
	if fragment, valid := decodeVP8Frame(data); valid {
		s.written = advanceFragment(s.written, fragment)
	}
	s.statsMu.Unlock()
	return point.Result == "ok"
}

func (s *Session) writeDCMessage(frame outboundFrame) bool {
	sent := frame.data
	if s.veil != nil && !frame.open {
		sent = s.veil.Seal(nil, frame.data)
	}
	dc := s.dc.Load()
	if dc == nil || dc.ReadyState() != webrtc.DataChannelStateOpen {
		return false
	}
	deadline := time.NewTimer(10 * time.Second)
	defer deadline.Stop()
	for dc.BufferedAmount() > dcBufferedHighWaterMark {
		select {
		case <-deadline.C:
			return false
		case <-s.closeCh:
			return false
		case <-time.After(5 * time.Millisecond):
		}
	}
	if dc.Send(sent) != nil {
		return false
	}
	s.statsMu.Lock()
	s.written = advanceFragment(s.written, frame.data)
	s.statsMu.Unlock()
	return true
}

// capabilitiesOffer is the Telemost feature matrix advertised in hello.
func capabilitiesOffer() map[string]any {
	return map[string]any{
		"offerAnswerMode":           []string{"SEPARATE"},
		"initialSubscriberOffer":    []string{"ON_HELLO"},
		"slotsMode":                 []string{"FROM_CONTROLLER"},
		"simulcastMode":             []string{"DISABLED", "STATIC"},
		"selfVadStatus":             []string{"FROM_SERVER", "FROM_CLIENT"},
		"dataChannelSharing":        []string{"TO_RTP"},
		"videoEncoderConfig":        []string{"NO_CONFIG", "ONLY_INIT_CONFIG", "RUNTIME_CONFIG"},
		"dataChannelVideoCodec":     []string{"VP8", "UNIQUE_CODEC_FROM_TRACK_DESCRIPTION"},
		"bandwidthLimitationReason": []string{"BANDWIDTH_REASON_DISABLED", "BANDWIDTH_REASON_ENABLED"},
		"sdkDefaultDeviceManagement": []string{
			"SDK_DEFAULT_DEVICE_MANAGEMENT_DISABLED",
			"SDK_DEFAULT_DEVICE_MANAGEMENT_ENABLED",
		},
		"joinOrderLayout": []string{"JOIN_ORDER_LAYOUT_DISABLED", "JOIN_ORDER_LAYOUT_ENABLED"},
		"pinLayout":       []string{"PIN_LAYOUT_DISABLED"},
		"sendSelfViewVideoSlot": []string{
			"SEND_SELF_VIEW_VIDEO_SLOT_DISABLED",
			"SEND_SELF_VIEW_VIDEO_SLOT_ENABLED",
		},
		"serverLayoutTransition": []string{"SERVER_LAYOUT_TRANSITION_DISABLED"},
		"sdkPublisherOptimizeBitrate": []string{
			"SDK_PUBLISHER_OPTIMIZE_BITRATE_DISABLED",
			"SDK_PUBLISHER_OPTIMIZE_BITRATE_FULL",
			"SDK_PUBLISHER_OPTIMIZE_BITRATE_ONLY_SELF",
		},
		"sdkNetworkLostDetection":      []string{"SDK_NETWORK_LOST_DETECTION_DISABLED"},
		"sdkNetworkPathMonitor":        []string{"SDK_NETWORK_PATH_MONITOR_DISABLED"},
		"publisherVp9":                 []string{"PUBLISH_VP9_DISABLED", "PUBLISH_VP9_ENABLED"},
		"svcMode":                      []string{"SVC_MODE_DISABLED", "SVC_MODE_L3T3", "SVC_MODE_L3T3_KEY"},
		"subscriberOfferAsyncAck":      []string{"SUBSCRIBER_OFFER_ASYNC_ACK_DISABLED", "SUBSCRIBER_OFFER_ASYNC_ACK_ENABLED"},
		"androidBluetoothRoutingFix":   []string{"ANDROID_BLUETOOTH_ROUTING_FIX_DISABLED"},
		"fixedIceCandidatesPoolSize":   []string{"FIXED_ICE_CANDIDATES_POOL_SIZE_DISABLED"},
		"sdkAndroidTelecomIntegration": []string{"SDK_ANDROID_TELECOM_INTEGRATION_DISABLED"},
		"setActiveCodecsMode":          []string{"SET_ACTIVE_CODECS_MODE_DISABLED", "SET_ACTIVE_CODECS_MODE_VIDEO_ONLY"},
		"subscriberDtlsPassiveMode":    []string{"SUBSCRIBER_DTLS_PASSIVE_MODE_DISABLED"},
		"publisherOpusDred":            []string{"PUBLISHER_OPUS_DRED_DISABLED"},
		"publisherOpusLowBitrate":      []string{"PUBLISHER_OPUS_LOW_BITRATE_DISABLED"},
		"sdkAndroidDestroySessionOnTaskRemoved": []string{
			"SDK_ANDROID_DESTROY_SESSION_ON_TASK_REMOVED_DISABLED",
		},
		"svcModes":                []string{"FALSE"},
		"reportTelemetryModes":    []string{"TRUE"},
		"keepDefaultDevicesModes": []string{"FALSE"},
	}
}

type vp8PacketReader interface {
	Read([]byte) (int, interceptor.Attributes, error)
	SetReadDeadline(time.Time) error
}

// frameAssembly follows the packets of one VP8 frame after another.
type frameAssembly struct {
	state      vp8FrameState
	correlated rtpBoundary
}

// readVP8Track consumes an incoming VP8 track, reassembles RTP into VP8 frames
// and feeds carried fragments to the reassembler. Frames that are complete
// behind missing packets are assembled apart from the frame those packets may
// still complete.
func (s *Session) readVP8Track(track vp8PacketReader) {
	reorder := newReorderBuffer()
	reorder.trace = s.cfg.Trace
	observer := rtpBoundary{trace: s.cfg.Trace, stage: "rtp_received", direction: "rx"}
	observer.track = s.rxTracks.Add(1)
	newAssembly := func() *frameAssembly {
		return &frameAssembly{vp8FrameState{trace: s.cfg.Trace, mediaTrack: observer.track},
			rtpBoundary{trace: s.cfg.Trace, stage: "rtp_correlated", direction: "rx", correlationOnly: true, track: observer.track}}
	}
	inOrder, early := newAssembly(), newAssembly()
	defer inOrder.correlated.flush("incomplete")
	reorder.mediaTrack = observer.track
	defer observer.flush("incomplete")
	buf := make([]byte, 65536)
	var opened []byte
	receive := func(assembly *frameAssembly, ordered *rtp.Packet) {
		assembly.correlated.packet(&ordered.Header, ordered.Payload, "ok")
		frame := assembly.state.process(ordered)
		if frame == nil {
			return
		}
		s.statsMu.Lock()
		s.mediaStats.FramesReceived++
		s.statsMu.Unlock()
		sent, ok := decodeVP8Frame(frame)
		if !ok {
			return
		}
		if frag, target := s.unveil(opened[:0], sent); target != nil {
			if s.veil != nil && target == s.reassembler {
				opened = frag
			}
			point := fragmentBoundary(frag)
			point.Stage, point.Direction, point.Result = "vp8_reassembled", "rx", "ok"
			point.FrameKnown, point.Timestamp, point.LastRTP = true, ordered.Timestamp, ordered.SequenceNumber
			point.MediaTrack = observer.track
			s.cfg.Trace.Boundary(point)
			s.statsMu.Lock()
			s.mediaStats.BinaryFrames++
			s.statsMu.Unlock()
			target.ingest(frag)
		}
	}
	deliver := func(ordered *rtp.Packet) { receive(inOrder, ordered) }
	reorder.ahead = func(ordered *rtp.Packet) { receive(early, ordered) }
	for {
		if reorder.gaps > 0 {
			s.statsMu.Lock()
			s.mediaStats.SequenceGaps += reorder.gaps
			s.statsMu.Unlock()
			reorder.gaps = 0
		}
		deadline := reorder.deadline()
		if err := track.SetReadDeadline(deadline); err != nil {
			s.traceCarrierReadEnd("SUBSCRIBER", err)
			return
		}
		n, _, err := track.Read(buf)
		if err != nil {
			var timeout net.Error
			if !deadline.IsZero() && errors.As(err, &timeout) && timeout.Timeout() {
				reorder.expire(time.Now(), deliver)
				continue
			}
			s.traceCarrierReadEnd("SUBSCRIBER", err)
			return
		}
		pkt := &rtp.Packet{}
		if pkt.Unmarshal(buf[:n]) != nil {
			continue
		}
		observer.packet(&pkt.Header, pkt.Payload, "ok")
		s.statsMu.Lock()
		s.mediaStats.RTPReceived++
		if len(pkt.Payload) == 0 {
			s.mediaStats.EmptyRTP++
		} else {
			s.liveTracks |= 1 << (observer.track & 63)
		}
		s.statsMu.Unlock()
		reorder.push(pkt, deliver)
	}
}
