package bootstrap

import (
	"context"
	"encoding/hex"
	"encoding/json"
	"errors"
	"slices"
	"time"

	"github.com/Joker20380/family_connect/carrier/familysession"
	"github.com/Joker20380/family_connect/carrier/roombroker"
	"github.com/Joker20380/family_connect/carrier/sessiontrace"
	"github.com/Joker20380/family_connect/carrier/startupdiag"
	"github.com/Joker20380/family_connect/carrier/telemost"
	"github.com/Joker20380/family_connect/carrier/underlay"
)

type message struct {
	Type       string                 `json:"type"`
	SetupID    string                 `json:"setup_id,omitempty"`
	Descriptor *roombroker.Descriptor `json:"descriptor,omitempty"`
	// Features is where a device tells an end with the veil what else it can
	// do. An end must not refuse to talk for one that it does not know.
	Features []string `json:"features,omitempty"`
}

// gaveUp is the last word of a gateway that ends an exchange: it is full, still
// busy with the previous session of this device, or gets no room.
const gaveUp = "ERROR"

const (
	// featurePackets is a device that can follow a roombroker.PacketPlan.
	featurePackets = "packets1"
	// featureMeetings is a device that keeps roombroker.Meetings for later.
	featureMeetings = "meetings1"
	// featureRooms is a device that enters several rooms for one session, as
	// roombroker.Descriptor.More names them.
	featureRooms = "rooms1"
)

func receive(ctx context.Context, endpoint familysession.PacketEndpoint, kind, id string) (message, error) {
	raw, err := endpoint.Recv(ctx)
	var input message
	limit := 256
	if kind == "TRANSPORT_READY" {
		limit = 4096
	}
	valid := err == nil && strictJSON(raw, &input, limit) == nil && input.Type == kind && input.SetupID == id && (kind == "TRANSPORT_READY" || input.Descriptor == nil)
	if input.Type == gaveUp {
		err = roombroker.Code("exchange_closed")
	}
	if err != nil {
		stage := "UNKNOWN"
		if kind == "TRANSPORT_READY" {
			stage = "DESCRIPTOR_RECEIVE"
		}
		if kind == "BYE" {
			stage = "BYE_RECEIVE"
		}
		startupdiag.Failure(ctx, stage, err)
	}
	if !valid {
		return message{}, roombroker.Code("bootstrap_protocol_rejected")
	}
	return input, nil
}

func send(ctx context.Context, endpoint familysession.PacketEndpoint, input message) error {
	raw, err := json.Marshal(input)
	if err != nil {
		return roombroker.Code("bootstrap_protocol_rejected")
	}
	return endpoint.SendContext(ctx, raw)
}

func Exchange(ctx context.Context, endpoint familysession.PacketEndpoint, broker *roombroker.Broker, authorize roombroker.Authorize, onHandoff ...func()) (resultErr error) {
	return exchange(ctx, endpoint, broker, authorize, nil, onHandoff...)
}

