// Prints what the pinned Xray builds from the client settings every Family Connect
// client writes for an HTTP/2 or HTTP/3 profile (clients/desktop/profile_config.py,
// clients/windows/Core/TcpProfile.cs). Its output is ../xhttp-golden.json.
//
// The iOS bridge builds the same messages by hand, because the JSON reader of Xray
// (infra/conf) links code this application must not contain. This program is the
// only place that reader is used; it is not part of any build. Run it from a module
// that requires the pinned github.com/xtls/xray-core with its full dependency set:
//
//	go run . > ../xhttp-golden.json
package main

import (
	"encoding/json"
	"fmt"
	"os"

	"github.com/xtls/xray-core/infra/conf"
	"github.com/xtls/xray-core/transport/internet"
	"google.golang.org/protobuf/encoding/protojson"
	"google.golang.org/protobuf/proto"
)

func main() {
	result := map[string]map[string]json.RawMessage{}
	for _, kind := range []string{"h2", "h3"} {
		for _, mode := range []string{"stream-one", "packet-up"} {
			tls := `{"serverName":"gateway.example","fingerprint":"chrome","alpn":["h2"]}`
			if kind == "h3" {
				tls = `{"serverName":"gateway.example","alpn":["h3"]}`
			}
			raw := `{"network":"xhttp","security":"tls","tlsSettings":` + tls +
				`,"xhttpSettings":{"host":"gateway.example","path":"/0123456789abcdef/","mode":"` + mode + `"}}`
			var stream conf.StreamConfig
			if err := json.Unmarshal([]byte(raw), &stream); err != nil {
				panic(err)
			}
			built, err := stream.Build()
			if err != nil {
				panic(err)
			}
			memory, err := internet.ToMemoryStreamConfig(built)
			if err != nil {
				panic(err)
			}
			options := protojson.MarshalOptions{EmitUnpopulated: false}
			transport, err := options.Marshal(memory.ProtocolSettings.(proto.Message))
			if err != nil {
				panic(err)
			}
			security, err := options.Marshal(memory.SecuritySettings.(proto.Message))
			if err != nil {
				panic(err)
			}
			result[kind+"/"+mode] = map[string]json.RawMessage{"protocol": json.RawMessage(`"` + memory.ProtocolName + `"`),
				"securityType": json.RawMessage(`"` + memory.SecurityType + `"`), "transport": transport, "security": security,
				"socket": json.RawMessage(fmt.Sprintf("%t", memory.SocketSettings != nil)), "quic": json.RawMessage(fmt.Sprintf("%t", memory.QuicParams != nil))}
		}
	}
	encoded, err := json.MarshalIndent(result, "", "  ")
	if err != nil {
		panic(err)
	}
	os.Stdout.Write(append(encoded, '\n'))
}
