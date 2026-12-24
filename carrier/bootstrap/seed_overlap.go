package bootstrap

import (
	"context"
	"sync"
	"sync/atomic"
	"time"

	"github.com/Joker20380/family_connect/carrier/familysession"
	"github.com/Joker20380/family_connect/carrier/roombroker"
)

type seedTimer interface{ Stop() bool }

func (manager *SeedManager) timeNow() time.Time {
	if manager.now != nil {
		return manager.now()
	}
	return time.Now()
}

func (manager *SeedManager) withLifetime(ctx context.Context, ttl time.Duration) (context.Context, context.CancelFunc) {
	if manager.lifetime != nil {
		return manager.lifetime(ctx, ttl)
	}
	return context.WithTimeout(ctx, ttl)
}

func (manager *SeedManager) schedule(delay time.Duration, callback func()) seedTimer {
	if manager.after != nil {
		return manager.after(delay, callback)
	}
	return time.AfterFunc(delay, callback)
}

func (manager *SeedManager) runOverlap(ctx context.Context, provider roombroker.RoomProvider, connect SeedConnector, family, gateway string, ttl time.Duration, exchange func(context.Context, familysession.PacketEndpoint)) error {
	if manager.RotateAfter <= 0 || ttl-manager.RotateAfter <= roombroker.CreationTimeout+ConnectTimeout {
		return roombroker.Code("seed_configuration")
	}
	manager.mu.Lock()
	if manager.running {
		manager.mu.Unlock()
		return roombroker.Code("seed_busy")
	}
	manager.running = true
	manager.mu.Unlock()
	ctx, cancel := context.WithCancel(ctx)
	var workers sync.WaitGroup
	defer func() {
		cancel()
		workers.Wait()
		manager.mu.Lock()
		manager.directory = nil
		manager.running = false
		manager.mu.Unlock()
	}()
	type completion struct {
		generation int
		err        error
	}
	type publication struct {
		generation int
		directory  Directory
	}
	done, published := make(chan completion, 2), make(chan publication, 2)
	var current atomic.Int32
	var publishing sync.Mutex
	start := func(generation int) {
		child := &SeedManager{Event: manager.Event, Reopen: manager.Reopen, Check: manager.Check, Trouble: manager.Trouble,
			now: manager.now, lifetime: manager.lifetime, after: manager.after, sleep: manager.sleep}
		child.superseded = func() bool { return int(current.Load()) > generation }
		child.Publish = func(directory Directory) error {
			publishing.Lock()
			defer publishing.Unlock()
			if ctx.Err() != nil {
				return ctx.Err()
			}
			if child.superseded() {
				return errSuperseded
			}
			manager.mu.Lock()
			previous := manager.directory
			manager.mu.Unlock()
			if previous != nil && (!directory.IssuedAt.After(previous.IssuedAt) || directory.Seeds[0].JoinURL == previous.Seeds[0].JoinURL) {
				return roombroker.Code("seed_publication_rejected")
			}
			if manager.Publish != nil {
				if err := manager.Publish(directory); err != nil {
					return err
				}
			}
			manager.mu.Lock()
			manager.directory = &directory
			manager.mu.Unlock()
			current.Store(int32(generation))
			select {
			case published <- publication{generation, directory}:
				return nil
			case <-ctx.Done():
				return ctx.Err()
			}
		}
		workers.Add(1)
		go func() {
			defer workers.Done()
			result := completion{generation, child.Run(ctx, provider, connect, family, gateway, ttl, exchange)}
			select {
			case done <- result:
			case <-ctx.Done():
			}
		}()
	}
	rotate := make(chan struct{}, 1)
	var timer seedTimer
	defer func() {
		if timer != nil {
			timer.Stop()
		}
	}()
	rotateIn := func(delay time.Duration) {
		timer = manager.schedule(max(0, delay), func() {
			select {
			case rotate <- struct{}{}:
			case <-ctx.Done():
			}
		})
	}
	start(1)
	nextGeneration, scheduled := 2, 0
	for {
		select {
		case <-ctx.Done():
			return ctx.Err()
		case publication := <-published:
			// A generation that opens a new room in between rotates when it was to.
			if publication.generation > scheduled && (publication.generation == 1 || manager.ContinueRotation) {
				scheduled = publication.generation
				when := publication.directory.IssuedAt.Add(manager.RotateAfter)
				if when.Before(publication.directory.ExpiresAt) {
					rotateIn(when.Sub(manager.timeNow()))
				}
			}
		case <-rotate:
			if ctx.Err() != nil {
				return ctx.Err()
			}
			start(nextGeneration)
			nextGeneration++
		case result := <-done:
			active := int(current.Load())
			if result.generation == active || active == 0 || result.err == roombroker.Code("seed_publication_failed") {
				return result.err
			}
			if result.generation < active {
				manager.event("bootstrap_previous_seed_retired")
				continue
			}
			manager.event("bootstrap_seed_rotation_failed")
			if manager.Reopen {
				rotateIn(reopenLatest)
			}
		}
	}
}
