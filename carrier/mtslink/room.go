// Package mtslink carries the packets of a MESH session through a meeting of
// МТС Линк, as the video that its guests show each other. A meeting that the
// owner has made permanent has one link for good and lets guests in without an
// account, so neither end needs one.
//
// The service was never documented for this. What it takes and passes on was
// measured by the authors of olcrtc, see DEPENDENCIES.md.
package mtslink

import (
	"net/url"
	"strings"
)

// The addresses of the service: its links and what a browser on them asks.
const (
	linkHost    = "my.mts-link.ru"
	gatewayHost = "gw.mts-link.ru"
)

// Room is a meeting that anybody may enter who has its link.
type Room struct{ owner, meeting string }

// ParseRoom reads a link as the service or a browser on its page shows it.
func ParseRoom(link string) (Room, bool) {
	address, err := url.Parse(link)
	if err != nil || address.Scheme != "https" || address.Host != linkHost || address.User != nil || address.RawPath != "" ||
		address.RawQuery != "" || address.ForceQuery || address.Fragment != "" || strings.HasSuffix(link, "#") {
		return Room{}, false
	}
	parts := strings.Split(address.Path, "/") // of /j/owner/meeting, once inside also of /j/owner/meeting/session/number
	if len(parts) == 6 && (parts[4] == "session" || parts[4] == "stream-new") && number(parts[5]) {
		parts = parts[:4]
	}
	if len(parts) != 4 || parts[0] != "" || parts[1] != "j" || !number(parts[2]) || !number(parts[3]) {
		return Room{}, false
	}
	return Room{parts[2], parts[3]}, true
}

// String is the link that both ends know the meeting by, however it was given.
func (room Room) String() string {
	return "https://" + linkHost + "/j/" + room.owner + "/" + room.meeting
}

func number(text string) bool {
	return text != "" && len(text) <= 20 && strings.Trim(text, "0123456789") == ""
}
