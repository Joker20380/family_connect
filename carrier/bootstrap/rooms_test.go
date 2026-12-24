package bootstrap

import (
	"context"
	"fmt"
	"os"
	"path/filepath"
	"slices"
	"strings"
	"testing"
	"testing/synctest"
	"time"

	"github.com/Joker20380/family_connect/carrier/familysession"
	"github.com/Joker20380/family_connect/carrier/roombroker"
)

func sharedDirectory(name string, issued time.Time, lasts time.Duration) Directory {
	return Directory{1, testFamily, issued.UTC(), issued.Add(lasts).UTC(), []Seed{{"telemost-webrtc", conferenceURL + name, testGateway}}}
}

func memory(test *testing.T) *Rooms {
	return &Rooms{Path: filepath.Join(test.TempDir(), "rooms"), Family: testFamily, Gateway: testGateway}
}

func names(directories []Directory) string {
	var result []string
	for _, directory := range directories {
		result = append(result, strings.TrimPrefix(directory.Seeds[0].JoinURL, conferenceURL))
	}
	return strings.Join(result, " ")
}

func TestRoomsAreRememberedUntilTheirTimeIsOver(test *testing.T) {
	rooms, now := memory(test), time.Now()
	if known := rooms.Load(now); known != nil {
		test.Fatal("a new gateway knows ", names(known))
	}
	for index, lasts := range []time.Duration{time.Hour, 4 * time.Hour, 2 * time.Hour} {
		if err := rooms.Add(sharedDirectory(fmt.Sprint(index), now, lasts), now); err != nil {
			test.Fatal(err)
		}
	}
	if known := names(rooms.Load(now)); known != "0 1 2" {
		test.Fatal("known: ", known)
	}
	if known := names(rooms.Load(now.Add(time.Hour))); known != "1 2" {
		test.Fatal("known an hour later: ", known)
	}
	// A room that is published again is the latest one, with its new end.
	if err := rooms.Add(sharedDirectory("1", now.Add(time.Second), time.Hour), now.Add(time.Second)); err != nil {
		test.Fatal(err)
	}
	if known := names(rooms.Load(now.Add(time.Second))); known != "0 2 1" {
		test.Fatal("known: ", known)
	}
	if known := names(rooms.Load(now.Add(time.Hour + time.Second))); known != "2" {
		test.Fatal("known at the new end: ", known)
	}
	for index := range remembered {
		if err := rooms.Add(sharedDirectory(fmt.Sprint("more-", index), now.Add(time.Minute), time.Hour), now.Add(time.Minute)); err != nil {
			test.Fatal(err)
		}
	}
	if known := rooms.Load(now.Add(time.Minute)); len(known) != remembered || !strings.HasPrefix(names(known), "more-0 ") {
		test.Fatal("known: ", names(known))
	}
}

func TestDamagedOrForeignRoomsAreNotUsed(test *testing.T) {
	now := time.Now()
	good, foreign := sharedDirectory("good", now, time.Hour), sharedDirectory("foreign", now, time.Hour)
	foreign.Seeds[0].Gateway = testFamily
	outside := sharedDirectory("outside", now, time.Hour)
	outside.Seeds[0].JoinURL = "https://telemost.yandex.ru.evil/j/outside"
	list := func(directories ...Directory) string {
		var raw []string
		for _, directory := range directories {
			raw = append(raw, string(encode(directory)))
		}
		return "[" + strings.Join(raw, ",") + "]"
	}
	for _, item := range []struct{ name, content, known string }{
		{"empty", "", ""},
		{"cut", list(good)[:50], ""},
		{"not a list", string(encode(good)), ""},
		{"others among them", list(foreign, good, outside), "good"},
		{"something else among them", "[null,7," + list(good)[1:], "good"},
		{"far too long", list(good) + strings.Repeat(" ", (remembered+1)*MaxDirectory), ""},
	} {
		test.Run(item.name, func(test *testing.T) {
			rooms := memory(test)
			if err := os.WriteFile(rooms.Path, []byte(item.content), 0600); err != nil {
				test.Fatal(err)
			}
			if known := names(rooms.Load(now)); known != item.known {
				test.Fatal("known: ", known)
			}
			if err := rooms.Add(sharedDirectory("next", now, time.Hour), now); err != nil {
				test.Fatal(err)
			}
			if known := names(rooms.Load(now)); known != strings.TrimSpace(item.known+" next") {
				test.Fatal("known after the next one: ", known)
			}
		})
	}
	rooms := memory(test)
	if err := os.WriteFile(rooms.Path, []byte(list(good)), 0644); err != nil {
		test.Fatal(err)
	}
	if known := rooms.Load(now); known != nil {
		test.Fatal("others can read the file, and it is used")
	}
}

