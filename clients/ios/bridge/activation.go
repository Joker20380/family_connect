package bridge

import (
	"bytes"
	"crypto/ed25519"
	_ "embed"
	"encoding/base64"
	"encoding/json"
	"errors"
	"io"
	"net"
	"regexp"
	"strings"
	"time"
)

// The activation anchor is the public key every client checks a signed profile with;
// tests/test_ios_project.py keeps this copy equal to clients/windows/activation.pub.
//
//go:embed activation.pub
var activationAnchorText string

// MaxActivation bounds an activation file and the record kept from it.
const MaxActivation = 8192

const activationDomain = "family-connect/windows-tcp-activation/v1\x00"

// Stable codes of a refused activation file; the application owns the wording.
var (
	ErrActivation            = errors.New("activation_rejected")
	ErrActivationExpired     = errors.New("activation_expired")
	ErrActivationRollback    = errors.New("activation_rollback")
	ErrActivationUnsupported = errors.New("activation_unsupported")
)

var (
	grantHost = regexp.MustCompile(`^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$`)
	grantPath = regexp.MustCompile(`^/[A-Za-z0-9_-]{16,128}/$`)
	grantID   = regexp.MustCompile(`^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$`)
)

// The fields of a version 3 grant, exactly as scripts/activate_windows_tcp.py signs
// them and the Windows client reads them. Nothing may be missing or added.
var grantFields = []string{"version", "devicePublicKey", "sequence", "expiresAt", "server", "port", "id",
	"publicKey", "serverName", "shortId", "xhttpPath", "xhttpMode", "http"}

// HTTPProfile is one signed HTTP/2 or HTTP/3 profile of this device.
type HTTPProfile struct {
	Version         int     `json:"version"`
	DevicePublicKey string  `json:"devicePublicKey"`
	Sequence        int64   `json:"sequence"`
	ExpiresAt       int64   `json:"expiresAt"`
	Server          string  `json:"server"`
	Port            int     `json:"port"`
	ID              string  `json:"id"`
	PublicKey       *string `json:"publicKey"`
	ServerName      string  `json:"serverName"`
	ShortID         *string `json:"shortId"`
	Path            *string `json:"xhttpPath"`
	Mode            *string `json:"xhttpMode"`
	HTTP            *string `json:"http"`
}

// Kind is the transport name of the session this profile opens.
func (profile *HTTPProfile) Kind() string {
	if profile.HTTP != nil && *profile.HTTP == "h3" {
		return "http3"
	}
	return "http2"
}

func (profile *HTTPProfile) erase() { *profile = HTTPProfile{} }

func (profile *HTTPProfile) equal(other *HTTPProfile) bool {
	return profile.Version == other.Version && profile.DevicePublicKey == other.DevicePublicKey &&
		profile.Sequence == other.Sequence && profile.ExpiresAt == other.ExpiresAt && profile.Server == other.Server &&
		profile.Port == other.Port && profile.ID == other.ID && profile.ServerName == other.ServerName &&
		*profile.Path == *other.Path && *profile.Mode == *other.Mode && *profile.HTTP == *other.HTTP
}

func activationAnchor() ed25519.PublicKey {
	anchor, err := base64.StdEncoding.DecodeString(strings.TrimSpace(activationAnchorText))
	if err != nil || len(anchor) != ed25519.PublicKeySize {
		return nil
	}
	return anchor
}

// strictObject reads one JSON object without repeated keys, unknown trailing data or
// a field outside the given set. Go matches field names without regard to case; the
// other clients do not, so the names are compared here.
func strictObject(raw []byte, allowed []string, target any) (map[string]json.RawMessage, error) {
	if uniqueJSON(json.NewDecoder(bytes.NewReader(raw)), 0) != nil {
		return nil, ErrActivation
	}
	var fields map[string]json.RawMessage
	decoder := json.NewDecoder(bytes.NewReader(raw))
	if decoder.Decode(&fields) != nil || fields == nil || decoder.Decode(new(any)) != io.EOF {
		return nil, ErrActivation
	}
	for name := range fields {
		known := false
		for _, candidate := range allowed {
			known = known || candidate == name
		}
		if !known {
			return nil, ErrActivation
		}
	}
	if target != nil && json.Unmarshal(raw, target) != nil {
		return nil, ErrActivation
	}
	return fields, nil
}

func canonicalKey(text string) bool {
	key, err := base64.StdEncoding.DecodeString(text)
	return err == nil && len(key) == 32 && !allZero(key) && base64.StdEncoding.EncodeToString(key) == text
}

