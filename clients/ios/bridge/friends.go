package bridge

import (
	"bytes"
	"context"
	"crypto/tls"
	"crypto/x509"
	"encoding/base64"
	"encoding/json"
	"errors"
	"io"
	"net"
	"net/http"
	"net/url"
	"regexp"
	"strings"
	"time"
)

const friendsOrigin = "https://185.251.89.19:8443"

// referralPool is how many invitations for friends the service gives to all devices together.
const referralPool = 500

// FriendsError is a stable code the application turns into a sentence for the owner.
type FriendsError string

func (code FriendsError) Error() string { return string(code) }

const (
	FriendsRejected    FriendsError = "access_rejected"
	FriendsInvitation  FriendsError = "invalid_invitation"
	FriendsRateLimited FriendsError = "rate_limited"
	FriendsUnavailable FriendsError = "service_unavailable"
	FriendsInvalid     FriendsError = "invalid_response"
	FriendsClock       FriendsError = "clock_mismatch"
	FriendsTimeout     FriendsError = "request_timeout"
	FriendsTLS         FriendsError = "tls_failed"
	FriendsNetwork     FriendsError = "network_unavailable"
	FriendsCancelled   FriendsError = "cancelled"
)

var (
	invitationCode  = regexp.MustCompile(`^FC-(?:[A-F0-9]{4}-){7}[A-F0-9]{4}$`)
	invitationToken = regexp.MustCompile(`^[0-9a-f]{64}$`)
	deviceReference = regexp.MustCompile(`^[0-9a-f]{32}$`)
)

// Friends talks to the Friends access service from the application process. The
// packet tunnel never uses it: its own requests go through the bound underlay.
type Friends struct {
	client *http.Client
	origin string
	now    func() time.Time
}

func NewFriends() *Friends {
	dialer := &net.Dialer{Timeout: 8 * time.Second}
	transport := &http.Transport{DialContext: dialer.DialContext, TLSHandshakeTimeout: 10 * time.Second,
		ResponseHeaderTimeout: 15 * time.Second, DisableKeepAlives: true, MaxResponseHeaderBytes: 16 << 10}
	return &Friends{origin: friendsOrigin, now: time.Now, client: &http.Client{Transport: transport, Timeout: 20 * time.Second,
		CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse }}}
}

func friendsFailure(ctx context.Context, err error) error {
	if ctx.Err() != nil {
		if errors.Is(ctx.Err(), context.DeadlineExceeded) {
			return FriendsTimeout
		}
		return FriendsCancelled
	}
	for {
		wrapped, valid := err.(*url.Error)
		if !valid {
			break
		}
		if wrapped.Timeout() {
			return FriendsTimeout
		}
		err = wrapped.Err
	}
	var certificate *tls.CertificateVerificationError
	var authority x509.UnknownAuthorityError
	var hostname x509.HostnameError
	var invalid x509.CertificateInvalidError
	var record tls.RecordHeaderError
	var alert tls.AlertError
	var operation *net.OpError
	if errors.As(err, &certificate) || errors.As(err, &authority) || errors.As(err, &hostname) || errors.As(err, &invalid) ||
		errors.As(err, &record) || errors.As(err, &alert) || (errors.As(err, &operation) && operation.Net == "tls") {
		return FriendsTLS
	}
	var network net.Error
	if errors.As(err, &network) && network.Timeout() {
		return FriendsTimeout
	}
	return FriendsNetwork
}

// object reads one JSON object with exactly the named fields and no duplicate keys.
func object(raw []byte, limit int, names string) (map[string]json.RawMessage, error) {
	if len(raw) == 0 || len(raw) > limit || uniqueJSON(json.NewDecoder(bytes.NewReader(raw)), 0) != nil {
		return nil, FriendsInvalid
	}
	var value map[string]json.RawMessage
	expected := strings.Fields(names)
	if json.Unmarshal(raw, &value) != nil || len(value) != len(expected) {
		return nil, FriendsInvalid
	}
	for _, name := range expected {
		if _, present := value[name]; !present {
			return nil, FriendsInvalid
		}
	}
	return value, nil
}

func text(raw json.RawMessage) (string, error) {
	var value string
	if len(raw) == 0 || raw[0] != '"' || json.Unmarshal(raw, &value) != nil {
		return "", FriendsInvalid
	}
	return value, nil
}

