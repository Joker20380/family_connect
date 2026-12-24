package bridge

import (
	_ "embed"
	"encoding/json"
	"testing"

	"github.com/xtls/xray-core/transport/internet"
	"github.com/xtls/xray-core/transport/internet/splithttp"
	xtls "github.com/xtls/xray-core/transport/internet/tls"
	"google.golang.org/protobuf/encoding/protojson"
	"google.golang.org/protobuf/proto"
)

// What the configuration reader of the pinned Xray builds from the settings the
// other clients write; see testdata/xhttpgolden.
//
//go:embed testdata/xhttp-golden.json
var xhttpGolden []byte

func labProfile(http, mode string) *HTTPProfile {
	empty, path := "", "/0123456789abcdef/"
	return &HTTPProfile{Version: 3, Sequence: 1, ExpiresAt: 1, Server: "203.0.113.10", Port: 443,
		ID: "6ba7b810-9dad-41d1-80b4-00c04fd430c8", PublicKey: &empty, ShortID: &empty, ServerName: "gateway.example",
		Path: &path, Mode: &mode, HTTP: &http}
}

func TestHTTPSettingsMatchThePinnedXray(t *testing.T) {
	var golden map[string]struct {
		Protocol     string          `json:"protocol"`
		SecurityType string          `json:"securityType"`
		Transport    json.RawMessage `json:"transport"`
		Security     json.RawMessage `json:"security"`
		Socket       bool            `json:"socket"`
		QUIC         bool            `json:"quic"`
	}
	if err := json.Unmarshal(xhttpGolden, &golden); err != nil || len(golden) != 4 {
		t.Fatalf("golden: %v", err)
	}
	for _, http := range []string{"h2", "h3"} {
		for _, mode := range []string{"stream-one", "packet-up"} {
			expected, found := golden[http+"/"+mode]
			if !found {
				t.Fatalf("%s/%s: no golden", http, mode)
			}
			built := httpSettings(labProfile(http, mode))
			if built.ProtocolName != expected.Protocol || built.SecurityType != expected.SecurityType ||
				(built.SocketSettings != nil) != expected.Socket || expected.QUIC ||
				built.Destination != nil || built.DownloadSettings != nil || built.TcpmaskManager != nil || built.UdpmaskManager != nil {
				t.Fatalf("%s/%s: stream settings differ", http, mode)
			}
			// The first deliberate difference: the receive windows are those of quic-go
			// itself and do not grow. Nothing else of QUIC is set.
			if !proto.Equal(built.QuicParams, &internet.QuicParams{InitStreamReceiveWindow: 512 << 10, MaxStreamReceiveWindow: 512 << 10,
				InitConnReceiveWindow: 768 << 10, MaxConnReceiveWindow: 768 << 10}) {
				t.Fatalf("%s/%s: receive windows: %v", http, mode, built.QuicParams)
			}
			security := new(xtls.Config)
			if err := protojson.Unmarshal(expected.Security, security); err != nil {
				t.Fatal(err)
			}
			if !proto.Equal(security, built.SecuritySettings.(*xtls.Config)) {
				t.Errorf("%s/%s: TLS settings differ:\n%s\n%s", http, mode, protojson.Format(security), protojson.Format(built.SecuritySettings.(*xtls.Config)))
			}
			transport := new(splithttp.Config)
			if err := protojson.Unmarshal(expected.Transport, transport); err != nil {
				t.Fatal(err)
			}
			ours := proto.Clone(built.ProtocolSettings.(*splithttp.Config)).(*splithttp.Config)
			// The second: a connection is used for one stream.
			if reuse := ours.Xmux.CMaxReuseTimes; reuse.From != 1 || reuse.To != 1 {
				t.Errorf("%s/%s: connections may be reused", http, mode)
			}
			ours.Xmux.CMaxReuseTimes = &splithttp.RangeConfig{}
			// The third: an upload request is an eighth of what a gateway accepts.
			if post := ours.ScMaxEachPostBytes; post.From != 128<<10 || post.To != 128<<10 || post.To > transport.GetNormalizedScMaxEachPostBytes().From {
				t.Errorf("%s/%s: upload requests of %d to %d bytes", http, mode, post.From, post.To)
			}
			ours.ScMaxEachPostBytes = &splithttp.RangeConfig{}
			// The fourth: no more than eight upload requests wait for an answer.
			if ours.ScMaxBufferedPosts != 8 || transport.ScMaxBufferedPosts != 0 {
				t.Errorf("%s/%s: %d unanswered upload requests", http, mode, ours.ScMaxBufferedPosts)
			}
			ours.ScMaxBufferedPosts = 0
			// The fifth: HTTP/2 leaves keep-alive to TCP. QUIC has only its own.
			if ping := ours.Xmux.HKeepAlivePeriod; (http == "h2" && ping != -1) || (http == "h3" && ping != 0) {
				t.Errorf("%s/%s: keep-alive period %d", http, mode, ping)
			}
			ours.Xmux.HKeepAlivePeriod = 0
			if !proto.Equal(transport, ours) {
				t.Errorf("%s/%s: XHTTP settings differ:\n%s\n%s", http, mode, protojson.Format(transport), protojson.Format(ours))
			}
		}
	}
}
