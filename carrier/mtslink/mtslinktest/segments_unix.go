//go:build linux || darwin

package mtslinktest

import (
	"syscall"

	"golang.org/x/sys/unix"
)

// ordinarySegments makes a listener take segments as long as those of a real
// network. On its own machine they are longer than the window that holds them.
func ordinarySegments(_, _ string, socket syscall.RawConn) (err error) {
	if failure := socket.Control(func(descriptor uintptr) {
		err = unix.SetsockoptInt(int(descriptor), unix.IPPROTO_TCP, unix.TCP_MAXSEG, 1400)
	}); failure != nil {
		return failure
	}
	return err
}
