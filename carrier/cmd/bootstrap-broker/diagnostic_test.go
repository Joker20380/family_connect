package main

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"io"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"
	"time"

	"github.com/Joker20380/family_connect/carrier/roombroker"
)

func TestBrokerReasonIsAnEnum(test *testing.T) {
	for _, code := range []roombroker.Code{"authorization_changed", "lifetime_expired", "gateway_session_failed", "provider_timeout", "provider_forbidden"} {
		if brokerReason(code) != string(code) {
			test.Fatal("reason lost")
		}
	}
	if brokerReason(roombroker.Code("https://private/?token=secret")) != "unknown" {
		test.Fatal("raw error exposed")
	}
}

func TestFailureEventKnownAndWrappedCodes(test *testing.T) {
	for _, stage := range []string{"options", "provider", "runtime"} {
		for _, reason := range []roombroker.Code{
			"invalid_options", "provider_credentials_unavailable", "credentials_rejected", "invalid_limits", "listen_failed", "observer_path",
			"seed_configuration", "seed_busy", "seed_creation_failed", "seed_not_ready", "seed_publication_failed", "seed_publication_rejected", "seed_closed",
			"provider_timeout", "provider_forbidden", "cancelled",
		} {
			for _, wrapped := range []bool{false, true} {
				test.Run(fmt.Sprintf("%s/%s/wrapped=%t", stage, string(reason), wrapped), func(test *testing.T) {
					var failure error = reason
					if wrapped {
						failure = fmt.Errorf("private URL https://private/?token=secret: %w", fmt.Errorf("private key: %w", failure))
					}
					assertFailureEvent(test, stage, failure, stage, string(reason))
				})
			}
		}
	}
}

type unprintableError struct{}

func (unprintableError) Error() string {
	panic("arbitrary error text must never be evaluated")
}

func TestFailureEventRedactsUnknownErrorsAndStages(test *testing.T) {
	secret := "https://private/?token=secret configuration=password private-key"
	for _, failure := range []error{
		errors.New(secret), roombroker.Code(secret), fmt.Errorf("%s: %w", secret, roombroker.Code(secret)),
		roombroker.Code(""), errors.New("provider_timeout"), unprintableError{},
	} {
		assertFailureEvent(test, "runtime", failure, "runtime", "unknown")
	}
	assertFailureEvent(test, secret, roombroker.Code("listen_failed"), "unknown", "listen_failed")
}

func assertFailureEvent(test *testing.T, stage string, failure error, expectedStage, expectedCode string) {
	test.Helper()
	var output bytes.Buffer
	before := time.Now()
	if status := exitStatus(&output, stage, failure); status != 1 {
		test.Fatalf("exit status = %d, want 1", status)
	}
	after := time.Now()
	lines := strings.Split(strings.TrimSuffix(output.String(), "\n"), "\n")
	if len(lines) != 2 || lines[1] != "bootstrap broker stopped" {
		test.Fatal("expected exactly one diagnostic event and the existing stop message")
	}
	var event map[string]string
	if err := json.Unmarshal([]byte(lines[0]), &event); err != nil {
		test.Fatal("invalid diagnostic JSON")
	}
	if len(event) != 4 || event["event"] != "bootstrap_broker_stopped" || event["stage"] != expectedStage || event["code"] != expectedCode {
		test.Fatal("unexpected diagnostic fields")
	}
	stamp, err := time.Parse(time.RFC3339Nano, event["utc"])
	if err != nil || !strings.HasSuffix(event["utc"], "Z") || stamp.Before(before) || stamp.After(after) {
		test.Fatal("diagnostic timestamp must be current UTC")
	}
	for _, forbidden := range []string{"https://", "token", "secret", "configuration=password", "password", "private", "room broker:"} {
		if strings.Contains(output.String(), forbidden) {
			test.Fatal("diagnostic leaked unapproved text")
		}
	}
}

type failingDiagnosticWriter struct {
	calls int
}

func (writer *failingDiagnosticWriter) Write([]byte) (int, error) {
	writer.calls++
	return 0, errors.New("private logging failure token=secret")
}