func (profile *HTTPProfile) valid() bool {
	address := net.ParseIP(profile.Server).To4()
	return profile.Version == 3 && profile.Sequence >= 1 && profile.Sequence <= 9007199254740991 &&
		profile.ExpiresAt >= 1 && profile.ExpiresAt <= 253402300799 && canonicalKey(profile.DevicePublicKey) &&
		address != nil && address.String() == profile.Server && !address.IsLoopback() && address[0] != 0 && address[0] < 224 &&
		profile.Port >= 1 && profile.Port <= 65535 &&
		grantID.MatchString(profile.ID) && profile.ID != "00000000-0000-0000-0000-000000000000" &&
		len(profile.ServerName) <= 253 && grantHost.MatchString(profile.ServerName) &&
		profile.PublicKey != nil && *profile.PublicKey == "" && profile.ShortID != nil && *profile.ShortID == "" &&
		profile.Path != nil && grantPath.MatchString(*profile.Path) &&
		profile.Mode != nil && (*profile.Mode == "stream-one" || *profile.Mode == "packet-up") &&
		profile.HTTP != nil && (*profile.HTTP == "h2" || *profile.HTTP == "h3")
}

// openActivation checks the signature of an activation file and that it grants this
// device an HTTP/2 or HTTP/3 profile. It returns the profile and the record to keep:
// the signed file in a fixed form, so that every later start checks the signature
// again. The expiry of a file is a deadline for accepting it; an accepted record
// stays usable, as on the other platforms.
func openActivation(text []byte, anchor ed25519.PublicKey, device string) (*HTTPProfile, []byte, error) {
	if len(text) == 0 || len(text) > MaxActivation || len(anchor) != ed25519.PublicKeySize || !canonicalKey(device) {
		return nil, nil, ErrActivation
	}
	var envelope struct {
		Payload   *string `json:"payload"`
		Signature *string `json:"signature"`
	}
	if _, err := strictObject(text, []string{"payload", "signature"}, &envelope); err != nil || envelope.Payload == nil || envelope.Signature == nil {
		return nil, nil, ErrActivation
	}
	payload, err := base64.StdEncoding.DecodeString(*envelope.Payload)
	if err != nil {
		return nil, nil, ErrActivation
	}
	signature, err := base64.StdEncoding.DecodeString(*envelope.Signature)
	if err != nil || len(signature) != ed25519.SignatureSize ||
		!ed25519.Verify(anchor, append([]byte(activationDomain), payload...), signature) {
		return nil, nil, ErrActivation
	}
	// Signed, so the version can be read before the rest: versions 1 and 2 are the TCP
	// profiles of the other platforms, which this application has no transport for.
	var header struct {
		Version int `json:"version"`
	}
	if json.Unmarshal(payload, &header) != nil {
		return nil, nil, ErrActivation
	}
	if header.Version == 1 || header.Version == 2 {
		return nil, nil, ErrActivationUnsupported
	}
	profile := new(HTTPProfile)
	fields, err := strictObject(payload, grantFields, profile)
	if err != nil || len(fields) != len(grantFields) || !profile.valid() || profile.DevicePublicKey != device {
		profile.erase()
		return nil, nil, ErrActivation
	}
	record, err := json.Marshal(map[string]string{"payload": *envelope.Payload, "signature": *envelope.Signature})
	if err != nil || len(record) > MaxActivation {
		profile.erase()
		return nil, nil, ErrActivation
	}
	return profile, record, nil
}

// ImportActivation accepts a new activation file. `previous` holds the records
// already kept, by kind; a file may replace only the record of its own kind, and
// never with an older one or with different content under the same number.
func ImportActivation(text []byte, device string, previous map[string][]byte, now time.Time) (string, []byte, error) {
	return importActivation(text, activationAnchor(), device, previous, now)
}

func importActivation(text []byte, anchor ed25519.PublicKey, device string, previous map[string][]byte, now time.Time) (string, []byte, error) {
	profile, record, err := openActivation(text, anchor, device)
	if err != nil {
		return "", nil, err
	}
	defer profile.erase()
	moment := now.Unix()
	if profile.ExpiresAt <= moment || profile.ExpiresAt-moment > 604800 {
		return "", nil, ErrActivationExpired
	}
	kind := profile.Kind()
	if kept := previous[kind]; len(kept) != 0 {
		// A kept record that no longer opens cannot say which number it had, so nothing
		// may replace it: the other platforms decide the same way.
		older, _, err := openActivation(kept, anchor, device)
		if err != nil || older.Kind() != kind {
			return "", nil, ErrActivationRollback
		}
		defer older.erase()
		if profile.Sequence < older.Sequence || (profile.Sequence == older.Sequence && !profile.equal(older)) {
			return "", nil, ErrActivationRollback
		}
	}
	return kind, record, nil
}
