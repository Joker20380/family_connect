package bridge

import (
	"context"
	"crypto/ed25519"
	"crypto/sha256"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"io"
	"net/http"
	"net/http/httptest"
	"strings"
	"sync"
	"testing"
	"time"
)

const syntheticInvitation = "FC-0123-4567-89AB-CDEF-0123-4567-89AB-CDEF"

// friendsService is the part of the Friends access service these tests need: one
// invitation, single-use challenges and a real check of the signed binding.
type friendsService struct {
	mu         sync.Mutex
	test       *testing.T
	challenges map[string]string
	devices    map[string]bool
	invitation string
	token      string
	paths      []string
	change     func(path string, status *int, reply map[string]any)
	raw        func(path string) []byte
}

func newFriendsService(test *testing.T) (*friendsService, *httptest.Server, *Friends) {
	service := &friendsService{test: test, challenges: map[string]string{}, devices: map[string]bool{},
		invitation: syntheticInvitation, token: strings.Repeat("ab", 32)}
	server := httptest.NewTLSServer(service)
	test.Cleanup(server.Close)
	client := server.Client()
	client.CheckRedirect = func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse }
	client.Timeout = 5 * time.Second
	return service, server, &Friends{client: client, origin: server.URL, now: time.Now}
}

func (service *friendsService) verify(proof map[string]any) (string, bool) {
	signature, _ := proof["signature"].(string)
	delete(proof, "signature")
	raw, _ := json.Marshal(proof)
	public, _ := base64.StdEncoding.DecodeString(proof["public_identity"].(string))
	decoded, _ := base64.StdEncoding.DecodeString(signature)
	if len(public) != 64 || len(proof) != 6 || !ed25519.Verify(public[32:], append([]byte("family-connect/transport-key-binding/v1\x00"), raw...), decoded) {
		return "", false
	}
	digest := sha256.Sum256(public)
	return hex.EncodeToString(digest[:16]), true
}

func (service *friendsService) ServeHTTP(writer http.ResponseWriter, request *http.Request) {
	service.mu.Lock()
	defer service.mu.Unlock()
	service.paths = append(service.paths, request.URL.Path)
	body, _ := io.ReadAll(io.LimitReader(request.Body, 8192))
	var value map[string]any
	status, reply := http.StatusOK, map[string]any{}
	if request.Method != http.MethodPost || request.Header.Get("Content-Type") != "application/json" || json.Unmarshal(body, &value) != nil {
		status = http.StatusBadRequest
	} else {
		switch request.URL.Path {
		case "/friends/referral/claim":
			if value["token"] != service.token || len(value) != 2 {
				status = http.StatusForbidden
			} else {
				reply = map[string]any{"invitation": service.invitation, "status": "issued"}
			}
		case "/friends/challenge":
			public, _ := base64.StdEncoding.DecodeString(value["public_identity"].(string))
			digest := sha256.Sum256(public)
			device := hex.EncodeToString(digest[:16])
			purpose, _ := value["purpose"].(string)
			if len(value) != 4 || (purpose == "activate" && !service.devices[device] && value["invitation"] != service.invitation) ||
				(purpose == "refer" && !service.devices[device]) {
				status = http.StatusForbidden
				break
			}
			nonce := base64.StdEncoding.EncodeToString(digest[:])
			service.challenges[nonce] = purpose
			reply = map[string]any{"challenge": nonce, "expires_at": time.Now().Unix() + 100, "audience": "family-connect/enrollment/v1"}
		case "/friends/activate", "/friends/device/status", "/friends/referral/issue":
			nonce, _ := value["challenge"].(string)
			purpose := service.challenges[nonce]
			delete(service.challenges, nonce)
			device, valid := service.verify(value)
			switch {
			case !valid:
				status = http.StatusBadRequest
			case request.URL.Path == "/friends/activate" && purpose == "activate":
				service.devices[device] = true
				reply = map[string]any{"device": device, "status": "active"}
			case request.URL.Path == "/friends/device/status" && purpose == "status":
				reply = map[string]any{"device": device, "registered": service.devices[device], "revoked": false, "active": service.devices[device]}
			case request.URL.Path == "/friends/referral/issue" && purpose == "refer" && service.devices[device]:
				reply = map[string]any{"url": friendsOrigin + "/invite/#" + service.token, "pool_limit": 500, "remaining": 487}
			default:
				status = http.StatusForbidden
			}
		default:
			status = http.StatusNotFound
		}
	}
	if service.change != nil {
		service.change(request.URL.Path, &status, reply)
	}
	raw, _ := json.Marshal(reply)
	if service.raw != nil {
		if replaced := service.raw(request.URL.Path); replaced != nil {
			raw = replaced
		}
	}
	writer.Header().Set("Content-Type", "application/json")
	writer.WriteHeader(status)
	writer.Write(raw)
}

