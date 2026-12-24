package main

import (
	"context"
	"errors"
	"io"
	"strings"
	"testing"
	"testing/synctest"
	"time"

	"github.com/Joker20380/family_connect/carrier/mtslink"
	"github.com/Joker20380/family_connect/carrier/mtslink/mtslinktest"
	"github.com/Joker20380/family_connect/carrier/reliablestream"
)

// pipe is one end of a line that carries a block at a time.
type pipe struct {
	in, out chan []byte
	pause   time.Duration
}

func (end pipe) SendContext(ctx context.Context, data []byte) error {
	time.Sleep(end.pause)
	select {
	case end.out <- append([]byte(nil), data...):
		return nil
	case <-ctx.Done():
		return ctx.Err()
	}
}

func (end pipe) Recv(ctx context.Context) ([]byte, error) {
	select {
	case data := <-end.in:
		return data, nil
	case <-ctx.Done():
		return nil, ctx.Err()
	}
}

func (pipe) Close() error                { return nil }
func (pipe) Stats() reliablestream.Stats { return reliablestream.Stats{} }

func TestWhatOneEndSends(test *testing.T) {
	synctest.Test(test, func(test *testing.T) {
		line := make(chan []byte)
		from, to := pipe{out: line, pause: 10 * time.Millisecond}, pipe{in: line}
		value := pass(test.Context(), from, to, 5*time.Second, 0)
		if value.err != nil || value.speed() < 6.4 || value.speed() > 6.6 || value.worst() < 6.4 || middle(value.waits) != 10*time.Millisecond {
			test.Fatal(value.speed(), value.worst(), middle(value.waits), value.err)
		}
		if quiet := pass(test.Context(), from, to, 3*time.Second, 200*time.Millisecond); quiet.err != nil || len(quiet.waits) > 15 {
			test.Fatal(len(quiet.waits), quiet.err)
		}
		// A service that stops passing anything on must not hold the program up.
		if value := pass(test.Context(), pipe{out: make(chan []byte, 1<<20)}, to, 5*time.Second, 100*time.Millisecond); !errors.Is(value.err, context.Canceled) {
			test.Fatal(value.err)
		}
	})
}

func TestArguments(test *testing.T) {
	test.Setenv("YANDEX_TELEMOST_OAUTH_TOKEN", "")
	for _, arguments := range [][]string{
		{"-room", "https://example.org/j/1"},
		{"-down", "1s"},
		{"-down", "20m"},
		{"-plan", `{"ceiling":1}`},
		{"-plan", "ON"},
		{"-mts", "https://example.org/j/9001/9002"},
		{"-mts", mtslinktest.Link, "-plan", "{}"},
		{"-mts", mtslinktest.Link, "-room", "https://telemost.yandex.ru/j/12345678901234"},
		{"left"},
		{},
	} {
		var output strings.Builder
		if err := run(test.Context(), io.MultiWriter(&output), arguments); err == nil || output.Len() != 0 {
			test.Error(arguments, "went on:", output.String())
		}
	}
	for _, way := range ways() {
		if way.plan != nil && !way.plan.Valid() || way.plan == nil && way.rooms != 1 {
			test.Error(way.name, "cannot be followed")
		}
	}
}

func TestMeeting(test *testing.T) {
	service := mtslinktest.New(test, mtslinktest.Network{Delay: 5 * time.Millisecond, Speed: 1e6, Queue: 100 * time.Millisecond})
	var output strings.Builder
	config := mtslink.Config{Room: mtslinktest.Link, HTTPClient: service.Client()}
	if err := compareMeeting(test.Context(), &output, config, []meetingWay{{"over TCP", mtslink.Media{Stream: true}}}, 2*time.Second, 2*time.Second); err != nil {
		test.Fatal(err)
	}
	test.Log("\n" + output.String())
	lines := strings.Split(strings.TrimSpace(output.String()), "\n")
	if len(lines) != 5 || len(strings.Fields(lines[2])) != 12 || !strings.Contains(lines[3], "the gateway: ") || !strings.Contains(lines[4], "the device: ") {
		test.Error("incomplete")
	}
}
