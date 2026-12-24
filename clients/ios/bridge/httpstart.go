package bridge

import (
	"context"
	"errors"
	"sync"

	"github.com/Joker20380/family_connect/carrier/wholedevice"
)

// HTTP is the product opener of the HTTP/2 and HTTP/3 modes. The profile is the
// signed record the application keeps; its signature and its device are checked
// again here, in the process that uses it. A start over HTTP/3 that gets nothing
// through goes on over HTTP/2 when the application also passed that record, as the
// other clients do. It never retries; the application decides what happens next.
//
// A session on a computer has more streams and no guard of the memory: see desktopHTTP.
func HTTP(start Start, report *Report) Opener {
	if start.Desktop {
		return httpOpener(start, report, desktopHTTP())
	}
	return httpOpener(start, report, liveHTTP())
}

func httpOpener(start Start, report *Report, environment httpEnvironment) Opener {
	return func(ctx context.Context) (*wholedevice.Session, error) {
		defer start.Erase()
		report.stage("access")
		device, err := openIdentity(start.Identity)
		if err != nil {
			return nil, failed(ReasonNotActivated, "IDENTITY")
		}
		name := device.wireguardText()
		device.close()
		anchor := environment.anchor()
		profile, record, err := openActivation(start.Profile, anchor, name)
		clear(record)
		if err != nil || profile.Kind() != start.Transport {
			return nil, failed(ReasonNotActivated, "PROFILE")
		}
		defer profile.erase()
		var spare *HTTPProfile
		if start.Transport == "http3" && len(start.Spare) != 0 {
			// A spare that does not open is the same as none: the owner asked for HTTP/3.
			candidate, record, err := openActivation(start.Spare, anchor, name)
			clear(record)
			if err == nil && candidate.Kind() == "http2" {
				spare = candidate
				defer spare.erase()
			}
		}
		protect, err := environment.bind(start.Interface)
		if err != nil {
			return nil, ErrUnderlay
		}
		plane, err := httpAttempt(ctx, profile, protect, environment, report)
		if err != nil && spare != nil && ctx.Err() == nil && !errors.Is(err, ErrUnderlay) {
			report.fallback("http2")
			plane, err = httpAttempt(ctx, spare, protect, environment, report)
		}
		if err != nil {
			if ctx.Err() != nil {
				return nil, ctx.Err()
			}
			return nil, err
		}
		// The bridge closes the session first; this waits until its sockets are gone.
		Cleanup(ctx, func() {
			plane.Close()
			<-plane.done
		})
		report.note("")
		report.counters(plane.traffic)
		return wholedevice.Attach(ctx, plane, nil), nil
	}
}

// httpAttempt opens the data plane of one profile and proves it with a question
// through the tunnel. A plane that fails the proof is closed before this returns.
func httpAttempt(ctx context.Context, profile *HTTPProfile, protect func(int) bool, environment httpEnvironment, report *Report) (*httpPlane, error) {
	report.stage("gateway")
	var mu sync.Mutex
	over := false
	plane, err := newHTTPPlane(ctx, profile, protect, environment, func(event string) {
		if event == "memory" {
			// Connections were ended to keep the tunnel within its memory.
			report.note("MEMORY")
			return
		}
		// The gateway answered: what is left is the check through the tunnel.
		mu.Lock()
		defer mu.Unlock()
		if !over {
			report.stage("check")
		}
	})
	if err != nil {
		return nil, failed(ReasonNotActivated, "PROFILE")
	}
	if err := plane.probe(ctx); err != nil {
		mu.Lock()
		over = true
		mu.Unlock()
		plane.Close()
		<-plane.done
		return nil, err
	}
	return plane, nil
}
