package wholedevice

import (
	"bytes"
	"context"
	"encoding/json"
	"io"
	"time"

	"github.com/Joker20380/family_connect/carrier/roombroker"
	"github.com/Joker20380/family_connect/carrier/underlay"
)

// MaxMeetingNotes is the size of what a device keeps of the meetings.
const MaxMeetingNotes = 8192

// notes is what a device keeps of the meetings of its gateway if its next
// session may have a process of its own: where they are, and what it has seen
// of its two ways.
type notes struct {
	roombroker.Meetings
	Lately memory `json:"lately"`
}

// OpenProvisionedWithNotes is OpenProvisionedThrough for a device that keeps
// what MeetingNotes of its last session has returned. In the beginning there
// are none, and notes that cannot be read are as good as none.
func OpenProvisionedWithNotes(ctx context.Context, raw, directoryRaw, meetingNotes []byte, network *underlay.Network, event func(string)) (*Session, error) {
	return OpenProvisionedThrough(ctx, raw, directoryRaw, remember(meetingNotes), network, event)
}

func remember(raw []byte) *roombroker.Meetings {
	var notes notes
	decoder := json.NewDecoder(bytes.NewReader(raw))
	decoder.DisallowUnknownFields()
	if len(raw) > MaxMeetingNotes || decoder.Decode(&notes) != nil || decoder.Decode(new(any)) != io.EOF {
		return nil
	}
	if notes.Lately.possible(time.Now()) {
		lately.Lock()
		lately.memory = notes.Lately
		lately.Unlock()
	}
	if !notes.Meetings.Valid() {
		return nil
	}
	return &notes.Meetings
}

// MeetingNotes returns what the device keeps for its next session. It changes
// once more when this one ends.
func (session *Session) MeetingNotes() []byte {
	if session.watched != nil && session.Failed() {
		<-session.watched
	}
	var notes notes
	if session.meetings != nil {
		notes.Meetings = *session.meetings
	}
	lately.Lock()
	notes.Lately = lately.memory
	lately.Unlock()
	raw, _ := json.Marshal(notes)
	return raw
}
