package bridge

import (
	"bytes"
	"context"
	_ "embed"
	"encoding/base64"
	"errors"
	"io"
	"net"
	"regexp"
	"strings"
	"sync"
	"time"

	"github.com/Joker20380/family_connect/carrier/desktopmesh"
	"github.com/Joker20380/family_connect/carrier/sessiondiag"
	"github.com/Joker20380/family_connect/carrier/startupdiag"
	"github.com/Joker20380/family_connect/carrier/underlay"
	"github.com/Joker20380/family_connect/carrier/wholedevice"
)

// The Friends anchor is the public key every client ships; tests/test_ios_project.py
// keeps this copy equal to clients/desktop/update.pub.
//
//go:embed update.pub
var friendsAnchorText string

func friendsAnchor() []byte {
	anchor, err := base64.StdEncoding.DecodeString(strings.TrimSpace(friendsAnchorText))
	if err != nil || len(anchor) != 32 {
		return nil
	}
	return anchor
}

const (
	meshAccessBudget = 40 * time.Second
	meshBudget       = 150 * time.Second
	fallbackResolver = "1.1.1.1:53"
)

var startVersion = regexp.MustCompile(`^[0-9]{1,4}(?:\.[0-9]{1,4}){1,3}$`)

// Start is what the packet tunnel passes for a product session. Identity is the
// 96-byte device key from the Keychain; Cached is the readiness state saved by an
// earlier session, if any, and Meetings what that one knew of the meetings of the
// gateway. Profile and Spare belong to the HTTP transports. The resolver is never taken
// from the request: the native layer reads it from the system. Desktop is not taken from
// it either: the native layer sets it for a session on a computer, which the packet
// tunnel asks for with its own start mode.
type Start struct {
	Transport string `json:"transport"`
	Interface string `json:"interface"`
	Resolver  string `json:"-"`
	Desktop   bool   `json:"-"`
	Identity  []byte `json:"identity"`
	Cached    []byte `json:"cached"`
	Meetings  []byte `json:"meetings"`
	Profile   []byte `json:"profile"`
	Spare     []byte `json:"spare"`
	Version   string `json:"version"`
	Build     int64  `json:"build"`
	Attempt   int64  `json:"attempt"`
}

// appVersion is the version the MESH access service is told, with the system the
// application runs on.
func (start *Start) appVersion() string {
	if start.Desktop {
		return start.Version + "-macos"
	}
	return start.Version + "-ios"
}

func (start *Start) Erase() {
	clear(start.Identity)
	clear(start.Cached)
	clear(start.Meetings)
	clear(start.Profile)
	clear(start.Spare)
}

// Resolver picks the first usable IPv4 resolver of the physical network from a
// comma-separated list. The tunnel's own range and loopback are never used.
func Resolver(candidates string) string {
	for _, candidate := range strings.Split(candidates, ",") {
		address := net.ParseIP(strings.TrimSpace(candidate)).To4()
		if address == nil || address.IsLoopback() || address.IsUnspecified() || address.IsMulticast() ||
			(address[0] == 198 && address[1]&0xfe == 18) || address[0] >= 240 {
			continue
		}
		return net.JoinHostPort(address.String(), "53")
	}
	return fallbackResolver
}

type meshConnection interface {
	Activate(func(context.Context, *wholedevice.Session) (io.Closer, error)) error
	Meetings() []byte
	Close() error
}

type meshResolve func(context.Context, *desktopmesh.ReadinessCache, *desktopmesh.ReadinessClient, desktopmesh.ReadinessTransport,
	desktopmesh.ReadinessAttempt, bool) ([]byte, desktopmesh.ReadinessSource, desktopmesh.ReadinessCode, error)

type meshEnvironment struct {
	bind    func(string) (func(int) bool, error)
	open    func(context.Context, string, func(int) bool) (desktopmesh.ReadinessTransport, func(), error)
	resolve meshResolve
	dial    func(context.Context, desktopmesh.Config, func(int) bool, func(string)) (meshConnection, *startupdiag.Result, error)
	now     func() time.Time
}

func liveMesh() meshEnvironment {
	return meshEnvironment{bind: boundInterface, now: time.Now, resolve: desktopmesh.ResolveReadinessWithResult,
		open: func(ctx context.Context, resolver string, protect func(int) bool) (desktopmesh.ReadinessTransport, func(), error) {
			network, err := underlay.New(ctx, resolver, protect)
			if err != nil {
				return nil, nil, err
			}
			transport, err := desktopmesh.NewReadinessHTTPS(network)
			if err != nil {
				network.Close()
				return nil, nil, err
			}
			return transport, network.Close, nil
		},
		dial: func(ctx context.Context, config desktopmesh.Config, protect func(int) bool, event func(string)) (meshConnection, *startupdiag.Result, error) {
			connection, result, err := desktopmesh.Dial(ctx, config, protect, event)
			if err != nil || connection == nil {
				if err == nil {
					err = desktopmesh.ErrClosed
				}
				return nil, result, err
			}
			return connection, result, nil
		}}
}

