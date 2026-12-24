package bridge

import (
	"bufio"
	"bytes"
	"context"
	"crypto/sha256"
	"encoding/binary"
	"encoding/json"
	"errors"
	"io"
	"math/rand"
	"net"
	"os"
	"os/exec"
	"path/filepath"
	"strconv"
	"strings"
	"sync"
	"testing"
	"time"
)

// The other tests of the HTTP modes talk to the XHTTP listener of the pinned Xray
// with a few lines of VLESS written for them behind it. This one talks to Xray
// itself: the unmodified server of the pinned version, started from the binary
// that FC_XRAY names, with the inbound scripts/xhttp_gateway_config.py renders for
// a gateway (VLESS without flow, XHTTP in the issued mode, TLS 1.3 with one ALPN).
// Its inbound, its outbounds and its routing are Xray's own. The targets are on
// this machine, so the rule that keeps a gateway from private addresses is narrowed
// to one address, and DNS is sent to a resolver of the test instead of a public one.
//
// clients/ios/build.py builds that server from the same pinned sources and runs
// this test with it. Without FC_XRAY the test is skipped.

const xrayRelease = "Xray 26.3.27 "

type xrayTargets struct {
	echo, greeting, source, sink, witness, refused, resolver int
	// ended gets the name a connection to the witness gave, when that connection ends.
	ended chan string
}

const xraySourceSize = 6 << 20

func xrayPattern(size int) []byte {
	data := make([]byte, size)
	rand.New(rand.NewSource(20261224)).Read(data)
	return data
}

// serveTCP accepts until the test ends and hands every connection to `handle`.
func serveTCP(t *testing.T, handle func(net.Conn)) int {
	t.Helper()
	listener, err := net.Listen("tcp4", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { listener.Close() })
	go func() {
		for {
			connection, err := listener.Accept()
			if err != nil {
				return
			}
			go func() {
				defer connection.Close()
				handle(connection)
			}()
		}
	}()
	return listener.Addr().(*net.TCPAddr).Port
}

