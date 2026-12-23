package telemost

import (
	"context"
	"testing"
	"time"

	"github.com/pion/rtp"
	"github.com/pion/rtp/codecs"
	"github.com/pion/webrtc/v4"
)

func negotiateLocal(test *testing.T, ctx context.Context, offerer, answerer *webrtc.PeerConnection) {
	test.Helper()
	for index, peer := range []*webrtc.PeerConnection{offerer, answerer} {
		describe := func() (webrtc.SessionDescription, error) { return peer.CreateOffer(nil) }
		other := answerer
		if index == 1 {
			describe = func() (webrtc.SessionDescription, error) { return peer.CreateAnswer(nil) }
			other = offerer
		}
		description, err := describe()
		if err != nil {
			test.Fatal(err)
		}
		gathered := webrtc.GatheringCompletePromise(peer)
		if err := peer.SetLocalDescription(description); err != nil {
			test.Fatal(err)
		}
		select {
		case <-gathered:
		case <-ctx.Done():
			test.Fatal(ctx.Err())
		}
		if err := other.SetRemoteDescription(*peer.LocalDescription()); err != nil {
			test.Fatal(err)
		}
	}
}

func TestAudienceCountsVideoOfOtherParticipants(test *testing.T) {
	ctx, cancel := context.WithTimeout(context.Background(), 20*time.Second)
	defer cancel()
	receiver := testSession(test)
	receiver.cfg.MaxVideoTracks = 3
	room, err := webrtc.NewPeerConnection(webrtc.Configuration{})
	if err != nil {
		test.Fatal(err)
	}
	test.Cleanup(func() { room.Close() })
	device, err := webrtc.NewPeerConnection(webrtc.Configuration{})
	if err != nil {
		test.Fatal(err)
	}
	receiver.pcSub.Store(device)
	device.OnTrack(receiver.onSubscriberTrack)
	names := []string{"empty", "own", "gateway", "excess"}
	tracks := map[string]*webrtc.TrackLocalStaticRTP{}
	for _, name := range names {
		if tracks[name], err = webrtc.NewTrackLocalStaticRTP(webrtc.RTPCodecCapability{MimeType: webrtc.MimeTypeVP8}, name, name); err != nil {
			test.Fatal(err)
		}
		if _, err := room.AddTrack(tracks[name]); err != nil {
			test.Fatal(err)
		}
	}
	connected := make(chan struct{})
	room.OnConnectionStateChange(func(state webrtc.PeerConnectionState) {
		if state == webrtc.PeerConnectionStateConnected {
			close(connected)
		}
	})
	negotiateLocal(test, ctx, room, device)
	select {
	case <-connected:
	case <-ctx.Done():
		test.Fatal(ctx.Err())
	}

	own, err := encodeFragments(receiver.senderID, 1, []byte("returned by the room"))
	if err != nil {
		test.Fatal(err)
	}
	frames := map[string][]byte{"own": encodeVP8DataFrame(own[0]), "gateway": vp8Keepalive, "excess": vp8Keepalive}
	sequence := uint16(100)
	show := func(name string) {
		packet := &rtp.Packet{Header: rtp.Header{Version: 2, SequenceNumber: sequence, Timestamp: uint32(sequence) * 3000, Marker: true}}
		if frames[name] != nil {
			packet.Payload = (&codecs.VP8Payloader{}).Payload(1200, frames[name])[0]
		}
		sequence++
		if err := tracks[name].WriteRTP(packet); err != nil {
			test.Fatal(err)
		}
	}
	for _, step := range []struct {
		name                    string
		tracks, refused, frames uint64
	}{
		{"empty", 0, 0, 0},
		{"own", 0, 0, 1},
		{"gateway", 1, 0, 2},
		{"excess", 1, 1, 2},
	} {
		show(step.name)
		var tracks, refused, frames uint64
		for {
			received := receiver.Stats().Media.RTPReceived
			tracks, refused, frames = receiver.Audience()
			if received+refused >= uint64(sequence-100) && tracks == step.tracks && refused == step.refused && frames == step.frames {
				break
			}
			select {
			case <-time.After(5 * time.Millisecond):
			case <-ctx.Done():
				test.Fatalf("%s: tracks=%d refused=%d frames=%d, expected %+v", step.name, tracks, refused, frames, step)
			}
		}
	}
}
