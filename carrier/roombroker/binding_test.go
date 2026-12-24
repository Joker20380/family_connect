package roombroker

import (
	"context"
	"crypto/ed25519"
	"crypto/tls"
	"encoding/json"
	"errors"
	"io"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"testing"
	"time"

	"github.com/Joker20380/family_connect/carrier/familysession"
)

type packets struct {
	incoming, outgoing chan []byte
	stopped            chan struct{}
	once               *sync.Once
}

func (pipe packets) Close() error { pipe.once.Do(func() { close(pipe.stopped) }); return nil }
func (pipe packets) SendContext(ctx context.Context, raw []byte) error {
	select {
	case pipe.outgoing <- append([]byte(nil), raw...):
		return nil
	case <-ctx.Done():
		return ctx.Err()
	case <-pipe.stopped:
		return Code("closed")
	}
}
func (pipe packets) Recv(ctx context.Context) ([]byte, error) {
	select {
	case raw := <-pipe.incoming:
		return raw, nil
	case <-ctx.Done():
		return nil, ctx.Err()
	case <-pipe.stopped:
		return nil, Code("closed")
	}
}

func bindingProfiles(t *testing.T) (client, server []byte) {
	t.Helper()
	directory := os.Getenv("FC_FAMILY_TEST_FIXTURES")
	if directory == "" {
		t.Skip("requires disposable ProductStore profiles")
	}
	client, err := os.ReadFile(filepath.Join(directory, "valid.json"))
	if err != nil {
		t.Fatal(err)
	}
	server, err = os.ReadFile(filepath.Join(directory, "gateway.json"))
	if err != nil {
		t.Fatal(err)
	}
	return client, server
}

func TestBindingTellsACutConnectionFromARefusal(t *testing.T) {
	clientRaw, serverRaw := bindingProfiles(t)
	say := func(ctx context.Context, session *familysession.Session, words ...string) {
		for _, word := range words {
			if session.SendContext(ctx, []byte(word)) != nil {
				return
			}
			session.Recv(ctx)
		}
	}
	nonce := strings.Repeat("n", 32)
	for _, item := range []struct {
		name  string
		words []string
		cut   bool
	}{
		{"gone at once", nil, true},
		{"gone after the proof", []string{nonce}, true},
		{"not a nonce", []string{"short"}, false},
		{"not the end of a binding", []string{nonce, "another word"}, false},
	} {
		t.Run(item.name, func(t *testing.T) {
			ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
			defer cancel()
			incoming, outgoing, stop, once := make(chan []byte, 256), make(chan []byte, 256), make(chan struct{}), new(sync.Once)
			phone, gateway := packets{incoming, outgoing, stop, once}, packets{outgoing, incoming, stop, once}
			defer phone.Close()
			finished := make(chan struct{})
			go func() {
				defer close(finished)
				if secured, err := familysession.Open(ctx, gateway, serverRaw, true); err == nil {
					say(ctx, secured, item.words...)
					secured.Close()
				}
			}()
			secured, err := familysession.Open(ctx, phone, clientRaw, false)
			if err != nil {
				t.Fatal(err)
			}
			err = BindClient(ctx, secured, Descriptor{SetupID: "setup"}, clientRaw)
			secured.Close()
			<-finished
			refused := errors.Is(err, Code("binding_rejected"))
			if err == nil || refused == item.cut || item.cut && !errors.Is(err, io.EOF) && !errors.Is(err, io.ErrClosedPipe) {
				t.Fatal(err)
			}
		})
	}
}

func TestBoundSetupOverExistingFamilyTLS(t *testing.T) {
	clientRaw, serverRaw := bindingProfiles(t)
	var credentials familysession.Credentials
	if json.Unmarshal(clientRaw, &credentials) != nil {
		t.Fatal("credentials")
	}
	cert, err := tls.X509KeyPair([]byte(credentials.Certificate), []byte(credentials.PrivateKey))
	if err != nil {
		t.Fatal(err)
	}
	key := cert.PrivateKey.(ed25519.PrivateKey)
	var identity Identity
	copy(identity.PublicKey[:], key.Public().(ed25519.PublicKey))
	for _, mode := range []string{"valid", "other_setup", "other_device", "replayed_proof"} {
		t.Run(mode, func(t *testing.T) {
			ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
			defer cancel()
			incoming, outgoing := make(chan []byte, 256), make(chan []byte, 256)
			stop := make(chan struct{})
			once := new(sync.Once)
			clientPipe := packets{incoming, outgoing, stop, once}
			serverPipe := packets{outgoing, incoming, stop, once}
			defer clientPipe.Close()
			result := make(chan error, 1)
			release := make(chan struct{})
			defer close(release)
			go func() {
				secured, err := familysession.Open(ctx, serverPipe, serverRaw, true)
				if err != nil {
					result <- err
					return
				}
				defer secured.Close()
				result <- bindGateway(ctx, secured, "setup", identity, func() error { return nil })
				<-release
			}()
			secured, err := familysession.Open(ctx, clientPipe, clientRaw, false)
			if err != nil {
				t.Fatal(err)
			}
			defer secured.Close()
			if mode == "valid" {
				if err := BindClient(ctx, secured, Descriptor{SetupID: "setup"}, clientRaw); err != nil {
					t.Fatal(err)
				}
			} else {
				nonce, err := secured.Recv(ctx)
				if err != nil {
					t.Fatal(err)
				}
				id := "setup"
				signer := key
				if mode == "other_setup" {
					id = "different"
				}
				if mode == "other_device" {
					_, signer, err = ed25519.GenerateKey(nil)
					if err != nil {
						t.Fatal(err)
					}
				}
				if mode == "replayed_proof" {
					nonce = make([]byte, 32)
				}
				if err := secured.SendContext(ctx, ed25519.Sign(signer, bindingMessage(id, nonce))); err != nil {
					t.Fatal(err)
				}
			}
			err = <-result
			if (mode == "valid") != (err == nil) {
				t.Fatal("binding result", mode, err)
			}
		})
	}
}
