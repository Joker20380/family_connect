package tcpforward

import (
	"bytes"
	"context"
	"encoding/json"
	"io"
	"sync"
	"time"

	"github.com/Joker20380/family_connect/carrier/familysession"
)

type MuxStream struct {
	life             MuxLifeStream
	mux              *Mux
	id               uint32
	ctx              context.Context
	cancel           context.CancelFunc
	stop             func() bool
	writeMu          sync.Mutex
	opened           bool
	lease            bool
	localFIN         bool
	remoteFIN        bool
	closeRequested   bool
	closing          bool
	terminal         error
	receive          []byte // a ring that grows with what waits in it
	head             int
	used             int
	window           int // what may be on its way and in the ring together
	receiveCredit    int
	sendCredit       int
	creditPending    int
	blocked          bool      // the peer knows that we wait for credit
	wanted           time.Time // when the peer has said so
	send             []muxFrame
	queuedAt         time.Time
	sent             uint64
	received         uint64
	localFINCount    uint64
	remoteFINCount   uint64
	sendHighWater    int
	receiveHighWater int
}

type MuxStreamStats struct {
	ID               uint32
	State            string
	Sent             uint64
	Received         uint64
	LocalFIN         uint64
	RemoteFIN        uint64
	ReceiveBuffered  int
	SendCredit       int
	SendHighWater    int
	ReceiveHighWater int
}

func (mux *Mux) makeStreamLocked(id uint32) *MuxStream {
	ctx, cancel := context.WithCancel(mux.ctx)
	window := max(mux.window, MuxWindow)
	stream := &MuxStream{mux: mux, id: id, ctx: ctx, cancel: cancel, window: window, receiveCredit: window, sendCredit: window, queuedAt: time.Now()}
	mux.streams[id] = stream
	if mux.wide {
		mux.widenLocked(stream, wideStart, wideSpare)
	}
	mux.lifeLocked("create", id, 0, "new")
	mux.order = append(mux.order, id)
	mux.stats.Opened++
	return stream
}

const (
	wideStart  = 256 << 10 // what a stream begins with while there is plenty of memory
	wideMemory = 8 << 20   // for what waits in all streams together
	wideSpare  = 2 << 20   // of it for streams that turn out to need more

	// promptReader is how soon a reader has to make room for its window to
	// grow. It is less than a round trip through a room.
	promptReader = 100 * time.Millisecond
)

// widest is the largest window that a stream can get.
func (mux *Mux) widest() int {
	if mux.wide {
		return familysession.MuxWideWindow
	}
	return max(mux.window, MuxWindow)
}

// widenLocked raises the window of a stream as far as the memory allows. Every
// stream that may still be opened keeps its share.
func (mux *Mux) widenLocked(stream *MuxStream, window, spare int) {
	free := wideMemory - spare - max(0, MuxMaxStreams-len(mux.streams))*MuxWindow
	for _, other := range mux.streams {
		free -= other.window
	}
	if more := min(min(window, familysession.MuxWideWindow)-stream.window, free); more > 0 {
		stream.window += more
		stream.receiveCredit += more
		stream.creditPending += more
		mux.stats.Window = max(mux.stats.Window, stream.window)
	}
}

// growLocked widens the window when the peer waits for credit although the
// reader keeps up. A slow reader would only leave more in it.
func (stream *MuxStream) growLocked() {
	if stream.wanted.IsZero() || stream.used > stream.window/2 {
		return
	}
	if time.Since(stream.wanted) <= promptReader {
		stream.mux.widenLocked(stream, 4*stream.window, 0)
	}
	stream.wanted = time.Time{}
}

func (mux *Mux) OpenTCP(ctx context.Context, request OpenRequest) (*MuxStream, error) {
	if err := validate(request); err != nil {
		return nil, err
	}
	deadline := time.NewTimer(40 * time.Second)
	defer deadline.Stop()
	mux.mu.Lock()
	if mux.server || mux.ctx.Err() != nil || ctx.Err() != nil {
		mux.mu.Unlock()
		return nil, ErrReset
	}
	lease := leaseRequest(request)
	if err := mux.admitLocked(ctx, lease, deadline.C); err != nil {
		mux.mu.Unlock()
		return nil, err
	}
	if mux.nextID > muxMaxID {
		mux.mu.Unlock()
		return nil, ErrIDExhausted
	}
	stream := mux.makeStreamLocked(mux.nextID)
	stream.lease = lease
	mux.nextID += 2
	payload, _ := json.Marshal(request)
	mux.controlLocked(muxFrame{openFrame, stream.id, payload})
	stream.stop = context.AfterFunc(ctx, func() { stream.Reset() })
	mux.measureLocked()
	mux.signalLocked()
	for !stream.opened && stream.terminal == nil && mux.ctx.Err() == nil {
		changed := mux.changed
		mux.mu.Unlock()
		select {
		case <-changed:
		case <-ctx.Done():
			stream.Reset()
		case <-mux.ctx.Done():
		case <-deadline.C:
			stream.Reset()
		}
		mux.mu.Lock()
	}
	err := stream.terminal
	if err == nil && mux.ctx.Err() != nil {
		err = ErrReset
	}
	mux.mu.Unlock()
	if err != nil {
		return nil, err
	}
	return stream, nil
}

