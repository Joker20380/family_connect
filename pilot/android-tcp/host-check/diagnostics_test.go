package main

import (
	"context"
	"errors"
	xnet "github.com/xtls/xray-core/common/net"
	"github.com/xtls/xray-core/core"
	"github.com/xtls/xray-core/transport/internet"
	xtcp "github.com/xtls/xray-core/transport/internet/tcp"
	xtls "github.com/xtls/xray-core/transport/internet/tls"
	"io"
	"log"
	"net"
	"net/http"
	"net/http/httptest"
	"sync"
	"syscall"
	"testing"
	"time"
)

func testSession(t *testing.T, endpoint string) (*tcpSession, context.Context) {
	t.Helper()
	ctx, cancel := context.WithCancel(context.Background())
	instance := &core.Instance{}
	s := &tcpSession{instance: instance, ctx: ctx, cancel: cancel, fd: -1, endpoint: endpoint, conns: map[*tcpConn]bool{}}
	tcpInstances.Store(instance, s)
	t.Cleanup(func() {
		s.mu.Lock()
		s.closing = true
		cancel()
		list := make([]*tcpConn, 0, len(s.conns))
		for conn := range s.conns {
			list = append(list, conn)
		}
		s.mu.Unlock()
		for _, conn := range list {
			conn.Close()
		}
		s.dials.Wait()
		tcpInstances.Delete(instance)
	})
	// XrayKey is explicitly exported by upstream for tests.
	return s, context.WithValue(ctx, core.XrayKey(1), instance)
}
func TestFixedFailureClassification(t *testing.T) {
	cases := []struct {
		err  error
		tls  bool
		want int32
	}{
		{nil, false, tcpNoFailure}, {context.Canceled, true, tcpNoFailure}, {net.ErrClosed, true, tcpNoFailure},
		{context.DeadlineExceeded, true, tcpTimeout}, {&net.OpError{Op: "read", Err: syscall.ECONNRESET}, true, tcpReset},
		{syscall.EPIPE, false, tcpReset}, {syscall.ECONNREFUSED, true, tcpRefused},
		{io.EOF, false, tcpNoFailure}, {io.EOF, true, tcpTLS}, {errors.New("private text must never leave native code"), false, tcpNoFailure},
	}
	for _, item := range cases {
		if got := tcpFailureCode(item.err, item.tls); got != item.want {
			t.Fatalf("fixed code: got %d want %d", got, item.want)
		}
	}
}
func TestFirstFailureAndOldSessionIsolation(t *testing.T) {
	old, _ := testSession(t, "")
	fresh, _ := testSession(t, "")
	old.observeFailure(syscall.ECONNREFUSED, false)
	var group sync.WaitGroup
	for i := 0; i < 32; i++ {
		group.Add(1)
		go func() { defer group.Done(); old.observeFailure(syscall.ECONNRESET, false) }()
	}
	group.Wait()
	if old.failure.Load() != tcpRefused {
		t.Fatal("first cause overwritten")
	}
	old.mu.Lock()
	old.closing = true
	old.cancel()
	old.mu.Unlock()
	(&tcpConn{s: old}).TLSFailure(errors.New("late TLS failure"))
	if fresh.failure.Load() != tcpNoFailure {
		t.Fatal("old failure reached new session")
	}
	fresh.cancel()
	fresh.observeFailure(syscall.ECONNRESET, false)
	if fresh.failure.Load() != tcpNoFailure {
		t.Fatal("cancellation recorded as network failure")
	}
}
func TestExportRequiresExactCurrentHandle(t *testing.T) {
	s, _ := testSession(t, "")
	s.id = 41
	s.observeFailure(syscall.ECONNRESET, false)
	tcpMu.Lock()
	previous := tcpCurrent
	tcpCurrent = s
	tcpMu.Unlock()
	defer func() { tcpMu.Lock(); tcpCurrent = previous; tcpMu.Unlock() }()
	if fcTcpFailure(0) != tcpNoFailure || fcTcpFailure(40) != tcpNoFailure || fcTcpFailure(42) != tcpNoFailure {
		t.Fatal("wrong handle exposed cause")
	}
	if fcTcpFailure(41) != tcpReset {
		t.Fatal("owner cause missing")
	}
}
func TestActualRefusedSocketIsReported(t *testing.T) {
	listener, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	address := listener.Addr().String()
	listener.Close()
	s, ctx := testSession(t, address)
	dest, err := xnet.ParseDestination("tcp:" + address)
	if err != nil {
		t.Fatal(err)
	}
	if conn, err := (protectedDialer{}).Dial(ctx, nil, dest, nil); err == nil {
		conn.Close()
		t.Fatal("closed listener accepted connection")
	}
	if s.failure.Load() != tcpRefused {
		t.Fatalf("refusal code %d", s.failure.Load())
	}
}
func TestActualSocketTimeoutAndResetKeepOwnership(t *testing.T) {
	s, _ := testSession(t, "")
	left, right := net.Pipe()
	defer right.Close()
	conn := &tcpConn{Conn: left, s: s}
	defer conn.Close()
	left.SetReadDeadline(time.Now().Add(10 * time.Millisecond))
	if _, err := conn.Read(make([]byte, 1)); err == nil {
		t.Fatal("timeout missing")
	}
	if s.failure.Load() != tcpTimeout {
		t.Fatal("timeout not recorded")
	}
	s2, _ := testSession(t, "")
	listener, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	defer listener.Close()
	dialed, done := make(chan struct{}), make(chan struct{})
	go func() {
		defer close(done)
		accepted, err := listener.Accept()
		if err == nil {
			// A reset that overtakes the dial fails the dial itself, not the read under test.
			<-dialed
			accepted.(*net.TCPConn).SetLinger(0)
			accepted.Close()
		}
	}()
	raw, err := net.DialTimeout("tcp", listener.Addr().String(), time.Second)
	close(dialed)
	if err != nil {
		t.Fatal(err)
	}
	reset := &tcpConn{Conn: raw, s: s2}
	defer reset.Close()
	<-done
	reset.SetReadDeadline(time.Now().Add(time.Second))
	reset.Read(make([]byte, 1))
	if s2.failure.Load() != tcpReset {
		t.Fatalf("reset code %d", s2.failure.Load())
	}
}
func TestActualTLSValidationFailureReachesOwningSocket(t *testing.T) {
	server := httptest.NewUnstartedServer(http.HandlerFunc(func(http.ResponseWriter, *http.Request) {}))
	server.Config.ErrorLog = log.New(io.Discard, "", 0)
	server.StartTLS()
	defer server.Close()
	s, ctx := testSession(t, server.Listener.Addr().String())
	ctx, cancel := context.WithTimeout(ctx, 2*time.Second)
	defer cancel()
	settings := &internet.MemoryStreamConfig{ProtocolName: "tcp", ProtocolSettings: &xtcp.Config{}, SecurityType: "tls", SecuritySettings: &xtls.Config{ServerName: "diagnostics.invalid"}}
	dest, err := xnet.ParseDestination("tcp:" + s.endpoint)
	if err != nil {
		t.Fatal(err)
	}
	conn, err := xtcp.Dial(ctx, dest, settings)
	if err == nil {
		conn.Close()
		t.Fatal("untrusted TLS certificate accepted")
	}
	if s.failure.Load() != tcpTLS {
		t.Fatalf("TLS failure code %d", s.failure.Load())
	}
}
func TestNetworkChangeReplacesConnectionsButKeepsSession(t *testing.T) {
	listener, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	defer listener.Close()
	go func() {
		for {
			accepted, err := listener.Accept()
			if err != nil {
				return
			}
			defer accepted.Close()
		}
	}()
	s, ctx := testSession(t, listener.Addr().String())
	s.id = 51
	tcpMu.Lock()
	previous := tcpCurrent
	tcpCurrent = s
	tcpMu.Unlock()
	defer func() { tcpMu.Lock(); tcpCurrent = previous; tcpMu.Unlock() }()
	dest, err := xnet.ParseDestination("tcp:" + s.endpoint)
	if err != nil {
		t.Fatal(err)
	}
	old, err := (protectedDialer{}).Dial(ctx, nil, dest, nil)
	if err != nil {
		t.Fatal(err)
	}
	s.observeFailure(syscall.ECONNRESET, false)
	if fcTcpReconnect(0) != 0 || fcTcpReconnect(50) != 0 || fcTcpConnections(51) != 1 {
		t.Fatal("another handle closed this session's connection")
	}
	finished := make(chan error, 1)
	go func() { _, err := old.Read(make([]byte, 1)); finished <- err }()
	if closed := fcTcpReconnect(51); closed != 1 {
		t.Fatalf("closed %d connections", closed)
	}
	select {
	case err := <-finished:
		if err == nil {
			t.Fatal("old connection still readable")
		}
	case <-time.After(time.Second):
		t.Fatal("old connection still blocks its application")
	}
	if fcTcpConnections(51) != 0 || s.failure.Load() != tcpNoFailure || s.ctx.Err() != nil {
		t.Fatal("session did not start clean on the new network")
	}
	fresh, err := (protectedDialer{}).Dial(ctx, nil, dest, nil)
	if err != nil {
		t.Fatal("session refuses connections on the new network")
	}
	fresh.Close()
}

