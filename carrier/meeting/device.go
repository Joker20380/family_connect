package meeting

import (
	"context"
	"errors"
	"net"
	"slices"
	"strconv"
	"time"

	"github.com/Joker20380/family_connect/carrier/mtslink"
	"github.com/Joker20380/family_connect/carrier/packetstream"
	"github.com/Joker20380/family_connect/carrier/roombroker"
	"github.com/Joker20380/family_connect/carrier/veil"
)

const (
	// deviceEntry bounds the attempt of a device to enter one meeting, after
	// which it tries the next one.
	deviceEntry = 15 * time.Second
	// answerTime is how long a device waits in a meeting for its gateway, which
	// answers within a round trip if it is there and has a place.
	answerTime = 5 * time.Second
	// deviceQuiet is how long a device hears nothing before it doubts its
	// connection. The gateway says something every two seconds. The session
	// would last for some twelve more, which is enough to come back.
	deviceQuiet = 8 * time.Second
)

var (
	errNowhere = errors.New("meeting: no meeting is left")
	errAbsent  = errors.New("meeting: the gateway does not answer")
)

// Reason says in a few signs why a device has not got to its gateway in a
// meeting: what the service did, where it was MEETING_404 for example, or that
// the gateway is SILENT there or was BUSY. It tells nothing about the meeting.
func Reason(err error) string {
	var network net.Error
	failure := new(mtslink.Failure)
	switch {
	case errors.Is(err, errAbsent):
		return "SILENT"
	case errors.Is(err, errNowhere), errors.Is(err, roombroker.Code("exchange_closed")):
		return "BUSY"
	case !errors.As(err, &failure):
		return "UNKNOWN"
	case failure.Status != 0:
		return failure.Step + "_" + strconv.Itoa(failure.Status)
	case errors.Is(err, context.DeadlineExceeded), errors.As(err, &network) && network.Timeout():
		return failure.Step + "_TIMEOUT"
	}
	return failure.Step + "_FAILED"
}

// Door is how an end enters the meetings of МТС Линк. The gateway and its
// devices have secrets of their own, which the service does not know.
func Door(config mtslink.Config, family, gateway string, server bool) Join {
	own, others := veil.Secret("meeting-device", family, gateway), veil.Secret("meeting-gateway", family, gateway)
	if server {
		own, others = others, own
	}
	return func(ctx context.Context, link string) (packetstream.Link, error) {
		config := config
		config.Room, config.Secret, config.Others = link, own, others
		session, err := mtslink.Join(ctx, config)
		if err != nil {
			return nil, err
		}
		return session, nil
	}
}

// Search looks for the gateway of a device in its meetings.
type Search struct {
	join  Join
	links []string
}

func NewSearch(meetings roombroker.Meetings, join Join) *Search {
	return &Search{join: join, links: slices.Clone(meetings.Links)}
}

// Round goes once through the meetings until the gateway answers in one of them
// or ready ends. None leads to a visit twice: a gateway that has answered and
// not taken the device will not do it a moment later either. The visit ends with
// the lifetime at the latest.
func (search *Search) Round(lifetime, ready context.Context) (*Visit, error) {
	failure := errNowhere
	for index, link := range search.links {
		visit, err := enter(lifetime, ready, link, search.join)
		if err == nil {
			search.links = slices.Delete(search.links, index, index+1)
			return visit, nil
		}
		if failure = err; ready.Err() != nil {
			break
		}
	}
	return nil, failure
}

// Visit is a device in a meeting where its gateway has answered.
type Visit struct {
	Link string
	// Stream leads to the gateway, which does not know yet whose it is.
	Stream *packetstream.Stream
	board  *switchboard
	leave  context.CancelFunc
	left   chan struct{}
}

func enter(lifetime, ready context.Context, link string, join Join) (*Visit, error) {
	entry, cancel := context.WithTimeout(ready, deviceEntry)
	guest, err := join(entry, link)
	cancel()
	if err != nil {
		return nil, err
	}
	board := newSwitchboard(nil)
	line, err := board.open(anyName())
	if err != nil {
		guest.Close()
		return nil, err
	}
	staying, leave := context.WithCancel(lifetime)
	visit := &Visit{Link: link, board: board, leave: leave, left: make(chan struct{})}
	go func() {
		defer close(visit.left)
		(&presence{board: board, link: link, join: join, entry: deviceEntry, quiet: deviceQuiet,
			event: func(string) {}, entered: func() {}, trouble: func(error) {}}).keep(staying, guest)
	}()
	if visit.Stream, err = packetstream.New(staying, line, roombroker.UsualPackets().Stream(MaxPacket)); err != nil {
		visit.Close()
		return nil, err
	}
	answer, cancel := context.WithTimeout(ready, answerTime)
	defer cancel()
	if err := visit.Stream.Meet(answer); err != nil {
		visit.Close()
		return nil, errors.Join(errAbsent, err)
	}
	return visit, nil
}

// Session is the line that the gateway keeps for the session. With its end the
// device leaves the meeting.
func (visit *Visit) Session(descriptor roombroker.Descriptor) (roombroker.GatewayCarrier, error) {
	line, err := visit.board.seat(descriptor.SetupID, 1)
	if err != nil {
		return nil, err
	}
	return lastLine{line, visit}, nil
}

// Close leaves the meeting.
func (visit *Visit) Close() {
	if visit.Stream != nil {
		visit.Stream.Close()
	}
	visit.leave()
	<-visit.left
}

// lastLine is the only one that a device still needs.
type lastLine struct {
	*line
	visit *Visit
}

func (last lastLine) Close() error {
	last.line.Close()
	last.visit.Close()
	return nil
}
