package wholedevice

import (
	"context"
	"errors"
	"slices"
	"sync/atomic"
	"testing"
	"testing/synctest"
	"time"

	"github.com/Joker20380/family_connect/carrier/roombroker"
	"github.com/Joker20380/family_connect/carrier/sessiondiag"
	"github.com/Joker20380/family_connect/carrier/startupdiag"
)

// road is a way to a gateway that takes its time.
type road struct {
	misses  time.Duration // until it tells that the gateway is not there yet, if it does
	answers time.Duration // and from then until the gateway answers
	silent  error         // or this happens instead
	opens   time.Duration // until it gives the device a session
	refuses error         // or this happens instead
	turns   int           // how often the road leads there again

	running, waiting, finds atomic.Int32
}

func (road *road) again() bool {
	road.turns--
	return road.turns >= 0
}

func (road *road) pass(ctx context.Context, took time.Duration, stage string, failure error) error {
	select {
	case <-ctx.Done():
		failure = ctx.Err()
	case <-time.After(took):
	}
	startupdiag.Failure(ctx, stage, failure)
	return failure
}

func (road *road) find(ctx context.Context, _ <-chan struct{}, missed func(error), event func(string)) (*answer, error) {
	road.finds.Add(1)
	road.running.Add(1)
	defer road.running.Add(-1)
	event("looking")
	if road.misses > 0 {
		time.Sleep(road.misses)
		missed(errAway)
	}
	if err := road.pass(ctx, road.answers, "SEED_CONNECT", road.silent); err != nil {
		return nil, err
	}
	road.waiting.Add(1)
	return &answer{drop: func() { road.waiting.Add(-1) }, open: func() (*Session, error) {
		road.waiting.Add(-1)
		road.running.Add(1)
		defer road.running.Add(-1)
		event("opening")
		if err := road.pass(ctx, road.opens, "DEDICATED_AUTH", road.refuses); err != nil {
			return nil, err
		}
		event("open")
		return Attach(ctx, shortPlane{over: make(chan struct{})}, nil), nil
	}}, nil
}

const forever = 45 * time.Second

var (
	errAway    = errors.New("not there")
	errSilent  = context.DeadlineExceeded
	errBusy    = roombroker.Code("exchange_closed")
	errRefused = roombroker.Code("bootstrap_auth_failed")
)

// forget makes a device begin as if it had never had a session.
func forget() {
	lately.Lock()
	defer lately.Unlock()
	lately.memory = memory{}
}

