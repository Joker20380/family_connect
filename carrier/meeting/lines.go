// Package meeting lets a gateway and several of its devices share one standing
// meeting of a conference service. The gateway is a guest there all the time. A
// device comes when Telemost does not lead it to the gateway, and stays for as
// long as its session lasts, so nobody has to open a room for it.
//
// Every guest hears all others. So a packet begins with the name of the line
// between the gateway and one device that it belongs to, and the two directions
// are sealed with different secrets: a device hears nobody but the gateway. All
// devices know these secrets, but they do not have to trust each other: what
// belongs to a session is sealed once more, as only its two ends can.
//
// A line does not depend on the guests. Whoever loses the meeting comes back as
// another guest, and the sessions go on.
package meeting

import (
	"context"
	"crypto/rand"
	"crypto/sha256"
	"errors"
	"sync"
	"sync/atomic"
	"time"

	"github.com/Joker20380/family_connect/carrier/mtslink"
	"github.com/Joker20380/family_connect/carrier/packetstream"
	"github.com/Joker20380/family_connect/carrier/roombroker"
	"github.com/Joker20380/family_connect/carrier/telemost"
	"github.com/Joker20380/family_connect/carrier/veil"
)

const (
	// MaxPacket is the longest packet that the line of an introduction takes. A
	// session has veil.Overhead less.
	MaxPacket = mtslink.MaxPacket - nameSize

	nameSize = 4
	// lineQueue is how many packets wait for the reader of a line. A reader that
	// is further behind loses them like any other packet.
	lineQueue = 1024
	// quarantine is how long the name of a line that is over stays taken, so
	// that what was still on its way opens no new one.
	quarantine = time.Minute
	// lastWords is how long the lines may take to tell their other ends that
	// they are over. A packetstream needs less than a tenth of a second.
	lastWords = 300 * time.Millisecond
)

var (
	errOver  = errors.New("meeting: the line is over")
	errTaken = errors.New("meeting: the line is taken")
	errFull  = errors.New("meeting: enough devices have a session here")
	errSize  = errors.New("meeting: no packet for a line")
)

type name [nameSize]byte

// anyName is for a device that wants to be introduced.
func anyName() (chosen name) {
	rand.Read(chosen[:])
	return chosen
}

// sessionName is the line of a session.
func sessionName(setupID string) name {
	digest := sha256.Sum256([]byte("family-connect/meeting-line/v1\x00" + setupID))
	return name(digest[:nameSize])
}

// seal is what the two ends of a session have of their own, for what they say
// and for what they hear.
type seal struct{ own, others *veil.Veil }

func sessionSeal(setupID string, gateway bool) (*seal, error) {
	secret := veil.Secret("meeting-session", setupID)
	device, err := veil.New(secret, "device")
	if err != nil {
		return nil, err
	}
	server, err := veil.New(secret, "gateway")
	if err != nil {
		return nil, err
	}
	if gateway {
		return &seal{own: server, others: device}, nil
	}
	return &seal{own: device, others: server}, nil
}

// switchboard divides what one end says and hears in a meeting into lines.
type switchboard struct {
	// visit gets the line that a device has opened. It returns at once, and
	// reports false if there is no place for the device now. Devices have none.
	visit func(*line) bool

	guest atomic.Pointer[packetstream.Link] // nothing while it is away
	heard atomic.Int64                      // when a line got its last packet

	mu    sync.Mutex
	lines map[name]*line
	past  map[name]time.Time // when the line was over
	over  bool
}

func newSwitchboard(visit func(*line) bool) *switchboard {
	return &switchboard{visit: visit, lines: map[name]*line{}, past: map[name]time.Time{}}
}

// pass gives the lines what the guest hears, until it hears no more.
func (board *switchboard) pass(ctx context.Context, guest packetstream.Link) {
	for {
		packet, err := guest.Recv(ctx)
		if err != nil {
			return
		}
		if len(packet) <= nameSize {
			continue
		}
		if line := board.line(name(packet), packet[nameSize:]); line != nil {
			line.take(packet[nameSize:])
		}
	}
}

// line returns the one that a packet belongs to.
func (board *switchboard) line(called name, packet []byte) *line {
	board.mu.Lock()
	defer board.mu.Unlock()
	if line := board.lines[called]; line != nil {
		return line
	}
	if board.visit == nil || board.over || !packetstream.Calls(packet) {
		return nil
	}
	if over, known := board.past[called]; known && time.Since(over) < quarantine {
		return nil
	}
	line := newLine(board, called)
	if !board.visit(line) {
		return nil
	}
	board.lines[called] = line
	return line
}

// open begins a line under a name that the other end knows or learns from it.
func (board *switchboard) open(chosen name) (*line, error) {
	board.mu.Lock()
	defer board.mu.Unlock()
	return board.add(chosen)
}