func startXrayTargets(t *testing.T) xrayTargets {
	t.Helper()
	var targets xrayTargets
	targets.echo = serveTCP(t, func(connection net.Conn) { io.Copy(connection, connection) })
	// Speaks first, as a mail or SSH server does.
	targets.greeting = serveTCP(t, func(connection net.Conn) {
		connection.Write([]byte("220 hello\r\n"))
		io.Copy(io.Discard, connection)
	})
	pattern := xrayPattern(xraySourceSize)
	targets.source = serveTCP(t, func(connection net.Conn) {
		connection.Write(pattern)
		io.Copy(io.Discard, connection)
	})
	// Takes its time, then reads the announced number of bytes and answers with their digest.
	targets.sink = serveTCP(t, func(connection net.Conn) {
		var size [8]byte
		if _, err := io.ReadFull(connection, size[:]); err != nil {
			return
		}
		time.Sleep(300 * time.Millisecond)
		digest := sha256.New()
		if _, err := io.CopyN(digest, connection, int64(binary.BigEndian.Uint64(size[:]))); err != nil {
			return
		}
		connection.Write(digest.Sum(nil))
		io.Copy(io.Discard, connection)
	})
	// Answers the name it is given, and tells when its connection has ended.
	targets.ended = make(chan string, 16)
	targets.witness = serveTCP(t, func(connection net.Conn) {
		name, err := bufio.NewReader(connection).ReadString('\n')
		if err != nil {
			return
		}
		connection.Write([]byte("ok\n"))
		io.Copy(io.Discard, connection)
		targets.ended <- strings.TrimSpace(name)
	})
	closed, err := net.Listen("tcp4", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	targets.refused = closed.Addr().(*net.TCPAddr).Port
	closed.Close()
	resolver, err := net.ListenPacket("udp4", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	t.Cleanup(func() { resolver.Close() })
	targets.resolver = resolver.LocalAddr().(*net.UDPAddr).Port
	go func() {
		query := make([]byte, dnsMessage)
		for {
			size, from, err := resolver.ReadFrom(query)
			if err != nil {
				return
			}
			if answer := answerA(query[:size], ""); answer != nil {
				resolver.WriteTo(answer, from)
			}
		}
	}()
	return targets
}

// xrayConfig is what direct_config of scripts/xhttp_gateway_config.py renders for one
// profile, with the two differences named at the top of this file.
func xrayConfig(http, mode string, port int, certificate, key string, targets xrayTargets) map[string]any {
	return map[string]any{
		"log": map[string]any{"loglevel": "warning"},
		"inbounds": []any{map[string]any{"tag": "xhttp-" + http, "listen": "127.0.0.1", "port": port, "protocol": "vless",
			"settings": map[string]any{"clients": []any{map[string]any{"id": labUser}}, "decryption": "none"},
			"streamSettings": map[string]any{"network": "xhttp", "security": "tls",
				"tlsSettings": map[string]any{"serverName": labName, "alpn": []string{http}, "minVersion": "1.3",
					"certificates": []any{map[string]any{"certificateFile": certificate, "keyFile": key}}},
				"xhttpSettings": map[string]any{"host": labName, "path": labPath, "mode": mode}}}},
		"outbounds": []any{
			map[string]any{"tag": "internet", "protocol": "freedom"},
			map[string]any{"tag": "blocked", "protocol": "blackhole"},
			map[string]any{"tag": "resolver", "protocol": "freedom",
				"settings": map[string]any{"redirect": "127.0.0.1:" + strconv.Itoa(targets.resolver)}}},
		"routing": map[string]any{"domainStrategy": "IPIfNonMatch", "rules": []any{
			map[string]any{"type": "field", "ip": []string{"127.0.0.9/32"}, "outboundTag": "blocked"},
			map[string]any{"type": "field", "network": "udp", "port": "53", "outboundTag": "resolver"}}},
	}
}

// startXray runs the server and returns the port it serves once it says it started.
func startXray(t *testing.T, binary string, authority *labAuthority, http, mode string, targets xrayTargets) int {
	t.Helper()
	directory := t.TempDir()
	certificate, key := authority.issue(t, labName, false)
	certificateFile, keyFile := filepath.Join(directory, "fullchain.pem"), filepath.Join(directory, "privkey.pem")
	if os.WriteFile(certificateFile, certificate, 0o600) != nil || os.WriteFile(keyFile, key, 0o600) != nil {
		t.Fatal("cannot write the certificate of the gateway")
	}
	network := "tcp"
	if http == "h3" {
		network = "udp"
	}
	var noise string
	for attempt := 0; attempt < 3; attempt++ {
		port, err := labPort(network)
		if err != nil {
			t.Fatal(err)
		}
		config, _ := json.Marshal(xrayConfig(http, mode, port, certificateFile, keyFile, targets))
		file := filepath.Join(directory, "edge-"+strconv.Itoa(attempt)+".json")
		if err := os.WriteFile(file, config, 0o600); err != nil {
			t.Fatal(err)
		}
		process := exec.Command(binary, "run", "-c", file)
		process.Env = []string{"PATH=" + os.Getenv("PATH"), "XRAY_LOCATION_ASSET=" + directory}
		output, err := process.StdoutPipe()
		if err != nil {
			t.Fatal(err)
		}
		process.Stderr = process.Stdout
		if err := process.Start(); err != nil {
			t.Fatalf("FC_XRAY does not start: %v", err)
		}
		started := make(chan bool, 1)
		var mu sync.Mutex
		var log []string
		go func() {
			lines := bufio.NewScanner(output)
			told := false
			for lines.Scan() {
				text := lines.Text()
				mu.Lock()
				if log = append(log, text); len(log) > 200 {
					log = log[1:]
				}
				mu.Unlock()
				if !told && strings.Contains(text, "] core: Xray") && strings.HasSuffix(text, "started") {
					told = true
					started <- true
				}
			}
			if !told {
				started <- false
			}
		}()
		stop := func() {
			process.Process.Kill()
			process.Wait()
		}
		select {
		case ok := <-started:
			if ok {
				t.Cleanup(func() {
					stop()
					if t.Failed() {
						mu.Lock()
						t.Logf("the log of Xray:\n%s", strings.Join(log, "\n"))
						mu.Unlock()
					}
				})
				return port
			}
		case <-time.After(20 * time.Second):
		}
		stop()
		mu.Lock()
		noise = strings.Join(log, "\n")
		mu.Unlock()
	}
	t.Fatalf("Xray did not start:\n%s", noise)
	return 0
}

func xrayFailures(plane *httpPlane) int {
	plane.mu.Lock()
	defer plane.mu.Unlock()
	return plane.failures
}

func TestHTTPThroughTheRealXray(t *testing.T) {
	server := os.Getenv("FC_XRAY")
	if server == "" {
		t.Skip("FC_XRAY does not name a server binary of the pinned Xray")
	}
	version, err := exec.Command(server, "version").Output()
	if err != nil || !strings.HasPrefix(string(version), xrayRelease) {
		t.Fatalf("FC_XRAY is not %s: %q, %v", strings.TrimSpace(xrayRelease), version, err)
	}
	targets := startXrayTargets(t)
	authority := newLabAuthority(t)
	pattern := xrayPattern(xraySourceSize)
	for _, kind := range labKinds {
		t.Run(kind.http+"/"+kind.mode, func(t *testing.T) {
			port := startXray(t, server, authority, kind.http, kind.mode, targets)
			known := &lab{t: t, profile: labProfileFor(kind.http, kind.mode, port), trust: authority.pem, timing: labTiming}
			plane := known.plane(t)
			within := func(limit time.Duration) context.Context {
				ctx, cancel := context.WithTimeout(context.Background(), limit)
				t.Cleanup(cancel)
				return ctx
			}
			open := func(host string, port int) io.ReadWriteCloser {
				t.Helper()
				stream, err := plane.Open(within(10*time.Second), host, uint16(port))
				if err != nil {
					t.Fatalf("open: %v", err)
				}
				t.Cleanup(func() { stream.Close() })
				return stream
			}
			// Everything below must end; a stream that hangs is closed under its reader.
			bounded := func(stream io.Closer, limit time.Duration) *time.Timer {
				return time.AfterFunc(limit, func() { stream.Close() })
			}

			if err := plane.probe(within(10 * time.Second)); err != nil {
				t.Fatalf("start check: %v", err)
			}
			answer, err := plane.QueryDNS(within(5*time.Second), dnsQuery(0x4321, "example.org"))
			if err != nil || len(answer) < 12 || binary.BigEndian.Uint16(answer) != 0x4321 || answer[len(answer)-1] != 7 {
				t.Fatalf("DNS: %x, %v", answer, err)
			}

			// Both directions at once, in pieces of every size.
			echo := open("127.0.0.1", targets.echo)
			guard := bounded(echo, 30*time.Second)
			message := pattern[:3<<20]
			go func() {
				pieces := rand.New(rand.NewSource(7))
				for sent := 0; sent < len(message); {
					size := min(1+pieces.Intn(70_000), len(message)-sent)
					if _, err := echo.Write(message[sent : sent+size]); err != nil {
						return
					}
					sent += size
				}
			}()
			returned := make([]byte, len(message))
			if _, err := io.ReadFull(echo, returned); err != nil || !bytes.Equal(returned, message) {
				t.Fatalf("echo of %d bytes: %v", len(message), err)
			}
			guard.Stop()
			echo.Close()

			// A target that speaks first: the request travels without any data of the device.
			greeting := open("127.0.0.1", targets.greeting)
			guard = bounded(greeting, 10*time.Second)
			hello := make([]byte, len("220 hello\r\n"))
			if _, err := io.ReadFull(greeting, hello); err != nil || string(hello) != "220 hello\r\n" {
				t.Fatalf("a target that speaks first: %q, %v", hello, err)
			}
			guard.Stop()
			greeting.Close()

			// A download the device stops reading for a while: nothing is lost or repeated.
			source := open("127.0.0.1", targets.source)
			guard = bounded(source, 60*time.Second)
			if _, err := source.Write([]byte("GET")); err != nil {
				t.Fatalf("download request: %v", err)
			}
			downloaded := make([]byte, len(pattern))
			if _, err := io.ReadFull(source, downloaded[:64<<10]); err != nil {
				t.Fatalf("download start: %v", err)
			}
			time.Sleep(700 * time.Millisecond)
			if _, err := io.ReadFull(source, downloaded[64<<10:]); err != nil || !bytes.Equal(downloaded, pattern) {
				t.Fatalf("download of %d bytes after a pause: %v", len(pattern), err)
			}
			guard.Stop()
			source.Close()

			// An upload to a target that is slow to take it: every byte arrives, in order.
			sink := open("127.0.0.1", targets.sink)
			guard = bounded(sink, 60*time.Second)
			if _, err := sink.Write(binary.BigEndian.AppendUint64(nil, uint64(len(pattern)))); err != nil {
				t.Fatalf("upload: %v", err)
			}
			if _, err := sink.Write(pattern); err != nil {
				t.Fatalf("upload of %d bytes: %v", len(pattern), err)
			}
			digest, expected := make([]byte, sha256.Size), sha256.Sum256(pattern)
			if _, err := io.ReadFull(sink, digest); err != nil || !bytes.Equal(digest, expected[:]) {
				t.Fatalf("the target received something else: %v", err)
			}
			guard.Stop()
			sink.Close()

			// Many connections of the device at once.
			var group sync.WaitGroup
			failures := make(chan error, 24)
			for index := 0; index < 24; index++ {
				group.Add(1)
				go func() {
					defer group.Done()
					stream, err := plane.Open(within(20*time.Second), "127.0.0.1", uint16(targets.echo))
					if err != nil {
						failures <- err
						return
					}
					defer stream.Close()
					guard := bounded(stream, 30*time.Second)
					defer guard.Stop()
					part := pattern[index*1000 : index*1000+(128<<10)]
					go stream.Write(part)
					back := make([]byte, len(part))
					if _, err := io.ReadFull(stream, back); err != nil {
						failures <- err
					} else if !bytes.Equal(back, part) {
						failures <- errors.New("another connection's data")
					}
				}()
			}
			group.Wait()
			close(failures)
			for err := range failures {
				t.Fatalf("a connection among many: %v", err)
			}

			// Targets the gateway does not reach end without a byte, in bounded time, and
			// say nothing against the gateway: one it is told to refuse, one that refuses.
			for name, address := range map[string][2]any{"blocked": {"127.0.0.9", targets.echo}, "refused": {"127.0.0.1", targets.refused}} {
				stream := open(address[0].(string), address[1].(int))
				guard = bounded(stream, 15*time.Second)
				started := time.Now()
				stream.Write([]byte("hello"))
				count, err := stream.Read(make([]byte, 16))
				if count != 0 || err == nil || !guard.Stop() {
					t.Fatalf("a %s target: %d bytes, %v after %s", name, count, err, time.Since(started))
				}
				stream.Close()
			}
			if failed := xrayFailures(plane); failed != 0 || plane.ctx.Err() != nil {
				t.Fatalf("targets that cannot be reached counted against the gateway: %d, %v", failed, context.Cause(plane.ctx))
			}

			// The end of a connection reaches its target at once, whichever way the
			// device ended it. A gateway that is not told keeps the connection to the
			// target, and all it reads from it, until 30 seconds have passed in silence.
			for _, how := range []string{"closed", "reset"} {
				name := kind.http + "/" + kind.mode + "/" + how
				stream, err := plane.Open(within(10*time.Second), "127.0.0.1", uint16(targets.witness))
				if err != nil {
					t.Fatalf("%s: open: %v", name, err)
				}
				guard = bounded(stream, 10*time.Second)
				var answer [3]byte
				if _, err := stream.Write([]byte(name + "\n")); err != nil {
					t.Fatalf("%s: %v", name, err)
				}
				if _, err := io.ReadFull(stream, answer[:]); err != nil || !guard.Stop() {
					t.Fatalf("%s: no answer of the target: %v", name, err)
				}
				began := time.Now()
				if how == "reset" {
					stream.Reset()
				} else {
					stream.Close()
				}
				// The end of an earlier connection may arrive late; it is not this one's.
				for limit, seen := time.After(5*time.Second), false; !seen; {
					select {
					case ended := <-targets.ended:
						seen = ended == name
					case <-limit:
						t.Fatalf("%s: the target still has the connection 5 seconds after its end", name)
					}
				}
				t.Logf("%s: the target saw the end after %s", how, time.Since(began).Round(time.Millisecond))
			}

			// A device the gateway does not know is refused at the start check.
			stranger := &lab{t: t, profile: labProfileFor(kind.http, kind.mode, port), trust: authority.pem, timing: labTiming}
			stranger.profile.ID = "11111111-2222-4333-8444-555555555555"
			err = stranger.plane(t).probe(within(10 * time.Second))
			if reason, detail := reasonAndDetail(err); reason != ReasonAccessDenied || detail != "REFUSED" {
				t.Fatalf("an unknown device: %d %q (%v)", reason, detail, err)
			}

			// The session is as good as at the start.
			if err := plane.probe(within(10 * time.Second)); err != nil {
				t.Fatalf("check after all of it: %v", err)
			}
			received, sent := plane.traffic()
			if floor := uint64(len(message) + len(pattern)); received < floor || sent < floor {
				t.Fatalf("counters %d/%d", received, sent)
			}
		})
	}
}
