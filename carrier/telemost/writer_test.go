package telemost

import (
	"bytes"
	"context"
	"fmt"
	"testing"
	"testing/synctest"
	"time"

	"github.com/Joker20380/family_connect/carrier/sessionprofile"
	"github.com/pion/interceptor"
	"github.com/pion/interceptor/pkg/intervalpli"
	"github.com/pion/rtp"
	"github.com/pion/webrtc/v4"
)

type writtenFrame struct {
	at   time.Duration
	kind string
}

func (frame writtenFrame) String() string { return frame.kind + " " + frame.at.String() }

// recordWriter runs the real writer loop into memory. The returned function
// stops it and lists the frames written so far.
func recordWriter(test *testing.T) (*Session, func() []writtenFrame) {
	test.Helper()
	session, err := New(test.Context(), Config{RoomURL: "local-test"})
	if err != nil {
		test.Fatal(err)
	}
	if session.track, err = newVP8Track(); err != nil {
		test.Fatal(err)
	}
	started := time.Now()
	var frames []writtenFrame
	var state vp8FrameState
	writer := interceptor.RTPWriterFunc(func(header *rtp.Header, payload []byte, _ interceptor.Attributes) (int, error) {
		if frame := state.process(&rtp.Packet{Header: *header, Payload: payload}); frame != nil {
			kind := "data"
			if bytes.Equal(frame, vp8Keepalive) {
				kind = "key"
			} else if bytes.Equal(frame, vp8Interframe) {
				kind = "empty"
			}
			frames = append(frames, writtenFrame{time.Since(started), kind})
		}
		return len(payload), nil
	})
	if _, err := session.track.Bind(lossTrackContext{writer: lossTrackWriter{writer}}); err != nil {
		test.Fatal(err)
	}
	session.subReady.Store(true)
	session.pubReady.Store(true)
	session.startWorker(session.writerLoop)
	return session, func() []writtenFrame {
		session.Close()
		return frames
	}
}

func framesOf(frames []writtenFrame, kind string) (times []time.Duration) {
	for _, frame := range frames {
		if frame.kind == kind {
			times = append(times, frame.at)
		}
	}
	return times
}

func sendSteadily(test *testing.T, session *Session, size int, interval, duration time.Duration) {
	test.Helper()
	for stop := time.Now().Add(duration); time.Now().Before(stop); time.Sleep(interval) {
		if err := session.SendContext(test.Context(), make([]byte, size)); err != nil {
			test.Fatal(err)
		}
	}
}

func TestIdleWriterSendsOnlyKeyframes(test *testing.T) {
	synctest.Test(test, func(test *testing.T) {
		_, stop := recordWriter(test)
		time.Sleep(6*time.Second + 50*time.Millisecond)
		if got, want := fmt.Sprint(stop()), "[key 2s key 4s key 6s]"; got != want {
			test.Fatalf("idle session wrote %s, want %s", got, want)
		}
	})
}

func TestEmptyInterframeFollowsEveryBurst(test *testing.T) {
	synctest.Test(test, func(test *testing.T) {
		session, stop := recordWriter(test)
		for _, size := range []int{20_000, 1} { // three fragments, then one
			if err := session.SendContext(test.Context(), make([]byte, size)); err != nil {
				test.Fatal(err)
			}
			time.Sleep(500 * time.Millisecond)
		}
		if got, want := fmt.Sprint(stop()), "[data 0s data 2ms data 4ms empty 6ms data 500ms empty 502ms]"; got != want {
			test.Fatalf("writer sent %s, want %s", got, want)
		}
	})
}

func TestKeyframeWaitsUntilDataHasDrained(test *testing.T) {
	synctest.Test(test, func(test *testing.T) {
		session, stop := recordWriter(test)
		sendSteadily(test, session, 16<<10, 100*time.Millisecond, 5*time.Second)
		time.Sleep(time.Second)
		frames := stop()
		data, keys := framesOf(frames, "data"), framesOf(frames, "key")
		if len(keys) != 1 || keys[0]-data[len(data)-1] != vp8DrainLimit {
			test.Fatalf("key frames at %v, last data at %v", keys, data[len(data)-1])
		}
	})
}

func TestSmallMessagesKeepKeyframeCadence(test *testing.T) {
	synctest.Test(test, func(test *testing.T) {
		session, stop := recordWriter(test)
		sendSteadily(test, session, 100, 20*time.Millisecond, 9*time.Second)
		keys := framesOf(stop(), "key")
		if len(keys) != 4 {
			test.Fatalf("key frames at %v", keys)
		}
		for index, at := range keys {
			if late := at - time.Duration(index+1)*vp8KeepaliveInterval; late < 0 || late > 100*time.Millisecond {
				test.Fatalf("key frames at %v", keys)
			}
		}
	})
}

