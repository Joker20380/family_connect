package main
import (
 "encoding/json"
 "strings"
 "testing"
 "bytes"
 "github.com/xtls/xray-core/infra/conf/serial"
)
const good=`{"type":"vless-xhttp-tls-v1","server":"192.0.2.1","port":443,"id":"00000000-0000-4000-8000-000000000001","server_name":"edge.example.com","path":"/fc_test_only_path_1234/","mode":"packet-up"}`
func TestXhttpProfile(t *testing.T){
 raw,endpoint,err:=tcpConfig(good);if err!=nil||endpoint!="192.0.2.1:443"{t.Fatal("profile rejected")}
 if _,err=serial.LoadJSONConfig(bytes.NewReader(raw));err!=nil{t.Fatal(err)}
 var c map[string]any;if json.Unmarshal(raw,&c)!=nil{t.Fatal("JSON")}
 outbound:=c["outbounds"].([]any)[0].(map[string]any)
 stream:=outbound["streamSettings"].(map[string]any)
 if stream["network"]!="xhttp"||stream["security"]!="tls"{t.Fatal("transport")}
 tls:=stream["tlsSettings"].(map[string]any);if tls["allowInsecure"]!=nil||tls["serverName"]!="edge.example.com"{t.Fatal("TLS")}
 user:=outbound["settings"].(map[string]any)["vnext"].([]any)[0].(map[string]any)["users"].([]any)[0].(map[string]any)
 if user["flow"]!=nil{t.Fatal("Vision flow must not be used with XHTTP")}
}
func TestXhttpRejectsUnsafeOptions(t *testing.T){
 for _,bad:=range []string{
  strings.Replace(good,"packet-up","auto",1),strings.Replace(good,"fc_test_only_path_1234","..",1),
  strings.Replace(good,"192.0.2.1","127.0.0.1",1),strings.Replace(good,`"port":443`,`"port":true`,1),
  strings.Replace(good,"{",`{"allowInsecure":true,`,1),strings.Replace(good,"{",`{"mode":"packet-up",`,1),
 }{if _,_,err:=tcpConfig(bad);err==nil{t.Fatal("unsafe profile accepted")}}
}
func TestHttp2AndHttp3Profiles(t *testing.T){
 for _,item:=range []struct{kind,mode,alpn string;quic bool}{
  {"vless-xhttp-h2-v1","stream-one","h2",false},{"vless-xhttp-h2-v1","packet-up","h2",false},
  {"vless-xhttp-h3-v1","stream-one","h3",true},{"vless-xhttp-h3-v1","packet-up","h3",true},
 }{
  profile:=strings.Replace(strings.Replace(good,"vless-xhttp-tls-v1",item.kind,1),"packet-up",item.mode,1)
  raw,endpoint,quic,err:=tcpProfileConfig(profile);if err!=nil||endpoint!="192.0.2.1:443"||quic!=item.quic{t.Fatal("profile rejected: "+item.kind)}
  if _,err=serial.LoadJSONConfig(bytes.NewReader(raw));err!=nil{t.Fatal(err)}
  var c map[string]any;if json.Unmarshal(raw,&c)!=nil{t.Fatal("JSON")}
  outbound:=c["outbounds"].([]any)[0].(map[string]any);stream:=outbound["streamSettings"].(map[string]any)
  tls:=stream["tlsSettings"].(map[string]any);alpn:=tls["alpn"].([]any)
  if len(alpn)!=1||alpn[0]!=item.alpn||tls["allowInsecure"]!=nil||tls["serverName"]!="edge.example.com"{t.Fatal("TLS")}
  if (tls["fingerprint"]!=nil)==item.quic{t.Fatal("fingerprint applies to TCP TLS only")}
  if stream["xhttpSettings"].(map[string]any)["mode"]!=item.mode{t.Fatal("mode")}
 }
 // The original contract keeps its single mode; new types refuse unbounded modes.
 for _,bad:=range []string{strings.Replace(good,"packet-up","stream-one",1),
  strings.Replace(strings.Replace(good,"vless-xhttp-tls-v1","vless-xhttp-h3-v1",1),"packet-up","auto",1),
  strings.Replace(strings.Replace(good,"vless-xhttp-tls-v1","vless-xhttp-h2-v1",1),"packet-up","stream-up",1),
  strings.Replace(good,"vless-xhttp-tls-v1","vless-xhttp-h4-v1",1),
 }{if _,_,err:=tcpConfig(bad);err==nil{t.Fatal("unsafe profile accepted")}}
}
