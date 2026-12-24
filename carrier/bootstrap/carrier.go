package bootstrap

import (
	"bytes"
	"context"
	"crypto/rand"
	"errors"
	"maps"
	"sync"
	"time"

	"github.com/Joker20380/family_connect/carrier/familysession"
	"github.com/Joker20380/family_connect/carrier/roombroker"
	"github.com/Joker20380/family_connect/carrier/startupdiag"
	"github.com/Joker20380/family_connect/carrier/telemost"
)

const envelopeSize = 69
const packetLimit = 33000
const ExchangeTimeout = 120 * time.Second
const ConnectTimeout = 45 * time.Second
const AdmissionTimeout = 30 * time.Second

// MaxExchanges is how many devices a gateway introduces to their rooms at once,
// as many as it can hear in the shared one. The others keep asking and take the
// next free place.
const MaxExchanges = telemost.VideoSlots

// A gateway tells the shared room every gatewayPresence that it understands
// sealed messages. A device that sees video of others but hears no such word
// for olderGateway also asks in the open format of versions before the veil. It
// does so after olderGatewayLatest even if it sees no video.
const (
	gatewayPresence    = time.Second
	olderGateway       = 4 * time.Second
	olderGatewayLatest = 8 * time.Second
)

// bilingual is a carrier of a shared room, where devices and gateways of
// versions with and without the veil meet. It tells in which format a message
// came and sends in either.
type bilingual interface {
	Bilingual() bool
	SendAs(ctx context.Context, data []byte, open bool) error
	RecvAs(ctx context.Context) (data []byte, open bool, err error)
}

// speaksBoth returns the carrier if it knows both formats, or nil.
func speaksBoth(carrier familysession.PacketEndpoint) bilingual {
	if both, ok := carrier.(bilingual); ok && both.Bilingual() {
		return both
	}
	return nil
}

func sendPacket(ctx context.Context, carrier familysession.PacketEndpoint, message packet, sealed bool) error {
	if both := speaksBoth(carrier); both != nil {
		return both.SendAs(ctx, encodePacket(message), !sealed)
	}
	return carrier.SendContext(ctx, encodePacket(message))
}

// receivePacket reports valid for a message of the room and sealed for one
// that the conference service could not read.
func receivePacket(ctx context.Context, carrier familysession.PacketEndpoint) (message packet, valid, sealed bool, err error) {
	var raw []byte
	if both := speaksBoth(carrier); both != nil {
		var open bool
		raw, open, err = both.RecvAs(ctx)
		sealed = err == nil && !open
	} else {
		raw, err = carrier.Recv(ctx)
	}
	if err == nil {
		message, valid = decodePacket(raw)
	}
	return message, valid, sealed, err
}

type packet struct {
	kind           byte
	client, server [32]byte
	data           []byte
}

func encodePacket(message packet) []byte {
	raw := make([]byte, envelopeSize+len(message.data))
	copy(raw, "FCB1")
	raw[4] = message.kind
	copy(raw[5:37], message.client[:])
	copy(raw[37:69], message.server[:])
	copy(raw[69:], message.data)
	return raw
}

func decodePacket(raw []byte) (packet, bool) {
	var message packet
	if len(raw) < envelopeSize || len(raw) > envelopeSize+packetLimit || !bytes.Equal(raw[:4], []byte("FCB1")) {
		return message, false
	}
	message.kind = raw[4]
	copy(message.client[:], raw[5:37])
	copy(message.server[:], raw[37:69])
	message.data = raw[69:]
	if message.client == [32]byte{} {
		// Only the presence of a gateway is meant for nobody in particular.
		return message, message.kind == 'G' && len(message.data) == 0 && message.server != [32]byte{}
	}
	switch message.kind {
	case 'O':
		return message, len(message.data) == 0 && message.server == [32]byte{}
	case 'A':
		return message, len(message.data) == 0 && message.server != [32]byte{}
	case 'C', 'S':
		return message, len(message.data) > 0 && message.server != [32]byte{}
	default:
		return packet{}, false
	}
}

type lease struct {
	carrier        familysession.PacketEndpoint
	client, server [32]byte
	incoming       chan []byte
	done           chan struct{}
	finished       chan struct{}
	once           sync.Once
	sendMu         *sync.Mutex
	serverSide     bool
	sealed         bool // both ends have the veil
	lastAccept     time.Time
}

func (session *lease) Close() error { session.once.Do(func() { close(session.done) }); return nil }

func (session *lease) over() bool {
	select {
	case <-session.finished:
		return true
	default:
		return false
	}
}