type memoryState struct {
	mu    sync.Mutex
	raw   []byte
	dirty bool
}

func (state *memoryState) Read() ([]byte, error) {
	state.mu.Lock()
	defer state.mu.Unlock()
	return bytes.Clone(state.raw), nil
}

func (state *memoryState) Write(raw []byte) error {
	state.mu.Lock()
	defer state.mu.Unlock()
	state.dirty = state.dirty || !bytes.Equal(state.raw, raw)
	clear(state.raw)
	state.raw = bytes.Clone(raw)
	return nil
}

func (state *memoryState) erase() {
	state.mu.Lock()
	defer state.mu.Unlock()
	clear(state.raw)
	state.raw = nil
}

func (state *memoryState) proposal() []byte {
	state.mu.Lock()
	defer state.mu.Unlock()
	if !state.dirty {
		return nil
	}
	state.dirty = false
	return bytes.Clone(state.raw)
}

type noCloser struct{}

func (noCloser) Close() error { return nil }

// meshReason turns a carrier code into the sentence class shown to the owner.
func meshReason(code string) int {
	switch code {
	case "AUTHORIZATION_REJECTED", "CHALLENGE_UNAUTHORIZED", "FAMILY_REJECTED", "CREDENTIALS_REJECTED":
		return ReasonAccessDenied
	case "CHALLENGE_TIMEOUT", "CHALLENGE_TEMPORARY_SERVER_FAILURE", "FETCH_TEMPORARY_SERVER_FAILURE", "FETCH_NETWORK_FAILURE",
		"FETCH_FAILED", "MISSING", "CHALLENGE_INCOMPATIBLE_RESPONSE", "FETCH_INCOMPATIBLE_RESPONSE", "ACCESS_DEADLINE",
		"NATIVE_VALIDATION_FAILED", "BOOTSTRAP_VALIDATION_FAILED", "STALE_STATE", "PERSISTENCE_FAILED", "READINESS_FAILED":
		return ReasonAccessData
	case "TLS_TRUST_REJECTED", "CERTIFICATE_AUTHORITY", "CERTIFICATE_HOSTNAME", "CERTIFICATE_INVALID":
		return ReasonTrust
	case "EXPIRED_ON_IMPORT", "CERTIFICATE_TIME_INVALID", "DESCRIPTOR_EXPIRED":
		return ReasonClock
	case "DEADLINE", "IO_DEADLINE", "TIMEOUT_UNQUALIFIED", "NETWORK_TIMEOUT", "STARTUP_BUDGET":
		return ReasonGatewayTimeout
	case "NETWORK_ERROR", "EOF", "IO_CLOSED", "CARRIER_CLOSED", "CLOSED_PIPE", "PROVIDER_API", "EXCHANGE_CLOSED",
		"RELIABLE_CLOSED", "REMOTE_RESET", "RELIABLE_EXHAUSTED":
		return ReasonNetwork
	case "UNDERLAY_PROTECTION_REJECTED":
		return UnderlayDenied
	default:
		return StartupFailed
	}
}

func readinessCode(err error) string {
	var code desktopmesh.ReadinessCode
	var failure *desktopmesh.ReadinessFailure
	switch {
	case errors.As(err, &code):
		return string(code)
	case errors.As(err, &failure):
		return failure.Code
	case errors.Is(err, context.DeadlineExceeded):
		return "ACCESS_DEADLINE"
	default:
		return "READINESS_FAILED"
	}
}

// startupCode prefers the cause the startup record names; the error alone often
// says only that a deadline passed.
func startupCode(result *startupdiag.Result, err error) (string, string) {
	code := sessiondiag.Reason(err)
	if result == nil {
		return code, code
	}
	if result.Cause != "" && result.Cause != "NONE" && result.Cause != "UNKNOWN" {
		code = result.Cause
	}
	if result.LocalStop != nil && result.LocalStop.Source == "STARTUP_BUDGET" {
		code = "STARTUP_BUDGET"
	}
	detail := result.Stage + "/" + code
	if result.SeedRoom != nil && result.SeedRoom.State != "" && result.SeedRoom.State != "ANSWERED" {
		detail += " ROOM_" + result.SeedRoom.State
	}
	if note := meetingNote(result); note != "" {
		detail += " " + note
	}
	return code, detail
}

// meetingNote tells whether a start has gone through a meeting of the gateway in
// МТС Линк and, if not, why. It is empty if the device knows none.
func meetingNote(result *startupdiag.Result) string {
	switch {
	case result == nil:
		return ""
	case result.Meeting == "USED":
		return "MTS_USED"
	case result.MeetingFailure != "":
		return "MTS_" + result.MeetingFailure
	}
	return ""
}

// meetingNotes is what the carrier is given of the meetings. Notes that cannot be right
// must not stop a session, which finds its gateway without them.
func meetingNotes(stored []byte) []byte {
	if len(stored) == 0 || len(stored) > wholedevice.MaxMeetingNotes {
		return []byte("{}")
	}
	return stored
}

