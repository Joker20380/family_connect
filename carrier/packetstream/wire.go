package packetstream

import (
	"encoding/binary"
	"time"
)

// A packet is a header and then parts, the bytes of the stream last:
//
//	byte 0      1 for this format
//	bytes 1-4   the name of the receiver, 0 while the sender has not heard it
//	byte 5      the lane whose numbers follow
//	bytes 6-9   the number of the packet in its lane, 0 when it needs no answer
//
// A packet that is sent again is a new packet with a new number, so an
// acknowledgement always tells which of them arrived.
const (
	format     = 1
	headerSize = 10
	stateSize  = 1 + 8 + 8
	openSize   = 1 + 4 + 4
	dataSize   = 1 + 8

	maxLanes  = 4
	maxSpans  = 64 // runs of numbers a receiver remembers
	ackUnit   = 100 * time.Microsecond
	maxWindow = 64 << 20
)

const (
	openPart  byte = 1 + iota // the sender's name and the window it receives into
	ackPart                   // the numbers of one lane that have arrived
	statePart                 // how far the stream has arrived and how far it may go
	pingPart                  // asks for an acknowledgement
	resetPart                 // the session is over
	dataPart                  // bytes of the stream, to the end of the packet
)

// span is a run of numbers, both ends included.
type span struct{ first, last uint32 }

type ack struct {
	lane  int
	delay time.Duration // since the largest number arrived
	spans []span        // from the newest down
}

type packet struct {
	to       uint32
	lane     int
	number   uint32
	open     bool
	from     uint32
	window   uint32
	acks     []ack
	state    bool
	received uint64
	limit    uint64
	ping     bool
	reset    bool
	offset   uint64
	data     []byte
}

func appendHeader(raw []byte, to uint32, lane int, number uint32) []byte {
	raw = append(raw, format)
	raw = binary.BigEndian.AppendUint32(raw, to)
	raw = append(raw, byte(lane))
	return binary.BigEndian.AppendUint32(raw, number)
}

func appendOpen(raw []byte, from uint32, window int) []byte {
	raw = binary.BigEndian.AppendUint32(append(raw, openPart), from)
	return binary.BigEndian.AppendUint32(raw, uint32(window))
}

func appendState(raw []byte, received, limit uint64) []byte {
	raw = binary.BigEndian.AppendUint64(append(raw, statePart), received)
	return binary.BigEndian.AppendUint64(raw, limit)
}

// appendAck writes as many runs as fit below limit bytes, the newest first.
func appendAck(raw []byte, lane int, delay time.Duration, spans []span, limit int) []byte {
	if len(spans) == 0 || len(raw)+14 > limit {
		return raw
	}
	raw = append(raw, ackPart, byte(lane))
	raw = binary.BigEndian.AppendUint32(raw, spans[0].last)
	raw = binary.BigEndian.AppendUint16(raw, uint16(min(delay/ackUnit, 1<<16-1)))
	count := len(raw)
	raw = append(raw, 0)
	raw = binary.AppendUvarint(raw, uint64(spans[0].last-spans[0].first))
	for index := 1; index < len(spans) && len(raw)+10 <= limit; index++ {
		raw = binary.AppendUvarint(raw, uint64(spans[index-1].first-spans[index].last-2))
		raw = binary.AppendUvarint(raw, uint64(spans[index].last-spans[index].first))
		raw[count]++
	}
	return raw
}

func appendData(raw []byte, offset uint64, data []byte) []byte {
	raw = binary.BigEndian.AppendUint64(append(raw, dataPart), offset)
	return append(raw, data...)
}

