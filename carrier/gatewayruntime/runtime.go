package gatewayruntime

import (
	"context"
	"crypto/tls"
	"encoding/json"
	"io"
	"log"
	"net"
	"net/http"
	"path/filepath"
	"time"

	"github.com/Joker20380/family_connect/carrier/bootstrap"
	"github.com/Joker20380/family_connect/carrier/familysession"
	"github.com/Joker20380/family_connect/carrier/meeting"
	"github.com/Joker20380/family_connect/carrier/mtslink"
	"github.com/Joker20380/family_connect/carrier/roombroker"
	"github.com/Joker20380/family_connect/carrier/sessiontrace"
	"golang.org/x/net/netutil"
)

type Config struct {
	Profile, Listen, Directory, Observer string
	Duration                             time.Duration
	SeedLifetime, RotateAfter            time.Duration
	ContinueSeedRotation                 bool
	Event                                func(string)
	State                                func(roombroker.State, roombroker.Code)
	Trace                                func(sessiontrace.Event) bool
	AdmissionFailure, ExchangeFailure    func(bootstrap.ExchangeFailure)
	SeedFailure                          func(roombroker.Code)
	Devices                              int // that may have a session at once, zero for the default
	// Meetings is what the operator wants of the standing meetings, if not what
	// their file says, and Meeting how the gateway enters one, if not at МТС Линк.
	Meetings       func() (*roombroker.MeetingOrder, error)
	Meeting        meeting.Join
	MeetingFailure func(error)
}