// Mesh is the product MESH opener: it obtains or reuses the access data of this
// device, opens the session through the bound underlay and leaves the state to store
// in the report. It never retries; the application decides what happens next.
func Mesh(start Start, report *Report) Opener { return meshOpener(start, report, liveMesh()) }

func meshOpener(start Start, report *Report, environment meshEnvironment) Opener {
	return func(ctx context.Context) (*wholedevice.Session, error) {
		defer start.Erase()
		report.stage("access")
		anchor := friendsAnchor()
		device, err := openIdentity(start.Identity)
		if err != nil || anchor == nil || start.Attempt <= 0 || start.Build <= 0 || !startVersion.MatchString(start.Version) ||
			len(start.Cached) > desktopmesh.MaxReadinessCache {
			return nil, failed(ReasonNotActivated, "IDENTITY")
		}
		public := bytes.Clone(device.public)
		wireguard := bytes.Clone(device.wireguard)
		device.close()
		client, err := desktopmesh.NewReadinessClient(start.Identity[:64], wireguard)
		if err != nil {
			return nil, failed(ReasonNotActivated, "IDENTITY")
		}
		owned := true
		defer func() {
			if owned {
				client.Close()
			}
		}()
		protect, err := environment.bind(start.Interface)
		if err != nil {
			return nil, ErrUnderlay
		}
		resolver := start.Resolver
		if resolver == "" {
			resolver = fallbackResolver
		}
		state := &memoryState{raw: bytes.Clone(start.Cached)}
		defer state.erase()
		cache, err := desktopmesh.NewReadinessCache(state, public, anchor)
		if err != nil {
			return nil, failed(ReasonNotActivated, "IDENTITY")
		}
		attempt, err := desktopmesh.NewReadinessAttempt()
		if err != nil {
			return nil, failed(StartupFailed, "RANDOM")
		}
		started := environment.now()
		access, cancelAccess := context.WithTimeout(ctx, meshAccessBudget)
		transport, closeTransport, err := environment.open(access, resolver, protect)
		if err != nil {
			cancelAccess()
			return nil, ErrUnderlay
		}
		// A five-minute pause follows every request, even a failed one. Without saved data
		// that still works the request is made anyway: the owner asked to connect now.
		saved, code := cache.Usable(environment.now())
		clear(saved)
		readiness, source, result, err := environment.resolve(access, cache, client, transport, attempt, code != desktopmesh.ReadinessReady)
		if proposal := state.proposal(); proposal != nil {
			report.propose(proposal)
			clear(proposal)
		}
		if err != nil {
			cancelAccess()
			closeTransport()
			clear(readiness)
			if ctx.Err() != nil {
				return nil, ctx.Err()
			}
			name := readinessCode(err)
			return nil, failed(meshReason(name), name)
		}
		report.source(string(source))
		var receipt *desktopmesh.ReadinessReceipt
		if source == desktopmesh.ReadinessFresh && result == desktopmesh.ReadinessReady {
			if value, err := cache.Receipt(attempt, environment.now(), "import", start.appVersion(), start.Build); err == nil {
				receipt = &value
			}
		}
		acknowledged := make(chan struct{})
		owned = false
		go func() {
			// The service learns that this device accepted what it was given. Nothing waits
			// for the answer and a lost one changes nothing here.
			defer close(acknowledged)
			defer cancelAccess()
			defer closeTransport()
			defer client.Close()
			if receipt != nil {
				client.Acknowledge(access, transport, *receipt)
			}
		}()
		Cleanup(ctx, func() {
			cancelAccess()
			<-acknowledged
		})
		report.stage("gateway")
		budget := meshBudget - environment.now().Sub(started)
		if budget <= 0 {
			clear(readiness)
			return nil, failed(ReasonGatewayTimeout, "STARTUP/STARTUP_BUDGET")
		}
		config := desktopmesh.Config{Readiness: readiness, Identity: public, Anchor: anchor, Resolver: resolver,
			Profile: "P0", Budget: budget, Attempt: start.Attempt, Meetings: meetingNotes(start.Meetings)}
		connection, startup, err := environment.dial(ctx, config, protect, func(name string) { report.note(name) })
		clear(readiness)
		if err != nil {
			if ctx.Err() != nil {
				return nil, ctx.Err()
			}
			name, detail := startupCode(startup, err)
			return nil, failed(meshReason(name), detail)
		}
		Cleanup(ctx, func() { connection.Close() })
		var session *wholedevice.Session
		if err := connection.Activate(func(_ context.Context, opened *wholedevice.Session) (io.Closer, error) {
			session = opened
			return noCloser{}, nil
		}); err != nil || session == nil {
			return nil, failed(ReasonNetwork, "ACTIVATE/"+sessiondiag.Reason(err))
		}
		report.note(meetingNote(startup))
		report.Keep(start.Meetings, connection.Meetings)
		report.counters(func() (uint64, uint64) {
			diagnostic, ok := session.Snapshot()["diagnostic"].(sessiondiag.Report)
			if !ok {
				return 0, 0
			}
			return diagnostic.ReceivedBytes, diagnostic.SentBytes
		})
		return session, nil
	}
}
