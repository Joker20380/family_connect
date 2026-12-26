package telemost

import (
	"bytes"
	"context"
	"crypto/sha256"
	"fmt"
	"math/rand/v2"
	"slices"
	"strings"
	"testing"
	"testing/synctest"
	"time"

	"github.com/Joker20380/family_connect/carrier/packetstream"
	"github.com/Joker20380/family_connect/carrier/veil"
	"github.com/pion/interceptor"
	"github.com/pion/rtp"
	"github.com/pion/rtp/codecs"
	"github.com/pion/webrtc/v4"
)

var _ packetstream.Link = (*Packets)(nil)

var packetRoom = Config{RoomURL: "local-test", Mode: ModePackets, Secret: veil.Secret("dedicated-packets", strings.Repeat("ab", 32))}

// packetSession is a session in ModePackets that publishes to memory. It has
// shown its video to another participant already.
func packetSession(test *testing.T, media PacketMedia) (*Session, *[]*rtp.Packet) {
	test.Helper()
	config := packetRoom
	config.Packets = media
	session, err := New(test.Context(), config)
	if err != nil {
		test.Fatal(err)
	}
	track, err := session.newTrack()
	if err != nil {
		test.Fatal(err)
	}
	published := &[]*rtp.Packet{}
	writer := interceptor.RTPWriterFunc(func(header *rtp.Header, payload []byte, _ interceptor.Attributes) (int, error) {
		*published = append(*published, (&rtp.Packet{Header: *header, Payload: payload}).Clone())
		return len(payload), nil
	})
	if _, err := track.Bind(lossTrackContext{writer: lossTrackWriter{writer}}); err != nil {
		test.Fatal(err)
	}
	session.pubReady.Store(true)
	session.subReady.Store(true)
	session.maybeConnected()
	acquaint(session)
	return session, published
}

func TestEveryPacketIsAFrameOfItsOwn(test *testing.T) {
	for name, media := range map[string]PacketMedia{"changes": {}, "key frames": {KeyFrames: true}} {
		test.Run(name, func(test *testing.T) {
			synctest.Test(test, func(test *testing.T) {
				session, published := packetSession(test, media)
				defer session.Close()
				picture := vp8Interframe
				if media.KeyFrames {
					picture = vp8Keepalive
				}
				session.packets.picture = 0x7ffd
				link := session.Packets()
				memory := make([]byte, MaxPacket)
				var sent [][]byte
				for index, size := range []int{MaxPacket, 1, 700, MaxPacket, 40} {
					packet := memory[:size]
					for position := range packet {
						packet[position] = byte(index)
					}
					sent = append(sent, bytes.Clone(packet))
					if err := link.Send(0, packet, index < 4); err != nil {
						test.Fatal(err)
					}
					if index == 2 {
						time.Sleep(time.Second)
					}
				}
				frames := *published
				if len(frames) != len(sent)+1 {
					test.Fatalf("%d frames for %d packets, one empty frame has to follow the last", len(frames), len(sent))
				}
				var assembly vp8FrameState
				var descriptor codecs.VP8Packet
				for index, frame := range frames {
					if len(frame.Payload) > rtpPayload || !frame.Marker {
						test.Fatalf("frame %d of %d bytes does not end with its packet", index, len(frame.Payload))
					}
					if index > 0 && frame.SequenceNumber != frames[index-1].SequenceNumber+1 {
						test.Fatal("sequence numbers are not in a row")
					}
					whole := assembly.process(frame)
					if _, err := descriptor.Unmarshal(frame.Payload); err != nil || descriptor.PictureID != uint16(0x7ffd+index+1)&0x7fff {
						test.Fatalf("frame %d has picture number %d: %v", index, descriptor.PictureID, err)
					}
					if index == len(sent) {
						if !bytes.Equal(whole, vp8Interframe) {
							test.Fatalf("the last frame is not an empty one: %x", whole)
						}
						break
					}
					if !bytes.HasPrefix(whole, picture) || len(whole) != len(picture)+len(sent[index])+veil.Overhead {
						test.Fatalf("frame %d is no picture with a packet", index)
					}
					if opened, ok := session.veil.Open(nil, whole[len(picture):]); !ok || !bytes.Equal(opened, sent[index]) {
						test.Fatalf("packet %d cannot be read", index)
					}
					if len(sent[index]) > 1 && bytes.Contains(whole, sent[index]) {
						test.Fatalf("the service reads packet %d", index)
					}
				}
				// The clock of the video follows the real one and never stands.
				for index, wanted := range []uint32{1, 1, 90_000 - 3, 1, 1} {
					if step := frames[index+1].Timestamp - frames[index].Timestamp; step != wanted {
						test.Errorf("the video clock moved by %d after frame %d, not by %d", step, index, wanted)
					}
				}
			})
		})
	}
}

