package mtslinktest

import (
	"io"
	"math/rand/v2"
	"net"
	"net/netip"
	"sync"
	"time"
)

// Network is what lies between a guest and the media server, the same in both
// directions. Without a speed it has no limit.
type Network struct {
	Loss  float64 // share of the media sent over UDP that never arrives
	Delay time.Duration
	Speed int           // bytes a second
	Queue time.Duration // how long it holds what is faster than that
	Dark  bool          // UDP does not pass at all
}

// line is one direction of the way of one guest.
type line struct {
	network Network
	mu      sync.Mutex
	busy    time.Time // until then the last bytes are on their way out
	waiting chan arrival
}

type arrival struct {
	at   time.Time
	data []byte
}

func newLine(network Network, done <-chan struct{}, deliver func([]byte)) *line {
	line := &line{network: network, waiting: make(chan arrival, 1<<14)}
	go func() {
		for {
			select {
			case <-done:
				return
			case next := <-line.waiting:
				if wait := time.Until(next.at); wait > 0 {
					time.Sleep(wait)
				}
				deliver(next.data)
			}
		}
	}()
	return line
}

// room is the time until the queue has room for more.
func (line *line) room() time.Duration {
	line.mu.Lock()
	defer line.mu.Unlock()
	return time.Until(line.busy.Add(-line.network.Queue))
}

func (line *line) send(data []byte) {
	line.mu.Lock()
	if now := time.Now(); line.busy.Before(now) {
		line.busy = now
	}
	if line.network.Speed > 0 {
		line.busy = line.busy.Add(time.Duration(len(data)) * time.Second / time.Duration(line.network.Speed))
	}
	at := line.busy.Add(line.network.Delay)
	line.mu.Unlock()
	select {
	case line.waiting <- arrival{at, append([]byte(nil), data...)}:
	default:
	}
}

// datagrams is a UDP socket behind the network.
type datagrams struct {
	net.PacketConn
	network  Network
	incoming chan datagram
	done     chan struct{}
	once     sync.Once
	mu       sync.Mutex
	lines    map[netip.AddrPort][2]*line
}

type datagram struct {
	data []byte
	from net.Addr
}

func newDatagrams(socket net.PacketConn, network Network) *datagrams {
	value := &datagrams{PacketConn: socket, network: network, incoming: make(chan datagram, 1<<12), done: make(chan struct{}), lines: map[netip.AddrPort][2]*line{}}
	go func() {
		buffer := make([]byte, 2048)
		for {
			count, from, err := socket.ReadFrom(buffer)
			if err != nil {
				return
			}
			value.pass(0, buffer[:count], from)
		}
	}()
	return value
}

func (socket *datagrams) pass(direction int, data []byte, guest net.Addr) {
	media := data[0]&0xc0 == 0x80
	// A server that ends a connection says so in one datagram, an alert of DTLS.
	// It may be lost, and one that has crashed says nothing. So none arrives.
	farewell := direction == 1 && data[0] == 21
	if socket.network.Dark || farewell || media && rand.Float64() < socket.network.Loss {
		return
	}
	key := guest.(*net.UDPAddr).AddrPort()
	socket.mu.Lock()
	lines, known := socket.lines[key]
	if !known {
		lines[0] = newLine(socket.network, socket.done, func(data []byte) {
			select {
			case socket.incoming <- datagram{data, guest}:
			case <-socket.done:
			}
		})
		lines[1] = newLine(socket.network, socket.done, func(data []byte) { _, _ = socket.PacketConn.WriteTo(data, guest) })
		socket.lines[key] = lines
	}
	socket.mu.Unlock()
	if lines[direction].room() <= 0 {
		lines[direction].send(data)
	}
}

func (socket *datagrams) ReadFrom(buffer []byte) (int, net.Addr, error) {
	select {
	case next := <-socket.incoming:
		return copy(buffer, next.data), next.from, nil
	case <-socket.done:
		return 0, nil, net.ErrClosed
	}
}

func (socket *datagrams) WriteTo(data []byte, to net.Addr) (int, error) {
	socket.pass(1, data, to)
	return len(data), nil
}

func (socket *datagrams) Close() error {
	socket.once.Do(func() { close(socket.done) })
	return socket.PacketConn.Close()
}

// connections accepts TCP connections through the network.
type connections struct {
	net.Listener
	network Network
}

func (listener connections) Accept() (net.Conn, error) {
	connection, err := listener.Listener.Accept()
	if err != nil {
		return nil, err
	}
	_ = connection.(*net.TCPConn).SetReadBuffer(16 << 10) // What the network holds is in the line.
	reader, writer := io.Pipe()
	value := &slowed{Conn: connection, reader: reader, done: make(chan struct{})}
	incoming := newLine(listener.network, value.done, func(data []byte) { _, _ = writer.Write(data) })
	value.outgoing = newLine(listener.network, value.done, func(data []byte) { _, _ = connection.Write(data) })
	go func() {
		buffer := make([]byte, 4096)
		for {
			count, err := connection.Read(buffer)
			if err != nil {
				writer.CloseWithError(err)
				return
			}
			time.Sleep(incoming.room())
			incoming.send(buffer[:count])
		}
	}()
	return value, nil
}

type slowed struct {
	net.Conn
	reader   *io.PipeReader
	outgoing *line
	done     chan struct{}
	once     sync.Once
}

func (connection *slowed) Read(buffer []byte) (int, error) { return connection.reader.Read(buffer) }

func (connection *slowed) Write(data []byte) (int, error) {
	time.Sleep(connection.outgoing.room())
	connection.outgoing.send(data)
	return len(data), nil
}

func (connection *slowed) Close() error {
	connection.once.Do(func() { close(connection.done) })
	connection.reader.Close()
	return connection.Conn.Close()
}
