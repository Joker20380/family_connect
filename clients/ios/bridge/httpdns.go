package bridge

import (
	"bytes"
	"context"
	"crypto/rand"
	"encoding/binary"
	"errors"
	"io"
	"net"
	"sync"
	"time"
)

// DNS of an HTTP session goes to a public resolver through the gateway, as VLESS
// UDP. The other clients let Xray open a stream for every question; here the
// questions of the whole device share one stream per resolver, because every stream
// is a TLS or QUIC connection of its own. Each question travels under a number of
// this channel and gets its own number back with the answer.

const dnsMessage = 4096

var errDNS = errors.New("DNS through the gateway failed")

type dnsQuestion struct {
	original [2]byte
	echo     []byte
	frame    []byte
	answer   chan []byte
}

// dnsChannel is the stream to one resolver. Its lock is never held while the stream
// is written or the session is asked for anything.
type dnsChannel struct {
	plane    *httpPlane
	resolver string

	mu      sync.Mutex
	stream  *httpStream
	opening bool
	pending map[uint16]*dnsQuestion
}

// questionOf returns the question section of a query with one question: what an
// answer must repeat. Nil when the query is not of that simple shape.
func questionOf(query []byte) []byte {
	if len(query) < 12 || binary.BigEndian.Uint16(query[4:6]) != 1 {
		return nil
	}
	end := 12
	for end < len(query) && query[end] != 0 {
		if query[end]&0xc0 != 0 {
			return nil
		}
		end += 1 + int(query[end])
	}
	end += 5
	if end > len(query) {
		return nil
	}
	return bytes.Clone(query[12:end])
}

// ask sends one question. The answer arrives on the returned channel; the channel
// is closed without a value when the stream to the resolver ended first.
func (channel *dnsChannel) ask(query []byte) (uint16, <-chan []byte) {
	question := &dnsQuestion{answer: make(chan []byte, 1), echo: questionOf(query)}
	copy(question.original[:], query[:2])
	frame := make([]byte, 2+len(query))
	binary.BigEndian.PutUint16(frame, uint16(len(query)))
	copy(frame[2:], query)
	channel.mu.Lock()
	var wire uint16
	for {
		var random [2]byte
		rand.Read(random[:])
		wire = binary.BigEndian.Uint16(random[:])
		if channel.pending[wire] == nil {
			break
		}
	}
	binary.BigEndian.PutUint16(frame[2:], wire)
	channel.pending[wire] = question
	stream := channel.stream
	if stream == nil {
		question.frame = frame
		if !channel.opening {
			channel.opening = true
			go channel.connect()
		}
	}
	channel.mu.Unlock()
	if stream != nil {
		if _, err := stream.Write(frame); err != nil {
			channel.drop(stream, false)
		}
	}
	return wire, question.answer
}

func (channel *dnsChannel) forget(wire uint16) {
	channel.mu.Lock()
	delete(channel.pending, wire)
	channel.mu.Unlock()
}

func (channel *dnsChannel) connect() {
	plane := channel.plane
	stream, err := plane.open(plane.ctx, vlessUDP, channel.resolver, 53, plane.timing.resolving)
	channel.mu.Lock()
	channel.opening = false
	if err != nil {
		channel.fail()
		channel.mu.Unlock()
		return
	}
	channel.stream = stream
	var waiting []byte
	for _, question := range channel.pending {
		waiting = append(waiting, question.frame...)
		question.frame = nil
	}
	channel.mu.Unlock()
	if len(waiting) != 0 {
		if _, err := stream.Write(waiting); err != nil {
			channel.drop(stream, false)
			return
		}
	}
	go channel.receive(stream)
}

// fail ends every waiting question. The caller holds the lock.
func (channel *dnsChannel) fail() {
	for wire, question := range channel.pending {
		close(question.answer)
		delete(channel.pending, wire)
	}
}

// drop ends the stream of the channel. The session hears what became of the stream
// before the questions that waited on it end.
func (channel *dnsChannel) drop(stream *httpStream, denied bool) {
	if denied {
		stream.flow.deny()
	}
	stream.Close()
	channel.mu.Lock()
	if channel.stream == stream {
		channel.stream = nil
		channel.fail()
	}
	channel.mu.Unlock()
}

