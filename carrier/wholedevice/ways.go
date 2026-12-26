package wholedevice

import (
	"context"
	"errors"
	"sync"
	"time"

	"github.com/Joker20380/family_connect/carrier/bootstrap"
	"github.com/Joker20380/family_connect/carrier/familysession"
	"github.com/Joker20380/family_connect/carrier/meeting"
	"github.com/Joker20380/family_connect/carrier/packetstream"
	"github.com/Joker20380/family_connect/carrier/roombroker"
	"github.com/Joker20380/family_connect/carrier/startupdiag"
	"github.com/Joker20380/family_connect/carrier/underlay"
)

const (
	// headStart is how long the first way has the say.
	headStart = 5 * time.Second
	// turnTime is how long the gateway may need to give the device a session, if
	// it has answered on the other way as well.
	turnTime = 10 * time.Second
	// searchTime is for finding the gateway in one of its meetings, and
	// roundPause between two rounds through all of them. A gateway that was put
	// out of one is back within seconds.
	searchTime = 30 * time.Second
	roundPause = 2 * time.Second
	// memoryTime is how long a device takes the way that has led it to its
	// gateway for one that still does.
	memoryTime = time.Hour
	// A session in a meeting that falls silent within trialTime, or within
	// breakTime after another one, makes the device begin with Telemost for
	// meetingPause: the meetings lead it to the gateway, but do not last.
	trialTime    = time.Minute
	breakTime    = 10 * time.Minute
	meetingPause = 30 * time.Minute
)

// way is how a device may get to its gateway.
type way interface {
	// find returns when the gateway has answered. A way that might lead there a
	// little later tells why it has not done so yet, and does not wait for that
	// once the channel is closed.
	find(ctx context.Context, last <-chan struct{}, missed func(error), event func(string)) (*answer, error)
	// again reports whether the way may lead there once more after the gateway
	// has answered and there was no session.
	again() bool
}

// answer comes from a gateway that does not know yet who has asked.
type answer struct {
	open func() (*Session, error) // tells it, and leaves the place in any case
	drop func()                   // leaves it without a word
}

// rooms is the way through the shared room of the gateway in Telemost into one
// for the session alone.
type rooms struct {
	raw       []byte
	directory bootstrap.Directory
	network   *underlay.Network
	transport *PacketTransport
}

func (*rooms) again() bool { return false }

func (rooms *rooms) find(ctx context.Context, _ <-chan struct{}, _ func(error), event func(string)) (*answer, error) {
	var seed bootstrap.SeedConnector
	if rooms.transport != nil {
		seed = rooms.transport.Seed
	}
	if seed == nil {
		seed, ctx = bootstrap.DeviceSeed(ctx, rooms.network), offerPackets(ctx)
	}
	contact, err := bootstrap.Reach(ctx, rooms.directory, rooms.raw, event, seed)
	if err != nil {
		return nil, err
	}
	return &answer{drop: contact.Close, open: func() (*Session, error) {
		descriptor, err := contact.Introduce(rooms.raw, event)
		contact.Close()
		if err != nil {
			return nil, err
		}
		event("bootstrap_closed_before_dedicated")
		session, err := openDedicated(ctx, rooms.raw, descriptor, rooms.network, event, rooms.transport)
		if descriptor.Packets != nil {
			judgePackets(ctx, session, err)
		}
		return session, err
	}}, nil
}

// visits is the way into a standing meeting, where the session stays.
type visits struct {
	raw      []byte
	meetings roombroker.Meetings
	join     meeting.Join
	network  *underlay.Network
	search   *meeting.Search
	until    time.Time
}

func (*visits) again() bool { return true }