func TestPacketsAreReadInTheOrderOfArrival(test *testing.T) {
	sender, published := packetSession(test, PacketMedia{})
	defer sender.Close()
	stranger, strange := packetSession(test, PacketMedia{KeyFrames: true})
	defer stranger.Close()
	other, err := veil.New("another secret", "local-test")
	if err != nil {
		test.Fatal(err)
	}
	stranger.packets.veil = other
	receiver, _ := packetSession(test, PacketMedia{})
	reading, stop := context.WithCancel(test.Context())
	defer func() { stop(); receiver.Close() }()

	link := sender.Packets()
	for index := range 8 {
		if err := link.Send(0, []byte{byte(index)}, true); err != nil {
			test.Fatal(err)
		}
	}
	if err := stranger.Packets().Send(0, []byte("not ours"), false); err != nil {
		test.Fatal(err)
	}
	frames := *published
	long := (&packetTrack{sequence: 900}).frame(encodeVP8DataFrame(make([]byte, 3000)))
	reader := &idleRTPReader{ctx: reading, packets: make(chan []byte, 64)}
	receiver.startWorker(func() { receiver.readPackets(reader) })
	// Two are lost, one comes twice and one far too late. In between there is
	// video of others, which cannot be read.
	for _, packet := range slices.Concat(frames[:1], frames[3:5], long, frames[1:2], *strange, frames[4:5], frames[6:],
		[]*rtp.Packet{{Header: rtp.Header{Version: 2, SequenceNumber: frames[7].SequenceNumber + 1}}}) {
		raw, err := packet.Marshal()
		if err != nil {
			test.Fatal(err)
		}
		reader.packets <- raw
	}
	var received []byte
	for range 7 {
		packet, err := receiver.Packets().Recv(test.Context())
		if err != nil || len(packet) != 1 {
			test.Fatal(packet, err)
		}
		received = append(received, packet[0])
	}
	if !bytes.Equal(received, []byte{0, 3, 4, 1, 4, 6, 7}) {
		test.Fatalf("received %v", received)
	}
	stop()
	receiver.Close()
	if _, err := receiver.Packets().Recv(test.Context()); err == nil {
		test.Fatal("a closed session still receives")
	}
	if stats := receiver.Stats(); stats.MessagesRecv != 7 || stats.Media.BinaryFrames != 7 || stats.Media.EmptyRTP != 1 {
		test.Fatalf("%+v", stats.Media)
	}
}

func TestSlowReaderLosesPacketsInsteadOfTheSession(test *testing.T) {
	sender, published := packetSession(test, PacketMedia{})
	defer sender.Close()
	receiver, _ := packetSession(test, PacketMedia{})
	reading, stop := context.WithCancel(test.Context())
	defer func() { stop(); receiver.Close() }()
	for range packetQueue + 100 {
		if err := sender.Packets().Send(0, []byte("packet"), true); err != nil {
			test.Fatal(err)
		}
	}
	server := &mediaServer{packets: make(chan []byte, len(*published)), done: reading.Done()}
	receiver.startWorker(func() { receiver.readPackets(server) })
	for _, packet := range *published {
		raw, err := packet.Marshal()
		if err != nil {
			test.Fatal(err)
		}
		server.packets <- raw
	}
	for receiver.Stats().MessagesRecv < uint64(len(*published)) {
		time.Sleep(time.Millisecond)
	}
	for receiver.overrun.Load() < 100 {
		time.Sleep(time.Millisecond)
	}
	if stats := receiver.Stats(); stats.ReceiveQueueDepth != packetQueue || receiver.closed.Load() {
		test.Fatalf("%d packets wait, closed %v", stats.ReceiveQueueDepth, receiver.closed.Load())
	}
}

