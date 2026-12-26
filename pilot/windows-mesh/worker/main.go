// Command fc-mesh in this folder is a stand-in for the MESH worker, for the Windows session
// pilot only. It answers the worker's two private pipe protocols and gets a packet path from
// the pinned Xray TUN inbound, which sends everything to a local fixture. That lets the real
// service run its own launch, pipes, access-material owner, network script, supervisor and
// cleanup on Windows. It contains no MESH transport, proves nothing about the real worker and
// is never packaged.
package main

import (
	"bytes"
	"crypto/rand"
	"crypto/sha256"
	"crypto/sha512"
	"encoding/base64"
	"encoding/binary"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net"
	"os"
	"os/exec"
	"path/filepath"
	"regexp"
	"sort"
	"strings"
	"sync"
	"time"
)

const (
	maxRequest = 96 << 10
	adapter    = "fcmesh0"
	mtu        = 1280
)

var (
	probe   = regexp.MustCompile(`\A[a-f0-9]{32}\z`)
	version = regexp.MustCompile(`\A[A-Za-z0-9._-]{1,64}\z`)
	code    = regexp.MustCompile(`\A[A-Z][A-Z0-9_]{0,63}\z`)
	results = map[string]bool{
		"READY": true, "MISSING": true, "NATIVE_VALIDATION_FAILED": true, "BOOTSTRAP_VALIDATION_FAILED": true,
		"ATOMIC_IMPORT_FAILED": true, "PERSISTENCE_FAILED": true, "EXPIRED_ON_IMPORT": true,
		"ORCHESTRATOR_NOT_USABLE": true, "INTERNAL_ERROR": true, "STALE_STATE": true,
		"AUTHORIZATION_REJECTED": true, "FETCH_FAILED": true,
	}
)

// What the check wants this process to do. It is read from a file next to the executable,
// because the service starts the worker with fixed arguments and a fixed environment.
type plan struct {
	Port      int      `json:"port"`      // local fixture, TCP and UDP
	Materials string   `json:"materials"` // refuse the refresh with this code
	Delay     int      `json:"delay_ms"`  // how long the refresh takes
	Attempts  []string `json:"attempts"`  // per start attempt: ok, exit, hold, fail:CODE, lose:CODE, drop:CODE
	Older     bool     `json:"older"`     // an engine that knows no meetings and refuses their field
}

type attemptIDs struct {
	Challenge string `json:"challenge_id"`
	Fetch     string `json:"fetch_id"`
}

type startBody struct {
	Attempt    int64           `json:"attempt"`
	Budget     int64           `json:"budget_ms"`
	Profile    string          `json:"profile"`
	Resolver   string          `json:"resolver"`
	Underlying int             `json:"underlying_index"`
	Readiness  json.RawMessage `json:"readiness"`
	Identity   []byte          `json:"identity"`
	Anchor     []byte          `json:"anchor"`
	Meetings   *meetings       `json:"meetings"`
}

// What the service keeps for the next worker, here without a meeting: the stand-in counts one
// when it has a transport, and one more when that is lost.
type meetings struct {
	Count int `json:"stand_in_count"`
}

// Every field the service may send in either mode. Anything else is refused.
type request struct {
	Schema     int             `json:"schema"`
	ID         uint64          `json:"id"`
	Action     string          `json:"action"`
	Identity   []byte          `json:"identity"`
	Anchor     []byte          `json:"anchor"`
	Wireguard  []byte          `json:"wireguard_public"`
	Public     string          `json:"public"`
	Cached     json.RawMessage `json:"cached"`
	Underlying int             `json:"underlying_index"`
	Budget     int64           `json:"budget_ms"`
	Required   *bool           `json:"required"`
	Attempt    *attemptIDs     `json:"attempt"`
	Phase      string          `json:"phase"`
	AppVersion string          `json:"app_version"`
	Version    int64           `json:"version_code"`
	Import     string          `json:"import_result"`
	Receipt    json.RawMessage `json:"receipt"`
	Start      *startBody      `json:"start"`
}

