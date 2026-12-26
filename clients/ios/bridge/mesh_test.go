package bridge

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
	"time"

	"github.com/Joker20380/family_connect/carrier/desktopmesh"
	"github.com/Joker20380/family_connect/carrier/familysession"
	"github.com/Joker20380/family_connect/carrier/startupdiag"
	"github.com/Joker20380/family_connect/carrier/wholedevice"
)

type postFunc func(context.Context, string, []byte, string) ([]byte, error)

func (post postFunc) Post(ctx context.Context, path string, body []byte, probe string) ([]byte, error) {
	return post(ctx, path, body, probe)
}

type fixtureConnection struct {
	ctx      context.Context
	fixture  *Fixture
	closed   atomic.Int32
	meetings func() []byte
}

func (connection *fixtureConnection) Activate(attach func(context.Context, *wholedevice.Session) (io.Closer, error)) error {
	_, err := attach(connection.ctx, wholedevice.Attach(connection.ctx, connection.fixture, nil))
	return err
}

func (connection *fixtureConnection) Meetings() []byte {
	if connection.meetings == nil {
		return nil
	}
	return connection.meetings()
}

func (connection *fixtureConnection) Close() error {
	connection.closed.Add(1)
	connection.fixture.Close()
	return nil
}

type meshFixture struct {
	mu          sync.Mutex
	posts       []string
	post        postFunc
	closedPosts atomic.Int32
	dialled     atomic.Int32
	config      desktopmesh.Config
	connection  *fixtureConnection
	dialError   error
	startup     *startupdiag.Result
	resolve     meshResolve
	bindError   error
	meetings    func() []byte
}

func (fixture *meshFixture) environment() meshEnvironment {
	resolve := fixture.resolve
	if resolve == nil {
		resolve = desktopmesh.ResolveReadinessWithResult
	}
	return meshEnvironment{now: time.Now, resolve: resolve,
		bind: func(string) (func(int) bool, error) {
			if fixture.bindError != nil {
				return nil, fixture.bindError
			}
			return func(int) bool { return true }, nil
		},
		open: func(context.Context, string, func(int) bool) (desktopmesh.ReadinessTransport, func(), error) {
			return postFunc(func(ctx context.Context, path string, body []byte, probe string) ([]byte, error) {
				fixture.mu.Lock()
				fixture.posts = append(fixture.posts, path)
				fixture.mu.Unlock()
				return fixture.post(ctx, path, body, probe)
			}), func() { fixture.closedPosts.Add(1) }, nil
		},
		dial: func(ctx context.Context, config desktopmesh.Config, _ func(int) bool, event func(string)) (meshConnection, *startupdiag.Result, error) {
			fixture.dialled.Add(1)
			fixture.config = config
			fixture.config.Readiness = bytes.Clone(config.Readiness)
			fixture.config.Meetings = bytes.Clone(config.Meetings)
			event("bootstrap_cache_loaded")
			if fixture.dialError != nil {
				return nil, fixture.startup, fixture.dialError
			}
			fixture.connection = &fixtureConnection{ctx: ctx, fixture: NewFixture(), meetings: fixture.meetings}
			return fixture.connection, fixture.startup, nil
		}}
}

func productStart() Start {
	return Start{Transport: "mesh", Interface: "en0", Resolver: "192.0.2.53:53", Identity: syntheticIdentity(),
		Version: "0.1.0", Build: 3, Attempt: 1}
}

func waitTerminal(test *testing.T, bridge *Bridge) (int, Info) {
	test.Helper()
	deadline := time.Now().Add(3 * time.Second)
	for time.Now().Before(deadline) {
		state, failure := bridge.Status()
		if state != Starting {
			return failure, bridge.Report().Snapshot()
		}
		time.Sleep(time.Millisecond)
	}
	test.Fatal("session did not leave the starting state")
	return 0, Info{}
}

