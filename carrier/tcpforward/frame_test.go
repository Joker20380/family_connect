package tcpforward

import (
	"bytes"
	"context"
	"encoding/binary"
	"errors"
	"io"
	"net"
	"sync"
	"testing"
	"time"

	"github.com/Joker20380/family_connect/carrier/familysession"
)

const batchFrame = familysession.MaxBatchPlaintext - familysession.BatchMessageHeaderSize - headerSize

// scriptedPeer plays the gateway side of one mux by hand, so that a test decides
// when credit comes back and in what pieces.
type scriptedPeer struct {
	test   *testing.T
	ctx    context.Context
	point  *packetPipe
	window int
}

func (peer scriptedPeer) recv() muxFrame {
	peer.test.Helper()
	encoded, err := peer.point.Recv(peer.ctx)
	if err != nil {
		peer.test.Fatal(err)
	}
	frame, err := decodeMuxWindow(encoded, peer.window)
	if err != nil {
		peer.test.Fatal(err)
	}
	return frame
}

func (peer scriptedPeer) send(frame muxFrame) {
	peer.test.Helper()
	if err := peer.point.SendContext(peer.ctx, frame.encode()); err != nil {
		peer.test.Fatal(err)
	}
}

func (peer scriptedPeer) credit(id uint32, count int) {
	peer.test.Helper()
	payload := make([]byte, 4)
	binary.BigEndian.PutUint32(payload, uint32(count))
	peer.send(muxFrame{muxWindowUpdate, id, payload})
}

func (peer scriptedPeer) data(id uint32) []byte {
	peer.test.Helper()
	frame := peer.recv()
	if frame.kind != dataFrame || frame.id != id {
		peer.test.Fatalf("expected DATA, got kind %d", frame.kind)
	}
	return frame.payload
}

func scriptedClient(test *testing.T, batch bool, window int) (context.Context, *Mux, scriptedPeer) {
	test.Helper()
	ctx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	left, right := pipePair()
	var point familysession.PacketEndpoint = left
	if batch {
		point = &batchingPipe{packetPipe: left}
	}
	client := newMuxWindow(ctx, point, false, MuxConfig{MaxStreams: 8}, window)
	test.Cleanup(func() {
		cancel()
		client.Close()
		right.Close()
	})
	return ctx, client, scriptedPeer{test, ctx, right, window}
}

func scriptedOpen(test *testing.T, ctx context.Context, client *Mux, peer scriptedPeer) *MuxStream {
	test.Helper()
	opened := make(chan *MuxStream, 1)
	go func() {
		stream, _ := client.OpenTCP(ctx, OpenRequest{Host: "127.0.0.1", Port: 443})
		opened <- stream
	}()
	frame := peer.recv()
	if frame.kind != openFrame {
		test.Fatalf("expected OPEN, got kind %d", frame.kind)
	}
	peer.send(muxFrame{openOK, frame.id, nil})
	stream := <-opened
	if stream == nil {
		test.Fatal("stream did not open")
	}
	return stream
}

func pattern(size int) []byte {
	payload := make([]byte, size)
	for index := range payload {
		payload[index] = byte(index*31 + index>>9)
	}
	return payload
}

// A bulk write crosses the window many times while the peer hands credit back in
// reader-sized pieces. Every DATA frame must still be a whole frame; only the
// last one carries the remainder.
func TestMuxDataFramesAreNotCutToCredit(test *testing.T) {
	for _, mode := range []struct {
		name          string
		batch         bool
		window, frame int
	}{
		{"legacy64", false, MuxWindow, MaxData},
		{"legacy64-batch", true, MuxWindow, batchFrame},
		{"credit128-batch", true, 131072, batchFrame},
	} {
		test.Run(mode.name, func(test *testing.T) {
			ctx, client, peer := scriptedClient(test, mode.batch, mode.window)
			stream := scriptedOpen(test, ctx, client, peer)
			payload := pattern(5*mode.window + 12345)
			written := make(chan error, 1)
			go func() {
				_, err := stream.Write(payload)
				if err == nil {
					err = stream.CloseWrite()
				}
				written <- err
			}()
			var received []byte
			var sizes []int
			// The peer reads slowly: it gives nothing back until the writer cannot
			// send another whole frame, and then only 997 bytes at a time.
			credit, owed := mode.window, 0
			for finished := false; !finished; {
				for credit < mode.frame && owed >= 997 {
					peer.credit(stream.id, 997)
					credit, owed = credit+997, owed-997
				}
				frame := peer.recv()
				switch frame.kind {
				case dataFrame:
					sizes = append(sizes, len(frame.payload))
					received = append(received, frame.payload...)
					credit, owed = credit-len(frame.payload), owed+len(frame.payload)
				case finFrame:
					finished = true
				default:
					test.Fatalf("unexpected frame kind %d", frame.kind)
				}
			}
			if err := <-written; err != nil {
				test.Fatal(err)
			}
			if !bytes.Equal(received, payload) {
				test.Fatal("payload changed")
			}
			whole := len(payload) / mode.frame
			if len(sizes) != whole+1 || sizes[whole] != len(payload)%mode.frame {
				test.Fatalf("frames=%d last=%d", len(sizes), sizes[len(sizes)-1])
			}
			for index, size := range sizes[:whole] {
				if size != mode.frame {
					test.Fatalf("frame %d was cut to %d bytes", index, size)
				}
			}
		})
	}
}

