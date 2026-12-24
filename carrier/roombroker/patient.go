package roombroker

import (
	"context"
	"errors"
	"time"
)

// creations is how many rooms a patient provider asks the service for at once.
const creations = 2

// patience is how long it waits before it asks a busy service again.
var patience = []time.Duration{500 * time.Millisecond, time.Second, 2 * time.Second}

type patientProvider struct {
	provider RoomProvider
	places   chan struct{}
}

// Patient is for a provider that many devices need at the same moment. It asks
// for few rooms at a time and asks again when the service was too busy or the
// connection to it broke. A room that nobody hears of is nobody's: it stays
// empty and the service forgets it.
func Patient(provider RoomProvider) RoomProvider {
	return &patientProvider{provider, make(chan struct{}, creations)}
}

func (patient *patientProvider) CreateRoom(ctx context.Context) (Room, error) {
	select {
	case patient.places <- struct{}{}:
		defer func() { <-patient.places }()
	case <-ctx.Done():
		if errors.Is(ctx.Err(), context.Canceled) {
			return Room{}, Code("provider_cancelled")
		}
		return Room{}, Code("provider_timeout")
	}
	for _, pause := range patience {
		room, err := patient.provider.CreateRoom(ctx)
		if err != Code("provider_rate_limited") && err != Code("provider_unavailable") && err != Code("provider_transport") {
			return room, err
		}
		if deadline, bounded := ctx.Deadline(); bounded && time.Until(deadline) <= pause {
			return Room{}, err
		}
		select {
		case <-time.After(pause):
		case <-ctx.Done():
			return Room{}, err
		}
	}
	return patient.provider.CreateRoom(ctx)
}
