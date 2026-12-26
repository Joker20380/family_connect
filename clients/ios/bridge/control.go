package bridge

import (
	"bytes"
	"context"
	"crypto/ed25519"
	"encoding/json"
	"errors"
	"io"
	"time"

	"github.com/Joker20380/family_connect/carrier/desktopmesh"
)

// MaxControl bounds one request or reply of the application control call.
const MaxControl = 96 << 10

// ControlRequest is one question of the application: about the device key it keeps,
// about the Friends service, or about a file the owner imported. Byte fields travel
// as base64, the way encoding/json writes them.
type ControlRequest struct {
	Action     string `json:"action"`
	Identity   []byte `json:"identity,omitempty"`
	Invitation string `json:"invitation,omitempty"`
	Cached     []byte `json:"cached,omitempty"`
	Activation string `json:"activation,omitempty"`
	HTTP2      []byte `json:"http2,omitempty"`
	HTTP3      []byte `json:"http3,omitempty"`
}

// ControlReply answers it. Error is a stable code; the application owns the wording.
type ControlReply struct {
	OK         bool   `json:"ok"`
	Error      string `json:"error,omitempty"`
	Identity   []byte `json:"identity,omitempty"`
	Device     string `json:"device,omitempty"`
	Code       string `json:"code,omitempty"`
	Registered bool   `json:"registered"`
	Revoked    bool   `json:"revoked"`
	Active     bool   `json:"active"`
	Access     string `json:"access,omitempty"`
	Kind       string `json:"kind,omitempty"`
	Record     []byte `json:"record,omitempty"`
	Link       string `json:"link,omitempty"`
	Left       *int   `json:"left,omitempty"`
}

type controlEnvironment struct {
	friends *Friends
	now     func() time.Time
	anchor  func() ed25519.PublicKey
}

// Control runs one request to its end. Network actions take up to about a minute and
// stop early when the context ends.
func Control(ctx context.Context, raw []byte) []byte {
	return control(ctx, raw, controlEnvironment{friends: NewFriends(), now: time.Now, anchor: activationAnchor})
}

func control(ctx context.Context, raw []byte, environment controlEnvironment) []byte {
	reply := ControlReply{Error: "invalid_request"}
	var request ControlRequest
	defer func() {
		clear(request.Identity)
		clear(request.Cached)
		clear(request.HTTP2)
		clear(request.HTTP3)
		clear(reply.Identity)
	}()
	decoder := json.NewDecoder(bytes.NewReader(raw))
	decoder.DisallowUnknownFields()
	if len(raw) > 0 && len(raw) <= MaxControl && uniqueJSON(json.NewDecoder(bytes.NewReader(raw)), 0) == nil &&
		decoder.Decode(&request) == nil && decoder.Decode(new(any)) == io.EOF {
		reply = dispatch(ctx, &request, environment)
	}
	encoded, err := json.Marshal(reply)
	if err != nil {
		return []byte(`{"ok":false,"error":"invalid_request"}`)
	}
	return encoded
}

func refused(err error) ControlReply {
	var code FriendsError
	if errors.As(err, &code) {
		return ControlReply{Error: string(code)}
	}
	return ControlReply{Error: string(FriendsUnavailable)}
}

func dispatch(ctx context.Context, request *ControlRequest, environment controlEnvironment) ControlReply {
	if request.Action == "identity" {
		material, err := NewIdentity()
		if err != nil {
			return ControlReply{Error: "identity_unavailable"}
		}
		device, _ := openIdentity(material)
		defer device.close()
		return ControlReply{OK: true, Identity: material, Device: device.reference(), Code: device.code()}
	}
	device, err := openIdentity(request.Identity)
	if err != nil {
		return ControlReply{Error: "identity_rejected"}
	}
	defer device.close()
	described := ControlReply{OK: true, Device: device.reference(), Code: device.code()}
	switch request.Action {
	case "describe":
		// Offline: who this device is and whether saved MESH access data still works.
		described.Access = string(desktopmesh.ReadinessMissing)
		anchor := friendsAnchor()
		if len(request.Cached) != 0 && len(request.Cached) <= desktopmesh.MaxReadinessCache && anchor != nil {
			if cache, err := desktopmesh.NewReadinessCache(&memoryState{raw: bytes.Clone(request.Cached)}, device.public, anchor); err == nil {
				saved, code := cache.Usable(environment.now())
				clear(saved)
				described.Access = string(code)
			}
		}
		return described
	case "activate":
		timed, cancel := context.WithTimeout(ctx, 60*time.Second)
		defer cancel()
		if err := environment.friends.Activate(timed, request.Identity, request.Invitation); err != nil {
			return refused(err)
		}
		described.Registered, described.Active = true, true
		return described
	case "status":
		timed, cancel := context.WithTimeout(ctx, 45*time.Second)
		defer cancel()
		status, err := environment.friends.Status(timed, request.Identity)
		if err != nil {
			return refused(err)
		}
		described.Registered, described.Revoked, described.Active = status.Registered, status.Revoked, status.Active
		return described
	case "refer":
		timed, cancel := context.WithTimeout(ctx, 45*time.Second)
		defer cancel()
		link, left, err := environment.friends.Referral(timed, request.Identity)
		if err != nil {
			return refused(err)
		}
		described.Link, described.Left = link, &left
		return described
	case "http-import":
		// Offline: is this file signed for this device, and may it replace what is kept?
		previous := map[string][]byte{"http2": request.HTTP2, "http3": request.HTTP3}
		kind, record, err := importActivation([]byte(request.Activation), environment.anchor(), device.wireguardText(), previous, environment.now())
		if err != nil {
			// One of the four activation codes.
			return ControlReply{Error: err.Error()}
		}
		described.Kind, described.Record = kind, record
		return described
	}
	return ControlReply{Error: "invalid_request"}
}
