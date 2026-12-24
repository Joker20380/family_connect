package bridge

import (
	"bytes"
	"context"
	"crypto/ecdsa"
	"crypto/elliptic"
	"crypto/rand"
	"crypto/x509"
	"crypto/x509/pkix"
	"encoding/binary"
	"encoding/hex"
	"encoding/json"
	"encoding/pem"
	"io"
	"math/big"
	"net"
	"os"
	"os/exec"
	"strconv"
	"strings"
	"sync"
	"sync/atomic"
	"testing"
	"time"

	xlog "github.com/xtls/xray-core/common/log"
	xnet "github.com/xtls/xray-core/common/net"
	"github.com/xtls/xray-core/transport/internet"
	"github.com/xtls/xray-core/transport/internet/splithttp"
	"github.com/xtls/xray-core/transport/internet/stat"
	xtls "github.com/xtls/xray-core/transport/internet/tls"
)

// The laboratory gateway is the XHTTP listener of the pinned Xray, configured as
// scripts/xhttp_gateway_config.py configures a real one (TLS 1.3, one ALPN, a secret
// path), with a few lines of VLESS behind it in place of Xray's inbound: it knows one
// device, answers DNS itself and plays the targets it is told about.

const (
	labUser = "6ba7b810-9dad-41d1-80b4-00c04fd430c8"
	labName = "edge.example.org"
	labPath = "/0123456789abcdef_-AZ/"
	labRole = "FC_IOS_LAB_GATEWAY"
)

// TestMain lets the test binary also be the laboratory gateway.
func TestMain(m *testing.M) {
	if os.Getenv(labRole) != "" {
		labGatewayMain()
		return
	}
	os.Exit(m.Run())
}

type labAuthority struct {
	certificate *x509.Certificate
	key         *ecdsa.PrivateKey
	pem         []byte
}

func newLabAuthority(t *testing.T) *labAuthority {
	t.Helper()
	key, err := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	if err != nil {
		t.Fatal(err)
	}
	template := &x509.Certificate{SerialNumber: big.NewInt(1), Subject: pkix.Name{CommonName: "Family Connect laboratory"},
		NotBefore: time.Now().Add(-time.Hour), NotAfter: time.Now().Add(24 * time.Hour), IsCA: true,
		BasicConstraintsValid: true, KeyUsage: x509.KeyUsageCertSign}
	raw, err := x509.CreateCertificate(rand.Reader, template, template, &key.PublicKey, key)
	if err != nil {
		t.Fatal(err)
	}
	certificate, _ := x509.ParseCertificate(raw)
	return &labAuthority{certificate: certificate, key: key, pem: pem.EncodeToMemory(&pem.Block{Type: "CERTIFICATE", Bytes: raw})}
}

// issue makes a server certificate for one name, valid around now or already expired.
func (authority *labAuthority) issue(t *testing.T, name string, expired bool) (certificate, key []byte) {
	t.Helper()
	private, err := ecdsa.GenerateKey(elliptic.P256(), rand.Reader)
	if err != nil {
		t.Fatal(err)
	}
	before, after := time.Now().Add(-time.Hour), time.Now().Add(time.Hour)
	if expired {
		before, after = time.Now().Add(-48*time.Hour), time.Now().Add(-24*time.Hour)
	}
	template := &x509.Certificate{SerialNumber: big.NewInt(time.Now().UnixNano()), Subject: pkix.Name{CommonName: name},
		DNSNames: []string{name}, NotBefore: before, NotAfter: after, KeyUsage: x509.KeyUsageDigitalSignature,
		ExtKeyUsage: []x509.ExtKeyUsage{x509.ExtKeyUsageServerAuth}}
	raw, err := x509.CreateCertificate(rand.Reader, template, authority.certificate, &private.PublicKey, authority.key)
	if err != nil {
		t.Fatal(err)
	}
	encoded, err := x509.MarshalPKCS8PrivateKey(private)
	if err != nil {
		t.Fatal(err)
	}
	return pem.EncodeToMemory(&pem.Block{Type: "CERTIFICATE", Bytes: raw}), pem.EncodeToMemory(&pem.Block{Type: "PRIVATE KEY", Bytes: encoded})
}

