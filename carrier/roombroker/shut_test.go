package roombroker

import (
	"context"
	"sync/atomic"
	"testing"
	"time"
)

func TestShutMeshRefusesAndEndsSessions(t *testing.T) {
	stand := newReuseStand(t, false)
	var shut atomic.Bool
	stand.broker.shutOrder = shut.Load
	ctx := WithVeil(context.Background())
	id, err := stand.broker.Challenge(ctx, allow)
	if err != nil {
		t.Fatal(err)
	}
	if _, err := stand.broker.Create(ctx, id, allow); err != nil {
		t.Fatal(err)
	}
	if err := stand.broker.Claim(ctx, id, allow); err != nil {
		t.Fatal(err)
	}
	shut.Store(true)
	waitEmpty(t, stand.broker) // the session that was there is over
	if _, err := stand.broker.Challenge(ctx, allow); err != Code("mesh_closed") {
		t.Fatalf("a device was let in: %v", err)
	}
	if _, err := stand.broker.ChallengeAfterCleanup(ctx, allow); err != Code("mesh_closed") {
		t.Fatalf("a device was let in after cleanup: %v", err)
	}
	if stand.noted("mesh_closed") != 2 {
		t.Fatalf("notes: %v", stand.notes)
	}
	shut.Store(false)
	deadline := time.Now().Add(time.Second)
	for {
		if id, err = stand.broker.Challenge(ctx, allow); err == nil {
			break
		}
		if time.Now().After(deadline) {
			t.Fatalf("MESH stayed shut: %v", err)
		}
		time.Sleep(time.Millisecond)
	}
	if err := stand.broker.Cancel(ctx, id, allow); err != nil {
		t.Fatal(err)
	}
	waitEmpty(t, stand.broker)
}
