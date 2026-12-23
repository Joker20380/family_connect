package main

import (
	"bytes"
	"crypto/ecdh"
	"crypto/rand"
	"encoding/binary"
	"fmt"
	"net"
	"os"
	"sync"
	"testing"
	"time"

	"github.com/amnezia-vpn/amneziawg-go/v3/conn/bindtest"
	"github.com/amnezia-vpn/amneziawg-go/v3/device"
	"github.com/amnezia-vpn/amneziawg-go/v3/tun"
)

type testTun struct {
	closed   chan struct{}
	once     sync.Once
	incoming chan []byte // What the phone sends.
	written  chan []byte
}

func (device *testTun) File() *os.File           { return nil }
func (device *testTun) Name() (string, error)    { return "synthetic", nil }
func (device *testTun) MTU() (int, error)        { return 1280, nil }
func (device *testTun) Events() <-chan tun.Event { return nil }
func (device *testTun) BatchSize() int           { return 1 }
func (device *testTun) Read(packets [][]byte, sizes []int, offset int) (int, error) {
	select {
	case packet := <-device.incoming:
		sizes[0] = copy(packets[0][offset:], packet)
		return 1, nil
	case <-device.closed:
		return 0, net.ErrClosed
	}
}
func (device *testTun) Write(packets [][]byte, offset int) (int, error) {
	for _, packet := range packets {
		device.written <- bytes.Clone(packet[offset:])
	}
	return len(packets), nil
}
func (device *testTun) Close() error { device.once.Do(func() { close(device.closed) }); return nil }
func fixtureTun() (*healthTun, *testTun) {
	device := &testTun{closed: make(chan struct{}), incoming: make(chan []byte, 8), written: make(chan []byte, 8)}
	return newHealthTun(device), device
}
func question() []byte {
	return []byte{12, 34, 1, 0, 0, 1, 0, 0, 0, 0, 0, 0, 1, 'x', 7, 'e', 'x', 'a', 'm', 'p', 'l', 'e', 3, 'c', 'o', 'm', 0, 0, 1, 0, 1}
}

// injected is the next question that the tunnel carries to the server.
func injected(test *testing.T, owner *healthTun) []byte {
	packet := make([]byte, 1280)
	sizes := make([]int, 1)
	if count, err := owner.Read([][]byte{packet}, sizes, 0); err != nil || count != 1 {
		test.Fatal("injected query", err)
	}
	return packet[:sizes[0]]
}

// answered is what the DNS server returns for a question, with the given text instead of the question's own.
func answered(packet, text []byte) []byte {
	reply := append(bytes.Clone(packet[:28]), text...)
	binary.BigEndian.PutUint16(reply[2:4], uint16(len(reply)))
	binary.BigEndian.PutUint16(reply[24:26], uint16(len(reply)-20))
	copy(reply[12:16], packet[16:20])
	copy(reply[16:20], packet[12:16])
	copy(reply[20:22], packet[22:24])
	copy(reply[22:24], packet[20:22])
	reply[30] = 0x81
	reply[31] = 0x80
	return reply
}

// The phone sends from the moment it has the VPN, and the engine needs some time to start.
func TestFirstPacketsReachTheServer(test *testing.T) {
	keys := [2]*ecdh.PrivateKey{}
	for index := range keys {
		key, err := ecdh.X25519().GenerateKey(rand.Reader)
		if err != nil {
			test.Fatal(err)
		}
		keys[index] = key
	}
	owner, phone := fixtureTun()
	_, server := fixtureTun()
	packets := [][]byte{}
	for _, text := range []string{"first", "second", "third"} {
		packets = append(packets, phonePacket("10.78.0.4", "1.1.1.1", protocolUDP, udpSegment(text)))
		phone.incoming <- packets[len(packets)-1]
	}
	tunnels, binds := [2]tun.Device{owner, server}, bindtest.NewChannelBinds()
	for index, settings := range [2]string{"endpoint=127.0.0.1:1\nallowed_ip=0.0.0.0/0", "allowed_ip=10.78.0.4/32"} {
		engine := device.NewDevice(tunnels[index], binds[index], device.NewLogger(device.LogLevelSilent, ""))
		defer engine.Close()
		if err := engine.IpcSet(fmt.Sprintf("private_key=%x\npublic_key=%x\n%s\n", keys[index].Bytes(), keys[1-index].PublicKey().Bytes(), settings)); err != nil {
			test.Fatal(err)
		}
		if err := engine.Up(); err != nil {
			test.Fatal(err)
		}
	}
	if len(phone.incoming) != len(packets) {
		test.Fatal("taken before the engine runs")
	}
	owner.start()
	for _, packet := range packets {
		select {
		case received := <-server.written:
			if !bytes.Equal(received, packet) {
				test.Fatal("another packet")
			}
		case <-time.After(5 * time.Second):
			test.Fatal("lost packet")
		}
	}
}
func TestHealthPacketAndStrictDemultiplex(test *testing.T) {
	owner, device := fixtureTun()
	defer owner.Close()
	query := question()
	answer := make(chan []byte, 1)
	go func() { answer <- owner.query("10.78.0.4", query, time.Second) }()
	packet := injected(test, owner)
	if checksum(packet[:20]) != 0 || !bytes.Equal(packet[28:], query) || binary.BigEndian.Uint16(packet[22:24]) != 53 {
		test.Fatal("invalid packet")
	}
	reply := answered(packet, packet[28:])
	foreign := bytes.Clone(reply)
	foreign[28] ^= 1
	if count, err := owner.Write([][]byte{foreign}, 0); err != nil || count != 1 {
		test.Fatal("ordinary packet write")
	}
	if !bytes.Equal(<-device.written, foreign) {
		test.Fatal("unrelated packet modified")
	}
	if count, err := owner.Write([][]byte{reply}, 0); err != nil || count != 1 {
		test.Fatal("probe response write")
	}
	select {
	case received := <-answer:
		if !bytes.Equal(received, reply[28:]) {
			test.Fatal("response mismatch")
		}
	case <-time.After(2 * time.Second):
		test.Fatal("probe stalled")
	}
	if len(device.written) != 0 {
		test.Fatal("probe leaked into kernel")
	}
}