func TestMeshDenialIsStoredAndNamed(test *testing.T) {
	fixture := &meshFixture{post: func(context.Context, string, []byte, string) ([]byte, error) {
		return nil, &desktopmesh.ReadinessFailure{Code: "CHALLENGE_UNAUTHORIZED", Authorization: true}
	}}
	report := NewReport("mesh")
	bridge := NewReported(meshOpener(productStart(), report, fixture.environment()), report)
	failure, info := waitTerminal(test, bridge)
	bridge.Stop()
	if failure != ReasonAccessDenied || info.Reason != ReasonAccessDenied || info.Stage != "failed" || info.Detail != "AUTHORIZATION_REJECTED" || info.Transport != "mesh" {
		test.Fatalf("failure %d info %+v", failure, info)
	}
	if fixture.dialled.Load() != 0 || fixture.closedPosts.Load() != 1 {
		test.Fatal("a refused device reached the gateway or kept its network")
	}
	if _, needed := report.TakeCache(4); needed <= 4 {
		test.Fatal("small buffer did not report the size")
	}
	state, size := report.TakeCache(desktopmesh.MaxReadinessCache)
	var saved struct {
		Denied      bool  `json:"denied"`
		NextAttempt int64 `json:"next_attempt"`
	}
	if size == 0 || json.Unmarshal(state, &saved) != nil || !saved.Denied || saved.NextAttempt <= time.Now().Unix() {
		test.Fatalf("denial not proposed for storage: %s", state)
	}
	if again, size := report.TakeCache(desktopmesh.MaxReadinessCache); again != nil || size != 0 {
		test.Fatal("state proposed twice")
	}
}

func TestMeshUnreachableServiceWithoutSavedAccess(test *testing.T) {
	fixture := &meshFixture{post: func(context.Context, string, []byte, string) ([]byte, error) {
		return nil, &desktopmesh.ReadinessFailure{Code: "CHALLENGE_TIMEOUT", Availability: true, Network: true}
	}}
	start := productStart()
	// The pause after an earlier failed request must not stop an owner who has nothing saved.
	start.Cached = []byte(`{"response":null,"denied":false,"next_attempt":` + "9007199254740000" + `}`)
	report := NewReport("mesh")
	bridge := NewReported(meshOpener(start, report, fixture.environment()), report)
	failure, info := waitTerminal(test, bridge)
	bridge.Stop()
	if failure != ReasonAccessData || info.Detail != "CHALLENGE_TIMEOUT" || len(fixture.posts) != 1 || fixture.dialled.Load() != 0 {
		test.Fatalf("failure %d info %+v posts %v", failure, info, fixture.posts)
	}
}

func TestMeshRejectsDamagedStartBeforeAnyNetwork(test *testing.T) {
	for name, change := range map[string]func(*Start){
		"identity": func(start *Start) { start.Identity = start.Identity[:95] },
		"version":  func(start *Start) { start.Version = "0.1.0; rm" },
		"build":    func(start *Start) { start.Build = 0 },
		"attempt":  func(start *Start) { start.Attempt = 0 },
		"cache":    func(start *Start) { start.Cached = make([]byte, desktopmesh.MaxReadinessCache+1) },
	} {
		fixture := &meshFixture{post: func(context.Context, string, []byte, string) ([]byte, error) { return nil, errors.New("unused") }}
		start := productStart()
		change(&start)
		report := NewReport("mesh")
		bridge := NewReported(meshOpener(start, report, fixture.environment()), report)
		failure, info := waitTerminal(test, bridge)
		bridge.Stop()
		if failure != ReasonNotActivated || info.Detail != "IDENTITY" || len(fixture.posts) != 0 {
			test.Fatalf("%s: failure %d info %+v", name, failure, info)
		}
	}
	fixture := &meshFixture{bindError: ErrUnderlay, post: func(context.Context, string, []byte, string) ([]byte, error) { return nil, errors.New("unused") }}
	report := NewReport("mesh")
	bridge := NewReported(meshOpener(productStart(), report, fixture.environment()), report)
	if failure, _ := waitTerminal(test, bridge); failure != UnderlayDenied || len(fixture.posts) != 0 {
		test.Fatalf("unbound interface: %d", failure)
	}
	bridge.Stop()
}