type materialsReply struct {
	Schema    int             `json:"schema"`
	ID        uint64          `json:"id"`
	OK        bool            `json:"ok"`
	Code      string          `json:"code"`
	Source    string          `json:"source,omitempty"`
	Device    string          `json:"device"`
	Public    string          `json:"public"`
	Validated bool            `json:"validated"`
	Durable   bool            `json:"durable"`
	Storage   bool            `json:"storage_required"`
	Candidate string          `json:"candidate_sha256,omitempty"`
	Proposal  string          `json:"cache_proposal,omitempty"`
	Relay     bool            `json:"relay_available"`
	Import    string          `json:"import_result,omitempty"`
	Receipt   json.RawMessage `json:"receipt,omitempty"`
}

type workerReply struct {
	Schema    int       `json:"schema"`
	ID        uint64    `json:"id"`
	OK        bool      `json:"ok"`
	State     string    `json:"state"`
	Error     string    `json:"error,omitempty"`
	Interface string    `json:"interface,omitempty"`
	MTU       int       `json:"mtu,omitempty"`
	Meetings  *meetings `json:"meetings,omitempty"`
}

// The stand-in's access material. The service stores it and hands the response back at start.
type cache struct {
	StandIn  bool            `json:"stand_in"`
	Owner    string          `json:"owner"`
	Denied   bool            `json:"denied"`
	Response json.RawMessage `json:"response"`
}

type readiness struct {
	Nonce string `json:"stand_in_readiness"`
	Owner string `json:"owner"`
}

type receipt struct {
	Version       int    `json:"version"`
	Type          string `json:"type"`
	Correlation   string `json:"correlation_id"`
	Challenge     string `json:"challenge_id"`
	Fetch         string `json:"fetch_id"`
	Result        string `json:"result"`
	Provisioning  string `json:"provisioning"`
	Bootstrap     string `json:"bootstrap"`
	Usable        bool   `json:"orchestrator_usable"`
	Revision      int64  `json:"revision"`
	MinimumCRL    int64  `json:"minimum_crl"`
	ExpiresAt     int64  `json:"expires_at"`
	ObservedAt    int64  `json:"observed_at"`
	Phase         string `json:"phase"`
	AppVersion    string `json:"app_version"`
	VersionCode   int64  `json:"version_code"`
	FailureReason string `json:"failure_reason"`
}

func read(input io.Reader) ([]byte, error) {
	var size [4]byte
	if _, err := io.ReadFull(input, size[:]); err != nil {
		return nil, err
	}
	length := binary.BigEndian.Uint32(size[:])
	if length == 0 || length > maxRequest {
		return nil, errors.New("frame size")
	}
	raw := make([]byte, length)
	if _, err := io.ReadFull(input, raw); err != nil {
		return nil, err
	}
	return raw, nil
}

func write(value any) error {
	raw, err := json.Marshal(value)
	if err != nil {
		return err
	}
	frame := make([]byte, 4+len(raw))
	binary.BigEndian.PutUint32(frame, uint32(len(raw)))
	copy(frame[4:], raw)
	_, err = os.Stdout.Write(frame)
	return err
}

func strict(raw []byte, value any) error {
	decoder := json.NewDecoder(bytes.NewReader(raw))
	decoder.DisallowUnknownFields()
	if err := decoder.Decode(value); err != nil {
		return err
	}
	if decoder.More() {
		return errors.New("trailing data")
	}
	return nil
}

func decode(raw []byte) (*request, error) {
	var value request
	if err := strict(raw, &value); err != nil {
		return nil, err
	}
	if value.Schema != 1 || value.ID == 0 {
		return nil, errors.New("schema or id")
	}
	return &value, nil
}

