package main

import (
	"encoding/binary"
	"fmt"
	"net"
	"testing"
	"time"

	"golang.org/x/sys/unix"
)

// ownAddress is an address of this machine that a profile may name: not a loopback one.
func ownAddress(t *testing.T) string {
	t.Helper()
	addresses, err := net.InterfaceAddrs()
	if err != nil {
		t.Fatal(err)
	}
	for _, address := range addresses {
		if network, ok := address.(*net.IPNet); ok && network.IP.To4() != nil && network.IP.IsGlobalUnicast() {
			return network.IP.String()
		}
	}
	t.Skip("this machine has no IPv4 network")
	return ""
}

// dnsQuestion is what the phone sends to the DNS server of the VPN.
func dnsQuestion(port uint16) []byte {
	query := []byte{12, 34, 1, 0, 0, 1, 0, 0, 0, 0, 0, 0, 7, 'e', 'x', 'a', 'm', 'p', 'l', 'e', 3, 'c', 'o', 'm', 0, 0, 1, 0, 1}
	packet := []byte{0x45, 0, 0, 0, 0, 0, 0, 0, 64, 17, 0, 0, 10, 79, 0, 2, 1, 1, 1, 1}
	binary.BigEndian.PutUint16(packet[2:], uint16(28+len(query)))
	var sum uint32
	for index := 0; index < len(packet); index += 2 {
		sum += uint32(binary.BigEndian.Uint16(packet[index:]))
	}
	for sum>>16 != 0 {
		sum = sum&0xffff + sum>>16
	}
	binary.BigEndian.PutUint16(packet[10:], ^uint16(sum))
	packet = binary.BigEndian.AppendUint16(packet, port)
	packet = append(packet, 0, 53)
	packet = binary.BigEndian.AppendUint16(packet, uint16(8+len(query)))
	return append(append(packet, 0, 0), query...)
}

// The phone sends from the moment it has the VPN, and the bridge needs some time to start.
func TestFirstQuestionsReachTheServer(t *testing.T) {
	server, err := net.Listen("tcp4", net.JoinHostPort(ownAddress(t), "0"))
	if err != nil {
		t.Fatal(err)
	}
	defer server.Close()
	address := server.Addr().(*net.TCPAddr)
	profile := fmt.Sprintf(`{"type":"vless-reality-v1","server":"%s","port":%d,"id":"11111111-2222-4333-8444-555555555555","public_key":"zo060cy2M-x7cMF4FKXHbs0CloUFDTRHRboFhw5YfVk","server_name":"android.test","short_id":"0102030405060708"}`, address.IP, address.Port)
	for start := 0; start < 5; start++ {
		phone, err := unix.Socketpair(unix.AF_UNIX, unix.SOCK_SEQPACKET, 0)
		if err != nil {
			t.Fatal(err)
		}
		const questions = 3
		for number := 0; number < questions; number++ {
			if _, err := unix.Write(phone[1], dnsQuestion(uint16(40000+number))); err != nil {
				t.Fatal(err)
			}
		}
		session := fcTcpStart(int32(phone[0]), profile, 0)
		if session <= 0 {
			t.Fatal("start ", session)
		}
		// Every question opens a connection to the server.
		for number := 0; number < questions; number++ {
			server.(*net.TCPListener).SetDeadline(time.Now().Add(5 * time.Second))
			connection, err := server.Accept()
			if err != nil {
				t.Fatal("start ", start, ", question ", number, ": ", err)
			}
			defer connection.Close()
		}
		if fcTcpStop(session) != 1 {
			t.Fatal("not stopped")
		}
		unix.Close(phone[0])
		unix.Close(phone[1])
	}
}
