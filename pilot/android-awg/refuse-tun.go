package main

import (
	"encoding/binary"
	"net/netip"
	"strings"

	"github.com/amnezia-vpn/amneziawg-go/v3/tun"
)

const (
	protocolICMP   = 1
	protocolTCP    = 6
	protocolUDP    = 17
	protocolICMPv6 = 58
	tcpFIN         = 1
	tcpSYN         = 2
	tcpRST         = 4
	tcpACK         = 16
	answerHeadroom = 16 // Room that the TUN device may want in front of a packet.
)

// refusingTun answers at once for the connections that the server would drop in silence.
//
// The server accepts packets only from the addresses of the profile. A connection that began before
// the phone routed it into the VPN keeps the address of Wi-Fi or of the mobile network, and a profile
// without an IPv6 address has nothing to send IPv6 from. Such packets were lost without a word, and
// their owner waited: the phone's own DNS over TLS for many minutes, with every application behind it.
// A refused connection is opened again, now through the VPN.
type refusingTun struct {
	tun.Device
	addresses []netip.Prefix
}

// newRefusingTun takes the addresses of the profile, such as "10.78.0.4/32, fd78:92::4/128".
func newRefusingTun(device tun.Device, addresses string) (*refusingTun, error) {
	owned := &refusingTun{Device: device}
	for _, address := range strings.Split(addresses, ",") {
		prefix, err := netip.ParsePrefix(strings.TrimSpace(address))
		if err != nil {
			return nil, err
		}
		owned.addresses = append(owned.addresses, prefix)
	}
	return owned, nil
}

func (owned *refusingTun) Read(buffers [][]byte, sizes []int, offset int) (int, error) {
	for {
		count, err := owned.Device.Read(buffers, sizes, offset)
		carried := false
		for index := 0; index < count; index++ {
			packet := buffers[index][offset : offset+sizes[index]]
			if owned.carries(packet) {
				carried = true
				continue
			}
			if answer := refusal(packet); answer != nil {
				// A lost answer costs nothing: the next packet of the connection gets another one.
				_, _ = owned.Device.Write([][]byte{answer}, answerHeadroom)
			}
			sizes[index] = 0 // The engine passes over an empty packet.
		}
		if carried || err != nil {
			return count, err
		}
	}
}

func (owned *refusingTun) carries(packet []byte) bool {
	header, ok := parseHeader(packet)
	if !ok {
		return true // Not for this layer to judge.
	}
	for _, prefix := range owned.addresses {
		if prefix.Contains(header.source) {
			return true
		}
	}
	return false
}

type ipHeader struct {
	source, destination netip.Addr
	protocol            byte
	size                int
	fragment            bool // Not the first part of a packet, so it has no ports.
}

func parseHeader(packet []byte) (header ipHeader, ok bool) {
	switch {
	case len(packet) >= 20 && packet[0]>>4 == 4:
		header.source, _ = netip.AddrFromSlice(packet[12:16])
		header.destination, _ = netip.AddrFromSlice(packet[16:20])
		header.protocol = packet[9]
		header.size = int(packet[0]&15) * 4
		header.fragment = binary.BigEndian.Uint16(packet[6:8])&0x1fff != 0
	case len(packet) >= 40 && packet[0]>>4 == 6:
		header.source, _ = netip.AddrFromSlice(packet[8:24])
		header.destination, _ = netip.AddrFromSlice(packet[24:40])
		header.protocol = packet[6]
		header.size = 40
	default:
		return header, false
	}
	return header, header.size >= 20 && header.size <= len(packet)
}

// refusal is the answer of a host where nobody listens: a reset for TCP, an unreachable port for UDP.
// It is nil when nobody may be answered.
func refusal(packet []byte) []byte {
	header, ok := parseHeader(packet)
	if !ok || header.fragment || header.destination.IsMulticast() || header.destination == netip.AddrFrom4([4]byte{255, 255, 255, 255}) ||
		header.source.IsUnspecified() || header.source.IsMulticast() || header.source.IsLoopback() {
		return nil
	}
	payload := packet[header.size:]
	switch header.protocol {
	case protocolTCP:
		if len(payload) < 20 || payload[13]&tcpRST != 0 {
			return nil
		}
		return answerPacket(header, protocolTCP, resetSegment(payload))
	case protocolUDP:
		if len(payload) < 8 {
			return nil
		}
		// The answer quotes the refused packet, so that the phone finds the socket it came from.
		if header.source.Is4() {
			return answerPacket(header, protocolICMP, append([]byte{3, 3, 0, 0, 0, 0, 0, 0}, packet[:header.size+8]...))
		}
		return answerPacket(header, protocolICMPv6, append([]byte{1, 4, 0, 0, 0, 0, 0, 0}, packet[:min(len(packet), 1280-48)]...))
	}
	return nil
}

// resetSegment follows RFC 9293, 3.10.7.1: a reset for a connection that does not exist.
func resetSegment(segment []byte) []byte {
	reset := make([]byte, 20)
	copy(reset[0:2], segment[2:4])
	copy(reset[2:4], segment[0:2])
	reset[12] = 5 << 4
	reset[13] = tcpRST
	flags := segment[13]
	if flags&tcpACK != 0 {
		copy(reset[4:8], segment[8:12])
		return reset
	}
	length := max(0, len(segment)-int(segment[12]>>4)*4)
	if flags&tcpSYN != 0 {
		length++
	}
	if flags&tcpFIN != 0 {
		length++
	}
	binary.BigEndian.PutUint32(reset[8:12], binary.BigEndian.Uint32(segment[4:8])+uint32(length))
	reset[13] |= tcpACK
	return reset
}

// answerPacket sends the payload back to where the refused packet came from.
func answerPacket(refused ipHeader, protocol byte, payload []byte) []byte {
	from, to := refused.destination.AsSlice(), refused.source.AsSlice()
	pseudo := append(append([]byte{}, from...), to...)
	pseudo = binary.BigEndian.AppendUint32(pseudo, uint32(len(payload)))
	pseudo = append(pseudo, 0, 0, 0, protocol)
	field := 2
	switch protocol {
	case protocolTCP:
		field = 16
	case protocolICMP:
		pseudo = nil // The only checksum without the addresses.
	}
	binary.BigEndian.PutUint16(payload[field:], checksum(append(pseudo, payload...)))

	packet := make([]byte, answerHeadroom)
	if refused.source.Is4() {
		header := make([]byte, 12, 20)
		header[0] = 0x45
		binary.BigEndian.PutUint16(header[2:4], uint16(20+len(payload)))
		header[8] = 64
		header[9] = protocol
		header = append(append(header, from...), to...)
		binary.BigEndian.PutUint16(header[10:12], checksum(header))
		packet = append(packet, header...)
	} else {
		header := []byte{0x60, 0, 0, 0, 0, 0, protocol, 64}
		binary.BigEndian.PutUint16(header[4:6], uint16(len(payload)))
		packet = append(append(append(packet, header...), from...), to...)
	}
	return append(packet, payload...)
}
