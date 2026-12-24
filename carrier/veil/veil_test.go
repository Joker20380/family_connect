package veil

import (
	"bytes"
	"testing"
)

func room(test *testing.T, secret, address string) *Veil {
	test.Helper()
	veil, err := New(secret, address)
	if err != nil {
		test.Fatal(err)
	}
	return veil
}

func TestOnlyTheSameRoomAndSecretOpenAMessage(test *testing.T) {
	message := bytes.Repeat([]byte("FRS1 gateway.family-connect.test "), 200)
	ours := room(test, Secret("seed", "family", "gateway"), "https://example.test/j/1")
	prefix := []byte("picture")
	sealed := ours.Seal(append([]byte(nil), prefix...), message)
	if len(sealed) != len(prefix)+len(message)+Overhead || !bytes.HasPrefix(sealed, prefix) {
		test.Fatalf("sealed %d bytes into %d", len(message), len(sealed))
	}
	body := sealed[len(prefix):]
	if bytes.Contains(body, []byte("FRS1")) || bytes.Contains(body, []byte("family")) {
		test.Fatal("the service still reads the message")
	}
	for _, same := range []*Veil{ours, room(test, Secret("seed", "family", "gateway"), "https://example.test/j/1")} {
		if opened, ok := same.Open(nil, body); !ok || !bytes.Equal(opened, message) {
			test.Fatal("the other end of the room cannot read the message")
		}
	}
	for name, stranger := range map[string]*Veil{
		"other room":    room(test, Secret("seed", "family", "gateway"), "https://example.test/j/2"),
		"other gateway": room(test, Secret("seed", "family", "other"), "https://example.test/j/1"),
		"other kind":    room(test, Secret("dedicated", "family", "gateway"), "https://example.test/j/1"),
		"other split":   room(test, Secret("seed", "familygateway"), "https://example.test/j/1"),
	} {
		if _, ok := stranger.Open(nil, body); ok {
			test.Errorf("%s opened the message", name)
		}
	}
}

func TestSealedMessagesNeverRepeatAndRefuseChanges(test *testing.T) {
	ours := room(test, "secret", "room")
	first, second := ours.Seal(nil, []byte("same")), ours.Seal(nil, []byte("same"))
	if bytes.Equal(first, second) {
		test.Fatal("equal messages look equal to the service")
	}
	for index := range first {
		changed := append([]byte(nil), first...)
		changed[index] ^= 1
		if _, ok := ours.Open(nil, changed); ok {
			test.Fatalf("change of byte %d was not noticed", index)
		}
	}
	for size := range Overhead {
		if _, ok := ours.Open(nil, first[:size]); ok {
			test.Fatalf("%d bytes accepted as a message", size)
		}
	}
	if opened, ok := ours.Open([]byte("kept "), second); !ok || string(opened) != "kept same" {
		test.Fatalf("message was not appended: %q", opened)
	}
}

func TestIncompleteSecretIsRefused(test *testing.T) {
	for _, pair := range [][2]string{{"", "room"}, {"secret", ""}} {
		if _, err := New(pair[0], pair[1]); err == nil {
			test.Errorf("key without a full secret: %q", pair)
		}
	}
}

func BenchmarkSealAndOpen(bench *testing.B) {
	ours, err := New("secret", "room")
	if err != nil {
		bench.Fatal(err)
	}
	message := make([]byte, 8216)
	sealed, opened := make([]byte, 0, len(message)+Overhead), make([]byte, 0, len(message))
	bench.SetBytes(int64(len(message)))
	for bench.Loop() {
		if _, ok := ours.Open(opened, ours.Seal(sealed, message)); !ok {
			bench.Fatal("message was lost")
		}
	}
}
