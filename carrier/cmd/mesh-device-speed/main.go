// Command mesh-device-speed measures MESH as a device has it: it takes the
// delivery that a device gets from its gateway, opens the session as the
// applications do, through the shared room into the rooms of its own, and loads
// a file from the internet and sends one there through it. It prints how long
// the session took to begin, in how many rooms it runs and how fast it was,
// and no address, link or key. It changes nothing on the machine it runs on:
// there is no interface and no route, only connections of its own.
package main

import (
	"context"
	"crypto/tls"
	"errors"
	"flag"
	"fmt"
	"io"
	"net"
	"net/http"
	"net/url"
	"os"
	"os/signal"
	"slices"
	"sync/atomic"
	"syscall"
	"time"

	"github.com/Joker20380/family_connect/carrier/underlay"
	"github.com/Joker20380/family_connect/carrier/wholedevice"
)

func main() {
	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM, syscall.SIGHUP)
	defer stop()
	if err := run(ctx, os.Stdout, os.Args[1:]); err != nil {
		fmt.Fprintln(os.Stderr, "mesh-device-speed:", err)
		os.Exit(1)
	}
}

func run(ctx context.Context, output io.Writer, arguments []string) error {
	flags := flag.NewFlagSet("mesh-device-speed", flag.ContinueOnError)
	delivery := flags.String("delivery", "", "file with the delivery of the gateway to this device")
	identity := flags.String("identity", "", "file with the 64 bytes of the device's keys")
	anchor := flags.String("anchor", "", "file with the key that signs deliveries")
	resolver := flags.String("resolver", "1.1.1.1:53", "resolver for the names of the conference service")
	down := flags.String("down", "https://speed.cloudflare.com/__down?bytes=25000000", "what to load, again and again")
	up := flags.String("up", "https://speed.cloudflare.com/__up", "where to send zeros")
	seconds := flags.Int("seconds", 30, "how long each direction is loaded")
	if err := flags.Parse(arguments); err != nil {
		return err
	}
	if *delivery == "" || *identity == "" || *anchor == "" || *seconds < 5 || *seconds > 300 || flags.NArg() != 0 {
		return errors.New("needs -delivery, -identity and -anchor, and 5 to 300 -seconds")
	}
	var files [3][]byte
	for index, path := range []string{*delivery, *identity, *anchor} {
		raw, err := os.ReadFile(path)
		if err != nil {
			return errors.New("a file cannot be read")
		}
		files[index] = raw
	}
	material, directory, err := wholedevice.DeliveryMaterial(files[0], files[1], files[2], time.Now())
	clear(files[1])
	if err != nil {
		return fmt.Errorf("the delivery is not accepted: %w", err)
	}
	defer clear(material)
	targets := make([]target, 2)
	for index, link := range []string{*down, *up} {
		if targets[index], err = resolve(ctx, link); err != nil {
			return err
		}
	}
	network, err := underlay.New(ctx, *resolver, func(int) bool { return true })
	if err != nil {
		return err
	}
	started := time.Now()
	fmt.Fprintf(output, "%-40s %s\n", "step", "seconds")
	session, err := wholedevice.OpenProvisioned(ctx, material, directory, network, func(name string) {
		fmt.Fprintf(output, "%-40s %7.2f\n", name, time.Since(started).Seconds())
	})
	if err != nil {
		return fmt.Errorf("no session: %w", err)
	}
	defer session.Close()
	fmt.Fprintf(output, "%-40s %7.2f\n", "session", time.Since(started).Seconds())
	if resources, ok := session.Snapshot()["resources"].(map[string]any); ok {
		fmt.Fprintf(output, "rooms %v, entered %v, packets %v\n", resources["carrier_rooms"], resources["carrier_rooms_entered"], resources["carrier_packets"])
	}
	client := &http.Client{Transport: &http.Transport{DisableKeepAlives: true, ForceAttemptHTTP2: false,
		TLSClientConfig: &tls.Config{MinVersion: tls.VersionTLS12},
		DialContext: func(ctx context.Context, _, address string) (net.Conn, error) {
			var chosen *target
			for index := range targets {
				if targets[index].address == address {
					chosen = &targets[index]
				}
			}
			if chosen == nil {
				return nil, errors.New("another destination")
			}
			ours, theirs := net.Pipe()
			go session.Handle(theirs, "tcp", chosen.ip, chosen.port)
			return ours, nil
		}}}
	fmt.Fprintf(output, "\n%-18s %7s %7s %7s\n%-18s %7s %7s %7s\n", "direction", "speed", "worst", "best", "", "Mbit/s", "second", "second")
	for _, direction := range []struct {
		name string
		load func(context.Context, *atomic.Uint64) error
	}{
		{"towards the device", func(ctx context.Context, count *atomic.Uint64) error {
			for {
				request, _ := http.NewRequestWithContext(ctx, http.MethodGet, *down, nil)
				response, err := client.Do(request)
				if err != nil {
					return err
				}
				if response.StatusCode != http.StatusOK {
					response.Body.Close()
					return fmt.Errorf("status %d", response.StatusCode)
				}
				_, err = io.Copy(counter{count}, response.Body)
				response.Body.Close()
				if err != nil {
					return err
				}
			}
		}},
		{"from the device", func(ctx context.Context, count *atomic.Uint64) error {
			request, _ := http.NewRequestWithContext(ctx, http.MethodPost, *up, zeros{count})
			request.ContentLength = -1
			response, err := client.Do(request)
			if err != nil {
				return err
			}
			response.Body.Close()
			return nil
		}},
	} {
		speeds, err := measure(ctx, time.Duration(*seconds)*time.Second, direction.load)
		if err != nil || len(speeds) == 0 {
			fmt.Fprintf(output, "%-18s failed after %d s: %v\n", direction.name, len(speeds), err)
			continue
		}
		var sum float64
		for _, speed := range speeds {
			sum += speed
		}
		fmt.Fprintf(output, "%-18s %7.2f %7.2f %7.2f\n", direction.name, sum/float64(len(speeds)), slices.Min(speeds), slices.Max(speeds))
	}
	if session.Failed() {
		return errors.New("the session ended by itself")
	}
	return nil
}