// The log holds what the service asked for and what this process did. Never key material:
// only sizes, and the stand-in's own nonce.
func note(dir string, entry map[string]any) {
	entry["t"] = time.Now().UnixMilli()
	entry["pid"] = os.Getpid()
	raw, err := json.Marshal(entry)
	if err != nil {
		return
	}
	// A reader that opened the log without sharing it for writing makes this open fail on
	// Windows for a moment. An entry must not be lost to that, so the open is tried again.
	var file *os.File
	for attempt := 0; ; attempt++ {
		file, err = os.OpenFile(filepath.Join(dir, "stand-in-log.jsonl"), os.O_APPEND|os.O_CREATE|os.O_WRONLY, 0o600)
		if err == nil {
			break
		}
		if attempt == 50 {
			return
		}
		time.Sleep(20 * time.Millisecond)
	}
	defer file.Close()
	_, _ = file.Write(append(raw, '\n'))
}

func load(dir string) plan {
	value := plan{}
	if raw, err := os.ReadFile(filepath.Join(dir, "stand-in-plan.json")); err == nil {
		_ = json.Unmarshal(raw, &value)
	}
	if len(value.Attempts) == 0 {
		value.Attempts = []string{"ok"}
	}
	return value
}

// A public identity and its device reference, in the shape the service validates.
func derive(identity []byte) (string, string, bool) {
	if len(identity) != 64 {
		return "", "", false
	}
	public := sha512.Sum512(identity)
	return base64.StdEncoding.EncodeToString(public[:]), reference(public[:]), true
}

func reference(public []byte) string {
	sum := sha256.Sum256(public)
	return hex.EncodeToString(sum[:])[:32]
}

func valid(raw json.RawMessage, device string) (string, bool) {
	if len(raw) == 0 {
		return "", false
	}
	var stored cache
	var response readiness
	if strict(raw, &stored) != nil || !stored.StandIn || stored.Denied || stored.Owner != device ||
		strict(stored.Response, &response) != nil || response.Owner != device || !probe.MatchString(response.Nonce) {
		return "", false
	}
	return response.Nonce, true
}

func fresh(device string) ([]byte, string, error) {
	var random [16]byte
	if _, err := rand.Read(random[:]); err != nil {
		return nil, "", err
	}
	nonce := hex.EncodeToString(random[:])
	response, err := json.Marshal(readiness{Nonce: nonce, Owner: device})
	if err != nil {
		return nil, "", err
	}
	raw, err := json.Marshal(cache{StandIn: true, Owner: device, Response: response})
	return raw, nonce, err
}

func closed(input io.Reader) bool {
	done := make(chan bool, 1)
	go func() {
		var one [1]byte
		count, err := input.Read(one[:])
		done <- count == 0 && err == io.EOF
	}()
	select {
	case result := <-done:
		return result
	case <-time.After(2 * time.Second):
		return false
	}
}