func (visits *visits) find(ctx context.Context, last <-chan struct{}, missed func(error), event func(string)) (*answer, error) {
	if visits.search == nil {
		visits.until = time.Now().Add(searchTime)
		visits.search = meeting.NewSearch(visits.meetings, func(ctx context.Context, link string) (packetstream.Link, error) {
			guest, err := visits.join(ctx, link)
			if err == nil {
				event("bootstrap_meeting_entered")
			}
			return guest, err
		})
	}
	ready, cancel := context.WithDeadline(ctx, visits.until)
	defer cancel()
	visit, err := visits.search.Round(ctx, ready)
	for err != nil {
		missed(err)
		select {
		case <-last:
			return nil, err
		case <-ready.Done():
			return nil, err
		case <-time.After(roundPause):
		}
		visit, err = visits.search.Round(ctx, ready)
	}
	return &answer{drop: visit.Close, open: func() (*Session, error) {
		event("bootstrap_carrier_connected")
		descriptor, err := bootstrap.IntroduceIn(ctx, visit.Link, visit.Stream, visits.raw, event)
		if err != nil {
			visit.Close()
			return nil, err
		}
		event("bootstrap_closed_before_dedicated")
		session, err := openDedicated(ctx, visits.raw, descriptor, visits.network, event, &PacketTransport{
			Dedicated: func(context.Context, context.Context, roombroker.Room) (roombroker.GatewayCarrier, error) {
				return visit.Session(descriptor)
			}})
		if err != nil {
			visit.Close()
		}
		return session, err
	}}, nil
}

// alone opens a session on the only way.
func alone(ctx context.Context, way way, event func(string)) (*Session, error) {
	answer, err := way.find(ctx, nil, func(error) {}, event)
	if err != nil {
		return nil, err
	}
	return answer.open()
}

// memory is what a device has seen of its two ways.
type memory struct {
	Meeting bool      `json:"meeting,omitempty"` // whether that one has led to the gateway the last time
	At      time.Time `json:"at,omitzero"`
	Waited  time.Time `json:"waited,omitzero"` // when the meetings have used up their head start for nothing
	Broken  time.Time `json:"broken,omitzero"` // when a session in a meeting fell silent
	Pause   time.Time `json:"pause,omitzero"`  // the end of that of the meetings
}

// possible tells a memory from one that a clock has made which was set back since.
func (memory memory) possible(now time.Time) bool {
	return !memory.At.After(now) && !memory.Waited.After(now) && !memory.Broken.After(now) && !memory.Pause.After(now.Add(meetingPause))
}

var lately struct {
	sync.Mutex
	memory
}

// race opens a session on one of the two ways to the gateway. The first of them
// is the usual one through Telemost or, if the gateway wants it, that into a
// meeting. It has a head start, so the other one is only taken if it leads
// nowhere or is slow. If the other one was the last that led to the gateway,
// both look for it at once, and a meeting still has the say for that time unless
// it was silent lately. The gateway knows one session of a device: so the device
// tells it who asks on one way after the other. If all fails, the error is that
// of the usual way.
func race(ctx context.Context, usual, second way, secondFirst bool, event func(string)) (*Session, error) {
	contest := &contest{ctx: ctx, last: make(chan struct{}), missed: make(chan struct{}, 1), news: make(chan report, 2), event: event, told: map[string]bool{}}
	contest.usual, contest.meeting = contest.enter(usual), contest.enter(second)
	contest.meeting.leave() // Where and why a start fails is told of the usual way.
	startupdiag.Meeting(ctx, "KNOWN")
	lately.Lock()
	remembered := time.Since(lately.At) < memoryTime
	if meeting := remembered && lately.Meeting; secondFirst && !time.Now().Before(lately.Pause) {
		contest.first, contest.second = contest.meeting, contest.usual
		contest.together, contest.patient = remembered && !meeting, time.Since(lately.Waited) >= memoryTime
	} else {
		contest.first, contest.second = contest.usual, contest.meeting
		contest.together = meeting
	}
	lately.Unlock()
	session, err := contest.run()
	if err == nil {
		meeting := contest.winner == contest.meeting
		lately.Lock()
		lately.Meeting, lately.At = meeting, time.Now()
		if meeting {
			lately.Waited = time.Time{}
		} else if contest.waited {
			lately.Waited = lately.At
		}
		lately.Unlock()
		watch(session, meeting)
	}
	return session, err
}

