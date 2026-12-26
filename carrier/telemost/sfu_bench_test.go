package telemost

import (
	"bufio"
	"bytes"
	"context"
	"crypto/ed25519"
	"crypto/rand"
	"crypto/tls"
	"crypto/x509"
	"encoding/binary"
	"fmt"
	"io"
	"math/big"
	"net"
	"net/http"
	"os"
	"sort"
	"strconv"
	"strings"
	"sync"
	"testing"
	"testing/synctest"
	"time"

	"github.com/Joker20380/family_connect/carrier/familysession"
	"github.com/Joker20380/family_connect/carrier/internal/disposable"
	"github.com/Joker20380/family_connect/carrier/sessionprofile"
	"github.com/Joker20380/family_connect/carrier/tcpforward"
	"github.com/pion/rtp"
)

func quantile(values []time.Duration, q float64) time.Duration {
	if len(values) == 0 {
		return 0
	}
	sorted := append([]time.Duration(nil), values...)
	sort.Slice(sorted, func(i, j int) bool { return sorted[i] < sorted[j] })
	return sorted[int(q*float64(len(sorted)-1)+.5)]
}

func summary(values []time.Duration) string {
	var total time.Duration
	for _, value := range values {
		total += value
	}
	return fmt.Sprintf("mean %.2f s, median %.2f s, max %.2f s", (total / time.Duration(max(1, len(values)))).Seconds(), quantile(values, .5).Seconds(), quantile(values, 1).Seconds())
}

func benchOnly(test *testing.T) {
	test.Helper()
	if os.Getenv("FC_SFU_BENCH") == "" {
		test.Skip("opt-in bench")
	}
}

// TestBenchCarrierEcho repeats the raw-carrier echo runs of 27 September.
func TestBenchCarrierEcho(test *testing.T) {
	benchOnly(test)
	for _, scenario := range []struct {
		name     string
		size     int
		interval time.Duration
		recorded string
	}{
		{"stop-and-wait 1 KiB", 1024, 0, "2.0 s"},
		{"stop-and-wait 16 KiB", 16384, 0, "2.0 s"},
		{"paced 0.25 Mbit/s", 16384, 524 * time.Millisecond, "1.099 s"},
		{"paced 0.5 Mbit/s", 16384, 262 * time.Millisecond, "0.676 s"},
		{"paced 1 Mbit/s", 16384, 131 * time.Millisecond, "0.444 s"},
		{"paced 2 Mbit/s", 16384, 65500 * time.Microsecond, "0.318 s"},
	} {
		test.Run(scenario.name, func(test *testing.T) {
			test.Parallel()
			ctx, cancel := context.WithTimeout(context.Background(), 45*time.Second)
			defer cancel()
			left, right, _, _ := mediaPair(test, ctx, steadyPath, 700*time.Millisecond)
			go func() {
				for {
					message, err := right.Recv(ctx)
					if err != nil || right.SendContext(ctx, message) != nil {
						return
					}
				}
			}()
			var mu sync.Mutex
			var latency []time.Duration
			sent := make(map[uint64]time.Time)
			echoed := make(chan struct{}, 1024)
			go func() {
				for {
					message, err := left.Recv(ctx)
					if err != nil {
						return
					}
					mu.Lock()
					latency = append(latency, time.Since(sent[binary.BigEndian.Uint64(message)]))
					mu.Unlock()
					echoed <- struct{}{}
				}
			}()
			stop := time.Now().Add(24 * time.Second)
			for sequence := uint64(0); time.Now().Before(stop); sequence++ {
				payload := bytes.Repeat([]byte{7}, scenario.size)
				binary.BigEndian.PutUint64(payload, sequence)
				mu.Lock()
				sent[sequence] = time.Now()
				mu.Unlock()
				if err := left.SendContext(ctx, payload); err != nil {
					test.Fatal(err)
				}
				if scenario.interval > 0 {
					time.Sleep(scenario.interval)
					continue
				}
				select {
				case <-echoed:
				case <-ctx.Done():
				}
			}
			time.Sleep(3 * time.Second)
			mu.Lock()
			defer mu.Unlock()
			test.Logf("round trip %s; %d of %d returned; recorded median %s", summary(latency), len(latency), len(sent), scenario.recorded)
		})
	}
}

