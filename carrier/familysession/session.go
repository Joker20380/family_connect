package familysession

import (
	"context"
	"crypto/ed25519"
	"crypto/sha256"
	"crypto/tls"
	"crypto/x509"
	"encoding/binary"
	"encoding/hex"
	"encoding/json"
	"encoding/pem"
	"errors"
	"fmt"
	"io"
	"net"
	"os"
	"slices"
	"strconv"
	"strings"
	"sync"
	"time"

	"github.com/Joker20380/family_connect/carrier/reliablestream"
	"github.com/Joker20380/family_connect/carrier/sessiontrace"
)

const Protocol = "family-connect-5n3-test-v1"
const MaxPayload = 65536

var ErrRejected = errors.New("family session rejected")

// ErrInterrupted wraps what cut an opening off before the two ends knew each
// other: the connection, the room or the time was gone. Nobody was refused.
var ErrInterrupted = errors.New("family session interrupted")

type PacketEndpoint interface {
	SendContext(context.Context, []byte) error
	Recv(context.Context) ([]byte, error)
	Close() error
}

// ReliableEndpoint keeps the order of what it carries and repeats what was lost.
type ReliableEndpoint interface {
	PacketEndpoint
	Stats() reliablestream.Stats
}

type Credentials struct {
	Certificate     string `json:"certificate"`
	PrivateKey      string `json:"private_key"`
	Authority       string `json:"authority"`
	Revocations     string `json:"revocations"`
	Family          string `json:"family"`
	Gateway         string `json:"gateway"`
	MinimumRevision int    `json:"minimum_revision"`
	MinimumCRL      int64  `json:"minimum_crl"`
}

func Configuration(raw []byte, server bool) (*tls.Config, time.Time, error) {
	return configuration(raw, server, Protocol)
}

func MuxConfiguration(raw []byte, server, credit128 bool) (*tls.Config, time.Time, error) {
	if credit128 {
		return configuration(raw, server, MuxCredit128Protocol, Protocol)
	}
	return configuration(raw, server, Protocol)
}

// SessionConfiguration checks a session that is already open, whichever protocol
// its Mux has.
func SessionConfiguration(raw []byte, server bool) (*tls.Config, time.Time, error) {
	return configuration(raw, server, MuxWideProtocol, MuxCredit128Protocol, Protocol)
}

// configuration accepts the given protocols, the best one first.
func configuration(raw []byte, server bool, protocols ...string) (*tls.Config, time.Time, error) {
	if len(raw) > 48<<10 {
		return nil, time.Time{}, ErrRejected
	}
	var credentials Credentials
	decoder := json.NewDecoder(strings.NewReader(string(raw)))
	decoder.DisallowUnknownFields()
	if decoder.Decode(&credentials) != nil || decoder.Decode(new(any)) != io.EOF || len(credentials.Family) != 32 || len(credentials.Gateway) != 32 || credentials.MinimumRevision < 1 || credentials.MinimumCRL < 1 {
		return nil, time.Time{}, ErrRejected
	}
	identity, err := tls.X509KeyPair([]byte(credentials.Certificate), []byte(credentials.PrivateKey))
	if err != nil || len(identity.Certificate) != 1 {
		return nil, time.Time{}, ErrRejected
	}
	block, remaining := pem.Decode([]byte(credentials.Authority))
	if block == nil || len(strings.TrimSpace(string(remaining))) != 0 {
		return nil, time.Time{}, ErrRejected
	}
	authority, err := x509.ParseCertificate(block.Bytes)
	if err != nil || !authority.IsCA || authority.CheckSignatureFrom(authority) != nil {
		return nil, time.Time{}, ErrRejected
	}
	block, remaining = pem.Decode([]byte(credentials.Revocations))
	if block == nil || len(strings.TrimSpace(string(remaining))) != 0 {
		return nil, time.Time{}, ErrRejected
	}
	revocations, err := x509.ParseRevocationList(block.Bytes)
	if err != nil || revocations.CheckSignatureFrom(authority) != nil || revocations.Number == nil || !revocations.Number.IsInt64() || revocations.Number.Int64() < credentials.MinimumCRL {
		return nil, time.Time{}, ErrRejected
	}
	now := time.Now()
	if now.Before(revocations.ThisUpdate) || !now.Before(revocations.NextUpdate) || !now.Before(authority.NotAfter) || now.Before(authority.NotBefore) {
		return nil, time.Time{}, ErrRejected
	}
	roots := x509.NewCertPool()
	roots.AddCert(authority)
	local, err := x509.ParseCertificate(identity.Certificate[0])
	if err != nil {
		return nil, time.Time{}, ErrRejected
	}
	expiry := minTime(local.NotAfter, revocations.NextUpdate, authority.NotAfter)
	config := &tls.Config{
		MinVersion: tls.VersionTLS13, MaxVersion: tls.VersionTLS13,
		Certificates: []tls.Certificate{identity}, RootCAs: roots, ClientCAs: roots,
		ServerName: "gateway.family-connect.test", NextProtos: protocols,
		SessionTicketsDisabled: true,
	}
	if server {
		config.ClientAuth = tls.RequireAndVerifyClientCert
	}
	config.VerifyConnection = func(state tls.ConnectionState) error {
		allowed := slices.Contains(protocols, state.NegotiatedProtocol)
		if state.Version != tls.VersionTLS13 || !allowed || state.DidResume || len(state.PeerCertificates) != 1 || len(state.VerifiedChains) == 0 {
			return ErrRejected
		}
		peer := state.PeerCertificates[0]
		if err := authorize(peer, credentials, revocations, server); err != nil {
			return err
		}
		return nil
	}
	return config, expiry, nil
}

