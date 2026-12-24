//go:build !linux

package roombroker

import "github.com/Joker20380/family_connect/carrier/sessionprofile"

func speedPolicy(identity Identity) (sessionprofile.Profile, error) { return sessionprofile.P0, nil }

func lifecyclePolicy(identity Identity) bool { return false }
