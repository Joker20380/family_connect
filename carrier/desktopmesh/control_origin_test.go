package desktopmesh

import (
	"context"
	"crypto/ed25519"
	"crypto/rand"
	"crypto/tls"
	"crypto/x509"
	"io"
	"log"
	"math/big"
	"net"
	"net/http"
	"net/http/httptest"
	"strings"
	"sync/atomic"
	"testing"
	"time"

	"github.com/Joker20380/family_connect/carrier/underlay"
)

func TestControlConstructorsUseNLIssuerWithoutMutationReplay(test *testing.T) {
	public, private, err := ed25519.GenerateKey(rand.Reader)
	if err != nil {
		test.Fatal(err)
	}
	template := &x509.Certificate{SerialNumber: big.NewInt(1),
		NotBefore: time.Now().Add(-time.Minute), NotAfter: time.Now().Add(time.Hour),
		IPAddresses: []net.IP{net.ParseIP("185.10.158.212")},
		KeyUsage:    x509.KeyUsageDigitalSignature, ExtKeyUsage: []x509.ExtKeyUsage{x509.ExtKeyUsageServerAuth}}
	certificate, err := x509.CreateCertificate(rand.Reader, template, template, public, private)
	if err != nil {
		test.Fatal(err)
	}
	parsed, err := x509.ParseCertificate(certificate)
	if err != nil {
		test.Fatal(err)
	}
	for _, kind := range []string{"readiness", "normal"} {
		test.Run(kind, func(test *testing.T) {
			var requests, protected atomic.Int32
			var behavior atomic.Int32
			body := []byte(`{"proof":"synthetic-preserved-proof"}`)
			path := "/friends/restricted-readiness/ack"
			if kind == "normal" {
				path = "/friends/configuration/nl"
			}
			server := httptest.NewUnstartedServer(http.HandlerFunc(func(output http.ResponseWriter, request *http.Request) {
				requests.Add(1)
				raw, readErr := io.ReadAll(request.Body)
				if readErr != nil || string(raw) != string(body) || request.Host != "185.10.158.212:8443" ||
					request.Method != http.MethodPost || request.URL.Path != path || request.TLS == nil ||
					request.Header.Get("X-FC-Probe-ID") != strings.Repeat("d", 32) || protected.Load() == 0 {
					test.Error("constructor changed origin, TLS, proof, path or protected socket")
				}
				switch behavior.Load() {
				case 1:
					http.Redirect(output, request, "https://185.251.89.19:8443"+path, http.StatusTemporaryRedirect)
				case 2:
					connection, _, hijackErr := output.(http.Hijacker).Hijack()
					if hijackErr != nil {
						test.Error(hijackErr)
						return
					}
					connection.Close()
				default:
					io.WriteString(output, `{"version":1}`)
				}
			}))
			server.Config.ErrorLog = log.New(io.Discard, "", 0)
			server.TLS = &tls.Config{Certificates: []tls.Certificate{{Certificate: [][]byte{certificate}, PrivateKey: private}}}
			server.StartTLS()
			defer server.Close()
			network, err := underlay.New(context.Background(), "1.1.1.1:53", func(int) bool { protected.Add(1); return true })
			if err != nil {
				test.Fatal(err)
			}
			defer network.Close()
			var transport ReadinessTransport
			var client *http.Client
			if kind == "normal" {
				normal, constructErr := NewNormalHTTPS(network)
				if constructErr != nil {
					test.Fatal(constructErr)
				}
				transport, client = normal, normal.client
			} else {
				readiness, constructErr := NewReadinessHTTPS(network)
				if constructErr != nil {
					test.Fatal(constructErr)
				}
				transport, client = readiness, readiness.client
			}
			defer client.CloseIdleConnections()
			httpTransport := client.Transport.(*http.Transport)
			roots := x509.NewCertPool()
			roots.AddCert(parsed)
			httpTransport.TLSClientConfig = &tls.Config{RootCAs: roots}
			httpTransport.DialContext = func(ctx context.Context, protocol, address string) (net.Conn, error) {
				if address != "185.10.158.212:8443" {
					test.Error("unexpected origin or fallback", address)
					return nil, ErrConfiguration
				}
				return network.DialContext(ctx, protocol, server.Listener.Addr().String())
			}
			for _, mode := range []int32{0, 1, 2} {
				behavior.Store(mode)
				raw, postErr := transport.Post(context.Background(), path, body, strings.Repeat("d", 32))
				if mode == 0 && (postErr != nil || string(raw) != `{"version":1}`) || mode != 0 && postErr == nil {
					test.Fatal("unexpected response", mode, postErr)
				}
				if requests.Load() != mode+1 {
					test.Fatal("mutation replayed after redirect or lost response", requests.Load())
				}
			}
			client.CloseIdleConnections()
			httpTransport.TLSClientConfig = &tls.Config{RootCAs: x509.NewCertPool()}
			if _, err := transport.Post(context.Background(), path, body, strings.Repeat("d", 32)); err == nil || requests.Load() != 3 {
				test.Fatal("untrusted issuer accepted or request replayed", err)
			}
		})
	}
}