// TestKeyframesBetweenPackets: the service gets key frames when it asks and now
// and then, but packets never wait for them.
func TestKeyframesBetweenPackets(test *testing.T) {
	for _, scenario := range []struct {
		name  string
		media PacketMedia
		run   func(session *Session)
		keys  []time.Duration
	}{
		{"idle", PacketMedia{}, func(*Session) { time.Sleep(6500 * time.Millisecond) }, []time.Duration{2 * time.Second, 4 * time.Second, 6 * time.Second}},
		{"load", PacketMedia{}, func(session *Session) {
			for range 24_000 { // 9 Mbit/s for 24 s
				_ = session.Packets().Send(0, make([]byte, MaxPacket), true)
				time.Sleep(time.Millisecond)
			}
		}, []time.Duration{10 * time.Second, 20 * time.Second}},
		{"load of key frames", PacketMedia{KeyFrames: true}, func(session *Session) {
			for range 24_000 {
				_ = session.Packets().Send(0, make([]byte, MaxPacket), true)
				time.Sleep(time.Millisecond)
			}
			time.Sleep(3 * time.Second)
		}, []time.Duration{26 * time.Second}},
		{"acknowledgements", PacketMedia{}, func(session *Session) {
			for range 650 {
				_ = session.Packets().Send(0, make([]byte, 40), false)
				time.Sleep(10 * time.Millisecond)
			}
		}, []time.Duration{2 * time.Second, 4 * time.Second, 6 * time.Second}},
		{"requests", PacketMedia{}, func(session *Session) {
			time.Sleep(500 * time.Millisecond)
			for range 30 { // answered at once, then every 2 s
				select {
				case session.keyframeRequests <- struct{}{}:
				default:
				}
				time.Sleep(100 * time.Millisecond)
			}
		}, []time.Duration{500 * time.Millisecond, 2500 * time.Millisecond}},
	} {
		test.Run(scenario.name, func(test *testing.T) {
			synctest.Test(test, func(test *testing.T) {
				session, published := packetSession(test, scenario.media)
				first := session.packets.first
				session.startWorker(session.writerLoop)
				scenario.run(session)
				session.Close()
				var keys []time.Duration
				var assembly vp8FrameState
				for _, packet := range *published {
					if bytes.Equal(assembly.process(packet), vp8Keepalive) {
						keys = append(keys, (time.Duration(packet.Timestamp-first) * time.Second / 90_000).Round(time.Millisecond))
					}
				}
				if !slices.EqualFunc(keys, scenario.keys, func(got, wanted time.Duration) bool { return (got - wanted).Abs() <= 10*time.Millisecond }) {
					test.Fatalf("key frames at %v, wanted %v", keys, scenario.keys)
				}
			})
		})
	}
}