// benchOrigin is a loopback HTTPS origin 50 ms away: /N answers with N bytes.
func benchOrigin(test testing.TB) (int, *tls.Config) {
	test.Helper()
	public, private, err := ed25519.GenerateKey(rand.Reader)
	if err != nil {
		test.Fatal(err)
	}
	template := &x509.Certificate{SerialNumber: big.NewInt(1), NotBefore: time.Now().Add(-time.Hour), NotAfter: time.Now().Add(time.Hour), DNSNames: []string{"origin.test"}}
	der, err := x509.CreateCertificate(rand.Reader, template, template, public, private)
	if err != nil {
		test.Fatal(err)
	}
	leaf, err := x509.ParseCertificate(der)
	if err != nil {
		test.Fatal(err)
	}
	roots := x509.NewCertPool()
	roots.AddCert(leaf)
	listener, err := net.Listen("tcp4", "127.0.0.1:0")
	if err != nil {
		test.Fatal(err)
	}
	server := &http.Server{Handler: http.HandlerFunc(func(writer http.ResponseWriter, request *http.Request) {
		io.Copy(io.Discard, request.Body)
		size, _ := strconv.Atoi(strings.TrimPrefix(request.URL.Path, "/"))
		writer.Header().Set("Content-Length", strconv.Itoa(size))
		chunk := make([]byte, 16<<10)
		for size > 0 {
			count, err := writer.Write(chunk[:min(size, len(chunk))])
			if err != nil {
				return
			}
			size -= count
		}
	})}
	go server.Serve(tls.NewListener(distantListener{listener}, &tls.Config{Certificates: []tls.Certificate{{Certificate: [][]byte{der}, PrivateKey: private}}}))
	test.Cleanup(func() { server.Close() })
	return listener.Addr().(*net.TCPAddr).Port, &tls.Config{RootCAs: roots, ServerName: "origin.test"}
}

// distantListener delays everything it receives by one round trip to the origin.
type distantListener struct{ net.Listener }

func (listener distantListener) Accept() (net.Conn, error) {
	connection, err := listener.Listener.Accept()
	if err != nil {
		return nil, err
	}
	near, far := net.Pipe()
	go func() {
		io.Copy(connection, near)
		connection.Close()
	}()
	go func() {
		defer near.Close()
		buffer := make([]byte, 32<<10)
		for {
			count, err := connection.Read(buffer)
			time.Sleep(50 * time.Millisecond)
			if _, failed := near.Write(buffer[:count]); err != nil || failed != nil {
				return
			}
		}
	}()
	return far, nil
}

type benchTunnel struct {
	mux      *tcpforward.Mux
	port     int
	origin   *tls.Config
	uplink   *mediaServer
	downlink *mediaServer
	client   *familysession.Session
	gateway  *familysession.Session
}

// sender describes what the gateway, which sends the downloads, kept in flight.
func (tunnel *benchTunnel) sender() string { return flight("gateway", tunnel.gateway) }

// flight describes what one end sent: how many blocks, and the most it had sent
// and not yet acknowledged.
func flight(name string, session *familysession.Session) string {
	stats := session.ReliabilityStats()
	return fmt.Sprintf("%s sent %d blocks, kept at most %d KiB in flight, %d retransmissions", name, stats.DataSent, stats.FlightHighWater>>10, stats.Retransmissions)
}

func newBenchTunnel(test testing.TB, ctx context.Context, path mediaPath, profile sessionprofile.Profile, phase time.Duration) *benchTunnel {
	test.Helper()
	left, right, uplink, downlink := mediaPair(test, ctx, path, phase)
	port, origin := benchOrigin(test)
	clientJSON, serverJSON := disposable.Profiles(test)
	credit := profile != sessionprofile.P0
	type opened struct {
		session *familysession.Session
		err     error
	}
	ready := make(chan opened, 1)
	go func() {
		session, err := familysession.OpenMuxReliable(ctx, right, serverJSON, true, credit, profile.Reliable())
		ready <- opened{session, err}
	}()
	client, err := familysession.OpenMuxReliable(ctx, left, clientJSON, false, credit, profile.Reliable())
	if err != nil {
		test.Fatal(err)
	}
	server := <-ready
	if server.err != nil {
		test.Fatal(server.err)
	}
	test.Cleanup(func() { client.Close(); server.session.Close() })
	if _, err := tcpforward.NewMux(ctx, server.session, true, tcpforward.MuxConfig{Policy: tcpforward.Policy{TestOnlyLoopbackPort: port}}); err != nil {
		test.Fatal(err)
	}
	mux, err := tcpforward.NewMux(ctx, client, false, tcpforward.MuxConfig{Policy: tcpforward.Policy{TestOnlyLoopbackPort: port}})
	if err != nil {
		test.Fatal(err)
	}
	return &benchTunnel{mux: mux, port: port, origin: origin, uplink: uplink, downlink: downlink, client: client, gateway: server.session}
}

