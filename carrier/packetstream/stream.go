// Package packetstream carries an ordered stream of bytes over packets that
// may be lost, over one or more lanes at once. It does the work of
// reliablestream for a carrier whose every packet is a whole message: only the
// packets that were lost are sent again, and each lane finds its own speed.
// Like reliablestream it is not a security layer. TLS above it authenticates
// every byte.
package packetstream

import (
	"context"
	"crypto/rand"
	"encoding/binary"
	"errors"
	"sync"
	"time"

	"github.com/Joker20380/family_connect/carrier/reliablestream"
	"github.com/Joker20380/family_connect/carrier/sessiontrace"
)

// Link carries whole packets. Any of them may be lost, repeated or late.
type Link interface {
	Lanes() int
	// Send passes a packet on at once. more says that another one follows on
	// the same lane within a few milliseconds. The packet may be reused after
	// the call.
	Send(lane int, packet []byte, more bool) error
	// Recv returns the next packet, whichever lane it came over.
	Recv(ctx context.Context) ([]byte, error)
	Close() error
}

const (
	readSize  = 64 << 10 // about the most that Recv returns at once
	farewells = 3        // the end is told so often, each may be lost
)

// Stream is one end of the connection.
type Stream struct {
	link     Link
	mu       sync.Mutex
	engine   *engine
	wake     chan struct{}
	readable chan struct{}
	writable chan struct{}
	sending  chan struct{}
	reading  chan struct{}
	cancel   context.CancelFunc
	done     chan struct{}
	err      error
}

func New(ctx context.Context, link Link, config Config) (*Stream, error) {
	if link == nil || !config.valid() || link.Lanes() < 1 || link.Lanes() > maxLanes {
		return nil, reliablestream.ErrProtocol
	}
	var name [4]byte
	for binary.BigEndian.Uint32(name[:]) == 0 {
		if _, err := rand.Read(name[:]); err != nil {
			return nil, err
		}
	}
	ctx, cancel := context.WithCancel(ctx)
	signal := func() chan struct{} { return make(chan struct{}, 1) }
	stream := &Stream{link: link, engine: newEngine(config, link.Lanes(), binary.BigEndian.Uint32(name[:]), time.Now()),
		wake: signal(), readable: signal(), writable: signal(), sending: signal(), reading: signal(), cancel: cancel, done: make(chan struct{})}
	failed := make(chan error, 2)
	var workers sync.WaitGroup
	workers.Add(2)
	go func() {
		defer workers.Done()
		failed <- stream.receive(ctx)
	}()
	go func() {
		defer workers.Done()
		failed <- stream.transmit(ctx)
	}()
	go stream.finish(ctx, failed, &workers)
	return stream, nil
}

func (stream *Stream) finish(ctx context.Context, failed <-chan error, workers *sync.WaitGroup) {
	failure := <-failed
	stream.mu.Lock()
	terminal := "carrier_closed"
	switch cause := stream.engine.err; {
	case cause != nil:
		failure = cause
		if terminal = "recovery_exhausted"; errors.Is(cause, reliablestream.ErrProtocol) {
			terminal = "protocol_violation"
		} else if errors.Is(cause, reliablestream.ErrReset) {
			terminal = "remote_reset"
		}
	case ctx.Err() != nil:
		failure, terminal = ctx.Err(), "cancelled"
	}
	stream.engine.fail(failure)
	stream.engine.stats.Terminal = terminal
	known := stream.engine.remote != 0 && terminal != "remote_reset"
	if known {
		stream.engine.stats.Resets++
	}
	lost := stream.engine.lost
	stream.mu.Unlock()
	if lost.Reason != "" {
		sessiontrace.From(ctx).Record(lost)
	}
	stream.cancel()
	// The writer has to end before its buffer is used for the last words. A
	// carrier that does not let it go is closed first.
	ended := make(chan struct{})
	go func() {
		workers.Wait()
		close(ended)
	}()
	select {
	case <-ended:
		for count := 0; known && count < farewells; count++ {
			if stream.link.Send(count%len(stream.engine.lanes), stream.engine.farewell(), false) != nil {
				break
			}
			time.Sleep(20 * time.Millisecond)
		}
		stream.link.Close()
	case <-time.After(200 * time.Millisecond):
		stream.link.Close()
		<-ended
	}
	stream.err = failure
	close(stream.done)
}

func signal(channel chan struct{}) {
	select {
	case channel <- struct{}{}:
	default:
	}
}

// news tells those who wait what has changed. The caller holds the lock.
func (stream *Stream) news() {
	if len(stream.engine.ready) > 0 {
		signal(stream.readable)
	}
	if stream.engine.writable() {
		signal(stream.writable)
	}
}

func (stream *Stream) receive(ctx context.Context) error {
	for {
		packet, err := stream.link.Recv(ctx)
		if err != nil {
			return err
		}
		stream.mu.Lock()
		stream.engine.input(packet, time.Now())
		stream.news()
		stream.mu.Unlock()
		signal(stream.wake)
	}
}