// The gateway runs in a process of its own: the listener of Xray has data races
// of its own, and the race detector of these tests is for this client. The test
// binary starts itself again in that role (see TestMain) and is told what to do in
// JSON lines; it leaves when its input ends.

type labSetup struct {
	HTTP        string `json:"http"`
	Mode        string `json:"mode"`
	Path        string `json:"path"`
	Certificate []byte `json:"certificate"`
	Key         []byte `json:"key"`
}

type labCommand struct {
	Op      string `json:"op"`      // target, resolver, seen, counts, close
	Address string `json:"address"` // target "ip:port", or the resolver's address ("" for both)
	Kind    string `json:"kind"`    // what the target or the resolver does
	Size    int    `json:"size"`
}

type labReply struct {
	Port     int      `json:"port"`
	Error    string   `json:"error,omitempty"`
	Requests []string `json:"requests,omitempty"`
	Accepted int      `json:"accepted"`
	Open     int      `json:"open"`
	Bytes    int64    `json:"bytes"`
}

// labServer is the gateway inside its own process.
type labServer struct {
	mu        sync.Mutex
	requests  []string
	targets   map[string]labCommand
	resolvers map[string]string
	streams   map[net.Conn]struct{}
	forgotten bool
	quit      chan struct{}
	accepted  atomic.Int32
	open      atomic.Int32
	written   atomic.Int64
}

func labPort(network string) (int, error) {
	if network == "udp" {
		socket, err := net.ListenPacket("udp4", "127.0.0.1:0")
		if err != nil {
			return 0, err
		}
		defer socket.Close()
		return socket.LocalAddr().(*net.UDPAddr).Port, nil
	}
	listener, err := net.Listen("tcp4", "127.0.0.1:0")
	if err != nil {
		return 0, err
	}
	defer listener.Close()
	return listener.Addr().(*net.TCPAddr).Port, nil
}

type labQuiet struct{}

func (labQuiet) Handle(xlog.Message) {}

// labGatewayMain is the whole life of the gateway process.
func labGatewayMain() {
	xlog.RegisterHandler(labQuiet{}) // Xray would write its log into the answers
	input, output := json.NewDecoder(os.Stdin), json.NewEncoder(os.Stdout)
	var setup labSetup
	if input.Decode(&setup) != nil {
		os.Exit(2)
	}
	server := &labServer{targets: make(map[string]labCommand), resolvers: make(map[string]string), streams: make(map[net.Conn]struct{}),
		quit: make(chan struct{})}
	settings := &internet.MemoryStreamConfig{ProtocolName: "splithttp", SecurityType: "xray.transport.internet.tls.Config",
		ProtocolSettings: &splithttp.Config{Path: setup.Path, Mode: setup.Mode},
		SecuritySettings: &xtls.Config{Certificate: []*xtls.Certificate{{Certificate: setup.Certificate, Key: setup.Key, OneTimeLoading: true}},
			NextProtocol: []string{setup.HTTP}, MinVersion: "1.3"}}
	network := "tcp"
	if setup.HTTP == "h3" {
		network = "udp"
	}
	var listener internet.Listener
	var port int
	var err error
	for attempt := 0; attempt < 5; attempt++ {
		if port, err = labPort(network); err != nil {
			continue
		}
		if listener, err = splithttp.ListenXH(context.Background(), xnet.LocalHostIP, xnet.Port(port), settings, server.serve); err == nil {
			break
		}
	}
	if err != nil {
		output.Encode(labReply{Error: err.Error()})
		os.Exit(2)
	}
	output.Encode(labReply{Port: port})
	for {
		var command labCommand
		if input.Decode(&command) != nil {
			os.Exit(0)
		}
		reply := labReply{Port: port}
		server.mu.Lock()
		switch command.Op {
		case "target":
			server.targets[command.Address] = command
		case "resolver":
			server.resolvers[command.Address] = command.Kind
		case "seen":
			reply.Requests = append([]string(nil), server.requests...)
		case "forget": // the device is no longer known here, as after a restart without it
			server.forgotten = true
			for stream := range server.streams {
				stream.Close()
			}
		case "close":
			listener.Close()
		}
		server.mu.Unlock()
		reply.Accepted, reply.Open, reply.Bytes = int(server.accepted.Load()), int(server.open.Load()), server.written.Load()
		output.Encode(reply)
	}
}

