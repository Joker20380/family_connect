package bootstrap

import (
	"bytes"
	"context"
	"errors"
	"os"
	"path/filepath"
	"strings"
	"sync"
	"testing"
	"testing/synctest"
	"time"

	"github.com/Joker20380/family_connect/carrier/familysession"
	"github.com/Joker20380/family_connect/carrier/internal/disposable"
	"github.com/Joker20380/family_connect/carrier/roombroker"
	"github.com/Joker20380/family_connect/carrier/startupdiag"
	"github.com/Joker20380/family_connect/carrier/telemost"
)

var _ bilingual = (*telemost.Session)(nil)

// meeting is a shared room: what one participant sends reaches all others, and
// the conference service reads everything that was sent in the open.
type meeting struct {
	mu    sync.Mutex
	seats []*seat
	open  []openWord
}

type openWord struct {
	from *seat
	kind byte
	at   time.Time
}

type heardWord struct {
	raw  []byte
	open bool
}

// seat is a participant of a version before the veil: it sends in the open and
// takes a sealed message for noise.
type seat struct {
	room     *meeting
	incoming chan heardWord
	done     chan struct{}
	once     sync.Once
}

func (room *meeting) enter() *seat {
	participant := &seat{room: room, incoming: make(chan heardWord, 256), done: make(chan struct{})}
	room.mu.Lock()
	defer room.mu.Unlock()
	room.seats = append(room.seats, participant)
	return participant
}

func (participant *seat) say(raw []byte, open bool) error {
	room := participant.room
	room.mu.Lock()
	defer room.mu.Unlock()
	select {
	case <-participant.done:
		return errors.New("left the room")
	default:
	}
	if message, ok := decodePacket(raw); ok && open {
		room.open = append(room.open, openWord{participant, message.kind, time.Now()})
	}
	for _, other := range room.seats {
		if other != participant {
			select {
			case other.incoming <- heardWord{bytes.Clone(raw), open}:
			default: // Nobody reads there any more.
			}
		}
	}
	return nil
}

func (participant *seat) listen(ctx context.Context) (heardWord, error) {
	select {
	case word := <-participant.incoming:
		return word, nil
	case <-participant.done:
		return heardWord{}, errors.New("left the room")
	case <-ctx.Done():
		return heardWord{}, ctx.Err()
	}
}

func (participant *seat) SendContext(_ context.Context, raw []byte) error {
	return participant.say(raw, true)
}

func (participant *seat) Recv(ctx context.Context) ([]byte, error) {
	for {
		if word, err := participant.listen(ctx); err != nil || word.open {
			return word.raw, err
		}
	}
}

func (participant *seat) Close() error {
	participant.once.Do(func() { close(participant.done) })
	return nil
}

func (participant *seat) Audience() (tracks, refused, frames uint64) {
	participant.room.mu.Lock()
	defer participant.room.mu.Unlock()
	return uint64(len(participant.room.seats) - 1), 0, 0
}

// veiledSeat is a participant that knows both formats.
type veiledSeat struct{ *seat }

func (veiledSeat) Bilingual() bool { return true }
func (participant veiledSeat) SendAs(_ context.Context, raw []byte, open bool) error {
	return participant.say(raw, open)
}
func (participant veiledSeat) RecvAs(ctx context.Context) ([]byte, bool, error) {
	word, err := participant.listen(ctx)
	return word.raw, word.open, err
}

// gatewayIn serves the room. An exchange echoes one message and then keeps the
// room busy for a while.
func (room *meeting) gatewayIn(ctx context.Context, workers *sync.WaitGroup, veiled bool, busy time.Duration) {
	var carrier familysession.PacketEndpoint = room.enter()
	if veiled {
		carrier = veiledSeat{carrier.(*seat)}
	}
	workers.Add(1)
	go func() {
		defer workers.Done()
		ServeCarrier(ctx, carrier, func(ctx context.Context, endpoint familysession.PacketEndpoint) {
			if raw, err := endpoint.Recv(ctx); err != nil || endpoint.SendContext(ctx, raw) != nil {
				return
			}
			select {
			case <-ctx.Done():
			case <-time.After(busy):
			}
		})
	}()
}