// TestKeyframeGoesBeforePacketsForANewcomer: every track is a participant.
func TestKeyframeGoesBeforePacketsForANewcomer(test *testing.T) {
	for name, scenario := range map[string]struct {
		media  PacketMedia
		wanted string
	}{
		"changes":    {PacketMedia{}, "key data empty data empty key data empty key data empty data empty key data empty"},
		"key frames": {PacketMedia{KeyFrames: true}, strings.TrimSpace(strings.Repeat("data empty ", 6))},
	} {
		test.Run(name, func(test *testing.T) {
			synctest.Test(test, func(test *testing.T) {
				session, published := packetSession(test, scenario.media)
				session.newcomers = newcomers{}
				defer session.Close()
				say := func() {
					if err := session.Packets().Send(0, []byte("packet"), false); err != nil {
						test.Fatal(err)
					}
				}
				say()
				say() // too soon for another key frame
				time.Sleep(vp8KeyframeSpacing)
				say() // nobody has answered yet
				other, answers := packetSession(test, PacketMedia{})
				defer other.Close()
				if err := other.Packets().Send(0, []byte("answer"), true); err != nil {
					test.Fatal(err)
				}
				answer, err := (*answers)[0].Marshal()
				if err != nil {
					test.Fatal(err)
				}
				reading, stop := context.WithCancel(test.Context())
				defer stop()
				var tracks [2]*idleRTPReader
				for index := range tracks {
					tracks[index] = &idleRTPReader{ctx: reading, packets: make(chan []byte, 8)}
					session.startWorker(func() { session.readPackets(tracks[index]) })
				}
				for _, track := range []int{0, 0, 1} { // one answers twice, then another
					tracks[track].packets <- answer
					if _, err := session.Packets().Recv(test.Context()); err != nil {
						test.Fatal(err)
					}
					time.Sleep(vp8KeyframeSpacing)
					say()
				}
				stop()
				var frames []string
				var assembly vp8FrameState
				for _, packet := range *published {
					switch frame := assembly.process(packet); {
					case bytes.Equal(frame, vp8Keepalive):
						frames = append(frames, "key")
					case bytes.Equal(frame, vp8Interframe):
						frames = append(frames, "empty")
					default:
						frames = append(frames, "data")
					}
				}
				if got := strings.Join(frames, " "); got != scenario.wanted {
					test.Fatalf("published %s, wanted %s", got, scenario.wanted)
				}
			})
		})
	}
}

func TestPacketModeRefusesWhatItCannotCarry(test *testing.T) {
	for name, change := range map[string]func(*Config){
		"no secret":       func(config *Config) { config.Secret = "" },
		"open format":     func(config *Config) { config.Bilingual = true },
		"negative speed":  func(config *Config) { config.Packets.Estimate = -1 },
		"hasty requests":  func(config *Config) { config.Packets.Refresh = time.Millisecond },
		"negative period": func(config *Config) { config.Packets.Refresh = -time.Second },
	} {
		config := packetRoom
		change(&config)
		if session, err := New(test.Context(), config); err == nil {
			session.Close()
			test.Errorf("%s: accepted", name)
		}
	}
	session, published := packetSession(test, PacketMedia{})
	defer session.Close()
	for _, packet := range [][]byte{nil, make([]byte, MaxPacket+1)} {
		if session.Packets().Send(0, packet, false) == nil {
			test.Errorf("a packet of %d bytes was accepted", len(packet))
		}
	}
	if session.SendContext(test.Context(), []byte("message")) == nil {
		test.Error("a message was accepted")
	}
	if _, err := session.Recv(test.Context()); err == nil {
		test.Error("a message came out")
	}
	if len(*published) != 0 {
		test.Errorf("%d frames were published", len(*published))
	}
	early, err := New(test.Context(), packetRoom)
	if err != nil {
		test.Fatal(err)
	}
	if early.Packets().Send(0, []byte("too early"), false) == nil {
		test.Error("a packet left before the room was joined")
	}
	early.Close()
	if early.Packets().Send(0, []byte("too late"), false) == nil {
		test.Error("a packet left after the end")
	}
	messages, err := New(test.Context(), Config{RoomURL: "local-test"})
	if err != nil {
		test.Fatal(err)
	}
	defer messages.Close()
	if messages.Packets() != nil {
		test.Error("a session of messages offers packets")
	}
}

