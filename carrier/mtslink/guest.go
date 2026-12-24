package mtslink

import (
	"context"
	"crypto/rand"
	"encoding/hex"
	"encoding/json"
	"errors"
	"io"
	"net/http"
	"net/url"
	"strconv"
	"strings"
	"time"
)

const (
	// guestName is what every guest is called. A meeting shows the service
	// nothing about who meets in it.
	guestName = "Гость"
	userAgent = "Mozilla/5.0 (X11; Linux x86_64; rv:149.0) Gecko/20100101 Firefox/149.0"

	answerLimit = 1 << 20
	lastTime    = 5 * time.Second
)

var (
	errAnswer  = errors.New("unusable answer")
	errRefused = errors.New("refused")
)

// Failure tells at which step an entry into a meeting has failed. It repeats
// nothing that would let others act as the guest.
type Failure struct {
	Step   string
	Status int // of the answer, if there was one
	cause  error
}

func (failure *Failure) Error() string {
	text := "mtslink: " + failure.Step + " failed"
	if failure.Status != 0 {
		text += " with " + strconv.Itoa(failure.Status)
	}
	return text + ": " + failure.cause.Error()
}

func (failure *Failure) Unwrap() error { return failure.cause }

// guest is one entry into a meeting. With what the service gives out for it
// anybody could act as this guest, so none of it goes into an error.
type guest struct {
	client     *http.Client
	room       Room
	cookies    string
	session    string // the number under which the meeting goes on
	user       string
	server     string // which passes the media on
	ticket     string // to join with
	conference string // what this guest publishes
	key        string // to publish with
	peer       string // the guest's name on the server
}

// call asks the service for something. The answer is JSON or, if it goes into
// a string, whatever it is.
func (guest *guest) call(ctx context.Context, step, method, address, kind, body string, answer any) ([]*http.Cookie, error) {
	request, err := http.NewRequestWithContext(ctx, method, address, strings.NewReader(body))
	if err != nil {
		return nil, &Failure{Step: step, cause: errAnswer} // An earlier one makes no address.
	}
	request.Header.Set("User-Agent", userAgent)
	request.Header.Set("Accept", "*/*")
	request.Header.Set("Origin", "https://"+linkHost)
	request.Header.Set("Referer", "https://"+linkHost+"/")
	if kind != "" {
		request.Header.Set("Content-Type", kind)
	}
	if guest.cookies != "" && request.URL.Host == gatewayHost {
		request.Header.Set("Cookie", guest.cookies)
	}
	response, err := guest.client.Do(request)
	if err != nil {
		if outer := new(url.Error); errors.As(err, &outer) {
			err = outer.Err // without the address, which has the ticket in it
		}
		return nil, &Failure{Step: step, cause: err}
	}
	defer response.Body.Close()
	raw, err := io.ReadAll(io.LimitReader(response.Body, answerLimit))
	switch {
	case response.StatusCode/100 != 2:
		err = errRefused
		if reason := printable(raw); step == stepJoin && reason != "" {
			err = errors.New(reason) // It is about the offer.
		}
	case err != nil || answer == nil:
	default:
		if text, plain := answer.(*string); plain {
			*text = string(raw)
		} else if json.Unmarshal(raw, answer) != nil {
			err = errAnswer
		}
	}
	if err != nil {
		return nil, &Failure{step, response.StatusCode, err}
	}
	return response.Cookies(), nil
}

// The steps of an entry, as a Failure names them.
const (
	stepMeeting    = "MEETING"
	stepLogin      = "LOGIN"
	stepServer     = "SERVER"
	stepConference = "CONFERENCE"
	stepTicket     = "TICKET"
	stepJoin       = "JOIN"
	stepMedia      = "MEDIA"
)

