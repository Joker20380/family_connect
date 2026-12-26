package startupdiag

import (
	"context"
	"crypto/sha256"
	"crypto/x509"
	"encoding/hex"
	"errors"
	"io"
	"os"
	"sync"
	"time"

	"github.com/Joker20380/family_connect/carrier/familysession"
	"github.com/Joker20380/family_connect/carrier/roombroker"
	"github.com/Joker20380/family_connect/carrier/sessiontrace"
	"github.com/Joker20380/family_connect/carrier/telemost"
)

type key struct{}
type bootstrapKey struct{}
type bootstrapReference struct {
	tag   string
	index int
	owner *recorder
}

func Bootstrap(ctx context.Context, nonce string) context.Context {
	tag, status := sessiontrace.Tag(nonce)
	if status != "VALID" {
		return ctx
	}
	watched := ctx
	with(ctx, func(record *recorder) {
		if record.result.Complete || record.result.Status != "RUNNING" {
			return
		}
		reference := bootstrapReference{tag: tag, index: -1, owner: record}
		if len(record.result.BootstrapExchanges) < BootstrapExchangeLimit {
			reference.index = len(record.result.BootstrapExchanges)
			record.result.BootstrapExchanges = append(record.result.BootstrapExchanges, BootstrapExchange{Tag: tag})
		} else {
			record.result.BootstrapExchangesDropped++
		}
		watched = context.WithValue(ctx, bootstrapKey{}, reference)
	})
	return watched
}

func BootstrapAuthenticated(ctx context.Context) {
	reference, ok := ctx.Value(bootstrapKey{}).(bootstrapReference)
	if !ok || reference.index < 0 {
		return
	}
	with(ctx, func(record *recorder) {
		if reference.owner == record && !record.result.Complete && record.result.Status == "RUNNING" {
			record.result.BootstrapExchanges[reference.index].FamilyAuthenticated = true
		}
	})
}

type recorder struct {
	mu            sync.Mutex
	started       time.Time
	result        Result
	observedError error
	observation   *Observation
}

func Start(ctx context.Context, attempt int64) context.Context {
	started := time.Now()
	record := &recorder{started: started, result: Result{
		Schema: 1, Attempt: attempt, StartedUnixMS: started.UnixMilli(), CompletedMS: -1,
		ObservedMS: -1, Status: "RUNNING", Stage: "STARTUP", Cause: "NONE",
	}}
	ctx = context.WithValue(ctx, key{}, &part{record: record})
	return familysession.WatchReceive(ctx, func(observed context.Context, err error) {
		with(observed, func(record *recorder) {
			if record.observation == nil && !record.result.Complete && record.result.Status == "RUNNING" {
				record.observedError = err
				record.observation = record.facts(observed, err, "FAMILY_RECEIVE")
			}
		})
	})
}

// part is what a context has to do with the record of its attempt.
type part struct {
	record *recorder
	left   bool // guarded by the record
}

// Apart returns a context for one of several ways that an attempt tries. What
// happens on it is recorded until leave is called, and nothing after that.
func Apart(ctx context.Context) (way context.Context, leave func()) {
	whole, _ := ctx.Value(key{}).(*part)
	if whole == nil {
		return ctx, func() {}
	}
	one := &part{record: whole.record}
	return context.WithValue(ctx, key{}, one), func() {
		one.record.mu.Lock()
		defer one.record.mu.Unlock()
		one.left = true
	}
}

// Recovered says that the attempt goes on after a failure of one of its ways.
// Where and why that way has failed stays in the record until something else
// fails.
func Recovered(ctx context.Context) {
	with(ctx, func(record *recorder) {
		if !record.result.Complete {
			record.result.Status = "RUNNING"
		}
	})
}

// with changes the record of the attempt that the context belongs to, if that
// still counts.
func with(ctx context.Context, change func(*recorder)) {
	if part, _ := ctx.Value(key{}).(*part); part != nil {
		part.record.mu.Lock()
		defer part.record.mu.Unlock()
		if !part.left {
			change(part.record)
		}
	}
}

func stageCode(stage string) string {
	switch stage {
	case "STARTUP", "OWNERSHIP_DRAIN", "PROFILE", "DIRECTORY", "SEED_CREATE", "SEED_CONNECT", "SEED_ADMISSION", "SEED_READ",
		"FAMILY_AUTH", "HELLO_RECEIVE", "REQUEST_SEND", "DESCRIPTOR_RECEIVE", "DESCRIPTOR_VALIDATE", "BYE_SEND", "BYE_RECEIVE",
		"DEDICATED_CREATE", "DEDICATED_CONNECT", "DEDICATED_AUTH", "DEDICATED_BIND", "DEDICATED_MUX", "CONTROL_REFRESH":
		return stage
	}
	return "UNKNOWN"
}