// hostAfter runs a gateway after others, which have left these rooms behind.
func hostAfter(test *testing.T, service *conferences, manager *SeedManager, left map[string]time.Duration, run func(test *testing.T, service *conferences, done <-chan error)) {
	test.Helper()
	manager.Reopen, manager.RotateAfter, manager.Rooms = true, 3*time.Hour, memory(test)
	hostAt(test, service, manager, MaxAge, func(now time.Time) {
		for name, left := range left {
			if err := manager.Rooms.Add(sharedDirectory(name, now.Add(left-MaxAge), MaxAge), now); err != nil {
				test.Fatal(err)
			}
		}
	}, run)
}

func TestRestartedGatewayIsInItsLastRoomAsWell(test *testing.T) {
	var directories []Directory
	manager := &SeedManager{Publish: func(directory Directory) error { directories = append(directories, directory); return nil }}
	hostAfter(test, &conferences{slow: 2 * time.Second}, manager, map[string]time.Duration{"last": 90 * time.Minute}, func(test *testing.T, service *conferences, _ <-chan error) {
		time.Sleep(time.Minute)
		// Only the new room is published, as before.
		expect(test, service, "1s seed_rejoined", "2s publishes 1", "2s seed_ready")
		for _, room := range []string{"last", "1"} {
			if !service.reached(test, room) {
				test.Fatal("nobody answers in the room ", room)
			}
		}
		if known := names(manager.Rooms.Load(time.Now())); known != "last 1" {
			test.Fatal("the next run will go back to: ", known)
		}
		// A connection that was lost is back in the same room.
		service.lose("last", false)
		time.Sleep(3 * time.Second)
		expect(test, service, "1m0s seed_lost", "1m2s seed_rejoined")
		// The restart does not prolong the life of the last room.
		time.Sleep(2 * time.Hour)
		expect(test, service, "1h30m0s previous_seed_retired")
		time.Sleep(2 * time.Hour)
		expect(test, service, "3h0m4s publishes 2", "3h0m4s seed_ready", "4h0m2s previous_seed_retired")
		if known := names(manager.Rooms.Load(time.Now())); known != "2" {
			test.Fatal("the next run will go back to: ", known)
		}
		for index, expires := range []time.Duration{4*time.Hour + 2*time.Second, 7*time.Hour + 4*time.Second} {
			if directory := directories[index]; !directory.ExpiresAt.Equal(service.started.Add(expires)) {
				test.Fatal("room ", index+1, " is to last until ", directory.ExpiresAt.Sub(service.started))
			}
		}
	})
}

func TestLastRoomThatIsOverIsAskedForLessAndLessOften(test *testing.T) {
	hostAfter(test, &conferences{over: map[string]bool{"last": true}}, &SeedManager{}, map[string]time.Duration{"last": time.Hour}, func(test *testing.T, service *conferences, _ <-chan error) {
		time.Sleep(time.Hour + time.Second)
		expect(test, service, "0s publishes 1", "0s seed_ready", "1s seed_join_failed", "3s seed_join_failed", "7s seed_join_failed", "15s seed_join_failed", "31s seed_join_failed",
			"1h0m0s previous_seed_retired")
		attempts := len(slices.DeleteFunc(service.joins, func(room string) bool { return room != "last" }))
		if service.rooms != 1 || attempts != 19 {
			test.Fatal("rooms opened: ", service.rooms, ", attempts to be back in the last one: ", attempts)
		}
	})
}

func TestGatewayThatStartsWhileTheServiceIsAwayWaitsForIt(test *testing.T) {
	hostAfter(test, &conferences{refuse: roombroker.Code("provider_unavailable")}, &SeedManager{}, map[string]time.Duration{"last": time.Hour}, func(test *testing.T, service *conferences, done <-chan error) {
		time.Sleep(20*time.Minute + time.Second)
		select {
		case err := <-done:
			test.Fatal("the gateway has ended: ", err)
		default:
		}
		service.refuseAll(nil)
		service.told()
		time.Sleep(5 * time.Minute)
		expect(test, service, "20m30s publishes 1", "20m30s seed_ready", "23m31s seed_rejoined")
		for _, room := range []string{"last", "1"} {
			if !service.reached(test, room) {
				test.Fatal("nobody answers in the room ", room)
			}
		}
	})
}