func authorize(peer *x509.Certificate, credentials Credentials, revocations *x509.RevocationList, server bool) error {
	now := time.Now()
	if now.Before(revocations.ThisUpdate) || !now.Before(revocations.NextUpdate) {
		return ErrRejected
	}
	for _, revoked := range revocations.RevokedCertificateEntries {
		if peer.SerialNumber.Cmp(revoked.SerialNumber) == 0 {
			return ErrRejected
		}
	}
	fields := peer.Subject.OrganizationalUnit
	claims := make(map[string]string, 4)
	for _, field := range fields {
		key, value, ok := strings.Cut(field, "=")
		if !ok || claims[key] != "" || value == "" {
			return ErrRejected
		}
		claims[key] = value
	}
	if len(fields) != 4 || claims["protocol"] != Protocol || claims["family"] != credentials.Family {
		return ErrRejected
	}
	role := "gateway"
	if server {
		role = "device"
	}
	revision, err := strconv.Atoi(claims["revision"])
	if err != nil || revision < credentials.MinimumRevision || claims["role"] != role {
		return ErrRejected
	}
	if len(peer.URIs) != 1 || peer.URIs[0].Scheme != "urn" || !strings.HasPrefix(peer.URIs[0].Opaque, "family-connect:identity:") {
		return ErrRejected
	}
	public, err := hex.DecodeString(strings.TrimPrefix(peer.URIs[0].Opaque, "family-connect:identity:"))
	if err != nil || len(public) != 64 {
		return ErrRejected
	}
	key, ok := peer.PublicKey.(ed25519.PublicKey)
	if !ok || !key.Equal(ed25519.PublicKey(public[32:])) {
		return ErrRejected
	}
	reference := sha256.Sum256(public)
	if peer.Subject.SerialNumber != hex.EncodeToString(reference[:16]) {
		return ErrRejected
	}
	if !server && hex.EncodeToString(reference[:16]) != credentials.Gateway {
		return ErrRejected
	}
	return nil
}

func minTime(values ...time.Time) time.Time {
	result := values[0]
	for _, value := range values[1:] {
		if value.Before(result) {
			result = value
		}
	}
	return result
}

type stream struct {
	net.Conn
	peer     net.Conn
	endpoint PacketEndpoint
	cancel   context.CancelFunc
	done     <-chan struct{}
	once     sync.Once
	workers  sync.WaitGroup
}

func bridge(ctx context.Context, endpoint PacketEndpoint) *stream {
	ctx, cancel := context.WithCancel(ctx)
	local, peer := net.Pipe()
	connection := &stream{Conn: local, peer: peer, endpoint: endpoint, cancel: cancel, done: ctx.Done()}
	connection.workers.Add(2)
	go func() {
		defer connection.workers.Done()
		defer connection.stop()
		buffer := make([]byte, MaxPayload)
		for {
			count, err := peer.Read(buffer)
			if err != nil || endpoint.SendContext(ctx, buffer[:count]) != nil {
				return
			}
		}
	}()
	go func() {
		defer connection.workers.Done()
		defer connection.stop()
		for {
			payload, err := endpoint.Recv(ctx)
			if err != nil || len(payload) == 0 || len(payload) > MaxPayload {
				return
			}
			if _, err := peer.Write(payload); err != nil {
				return
			}
		}
	}()
	context.AfterFunc(ctx, connection.stop)
	return connection
}

func (connection *stream) stop() {
	connection.once.Do(func() {
		connection.cancel()
		connection.Conn.Close()
		connection.peer.Close()
		connection.endpoint.Close()
	})
}

func (connection *stream) Close() error {
	connection.stop()
	connection.workers.Wait()
	return nil
}