// answering puts the VLESS answer header in front of the first payload, as Xray does.
type answering struct {
	net.Conn
	server *labServer
	mu     sync.Mutex
	begun  bool
}

func (connection *answering) Write(payload []byte) (int, error) {
	connection.mu.Lock()
	defer connection.mu.Unlock()
	if !connection.begun {
		connection.begun = true
		if _, err := connection.Conn.Write(append([]byte{0, 0}, payload...)); err != nil {
			return 0, err
		}
		connection.server.written.Add(int64(len(payload)))
		return len(payload), nil
	}
	count, err := connection.Conn.Write(payload)
	connection.server.written.Add(int64(count))
	return count, err
}

// answerA answers a question with one address record. `wrong` breaks the answer in
// the way a stale or forged one is wrong.
func answerA(query []byte, wrong string) []byte {
	question := questionOf(query)
	if question == nil {
		return nil
	}
	answer := append([]byte{query[0], query[1], 0x81, 0x80, 0, 1, 0, 1, 0, 0, 0, 0}, question...)
	if wrong == "question" {
		answer[12+1] ^= 0x20
	}
	return append(answer, 0xc0, 12, 0, 1, 0, 1, 0, 0, 0, 60, 0, 4, 192, 0, 2, 7)
}

func (server *labServer) serve(connection stat.Connection) {
	server.accepted.Add(1)
	server.open.Add(1)
	server.mu.Lock()
	server.streams[connection] = struct{}{}
	server.mu.Unlock()
	go func() {
		defer server.open.Add(-1)
		defer func() {
			server.mu.Lock()
			delete(server.streams, connection)
			server.mu.Unlock()
			connection.Close()
		}()
		header := make([]byte, 26)
		if _, err := io.ReadFull(connection, header); err != nil {
			return
		}
		server.mu.Lock()
		server.requests = append(server.requests, hex.EncodeToString(header))
		forgotten := server.forgotten
		server.mu.Unlock()
		user, _ := hex.DecodeString(strings.ReplaceAll(labUser, "-", ""))
		// A version 0 request of the known device, no options, an IPv4 target: all this
		// client ever sends. Anything else ends the stream without a word, like Xray.
		if forgotten || header[0] != 0 || !bytes.Equal(header[1:17], user) || header[17] != 0 || header[21] != 1 {
			return
		}
		host := net.IP(header[22:26]).String()
		target := net.JoinHostPort(host, strconv.Itoa(int(binary.BigEndian.Uint16(header[19:21]))))
		answer := &answering{Conn: connection, server: server}
		switch header[18] {
		case vlessTCP:
			server.mu.Lock()
			behaviour, known := server.targets[target]
			server.mu.Unlock()
			if !known {
				return // a target that refuses: the stream ends without an answer
			}
			switch behaviour.Kind {
			case "echo":
				io.Copy(answer, connection)
			case "source": // sends until told to stop or until nobody takes it
				block := bytes.Repeat([]byte{0x5a}, 16<<10)
				for sent := 0; sent < behaviour.Size; sent += len(block) {
					if _, err := answer.Write(block); err != nil {
						return
					}
				}
				io.Copy(io.Discard, connection)
			case "greeting": // answers once and then only listens
				answer.Write([]byte("hello"))
				io.Copy(io.Discard, connection)
			case "silent":
				io.Copy(io.Discard, connection)
			case "stuck": // answers and then takes nothing of what the device sends
				answer.Write([]byte("hello"))
				<-server.quit
			}
		case vlessUDP:
			for {
				var size [2]byte
				if _, err := io.ReadFull(connection, size[:]); err != nil {
					return
				}
				query := make([]byte, binary.BigEndian.Uint16(size[:]))
				if _, err := io.ReadFull(connection, query); err != nil {
					return
				}
				server.mu.Lock()
				kind, own := server.resolvers[host]
				if !own {
					kind = server.resolvers[""]
				}
				server.mu.Unlock()
				var reply []byte
				switch kind {
				case "", "answer":
					reply = answerA(query, "")
				case "question":
					reply = answerA(query, "question")
				case "silent":
					continue
				case "leave": // ends the stream instead of answering
					return
				}
				if reply == nil {
					continue
				}
				framed := binary.BigEndian.AppendUint16(nil, uint16(len(reply)))
				if _, err := answer.Write(append(framed, reply...)); err != nil {
					return
				}
			}
		}
	}()
}

