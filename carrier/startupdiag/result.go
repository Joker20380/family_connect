package startupdiag

type Result struct {
	Schema                    int                 `json:"schema"`
	Attempt                   int64               `json:"attempt"`
	StartedUnixMS             int64               `json:"started_unix_ms"`
	ObservedMS                int64               `json:"observed_ms"`
	CompletedMS               int64               `json:"completed_ms"`
	Complete                  bool                `json:"complete"`
	Status                    string              `json:"status"`
	Stage                     string              `json:"stage"`
	Cause                     string              `json:"cause"`
	DirectoryFingerprint      string              `json:"directory_fingerprint,omitempty"`
	Observation               *Observation        `json:"observation,omitempty"`
	LocalStop                 *LocalStop          `json:"local_stop,omitempty"`
	BootstrapExchanges        []BootstrapExchange `json:"bootstrap_exchanges,omitempty"`
	BootstrapExchangesDropped uint64              `json:"bootstrap_exchanges_dropped,omitempty"`
	SeedRoom                  *SeedRoom           `json:"seed_room,omitempty"`
	// Meeting is there if the device knows a standing meeting of its gateway:
	// KNOWN (it was not needed so far), TRIED (the device looked for its gateway
	// there) or USED (it found it there).
	Meeting string `json:"meeting,omitempty"`
	// MeetingFailure is why the device has not got to its gateway there the last
	// time that it looked, as meeting.Reason names it. It is also there if a
	// later look or Telemost has led to the gateway.
	MeetingFailure string `json:"meeting_failure,omitempty"`
}

const BootstrapExchangeLimit = 4

type BootstrapExchange struct {
	Tag                 string `json:"bootstrap_exchange_tag"`
	FamilyAuthenticated bool   `json:"family_authenticated"`
}

type Observation struct {
	BootstrapExchangeTag string `json:"bootstrap_exchange_tag,omitempty"`
	Point                string `json:"point"`
	ErrorCategory        string `json:"error_category"`
	ContextState         string `json:"context_state"`
	StopAtObservation    string `json:"stop_at_observation"`
	ElapsedMS            int64  `json:"elapsed_ms"`
}

// SeedRoom counts what this device met in the shared bootstrap room while it
// asked the gateway for a session. It carries no identifiers.
type SeedRoom struct {
	// State is ANSWERED, BUSY (the gateway talks to another device), SILENT
	// (somebody who is not a device sends video but does not answer), ABSENT (no
	// video except from other waiting devices) or UNKNOWN.
	State string `json:"state"`
	// Requests are sent by this device. Devices and Replies count the other
	// devices that ask and the gateway messages addressed to them.
	Requests uint64 `json:"requests"`
	Devices  uint64 `json:"devices"`
	Replies  uint64 `json:"replies"`
	// Tracks carried video of other participants, Refused exceeded the limit of
	// tracks this device accepts, Frames came in all accepted tracks.
	Tracks  uint64 `json:"tracks"`
	Refused uint64 `json:"refused"`
	Frames  uint64 `json:"frames"`
}

type LocalStop struct {
	Source    string `json:"source"`
	ElapsedMS int64  `json:"elapsed_ms"`
}