type admission struct {
	sealed bool
	took   time.Duration
	err    error
	seat   *seat
}

// deviceIn asks for a lease and uses it once.
func (room *meeting) deviceIn(ctx context.Context, veiled bool) admission {
	participant, started := room.enter(), time.Now()
	var carrier familysession.PacketEndpoint = participant
	if veiled {
		carrier = veiledSeat{participant}
	}
	defer participant.Close()
	session, err := connectLease(ctx, carrier)
	result := admission{took: time.Since(started), err: err, seat: participant}
	if err != nil {
		return result
	}
	result.sealed = session.sealed
	reading, stop := context.WithCancel(ctx)
	defer stop()
	go readLease(reading, session)
	if result.err = session.SendContext(ctx, []byte("question")); result.err == nil {
		var raw []byte
		if raw, result.err = session.Recv(ctx); result.err == nil && string(raw) != "question" {
			result.err = errors.New("another answer")
		}
	}
	return result
}

// openFrom lists when one participant spoke in the open.
func (room *meeting) openFrom(from *seat) []openWord {
	room.mu.Lock()
	defer room.mu.Unlock()
	var words []openWord
	for _, word := range room.open {
		if word.from == from {
			words = append(words, word)
		}
	}
	return words
}

// meet runs one shared room in virtual time.
func meet(test *testing.T, run func(ctx context.Context, room *meeting, workers *sync.WaitGroup)) {
	test.Helper()
	synctest.Test(test, func(test *testing.T) {
		ctx, cancel := context.WithTimeout(test.Context(), time.Minute)
		workers := &sync.WaitGroup{}
		defer func() { cancel(); workers.Wait() }()
		run(ctx, &meeting{}, workers)
	})
}

func TestNewEndsNeverSpeakInTheOpen(test *testing.T) {
	for name, veiled := range map[string]bool{"while it serves new devices": true, "while it serves old devices": false} {
		test.Run(name, func(test *testing.T) {
			meet(test, func(ctx context.Context, room *meeting, workers *sync.WaitGroup) {
				room.gatewayIn(ctx, workers, true, 20*time.Second)
				for number := range MaxExchanges {
					served := room.deviceIn(ctx, veiled)
					if served.err != nil || served.sealed != veiled || served.took >= time.Second {
						test.Fatalf("device %d: %+v", number, served)
					}
				}
				waited := room.deviceIn(ctx, true)
				if waited.err != nil || !waited.sealed || waited.took < 19*time.Second {
					test.Fatalf("the device after them: %+v", waited)
				}
				if words := room.openFrom(waited.seat); len(words) != 0 {
					test.Fatalf("the waiting device spoke in the open %d times", len(words))
				}
				if veiled && len(room.open) != 0 {
					test.Fatalf("new ends spoke in the open %d times", len(room.open))
				}
			})
		})
	}
}

func TestDeviceStaysSilentUntilTheGatewayEnters(test *testing.T) {
	meet(test, func(ctx context.Context, room *meeting, workers *sync.WaitGroup) {
		workers.Add(1)
		go func() {
			defer workers.Done()
			time.Sleep(6500 * time.Millisecond)
			room.gatewayIn(ctx, workers, true, 0)
		}()
		result := room.deviceIn(ctx, true)
		if result.err != nil || !result.sealed || len(room.open) != 0 {
			test.Fatalf("%+v, %d open messages", result, len(room.open))
		}
	})
}

