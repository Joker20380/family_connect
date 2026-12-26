package bridge

import (
	"bytes"
	"encoding/json"
	"errors"
	"sync"
)

// Reasons continue the negative ABI codes. They reach the application twice: live in
// the status record of a running session and, after the tunnel ended, as the code of
// the error the system keeps for the last disconnect.
const (
	ReasonAccessDenied   = -10 // the gateway or the family refused this device
	ReasonAccessData     = -11 // access data could not be obtained and nothing usable is saved
	ReasonNotActivated   = -12 // device key or profile missing, damaged or made for another device
	ReasonGatewayTimeout = -13 // the gateway did not answer in time
	ReasonNetwork        = -14 // the network failed while connecting
	ReasonNoTraffic      = -15 // connected, but the check through the tunnel got no answer
	ReasonClock          = -16 // access data or certificates are outside their validity: device clock
	ReasonTrust          = -17 // TLS trust was refused
)

// Failure is what a product opener returns: a reason for the owner and a short
// technical detail for diagnostics. Neither carries addresses, names or keys.
type Failure struct {
	Reason int
	Detail string
}

func (failure *Failure) Error() string { return failure.Detail }

func failed(reason int, detail string) error { return &Failure{Reason: reason, Detail: detail} }

// Info is the status record of one session.
type Info struct {
	Transport string `json:"transport"`
	Stage     string `json:"stage"`
	Reason    int    `json:"reason"`
	Detail    string `json:"detail,omitempty"`
	Source    string `json:"source,omitempty"`
	Fallback  bool   `json:"fallback"`
	Received  uint64 `json:"received"`
	Sent      uint64 `json:"sent"`
}

// Report is shared by an opener and its bridge. The opener writes stages and the
// state the application has to store; the bridge adds the terminal state.
type Report struct {
	mu       sync.Mutex
	info     Info
	cache    []byte
	pending  bool
	meetings func() []byte
	kept     []byte // what the application has stored of them
	traffic  func() (uint64, uint64)
}

func NewReport(transport string) *Report {
	return &Report{info: Info{Transport: transport, Stage: "starting"}}
}

func (report *Report) stage(name string) {
	report.mu.Lock()
	defer report.mu.Unlock()
	if report.info.Reason == 0 {
		report.info.Stage = name
	}
}

func (report *Report) note(detail string) {
	report.mu.Lock()
	defer report.mu.Unlock()
	report.info.Detail = detail
}

func (report *Report) source(name string) {
	report.mu.Lock()
	defer report.mu.Unlock()
	report.info.Source = name
}

// fallback records that the session goes on with another transport than the one the
// owner chose.
func (report *Report) fallback(transport string) {
	report.mu.Lock()
	defer report.mu.Unlock()
	report.info.Fallback, report.info.Transport, report.info.Detail = true, transport, ""
}

func (report *Report) counters(traffic func() (uint64, uint64)) {
	report.mu.Lock()
	defer report.mu.Unlock()
	report.traffic = traffic
}

// fail keeps the first reason: later ones are consequences of the teardown.
func (report *Report) fail(reason int, detail string) {
	report.mu.Lock()
	defer report.mu.Unlock()
	if report.info.Reason == 0 {
		report.info.Reason, report.info.Stage = reason, "failed"
		if detail != "" {
			report.info.Detail = detail
		}
	}
}

func (report *Report) stopped() {
	report.mu.Lock()
	defer report.mu.Unlock()
	if report.info.Reason == 0 {
		report.info.Stage = "stopped"
	}
	report.traffic = nil
}

// propose hands the application a readiness state that must replace the saved one.
func (report *Report) propose(state []byte) {
	report.mu.Lock()
	defer report.mu.Unlock()
	clear(report.cache)
	report.cache, report.pending = append([]byte(nil), state...), true
}

// TakeCache returns the state to store, once. A buffer that is too small leaves it
// pending and reports the size needed.
func (report *Report) TakeCache(capacity int) ([]byte, int) {
	report.mu.Lock()
	defer report.mu.Unlock()
	if !report.pending {
		return nil, 0
	}
	if len(report.cache) > capacity {
		return nil, len(report.cache)
	}
	state := report.cache
	report.cache, report.pending = nil, false
	return state, len(state)
}

// Keep lets the application store what the session knows of the meetings of its
// gateway, in place of what it has stored before.
func (report *Report) Keep(stored []byte, meetings func() []byte) {
	report.mu.Lock()
	defer report.mu.Unlock()
	report.meetings, report.kept = meetings, bytes.Clone(stored)
}

// TakeMeetings returns that, once after every change: when the session has come up and
// when it has ended by itself. A buffer that is too small leaves it pending and reports
// the size needed.
func (report *Report) TakeMeetings(capacity int) ([]byte, int) {
	report.mu.Lock()
	meetings := report.meetings
	report.mu.Unlock()
	if meetings == nil {
		return nil, 0
	}
	notes := meetings()
	report.mu.Lock()
	defer report.mu.Unlock()
	if len(notes) == 0 || bytes.Equal(notes, report.kept) {
		return nil, 0
	}
	if len(notes) > capacity {
		return nil, len(notes)
	}
	report.kept = notes
	return bytes.Clone(notes), len(notes)
}

func (report *Report) Snapshot() Info {
	report.mu.Lock()
	info, traffic := report.info, report.traffic
	report.mu.Unlock()
	if traffic != nil {
		info.Received, info.Sent = traffic()
	}
	return info
}

func (report *Report) JSON() []byte {
	raw, err := json.Marshal(report.Snapshot())
	if err != nil {
		return []byte("{}")
	}
	return raw
}

func reasonOf(err error) (int, string, bool) {
	var failure *Failure
	if errors.As(err, &failure) && failure.Reason < 0 {
		return failure.Reason, failure.Detail, true
	}
	return 0, "", false
}