func TestDeviceTakesTheWayThatLeadsToTheGateway(test *testing.T) {
	const usual, second = "usual", "second"
	for _, item := range []struct {
		name          string
		usual, second *road
		secondFirst   bool
		winner        string
		took          time.Duration
		err           error
		stage, cause  string
	}{
		{name: "the usual way works", usual: &road{answers: 2 * time.Second, opens: 2 * time.Second}, second: &road{},
			winner: usual, took: 4 * time.Second},
		{name: "nobody answers on it", usual: &road{answers: forever, silent: errSilent}, second: &road{answers: time.Second, opens: time.Second},
			winner: second, took: 7 * time.Second},
		{name: "it is closed", usual: &road{answers: time.Second, silent: errSilent}, second: &road{answers: time.Second, opens: time.Second},
			winner: second, took: 3 * time.Second, stage: "SEED_CONNECT", cause: "DEADLINE"},
		{name: "it is slow", usual: &road{answers: 6 * time.Second, opens: time.Second}, second: &road{answers: 2 * time.Second, opens: time.Second},
			winner: usual, took: 7 * time.Second},
		{name: "it is a little slower", usual: &road{answers: 6 * time.Second, opens: time.Second}, second: &road{answers: 500 * time.Millisecond, opens: 2 * time.Second},
			winner: second, took: 7500 * time.Millisecond},
		{name: "the other one has no place", usual: &road{answers: 6 * time.Second, opens: time.Second}, second: &road{answers: 500 * time.Millisecond, opens: 2 * time.Second, refuses: errBusy},
			winner: usual, took: 8500 * time.Millisecond},
		{name: "the session does not come", usual: &road{answers: time.Second, opens: forever, refuses: errSilent}, second: &road{answers: time.Second, opens: time.Second},
			winner: second, took: 12 * time.Second, stage: "DEDICATED_CONNECT", cause: "DEADLINE"},
		{name: "the session comes late", usual: &road{answers: time.Second, opens: 12 * time.Second}, second: &road{answers: forever, silent: errSilent},
			winner: usual, took: 13 * time.Second},
		{name: "it does not come at all", usual: &road{answers: time.Second, opens: forever, refuses: errSilent}, second: &road{answers: time.Second, opens: time.Second, refuses: errBusy},
			took: 12 * time.Second, err: roombroker.Code("bootstrap_connect_timeout"), stage: "DEDICATED_CONNECT", cause: "DEADLINE"},
		{name: "the gateway is busy", usual: &road{answers: time.Second, opens: time.Second, refuses: errBusy}, second: &road{answers: time.Second, opens: time.Second, refuses: errBusy, turns: 1},
			took: 6 * time.Second, err: errBusy, stage: "DEDICATED_AUTH", cause: "EXCHANGE_CLOSED"},
		{name: "the device is refused", usual: &road{answers: time.Second, opens: time.Second, refuses: errRefused}, second: &road{},
			took: 2 * time.Second, err: errRefused, stage: "DEDICATED_AUTH", cause: "UNKNOWN"},
		{name: "the device is refused elsewhere", usual: &road{answers: forever, silent: errSilent}, second: &road{answers: time.Second, opens: time.Second, refuses: errRefused},
			took: 7 * time.Second, err: errRefused, stage: "FAMILY_AUTH", cause: "UNKNOWN"},
		{name: "everything is closed", usual: &road{answers: 3 * time.Second, silent: errBusy}, second: &road{answers: time.Second, silent: errSilent},
			took: 4 * time.Second, err: errBusy, stage: "SEED_CONNECT", cause: "EXCHANGE_CLOSED"},
		{name: "the gateway prefers the other one", usual: &road{}, second: &road{answers: time.Second, opens: time.Second}, secondFirst: true,
			winner: second, took: 2 * time.Second},
		{name: "which is closed", usual: &road{answers: time.Second, opens: time.Second}, second: &road{answers: time.Second, silent: errSilent}, secondFirst: true,
			winner: usual, took: 3 * time.Second},
		{name: "which is empty", usual: &road{answers: time.Second, opens: time.Second}, second: &road{misses: time.Second, answers: forever, silent: errSilent}, secondFirst: true,
			winner: usual, took: 3 * time.Second},
		{name: "which is empty for a moment", usual: &road{answers: 3 * time.Second, opens: time.Second}, second: &road{misses: time.Second, answers: 2 * time.Second, opens: time.Second}, secondFirst: true,
			winner: second, took: 4 * time.Second},
		{name: "which is silent", usual: &road{answers: time.Second, opens: time.Second}, second: &road{answers: forever, silent: errSilent}, secondFirst: true,
			winner: usual, took: 7 * time.Second},
		{name: "which is slow", usual: &road{answers: 3 * time.Second, opens: time.Second}, second: &road{answers: 6 * time.Second, opens: time.Second}, secondFirst: true,
			winner: second, took: 7 * time.Second},
		{name: "which has no place", usual: &road{answers: 1500 * time.Millisecond, opens: time.Second}, second: &road{answers: time.Second, opens: time.Second, refuses: errBusy, turns: 1}, secondFirst: true,
			winner: usual, took: 5 * time.Second},
		{name: "which refuses the device", usual: &road{}, second: &road{answers: time.Second, opens: time.Second, refuses: errRefused}, secondFirst: true,
			took: 2 * time.Second, err: errRefused, stage: "FAMILY_AUTH", cause: "UNKNOWN"},
		{name: "which is closed as well", usual: &road{answers: 3 * time.Second, silent: errBusy}, second: &road{answers: time.Second, silent: errSilent}, secondFirst: true,
			took: 4 * time.Second, err: errBusy, stage: "SEED_CONNECT", cause: "EXCHANGE_CLOSED"},
	} {
		test.Run(item.name, func(test *testing.T) {
			synctest.Test(test, func(test *testing.T) {
				forget()
				ctx, cancel := context.WithCancel(startupdiag.Start(test.Context(), 1))
				defer cancel()
				var steps []string
				began := time.Now()
				session, err := race(ctx, item.usual, item.second, item.secondFirst, func(step string) { steps = append(steps, step) })
				took := time.Since(began)
				startupdiag.Complete(ctx, err)
				if !errors.Is(err, item.err) || took != item.took {
					test.Fatalf("%v after %v", err, took)
				}
				status, stage, cause := "SUCCEEDED", item.stage, item.cause
				if err != nil {
					status = "FAILED"
				} else if stage == "" {
					stage, cause = "STARTUP", "NONE"
				}
				meeting := "KNOWN"
				if item.winner == second {
					meeting = "USED"
				} else if item.second.finds.Load() > 0 {
					meeting = "TRIED"
				}
				if result := startupdiag.Snapshot(ctx); result.Status != status || result.Stage != stage || result.Cause != cause || result.Meeting != meeting {
					test.Fatalf("%+v", *result)
				}
				if err == nil {
					if winner := map[bool]string{false: usual, true: second}[lately.Meeting]; winner != item.winner {
						test.Fatal("the session came on the other way")
					}
					if session.Failed() || !slices.Equal(steps, []string{"looking", "opening", "open"}) {
						test.Fatal(steps)
					}
					session.Close()
				}
				for _, road := range []*road{item.usual, item.second} {
					if road.running.Load() != 0 || road.waiting.Load() != 0 {
						test.Fatal("something goes on after the end")
					}
				}
				if item.second.answers == 0 && item.second.finds.Load() != 0 {
					test.Fatal("the other way was taken without a need")
				}
			})
		})
	}
}

