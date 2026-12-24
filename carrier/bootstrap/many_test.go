package bootstrap

import (
	"context"
	"slices"
	"sync"
	"testing"
	"testing/synctest"
	"time"

	"github.com/Joker20380/family_connect/carrier/familysession"
)

func TestDevicesThatStartTogetherAreServedTogether(test *testing.T) {
	meet(test, func(ctx context.Context, room *meeting, workers *sync.WaitGroup) {
		room.gatewayIn(ctx, workers, true, 5*time.Second)
		const devices = MaxExchanges + 3
		results := make(chan admission, devices)
		for range devices {
			workers.Add(1)
			go func() { defer workers.Done(); results <- room.deviceIn(ctx, true) }()
		}
		var took []time.Duration
		for range devices {
			result := <-results
			if result.err != nil || !result.sealed {
				test.Fatalf("%+v", result)
			}
			took = append(took, result.took)
		}
		slices.Sort(took)
		if at := took[MaxExchanges-1]; at >= time.Second {
			test.Errorf("the gateway let its last place wait for %v", at)
		}
		if first, last := took[MaxExchanges], took[devices-1]; first < 5*time.Second || last > 7*time.Second {
			test.Errorf("the devices without a place waited from %v to %v", first, last)
		}
	})
}

// A device that is cut off in the middle keeps only its own place, and only
// until the exchange is over.
func TestVanishedDevicesDoNotHoldUpTheOthers(test *testing.T) {
	synctest.Test(test, func(test *testing.T) {
		ctx, cancel := context.WithTimeout(test.Context(), 5*time.Minute)
		workers, room := &sync.WaitGroup{}, &meeting{}
		defer func() { cancel(); workers.Wait() }()
		carrier := veiledSeat{room.enter()}
		workers.Add(1)
		go func() {
			defer workers.Done()
			ServeCarrier(ctx, carrier, func(ctx context.Context, endpoint familysession.PacketEndpoint) {
				if raw, err := endpoint.Recv(ctx); err == nil {
					endpoint.SendContext(ctx, raw)
				}
			})
		}()
		vanish := func() {
			lost := veiledSeat{room.enter()}
			if _, err := connectLease(ctx, lost); err != nil {
				test.Fatal(err)
			}
			lost.Close()
		}
		for range MaxExchanges - 1 {
			vanish()
		}
		for range 3 {
			if result := room.deviceIn(ctx, true); result.err != nil || result.took >= time.Second {
				test.Fatalf("beside the vanished devices: %+v", result)
			}
			// The device hears its answer a moment before the gateway has the
			// place back, and the next one would ask again only after a second.
			synctest.Wait()
		}
		vanish()
		result := room.deviceIn(ctx, true)
		if result.err != nil || result.took < ExchangeTimeout-2*time.Second || result.took > ExchangeTimeout+2*time.Second {
			test.Fatalf("after all places were lost: %+v", result)
		}
	})
}