func readyResolve(source desktopmesh.ReadinessSource) meshResolve {
	return func(context.Context, *desktopmesh.ReadinessCache, *desktopmesh.ReadinessClient, desktopmesh.ReadinessTransport,
		desktopmesh.ReadinessAttempt, bool) ([]byte, desktopmesh.ReadinessSource, desktopmesh.ReadinessCode, error) {
		return []byte(`{"synthetic":"readiness"}`), source, desktopmesh.ReadinessReady, nil
	}
}

func TestMeshSessionReachesPacketsAndCleansUp(test *testing.T) {
	fixture := &meshFixture{resolve: readyResolve(desktopmesh.ReadinessSaved),
		post: func(context.Context, string, []byte, string) ([]byte, error) { return nil, errors.New("unused") }}
	report := NewReport("mesh")
	bridge := NewReported(meshOpener(productStart(), report, fixture.environment()), report)
	waitState(test, bridge, Ready)
	if info := report.Snapshot(); info.Stage != "routes" || info.Reason != 0 || info.Source != "VALIDATED_CACHE" || info.Detail != "" {
		test.Fatalf("info before routes %+v", info)
	}
	config := fixture.config
	if string(config.Readiness) != `{"synthetic":"readiness"}` || len(config.Identity) != 64 || len(config.Anchor) != 32 ||
		config.Resolver != "192.0.2.53:53" || config.Profile != "P0" || config.Attempt != 1 || config.Budget <= 0 || config.Budget > meshBudget ||
		string(config.Meetings) != "{}" {
		test.Fatal("gateway session configuration is not what the carrier expects")
	}
	if bridge.CommitStart() != OK || report.Snapshot().Stage != "on" {
		test.Fatal("session did not turn on")
	}
	if bridge.Write(dnsPacket(), 4) != OK {
		test.Fatal("packet refused")
	}
	if answer, family, code := bridge.Read(time.Second); code != OK || family != 4 || len(answer) != 40 {
		test.Fatalf("no answer through the session: %d", code)
	}
	bridge.Stop()
	if state, failure := bridge.Status(); state != Stopped || failure != 0 || report.Snapshot().Stage != "stopped" {
		test.Fatalf("state %d failure %d", state, failure)
	}
	if fixture.connection.closed.Load() != 1 || fixture.closedPosts.Load() != 1 || len(fixture.posts) != 0 {
		test.Fatalf("cleanup: connection %d network %d posts %v", fixture.connection.closed.Load(), fixture.closedPosts.Load(), fixture.posts)
	}
}