type Session struct {
	connection   *tls.Conn
	stream       *stream
	expiry       time.Time
	securityMu   sync.Mutex
	renewMu      sync.Mutex
	renewal      *renewalState
	readBound    time.Time
	writeBound   time.Time
	sendSequence uint64
	recvSequence uint64
	sendMu       sync.Mutex
	recvMu       sync.Mutex
	reliable     ReliableEndpoint
	claimMu      sync.Mutex
	tcpClaimed   bool
	server       bool
	trace        *sessiontrace.Recorder
}

func ReliableConnection(ctx context.Context, endpoint PacketEndpoint) (net.Conn, error) {
	reliable, err := reliablestream.New(ctx, endpoint, reliablestream.DefaultConfig())
	if err != nil {
		return nil, err
	}
	return bridge(ctx, reliable), nil
}

func (session *Session) ClaimTCP(server bool) error {
	session.claimMu.Lock()
	defer session.claimMu.Unlock()
	if session.connection == nil || session.server != server || session.tcpClaimed {
		return ErrRejected
	}
	session.tcpClaimed = true
	return nil
}

func Open(ctx context.Context, endpoint PacketEndpoint, raw []byte, server bool) (*Session, error) {
	return OpenReliable(ctx, endpoint, raw, server, reliablestream.DefaultConfig())
}

func OpenReliable(ctx context.Context, endpoint PacketEndpoint, raw []byte, server bool, reliability reliablestream.Config) (*Session, error) {
	return openReliable(ctx, endpoint, raw, server, reliability, false)
}

func OpenMux(ctx context.Context, endpoint PacketEndpoint, raw []byte, server, credit128 bool) (*Session, error) {
	return openReliable(ctx, endpoint, raw, server, reliablestream.DefaultConfig(), credit128)
}

func OpenMuxReliable(ctx context.Context, endpoint PacketEndpoint, raw []byte, server, credit128 bool, reliability reliablestream.Config) (*Session, error) {
	return openReliable(ctx, endpoint, raw, server, reliability, credit128)
}

// OpenMuxStream opens a session for a Mux over an endpoint that needs no
// reliablestream. Both ends know from before that the other one can do it. The
// endpoint is closed if that fails.
func OpenMuxStream(ctx context.Context, endpoint ReliableEndpoint, raw []byte, server bool) (*Session, error) {
	return openStream(ctx, endpoint, raw, server, MuxWideProtocol)
}

// OpenStream is Open over such an endpoint.
func OpenStream(ctx context.Context, endpoint ReliableEndpoint, raw []byte, server bool) (*Session, error) {
	return openStream(ctx, endpoint, raw, server, Protocol)
}

func openStream(ctx context.Context, endpoint ReliableEndpoint, raw []byte, server bool, protocol string) (*Session, error) {
	config, expiry, err := configuration(raw, server, protocol)
	if err != nil {
		endpoint.Close()
		return nil, err
	}
	return secure(ctx, endpoint, raw, server, config, expiry)
}

func openReliable(ctx context.Context, endpoint PacketEndpoint, raw []byte, server bool, reliability reliablestream.Config, credit128 bool) (*Session, error) {
	config, expiry, err := MuxConfiguration(raw, server, credit128)
	if err != nil {
		return nil, err
	}
	reliable, err := reliablestream.New(ctx, endpoint, reliability)
	if err != nil {
		return nil, err
	}
	return secure(ctx, reliable, raw, server, config, expiry)
}

func secure(ctx context.Context, reliable ReliableEndpoint, raw []byte, server bool, config *tls.Config, expiry time.Time) (*Session, error) {
	transport := bridge(ctx, reliable)
	var connection *tls.Conn
	if server {
		connection = tls.Server(transport, config)
	} else {
		connection = tls.Client(transport, config)
	}
	handshakeContext, cancel := context.WithTimeout(ctx, 30*time.Second)
	err := connection.HandshakeContext(handshakeContext)
	cancel()
	if err != nil {
		transport.Close()
		return nil, openingFailure(ctx, err)
	}
	expiry = minTime(expiry, connection.ConnectionState().PeerCertificates[0].NotAfter)
	state, err := initialRenewalState(raw, connection.ConnectionState())
	if err != nil {
		transport.Close()
		return nil, ErrRejected
	}
	return &Session{connection: connection, stream: transport, expiry: expiry, renewal: state, reliable: reliable, server: server, trace: sessiontrace.From(ctx)}, nil
}

// openingFailure tells a connection that was cut off from a peer that was
// refused, which every other error of the handshake is. The end of the context
// closes the transport as well, and the handshake may meet the closed transport
// before it learns of the context: the context is named as the cause then.
func openingFailure(ctx context.Context, err error) error {
	for _, cut := range []error{context.Canceled, context.DeadlineExceeded, os.ErrDeadlineExceeded, io.EOF, io.ErrUnexpectedEOF, io.ErrClosedPipe} {
		if errors.Is(err, cut) {
			if ended := ctx.Err(); ended != nil && !errors.Is(err, ended) {
				err = fmt.Errorf("%w: %w", ended, err)
			}
			return fmt.Errorf("%w: %w", ErrInterrupted, err)
		}
	}
	return ErrRejected
}

