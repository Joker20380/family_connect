package bridge

import (
	"encoding/json"
	"errors"
)

// uniqueJSON rejects a document that repeats a key or nests too deep. Decoders keep
// the last of two equal keys; a checked document must not carry a hidden first one.
func uniqueJSON(decoder *json.Decoder, depth int) error {
	if depth > 16 {
		return errors.New("depth")
	}
	token, err := decoder.Token()
	if err != nil {
		return err
	}
	if token == json.Delim('{') {
		keys := map[string]bool{}
		for decoder.More() {
			key, err := decoder.Token()
			name, ok := key.(string)
			if err != nil || !ok || keys[name] {
				return errors.New("key")
			}
			keys[name] = true
			if err := uniqueJSON(decoder, depth+1); err != nil {
				return err
			}
		}
		_, err = decoder.Token()
	} else if token == json.Delim('[') {
		for decoder.More() {
			if err := uniqueJSON(decoder, depth+1); err != nil {
				return err
			}
		}
		_, err = decoder.Token()
	}
	return err
}