func TestMeshGatewayFailureNamesStageAndCause(test *testing.T) {
	for name, item := range map[string]struct {
		startup *startupdiag.Result
		err     error
		reason  int
		detail  string
	}{
		"timeout": {&startupdiag.Result{Stage: "SEED_ADMISSION", Cause: "DEADLINE", SeedRoom: &startupdiag.SeedRoom{State: "BUSY"}},
			context.DeadlineExceeded, ReasonGatewayTimeout, "SEED_ADMISSION/DEADLINE ROOM_BUSY"},
		"meeting": {&startupdiag.Result{Stage: "SEED_CONNECT", Cause: "NETWORK_ERROR", Meeting: "TRIED", MeetingFailure: "MEETING_404"},
			io.EOF, ReasonNetwork, "SEED_CONNECT/NETWORK_ERROR MTS_MEETING_404"},
		"credentials": {&startupdiag.Result{Stage: "FAMILY_AUTH", Cause: "CREDENTIALS_REJECTED"}, errors.New("refused"), ReasonAccessDenied, "FAMILY_AUTH/CREDENTIALS_REJECTED"},
		"budget": {&startupdiag.Result{Stage: "SEED_CONNECT", Cause: "CANCELLED", LocalStop: &startupdiag.LocalStop{Source: "STARTUP_BUDGET"}},
			context.DeadlineExceeded, ReasonGatewayTimeout, "SEED_CONNECT/STARTUP_BUDGET"},
		"carrier": {&startupdiag.Result{Stage: "SEED_READ", Cause: "CARRIER_CLOSED"}, io.EOF, ReasonNetwork, "SEED_READ/CARRIER_CLOSED"},
		"expired": {&startupdiag.Result{Stage: "PROFILE", Cause: "UNKNOWN"}, errors.New("profile"), StartupFailed, "PROFILE/UNKNOWN"},
		"bare":    {nil, io.EOF, ReasonNetwork, "EOF"},
		// A start that was cut off while the two ends proved who they are. The carrier
		// tells what cut it, and it is a loss of the network: nobody was refused.
		"cut": {&startupdiag.Result{Stage: "DEDICATED_AUTH", Cause: "EXCHANGE_CLOSED"},
			fmt.Errorf("%w: %w", familysession.ErrInterrupted, io.EOF), ReasonNetwork, "DEDICATED_AUTH/EXCHANGE_CLOSED"},
		"cut pipe": {&startupdiag.Result{Stage: "DEDICATED_AUTH", Cause: "CLOSED_PIPE"},
			fmt.Errorf("%w: %w", familysession.ErrInterrupted, io.ErrClosedPipe), ReasonNetwork, "DEDICATED_AUTH/CLOSED_PIPE"},
		"cut late": {&startupdiag.Result{Stage: "DEDICATED_AUTH", Cause: "DEADLINE"},
			fmt.Errorf("%w: %w", familysession.ErrInterrupted, context.DeadlineExceeded), ReasonGatewayTimeout, "DEDICATED_AUTH/DEADLINE"},
		"cut bare":     {nil, fmt.Errorf("%w: %w", familysession.ErrInterrupted, io.EOF), ReasonNetwork, "EOF"},
		"refused bare": {nil, familysession.ErrRejected, ReasonAccessDenied, "FAMILY_REJECTED"},
	} {
		fixture := &meshFixture{resolve: readyResolve(desktopmesh.ReadinessSaved), startup: item.startup, dialError: item.err,
			post: func(context.Context, string, []byte, string) ([]byte, error) { return nil, errors.New("unused") }}
		report := NewReport("mesh")
		bridge := NewReported(meshOpener(productStart(), report, fixture.environment()), report)
		failure, info := waitTerminal(test, bridge)
		bridge.Stop()
		if failure != item.reason || info.Reason != item.reason || info.Detail != item.detail || info.Stage != "failed" {
			test.Fatalf("%s: failure %d info %+v", name, failure, info)
		}
		if fixture.closedPosts.Load() != 1 {
			test.Fatalf("%s: access network left open", name)
		}
	}
}

// What the session knows of the meetings of its gateway goes to the application when it
// has come up and once more when it has ended, and from there into the next session.
func TestMeshMeetingsAreKeptByTheApplication(test *testing.T) {
	var notes atomic.Value
	notes.Store(`{"links":["first"]}`)
	fixture := &meshFixture{resolve: readyResolve(desktopmesh.ReadinessSaved), startup: &startupdiag.Result{Meeting: "USED"},
		meetings: func() []byte { return []byte(notes.Load().(string)) }}
	start := productStart()
	start.Meetings = []byte(`{"links":["old"]}`)
	report := NewReport("mesh")
	if stored, size := report.TakeMeetings(wholedevice.MaxMeetingNotes); stored != nil || size != 0 {
		test.Fatal("notes before there is a session")
	}
	bridge := NewReported(meshOpener(start, report, fixture.environment()), report)
	waitState(test, bridge, Ready)
	if string(fixture.config.Meetings) != `{"links":["old"]}` || report.Snapshot().Detail != "MTS_USED" {
		test.Fatalf("the carrier got %s, the owner reads %q", fixture.config.Meetings, report.Snapshot().Detail)
	}
	take := func(expected string) {
		test.Helper()
		if stored, size := report.TakeMeetings(4); stored != nil || size != len(expected) {
			test.Fatalf("a small buffer got %s, size %d", stored, size)
		}
		if stored, size := report.TakeMeetings(wholedevice.MaxMeetingNotes); string(stored) != expected || size != len(expected) {
			test.Fatalf("to store: %s, size %d", stored, size)
		} else {
			clear(stored) // as the native layer does
		}
		if stored, size := report.TakeMeetings(wholedevice.MaxMeetingNotes); stored != nil || size != 0 {
			test.Fatalf("handed over twice: %s", stored)
		}
	}
	take(`{"links":["first"]}`)
	notes.Store(`{"links":["first"],"lately":{}}`)
	bridge.Stop()
	take(`{"links":["first"],"lately":{}}`)
}

