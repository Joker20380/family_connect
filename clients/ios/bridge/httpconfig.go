package bridge

import (
	"github.com/xtls/xray-core/transport/internet"
	"github.com/xtls/xray-core/transport/internet/splithttp"
	xtls "github.com/xtls/xray-core/transport/internet/tls"
)

// httpWindow is how much of one stream the transport keeps while the device does not
// read it; httpPost is the most that one upload request of the packet-up mode
// carries, and httpPosts how many of them may wait for the gateway's answer.
// The packet tunnel has about 50 MiB for everything, and a stream that an application
// stopped reading, or that uploads faster than the network takes, holds what these
// allow for as long as it lasts.
const (
	httpWindow = 512 << 10
	httpPost   = 128 << 10
	httpPosts  = 8
)

// httpSettings are the XHTTP transport settings of one profile, in the form the
// pinned Xray keeps them in memory.
//
// Every other Family Connect client writes a short JSON for Xray and lets its
// configuration reader fill in the rest. That reader cannot be linked here, so the
// same messages are written out in full; TestHTTPSettingsMatchThePinnedXray compares
// them with what the reader builds. Five values differ on purpose, all for the
// memory of the packet tunnel:
//
//   - A connection carries one stream and is never used for a second one
//     (cMaxReuseTimes 1, where the reader leaves reuse unlimited). The other clients
//     already open a connection per stream whenever none is idle; reuse would keep idle
//     TLS connections, and would let a stream be handed a connection that died while
//     the device slept. Such a connection ends with its stream, and the gateway has
//     to learn of it: over TCP from the socket, over QUIC from the transport, which
//     closes the connection it will not use again (xray-xhttp-client.patch) before
//     the socket goes. See httpStream.shut.
//   - The receive window of a stream is httpWindow and does not grow. Left alone,
//     HTTP/2 keeps up to 4 MiB of every stream nobody reads, and the QUIC of the pinned
//     Xray starts at 2 MiB and grows to 6 MiB. The QUIC values are the defaults of
//     quic-go itself, 512 KiB for a stream and 768 KiB for its connection; they are
//     part of what a QUIC handshake announces. The limits reach HTTP/2, which announces
//     its own inside TLS, through xray-xhttp-client.patch.
//   - An upload request of the packet-up mode carries at most httpPost instead of
//     1 MB. Xray keeps one request of that size waiting and another one on its way,
//     and HTTP/2 keeps, for as long as the connection lives, a buffer of the largest
//     frame it ever wrote. Smaller requests are always accepted by a gateway; with
//     the 30 ms between two of them this still uploads 4 MiB a second.
//   - At most httpPosts upload requests are unanswered at a time (scMaxBufferedPosts,
//     which the pinned Xray reads only on a gateway; xray-xhttp-client.patch makes
//     its client obey it). Xray sends on without looking at the answers, so an upload
//     that the target takes slower than the device sends would grow in the memory of
//     the tunnel and of the gateway for as long as it lasts. A request is answered
//     within one round trip and requests are 30 ms apart, so eight never wait on a
//     network that works.
//   - HTTP/2 sends no PING of its own after 45 seconds of silence (hKeepAlivePeriod
//     -1). The timer behind it is never stopped in golang.org/x/net, and keeps every
//     closed connection, about 50 KiB, in memory until it fires. TCP keep-alive does
//     the same work from the kernel: see httpFlow.dial. QUIC keeps its own keep-alive.
//
// TestHTTPClosedStreamsLeaveNothing and TestHTTPStalledStreamsHoldBoundedMemory
// measure what these settings are for.
func httpSettings(profile *HTTPProfile) *internet.MemoryStreamConfig {
	security := &xtls.Config{ServerName: profile.ServerName, NextProtocol: []string{*profile.HTTP}}
	if *profile.HTTP == "h2" {
		// QUIC has no uTLS fingerprint; ALPN alone selects HTTP/3 in the pinned core.
		security.Fingerprint = "chrome"
	}
	// 0 leaves the keep-alive of the transport as the pinned Xray sets it.
	var ping int64
	if *profile.HTTP == "h2" {
		ping = -1
	}
	empty := func() *splithttp.RangeConfig { return &splithttp.RangeConfig{} }
	transport := &splithttp.Config{
		Host: profile.ServerName, Path: *profile.Path, Mode: *profile.Mode,
		XPaddingBytes: empty(), ScMaxEachPostBytes: &splithttp.RangeConfig{From: httpPost, To: httpPost},
		ScMinPostsIntervalMs: empty(), ScStreamUpServerSecs: empty(),
		UplinkChunkSize: empty(), ScMaxBufferedPosts: httpPosts,
		Xmux: &splithttp.XmuxConfig{
			MaxConcurrency: &splithttp.RangeConfig{From: 1, To: 1}, MaxConnections: empty(),
			CMaxReuseTimes:   &splithttp.RangeConfig{From: 1, To: 1},
			HMaxRequestTimes: &splithttp.RangeConfig{From: 600, To: 900},
			HMaxReusableSecs: &splithttp.RangeConfig{From: 1800, To: 3000}, HKeepAlivePeriod: ping},
		XPaddingKey: "x_padding", XPaddingHeader: "X-Padding", XPaddingPlacement: "queryInHeader", XPaddingMethod: "repeat-x",
		UplinkHTTPMethod: "POST", SessionPlacement: "path", SeqPlacement: "path", UplinkDataPlacement: "auto", UplinkDataKey: "X-Data",
	}
	return &internet.MemoryStreamConfig{ProtocolName: "splithttp", ProtocolSettings: transport,
		SecurityType: "xray.transport.internet.tls.Config", SecuritySettings: security,
		QuicParams: &internet.QuicParams{InitStreamReceiveWindow: httpWindow, MaxStreamReceiveWindow: httpWindow,
			InitConnReceiveWindow: httpWindow * 3 / 2, MaxConnReceiveWindow: httpWindow * 3 / 2}}
}
