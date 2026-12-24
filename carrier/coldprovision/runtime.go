package coldprovision

import (
	"context"
	"crypto/tls"
	"time"

	"github.com/Joker20380/family_connect/carrier/bootstrap"
	"github.com/Joker20380/family_connect/carrier/familysession"
	"github.com/Joker20380/family_connect/carrier/roombroker"
	"github.com/Joker20380/family_connect/carrier/telemost"
	"github.com/Joker20380/family_connect/carrier/underlay"
	"github.com/Joker20380/family_connect/carrier/veil"
)

func Telemost(network *underlay.Network) bootstrap.SeedConnector {
	return func(lifetime, ready context.Context, room roombroker.Room) (familysession.PacketEndpoint, error) {
		diagnostic := diagnosticFrom(lifetime)
		diagnostic.Stage("TELEMOST_CREATE", false)
		if network == nil {
			diagnostic.Failure(ErrRejected)
			return nil, ErrRejected
		}
		carrier, err := telemost.NewOwned(lifetime, telemost.Config{RoomURL: room.JoinURL, Secret: room.Secret, Bilingual: true, Mode: telemost.ModeVP8, MaxVideoTracks: telemost.VideoSlots, Underlay: network})
		if err != nil {
			diagnostic.Failure(err)
			return nil, err
		}
		diagnostic.Stage("TELEMOST_CREATE", true)
		diagnostic.Stage("TELEMOST_CONNECT", false)
		if err = carrier.Connect(ready); err != nil {
			diagnostic.Failure(err)
			carrier.Close()
			return nil, err
		}
		diagnostic.Stage("TELEMOST_CONNECT", true)
		return carrier, nil
	}
}

// roomSecret is the certificate from the signed locator. A device that is not
// admitted yet knows nothing else about the gateway.
func roomSecret(certificate []byte) string { return veil.Secret("provisioning", string(certificate)) }

type Config struct {
	Anchor                []byte
	Node, Family, Gateway string
	Lifetime              time.Duration
	Identity              tls.Certificate
	Publish               func(bootstrap.Directory) ([]byte, error)
}

func Run(ctx context.Context, config Config, provider roombroker.RoomProvider, connect bootstrap.SeedConnector, backend Backend) error {
	if config.Publish == nil || backend == nil || connect == nil || len(config.Identity.Certificate) != 1 {
		return ErrRejected
	}
	var expires time.Time
	manager := bootstrap.SeedManager{Publish: func(directory bootstrap.Directory) error {
		raw, err := config.Publish(directory)
		if err != nil {
			return ErrRejected
		}
		address, _, err := Verify(raw, config.Anchor, config.Node, time.Now())
		if err != nil {
			return err
		}
		server, err := certificate(address.ServerCertificate)
		if err != nil || string(server.Raw) != string(config.Identity.Certificate[0]) || len(directory.Seeds) != 1 || address.Room != directory.Seeds[0].JoinURL || address.ExpiresAt > directory.ExpiresAt.Unix() {
			return ErrRejected
		}
		expires = time.Unix(address.ExpiresAt, 0)
		return nil
	}}
	join := func(lifetime, ready context.Context, room roombroker.Room) (familysession.PacketEndpoint, error) {
		room.Secret = roomSecret(config.Identity.Certificate[0])
		return connect(lifetime, ready, room)
	}
	return manager.Run(ctx, provider, join, config.Family, config.Gateway, config.Lifetime, func(ctx context.Context, endpoint familysession.PacketEndpoint) {
		Serve(ctx, endpoint, config.Identity, expires, config.Node, backend)
	})
}
