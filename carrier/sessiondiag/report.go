package sessiondiag

import (
	"context"
	"errors"
	"io"
	"net"
	"time"

	"github.com/Joker20380/family_connect/carrier/familysession"
	"github.com/Joker20380/family_connect/carrier/reliablestream"
	"github.com/Joker20380/family_connect/carrier/sessiontrace"
	"github.com/Joker20380/family_connect/carrier/tcpforward"
	"github.com/Joker20380/family_connect/carrier/telemost"
)

type Report struct {
	MuxLifecycle         *tcpforward.MuxLifecycle       `json:"mux_lifecycle,omitempty"`
	ProtocolErrorReasons tcpforward.ProtocolErrorCounts `json:"protocol_error_reasons"`
	SpeedProfile         string                         `json:"speed_profile,omitempty"`
	ReliableLimits       reliablestream.Limits          `json:"reliable_limits"`
	Paths                []reliablestream.Path          `json:"paths,omitempty"`
	RetryBytes           uint64                         `json:"retry_bytes"`
	MuxProfile           string                         `json:"mux_profile,omitempty"`
	MuxWindow            int                            `json:"mux_window,omitempty"`
	Trace                *sessiontrace.Snapshot         `json:"lifecycle,omitempty"`
	CorrelationStatus    string                         `json:"correlation_status"`
	SessionTag           string                         `json:"session_tag"`
	TerminalReason       string                         `json:"terminal_reason"`
	TerminalAtMS         int64                          `json:"terminal_at_ms"`
	ObservedAtMS         int64                          `json:"observed_at_ms"`
	ReliableTerminal     string                         `json:"reliable_terminal"`
	SignalingFailure     string                         `json:"signaling_failure"`
	SignalingReadError   string                         `json:"signaling_read_error,omitempty"`
	ICEFailure           string                         `json:"ice_failure"`
	EvidenceDropped      uint64                         `json:"evidence_dropped"`
	SubscriberState      string                         `json:"subscriber_state"`
	PublisherState       string                         `json:"publisher_state"`
	Retransmissions      uint64                         `json:"retransmissions"`
	RecoveryTimeouts     uint64                         `json:"recovery_timeouts"`
	ReceivedFrames       uint64                         `json:"received_frames"`
	SentFrames           uint64                         `json:"sent_frames"`
	ProtocolErrors       uint64                         `json:"protocol_errors"`
	DNSResponses         uint64                         `json:"dns_responses"`
	DNSErrors            uint64                         `json:"dns_errors"`
	OpenOK               uint64                         `json:"tcp_open_ok"`
	OpenErrors           uint64                         `json:"tcp_open_errors"`
	AdmissionWaits       uint64                         `json:"tcp_admission_waits"`
	AdmissionRejected    uint64                         `json:"tcp_admission_rejected"`
	AdmissionTimeouts    uint64                         `json:"tcp_admission_timeouts"`
	AdmissionCancelled   uint64                         `json:"tcp_admission_cancelled"`
	AdmissionWaiting     int                            `json:"tcp_admission_waiting"`
	LeaseRejected        uint64                         `json:"lease_admission_rejected"`
	SentBytes            uint64                         `json:"sent_bytes"`
	ReceivedBytes        uint64                         `json:"received_bytes"`
}

func Delivery(reliable reliablestream.Stats, media telemost.Stats) *sessiontrace.Delivery {
	value := sessiontrace.CloneDelivery(media.Delivery)
	if value == nil {
		value = &sessiontrace.Delivery{}
	}
	value.Flow = &reliable.Flow
	return value
}