// accept tells a device that its lease is there, again if it did not hear it.
func (session *lease) accept(ctx context.Context) error {
	session.lastAccept = time.Now()
	session.sendMu.Lock()
	defer session.sendMu.Unlock()
	return sendPacket(ctx, session.carrier, packet{kind: 'A', client: session.client, server: session.server}, session.sealed)
}

func (session *lease) SendContext(ctx context.Context, data []byte) error {
	if len(data) == 0 || len(data) > packetLimit {
		return roombroker.Code("packet_rejected")
	}
	select {
	case <-session.done:
		return roombroker.Code("exchange_closed")
	default:
	}
	kind := byte('C')
	if session.serverSide {
		kind = 'S'
	}
	session.sendMu.Lock()
	defer session.sendMu.Unlock()
	return sendPacket(ctx, session.carrier, packet{kind, session.client, session.server, data}, session.sealed)
}
func (session *lease) Recv(ctx context.Context) ([]byte, error) {
	select {
	case data := <-session.incoming:
		return data, nil
	case <-ctx.Done():
		return nil, ctx.Err()
	case <-session.done:
		return nil, roombroker.Code("exchange_closed")
	}
}

// audience is a carrier that can tell how much video of others it receives.
type audience interface {
	Audience() (tracks, refused, frames uint64)
}

// seedRoom counts what a waiting device hears in the shared room, so that a
// missing answer tells an absent gateway from a busy or a silent one.
type seedRoom struct {
	requests, replies uint64
	devices           map[[32]byte]bool
	answered          bool
}

func (room *seedRoom) heard(message packet) {
	if message.kind == 'G' {
		return
	}
	if message.kind == 'A' || message.kind == 'S' {
		room.replies++
	} else if len(room.devices) < 64 {
		room.devices[message.client] = true
	}
}

func (room *seedRoom) report(ctx context.Context, carrier familysession.PacketEndpoint) {
	facts := startupdiag.SeedRoom{State: "UNKNOWN", Requests: room.requests, Devices: uint64(len(room.devices)), Replies: room.replies}
	watched, visible := carrier.(audience)
	if visible {
		facts.Tracks, facts.Refused, facts.Frames = watched.Audience()
	}
	switch {
	case room.answered:
		facts.State = "ANSWERED"
	case facts.Replies > 0:
		facts.State = "BUSY"
	case facts.Tracks > facts.Devices:
		facts.State = "SILENT"
	case visible && facts.Refused == 0:
		facts.State = "ABSENT"
	}
	startupdiag.Seed(ctx, facts)
}

// formatChoice decides whether a waiting device also asks in the open format,
// which only a gateway of a version before the veil needs.
type formatChoice struct {
	started, watched time.Time
	veiled           bool // the gateway has spoken under the veil
}

func (choice *formatChoice) askOpenly(now time.Time, carrier familysession.PacketEndpoint) bool {
	if choice.veiled || speaksBoth(carrier) == nil {
		return false
	}
	if choice.started.IsZero() {
		choice.started = now
	}
	if room, ok := carrier.(audience); ok && choice.watched.IsZero() {
		if tracks, _, _ := room.Audience(); tracks > 0 {
			choice.watched = now
		}
	}
	return !choice.watched.IsZero() && now.Sub(choice.watched) >= olderGateway || now.Sub(choice.started) >= olderGatewayLatest
}

func connectLease(ctx context.Context, carrier familysession.PacketEndpoint) (*lease, error) {
	session := &lease{carrier: carrier, incoming: make(chan []byte, 16), done: make(chan struct{}), sendMu: &sync.Mutex{}}
	if _, err := rand.Read(session.client[:]); err != nil {
		return nil, err
	}
	room := &seedRoom{devices: map[[32]byte]bool{}}
	defer room.report(ctx, carrier)
	var format formatChoice
	nextOpen := time.Time{}
	for {
		if ctx.Err() != nil {
			startupdiag.Failure(ctx, "SEED_ADMISSION", ctx.Err())
			return nil, roombroker.Code("seed_busy_or_unavailable")
		}
		if !time.Now().Before(nextOpen) {
			request := packet{kind: 'O', client: session.client}
			err := sendPacket(ctx, carrier, request, true)
			if err == nil && format.askOpenly(time.Now(), carrier) {
				err = sendPacket(ctx, carrier, request, false)
			}
			if err != nil {
				startupdiag.Failure(ctx, "SEED_ADMISSION", err)
				return nil, roombroker.Code("seed_unavailable")
			}
			room.requests++
			nextOpen = time.Now().Add(time.Second)
		}
		poll, cancel := context.WithDeadline(ctx, nextOpen)
		message, ok, sealed, err := receivePacket(poll, carrier)
		cancel()
		if errors.Is(err, context.DeadlineExceeded) && ctx.Err() == nil {
			continue
		}
		if err != nil {
			startupdiag.Failure(ctx, "SEED_ADMISSION", err)
			return nil, roombroker.Code("seed_busy_or_unavailable")
		}
		if ok && sealed && message.kind != 'O' && message.kind != 'C' {
			format.veiled = true
		}
		if ok && message.kind == 'A' && message.client == session.client {
			session.server, session.sealed = message.server, sealed
			room.answered = true
			return session, nil
		}
		if ok {
			room.heard(message)
		}
	}
}

