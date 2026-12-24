package bootstrap

import (
	"context"
	"errors"
	"time"

	"github.com/Joker20380/family_connect/carrier/familysession"
	"github.com/Joker20380/family_connect/carrier/roombroker"
)

const (
	// Between two attempts to be in a shared room again the gateway waits
	// longer every time, up to reopenLatest. A room that lasted reopenSteady
	// starts anew with reopenFirst.
	reopenFirst  = time.Second
	reopenLatest = 30 * time.Second
	reopenSteady = 5 * time.Minute
	// reopenRarest is for a room that is no longer the newest but remembered.
	reopenRarest = 5 * time.Minute
	// rejoinTimeout bounds the way back into a room that may be over.
	rejoinTimeout = 15 * time.Second
)

// errSuperseded refuses the publication of a room that is no longer the newest.
const errSuperseded = roombroker.Code("seed_superseded")

// sharedRoom is what a SeedManager needs to open its room, once or again.
type sharedRoom struct {
	manager         *SeedManager
	provider        roombroker.RoomProvider
	connect         SeedConnector
	exchange        func(context.Context, familysession.PacketEndpoint)
	family, gateway string
	kept            bool          // for the next run, if this one ends first
	expires         time.Time     // the room, and any that takes its place
	pause           time.Duration // before the last attempt to open it again
}

// open creates a room for ttl, tells the devices and keeps the gateway in it.
func (seed *sharedRoom) open(ctx context.Context, ttl time.Duration) error {
	manager := seed.manager
	room, err := seed.create(ctx)
	if err != nil {
		manager.trouble(err)
		return roombroker.Code("seed_creation_failed")
	}
	seed.expires = manager.timeNow().Add(ttl)
	lifetime, stop := manager.withLifetime(ctx, ttl)
	defer stop()
	if end, _ := lifetime.Deadline(); end.Before(seed.expires) && !seed.kept {
		seed.expires = end
	}
	carrier, err := seed.join(lifetime, room, ConnectTimeout)
	if err != nil {
		manager.trouble(err)
		return roombroker.Code("seed_not_ready")
	}
	if err := seed.publish(room); err != nil {
		carrier.Close()
		return err
	}
	return seed.serve(lifetime, carrier, room)
}

// back keeps the gateway in a room of a run before, as long as that room was to
// last. No other room takes its place.
func (seed *sharedRoom) back(ctx context.Context, last Directory) error {
	manager := seed.manager
	lifetime, stop := manager.withLifetime(ctx, last.ExpiresAt.Sub(manager.timeNow()))
	defer stop()
	room := roombroker.Room{JoinURL: last.Seeds[0].JoinURL, Secret: seedSecret(seed.family, seed.gateway)}
	carrier, err := seed.reopen(lifetime, &room, 0)
	if err != nil {
		return err
	}
	return seed.serve(lifetime, carrier, room)
}

// serve lets the devices in until the time of the room is over.
func (seed *sharedRoom) serve(lifetime context.Context, carrier familysession.PacketEndpoint, room roombroker.Room) error {
	manager := seed.manager
	for {
		opened := time.Now()
		err := ServeCarrier(lifetime, carrier, seed.exchange)
		if !manager.Reopen || lifetime.Err() != nil {
			return err
		}
		manager.event("bootstrap_seed_lost")
		if carrier, err = seed.reopen(lifetime, &room, time.Since(opened)); err != nil {
			return err
		}
	}
}

func (seed *sharedRoom) create(ctx context.Context) (roombroker.Room, error) {
	creation, cancel := context.WithTimeout(ctx, roombroker.CreationTimeout)
	defer cancel()
	room, err := seed.provider.CreateRoom(creation)
	if err == nil {
		err = creation.Err()
	}
	if err == nil && (!roombroker.ValidJoinURL(room.JoinURL) || room.ID == "") {
		err = roombroker.Code("provider_response")
	}
	if err != nil {
		return roombroker.Room{}, err
	}
	room.Secret = seedSecret(seed.family, seed.gateway)
	return room, nil
}

func (seed *sharedRoom) join(lifetime context.Context, room roombroker.Room, limit time.Duration) (familysession.PacketEndpoint, error) {
	ready, cancel := context.WithTimeout(lifetime, limit)
	defer cancel()
	carrier, err := seed.connect(lifetime, ready, room)
	if err == nil {
		err = ready.Err()
	}
	if err == nil && carrier == nil {
		err = roombroker.Code("seed_not_ready")
	}
	if err != nil {
		if carrier != nil {
			carrier.Close()
		}
		return nil, err
	}
	return carrier, nil
}

// publish tells everybody where the shared room is.
func (seed *sharedRoom) publish(room roombroker.Room) error {
	manager := seed.manager
	directory := Directory{1, seed.family, manager.timeNow().UTC(), seed.expires.UTC(), []Seed{{"telemost-webrtc", room.JoinURL, seed.gateway}}}
	manager.mu.Lock()
	manager.directory = &directory
	manager.mu.Unlock()
	if manager.Publish != nil {
		if err := manager.Publish(directory); err == errSuperseded {
			return err
		} else if err != nil {
			return roombroker.Code("seed_publication_failed")
		}
	}
	manager.event("bootstrap_seed_ready")
	return nil
}

// reopen returns when the gateway is in a shared room again. The room it was in
// comes first, because the devices already know it; if that is over, a new one
// is published. After a newer room was published by somebody else the old one is
// only worth a few attempts, or rarer and rarer ones until its time is over if
// the gateway remembers its rooms. lasted is how long the lost connection had
// been there.
func (seed *sharedRoom) reopen(lifetime context.Context, room *roombroker.Room, lasted time.Duration) (familysession.PacketEndpoint, error) {
	manager := seed.manager
	if lasted >= reopenSteady {
		seed.pause = 0
	}
	for {
		latest := reopenLatest
		if seed.kept && manager.superseded() {
			latest = reopenRarest
		}
		seed.pause = min(max(2*seed.pause, reopenFirst), latest)
		manager.rest(lifetime, seed.pause)
		if lifetime.Err() != nil {
			return nil, roombroker.Code("seed_closed")
		}
		if manager.Check != nil {
			if err := manager.Check(); err != nil {
				manager.trouble(err)
				continue
			}
		}
		carrier, err := seed.join(lifetime, *room, rejoinTimeout)
		if err == nil {
			manager.event("bootstrap_seed_rejoined")
			return carrier, nil
		}
		if manager.superseded != nil && manager.superseded() {
			if seed.pause == reopenLatest && !seed.kept {
				return nil, roombroker.Code("seed_closed")
			}
			if seed.pause < reopenLatest {
				manager.trouble(err)
			}
			continue
		}
		fresh, err := seed.create(lifetime)
		if err == nil {
			carrier, err = seed.join(lifetime, fresh, ConnectTimeout)
		}
		if err != nil {
			manager.trouble(err)
			continue
		}
		if err := seed.publish(fresh); err != nil {
			carrier.Close()
			return nil, err
		}
		*room = fresh
		return carrier, nil
	}
}

func (manager *SeedManager) event(name string) {
	if manager.Event != nil {
		manager.Event(name)
	}
}

func (manager *SeedManager) trouble(err error) {
	if manager.Trouble == nil {
		return
	}
	code := roombroker.Code("unknown")
	errors.As(err, &code)
	manager.Trouble(code)
}

func (manager *SeedManager) rest(ctx context.Context, pause time.Duration) {
	if manager.sleep != nil {
		manager.sleep(ctx, pause)
		return
	}
	select {
	case <-ctx.Done():
	case <-time.After(pause):
	}
}
