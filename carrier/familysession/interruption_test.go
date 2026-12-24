package familysession

import (
	"context"
	"errors"
	"io"
	"os"
	"strings"
	"testing"
	"time"

	"github.com/Joker20380/family_connect/carrier/reliablestream"
)

func TestOpeningTellsACutConnectionFromARefusal(test *testing.T) {
	clientProfile, serverProfile := profiles(test)
	stranger, _ := profiles(test)
	for _, item := range []struct {
		name   string
		answer bool // a gateway is there
		change func(*Credentials)
		cut    func(context.CancelFunc, *endpoint)
		cause  error // nil for a refusal
	}{
		{"nobody answers", false, nil, nil, io.ErrClosedPipe},
		{"room closes", false, nil, func(_ context.CancelFunc, room *endpoint) { room.Close() }, io.ErrClosedPipe},
		{"cancelled", false, nil, func(cancel context.CancelFunc, _ *endpoint) { cancel() }, context.Canceled},
		{"another gateway", true, func(client *Credentials) { client.Gateway = strings.Repeat("0", 32) }, nil, nil},
		{"another authority", true, func(client *Credentials) {
			client.Authority, client.Revocations = stranger.Authority, stranger.Revocations
		}, nil, nil},
	} {
		test.Run(item.name, func(test *testing.T) {
			ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
			defer cancel()
			device, gateway := pair()
			if item.answer {
				finished := make(chan struct{})
				go func() {
					defer close(finished)
					if session, err := Open(ctx, gateway, encoded(serverProfile), true); err == nil {
						session.Close()
					}
				}()
				defer func() { cancel(); <-finished }()
			}
			profile := clientProfile
			if item.change != nil {
				item.change(&profile)
			}
			if item.cut != nil {
				time.AfterFunc(50*time.Millisecond, func() { item.cut(cancel, device) })
			}
			config := reliablestream.DefaultConfig()
			config.RTO, config.MaxAge = 20*time.Millisecond, 500*time.Millisecond
			session, err := OpenReliable(ctx, device, encoded(profile), false, config)
			if session != nil {
				test.Fatal("opened")
			}
			if item.cause == nil {
				if err != ErrRejected {
					test.Fatalf("a refusal is told as %v", err)
				}
			} else if !errors.Is(err, ErrInterrupted) || errors.Is(err, ErrRejected) || !errors.Is(err, item.cause) && !errors.Is(err, io.EOF) {
				test.Fatalf("a cut connection is told as %v", err)
			}
		})
	}
	ctx, cancel := context.WithTimeout(context.Background(), 50*time.Millisecond)
	defer cancel()
	device, _ := pair()
	if _, err := Open(ctx, device, encoded(clientProfile), false); !errors.Is(err, ErrInterrupted) || !errors.Is(err, context.DeadlineExceeded) {
		test.Fatalf("a deadline is told as %v", err)
	}
}

func TestFinishedSessionIsNotARefusal(test *testing.T) {
	for _, item := range []struct {
		name string
		end  func(*Session, context.CancelFunc)
		want error
	}{
		{"certificates ran out", func(session *Session, _ context.CancelFunc) { session.expiry = time.Now().Add(-time.Second) }, os.ErrDeadlineExceeded},
		{"room closed", func(session *Session, _ context.CancelFunc) { session.stream.stop() }, io.ErrClosedPipe},
		{"cancelled", func(_ *Session, cancel context.CancelFunc) { cancel() }, context.Canceled},
	} {
		for name, use := range map[string]func(context.Context, *Session) error{
			"send": func(ctx context.Context, session *Session) error { return session.SendContext(ctx, []byte("late")) },
			"batch": func(ctx context.Context, session *Session) error {
				return session.SendBatchContext(ctx, [][]byte{[]byte("late")})
			},
			"receive": func(ctx context.Context, session *Session) error {
				_, err := session.Recv(ctx)
				return err
			},
		} {
			test.Run(item.name+"/"+name, func(test *testing.T) {
				test.Parallel()
				clientProfile, serverProfile := profiles(test)
				client, _ := connect(test, context.Background(), clientProfile, serverProfile)
				ctx, cancel := context.WithCancel(context.Background())
				defer cancel()
				item.end(client, cancel)
				if err := use(ctx, client); err != item.want {
					test.Fatalf("got %v", err)
				}
				select {
				case <-client.Done():
				default:
					test.Fatal("the session goes on")
				}
			})
		}
	}
}