// One access-material command: request, end of input, one reply, exit 0.
func materials(dir string, steps plan) int {
	entry := map[string]any{"mode": "materials"}
	reject := func(reason string) int {
		entry["event"], entry["reason"] = "rejected", reason
		note(dir, entry)
		return 3
	}
	raw, err := read(os.Stdin)
	if err != nil {
		return reject("frame")
	}
	call, err := decode(raw)
	if err != nil {
		return reject("request: " + err.Error())
	}
	entry["action"], entry["id"], entry["input_closed"] = call.Action, call.ID, closed(os.Stdin)
	answer := materialsReply{Schema: 1, ID: call.ID}
	private := func() bool {
		public, device, ok := derive(call.Identity)
		entry["identity_bytes"], entry["anchor_bytes"], entry["wireguard_bytes"] = len(call.Identity), len(call.Anchor), len(call.Wireguard)
		answer.Public, answer.Device = public, device
		return ok && len(call.Anchor) == 32 && len(call.Wireguard) == 32
	}
	attempt := func() bool {
		return call.Attempt != nil && probe.MatchString(call.Attempt.Challenge) && probe.MatchString(call.Attempt.Fetch) &&
			call.Attempt.Challenge != call.Attempt.Fetch
	}
	switch call.Action {
	case "refresh":
		if call.ID != 1 || !private() || !attempt() || call.Required == nil || call.Underlying <= 0 || call.Budget <= 0 || call.Budget > 200000 {
			return reject("refresh fields")
		}
		_, cached := valid(call.Cached, answer.Device)
		entry["cached"], entry["cache_valid"], entry["required"] = len(call.Cached) > 0, cached, *call.Required
		entry["underlying_index"], entry["budget_ms"] = call.Underlying, call.Budget
		if steps.Delay > 0 {
			waiting := map[string]any{"mode": "materials", "action": "refresh", "event": "delaying"}
			note(dir, waiting)
			time.Sleep(time.Duration(steps.Delay) * time.Millisecond)
		}
		switch {
		case steps.Materials != "":
			if !code.MatchString(steps.Materials) {
				return reject("plan code")
			}
			answer.Code = steps.Materials
			if results[steps.Materials] {
				answer.Import = steps.Materials
			}
		case cached:
			answer.OK, answer.Code, answer.Source, answer.Validated, answer.Relay = true, "READY", "VALIDATED_CACHE", true, true
		default:
			proposal, nonce, err := fresh(answer.Device)
			if err != nil {
				return reject("random")
			}
			sum := sha256.Sum256(proposal)
			answer.OK, answer.Code, answer.Source, answer.Validated, answer.Relay = true, "READY", "FRESH", true, true
			answer.Storage, answer.Proposal, answer.Candidate = true, base64.StdEncoding.EncodeToString(proposal), hex.EncodeToString(sum[:])
			answer.Import = "READY"
			entry["nonce"] = nonce
		}
		entry["code"], entry["source"] = answer.Code, answer.Source
	case "inspect":
		public, err := base64.StdEncoding.DecodeString(call.Public)
		if call.ID != 2 || err != nil || len(public) != 64 || len(call.Anchor) != 32 {
			return reject("inspect fields")
		}
		answer.Public, answer.Device = call.Public, reference(public)
		nonce, cached := valid(call.Cached, answer.Device)
		entry["cache_valid"], entry["nonce"] = cached, nonce
		if cached {
			answer.OK, answer.Code, answer.Validated, answer.Relay = true, "READY", true, true
		} else {
			answer.Code = "NATIVE_VALIDATION_FAILED"
		}
	case "receipt":
		if call.ID != 3 || !private() || !attempt() || (call.Phase != "import" && call.Phase != "restart") ||
			!version.MatchString(call.AppVersion) || call.Version < 1 {
			return reject("receipt fields")
		}
		result := call.Import
		if result == "" {
			result = "MISSING"
			if _, cached := valid(call.Cached, answer.Device); cached {
				result = "READY"
			}
		}
		if !results[result] {
			return reject("receipt result")
		}
		now := time.Now().Unix()
		body := receipt{Version: 1, Type: "READINESS_IMPORT_RESULT", Correlation: call.Attempt.Challenge, Challenge: call.Attempt.Challenge,
			Fetch: call.Attempt.Fetch, Result: result, Provisioning: "NOT_READY", Bootstrap: "NOT_READY", ObservedAt: now,
			Phase: call.Phase, AppVersion: call.AppVersion, VersionCode: call.Version, FailureReason: result}
		if result == "READY" {
			body.Provisioning, body.Bootstrap, body.Usable, body.FailureReason = "PRESENT_VALID", "PRESENT_VALID", true, "NONE"
			body.Revision, body.MinimumCRL, body.ExpiresAt = 1, 1, now+3600
		}
		encoded, err := json.Marshal(body)
		if err != nil {
			return reject("receipt encoding")
		}
		answer.OK, answer.Code, answer.Receipt = true, "RECEIPT_READY", encoded
		entry["phase"], entry["result"], entry["app_version"], entry["version_code"] = call.Phase, result, call.AppVersion, call.Version
	case "ack":
		var sent receipt
		if call.ID != 4 || !private() || strict(call.Receipt, &sent) != nil || sent.Type != "READINESS_IMPORT_RESULT" ||
			call.Underlying <= 0 || call.Budget <= 0 || call.Budget > 15000 {
			return reject("ack fields")
		}
		answer.OK, answer.Code = true, "ACK_RECEIVED"
		entry["receipt_result"], entry["receipt_phase"] = sent.Result, sent.Phase
	default:
		return reject("action")
	}
	if err := write(answer); err != nil {
		return reject("reply")
	}
	note(dir, entry)
	return 0
}