// labGateway is the test's handle on a gateway process.
type labGateway struct {
	t       *testing.T
	port    int
	process *exec.Cmd
	mu      sync.Mutex
	input   io.WriteCloser
	output  *json.Decoder
	noise   *labNoise
}

// labNoise keeps the last of what the gateway process wrote to its error output.
type labNoise struct {
	mu   sync.Mutex
	text []byte
}

func (noise *labNoise) Write(data []byte) (int, error) {
	noise.mu.Lock()
	defer noise.mu.Unlock()
	if noise.text = append(noise.text, data...); len(noise.text) > 16<<10 {
		noise.text = noise.text[len(noise.text)-16<<10:]
	}
	return len(data), nil
}

func (noise *labNoise) String() string {
	noise.mu.Lock()
	defer noise.mu.Unlock()
	return string(noise.text)
}

type labOptions struct {
	name    string // certificate name, labName when empty
	path    string // served path, labPath when empty
	expired bool
}

func newLabGateway(t *testing.T, authority *labAuthority, http, mode string, options labOptions) *labGateway {
	t.Helper()
	if options.name == "" {
		options.name = labName
	}
	if options.path == "" {
		options.path = labPath
	}
	certificate, key := authority.issue(t, options.name, options.expired)
	gateway := &labGateway{t: t, noise: new(labNoise)}
	gateway.process = exec.Command(os.Args[0])
	gateway.process.Env = append(os.Environ(), labRole+"=1")
	gateway.process.Stderr = gateway.noise
	input, err := gateway.process.StdinPipe()
	if err != nil {
		t.Fatal(err)
	}
	output, err := gateway.process.StdoutPipe()
	if err != nil {
		t.Fatal(err)
	}
	gateway.input, gateway.output = input, json.NewDecoder(output)
	if err := gateway.process.Start(); err != nil {
		t.Fatal(err)
	}
	t.Cleanup(gateway.kill)
	if err := json.NewEncoder(input).Encode(labSetup{HTTP: http, Mode: mode, Path: options.path, Certificate: certificate, Key: key}); err != nil {
		t.Fatal(err)
	}
	var ready labReply
	if err := gateway.output.Decode(&ready); err != nil || ready.Error != "" || ready.Port == 0 {
		t.Fatalf("laboratory gateway did not start: %v %s\n%s", err, ready.Error, gateway.noise.String())
	}
	gateway.port = ready.Port
	return gateway
}

// kill ends the gateway at once, the way a host that lost power does.
func (gateway *labGateway) kill() {
	gateway.mu.Lock()
	defer gateway.mu.Unlock()
	if gateway.process != nil {
		gateway.process.Process.Kill()
		gateway.process.Wait()
		gateway.process = nil
	}
}

func (gateway *labGateway) call(command labCommand) labReply {
	gateway.t.Helper()
	gateway.mu.Lock()
	defer gateway.mu.Unlock()
	var reply labReply
	if gateway.process == nil {
		gateway.t.Fatal("laboratory gateway is gone")
	}
	if err := json.NewEncoder(gateway.input).Encode(command); err != nil {
		gateway.t.Fatalf("laboratory gateway: %v", err)
	}
	if err := gateway.output.Decode(&reply); err != nil {
		gateway.t.Fatalf("laboratory gateway: %v", err)
	}
	return reply
}

func (gateway *labGateway) close()  { gateway.call(labCommand{Op: "close"}) }
func (gateway *labGateway) forget() { gateway.call(labCommand{Op: "forget"}) }

func (gateway *labGateway) target(address, kind string, size int) {
	gateway.call(labCommand{Op: "target", Address: address, Kind: kind, Size: size})
}

