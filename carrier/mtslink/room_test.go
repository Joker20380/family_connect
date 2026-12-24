package mtslink

import "testing"

func TestLinks(test *testing.T) {
	for link, meeting := range map[string]string{
		"https://my.mts-link.ru/j/7001/9002":                  "9002",
		"https://my.mts-link.ru/j/7001/9002/session/8000":     "9002",
		"https://my.mts-link.ru/j/7001/9002/stream-new/8000":  "9002",
		"https://my.mts-link.ru/j/7001/9002/":                 "",
		"https://my.mts-link.ru/j/7001/9002/session/":         "",
		"https://my.mts-link.ru/j/7001/9002/record/8000":      "",
		"https://my.mts-link.ru/j/7001":                       "",
		"https://my.mts-link.ru/j/7001/meeting":               "",
		"https://my.mts-link.ru/j/7001/9002?a=b":              "",
		"https://my.mts-link.ru/j/7001/9002#a":                "",
		"https://my.mts-link.ru/j/7001/9002#":                 "",
		"https://my.mts-link.ru/j/7001/%39002":                "",
		"https://my.mts-link.ru:8443/j/7001/9002":             "",
		"https://guest@my.mts-link.ru/j/7001/9002":            "",
		"https://my.mts-link.ru.example.org/j/7001/9002":      "",
		"https://telemost.yandex.ru/j/7001/9002":              "",
		"http://my.mts-link.ru/j/7001/9002":                   "",
		"https://my.mts-link.ru/j/7001/123456789012345678901": "",
		"": "",
	} {
		room, known := ParseRoom(link)
		if known != (meeting != "") || room.meeting != meeting {
			test.Errorf("%q is %+v, %v", link, room, known)
		}
		if known && room.String() != "https://my.mts-link.ru/j/7001/9002" {
			test.Errorf("%q becomes %q", link, room)
		}
	}
}
