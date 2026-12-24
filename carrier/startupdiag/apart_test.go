package startupdiag

import (
	"context"
	"encoding/hex"
	"errors"
	"testing"

	"github.com/Joker20380/family_connect/carrier/roombroker"
)

func TestWayCountsUntilItIsLeft(test *testing.T) {
	ctx := Start(context.Background(), 1)
	first, leaveFirst := Apart(ctx)
	second, leaveSecond := Apart(ctx)
	leaveSecond()
	Failure(second, "SEED_CONNECT", errors.New("nobody looks here"))
	Stop(second, "CLEANUP")
	if result := Snapshot(ctx); result.Status != "RUNNING" || result.LocalStop != nil {
		test.Fatalf("%+v", *result)
	}
	if Snapshot(second) != nil {
		test.Fatal("a way that was left still tells something")
	}
	nonce := [32]byte{1}
	exchange := Bootstrap(first, hex.EncodeToString(nonce[:]))
	BootstrapAuthenticated(exchange)
	Failure(exchange, "HELLO_RECEIVE", context.DeadlineExceeded)
	failed := *Snapshot(ctx)
	if failed.Status != "FAILED" || failed.Stage != "HELLO_RECEIVE" || failed.Cause != "DEADLINE" || !failed.BootstrapExchanges[0].FamilyAuthenticated {
		test.Fatalf("%+v", failed)
	}
	leaveFirst()
	leaveFirst()
	Failure(first, "DEDICATED_BIND", errors.New("too late"))

	Recovered(ctx)
	if result := Snapshot(ctx); result.Status != "RUNNING" || result.Stage != "HELLO_RECEIVE" || result.Cause != "DEADLINE" {
		test.Fatalf("%+v", *result)
	}
	Complete(ctx, nil)
	Recovered(ctx)
	if result := Snapshot(ctx); result.Status != "SUCCEEDED" || !result.Complete || result.Stage != "HELLO_RECEIVE" || result.Cause != "DEADLINE" {
		test.Fatalf("%+v", *result)
	}
}

func TestFailureAfterARecoveryCounts(test *testing.T) {
	ctx := Start(context.Background(), 1)
	Failure(ctx, "SEED_CONNECT", context.DeadlineExceeded)
	Recovered(ctx)
	Failure(ctx, "DEDICATED_AUTH", roombroker.Code("exchange_closed"))
	Complete(ctx, errors.New("over"))
	if result := Snapshot(ctx); result.Status != "FAILED" || result.Stage != "DEDICATED_AUTH" || result.Cause != "EXCHANGE_CLOSED" {
		test.Fatalf("%+v", *result)
	}
}

func TestWaysWithoutARecord(test *testing.T) {
	way, leave := Apart(context.Background())
	Failure(way, "SEED_CONNECT", context.DeadlineExceeded)
	Recovered(way)
	leave()
	if Snapshot(way) != nil {
		test.Fatal("a record of nothing")
	}
}
