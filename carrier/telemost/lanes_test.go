package telemost

import (
	"bytes"
	"context"
	"errors"
	"math/rand/v2"
	"testing"
	"time"

	"github.com/Joker20380/family_connect/carrier/packetstream"
	"github.com/pion/rtp"
)

var _ packetstream.Link = (*Lanes)(nil)

// Two rooms carry more than one does, and one of them may end.
func TestStreamOverSeveralRooms(test *testing.T) {
	ctx, cancel := context.WithTimeout(test.Context(), 60*time.Second)
	defer cancel()
	path := steadyPath
	path.floor, path.patience = path.ceiling, time.Minute
	var ends [2][]*Packets
	for range 2 {
		config := packetRoom
		left, right, _, _ := mediaPairOf(test, ctx, path, 0, [2]Config{config, config}, [2]func(*rtp.Packet){})
		ends[0], ends[1] = append(ends[0], left.Packets()), append(ends[1], right.Packets())
	}
	links := []*Lanes{JoinLanes(ends[0]...), JoinLanes(ends[1]...)}
	var streams []*packetstream.Stream
	for _, link := range links {
		stream, err := packetstream.New(ctx, link, packetstream.Config{Packet: MaxPacket, Window: 1 << 20, Start: 1_500_000 / 8, Ceiling: 20_000_000 / 8, MaxAge: 20 * time.Second})
		if err != nil {
			test.Fatal(err)
		}
		test.Cleanup(func() { stream.Close() })
		streams = append(streams, stream)
	}
	pass := func(size int) float64 {
		data := make([]byte, size)
		rand.NewChaCha8([32]byte{byte(size)}).Read(data)
		failed := make(chan error, 1)
		go func() {
			var err error
			for rest := data; len(rest) > 0 && err == nil; rest = rest[16<<10:] {
				err = streams[0].SendContext(ctx, rest[:16<<10])
			}
			failed <- err
		}()
		started, received := time.Now(), make([]byte, 0, size)
		for len(received) < size {
			block, err := streams[1].Recv(ctx)
			if err != nil {
				test.Fatal(err)
			}
			received = append(received, block...)
		}
		if err := <-failed; err != nil || !bytes.Equal(received, data) {
			test.Fatal("the bytes changed: ", err)
		}
		return float64(size) * 8 / 1e6 / time.Since(started).Seconds()
	}
	pass(1 << 20) // while both lanes look for their speed
	both := pass(4 << 20)
	ends[0][1].session.signalClosedAt(errors.New("the room has ended"), "TEST")
	rest := pass(2 << 20)
	test.Logf("%.1f Mbit/s over two rooms, %.1f over the one that is left", both, rest)
	if limit := 6.0; both < 1.3*limit || rest < 1 {
		test.Errorf("%.1f and %.1f Mbit/s, one room carries %.0f", both, rest, limit)
	}
	ends[0][0].session.signalClosedAt(errors.New("the room has ended"), "TEST")
	<-links[0].ended
	if _, err := links[0].Recv(ctx); err == nil || links[0].Send(1, []byte{1}, false) == nil {
		test.Error("the link goes on without a room")
	}
}

// A device that did not get into one of its rooms begins without it: to both
// ends it is a lane on which nothing arrives.
func TestStreamBeginsWithoutOneOfItsRooms(test *testing.T) {
	ctx, cancel := context.WithTimeout(test.Context(), 60*time.Second)
	defer cancel()
	path := steadyPath
	path.floor, path.patience = path.ceiling, time.Minute
	var ends [2][]*Packets
	for range 3 {
		config := packetRoom
		left, right, _, _ := mediaPairOf(test, ctx, path, 0, [2]Config{config, config}, [2]func(*rtp.Packet){})
		ends[0], ends[1] = append(ends[0], left.Packets()), append(ends[1], right.Packets())
	}
	ends[0][1].session.signalClosedAt(errors.New("no way into the room"), "TEST")
	started := time.Now()
	var streams []*packetstream.Stream
	for _, end := range ends {
		stream, err := packetstream.New(ctx, JoinLanes(end...), packetstream.Config{Packet: MaxPacket, Window: 1 << 20, Start: 1_500_000 / 8, Ceiling: 20_000_000 / 8, MaxAge: 20 * time.Second})
		if err != nil {
			test.Fatal(err)
		}
		test.Cleanup(func() { stream.Close() })
		streams = append(streams, stream)
	}
	exchange := func(from, to *packetstream.Stream, size int) {
		data := make([]byte, size)
		rand.NewChaCha8([32]byte{byte(size)}).Read(data)
		failed := make(chan error, 1)
		go func() {
			var err error
			for rest := data; len(rest) > 0 && err == nil; rest = rest[min(len(rest), 16<<10):] {
				err = from.SendContext(ctx, rest[:min(len(rest), 16<<10)])
			}
			failed <- err
		}()
		received := make([]byte, 0, size)
		for len(received) < size {
			block, err := to.Recv(ctx)
			if err != nil {
				test.Fatal(err)
			}
			received = append(received, block...)
		}
		if err := <-failed; err != nil || !bytes.Equal(received, data) {
			test.Fatal("the bytes changed: ", err)
		}
	}
	// As much as the two ends say to each other before the session is there.
	exchange(streams[0], streams[1], 4<<10)
	exchange(streams[1], streams[0], 4<<10)
	first := time.Since(started)
	began := time.Now()
	exchange(streams[1], streams[0], 4<<20)
	speed := float64(4<<20) * 8 / 1e6 / time.Since(began).Seconds()
	test.Logf("the first words after %v, then %.1f Mbit/s over the two rooms that are left", first.Round(time.Millisecond), speed)
	if limit := 6.0; first > 1500*time.Millisecond || speed < 1.3*limit {
		test.Errorf("%v and %.1f Mbit/s, one room carries %.0f", first, speed, limit)
	}
}
