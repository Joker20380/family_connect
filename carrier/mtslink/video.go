package mtslink

import (
	"encoding/binary"
	"math/rand/v2"
	"sync"
	"time"

	"github.com/Joker20380/family_connect/carrier/veil"
	"github.com/pion/rtp"
	"github.com/pion/rtp/codecs"
	"github.com/pion/webrtc/v4"
)

const (
	// rtpPayload is what one RTP packet carries at most.
	rtpPayload = 1200 - 12
	// What every RTP packet of a frame begins with, and the first one adds.
	descriptorSize, structureSize, pictureSize = 3, 5, 45

	// MaxPacket is the longest packet that a session takes.
	MaxPacket = rtpPayload - descriptorSize - structureSize - pictureSize - kindSize - veil.Overhead

	// What is sealed begins with its kind.
	kindSize   = 1
	kindEmpty  = 0
	kindPacket = 1

	keyInterval = 2 * time.Second
	keySpacing  = 300 * time.Millisecond
	// keyRest is what the second RTP packet of such a frame carries. Others have
	// only seen frames of 1400 bytes taken for key frames, and no shorter ones.
	keyRest = 250
)

// picture is a whole VP9 key frame, a grey one of 320×180 made by Chromium. The
// service passes a video on from a key frame on, and again from the next one
// after it has lost something. It knows one by a whole picture at the start of
// a frame that needs more than one RTP packet, and never looks behind it. What
// other pictures a later version might show have to be of the same length.
var picture = [pictureSize]byte{
	0x82, 0x49, 0x83, 0x42, 0x50, 0x13, 0xf0, 0x0b, 0x36, 0x20, 0x38, 0x24, 0x1c, 0x19, 0x14,
	0x00, 0x00, 0x50, 0x43, 0xe8, 0xbf, 0x40, 0x00, 0x70, 0x07, 0xb2, 0x22, 0xaa, 0x32, 0x9c,
	0x03, 0x82, 0x97, 0x56, 0x7f, 0x05, 0x1f, 0x71, 0xd6, 0x22, 0x73, 0xcf, 0xac, 0x41, 0x00,
}

// structure tells the size of the picture, as a browser does with a key frame.
var structure = [structureSize]byte{0x10, 320 >> 8, 320 & 0xff, 0, 180}

// video is what a session publishes. Every frame of it is a key frame in two RTP
// packets, each of which has one packet sealed behind the picture or alone. So
// none waits for another, and what is lost costs little but itself.
type video struct {
	*webrtc.TrackLocalStaticRTP
	veil  *veil.Veil
	alone bool // see Media

	mu      sync.Mutex
	open    bool // the frame goes on
	content []byte
	payload []byte
	packet  rtp.Packet
	picture uint16
	started time.Time
	first   uint32 // the timestamp at the start
	ticks   int64  // of the last frame since then
	keyed   time.Time
}

func newVideo(capability webrtc.RTPCodecCapability, cover *veil.Veil, alone bool) (*video, error) {
	track, err := webrtc.NewTrackLocalStaticRTP(capability, hexadecimal(16), hexadecimal(16))
	if err != nil {
		return nil, err
	}
	return &video{TrackLocalStaticRTP: track, veil: cover, alone: alone, started: time.Now(), first: rand.Uint32(), picture: uint16(rand.Uint32()),
		packet: rtp.Packet{Header: rtp.Header{Version: 2, SequenceNumber: uint16(rand.Uint32())}}}, nil
}

// send publishes a packet at once. If no other one follows soon, its frame ends
// with nothing.
func (video *video) send(packet []byte, more bool) error {
	video.mu.Lock()
	defer video.mu.Unlock()
	err := video.publish(kindPacket, packet, video.open || video.alone)
	if err == nil && video.open && !more {
		err = video.publish(kindEmpty, nil, true)
	}
	return err
}

// show publishes a frame that the service is known to take for a key frame, if
// one is due. Otherwise it tells when that will be.
func (video *video) show(requested bool, now time.Time) (shown bool, next time.Time, err error) {
	video.mu.Lock()
	defer video.mu.Unlock()
	next = video.keyed.Add(keyInterval)
	if requested {
		next = video.keyed.Add(keySpacing)
	}
	if now.Before(next) {
		return false, next, nil
	}
	if video.open {
		err = video.publish(kindEmpty, nil, true)
	}
	if err == nil {
		err = video.publish(kindEmpty, make([]byte, MaxPacket), false)
	}
	if err == nil {
		err = video.publish(kindEmpty, make([]byte, keyRest), true)
	}
	video.keyed = now
	return true, now.Add(keyInterval), err
}

// publish sends one RTP packet, the first one of a frame unless one is open.
// The caller holds the lock.
func (video *video) publish(kind byte, content []byte, last bool) error {
	flags := byte(0x91) // a picture number, frames of any order, no layer above
	if last {
		flags |= 0x04
	}
	if !video.open {
		flags |= 0x0a // the start of a frame that tells its size
		video.picture++
		video.ticks = max(video.ticks+1, time.Since(video.started).Microseconds()*90/1000)
		video.packet.Timestamp = video.first + uint32(video.ticks)
	}
	payload := binary.BigEndian.AppendUint16(append(video.payload[:0], flags), 0x8000|video.picture)
	if !video.open {
		payload = append(append(payload, structure[:]...), picture[:]...)
	}
	video.content = append(append(video.content[:0], kind), content...)
	video.payload = video.veil.Seal(payload, video.content)
	video.open = !last
	video.packet.SequenceNumber++
	video.packet.Marker = last
	video.packet.Payload = video.payload
	return video.WriteRTP(&video.packet)
}

// unpack takes the packet out of an RTP packet, if there is one. It reports
// false for what nobody has made who knows the secret.
func unpack(cover *veil.Veil, descriptor *codecs.VP9Packet, payload []byte) ([]byte, bool) {
	sealed, err := descriptor.Unmarshal(payload)
	if err == nil && descriptor.B {
		sealed = sealed[min(pictureSize, len(sealed)):]
	}
	content, ours := cover.Open(nil, sealed)
	if err != nil || !ours || len(content) == 0 {
		return nil, false
	}
	if content[0] != kindPacket || len(content) == kindSize {
		return nil, true
	}
	return content[kindSize:], true
}
