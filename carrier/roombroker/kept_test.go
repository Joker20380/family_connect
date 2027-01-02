package roombroker

import (
	"context"
	"fmt"
	"os"
	"path/filepath"
	"slices"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
	"time"
)

// reuseStand is a broker whose rooms are numbered and whose gateways tell
// which room they were started in.
type reuseStand struct {
	broker  *Broker
	made    atomic.Int32
	mu      sync.Mutex
	started []Room
	notes   []string
	refuse  string // a link that the gateway cannot enter
}

func newReuseStand(t *testing.T, reuse bool) *reuseStand {
	stand := &reuseStand{}
	stand.broker = makeBroker(t, providerFunc(func(context.Context) (Room, error) {
		number := stand.made.Add(1)
		return Room{ID: fmt.Sprint("room", number), JoinURL: fmt.Sprint("https://telemost.yandex.ru/j/room", number)}, nil
	}), gatewayFunc(func(_, _ context.Context, room Room, _ string, _ Identity) (Gateway, error) {
		stand.mu.Lock()
		defer stand.mu.Unlock()
		stand.started = append(stand.started, room)
		if room.JoinURL == stand.refuse {
			return nil, Code("gateway_join")
		}
		return &fakeGateway{run: func(ctx context.Context, active func() error) error {
			for active() != nil {
				select {
				case <-ctx.Done():
					return nil
				case <-time.After(time.Millisecond):
				}
			}
			<-ctx.Done()
			return nil
		}}, nil
	}), shortLimits())
	stand.broker.reuse = func(Identity) bool { return reuse }
	stand.broker.Notes(func(note string) {
		stand.mu.Lock()
		defer stand.mu.Unlock()
		stand.notes = append(stand.notes, note)
	})
	return stand
}

// session runs one session of the test device to its end and returns the link
// that the device was given.
func (stand *reuseStand) session(t *testing.T, ctx context.Context, claim bool) string {
	t.Helper()
	id, err := stand.broker.Challenge(ctx, allow)
	if err != nil {
		t.Fatal(err)
	}
	descriptor, err := stand.broker.Create(ctx, id, allow)
	if err != nil {
		t.Fatal(err)
	}
	if claim {
		if err := stand.broker.Claim(ctx, id, allow); err != nil {
			t.Fatal(err)
		}
		for deadline := time.Now().Add(time.Second); ; time.Sleep(time.Millisecond) {
			stand.broker.mu.Lock()
			state := stand.broker.setups[id].state
			stand.broker.mu.Unlock()
			if state == Active {
				break
			}
			if time.Now().After(deadline) {
				t.Fatal("the session never became active")
			}
		}
	}
	if err := stand.broker.Cancel(ctx, id, allow); err != nil {
		t.Fatal(err)
	}
	waitEmpty(t, stand.broker)
	return descriptor.JoinURL
}

func (stand *reuseStand) noted(note string) int {
	stand.mu.Lock()
	defer stand.mu.Unlock()
	count := 0
	for _, each := range stand.notes {
		if each == note {
			count++
		}
	}
	return count
}

func TestDeviceFindsItsRoomAgain(t *testing.T) {
	stand := newReuseStand(t, true)
	sealed := WithVeil(context.Background())
	first := stand.session(t, sealed, true)
	second := stand.session(t, sealed, true)
	third := stand.session(t, sealed, true)
	if first != second || second != third || stand.made.Load() != 1 {
		t.Fatalf("rooms made: %d, links %q %q %q", stand.made.Load(), first, second, third)
	}
	if stand.noted("rooms_reused") != 2 || stand.noted("rooms_reuse_failed") != 0 || stand.noted("session_issued") != 3 {
		t.Fatalf("notes: %v", stand.notes)
	}
	// Every session seals the room with a secret of its own.
	if len(stand.started) != 3 || stand.started[0].Secret == "" || stand.started[0].Secret == stand.started[1].Secret ||
		stand.started[1].Secret == stand.started[2].Secret {
		t.Fatal("a room was used again with the secret of an earlier session")
	}
}

func TestRoomsAreNotKeptWithoutReason(t *testing.T) {
	sealed := WithVeil(context.Background())
	for name, run := range map[string]func(*reuseStand) (string, string){
		"the operator has not ordered it": func(stand *reuseStand) (string, string) {
			return stand.session(t, sealed, true), stand.session(t, sealed, true)
		},
		"the device does not seal what it says": func(stand *reuseStand) (string, string) {
			return stand.session(t, context.Background(), true), stand.session(t, context.Background(), true)
		},
		"the device was never heard in the room": func(stand *reuseStand) (string, string) {
			return stand.session(t, sealed, false), stand.session(t, sealed, true)
		},
	} {
		stand := newReuseStand(t, name != "the operator has not ordered it")
		first, second := run(stand)
		if first == second || stand.made.Load() != 2 || stand.noted("rooms_reused") != 0 {
			t.Errorf("%s: rooms made: %d, links %q %q", name, stand.made.Load(), first, second)
		}
	}
}

