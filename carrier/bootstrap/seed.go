package bootstrap

import (
	"context"
	"encoding/json"
	"net/http"
	"sync"
	"time"

	"github.com/Joker20380/family_connect/carrier/familysession"
	"github.com/Joker20380/family_connect/carrier/roombroker"
	"github.com/Joker20380/family_connect/carrier/telemost"
	"github.com/Joker20380/family_connect/carrier/veil"
)

type SeedConnector func(lifetime, ready context.Context, room roombroker.Room) (familysession.PacketEndpoint, error)

// seedSecret is known to the gateway and to every device it has admitted.
func seedSecret(family, gateway string) string { return veil.Secret("seed", family, gateway) }

// SeedManager keeps the shared room in which devices meet the gateway.
type SeedManager struct {
	mu               sync.Mutex
	directory        *Directory
	running          bool
	Event            func(string)
	Publish          func(Directory) error
	RotateAfter      time.Duration
	ContinueRotation bool
	// Reopen goes back to the shared room after its connection was lost, or
	// opens a new one, for as long as the seed lives. The devices in rooms of
	// their own do not need the shared one and notice nothing.
	Reopen bool
	// Rooms remembers the shared rooms until their time is over. The gateway goes
	// back to those of the runs before, because some devices have no way to hear
	// of a new one, and its own do not end with this run either. It needs Reopen.
	Rooms *Rooms
	// Check is asked whether a gateway may still open a room.
	Check func() error
	// Trouble hears why the shared room is away.
	Trouble func(roombroker.Code)

	superseded func() bool // by a room that was published later
	now        func() time.Time
	lifetime   func(context.Context, time.Duration) (context.Context, context.CancelFunc)
	after      func(time.Duration, func()) seedTimer
	sleep      func(context.Context, time.Duration)
}

func TelemostSeed(lifetime, ready context.Context, room roombroker.Room) (familysession.PacketEndpoint, error) {
	carrier, err := telemost.New(lifetime, telemost.Config{RoomURL: room.JoinURL, Secret: room.Secret, Bilingual: true, Mode: telemost.ModeVP8, MaxVideoTracks: telemost.VideoSlots})
	if err != nil {
		return nil, roombroker.Code("seed_configuration")
	}
	if err := carrier.Connect(ready); err != nil {
		carrier.Close()
		return nil, roombroker.Code("seed_join_failed")
	}
	return carrier, nil
}

func (manager *SeedManager) Run(ctx context.Context, provider roombroker.RoomProvider, connect SeedConnector, family, gateway string, ttl time.Duration, exchange func(context.Context, familysession.PacketEndpoint)) error {
	if provider == nil || connect == nil || exchange == nil || ttl <= 0 || ttl > MaxAge || !hexID(family, 16) || !hexID(gateway, 16) {
		return roombroker.Code("seed_configuration")
	}
	if manager.ContinueRotation && (manager.RotateAfter < ttl/2 || manager.RotateAfter == 0) || manager.Rooms != nil && !manager.Reopen {
		return roombroker.Code("seed_configuration")
	}
	if manager.RotateAfter != 0 || manager.Rooms != nil {
		return manager.runOverlap(ctx, provider, connect, family, gateway, ttl, exchange)
	}
	manager.mu.Lock()
	if manager.running {
		manager.mu.Unlock()
		return roombroker.Code("seed_busy")
	}
	manager.running = true
	manager.mu.Unlock()
	defer func() { manager.mu.Lock(); manager.directory = nil; manager.running = false; manager.mu.Unlock() }()
	seed := &sharedRoom{manager: manager, provider: provider, connect: connect, exchange: exchange, family: family, gateway: gateway}
	return seed.open(ctx, ttl)
}

func (manager *SeedManager) Handler(path string) http.Handler {
	return http.HandlerFunc(func(writer http.ResponseWriter, request *http.Request) {
		writer.Header().Set("Cache-Control", "no-store")
		writer.Header().Set("Content-Type", "application/json")
		if request.Method != http.MethodGet || request.URL.Path != "/v1/bootstrap/directory" || request.URL.RawQuery != "" || request.ContentLength != 0 {
			writer.WriteHeader(http.StatusBadRequest)
			return
		}
		identity, err := roombroker.RequestAuthorizer(path, request.TLS)(request.Context())
		if err != nil {
			writer.WriteHeader(http.StatusForbidden)
			return
		}
		manager.mu.Lock()
		var directory *Directory
		if manager.directory != nil {
			copy := *manager.directory
			directory = &copy
		}
		manager.mu.Unlock()
		if directory == nil || directory.Family != identity.Family || !manager.timeNow().Before(directory.ExpiresAt) {
			writer.WriteHeader(http.StatusServiceUnavailable)
			return
		}
		_ = json.NewEncoder(writer).Encode(directory)
	})
}