// decode reads a packet that the veil has already found to be ours. The data
// still lies in raw.
func decode(raw []byte) (packet, bool) {
	var value packet
	if len(raw) <= headerSize || raw[0] != format || raw[5] >= maxLanes {
		return value, false
	}
	value.to, value.lane, value.number = binary.BigEndian.Uint32(raw[1:]), int(raw[5]), binary.BigEndian.Uint32(raw[6:])
	raw = raw[headerSize:]
	for len(raw) > 0 {
		part := raw[0]
		raw = raw[1:]
		switch part {
		case openPart:
			if len(raw) < openSize-1 {
				return value, false
			}
			value.open, value.from, value.window = true, binary.BigEndian.Uint32(raw), binary.BigEndian.Uint32(raw[4:])
			if value.from == 0 || value.window == 0 || value.window > maxWindow {
				return value, false
			}
			raw = raw[openSize-1:]
		case ackPart:
			var ok bool
			if raw, ok = value.decodeAck(raw); !ok {
				return value, false
			}
		case statePart:
			if len(raw) < stateSize-1 {
				return value, false
			}
			value.state, value.received, value.limit = true, binary.BigEndian.Uint64(raw), binary.BigEndian.Uint64(raw[8:])
			if value.limit < value.received || value.limit-value.received > maxWindow {
				return value, false
			}
			raw = raw[stateSize-1:]
		case pingPart:
			value.ping = true
		case resetPart:
			value.reset = true
		case dataPart:
			if len(raw) < dataSize {
				return value, false
			}
			value.offset, value.data = binary.BigEndian.Uint64(raw), raw[dataSize-1:]
			return value, value.offset <= 1<<62
		default:
			return value, false
		}
	}
	return value, true
}

// Calls reports whether a packet comes from an end that has not heard its peer
// yet. Where many meet, a new one can be told from the rest of an old one by it.
func Calls(raw []byte) bool {
	value, ok := decode(raw)
	return ok && value.open && value.to == 0
}

func (value *packet) decodeAck(raw []byte) ([]byte, bool) {
	if len(raw) < 9 || raw[0] >= maxLanes || len(value.acks) == maxLanes {
		return nil, false
	}
	result := ack{lane: int(raw[0]), delay: time.Duration(binary.BigEndian.Uint16(raw[5:])) * ackUnit}
	last, count := binary.BigEndian.Uint32(raw[1:]), int(raw[7])
	raw = raw[8:]
	if count >= maxSpans {
		return nil, false
	}
	result.spans = make([]span, 0, count+1)
	for index := 0; index <= count; index++ {
		if index > 0 {
			gap, size := binary.Uvarint(raw)
			previous := uint64(result.spans[index-1].first)
			if size <= 0 || gap+2 >= previous || gap > 1<<32 {
				return nil, false
			}
			last, raw = uint32(previous-gap-2), raw[size:]
		}
		run, size := binary.Uvarint(raw)
		if size <= 0 || run >= uint64(last) {
			return nil, false
		}
		raw = raw[size:]
		result.spans = append(result.spans, span{last - uint32(run), last})
	}
	value.acks = append(value.acks, result)
	return raw, true
}

// arrivals remembers the numbers of a lane that have arrived, newest first.
type arrivals struct {
	spans []span
	at    time.Time // when the largest arrived
}

// add reports whether the number is new. One below everything remembered
// counts as new: the data itself tells whether it has been here.
func (seen *arrivals) add(number uint32, now time.Time) bool {
	index := 0
	for index < len(seen.spans) && number < seen.spans[index].first {
		index++
	}
	if index < len(seen.spans) && number <= seen.spans[index].last {
		return false
	}
	if index == 0 {
		seen.at = now
	}
	above := index > 0 && seen.spans[index-1].first == number+1
	below := index < len(seen.spans) && seen.spans[index].last+1 == number
	switch {
	case above && below:
		seen.spans[index-1].first = seen.spans[index].first
		seen.spans = append(seen.spans[:index], seen.spans[index+1:]...)
	case above:
		seen.spans[index-1].first = number
	case below:
		seen.spans[index].last = number
	case len(seen.spans) == maxSpans && index == maxSpans:
		// Older than what an acknowledgement can tell.
	default:
		if len(seen.spans) == maxSpans {
			seen.spans = seen.spans[:maxSpans-1]
		}
		seen.spans = append(seen.spans, span{})
		copy(seen.spans[index+1:], seen.spans[index:])
		seen.spans[index] = span{number, number}
	}
	return true
}
