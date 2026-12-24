package bootstrap

import (
	"cmp"
	"context"
	"errors"
	"fmt"
	"slices"
	"strings"
	"sync"
	"testing"
	"testing/synctest"
	"time"

	"github.com/Joker20380/family_connect/carrier/familysession"
	"github.com/Joker20380/family_connect/carrier/roombroker"
)

const conferenceURL = "https://telemost.yandex.ru/j/"

// conferences is a service for shared rooms that can lose a connection, end a
// room and be out of reach.
type conferences struct {
	mu       sync.Mutex
	started  time.Time
	rooms    int
	over     map[string]bool
	refuse   error
	busy     error         // instead of a new room
	slow     time.Duration // to create a room
	joins    []string
	inside   map[string]*pipe // the device's end of the last connection
	happened []string
	stop     func() // the gateway
}

func (service *conferences) note(format string, values ...any) {
	service.mu.Lock()
	defer service.mu.Unlock()
	service.happened = append(service.happened, fmt.Sprintf("%v ", time.Since(service.started).Round(time.Second))+fmt.Sprintf(format, values...))
}

func (service *conferences) told() string {
	service.mu.Lock()
	defer service.mu.Unlock()
	defer func() { service.happened = nil }()
	return strings.Join(service.happened, "\n")
}

func (service *conferences) CreateRoom(ctx context.Context) (roombroker.Room, error) {
	select {
	case <-time.After(service.slow):
	case <-ctx.Done():
		return roombroker.Room{}, roombroker.Code("provider_timeout")
	}
	service.mu.Lock()
	defer service.mu.Unlock()
	if err := cmp.Or(service.refuse, service.busy); err != nil {
		return roombroker.Room{}, err
	}
	service.rooms++
	return roombroker.Room{ID: fmt.Sprint(service.rooms), JoinURL: conferenceURL + fmt.Sprint(service.rooms)}, nil
}

func (service *conferences) join(_, _ context.Context, room roombroker.Room) (familysession.PacketEndpoint, error) {
	service.mu.Lock()
	defer service.mu.Unlock()
	if room.Secret != seedSecret(testFamily, testGateway) {
		return nil, errors.New("the room has no secret")
	}
	name := strings.TrimPrefix(room.JoinURL, conferenceURL)
	service.joins = append(service.joins, name)
	if service.refuse != nil || service.over[name] {
		return nil, roombroker.Code("seed_join_failed")
	}
	device, gateway := pair()
	service.inside[name] = device
	return gateway, nil
}

// lose breaks the connection of the gateway with a room, which may be over.
func (service *conferences) lose(room string, over bool) {
	service.mu.Lock()
	defer service.mu.Unlock()
	service.over[room] = over
	service.inside[room].Close()
}

func (service *conferences) refuseAll(err error) {
	service.mu.Lock()
	defer service.mu.Unlock()
	service.refuse = err
}

func (service *conferences) createNone(err error) {
	service.mu.Lock()
	defer service.mu.Unlock()
	service.busy = err
}

// reached tells whether a device that knows the room meets the gateway there.
func (service *conferences) reached(test *testing.T, room string) bool {
	test.Helper()
	service.mu.Lock()
	device := service.inside[room]
	service.mu.Unlock()
	ctx, cancel := context.WithTimeout(test.Context(), 2*time.Second)
	defer cancel()
	session, err := connectLease(ctx, device)
	if err != nil {
		return false
	}
	defer session.Close()
	go readLease(ctx, session)
	if session.SendContext(ctx, []byte("question")) != nil {
		return false
	}
	raw, err := session.Recv(ctx)
	return err == nil && string(raw) == "question"
}

// host runs a gateway with shared rooms of the service in virtual time.
func host(test *testing.T, manager *SeedManager, ttl time.Duration, run func(test *testing.T, service *conferences, done <-chan error)) {
	test.Helper()
	hostAt(test, &conferences{}, manager, ttl, func(time.Time) {}, run)
}

