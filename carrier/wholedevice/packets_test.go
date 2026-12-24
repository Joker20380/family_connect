package wholedevice

import (
	"context"
	"errors"
	"testing"
	"testing/synctest"
	"time"

	"github.com/Joker20380/family_connect/carrier/roombroker"
)

// shortPlane ends when it is told to.
type shortPlane struct {
	DataPlane
	over chan struct{}
}

func (plane shortPlane) Wait() error { <-plane.over; return errors.New("over") }
func (plane shortPlane) Close() error {
	select {
	case <-plane.over:
	default:
		close(plane.over)
	}
	return nil
}

func TestPacketsRestAfterASessionThatDidNotWork(test *testing.T) {
	offered := func() bool { return roombroker.TakesPackets(offerPackets(context.Background())) }
	for _, item := range []struct {
		name    string
		attempt func(ctx context.Context, cancel func())
		offered bool
	}{
		{"could not connect", func(ctx context.Context, _ func()) { judgePackets(ctx, nil, errors.New("no answer")) }, false},
		{"the user gave up", func(ctx context.Context, cancel func()) {
			cancel()
			judgePackets(ctx, nil, ctx.Err())
		}, true},
		{"ended soon", func(ctx context.Context, _ func()) {
			plane := shortPlane{over: make(chan struct{})}
			judgePackets(ctx, Attach(ctx, plane, nil), nil)
			time.Sleep(20 * time.Second)
			plane.Close()
		}, false},
		{"ended later", func(ctx context.Context, _ func()) {
			plane := shortPlane{over: make(chan struct{})}
			judgePackets(ctx, Attach(ctx, plane, nil), nil)
			time.Sleep(2 * packetsTrial)
			plane.Close()
		}, true},
		{"the user disconnected soon", func(ctx context.Context, _ func()) {
			session := Attach(ctx, shortPlane{over: make(chan struct{})}, nil)
			judgePackets(ctx, session, nil)
			time.Sleep(time.Second)
			session.Close()
		}, true},
	} {
		test.Run(item.name, func(test *testing.T) {
			synctest.Test(test, func(test *testing.T) {
				packetsAgain.Store(0)
				defer packetsAgain.Store(0)
				if !offered() {
					test.Fatal("not offered at first")
				}
				ctx, cancel := context.WithCancel(test.Context())
				defer cancel()
				item.attempt(ctx, cancel)
				synctest.Wait()
				if offered() != item.offered {
					test.Fatal("offered:", !item.offered)
				}
				time.Sleep(packetsPause + time.Second)
				if !offered() {
					test.Fatal("never offered again")
				}
			})
		})
	}
}