// watch remembers when a session has fallen silent, which is how it ends if the
// service passes nothing on. Without a network at all Telemost does no better,
// and then the meetings have their turn again.
func watch(session *Session, meeting bool) {
	began := time.Now()
	session.watched = make(chan struct{})
	context.AfterFunc(session.ctx, func() {
		defer close(session.watched)
		if !session.cutOff() {
			return
		}
		lately.Lock()
		defer lately.Unlock()
		if !meeting {
			lately.Pause = time.Time{}
			return
		}
		now := time.Now()
		if now.Sub(began) < trialTime || now.Sub(lately.Broken) < breakTime {
			lately.Pause, lately.At = now.Add(meetingPause), time.Time{}
		}
		lately.Broken = now
	})
}

type contest struct {
	ctx            context.Context
	usual, meeting *contender
	first, second  *contender // the same two
	together       bool       // both look for the gateway from the beginning
	patient        bool       // and even then the first one has its head start
	waited         bool       // which a meeting has used up for nothing
	winner         *contender
	last           chan struct{} // closed when the usual way leads nowhere
	missed         chan struct{} // the gateway was in none of its meetings so far
	news           chan report

	mu    sync.Mutex // for what follows
	event func(string)
	told  map[string]bool // each step once
}

// contender is one way in the race. It does one thing at a time.
type contender struct {
	way
	contest *contest
	ctx     context.Context
	cancel  context.CancelFunc
	leave   func() // the diagnostics
	started bool
	busy    bool
	answer  *answer // waits for its turn
	out     bool    // whatever it still does no longer matters
	failure error
}

// report is what has become of the last thing that a contender did.
type report struct {
	from    *contender
	answer  *answer
	session *Session
	err     error
}

func (contest *contest) enter(way way) *contender {
	contender := &contender{way: way, contest: contest}
	contender.ctx, contender.leave = startupdiag.Apart(contest.ctx)
	contender.ctx, contender.cancel = context.WithCancel(contender.ctx)
	return contender
}

func (contender *contender) event(name string) {
	contest := contender.contest
	contest.mu.Lock()
	defer contest.mu.Unlock()
	if !contender.out && !contest.told[name] {
		contest.told[name] = true
		contest.event(name)
	}
}

// seek lets the contender look for the gateway.
func (contender *contender) seek() {
	contender.started, contender.busy = true, true
	if contender == contender.contest.meeting {
		startupdiag.Meeting(contender.contest.ctx, "TRIED")
	}
	go func() {
		answer, err := contender.find(contender.ctx, contender.contest.last, contender.miss, contender.event)
		contender.contest.news <- report{from: contender, answer: answer, err: err}
	}()
}

// miss tells that the way does not lead to the gateway at the moment.
func (contender *contender) miss(reason error) {
	contest := contender.contest
	startupdiag.MeetingFailure(contest.ctx, meeting.Reason(reason))
	select {
	case contest.missed <- struct{}{}:
	default:
	}
}

// begin lets it open a session with the gateway that has answered.
func (contender *contender) begin() {
	answer := contender.answer
	contender.answer, contender.busy = nil, true
	go func() {
		session, err := answer.open()
		contender.contest.news <- report{from: contender, session: session, err: err}
	}()
}

// fail notes that the contender leads nowhere.
func (contender *contender) fail(failure error) {
	contender.failure = failure
	if contest := contender.contest; contender == contest.usual {
		close(contest.last)
	}
}

// dismiss takes the contender out of the race.
func (contender *contender) dismiss() {
	contender.contest.mu.Lock()
	contender.out = true
	contender.contest.mu.Unlock()
	contender.leave()
	contender.cancel()
}

// drain returns when nothing of the contender is left.
func (contest *contest) drain(contenders ...*contender) {
	for _, contender := range contenders {
		if contender.answer != nil {
			contender.answer.drop()
			contender.answer = nil
		}
	}
	for _, contender := range contenders {
		for contender.busy {
			contest.finish(<-contest.news)
		}
	}
}

