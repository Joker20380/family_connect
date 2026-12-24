package qualification

import (
	"context"
	"io"
	"net"
	"net/netip"
	"os"
	"path/filepath"
	"sync"
	"testing"
	"time"

	"github.com/Joker20380/family_connect/carrier/bootstrap"
	"github.com/Joker20380/family_connect/carrier/familysession"
	"github.com/Joker20380/family_connect/carrier/gatewayruntime"
	"github.com/Joker20380/family_connect/carrier/internal/disposable"
	"github.com/Joker20380/family_connect/carrier/roombroker"
	"github.com/Joker20380/family_connect/carrier/underlay"
	"github.com/Joker20380/family_connect/carrier/wholedevice"
)

// host is a gateway whose shared room can be taken away.
type host struct {
	provider           Provider
	profile, directory string
	origin             netip.AddrPort
	events             chan string
	veiled             bool // in the shared room
	extend             func(*gatewayruntime.Config)
	stop               func() error

	mu     sync.Mutex
	shared familysession.PacketEndpoint
}

// veiled is a shared room where both ends know the veil. The relay looks at
// nothing, so one byte tells the formats apart.
type veiled struct{ familysession.PacketEndpoint }

func (veiled) Bilingual() bool { return true }

func (room veiled) SendAs(ctx context.Context, raw []byte, open bool) error {
	format := byte('s')
	if open {
		format = 'o'
	}
	return room.SendContext(ctx, append([]byte{format}, raw...))
}

func (room veiled) RecvAs(ctx context.Context) ([]byte, bool, error) {
	raw, err := room.Recv(ctx)
	if err != nil {
		return nil, false, err
	}
	return raw[1:], raw[0] == 'o', nil
}

// seed is how an end enters the shared room.
func (gateway *host) seed(provider Provider) bootstrap.SeedConnector {
	return func(lifetime, ready context.Context, room roombroker.Room) (familysession.PacketEndpoint, error) {
		shared, err := provider.Seed(lifetime, ready, room)
		if err != nil || !gateway.veiled {
			return shared, err
		}
		return veiled{shared}, nil
	}
}

func (gateway *host) lose() {
	gateway.mu.Lock()
	defer gateway.mu.Unlock()
	gateway.shared.Close()
}

func (gateway *host) expect(test *testing.T, name string) {
	test.Helper()
	for {
		select {
		case event := <-gateway.events:
			if event == name {
				return
			}
		case <-time.After(5 * time.Second):
			test.Fatal("the gateway has not told ", name)
		}
	}
}

func hosted(test *testing.T, profile []byte) *host {
	test.Helper()
	gateway := prepared(test, profile)
	gateway.run(test)
	return gateway
}

// prepared is a gateway that does not run yet.
func prepared(test *testing.T, profile []byte) *host {
	test.Helper()
	ctx, cancel := context.WithCancel(context.Background())
	var workers sync.WaitGroup
	test.Cleanup(func() { cancel(); workers.Wait() })
	listen := func() net.Listener {
		listener, err := net.Listen("tcp", "127.0.0.1:0")
		if err != nil {
			test.Fatal(err)
		}
		return listener
	}
	relay, origin := listen(), listen()
	workers.Add(2)
	go func() { defer workers.Done(); Relay(ctx, relay) }()
	context.AfterFunc(ctx, func() { origin.Close() })
	go func() {
		defer workers.Done()
		for {
			connection, err := origin.Accept()
			if err != nil {
				return
			}
			workers.Add(1)
			go func() { defer workers.Done(); defer connection.Close(); io.Copy(connection, connection) }()
		}
	}()
	path := filepath.Join(test.TempDir(), "gateway.json")
	if err := os.WriteFile(path, profile, 0600); err != nil {
		test.Fatal(err)
	}
	return &host{provider: Provider{Address: relay.Addr().String()}, profile: path, directory: filepath.Join(filepath.Dir(path), "directory.json"),
		origin: origin.Addr().(*net.TCPAddr).AddrPort(), events: make(chan string, 256), extend: func(*gatewayruntime.Config) {}}
}

