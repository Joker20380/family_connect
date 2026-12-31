package roombroker

import (
	"context"
	"crypto/ed25519"
	"crypto/rand"
	"crypto/tls"
	"encoding/json"
	"net/netip"
	"time"

	"github.com/Joker20380/family_connect/carrier/familysession"
	"github.com/Joker20380/family_connect/carrier/sessiondiag"
	"github.com/Joker20380/family_connect/carrier/sessionprofile"
	"github.com/Joker20380/family_connect/carrier/sessiontrace"
	"github.com/Joker20380/family_connect/carrier/tcpforward"
	"github.com/Joker20380/family_connect/carrier/telemost"
)

type TelemostGateway struct {
	CredentialsPath string
	Event           func(string)
	Diagnostic      func(sessiondiag.Report)
	Services        map[string]netip.AddrPort
	AllowInternet   bool
}

const DedicatedMaxStreams = tcpforward.MuxMaxStreams

type GatewayCarrier interface {
	familysession.PacketEndpoint
	Stats() telemost.Stats
}

type PacketGateway struct {
	TelemostGateway
	Connect     func(context.Context, context.Context, Room) (GatewayCarrier, error)
	DNSUpstream string
}

type telemostGateway struct {
	profile         sessionprofile.Profile
	credit128       bool
	room            Room
	session         GatewayCarrier
	credentials     []byte
	setupID         string
	identity        Identity
	event           func(string)
	diagnostic      func(sessiondiag.Report)
	services        map[string]netip.AddrPort
	allowInternet   bool
	credentialsPath string
	dnsUpstream     string
}

func (starter TelemostGateway) Start(lifetime, ready context.Context, room Room, id string, identity Identity) (Gateway, error) {
	return (PacketGateway{TelemostGateway: starter, Connect: func(lifetime, ready context.Context, room Room) (GatewayCarrier, error) {
		var sessions []Joining
		for _, each := range room.Each() {
			session, err := telemost.New(lifetime, each.Telemost())
			if err != nil {
				for _, session := range sessions {
					session.Close()
				}
				return nil, Code("gateway_configuration")
			}
			sessions = append(sessions, session)
		}
		// The gateway waits for all its rooms: the device comes when it is told
		// of them, and a lane of the gateway that is late is slow from the start.
		session, err := Enter(ready, CreationTimeout+time.Minute, time.Minute, sessions...)
		if err != nil {
			return nil, Code("gateway_join")
		}
		return session, nil
	}}).Start(lifetime, ready, room, id, identity)
}

func (starter PacketGateway) Start(lifetime, ready context.Context, room Room, id string, identity Identity) (Gateway, error) {
	if starter.Connect == nil {
		return nil, Code("gateway_configuration")
	}
	credit128, err := muxCreditPolicy()
	if err != nil {
		return nil, err
	}
	profile, err := speedPolicy(identity)
	if err != nil {
		return nil, err
	}
	credit128 = credit128 || profile != sessionprofile.P0
	raw, err := LoadCredentials(starter.CredentialsPath)
	if err != nil {
		return nil, err
	}
	// The carrier outlives the order to end by the moment that it takes to tell
	// the device. Close ends it.
	session, err := starter.Connect(context.WithoutCancel(lifetime), ready, room)
	if err != nil || session == nil {
		clear(raw)
		if session != nil {
			session.Close()
		}
		if err != nil {
			return nil, err
		}
		return nil, Code("gateway_join")
	}
	event := starter.Event
	if event == nil {
		event = func(string) {}
	}
	services := make(map[string]netip.AddrPort, len(starter.Services))
	for name, destination := range starter.Services {
		services[name] = destination
	}
	return &telemostGateway{profile, credit128, room, session, raw, id, identity, event, starter.Diagnostic, services, starter.AllowInternet, starter.CredentialsPath, starter.DNSUpstream}, nil
}

func bindingMessage(id string, nonce []byte) []byte {
	return append([]byte("family-connect/room-setup/v1\x00"+id+"\x00"), nonce...)
}

// BindClient proves that this device was given the room. A connection that was
// cut off meanwhile keeps its own error.
func BindClient(ctx context.Context, session *familysession.Session, descriptor Descriptor, raw []byte) error {
	var credentials familysession.Credentials
	if json.Unmarshal(raw, &credentials) != nil {
		return Code("binding_rejected")
	}
	certificate, err := tls.X509KeyPair([]byte(credentials.Certificate), []byte(credentials.PrivateKey))
	if err != nil {
		return Code("binding_rejected")
	}
	key, ok := certificate.PrivateKey.(ed25519.PrivateKey)
	if !ok {
		return Code("binding_rejected")
	}
	nonce, err := session.Recv(ctx)
	if err != nil {
		return err
	}
	if len(nonce) != 32 {
		return Code("binding_rejected")
	}
	signature := ed25519.Sign(key, bindingMessage(descriptor.SetupID, nonce))
	if err := session.SendContext(ctx, signature); err != nil {
		return err
	}
	ack, err := session.Recv(ctx)
	if err != nil {
		return err
	}
	if string(ack) != "room-active-v1" {
		return Code("binding_rejected")
	}
	return nil
}