// Applications that asked before the tunnel do not wait for each other.
func TestHealthQuestionsTogether(test *testing.T) {
	owner, device := fixtureTun()
	defer owner.Close()
	for round := 0; round < 2; round++ {
		var waiting sync.WaitGroup
		for number := 0; number < healthRequests; number++ {
			waiting.Add(1)
			go func() {
				defer waiting.Done()
				query := question()
				query[13] = byte('a' + number)
				if received := owner.query("10.78.0.4", query, 2*time.Second); !bytes.Contains(received, query[12:]) {
					test.Errorf("question %d: %v", number, received)
				}
			}()
		}
		packets := make([][]byte, healthRequests)
		ports := map[uint16]bool{}
		for number := range packets {
			packets[number] = injected(test, owner)
			ports[binary.BigEndian.Uint16(packets[number][20:22])] = true
		}
		if len(ports) != healthRequests {
			test.Fatal("shared port")
		}
		began := time.Now()
		if owner.query("10.78.0.4", question(), time.Second) != nil || time.Since(began) > 500*time.Millisecond {
			test.Fatal("no bound")
		}
		for number := range packets {
			packet := packets[len(packets)-1-number]
			if _, err := owner.Write([][]byte{answered(packet, packet[28:])}, 0); err != nil {
				test.Fatal(err)
			}
		}
		waiting.Wait()
	}
	if len(device.written) != 0 || len(owner.requests) != 0 {
		test.Fatal("questions left behind")
	}
}

// An answer repeats the question alone, not the EDNS record that may follow it.
func TestHealthQuestionWithEDNS(test *testing.T) {
	owner, _ := fixtureTun()
	defer owner.Close()
	query := append(question(), 0, 0, 41, 4, 208, 0, 0, 0, 0, 0, 0)
	query[11] = 1
	answer := make(chan []byte, 1)
	go func() { answer <- owner.query("10.78.0.4", query, 2*time.Second) }()
	text := append(question(), 0xc0, 12, 0, 1, 0, 1, 0, 0, 0, 60, 0, 4, 198, 19, 1, 1)
	text[7] = 1
	if _, err := owner.Write([][]byte{answered(injected(test, owner), text)}, 0); err != nil {
		test.Fatal(err)
	}
	if received := <-answer; !bytes.HasSuffix(received, []byte{198, 19, 1, 1}) {
		test.Fatal("answer not recognised", received)
	}
	for _, broken := range [][]byte{question()[:20], append(question()[:12], 200, 'x', 'y', 'z', 1)} {
		if questionEnd(broken) != len(broken) {
			test.Fatal("broken question")
		}
	}
}
func TestHealthDeadlineCloseAndInputBounds(test *testing.T) {
	owner, _ := fixtureTun()
	defer owner.Close()
	for _, source := range []string{"::1", "not-an-ip"} {
		if owner.query(source, question(), time.Millisecond) != nil {
			test.Fatal("invalid address")
		}
	}
	if owner.query("10.78.0.4", question(), 3*time.Second) != nil {
		test.Fatal("unbounded deadline")
	}
	began := time.Now()
	if owner.query("10.78.0.4", question(), 20*time.Millisecond) != nil {
		test.Fatal("fabricated reply")
	}
	if time.Since(began) > time.Second {
		test.Fatal("timeout not bounded")
	}
	answer := make(chan []byte, 1)
	go func() { answer <- owner.query("10.78.0.4", question(), time.Second) }()
	owner.Close()
	select {
	case received := <-answer:
		if received != nil {
			test.Fatal("closed reply")
		}
	case <-time.After(time.Second):
		test.Fatal("close stalled")
	}
}
