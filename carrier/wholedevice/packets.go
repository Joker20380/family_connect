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

var packetsAgain atomic.Int64 // when to ask for them again, in nanoseconds

// offerPackets tells the gateway that this device can follow a plan for single
// packets, unless they have just failed.
func offerPackets(ctx context.Context) context.Context {
	if time.Now().UnixNano() < packetsAgain.Load() {
		return ctx
	}
	return roombroker.WithPackets(ctx)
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
