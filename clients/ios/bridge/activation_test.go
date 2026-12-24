package bridge

import (
	"crypto/ed25519"
	"crypto/rand"
	"encoding/base64"
	"encoding/json"
	"errors"
	"strings"
	"testing"
	"time"
)

type activationLab struct {
	t       *testing.T
	anchor  ed25519.PublicKey
	signing ed25519.PrivateKey
	device  string
	now     time.Time
}

func newActivationLab(t *testing.T) *activationLab {
	t.Helper()
	public, private, err := ed25519.GenerateKey(rand.Reader)
	if err != nil {
		t.Fatal(err)
	}
	key := make([]byte, 32)
	key[0], key[31] = 7, 9
	return &activationLab{t: t, anchor: public, signing: private, device: base64.StdEncoding.EncodeToString(key),
		now: time.Unix(1_800_000_000, 0)}
}

func (lab *activationLab) grant(http string, sequence int64) map[string]any {
	return map[string]any{"version": 3, "devicePublicKey": lab.device, "sequence": sequence,
		"expiresAt": lab.now.Unix() + 3600, "server": "203.0.113.10", "port": 443,
		"id": "6ba7b810-9dad-41d1-80b4-00c04fd430c8", "publicKey": "", "serverName": "edge.example.org", "shortId": "",
		"xhttpPath": "/0123456789abcdef_-AZ/", "xhttpMode": "stream-one", "http": http}
}

func (lab *activationLab) sign(payload []byte) []byte {
	lab.t.Helper()
	signature := ed25519.Sign(lab.signing, append([]byte(activationDomain), payload...))
	text, err := json.Marshal(map[string]string{"payload": base64.StdEncoding.EncodeToString(payload),
		"signature": base64.StdEncoding.EncodeToString(signature)})
	if err != nil {
		lab.t.Fatal(err)
	}
	return text
}

func (lab *activationLab) file(grant map[string]any) []byte {
	lab.t.Helper()
	payload, err := json.Marshal(grant)
	if err != nil {
		lab.t.Fatal(err)
	}
	return lab.sign(payload)
}

func (lab *activationLab) accept(text []byte, previous map[string][]byte) (string, []byte, error) {
	return importActivation(text, lab.anchor, lab.device, previous, lab.now)
}

func TestActivationAcceptsBothKindsAndKeepsTheSignedFile(t *testing.T) {
	lab := newActivationLab(t)
	for http, kind := range map[string]string{"h2": "http2", "h3": "http3"} {
		grant := lab.grant(http, 5)
		grant["xhttpMode"] = map[string]string{"h2": "stream-one", "h3": "packet-up"}[http]
		got, record, err := lab.accept(lab.file(grant), nil)
		if err != nil || got != kind {
			t.Fatalf("%s: kind %q, %v", http, got, err)
		}
		// The record is the file itself in a fixed form: it opens again, at any later
		// time, and gives the same profile.
		profile, again, err := openActivation(record, lab.anchor, lab.device)
		if err != nil || string(again) != string(record) || profile.Kind() != kind || profile.Sequence != 5 ||
			profile.Server != "203.0.113.10" || profile.Port != 443 || *profile.Mode != grant["xhttpMode"] {
			t.Fatalf("%s: record does not reopen: %v", http, err)
		}
		if len(record) > MaxActivation || strings.ContainsAny(string(record), " \n") {
			t.Fatalf("%s: record is not compact", http)
		}
	}
}

func TestActivationRejectsWhatWasNotSignedForThisDevice(t *testing.T) {
	lab := newActivationLab(t)
	good := lab.file(lab.grant("h2", 1))
	other := make([]byte, 32)
	other[3] = 1
	_, foreign, _ := ed25519.GenerateKey(rand.Reader)
	stranger := *lab
	stranger.signing = foreign
	cases := map[string][]byte{
		"empty":            nil,
		"not json":         []byte("FC1-ABCDEF"),
		"array":            []byte(`[]`),
		"null":             []byte(`null`),
		"trailing data":    append(append([]byte{}, good...), []byte(` {}`)...),
		"extra field":      []byte(strings.Replace(string(good), `{`, `{"note":"x",`, 1)),
		"repeated field":   []byte(strings.Replace(string(good), `{`, `{"payload":"",`, 1)),
		"wrong case":       []byte(strings.Replace(string(good), `"payload"`, `"Payload"`, 1)),
		"foreign signer":   stranger.file(lab.grant("h2", 1)),
		"too large":        []byte(strings.Replace(string(good), `{`, `{`+strings.Repeat(" ", MaxActivation), 1)),
		"payload not text": []byte(`{"payload":1,"signature":"AA=="}`),
	}
	var parts map[string]string
	json.Unmarshal(good, &parts)
	cases["null signature"] = []byte(`{"payload":"` + parts["payload"] + `","signature":null}`)
	cases["null payload"] = []byte(`{"payload":null,"signature":"` + parts["signature"] + `"}`)
	cases["signature only"] = []byte(`{"signature":"` + parts["signature"] + `"}`)
	cases["payload not base64"] = []byte(`{"payload":"@@","signature":"` + parts["signature"] + `"}`)
	cases["short signature"] = []byte(`{"payload":"` + parts["payload"] + `","signature":"AAAA"}`)
	tampered := lab.grant("h2", 1)
	tampered["server"] = "203.0.113.11"
	payload, _ := json.Marshal(tampered)
	var envelope map[string]string
	json.Unmarshal(good, &envelope)
	envelope["payload"] = base64.StdEncoding.EncodeToString(payload)
	cases["changed after signing"], _ = json.Marshal(envelope)
	for name, text := range cases {
		if _, _, err := lab.accept(text, nil); !errors.Is(err, ErrActivation) {
			t.Errorf("%s: %v", name, err)
		}
	}
	if _, _, err := importActivation(good, lab.anchor, base64.StdEncoding.EncodeToString(other), nil, lab.now); !errors.Is(err, ErrActivation) {
		t.Errorf("another device: %v", err)
	}
	if _, _, err := importActivation(good, nil, lab.device, nil, lab.now); !errors.Is(err, ErrActivation) {
		t.Errorf("no anchor: %v", err)
	}
}