type benchConnection struct {
	*tls.Conn
	reader *bufio.Reader
}

// streamConnection gives a multiplexed stream the deadlines crypto/tls asks for.
type streamConnection struct{ io.ReadWriteCloser }

func (streamConnection) LocalAddr() net.Addr              { return &net.TCPAddr{} }
func (streamConnection) RemoteAddr() net.Addr             { return &net.TCPAddr{} }
func (streamConnection) SetDeadline(time.Time) error      { return nil }
func (streamConnection) SetReadDeadline(time.Time) error  { return nil }
func (streamConnection) SetWriteDeadline(time.Time) error { return nil }

func (tunnel *benchTunnel) connect(ctx context.Context) (*benchConnection, error) {
	stream, err := tunnel.mux.OpenTCP(ctx, tcpforward.OpenRequest{Host: "127.0.0.1", Port: tunnel.port})
	if err != nil {
		return nil, err
	}
	connection := tls.Client(streamConnection{stream}, tunnel.origin)
	if err := connection.HandshakeContext(ctx); err != nil {
		stream.Close()
		return nil, err
	}
	return &benchConnection{connection, bufio.NewReader(connection)}, nil
}

// application connects the way an application behind the whole-device client
// does: through a socket of its own, which the client copies to and from the
// stream with the two loops of wholedevice.Session. What an application uploads
// reaches the stream in the sizes those loops read.
func (tunnel *benchTunnel) application(ctx context.Context) (*benchConnection, error) {
	listener, err := net.Listen("tcp4", "127.0.0.1:0")
	if err != nil {
		return nil, err
	}
	defer listener.Close()
	local, err := net.Dial("tcp4", listener.Addr().String())
	if err != nil {
		return nil, err
	}
	accepted, err := listener.Accept()
	if err != nil {
		local.Close()
		return nil, err
	}
	stream, err := tunnel.mux.OpenTCP(ctx, tcpforward.OpenRequest{Host: "127.0.0.1", Port: tunnel.port})
	if err != nil {
		local.Close()
		accepted.Close()
		return nil, err
	}
	// The whole-device client reads a userspace TCP connection, which has only
	// the methods of net.Conn.
	device := struct{ net.Conn }{accepted}
	go func() {
		if _, err := io.CopyBuffer(stream, device, make([]byte, 16<<10)); err == nil {
			stream.CloseWrite()
		}
	}()
	go func() {
		io.CopyBuffer(device, stream, make([]byte, 16<<10))
		device.Close()
	}()
	connection := tls.Client(local, tunnel.origin)
	if err := connection.HandshakeContext(ctx); err != nil {
		local.Close()
		stream.Close()
		return nil, err
	}
	return &benchConnection{connection, bufio.NewReader(connection)}, nil
}

// arrivals notes when application bytes arrive to find the stalls between them.
type arrivals struct {
	last    time.Time
	stalled time.Duration
	longest time.Duration
}

func (arrivals *arrivals) Write(data []byte) (int, error) {
	now := time.Now()
	if gap := now.Sub(arrivals.last); !arrivals.last.IsZero() && gap > 350*time.Millisecond {
		arrivals.stalled += gap
		arrivals.longest = max(arrivals.longest, gap)
	}
	arrivals.last = now
	return len(data), nil
}

func (connection *benchConnection) get(size int, sink io.Writer) error {
	if _, err := fmt.Fprintf(connection, "GET /%d HTTP/1.1\r\nHost: origin.test\r\n\r\n", size); err != nil {
		return err
	}
	response, err := http.ReadResponse(connection.reader, nil)
	if err != nil {
		return err
	}
	defer response.Body.Close()
	count, err := io.Copy(sink, response.Body)
	if err == nil && count != int64(size) {
		err = io.ErrUnexpectedEOF
	}
	return err
}

// put uploads size bytes and returns when the origin, which reads them all
// first, has answered.
func (connection *benchConnection) put(size int) error {
	if _, err := fmt.Fprintf(connection, "POST /0 HTTP/1.1\r\nHost: origin.test\r\nContent-Length: %d\r\n\r\n", size); err != nil {
		return err
	}
	chunk := make([]byte, 16<<10)
	for size > 0 {
		count, err := connection.Write(chunk[:min(size, len(chunk))])
		if err != nil {
			return err
		}
		size -= count
	}
	response, err := http.ReadResponse(connection.reader, nil)
	if err != nil {
		return err
	}
	return response.Body.Close()
}

