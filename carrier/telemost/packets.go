package telemost

import (
	"context"
	"encoding/binary"
	"errors"
	"math/rand/v2"
	"sync"
	"time"

	"github.com/Joker20380/family_connect/carrier/veil"
	"github.com/pion/interceptor"
	"github.com/pion/interceptor/pkg/nack"
	"github.com/pion/rtcp"
	"github.com/pion/rtp"
	"github.com/pion/rtp/codecs"
	"github.com/pion/webrtc/v4"
)

const (
	// rtpPayload is what one RTP packet of the open and of the sealed messages
	// carries at most, too.
	rtpPayload        = 1200 - 12
	vp8DescriptorSize = 4
	vp8KeyframeSize   = 20

	// MaxPacket is the longest packet of ModePackets. With the veil around it
	// and as a video frame it fills one RTP packet.
	MaxPacket = rtpPayload - vp8DescriptorSize - vp8KeyframeSize - veil.Overhead

	// packetQueue is how many packets wait for the reader. A reader that is
	// further behind loses them like any other packet.
	packetQueue = 1024
	// claimInterval is how often the service is told how fast it may send.
	claimInterval = time.Second
)

var (
	errNoMessages = errors.New("telemost: ModePackets carries no messages")
	errNotReady   = errors.New("telemost: carrier not ready")
)

// PacketMedia tells how a session in ModePackets uses the video of the room.
// What suits the service best can only be measured, so all of it is a choice.
type PacketMedia struct {
	// KeyFrames makes every packet a key frame. The service can pass it on
	// whatever was lost before it. Otherwise it changes the picture before.
	KeyFrames bool
	// Estimate is the speed in bits a second that this end claims to receive.
	// With zero it reports when every packet arrived and the service decides.
	Estimate int
	// Repair asks the service again for packets that were lost on the way from
	// it. The stream above does the same for both ways at once.
	Repair bool
	// Refresh is how often the video of the others is asked for again. With
	// zero it is asked for once.
	Refresh time.Duration
}

func (media PacketMedia) valid() bool {
	return media.Estimate >= 0 && media.Estimate <= 1e9 && media.Refresh >= 0 && (media.Refresh == 0 || media.Refresh >= time.Second)
}

// register sets up the feedback between the session and the service.
func (media PacketMedia) register(engine *webrtc.MediaEngine, registry *interceptor.Registry) error {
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
	if err := webrtc.ConfigureRTCPReports(registry); err != nil {
		return err
	}
	if err := webrtc.ConfigureSimulcastExtensionHeaders(engine); err != nil {
		return err
	}
	if err := webrtc.ConfigureStatsInterceptor(registry); err != nil {
		return err
	}
	if media.Estimate > 0 {
		return nil
	}
	return webrtc.ConfigureTWCCSender(engine, registry)
}

// packetVideo is the video that a session in ModePackets publishes. Every frame
// of it fits into one RTP packet, so the loss of one costs nothing but itself.
type packetVideo struct {
	*webrtc.TrackLocalStaticRTP
	media  PacketMedia
	veil   *veil.Veil
	others *newcomers

	mu      sync.Mutex
	packet  rtp.Packet
	payload []byte
	picture uint16
	started time.Time
	first   uint32 // the timestamp at the start
	ticks   int64  // of the last frame since then
	keyed   time.Time
	asked   time.Time // when the last key frame was made on request
	drained time.Time // when the service has passed on what it got
}

func newPacketVideo(media PacketMedia, cover *veil.Veil, others *newcomers) (*packetVideo, error) {
	track, err := webrtc.NewTrackLocalStaticRTP(webrtc.RTPCodecCapability{MimeType: webrtc.MimeTypeVP8, ClockRate: 90000}, newUUID(), newUUID())
	if err != nil {
		return nil, err
	}
	now := time.Now()
	return &packetVideo{TrackLocalStaticRTP: track, media: media, veil: cover, others: others, payload: make([]byte, 0, rtpPayload),
		packet:  rtp.Packet{Header: rtp.Header{Version: 2, Marker: true, SequenceNumber: uint16(rand.Uint32())}},
		picture: uint16(rand.Uint32()), started: now, first: rand.Uint32(), keyed: now}, nil
}

