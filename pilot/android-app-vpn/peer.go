package main

import (
    "crypto/tls"
    "encoding/binary"
    "encoding/json"
    "fmt"
    "io"
    "net"
    "net/http"
    "net/netip"
    "os"
    "time"

    "github.com/amnezia-vpn/amneziawg-go/v3/conn"
    "github.com/amnezia-vpn/amneziawg-go/v3/device"
    "github.com/amnezia-vpn/amneziawg-go/v3/tun/netstack"
)

func run() error {
    var input struct { Config string; Certificate string; Key string; Metadata string }
    decoder:=json.NewDecoder(io.LimitReader(os.Stdin,32768));decoder.DisallowUnknownFields()
    if err:=decoder.Decode(&input);err!=nil{return err}
    certificate,err:=tls.LoadX509KeyPair(input.Certificate,input.Key);if err!=nil{return err}
    addresses:=[]netip.Addr{netip.MustParseAddr("10.0.2.2"),netip.MustParseAddr("198.19.1.1"),netip.MustParseAddr("fd79:fc::1"),netip.MustParseAddr("1.1.1.1")}
    if input.Metadata!="" {
        endpoint,err:=netip.ParseAddrPort(input.Metadata);if err!=nil||!endpoint.Addr().IsLoopback(){return fmt.Errorf("metadata fixture must be loopback")}
        addresses=append(addresses,netip.MustParseAddr("185.251.89.19"),netip.MustParseAddr("198.19.0.1"),netip.MustParseAddr("fd78:fccc::1"))
    }
    tunnel,stack,err:=netstack.CreateNetTUN(addresses,nil,1280);if err!=nil{return err}
    engine:=device.NewDevice(tunnel,conn.NewDefaultBind(),device.NewLogger(device.LogLevelSilent,""));defer engine.Close()
    if err=engine.IpcSet(input.Config);err!=nil{return err};if err=engine.Up();err!=nil{return err}
    if input.Metadata!="" {
        listener,err:=stack.ListenTCPAddrPort(netip.MustParseAddrPort("185.251.89.19:8443"));if err!=nil{return err}
        go func(){for {incoming,err:=listener.Accept();if err!=nil{return};go func(){
            defer incoming.Close();outgoing,err:=net.DialTimeout("tcp",input.Metadata,3*time.Second);if err!=nil{return};defer outgoing.Close()
            incoming.SetDeadline(time.Now().Add(20*time.Second));outgoing.SetDeadline(time.Now().Add(20*time.Second))
            done:=make(chan struct{});go func(){io.Copy(outgoing,incoming);close(done)}();io.Copy(incoming,outgoing);incoming.Close();outgoing.Close();<-done
        }()}}()
        for _,address:=range []string{"198.19.0.1","fd78:fccc::1"}{
            echo,err:=stack.ListenUDP(&net.UDPAddr{IP:net.ParseIP(address),Port:18765});if err!=nil{return err}
            go func(){buffer:=make([]byte,256);for {size,source,err:=echo.ReadFrom(buffer);if err!=nil{return};echo.WriteTo(buffer[:size],source)}}()
        }
    }
    for _,address:=range addresses[:3]{
        listener,err:=stack.ListenTCPAddrPort(netip.AddrPortFrom(address,51904));if err!=nil{return err}
        server:=&http.Server{ReadHeaderTimeout:5*time.Second,Handler:http.HandlerFunc(func(response http.ResponseWriter,request *http.Request){fmt.Fprintf(response,"VPN_AWG%s",request.URL.Path)})}
        go server.Serve(tls.NewListener(listener,&tls.Config{MinVersion:tls.VersionTLS12,Certificates:[]tls.Certificate{certificate}}))
    }
    dns,err:=stack.ListenUDP(&net.UDPAddr{IP:net.ParseIP("1.1.1.1"),Port:53});if err!=nil{return err}
    go func(){
        buffer:=make([]byte,4096)
        for{
            size,client,err:=dns.ReadFrom(buffer);if err!=nil{return}
            question:=append([]byte(nil),buffer[:size]...);if size<17{continue}
            end:=12;for end<len(question)&&question[end]!=0{end+=int(question[end])+1};end++
            if end+4>len(question){continue};kind:=binary.BigEndian.Uint16(question[end:end+2]);end+=4
            value:=[]byte{198,19,1,1};if kind==28{value=net.ParseIP("fd79:fc::1").To16()}else if kind!=1{continue}
            answer:=append([]byte(nil),question[:end]...);answer[2]=0x81;answer[3]=0x80;answer[6]=0;answer[7]=1
            for index:=8;index<12;index++{answer[index]=0}
            answer=append(answer,0xc0,0x0c,byte(kind>>8),byte(kind),0,1,0,0,0,0,0,byte(len(value)));answer=append(answer,value...)
            _,err=dns.WriteTo(answer,client)
            fmt.Fprintf(os.Stderr,"fixture_dns time=%s kind=%d additional=%d write_ok=%t\n",time.Now().UTC().Format(time.RFC3339Nano),kind,binary.BigEndian.Uint16(question[10:12]),err==nil)
        }
    }()
    fmt.Println("ready");<-engine.Wait();return nil
}
func main(){if run()!=nil{fmt.Fprintln(os.Stderr,"APP_VPN_PEER_FAILED");os.Exit(1)}}
