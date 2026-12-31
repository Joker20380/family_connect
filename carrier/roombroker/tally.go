package roombroker

import (
	"context"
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
	waiting bool
	now     func() time.Time
}

const (
	tallyDays  = 62
	tallyDelay = 30 * time.Second
	tallyLimit = 64 << 10
)

// OpenTally goes on with what the file has, if it can be read.
func OpenTally(path string) *Tally {
	tally := &Tally{path: path, days: make(map[string]map[string]uint64), now: time.Now}
	if path == "" {
		return tally
	}
	if raw, err := os.ReadFile(path); err == nil && len(raw) <= tallyLimit {
		var stored struct {
			Days map[string]map[string]uint64 `json:"days"`
		}
		if json.Unmarshal(raw, &stored) == nil && stored.Days != nil {
			tally.days = stored.Days
		}
	}
	return tally
}

// Add counts one more of the name for today, by UTC. The file follows within
// half a minute.
func (tally *Tally) Add(name string) {
	tally.mu.Lock()
	defer tally.mu.Unlock()
	day := tally.now().UTC().Format(time.DateOnly)
	if tally.days[day] == nil {
		tally.days[day] = make(map[string]uint64)
		tally.forget()
	}
	tally.days[day][name]++
	if tally.path != "" && !tally.waiting {
		tally.waiting = true
		time.AfterFunc(tallyDelay, tally.Flush)
	}
}

// forget drops the oldest days beyond those that are kept.
func (tally *Tally) forget() {
	if len(tally.days) <= tallyDays {
		return
	}
	days := make([]string, 0, len(tally.days))
	for day := range tally.days {
		days = append(days, day)
	}
	slices.Sort(days)
	for _, day := range days[:len(days)-tallyDays] {
		delete(tally.days, day)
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
	raw, err := json.Marshal(map[string]any{"days": tally.days})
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
