package main

import (
	"errors"

	"github.com/amnezia-vpn/amneziawg-go/v3/conn"
)

var errSocketNotProtected = errors.New("VPN socket refused")

// protectedBind keeps the sockets of the engine outside the VPN from their very first packet.
//
// The engine sends its handshake as soon as the bind is open. If Android already routes this
// application into the VPN, a handshake sent before VpnService.protect goes into the tunnel that
// it should open and is lost, and the engine repeats it only after five seconds.
type protectedBind struct {
	conn.Bind
	protect func(descriptor int) bool
}

func (bind *protectedBind) Open(port uint16) ([]conn.ReceiveFunc, uint16, error) {
	receivers, actual, err := bind.Bind.Open(port)
	if err != nil {
		return nil, 0, err
	}
	// One receiver for each socket, IPv4 first. Asked about an IPv6 socket that a phone does not
	// have, the engine does not answer with an error but crashes.
	if !bind.protectSockets(len(receivers) > 1) {
		bind.Bind.Close()
		return nil, 0, errSocketNotProtected
	}
	return receivers, actual, nil
}

func (bind *protectedBind) protectSockets(ipv6 bool) bool {
	sockets, ok := bind.Bind.(conn.PeekLookAtSocketFd)
	if !ok {
		return false
	}
	descriptor, err := sockets.PeekLookAtSocketFd4()
	if err != nil || !bind.protect(descriptor) {
		return false
	}
	if !ipv6 {
		return true
	}
	descriptor, err = sockets.PeekLookAtSocketFd6()
	return err == nil && bind.protect(descriptor)
}
