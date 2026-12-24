package telemost

import (
	"bytes"
	"context"
	"encoding/binary"
	"encoding/json"
	"io"
	"net/http"
	"net/http/httptest"
	"regexp"
	"strings"
	"sync"
	"testing"
	"time"

	"github.com/Joker20380/family_connect/carrier/veil"
	"github.com/gorilla/websocket"
	"github.com/pion/rtp"
	"github.com/pion/webrtc/v4"
)

// What told the service whose traffic it carries, in the signaling and in the
// video. Random names and bytes contain short words now and then.
var (
	namedGiveaway  = regexp.MustCompile(`(?i)[": ]fc[- ]|family|gateway|bootstrap|provision|restricted|synthetic`)
	framedGiveaway = regexp.MustCompile(`FCB1|FRS1|family|gateway`)
)

// eavesdropper puts the frames together the way the service can.
type eavesdropper struct {
	mu     sync.Mutex
	state  vp8FrameState
	frames [][]byte
	sizes  []int // RTP packets of each data frame
	count  int
}

func (ear *eavesdropper) packet(packet *rtp.Packet) {
	ear.mu.Lock()
	defer ear.mu.Unlock()
	ear.count++
	frame := ear.state.process(packet)
	if !packet.Marker {
		return
	}
	if len(frame) > len(vp8Interframe) && frame[0] == vp8Interframe[0] {
		ear.frames, ear.sizes = append(ear.frames, bytes.Clone(frame)), append(ear.sizes, ear.count)
	}
	ear.count = 0
}

func exchangeOne(test *testing.T, ctx context.Context, from, to *Session, open bool, payload []byte) (received []byte, wasOpen bool) {
	test.Helper()
	if err := from.SendAs(ctx, payload, open); err != nil {
		test.Fatal(err)
	}
	received, wasOpen, err := to.RecvAs(ctx)
	if err != nil {
		test.Fatal(err)
	}
	return received, wasOpen
}

func TestServiceReadsNothingInASealedRoom(test *testing.T) {
	ctx, cancel := context.WithTimeout(context.Background(), 20*time.Second)
	defer cancel()
	ear := &eavesdropper{}
	sealed := Config{Secret: veil.Secret("dedicated", strings.Repeat("ab", 32))}
	left, right, _, _ := mediaPairOf(test, ctx, steadyPath, 0, [2]Config{sealed, sealed}, [2]func(*rtp.Packet){ear.packet})
	messages := [][]byte{[]byte("FRS1 gateway.family-connect.test"), {}, bytes.Repeat([]byte("FCB1"), 4096), bytes.Repeat([]byte{0}, MaxMessageSize)}
	for range 40 {
		messages = append(messages, []byte("the same small message"))
	}
	for _, message := range messages {
		if received, open := exchangeOne(test, ctx, left, right, false, message); open || !bytes.Equal(received, message) {
			test.Fatalf("message of %d bytes came as %d, open=%v", len(message), len(received), open)
		}
	}
	ear.mu.Lock()
	defer ear.mu.Unlock()
	if len(ear.frames) < len(messages) {
		test.Fatalf("the service saw %d frames of %d messages", len(ear.frames), len(messages))
	}
	sender := binary.BigEndian.AppendUint32(nil, left.senderID)
	distinct := make([]map[byte]bool, fragmentHeaderLen+veil.Overhead)
	for index, frame := range ear.frames {
		body := frame[len(vp8Interframe):]
		if framedGiveaway.Match(body) || bytes.Contains(body, sender) || bytes.Contains(body, []byte("small message")) || bytes.Contains(body, make([]byte, 64)) {
			test.Fatalf("frame %d of %d bytes is readable", index, len(frame))
		}
		if ear.sizes[index] > 7 {
			test.Fatalf("sealing made a fragment %d packets long", ear.sizes[index])
		}
		for position := range distinct {
			if distinct[position] == nil {
				distinct[position] = map[byte]bool{}
			}
			distinct[position][body[position]] = true
		}
	}
	// A constant or a counter in the old header would leave few values.
	for position, values := range distinct {
		if len(values) < len(ear.frames)/2 {
			test.Errorf("byte %d of %d frames takes %d values only", position, len(ear.frames), len(values))
		}
	}
}

func TestVersionsWithAndWithoutTheVeilMeet(test *testing.T) {
	secret := veil.Secret("seed", "family", "gateway")
	plain, both, sealed := Config{}, Config{Secret: secret, Bilingual: true}, Config{Secret: secret}
	for _, item := range []struct {
		name           string
		sender, reader Config
		open           bool
		arrives        bool
	}{
		{"new to new", both, both, false, true},
		{"new to new when asked to be open", both, both, true, true},
		{"new to old", both, plain, true, true},
		{"old to new", plain, both, true, true},
		{"new under the veil to old", both, plain, false, false},
		{"old to a sealed room", plain, sealed, true, false},
		{"another secret", Config{Secret: "other"}, both, false, false},
	} {
		test.Run(item.name, func(test *testing.T) {
			test.Parallel()
			ctx, cancel := context.WithTimeout(context.Background(), 20*time.Second)
			defer cancel()
			sender, reader, _, _ := mediaPairOf(test, ctx, steadyPath, 0, [2]Config{item.sender, item.reader}, [2]func(*rtp.Packet){})
			message := bytes.Repeat([]byte("message "), 3000)
			if err := sender.SendAs(ctx, message, item.open); err != nil {
				test.Fatal(err)
			}
			limited, stop := context.WithTimeout(ctx, 3*time.Second)
			defer stop()
			received, open, err := reader.RecvAs(limited)
			if !item.arrives {
				if err == nil {
					test.Fatalf("%d bytes were taken", len(received))
				}
				if !reader.closed.Load() && reader.Stats().Media.FramesReceived == 0 {
					test.Fatal("nothing reached the reader at all")
				}
				return
			}
			if err != nil || !bytes.Equal(received, message) || open != item.open {
				test.Fatalf("received %d bytes, open=%v: %v", len(received), open, err)
			}
		})
	}
}

