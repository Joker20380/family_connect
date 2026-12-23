package tun

import (
	"io"
	"testing"

	"github.com/xtls/xray-core/common/net"
)

var (
	phonePort = net.UDPDestination(net.IPAddress([]byte{10, 79, 0, 2}), 40000)
	dnsServer = net.UDPDestination(net.IPAddress([]byte{1, 1, 1, 1}), 53)
)

// An application goes on sending from its port while the flow behind it ends.
func TestPacketsOfAnEndingFlow(t *testing.T) {
	handler := newUdpConnectionHandler(func(conn net.Conn, _ net.Destination) {
		conn.Read(make([]byte, 16))
		conn.Close()
	}, nil)
	for number := 0; number < 200000; number++ {
		handler.HandlePacket(phonePort, dnsServer, []byte{1})
	}
}

// The dispatcher and the handler both close a flow, and the port may already have a newer one.
func TestAnOldFlowLeavesTheNewerOneAlone(t *testing.T) {
	flows := make(chan net.Conn, 3)
	handler := newUdpConnectionHandler(func(conn net.Conn, _ net.Destination) { flows <- conn }, nil)
	handler.HandlePacket(phonePort, dnsServer, []byte("first"))
	old := <-flows
	old.Close()
	handler.HandlePacket(phonePort, dnsServer, []byte("second"))
	old.Close()
	handler.HandlePacket(phonePort, dnsServer, []byte("third"))
	newer := <-flows
	for _, expected := range []string{"second", "third"} {
		buffer := make([]byte, 16)
		if count, err := newer.Read(buffer); err != nil || string(buffer[:count]) != expected {
			t.Fatal(expected, ": ", string(buffer[:count]), err)
		}
	}
	newer.Close()
	if _, err := newer.Read(make([]byte, 16)); err != io.EOF {
		t.Fatal("still open: ", err)
	}
}
