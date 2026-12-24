// Package meetingtest stands for the conference service of a standing meeting in
// tests. Everybody there hears all others, and everything stays in the memory.
package meetingtest

import (
	"context"
	"errors"
	"sync"

	"github.com/Joker20380/family_connect/carrier/packetstream"
)

var (
	ErrShut = errors.New("the meeting lets nobody in")
	errOut  = errors.New("the guest is out of the meeting")
)

// Hall has a meeting behind every link.
type Hall struct {
	mu     sync.Mutex
	guests map[string]map[*guest]bool // by the link
	shut   map[string]bool
	visits map[string]int
}

func New() *Hall {
	return &Hall{guests: map[string]map[*guest]bool{}, shut: map[string]bool{}, visits: map[string]int{}}
}

// guest hears everybody of the other kind, as with the secrets of the two ends.
type guest struct {
	hall    *Hall
	link    string
	gateway bool
	deaf    bool // guarded by the hall
	arrived chan []byte
	out     chan struct{}
	once    sync.Once
}

// Door is how the gateway or a device enters.
func (hall *Hall) Door(gateway bool) func(context.Context, string) (packetstream.Link, error) {
	return func(ctx context.Context, link string) (packetstream.Link, error) {
		hall.mu.Lock()
		defer hall.mu.Unlock()
		if ctx.Err() != nil {
			return nil, ctx.Err()
		}
		if hall.shut[link] {
			return nil, ErrShut
		}
		entered := &guest{hall: hall, link: link, gateway: gateway, arrived: make(chan []byte, 1024), out: make(chan struct{})}
		if hall.guests[link] == nil {
			hall.guests[link] = map[*guest]bool{}
		}
		hall.guests[link][entered] = true
		if !gateway {
			hall.visits[link]++
		}
		return entered, nil
	}
}

// Shut keeps everybody out of a meeting who is not there yet, or lets them in
// again.
func (hall *Hall) Shut(link string, shut bool) {
	hall.mu.Lock()
	defer hall.mu.Unlock()
	hall.shut[link] = shut
}

// End throws everybody out, as the service does after a time. They may return.
func (hall *Hall) End(link string) {
	for _, guest := range hall.present(link) {
		guest.Close()
	}
}

// Deafen cuts all guests off without a word to them.
func (hall *Hall) Deafen(link string) { hall.deafen(link, func(*guest) bool { return true }) }

// DeafenDevices does that only to the devices.
func (hall *Hall) DeafenDevices(link string) {
	hall.deafen(link, func(guest *guest) bool { return !guest.gateway })
}

func (hall *Hall) deafen(link string, whom func(*guest) bool) {
	hall.mu.Lock()
	defer hall.mu.Unlock()
	for guest := range hall.guests[link] {
		if whom(guest) {
			guest.deaf = true
		}
	}
}

// Present counts who is there now.
func (hall *Hall) Present(link string) (gateways, devices int) {
	for _, guest := range hall.present(link) {
		if guest.gateway {
			gateways++
		} else {
			devices++
		}
	}
	return gateways, devices
}

// Visits counts how often a device has come.
func (hall *Hall) Visits(link string) int {
	hall.mu.Lock()
	defer hall.mu.Unlock()
	return hall.visits[link]
}

func (hall *Hall) present(link string) (guests []*guest) {
	hall.mu.Lock()
	defer hall.mu.Unlock()
	for guest := range hall.guests[link] {
		guests = append(guests, guest)
	}
	return guests
}

func (guest *guest) Lanes() int { return 1 }

func (guest *guest) Send(_ int, packet []byte, _ bool) error {
	select {
	case <-guest.out:
		return errOut
	default:
	}
	hall := guest.hall
	hall.mu.Lock()
	defer hall.mu.Unlock()
	for other := range hall.guests[guest.link] {
		if other.gateway == guest.gateway || other.deaf || guest.deaf {
			continue
		}
		select {
		case other.arrived <- append([]byte(nil), packet...):
		default:
		}
	}
	return nil
}

func (guest *guest) Recv(ctx context.Context) ([]byte, error) {
	select {
	case <-guest.out:
		return nil, errOut
	default:
	}
	select {
	case packet := <-guest.arrived:
		return packet, nil
	case <-guest.out:
		return nil, errOut
	case <-ctx.Done():
		return nil, ctx.Err()
	}
}

func (guest *guest) Close() error {
	guest.once.Do(func() {
		close(guest.out)
		guest.hall.mu.Lock()
		defer guest.hall.mu.Unlock()
		delete(guest.hall.guests[guest.link], guest)
	})
	return nil
}