func TestSealedSessionNeverSendsInTheOpen(test *testing.T) {
	session, err := New(test.Context(), Config{RoomURL: "test-room", Secret: "secret"})
	if err != nil {
		test.Fatal(err)
	}
	defer session.Close()
	session.subReady.Store(true)
	session.pubReady.Store(true)
	if session.Bilingual() || session.SendAs(test.Context(), []byte("open"), true) == nil || len(session.sendQueue) != 0 {
		test.Fatal("a sealed room took an open message")
	}
	if err := session.SendContext(test.Context(), []byte("sealed")); err != nil || len(session.sendQueue) != 1 {
		test.Fatal("sealed message was not queued", err)
	}
}

func TestForeignFramesAreCountedInASealedRoom(test *testing.T) {
	session, err := New(test.Context(), Config{RoomURL: "test-room", Secret: "secret"})
	if err != nil {
		test.Fatal(err)
	}
	defer session.Close()
	fragments, err := encodeFragments(7, 1, []byte("open"))
	if err != nil {
		test.Fatal(err)
	}
	if _, target := session.unveil(nil, fragments[0]); target != nil || session.Stats().Delivery.Assembly.Malformed != 1 {
		test.Fatalf("open fragment in a sealed room: %+v", session.Stats().Delivery.Assembly)
	}
}

func TestDataChannelIsSealedToo(test *testing.T) {
	ctx, cancel := context.WithTimeout(context.Background(), 5*time.Second)
	defer cancel()
	config := Config{RoomURL: "test-room", Secret: "secret", Mode: ModeDataChannel}
	reader, err := New(ctx, config)
	if err != nil {
		test.Fatal(err)
	}
	defer reader.Close()
	fragments, err := encodeFragments(7, 1, []byte("message"))
	if err != nil {
		test.Fatal(err)
	}
	reader.onDataChannelMessage(webrtc.DataChannelMessage{Data: fragments[0]})
	reader.onDataChannelMessage(webrtc.DataChannelMessage{Data: reader.veil.Seal(nil, fragments[0])})
	if received, open, err := reader.RecvAs(ctx); err != nil || open || string(received) != "message" || len(reader.recvQueue) != 0 {
		test.Fatalf("received %q, open=%v, %d more: %v", received, open, len(reader.recvQueue), err)
	}
}

func TestSignalingNamesNobody(test *testing.T) {
	var mu sync.Mutex
	var sent []string
	keep := func(text string) { mu.Lock(); defer mu.Unlock(); sent = append(sent, text) }
	upgrader := websocket.Upgrader{}
	offered := make(chan struct{})
	server := httptest.NewServer(http.HandlerFunc(func(writer http.ResponseWriter, request *http.Request) {
		connection, err := upgrader.Upgrade(writer, request, nil)
		if err != nil {
			return
		}
		defer connection.Close()
		for {
			_, raw, err := connection.ReadMessage()
			if err != nil {
				return
			}
			keep(string(raw))
			if bytes.Contains(raw, []byte("publisherSdpOffer")) {
				close(offered)
			}
		}
	}))
	defer server.Close()
	for _, mode := range []Mode{ModeVP8, ModeDataChannel} {
		client := &http.Client{Transport: transportFunc(func(request *http.Request) (*http.Response, error) {
			if name := request.URL.Query().Get("display_name"); name != "Гость" {
				test.Errorf("the room was asked for %q", name)
			}
			keep(request.URL.String())
			headers, _ := json.Marshal(request.Header)
			keep(string(headers))
			return &http.Response{StatusCode: 404, Body: io.NopCloser(strings.NewReader("")), Header: make(http.Header)}, nil
		})}
		session, err := New(test.Context(), Config{RoomURL: "test-room", Secret: "secret", Mode: mode, HTTPClient: client})
		if err != nil {
			test.Fatal(err)
		}
		defer session.Close()
		if _, err := session.auth.FetchConnection(test.Context(), session.cfg.RoomURL, session.cfg.DisplayName); err == nil {
			test.Fatal("the stand answered 404")
		}
		connection, _, err := websocket.DefaultDialer.Dial("ws"+strings.TrimPrefix(server.URL, "http"), nil)
		if err != nil {
			test.Fatal(err)
		}
		session.ws = connection
		offered = make(chan struct{})
		for _, step := range []func() error{
			func() error { return session.setupPeerConnections(webrtc.Configuration{}) },
			session.setupTransport, session.sendHello, session.sendPublisherOffer,
		} {
			if err := step(); err != nil {
				test.Fatal(err)
			}
		}
		select {
		case <-offered:
		case <-time.After(5 * time.Second):
			test.Fatal("the offer did not reach the service")
		}
	}
	mu.Lock()
	defer mu.Unlock()
	all := strings.Join(sent, "\n")
	if found := namedGiveaway.FindString(all); found != "" {
		at := strings.Index(all, found)
		test.Fatalf("the service reads %q in %q", found, all[max(0, at-60):min(len(all), at+60)])
	}
	if strings.Count(all, `"name":"Гость"`) != 4 {
		test.Fatal("the participant has another name")
	}
}