func exchange(ctx context.Context, endpoint familysession.PacketEndpoint, broker *roombroker.Broker, authorize roombroker.Authorize, observe func(ExchangeFailure), onHandoff ...func()) (resultErr error) {
	ctx, cancel := context.WithTimeout(ctx, ExchangeTimeout)
	defer cancel()
	stage := "challenge"
	defer func() {
		if resultErr != nil && observe != nil {
			observe(ExchangeFailure{Stage: stage, Reason: exchangeReason(resultErr)})
		}
	}()
	defer endpoint.Close()
	defer func() {
		if resultErr != nil {
			bounded, cancel := context.WithTimeout(ctx, time.Second)
			defer cancel()
			if send(bounded, endpoint, message{Type: gaveUp}) == nil {
				_, _ = endpoint.Recv(bounded) // The device leaves when it has heard that.
			}
		}
	}()
	id, err := broker.ChallengeAfterCleanup(ctx, authorize)
	if err != nil {
		return err
	}
	handedOff := false
	defer func() {
		if !handedOff {
			cleanup, cancel := context.WithTimeout(context.Background(), 3*time.Second)
			defer cancel()
			_ = broker.Cancel(cleanup, id, authorize)
		}
	}()
	stage = "hello_send"
	if err := send(ctx, endpoint, message{Type: "HELLO", SetupID: id}); err != nil {
		return err
	}
	stage = "request_receive"
	broker.ExchangeEvent(ctx, "hello_sent", "ok")
	request, err := receive(ctx, endpoint, "REQUEST_TRANSPORT", id)
	if err != nil {
		return err
	}
	stage = "create"
	creating := ctx
	if slices.Contains(request.Features, featurePackets) {
		creating = roombroker.WithPackets(creating)
	}
	if slices.Contains(request.Features, featureMeetings) {
		creating = roombroker.WithMeetings(creating)
	}
	if slices.Contains(request.Features, featureRooms) {
		creating = roombroker.WithRooms(creating)
	}
	descriptor, err := broker.Create(creating, id, authorize)
	if err != nil {
		return err
	}
	stage = "claim"
	if err := broker.Claim(ctx, id, authorize); err != nil {
		return err
	}
	stage = "ready_send"
	if err := send(ctx, endpoint, message{Type: "TRANSPORT_READY", SetupID: id, Descriptor: &descriptor}); err != nil {
		return err
	}
	stage = "bye_receive"
	broker.ExchangeEvent(ctx, "descriptor_sent", "ok")
	if _, err := receive(ctx, endpoint, "BYE", id); err != nil {
		return err
	}
	stage = "descriptor_expiry"
	if !time.Now().Before(descriptor.ExpiresAt) {
		return roombroker.Code("descriptor_expired")
	}
	stage = "authorize"
	if _, err := authorize(ctx); err != nil {
		return err
	}
	stage = "bye_send"
	if err := send(ctx, endpoint, message{Type: "BYE", SetupID: id}); err != nil {
		return err
	}
	handedOff = true
	broker.ExchangeEvent(ctx, "handoff", "ok")
	for _, notify := range onHandoff {
		notify()
	}
	linger, cancel := context.WithTimeout(ctx, 3*time.Second)
	defer cancel()
	_, _ = receive(linger, endpoint, "BYE", id)
	return nil
}

func requestTransport(ctx context.Context, endpoint familysession.PacketEndpoint, features ...string) (roombroker.Descriptor, error) {
	return request{features: features}.send(ctx, endpoint)
}

// request is what a device asks its gateway for: a session in a room of its own
// or, if they have met in a standing meeting, in that one.
type request struct {
	meeting  string
	features []string
}

// accepts reports whether the device can follow the descriptor. What it cannot
// use of the rest does not count.
func (request request) accepts(descriptor *roombroker.Descriptor) bool {
	if !slices.Contains(request.features, featureMeetings) || descriptor.Meetings != nil && !descriptor.Meetings.Valid() {
		descriptor.Meetings = nil
	}
	if descriptor.Packets != nil && !(slices.Contains(request.features, featurePackets) && descriptor.Packets.Valid()) {
		return false
	}
	if !request.enters(descriptor) {
		return false
	}
	if request.meeting != "" {
		return descriptor.Transport == roombroker.MeetingTransport && descriptor.JoinURL == request.meeting && descriptor.Packets != nil
	}
	return descriptor.Transport == "telemost-webrtc" && roombroker.ValidJoinURL(descriptor.JoinURL)
}

// enters reports whether the device can enter the further rooms, if there are
// any: it has asked for them, they come with a plan for packets and each is a
// room of its own.
func (request request) enters(descriptor *roombroker.Descriptor) bool {
	if descriptor.Packets != nil && descriptor.Packets.Rooms != 0 && !slices.Contains(request.features, featureRooms) {
		return false
	}
	if len(descriptor.More) == 0 {
		return true
	}
	if !slices.Contains(request.features, featureRooms) || request.meeting != "" || descriptor.Packets == nil || len(descriptor.More) >= roombroker.MaxRooms {
		return false
	}
	for index, link := range descriptor.More {
		if !roombroker.ValidJoinURL(link) || link == descriptor.JoinURL || slices.Contains(descriptor.More[:index], link) {
			return false
		}
	}
	return true
}

