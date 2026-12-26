package meeting

import (
	"context"
	"slices"
	"sync"
	"sync/atomic"
	"time"

	"github.com/Joker20380/family_connect/carrier/familysession"
	"github.com/Joker20380/family_connect/carrier/packetstream"
	"github.com/Joker20380/family_connect/carrier/roombroker"
)

const (
	// orderTime is how soon a changed order of the operator is noticed.
	orderTime = 30 * time.Second
	// hostEntry bounds one attempt of a gateway to enter a meeting.
	hostEntry = 45 * time.Second
	// hostIdle is how long a gateway without devices relies on a connection of
	// which it cannot tell whether it still works.
	hostIdle = 30 * time.Minute
	// introductions is how many devices may tell at once in one meeting who they
	// are.
	introductions = 4
	// outTime is how long a gateway may be out of a meeting before it sends its
	// devices elsewhere.
	outTime = time.Minute
	// homeTime is how long a device counts as one of its meeting since it was
	// here the last time. A session lasts for a few hours at most.
	homeTime = 24 * time.Hour
)

// HostConfig is what a gateway needs to receive devices in meetings.
type HostConfig struct {
	// Order is what the operator wants at the moment, or nothing.
	Order func() (*roombroker.MeetingOrder, error)
	Join  Join
	// Gateway serves the sessions. Its Connect is not used.
	Gateway roombroker.PacketGateway
	// Introduce asks a device who it is and has the broker open its session in
	// the place that the context tells. It returns when that is done.
	Introduce func(ctx context.Context, endpoint familysession.PacketEndpoint)
	Event     func(string)
	// Trouble hears why the gateway does not get into a meeting.
	Trouble func(error)
}

// Host is a gateway in its standing meetings.
type Host struct {
	config HostConfig
	order  atomic.Pointer[roombroker.MeetingOrder]
	sound  bool // the last order made sense

	mu    sync.Mutex
	out   map[string]time.Time // meetings that the gateway does not get into, and since when
	homes map[[32]byte]home    // of the devices, by their keys
}

// home is the meeting where a device shall look for the gateway first.
type home struct {
	link string
	at   time.Time // when the device was here
}

// NewHost reads the order. Nothing happens before Run.
func NewHost(config HostConfig) *Host {
	host := &Host{config: config, sound: true, out: map[string]time.Time{}, homes: map[[32]byte]home{}}
	host.look()
	return host
}

// Meetings is what a device may know of them. It starts with a home for the
// device, which it shares with as few others as possible: the guests of a
// meeting divide its speed, and each receives what is meant for the others.
// Where the gateway does not get in itself comes last. If that is everywhere,
// the device shall begin with Telemost.
func (host *Host) Meetings(identity roombroker.Identity) *roombroker.Meetings {
	meetings := host.order.Load().For(identity)
	if meetings == nil {
		return nil
	}
	host.mu.Lock()
	defer host.mu.Unlock()
	now := time.Now()
	var open, closed []string
	for _, link := range meetings.Links {
		if since, out := host.out[link]; out && now.Sub(since) >= outTime {
			closed = append(closed, link)
		} else {
			open = append(open, link)
		}
	}
	if len(open) == 0 {
		meetings.First = false
		return meetings
	}
	devices := map[string]int{}
	for key, home := range host.homes {
		if now.Sub(home.at) >= homeTime {
			delete(host.homes, key)
		} else {
			devices[home.link]++
		}
	}
	chosen := host.homes[identity.PublicKey].link
	if !slices.Contains(open, chosen) {
		chosen = slices.MinFunc(open, func(one, other string) int { return devices[one] - devices[other] })
	}
	host.homes[identity.PublicKey] = home{chosen, now}
	first := slices.Index(open, chosen)
	meetings.Links = slices.Concat(open[first:], open[:first], closed)
	return meetings
}

// entered notes whether the gateway gets into the meeting.
func (host *Host) entered(link string, in bool) {
	host.mu.Lock()
	defer host.mu.Unlock()
	if in {
		delete(host.out, link)
	} else if _, out := host.out[link]; !out {
		host.out[link] = time.Now()
	}
}

// look reads the order. One that does not make sense changes nothing.
func (host *Host) look() {
	order, err := host.config.Order()
	if err == nil {
		host.order.Store(order)
	} else if host.sound {
		host.config.Event("meetings_order_rejected")
	}
	host.sound = err == nil
}

// Run follows the order until the end of the context. Then the gateway leaves
// all meetings, and the sessions there are over.
func (host *Host) Run(ctx context.Context) {
	var stands sync.WaitGroup
	defer stands.Wait()
	ctx, cancel := context.WithCancel(ctx)
	defer cancel()
	ticker := time.NewTicker(orderTime)
	defer ticker.Stop()
	for leave := map[string]context.CancelFunc{}; ; host.look() {
		var links []string
		if order := host.order.Load(); order != nil {
			links = order.Links
		}
		for link, end := range leave {
			if !slices.Contains(links, link) {
				end()
				delete(leave, link)
			}
		}
		for _, link := range links {
			if leave[link] != nil {
				continue
			}
			standing, end := context.WithCancel(ctx)
			leave[link] = end
			stands.Add(1)
			go func() {
				defer stands.Done()
				host.stand(standing, link)
			}()
		}
		select {
		case <-ctx.Done():
			return
		case <-ticker.C:
		}
	}
}

// stand gives the devices of one meeting their sessions.
func (host *Host) stand(ctx context.Context, link string) {
	var devices sync.WaitGroup
	defer devices.Wait()
	places := make(chan struct{}, introductions)
	board := newSwitchboard(func(line *line) bool {
		select {
		case places <- struct{}{}:
		default:
			return false
		}
		devices.Add(1)
		go func() {
			defer devices.Done()
			defer func() { <-places }()
			host.introduce(ctx, link, line)
		}()
		return true
	})
	defer host.entered(link, true) // A new order may name the meeting again.
	(&presence{board: board, link: link, join: host.config.Join, entry: hostEntry, idle: hostIdle,
		event: host.config.Event, trouble: func(err error) {
			host.entered(link, false)
			host.config.Trouble(err)
		}, entered: func() { host.entered(link, true) }}).keep(ctx, nil)
}

func (host *Host) introduce(ctx context.Context, link string, line *line) {
	defer line.Close()
	order := host.order.Load()
	if order == nil {
		return
	}
	stream, err := packetstream.New(ctx, line, roombroker.UsualPackets().Stream(MaxPacket))
	if err != nil {
		return
	}
	defer stream.Close()
	host.config.Introduce(roombroker.WithPlace(ctx, roombroker.Place{Transport: roombroker.MeetingTransport, Link: link,
		Packets: *order.Packets, Gateway: seats{host.config.Gateway, line.board, order, host.config.Event}}), stream)
}

// seats serves the sessions in one meeting.
type seats struct {
	gateway roombroker.PacketGateway
	board   *switchboard
	order   *roombroker.MeetingOrder
	event   func(string)
}

func (seats seats) Start(lifetime, ready context.Context, room roombroker.Room, setupID string, identity roombroker.Identity) (roombroker.Gateway, error) {
	if seats.order.For(identity) == nil {
		return nil, errFull
	}
	seats.gateway.Connect = func(context.Context, context.Context, roombroker.Room) (roombroker.GatewayCarrier, error) {
		line, err := seats.board.seat(setupID, seats.order.Devices)
		if err != nil {
			return nil, err
		}
		return line, nil
	}
	gateway, err := seats.gateway.Start(lifetime, ready, room, setupID, identity)
	if err == nil {
		seats.event("meeting_session")
	}
	return gateway, err
}
