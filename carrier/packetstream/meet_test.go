package packetstream

import (
	"bytes"
	"context"
	"errors"
	"net"
	"sync"
	"testing"
	"testing/synctest"
	"time"
)

// overheard keeps what an end says.
type overheard struct {
	*memory
	mu      sync.Mutex
	packets [][]byte
}

func (link *overheard) Send(lane int, packet []byte, more bool) error {
	link.mu.Lock()
	link.packets = append(link.packets, bytes.Clone(packet))
	link.mu.Unlock()
	return link.memory.Send(lane, packet, more)
}

// calls counts the packets of a new end among all.
func (link *overheard) calls() (calls, all int) {
	link.mu.Lock()
	defer link.mu.Unlock()
	for _, packet := range link.packets {
		if Calls(packet) {
			calls++
		}
	}
	all = len(link.packets)
	link.packets = nil
	return calls, all
}

func TestNewEndCallsUntilItIsHeard(test *testing.T) {
	synctest.Test(test, func(test *testing.T) {
		ctx := test.Context()
		one, two := link(1, 10*time.Millisecond, 0)
		watched := &overheard{memory: one}
		client, err := New(ctx, watched, usual)
		if err != nil {
			test.Fatal(err)
		}
		time.Sleep(3 * time.Second)
		if calls, all := watched.calls(); calls == 0 || calls != all {
			test.Fatal(calls, " calls of ", all)
		}
		server, err := New(ctx, two, usual)
		if err != nil {
			test.Fatal(err)
		}
		began := time.Now()
		for _, stream := range []*Stream{client, server} {
			if err := stream.Meet(ctx); err != nil || time.Since(began) > time.Second {
				test.Fatal(err, " after ", time.Since(began))
			}
		}
		watched.calls()
		if err := client.SendContext(ctx, []byte("word")); err != nil {
			test.Fatal(err)
		}
		if word, err := server.Recv(ctx); err != nil || string(word) != "word" {
			test.Fatal(string(word), err)
		}
		time.Sleep(5 * time.Second)
		client.Close()
		if calls, all := watched.calls(); calls != 0 || all == 0 {
			test.Fatal(calls, " calls of ", all, " after they have met")
		}
		server.Close()
	})
}

func TestNobodyIsMetInAnEmptyRoom(test *testing.T) {
	synctest.Test(test, func(test *testing.T) {
		one, _ := link(1, 0, 0)
		stream, err := New(test.Context(), one, usual)
		if err != nil {
			test.Fatal(err)
		}
		waiting, cancel := context.WithTimeout(test.Context(), 3*time.Second)
		defer cancel()
		if err := stream.Meet(waiting); !errors.Is(err, context.DeadlineExceeded) {
			test.Fatal(err)
		}
		if _, err := stream.Recv(test.Context()); err == nil {
			test.Fatal("the stream goes on")
		}
	})
}

func TestNobodyIsMetAfterTheEnd(test *testing.T) {
	synctest.Test(test, func(test *testing.T) {
		one, _ := link(1, 0, 0)
		stream, err := New(test.Context(), one, usual)
		if err != nil {
			test.Fatal(err)
		}
		time.AfterFunc(time.Second, func() { stream.Close() })
		if stream.Meet(test.Context()) == nil {
			test.Fatal("met somebody in an empty room")
		}
		if Calls(nil) || Calls([]byte("no packet at all")) {
			test.Fatal("noise calls")
		}
		if one.Send(0, nil, false) != net.ErrClosed {
			test.Fatal("the link is still open")
		}
	})
}