func flag(raw json.RawMessage) (bool, error) {
	switch string(raw) {
	case "true":
		return true, nil
	case "false":
		return false, nil
	}
	return false, FriendsInvalid
}

func number(raw json.RawMessage) (int, error) {
	var value int
	if len(raw) == 0 || raw[0] < '0' || raw[0] > '9' || json.Unmarshal(raw, &value) != nil {
		return 0, FriendsInvalid
	}
	return value, nil
}

func (friends *Friends) post(ctx context.Context, path string, body []byte) ([]byte, error) {
	if ctx.Err() != nil {
		return nil, friendsFailure(ctx, ctx.Err())
	}
	request, err := http.NewRequestWithContext(ctx, http.MethodPost, friends.origin+path, bytes.NewReader(body))
	if err != nil {
		return nil, FriendsInvalid
	}
	request.Header.Set("Content-Type", "application/json")
	response, err := friends.client.Do(request)
	if err != nil {
		return nil, friendsFailure(ctx, err)
	}
	defer response.Body.Close()
	switch {
	case response.StatusCode == http.StatusUnauthorized || response.StatusCode == http.StatusForbidden || response.StatusCode == http.StatusConflict:
		return nil, FriendsRejected
	case response.StatusCode == http.StatusTooManyRequests:
		return nil, FriendsRateLimited
	case response.StatusCode != http.StatusOK:
		return nil, FriendsUnavailable
	}
	raw, err := io.ReadAll(io.LimitReader(response.Body, 16385))
	if err != nil {
		clear(raw)
		return nil, friendsFailure(ctx, err)
	}
	if len(raw) > 16384 {
		clear(raw)
		return nil, FriendsInvalid
	}
	return raw, nil
}

// proof asks for a challenge and answers it. A wrong device clock is reported as
// such: the service is fine and the invitation is not spent.
func (friends *Friends) proof(ctx context.Context, device *identity, purpose, invitation string) ([]byte, error) {
	body, err := json.Marshal(map[string]string{"public_identity": device.publicText(),
		"wireguard_public_key": device.wireguardText(), "purpose": purpose, "invitation": invitation})
	if err != nil {
		return nil, FriendsInvalid
	}
	raw, err := friends.post(ctx, "/friends/challenge", body)
	if err != nil {
		return nil, err
	}
	reply, err := object(raw, 16384, "challenge expires_at audience")
	if err != nil {
		return nil, err
	}
	nonce, nonceErr := text(reply["challenge"])
	audience, audienceErr := text(reply["audience"])
	var expires int64
	if nonceErr != nil || audienceErr != nil || audience != "family-connect/enrollment/v1" ||
		json.Unmarshal(reply["expires_at"], &expires) != nil || expires <= 0 {
		return nil, FriendsInvalid
	}
	if decoded, err := base64.StdEncoding.DecodeString(nonce); err != nil || len(decoded) != 32 {
		return nil, FriendsInvalid
	}
	if now := friends.now().Unix(); expires <= now || expires-now > 120 {
		return nil, FriendsClock
	}
	signed, err := device.proof(nonce)
	if err != nil {
		return nil, FriendsInvalid
	}
	return signed, nil
}

// Invitation accepts what an owner can paste: an FC code in any letter case, an
// invitation link or its bare token. It returns a code, a token, or neither.
func Invitation(input string) (code, token string) {
	value := strings.TrimSpace(input)
	if len(value) > 256 {
		return "", ""
	}
	if index := strings.LastIndex(value, "#"); index >= 0 && (strings.HasPrefix(value, friendsOrigin+"/invite/") || strings.HasPrefix(value, friendsOrigin+"/i/")) {
		value = value[index+1:]
	}
	if lowered := strings.ToLower(value); invitationToken.MatchString(lowered) {
		return "", lowered
	}
	normalized := strings.ToUpper(strings.NewReplacer("-", "", " ", "").Replace(value))
	if len(normalized) == 34 {
		normalized = strings.TrimPrefix(normalized, "FC")
	}
	if len(normalized) != 32 {
		return "", ""
	}
	groups := make([]string, 0, 8)
	for offset := 0; offset < 32; offset += 4 {
		groups = append(groups, normalized[offset:offset+4])
	}
	if code = "FC-" + strings.Join(groups, "-"); !invitationCode.MatchString(code) {
		return "", ""
	}
	return code, ""
}