func hostAt(test *testing.T, service *conferences, manager *SeedManager, ttl time.Duration, before func(now time.Time), run func(test *testing.T, service *conferences, done <-chan error)) {
	test.Helper()
	synctest.Test(test, func(test *testing.T) {
		service.started, service.inside = time.Now(), map[string]*pipe{}
		if service.over == nil {
			service.over = map[string]bool{}
		}
		before(time.Now())
		manager.Event = func(event string) { service.note("%s", strings.TrimPrefix(event, "bootstrap_")) }
		manager.Trouble = func(code roombroker.Code) { service.note("%s", string(code)) }
		publish := manager.Publish
		manager.Publish = func(directory Directory) error {
			service.note("publishes %s", strings.TrimPrefix(directory.Seeds[0].JoinURL, conferenceURL))
			if publish != nil {
				return publish(directory)
			}
			return nil
		}
		ctx, cancel := context.WithCancel(test.Context())
		done, finished := make(chan error, 1), make(chan struct{})
		go func() {
			defer close(finished)
			done <- manager.Run(ctx, service, service.join, testFamily, testGateway, ttl, func(ctx context.Context, endpoint familysession.PacketEndpoint) {
				if raw, err := endpoint.Recv(ctx); err == nil {
					endpoint.SendContext(ctx, raw)
				}
			})
		}()
		service.stop = func() { cancel(); <-finished }
		defer service.stop()
		synctest.Wait()
		run(test, service, done)
	})
}

func expect(test *testing.T, service *conferences, expected ...string) {
	test.Helper()
	if told := service.told(); told != strings.Join(expected, "\n") {
		test.Fatalf("it happened:\n%s\nexpected:\n%s", told, strings.Join(expected, "\n"))
	}
}

func TestSharedRoomComesBackAfterItsConnectionWasLost(test *testing.T) {
	host(test, &SeedManager{Reopen: true}, time.Hour, func(test *testing.T, service *conferences, _ <-chan error) {
		expect(test, service, "0s publishes 1", "0s seed_ready")
		time.Sleep(10 * time.Second)
		service.lose("1", false)
		time.Sleep(3 * time.Second)
		// The devices know this room already, so nothing is published.
		expect(test, service, "10s seed_lost", "11s seed_rejoined")
		if !service.reached(test, "1") {
			test.Fatal("nobody answers in the room")
		}
	})
}

func TestNewSharedRoomTakesThePlaceOfOneThatIsOver(test *testing.T) {
	manager := &SeedManager{Reopen: true}
	host(test, manager, time.Hour, func(test *testing.T, service *conferences, _ <-chan error) {
		manager.mu.Lock()
		expires := manager.directory.ExpiresAt
		manager.mu.Unlock()
		service.told()
		time.Sleep(10 * time.Second)
		service.lose("1", true)
		time.Sleep(3 * time.Second)
		expect(test, service, "10s seed_lost", "11s publishes 2", "11s seed_ready")
		if !service.reached(test, "2") {
			test.Fatal("nobody answers in the new room")
		}
		manager.mu.Lock()
		defer manager.mu.Unlock()
		if manager.directory.Seeds[0].JoinURL != conferenceURL+"2" || !manager.directory.ExpiresAt.Equal(expires) {
			test.Fatal("the devices are told ", manager.directory)
		}
	})
}

func TestSharedRoomIsAskedForLessAndLessOftenAndForever(test *testing.T) {
	host(test, &SeedManager{Reopen: true}, 4*time.Hour, func(test *testing.T, service *conferences, _ <-chan error) {
		service.told()
		service.refuseAll(roombroker.Code("provider_rate_limited"))
		service.lose("1", true)
		time.Sleep(2*time.Minute + 5*time.Second)
		expect(test, service, "0s seed_lost", "1s provider_rate_limited", "3s provider_rate_limited", "7s provider_rate_limited",
			"15s provider_rate_limited", "31s provider_rate_limited", "1m1s provider_rate_limited", "1m31s provider_rate_limited", "2m1s provider_rate_limited")
		service.refuseAll(nil)
		time.Sleep(30 * time.Second)
		expect(test, service, "2m31s publishes 2", "2m31s seed_ready")
		// Soon after that it still waits long, later it starts anew.
		service.lose("2", false)
		time.Sleep(time.Minute)
		expect(test, service, "2m35s seed_lost", "3m5s seed_rejoined")
		time.Sleep(10 * time.Minute)
		service.lose("2", false)
		time.Sleep(2 * time.Second)
		expect(test, service, "13m35s seed_lost", "13m36s seed_rejoined")
	})
}