// TestBenchFirstAnswer lets a device come into the room of a gateway at 40
// moments and ask again after 1, 2 and 4 seconds, as ReliableStream does. An end
// of an earlier version sends no key frame for the other one. The time is that of
// the model, so all of it takes a few seconds.
func TestBenchFirstAnswer(test *testing.T) {
	benchOnly(test)
	for _, room := range []struct {
		name  string
		size  int // of what the gateway says to a neighbour of the device
		pause time.Duration
	}{{"silent gateway", 0, 0}, {"a word every 1.7 s", 100, 1700 * time.Millisecond}, {"0.8 Mbit/s", 16 << 10, 164 * time.Millisecond}, {"3 Mbit/s", 16 << 10, 43 * time.Millisecond}} {
		for _, earlier := range [][2]bool{{true, true}, {false, true}, {true, false}, {false, false}} {
			var waits []time.Duration
			for turn := range 40 {
				synctest.Test(test, func(test *testing.T) {
					ctx, cancel := context.WithCancel(test.Context())
					defer func() { cancel(); time.Sleep(5 * time.Second) }()
					sessions, _, enter := mediaRoom(test, ctx, steadyPath, [2]Config{}, [2]func(*rtp.Packet){})
					gateway, device := sessions[0], sessions[1]
					acquaint(gateway)
					for index, session := range sessions {
						if earlier[index] {
							session.newcomers.heard(sessions[1-index].senderID)
							session.newcomers.fresh = false
						}
					}
					enter(0)
					go func() {
						for room.size > 0 && gateway.SendContext(ctx, make([]byte, room.size)) == nil {
							time.Sleep(room.pause)
						}
					}()
					go func() {
						for {
							question, err := gateway.Recv(ctx)
							if err != nil || gateway.SendContext(ctx, question) != nil {
								return
							}
						}
					}()
					time.Sleep(11*time.Second + time.Duration(turn)*273*time.Millisecond)
					enter(1)
					started := time.Now()
					go func() {
						for wait := time.Second; device.SendContext(ctx, []byte("question")) == nil && ctx.Err() == nil; wait = min(2*wait, 4*time.Second) {
							time.Sleep(wait)
						}
					}()
					for message := []byte(nil); string(message) != "question"; {
						var err error
						if message, err = device.Recv(ctx); err != nil {
							test.Fatal(err)
						}
					}
					waits = append(waits, time.Since(started))
				})
			}
			versions := map[bool]string{true: "earlier", false: "this"}
			test.Logf("%-18s | gateway %-7s | device %-7s | %s", room.name, versions[earlier[0]], versions[earlier[1]], summary(waits))
		}
	}
}