func Run(parent context.Context, options Config, provider roombroker.RoomProvider, connect bootstrap.SeedConnector, starter roombroker.GatewayStarter) error {
	if options.Event == nil {
		options.Event = func(string) {}
	}
	if options.SeedLifetime == 0 {
		options.SeedLifetime = options.Duration
	}
	host, _, err := net.SplitHostPort(options.Listen)
	if err != nil || net.ParseIP(host) == nil || options.Duration <= 0 || options.SeedLifetime <= 0 || options.SeedLifetime > bootstrap.MaxAge ||
		provider == nil || connect == nil || starter == nil || options.Directory != "" && !filepath.IsAbs(options.Directory) ||
		options.ContinueSeedRotation && (options.RotateAfter < options.SeedLifetime/2 || options.RotateAfter >= options.SeedLifetime) {
		return roombroker.Code("invalid_options")
	}
	raw, err := roombroker.LoadCredentials(options.Profile)
	if err != nil {
		return err
	}
	var credentials familysession.Credentials
	err = json.Unmarshal(raw, &credentials)
	clear(raw)
	if err != nil {
		return roombroker.Code("credentials_rejected")
	}
	configuration, err := roombroker.ServerTLS(options.Profile)
	if err != nil {
		return err
	}
	limits := roombroker.DefaultLimits()
	if options.Devices != 0 {
		limits.Outstanding = options.Devices
	}
	// What the service is asked and what it says is counted by day, beside the
	// directory if the gateway has one.
	var counts string
	if options.Directory != "" {
		counts = options.Directory + ".tally"
	}
	tally := roombroker.OpenTally(counts)
	defer tally.Flush()
	provider = roombroker.Patient(roombroker.Counted(provider, tally.Add))
	broker, err := roombroker.New(provider, starter, limits, options.State, options.Trace)
	if err != nil {
		return err
	}
	defer broker.Close()
	broker.Notes(func(note string) {
		tally.Add(note)
		if note != "session_issued" && note != "mesh_closed" {
			options.Event(note)
		}
	})
	broker.Sessions(tally.Device)
	meetings := standing(options, credentials, broker, starter)
	listener, err := net.Listen("tcp", options.Listen)
	if err != nil {
		return roombroker.Code("listen_failed")
	}
	defer listener.Close()
	ctx, cancel := context.WithTimeout(parent, options.Duration)
	defer cancel()
	// The devices hear at once that the gateway stops, whatever else takes time.
	defer context.AfterFunc(ctx, broker.Close)()
	if options.Observer != "" {
		closeObserver, err := roombroker.ObservePublication(ctx, options.Observer, options.Profile)
		if err != nil {
			return err
		}
		defer closeObserver()
	}
	manager := &bootstrap.SeedManager{Event: options.Event, RotateAfter: options.RotateAfter, ContinueRotation: options.ContinueSeedRotation,
		Reopen: true, Trouble: options.SeedFailure, Check: func() error { _, err := roombroker.ServerTLS(options.Profile); return err }}
	if options.Directory != "" {
		cache := &bootstrap.Cache{Path: options.Directory, Family: credentials.Family, Gateway: credentials.Gateway}
		manager.Publish = func(directory bootstrap.Directory) error {
			raw, err := json.Marshal(directory)
			if err != nil {
				return err
			}
			return cache.Store(raw, time.Now())
		}
		manager.Rooms = &bootstrap.Rooms{Path: options.Directory + ".rooms", Family: credentials.Family, Gateway: credentials.Gateway}
		// A version without that memory has left only this.
		if last, err := cache.Load(time.Now()); err == nil {
			_ = manager.Rooms.Add(last, time.Now())
		}
	}
	if meetings != nil {
		// The devices there hear from the broker that the gateway stops.
		attending, leave := context.WithCancel(context.WithoutCancel(ctx))
		left := make(chan struct{})
		go func() {
			defer close(left)
			meetings.Run(attending)
		}()
		defer func() {
			broker.Close()
			leave()
			<-left
		}()
	}
	server := &http.Server{Handler: manager.Handler(options.Profile), ReadHeaderTimeout: 5 * time.Second, ReadTimeout: 5 * time.Second,
		WriteTimeout: 5 * time.Second, IdleTimeout: time.Second, MaxHeaderBytes: 4096, ErrorLog: log.New(io.Discard, "", 0)}
	defer server.Close()
	seedDone, httpDone := make(chan error, 1), make(chan error, 1)
	go func() {
		seedDone <- manager.Run(ctx, provider, connect, credentials.Family, credentials.Gateway, options.SeedLifetime, func(ctx context.Context, endpoint familysession.PacketEndpoint) {
			bootstrap.OpenServerObserved(ctx, endpoint, options.Profile, broker, options.Event, options.AdmissionFailure, options.ExchangeFailure)
		})
	}()
	go func() { httpDone <- server.Serve(tls.NewListener(netutil.LimitListener(listener, 8), configuration)) }()
	select {
	case <-ctx.Done():
		cancel()
		server.Close()
		<-seedDone
		<-httpDone
		return nil
	case err := <-seedDone:
		cancel()
		server.Close()
		<-httpDone
		return err
	case err := <-httpDone:
		cancel()
		<-seedDone
		return err
	}
}

// standing is the gateway in the meetings of the operator, if it can serve
// sessions there.
func standing(options Config, credentials familysession.Credentials, broker *roombroker.Broker, starter roombroker.GatewayStarter) *meeting.Host {
	var sessions roombroker.PacketGateway
	switch starter := starter.(type) {
	case roombroker.TelemostGateway:
		sessions.TelemostGateway = starter
	case roombroker.PacketGateway:
		sessions = starter
	default:
		return nil
	}
	config := meeting.HostConfig{Order: options.Meetings, Join: options.Meeting, Gateway: sessions, Event: options.Event, Trouble: options.MeetingFailure,
		Introduce: func(ctx context.Context, endpoint familysession.PacketEndpoint) {
			bootstrap.OpenServerObserved(ctx, endpoint, options.Profile, broker, options.Event, options.AdmissionFailure, options.ExchangeFailure)
		}}
	if config.Order == nil {
		config.Order = roombroker.OrderedMeetings
	}
	if config.Join == nil {
		config.Join = meeting.Door(mtslink.Config{}, credentials.Family, credentials.Gateway, true)
	}
	if config.Trouble == nil {
		config.Trouble = func(error) { options.Event("meeting_unavailable") }
	}
	host := meeting.NewHost(config)
	broker.TellMeetings(host.Meetings)
	return host
}