func TestAnotherDeviceNeverGetsTheRoom(t *testing.T) {
	stand := newReuseStand(t, true)
	sealed := WithVeil(context.Background())
	first := stand.session(t, sealed, true)
	other := testIdentity
	other.Device = "cccccccccccccccccccccccccccccccc"
	if room, _, found := stand.broker.kept.take(other, 1, time.Now()); found {
		t.Fatalf("another device was given %v", room.JoinURL)
	}
	if room, _, found := stand.broker.kept.take(testIdentity, 1, time.Now()); !found || room.JoinURL != first {
		t.Fatal("the device itself did not find its room")
	}
}

func TestRoomThatIsGoneIsReplaced(t *testing.T) {
	stand := newReuseStand(t, true)
	sealed := WithVeil(context.Background())
	first := stand.session(t, sealed, true)
	stand.mu.Lock()
	stand.refuse = first
	stand.mu.Unlock()
	second := stand.session(t, sealed, true)
	third := stand.session(t, sealed, true)
	if second == first || third != second || stand.made.Load() != 2 {
		t.Fatalf("rooms made: %d, links %q %q %q", stand.made.Load(), first, second, third)
	}
	if stand.noted("rooms_reused") != 2 || stand.noted("rooms_reuse_failed") != 1 {
		t.Fatalf("notes: %v", stand.notes)
	}
}

func TestKeptRooms(t *testing.T) {
	var kept keptRooms
	now := time.Now()
	three := Room{ID: "a", JoinURL: "https://telemost.yandex.ru/j/a", Secret: "secret", Packets: &PacketPlan{},
		More: []string{"https://telemost.yandex.ru/j/b", "https://telemost.yandex.ru/j/c"}}
	kept.put(testIdentity, three, now, now)
	room, born, found := kept.take(testIdentity, 3, now.Add(time.Hour))
	if !found || !born.Equal(now) || room.ID != "a" || room.JoinURL != three.JoinURL || !slices.Equal(room.More, three.More) ||
		room.Secret != "" || room.Packets != nil {
		t.Fatalf("three rooms: %v %v", found, room.More)
	}
	if _, _, found := kept.take(testIdentity, 3, now); found {
		t.Fatal("rooms were given twice")
	}
	kept.put(testIdentity, three, now, now)
	if room, _, found := kept.take(testIdentity, 1, now); !found || room.More != nil {
		t.Fatal("a session in one room takes one")
	}
	kept.put(testIdentity, Room{ID: "a", JoinURL: three.JoinURL}, now, now)
	if _, _, found := kept.take(testIdentity, 3, now); found {
		t.Fatal("one room is not three")
	}
	kept.put(testIdentity, three, now, now)
	if _, _, found := kept.take(testIdentity, 3, now.Add(keepRoomsFor)); found {
		t.Fatal("old rooms were given")
	}
	kept.put(testIdentity, Room{ID: "a", JoinURL: "https://example.com/j/a"}, now, now)
	if _, _, found := kept.take(testIdentity, 1, now); found {
		t.Fatal("a link of another service was kept")
	}
	for number := range keptDevices + 5 {
		device := testIdentity
		device.Device = fmt.Sprintf("%032d", number)
		kept.put(device, three, now, now.Add(time.Duration(number)*time.Second))
	}
	oldest, newest := testIdentity, testIdentity
	oldest.Device, newest.Device = fmt.Sprintf("%032d", 0), fmt.Sprintf("%032d", keptDevices+4)
	if _, _, found := kept.take(oldest, 3, now); found || len(kept.devices) != keptDevices {
		t.Fatalf("devices remembered: %d", len(kept.devices))
	}
	if _, _, found := kept.take(newest, 3, now); !found {
		t.Fatal("the last device was forgotten")
	}
}

func TestOrderedReuse(t *testing.T) {
	tag := deviceTag(testIdentity)
	for value, want := range map[string]bool{"": false, "OFF": false, "ON": true, `{"only":["` + tag + `"]}`: true,
		`{"only":["00000000000000000000000000000000"]}`: false, `{"only":[]}`: false} {
		if got, err := orderedReuse(value, testIdentity); err != nil || got != want {
			t.Errorf("%q: %v %v", value, got, err)
		}
	}
	for _, value := range []string{"on", "{}", `{"only":null}`, `{"only":["` + tag + `"],"more":1}`, `["` + tag + `"]`} {
		if got, err := orderedReuse(value, testIdentity); err == nil || got {
			t.Errorf("%q was taken for an order", value)
		}
	}
}