func TestSteadyDataPausesForKeyframe(test *testing.T) {
	synctest.Test(test, func(test *testing.T) {
		session, stop := recordWriter(test)
		sendSteadily(test, session, 16<<10, 50*time.Millisecond, 35*time.Second)
		frames := stop()
		keys := framesOf(frames, "key")
		if len(keys) != 3 {
			test.Fatalf("key frames at %v", keys)
		}
		previous := time.Duration(0)
		for _, key := range keys {
			if wait := key - previous; wait < vp8KeyframeLatest || wait > vp8KeyframeLatest+vp8DrainLimit {
				test.Fatalf("key frames at %v", keys)
			}
			previous = key
			for _, frame := range frames {
				if frame.kind == "data" && frame.at < key && key-frame.at < vp8DrainLimit {
					test.Fatalf("data at %v right before the key frame at %v", frame.at, key)
				}
			}
		}
	})
}

func TestRequestedKeyframeDoesNotWait(test *testing.T) {
	synctest.Test(test, func(test *testing.T) {
		session, stop := recordWriter(test)
		go func() {
			time.Sleep(time.Second)
			for range 100 { // the first request, then a storm of them
				session.keyframeRequests <- struct{}{}
				time.Sleep(50 * time.Millisecond)
			}
		}()
		sendSteadily(test, session, 16<<10, 50*time.Millisecond, 6*time.Second)
		keys := framesOf(stop(), "key")
		if len(keys) != 3 {
			test.Fatalf("key frames at %v", keys)
		}
		for index, at := range keys {
			if late := at - time.Second - time.Duration(index)*vp8KeepaliveInterval; late < 0 || late > 20*time.Millisecond {
				test.Fatalf("key frames at %v", keys)
			}
		}
	})
	synctest.Test(test, func(test *testing.T) {
		session, stop := recordWriter(test)
		time.Sleep(500 * time.Millisecond)
		session.keyframeRequests <- struct{}{}
		time.Sleep(500 * time.Millisecond)
		if got, want := fmt.Sprint(stop()), "[key 500ms empty 502ms]"; got != want {
			test.Fatalf("idle session answered %s, want %s", got, want)
		}
	})
}

func TestRequestsKeyframe(test *testing.T) {
	report := []byte{0x80, 201, 0, 1, 0, 0, 0, 1}
	loss := []byte{0x81, 206, 0, 2, 0, 0, 0, 1, 0, 0, 0, 2}
	for _, scenario := range []struct {
		name   string
		packet []byte
		want   bool
	}{
		{"picture loss", loss, true},
		{"full intra request", append([]byte{0x84, 206, 0, 4}, make([]byte, 16)...), true},
		{"after a receiver report", append(bytes.Clone(report), loss...), true},
		{"receiver report", report, false},
		{"lost packets", append([]byte{0x81, 205, 0, 3}, make([]byte, 12)...), false},
		{"bandwidth estimate", append([]byte{0x8f, 206, 0, 5}, make([]byte, 20)...), false},
		{"length past the end", append([]byte{0x80, 201, 0, 9}, loss...), false},
		{"short", []byte{0x81, 206, 0}, false},
		{"empty", nil, false},
	} {
		if got := requestsKeyframe(scenario.packet); got != scenario.want {
			test.Errorf("%s: %v", scenario.name, got)
		}
	}
}

