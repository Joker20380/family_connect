package telemost

import (
	"bytes"
	"context"
	"math/rand"
	"sort"
	"strconv"
	"testing"
	"time"

	"github.com/Joker20380/family_connect/carrier/reliablestream"
	"github.com/pion/rtp"
	"github.com/pion/rtp/codecs"
)

// packetTrack cuts frames and messages into the RTP packets of one track.
type packetTrack struct {
	sender    uint32
	message   uint32
	sequence  uint16
	timestamp uint32
	payloader codecs.VP8Payloader
}

func (track *packetTrack) frame(data []byte) []*rtp.Packet {
	track.timestamp += 3000
	payloads := track.payloader.Payload(1188, data)
	packets := make([]*rtp.Packet, len(payloads))
	for index, payload := range payloads {
		packets[index] = &rtp.Packet{Header: rtp.Header{Version: 2, SequenceNumber: track.sequence, Timestamp: track.timestamp, Marker: index == len(payloads)-1}, Payload: payload}
		track.sequence++
	}
	return packets
}

// send returns the packets of one message, a slice for each of its frames.
func (track *packetTrack) send(test testing.TB, payload []byte) [][]*rtp.Packet {
	test.Helper()
	track.message++
	fragments, err := encodeFragments(track.sender, track.message, payload)
	if err != nil {
		test.Fatal(err)
	}
	frames := make([][]*rtp.Packet, len(fragments))
	for index, fragment := range fragments {
		frames[index] = track.frame(encodeVP8DataFrame(fragment))
	}
	return frames
}

// trackSession is a session that reads one track.
type trackSession struct {
	*Session
	test   *testing.T
	ctx    context.Context
	reader *idleRTPReader
}

func newTrackSession(test *testing.T) *trackSession {
	test.Helper()
	ctx, cancel := context.WithTimeout(context.Background(), 20*time.Second)
	session, err := New(ctx, Config{RoomURL: "local-test"})
	if err != nil {
		cancel()
		test.Fatal(err)
	}
	test.Cleanup(func() { cancel(); session.Close() })
	reader := &idleRTPReader{ctx: ctx, packets: make(chan []byte, 256)}
	session.startWorker(func() { session.readVP8Track(reader) })
	return &trackSession{session, test, ctx, reader}
}

// push puts packets on the track.
func (session *trackSession) push(packets ...*rtp.Packet) {
	for _, packet := range packets {
		raw, err := packet.Marshal()
		if err != nil {
			session.test.Error(err)
		}
		session.reader.packets <- raw
	}
}

// expect receives the next message.
func (session *trackSession) expect(wanted []byte) {
	session.test.Helper()
	received, err := session.Recv(session.ctx)
	if err != nil || !bytes.Equal(received, wanted) {
		session.test.Fatalf("received %d bytes instead of %d: %v", len(received), len(wanted), err)
	}
}

// TestLostPacketHoldsOnlyItsMessage: what was sent after a missing packet
// arrives without it, and the packet can still complete its own message until
// it is given up.
func TestLostPacketHoldsOnlyItsMessage(test *testing.T) {
	for _, sequence := range []uint16{100, 65530} {
		for _, late := range []bool{true, false} {
			name := strconv.Itoa(int(sequence)) + "/given up"
			if late {
				name = strconv.Itoa(int(sequence)) + "/late"
			}
			test.Run(name, func(test *testing.T) {
				test.Parallel()
				session := newTrackSession(test)
				track := &packetTrack{sender: session.senderID + 1, sequence: sequence}
				damaged, twoFrames, short := bytes.Repeat([]byte{1}, 3000), bytes.Repeat([]byte{2}, 12000), []byte("sent last")
				started := time.Now()
				session.push(track.frame(vp8Keepalive)...)
				held := track.send(test, damaged)[0]
				if len(held) != 3 {
					test.Fatal("fixture requires three packets")
				}
				session.push(held[0], held[2])
				frames := track.send(test, twoFrames)
				session.push(frames[0]...)
				session.push(frames[0]...) // the network repeats a frame that has already left
				session.push(frames[1]...)
				session.push(track.send(test, short)[0]...)
				session.expect(twoFrames)
				session.expect(short)
				if waited := time.Since(started); waited >= reorderGapTimeout {
					test.Fatalf("complete messages waited %v for a packet of another one", waited)
				}
				gaps := func() uint64 { return session.Stats().Media.SequenceGaps }
				if late {
					session.push(held[1])
					session.expect(damaged)
				} else {
					for gaps() == 0 && session.ctx.Err() == nil {
						time.Sleep(10 * time.Millisecond)
					}
					session.push(held[1])
				}
				after := []byte("after the gap")
				session.push(track.send(test, after)[0]...)
				session.expect(after)
				if missing := gaps(); late && missing != 0 || !late && missing != 1 {
					test.Fatalf("%d gaps counted", missing)
				}
				if assembly := session.Stats().Delivery.Assembly; assembly.Duplicate != 0 || assembly.Recent != 0 {
					test.Fatalf("a repeated frame reached the messages: %+v", assembly)
				}
			})
		}
	}
}