// Activate registers this device with an invitation code, a link or a link token.
// An empty invitation only confirms a device the service already knows.
func (friends *Friends) Activate(ctx context.Context, material []byte, invitation string) error {
	device, err := openIdentity(material)
	if err != nil {
		return FriendsInvalid
	}
	defer device.close()
	code, token := Invitation(invitation)
	if strings.TrimSpace(invitation) != "" && code == "" && token == "" {
		return FriendsInvitation
	}
	if token != "" {
		body, _ := json.Marshal(map[string]string{"token": token, "request_id": device.reference()})
		raw, err := friends.post(ctx, "/friends/referral/claim", body)
		if err != nil {
			return err
		}
		reply, err := object(raw, 16384, "invitation status")
		if err != nil {
			return err
		}
		issued, issuedErr := text(reply["invitation"])
		status, statusErr := text(reply["status"])
		if issuedErr != nil || statusErr != nil || !invitationCode.MatchString(issued) || (status != "issued" && status != "activated") {
			return FriendsInvalid
		}
		code = issued
	}
	signed, err := friends.proof(ctx, device, "activate", code)
	if err != nil {
		return err
	}
	defer clear(signed)
	raw, err := friends.post(ctx, "/friends/activate", signed)
	if err != nil {
		return err
	}
	reply, err := object(raw, 16384, "device status")
	if err != nil {
		return err
	}
	reference, referenceErr := text(reply["device"])
	status, statusErr := text(reply["status"])
	if referenceErr != nil || statusErr != nil || reference != device.reference() || status != "active" {
		return FriendsInvalid
	}
	return nil
}

// DeviceStatus is the read-only answer of the service about this device.
type DeviceStatus struct {
	Registered bool `json:"registered"`
	Revoked    bool `json:"revoked"`
	Active     bool `json:"active"`
}

func (friends *Friends) Status(ctx context.Context, material []byte) (DeviceStatus, error) {
	device, err := openIdentity(material)
	if err != nil {
		return DeviceStatus{}, FriendsInvalid
	}
	defer device.close()
	signed, err := friends.proof(ctx, device, "status", "")
	if err != nil {
		return DeviceStatus{}, err
	}
	defer clear(signed)
	raw, err := friends.post(ctx, "/friends/device/status", signed)
	if err != nil {
		return DeviceStatus{}, err
	}
	reply, err := object(raw, 16384, "device registered revoked active")
	if err != nil {
		return DeviceStatus{}, err
	}
	reference, referenceErr := text(reply["device"])
	registered, registeredErr := flag(reply["registered"])
	revoked, revokedErr := flag(reply["revoked"])
	active, activeErr := flag(reply["active"])
	if referenceErr != nil || registeredErr != nil || revokedErr != nil || activeErr != nil ||
		!deviceReference.MatchString(reference) || reference != device.reference() || (active && (!registered || revoked)) {
		return DeviceStatus{}, FriendsInvalid
	}
	return DeviceStatus{Registered: registered, Revoked: revoked, Active: active}, nil
}

// Referral asks for a link with which a friend gets access, and for how many of them
// are left in the pool of all devices. The service gives it to an active device only.
func (friends *Friends) Referral(ctx context.Context, material []byte) (link string, left int, err error) {
	device, err := openIdentity(material)
	if err != nil {
		return "", 0, FriendsInvalid
	}
	defer device.close()
	signed, err := friends.proof(ctx, device, "refer", "")
	if err != nil {
		return "", 0, err
	}
	defer clear(signed)
	raw, err := friends.post(ctx, "/friends/referral/issue", signed)
	if err != nil {
		return "", 0, err
	}
	defer clear(raw)
	reply, err := object(raw, 16384, "url pool_limit remaining")
	if err != nil {
		return "", 0, err
	}
	link, linkErr := text(reply["url"])
	limit, limitErr := number(reply["pool_limit"])
	left, leftErr := number(reply["remaining"])
	token, ours := strings.CutPrefix(link, friendsOrigin+"/invite/#")
	if !ours {
		// The service has given out links in this shorter form too.
		token, ours = strings.CutPrefix(link, friendsOrigin+"/i/#")
	}
	if linkErr != nil || limitErr != nil || leftErr != nil || !ours || !invitationToken.MatchString(token) || limit != referralPool || left > limit {
		return "", 0, FriendsInvalid
	}
	return link, left, nil
}