func TestNewDeviceMeetsAnOlderGateway(test *testing.T) {
	meet(test, func(ctx context.Context, room *meeting, workers *sync.WaitGroup) {
		room.gatewayIn(ctx, workers, false, 0)
		started := time.Now()
		result := room.deviceIn(ctx, true)
		if result.err != nil || result.sealed || result.took < olderGateway || result.took > olderGateway+time.Second {
			test.Fatalf("%+v", result)
		}
		if words := room.openFrom(result.seat); len(words) == 0 || words[0].at.Sub(started) < olderGateway {
			test.Fatalf("open messages: %d", len(words))
		}
	})
}

func TestOlderDeviceMeetsANewGateway(test *testing.T) {
	meet(test, func(ctx context.Context, room *meeting, workers *sync.WaitGroup) {
		room.gatewayIn(ctx, workers, true, 0)
		if result := room.deviceIn(ctx, false); result.err != nil || result.sealed || result.took >= time.Second {
			test.Fatalf("%+v", result)
		}
	})
}

func TestDeviceAloneAsksInTheOpenLate(test *testing.T) {
	synctest.Test(test, func(test *testing.T) {
		ctx, cancel := context.WithTimeout(startupdiag.Start(test.Context(), 1), 11500*time.Millisecond)
		defer cancel()
		room, started := &meeting{}, time.Now()
		result := room.deviceIn(ctx, true)
		words := room.openFrom(result.seat)
		if result.err == nil || len(words) != 4 || words[0].at.Sub(started) != olderGatewayLatest {
			test.Fatalf("%+v, open messages %v", result, words)
		}
		// Both formats together are one question of the device.
		if facts := startupdiag.Snapshot(ctx).SeedRoom; facts == nil || facts.Requests != 12 {
			test.Fatalf("%+v", facts)
		}
	})
}

func TestLeaseIgnoresTheOtherFormat(test *testing.T) {
	synctest.Test(test, func(test *testing.T) {
		ctx, cancel := context.WithCancel(test.Context())
		room := &meeting{}
		service, stranger := veiledSeat{room.enter()}, veiledSeat{room.enter()}
		received, served := make(chan string, 8), make(chan struct{})
		go func() {
			defer close(served)
			ServeCarrier(ctx, service, func(ctx context.Context, endpoint familysession.PacketEndpoint) {
				for {
					raw, err := endpoint.Recv(ctx)
					if err != nil {
						return
					}
					received <- string(raw)
				}
			})
		}()
		device := veiledSeat{room.enter()}
		session, err := connectLease(ctx, device)
		if err != nil || !session.sealed {
			test.Fatal(err)
		}
		go readLease(ctx, session)
		// The service sees the nonces of an open lease only. Even so, what it
		// writes in the open never enters a sealed one.
		stranger.say(encodePacket(packet{'C', session.client, session.server, []byte("forged")}), true)
		stranger.say(encodePacket(packet{'S', session.client, session.server, []byte("forged")}), true)
		if err := session.SendContext(ctx, []byte("own")); err != nil {
			test.Fatal(err)
		}
		synctest.Wait()
		if len(received) != 1 || <-received != "own" || len(session.incoming) != 0 {
			test.Fatal("a message of the other format entered the lease")
		}
		cancel()
		<-served
	})
}

func TestPresenceOfAGatewayHasOneForm(test *testing.T) {
	server, client := [32]byte{1}, [32]byte{2}
	if message, ok := decodePacket(encodePacket(packet{kind: 'G', server: server})); !ok || message.kind != 'G' || message.server != server {
		test.Fatal("presence refused")
	}
	for name, message := range map[string]packet{
		"nobody":        {kind: 'G'},
		"for a device":  {kind: 'G', client: client, server: server},
		"with data":     {kind: 'G', server: server, data: []byte("x")},
		"other message": {kind: 'S', server: server, data: []byte("x")},
	} {
		if _, ok := decodePacket(encodePacket(message)); ok {
			test.Fatal(name)
		}
	}
}