// run starts the gateway, for the first time or again.
func (gateway *host) run(test *testing.T) {
	test.Helper()
	ctx, cancel := context.WithCancel(context.Background())
	done := make(chan error, 1)
	stop := func() error { cancel(); err := <-done; done <- err; return err }
	gateway.stop = stop
	config := gatewayruntime.Config{Profile: gateway.profile, Listen: "127.0.0.1:0", Directory: gateway.directory, Duration: time.Minute,
		Event: func(event string) { gateway.events <- event }}
	gateway.extend(&config)
	go func() {
		done <- gatewayruntime.Run(ctx, config, gateway.provider,
			func(lifetime, ready context.Context, room roombroker.Room) (familysession.PacketEndpoint, error) {
				shared, err := gateway.seed(gateway.provider)(lifetime, ready, room)
				gateway.mu.Lock()
				defer gateway.mu.Unlock()
				gateway.shared = shared
				return shared, err
			}, roombroker.PacketGateway{TelemostGateway: roombroker.TelemostGateway{CredentialsPath: gateway.profile,
				Services: map[string]netip.AddrPort{"chat-mailbox.family-connect.invalid": gateway.origin}}, Connect: gateway.provider.Gateway})
	}()
	test.Cleanup(func() {
		if err := stop(); err != nil {
			test.Error(err)
		}
	})
	gateway.expect(test, "bootstrap_seed_ready")
}

// known is what a device hears of the gateway now.
func (gateway *host) known(test *testing.T) []byte {
	test.Helper()
	directory, err := os.ReadFile(gateway.directory)
	if err != nil {
		test.Fatal(err)
	}
	return directory
}

func (gateway *host) connect(test *testing.T, profile, directory []byte) *wholedevice.Session {
	test.Helper()
	ctx, cancel := context.WithCancel(context.Background())
	test.Cleanup(cancel)
	network, err := underlay.New(ctx, "127.0.0.1:53", func(int) bool { return true })
	if err != nil {
		test.Fatal(err)
	}
	test.Cleanup(func() { network.Close() })
	device := Provider{Address: gateway.provider.Address, DialContext: network.DialContext}
	session, err := wholedevice.OpenProvisionedWithTransport(ctx, profile, directory, network, func(string) {}, wholedevice.PacketTransport{Seed: gateway.seed(device), Dedicated: device.Gateway})
	if err != nil {
		test.Fatal(err)
	}
	test.Cleanup(func() { session.Close() })
	return session
}

// works sends a word through the session and waits until it is back.
func works(test *testing.T, session *wholedevice.Session) {
	test.Helper()
	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()
	stream, err := session.OpenService(ctx, "chat-mailbox")
	if err != nil {
		test.Fatal(err)
	}
	defer stream.Reset()
	word := []byte("still here")
	if _, err := stream.Write(word); err != nil {
		test.Fatal(err)
	}
	if _, err := io.ReadFull(stream, word); err != nil || string(word) != "still here" {
		test.Fatal(string(word), err)
	}
}

func TestWorkingDeviceOutlivesTheSharedRoom(test *testing.T) {
	device, profile := disposable.Profiles(test)
	gateway := hosted(test, profile)
	session := gateway.connect(test, device, gateway.known(test))
	works(test, session)
	for range 2 {
		gateway.lose()
		gateway.expect(test, "bootstrap_seed_lost")
		works(test, session)
		gateway.expect(test, "bootstrap_seed_rejoined")
		works(test, session)
	}
	session.Close()
	works(test, gateway.connect(test, device, gateway.known(test)))
}

func TestDeviceHearsAtOnceThatTheGatewayStops(test *testing.T) {
	device, profile := disposable.Profiles(test)
	gateway := hosted(test, profile)
	session := gateway.connect(test, device, gateway.known(test))
	works(test, session)
	stopped := time.Now()
	if err := gateway.stop(); err != nil {
		test.Fatal(err)
	}
	for !session.Failed() {
		if time.Since(stopped) > 2*time.Second {
			test.Fatal("the device still waits for a gateway that has stopped")
		}
		time.Sleep(10 * time.Millisecond)
	}
}

func TestDeviceFindsARestartedGatewayByWhatItKnew(test *testing.T) {
	device, profile := disposable.Profiles(test)
	gateway := hosted(test, profile)
	known := gateway.known(test)
	for range 2 {
		if err := gateway.stop(); err != nil {
			test.Fatal(err)
		}
		gateway.run(test)
		for _, directory := range [][]byte{known, gateway.known(test)} {
			session := gateway.connect(test, device, directory)
			works(test, session)
			session.Close()
		}
	}
}