func (gateway *telemostGateway) Run(ctx context.Context, active func() error) error {
	ctx = gateway.profile.LocalWrite(ctx)
	trace := sessiontrace.From(ctx)
	trace.Add("FAMILY_TLS", "STARTED", "NONE")
	secured, err := OpenSession(ctx, gateway.session, gateway.room, gateway.credentials, true, gateway.credit128, gateway.profile.Reliable())
	clear(gateway.credentials)
	if err != nil {
		trace.Add("FAMILY_TLS", "FAILED", "FAMILY_TLS_ERROR")
		return Code("family_admission_rejected")
	}
	trace.Add("FAMILY_TLS", "ESTABLISHED", "NONE")
	defer secured.Close()
	gateway.event("family_auth")
	if err := bindGateway(ctx, secured, gateway.setupID, gateway.identity, active); err != nil {
		trace.Add("GATEWAY_SESSION", "FAILED", "GATEWAY_CLOSE")
		return err
	}
	config := tcpforward.MuxConfig{MaxStreams: DedicatedMaxStreams, Lifecycle: lifecyclePolicy(gateway.identity), DNSUpstream: gateway.dnsUpstream, Policy: tcpforward.Policy{Services: gateway.services, ServicesOnly: len(gateway.services) > 0 && !gateway.allowInternet}}
	if binding, ok := ctx.Value(leaseKey{}).(*leaseBinding); ok {
		if err := binding.configure(ctx, gateway.credentialsPath, secured, &config); err != nil {
			return err
		}
	}
	mux, err := tcpforward.NewMux(ctx, secured, true, config)
	if err != nil {
		trace.Add("GATEWAY_SESSION", "FAILED", "UNKNOWN_INTERNAL")
		return Code("mux_start_failed")
	}
	stopSample := sessiondiag.Sample(ctx, trace, func() (uint64, uint64) { stats := gateway.session.Stats(); return stats.BytesSent, stats.BytesReceived },
		func() *sessiontrace.Delivery {
			return sessiondiag.Delivery(secured.ReliabilityStats(), gateway.session.Stats())
		})
	defer stopSample()
	defer func() {
		mux.Close()
		stats := mux.Stats()
		if stats.ActiveSockets == 0 && stats.ActiveStreams == 0 && stats.RetainedBytes == 0 {
			gateway.event("dedicated_resources_closed")
		}
	}()
	err = mux.Wait()
	if gateway.diagnostic != nil {
		failure, failedAt := mux.Terminal()
		report := sessiondiag.Capture(gateway.setupID, failure, failedAt, secured.ReliabilityStats(), gateway.session.Stats(), mux.Stats())
		snapshot := trace.Snapshot()
		report.Trace = &snapshot
		report.SpeedProfile = gateway.profile.Name()
		gateway.diagnostic(report)
	}
	return err
}

func bindGateway(ctx context.Context, secured *familysession.Session, id string, identity Identity, active func() error) error {
	var nonce [32]byte
	if _, err := rand.Read(nonce[:]); err != nil {
		return Code("binding_rejected")
	}
	if secured.SendContext(ctx, nonce[:]) != nil {
		return Code("binding_rejected")
	}
	signature, err := secured.Recv(ctx)
	if err != nil || !ed25519.Verify(ed25519.PublicKey(identity.PublicKey[:]), bindingMessage(id, nonce[:]), signature) {
		return Code("binding_rejected")
	}
	if err := active(); err != nil {
		return err
	}
	if secured.SendContext(ctx, []byte("room-active-v1")) != nil {
		return Code("binding_rejected")
	}
	return nil
}

// Whole reports whether the gateway is in all the rooms of the session.
func (gateway *telemostGateway) Whole() bool {
	rooms, entered := Rooms(gateway.session)
	return rooms == entered
}

// HeardAt is when the last message of the device arrived.
func (gateway *telemostGateway) HeardAt() time.Time { return gateway.session.Stats().HeardAt }

func (gateway *telemostGateway) Close() error {
	clear(gateway.credentials)
	return gateway.session.Close()
}
