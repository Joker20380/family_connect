package telemost

import (
	"bytes"
	"encoding/binary"

	"github.com/Joker20380/family_connect/carrier/veil"
	"github.com/pion/webrtc/v4"
)

var (
	// vp8Keepalive is a minimal decodable VP8 keyframe (20 bytes).
	vp8Keepalive = []byte{
		0x30, 0x01, 0x00, 0x9d, 0x01, 0x2a, 0x10, 0x00,
		0x10, 0x00, 0x00, 0x47, 0x08, 0x85, 0x85, 0x88,
		0x99, 0x84, 0x88, 0xfc,
	}
	// vp8Interframe is a minimal decodable VP8 interframe (17 bytes). It heads
	// every data frame; alone it carries nothing and receivers ignore it.
	vp8Interframe = []byte{
		0xb1, 0x01, 0x00, 0x08, 0x11, 0x18, 0x00, 0x18,
		0x00, 0x18, 0x58, 0x2f, 0xf4, 0x00, 0x08, 0x00,
		0x00,
	}
)

func encodeVP8DataFrame(fragment []byte) []byte {
	out := make([]byte, 0, len(vp8Interframe)+len(fragment))
	out = append(out, vp8Interframe...)
	out = append(out, fragment...)
	return out
}

// decodeVP8Frame returns the carried fragment for a data frame, sealed or not,
// or (nil, false) for keepalive frames and unrecognised payloads.
func decodeVP8Frame(frame []byte) ([]byte, bool) {
	if len(frame) < 1 {
		return nil, false
	}
	switch frame[0] {
	case vp8Interframe[0]:
		if len(frame) < len(vp8Interframe)+fragmentHeaderLen || len(frame) > len(vp8Interframe)+fragmentHeaderLen+maxFragmentPayload+veil.Overhead || !bytes.HasPrefix(frame, vp8Interframe) {
			return nil, false
		}
		return frame[len(vp8Interframe):], true
	case vp8Keepalive[0]:
		return nil, false // keepalive / self-echo keyframe
	default:
		return nil, false
	}
}

// requestsKeyframe reports whether a compound RTCP packet carries a picture
// loss indication (RFC 4585) or a full intra request (RFC 5104).
func requestsKeyframe(compound []byte) bool {
	for len(compound) >= 4 {
		format, kind := compound[0]&0x1f, compound[1]
		if kind == 206 && (format == 1 || format == 4) {
			return true
		}
		size := 4 * (int(binary.BigEndian.Uint16(compound[2:])) + 1)
		if size > len(compound) {
			return false
		}
		compound = compound[size:]
	}
	return false
}

// newVP8Track creates the local VP8 track published by the carrier. The service
// reads its names, so they are as random as those of any other camera.
func newVP8Track() (*webrtc.TrackLocalStaticSample, error) {
	return webrtc.NewTrackLocalStaticSample(
		webrtc.RTPCodecCapability{MimeType: webrtc.MimeTypeVP8, ClockRate: 90000},
		newUUID(),
		newUUID(),
	)
}