func TestDeviceRemembersTheWayThatWorked(test *testing.T) {
	synctest.Test(test, func(test *testing.T) {
		forget()
		start := func(usual, second *road) time.Duration {
			began := time.Now()
			session, err := race(test.Context(), usual, second, false, func(string) {})
			if err != nil {
				test.Fatal(err)
			}
			defer session.Close()
			return time.Since(began)
		}
		closed := func() (*road, *road) {
			return &road{answers: forever, silent: errSilent}, &road{answers: time.Second, opens: time.Second}
		}
		for _, step := range []struct {
			after, took time.Duration
		}{{0, 7 * time.Second}, {time.Minute, 2 * time.Second}, {50 * time.Minute, 2 * time.Second}, {2 * time.Hour, 7 * time.Second}} {
			time.Sleep(step.after)
			if took := start(closed()); took != step.took {
				test.Fatalf("%v after a pause of %v", took, step.after)
			}
		}
		// Telemost is open again and was faster.
		if took := start(&road{answers: time.Second, opens: time.Second}, &road{answers: 3 * time.Second}); took != 2*time.Second {
			test.Fatal(took)
		}
		if took := start(closed()); took != 7*time.Second {
			test.Fatal(took)
		}
	})
}

// A device goes back to the meetings that its gateway prefers as soon as they
// work, and does not wait time and again for those that are silent.
func TestPreferredMeetingsKeepTheirRank(test *testing.T) {
	synctest.Test(test, func(test *testing.T) {
		forget()
		const usual, meeting = false, true
		silent := func() *road { return &road{answers: forever, silent: errSilent} }
		closed := func() *road { return &road{answers: time.Second, silent: errAway} }
		answering := func(after time.Duration) *road { return &road{answers: after, opens: time.Second} }
		for number, step := range []struct {
			after  time.Duration
			second *road
			took   time.Duration
			winner bool
		}{
			{0, answering(2 * time.Second), 3 * time.Second, meeting},
			{time.Minute, silent(), 7 * time.Second, usual},
			{time.Minute, silent(), 2 * time.Second, usual},
			{time.Minute, answering(1500 * time.Millisecond), 2 * time.Second, usual},
			{time.Hour, answering(3 * time.Second), 4 * time.Second, meeting},
			{time.Minute, closed(), 3 * time.Second, usual},
			{time.Minute, closed(), 2 * time.Second, usual},
			{time.Minute, answering(3 * time.Second), 4 * time.Second, meeting},
			{time.Minute, answering(3 * time.Second), 4 * time.Second, meeting},
			{time.Minute, silent(), 7 * time.Second, usual},
			{2 * time.Hour, silent(), 7 * time.Second, usual},
		} {
			time.Sleep(step.after)
			telemost, began := answering(time.Second), time.Now()
			session, err := race(test.Context(), telemost, step.second, true, func(string) {})
			if err != nil {
				test.Fatal(err)
			}
			if took := time.Since(began); took != step.took || lately.Meeting != step.winner {
				test.Fatal("start ", number, " took ", took, ", in a meeting: ", lately.Meeting)
			}
			session.Close()
		}
	})
}