// TestBenchTunnel measures what an application sees through the whole MESH
// stack: new HTTPS connections, requests on an open one, downloads and an upload.
func TestBenchTunnel(test *testing.T) {
	benchOnly(test)
	for _, path := range []struct {
		name string
		mediaPath
	}{{"steady", steadyPath}, {"slow start", slowPath}} {
		for _, profile := range []sessionprofile.Profile{sessionprofile.P0, sessionprofile.P1} {
			run := func(name string, body func(*testing.T, context.Context, *benchTunnel)) {
				test.Run(path.name+"/"+profile.Name()+"/"+name, func(test *testing.T) {
					test.Parallel()
					ctx, cancel := context.WithTimeout(context.Background(), 110*time.Second)
					defer cancel()
					body(test, ctx, newBenchTunnel(test, ctx, path.mediaPath, profile, 700*time.Millisecond))
				})
			}
			requests := func(connect, loaded bool) func(*testing.T, context.Context, *benchTunnel) {
				return func(test *testing.T, ctx context.Context, tunnel *benchTunnel) {
					stop := time.Now().Add(50 * time.Second)
					if loaded {
						go func() {
							for time.Now().Before(stop) {
								if connection, err := tunnel.connect(ctx); err == nil {
									connection.get(1<<20, io.Discard)
									connection.Close()
								}
							}
						}()
						time.Sleep(3 * time.Second)
					}
					var elapsed []time.Duration
					var connection *benchConnection
					late := 0
					for index := 0; time.Now().Before(stop); index++ {
						time.Sleep(time.Duration(300+index*370%1700) * time.Millisecond)
						started := time.Now()
						if connect || connection == nil {
							var err error
							if connection, err = tunnel.connect(ctx); err != nil {
								test.Fatal(err)
							}
						}
						if err := connection.get(1024, io.Discard); err != nil {
							test.Fatal(err)
						}
						if connect {
							connection.Close()
						} else if index == 0 {
							continue
						}
						elapsed = append(elapsed, time.Since(started))
						if elapsed[len(elapsed)-1] > 8*time.Second {
							late++
						}
					}
					test.Logf("%s; %d requests, %d over 8 s; %s", summary(elapsed), len(elapsed), late, tunnel.downlink)
				}
			}
			run("new HTTPS connections", requests(true, false))
			run("new HTTPS connections during downloads", requests(true, true))
			run("open HTTPS connection", requests(false, false))
			run("4 MiB download", func(test *testing.T, ctx context.Context, tunnel *benchTunnel) {
				connection, err := tunnel.connect(ctx)
				if err != nil {
					test.Fatal(err)
				}
				var flow arrivals
				started := time.Now()
				if err := connection.get(4<<20, &flow); err != nil {
					test.Fatal(err)
				}
				elapsed := time.Since(started).Seconds()
				test.Logf("%.2f Mbit/s, %.1f s, stalls %.0f %% of it, longest %.2f s; %s; %s", float64(4<<20)*8/1e6/elapsed, elapsed, 100*flow.stalled.Seconds()/elapsed, flow.longest.Seconds(), tunnel.downlink, tunnel.sender())
			})
			run("4 MiB upload", func(test *testing.T, ctx context.Context, tunnel *benchTunnel) {
				connection, err := tunnel.application(ctx)
				if err != nil {
					test.Fatal(err)
				}
				started := time.Now()
				if err := connection.put(4 << 20); err != nil {
					test.Fatal(err)
				}
				elapsed := time.Since(started).Seconds()
				test.Logf("%.2f Mbit/s, %.1f s; %s; %s", float64(4<<20)*8/1e6/elapsed, elapsed, tunnel.uplink, flight("client", tunnel.client))
			})
			// together fetches size bytes on each of several new connections at
			// once and returns when the last of them has finished.
			together := func(test *testing.T, ctx context.Context, tunnel *benchTunnel, flows, size int) <-chan struct{} {
				finished := make(chan struct{})
				failed := make(chan error, flows)
				for range flows {
					go func() {
						connection, err := tunnel.connect(ctx)
						if err == nil {
							err = connection.get(size, io.Discard)
							connection.Close()
						}
						failed <- err
					}()
				}
				go func() {
					defer close(finished)
					for range flows {
						if err := <-failed; err != nil {
							test.Error(err)
						}
					}
				}()
				return finished
			}
			run("page of eight 256 KiB objects", func(test *testing.T, ctx context.Context, tunnel *benchTunnel) {
				started := time.Now()
				<-together(test, ctx, tunnel, 8, 256<<10)
				test.Logf("%.2f s; %s; %s", time.Since(started).Seconds(), tunnel.downlink, tunnel.sender())
			})
			run("four 2 MiB downloads with new HTTPS connections", func(test *testing.T, ctx context.Context, tunnel *benchTunnel) {
				started := time.Now()
				finished := together(test, ctx, tunnel, 4, 2<<20)
				var elapsed []time.Duration
				for index := 0; ; index++ {
					select {
					case <-finished:
						total := time.Since(started).Seconds()
						test.Logf("%.2f Mbit/s together, %.1f s; requests %s (%d); %s; %s", float64(4*(2<<20))*8/1e6/total, total, summary(elapsed), len(elapsed), tunnel.downlink, tunnel.sender())
						return
					case <-time.After(time.Duration(300+index*370%900) * time.Millisecond):
					}
					if time.Since(started) < 4*time.Second {
						continue
					}
					begun := time.Now()
					connection, err := tunnel.connect(ctx)
					if err != nil {
						test.Fatal(err)
					}
					if err := connection.get(1024, io.Discard); err != nil {
						test.Fatal(err)
					}
					connection.Close()
					elapsed = append(elapsed, time.Since(begun))
				}
			})
		}
	}
}

