//go:build !linux && !darwin

package mtslinktest

import "syscall"

var ordinarySegments func(_, _ string, _ syscall.RawConn) error