// A write shorter than a frame waits for credit for its own bytes: it is neither
// cut to the credit that is left nor held until a whole frame of credit returns.
func TestMuxShortWriteWaitsForItsOwnCredit(test *testing.T) {
	ctx, client, peer := scriptedClient(test, false, MuxWindow)
	stream := scriptedOpen(test, ctx, client, peer)
	payload := pattern(MuxWindow + 400)
	bulk, small, late := payload[:MuxWindow-500], payload[MuxWindow-500:MuxWindow-200], payload[MuxWindow-200:]
	written := make(chan error, 1)
	go func() {
		for _, part := range [][]byte{bulk, small, late} {
			if _, err := stream.Write(part); err != nil {
				written <- err
				return
			}
		}
		written <- nil
	}()
	var received []byte
	for len(received) < len(bulk) {
		received = append(received, peer.data(stream.id)...)
	}
	// 500 bytes of credit are left: 300 fit, the following 600 do not.
	if part := peer.data(stream.id); !bytes.Equal(part, small) {
		test.Fatalf("short write arrived as %d bytes", len(part))
	}
	select {
	case err := <-written:
		test.Fatalf("write finished without credit: %v", err)
	case <-time.After(50 * time.Millisecond):
	}
	if stalled := stream.Stats().SendCredit; stalled != 200 {
		test.Fatalf("credit spent on a partial frame: %d", stalled)
	}
	peer.credit(stream.id, 400)
	if part := peer.data(stream.id); !bytes.Equal(part, late) {
		test.Fatalf("waiting write arrived as %d bytes", len(part))
	}
	if err := <-written; err != nil {
		test.Fatal(err)
	}
}

// chunkReader yields at most size bytes for each Read and nothing but Read, like
// a socket that always has data waiting.
type chunkReader struct {
	source io.Reader
	size   int
	fail   error
}

func (reader *chunkReader) Read(buffer []byte) (int, error) {
	count, err := reader.source.Read(buffer[:min(len(buffer), reader.size)])
	if err == io.EOF && reader.fail != nil {
		err = reader.fail
	}
	return count, err
}

// The whole-device copy loops hand the stream to io.CopyBuffer with a 16 KiB
// buffer. With batching a frame is 44 bytes shorter than that, so without
// ReadFrom every read would leave a 44-byte frame behind.
func TestMuxStreamReadFromFillsFrames(test *testing.T) {
	ctx, client, peer := scriptedClient(test, true, MuxWindow)
	stream := scriptedOpen(test, ctx, client, peer)
	payload := pattern(3*MuxWindow + 4321)
	type result struct {
		count int64
		err   error
	}
	copied := make(chan result, 1)
	go func() {
		count, err := io.CopyBuffer(stream, &chunkReader{source: bytes.NewReader(payload), size: 16 << 10}, make([]byte, 16<<10))
		copied <- result{count, err}
	}()
	var received []byte
	var sizes []int
	for len(received) < len(payload) {
		part := peer.data(stream.id)
		sizes = append(sizes, len(part))
		received = append(received, part...)
		peer.credit(stream.id, len(part))
	}
	if outcome := <-copied; outcome.err != nil || outcome.count != int64(len(payload)) {
		test.Fatalf("copied=%d err=%v", outcome.count, outcome.err)
	}
	if !bytes.Equal(received, payload) {
		test.Fatal("payload changed")
	}
	for index, size := range sizes[:len(sizes)-1] {
		if size != batchFrame {
			test.Fatalf("frame %d carried %d bytes", index, size)
		}
	}
	if len(sizes) != len(payload)/batchFrame+1 {
		test.Fatalf("frames=%d", len(sizes))
	}
	failure := errors.New("source failed")
	go func() {
		count, err := stream.ReadFrom(&chunkReader{source: bytes.NewReader(payload[:10]), size: 4, fail: failure})
		copied <- result{count, err}
	}()
	for seen := 0; seen < 10; {
		seen += len(peer.data(stream.id))
	}
	if outcome := <-copied; outcome.count != 10 || outcome.err != failure {
		test.Fatalf("source error lost: count=%d err=%v", outcome.count, outcome.err)
	}
	stream.Reset()
	if count, err := stream.ReadFrom(bytes.NewReader(payload)); count != 0 || err != ErrReset {
		test.Fatalf("stream error lost: count=%d err=%v", count, err)
	}
}