// seat opens the line of a session, if fewer than limit have one here. Nobody
// but its two ends knows the setup id.
func (board *switchboard) seat(setupID string, limit int) (*line, error) {
	seal, err := sessionSeal(setupID, board.visit != nil)
	if err != nil {
		return nil, err
	}
	board.mu.Lock()
	defer board.mu.Unlock()
	for _, line := range board.lines {
		if line.seal != nil {
			limit--
		}
	}
	if limit <= 0 {
		return nil, errFull
	}
	line, err := board.add(sessionName(setupID))
	if err == nil {
		line.seal = seal
	}
	return line, err
}

// add is for a caller that holds the lock.
func (board *switchboard) add(chosen name) (*line, error) {
	if board.over {
		return nil, errOver
	}
	if board.lines[chosen] != nil {
		return nil, errTaken
	}
	line := newLine(board, chosen)
	board.lines[chosen] = line
	return line, nil
}

func (board *switchboard) empty() bool {
	board.mu.Lock()
	defer board.mu.Unlock()
	return len(board.lines) == 0
}

func (board *switchboard) forget(line *line) {
	board.mu.Lock()
	defer board.mu.Unlock()
	if board.lines[line.name] != line {
		return
	}
	delete(board.lines, line.name)
	now := time.Now()
	for name, over := range board.past {
		if now.Sub(over) >= quarantine {
			delete(board.past, name)
		}
	}
	board.past[line.name] = now
}

// close ends all lines and waits for their last words.
func (board *switchboard) close() {
	board.mu.Lock()
	board.over = true
	var open []*line
	for _, line := range board.lines {
		open = append(open, line)
	}
	board.mu.Unlock()
	for _, line := range open {
		line.end()
	}
	limit := time.After(lastWords)
	for _, line := range open {
		select {
		case <-line.closed:
		case <-limit:
			return
		}
	}
}

// line is one device and the gateway. It carries single packets, which may be
// lost, repeated or late.
type line struct {
	board   *switchboard
	name    name
	seal    *seal // of a session
	arrived chan []byte
	over    chan struct{} // nothing is heard any more
	closed  chan struct{} // and nothing is said
	ending  sync.Once
	closing sync.Once

	buffer         []byte
	sent, received atomic.Uint64
	heard          atomic.Int64 // when the last packet arrived
}

var _ roombroker.PacketLine = (*line)(nil)

func newLine(board *switchboard, chosen name) *line {
	return &line{board: board, name: chosen, arrived: make(chan []byte, lineQueue), over: make(chan struct{}), closed: make(chan struct{}),
		buffer: make([]byte, 0, nameSize+MaxPacket)}
}

func (line *line) take(packet []byte) {
	if line.seal != nil {
		var ours bool
		if packet, ours = line.seal.others.Open(packet[:0], packet); !ours {
			return
		}
	}
	now := time.Now().UnixNano()
	line.board.heard.Store(now)
	line.heard.Store(now)
	line.received.Add(uint64(len(packet)))
	select {
	case line.arrived <- packet:
	default:
	}
}

func (line *line) end() { line.ending.Do(func() { close(line.over) }) }

// Lanes is one: a guest has one video.
func (line *line) Lanes() int { return 1 }

func (line *line) MaxPacket() int {
	if line.seal != nil {
		return MaxPacket - veil.Overhead
	}
	return MaxPacket
}

// Send is for one caller at a time. While the guest is away the packet is lost.
func (line *line) Send(_ int, packet []byte, more bool) error {
	select {
	case <-line.closed:
		return errOver
	default:
	}
	if len(packet) == 0 || len(packet) > line.MaxPacket() {
		return errSize
	}
	if guest := line.board.guest.Load(); guest != nil {
		line.sent.Add(uint64(len(packet)))
		called := append(line.buffer[:0], line.name[:]...)
		if line.seal != nil {
			packet = line.seal.own.Seal(called, packet)
		} else {
			packet = append(called, packet...)
		}
		_ = (*guest).Send(0, packet, more)
	}
	return nil
}

// SendContext is there because every carrier has it. A line knows no messages.
func (line *line) SendContext(context.Context, []byte) error { return errSize }

func (line *line) Recv(ctx context.Context) ([]byte, error) {
	select {
	case <-line.over:
		return nil, errOver
	default:
	}
	select {
	case packet := <-line.arrived:
		return packet, nil
	case <-ctx.Done():
		return nil, ctx.Err()
	case <-line.over:
		return nil, errOver
	}
}

// Close ends the line. The meeting goes on.
func (line *line) Close() error {
	line.end()
	line.closing.Do(func() { close(line.closed) })
	line.board.forget(line)
	return nil
}

func (line *line) Stats() telemost.Stats {
	stats := telemost.Stats{BytesSent: line.sent.Load(), BytesReceived: line.received.Load(), ReceiveQueueDepth: len(line.arrived)}
	if heard := line.heard.Load(); heard != 0 {
		stats.HeardAt = time.Unix(0, heard)
	}
	return stats
}
