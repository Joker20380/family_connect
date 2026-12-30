package roombroker

import (
	"context"
	"errors"
	"fmt"
	"slices"
	"sync/atomic"
	"testing"
	"testing/synctest"
	"time"

	"github.com/Joker20380/family_connect/carrier/telemost"
)

type answeringProvider struct {
	answers []error // of the calls in their order; nothing is a room
	same    bool    // every room is the same one
	calls   atomic.Int32
}

func (provider *answeringProvider) CreateRoom(context.Context) (Room, error) {
	call := int(provider.calls.Add(1))
	if err := provider.answers[call-1]; err != nil {
		return Room{}, err
	}
	if provider.same {
		call = 1
	}
	return Room{ID: fmt.Sprint(call), JoinURL: fmt.Sprintf("https://telemost.yandex.ru/j/room-%d", call)}, nil
}

// A session takes the rooms that the service gave, and none twice.
func TestRoomsOfOneSession(test *testing.T) {
	refused := Code("provider_forbidden")
	for _, item := range []struct {
		name    string
		answers []error
		same    bool
		more    int
		err     error
	}{
		{name: "one room", answers: []error{nil}},
		{name: "three rooms", answers: []error{nil, nil, nil}, more: 2},
		{name: "one of three is refused", answers: []error{nil, refused, nil}, more: 1},
		{name: "only one is given", answers: []error{refused, refused, nil}},
		{name: "none is given", answers: []error{refused, refused, refused}, err: refused},
		{name: "the same room three times", answers: []error{nil, nil, nil}, same: true},
	} {
		provider := &answeringProvider{answers: item.answers, same: item.same}
		room, err := createRooms(context.Background(), provider, len(item.answers))
		if err != item.err || int(provider.calls.Load()) != len(item.answers) {
			test.Error(item.name, err, provider.calls.Load())
			continue
		}
		if err != nil {
			continue
		}
		links := append([]string{room.JoinURL}, room.More...)
		slices.Sort(links)
		if len(room.More) != item.more || !ValidJoinURL(room.JoinURL) || len(slices.Compact(links)) != item.more+1 {
			test.Error(item.name, room.JoinURL, room.More)
		}
		each := room.Each()
		if len(each) != item.more+1 || each[0].JoinURL != room.JoinURL {
			test.Error(item.name, "each:", len(each))
		}
	}
}

type joiningSession struct {
	after   time.Duration // how long it takes to enter; less than nothing is never
	failure error
	closed  atomic.Bool
	sent    uint64
	heard   time.Time
	setup   int64
	drops   uint32
}

func (session *joiningSession) Connect(ctx context.Context) error {
	wait := make(<-chan time.Time)
	if session.after >= 0 {
		wait = time.After(session.after)
	}
	select {
	case <-wait:
		return session.failure
	case <-ctx.Done():
		return ctx.Err()
	}
}
func (session *joiningSession) SendContext(context.Context, []byte) error { return nil }
func (session *joiningSession) Recv(context.Context) ([]byte, error)      { return nil, nil }
func (session *joiningSession) Close() error                              { session.closed.Store(true); return nil }
func (session *joiningSession) Stats() telemost.Stats {
	return telemost.Stats{BytesSent: session.sent, HeardAt: session.heard, SetupMs: session.setup, Disconnects: session.drops}
}

// A carrier of one room counts as one, and of several a room counts as entered
// once it is set up and for as long as it has not dropped.
func TestRoomsAreCounted(test *testing.T) {
	if rooms, entered := Rooms(&joiningSession{}); rooms != 1 || entered != 1 {
		test.Fatal(rooms, entered)
	}
	many := &several{carriers: []GatewayCarrier{&joiningSession{setup: 900}, &joiningSession{}, &joiningSession{setup: 1200, drops: 1}, &joiningSession{setup: 700}}}
	if rooms, entered := Rooms(many); rooms != 4 || entered != 2 {
		test.Fatal(rooms, entered)
	}
}

// The session begins when the device is in one room and the others have had
// their grace. A room that fails takes only itself away.
func TestEnteringSeveralRooms(test *testing.T) {
	broken := errors.New("no way in")
	const never = -1
	for _, item := range []struct {
		name   string
		after  []time.Duration
		fails  []bool
		took   time.Duration
		closed []bool // when the carrier is returned
		err    bool
	}{
		{name: "one room", after: []time.Duration{time.Second}, took: time.Second, closed: []bool{false}},
		{name: "one room that fails", after: []time.Duration{time.Second}, fails: []bool{true}, took: time.Second, err: true},
		{name: "all are quick", after: []time.Duration{300 * time.Millisecond, 100 * time.Millisecond, 200 * time.Millisecond}, took: 300 * time.Millisecond, closed: []bool{false, false, false}},
		{name: "one is late", after: []time.Duration{time.Second, 10 * time.Second, 1500 * time.Millisecond}, took: 3 * time.Second, closed: []bool{false, false, false}},
		{name: "one fails at once", after: []time.Duration{0, time.Second, time.Second}, fails: []bool{true, false, false}, took: time.Second, closed: []bool{true, false, false}},
		{name: "only the last gets in", after: []time.Duration{time.Second, 2 * time.Second, 4 * time.Second}, fails: []bool{true, true, false}, took: 4 * time.Second, closed: []bool{true, true, false}},
		{name: "none gets in", after: []time.Duration{time.Second, 2 * time.Second, 3 * time.Second}, fails: []bool{true, true, true}, took: 3 * time.Second, err: true},
		{name: "none in time", after: []time.Duration{never, never}, took: 30 * time.Second, err: true},
		{name: "one in time", after: []time.Duration{29 * time.Second, never}, took: 30 * time.Second, closed: []bool{false, false}},
	} {
		synctest.Test(test, func(test *testing.T) {
			ready, cancel := context.WithTimeout(context.Background(), 30*time.Second)
			defer cancel()
			var sessions []Joining
			var fakes []*joiningSession
			for index, after := range item.after {
				fake := &joiningSession{after: after, sent: 10, heard: time.Now().Add(time.Duration(index) * time.Second)}
				if item.fails != nil && item.fails[index] {
					fake.failure = broken
				}
				fakes, sessions = append(fakes, fake), append(sessions, fake)
			}
			started := time.Now()
			carrier, err := Enter(ready, 45*time.Second, 2*time.Second, sessions...)
			if took := time.Since(started); took != item.took || (err != nil) != item.err {
				test.Fatal(item.name, took, err)
			}
			if err != nil {
				for _, fake := range fakes {
					if !fake.closed.Load() {
						test.Error(item.name, "a session was left open")
					}
				}
				return
			}
			for index, fake := range fakes {
				if fake.closed.Load() != item.closed[index] {
					test.Error(item.name, "session", index, "closed:", fake.closed.Load())
				}
			}
			if stats := carrier.Stats(); stats.BytesSent != uint64(10*len(fakes)) || !stats.HeardAt.Equal(fakes[len(fakes)-1].heard) {
				test.Error(item.name, "counted", stats.BytesSent, stats.HeardAt)
			}
			// One that never gets in gives up at the limit that all of them have.
			time.Sleep(time.Minute)
			synctest.Wait()
			for index, fake := range fakes {
				if fake.closed.Load() != (item.closed[index] || item.after[index] == never) {
					test.Error(item.name, "later, session", index, "closed:", fake.closed.Load())
				}
			}
			carrier.Close()
			for _, fake := range fakes {
				if !fake.closed.Load() {
					test.Error(item.name, "closing left a session open")
				}
			}
		})
	}
}