func TestTally(t *testing.T) {
	path := filepath.Join(t.TempDir(), "directory.json.tally")
	day := time.Date(2026, 12, 31, 23, 59, 0, 0, time.UTC)
	tally := OpenTally(path)
	tally.now = func() time.Time { return day }
	answers := []error{nil, nil, Code("provider_rate_limited"), Code("provider_forbidden"), Code("provider_cancelled"), Code("provider_json")}
	provider := Counted(providerFunc(func(context.Context) (Room, error) {
		err := answers[0]
		answers = answers[1:]
		return Room{}, err
	}), tally.Add)
	for range 6 {
		provider.CreateRoom(context.Background())
	}
	tally.Add("rooms_reused")
	day = day.Add(time.Minute)
	tally.Add("created")
	tally.Flush()
	if info, err := os.Stat(path); err != nil || info.Mode().Perm() != 0600 {
		t.Fatal("the file is not there or not private")
	}
	again := OpenTally(path)
	again.now = func() time.Time { return day }
	again.Add("created")
	last, first := again.Day("2026-12-31"), again.Day("2027-01-01")
	if last["created"] != 2 || last["rate_limited"] != 1 || last["forbidden"] != 1 || last["create_failed"] != 1 || last["rooms_reused"] != 1 ||
		len(last) != 5 || first["created"] != 2 {
		t.Fatalf("counted: %v %v", last, first)
	}
	for number := range 100 {
		day = day.Add(24 * time.Hour)
		again.Add(fmt.Sprint(number))
	}
	if len(again.days) != tallyDays || again.days["2026-12-31"] != nil {
		t.Fatalf("days kept: %d", len(again.days))
	}
	memory := OpenTally("")
	memory.Add("created")
	memory.Flush()
	if memory.Day(time.Now().UTC().Format(time.DateOnly))["created"] != 1 {
		t.Fatal("a tally without a file counts nothing")
	}
}

func TestTallyOfDevices(t *testing.T) {
	path := filepath.Join(t.TempDir(), "directory.json.tally")
	day := time.Date(2027, 1, 2, 12, 0, 0, 0, time.UTC)
	tally := OpenTally(path)
	tally.now = func() time.Time { return day }
	one, other := strings.Repeat("a", 32), strings.Repeat("b", 32)
	for range 5 {
		tally.Device(one)
	}
	tally.Device(other)
	mark := tally.Mark(one)
	if len(mark) != 12 || strings.Contains(mark, one[:8]) || mark == tally.Mark(other) {
		t.Fatalf("mark: %q", mark)
	}
	tally.Flush()
	raw, _ := os.ReadFile(path)
	if strings.Contains(string(raw), one) || strings.Contains(string(raw), other) {
		t.Fatal("the file names a device")
	}
	again := OpenTally(path)
	again.now = func() time.Time { return day }
	again.Device(one)
	if counted := again.Devices("2027-01-02"); counted[mark] != 6 || counted[again.Mark(other)] != 1 || len(counted) != 2 {
		t.Fatalf("after reopening: %v", counted)
	}
	if OpenTally(filepath.Join(t.TempDir(), "another")).Mark(one) == mark {
		t.Fatal("another tally gives the device the same mark")
	}
	for number := range tallyDevices + 50 {
		again.Device(fmt.Sprintf("%032d", number))
	}
	if counted := again.Devices("2027-01-02"); len(counted) != tallyDevices+1 || counted["others"] != 52 {
		t.Fatalf("a crowded day: %d marks, %d others", len(counted), counted["others"])
	}
	for range 10 {
		day = day.Add(24 * time.Hour)
		again.Device(one)
		again.Add("created")
	}
	if len(again.devices) != tallyDeviceDays || len(again.days) != 10 {
		t.Fatalf("days kept: %d of devices, %d of counts", len(again.devices), len(again.days))
	}
	// a tally written before devices were counted is read as before
	old := filepath.Join(t.TempDir(), "old")
	os.WriteFile(old, []byte(`{"days":{"2026-12-31":{"created":3}}}`), 0600)
	if before := OpenTally(old); before.Day("2026-12-31")["created"] != 3 || len(before.salt) != 32 {
		t.Fatal("the earlier file is not read")
	}
}