// One session attempt in --stdio mode.
type worker struct {
	dir   string
	steps plan

	gate     sync.Mutex
	state    string
	fault    string
	kind     string
	code     string
	started  bool
	stopping bool
	stopped  bool
	halted   bool
	engine   *exec.Cmd
	ended    chan struct{}
	kept     int // by the service, since the workers before this one
	told     int // to the service instead
}

func (w *worker) set(from, to string) bool {
	w.gate.Lock()
	defer w.gate.Unlock()
	if w.state != from {
		return false
	}
	w.state = to
	return true
}

func (w *worker) fail(reason string) {
	w.gate.Lock()
	changed := w.started && !w.stopped && w.state != "FAILED"
	if changed {
		w.state, w.fault = "FAILED", reason
		if w.told > 0 {
			w.told++
		}
	}
	w.gate.Unlock()
	if changed {
		note(w.dir, map[string]any{"mode": "session", "event": "failed", "error": reason})
	}
}

func (w *worker) reply(id uint64, ok bool) workerReply {
	w.gate.Lock()
	defer w.gate.Unlock()
	answer := workerReply{Schema: 1, ID: id, OK: ok, State: w.state}
	if w.state == "FAILED" {
		answer.Error = w.fault
	}
	if w.state == "PACKET_READY" || w.state == "ROUTE_CONFIRMING" || w.state == "CONNECTED" {
		answer.Interface, answer.MTU = adapter, mtu
	}
	if w.told > 0 {
		answer.Meetings = &meetings{w.told}
	}
	return answer
}

func present() bool {
	_, err := net.InterfaceByName(adapter)
	return err == nil
}

func addresses() []string {
	found := []string{}
	link, err := net.InterfaceByName(adapter)
	if err != nil {
		return found
	}
	list, err := link.Addrs()
	if err != nil {
		return found
	}
	for _, item := range list {
		found = append(found, item.String())
	}
	sort.Strings(found)
	return found
}

// The packet path: the pinned Xray creates the adapter and sends everything to the fixture.
func (w *worker) launch() error {
	config := fmt.Sprintf(`{"log":{"loglevel":"warning"},"inbounds":[{"protocol":"tun","settings":{"name":%q,"MTU":%d}}],`+
		`"outbounds":[{"protocol":"freedom","settings":{"redirect":"127.0.0.1:%d"}}]}`, adapter, mtu, w.steps.Port)
	output, err := os.OpenFile(filepath.Join(w.dir, "stand-in-engine.log"), os.O_APPEND|os.O_CREATE|os.O_WRONLY, 0o600)
	if err != nil {
		return err
	}
	engine := exec.Command(filepath.Join(w.dir, "xray.exe"), "run", "-format", "json", "-config", "stdin:")
	engine.Dir = w.dir
	engine.Stdin = strings.NewReader(config)
	engine.Stdout, engine.Stderr = output, output
	engine.Env = append(os.Environ(), "XRAY_LOCATION_ASSET="+w.dir, "XRAY_LOCATION_CONFIG="+w.dir)
	if err := engine.Start(); err != nil {
		output.Close()
		return err
	}
	ended := make(chan struct{})
	w.gate.Lock()
	w.engine, w.ended = engine, ended
	w.gate.Unlock()
	go func() {
		_ = engine.Wait()
		output.Close()
		close(ended)
		w.gate.Lock()
		expected := w.stopping
		w.gate.Unlock()
		if !expected {
			w.fail("IO_CLOSED")
		}
	}()
	return nil
}