// The dedicated room follows the lease: with the veil at both ends it gets a
// secret that both take from the protected exchange, otherwise it stays open.
func TestDedicatedRoomFollowsTheLease(test *testing.T) {
	for _, item := range []struct {
		name            string
		device, gateway bool
	}{{"both ends new", true, true}, {"older device", false, true}, {"older gateway", true, false}} {
		test.Run(item.name, func(test *testing.T) {
			test.Parallel()
			ctx, cancel := context.WithTimeout(context.Background(), olderGateway+10*time.Second)
			defer cancel()
			deviceProfile, gatewayProfile := disposable.Profiles(test)
			path := filepath.Join(test.TempDir(), "gateway.json")
			if err := os.WriteFile(path, gatewayProfile, 0600); err != nil {
				test.Fatal(err)
			}
			hosted := make(chan roombroker.Room, 1)
			broker, err := roombroker.New(providerFunc(func(context.Context) (roombroker.Room, error) {
				return roombroker.Room{ID: "test", JoinURL: "https://telemost.yandex.ru/j/dedicated-test"}, nil
			}), starterFunc(func(_, _ context.Context, room roombroker.Room, _ string, _ roombroker.Identity) (roombroker.Gateway, error) {
				hosted <- room
				return &gateway{closed: make(chan struct{})}, nil
			}), roombroker.DefaultLimits(), nil)
			if err != nil {
				test.Fatal(err)
			}
			defer broker.Close()
			shared := &meeting{}
			enter := func(veiled bool) familysession.PacketEndpoint {
				participant := shared.enter()
				if veiled {
					return veiledSeat{participant}
				}
				return participant
			}
			device, service, served := enter(item.device), enter(item.gateway), make(chan struct{})
			go func() {
				defer close(served)
				ServeCarrier(ctx, service, func(ctx context.Context, endpoint familysession.PacketEndpoint) {
					OpenServer(ctx, endpoint, path, broker, func(string) {})
				})
			}()
			defer func() { cancel(); <-served }()
			descriptor, err := recoverCarrier(ctx, device, deviceProfile, func(string) {})
			if err != nil {
				test.Fatal(err)
			}
			both, ours, theirs := item.device && item.gateway, descriptor.Room(), <-hosted
			if ours.JoinURL != theirs.JoinURL || ours.Secret != theirs.Secret || (ours.Secret != "") != both {
				test.Fatal("the ends would meet in different formats")
			}
			shared.mu.Lock()
			defer shared.mu.Unlock()
			if (len(shared.open) == 0) != both {
				test.Fatalf("%d open messages", len(shared.open))
			}
		})
	}
}

// A later version may tell what else it can do; this one talks to it as usual.
func TestUnknownFeaturesDoNotStopTheExchange(test *testing.T) {
	ctx := bounded(test)
	device, service := pair()
	if err := device.SendContext(ctx, []byte(`{"type":"REQUEST_TRANSPORT","setup_id":"one","features":["later-1","later-2"]}`)); err != nil {
		test.Fatal(err)
	}
	if received, err := receive(ctx, service, "REQUEST_TRANSPORT", "one"); err != nil || len(received.Features) != 2 {
		test.Fatal("refused", err)
	}
}

type planningStarter struct {
	starterFunc
	plan *roombroker.PacketPlan
}

func (starter planningStarter) PacketPlan(roombroker.Identity) *roombroker.PacketPlan {
	return starter.plan
}