func TestMeshSessionDoesWithoutItsNotes(test *testing.T) {
	for name, item := range map[string]struct {
		stored  int
		startup *startupdiag.Result
		detail  string
	}{
		"damaged":  {stored: wholedevice.MaxMeetingNotes + 1},
		"in vain":  {startup: &startupdiag.Result{Meeting: "TRIED", MeetingFailure: "SILENT"}, detail: "MTS_SILENT"},
		"not used": {startup: &startupdiag.Result{Meeting: "KNOWN"}},
	} {
		known := strings.Repeat(" ", item.stored)
		fixture := &meshFixture{resolve: readyResolve(desktopmesh.ReadinessSaved), startup: item.startup,
			meetings: func() []byte { return []byte(known) }}
		start := productStart()
		start.Meetings = []byte(known)
		report := NewReport("mesh")
		bridge := NewReported(meshOpener(start, report, fixture.environment()), report)
		waitState(test, bridge, Ready)
		if string(fixture.config.Meetings) != "{}" || report.Snapshot().Detail != item.detail {
			test.Fatalf("%s: the carrier got %d bytes, the owner reads %q", name, len(fixture.config.Meetings), report.Snapshot().Detail)
		}
		if stored, size := report.TakeMeetings(wholedevice.MaxMeetingNotes); stored != nil || size != 0 {
			test.Fatalf("%s: stored without a change", name)
		}
		bridge.Stop()
	}
}

func TestMeshCancelDuringAccessIsNotAFailure(test *testing.T) {
	entered := make(chan struct{})
	fixture := &meshFixture{post: func(ctx context.Context, _ string, _ []byte, _ string) ([]byte, error) {
		close(entered)
		<-ctx.Done()
		return nil, ctx.Err()
	}}
	report := NewReport("mesh")
	bridge := NewReported(meshOpener(productStart(), report, fixture.environment()), report)
	<-entered
	if info := report.Snapshot(); info.Stage != "access" {
		test.Fatalf("stage %q", info.Stage)
	}
	bridge.Stop()
	if state, failure := bridge.Status(); state != Stopped || failure != 0 || fixture.dialled.Load() != 0 {
		test.Fatalf("state %d failure %d", state, failure)
	}
}

func TestResolverPrefersThePhysicalNetwork(test *testing.T) {
	for input, expected := range map[string]string{
		"":                                fallbackResolver,
		"10.0.0.1":                        "10.0.0.1:53",
		" 198.18.0.1 , 192.168.1.1 ":      "192.168.1.1:53",
		"127.0.0.1,0.0.0.0,224.0.0.1":     fallbackResolver,
		"fe80::1,2001:db8::1,172.20.10.1": "172.20.10.1:53",
		"198.19.255.254,255.255.255.255":  fallbackResolver,
		"not-an-address," + strings.Repeat("9", 40): fallbackResolver,
	} {
		if actual := Resolver(input); actual != expected {
			test.Fatalf("%q gave %q", input, actual)
		}
	}
}

func TestFriendsAnchorIsTheShippedKey(test *testing.T) {
	if len(friendsAnchor()) != 32 {
		test.Fatal("Friends anchor is not a 32-byte key")
	}
}

// The request never says where the application runs; the native layer does.
func TestStartNamesItsSystemOnlyThroughTheNativeLayer(test *testing.T) {
	var start Start
	raw := []byte(`{"transport":"mesh","version":"0.1.0","build":1,"attempt":1}`)
	if err := json.Unmarshal(raw, &start); err != nil || start.Desktop || start.appVersion() != "0.1.0-ios" {
		test.Fatalf("a request of the phone: %v %q", err, start.appVersion())
	}
	decoder := json.NewDecoder(strings.NewReader(`{"transport":"mesh","Desktop":true}`))
	decoder.DisallowUnknownFields()
	if decoder.Decode(new(Start)) == nil {
		test.Fatal("a request must not be able to name a computer")
	}
	start.Desktop = true
	if start.appVersion() != "0.1.0-macos" {
		test.Fatalf("a computer is told as %q", start.appVersion())
	}
}
