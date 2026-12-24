package bridge

import (
	"crypto/ecdh"
	"crypto/ed25519"
	"crypto/rand"
	"crypto/sha256"
	"encoding/base64"
	"encoding/hex"
	"encoding/json"
	"errors"
	"strings"
)

// IdentitySize is the device identity every Family Connect client keeps: an X25519
// private key, an Ed25519 seed and a WireGuard private key, 32 bytes each. The
// application stores it in the Keychain; this package never writes it anywhere.
const IdentitySize = 96

var ErrIdentity = errors.New("device identity rejected")

type identity struct {
	signing   ed25519.PrivateKey
	public    []byte
	wireguard []byte
}

func NewIdentity() ([]byte, error) {
	material := make([]byte, IdentitySize)
	if _, err := rand.Read(material); err != nil {
		return nil, ErrIdentity
	}
	opened, err := openIdentity(material)
	if err != nil {
		clear(material)
		return nil, ErrIdentity
	}
	opened.close()
	return material, nil
}

func openIdentity(material []byte) (*identity, error) {
	if len(material) != IdentitySize {
		return nil, ErrIdentity
	}
	exchange, err := ecdh.X25519().NewPrivateKey(material[:32])
	if err != nil {
		return nil, ErrIdentity
	}
	transport, err := ecdh.X25519().NewPrivateKey(material[64:])
	if err != nil {
		return nil, ErrIdentity
	}
	signing := ed25519.NewKeyFromSeed(material[32:64])
	public := append(exchange.PublicKey().Bytes(), signing.Public().(ed25519.PublicKey)...)
	wireguard := transport.PublicKey().Bytes()
	if allZero(public[:32]) || allZero(wireguard) {
		clear(signing)
		return nil, ErrIdentity
	}
	return &identity{signing: signing, public: public, wireguard: wireguard}, nil
}

func allZero(value []byte) bool {
	for _, item := range value {
		if item != 0 {
			return false
		}
	}
	return true
}

func (identity *identity) close() {
	clear(identity.signing)
	identity.signing = nil
}

// reference is the name the Friends service uses for this device.
func (identity *identity) reference() string {
	digest := sha256.Sum256(identity.public)
	return hex.EncodeToString(digest[:16])
}

// code is what the owner gives the operator to receive an HTTP activation file.
func (identity *identity) code() string {
	return "FC1-" + strings.ToUpper(hex.EncodeToString(identity.wireguard))
}

func (identity *identity) publicText() string {
	return base64.StdEncoding.EncodeToString(identity.public)
}

func (identity *identity) wireguardText() string {
	return base64.StdEncoding.EncodeToString(identity.wireguard)
}

// proof signs the transport-key binding the Friends service checks. The JSON form is
// the sorted compact one shared with device_identity.device and the other clients.
func (identity *identity) proof(nonce string) ([]byte, error) {
	decoded, err := base64.StdEncoding.DecodeString(nonce)
	if len(identity.signing) != ed25519.PrivateKeySize || err != nil || len(decoded) != 32 ||
		base64.StdEncoding.EncodeToString(decoded) != nonce {
		return nil, ErrIdentity
	}
	binding := map[string]any{"schema_version": 1, "public_identity": identity.publicText(),
		"wireguard_public_key": identity.wireguardText(), "challenge": nonce,
		"audience": "family-connect/enrollment/v1", "transport": "wireguard"}
	raw, err := json.Marshal(binding)
	if err != nil {
		return nil, ErrIdentity
	}
	message := append([]byte("family-connect/transport-key-binding/v1\x00"), raw...)
	defer clear(message)
	binding["signature"] = base64.StdEncoding.EncodeToString(ed25519.Sign(identity.signing, message))
	return json.Marshal(binding)
}