// frame publishes a picture with a packet sealed into it, if there is one. The
// caller holds the lock.
func (video *packetVideo) frame(picture, packet []byte, now time.Time) error {
	video.picture++
	payload := append(video.payload[:0], 0x90, 0x80) // one partition from its start, with a picture number
	payload = binary.BigEndian.AppendUint16(payload, 0x8000|video.picture)
	payload = append(payload, picture...)
	if packet != nil {
		payload = video.veil.Seal(payload, packet)
	}
	video.ticks = max(video.ticks+1, now.Sub(video.started).Microseconds()*90/1000)
	video.packet.SequenceNumber++
	video.packet.Timestamp = video.first + uint32(video.ticks)
	video.packet.Payload = payload
	if picture[0]&1 == 0 {
		video.keyed = now
	}
	video.drained = drainedAfter(video.drained, now, len(payload))
	return video.WriteRTP(&video.packet)
}

// send publishes one packet. The service passes a frame on when the next one
// arrives, so an empty one follows unless there is more to send. A key frame goes
// first for whoever is not shown the video yet.
func (video *packetVideo) send(packet []byte, more bool) error {
	picture := vp8Interframe
	if video.media.KeyFrames {
		picture = vp8Keepalive
	}
	video.mu.Lock()
	defer video.mu.Unlock()
	now := time.Now()
	if !video.media.KeyFrames && video.others.need(now) {
		if err := video.frame(vp8Keepalive, nil, now); err != nil {
			return err
		}
	}
	if err := video.frame(picture, packet, now); err != nil || more {
		return err
	}
	return video.frame(vp8Interframe, nil, now)
}

// keep publishes a key frame if it is due and returns when the next one is.
// The rules are those of writeVP8Frames, but data never waits for it.
func (video *packetVideo) keep(requested bool, now time.Time) (bool, time.Time, error) {
	video.mu.Lock()
	defer video.mu.Unlock()
	due := video.keyed.Add(vp8KeepaliveInterval)
	if due.Before(video.drained) {
		due = video.drained
	}
	if latest := video.keyed.Add(vp8KeyframeLatest); due.After(latest) {
		due = latest
	}
	if requested {
		due = video.keyed.Add(vp8KeyframeSpacing)
		if next := video.asked.Add(vp8KeepaliveInterval); due.Before(next) {
			due = next
		}
	}
	if now.Before(due) {
		return requested, due, nil
	}
	err := video.frame(vp8Keepalive, nil, now)
	if err == nil && requested {
		video.asked = now
		err = video.frame(vp8Interframe, nil, now)
	}
	return false, now.Add(vp8KeyframeSpacing), err
}

// keepPackets shows the service the key frames it asks for, and one now and
// then without a request.
func (s *Session) keepPackets() {
	requested := false
	timer := time.NewTimer(0)
	defer timer.Stop()
	for {
		select {
		case <-s.closeCh:
			return
		case <-s.keyframeRequests:
			requested = true
		case <-timer.C:
		}
		var due time.Time
		var err error
		if requested, due, err = s.packets.keep(requested, time.Now()); err != nil {
			s.signalClosedAt(errors.New("telemost: VP8 write failed"), "VP8_WRITE")
			return
		}
		timer.Reset(time.Until(due))
	}
}

// refreshSlots asks for the video of the others again and again.
func (s *Session) refreshSlots() {
	ticker := time.NewTicker(s.cfg.Packets.Refresh)
	defer ticker.Stop()
	for {
		select {
		case <-s.closeCh:
			return
		case <-ticker.C:
			s.sendSetSlots()
		}
	}
}

// claimSpeed tells the service how fast it may send the video of one track.
func (s *Session) claimSpeed(track uint32, done <-chan struct{}) {
	ticker := time.NewTicker(claimInterval)
	defer ticker.Stop()
	claim := []rtcp.Packet{&rtcp.ReceiverEstimatedMaximumBitrate{Bitrate: float32(s.cfg.Packets.Estimate), SSRCs: []uint32{track}}}
	for {
		if subscriber := s.pcSub.Load(); subscriber != nil {
			_ = subscriber.WriteRTCP(claim)
		}
		select {
		case <-done:
			return
		case <-s.closeCh:
			return
		case <-ticker.C:
		}
	}
}