func TestInvitationForms(test *testing.T) {
	token := strings.Repeat("ab", 32)
	for input, expected := range map[string][2]string{
		syntheticInvitation:                             {syntheticInvitation, ""},
		" fc-0123-4567-89ab-cdef-0123-4567-89ab-cdef\n": {syntheticInvitation, ""},
		"0123456789ABCDEF0123456789ABCDEF":              {syntheticInvitation, ""},
		"FC0123456789abcdef0123456789abcdef":            {syntheticInvitation, ""},
		// Thirty-two digits that happen to start with FC are the code itself.
		"FCFC-4567-89AB-CDEF-0123-4567-89AB-CDEF":    {"FC-FCFC-4567-89AB-CDEF-0123-4567-89AB-CDEF", ""},
		friendsOrigin + "/invite/#" + token:          {"", token},
		friendsOrigin + "/i/#" + token:               {"", token},
		friendsOrigin + "/other/#" + token:           {"", ""},
		token:                                        {"", token},
		"https://example.org/invite/#" + token:       {"", ""},
		"FC-0123-4567-89AB-CDEF-0123-4567-89AB-CDEG": {"", ""},
		"FC-0123":                {"", ""},
		"":                       {"", ""},
		strings.Repeat("A", 300): {"", ""},
	} {
		if code, link := Invitation(input); code != expected[0] || link != expected[1] {
			test.Fatalf("%q read as %q %q", input, code, link)
		}
	}
}

func TestActivateWithCodeLinkAndRepeat(test *testing.T) {
	service, _, friends := newFriendsService(test)
	first := syntheticIdentity()
	if err := friends.Activate(context.Background(), first, " fc-0123-4567-89ab-cdef-0123-4567-89ab-cdef "); err != nil {
		test.Fatal(err)
	}
	status, err := friends.Status(context.Background(), first)
	if err != nil || !status.Registered || !status.Active || status.Revoked {
		test.Fatalf("status %+v %v", status, err)
	}
	// A registered device confirms itself without spending anything.
	if err := friends.Activate(context.Background(), first, ""); err != nil {
		test.Fatal(err)
	}
	second, _ := NewIdentity()
	if status, err := friends.Status(context.Background(), second); err != nil || status.Registered || status.Active {
		test.Fatalf("unknown device status %+v %v", status, err)
	}
	if err := friends.Activate(context.Background(), second, friendsOrigin+"/invite/#"+service.token); err != nil {
		test.Fatal(err)
	}
	third, _ := NewIdentity()
	if err := friends.Activate(context.Background(), third, ""); err != FriendsRejected {
		test.Fatalf("unknown device without invitation: %v", err)
	}
	if err := friends.Activate(context.Background(), third, strings.Repeat("cd", 32)); err != FriendsRejected {
		test.Fatalf("unknown link token: %v", err)
	}
}

func TestReferralLinkIsForAnActiveDevice(test *testing.T) {
	service, _, friends := newFriendsService(test)
	material := syntheticIdentity()
	if _, _, err := friends.Referral(context.Background(), material); err != FriendsRejected {
		test.Fatalf("a device without access got a link: %v", err)
	}
	if err := friends.Activate(context.Background(), material, syntheticInvitation); err != nil {
		test.Fatal(err)
	}
	link, left, err := friends.Referral(context.Background(), material)
	if err != nil || link != friendsOrigin+"/invite/#"+service.token || left != 487 {
		test.Fatalf("link %q, left %d: %v", link, left, err)
	}
	// What the application gives to a friend is what it reads itself.
	if code, token := Invitation(link); code != "" || token != service.token {
		test.Fatalf("the link reads as %q %q", code, token)
	}
	short := friendsOrigin + "/i/#" + service.token
	service.change = func(path string, _ *int, reply map[string]any) {
		if path == "/friends/referral/issue" {
			reply["url"] = short
		}
	}
	if link, _, err := friends.Referral(context.Background(), material); err != nil || link != short {
		test.Fatalf("short link %q: %v", link, err)
	}
	service.change = nil
	if _, _, err := friends.Referral(context.Background(), make([]byte, 5)); err != FriendsInvalid {
		test.Fatalf("a damaged key: %v", err)
	}
	for field, values := range map[string][]any{
		"url": {nil, "", "https://example.org/invite/#" + service.token, friendsOrigin + "/invite/#" + strings.Repeat("A", 64),
			friendsOrigin + "/invite/#" + service.token + "0", friendsOrigin + "/other/#" + service.token},
		"pool_limit": {nil, 499, "500", 500.5},
		"remaining":  {nil, -1, 501, "12", true},
	} {
		for _, value := range values {
			service.change = func(path string, _ *int, reply map[string]any) {
				if path == "/friends/referral/issue" {
					reply[field] = value
				}
			}
			if link, left, err := friends.Referral(context.Background(), material); err != FriendsInvalid || link != "" || left != 0 {
				test.Fatalf("%s %v accepted: %q %d %v", field, value, link, left, err)
			}
		}
	}
	service.change = func(path string, status *int, _ map[string]any) {
		if path == "/friends/referral/issue" {
			*status = 429
		}
	}
	if _, _, err := friends.Referral(context.Background(), material); err != FriendsRateLimited {
		test.Fatalf("too many links: %v", err)
	}
}

