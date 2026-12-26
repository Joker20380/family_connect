package wholedevice

import (
	"bytes"
	"slices"
	"strings"
	"testing"
	"testing/synctest"
	"time"

	"github.com/Joker20380/family_connect/carrier/roombroker"
)

const place = "https://my.mts-link.ru/j/100/1"

func TestNotesLeadTheNextProcessToTheMeetings(test *testing.T) {
	forget()
	defer forget()
	for _, told := range []*roombroker.Meetings{nil, {Links: []string{place, place + "2"}, First: true, UDP: true}} {
		session := Attach(test.Context(), shortPlane{over: make(chan struct{})}, nil)
		session.meetings = told
		raw := session.MeetingNotes()
		known := remember(raw)
		if told == nil {
			if known != nil {
				test.Fatalf("a gateway that waits nowhere is looked for: %s", raw)
			}
		} else if known == nil || !slices.Equal(known.Links, told.Links) || !known.First || !known.UDP {
			test.Fatalf("%s", raw)
		}
		session.Close()
		if !bytes.Equal(raw, session.MeetingNotes()) {
			test.Fatal("the notes change although nothing has happened")
		}
	}
}

// The application takes the notes as soon as it sees that the session is over,
// which may be before the end has been looked at.
func TestNotesOfASessionThatIsOverTellOfItsEnd(test *testing.T) {
	synctest.Test(test, func(test *testing.T) {
		forget()
		defer forget()
		session := Attach(test.Context(), shortPlane{over: make(chan struct{})}, nil)
		session.watched = make(chan struct{})
		session.MeetingNotes()
		session.Close()
		taken := make(chan []byte, 1)
		go func() { taken <- session.MeetingNotes() }()
		synctest.Wait()
		if len(taken) != 0 {
			test.Fatal("the notes are taken before the end is remembered")
		}
		lately.Lock()
		lately.Broken = time.Now()
		lately.Unlock()
		close(session.watched)
		raw := <-taken
		forget()
		if remember(raw); !lately.Broken.Equal(time.Now()) {
			test.Fatalf("the end is not in %s", raw)
		}
	})
}

func TestNotesThatCannotBeReadAreAsGoodAsNone(test *testing.T) {
	link := `"links":["` + place + `"]`
	for name, raw := range map[string]string{
		"nothing": "", "no object": "[]", "cut off": `{` + link, "two of them": `{` + link + `} {}`, "of a later version": `{` + link + `,"more":1}`,
		"another service": `{"links":["https://example.com/j/100/1"]}`, "without links": `{"links":[]}`, "a wrong time": `{` + link + `,"lately":{"at":"now"}}`,
		"too long": `{` + link + strings.Repeat(" ", MaxMeetingNotes) + `}`,
	} {
		if known := remember([]byte(raw)); known != nil {
			test.Error(name, " has been read")
		}
	}
	if remember([]byte(`{`+link+`}`)) == nil {
		test.Fatal("notes without a memory have not been read")
	}
}

func TestNotesFromTheFutureLeaveOnlyTheLinks(test *testing.T) {
	synctest.Test(test, func(test *testing.T) {
		forget()
		defer forget()
		session := Attach(test.Context(), shortPlane{over: make(chan struct{})}, nil)
		defer session.Close()
		session.meetings = &roombroker.Meetings{Links: []string{place}}
		now := time.Now()
		for _, item := range []struct {
			memory
			kept bool
		}{
			{memory{Meeting: true, At: now, Waited: now, Broken: now, Pause: now.Add(meetingPause)}, true},
			{memory{At: now.Add(time.Minute)}, false},
			{memory{At: now, Waited: now.Add(time.Minute)}, false},
			{memory{At: now, Broken: now.Add(time.Minute)}, false},
			{memory{At: now, Pause: now.Add(meetingPause + time.Minute)}, false},
		} {
			lately.memory = item.memory
			raw := session.MeetingNotes()
			forget()
			if remember(raw) == nil {
				test.Fatal("the links are lost")
			}
			if kept := !lately.At.IsZero(); kept != item.kept || kept && !(lately.Meeting && lately.At.Equal(now) && lately.Waited.Equal(now) && lately.Broken.Equal(now) && lately.Pause.Equal(now.Add(meetingPause))) {
				test.Fatalf("%+v", lately.memory)
			}
		}
	})
}