// fullSocket is a target whose reads always fill the buffer, as a socket does
// while the gateway is the slower side of a download.
type fullSocket struct {
	net.Conn
	source *bytes.Reader
}

func (connection fullSocket) Read(buffer []byte) (int, error) { return connection.source.Read(buffer) }
func (connection fullSocket) CloseWrite() error               { return nil }

// frameRecorder notes the size of every DATA frame an endpoint sends.
type frameRecorder struct {
	*packetPipe
	mu    sync.Mutex
	sizes []int
}

func (point *frameRecorder) SendContext(ctx context.Context, payload []byte) error {
	if frame, err := decodeMuxWindow(payload, 131072); err == nil && frame.kind == dataFrame {
		point.mu.Lock()
		point.sizes = append(point.sizes, len(frame.payload))
		point.mu.Unlock()
	}
	return point.packetPipe.SendContext(ctx, payload)
}

// batchingRecorder adds the batch interface that makes a mux use batch frames.
type batchingRecorder struct{ *frameRecorder }

func (point batchingRecorder) SendBatchContext(ctx context.Context, payloads [][]byte) error {
	for _, payload := range payloads {
		if err := point.SendContext(ctx, payload); err != nil {
			return err
		}
	}
	return nil
}

// A download through a real gateway mux to a client that reads in small pieces:
// the gateway keeps sending whole frames for the whole transfer.
func TestGatewayDownloadKeepsWholeFrames(test *testing.T) {
	for _, mode := range []struct {
		name          string
		batch         bool
		window, frame int
	}{
		{"legacy64", false, MuxWindow, MaxData},
		{"legacy64-batch", true, MuxWindow, batchFrame},
		{"credit128-batch", true, 131072, batchFrame},
	} {
		test.Run(mode.name, func(test *testing.T) {
			ctx, cancel := context.WithTimeout(context.Background(), 15*time.Second)
			defer cancel()
			left, right := pipePair()
			recorder := &frameRecorder{packetPipe: right}
			var clientPoint, serverPoint familysession.PacketEndpoint = left, recorder
			if mode.batch {
				clientPoint, serverPoint = &batchingPipe{packetPipe: left}, batchingRecorder{recorder}
			}
			payload := pattern(8*mode.window + 777)
			near, far := net.Pipe()
			defer far.Close()
			go io.Copy(io.Discard, far)
			target := fullSocket{Conn: near, source: bytes.NewReader(payload)}
			client := newMuxWindow(ctx, clientPoint, false, MuxConfig{MaxStreams: 1}, mode.window)
			server := newMuxWindow(ctx, serverPoint, true, MuxConfig{MaxStreams: 1, Policy: Policy{TestOnlyLoopbackPort: 443}}, mode.window)
			defer client.Close()
			defer server.Close()
			server.dial = func(context.Context, string, string) (socket, error) { return target, nil }
			stream := muxOpen(test, ctx, client, 443)
			var received []byte
			buffer := make([]byte, 1000)
			for {
				count, err := stream.Read(buffer[:1+len(received)%len(buffer)])
				received = append(received, buffer[:count]...)
				if err == io.EOF {
					break
				}
				if err != nil {
					test.Fatal(err)
				}
			}
			if !bytes.Equal(received, payload) {
				test.Fatal("payload changed")
			}
			recorder.mu.Lock()
			sizes := append([]int(nil), recorder.sizes...)
			recorder.mu.Unlock()
			whole := len(payload) / mode.frame
			if len(sizes) != whole+1 || sizes[whole] != len(payload)%mode.frame {
				test.Fatalf("frames=%d, expected %d", len(sizes), whole+1)
			}
			for index, size := range sizes[:whole] {
				if size != mode.frame {
					test.Fatalf("frame %d was cut to %d bytes", index, size)
				}
			}
		})
	}
}