func TestInvalidInvitationNeverReachesTheService(test *testing.T) {
	service, _, friends := newFriendsService(test)
	if err := friends.Activate(context.Background(), syntheticIdentity(), "not an invitation"); err != FriendsInvitation {
		test.Fatalf("got %v", err)
	}
	if err := friends.Activate(context.Background(), make([]byte, 5), syntheticInvitation); err != FriendsInvalid {
		test.Fatalf("got %v", err)
	}
	if len(service.paths) != 0 {
		test.Fatal("rejected input reached the service")
	}
}

func TestServiceAnswersBecomeStableCodes(test *testing.T) {
	for name, item := range map[string]struct {
		change   func(string, *int, map[string]any)
		raw      func(string) []byte
		expected FriendsError
	}{
		"forbidden":   {change: func(_ string, status *int, _ map[string]any) { *status = 403 }, expected: FriendsRejected},
		"conflict":    {change: func(_ string, status *int, _ map[string]any) { *status = 409 }, expected: FriendsRejected},
		"busy":        {change: func(_ string, status *int, _ map[string]any) { *status = 429 }, expected: FriendsRateLimited},
		"unavailable": {change: func(_ string, status *int, _ map[string]any) { *status = 503 }, expected: FriendsUnavailable},
		"redirect":    {change: func(_ string, status *int, _ map[string]any) { *status = 302 }, expected: FriendsUnavailable},
		"other device": {change: func(path string, _ *int, reply map[string]any) {
			if path == "/friends/activate" {
				reply["device"] = strings.Repeat("0", 32)
			}
		}, expected: FriendsInvalid},
		"not active": {change: func(path string, _ *int, reply map[string]any) {
			if path == "/friends/activate" {
				reply["status"] = "pending"
			}
		}, expected: FriendsInvalid},
		"extra field": {change: func(path string, _ *int, reply map[string]any) { reply["note"] = "x" }, expected: FriendsInvalid},
		"wrong audience": {change: func(path string, _ *int, reply map[string]any) {
			if path == "/friends/challenge" {
				reply["audience"] = "family-connect/fleet-reservation/v1"
			}
		}, expected: FriendsInvalid},
		"short challenge": {change: func(path string, _ *int, reply map[string]any) {
			if path == "/friends/challenge" {
				reply["challenge"] = "AAAA"
			}
		}, expected: FriendsInvalid},
		"clock": {change: func(path string, _ *int, reply map[string]any) {
			if path == "/friends/challenge" {
				reply["expires_at"] = time.Now().Unix() + 86400
			}
		}, expected: FriendsClock},
		"expired": {change: func(path string, _ *int, reply map[string]any) {
			if path == "/friends/challenge" {
				reply["expires_at"] = time.Now().Unix() - 5
			}
		}, expected: FriendsClock},
		"duplicate key": {raw: func(string) []byte {
			return []byte(`{"challenge":"a","challenge":"b","expires_at":1,"audience":"x"}`)
		}, expected: FriendsInvalid},
		"not json":  {raw: func(string) []byte { return []byte("<html>") }, expected: FriendsInvalid},
		"oversized": {raw: func(string) []byte { return []byte(`{"challenge":"` + strings.Repeat("A", 20000) + `"}`) }, expected: FriendsInvalid},
	} {
		service, _, friends := newFriendsService(test)
		service.change, service.raw = item.change, item.raw
		if err := friends.Activate(context.Background(), syntheticIdentity(), syntheticInvitation); err != item.expected {
			test.Fatalf("%s: got %v, wanted %v", name, err, item.expected)
		}
		if service.devices[mustReference(test)] && item.expected != FriendsInvalid {
			test.Fatalf("%s: device registered", name)
		}
	}
}

func mustReference(test *testing.T) string {
	device, err := openIdentity(syntheticIdentity())
	if err != nil {
		test.Fatal(err)
	}
	defer device.close()
	return device.reference()
}

func TestTrustTimeoutAndCancellation(test *testing.T) {
	_, server, friends := newFriendsService(test)
	untrusted := NewFriends()
	untrusted.origin = server.URL
	if err := untrusted.Activate(context.Background(), syntheticIdentity(), syntheticInvitation); err != FriendsTLS {
		test.Fatalf("self-signed service: %v", err)
	}
	cancelled, cancel := context.WithCancel(context.Background())
	cancel()
	if err := friends.Activate(cancelled, syntheticIdentity(), syntheticInvitation); err != FriendsCancelled {
		test.Fatalf("cancelled: %v", err)
	}
	expired, release := context.WithDeadline(context.Background(), time.Now().Add(-time.Second))
	defer release()
	if _, err := friends.Status(expired, syntheticIdentity()); err != FriendsTimeout {
		test.Fatalf("deadline: %v", err)
	}
	closed := httptest.NewTLSServer(http.NotFoundHandler())
	address := closed.URL
	closed.Close()
	friends.origin = address
	if err := friends.Activate(context.Background(), syntheticIdentity(), syntheticInvitation); err != FriendsNetwork {
		test.Fatalf("closed port: %v", err)
	}
}
