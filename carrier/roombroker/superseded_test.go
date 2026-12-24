package roombroker

import (
	"context"
	"sync/atomic"
	"testing"
	"testing/synctest"
	"time"
)

// attentive is a gateway that knows when it last heard its device.
type attentive struct {
	fakeGateway
	heard atomic.Int64
}

func (gateway *attentive) HeardAt() time.Time {
	if at := gateway.heard.Load(); at != 0 {
		return time.Unix(0, at)
	}
	return time.Time{}
}

// A device that starts again does not wait for the introduction that it did not
// finish, however far that has come.
func TestReturningDeviceEndsItsUnfinishedIntroduction(test *testing.T) {
	block := func(ctx context.Context) error { <-ctx.Done(); return ctx.Err() }
	for _, reached := range []State{Authorized, Creating, GatewayJoining, ClientIssued} {
		test.Run(string(reached), func(test *testing.T) {
			var ended atomic.Int32
			var rooms atomic.Int32
			gateway := &fakeGateway{run: waiting}
			broker, err := New(providerFunc(func(ctx context.Context) (Room, error) {
				if rooms.Add(1) == 1 && reached == Creating {
					return Room{}, block(ctx)
				}
				return fresh(ctx)
			}), gatewayFunc(func(_, ready context.Context, _ Room, _ string, _ Identity) (Gateway, error) {
				if rooms.Load() == 1 && reached == GatewayJoining {
					return nil, block(ready)
				}
				return gateway, nil
			}), shortLimits(), func(_ State, code Code) {
				if code == "superseded" {
					ended.Add(1)
				}
			})
			if err != nil {
				test.Fatal(err)
			}
			defer broker.Close()
			ctx, cancel := context.WithTimeout(test.Context(), 5*time.Second)
			defer cancel()
			first, err := broker.Challenge(ctx, allow)
			if err != nil {
				test.Fatal(err)
			}
			abandoned := make(chan error, 1)
			if reached == Authorized {
				abandoned <- nil
			} else {
				go func() { _, err := broker.Create(ctx, first, allow); abandoned <- err }()
			}
			for state := State(""); state != reached; time.Sleep(time.Millisecond) {
				broker.mu.Lock()
				state = broker.setups[first].state
				broker.mu.Unlock()
				if ctx.Err() != nil {
					test.Fatal("the introduction is still at ", state)
				}
			}
			second, err := broker.ChallengeAfterCleanup(ctx, allow)
			if err != nil || second == first {
				test.Fatal(err)
			}
			if err := <-abandoned; (reached == Creating || reached == GatewayJoining) && err == nil {
				test.Fatal("a room was given out after its introduction had ended")
			}
			if reached == ClientIssued && gateway.closes.Load() != 1 {
				test.Fatal("the abandoned gateway was closed ", gateway.closes.Load(), " times")
			}
			if _, err := broker.Create(ctx, second, allow); err != nil {
				test.Fatal("the new introduction: ", err)
			}
			if ended.Load() != 1 {
				test.Fatal(ended.Load(), " introductions have ended")
			}
		})
	}
}

func TestReturningDeviceEndsOnlyASessionThatHasFallenSilent(test *testing.T) {
	for _, item := range []struct {
		name   string
		quiet  time.Duration // since the last word of the device when it asks, negative for never
		speaks bool          // on, in the old session
		waits  time.Duration
		last   bool // the old session outlives the wait
	}{
		{name: "it has gone long ago", quiet: time.Minute},
		{name: "it has just gone", quiet: 500 * time.Millisecond, waits: silence - 500*time.Millisecond},
		{name: "it is still there", speaks: true, last: true},
		{name: "nothing is known", quiet: -1, last: true},
	} {
		test.Run(item.name, func(test *testing.T) {
			synctest.Test(test, func(test *testing.T) {
				gateway := &attentive{}
				gateway.run = waiting
				broker, err := New(providerFunc(fresh), gatewayFunc(func(context.Context, context.Context, Room, string, Identity) (Gateway, error) {
					return gateway, nil
				}), DefaultLimits(), nil)
				if err != nil {
					test.Fatal(err)
				}
				defer broker.Close()
				observedActive(test, broker, test.Context(), allow)
				if item.quiet >= 0 {
					gateway.heard.Store(time.Now().UnixNano())
					time.Sleep(item.quiet)
				}
				ctx, cancel := context.WithTimeout(test.Context(), 20*time.Second)
				defer cancel()
				if item.speaks {
					go func() {
						for ctx.Err() == nil {
							gateway.heard.Store(time.Now().UnixNano())
							select {
							case <-ctx.Done():
							case <-time.After(time.Second):
							}
						}
					}()
				}
				asked := time.Now()
				_, err = broker.ChallengeAfterCleanup(ctx, allow)
				waited := time.Since(asked)
				if item.last {
					if err != context.DeadlineExceeded || gateway.closes.Load() != 0 {
						test.Fatalf("%v, the session in use was closed %d times", err, gateway.closes.Load())
					}
					return
				}
				if err != nil || waited < item.waits || waited > item.waits+time.Second || gateway.closes.Load() != 1 {
					test.Fatalf("%v after %v, the lost session was closed %d times", err, waited, gateway.closes.Load())
				}
			})
		})
	}
}

func TestReturningDeviceLeavesOthersAlone(test *testing.T) {
	broker := observedBroker(test)
	other := func(context.Context) (Identity, error) {
		identity := testIdentity
		identity.PublicKey[0]++
		return identity, nil
	}
	theirs, err := broker.Challenge(test.Context(), other)
	if err != nil {
		test.Fatal(err)
	}
	for range 3 {
		if _, err := broker.ChallengeAfterCleanup(test.Context(), allow); err != nil {
			test.Fatal(err)
		}
	}
	if _, err := broker.Create(test.Context(), theirs, other); err != nil {
		test.Fatal("the introduction of another device: ", err)
	}
}