// TestFeedbackIsNegotiated: the service learns from the answer of the session
// which reports it will get.
func TestFeedbackIsNegotiated(test *testing.T) {
	service, err := newWebRTCAPI()
	if err != nil {
		test.Fatal(err)
	}
	for name, item := range map[string]struct {
		media    PacketMedia
		arrivals bool
	}{
		"arrival of every packet": {PacketMedia{}, true},
		"a claimed speed":         {PacketMedia{Estimate: 20_000_000, Repair: true}, false},
	} {
		test.Run(name, func(test *testing.T) {
			config := packetRoom
			config.Packets = item.media
			session, err := New(test.Context(), config)
			if err != nil {
				test.Fatal(err)
			}
			defer session.Close()
			api, err := session.webRTCAPI()
			if err != nil {
				test.Fatal(err)
			}
			offering, err := service.NewPeerConnection(webrtc.Configuration{})
			if err != nil {
				test.Fatal(err)
			}
			defer offering.Close()
			camera, err := newVP8Track()
			if err != nil {
				test.Fatal(err)
			}
			if _, err := offering.AddTrack(camera); err != nil {
				test.Fatal(err)
			}
			offer, err := offering.CreateOffer(nil)
			if err != nil {
				test.Fatal(err)
			}
			answering, err := api.NewPeerConnection(webrtc.Configuration{})
			if err != nil {
				test.Fatal(err)
			}
			defer answering.Close()
			if err := answering.SetRemoteDescription(offer); err != nil {
				test.Fatal(err)
			}
			answer, err := answering.CreateAnswer(nil)
			if err != nil {
				test.Fatal(err)
			}
			if strings.Contains(answer.SDP, "transport-cc") != item.arrivals || !strings.Contains(answer.SDP, "goog-remb") || !strings.Contains(answer.SDP, "nack") {
				test.Fatalf("answer to the service:\n%s", answer.SDP)
			}
		})
	}
}

// TestStreamOverPacketsOfARoom sends in both directions at once through the
// model of the service, which holds the last frame back and loses packets.
func TestStreamOverPacketsOfARoom(test *testing.T) {
	for name, media := range map[string]PacketMedia{"changes": {}, "key frames": {KeyFrames: true}} {
		test.Run(name, func(test *testing.T) {
			test.Parallel()
			ctx, cancel := context.WithTimeout(test.Context(), 60*time.Second)
			defer cancel()
			path := steadyPath
			path.loss, path.floor, path.patience = .03, path.ceiling, time.Minute
			config := packetRoom
			config.Packets = media
			left, right, _, _ := mediaPairOf(test, ctx, path, 0, [2]Config{config, config}, [2]func(*rtp.Packet){})
			var streams []*packetstream.Stream
			for _, session := range []*Session{left, right} {
				stream, err := packetstream.New(ctx, session.Packets(), packetstream.Config{Packet: MaxPacket, Window: 1 << 20, Start: 1_500_000 / 8, Ceiling: 20_000_000 / 8, MaxAge: 20 * time.Second})
				if err != nil {
					test.Fatal(err)
				}
				test.Cleanup(func() { stream.Close() }) // after the end of the model
				streams = append(streams, stream)
			}
			const size = 2 << 20
			failures := make(chan error, 4)
			for index, stream := range streams {
				data := make([]byte, size)
				rand.NewChaCha8([32]byte{byte(index)}).Read(data)
				go func() {
					for offset := 0; offset < size; offset += 16 << 10 {
						if err := stream.SendContext(ctx, data[offset:offset+16<<10]); err != nil {
							failures <- err
							return
						}
					}
					failures <- nil
				}()
				go func() {
					seen, received := sha256.New(), 0
					for received < size {
						block, err := streams[1-index].Recv(ctx)
						if err != nil {
							failures <- err
							return
						}
						received += len(block)
						seen.Write(block)
					}
					if sum := sha256.Sum256(data); !bytes.Equal(seen.Sum(nil), sum[:]) {
						failures <- fmt.Errorf("the bytes of direction %d changed", index)
						return
					}
					failures <- nil
				}()
			}
			started := time.Now()
			for range cap(failures) {
				if err := <-failures; err != nil {
					test.Fatal(err)
				}
			}
			speed := float64(size) * 8 / 1e6 / time.Since(started).Seconds()
			stats, media := streams[0].Stats(), left.Stats().Media
			test.Logf("%.1f Mbit/s in each direction, %d of %d packets sent again, %d numbers missing", speed, stats.Retransmissions, stats.DataSent, media.SequenceGaps)
			if speed < 2.5 { // of 6, with the search at the start
				test.Errorf("%.1f Mbit/s", speed)
			}
		})
	}
}
