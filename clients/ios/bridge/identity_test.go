package bridge

import (
	"bytes"
	"context"
	"encoding/base64"
	"encoding/json"
	"testing"
	"time"

	"github.com/Joker20380/family_connect/carrier/desktopmesh"
)

func syntheticIdentity() []byte {
	material := make([]byte, IdentitySize)
	for index := range material {
		material[index] = byte(index + 1)
	}
	return material
}

// The expected values were produced once with this code and checked against the
// reference canonical form (sorted compact JSON, domain prefix, Ed25519) in Python.
func TestIdentityMatchesReferenceVector(test *testing.T) {
	device, err := openIdentity(syntheticIdentity())
	if err != nil {
		test.Fatal(err)
	}
	defer device.close()
	nonce := base64.StdEncoding.EncodeToString([]byte("0123456789abcdef0123456789abcdef"))
	proof, err := device.proof(nonce)
	if err != nil {
		test.Fatal(err)
	}
	expected := `{"audience":"family-connect/enrollment/v1","challenge":"MDEyMzQ1Njc4OWFiY2RlZjAxMjM0NTY3ODlhYmNkZWY=",` +
		`"public_identity":"B6N8vBQgk8i3VdwbEOhstCY3StFqqFPtC9/AsrhtHHzn8WKhC+xVmv6hleTc6EtpVo1dLLCWPrRGwGheKxfy8A==",` +
		`"schema_version":1,"signature":"a/YiUTaCET3l4Vj7+Th7mM07Kv7D1ruzAPjxGp4/ofuDkxYO5tBbtzMFfqZErRp/AlE+8faYgUWTazeThIDWBw==",` +
		`"transport":"wireguard","wireguard_public_key":"ZLEBsdC+WocEvQePmJUAH8A+jp+VIvGI3RKNmEbUhGY="}`
	if string(proof) != expected {
		test.Fatalf("proof changed: %s", proof)
	}
	if device.reference() != "0a20f6120d3b7d2a66326f7528199599" ||
		device.code() != "FC1-64B101B1D0BE5A8704BD078F9895001FC03E8E9F9522F188DD128D9846D48466" {
		test.Fatal("device reference or code changed")
	}
}

type capturedPost struct {
	nonce string
	proof []byte
}

func (capture *capturedPost) Post(_ context.Context, path string, body []byte, _ string) ([]byte, error) {
	if path == "/friends/restricted-readiness/challenge" {
		return json.Marshal(map[string]any{"challenge": capture.nonce, "expires_at": time.Now().Unix() + 60, "audience": "family-connect/enrollment/v1"})
	}
	capture.proof = bytes.Clone(body)
	return nil, &desktopmesh.ReadinessFailure{Code: "FETCH_INCOMPATIBLE_RESPONSE"}
}

// The packet tunnel signs with the carrier client and the application with this
// package. Both must produce the same bytes for the same key and challenge.
func TestProofEqualsCarrierClient(test *testing.T) {
	material, err := NewIdentity()
	if err != nil || len(material) != IdentitySize {
		test.Fatal("identity not created")
	}
	device, err := openIdentity(material)
	if err != nil {
		test.Fatal(err)
	}
	defer device.close()
	client, err := desktopmesh.NewReadinessClient(material[:64], device.wireguard)
	if err != nil {
		test.Fatal(err)
	}
	defer client.Close()
	if !bytes.Equal(client.Public(), device.public) || client.Reference() != device.reference() {
		test.Fatal("public identity differs from the carrier client")
	}
	capture := &capturedPost{nonce: base64.StdEncoding.EncodeToString(bytes.Repeat([]byte{7}, 32))}
	attempt, _ := desktopmesh.NewReadinessAttempt()
	client.Fetch(context.Background(), capture, attempt)
	own, err := device.proof(capture.nonce)
	if err != nil || len(capture.proof) == 0 || !bytes.Equal(own, capture.proof) {
		test.Fatal("proof differs from the carrier client")
	}
}

func TestIdentityRejectsDamagedMaterial(test *testing.T) {
	for _, material := range [][]byte{nil, make([]byte, 95), make([]byte, 97)} {
		if _, err := openIdentity(material); err == nil {
			test.Fatal("damaged identity accepted")
		}
	}
	device, _ := openIdentity(syntheticIdentity())
	for _, nonce := range []string{"", "AAAA", base64.StdEncoding.EncodeToString(make([]byte, 31)), base64.RawStdEncoding.EncodeToString(make([]byte, 32))} {
		if _, err := device.proof(nonce); err == nil {
			test.Fatal("invalid challenge signed")
		}
	}
	device.close()
	if _, err := device.proof(base64.StdEncoding.EncodeToString(make([]byte, 32))); err == nil {
		test.Fatal("closed identity signed")
	}
}