func TestNoRoomIsOpenedWithoutTheRightToIt(test *testing.T) {
	var mu sync.Mutex
	allowed := true
	manager := &SeedManager{Reopen: true, Check: func() error {
		mu.Lock()
		defer mu.Unlock()
		if !allowed {
			return fmt.Errorf("private: %w", roombroker.Code("credentials_rejected"))
		}
		return nil
	}}
	host(test, manager, time.Hour, func(test *testing.T, service *conferences, _ <-chan error) {
		service.told()
		mu.Lock()
		allowed = false
		mu.Unlock()
		service.lose("1", false)
		time.Sleep(10 * time.Second)
		expect(test, service, "0s seed_lost", "1s credentials_rejected", "3s credentials_rejected", "7s credentials_rejected")
		if service.rooms != 1 || !slices.Equal(service.joins, []string{"1"}) {
			test.Fatal("rooms created: ", service.rooms, ", joined: ", service.joins)
		}
		mu.Lock()
		allowed = true
		mu.Unlock()
		time.Sleep(10 * time.Second)
		expect(test, service, "15s seed_rejoined")
	})
}

func TestReopeningEndsWithTheLifeOfTheSeed(test *testing.T) {
	host(test, &SeedManager{Reopen: true}, 90*time.Second, func(test *testing.T, service *conferences, done <-chan error) {
		service.refuseAll(roombroker.Code("provider_unavailable"))
		service.lose("1", true)
		time.Sleep(89 * time.Second)
		select {
		case err := <-done:
			test.Fatal("too early: ", err)
		default:
		}
		time.Sleep(2 * time.Second)
		if err := <-done; err != roombroker.Code("seed_closed") {
			test.Fatal(err)
		}
	})
}

func TestReopenedRoomThatCannotBePublishedEndsTheGateway(test *testing.T) {
	publications := 0
	manager := &SeedManager{Reopen: true, Publish: func(Directory) error {
		if publications++; publications > 1 {
			return errors.New("disk full")
		}
		return nil
	}}
	host(test, manager, time.Hour, func(test *testing.T, service *conferences, done <-chan error) {
		service.lose("1", true)
		if err := <-done; err != roombroker.Code("seed_publication_failed") {
			test.Fatal(err)
		}
		select {
		case <-service.inside["2"].done:
		default:
			test.Fatal("the connection that nobody knows of is still there")
		}
	})
}

func TestReopeningAndRotationKeepTheNewestRoom(test *testing.T) {
	host(test, &SeedManager{Reopen: true, RotateAfter: 3 * time.Hour, ContinueRotation: true}, 4*time.Hour, func(test *testing.T, service *conferences, _ <-chan error) {
		time.Sleep(time.Hour)
		service.told()
		service.lose("1", true)
		time.Sleep(2 * time.Second)
		expect(test, service, "1h0m0s seed_lost", "1h0m1s publishes 2", "1h0m1s seed_ready")
		// A room that was opened in between does not move the rotation.
		time.Sleep(2*time.Hour + time.Second)
		expect(test, service, "3h0m0s publishes 3", "3h0m0s seed_ready")
		// The room before the newest is held while it can be, but no other
		// takes its place.
		service.lose("2", false)
		time.Sleep(2 * time.Second)
		expect(test, service, "3h0m3s seed_lost", "3h0m4s seed_rejoined")
		service.lose("2", true)
		time.Sleep(3 * time.Minute)
		expect(test, service, "3h0m5s seed_lost", "3h0m7s seed_join_failed", "3h0m11s seed_join_failed", "3h0m19s seed_join_failed", "3h0m35s seed_join_failed", "3h1m5s previous_seed_retired")
		if !service.reached(test, "3") {
			test.Fatal("nobody answers in the newest room")
		}
		time.Sleep(3 * time.Hour)
		expect(test, service, "6h0m0s publishes 4", "6h0m0s seed_ready")
	})
}

func TestFailedRotationIsRepeated(test *testing.T) {
	host(test, &SeedManager{Reopen: true, RotateAfter: 3 * time.Hour}, 4*time.Hour, func(test *testing.T, service *conferences, _ <-chan error) {
		service.told()
		time.Sleep(3*time.Hour - time.Second)
		service.refuseAll(roombroker.Code("provider_unavailable"))
		time.Sleep(time.Minute + 15*time.Second)
		service.refuseAll(nil)
		time.Sleep(time.Minute)
		expect(test, service, "3h0m0s provider_unavailable", "3h0m0s seed_rotation_failed", "3h0m30s provider_unavailable", "3h0m30s seed_rotation_failed",
			"3h1m0s provider_unavailable", "3h1m0s seed_rotation_failed", "3h1m30s publishes 2", "3h1m30s seed_ready")
	})
}

func TestSharedRoomIsNotReopenedUnlessToldTo(test *testing.T) {
	host(test, &SeedManager{}, time.Hour, func(test *testing.T, service *conferences, done <-chan error) {
		service.lose("1", false)
		if err := <-done; err != roombroker.Code("seed_closed") {
			test.Fatal(err)
		}
	})
}