func (channel *dnsChannel) receive(stream *httpStream) {
	var failure error
	// The gateway answered the request and then ended the stream without a single
	// byte while a question waited: that is how it treats a device it does not know.
	defer func() { channel.drop(stream, failure == io.EOF && !stream.over()) }()
	var size [2]byte
	message := make([]byte, dnsMessage)
	for {
		if _, failure = io.ReadFull(stream, size[:]); failure != nil {
			return
		}
		length := int(binary.BigEndian.Uint16(size[:]))
		if length > len(message) {
			if _, failure = io.CopyN(io.Discard, stream, int64(length)); failure != nil {
				return
			}
			continue
		}
		if _, failure = io.ReadFull(stream, message[:length]); failure != nil {
			return
		}
		if length >= 12 {
			channel.deliver(message[:length])
		}
	}
}

func (channel *dnsChannel) deliver(message []byte) {
	wire := binary.BigEndian.Uint16(message)
	channel.mu.Lock()
	question := channel.pending[wire]
	// An answer repeats its question. One that does not belongs to a question that
	// stopped waiting, whose number was given out again.
	if question == nil || (question.echo != nil && (len(message) < 12+len(question.echo) ||
		!bytes.Equal(message[12:12+len(question.echo)], question.echo))) {
		channel.mu.Unlock()
		return
	}
	delete(channel.pending, wire)
	channel.mu.Unlock()
	answer := bytes.Clone(message)
	copy(answer, question.original[:])
	question.answer <- answer
}

// QueryDNS answers one DNS question of the device. The second resolver is asked when
// the first one stays silent for a moment or its stream has just ended.
func (plane *httpPlane) QueryDNS(ctx context.Context, query []byte) ([]byte, error) {
	if len(query) < 12 || len(query) > dnsMessage {
		return nil, errDNS
	}
	var wires [2]uint16
	var answers [2]<-chan []byte
	asked := [2]bool{}
	ask := func(index int) {
		wires[index], answers[index] = plane.names[index].ask(query)
		asked[index] = true
	}
	defer func() {
		for index := range asked {
			if asked[index] {
				plane.names[index].forget(wires[index])
			}
		}
	}()
	ask(0)
	hedge := time.NewTimer(plane.timing.hedge)
	defer hedge.Stop()
	finished := func(index int, answer []byte, ok bool) ([]byte, bool) {
		if ok {
			return answer, true
		}
		answers[index] = nil
		// A gateway that has not answered a single stream will not answer the next one.
		if other := 1 - index; !asked[other] && plane.reached.Load() {
			ask(other)
		}
		return nil, answers[0] == nil && answers[1] == nil
	}
	for {
		select {
		case answer, ok := <-answers[0]:
			if answer, done := finished(0, answer, ok); done {
				if answer == nil {
					return nil, errDNS
				}
				return answer, nil
			}
		case answer, ok := <-answers[1]:
			if answer, done := finished(1, answer, ok); done {
				if answer == nil {
					return nil, errDNS
				}
				return answer, nil
			}
		case <-hedge.C:
			if !asked[1] {
				ask(1)
			}
		case <-ctx.Done():
			return nil, ctx.Err()
		case <-plane.ctx.Done():
			return nil, net.ErrClosed
		}
	}
}

// probe asks the resolver for the root name servers through the tunnel. An answer
// proves the whole path: transport, the gateway's acceptance of this device, its way
// out and the way back.
func (plane *httpPlane) probe(ctx context.Context) error {
	query := []byte{0, 0, 1, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 2, 0, 1}
	rand.Read(query[:2])
	timed, cancel := context.WithTimeout(ctx, plane.timing.probe)
	defer cancel()
	answer, err := plane.QueryDNS(timed, query)
	if err == nil && len(answer) >= 12 && answer[2]&0x80 != 0 {
		return nil
	}
	if ctx.Err() != nil {
		return ctx.Err()
	}
	switch verdict := plane.lastVerdict(); {
	case verdict.reason == UnderlayDenied:
		return ErrUnderlay
	case verdict.reason != 0:
		return failed(verdict.reason, verdict.detail)
	case plane.reached.Load():
		return failed(ReasonNoTraffic, "PROBE/NO_ANSWER")
	default:
		return failed(ReasonGatewayTimeout, "PROBE/NO_ANSWER")
	}
}
