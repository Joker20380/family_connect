package telemost

import (
	"slices"
	"sync"
	"time"
)

// newcomers knows whether one of the others may still miss the video of this
// session. The service shows a video from its next keyframe on, so whoever has
// just come in loses what was said before it. The first request of a device and
// the first answer to it each waited for the next regular keyframe that way.
type newcomers struct {
	mu    sync.Mutex
	known [2 * VideoSlots]uint32 // heard lately, more than can be heard at once
	next  int
	met   bool      // somebody has been heard
	fresh bool      // somebody new since the last keyframe from here
	shown time.Time // that keyframe
}

// heard takes a number that one of the others keeps while it is in the room.
func (others *newcomers) heard(number uint32) {
	others.mu.Lock()
	defer others.mu.Unlock()
	if slices.Contains(others.known[:], number) {
		return
	}
	others.known[others.next] = number
	others.next = (others.next + 1) % len(others.known)
	others.met, others.fresh = true, true
}

// need reports whether a keyframe has to go before the next message, and counts
// on it then. It has to until somebody is heard, and once for everybody new.
func (others *newcomers) need(now time.Time) bool {
	others.mu.Lock()
	defer others.mu.Unlock()
	if others.met && !others.fresh || now.Sub(others.shown) < vp8KeyframeSpacing {
		return false
	}
	others.fresh, others.shown = false, now
	return true
}