// Ends the packet path. The service allows four seconds for an answer to stop, so the wait
// for Windows to remove the adapter is shorter than that; the service checks the removal itself.
// What happened is logged once: whether the engine could be ended, how long that took and how
// long the slowest look at the adapter list took.
func (w *worker) halt() {
	w.gate.Lock()
	w.stopping = true
	engine, ended, first := w.engine, w.ended, !w.halted
	w.halted = true
	w.gate.Unlock()
	if engine == nil {
		return
	}
	began := time.Now()
	deadline := began.Add(2500 * time.Millisecond)
	fault := ""
	if err := engine.Process.Kill(); err != nil {
		fault = err.Error()
	}
	over := false
	select {
	case <-ended:
		over = true
	case <-time.After(2 * time.Second):
	}
	exit := time.Since(began)
	slowest := time.Duration(0)
	look := func() bool {
		from := time.Now()
		found := present()
		slowest = max(slowest, time.Since(from))
		return found
	}
	left := look()
	for left && time.Now().Before(deadline) {
		time.Sleep(100 * time.Millisecond)
		left = look()
	}
	if first {
		note(w.dir, map[string]any{"mode": "session", "event": "halted", "kill_error": fault, "engine_ended": over,
			"engine_ms": exit.Milliseconds(), "adapter_left": left, "look_ms": slowest.Milliseconds(), "ms": time.Since(began).Milliseconds()})
	}
}

func (w *worker) run() {
	time.Sleep(300 * time.Millisecond)
	switch w.kind {
	case "exit":
		// What the accepted worker does today when its dial is refused: it ends instead of reporting.
		note(w.dir, map[string]any{"mode": "session", "event": "exit"})
		os.Exit(2)
	case "fail":
		w.fail(w.code)
		return
	case "hold":
		return
	}
	if !w.set("CONNECTING", "TRANSPORT_READY") {
		return
	}
	w.gate.Lock()
	if !w.steps.Older {
		w.told = w.kept + 1
	}
	w.gate.Unlock()
	if err := w.launch(); err != nil {
		w.fail("STAND_IN_ENGINE_FAILED")
		return
	}
	for deadline := time.Now().Add(40 * time.Second); !present(); {
		w.gate.Lock()
		over := w.state != "TRANSPORT_READY"
		w.gate.Unlock()
		if over {
			return
		}
		if time.Now().After(deadline) {
			w.fail("STAND_IN_ADAPTER_MISSING")
			return
		}
		time.Sleep(100 * time.Millisecond)
	}
	if !w.set("TRANSPORT_READY", "PACKET_READY") {
		return
	}
	note(w.dir, map[string]any{"mode": "session", "event": "packet-ready"})
	// The service has 30 seconds to route the adapter and say so.
	time.Sleep(30 * time.Second)
	w.gate.Lock()
	late := w.state == "PACKET_READY"
	w.gate.Unlock()
	if late {
		w.halt()
		w.fail("DEADLINE")
	}
}

func (w *worker) confirm() {
	time.Sleep(500 * time.Millisecond)
	if w.kind == "lose" {
		// The session ends after its routes were acknowledged and before CONNECTED. The accepted
		// worker reports that as FAILED with UNKNOWN, whatever closed its transport.
		w.halt()
		w.fail(w.code)
		return
	}
	if !w.set("ROUTE_CONFIRMING", "CONNECTED") {
		return
	}
	note(w.dir, map[string]any{"mode": "session", "event": "connected"})
	if w.kind != "drop" {
		return
	}
	time.Sleep(4 * time.Second)
	w.gate.Lock()
	connected := w.state == "CONNECTED"
	w.gate.Unlock()
	if connected {
		w.halt()
		w.fail(w.code)
	}
}

