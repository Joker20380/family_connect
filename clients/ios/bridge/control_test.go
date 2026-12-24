package bridge

import (
	"context"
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
	answer := control(context.Background(), raw, controlEnvironment{friends: friends, now: time.Now})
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
	if imported := ask(test, friends, ControlRequest{Action: "http-import", Identity: created.Identity, Activation: "{}"}); imported.OK || imported.Error != "activation_unsupported" {
		test.Fatalf("a build without HTTP modes accepted an activation file: %+v", imported)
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