// readPackets takes the packets out of the frames of an incoming track. Their
// order does not matter, so none waits for another.
func (s *Session) readPackets(track vp8PacketReader) {
	number := s.rxTracks.Add(1)
	buffer := make([]byte, 1500)
	var packet rtp.Packet
	var descriptor codecs.VP8Packet
	var last uint16
	started, heard := false, false
	for {
		count, _, err := track.Read(buffer)
		if err != nil {
			s.traceCarrierReadEnd("SUBSCRIBER", err)
			return
		}
		if packet.Unmarshal(buffer[:count]) != nil {
			continue
		}
		message, framed := s.openPacket(&descriptor, &packet)
		s.statsMu.Lock()
		media := &s.mediaStats
		media.RTPReceived++
		if len(packet.Payload) == 0 {
			media.EmptyRTP++
		} else {
			s.liveTracks |= 1 << (number & 63)
		}
		if step := packet.SequenceNumber - last; !started {
			started, last = true, packet.SequenceNumber
		} else if step != 0 && step < 1<<15 {
			media.SequenceGaps += uint64(step - 1)
			last = packet.SequenceNumber
		} else if step != 0 && media.SequenceGaps > 0 {
			media.SequenceGaps-- // It was only late.
		}
		if framed {
			media.FramesReceived++
		}
		if message != nil {
			media.BinaryFrames++
			s.bytesRecv += uint64(len(message))
			s.msgsRecv++
			s.heardAt = time.Now()
		}
		s.statsMu.Unlock()
		if message == nil {
			continue
		}
		if !heard {
			// Two ends share the secret of such a room and each enters it once, so
			// a track that has spoken never passes to another end of ours.
			heard = true
			s.newcomers.heard(number)
		}
		select {
		case s.arrived <- message:
		default:
			s.overrun.Add(1)
		}
	}
}

// openPacket returns the packet inside a video frame, or nothing if it has
// none that was sealed for this room, and whether it was a whole frame.
func (s *Session) openPacket(descriptor *codecs.VP8Packet, packet *rtp.Packet) ([]byte, bool) {
	frame, err := descriptor.Unmarshal(packet.Payload)
	if err != nil || descriptor.S != 1 || descriptor.PID != 0 || !packet.Marker || len(frame) == 0 {
		return nil, false
	}
	picture := vp8Interframe
	if frame[0]&1 == 0 {
		picture = vp8Keepalive
	}
	if len(frame) <= len(picture)+veil.Overhead {
		return nil, true
	}
	message, sealed := s.veil.Open(nil, frame[len(picture):])
	if !sealed || len(message) == 0 {
		return nil, true
	}
	return message, true
}

// Packets is the packet side of a session in ModePackets. It has the methods
// that a packetstream wants of its link.
type Packets struct{ session *Session }

// Packets returns nothing in other modes.
func (s *Session) Packets() *Packets {
	if s.mode != ModePackets {
		return nil
	}
	return &Packets{s}
}

func (packets *Packets) Lanes() int { return 1 }

// Send publishes a packet at once.
func (packets *Packets) Send(_ int, packet []byte, more bool) error {
	session := packets.session
	if session.closed.Load() {
		return ErrClosed
	}
	if len(packet) == 0 || len(packet) > MaxPacket {
		return ErrMessageTooLarge
	}
	if !session.established() {
		return errNotReady
	}
	if err := session.packets.send(packet, more); err != nil {
		session.signalClosedAt(errors.New("telemost: VP8 write failed"), "VP8_WRITE")
		return err
	}
	session.statsMu.Lock()
	session.bytesSent += uint64(len(packet))
	session.msgsSent++
	session.mediaStats.SamplesWritten++
	session.statsMu.Unlock()
	return nil
}

// Recv returns a packet of the other end in the order of arrival. It belongs to
// the caller.
func (packets *Packets) Recv(ctx context.Context) ([]byte, error) {
	select {
	case <-packets.session.closeCh:
		return nil, packets.session.failure()
	default:
	}
	select {
	case packet := <-packets.session.arrived:
		return packet, nil
	case <-ctx.Done():
		return nil, ctx.Err()
	case <-packets.session.closeCh:
		return nil, packets.session.failure()
	}
}

func (packets *Packets) Close() error { return packets.session.Close() }