func (w *worker) handle(call *request) (workerReply, int) {
	switch call.Action {
	case "start":
		body := call.Start
		var response readiness
		if w.started || body == nil || body.Attempt < 1 || body.Budget < 1 || body.Budget > 200000 || body.Profile != "P0" ||
			body.Resolver != "1.1.1.1:53" || body.Underlying <= 0 || len(body.Identity) != 64 || len(body.Anchor) != 32 || (body.Meetings == nil) != w.steps.Older ||
			strict(body.Readiness, &response) != nil {
			note(w.dir, map[string]any{"mode": "session", "event": "rejected", "reason": "start fields"})
			answer := w.reply(call.ID, false)
			answer.Error = "START_REJECTED"
			return answer, -1
		}
		_, device, _ := derive(body.Identity)
		step := w.steps.Attempts[min(int(body.Attempt)-1, len(w.steps.Attempts)-1)]
		w.kind, w.code, _ = strings.Cut(step, ":")
		if (w.kind == "fail" || w.kind == "lose" || w.kind == "drop") && !code.MatchString(w.code) {
			note(w.dir, map[string]any{"mode": "session", "event": "rejected", "reason": "plan step"})
			answer := w.reply(call.ID, false)
			answer.Error = "START_REJECTED"
			return answer, -1
		}
		w.gate.Lock()
		w.started, w.state = true, "CONNECTING"
		if body.Meetings != nil {
			w.kept = body.Meetings.Count
		}
		w.gate.Unlock()
		note(w.dir, map[string]any{"mode": "session", "event": "start", "attempt": body.Attempt, "budget_ms": body.Budget,
			"profile": body.Profile, "resolver": body.Resolver, "underlying_index": body.Underlying, "step": step,
			"nonce": response.Nonce, "readiness_owner": response.Owner == device,
			"identity_bytes": len(body.Identity), "anchor_bytes": len(body.Anchor), "meetings": w.kept})
		go w.run()
		return w.reply(call.ID, true), -1
	case "status":
		answer := w.reply(call.ID, true)
		if !w.started && !w.steps.Older {
			answer.Meetings = &meetings{}
		}
		return answer, -1
	case "routed":
		if !w.set("PACKET_READY", "ROUTE_CONFIRMING") {
			note(w.dir, map[string]any{"mode": "session", "event": "rejected", "reason": "routed out of order"})
			answer := w.reply(call.ID, false)
			answer.Error = "ROUTE_ACK_REJECTED"
			return answer, -1
		}
		note(w.dir, map[string]any{"mode": "session", "event": "routed", "addresses": addresses()})
		go w.confirm()
		return w.reply(call.ID, true), -1
	case "stop":
		note(w.dir, map[string]any{"mode": "session", "event": "stop"})
		w.halt()
		w.gate.Lock()
		w.state, w.stopped = "DISCONNECTED", true
		w.gate.Unlock()
		return w.reply(call.ID, true), 0
	}
	note(w.dir, map[string]any{"mode": "session", "event": "rejected", "reason": "action"})
	return w.reply(call.ID, false), -1
}

func session(dir string, steps plan) int {
	names := []string{}
	for _, item := range os.Environ() {
		name, _, _ := strings.Cut(item, "=")
		if name != "" {
			names = append(names, strings.ToUpper(name))
		}
	}
	sort.Strings(names)
	current, _ := os.Getwd()
	note(dir, map[string]any{"mode": "session", "event": "launched", "environment": names, "path": os.Getenv("PATH"), "directory": current})
	w := &worker{dir: dir, steps: steps, state: "DISCONNECTED"}
	for {
		raw, err := read(os.Stdin)
		if err != nil {
			// The service closed the pipe or is gone. Leave nothing behind.
			w.halt()
			note(dir, map[string]any{"mode": "session", "event": "input-ended"})
			return 0
		}
		call, err := decode(raw)
		if err != nil {
			w.halt()
			note(dir, map[string]any{"mode": "session", "event": "rejected", "reason": "request: " + err.Error()})
			return 3
		}
		answer, exit := w.handle(call)
		if err := write(answer); err != nil {
			w.halt()
			return 3
		}
		if exit >= 0 {
			return exit
		}
	}
}

func main() {
	executable, err := os.Executable()
	if err != nil || len(os.Args) != 2 {
		os.Exit(64)
	}
	dir := filepath.Dir(executable)
	switch os.Args[1] {
	case "--materials-stdio":
		os.Exit(materials(dir, load(dir)))
	case "--stdio":
		os.Exit(session(dir, load(dir)))
	}
	os.Exit(64)
}
