// Package veil hides what a MESH session sends from the conference service that
// carries it. The content is protected by the family TLS session already, but
// its opening messages, the headers of our own packets and the names in them
// tell the service whose traffic this is. Under the veil a frame is random
// bytes to everyone without the secret of the room.
//
// The veil authenticates nobody: every device that may enter a room knows the
// secret of that room. Access is still decided by the session inside.
package veil

import (
	"crypto/aes"
	"crypto/cipher"
	"crypto/hkdf"
	"crypto/sha256"
	"errors"
	"strings"
)

// Overhead is how much longer a sealed message is than the message.
const Overhead = 12 + 16

const (
	label   = "family-connect/mesh-veil/v1"
	keySize = 16
)

// Secret names what both ends of one kind of room know and the service does
// not. The kind keeps two rooms with the same facts from sharing a key.
func Secret(kind string, facts ...string) string {
	return kind + "\x00" + strings.Join(facts, "\x00")
}

// Veil seals and opens the messages of one room.
type Veil struct{ aead cipher.AEAD }

// New derives the key of a room from its secret and its address.
func New(secret, room string) (*Veil, error) {
	if secret == "" || room == "" {
		return nil, errors.New("veil: no secret or no room")
	}
	key, err := hkdf.Key(sha256.New, []byte(secret), []byte(room), label, keySize)
	if err != nil {
		return nil, err
	}
	block, err := aes.NewCipher(key)
	if err != nil {
		return nil, err
	}
	aead, err := cipher.NewGCMWithRandomNonce(block)
	if err != nil {
		return nil, err
	}
	return &Veil{aead}, nil
}

// Seal appends the sealed message to prefix.
func (veil *Veil) Seal(prefix, message []byte) []byte {
	return veil.aead.Seal(prefix, nil, message, nil)
}

// Open appends the message to buffer. It reports false for bytes that were not
// sealed for this room, such as a message of a version without the veil.
func (veil *Veil) Open(buffer, sealed []byte) ([]byte, bool) {
	message, err := veil.aead.Open(buffer, nil, sealed, nil)
	return message, err == nil
}