// resolver sets what the resolver at `address` does; "" is every other one.
func (gateway *labGateway) resolver(address, kind string) {
	gateway.call(labCommand{Op: "resolver", Address: address, Kind: kind})
}

func (gateway *labGateway) seen() [][]byte {
	var requests [][]byte
	for _, text := range gateway.call(labCommand{Op: "seen"}).Requests {
		raw, _ := hex.DecodeString(text)
		requests = append(requests, raw)
	}
	return requests
}

func (gateway *labGateway) counts() labReply { return gateway.call(labCommand{Op: "counts"}) }

// lab is a gateway plus what a client needs to reach it: a profile, trust in the
// laboratory authority and short waits.
type lab struct {
	t        *testing.T
	gateway  *labGateway
	profile  *HTTPProfile
	trust    []byte
	timing   httpTiming
	memory   httpMemory
	streams  int
	event    func(string)
	protects atomic.Int32
	deny     atomic.Bool
}

var labTiming = httpTiming{connect: 2 * time.Second, open: 3 * time.Second, header: 30 * time.Millisecond,
	idle: 5 * time.Second, halfOpen: 200 * time.Millisecond, linger: 50 * time.Millisecond, slot: 300 * time.Millisecond,
	window: 400 * time.Millisecond, failures: 3, probe: 4 * time.Second, hedge: 200 * time.Millisecond, resolving: 5 * time.Second}

func labProfileFor(http, mode string, port int) *HTTPProfile {
	path, empty := labPath, ""
	return &HTTPProfile{Version: 3, Sequence: 1, ExpiresAt: 1, Server: "127.0.0.1", Port: port, ID: labUser,
		PublicKey: &empty, ServerName: labName, ShortID: &empty, Path: &path, Mode: &mode, HTTP: &http}
}

func newLab(t *testing.T, http, mode string, options labOptions) *lab {
	t.Helper()
	authority := newLabAuthority(t)
	gateway := newLabGateway(t, authority, http, mode, options)
	return &lab{t: t, gateway: gateway, profile: labProfileFor(http, mode, gateway.port), trust: authority.pem, timing: labTiming}
}

// trusting is the production settings with the laboratory authority in place of the
// system's.
func trusting(authority []byte) func(*HTTPProfile) *internet.MemoryStreamConfig {
	return func(profile *HTTPProfile) *internet.MemoryStreamConfig {
		settings := httpSettings(profile)
		security := settings.SecuritySettings.(*xtls.Config)
		security.DisableSystemRoot = true
		security.Certificate = []*xtls.Certificate{{Usage: xtls.Certificate_AUTHORITY_VERIFY, Certificate: authority}}
		return settings
	}
}

func (lab *lab) environment() httpEnvironment {
	return httpEnvironment{settings: trusting(lab.trust), now: time.Now, timing: lab.timing, memory: lab.memory, streams: lab.streams,
		resolvers: [2]string{"1.1.1.1", "9.9.9.9"}, endpoint: profileEndpoint,
		bind: func(string) (func(int) bool, error) { return lab.protect, nil }}
}

func (lab *lab) protect(int) bool {
	lab.protects.Add(1)
	return !lab.deny.Load()
}

func (lab *lab) plane(t *testing.T) *httpPlane {
	t.Helper()
	plane, err := newHTTPPlane(context.Background(), lab.profile, lab.protect, lab.environment(), lab.event)
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() {
		plane.Close()
		<-plane.done
	})
	return plane
}

func dnsQuery(id uint16, name string) []byte {
	query := []byte{byte(id >> 8), byte(id), 1, 0, 0, 1, 0, 0, 0, 0, 0, 0}
	for _, label := range strings.Split(name, ".") {
		query = append(query, byte(len(label)))
		query = append(query, label...)
	}
	return append(query, 0, 0, 1, 0, 1)
}

func eventually(t *testing.T, what string, check func() bool) {
	t.Helper()
	for deadline := time.Now().Add(5 * time.Second); time.Now().Before(deadline); time.Sleep(5 * time.Millisecond) {
		if check() {
			return
		}
	}
	t.Fatalf("never happened: %s", what)
}
