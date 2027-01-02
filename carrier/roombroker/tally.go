package roombroker

import (
	"context"
	"crypto/rand"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"os"
	"slices"
	"sync"
	"time"
)

// Tally counts by day what the gateway asks of the service that makes its
// rooms, and what the service says. The journal of a gateway forgets within a
// day; this is how an operator sees that the gateway asks for more and more, or
// that the service has begun to refuse, before the devices notice.
type Tally struct {
	mu      sync.Mutex
	path    string // empty keeps it in memory
	days    map[string]map[string]uint64
	devices map[string]map[string]uint64 // sessions of each device by day, under a mark that is not its name
	salt    string
	waiting bool
	now     func() time.Time
}

const (
	tallyDays       = 62
	tallyDeviceDays = 7    // devices are kept for a week: long enough to see who asks too often
	tallyDevices    = 2000 // on a day; those beyond are counted together as "others"
	tallyDelay      = 30 * time.Second
	tallyLimit      = 1 << 20
)

// OpenTally goes on with what the file has, if it can be read.
func OpenTally(path string) *Tally {
	tally := &Tally{path: path, days: make(map[string]map[string]uint64), devices: make(map[string]map[string]uint64), now: time.Now}
	if path != "" {
		if raw, err := os.ReadFile(path); err == nil && len(raw) <= tallyLimit {
			var stored struct {
				Days    map[string]map[string]uint64 `json:"days"`
				Devices map[string]map[string]uint64 `json:"devices"`
				Salt    string                       `json:"salt"`
			}
			if json.Unmarshal(raw, &stored) == nil && stored.Days != nil {
				tally.days = stored.Days
				if stored.Devices != nil && len(stored.Salt) == 32 {
					tally.devices, tally.salt = stored.Devices, stored.Salt
				}
			}
		}
	}
	if tally.salt == "" {
		var fresh [16]byte
		rand.Read(fresh[:])
		tally.salt = hex.EncodeToString(fresh[:])
	}
	return tally
}

// Mark is how the tally names a device: the same device has the same mark on
// every day of one tally file, and the mark does not say which device it is to
// one who has not the file.
func (tally *Tally) Mark(device string) string {
	sum := sha256.Sum256([]byte(tally.salt + "\x00" + device))
	return hex.EncodeToString(sum[:6])
}

// Device counts one more session of the device for today.
func (tally *Tally) Device(device string) {
	mark := tally.Mark(device)
	tally.mu.Lock()
	defer tally.mu.Unlock()
	day := tally.now().UTC().Format(time.DateOnly)
	if tally.devices[day] == nil {
		tally.devices[day] = make(map[string]uint64)
		drop(tally.devices, tallyDeviceDays)
	}
	if _, known := tally.devices[day][mark]; !known && len(tally.devices[day]) >= tallyDevices {
		mark = "others"
	}
	tally.devices[day][mark]++
	tally.later()
}

// Devices returns the sessions of each mark on a day.
func (tally *Tally) Devices(day string) map[string]uint64 {
	tally.mu.Lock()
	defer tally.mu.Unlock()
	counted := make(map[string]uint64, len(tally.devices[day]))
	for mark, count := range tally.devices[day] {
		counted[mark] = count
	}
	return counted
}

func (tally *Tally) later() {
	if tally.path != "" && !tally.waiting {
		tally.waiting = true
		time.AfterFunc(tallyDelay, tally.Flush)
	}
}

// Add counts one more of the name for today, by UTC. The file follows within
// half a minute.
func (tally *Tally) Add(name string) {
	tally.mu.Lock()
	defer tally.mu.Unlock()
	day := tally.now().UTC().Format(time.DateOnly)
	if tally.days[day] == nil {
		tally.days[day] = make(map[string]uint64)
		drop(tally.days, tallyDays)
	}
	tally.days[day][name]++
	tally.later()
}

// drop forgets the oldest days beyond those that are kept.
func drop(kept map[string]map[string]uint64, most int) {
	if len(kept) <= most {
		return
	}
	days := make([]string, 0, len(kept))
	for day := range kept {
		days = append(days, day)
	}
	slices.Sort(days)
	for _, day := range days[:len(days)-most] {
		delete(kept, day)
	}
}

// Day returns what was counted on a day, named as 2006-01-02.
func (tally *Tally) Day(day string) map[string]uint64 {
	tally.mu.Lock()
	defer tally.mu.Unlock()
	counted := make(map[string]uint64, len(tally.days[day]))
	for name, count := range tally.days[day] {
		counted[name] = count
	}
	return counted
}

// Flush writes the file now. It is there before or after, never in between.
func (tally *Tally) Flush() {
	tally.mu.Lock()
	defer tally.mu.Unlock()
	tally.waiting = false
	if tally.path == "" {
		return
	}
	raw, err := json.Marshal(map[string]any{"days": tally.days, "devices": tally.devices, "salt": tally.salt})
	if err != nil {
		return
	}
	pending := tally.path + ".pending"
	if os.WriteFile(pending, append(raw, '\n'), 0600) != nil || os.Rename(pending, tally.path) != nil {
		_ = os.Remove(pending)
	}
}

type countedProvider struct {
	provider RoomProvider
	count    func(string)
}

// Counted tells count the outcome of every question to the provider: created,
// rate_limited, forbidden or create_failed. A question that the gateway itself
// gave up is none.
func Counted(provider RoomProvider, count func(string)) RoomProvider {
	return &countedProvider{provider, count}
}

func (counted *countedProvider) CreateRoom(ctx context.Context) (Room, error) {
	room, err := counted.provider.CreateRoom(ctx)
	switch err {
	case nil:
		counted.count("created")
	case Code("provider_cancelled"):
	case Code("provider_rate_limited"):
		counted.count("rate_limited")
	case Code("provider_forbidden"), Code("provider_unauthorized"):
		counted.count("forbidden")
	default:
		counted.count("create_failed")
	}
	return room, err
}
