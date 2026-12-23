package com.familyconnect.app;
import android.content.Context;
import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
interface TunnelEngine {
    void up(String profile)throws Exception;
    void down()throws Exception;
    default String probeDns(String query,int budgetMillis){return null;}
    default boolean handshakeConfirmed(){return true;}
    default ConnectionAttempts.Code normalFailure(){return ConnectionAttempts.Code.NONE;}
    default java.util.Map<String,Long> normalStats(){return java.util.Collections.emptyMap();}
    /** AWG sends every packet over the current network by itself; TCP has to replace its connections. */
    default void networkChanged(){}
    static TunnelEngine create(Context context,Transport type,java.util.function.Consumer<Boolean> state){
        return create(context,type,state,new AppVpnAndroid(context,AppVpnPolicy.all()));
    }
    static TunnelEngine create(Context context,Transport type,java.util.function.Consumer<Boolean> state,AppVpnAndroid applications){
        if(type==Transport.TCP)return new TcpTunnelEngine(context,state,applications);
        return new TunnelEngine(){
            String source;
            long startedSeconds;
            final org.amnezia.awg.backend.GoBackend backend=new org.amnezia.awg.backend.GoBackend(context);
            final org.amnezia.awg.backend.Tunnel tunnel=new org.amnezia.awg.backend.Tunnel(){
                public String getName(){return type==Transport.WG?"fc-android":"fc-android-awg";}
                public void onStateChange(State s){state.accept(s==State.UP);}
            };
            public void up(String profile)throws Exception{
                org.amnezia.awg.config.Config config=applications.awg(org.amnezia.awg.config.Config.parse(new ByteArrayInputStream(profile.getBytes(StandardCharsets.UTF_8))));
                source=config.getInterface().getAddresses().stream().filter(address->address.getAddress() instanceof java.net.Inet4Address).findFirst().orElseThrow().getAddress().getHostAddress();
                startedSeconds=System.currentTimeMillis()/1000;
                backend.setState(tunnel,org.amnezia.awg.backend.Tunnel.State.UP,config);
                try{applications.validate();}catch(Exception changed){down();throw changed;}
            }
            public boolean handshakeConfirmed(){
                try{return NormalReadiness.freshHandshake(org.amnezia.awg.GoBackend.awgGetConfig(backend.ownedHandle()),startedSeconds);}
                catch(Exception unavailable){return false;}
            }
            public java.util.Map<String,Long> normalStats(){
                try{return NormalReadiness.counters(org.amnezia.awg.GoBackend.awgGetConfig(backend.ownedHandle()));}
                catch(Exception unavailable){return java.util.Collections.emptyMap();}
            }
            public String probeDns(String query,int budgetMillis){
                try{
                    return NativeTcp.awgDns(backend.ownedHandle(),source,query,budgetMillis);
                }catch(Exception unavailable){return null;}
            }
            public void down()throws Exception{backend.setState(tunnel,org.amnezia.awg.backend.Tunnel.State.DOWN,null);backend.awaitShutdown();}
        };
    }
}
