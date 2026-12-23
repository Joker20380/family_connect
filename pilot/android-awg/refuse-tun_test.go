package main

import (
	"bytes"
	"encoding/binary"
	"net"
	"net/netip"
	"testing"

	"github.com/amnezia-vpn/amneziawg-go/v3/device"
)

const profileAddresses = "10.78.0.4/32, fd78:92:0:0:0:0:0:4/128"

// phonePacket is a packet of the phone; the segment begins with the ports.
func phonePacket(source, destination string, protocol byte, segment []byte) []byte {
	from, to := netip.MustParseAddr(source).AsSlice(), netip.MustParseAddr(destination).AsSlice()
	if len(from) == 16 {
		packet := binary.BigEndian.AppendUint16([]byte{0x60, 0, 0, 0}, uint16(len(segment)))
		return append(append(append(append(packet, protocol, 64), from...), to...), segment...)
	}
	packet := []byte{0x45, 0, 0, 0, 0, 1, 0x40, 0, 64, protocol, 0, 0}
	binary.BigEndian.PutUint16(packet[2:4], uint16(20+len(segment)))
	return append(append(append(packet, from...), to...), segment...)
}

func tcpSegment(sequence, acknowledgment uint32, flags byte, data string) []byte {
	segment := make([]byte, 20)
	binary.BigEndian.PutUint16(segment[0:2], 40000)
	binary.BigEndian.PutUint16(segment[2:4], 853)
	binary.BigEndian.PutUint32(segment[4:8], sequence)
	binary.BigEndian.PutUint32(segment[8:12], acknowledgment)
	segment[12] = 5 << 4
	segment[13] = flags
	return append(segment, data...)
}

func udpSegment(data string) []byte {
	return append([]byte{0x9c, 0x40, 0x01, 0xbb, 0, byte(8 + len(data)), 0, 0}, data...)
}

// scriptedTun gives the packets of the phone and collects what the phone gets back.
type scriptedTun struct {
	testTun
	packets [][]byte
}

func (device *scriptedTun) BatchSize() int { return 4 }
func (device *scriptedTun) Read(buffers [][]byte, sizes []int, offset int) (int, error) {
	if len(device.packets) == 0 {
		return 0, net.ErrClosed
	}
	count := min(len(buffers), len(device.packets))
	for index, packet := range device.packets[:count] {
		sizes[index] = copy(buffers[index][offset:], packet)
	}
	device.packets = device.packets[count:]
	return count, nil
}

// pass sends the packets through the layer and returns what the engine and the phone receive.
func pass(test *testing.T, addresses string, packets ...[]byte) (engine, phone [][]byte) {
	test.Helper()
	script := &scriptedTun{testTun: testTun{written: make(chan []byte, 64)}, packets: packets}
	layer, err := newRefusingTun(script, addresses)
	if err != nil {
		test.Fatal(err)
	}
	buffers, sizes := make([][]byte, layer.BatchSize()), make([]int, layer.BatchSize())
	for index := range buffers {
		buffers[index] = make([]byte, 2048)
	}
	for {
		count, err := layer.Read(buffers, sizes, device.MessageTransportHeaderSize)
		for index := 0; index < count; index++ {
			if sizes[index] > 0 {
				engine = append(engine, bytes.Clone(buffers[index][device.MessageTransportHeaderSize:][:sizes[index]]))
			}
		}
		if err != nil {
			break
		}
	}
	for len(script.written) > 0 {
		phone = append(phone, <-script.written)
	}
	return engine, phone
}

// opened checks the addresses and both checksums of an answer and returns what is after the IP header.
func opened(test *testing.T, packet []byte, source, destination string, protocol byte) []byte {
	test.Helper()
	header, ok := parseHeader(packet)
	if !ok || header.source != netip.MustParseAddr(source) || header.destination != netip.MustParseAddr(destination) || header.protocol != protocol {
		test.Fatalf("answer %+v", header)
	}
	payload := packet[header.size:]
	pseudo := append(header.source.AsSlice(), header.destination.AsSlice()...)
	if header.source.Is4() {
		if checksum(packet[:20]) != 0 || int(binary.BigEndian.Uint16(packet[2:4])) != len(packet) {
			test.Fatal("IPv4 header")
		}
		pseudo = binary.BigEndian.AppendUint16(append(pseudo, 0, protocol), uint16(len(payload)))
	} else {
		if int(binary.BigEndian.Uint16(packet[4:6])) != len(payload) {
			test.Fatal("IPv6 header")
		}
		pseudo = append(binary.BigEndian.AppendUint32(pseudo, uint32(len(payload))), 0, 0, 0, protocol)
	}
	if protocol == protocolICMP {
		pseudo = nil
	}
	if checksum(append(pseudo, payload...)) != 0 {
		test.Fatal("checksum")
	}
	return payload
}

func TestPacketsOfTheProfilePassUntouched(test *testing.T) {
	packets := [][]byte{
		phonePacket("10.78.0.4", "1.1.1.1", protocolTCP, tcpSegment(7, 0, tcpSYN, "")),
		phonePacket("fd78:92::4", "2606:4700:4700::1111", protocolUDP, udpSegment("question")),
		phonePacket("10.78.0.4", "192.0.2.1", protocolICMP, []byte{8, 0, 0, 0, 0, 0, 0, 0}),
		{1, 2, 3},
	}
	engine, phone := pass(test, profileAddresses, packets...)
	if len(engine) != len(packets) || len(phone) != 0 {
		test.Fatal("engine got ", len(engine), ", phone got ", len(phone))
	}
	for index, packet := range packets {
		if !bytes.Equal(engine[index], packet) {
			test.Fatal("changed packet ", index)
		}
	}
}