func (stream *MuxStream) Stats() MuxStreamStats {
	stream.mux.mu.Lock()
	defer stream.mux.mu.Unlock()
	state := "opening"
	switch {
	case stream.terminal == io.EOF:
		state = "closed"
	case stream.terminal == ErrReset:
		state = "reset"
	case stream.terminal != nil:
		state = "failed"
	case stream.localFIN && stream.remoteFIN:
		state = "both-half-closed"
	case stream.localFIN:
		state = "local-half-closed"
	case stream.remoteFIN:
		state = "remote-half-closed"
	case stream.opened:
		state = "open"
	}
	return MuxStreamStats{stream.id, state, stream.sent, stream.received, stream.localFINCount, stream.remoteFINCount, stream.used, stream.sendCredit, stream.sendHighWater, stream.receiveHighWater}
}

func (stream *MuxStream) finishLocked(err error) {
	if stream.terminal != nil {
		return
	}
	stream.mux.lifeLocked("finish", stream.id, 0, lifeReason(err))
	stream.terminal = err
	stream.cancel()
	if stream.stop != nil {
		stream.stop()
	}
	stream.receive, stream.send = nil, nil
	stream.used, stream.window, stream.creditPending = 0, 0, 0
}

// storeLocked keeps what has arrived until it is read. The credit has made
// sure that it fits into the window.
func (stream *MuxStream) storeLocked(data []byte) {
	if need := stream.used + len(data); need > len(stream.receive) {
		size := max(len(stream.receive), 4<<10)
		for size < need {
			size *= 2
		}
		ring := make([]byte, min(size, stream.window))
		if stream.used > 0 {
			count := copy(ring[:stream.used], stream.receive[stream.head:])
			copy(ring[count:stream.used], stream.receive)
		}
		stream.receive, stream.head = ring, 0
	}
	tail := (stream.head + stream.used) % len(stream.receive)
	count := copy(stream.receive[tail:], data)
	copy(stream.receive, data[count:])
	stream.used += len(data)
}

func (stream *MuxStream) resetLocked(err error) {
	if stream.terminal != nil {
		return
	}
	stream.life.LocalAbort = true
	stream.finishLocked(err)
	stream.send = []muxFrame{{resetFrame, stream.id, nil}}
	stream.mux.lifeLocked("enqueue", stream.id, resetFrame, "control")
	stream.mux.stats.Resets++
	stream.mux.signalLocked()
}

func (stream *MuxStream) Read(buffer []byte) (int, error) {
	if len(buffer) == 0 {
		return 0, nil
	}
	mux := stream.mux
	mux.mu.Lock()
	defer mux.mu.Unlock()
	for {
		if stream.terminal != nil {
			return 0, stream.terminal
		}
		if mux.ctx.Err() != nil {
			return 0, ErrReset
		}
		if stream.used > 0 {
			count := min(len(buffer), stream.used)
			first := min(count, len(stream.receive)-stream.head)
			copy(buffer, stream.receive[stream.head:stream.head+first])
			copy(buffer[first:count], stream.receive[:count-first])
			stream.head = (stream.head + count) % len(stream.receive)
			stream.used -= count
			if stream.used == 0 && len(stream.receive) > MuxWindow {
				stream.receive, stream.head = nil, 0
			}
			stream.receiveCredit += count
			stream.creditPending += count
			stream.growLocked()
			mux.signalLocked()
			return count, nil
		}
		if stream.remoteFIN {
			return 0, io.EOF
		}
		changed := mux.changed
		mux.mu.Unlock()
		select {
		case <-changed:
		case <-mux.ctx.Done():
		}
		mux.mu.Lock()
	}
}

// frameSize is the largest DATA payload. With batching it is what fits one
// Family TLS record and therefore one ReliableStream block.
func (mux *Mux) frameSize() int {
	if mux.batchSend != nil {
		return min(MaxData, familysession.MaxBatchPlaintext-familysession.BatchMessageHeaderSize-headerSize)
	}
	return MaxData
}

// ReadFrom writes everything source yields. It reads one frame at a time, so a
// source that keeps up fills every DATA frame instead of leaving the last bytes
// of each read to a frame of their own.
func (stream *MuxStream) ReadFrom(source io.Reader) (int64, error) {
	buffer := make([]byte, stream.mux.frameSize())
	var total int64
	for {
		count, err := source.Read(buffer)
		if count > 0 {
			written, failure := stream.Write(buffer[:count])
			total += int64(written)
			if failure != nil {
				return total, failure
			}
		}
		if err == io.EOF {
			return total, nil
		}
		if err != nil {
			return total, err
		}
	}
}

