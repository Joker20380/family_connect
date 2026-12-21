package main

import (
	"bufio"
	"context"
	"crypto/tls"
	"encoding/pem"
	"errors"
	"fmt"
	"io"
	"net"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"testing"
	"time"
)

type diagnosticPipe struct{ net.Conn }

func (pipe diagnosticPipe) CloseWrite() error { return nil }
func (pipe diagnosticPipe) diagnosticSnapshot() map[string]any {
	return map[string]any{"mux_terminal_cause": diagnosticErrors(io.ErrUnexpectedEOF)}
}

func TestDiagnosticHTTPSCause(test *testing.T) {
	fixture := httptest.NewTLSServer(http.HandlerFunc(func(http.ResponseWriter, *http.Request) {}))
	certificate := fixture.Certificate()
	configuration := fixture.TLS.Clone()
	fixture.Close()
	root := filepath.Join(test.TempDir(), "root.pem")
	if err := os.WriteFile(root, pem.EncodeToMemory(&pem.Block{Type: "CERTIFICATE", Bytes: certificate.Raw}), 0600); err != nil {
		test.Fatal(err)
	}
	test.Setenv("SSL_CERT_FILE", root)
	test.Setenv("SSL_CERT_DIR", test.TempDir())
	for _, scenario := range []struct {
		name, response, stage string
		cancelled             bool
	}{
		{"success", "HTTP/1.1 200 OK\r\nContent-Length: 2\r\nConnection: close\r\n\r\nok", "", false},
		{"eof", "", "response_headers", false},
		{"malformed", "not-http\r\n\r\n", "response_headers", false},
		{"short_body", "HTTP/1.1 200 OK\r\nContent-Length: 5\r\n\r\nx", "body", false},
		{"cancelled", "", "response_headers", true},
	} {
		test.Run(scenario.name, func(test *testing.T) {
			ctx, cancel := context.WithTimeout(context.Background(), 3*time.Second)
			defer cancel()
			client, server := net.Pipe()
			defer client.Close()
			finished := make(chan error, 1)
			go func() {
				secure := tls.Server(server, configuration)
				defer server.Close()
				if err := secure.HandshakeContext(ctx); err != nil {
					finished <- err
					return
				}
				_, err := http.ReadRequest(bufio.NewReader(secure))
				if err != nil {
					finished <- err
					return
				}
				if scenario.cancelled {
					cancel()
				}
				_, err = io.WriteString(secure, scenario.response)
				finished <- err
				secure.Close()
			}()
			result := map[string]any{}
			err := tcpHTTPS(ctx, diagnosticPipe{client}, tcpConfig{Host: "example.com", Port: 443, Path: "/"}, result)
			if serverError := <-finished; serverError != nil {
				test.Fatal(serverError)
			}
			if scenario.stage == "" {
				if err != nil || result["first_failure"] != nil {
					test.Fatalf("success %v %v", err, result)
				}
				return
			}
			if err == nil {
				test.Fatal("missing failure")
			}
			first, ok := result["first_failure"].(map[string]any)
			if !ok || first["stage"] != scenario.stage {
				test.Fatalf("wrong first cause %v", result)
			}
			if len(first["error_chain"].([]map[string]string)) == 0 {
				test.Fatal("missing original error")
			}
			if first["mux_terminal_cause"].([]map[string]string)[0]["message"] != io.ErrUnexpectedEOF.Error() {
				test.Fatal("missing pre-cleanup terminal snapshot")
			}
			if scenario.cancelled && len(first["context_error"].([]map[string]string)) == 0 {
				test.Fatal("lost cancellation")
			}
			before := fmt.Sprint(first)
			cancel()
			diagnosticStage(ctx, result, diagnosticPipe{client}, "cleanup", context.Canceled)
			if fmt.Sprint(result["first_failure"]) != before {
				test.Fatal("cleanup changed first cause")
			}
		})
	}
}

func TestDiagnosticWrappedError(test *testing.T) {
	chain := diagnosticErrors(fmt.Errorf("read: %w", io.ErrUnexpectedEOF))
	if len(chain) != 2 || chain[1]["message"] != io.ErrUnexpectedEOF.Error() {
		test.Fatal(chain)
	}
	if !errors.Is(fmt.Errorf("read: %w", io.ErrUnexpectedEOF), io.ErrUnexpectedEOF) {
		test.Fatal("unwrap")
	}
}