func readLease(ctx context.Context, session *lease) {
	defer session.Close()
	for {
		message, ok, sealed, err := receivePacket(ctx, session.carrier)
		if err != nil {
			return
		}
		if !ok || sealed != session.sealed || message.kind != 'S' || message.client != session.client || message.server != session.server {
			continue
		}
		select {
		case session.incoming <- message.data:
		case <-ctx.Done():
			return
		case <-session.done:
			return
		default:
			return
		}
	}
}

func OpenPacketExchange(ctx context.Context, carrier familysession.PacketEndpoint) (familysession.PacketEndpoint, error) {
	connection, err := connectLease(ctx, carrier)
	if err != nil {
		return nil, err
	}
	go readLease(ctx, connection)
	return connection, nil
}

// ServeCarrier runs an exchange for every device that asks in the shared room,
// at most MaxExchanges at a time. A device that vanishes holds its own place only.
func ServeCarrier(ctx context.Context, carrier familysession.PacketEndpoint, exchange func(context.Context, familysession.PacketEndpoint)) error {
	ctx, cancel := context.WithCancel(ctx)
	var workers sync.WaitGroup
	var sendMu sync.Mutex
	leases := map[[32]byte]*lease{}
	defer func() { cancel(); carrier.Close(); workers.Wait() }()
	stop := context.AfterFunc(ctx, func() { carrier.Close() })
	defer stop()
	if speaksBoth(carrier) != nil {
		workers.Add(1)
		go func() { defer workers.Done(); announceGateway(ctx, carrier, &sendMu) }()
	}
	for {
		message, ok, sealed, err := receivePacket(ctx, carrier)
		if err != nil {
			return roombroker.Code("seed_closed")
		}
		if !ok {
			continue
		}
		maps.DeleteFunc(leases, func(_ [32]byte, session *lease) bool { return session.over() })
		session := leases[message.client]
		switch {
		case message.kind == 'O' && session == nil && len(leases) < MaxExchanges:
			session = &lease{carrier: carrier, client: message.client, incoming: make(chan []byte, 16), done: make(chan struct{}), finished: make(chan struct{}), sendMu: &sendMu, serverSide: true, sealed: sealed}
			if _, err := rand.Read(session.server[:]); err != nil {
				return roombroker.Code("entropy_unavailable")
			}
			if session.accept(ctx) != nil {
				return roombroker.Code("seed_closed")
			}
			leases[session.client] = session
			workers.Add(1)
			go func() {
				defer workers.Done()
				defer close(session.finished)
				defer session.Close()
				bounded, stop := context.WithTimeout(ctx, ExchangeTimeout)
				defer stop()
				exchange(bounded, session)
			}()
		case message.kind == 'O' && session != nil && time.Since(session.lastAccept) >= 500*time.Millisecond:
			if session.accept(ctx) != nil {
				return roombroker.Code("seed_closed")
			}
		case message.kind == 'C' && session != nil && sealed == session.sealed && message.server == session.server:
			select {
			case session.incoming <- message.data:
			default:
				session.Close()
			}
		}
	}
}

// announceGateway keeps telling waiting devices that this gateway has the veil,
// whoever it is serving, so that they never ask in the open.
func announceGateway(ctx context.Context, carrier familysession.PacketEndpoint, sendMu *sync.Mutex) {
	presence := packet{kind: 'G'}
	if _, err := rand.Read(presence.server[:]); err != nil {
		return
	}
	ticker := time.NewTicker(gatewayPresence)
	defer ticker.Stop()
	for {
		sendMu.Lock()
		err := sendPacket(ctx, carrier, presence, true)
		sendMu.Unlock()
		if err != nil {
			return
		}
		select {
		case <-ctx.Done():
			return
		case <-ticker.C:
		}
	}
}
