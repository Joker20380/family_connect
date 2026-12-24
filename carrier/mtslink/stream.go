package mtslink

import (
	"bufio"
	"context"
	"encoding/binary"
	"errors"
	"io"
	"net"
	"sync"
	"sync/atomic"
	"time"
)

const (
	// streamQueue is how much media waits for the network at most. What does not
	// fit is lost, as it would be on its own, and the sender slows down.
	streamQueue = 64 << 10
	streamRead  = 64 << 10
)

// stream lets the packets of a session travel in one TCP connection, each after
// its length (RFC 4571). The WebRTC library could open one by itself, but only
// through the VPN and not past it, and would stand still whenever the network
// does. So for the library this is a socket for UDP with one address behind it.
type stream struct {
	local      *net.UDPAddr // means nothing
	remote     *net.UDPAddr
	connection net.Conn
	reader     *bufio.Reader
	open       chan struct{}

	mu      sync.Mutex
	queue   []byte
	wake    chan struct{}
	dropped atomic.Uint64

	ended func(error)
	done  chan struct{}
	once  sync.Once
}

func newStream(ended func(error)) *stream {
	return &stream{local: &net.UDPAddr{IP: net.IPv4(192, 0, 2, 1), Port: 9}, open: make(chan struct{}), wake: make(chan struct{}, 1), ended: ended, done: make(chan struct{})}
}

// dial connects the stream. Until then it takes nothing.
func (stream *stream) dial(ctx context.Context, dial func(context.Context, string, string) (net.Conn, error), remote *net.UDPAddr) error {
	connection, err := dial(ctx, "tcp4", remote.String())
	if err != nil {
		return err
	}
	stream.connection, stream.remote, stream.reader = connection, remote, bufio.NewReaderSize(connection, streamRead)
	close(stream.open)
	go stream.write()
	select {
	case <-stream.done:
		connection.Close()
		return net.ErrClosed
	default:
		return nil
	}
}

func (stream *stream) isOpen() bool {
	select {
	case <-stream.open:
		return true
	default:
		return false
	}
}

func (stream *stream) write() {
	var batch []byte
	for {
		select {
		case <-stream.done:
			return
		case <-stream.wake:
		}
		stream.mu.Lock()
		batch, stream.queue = stream.queue, batch[:0]
		stream.mu.Unlock()
		if _, err := stream.connection.Write(batch); err != nil {
			stream.fail(err)
			return
		}
	}
}

func (stream *stream) fail(err error) {
	select {
	case <-stream.done:
	default:
		stream.ended(err)
	}
}

func (stream *stream) WriteTo(packet []byte, _ net.Addr) (int, error) {
	if !stream.isOpen() || len(packet) == 0 || len(packet) > 0xffff {
		return len(packet), nil
	}
	stream.mu.Lock()
	// Only media can fill it up. What keeps the connection alive always fits.
	if len(stream.queue)+2+len(packet) > streamQueue && packet[0]&0xc0 == 0x80 {
		stream.mu.Unlock()
		stream.dropped.Add(1)
		return len(packet), nil
	}
	stream.queue = append(binary.BigEndian.AppendUint16(stream.queue, uint16(len(packet))), packet...)
	stream.mu.Unlock()
	select {
	case stream.wake <- struct{}{}:
	default:
	}
	return len(packet), nil
}

func (stream *stream) ReadFrom(buffer []byte) (int, net.Addr, error) {
	select {
	case <-stream.open:
	case <-stream.done:
		return 0, nil, net.ErrClosed
	}
	var length [2]byte
	_, err := io.ReadFull(stream.reader, length[:])
	size := int(binary.BigEndian.Uint16(length[:]))
	if err == nil && size > len(buffer) {
		err = errors.New("mtslink: a packet of the stream is too long")
	}
	if err == nil {
		_, err = io.ReadFull(stream.reader, buffer[:size])
	}
	if err != nil {
		stream.fail(err)
		return 0, nil, err
	}
	return size, stream.remote, nil
}

func (stream *stream) Close() error {
	stream.once.Do(func() {
		close(stream.done)
		if stream.isOpen() {
			stream.connection.Close()
		}
	})
	return nil
}

func (stream *stream) SetDeadline(at time.Time) error {
	if !stream.isOpen() {
		return nil // Close comes next.
	}
	return stream.connection.SetDeadline(at)
}

func (stream *stream) SetReadDeadline(at time.Time) error  { return stream.SetDeadline(at) }
func (stream *stream) SetWriteDeadline(at time.Time) error { return stream.SetDeadline(at) }
func (stream *stream) LocalAddr() net.Addr                 { return stream.local }

// The rest is what the library wants of a socket that several sessions share.

func (stream *stream) GetConn(string, net.Addr) (net.PacketConn, error) { return stream, nil }
func (stream *stream) GetListenAddresses() []net.Addr                   { return []net.Addr{stream.local} }
func (stream *stream) RemoveConnByUfrag(string)                         {}