func (session *Session) ReliabilityStats() reliablestream.Stats { return session.reliable.Stats() }

func (session *Session) ConnectionState() tls.ConnectionState {
	return session.connection.ConnectionState()
}

func (session *Session) Done() <-chan struct{} { return session.stream.done }

func (session *Session) SecurityDeadline() time.Time {
	session.securityMu.Lock()
	defer session.securityMu.Unlock()
	return session.expiry
}

func (session *Session) SendContext(ctx context.Context, payload []byte) (failure error) {
	defer func() { traceFailure(ctx, session.trace, failure) }()
	session.sendMu.Lock()
	defer session.sendMu.Unlock()
	err := ErrRejected
	if len(payload) <= MaxPayload && session.sendSequence != ^uint64(0) {
		err = session.beginSecurityIO(ctx, true)
	}
	if err != nil {
		session.traceStop(ctx, "FAMILY_CONTRACT")
		session.stream.stop()
		return err
	}
	defer session.endSecurityIO(true)
	stop := context.AfterFunc(ctx, func() { session.traceStop(ctx, "FAMILY_CONTEXT"); session.stream.stop() })
	defer stop()
	message := make([]byte, 12+len(payload))
	binary.BigEndian.PutUint32(message, uint32(len(payload)))
	binary.BigEndian.PutUint64(message[4:], session.sendSequence)
	copy(message[12:], payload)
	if _, err := session.connection.Write(message); err != nil {
		session.traceStop(ctx, "FAMILY_WRITE")
		session.stream.stop()
		return err
	}
	session.sendSequence++
	return nil
}

func (session *Session) Recv(ctx context.Context) (data []byte, failure error) {
	defer func() { traceFailure(ctx, session.trace, failure) }()
	session.recvMu.Lock()
	defer session.recvMu.Unlock()
	err := ErrRejected
	if session.recvSequence != ^uint64(0) {
		err = session.beginSecurityIO(ctx, false)
	}
	if err != nil {
		observeReceive(ctx, err)
		session.traceStop(ctx, "FAMILY_CONTRACT")
		session.stream.stop()
		return nil, err
	}
	defer session.endSecurityIO(false)
	stop := context.AfterFunc(ctx, func() { session.traceStop(ctx, "FAMILY_CONTEXT"); session.stream.stop() })
	defer stop()
	header := make([]byte, 12)
	if _, err := io.ReadFull(session.connection, header); err != nil {
		observeReceive(ctx, err)
		session.traceStop(ctx, "FAMILY_READ")
		session.stream.stop()
		return nil, err
	}
	length := binary.BigEndian.Uint32(header)
	if length > MaxPayload || binary.BigEndian.Uint64(header[4:]) != session.recvSequence {
		observeReceive(ctx, ErrRejected)
		session.traceStop(ctx, "FAMILY_CONTRACT")
		session.stream.stop()
		return nil, ErrRejected
	}
	payload := make([]byte, length)
	if _, err := io.ReadFull(session.connection, payload); err != nil {
		observeReceive(ctx, err)
		session.traceStop(ctx, "FAMILY_READ")
		session.stream.stop()
		return nil, err
	}
	session.recvSequence++
	return payload, nil
}

func (session *Session) Close() error {
	session.trace.Record(sessiontrace.Event{Stage: "LOCAL_CLOSE", State: "STARTED", Reason: "NONE", CloseSource: "FAMILY_UPPER_CLOSE"})
	session.stream.Close()
	return session.connection.Close()
}

func (session *Session) traceStop(ctx context.Context, source string) {
	if !time.Now().Before(session.SecurityDeadline()) {
		source = "FAMILY_CREDENTIAL_EXPIRY"
	} else if context.Cause(ctx) == context.DeadlineExceeded {
		source = "PARENT_DEADLINE"
	} else if ctx.Err() != nil {
		source = "PARENT_CANCELLED"
	}
	session.trace.Record(sessiontrace.Event{Stage: "FAMILY_TLS", State: "CLOSED", Reason: "NONE", CloseSource: source})
}

func traceFailure(ctx context.Context, trace *sessiontrace.Recorder, err error) {
	if err == nil || ctx.Err() != nil {
		return
	}
	reason := "FAMILY_TLS_ERROR"
	stage := "FAMILY_TLS"
	if errors.Is(err, io.EOF) || errors.Is(err, io.ErrUnexpectedEOF) {
		reason = "FAMILY_TLS_EOF"
	}
	if errors.Is(err, reliablestream.ErrExhausted) {
		stage, reason = "RECOVERY", "RECOVERY_CARRIER_FAILED"
	}
	trace.Add(stage, "FAILED", reason)
}