func TestMeetingsWhereSessionsFallSilentComeSecond(test *testing.T) {
	const usual, meeting = false, true
	type session struct {
		way    bool
		lasts  time.Duration
		closed bool // by the device
	}
	for _, item := range []struct {
		name     string
		sessions []session // one at once after the other
		first    bool      // what the device begins with then
	}{
		{"a session that lasts", []session{{meeting, time.Hour, false}}, meeting},
		{"one that does not", []session{{meeting, 40 * time.Second, false}}, usual},
		{"one that the device closes", []session{{meeting, 40 * time.Second, true}}, meeting},
		{"two that do not last long", []session{{meeting, 5 * time.Minute, false}, {meeting, 5 * time.Minute, false}}, usual},
		{"two that do", []session{{meeting, 5 * time.Minute, false}, {meeting, 20 * time.Minute, false}}, meeting},
		{"none lasts, not even in Telemost", []session{{meeting, 40 * time.Second, false}, {usual, 40 * time.Second, false}}, meeting},
		{"one that lasts in Telemost", []session{{meeting, 40 * time.Second, false}, {usual, 10 * time.Minute, true}}, usual},
	} {
		check := func(test *testing.T, next func(*Session)) {
			synctest.Test(test, func(test *testing.T) {
				forget()
				defer forget()
				for _, session := range item.sessions {
					plane := shortPlane{over: make(chan struct{})}
					attached := Attach(test.Context(), plane, nil)
					attached.diagnostic = func() sessiondiag.Report { return sessiondiag.Report{ReliableTerminal: "recovery_exhausted"} }
					lately.Meeting, lately.At = session.way, time.Now() // as race leaves it
					watch(attached, session.way)
					time.Sleep(session.lasts)
					if session.closed {
						attached.Close()
					} else {
						plane.Close()
						<-attached.ctx.Done()
					}
					next(attached)
				}
				begin := func() bool {
					session, err := race(test.Context(), &road{answers: time.Second}, &road{answers: time.Second / 2}, true, func(string) {})
					if err != nil {
						test.Fatal(err)
					}
					session.Close()
					next(session)
					return lately.Meeting
				}
				if begin() != item.first {
					test.Fatal("the device has begun on the other way")
				}
				time.Sleep(max(meetingPause, memoryTime))
				if begin() != meeting {
					test.Fatal("the meetings never come first again")
				}
			})
		}
		test.Run(item.name, func(test *testing.T) { check(test, func(*Session) { synctest.Wait() }) })
		test.Run(item.name+", each in a process of its own", func(test *testing.T) {
			check(test, func(session *Session) {
				kept := session.MeetingNotes()
				synctest.Wait()
				forget()
				remember(kept)
			})
		})
	}
}

func TestCancelledRaceLeavesNothing(test *testing.T) {
	for _, after := range []time.Duration{time.Second, 5500 * time.Millisecond, 6500 * time.Millisecond, 15 * time.Second} {
		synctest.Test(test, func(test *testing.T) {
			forget()
			ctx, cancel := context.WithTimeout(startupdiag.Start(test.Context(), 1), after)
			defer cancel()
			usual, second := &road{answers: 6 * time.Second, opens: forever}, &road{answers: time.Second, opens: forever, turns: 3}
			began := time.Now()
			session, err := race(ctx, usual, second, false, func(string) {})
			if session != nil || err == nil || time.Since(began) != after {
				test.Fatal(session, err, time.Since(began))
			}
			for _, road := range []*road{usual, second} {
				if road.running.Load() != 0 || road.waiting.Load() != 0 {
					test.Fatal("something goes on after the end")
				}
			}
		})
	}
}

// The failed way keeps its place in the diagnostics, but not after the start.
func TestLoserIsNotTakenForTheStart(test *testing.T) {
	synctest.Test(test, func(test *testing.T) {
		forget()
		ctx := startupdiag.Start(test.Context(), 1)
		session, err := race(ctx, &road{answers: forever, silent: errSilent}, &road{answers: time.Second, opens: time.Second}, false, func(string) {})
		if err != nil {
			test.Fatal(err)
		}
		defer session.Close()
		synctest.Wait() // The usual way has heard that it is over.
		if result := startupdiag.Snapshot(ctx); result.Status != "RUNNING" || result.Cause != "NONE" {
			test.Fatalf("%+v", *result)
		}
		startupdiag.Failure(ctx, "STARTUP", errBusy)
		if result := startupdiag.Snapshot(ctx); result.Status != "FAILED" || result.Cause != "EXCHANGE_CLOSED" {
			test.Fatalf("%+v", *result)
		}
	})
}