func TestFailureEventWriteErrorPreservesExitStatus(test *testing.T) {
	writer := &failingDiagnosticWriter{}
	if status := exitStatus(writer, "runtime", roombroker.Code("seed_not_ready")); status != 1 {
		test.Fatalf("logging failure replaced exit status: %d", status)
	}
	if writer.calls != 2 {
		test.Fatalf("expected one event attempt and existing stop message, got %d writes", writer.calls)
	}
}

func TestSuccessDoesNotEmitFailureEvent(test *testing.T) {
	writer := &failingDiagnosticWriter{}
	if status := exitStatus(writer, "runtime", nil); status != 0 || writer.calls != 0 {
		test.Fatal("successful completion emitted a failure or changed exit status")
	}
}

func TestRunReportsOnlyObservedStage(test *testing.T) {
	for _, scenario := range []struct {
		name, token, stage, code string
		arguments                []string
	}{
		{"invalid options before provider", "", "options", "invalid_options", []string{"--listen", "not-an-address"}},
		{"provider construction", "", "provider", "provider_credentials_unavailable", nil},
		{"runtime profile failure", "unit-test-token", "runtime", "credentials_rejected", nil},
	} {
		test.Run(scenario.name, func(test *testing.T) {
			originalFlags, originalArgs := flag.CommandLine, os.Args
			test.Cleanup(func() { flag.CommandLine, os.Args = originalFlags, originalArgs })
			test.Setenv("YANDEX_TELEMOST_OAUTH_TOKEN", scenario.token)
			flag.CommandLine = flag.NewFlagSet("bootstrap-broker-test", flag.ContinueOnError)
			flag.CommandLine.SetOutput(io.Discard)
			os.Args = append([]string{"bootstrap-broker-test", "--family-config", filepath.Join(test.TempDir(), "missing-profile.json")}, scenario.arguments...)
			stage, failure := run()
			if stage != scenario.stage || !errors.Is(failure, roombroker.Code(scenario.code)) {
				test.Fatal("failure attributed to an unobserved stage or wrong code")
			}
			assertFailureEvent(test, stage, failure, scenario.stage, scenario.code)
		})
	}
}

func TestMainPreservesProcessExitCodes(test *testing.T) {
	if os.Getenv("FC_TEST_BOOTSTRAP_MAIN") == "1" {
		flag.CommandLine = flag.NewFlagSet("bootstrap-broker-test", flag.ExitOnError)
		os.Args = append([]string{"bootstrap-broker-test"}, os.Args[3:]...)
		main()
		return
	}
	for _, scenario := range []struct {
		name, token, stage, code string
		arguments                []string
		status                   int
	}{
		{"options", "", "options", "invalid_options", []string{"--listen", "invalid"}, 1},
		{"provider", "", "provider", "provider_credentials_unavailable", nil, 1},
		{"runtime", "unit-test-token", "runtime", "credentials_rejected", []string{"--family-config", filepath.Join(test.TempDir(), "missing-profile.json")}, 1},
		{"flag parse", "", "", "", []string{"--unknown-option"}, 2},
	} {
		test.Run(scenario.name, func(test *testing.T) {
			ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
			defer cancel()
			arguments := append([]string{"-test.run=^TestMainPreservesProcessExitCodes$", "--"}, scenario.arguments...)
			command := exec.CommandContext(ctx, os.Args[0], arguments...)
			command.Env = append(os.Environ(), "FC_TEST_BOOTSTRAP_MAIN=1", "YANDEX_TELEMOST_OAUTH_TOKEN="+scenario.token)
			output, err := command.CombinedOutput()
			var failure *exec.ExitError
			if !errors.As(err, &failure) || failure.ExitCode() != scenario.status {
				test.Fatal("process exit code changed")
			}
			if scenario.status == 2 {
				if bytes.Contains(output, []byte("bootstrap_broker_stopped")) {
					test.Fatal("flag-parser exit misreported as a runtime failure")
				}
				return
			}
			var event map[string]string
			lines := bytes.Split(bytes.TrimSpace(output), []byte("\n"))
			if len(lines) != 2 || json.Unmarshal(lines[0], &event) != nil || event["stage"] != scenario.stage || event["code"] != scenario.code {
				test.Fatal("process did not emit exactly one correctly attributed failure event")
			}
		})
	}
}