// target is a destination whose name was resolved outside the session, as an
// application does it before it hands a connection over.
type target struct {
	address string // as the client asks for it
	ip      string
	port    uint16
}

func resolve(ctx context.Context, link string) (target, error) {
	parsed, err := url.Parse(link)
	if err != nil || parsed.Scheme != "https" || parsed.Hostname() == "" {
		return target{}, errors.New("a destination must be an https link")
	}
	port := uint16(443)
	if parsed.Port() != "" {
		value, err := net.LookupPort("tcp", parsed.Port())
		if err != nil {
			return target{}, err
		}
		port = uint16(value)
	}
	found, err := net.DefaultResolver.LookupIP(ctx, "ip4", parsed.Hostname())
	if err != nil || len(found) == 0 {
		return target{}, errors.New("a destination has no IPv4 address")
	}
	return target{net.JoinHostPort(parsed.Hostname(), fmt.Sprint(port)), found[0].String(), port}, nil
}

// measure loads for the time given and returns the Mbit/s of every whole
// second after the first, in which the connection is still being made.
func measure(ctx context.Context, length time.Duration, load func(context.Context, *atomic.Uint64) error) ([]float64, error) {
	ctx, cancel := context.WithTimeout(ctx, length+time.Second)
	defer cancel()
	var count atomic.Uint64
	ended := make(chan error, 1)
	go func() { ended <- load(ctx, &count) }()
	ticker := time.NewTicker(time.Second)
	defer ticker.Stop()
	var speeds []float64
	var before uint64
	for first := true; ; first = false {
		select {
		case err := <-ended:
			if ctx.Err() != nil {
				err = nil
			}
			return speeds, err
		case <-ticker.C:
			now := count.Load()
			if !first {
				speeds = append(speeds, float64(now-before)*8/1e6)
			}
			before = now
		}
	}
}

type counter struct{ count *atomic.Uint64 }

func (counter counter) Write(data []byte) (int, error) {
	counter.count.Add(uint64(len(data)))
	return len(data), nil
}

type zeros struct{ count *atomic.Uint64 }

func (zeros zeros) Read(data []byte) (int, error) {
	clear(data)
	zeros.count.Add(uint64(len(data)))
	return len(data), nil
}