func (stream *Stream) transmit(ctx context.Context) error {
	timer := time.NewTimer(time.Hour)
	defer timer.Stop()
	for {
		stream.mu.Lock()
		lane, packet, more, ok := stream.engine.poll(time.Now())
		failure, at := stream.engine.err, time.Time{}
		if !ok && failure == nil {
			at = stream.engine.deadline()
		}
		stream.news()
		stream.mu.Unlock()
		switch {
		case failure != nil:
			return failure
		case ok:
			if err := stream.link.Send(lane, packet, more); err != nil {
				return err
			}
			if ctx.Err() != nil {
				return ctx.Err()
			}
			continue
		}
		timer.Reset(time.Until(at))
		select {
		case <-ctx.Done():
			return ctx.Err()
		case <-stream.wake:
		case <-timer.C:
		}
	}
}

func (stream *Stream) failure() error {
	<-stream.done
	return stream.err
}

// wait lets one caller at a time pass.
func (stream *Stream) wait(ctx context.Context, channel chan struct{}, send bool) error {
	arrived, free := (<-chan struct{})(channel), (chan<- struct{})(nil)
	if send {
		arrived, free = nil, channel
	}
	select {
	case <-arrived:
		return nil
	case free <- struct{}{}:
		return nil
	case <-ctx.Done():
		stream.cancel()
		return ctx.Err()
	case <-stream.done:
		return stream.failure()
	}
}

// Meet returns when the peer has been heard. Nothing has been said to it by
// then but that this end is there. Like every other call it ends the stream if
// its context is over first.
func (stream *Stream) Meet(ctx context.Context) error {
	for {
		stream.mu.Lock()
		met := stream.engine.remote != 0
		stream.mu.Unlock()
		if met {
			return nil
		}
		if err := stream.wait(ctx, stream.writable, false); err != nil {
			return err
		}
	}
}

// SendContext returns when the stream has taken all the data, which is before
// the peer has it.
func (stream *Stream) SendContext(ctx context.Context, data []byte) error {
	if err := stream.wait(ctx, stream.sending, true); err != nil {
		return err
	}
	defer func() { <-stream.sending }()
	if len(data) == 0 || len(data) > 65536 {
		return reliablestream.ErrProtocol
	}
	for {
		stream.mu.Lock()
		if stream.engine.err == nil && stream.engine.writable() {
			size := min(len(data), stream.engine.queueLimit()-len(stream.engine.unsent))
			stream.engine.write(data[:size])
			data = data[size:]
		}
		stream.mu.Unlock()
		signal(stream.wake)
		if len(data) == 0 {
			return nil
		}
		if err := stream.wait(ctx, stream.writable, false); err != nil {
			return err
		}
	}
}

// Recv returns the next bytes of the stream.
func (stream *Stream) Recv(ctx context.Context) ([]byte, error) {
	if err := stream.wait(ctx, stream.reading, true); err != nil {
		return nil, err
	}
	defer func() { <-stream.reading }()
	for {
		stream.mu.Lock()
		due := stream.engine.ackAt
		data := stream.engine.read(time.Now())
		changed := stream.engine.ackAt != due
		stream.mu.Unlock()
		if changed {
			signal(stream.wake)
		}
		if data != nil {
			return data, nil
		}
		if err := stream.wait(ctx, stream.readable, false); err != nil {
			return nil, err
		}
	}
}

// Close ends the stream at once. What has not arrived yet is lost.
func (stream *Stream) Close() error {
	stream.cancel()
	<-stream.done
	return nil
}

// Lane tells what has been found out about one lane.
type Lane struct {
	Speed   int           // bytes a second that it is known to carry
	Ceiling int           // bytes a second that it never exceeds
	State   string        // what it does about its speed now, see the controller
	Trip    time.Duration // the shortest round trip lately
	Usual   float64       // the share of packets it loses at any speed
	Packets uint64
	Lost    uint64
}

func (stream *Stream) Lanes() []Lane {
	stream.mu.Lock()
	defer stream.mu.Unlock()
	lanes := make([]Lane, 0, len(stream.engine.lanes))
	for _, lane := range stream.engine.lanes {
		lanes = append(lanes, Lane{Speed: int(lane.control.rate), Ceiling: int(lane.control.ceiling), State: lane.control.state(), Trip: lane.control.trip(),
			Usual: lane.control.base(), Packets: lane.packets, Lost: lane.losses})
	}
	return lanes
}

// Stats counts packets where reliablestream counts blocks.
func (stream *Stream) Stats() reliablestream.Stats {
	stream.mu.Lock()
	defer stream.mu.Unlock()
	engine := stream.engine
	stats := engine.stats
	stats.Limits.LocalSend, stats.Limits.LocalReceive = engine.config.Window, engine.config.Window
	stats.Limits.PeerReceive = int(engine.limit - min(engine.limit, engine.base))
	stats.Limits.EffectiveSend = min(engine.config.Window, stats.Limits.PeerReceive)
	for _, lane := range engine.lanes {
		stats.FlightLimit += lane.control.room()
		stats.Paths = append(stats.Paths, reliablestream.Path{Speed: int(lane.control.rate) * 8 / 1000, Trip: int(lane.control.trip() / time.Millisecond),
			Lost: int(lane.losses * 1000 / max(1, lane.packets))})
	}
	stats.SendDepth, stats.ReorderDepth = len(engine.segments), len(engine.waiting)
	stats.Flow = engine.flow()
	return stats
}