func (request request) send(ctx context.Context, endpoint familysession.PacketEndpoint) (result roombroker.Descriptor, failure error) {
	raw, err := endpoint.Recv(ctx)
	var hello message
	if err != nil {
		startupdiag.Failure(ctx, "HELLO_RECEIVE", err)
		return roombroker.Descriptor{}, startupdiag.Preserve(roombroker.Code("bootstrap_protocol_rejected"), err)
	}
	if strictJSON(raw, &hello, 256) != nil || hello.Type != "HELLO" || !hexID(hello.SetupID, 32) || hello.Descriptor != nil {
		cause := roombroker.Code("bootstrap_protocol_rejected")
		if hello.Type == gaveUp {
			cause = "exchange_closed"
		}
		startupdiag.Failure(ctx, "HELLO_RECEIVE", cause)
		return roombroker.Descriptor{}, roombroker.Code("bootstrap_protocol_rejected")
	}
	trace := sessiontrace.New(hello.SetupID, nil)
	sessiontrace.Publish(ctx, trace)
	trace.Add("DESCRIPTOR", "STARTED", "NONE")
	defer func() {
		if failure != nil {
			trace.Add("DESCRIPTOR", "FAILED", "RECOVERY_DESCRIPTOR_FAILED")
		} else {
			trace.Add("DESCRIPTOR", "ISSUED", "NONE")
		}
	}()
	if err := send(ctx, endpoint, message{Type: "REQUEST_TRANSPORT", SetupID: hello.SetupID, Features: request.features}); err != nil {
		startupdiag.Failure(ctx, "REQUEST_SEND", err)
		return roombroker.Descriptor{}, err
	}
	ready, err := receive(ctx, endpoint, "TRANSPORT_READY", hello.SetupID)
	if err != nil {
		startupdiag.Failure(ctx, "DESCRIPTOR_RECEIVE", err)
		return roombroker.Descriptor{}, err
	}
	descriptor := ready.Descriptor
	if descriptor == nil || descriptor.SetupID != hello.SetupID || !request.accepts(descriptor) || !time.Now().Before(descriptor.ExpiresAt) || time.Until(descriptor.ExpiresAt) > 2*time.Minute {
		startupdiag.Failure(ctx, "DESCRIPTOR_VALIDATE", roombroker.Code("descriptor_rejected"))
		return roombroker.Descriptor{}, roombroker.Code("descriptor_rejected")
	}
	if err := send(ctx, endpoint, message{Type: "BYE", SetupID: hello.SetupID}); err != nil {
		startupdiag.Failure(ctx, "BYE_SEND", err)
		return roombroker.Descriptor{}, err
	}
	if _, err := receive(ctx, endpoint, "BYE", hello.SetupID); err != nil {
		startupdiag.Failure(ctx, "BYE_RECEIVE", err)
		return roombroker.Descriptor{}, err
	}
	if !time.Now().Before(descriptor.ExpiresAt) {
		startupdiag.Failure(ctx, "DESCRIPTOR_VALIDATE", roombroker.Code("descriptor_expired"))
		return roombroker.Descriptor{}, roombroker.Code("descriptor_expired")
	}
	_ = send(ctx, endpoint, message{Type: "BYE", SetupID: hello.SetupID})
	return *descriptor, nil
}

func OpenServer(ctx context.Context, endpoint familysession.PacketEndpoint, path string, broker *roombroker.Broker, event func(string), failures ...func(ExchangeFailure)) {
	OpenServerObserved(ctx, endpoint, path, broker, event, nil, failures...)
}

func OpenServerObserved(ctx context.Context, endpoint familysession.PacketEndpoint, path string, broker *roombroker.Broker, event func(string), admissionFailure func(ExchangeFailure), failures ...func(ExchangeFailure)) {
	reject := func(stage string, err error) {
		event("bootstrap_admission_rejected")
		if admissionFailure != nil {
			admissionFailure(ExchangeFailure{Stage: stage, Reason: exchangeReason(err)})
		}
	}
	raw, err := roombroker.LoadCredentials(path)
	if err != nil {
		reject("profile", err)
		return
	}
	defer clear(raw)
	admission, cancel := context.WithTimeout(ctx, AdmissionTimeout)
	stop := context.AfterFunc(admission, func() { endpoint.Close() })
	event("bootstrap_family_open")
	secured, err := openFamily(ctx, endpoint, raw, true)
	stop()
	cancel()
	if err != nil {
		reject("family_open", err)
		return
	}
	defer secured.Close()
	if session, ok := endpoint.(*lease); ok {
		ctx = roombroker.WithExchange(ctx, hex.EncodeToString(session.server[:]))
		if session.sealed {
			ctx = roombroker.WithVeil(ctx)
		}
	}
	broker.ExchangeEvent(ctx, "authenticated", "ok")
	event("bootstrap_family_auth")
	ctx, cancelExchange := context.WithCancel(ctx)
	defer cancelExchange()
	go func() {
		select {
		case <-secured.Done():
			cancelExchange()
		case <-ctx.Done():
		}
	}()
	err = exchange(ctx, secured, broker, roombroker.SessionAuthorizer(path, secured.ConnectionState()), func(failure ExchangeFailure) {
		for _, observe := range failures {
			if observe != nil {
				observe(failure)
			}
		}
	}, func() { event("bootstrap_handoff") })
	if err != nil {
		event("bootstrap_exchange_failed")
	}
	reason := "ok"
	if err != nil {
		reason = exchangeReason(err)
		if reason != "context_deadline" && reason != "context_cancelled" {
			reason = "error"
		}
	}
	broker.ExchangeEvent(ctx, "exchange_end", reason)
}