func causeCode(err error) string {
	if errors.Is(err, context.Canceled) {
		return "CANCELLED"
	}
	if errors.Is(err, context.DeadlineExceeded) {
		return "DEADLINE"
	}
	if errors.Is(err, os.ErrDeadlineExceeded) {
		return "IO_DEADLINE"
	}
	var invalid x509.CertificateInvalidError
	if errors.As(err, &invalid) {
		if invalid.Reason == x509.Expired {
			return "CERTIFICATE_TIME_INVALID"
		}
		return "CERTIFICATE_INVALID"
	}
	var authority x509.UnknownAuthorityError
	if errors.As(err, &authority) {
		return "CERTIFICATE_AUTHORITY"
	}
	var hostname x509.HostnameError
	if errors.As(err, &hostname) {
		return "CERTIFICATE_HOSTNAME"
	}
	if errors.Is(err, telemost.ErrAPI) {
		return "PROVIDER_API"
	}
	if errors.Is(err, telemost.ErrClosed) {
		return "CARRIER_CLOSED"
	}
	if errors.Is(err, io.EOF) || errors.Is(err, io.ErrUnexpectedEOF) {
		return "EOF"
	}
	if errors.Is(err, io.ErrClosedPipe) {
		return "CLOSED_PIPE"
	}
	var code roombroker.Code
	if errors.As(err, &code) {
		switch code {
		case "bootstrap_protocol_rejected":
			return "PROTOCOL_REJECTED"
		case "credentials_rejected":
			return "CREDENTIALS_REJECTED"
		case "descriptor_rejected", "dedicated_room_required":
			return "DESCRIPTOR_REJECTED"
		case "descriptor_expired":
			return "DESCRIPTOR_EXPIRED"
		case "exchange_closed":
			return "EXCHANGE_CLOSED"
		}
	}
	var timed interface{ Timeout() bool }
	if errors.As(err, &timed) && timed.Timeout() {
		return "TIMEOUT_UNQUALIFIED"
	}
	return "UNKNOWN"
}

func (record *recorder) facts(ctx context.Context, err error, point string) *Observation {
	state := "LIVE"
	if errors.Is(ctx.Err(), context.DeadlineExceeded) {
		state = "DEADLINE"
	} else if ctx.Err() != nil {
		state = "CANCELLED"
	}
	stop := "NONE"
	if record.result.LocalStop != nil {
		stop = record.result.LocalStop.Source
	}
	reference, _ := ctx.Value(bootstrapKey{}).(bootstrapReference)
	if reference.owner != record {
		reference.tag = ""
	}
	return &Observation{BootstrapExchangeTag: reference.tag, Point: point, ErrorCategory: causeCode(err), ContextState: state,
		StopAtObservation: stop, ElapsedMS: time.Since(record.started).Milliseconds()}
}

func (record *recorder) failure(ctx context.Context, stage string, err error) {
	if err == nil || record.result.Complete || record.result.Status != "RUNNING" {
		return
	}
	record.result.Stage, record.result.Cause = stageCode(stage), causeCode(err)
	record.result.Observation = record.facts(ctx, err, "STARTUP_CALLER")
	if record.observation != nil && errors.Is(err, record.observedError) {
		record.result.Observation = record.observation
	}
	record.result.Status = "FAILED"
	if record.result.Cause == "CANCELLED" {
		record.result.Status = "CANCELLED"
	}
	record.result.ObservedMS = time.Since(record.started).Milliseconds()
}

func Failure(ctx context.Context, stage string, err error) {
	with(ctx, func(record *recorder) { record.failure(ctx, stage, err) })
}

func Cancel(ctx context.Context) { Failure(ctx, "STARTUP", context.Canceled) }

func Complete(ctx context.Context, err error) {
	with(ctx, func(record *recorder) {
		if record.result.Complete {
			return
		}
		record.failure(ctx, "STARTUP", err)
		if record.result.Status == "RUNNING" {
			record.result.Status = "SUCCEEDED"
		}
		record.result.Complete = true
		record.result.CompletedMS = time.Since(record.started).Milliseconds()
	})
}

func Snapshot(ctx context.Context) (snapshot *Result) {
	with(ctx, func(record *recorder) {
		result := record.result
		result.BootstrapExchanges = append([]BootstrapExchange(nil), result.BootstrapExchanges...)
		if result.Observation != nil {
			copy := *result.Observation
			result.Observation = &copy
		}
		if result.LocalStop != nil {
			copy := *result.LocalStop
			result.LocalStop = &copy
		}
		if result.SeedRoom != nil {
			copy := *result.SeedRoom
			result.SeedRoom = &copy
		}
		snapshot = &result
	})
	return snapshot
}

// Seed keeps the last observation of the bootstrap room, also after its failure.
func Seed(ctx context.Context, room SeedRoom) {
	with(ctx, func(record *recorder) {
		if !record.result.Complete {
			record.result.SeedRoom = &room
		}
	})
}

// Meeting keeps what the meetings that the device knows have done for it.
func Meeting(ctx context.Context, state string) {
	with(ctx, func(record *recorder) {
		if !record.result.Complete {
			record.result.Meeting = state
		}
	})
}

// MeetingFailure keeps why they have not done it.
func MeetingFailure(ctx context.Context, reason string) {
	with(ctx, func(record *recorder) {
		if !record.result.Complete {
			record.result.MeetingFailure = reason
		}
	})
}

func Directory(ctx context.Context, encoded []byte) {
	digest := sha256.Sum256(encoded)
	with(ctx, func(record *recorder) {
		if !record.result.Complete && record.result.DirectoryFingerprint == "" {
			record.result.DirectoryFingerprint = hex.EncodeToString(digest[:])
		}
	})
}
