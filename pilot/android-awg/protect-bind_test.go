package main

import (
	"errors"
	"fmt"
	"net"
	"strings"
	"syscall"
	"testing"
	"time"

	"github.com/amnezia-vpn/amneziawg-go/v3/conn"
	"github.com/amnezia-vpn/amneziawg-go/v3/device"
)

// recordingBind has the sockets 4 and 6, or only the socket 4, and notes what the engine sends.
type recordingBind struct {
	conn.Bind
	sockets int
	events  chan string
	stop    chan struct{}
}

func (bind *recordingBind) Open(uint16) ([]conn.ReceiveFunc, uint16, error) {
	bind.events <- "open"
	stop := make(chan struct{})
	bind.stop = stop
	receive := func([][]byte, []int, []conn.Endpoint) (int, error) { <-stop; return 0, net.ErrClosed }
	return []conn.ReceiveFunc{receive, receive}[:bind.sockets], 51820, nil
}
func (bind *recordingBind) Close() error {
	if bind.stop != nil {
		close(bind.stop)
		bind.stop = nil
		bind.events <- "close"
	}
	return nil
}
func (bind *recordingBind) Send([][]byte, conn.Endpoint) error { bind.events <- "send"; return nil }
func (bind *recordingBind) PeekLookAtSocketFd4() (int, error)  { return 4, nil }
func (bind *recordingBind) PeekLookAtSocketFd6() (int, error) {
	if bind.sockets < 2 {
		panic("the engine crashes without an IPv6 socket")
	}
	return 6, nil
}

func (bind *recordingBind) expect(test *testing.T, expected ...string) {
	test.Helper()
	for _, name := range expected {
		select {
		case event := <-bind.events:
			if event != name {
				test.Fatal("got ", event, ", expected ", name)
			}
		case <-time.After(5 * time.Second):
			test.Fatal("missing ", name)
		}
	}
}

func fixtureEngine(test *testing.T, sockets, refused int) (*device.Device, *recordingBind) {
	test.Helper()
	bind := &recordingBind{Bind: conn.NewStdNetBind(), sockets: sockets, events: make(chan string, 64)}
	tunnel, _ := fixtureTun()
	engine := device.NewDevice(tunnel, &protectedBind{Bind: bind, protect: func(descriptor int) bool {
		bind.events <- fmt.Sprint("protect ", descriptor)
		return descriptor != refused
	}}, device.NewLogger(device.LogLevelSilent, ""))
	test.Cleanup(engine.Close)
	settings := "private_key=" + strings.Repeat("01", 32) + "\npublic_key=" + strings.Repeat("02", 32) +
		"\nendpoint=127.0.0.1:9\npersistent_keepalive_interval=25\nallowed_ip=0.0.0.0/0\n"
	if err := engine.IpcSet(settings); err != nil {
		test.Fatal(err)
	}
	return engine, bind
}

func TestSocketsAreProtectedBeforeTheFirstPacket(test *testing.T) {
	engine, bind := fixtureEngine(test, 2, 0)
	if err := engine.Up(); err != nil {
		test.Fatal(err)
	}
	bind.expect(test, "open", "protect 4", "protect 6", "send")
	// The engine gets new sockets when it reopens the bind.
	if err := engine.BindUpdate(); err != nil {
		test.Fatal(err)
	}
	bind.expect(test, "close", "open", "protect 4", "protect 6")
}

func TestPhoneWithoutIPv6Starts(test *testing.T) {
	engine, bind := fixtureEngine(test, 1, 0)
	if err := engine.Up(); err != nil {
		test.Fatal(err)
	}
	bind.expect(test, "open", "protect 4", "send")
}

func TestRefusedSocketSendsNothing(test *testing.T) {
	for refused, expected := range map[int][]string{
		4: {"open", "protect 4", "close"},
		6: {"open", "protect 4", "protect 6", "close"},
	} {
		engine, bind := fixtureEngine(test, 2, refused)
		if err := engine.Up(); !errors.Is(err, errSocketNotProtected) {
			test.Fatal("engine started with socket ", refused, " inside the VPN: ", err)
		}
		bind.expect(test, expected...)
		select {
		case event := <-bind.events:
			test.Fatal("after the refusal: ", event)
		case <-time.After(50 * time.Millisecond):
		}
	}
	hidden := &protectedBind{Bind: struct{ conn.Bind }{conn.NewStdNetBind()}, protect: func(int) bool { return true }}
	if _, _, err := hidden.Open(0); !errors.Is(err, errSocketNotProtected) {
		test.Fatal("sockets that cannot be protected: ", err)
	}
}

func TestEverySocketOfTheRealBindIsProtected(test *testing.T) {
	var ports []int
	bind := &protectedBind{Bind: conn.NewStdNetBind(), protect: func(descriptor int) bool {
		address, err := syscall.Getsockname(descriptor)
		if err != nil {
			test.Fatal(err)
		}
		switch address := address.(type) {
		case *syscall.SockaddrInet4:
			ports = append(ports, address.Port)
		case *syscall.SockaddrInet6:
			ports = append(ports, address.Port)
		}
		return true
	}}
	receivers, _, err := bind.Open(0)
	if err != nil {
		test.Fatal(err)
	}
	defer bind.Close()
	// The sockets for IPv4 and IPv6 share one port.
	if len(ports) != len(receivers) || ports[0] == 0 || ports[0] != ports[len(ports)-1] {
		test.Fatal("protected ports ", ports, " for ", len(receivers), " sockets")
	}
}