// TestBenchLongSession repeats the continuity check of 21 and 22 December: every
// 10 s one request in place of the DNS query, one on the open HTTPS connection
// and one on a new connection, 8 s for all three.
func TestBenchLongSession(test *testing.T) {
	benchOnly(test)
	const budget = 8 * time.Second
	var mu sync.Mutex
	var fresh, open, rounds []time.Duration
	test.Run("sessions", func(test *testing.T) {
		for session := range 32 {
			test.Run(strconv.Itoa(session), func(test *testing.T) {
				test.Parallel()
				ctx, cancel := context.WithTimeout(context.Background(), 90*time.Second)
				defer cancel()
				tunnel := newBenchTunnel(test, ctx, steadyPath, sessionprofile.P0, time.Duration(session)*62*time.Millisecond)
				persistent, err := tunnel.connect(ctx)
				if err != nil {
					test.Fatal(err)
				}
				ticker := time.NewTicker(10 * time.Second)
				defer ticker.Stop()
				time.Sleep(time.Duration(session) * 97 * time.Millisecond)
				for range 5 {
					started := time.Now()
					for range 2 {
						asked := time.Now()
						if err := persistent.get(1024, io.Discard); err != nil {
							test.Fatal(err)
						}
						mu.Lock()
						open = append(open, time.Since(asked))
						mu.Unlock()
					}
					asked := time.Now()
					connection, err := tunnel.connect(ctx)
					if err == nil {
						err = connection.get(1024, io.Discard)
						connection.Close()
					}
					if err != nil {
						test.Fatal(err)
					}
					mu.Lock()
					fresh, rounds = append(fresh, time.Since(asked)), append(rounds, time.Since(started))
					mu.Unlock()
					<-ticker.C
				}
			})
		}
	})
	late := 0
	for _, round := range rounds {
		if round > budget {
			late++
		}
	}
	test.Logf("open HTTPS connection: %s", summary(open))
	test.Logf("new HTTPS connections: %s", summary(fresh))
	test.Logf("rounds: %s; %d of %d over %v", summary(rounds), late, len(rounds), budget)
}

// TestBenchLoadedSessions opens new HTTPS connections while downloads run in the
// same session: without packet loss, with loss that nothing below repairs, and
// with lost packets that come 450 ms late, as recorded on 22 October.
func TestBenchLoadedSessions(test *testing.T) {
	benchOnly(test)
	const budget = 8 * time.Second
	for _, network := range []struct {
		name   string
		loss   float64
		repair time.Duration
	}{{"loss 0.0 %", 0, 0}, {"loss 0.3 %", .003, 0}, {"loss 0.3 % repaired", .003, 450 * time.Millisecond}} {
		test.Run(network.name, func(test *testing.T) {
			test.Parallel()
			var mu sync.Mutex
			var elapsed []time.Duration
			finished, broken := 0, 0
			test.Run("sessions", func(test *testing.T) {
				for index := range 24 {
					profile := []sessionprofile.Profile{sessionprofile.P0, sessionprofile.P1}[index%2]
					test.Run(fmt.Sprintf("%s %d", profile.Name(), index), func(test *testing.T) {
						test.Parallel()
						ctx, cancel := context.WithTimeout(context.Background(), 90*time.Second)
						defer cancel()
						path := steadyPath
						path.loss, path.repair = network.loss, network.repair
						tunnel := newBenchTunnel(test, ctx, path, profile, time.Duration(index)*83*time.Millisecond)
						fetch := func(size int, limit time.Duration) error {
							ctx, cancel := context.WithTimeout(ctx, limit)
							defer cancel()
							connection, err := tunnel.connect(ctx)
							if err != nil {
								return err
							}
							defer context.AfterFunc(ctx, func() { connection.Close() })()
							defer connection.Close()
							return connection.get(size, io.Discard)
						}
						stop := time.Now().Add(45 * time.Second)
						done := make(chan struct{})
						go func() {
							defer close(done)
							for time.Now().Before(stop) {
								err := fetch(1<<20, 25*time.Second)
								mu.Lock()
								if err != nil {
									broken++
								} else {
									finished++
								}
								mu.Unlock()
							}
						}()
						time.Sleep(2 * time.Second)
						for count := 0; time.Now().Before(stop); count++ {
							time.Sleep(time.Duration(300+count*370%1700) * time.Millisecond)
							started := time.Now()
							fetch(1024, 3*budget/2)
							mu.Lock()
							elapsed = append(elapsed, time.Since(started))
							mu.Unlock()
						}
						<-done
					})
				}
			})
			late := 0
			for _, value := range elapsed {
				if value > budget {
					late++
				}
			}
			test.Logf("requests: %s; %d of %d over %v; %d downloads of 1 MiB, %d broken", summary(elapsed), late, len(elapsed), budget, finished, broken)
		})
	}
}