// TestLatePacketDoesNotCloseTheSession receives short messages, such as
// acknowledgements, while a packet is missing. Held back until it came, they
// would all be released at once, and a full receive queue closes the session.
func TestLatePacketDoesNotCloseTheSession(test *testing.T) {
	test.Parallel()
	session := newTrackSession(test)
	track := &packetTrack{sender: session.senderID + 1, sequence: 100}
	held := track.send(test, make([]byte, 3000))[0]
	var behind []*rtp.Packet
	for range reorderWindow - 8 {
		behind = append(behind, track.send(test, []byte("acknowledgement"))[0]...)
	}
	last := track.send(test, []byte("last"))[0]
	go func() {
		session.push(held[0], held[2])
		for _, packet := range behind {
			session.push(packet)
			time.Sleep(2 * time.Millisecond)
		}
		session.push(held[1])
		session.push(last...)
	}()
	for received := 0; ; received++ {
		data, err := session.Recv(session.ctx)
		if err != nil {
			test.Fatalf("closed after %d messages: %v", received, err)
		}
		if string(data) == "last" {
			return
		}
		time.Sleep(100 * time.Microsecond) // the owner of the session reads one message at a time
	}
}

// TestEarlyFramesSurviveRandomNetworks loses, delays and repeats packets at
// random. Every message whose packets all arrive is delivered exactly once.
func TestEarlyFramesSurviveRandomNetworks(test *testing.T) {
	random := rand.New(rand.NewSource(20261223))
	type arrival struct {
		packet   *rtp.Packet
		position int
	}
	delivered, damaged, ahead := 0, 0, 0
	for round := range 400 {
		buffer := newReorderBuffer()
		received := make(map[string]int)
		assembler := newReassembler(1, func(data []byte) { received[string(data)]++ })
		assemble := func(state *vp8FrameState) func(*rtp.Packet) {
			return func(packet *rtp.Packet) {
				if fragment, valid := decodeVP8Frame(state.process(packet)); valid {
					assembler.ingest(fragment)
				}
			}
		}
		deliver, early := assemble(&vp8FrameState{}), assemble(&vp8FrameState{})
		buffer.ahead = func(packet *rtp.Packet) { ahead++; early(packet) }
		track := &packetTrack{sender: 2, sequence: uint16(random.Intn(1 << 16)), timestamp: random.Uint32()}
		buffer.push(track.frame(vp8Keepalive)[0], deliver)
		wanted := make(map[string]bool)
		var arrivals []arrival
		for position := 0; position < reorderWindow-32; {
			payload := make([]byte, 1+random.Intn(16384))
			random.Read(payload)
			whole := true
			for _, frame := range track.send(test, payload) {
				for _, packet := range frame {
					position++
					if random.Float64() < .02 {
						whole = false
						continue
					}
					at := position
					if random.Float64() < .1 {
						at += random.Intn(60)
					}
					arrivals = append(arrivals, arrival{packet, at})
					if random.Float64() < .05 {
						arrivals = append(arrivals, arrival{packet, at + random.Intn(60)})
					}
				}
			}
			wanted[string(payload)] = whole
		}
		sort.SliceStable(arrivals, func(i, j int) bool { return arrivals[i].position < arrivals[j].position })
		for _, arrival := range arrivals {
			if !buffer.gapSince.IsZero() { // as late as a repeated packet may be
				buffer.gapSince = time.Now().Add(-time.Duration(random.Intn(540)) * time.Millisecond)
			}
			buffer.push(arrival.packet, deliver)
			if len(buffer.pkts) > reorderWindow || len(buffer.free) > reorderWindow+1 {
				test.Fatal("reorder memory bound exceeded")
			}
		}
		for payload, whole := range wanted {
			count := received[payload]
			if whole && count != 1 || !whole && count != 0 {
				test.Fatalf("round %d: a message with all packets here = %v was delivered %d times", round, whole, count)
			}
			if whole {
				delivered++
			} else {
				damaged++
			}
		}
		if len(received) > len(wanted) {
			test.Fatalf("round %d: %d messages delivered, %d sent", round, len(received), len(wanted))
		}
	}
	if damaged == 0 || ahead == 0 {
		test.Fatal("fixture lost nothing")
	}
	test.Logf("%d messages delivered once, %d damaged, %d packets left ahead of a gap", delivered, damaged, ahead)
}

// TestReliableStreamRecoversWithinTheGap loses one packet of the first block:
// the acknowledgements of the next blocks must bring it back before the reorder
// buffer would have given the packet up.
func TestReliableStreamRecoversWithinTheGap(test *testing.T) {
	ctx, cancel := context.WithTimeout(context.Background(), 15*time.Second)
	defer cancel()
	leftEndpoint, rightEndpoint := framedReliablePair()
	leftEndpoint.dropUntil = 1
	config := reliablestream.DefaultConfig()
	left, err := reliablestream.New(ctx, leftEndpoint, config)
	if err != nil {
		test.Fatal(err)
	}
	defer left.Close()
	right, err := reliablestream.New(ctx, rightEndpoint, config)
	if err != nil {
		test.Fatal(err)
	}
	defer right.Close()
	var started time.Time
	for index := range 4 {
		if err := left.SendContext(ctx, bytes.Repeat([]byte{byte(index + 1)}, config.Payload)); err != nil {
			test.Fatal(err)
		}
		if index == 0 {
			started = time.Now()
		}
	}
	for index := range 4 {
		data, err := right.Recv(ctx)
		if err != nil || !bytes.Equal(data, bytes.Repeat([]byte{byte(index + 1)}, config.Payload)) {
			test.Fatal("ordered byte-exact delivery failed", index, err)
		}
	}
	elapsed, stats := time.Since(started), left.Stats()
	if elapsed >= reorderGapTimeout || stats.Timeouts != 0 || stats.Retransmissions != 1 {
		test.Fatalf("one lost packet cost %v, %d timeouts, %d repeated blocks", elapsed, stats.Timeouts, stats.Retransmissions)
	}
	test.Logf("recovered in %v", elapsed)
}
