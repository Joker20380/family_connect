package telemost

import (
	"context"
	"errors"
	"sync/atomic"
	"testing"
	"testing/synctest"
	"time"

	"github.com/Joker20380/family_connect/carrier/packetstream"
	"github.com/Joker20380/family_connect/carrier/reliablestream"
	"github.com/Joker20380/family_connect/carrier/sessionprofile"
	"github.com/pion/rtp"
)

// measuredEnd is what mesh-speed sends through: the messages of today or a
// stream of packets.
type measuredEnd interface {
	SendContext(context.Context, []byte) error
	Recv(context.Context) ([]byte, error)
	Close() error
}

// keptRoom and keptPackets are a session that the stream above it does not
// close.
type keptRoom struct{ *Session }

func (keptRoom) Close() error { return nil }

type keptPackets struct{ *Packets }

func (keptPackets) Close() error { return nil }

// measuredRoom loads a room of the model in the order of mesh-speed: single
// blocks for three seconds, then all that goes towards the device for forty,
// and when the last of it has arrived, all that goes back for fifteen. It
// returns the Mbit/s of both without the first second of each.
func measuredRoom(test *testing.T, path mediaPath, packets bool) (down, up float64) {
	const quiet, first, then, block = 3 * time.Second, 40 * time.Second, 15 * time.Second, 8192
	synctest.Test(test, func(test *testing.T) {
		// The rooms live until leave, and only what is sent and read has a time
		// limit, so that everything ends in the order below.
		ctx, leave := context.WithCancel(test.Context())
		defer leave()
		limited, cancel := context.WithTimeout(ctx, 5*time.Minute)
		defer cancel()
		config := Config{}
		if packets {
			config = packetRoom
		}
		gateway, device, _, _ := mediaPairOf(test, ctx, path, 0, [2]Config{config, config}, [2]func(*rtp.Packet){})
		var ends []measuredEnd
		var failure error
		for _, session := range []*Session{gateway, device} {
			var end measuredEnd
			var err error
			if packets {
				end, err = packetstream.New(ctx, keptPackets{session.Packets()}, packetstream.Config{Packet: MaxPacket, Window: 4 << 20, Start: 1_500_000 / 8, Ceiling: 20_000_000 / 8, MaxAge: 20 * time.Second})
			} else {
				end, err = reliablestream.New(ctx, keptRoom{session}, sessionprofile.P1.Reliable())
			}
			if failure = errors.Join(failure, err); err == nil {
				ends = append(ends, end)
			}
		}
		var got [2]atomic.Int64
		for index, end := range ends {
			go func() {
				for {
					data, err := end.Recv(limited)
					if err != nil {
						return
					}
					got[index].Add(int64(len(data)))
				}
			}()
		}
		// pass is one direction. It ends when all that was sent has arrived.
		pass := func(from int, length, pause time.Duration) float64 {
			started, sent, arrived := time.Now(), int64(0), got[1-from].Load()
			var counted atomic.Int64
			time.AfterFunc(time.Second, func() { counted.Store(got[1-from].Load()) })
			for failure == nil && time.Since(started) < length {
				failure = ends[from].SendContext(limited, make([]byte, block))
				sent += block
				time.Sleep(pause)
			}
			carried := got[1-from].Load() - counted.Load()
			for failure == nil && got[1-from].Load() < arrived+sent {
				failure = limited.Err()
				time.Sleep(10 * time.Millisecond)
			}
			return float64(carried) * 8 / 1e6 / (length - time.Second).Seconds()
		}
		if failure == nil {
			pass(0, quiet, 200*time.Millisecond)
			down = pass(0, first, 0)
			up = pass(1, then, 0)
		}
		// A session that is closed twice at once makes one of the two wait for
		// a lock, and the clock of this test stands still while anybody does.
		// So the streams end first and leave their rooms alone, and then each
		// session closes itself because its context has ended.
		cancel()
		for _, end := range ends {
			end.Close()
		}
		leave()
		<-gateway.cleanupDone
		<-device.cleanupDone
		if failure != nil {
			test.Fatal(failure)
		}
	})
	return down, up
}

// TestPacketsAreNoSlowerThanMessagesEitherWay compares both through the model
// of the service in the order of the measurement of 25 December, where packets
// carried 3.91 Mbit/s towards the device and 0.39 from it while messages
// carried 1.58 and 2.43. The numbers to reach are the ones of that task: 3
// Mbit/s towards the device and 2.4 from it. It runs the whole of Pion for
// minutes of the model's time, so it is asked for like the other benches:
//
//	FC_SFU_BENCH=1 go test -count=1 -run TestPacketsAreNoSlowerThanMessagesEitherWay ./telemost
func TestPacketsAreNoSlowerThanMessagesEitherWay(test *testing.T) {
	benchOnly(test)
	far, lossy := steadyPath, steadyPath
	far.uplink, far.downlink = 240*time.Millisecond, 240*time.Millisecond // a block alone takes half a second, as measured
	lossy.loss = 0.01
	for _, room := range []struct {
		name  string
		path  mediaPath
		share float64 // of what messages carry
	}{
		{"half a second away", far, 1},
		// Messages fill a path this short and without loss up to its limit, and
		// packets need the first seconds of each direction to find it.
		{"near", steadyPath, 0.9},
		{"near, one packet in a hundred lost", lossy, 1},
	} {
		test.Run(room.name, func(test *testing.T) {
			messagesDown, messagesUp := measuredRoom(test, room.path, false)
			down, up := measuredRoom(test, room.path, true)
			test.Logf("messages %.2f Mbit/s towards the device and %.2f back, packets %.2f and %.2f", messagesDown, messagesUp, down, up)
			if down < room.share*messagesDown || up < room.share*messagesUp {
				test.Errorf("packets carry %.2f Mbit/s towards the device and %.2f back, messages %.2f and %.2f", down, up, messagesDown, messagesUp)
			}
			if down < 3 || up < 2.4 || up < 0.66*down {
				test.Errorf("packets carry %.2f Mbit/s towards the device and %.2f back", down, up)
			}
		})
	}
}
