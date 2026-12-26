package bridge

import (
	"context"
	"crypto/ed25519"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"strings"
	"testing"
	"time"
)

func ask(test *testing.T, friends *Friends, request any) ControlReply {
	test.Helper()
	raw, ok := request.([]byte)
	if !ok {
		raw, _ = json.Marshal(request)
	}
	var reply ControlReply
	answer := control(context.Background(), raw, controlEnvironment{friends: friends, now: time.Now, anchor: activationAnchor})
	if err := json.Unmarshal(answer, &reply); err != nil {
		test.Fatalf("reply is not JSON: %s", answer)
	}
	return reply
}

func TestControlIdentityActivateStatus(test *testing.T) {
	_, _, friends := newFriendsService(test)
	created := ask(test, friends, ControlRequest{Action: "identity"})
	if !created.OK || len(created.Identity) != IdentitySize || len(created.Device) != 32 || !strings.HasPrefix(created.Code, "FC1-") || len(created.Code) != 68 {
		test.Fatalf("identity reply %+v", created)
	}
	described := ask(test, friends, ControlRequest{Action: "describe", Identity: created.Identity})
	if !described.OK || described.Device != created.Device || described.Code != created.Code || described.Access != "MISSING" || described.Identity != nil {
		test.Fatalf("describe reply %+v", described)
	}
	denied := ask(test, friends, ControlRequest{Action: "describe", Identity: created.Identity,
		Cached: []byte(`{"response":null,"denied":true,"next_attempt":0}`)})
	if !denied.OK || denied.Access != "AUTHORIZATION_REJECTED" {
		test.Fatalf("denied state reads %+v", denied)
	}
	if status := ask(test, friends, ControlRequest{Action: "status", Identity: created.Identity}); !status.OK || status.Registered || status.Active {
		test.Fatalf("status before activation %+v", status)
	}
	if link := ask(test, friends, ControlRequest{Action: "refer", Identity: created.Identity}); link.OK || link.Error != "access_rejected" || link.Link != "" || link.Left != nil {
		test.Fatalf("link before activation %+v", link)
	}
	if rejected := ask(test, friends, ControlRequest{Action: "activate", Identity: created.Identity, Invitation: "FC-FFFF-FFFF-FFFF-FFFF-FFFF-FFFF-FFFF-FFFF"}); rejected.OK || rejected.Error != "access_rejected" {
		test.Fatalf("unknown invitation %+v", rejected)
	}
	if invalid := ask(test, friends, ControlRequest{Action: "activate", Identity: created.Identity, Invitation: "hello"}); invalid.OK || invalid.Error != "invalid_invitation" {
		test.Fatalf("malformed invitation %+v", invalid)
	}
	activated := ask(test, friends, ControlRequest{Action: "activate", Identity: created.Identity, Invitation: syntheticInvitation})
	if !activated.OK || !activated.Active || !activated.Registered || activated.Device != created.Device {
		test.Fatalf("activation %+v", activated)
	}
	if status := ask(test, friends, ControlRequest{Action: "status", Identity: created.Identity}); !status.OK || !status.Registered || !status.Active || status.Revoked {
		test.Fatalf("status after activation %+v", status)
	}
	if link := ask(test, friends, ControlRequest{Action: "refer", Identity: created.Identity}); !link.OK || link.Link != friendsOrigin+"/invite/#"+strings.Repeat("ab", 32) ||
		link.Left == nil || *link.Left != 487 || link.Device != created.Device {
		test.Fatalf("link after activation %+v", link)
	}
	if imported := ask(test, friends, ControlRequest{Action: "http-import", Identity: created.Identity, Activation: "{}"}); imported.OK || imported.Error != "activation_rejected" {
		test.Fatalf("an unsigned activation file: %+v", imported)
	}
}