// enter does what the page of the service does between a link and the media.
func enter(ctx context.Context, client *http.Client, room Room) (*guest, error) {
	const form = "application/x-www-form-urlencoded"
	const gateway = "https://" + gatewayHost + "/api/"
	guest := &guest{client: client, room: room}
	var meeting struct {
		Sessions []struct {
			ID json.Number `json:"id"`
		} `json:"eventSessions"`
	}
	if _, err := guest.call(ctx, stepMeeting, http.MethodGet, gateway+"event/"+room.meeting, "", "", &meeting); err != nil {
		return nil, err
	}
	if len(meeting.Sessions) == 0 || !number(meeting.Sessions[0].ID.String()) {
		return nil, &Failure{Step: stepMeeting, cause: errAnswer}
	}
	guest.session = meeting.Sessions[0].ID.String()

	var login struct {
		Accepted      bool `json:"isAccepted"`
		Participation struct {
			User struct {
				ID json.Number `json:"id"`
			} `json:"user"`
		} `json:"participation"`
	}
	name := url.Values{"nickname": {guestName}, "name": {""}, "secondName": {""}, "phone": {""}}
	cookies, err := guest.call(ctx, stepLogin, http.MethodPost, gateway+"eventsessions/"+guest.session+"/guestlogin", form, name.Encode(), &login)
	if err != nil {
		return nil, err
	}
	guest.user = login.Participation.User.ID.String()
	if !login.Accepted {
		return nil, &Failure{Step: stepLogin, cause: errRefused}
	}
	if !number(guest.user) {
		return nil, &Failure{Step: stepLogin, cause: errAnswer}
	}
	var pairs []string
	for _, cookie := range cookies {
		pairs = append(pairs, cookie.Name+"="+cookie.Value)
	}
	guest.cookies = strings.Join(pairs, "; ")

	// The rest does not depend on each other.
	calls := [...]func() error{
		func() error {
			var configuration struct {
				Server string `json:"rtcServer"`
			}
			if _, err := guest.call(ctx, stepServer, http.MethodGet, gateway+"eventsession/"+guest.session+"/configuration", "", "", &configuration); err != nil {
				return err
			}
			if guest.server = configuration.Server; !mediaHost(guest.server) {
				return &Failure{Step: stepServer, cause: errAnswer}
			}
			return nil
		},
		func() error {
			var conference struct {
				ID  json.Number `json:"id"`
				Key string      `json:"privateKey"`
			}
			if _, err := guest.call(ctx, stepConference, http.MethodPost, gateway+"eventsessions/"+guest.session+"/conferences", form, "hasAudio=false&hasVideo=true", &conference); err != nil {
				return err
			}
			if guest.conference, guest.key = conference.ID.String(), conference.Key; !number(guest.conference) || guest.key == "" {
				return &Failure{Step: stepConference, cause: errAnswer}
			}
			return nil
		},
		func() error {
			var ticket struct {
				Data struct {
					Ticket string `json:"joinToken"`
				} `json:"data"`
			}
			if _, err := guest.call(ctx, stepTicket, http.MethodGet, gateway+"eventsessions/"+guest.session+"/join-token", "", "", &ticket); err != nil {
				return err
			}
			if guest.ticket = ticket.Data.Ticket; guest.ticket == "" {
				return &Failure{Step: stepTicket, cause: errAnswer}
			}
			return nil
		},
	}
	failures := make(chan error, len(calls))
	for _, call := range calls {
		go func() { failures <- call() }()
	}
	for range calls {
		if failure := <-failures; err == nil {
			err = failure
		}
	}
	if err != nil {
		guest.leave()
		return nil, err
	}
	return guest, nil
}

// join offers the media to the server and returns its answer. The player is
// the line of the offer for the sound of the meeting.
func (guest *guest) join(ctx context.Context, offer, player string) (string, error) {
	device := hexadecimal(16)
	query := url.Values{"userId": {guest.user}, "joinToken": {guest.ticket}, "disableRecording": {"true"}, "userName": {guestName},
		"publishToken": {guest.key}, "did": {device}, "pid": {device[1:] + device[:1]}, "twcc": {"true"}, "originMid": {player}, "preferredPublishCodec": {"vp9"}}
	var answer string
	if _, err := guest.call(ctx, stepJoin, http.MethodPost, "https://"+guest.server+"/rtc/room/"+guest.session+"/join?"+query.Encode(), "application/sdp", offer, &answer); err != nil {
		return "", err
	}
	if !strings.HasPrefix(answer, "v=0") {
		return "", &Failure{Step: stepJoin, cause: errAnswer}
	}
	for line := range strings.Lines(answer) {
		if peer, found := strings.CutPrefix(line, "s="); found {
			guest.peer = strings.TrimSpace(peer)
			break
		}
	}
	return answer, nil
}

// settle is what the page of the service calls once it has joined. Nothing is
// known to depend on it, so nothing waits for it.
func (guest *guest) settle() {
	go guest.last(stepJoin, http.MethodPost, "https://"+guest.server+"/rtc/peer/"+url.PathEscape(guest.peer)+"/pin", "application/json", `{"streams":[""]}`)
}

// leave takes back what the guest was going to publish. The service does so by
// itself only after the guest was on the server.
func (guest *guest) leave() {
	if number(guest.conference) {
		go guest.last(stepConference, http.MethodDelete, "https://"+gatewayHost+"/api/conferences/"+guest.conference, "", "")
	}
}

// last makes a call that outlives the entry.
func (guest *guest) last(step, method, address, kind, body string) {
	ctx, cancel := context.WithTimeout(context.Background(), lastTime)
	defer cancel()
	_, _ = guest.call(ctx, step, method, address, kind, body, nil)
}

// mediaHost reports whether the name is that of a server of the service.
func mediaHost(name string) bool {
	return strings.Trim(name, "abcdefghijklmnopqrstuvwxyz0123456789-.") == "" && (strings.HasSuffix(name, ".mts-link.ru") || strings.HasSuffix(name, ".webinar.ru"))
}

func hexadecimal(digits int) string {
	raw := make([]byte, digits/2)
	rand.Read(raw)
	return hex.EncodeToString(raw)
}

// printable is the beginning of a text without anything that a terminal would
// not simply show.
func printable(raw []byte) string {
	text := strings.Map(func(letter rune) rune {
		if letter < ' ' || letter > '~' {
			return -1
		}
		return letter
	}, string(raw[:min(len(raw), 1000)]))
	return text[:min(len(text), 200)]
}
