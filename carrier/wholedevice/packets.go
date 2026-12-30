package wholedevice

import (
	"context"
	"sync/atomic"
	"time"

	"github.com/Joker20380/family_connect/carrier/roombroker"
)

const (
	// packetsTrial is how long a session in single packets must last to count
	// as one that works. A carrier that is silent ends sooner by itself.
	packetsTrial = time.Minute
	// packetsPause is how long the device does without them after one that did
	// not work.
	packetsPause = 10 * time.Minute
)

const (
	// dedicatedJoin is how long the device has to enter its room and to begin
	// the session there.
	dedicatedJoin = 45 * time.Second
	// roomsGrace is how long the session waits for the other rooms once the
	// device is in one of several. Those that take longer join it later.
	roomsGrace = 2 * time.Second
)

var packetsAgain atomic.Int64 // when to ask for them again, in nanoseconds

// offerPackets tells the gateway that this device can follow a plan for single
// packets, unless they have just failed.
func offerPackets(ctx context.Context) context.Context {
	if time.Now().UnixNano() < packetsAgain.Load() {
		return ctx
	}
	return roombroker.WithRooms(roombroker.WithPackets(ctx))
}

// judgePackets remembers an attempt at a session in single packets that failed
// or did not last, unless it was this end that gave up.
func judgePackets(ctx context.Context, session *Session, failure error) {
	pause := func() { packetsAgain.Store(time.Now().Add(packetsPause).UnixNano()) }
	if failure != nil {
		if ctx.Err() == nil {
			pause()
		}
		return
	}
	started := time.Now()
	context.AfterFunc(session.ctx, func() {
		session.mu.Lock()
		closed := session.closed
		session.mu.Unlock()
		if !closed && ctx.Err() == nil && time.Since(started) < packetsTrial {
			pause()
		}
	})
}