// The code the application shows is the request the operator's tool takes, and the
// file made for it is accepted by this device only, into the slot of its kind.
func TestControlImportsAnActivationFileForTheShownCode(test *testing.T) {
	lab := newActivationLab(test)
	material, err := NewIdentity()
	if err != nil {
		test.Fatal(err)
	}
	environment := controlEnvironment{now: func() time.Time { return lab.now }, anchor: func() ed25519.PublicKey { return lab.anchor }}
	call := func(request ControlRequest) ControlReply {
		test.Helper()
		raw, _ := json.Marshal(request)
		var reply ControlReply
		if err := json.Unmarshal(control(context.Background(), raw, environment), &reply); err != nil {
			test.Fatal(err)
		}
		return reply
	}
	described := call(ControlRequest{Action: "describe", Identity: material})
	key, err := hex.DecodeString(strings.TrimPrefix(described.Code, "FC1-"))
	if !described.OK || err != nil || len(key) != 32 || strings.ToUpper(described.Code) != described.Code {
		test.Fatalf("device code %q", described.Code)
	}
	stranger := lab.grant("h2", 9)
	if refused := call(ControlRequest{Action: "http-import", Identity: material, Activation: string(lab.file(stranger))}); refused.OK || refused.Error != "activation_rejected" {
		test.Fatalf("a file of another device: %+v", refused)
	}
	lab.device = base64.StdEncoding.EncodeToString(key)
	second := call(ControlRequest{Action: "http-import", Identity: material, Activation: string(lab.file(lab.grant("h2", 5)))})
	third := call(ControlRequest{Action: "http-import", Identity: material, Activation: string(lab.file(lab.grant("h3", 2)))})
	if !second.OK || second.Kind != "http2" || len(second.Record) == 0 || second.Code != described.Code ||
		!third.OK || third.Kind != "http3" || len(third.Record) == 0 {
		test.Fatalf("import: %+v, %+v", second, third)
	}
	// The kept records travel with every later import: a file never replaces a newer one of its kind.
	older := lab.file(lab.grant("h2", 4))
	if stale := call(ControlRequest{Action: "http-import", Identity: material, Activation: string(older), HTTP2: second.Record, HTTP3: third.Record}); stale.OK || stale.Error != "activation_rollback" {
		test.Fatalf("an older file: %+v", stale)
	}
	if other := call(ControlRequest{Action: "http-import", Identity: material, Activation: string(older), HTTP3: third.Record}); !other.OK || other.Kind != "http2" {
		test.Fatalf("the record of the other kind decided: %+v", other)
	}
	late := lab.grant("h2", 6)
	late["expiresAt"] = lab.now.Unix()
	if expired := call(ControlRequest{Action: "http-import", Identity: material, Activation: string(lab.file(late)), HTTP2: second.Record}); expired.OK || expired.Error != "activation_expired" {
		test.Fatalf("an expired file: %+v", expired)
	}
	plain := lab.grant("h2", 7)
	plain["version"] = 1
	if foreign := call(ControlRequest{Action: "http-import", Identity: material, Activation: string(lab.file(plain))}); foreign.OK || foreign.Error != "activation_unsupported" {
		test.Fatalf("a TCP profile: %+v", foreign)
	}
}

func TestControlRejectsMalformedRequests(test *testing.T) {
	_, _, friends := newFriendsService(test)
	for _, raw := range []string{``, `null`, `[]`, `{"action":"identity","extra":1}`, `{"action":"identity","action":"status"}`,
		`{"action":"identity"} {"action":"identity"}`, `{"action":"exec"}`, `{"action":"status"}`,
		`{"action":"status","identity":"AAAA"}`, `{"action":"describe","identity":"` + strings.Repeat("A", MaxControl) + `"}`} {
		if reply := ask(test, friends, []byte(raw)); reply.OK || (reply.Error != "invalid_request" && reply.Error != "identity_rejected") {
			test.Fatalf("%q accepted: %+v", raw, reply)
		}
	}
}
