package roombroker

import (
	"context"
	"errors"
	"slices"
	"sync"
	"time"
)

// A device that comes back finds the rooms of its last session again, so that
// the service is not asked for new ones at every connection. Only the device
// that was given a room and its gateway ever learn its link, and what they say
// there is sealed with the secret of one session, so a room that is used again
// tells nobody more than a new one.

const (
	// keepRoomsFor is how old a room may be when a session takes it again. How
	// long the service keeps an empty room is not written anywhere; one that
	// is gone costs reuseReady once and is replaced.
	keepRoomsFor = 12 * time.Hour
	// reuseReady is how long the gateway may take to enter rooms it has kept,
	// before new ones are made instead. Entering takes two seconds.
	reuseReady = 6 * time.Second
	// keptDevices bounds the memory. The device that left longest ago goes first.
	keptDevices = 1024
)

type keptSet struct {
	rooms []Room // nothing but ID and JoinURL
	born  time.Time
	left  time.Time
}

type keptRooms struct {
	mu      sync.Mutex
	devices map[Identity]keptSet
}

// take returns the rooms that the device left, if there are as many as the
// session needs, and forgets them: they are the session's until it gives them
// back.
func (kept *keptRooms) take(identity Identity, count int, now time.Time) (Room, time.Time, bool) {
	kept.mu.Lock()
	defer kept.mu.Unlock()
	set, found := kept.devices[identity]
	delete(kept.devices, identity)
	if !found || len(set.rooms) < count || count < 1 || now.Sub(set.born) >= keepRoomsFor || now.Before(set.born) {
		return Room{}, time.Time{}, false
	}
	room := set.rooms[0]
	for _, more := range set.rooms[1:count] {
		room.More = append(room.More, more.JoinURL)
	}
	return room, set.born, true
}

// put remembers the rooms of a session that has ended.
func (kept *keptRooms) put(identity Identity, room Room, born, now time.Time) {
	set := keptSet{born: born, left: now}
	for _, each := range room.Each() {
		if !ValidJoinURL(each.JoinURL) {
			return
		}
		set.rooms = append(set.rooms, Room{ID: each.ID, JoinURL: each.JoinURL})
	}
	kept.mu.Lock()
	defer kept.mu.Unlock()
	if kept.devices == nil {
		kept.devices = make(map[Identity]keptSet)
	}
	if _, known := kept.devices[identity]; !known && len(kept.devices) >= keptDevices {
		var oldest Identity
		var when time.Time
		for device, other := range kept.devices {
			if when.IsZero() || other.left.Before(when) {
				oldest, when = device, other.left
			}
		}
		delete(kept.devices, oldest)
	}
	kept.devices[identity] = set
}

// orderedReuse reads the operator's order for the file mesh-room-reuse: ON, OFF
// or the devices it is for, named by a hash of their keys.
func orderedReuse(value string, identity Identity) (bool, error) {
	switch value {
	case "", "OFF":
		return false, nil
	case "ON":
		return true, nil
	}
	var order struct {
		Only []string `json:"only"`
	}
	if strictly(value, &order) != nil || order.Only == nil {
		return false, Code("room_reuse_configuration")
	}
	return slices.Contains(order.Only, deviceTag(identity)), nil
}

// reuses reports whether the operator lets this device find its rooms again.
// Without an order of theirs, or with one that makes no sense, it does not.
func (broker *Broker) reuses(identity Identity) bool {
	if broker.reuse != nil {
		return broker.reuse(identity)
	}
	value, err := muxOperatorValueLimit("mesh-room-reuse", 4096)
	if err == nil {
		var ordered bool
		if ordered, err = orderedReuse(value, identity); err == nil {
			return ordered
		}
	}
	broker.say("room_reuse_rejected")
	return false
}

// Notes makes the broker tell what it does with rooms: rooms_reused,
// rooms_reuse_failed and session_issued. It has to be called before the first
// device.
func (broker *Broker) Notes(note func(string)) { broker.note = note }

// Sessions makes the broker tell which device each session was issued to. It
// has to be called before the first device.
func (broker *Broker) Sessions(issued func(device string)) { broker.issued = issued }

func (broker *Broker) say(note string) {
	if broker.note != nil {
		broker.note(note)
	}
}

// whole is a Gateway that knows whether it is in all the rooms of its session.
type whole interface{ Whole() bool }

// keep gives the rooms of a session back when it is over, if the device has
// been heard in them and the gateway was in all of them.
func (broker *Broker) keep(current *setup, gateway Gateway, room Room, born time.Time) {
	broker.mu.Lock()
	active := current.active
	broker.mu.Unlock()
	if !active || !broker.reuses(current.identity) {
		return
	}
	if all, knows := gateway.(whole); knows && !all.Whole() {
		return
	}
	broker.kept.put(current.identity, room, born, time.Now())
}

// creationCode names why the rooms of a session could not be made.
func creationCode(err error, creation context.Context) (Code, bool) {
	creationErr := creation.Err()
	if err == nil && creationErr == nil {
		return "", false
	}
	code := Code("provider_failure")
	var safe Code
	if errors.As(err, &safe) {
		code = safe
	}
	if creationErr == context.DeadlineExceeded {
		code = "provider_timeout"
	}
	if creationErr == context.Canceled {
		code = "provider_cancelled"
	}
	return code, true
}