// An HTTP/3 session owns exactly one kind of outer socket: UDP to its endpoint.
func TestQuicSessionPacketContainment(t *testing.T) {
	peer, err := net.ListenPacket("udp4", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	defer peer.Close()
	other, err := net.ListenPacket("udp4", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	defer other.Close()
	s, ctx := testSession(t, peer.LocalAddr().String())
	s.quic = true
	s.packets = map[*tcpPacket]bool{}
	endpoint, _ := xnet.ParseDestination("udp:" + peer.LocalAddr().String())
	if _, err := (protectedDialer{}).Dial(ctx, nil, xnet.Destination{Network: xnet.Network_TCP, Address: endpoint.Address, Port: endpoint.Port}, nil); err == nil {
		t.Fatal("HTTP/3 session opened TCP")
	}
	foreign, _ := xnet.ParseDestination("udp:" + other.LocalAddr().String())
	if _, err := (protectedDialer{}).Dial(ctx, nil, foreign, nil); err == nil {
		t.Fatal("HTTP/3 session dialed a foreign endpoint")
	}
	conn, err := (protectedDialer{}).Dial(ctx, nil, endpoint, nil)
	if err != nil {
		t.Fatal(err)
	}
	wrapper, ok := conn.(*internet.PacketConnWrapper)
	if !ok {
		t.Fatal("QUIC needs the packet interface")
	}
	packet := wrapper.PacketConn.(*tcpPacket)
	if _, err := packet.WriteTo([]byte("x"), other.LocalAddr()); err == nil {
		t.Fatal("datagram left the session endpoint")
	}
	if _, _, err := packet.WriteMsgUDP([]byte("x"), nil, other.LocalAddr().(*net.UDPAddr)); err == nil {
		t.Fatal("batched datagram left the session endpoint")
	}
	if _, err := packet.WriteTo([]byte("ok"), peer.LocalAddr()); err != nil {
		t.Fatal(err)
	}
	buffer := make([]byte, 8)
	peer.SetReadDeadline(time.Now().Add(2 * time.Second))
	if n, _, err := peer.ReadFrom(buffer); err != nil || string(buffer[:n]) != "ok" {
		t.Fatal("endpoint datagram lost")
	}
	s.mu.Lock()
	tracked := len(s.packets)
	s.mu.Unlock()
	if tracked != 1 {
		t.Fatal("socket not owned by the session")
	}
	packet.Close()
	s.mu.Lock()
	tracked = len(s.packets)
	s.mu.Unlock()
	if tracked != 0 {
		t.Fatal("closed socket still tracked")
	}
	// A TCP profile session must never obtain a UDP socket.
	plain, plainCtx := testSession(t, peer.LocalAddr().String())
	_ = plain
	if _, err := (protectedDialer{}).Dial(plainCtx, nil, endpoint, nil); err == nil {
		t.Fatal("TCP session opened UDP")
	}
}

// A network change must also replace the HTTP/3 socket: it stays bound to the old network,
// and QUIC would otherwise keep sending into it until its idle timeout.
func TestNetworkChangeReplacesQuicSocketButKeepsSession(t *testing.T) {
	peer, err := net.ListenPacket("udp4", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	defer peer.Close()
	s, ctx := testSession(t, peer.LocalAddr().String())
	s.id = 52
	s.quic = true
	s.packets = map[*tcpPacket]bool{}
	tcpMu.Lock()
	previous := tcpCurrent
	tcpCurrent = s
	tcpMu.Unlock()
	defer func() { tcpMu.Lock(); tcpCurrent = previous; tcpMu.Unlock() }()
	endpoint, err := xnet.ParseDestination("udp:" + s.endpoint)
	if err != nil {
		t.Fatal(err)
	}
	old, err := (protectedDialer{}).Dial(ctx, nil, endpoint, nil)
	if err != nil {
		t.Fatal(err)
	}
	socket := old.(*internet.PacketConnWrapper).PacketConn.(*tcpPacket)
	if fcTcpReconnect(0) != 0 || fcTcpReconnect(51) != 0 || fcTcpConnections(52) != 1 {
		t.Fatal("another handle closed this session's socket")
	}
	finished := make(chan error, 1)
	go func() { _, _, err := socket.ReadFrom(make([]byte, 1)); finished <- err }()
	if closed := fcTcpReconnect(52); closed != 1 {
		t.Fatalf("closed %d sockets", closed)
	}
	select {
	case err := <-finished:
		if err == nil {
			t.Fatal("old socket still readable")
		}
	case <-time.After(time.Second):
		t.Fatal("old socket still blocks QUIC")
	}
	if _, err := socket.WriteTo([]byte("x"), peer.LocalAddr()); err == nil {
		t.Fatal("old socket still writable")
	}
	if fcTcpConnections(52) != 0 || s.ctx.Err() != nil {
		t.Fatal("session did not start clean on the new network")
	}
	fresh, err := (protectedDialer{}).Dial(ctx, nil, endpoint, nil)
	if err != nil {
		t.Fatal("session refuses a socket on the new network")
	}
	if fresh.(*internet.PacketConnWrapper).PacketConn.(*tcpPacket) == socket || fcTcpConnections(52) != 1 {
		t.Fatal("new network reused the old socket")
	}
	fresh.Close()
}
