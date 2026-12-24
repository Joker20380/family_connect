package roombroker

import (
	"context"
	"errors"
	"fmt"
	"sync"
	"sync/atomic"
	"testing"
	"testing/synctest"
	"time"
)

func TestBusyServiceIsAskedAgain(test *testing.T) {
	for _, item := range []struct {
		name    string
		answers []error
		limit   time.Duration
		calls   int
		took    time.Duration
		err     error
	}{
		{name: "it has a room", answers: []error{nil}, calls: 1},
		{name: "it is busy for a moment", answers: []error{Code("provider_rate_limited"), Code("provider_unavailable"), nil}, calls: 3, took: 1500 * time.Millisecond},
		{name: "the connection to it breaks", answers: []error{Code("provider_transport"), nil}, calls: 2, took: 500 * time.Millisecond},
		{name: "it stays busy", answers: []error{Code("provider_rate_limited")}, calls: 4, took: 3500 * time.Millisecond, err: Code("provider_rate_limited")},
		{name: "nobody can wait that long", answers: []error{Code("provider_unavailable")}, limit: 2 * time.Second, calls: 3, took: 1500 * time.Millisecond, err: Code("provider_unavailable")},
		{name: "it refuses", answers: []error{Code("provider_forbidden")}, calls: 1, err: Code("provider_forbidden")},
		{name: "it does not answer", answers: []error{Code("provider_timeout")}, calls: 1, err: Code("provider_timeout")},
	} {
		test.Run(item.name, func(test *testing.T) {
			synctest.Test(test, func(test *testing.T) {
				calls := 0
				provider := Patient(providerFunc(func(ctx context.Context) (Room, error) {
					answer := item.answers[min(calls, len(item.answers)-1)]
					calls++
					if answer != nil {
						return Room{}, answer
					}
					return fresh(ctx)
				}))
				limit := item.limit
				if limit == 0 {
					limit = CreationTimeout
				}
				ctx, cancel := context.WithTimeout(test.Context(), limit)
				defer cancel()
				started := time.Now()
				room, err := provider.CreateRoom(ctx)
				if err != item.err || (err == nil) != (room.ID == "new") || calls != item.calls || time.Since(started) != item.took {
					test.Fatalf("%v, %v after %d calls and %v", room.ID, err, calls, time.Since(started))
				}
			})
		})
	}
}

func TestFewRoomsAreAskedForAtOnce(test *testing.T) {
	synctest.Test(test, func(test *testing.T) {
		var now, most atomic.Int32
		provider := Patient(providerFunc(func(ctx context.Context) (Room, error) {
			most.Store(max(most.Load(), now.Add(1)))
			defer now.Add(-1)
			time.Sleep(400 * time.Millisecond)
			return fresh(ctx)
		}))
		started := time.Now()
		var devices sync.WaitGroup
		failed := make(chan error, 8)
		for range 8 {
			devices.Add(1)
			go func() {
				defer devices.Done()
				if _, err := provider.CreateRoom(test.Context()); err != nil {
					failed <- err
				}
			}()
		}
		devices.Wait()
		if len(failed) != 0 || most.Load() != creations || time.Since(started) != 4*400*time.Millisecond {
			test.Fatal(len(failed), " devices have no room, ", most.Load(), " were asked for at once, it took ", time.Since(started))
		}
	})
}

func TestNobodyWaitsForARoomLongerThanAllowed(test *testing.T) {
	synctest.Test(test, func(test *testing.T) {
		ctx, cancel := context.WithCancel(test.Context())
		var busy sync.WaitGroup
		defer func() { cancel(); busy.Wait() }()
		provider := Patient(providerFunc(func(ctx context.Context) (Room, error) { <-ctx.Done(); return Room{}, errors.New("over") }))
		for range creations {
			busy.Add(1)
			go func() { defer busy.Done(); provider.CreateRoom(ctx) }()
		}
		synctest.Wait()
		late, stop := context.WithTimeout(ctx, time.Second)
		defer stop()
		if _, err := provider.CreateRoom(late); err != Code("provider_timeout") {
			test.Fatal(err)
		}
		gone, leave := context.WithCancel(ctx)
		leave()
		if _, err := provider.CreateRoom(gone); err != Code("provider_cancelled") {
			test.Fatal(fmt.Sprint(err))
		}
	})
}
