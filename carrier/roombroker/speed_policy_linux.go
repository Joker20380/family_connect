package roombroker

import (
	"crypto/sha256"
	"encoding/hex"
	"strings"

	"github.com/Joker20380/family_connect/carrier/sessionprofile"
)

// speedPolicy is the profile of messages for a device: P0, unless the operator
// has named this device in speed-target or speed-targets. A plan for single
// packets goes before it.
func speedPolicy(identity Identity) (sessionprofile.Profile, error) {
	value, err := muxOperatorValue("speed-profile")
	if err != nil {
		return sessionprofile.P0, err
	}
	profile, err := sessionprofile.Parse(value)
	if err != nil {
		return sessionprofile.P0, Code("speed_profile_configuration")
	}
	if profile == sessionprofile.P0 {
		return profile, nil
	}
	target, err := muxOperatorValue("speed-target")
	if err != nil {
		return sessionprofile.P0, err
	}
	decoded, err := hex.DecodeString(target)
	if err != nil || len(decoded) != 16 {
		return sessionprofile.P0, Code("speed_profile_configuration")
	}
	targets, err := muxOperatorValueLimit("speed-targets", 132)
	if err != nil {
		return sessionprofile.P0, err
	}
	selected := map[string]bool{target: true}
	if targets != "" {
		if profile != sessionprofile.P1 {
			return sessionprofile.P0, Code("speed_profile_configuration")
		}
		members := strings.Split(targets, "\n")
		if len(members) > 4 {
			return sessionprofile.P0, Code("speed_profile_configuration")
		}
		selected = make(map[string]bool, len(members))
		for _, member := range members {
			decoded, err := hex.DecodeString(member)
			if err != nil || len(decoded) != 16 || hex.EncodeToString(decoded) != member || selected[member] {
				return sessionprofile.P0, Code("speed_profile_configuration")
			}
			selected[member] = true
		}
		if !selected[target] {
			return sessionprofile.P0, Code("speed_profile_configuration")
		}
	}
	keyHash := sha256.Sum256(identity.PublicKey[:])
	if !selected[hex.EncodeToString(keyHash[:16])] {
		return sessionprofile.P0, nil
	}
	pacing, err := muxOperatorValue("rtp-pacing")
	if err != nil || (pacing != "" && pacing != "OFF") {
		return sessionprofile.P0, Code("speed_profile_configuration")
	}
	return profile, nil
}

// lifecyclePolicy reports whether the streams of this device are followed for
// its diagnostics.
func lifecyclePolicy(identity Identity) bool {
	target, err := muxOperatorValue("speed-target")
	keyHash := sha256.Sum256(identity.PublicKey[:])
	return err == nil && target == hex.EncodeToString(keyHash[:16])
}
