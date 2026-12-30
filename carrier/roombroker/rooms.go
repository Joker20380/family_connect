package roombroker

import (
	"context"
	"slices"
	"sync"
	"time"

	"github.com/Joker20380/family_connect/carrier/familysession"
	"github.com/Joker20380/family_connect/carrier/telemost"
)

// createRooms asks for the rooms of one session at once. The session takes
// those that the service gave, in the order asked; without any it has none.
func createRooms(ctx context.Context, provider RoomProvider, count int) (Room, error) {
	if count <= 1 {
		return provider.CreateRoom(ctx)
	}
	rooms, failures := make([]Room, count), make([]error, count)
	var asking sync.WaitGroup
	for index := range rooms {
		asking.Add(1)
		go func() {
			defer asking.Done()
			rooms[index], failures[index] = provider.CreateRoom(ctx)
		}()
	}
	asking.Wait()
	var first *Room
	for index := range rooms {
		room := &rooms[index]
		switch {
		case failures[index] != nil || room.ID == "" || !ValidJoinURL(room.JoinURL):
		case first == nil:
			first = room
		case room.JoinURL != first.JoinURL && !slices.Contains(first.More, room.JoinURL):
			first.More = append(first.More, room.JoinURL)
		}
	}
	if first == nil {
		// As a session in one room fails: with what the service said, or with a
		// room that the broker refuses.
		return rooms[0], failures[0]
	}
	return *first, nil
}

// several is one carrier over sessions in rooms of their own. It carries
// nothing but the packets of a stream, which takes the sessions as its lanes.
type several struct {
	carriers []GatewayCarrier
	stop     func()
}

func (*several) SendContext(context.Context, []byte) error { return familysession.ErrRejected }
func (*several) Recv(context.Context) ([]byte, error)      { return nil, familysession.ErrRejected }

func (many *several) Close() error {
	many.stop()
	var closing sync.WaitGroup
	for _, carrier := range many.carriers {
		closing.Add(1)
		go func() {
			defer closing.Done()
			carrier.Close()
		}()
	}
	closing.Wait()
	return nil
}

// Stats counts the rooms together. The device was heard when it was heard in
// any of them.
func (many *several) Stats() telemost.Stats {
	total := many.carriers[0].Stats()
	for _, carrier := range many.carriers[1:] {
		stats := carrier.Stats()
		total.SendQueueDepth += stats.SendQueueDepth
		total.ReceiveQueueDepth += stats.ReceiveQueueDepth
		total.BytesSent += stats.BytesSent
		total.BytesReceived += stats.BytesReceived
		total.MessagesSent += stats.MessagesSent
		total.MessagesRecv += stats.MessagesRecv
		total.ReconnectCount += stats.ReconnectCount
		total.Disconnects += stats.Disconnects
		if stats.HeardAt.After(total.HeardAt) {
			total.HeardAt = stats.HeardAt
		}
	}
	return total
}

// Rooms returns in how many rooms the carrier runs and in how many of them it
// is at the moment.
func Rooms(carrier GatewayCarrier) (rooms, entered int) {
	many, ok := carrier.(*several)
	if !ok {
		return 1, 1
	}
	for _, each := range many.carriers {
		if stats := each.Stats(); stats.SetupMs > 0 && stats.Disconnects == 0 {
			entered++
		}
	}
	return len(many.carriers), entered
}

// Joining is a session that still has to enter its room.
type Joining interface {
	GatewayCarrier
	Connect(context.Context) error
}

// Enter makes the sessions enter their rooms at once and returns one carrier of
// them all as soon as one is in and the others have had the grace to follow.
// One that comes later still takes its lane, and one that fails only loses it:
// to the stream it is a lane on which nothing arrives. All of them have the
// limit to enter. A single session is entered as it always was.
func Enter(ready context.Context, limit, grace time.Duration, sessions ...Joining) (GatewayCarrier, error) {
	if len(sessions) == 1 {
		if err := sessions[0].Connect(ready); err != nil {
			sessions[0].Close()
			return nil, err
		}
		return sessions[0], nil
	}
	entering, stop := context.WithTimeout(context.WithoutCancel(ready), limit)
	entered := make(chan error, len(sessions))
	many := &several{stop: stop}
	for _, session := range sessions {
		many.carriers = append(many.carriers, session)
		go func() {
			err := session.Connect(entering)
			if err != nil {
				session.Close()
			}
			entered <- err
		}()
	}
	var failure error
	var wait <-chan time.Time
	for left, in := len(sessions), 0; left > 0; {
		select {
		case err := <-entered:
			left--
			if err == nil {
				if in++; in == 1 {
					wait = time.After(grace)
				}
			} else if failure == nil {
				failure = err
			}
			if left > 0 {
				continue
			}
			if in == 0 {
				many.Close()
				return nil, failure
			}
		case <-wait:
		case <-ready.Done():
			if in == 0 {
				many.Close()
				return nil, ready.Err()
			}
		}
		break
	}
	return many, nil
}