func (stream *MuxStream) Write(payload []byte) (int, error) {
	stream.writeMu.Lock()
	defer stream.writeMu.Unlock()
	mux := stream.mux
	mux.mu.Lock()
	defer mux.mu.Unlock()
	total := 0
	for len(payload) > 0 {
		if stream.terminal != nil {
			return total, stream.terminal
		}
		if stream.localFIN || mux.ctx.Err() != nil {
			return total, io.ErrClosedPipe
		}
		// A DATA frame carries a whole frame or all that is left to write, never
		// what the remaining credit happens to allow. The peer returns credit in
		// the sizes its reader drains, and frames cut to those returns stay that
		// small for the rest of a transfer while each still takes a whole
		// ReliableStream slot. Credit for everything the peer reads comes back,
		// so this wait ends whenever the peer reads.
		count := min(len(payload), mux.frameSize())
		if stream.opened && len(stream.send) == 0 && stream.sendCredit >= count {
			stream.sendCredit -= count
			stream.sendHighWater = max(stream.sendHighWater, count)
			stream.send = append(stream.send, muxFrame{dataFrame, stream.id, bytes.Clone(payload[:count])})
			stream.queuedAt = time.Now()
			mux.lifeLocked("enqueue", stream.id, dataFrame, "data")
			stream.sent += uint64(count)
			mux.stats.SentBytes += uint64(count)
			mux.stats.SendHighWater = max(mux.stats.SendHighWater, count)
			total += count
			payload = payload[count:]
			mux.measureLocked()
			mux.signalLocked()
			continue
		}
		if mux.wide && stream.opened && len(stream.send) == 0 && !stream.blocked {
			stream.blocked = true
			stream.send = append(stream.send, muxFrame{muxBlocked, stream.id, nil})
			mux.lifeLocked("enqueue", stream.id, muxBlocked, "control")
			mux.signalLocked()
		}
		mux.stats.FlowStalls++
		changed := mux.changed
		mux.mu.Unlock()
		select {
		case <-changed:
		case <-mux.ctx.Done():
		}
		mux.mu.Lock()
	}
	return total, nil
}

func (stream *MuxStream) CloseWrite() error {
	stream.writeMu.Lock()
	defer stream.writeMu.Unlock()
	mux := stream.mux
	mux.mu.Lock()
	defer mux.mu.Unlock()
	if stream.terminal != nil {
		return stream.terminal
	}
	if stream.localFIN {
		return nil
	}
	if !stream.opened {
		return ErrProtocol
	}
	stream.localFIN = true
	stream.localFINCount++
	stream.send = append(stream.send, muxFrame{finFrame, stream.id, nil})
	mux.lifeLocked("enqueue", stream.id, finFrame, "control")
	mux.signalLocked()
	return nil
}

func (stream *MuxStream) Reset() error {
	stream.mux.mu.Lock()
	defer stream.mux.mu.Unlock()
	stream.resetLocked(ErrReset)
	return nil
}

func (stream *MuxStream) Close() error {
	mux := stream.mux
	mux.mu.Lock()
	defer mux.mu.Unlock()
	if stream.terminal != nil {
		return nil
	}
	if stream.localFIN && stream.remoteFIN && stream.used == 0 {
		if mux.server && stream.lease {
			timer := time.NewTimer(10 * time.Second)
			defer timer.Stop()
			for stream.terminal == nil && !stream.closeRequested && mux.ctx.Err() == nil {
				changed := mux.changed
				mux.mu.Unlock()
				select {
				case <-changed:
				case <-mux.ctx.Done():
				case <-timer.C:
					stream.Reset()
				}
				mux.mu.Lock()
			}
			if stream.terminal == nil && mux.ctx.Err() == nil {
				stream.finishLocked(io.EOF)
				stream.send = []muxFrame{{closeFrame, stream.id, nil}}
				mux.signalLocked()
			}
			if stream.terminal != io.EOF {
				return ErrReset
			}
			return nil
		}
		if !stream.closing {
			stream.closing = true
			stream.send = append(stream.send, muxFrame{closeFrame, stream.id, nil})
			mux.lifeLocked("enqueue", stream.id, closeFrame, "control")
		}
		mux.signalLocked()
		timer := time.NewTimer(10 * time.Second)
		defer timer.Stop()
		for stream.terminal == nil && mux.ctx.Err() == nil {
			changed := mux.changed
			mux.mu.Unlock()
			select {
			case <-changed:
			case <-mux.ctx.Done():
			case <-timer.C:
				stream.Reset()
			}
			mux.mu.Lock()
		}
		if stream.terminal != io.EOF {
			return ErrReset
		}
	} else {
		stream.resetLocked(ErrReset)
	}
	return nil
}