func TestOldConnectionIsResetAndTheRestGoesOn(test *testing.T) {
	own := phonePacket("10.78.0.4", "1.1.1.1", protocolTCP, tcpSegment(7, 0, tcpSYN, ""))
	for _, address := range [][2]string{{"192.168.1.10", "1.1.1.1"}, {"2001:db8::10", "2606:4700:4700::1111"}} {
		old := phonePacket(address[0], address[1], protocolTCP, tcpSegment(1000, 2000, tcpACK, "query"))
		engine, phone := pass(test, profileAddresses, old, own, old)
		if len(engine) != 1 || !bytes.Equal(engine[0], own) || len(phone) != 2 {
			test.Fatal("engine got ", len(engine), ", phone got ", len(phone))
		}
		reset := opened(test, phone[0], address[1], address[0], protocolTCP)
		// The phone accepts a reset only with exactly the number that it expects next.
		if binary.BigEndian.Uint16(reset[0:2]) != 853 || binary.BigEndian.Uint16(reset[2:4]) != 40000 ||
			binary.BigEndian.Uint32(reset[4:8]) != 2000 || reset[13] != tcpRST || len(reset) != 20 {
			test.Fatalf("reset %x", reset)
		}
	}
}

func TestConnectionThatCannotOpenIsRefused(test *testing.T) {
	_, phone := pass(test, profileAddresses,
		phonePacket("192.168.1.10", "1.1.1.1", protocolTCP, tcpSegment(0xffffffff, 0, tcpSYN, "")),
		phonePacket("192.168.1.10", "1.1.1.1", protocolTCP, tcpSegment(10, 0, tcpFIN, "abc")))
	for index, expected := range []uint32{0, 14} {
		reset := opened(test, phone[index], "1.1.1.1", "192.168.1.10", protocolTCP)
		if binary.BigEndian.Uint32(reset[4:8]) != 0 || binary.BigEndian.Uint32(reset[8:12]) != expected || reset[13] != tcpRST|tcpACK {
			test.Fatalf("reset %x", reset)
		}
	}
}

func TestRefusedDatagramFindsItsSocket(test *testing.T) {
	long := string(bytes.Repeat([]byte{'x'}, 200))
	old := phonePacket("192.168.1.10", "1.1.1.1", protocolUDP, udpSegment(long))
	_, phone := pass(test, profileAddresses, old)
	if message := opened(test, phone[0], "1.1.1.1", "192.168.1.10", protocolICMP); message[0] != 3 || message[1] != 3 || !bytes.Equal(message[8:], old[:28]) {
		test.Fatalf("answer %x", message)
	}
	// A profile without an IPv6 address: the phone still sends IPv6, from an address of its own.
	ipv6 := phonePacket("fd79:fc::2", "2001:db8::1", protocolUDP, udpSegment(long))
	engine, phone := pass(test, "10.78.0.4/32", ipv6)
	if len(engine) != 0 {
		test.Fatal("IPv6 was sent to a server that does not accept it")
	}
	if message := opened(test, phone[0], "2001:db8::1", "fd79:fc::2", protocolICMPv6); message[0] != 1 || message[1] != 4 || !bytes.Equal(message[8:], ipv6) {
		test.Fatalf("answer %x", message)
	}
	huge := phonePacket("fd79:fc::2", "2001:db8::1", protocolUDP, append(udpSegment(""), make([]byte, 1300)...))
	if _, phone = pass(test, "10.78.0.4/32", huge); len(phone[0]) != 1280 {
		test.Fatal("answer of ", len(phone[0]), " bytes")
	}
}

func TestNobodyIsAnsweredTwiceOrByMistake(test *testing.T) {
	fragment := phonePacket("192.168.1.10", "1.1.1.1", protocolUDP, udpSegment("middle"))
	fragment[7] = 10
	short := phonePacket("192.168.1.10", "1.1.1.1", protocolTCP, []byte{1, 2, 3})
	options := phonePacket("192.168.1.10", "1.1.1.1", protocolUDP, udpSegment(""))
	options[0] = 0x4f
	for name, packet := range map[string][]byte{
		"reset":     phonePacket("192.168.1.10", "1.1.1.1", protocolTCP, tcpSegment(1, 2, tcpRST|tcpACK, "")),
		"fragment":  fragment,
		"short":     short,
		"multicast": phonePacket("192.168.1.10", "224.0.0.251", protocolUDP, udpSegment("name")),
		"broadcast": phonePacket("192.168.1.10", "255.255.255.255", protocolUDP, udpSegment("name")),
		"nobody":    phonePacket("::", "ff02::16", protocolICMPv6, []byte{143, 0, 0, 0, 0, 0, 0, 0}),
		"ping":      phonePacket("192.168.1.10", "1.1.1.1", protocolICMP, []byte{8, 0, 0, 0, 0, 0, 0, 0}),
	} {
		if engine, phone := pass(test, profileAddresses, packet); len(engine) != 0 || len(phone) != 0 {
			test.Fatal(name, ": engine got ", len(engine), ", phone got ", len(phone))
		}
	}
	// A header that lies about its length is left to the engine, which checks it itself.
	if engine, phone := pass(test, profileAddresses, options[:24]); len(engine) != 1 || len(phone) != 0 {
		test.Fatal("broken header")
	}
}

func TestAddressesOfTheProfileAreRequired(test *testing.T) {
	for _, addresses := range []string{"", "10.78.0.4", "10.78.0.4/32,", "name/32"} {
		if _, err := newRefusingTun(&testTun{}, addresses); err == nil {
			test.Fatal("accepted ", addresses)
		}
	}
}
