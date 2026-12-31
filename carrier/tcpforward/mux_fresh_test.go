package tcpforward

import (
	"context"
	"errors"
	"io"
	"net"
	"sync/atomic"
	"testing"
	"testing/synctest"
	"time"

	"github.com/Joker20380/family_connect/carrier/familysession"
)

// impatientSite closes a connection that has carried no request for 15 seconds
// after it was made, as the sites of the checks do.
func impatientSite(site net.Conn) {
	defer site.Close()
	site.SetReadDeadline(time.Now().Add(15 * time.Second))
	hello := make([]byte, 5)
	if _, err := io.ReadFull(site, hello); err != nil {
		return
	}
	site.Write([]byte("flight"))
	request := make([]byte, 7)
	if _, err := io.ReadFull(site, request); err != nil {
		return
	}
	site.Write([]byte("answer"))
}

func freshMuxes(test *testing.T, serve func(net.Conn), refuseAfter uint32) (*Mux, *Mux, *atomic.Uint32) {
	client, server := farMuxes(test, familysession.MuxWideWindow, serve)
	dials := &atomic.Uint32{}
	server.dial = func(context.Context, string, string) (socket, error) {
		if count := dials.Add(1); refuseAfter != 0 && count > refuseAfter {
			return nil, errors.New("refused")
		}
		near, far := net.Pipe()
		go serve(far)
		return target{near}, nil
	}
	return client, server, dials
}

func readExactly(test *testing.T, stream *MuxStream, want string) {
	test.Helper()
	got := make([]byte, len(want))
	if _, err := io.ReadFull(stream, got); err != nil || string(got) != want {
		test.Fatalf("got %q, %v; want %q", got, err, want)
	}
}

func TestLateFirstRequestGetsAFreshConnection(test *testing.T) {
	for _, refuse := range []uint32{0, 1} {
		synctest.Test(test, func(test *testing.T) {
			client, server, dials := freshMuxes(test, impatientSite, refuse)
			stream, err := client.OpenTCP(test.Context(), OpenRequest{Host: "127.0.0.1", Port: 1})
			if err != nil {
				test.Fatal(err)
			}
			time.Sleep(10 * time.Second) // the first bytes of a client that has just joined
			stream.Write([]byte("hello"))
			readExactly(test, stream, "flight")
			time.Sleep(5500 * time.Millisecond)
			stream.Write([]byte("request"))
			got := make([]byte, 6)
			_, err = io.ReadFull(stream, got)
			if refuse != 0 {
				// Nothing is worse than before: the old connection carries it.
				if err == nil || dials.Load() != 2 || server.Stats().FreshSockets != 0 {
					test.Fatal(err, dials.Load(), server.Stats().FreshSockets)
				}
				return
			}
			if err != nil || string(got) != "answer" || dials.Load() != 2 || server.Stats().FreshSockets != 1 {
				test.Fatalf("%q %v, %d connections, %d fresh", got, err, dials.Load(), server.Stats().FreshSockets)
			}
			stream.Close()
			time.Sleep(time.Second)
			checkQuiet(test, client, server)
		})
	}
}

func TestPromptRequestKeepsItsConnection(test *testing.T) {
	synctest.Test(test, func(test *testing.T) {
		client, server, dials := freshMuxes(test, impatientSite, 0)
		stream, err := client.OpenTCP(test.Context(), OpenRequest{Host: "127.0.0.1", Port: 1})
		if err != nil {
			test.Fatal(err)
		}
		time.Sleep(2 * time.Second)
		stream.Write([]byte("hello"))
		readExactly(test, stream, "flight")
		stream.Write([]byte("request"))
		readExactly(test, stream, "answer")
		if dials.Load() != 1 || server.Stats().FreshSockets != 0 {
			test.Fatal(dials.Load(), server.Stats().FreshSockets)
		}
	})
}

func TestTargetThatSpeaksFirstKeepsItsConnection(test *testing.T) {
	synctest.Test(test, func(test *testing.T) {
		client, server, dials := freshMuxes(test, func(site net.Conn) {
			defer site.Close()
			site.Write([]byte("banner"))
			io.Copy(site, site)
		}, 0)
		stream, err := client.OpenTCP(test.Context(), OpenRequest{Host: "127.0.0.1", Port: 1})
		if err != nil {
			test.Fatal(err)
		}
		time.Sleep(10 * time.Second)
		stream.Write([]byte("hello"))
		readExactly(test, stream, "bannerhello")
		if dials.Load() != 1 || server.Stats().FreshSockets != 0 {
			test.Fatal(dials.Load(), server.Stats().FreshSockets)
		}
	})
}