func TestActivationRejectsEveryMalformedGrantField(t *testing.T) {
	lab := newActivationLab(t)
	zero := base64.StdEncoding.EncodeToString(make([]byte, 32))
	cases := map[string]func(map[string]any){
		"version 4":           func(grant map[string]any) { grant["version"] = 4 },
		"version text":        func(grant map[string]any) { grant["version"] = "3" },
		"version fraction":    func(grant map[string]any) { grant["version"] = 3.5 },
		"zero device":         func(grant map[string]any) { grant["devicePublicKey"] = zero },
		"short device":        func(grant map[string]any) { grant["devicePublicKey"] = "AAAA" },
		"sequence zero":       func(grant map[string]any) { grant["sequence"] = 0 },
		"sequence too large":  func(grant map[string]any) { grant["sequence"] = int64(9007199254740992) },
		"sequence null":       func(grant map[string]any) { grant["sequence"] = nil },
		"expiry zero":         func(grant map[string]any) { grant["expiresAt"] = 0 },
		"expiry too large":    func(grant map[string]any) { grant["expiresAt"] = int64(253402300800) },
		"server name":         func(grant map[string]any) { grant["server"] = "edge.example.org" },
		"server IPv6":         func(grant map[string]any) { grant["server"] = "2001:db8::1" },
		"server loopback":     func(grant map[string]any) { grant["server"] = "127.0.0.1" },
		"server zero net":     func(grant map[string]any) { grant["server"] = "0.1.2.3" },
		"server multicast":    func(grant map[string]any) { grant["server"] = "224.0.0.1" },
		"server not canon":    func(grant map[string]any) { grant["server"] = "203.0.113.010" },
		"port zero":           func(grant map[string]any) { grant["port"] = 0 },
		"port too large":      func(grant map[string]any) { grant["port"] = 65536 },
		"id upper case":       func(grant map[string]any) { grant["id"] = "6BA7B810-9DAD-41D1-80B4-00C04FD430C8" },
		"id zero":             func(grant map[string]any) { grant["id"] = "00000000-0000-0000-0000-000000000000" },
		"id short":            func(grant map[string]any) { grant["id"] = "6ba7b810" },
		"reality key":         func(grant map[string]any) { grant["publicKey"] = "abc" },
		"reality key null":    func(grant map[string]any) { grant["publicKey"] = nil },
		"short id":            func(grant map[string]any) { grant["shortId"] = "01" },
		"short id null":       func(grant map[string]any) { grant["shortId"] = nil },
		"name upper case":     func(grant map[string]any) { grant["serverName"] = "Edge.example.org" },
		"name is address":     func(grant map[string]any) { grant["serverName"] = "203.0.113.10" },
		"name one label":      func(grant map[string]any) { grant["serverName"] = "localhost" },
		"name too long":       func(grant map[string]any) { grant["serverName"] = strings.Repeat("a.", 126) + "org" },
		"path short":          func(grant map[string]any) { grant["xhttpPath"] = "/abc/" },
		"path open":           func(grant map[string]any) { grant["xhttpPath"] = "/0123456789abcdef" },
		"path with query":     func(grant map[string]any) { grant["xhttpPath"] = "/0123456789abcdef?x=1/" },
		"path null":           func(grant map[string]any) { grant["xhttpPath"] = nil },
		"mode auto":           func(grant map[string]any) { grant["xhttpMode"] = "auto" },
		"mode stream-up":      func(grant map[string]any) { grant["xhttpMode"] = "stream-up" },
		"mode null":           func(grant map[string]any) { grant["xhttpMode"] = nil },
		"http 1.1":            func(grant map[string]any) { grant["http"] = "http/1.1" },
		"http null":           func(grant map[string]any) { grant["http"] = nil },
		"missing field":       func(grant map[string]any) { delete(grant, "shortId") },
		"unknown field":       func(grant map[string]any) { grant["flow"] = "" },
		"field in wrong case": func(grant map[string]any) { grant["Http"] = grant["http"]; delete(grant, "http") },
	}
	for name, change := range cases {
		grant := lab.grant("h3", 2)
		change(grant)
		if _, _, err := lab.accept(lab.file(grant), nil); !errors.Is(err, ErrActivation) {
			t.Errorf("%s: %v", name, err)
		}
	}
	// A signed payload with a repeated key or trailing data is not a grant either.
	payload, _ := json.Marshal(lab.grant("h3", 2))
	repeated := strings.Replace(string(payload), `{`, `{"port":8443,`, 1)
	for name, raw := range map[string]string{"repeated key": repeated, "trailing data": string(payload) + "{}", "array": "[3]"} {
		if _, _, err := lab.accept(lab.sign([]byte(raw)), nil); !errors.Is(err, ErrActivation) {
			t.Errorf("%s: %v", name, err)
		}
	}
}

