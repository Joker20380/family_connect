package com.familyconnect.app;

import android.content.Context;
import android.net.VpnService;
import android.os.ParcelFileDescriptor;
import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import org.amnezia.awg.GoBackend;
import org.amnezia.awg.config.Config;
import org.amnezia.awg.config.InetNetwork;

final class AutomaticNormalEngine implements TunnelEngine {
    private final Context context;
    private final AutomaticVpnOwner owner;
    private final Transport transport;
    private int awg=-1;
    private long tcp;
    private long startedSeconds;
    String source;
    AutomaticNormalEngine(Context context,AutomaticVpnOwner owner,Transport transport) {
        this.context=context;this.owner=owner;this.transport=transport;
    }
    public String probeDns(String query,int budgetMillis){
        if(tcp>0)return NativeTcp.tcpDns(tcp,query,budgetMillis);
        synchronized(this){return awg>=0?NativeTcp.awgDns(awg,source,query,budgetMillis):null;} // The library asks one question at a time.
    }
    public boolean handshakeConfirmed(){
        return transport==Transport.TCP?tcp>0:awg>=0&&NormalReadiness.freshHandshake(GoBackend.awgGetConfig(awg),startedSeconds);
    }
    public java.util.Map<String,Long> normalStats(){return awg>=0?NormalReadiness.counters(GoBackend.awgGetConfig(awg)):java.util.Collections.emptyMap();}
    public ConnectionAttempts.Code normalFailure(){return tcp>0?ConnectionAttempts.tcpFailure(NativeTcp.failure(tcp)):ConnectionAttempts.Code.NONE;}
    public void networkChanged(){if(tcp>0)NativeTcp.networkChanged(tcp);}
    public void up(String raw) throws Exception {
        String profile=ProfileValidator.validate(raw,transport);
        NativeTcp.load(context);
        if(transport==Transport.TCP) {
            source="10.79.0.2";
            VpnService.Builder builder=owner.service().new Builder().setSession("Family Connect").setMtu(1280)
                .addAddress(source,32).addAddress("fd79:fc::2",128).addRoute("0.0.0.0",0).addRoute("::",0)
                .addDnsServer("1.1.1.1").setBlocking(false);
            tcp=NativeTcp.start(owner.replace(builder).getFd(),profile,owner.service());
            if(tcp<=0)throw new ConnectivityOrchestrator.Rejected(tcp==-2?ConnectivityOrchestrator.Failure.CONFIGURATION:ConnectivityOrchestrator.Failure.INTERNAL);
            return;
        }
        Config config=Config.parse(new ByteArrayInputStream(profile.getBytes(StandardCharsets.UTF_8)));
        VpnService.Builder builder=owner.service().new Builder().setSession("Family Connect")
            .setMtu(config.getInterface().getMtu().orElse(1280)).addRoute("0.0.0.0",0).addRoute("::",0).setBlocking(true);
        boolean ipv6=false;
        for(InetNetwork address:config.getInterface().getAddresses()) {
            builder.addAddress(address.getAddress(),address.getMask());
            if(address.getAddress() instanceof java.net.Inet4Address)source=address.getAddress().getHostAddress();else ipv6=true;
        }
        if(source==null)throw new IllegalArgumentException("IPv4 required");
        if(!ipv6)builder.addAddress("fd79:fc::2",128);
        builder.addAddress("10.79.0.2",32); // Answers to the questions that began in the blocking interface arrive here.
        for(java.net.InetAddress address:config.getInterface().getDnsServers())builder.addDnsServer(address.getHostAddress());
        String settings=config.toAwgUserspaceString();
        ParcelFileDescriptor descriptor=owner.replace(builder);
        startedSeconds=System.currentTimeMillis()/1000;
        // The engine takes its sockets out of the VPN before its first packet; a refusal ends the start.
        awg=GoBackend.awgTurnOn("fc-auto",ParcelFileDescriptor.dup(descriptor.getFileDescriptor()).detachFd(),settings,
            android.text.TextUtils.join(",",config.getInterface().getAddresses()),owner.service());
        if(awg<0)throw new ConnectivityOrchestrator.Rejected(ConnectivityOrchestrator.Failure.INTERNAL);
    }
    public void down() throws Exception {
        if(tcp>0) { if(!NativeTcp.stop(tcp))throw new IllegalStateException("TCP cleanup failed");tcp=0; }
        if(awg>=0) { GoBackend.awgTurnOff(awg);awg=-1; }
    }
}