func TestLastRoomIsEnoughWhileNoOtherCanBeOpened(test *testing.T) {
	hostAfter(test, &conferences{busy: roombroker.Code("provider_rate_limited")}, &SeedManager{}, map[string]time.Duration{"last": time.Hour}, func(test *testing.T, service *conferences, _ <-chan error) {
		time.Sleep(45 * time.Second)
		expect(test, service, "0s provider_rate_limited", "0s seed_rotation_failed", "1s seed_rejoined", "30s provider_rate_limited", "30s seed_rotation_failed")
		if !service.reached(test, "last") {
			test.Fatal("nobody answers in the last room")
		}
		service.createNone(nil)
		time.Sleep(20 * time.Second)
		expect(test, service, "1m0s publishes 1", "1m0s seed_ready")
		// The rotation follows the first room of this run, whenever that was.
		time.Sleep(3 * time.Hour)
		expect(test, service, "1h0m0s previous_seed_retired", "3h1m0s publishes 2", "3h1m0s seed_ready")
	})
}

func TestRunWithoutAnyRoomEnds(test *testing.T) {
	hostAfter(test, &conferences{busy: roombroker.Code("provider_unavailable")}, &SeedManager{}, map[string]time.Duration{"last": 45 * time.Second}, func(test *testing.T, service *conferences, done <-chan error) {
		time.Sleep(59 * time.Second)
		select {
		case err := <-done:
			test.Fatal("too early: ", err)
		default:
		}
		if err := <-done; err != roombroker.Code("seed_creation_failed") {
			test.Fatal(err)
		}
		expect(test, service, "0s provider_unavailable", "0s seed_rotation_failed", "1s seed_rejoined", "30s provider_unavailable", "30s seed_rotation_failed",
			"45s previous_seed_retired", "1m0s provider_unavailable")
	})
}

func TestStoppedRunLeavesAllItsRooms(test *testing.T) {
	hostAfter(test, &conferences{}, &SeedManager{}, map[string]time.Duration{"last": time.Hour, "earlier": 30 * time.Minute}, func(test *testing.T, service *conferences, _ <-chan error) {
		time.Sleep(time.Minute)
		expect(test, service, "0s publishes 1", "0s seed_ready", "1s seed_rejoined", "1s seed_rejoined")
		service.stop()
		expect(test, service)
		if len(service.inside) != 3 {
			test.Fatal("rooms: ", len(service.inside))
		}
		for name, device := range service.inside {
			select {
			case <-device.done:
			default:
				test.Fatal("the gateway is still in the room ", name)
			}
		}
	})
}

func TestMemoryThatCannotBeWrittenEndsNothing(test *testing.T) {
	manager := &SeedManager{Reopen: true, Rooms: &Rooms{Path: filepath.Join(test.TempDir(), "absent", "rooms"), Family: testFamily, Gateway: testGateway}}
	host(test, manager, time.Hour, func(test *testing.T, service *conferences, _ <-chan error) {
		expect(test, service, "0s seed_not_remembered", "0s publishes 1", "0s seed_ready")
		if !service.reached(test, "1") {
			test.Fatal("nobody answers")
		}
	})
}

func TestRememberedRoomLastsBeyondTheRun(test *testing.T) {
	for _, item := range []struct {
		rooms *Rooms
		lasts time.Duration
	}{{nil, time.Hour}, {memory(test), 4 * time.Hour}} {
		synctest.Test(test, func(test *testing.T) {
			ctx, cancel := context.WithTimeout(test.Context(), time.Hour)
			defer cancel()
			service, started, published := &conferences{inside: map[string]*pipe{}}, time.Now(), 0
			manager := &SeedManager{Reopen: true, Rooms: item.rooms, Publish: func(directory Directory) error {
				published++
				if lasts := directory.ExpiresAt.Sub(started); lasts != item.lasts {
					test.Error("the room is to last ", lasts, ", not ", item.lasts)
				}
				return nil
			}}
			manager.Run(ctx, service, service.join, testFamily, testGateway, 4*time.Hour, func(context.Context, familysession.PacketEndpoint) {})
			if took := time.Since(started); took != time.Hour || published != 1 {
				test.Fatal("the run has taken ", took, " and published ", published)
			}
		})
	}
}

func TestMemoryNeedsReopening(test *testing.T) {
	service := &conferences{inside: map[string]*pipe{}}
	err := (&SeedManager{Rooms: memory(test)}).Run(test.Context(), service, service.join, testFamily, testGateway, time.Hour, func(context.Context, familysession.PacketEndpoint) {})
	if err != roombroker.Code("seed_configuration") {
		test.Fatal(err)
	}
}