func TestActivationOfOtherTransportsIsNamedUnsupported(t *testing.T) {
	lab := newActivationLab(t)
	for _, version := range []int{1, 2} {
		grant := lab.grant("h2", 1)
		grant["version"] = version
		delete(grant, "http")
		if _, _, err := lab.accept(lab.file(grant), nil); !errors.Is(err, ErrActivationUnsupported) {
			t.Errorf("version %d: %v", version, err)
		}
	}
}

func TestActivationImportDeadline(t *testing.T) {
	lab := newActivationLab(t)
	for name, offset := range map[string]int64{"already over": 0, "long over": -86400, "too far ahead": 604801} {
		grant := lab.grant("h2", 1)
		grant["expiresAt"] = lab.now.Unix() + offset
		if _, _, err := lab.accept(lab.file(grant), nil); !errors.Is(err, ErrActivationExpired) {
			t.Errorf("%s: %v", name, err)
		}
	}
	for name, offset := range map[string]int64{"last second": 1, "a week": 604800} {
		grant := lab.grant("h2", 1)
		grant["expiresAt"] = lab.now.Unix() + offset
		if _, _, err := lab.accept(lab.file(grant), nil); err != nil {
			t.Errorf("%s: %v", name, err)
		}
	}
	// The deadline is for accepting a file. What was accepted keeps working after it.
	_, record, err := lab.accept(lab.file(lab.grant("h2", 1)), nil)
	if err != nil {
		t.Fatal(err)
	}
	if _, _, err := openActivation(record, lab.anchor, lab.device); err != nil {
		t.Fatalf("kept record: %v", err)
	}
}

func TestActivationNeverGoesBack(t *testing.T) {
	lab := newActivationLab(t)
	_, kept, err := lab.accept(lab.file(lab.grant("h2", 5)), nil)
	if err != nil {
		t.Fatal(err)
	}
	previous := map[string][]byte{"http2": kept}
	if _, _, err := lab.accept(lab.file(lab.grant("h2", 4)), previous); !errors.Is(err, ErrActivationRollback) {
		t.Errorf("older number: %v", err)
	}
	changed := lab.grant("h2", 5)
	changed["port"] = 8443
	if _, _, err := lab.accept(lab.file(changed), previous); !errors.Is(err, ErrActivationRollback) {
		t.Errorf("same number, other content: %v", err)
	}
	if _, record, err := lab.accept(lab.file(lab.grant("h2", 5)), previous); err != nil || string(record) != string(kept) {
		t.Errorf("the same file again: %v", err)
	}
	if kind, _, err := lab.accept(lab.file(lab.grant("h2", 6)), previous); err != nil || kind != "http2" {
		t.Errorf("newer number: %v", err)
	}
	// The two kinds are numbered apart: an HTTP/3 file does not replace the HTTP/2 one.
	if kind, _, err := lab.accept(lab.file(lab.grant("h3", 1)), previous); err != nil || kind != "http3" {
		t.Errorf("other kind: %q, %v", kind, err)
	}
	// A kept record that cannot be read cannot say which number it had.
	for name, damaged := range map[string][]byte{"damaged": []byte("{"), "other kind": mustRecord(t, lab, "h3", 9)} {
		if _, _, err := lab.accept(lab.file(lab.grant("h2", 99)), map[string][]byte{"http2": damaged}); !errors.Is(err, ErrActivationRollback) {
			t.Errorf("%s: %v", name, err)
		}
	}
}

func mustRecord(t *testing.T, lab *activationLab, http string, sequence int64) []byte {
	t.Helper()
	_, record, err := lab.accept(lab.file(lab.grant(http, sequence)), nil)
	if err != nil {
		t.Fatal(err)
	}
	return record
}

func TestActivationAnchorIsTheShippedOne(t *testing.T) {
	if anchor := activationAnchor(); len(anchor) != ed25519.PublicKeySize {
		t.Fatal("activation anchor is not a key")
	}
	if _, _, err := ImportActivation(newActivationLab(t).file(map[string]any{"version": 3}), "", nil, time.Now()); !errors.Is(err, ErrActivation) {
		t.Fatalf("a file signed by a stranger: %v", err)
	}
}