// openFamily protects what the two ends say to each other from here on.
func openFamily(ctx context.Context, endpoint familysession.PacketEndpoint, raw []byte, server bool) (*familysession.Session, error) {
	if stream, ok := endpoint.(familysession.ReliableEndpoint); ok {
		return familysession.OpenStream(ctx, stream, raw, server)
	}
	return familysession.Open(ctx, endpoint, raw, server)
}

func Recover(ctx context.Context, directory Directory, raw []byte, event func(string), networks ...*underlay.Network) (roombroker.Descriptor, error) {
	return RecoverWithConnector(ctx, directory, raw, event, DeviceSeed(ctx, networks...))
}

// DeviceSeed is how a device enters the shared room.
func DeviceSeed(ctx context.Context, networks ...*underlay.Network) SeedConnector {
	return func(lifetime, ready context.Context, room roombroker.Room) (familysession.PacketEndpoint, error) {
		config := telemost.Config{RoomURL: room.JoinURL, Secret: room.Secret, Bilingual: true, Mode: telemost.ModeVP8, MaxVideoTracks: telemost.VideoSlots}
		if len(networks) > 0 {
			config.Underlay = networks[0]
		}
		carrier, err := telemost.NewOwned(lifetime, config)
		if err != nil {
			startupdiag.Failure(ctx, "SEED_CREATE", err)
			return nil, roombroker.Code("bootstrap_carrier")
		}
		if err := carrier.Connect(ready); err != nil {
			carrier.Close()
			return nil, err
		}
		return carrier, nil
	}
}

func RecoverWithConnector(ctx context.Context, directory Directory, raw []byte, event func(string), connect SeedConnector) (roombroker.Descriptor, error) {
	contact, err := Reach(ctx, directory, raw, event, connect)
	if err != nil {
		return roombroker.Descriptor{}, err
	}
	defer contact.Close()
	return contact.Introduce(raw, event)
}

// Contact is a gateway that has answered in the shared room. It does not know
// yet which device is there, and waits for AdmissionTimeout to be told.
type Contact struct {
	ctx       context.Context
	admission context.Context
	stop      context.CancelFunc // of the admission
	session   *lease
	room      string
	leave     func()
}

// Reach finds the gateway in the shared room that the directory names.
func Reach(ctx context.Context, directory Directory, raw []byte, event func(string), connect SeedConnector) (*Contact, error) {
	if connect == nil {
		return nil, roombroker.Code("bootstrap_carrier")
	}
	var credentials familysession.Credentials
	if json.Unmarshal(raw, &credentials) != nil {
		startupdiag.Failure(ctx, "PROFILE", roombroker.Code("credentials_rejected"))
		return nil, roombroker.Code("credentials_rejected")
	}
	encoded, _ := json.Marshal(directory)
	startupdiag.Directory(ctx, encoded)
	if _, err := ParseDirectory(encoded, credentials.Family, credentials.Gateway, time.Now()); err != nil {
		startupdiag.Failure(ctx, "DIRECTORY", err)
		return nil, err
	}
	ctx, cancel := context.WithTimeout(ctx, ExchangeTimeout)
	connecting, stop := context.WithTimeout(ctx, ConnectTimeout)
	carrier, err := connect(ctx, connecting, roombroker.Room{JoinURL: directory.Seeds[0].JoinURL, Secret: seedSecret(credentials.Family, credentials.Gateway)})
	stop()
	if err != nil || carrier == nil {
		defer cancel()
		if carrier != nil {
			carrier.Close()
		}
		if err == roombroker.Code("bootstrap_carrier") {
			return nil, err
		}
		startupdiag.Failure(ctx, "SEED_CONNECT", err)
		return nil, roombroker.Code("bootstrap_connect_timeout")
	}
	event("bootstrap_carrier_connected")
	contact, err := approach(ctx, carrier)
	if err != nil {
		cancel()
		return nil, err
	}
	context.AfterFunc(contact.ctx, cancel)
	contact.room = directory.Seeds[0].JoinURL
	return contact, nil
}

