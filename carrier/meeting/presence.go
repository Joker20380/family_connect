package meeting

import (
	"context"
	"time"

	"github.com/Joker20380/family_connect/carrier/packetstream"
)

const (
	// A guest that has lost the meeting comes back at once, and waits longer
	// before every further attempt that led to nothing or did not last for
	// steadyTime.
	firstPause   = time.Second
	longestPause = 2 * time.Minute
	steadyTime   = time.Minute
)

// Join enters the meeting with this link. ctx limits only the entry.
type Join func(ctx context.Context, link string) (packetstream.Link, error)

// presence keeps a guest in a meeting, whatever throws it out.
type presence struct {
	board *switchboard
	link  string
	join  Join
	entry time.Duration // for one attempt to enter
	// quiet is how long nothing may arrive for the lines before the guest tries
	// a new connection. Zero stands for any time.
	quiet time.Duration
	// idle is how long a guest without a line keeps the connection.
	idle time.Duration

	event   func(string)
	entered func()
	trouble func(error) // hears why the guest does not get in
}

// keep returns when the context ends and all lines have said their last words.
// The guest may be there already.
func (presence *presence) keep(ctx context.Context, guest packetstream.Link) {
	defer presence.board.close()
	for pause := time.Duration(0); ; pause = min(max(2*pause, firstPause), longestPause) {
		if guest == nil {
			guest = presence.enter(ctx)
		}
		if guest != nil {
			began := time.Now()
			presence.stay(ctx, guest)
			if guest = nil; time.Since(began) >= steadyTime {
				pause = 0
			}
		}
		select {
		case <-ctx.Done():
			return
		case <-time.After(pause):
		}
	}
}

func (presence *presence) enter(ctx context.Context) packetstream.Link {
	ctx, cancel := context.WithTimeout(ctx, presence.entry)
	defer cancel()
	guest, err := presence.join(ctx, presence.link)
	if err != nil {
		if ctx.Err() != context.Canceled {
			presence.trouble(err)
		}
		return nil
	}
	return guest
}

// stay returns when the guest is out of the meeting or wants to come anew.
func (presence *presence) stay(ctx context.Context, guest packetstream.Link) {
	board := presence.board
	board.guest.Store(&guest)
	presence.entered()
	presence.event("meeting_entered")
	staying, leave := context.WithCancel(ctx)
	defer leave()
	tired := make(chan struct{})
	go func() {
		defer close(tired)
		defer leave()
		presence.tire(staying)
	}()
	board.pass(staying, guest)
	thrown := staying.Err() == nil
	leave()
	<-tired
	if ctx.Err() != nil {
		board.close() // while the guest can still speak
	} else if thrown {
		presence.event("meeting_lost")
	}
	board.guest.Store(nil)
	guest.Close()
}

// tire returns when it is time for a new connection.
func (presence *presence) tire(ctx context.Context) {
	began := time.Now()
	ticker := time.NewTicker(time.Second)
	defer ticker.Stop()
	for {
		select {
		case <-ctx.Done():
			return
		case <-ticker.C:
		}
		if presence.board.empty() {
			if presence.idle > 0 && time.Since(began) >= presence.idle {
				return
			}
			continue
		}
		silent := min(time.Since(began), time.Since(time.Unix(0, presence.board.heard.Load())))
		if presence.quiet > 0 && silent >= presence.quiet {
			return
		}
	}
}