func Reason(err error) string {
	var network net.Error
	switch {
	case err == nil:
		return "NONE"
	case errors.Is(err, reliablestream.ErrExhausted):
		return "RELIABLE_EXHAUSTED"
	case errors.Is(err, reliablestream.ErrProtocol):
		return "RELIABLE_PROTOCOL"
	case errors.Is(err, reliablestream.ErrReset):
		return "REMOTE_RESET"
	case errors.Is(err, reliablestream.ErrClosed):
		return "RELIABLE_CLOSED"
	case errors.Is(err, familysession.ErrRejected):
		return "FAMILY_REJECTED"
	case errors.Is(err, tcpforward.ErrProtocol):
		return "MUX_PROTOCOL"
	case errors.Is(err, context.DeadlineExceeded):
		return "DEADLINE"
	case errors.Is(err, context.Canceled):
		return "CANCELLED"
	case errors.Is(err, io.EOF), errors.Is(err, io.ErrUnexpectedEOF):
		return "EOF"
	case errors.Is(err, net.ErrClosed), errors.Is(err, io.ErrClosedPipe):
		return "IO_CLOSED"
	case errors.As(err, &network):
		if network.Timeout() {
			return "NETWORK_TIMEOUT"
		}
		return "NETWORK_ERROR"
	default:
		return "UNKNOWN"
	}
}

func choice(value string, allowed ...string) string {
	for _, candidate := range allowed {
		if value == candidate {
			return value
		}
	}
	return "UNKNOWN"
}

func Capture(setupID string, err error, terminalAt time.Time, reliable reliablestream.Stats, media telemost.Stats, mux tcpforward.MuxStats) Report {
	report := Report{MuxLifecycle: mux.Lifecycle, ReliableLimits: reliable.Limits, Paths: reliable.Paths, RetryBytes: reliable.RetransmittedBytes, MuxProfile: mux.Profile, MuxWindow: mux.Window, TerminalReason: Reason(err), ObservedAtMS: time.Now().UnixMilli(),
		ReliableTerminal: choice(reliable.Terminal, "", "closed", "recovery_exhausted", "protocol_violation", "remote_reset", "cancelled", "carrier_closed"),
		SignalingFailure: "NONE", ICEFailure: "NONE", EvidenceDropped: media.EvidenceDropped,
		SubscriberState: choice(media.SubscriberState, "new", "connecting", "connected", "disconnected", "failed", "closed"),
		PublisherState:  choice(media.PublisherState, "new", "connecting", "connected", "disconnected", "failed", "closed"),
		Retransmissions: reliable.Retransmissions, RecoveryTimeouts: reliable.Timeouts,
		ReceivedFrames: media.Media.FramesReceived, SentFrames: media.Media.SamplesWritten,
		ProtocolErrorReasons: mux.ProtocolErrorReasons, ProtocolErrors: mux.ProtocolErrors, DNSResponses: mux.DNSResponses, DNSErrors: mux.DNSErrors,
		OpenOK: mux.OpenOK, OpenErrors: mux.OpenErrors, SentBytes: mux.SentBytes, ReceivedBytes: mux.ReceivedBytes,
		AdmissionWaits: mux.AdmissionWaits, AdmissionRejected: mux.AdmissionRejected,
		AdmissionTimeouts: mux.AdmissionTimeouts, AdmissionCancelled: mux.AdmissionCancelled,
		AdmissionWaiting: mux.AdmissionWaiting, LeaseRejected: mux.LeaseRejected}
	if !terminalAt.IsZero() {
		report.TerminalAtMS = terminalAt.UnixMilli()
	}
	report.SessionTag, report.CorrelationStatus = sessiontrace.Tag(setupID)
	for _, event := range media.Evidence {
		if event.Stage == "CONNECTION_STATE" && (event.State == "failed" || event.State == "disconnected") {
			report.ICEFailure = choice(event.Target+"_"+event.State, "SUBSCRIBER_failed", "SUBSCRIBER_disconnected", "PUBLISHER_failed", "PUBLISHER_disconnected")
		}
		if event.Stage == "WS_FAIL" || event.Stage == "SIGNALING_PROTOCOL_FAIL" {
			report.SignalingFailure = choice(event.State, "read_error", "read_timeout", "invalid_json", "close_code_1000", "close_code_1001", "close_code_1002", "close_code_1003", "close_code_1006", "close_code_1007", "close_code_1008", "close_code_1009", "close_code_1010", "close_code_1011", "close_code_1012", "close_code_1013", "close_code_1015")
			report.SignalingReadError = ""
			if sessiontrace.Allowed(event.ReadErrorClass, sessiontrace.SignalingReadErrorClasses) {
				report.SignalingReadError = event.ReadErrorClass
			}
		}
	}
	return report
}