func recoverCarrier(ctx context.Context, carrier familysession.PacketEndpoint, raw []byte, event func(string)) (roombroker.Descriptor, error) {
	contact, err := approach(ctx, carrier)
	if err != nil {
		return roombroker.Descriptor{}, err
	}
	defer contact.Close()
	return contact.Introduce(raw, event)
}

// approach waits in the shared room until the gateway answers. The carrier ends
// with the contact, or at once without one.
func approach(ctx context.Context, carrier familysession.PacketEndpoint) (*Contact, error) {
	ctx, cancel := context.WithTimeout(ctx, ExchangeTimeout)
	admission, stop := context.WithTimeout(ctx, AdmissionTimeout)
	session, err := connectLease(admission, carrier)
	if err != nil {
		startupdiag.Failure(ctx, "SEED_ADMISSION", err)
		stop()
		carrier.Close()
		cancel()
		return nil, err
	}
	ctx = startupdiag.Bootstrap(ctx, hex.EncodeToString(session.server[:]))
	// What is still on its way is read to the end of the contact.
	reading, stopReading := context.WithCancel(context.WithoutCancel(ctx))
	read := make(chan struct{})
	go func() {
		defer close(read)
		readLease(reading, session)
	}()
	return &Contact{ctx: ctx, admission: admission, stop: stop, session: session, leave: func() {
		stopReading()
		carrier.Close()
		<-read
		session.Close()
		stop()
		cancel()
	}}, nil
}

// Close leaves the shared room.
func (contact *Contact) Close() { contact.leave() }

// Introduce tells the gateway who this device is and asks it for a session.
func (contact *Contact) Introduce(raw []byte, event func(string)) (roombroker.Descriptor, error) {
	ctx, session := contact.ctx, contact.session
	closeAdmission := context.AfterFunc(contact.admission, func() { session.Close() })
	secured, err := familysession.Open(ctx, session, raw, false)
	closeAdmission()
	contact.stop()
	// An end without the veil is of a version that takes no features.
	var features []string
	if session.sealed && roombroker.TakesPackets(ctx) {
		features = append(features, featurePackets)
	}
	if session.sealed && roombroker.TakesMeetings(ctx) {
		features = append(features, featureMeetings)
	}
	if session.sealed && roombroker.TakesPackets(ctx) && roombroker.TakesRooms(ctx) {
		features = append(features, featureRooms)
	}
	descriptor, err := introduce(ctx, secured, err, request{features: features}, event)
	descriptor.Veiled = session.sealed
	if err == nil && descriptor.JoinURL == contact.room {
		startupdiag.Failure(ctx, "DESCRIPTOR_VALIDATE", roombroker.Code("dedicated_room_required"))
		return roombroker.Descriptor{}, roombroker.Code("dedicated_room_required")
	}
	return descriptor, err
}

// IntroduceIn does the same in a standing meeting, whose link is given, over a
// stream to the gateway. The session stays there.
func IntroduceIn(ctx context.Context, meeting string, stream familysession.ReliableEndpoint, raw []byte, event func(string)) (roombroker.Descriptor, error) {
	ctx, cancel := context.WithTimeout(ctx, AdmissionTimeout)
	defer cancel()
	features := []string{featurePackets}
	if roombroker.TakesMeetings(ctx) {
		features = append(features, featureMeetings)
	}
	secured, err := familysession.OpenStream(ctx, stream, raw, false)
	return introduce(ctx, secured, err, request{meeting: meeting, features: features}, event)
}

// introduce goes on from the attempt to protect the exchange.
func introduce(ctx context.Context, secured *familysession.Session, err error, request request, event func(string)) (roombroker.Descriptor, error) {
	if err != nil {
		startupdiag.Failure(ctx, "FAMILY_AUTH", err)
		if errors.Is(err, familysession.ErrInterrupted) {
			return roombroker.Descriptor{}, startupdiag.Preserve(roombroker.Code("bootstrap_interrupted"), err)
		}
		return roombroker.Descriptor{}, roombroker.Code("bootstrap_auth_failed")
	}
	defer secured.Close()
	event("bootstrap_family_auth")
	startupdiag.BootstrapAuthenticated(ctx)
	descriptor, err := request.send(ctx, secured)
	if err != nil {
		return descriptor, err
	}
	event("bootstrap_descriptor_received")
	if !time.Now().Before(descriptor.ExpiresAt) {
		startupdiag.Failure(ctx, "DESCRIPTOR_VALIDATE", roombroker.Code("descriptor_expired"))
		return roombroker.Descriptor{}, roombroker.Code("descriptor_expired")
	}
	return descriptor, nil
}