// Packets take a device that can, a lease under the veil and an operator who
// wants them. Nobody else sees that there is such a thing.
func TestPacketsTakeBothEndsAndTheOperator(test *testing.T) {
	plan := &roombroker.PacketPlan{Start: 1000, Ceiling: 2000, Window: 1024}
	for _, item := range []struct {
		name            string
		device, gateway bool
		plan            *roombroker.PacketPlan
	}{{"all of them", true, true, plan}, {"switched off", true, true, nil}, {"older gateway", true, false, plan}, {"older device", false, true, plan}} {
		test.Run(item.name, func(test *testing.T) {
			test.Parallel()
			ctx, cancel := context.WithTimeout(context.Background(), olderGateway+10*time.Second)
			defer cancel()
			deviceProfile, gatewayProfile := disposable.Profiles(test)
			path := filepath.Join(test.TempDir(), "gateway.json")
			if err := os.WriteFile(path, gatewayProfile, 0600); err != nil {
				test.Fatal(err)
			}
			hosted := make(chan roombroker.Room, 1)
			broker, err := roombroker.New(providerFunc(func(context.Context) (roombroker.Room, error) {
				return roombroker.Room{ID: "test", JoinURL: "https://telemost.yandex.ru/j/dedicated-test"}, nil
			}), planningStarter{func(_, _ context.Context, room roombroker.Room, _ string, _ roombroker.Identity) (roombroker.Gateway, error) {
				hosted <- room
				return &gateway{closed: make(chan struct{})}, nil
			}, item.plan}, roombroker.DefaultLimits(), nil)
			if err != nil {
				test.Fatal(err)
			}
			defer broker.Close()
			shared, served := &meeting{}, make(chan struct{})
			device := veiledSeat{shared.enter()}
			var service familysession.PacketEndpoint = shared.enter()
			if item.gateway {
				service = veiledSeat{service.(*seat)}
			}
			go func() {
				defer close(served)
				ServeCarrier(ctx, service, func(ctx context.Context, endpoint familysession.PacketEndpoint) {
					OpenServer(ctx, endpoint, path, broker, func(string) {})
				})
			}()
			defer func() { cancel(); <-served }()
			asking := ctx
			if item.device {
				asking = roombroker.WithPackets(ctx)
			}
			descriptor, err := recoverCarrier(asking, device, deviceProfile, func(string) {})
			if err != nil {
				test.Fatal(err)
			}
			expected := item.device && item.gateway && item.plan != nil
			ours, theirs := descriptor.Room(), <-hosted
			if (ours.Packets != nil) != expected || (theirs.Packets != nil) != expected || ours.Secret != theirs.Secret {
				test.Fatal("packets:", ours.Packets, theirs.Packets)
			}
			if expected && *ours.Packets != *plan {
				test.Fatal("another plan", *ours.Packets)
			}
		})
	}
}

func TestDeviceRefusesAPlanItCannotFollow(test *testing.T) {
	good := roombroker.PacketPlan{Start: 1000, Ceiling: 2000, Window: 1024}
	for _, item := range []struct {
		name     string
		plan     roombroker.PacketPlan
		features []string
		accepted bool
	}{
		{"asked for", good, []string{featurePackets}, true},
		{"not asked for", good, nil, false},
		{"without a speed", roombroker.PacketPlan{Window: 1024}, []string{featurePackets}, false},
	} {
		ctx := bounded(test)
		client, server := pair()
		done := make(chan struct{})
		go func() {
			defer close(done)
			defer server.Close()
			id := strings.Repeat("ab", 32)
			_ = send(ctx, server, message{Type: "HELLO", SetupID: id})
			_, _ = receive(ctx, server, "REQUEST_TRANSPORT", id)
			_ = send(ctx, server, message{Type: "TRANSPORT_READY", SetupID: id, Descriptor: &roombroker.Descriptor{Transport: "telemost-webrtc", SetupID: id,
				JoinURL: "https://telemost.yandex.ru/j/test-only", ExpiresAt: time.Now().Add(time.Minute), Packets: &item.plan}})
			if _, err := receive(ctx, server, "BYE", id); err == nil {
				_ = send(ctx, server, message{Type: "BYE", SetupID: id})
				_, _ = receive(ctx, server, "BYE", id)
			}
		}()
		if _, err := requestTransport(ctx, client, item.features...); (err == nil) != item.accepted {
			test.Error(item.name, err)
		}
		client.Close()
		<-done
	}
}