// finish does away with what comes too late.
func (contest *contest) finish(report report) {
	report.from.busy = false
	if report.session != nil {
		report.session.Close()
	}
	if report.answer != nil {
		report.answer.drop()
	}
}

// run opens the session where the gateway answers first. The second way begins
// when the first one has had its head start, or before that when it does not
// lead there.
func (contest *contest) run() (*Session, error) {
	first, second := contest.first, contest.second
	start := time.NewTimer(headStart)
	defer start.Stop()
	turn := time.NewTimer(turnTime)
	turn.Stop()
	var opening *contender
	ahead := contest.patient || !contest.together // The first one still has its head start.
	first.seek()
	if contest.together {
		second.seek()
	}
	for {
		select {
		case <-start.C:
			contest.waited = ahead && first == contest.meeting && first != opening
			ahead = false
		case <-contest.missed:
			ahead = ahead && first == contest.usual
		case <-turn.C:
			if opening == nil {
				break
			}
			if contest.other(opening).answer == nil {
				turn.Reset(time.Second)
				break
			}
			// The gateway forgets the one as soon as it knows the other.
			startupdiag.Failure(opening.ctx, "DEDICATED_CONNECT", context.DeadlineExceeded)
			opening.fail(roombroker.Code("bootstrap_connect_timeout"))
			opening.dismiss()
			opening = nil
		case report := <-contest.news:
			from := report.from
			if from.out {
				contest.finish(report)
				break
			}
			from.busy, from.answer = false, report.answer
			if report.session != nil {
				return contest.won(from, report.session), nil
			}
			if report.err == nil {
				break
			}
			if refused(report.err) {
				from.failure = report.err
				return nil, contest.lost(from)
			}
			if from == contest.meeting {
				startupdiag.MeetingFailure(contest.ctx, meeting.Reason(report.err))
			}
			if from == opening {
				opening = nil
				if from.again() {
					from.seek()
				}
			}
			if !from.busy {
				from.fail(report.err)
			}
			ahead = ahead && from != first
		}
		if !ahead && !second.started {
			second.seek()
		}
		for _, contender := range []*contender{first, second} {
			if opening == nil && contender.answer != nil && !(ahead && contender == second) {
				opening = contender
				contender.begin()
				turn.Reset(turnTime)
			}
		}
		if !first.busy && second.started && !second.busy {
			return nil, contest.lost(contest.usual)
		}
	}
}

func (contest *contest) other(contender *contender) *contender {
	if contender == contest.usual {
		return contest.meeting
	}
	return contest.usual
}

// won leaves the rest to the session, whose end waits for it. The context of
// the winner ends with that of the race.
func (contest *contest) won(winner *contender, session *Session) *Session {
	contest.winner = winner
	rest := contest.other(winner)
	rest.dismiss()
	if winner == contest.meeting {
		startupdiag.Recovered(contest.ctx)
		startupdiag.Meeting(contest.ctx, "USED")
	}
	session.maintenance.Add(1)
	go func() {
		defer session.maintenance.Done()
		contest.drain(rest)
	}()
	return session
}

// lost ends the race with the failure of this one.
func (contest *contest) lost(contender *contender) error {
	if contender == contest.meeting {
		startupdiag.Failure(contest.ctx, "FAMILY_AUTH", contender.failure)
	}
	contest.usual.dismiss()
	contest.meeting.dismiss()
	contest.drain(contest.usual, contest.meeting)
	return contender.failure
}

// refused reports whether the gateway does not want this device, so that no
// other way to it helps.
func refused(err error) bool {
	err = startupdiag.Legacy(err)
	return errors.Is(err, familysession.ErrRejected) || errors.Is(err, roombroker.Code("credentials_rejected")) || errors.Is(err, roombroker.Code("bootstrap_auth_failed"))
}