// TestPictureLossIndicationReachesWriter asks for a key frame over a real peer
// connection.
func TestPictureLossIndicationReachesWriter(test *testing.T) {
	test.Parallel()
	ctx, cancel := context.WithTimeout(test.Context(), 15*time.Second)
	defer cancel()
	requests, err := intervalpli.NewReceiverInterceptor(intervalpli.GeneratorInterval(100 * time.Millisecond))
	if err != nil {
		test.Fatal(err)
	}
	receiver := &interceptor.Registry{}
	receiver.Add(requests)
	var peers [2]*webrtc.PeerConnection
	for index, registry := range []*interceptor.Registry{{}, receiver} {
		var settings webrtc.SettingEngine
		settings.SetNetworkTypes([]webrtc.NetworkType{webrtc.NetworkTypeUDP4})
		settings.SetIncludeLoopbackCandidate(true)
		media := &webrtc.MediaEngine{}
		if err := media.RegisterDefaultCodecs(); err != nil {
			test.Fatal(err)
		}
		peers[index], err = webrtc.NewAPI(webrtc.WithSettingEngine(settings), webrtc.WithMediaEngine(media), webrtc.WithInterceptorRegistry(registry)).NewPeerConnection(webrtc.Configuration{})
		if err != nil {
			test.Fatal(err)
		}
		test.Cleanup(func() { peers[index].Close() })
	}
	session := testSession(test)
	session.pcPub.Store(peers[0])
	if err := session.setupTransport(); err != nil {
		test.Fatal(err)
	}
	describe := func(from, to *webrtc.PeerConnection, description webrtc.SessionDescription, err error) {
		if err != nil {
			test.Fatal(err)
		}
		gathered := webrtc.GatheringCompletePromise(from)
		if err := from.SetLocalDescription(description); err != nil {
			test.Fatal(err)
		}
		<-gathered
		if err := to.SetRemoteDescription(*from.LocalDescription()); err != nil {
			test.Fatal(err)
		}
	}
	offer, err := peers[0].CreateOffer(nil)
	describe(peers[0], peers[1], offer, err)
	answer, err := peers[1].CreateAnswer(nil)
	describe(peers[1], peers[0], answer, err)
	for {
		select {
		case <-session.keyframeRequests:
			return
		case <-time.After(50 * time.Millisecond): // the receiver learns the track from its media
			session.writeVP8Sample(vp8Interframe)
		case <-ctx.Done():
			test.Fatal("the request did not reach the writer")
		}
	}
}

func TestLoneMessagePassesMediaServerAtOnce(test *testing.T) {
	synctest.Test(test, func(test *testing.T) {
		ctx, cancel := context.WithCancel(test.Context())
		defer cancel()
		left, right, _, _ := mediaPair(test, ctx, steadyPath, 700*time.Millisecond)
		for _, size := range []int{1, 1024, 16 << 10} {
			for range 5 {
				time.Sleep(430 * time.Millisecond)
				started := time.Now()
				if err := left.SendContext(ctx, make([]byte, size)); err != nil {
					test.Fatal(err)
				}
				if _, err := right.Recv(ctx); err != nil {
					test.Fatal(err)
				}
				// 16 KiB take 0.44 s at the lowest rate the server was seen to send.
				if elapsed, limit := time.Since(started), 100*time.Millisecond+time.Duration(size)*time.Second/(vp8DrainRate*9/10); elapsed > limit {
					test.Fatalf("%d bytes arrived after %v, want at most %v", size, elapsed, limit)
				}
			}
		}
	})
}

// TestSteadyTransferSurvivesKeyframes repeats the raw transfer of 20 October,
// where every key frame cost the messages of the last 0.4 seconds.
func TestSteadyTransferSurvivesKeyframes(test *testing.T) {
	synctest.Test(test, func(test *testing.T) {
		ctx, cancel := context.WithCancel(test.Context())
		defer cancel()
		left, right, server, _ := mediaPair(test, ctx, slowPath, 700*time.Millisecond)
		received := 0
		go func() {
			for {
				if _, err := right.Recv(ctx); err != nil {
					return
				}
				received++
			}
		}()
		sendSteadily(test, left, 16<<10, 164*time.Millisecond, 35*time.Second) // 0.8 Mbit/s
		time.Sleep(3 * time.Second)
		synctest.Wait()
		if sent := int(left.Stats().MessagesSent); received != sent || server.discarded != 0 || len(server.keyframes) < 3 {
			test.Fatalf("received %d of %d messages; %s", received, sent, server)
		}
	})
}

// TestNewConnectionThroughMediaServer opens an HTTPS connection through the
// whole MESH stack. Before the empty interframe it took more than three seconds.
func TestNewConnectionThroughMediaServer(test *testing.T) {
	test.Parallel()
	ctx, cancel := context.WithTimeout(test.Context(), 30*time.Second)
	defer cancel()
	tunnel := newBenchTunnel(test, ctx, steadyPath, sessionprofile.P0, 700*time.Millisecond)
	started := time.Now()
	connection, err := tunnel.connect(ctx)
	if err == nil {
		err = connection.get(1024, &arrivals{})
	}
	if elapsed := time.Since(started); err != nil || elapsed > 2*time.Second {
		test.Fatalf("new HTTPS connection took %v: %v", elapsed, err)
	}
}
