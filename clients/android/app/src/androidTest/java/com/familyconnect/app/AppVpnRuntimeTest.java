package com.familyconnect.app;

import android.content.Context;
import android.content.Intent;
import android.os.ParcelFileDescriptor;
import android.os.SystemClock;
import androidx.test.platform.app.InstrumentationRegistry;
import org.json.JSONObject;
import org.json.JSONArray;
import org.junit.Test;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.util.Set;
import java.util.UUID;
import static org.junit.Assert.*;

public class AppVpnRuntimeTest {
    private static final String ALPHA="com.familyconnect.appprobe.alpha",BETA="com.familyconnect.appprobe.beta";
    private final AwgRuntimeTest helper=new AwgRuntimeTest();
    private final Context context=helper.context;
    private final JSONArray results=new JSONArray();

    private String shell(String command)throws Exception{
        try(ParcelFileDescriptor descriptor=InstrumentationRegistry.getInstrumentation().getUiAutomation().executeShellCommand(command);
            InputStream stream=new ParcelFileDescriptor.AutoCloseInputStream(descriptor)){
            ByteArrayOutputStream bytes=new ByteArrayOutputStream();byte[] buffer=new byte[1024];int count;
            while((count=stream.read(buffer))!=-1){assertTrue(bytes.size()+count<65536);bytes.write(buffer,0,count);}return bytes.toString("UTF-8");
        }
    }
    private JSONObject probe(String name)throws Exception{
        String nonce=UUID.randomUUID().toString();
        shell("am force-stop "+name);
        shell("am start -W -n "+name+"/com.familyconnect.appprobe.ProbeActivity --es nonce "+nonce);
        long deadline=SystemClock.elapsedRealtime()+30000;
        while(SystemClock.elapsedRealtime()<deadline){
            String raw=shell("run-as "+name+" cat files/routing-result.json");
            if(raw.startsWith("{")){
                JSONObject result=new JSONObject(raw);
                if(nonce.equals(result.optString("nonce"))){result.put("api",android.os.Build.VERSION.SDK_INT);results.put(result);return result;}
            }
            SystemClock.sleep(200);
        }
        throw new AssertionError("PROBE_TIMEOUT");
    }
    private void route(String name,String expected)throws Exception{
        JSONObject result=probe(name);String nonce=result.getString("nonce");
        String observation="expected="+expected+", probe="+result;
        assertEquals(observation,expected+"/"+nonce,result.optString("ipv4"));
        assertFalse(observation,result.getString("ipv4_tls").isEmpty());
        assertTrue(observation,result.has("dns")&&result.getJSONArray("dns").length()>0);
        if(expected.startsWith("VPN")){
            assertEquals(observation,expected+"/"+nonce,result.optString("ipv6"));
            assertFalse(observation,result.getString("ipv6_tls").isEmpty());
            assertTrue(observation,result.getJSONArray("dns").toString().contains("198.19.1.1"));
        }else{
            assertFalse(observation,result.optString("ipv6").startsWith("VPN"));
            assertFalse(observation,result.getJSONArray("dns").toString().contains("198.19.1.1"));
        }
    }
    private AppVpnPolicy policy(AppVpnPolicy.Mode mode){return new AppVpnPolicy(mode,Set.of(ALPHA),Set.of(BETA));}
    private void pair(AppVpnPolicy.Mode mode,String vpn)throws Exception{
        route(ALPHA,vpn);route(BETA,mode==AppVpnPolicy.Mode.ALL?vpn:"DIRECT");
    }
    private void prepare()throws Exception{
        assertEquals("true",InstrumentationRegistry.getArguments().getString("fc_app_vpn"));
        assertTrue(android.os.Build.FINGERPRINT.contains("generic")||android.os.Build.MODEL.contains("sdk"));
        assertNotEquals(context.getPackageManager().getApplicationInfo(ALPHA,0).uid,context.getPackageManager().getApplicationInfo(BETA,0).uid);
        assertNotEquals(android.os.Process.myUid(),context.getPackageManager().getApplicationInfo(ALPHA,0).uid);
        helper.clean();shell("appops set "+context.getPackageName()+" ACTIVATE_VPN allow");
        if(android.os.Build.VERSION.SDK_INT>=33)shell("pm grant "+context.getPackageName()+" android.permission.POST_NOTIFICATIONS");
    }
    private void receipt(String name)throws Exception{
        try(var output=context.openFileOutput("app-vpn-"+name+".json",Context.MODE_PRIVATE)){output.write(results.toString(2).getBytes(java.nio.charset.StandardCharsets.UTF_8));}
    }
    @Test public void ownerUnderlayAndCarrierHealthRemainSeparate()throws Exception{
        org.junit.Assume.assumeTrue("Dedicated fixture", "true".equals(InstrumentationRegistry.getArguments().getString("fc_app_vpn")));
        prepare();AutomaticVpnOwner owner=new AutomaticVpnOwner(context,new AppVpnAndroid(context,policy(AppVpnPolicy.Mode.INCLUDE)));
        AutomaticNormalEngine engine=new AutomaticNormalEngine(context,owner,Transport.TCP);
        try{
            owner.open(()->{});engine.up(TcpRuntimeTest.profile());SystemClock.sleep(700);
            android.net.ConnectivityManager manager=context.getSystemService(android.net.ConnectivityManager.class);
            JSONObject record=new JSONObject();JSONArray networks=new JSONArray();
            for(android.net.Network network:manager.getAllNetworks()){
                android.net.NetworkCapabilities capabilities=manager.getNetworkCapabilities(network);
                JSONObject item=new JSONObject().put("vpn",capabilities!=null&&capabilities.hasTransport(android.net.NetworkCapabilities.TRANSPORT_VPN));
                if(capabilities!=null&&capabilities.hasTransport(android.net.NetworkCapabilities.TRANSPORT_VPN)){
                    try(java.net.DatagramSocket socket=new java.net.DatagramSocket(null)){
                        network.bindSocket(socket);item.put("bound_network",true);
                        socket.bind(new java.net.InetSocketAddress(java.net.InetAddress.getByName("10.79.0.2"),0));item.put("bound_address",true);
                        socket.connect(java.net.InetAddress.getByName("1.1.1.1"),53);socket.setSoTimeout(2000);
                        byte[] query=VpnHealth.query(123,"diagnostic");socket.send(new java.net.DatagramPacket(query,query.length));
                        java.net.DatagramPacket reply=new java.net.DatagramPacket(new byte[1232],1232);socket.receive(reply);item.put("dns_reply",true);
                    }catch(Exception failure){item.put("failure",failure.getClass().getSimpleName());}
                }
                networks.put(item);
            }
            boolean health=new VpnHealth(context,engine::probeDns).check("10.79.0.2");
            record.put("networks",networks).put("carrier_dns_health",health);results.put(record);
            assertTrue("Excluded owner health must use the authenticated carrier",health);
            pair(AppVpnPolicy.Mode.INCLUDE,"VPN_TCP");
        }finally{engine.down();owner.close();helper.clean();receipt("owner-health");}
    }
    /** Android gives this application to a new VPN some time after the start; its packets then leave from the address of that VPN. */
    private void captured(String address)throws Exception{
        String own="";long until=SystemClock.elapsedRealtime()+5000;
        while(!own.equals(address)&&SystemClock.elapsedRealtime()<until){
            // Connecting a datagram socket sends nothing: it only asks the system for the way.
            try(java.net.DatagramSocket socket=new java.net.DatagramSocket()){socket.connect(new java.net.InetSocketAddress("1.1.1.1",53));own=socket.getLocalAddress().getHostAddress();}
            catch(java.net.SocketException changing){own="";}
            if(!own.equals(address))SystemClock.sleep(10);
        }
        assertEquals("Android did not give the application to the VPN",address,own);
    }
    /** Android gives IPv6 to a new VPN after IPv4. Until then IPv6 leaves by the ordinary network, where nothing answers a datagram. */
    private void capturedIpv6(String address,String destination)throws Exception{
        java.net.InetAddress expected=java.net.InetAddress.getByName(address),own=null;long until=SystemClock.elapsedRealtime()+5000;
        while(!expected.equals(own)&&SystemClock.elapsedRealtime()<until){
            try(java.net.DatagramSocket socket=new java.net.DatagramSocket()){socket.connect(new java.net.InetSocketAddress(destination,53));own=socket.getLocalAddress();}
            catch(java.net.SocketException changing){own=null;}
            if(!expected.equals(own))SystemClock.sleep(10);
        }
        assertEquals("Android did not give IPv6 of the application to the VPN",expected,own);
    }
    /** AWG repeats a lost first handshake only after five seconds, so an answer before that belongs to the first one. */
    private void firstHandshake(String start,TunnelEngine engine)throws Exception{
        long started=SystemClock.elapsedRealtime();
        while(!engine.handshakeConfirmed()&&SystemClock.elapsedRealtime()-started<4000)SystemClock.sleep(20);
        boolean confirmed=engine.handshakeConfirmed();
        results.put(new JSONObject().put("scope","first AWG handshake").put("start",start).put("confirmed",confirmed).put("elapsed_ms",SystemClock.elapsedRealtime()-started));
        assertTrue("The first AWG handshake was lost: "+start,confirmed);
    }
    @Test public void awgConnectsWithItsFirstHandshake()throws Exception{
        org.junit.Assume.assumeTrue("Dedicated fixture", "true".equals(InstrumentationRegistry.getArguments().getString("fc_app_vpn")));
        prepare();AppVpnAndroid everything=new AppVpnAndroid(context,policy(AppVpnPolicy.Mode.ALL));
        String profile=ProfileValidator.validate(AwgRuntimeTest.profile(Transport.AWG),Transport.AWG);
        try{
            // Auto: the blocking VPN already captures this application when AWG starts, as after a request for the settings.
            AutomaticVpnOwner owner=new AutomaticVpnOwner(context,everything);
            AutomaticNormalEngine automatic=new AutomaticNormalEngine(context,owner,Transport.AWG);
            try{owner.open(()->{});captured("10.79.0.2");automatic.up(profile);firstHandshake("auto",automatic);}finally{automatic.down();owner.close();helper.clean();}
            // Manual: Android begins to capture it at some moment of the start.
            TunnelEngine manual=TunnelEngine.create(context,Transport.AWG,up->{},everything);
            try{manual.up(profile);firstHandshake("manual",manual);}finally{manual.down();helper.clean();}
        }finally{receipt("awg-handshake");}
    }
    /** Sends from an address that the AWG server does not accept; the phone has to learn it at once, not after a timeout. */
    private void refused(String start,java.net.InetAddress source,String destination)throws Exception{
        for(boolean datagram:new boolean[]{false,true}){
            long started=SystemClock.elapsedRealtime();String answer="none";
            java.net.InetSocketAddress target=new java.net.InetSocketAddress(java.net.InetAddress.getByName(destination),853),own=new java.net.InetSocketAddress(source,0);
            try{
                if(datagram)try(java.net.DatagramSocket socket=new java.net.DatagramSocket(own)){
                    socket.connect(target);socket.setSoTimeout(4000);socket.send(new java.net.DatagramPacket(new byte[]{1},1));socket.receive(new java.net.DatagramPacket(new byte[1],1));
                }else try(java.net.Socket socket=new java.net.Socket()){socket.bind(own);socket.connect(target,4000);}
                answer="connected";
            }catch(java.net.PortUnreachableException|java.net.ConnectException immediate){answer="refused";}
            catch(java.net.SocketTimeoutException silence){answer="silence";}
            long elapsed=SystemClock.elapsedRealtime()-started;
            results.put(new JSONObject().put("scope","AWG refuses what the server would drop").put("start",start).put("source",source==null?"IPv6":"ordinary network").put("udp",datagram).put("answer",answer).put("elapsed_ms",elapsed));
            assertEquals(results.toString(),"refused",answer);assertTrue(results.toString(),elapsed<2000);
        }
    }
    @Test public void awgRefusesOldConnectionsAtOnce()throws Exception{
        org.junit.Assume.assumeTrue("Dedicated fixture", "true".equals(InstrumentationRegistry.getArguments().getString("fc_app_vpn")));
        prepare();AppVpnAndroid everything=new AppVpnAndroid(context,policy(AppVpnPolicy.Mode.ALL));
        android.net.ConnectivityManager manager=context.getSystemService(android.net.ConnectivityManager.class);
        java.net.InetAddress ordinary=manager.getLinkProperties(manager.getActiveNetwork()).getLinkAddresses().stream().map(android.net.LinkAddress::getAddress).filter(address->address instanceof java.net.Inet4Address).findFirst().get();
        String profile=AwgRuntimeTest.profile(Transport.AWG),ipv4=profile.replace(", fd78:92::4/128","");assertNotEquals(profile,ipv4);
        try{
            AutomaticVpnOwner owner=new AutomaticVpnOwner(context,everything);
            AutomaticNormalEngine automatic=new AutomaticNormalEngine(context,owner,Transport.AWG);
            // The profile without an IPv6 address: the phone gets one in Auto, but the server knows nothing about it.
            try{owner.open(()->{});automatic.up(ProfileValidator.validate(ipv4,Transport.AWG));captured("10.78.0.4");refused("auto",ordinary,"1.1.1.1");capturedIpv6("fd79:fc::2","2606:4700:4700::1111");refused("auto",null,"2606:4700:4700::1111");}
            finally{automatic.down();owner.close();helper.clean();}
            TunnelEngine manual=TunnelEngine.create(context,Transport.AWG,up->{},everything);
            try{manual.up(ProfileValidator.validate(profile,Transport.AWG));captured("10.78.0.4");refused("manual",ordinary,"1.1.1.1");}finally{manual.down();helper.clean();}
        }finally{receipt("awg-refusal");}
    }
    /** Android repeats a question once, to the DNS server of the interface that is already gone, and gives up ten seconds after it. */
    private void answered(String start,AutomaticVpnOwner owner,java.util.concurrent.Callable<VpnHealth.CarrierProbe> tunnel)throws Exception{
        // The application asks a phone that is closed already, not one that Android is still closing.
        captured("10.79.0.2");vpnDns(java.util.List.of("10.79.0.1"));SystemClock.sleep(300);
        java.util.concurrent.FutureTask<String> lookup;long asked;int early=0;
        do{
            // Android 8.1 and 9 tell about the DNS server of the VPN before they use it, so the first question may still go past it.
            asked=SystemClock.elapsedRealtime();lookup=new java.util.concurrent.FutureTask<>(()->named("waiting"));
            Thread application=new Thread(lookup,"waiting-application");application.setDaemon(true);application.start();
            SystemClock.sleep(1000);
        }while(lookup.isDone()&&early++==0);
        assertFalse("A blocked phone has no DNS",lookup.isDone());
        VpnHealth.CarrierProbe probe=tunnel.call();VpnHealth health=new VpnHealth(context,probe);
        while(!health.check("10.79.0.2")&&SystemClock.elapsedRealtime()-asked<4000)SystemClock.sleep(20);
        long working=SystemClock.elapsedRealtime();owner.answerWaiting(probe);
        String answer;try{answer=lookup.get(9,java.util.concurrent.TimeUnit.SECONDS);}catch(java.util.concurrent.TimeoutException silence){answer="silence";}
        results.put(new JSONObject().put("scope","DNS question asked before the tunnel").put("start",start).put("answered_past_the_vpn",early).put("tunnel_after_ms",working-asked).put("answer",answer).put("answer_after_tunnel_ms",SystemClock.elapsedRealtime()-working));
        assertTrue(results.toString(),answer.contains("198.19.1.1"));
    }
    private void vpnDns(java.util.List<String> expected)throws Exception{
        android.net.ConnectivityManager manager=context.getSystemService(android.net.ConnectivityManager.class);
        java.util.List<String> servers=null;long until=SystemClock.elapsedRealtime()+5000;
        while(!expected.equals(servers)&&SystemClock.elapsedRealtime()<until){
            for(android.net.Network network:manager.getAllNetworks()){
                android.net.NetworkCapabilities capabilities=manager.getNetworkCapabilities(network);android.net.LinkProperties link=manager.getLinkProperties(network);
                if(capabilities==null||link==null||!capabilities.hasTransport(android.net.NetworkCapabilities.TRANSPORT_VPN))continue;
                servers=new java.util.ArrayList<>();for(java.net.InetAddress server:link.getDnsServers())servers.add(server.getHostAddress());
            }
            if(!expected.equals(servers))SystemClock.sleep(20);
        }
        assertEquals("DNS servers of the VPN",expected,servers);
    }
    private static String named(String start){
        try{return java.util.Arrays.toString(java.net.InetAddress.getAllByName(start+"-"+UUID.randomUUID()+".example.com"));}catch(java.net.UnknownHostException none){return "unknown";}
    }
    /**
     * The first interface names no DNS server: a name of that moment is answered as before the start instead of being lost for
     * five seconds. Android 9 would then never ask the DNS of the VPN, so there the names wait from the beginning.
     */
    private void opening()throws Exception{
        AutomaticVpnOwner owner=new AutomaticVpnOwner(context,new AppVpnAndroid(context,policy(AppVpnPolicy.Mode.ALL)));
        try{
            owner.open(()->{});captured("10.79.0.2");
            if(android.os.Build.VERSION.SDK_INT!=android.os.Build.VERSION_CODES.P){
                vpnDns(java.util.List.of());
                long elapsed;int asked=0; // The ordinary network may lose a question as well, but not three in a row.
                do{
                    long began=SystemClock.elapsedRealtime();String answer=named("opening");elapsed=SystemClock.elapsedRealtime()-began;
                    results.put(new JSONObject().put("scope","DNS question asked in the first interface").put("answer",answer).put("elapsed_ms",elapsed));
                }while(elapsed>=4500&&++asked<3);
                assertTrue(results.toString(),elapsed<4500);
                owner.hold();
            }
            vpnDns(java.util.List.of("10.79.0.1"));
        }finally{owner.close();helper.clean();}
    }
    /** Once a tunnel has followed the first interface, names belong to the DNS behind it, on every version of Android. */
    private void followed(Transport transport,AutomaticVpnOwner owner,AutomaticNormalEngine engine)throws Exception{
        owner.open(()->{});engine.up(profile(transport));
        String answer;int asked=0;long until=SystemClock.elapsedRealtime()+20000;
        do{answer=named("followed");asked++;}while(!answer.contains("198.19.1.1")&&SystemClock.elapsedRealtime()<until);
        results.put(new JSONObject().put("scope","DNS question asked after the start").put("start",transport.id).put("answer",answer).put("asked",asked));
        assertTrue(results.toString(),answer.contains("198.19.1.1"));
    }
    private static String profile(Transport transport)throws Exception{
        return transport==Transport.AWG?ProfileValidator.validate(AwgRuntimeTest.profile(transport),transport):TcpRuntimeTest.profile();
    }
    @Test public void namesAskedBeforeTheTunnelAreAnsweredByIt()throws Exception{
        org.junit.Assume.assumeTrue("Dedicated fixture", "true".equals(InstrumentationRegistry.getArguments().getString("fc_app_vpn")));
        prepare();AppVpnAndroid everything=new AppVpnAndroid(context,policy(AppVpnPolicy.Mode.ALL));
        try{
            opening();
            for(Transport transport:new Transport[]{Transport.AWG,Transport.TCP}){
                AutomaticVpnOwner owner=new AutomaticVpnOwner(context,everything);
                AutomaticNormalEngine engine=new AutomaticNormalEngine(context,owner,transport);
                try{followed(transport,owner,engine);}finally{engine.down();owner.close();helper.clean();}
                try{
                    owner.open(()->{});owner.hold();
                    answered(transport.id,owner,()->{engine.up(profile(transport));return engine::probeDns;});
                }finally{engine.down();owner.close();helper.clean();}
            }
            // The interface of MESH with another carrier behind it: at the start and after a connection that was lost.
            for(boolean lost:new boolean[]{false,true}){
                AutomaticVpnOwner owner=new AutomaticVpnOwner(context,everything);long[] carrier={0};
                try{
                    owner.open(()->{});owner.hold();if(lost){RestrictedTunnelEngine.establishOwnedTun(owner);owner.block();}NativeTcp.load(context);
                    answered(lost?"mesh interface after a loss":"mesh interface",owner,()->{
                        carrier[0]=NativeTcp.start(RestrictedTunnelEngine.establishOwnedTun(owner).getFd(),TcpRuntimeTest.profile(),owner.service());assertTrue(carrier[0]>0);
                        return (query,budget)->NativeTcp.tcpDns(carrier[0],query,budget);
                    });
                }finally{if(carrier[0]>0)assertTrue(NativeTcp.stop(carrier[0]));owner.close();helper.clean();}
            }
        }finally{receipt("waiting-dns");}
    }
    /**
     * The shortest start: the tunnel comes while Android still moves the phone from the first interface to the second. Every
     * interface needs a name of its own then, or Android leaves the last one without rules and the traffic goes past the VPN.
     */
    @Test public void quickReplacementsKeepThePhoneInTheVpn()throws Exception{
        org.junit.Assume.assumeTrue("Dedicated fixture", "true".equals(InstrumentationRegistry.getArguments().getString("fc_app_vpn")));
        prepare();AppVpnAndroid everything=new AppVpnAndroid(context,policy(AppVpnPolicy.Mode.ALL));
        try{
            for(int round=0;round<5;round++){
                AutomaticVpnOwner owner=new AutomaticVpnOwner(context,everything);
                try{
                    long started=SystemClock.elapsedRealtime();
                    owner.open(()->{});owner.hold();
                    owner.replace(owner.service().new Builder().setSession("Tact VPN").setMtu(1280).addAddress("10.79.0.3",32).addAddress("fd79:fc::3",128)
                        .addRoute("0.0.0.0",0).addRoute("::",0).addDnsServer("10.79.0.1").setBlocking(false));
                    long replaced=SystemClock.elapsedRealtime();captured("10.79.0.3");
                    results.put(new JSONObject().put("scope","three interfaces at once").put("established_ms",replaced-started).put("captured_after_ms",SystemClock.elapsedRealtime()-replaced));
                }finally{owner.close();helper.clean();}
            }
        }finally{receipt("replacements");}
    }
    @Test public void independentUidsUseRealBuildersAndTraffic()throws Exception{
        org.junit.Assume.assumeTrue("Dedicated distinct-UID routing fixture", "true".equals(InstrumentationRegistry.getArguments().getString("fc_app_vpn")));
        prepare();AppVpnStore settings=new AppVpnStore(context);AppVpnPolicy previous=settings.read();
        try{
            route(ALPHA,"DIRECT");route(BETA,"DIRECT");
            for(AppVpnPolicy.Mode mode:AppVpnPolicy.Mode.values()){
                settings.save(policy(mode));AppVpnAndroid snapshot=new AppVpnAndroid(context,settings.read());
                for(Transport transport:new Transport[]{Transport.AWG,Transport.TCP}){
                    TunnelEngine engine=TunnelEngine.create(context,transport,up->{},snapshot);
                    try{
                        engine.up(transport==Transport.AWG?ProfileValidator.validate(AwgRuntimeTest.profile(transport),transport):TcpRuntimeTest.profile());
                        SystemClock.sleep(700);pair(mode,transport==Transport.AWG?"VPN_AWG":"VPN_TCP");
                    }finally{engine.down();helper.clean();}
                }
                AutomaticVpnOwner owner=new AutomaticVpnOwner(context,snapshot);long carrier=0;
                try{
                    owner.open(()->{});
                    ParcelFileDescriptor tunnel=RestrictedTunnelEngine.establishOwnedTun(owner);
                    NativeTcp.load(context);carrier=NativeTcp.start(tunnel.getFd(),TcpRuntimeTest.profile(),owner.service());assertTrue(carrier>0);
                    SystemClock.sleep(700);pair(mode,"VPN_TCP");
                    results.put(new JSONObject().put("scope","MESH production owned-TUN attachment; REALITY substitute carrier, not MESH wire qualification").put("mode",mode.name()));
                    owner.block();assertTrue(NativeTcp.stop(carrier));carrier=0;
                    JSONObject denied=probe(ALPHA);assertFalse(denied.has("ipv4"));assertFalse(denied.has("ipv6"));
                    if(mode!=AppVpnPolicy.Mode.ALL)route(BETA,"DIRECT");
                    settings.save(new AppVpnPolicy(AppVpnPolicy.Mode.EXCLUDE,Set.of(ALPHA),Set.of(ALPHA)));
                    assertEquals(mode,snapshot.policy.mode);
                    tunnel=RestrictedTunnelEngine.establishOwnedTun(owner);
                    carrier=NativeTcp.start(tunnel.getFd(),TcpRuntimeTest.profile(),owner.service());assertTrue(carrier>0);
                    SystemClock.sleep(700);pair(mode,"VPN_TCP");
                }finally{if(carrier>0)assertTrue(NativeTcp.stop(carrier));owner.close();helper.clean();}
                AutomaticVpnOwner next=new AutomaticVpnOwner(context,new AppVpnAndroid(context,settings.read()));
                AutomaticNormalEngine engine=new AutomaticNormalEngine(context,next,Transport.TCP);
                try{next.open(()->{});engine.up(TcpRuntimeTest.profile());SystemClock.sleep(700);route(ALPHA,"DIRECT");route(BETA,"VPN_TCP");}
                finally{engine.down();next.close();helper.clean();}
            }
        }finally{settings.save(previous);receipt("routing");}
    }
    @Test public void automaticHandoffKeepsCapturedPolicy()throws Exception{
        org.junit.Assume.assumeTrue("Dedicated distinct-UID routing fixture", "true".equals(InstrumentationRegistry.getArguments().getString("fc_app_vpn")));
        prepare();AppVpnStore settings=new AppVpnStore(context);AppVpnPolicy previous=settings.read();
        ProfileStore awg=new ProfileStore(context,Transport.AWG),tcp=new ProfileStore(context,Transport.TCP);
        String previousAwg=awg.exists()?awg.load():null,previousTcp=tcp.exists()?tcp.load():null;
        var diagnostic=context.getSharedPreferences("orchestrator-diagnostic",Context.MODE_PRIVATE);
        try{
            awg.save(ProfileValidator.validate(AwgRuntimeTest.profile(Transport.AWG),Transport.AWG));tcp.save(TcpRuntimeTest.profile());
            for(AppVpnPolicy.Mode mode:AppVpnPolicy.Mode.values()){
                assertTrue(context.getSharedPreferences("connectivity",Context.MODE_PRIVATE).edit().remove("normal_hint").commit());
                settings.save(policy(mode));AppVpnAndroid snapshot=new AppVpnAndroid(context,settings.read());
                AutomaticConnection automatic=new AutomaticConnection(context,null,false,event->{},snapshot);
                try{
                    // Auto gives the turn of a mode that is silent for half a second to TCP, whose server answers here at once.
                    // A slow emulator needs longer for the handshake of AWG, so TCP is denied until AWG has to be lost.
                    assertTrue(diagnostic.edit().putBoolean("deny_tcp",true).commit());
                    automatic.up("awg");assertTrue("Auto must connect",automatic.connected());pair(mode,"VPN_AWG");
                    settings.save(new AppVpnPolicy(AppVpnPolicy.Mode.INCLUDE,Set.of(BETA),Set.of(ALPHA)));
                    assertTrue(diagnostic.edit().remove("deny_tcp").putBoolean("fail_active",true).putBoolean("deny_awg",true).commit());
                    automatic.poll();assertTrue("Auto handoff must connect",automatic.connected());pair(mode,"VPN_TCP");
                }finally{automatic.down();diagnostic.edit().clear().commit();helper.clean();}
            }
        }finally{
            if(previousAwg==null)awg.clear();else awg.save(previousAwg);
            if(previousTcp==null)tcp.clear();else tcp.save(previousTcp);
            settings.save(previous);diagnostic.edit().clear().commit();receipt("automatic");
        }
    }
    @Test public void storageAndInvalidSelectionDoNotBecomeAll()throws Exception{
        org.junit.Assume.assumeTrue("Dedicated distinct-UID routing fixture", "true".equals(InstrumentationRegistry.getArguments().getString("fc_app_vpn")));
        prepare();AppVpnStore settings=new AppVpnStore(context);AppVpnPolicy previous=settings.read();
        try{
            AppVpnPolicy captured=policy(AppVpnPolicy.Mode.INCLUDE);settings.save(captured);
            assertEquals(captured,new AppVpnStore(context).read());
            String serialized=AppVpnStore.encode(captured);settings.save(policy(AppVpnPolicy.Mode.EXCLUDE));
            assertEquals(captured,AppVpnStore.decode(serialized));assertNotEquals(captured,settings.read());
            assertThrows(IllegalArgumentException.class,()->new AppVpnAndroid(context,new AppVpnPolicy(AppVpnPolicy.Mode.INCLUDE,Set.of(),Set.of())));
            assertThrows(IllegalArgumentException.class,()->new AppVpnAndroid(context,new AppVpnPolicy(AppVpnPolicy.Mode.INCLUDE,Set.of("not.installed.fixture"),Set.of())));
            assertThrows(IllegalArgumentException.class,()->AppVpnStore.decode("{}"));
            assertThrows(IllegalArgumentException.class,()->AppVpnStore.decode("{\"schema\":\"1\",\"mode\":\"ALL\",\"included\":[],\"excluded\":[]}"));
            assertTrue(context.getSharedPreferences("app-vpn",Context.MODE_PRIVATE).edit().putBoolean("policy",true).commit());
            assertThrows(IllegalArgumentException.class,settings::read);
            assertEquals(AppVpnPolicy.all(),AppVpnStore.decode(null));
            String query=android.util.Base64.encodeToString(VpnHealth.query(7,"bounded"),android.util.Base64.NO_WRAP);
            NativeRestricted.load();assertNull(NativeRestricted.dns(-1,query,25));
            NativeTcp.load(context);assertNull(NativeTcp.tcpDns(-1,query,25));
            assertNull(NativeRestricted.dns(-1,query,25));
        }finally{settings.save(previous);}
    }
    @Test public void removedLastPackageCannotEstablishAll()throws Exception{
        org.junit.Assume.assumeTrue("Dedicated distinct-UID routing fixture", "true".equals(InstrumentationRegistry.getArguments().getString("fc_app_vpn")));
        prepare();AppVpnPolicy policy=policy(AppVpnPolicy.Mode.INCLUDE);
        AppVpnAndroid captured=new AppVpnAndroid(context,policy);
        assertTrue(shell("ls /data/local/tmp/fc-app-probe-alpha.apk").contains("fc-app-probe-alpha.apk"));
        try{
            shell("am force-stop "+ALPHA);SystemClock.sleep(300);
            assertTrue(shell("pm uninstall "+ALPHA).contains("Success"));
            assertThrows(android.content.pm.PackageManager.NameNotFoundException.class,captured::validate);
            assertThrows(IllegalArgumentException.class,()->new AppVpnAndroid(context,policy));
            AutomaticVpnOwner owner=new AutomaticVpnOwner(context,captured);
            try{assertThrows(android.content.pm.PackageManager.NameNotFoundException.class,()->owner.open(()->{}));route(BETA,"DIRECT");}
            finally{owner.close();helper.clean();}
        }finally{assertTrue(shell("pm install /data/local/tmp/fc-app-probe-alpha.apk").contains("Success"));}
        AppVpnAndroid reinstalled=new AppVpnAndroid(context,policy);
        AutomaticVpnOwner owner=new AutomaticVpnOwner(context,reinstalled);AutomaticNormalEngine engine=new AutomaticNormalEngine(context,owner,Transport.TCP);
        try{owner.open(()->{});engine.up(TcpRuntimeTest.profile());SystemClock.sleep(700);pair(AppVpnPolicy.Mode.INCLUDE,"VPN_TCP");}
        finally{engine.down();owner.close();helper.clean();receipt("package-removal");}
    }
    @Test public void serviceConnectPendingAndResumeUseDifferentSnapshots()throws Exception{
        org.junit.Assume.assumeTrue("Dedicated distinct-UID routing fixture", "true".equals(InstrumentationRegistry.getArguments().getString("fc_app_vpn")));
        prepare();AppVpnStore settings=new AppVpnStore(context);AppVpnPolicy previous=settings.read();
        ProfileStore profile=new ProfileStore(context,Transport.TCP);String previousProfile=profile.exists()?profile.load():null;
        AppVpnPolicy initial=policy(AppVpnPolicy.Mode.INCLUDE);
        Intent connect=new Intent(context,ConnectionService.class).setAction("connect").putExtra("transport","tcp");
        Intent disconnect=new Intent(context,ConnectionService.class).setAction("disconnect");
        try{
            profile.save(TcpRuntimeTest.profile());settings.save(initial);
            context.startForegroundService(connect);helper.waitState("on");pair(AppVpnPolicy.Mode.INCLUDE,"VPN_TCP");
            assertEquals(initial,ConnectionService.activeApplications);
            assertTrue(context.getSharedPreferences("app-vpn",Context.MODE_PRIVATE).edit().putBoolean("policy",true).commit());
            try(androidx.test.core.app.ActivityScenario<AppVpnActivity> invalidScreen=androidx.test.core.app.ActivityScenario.launch(AppVpnActivity.class)){
                InstrumentationRegistry.getInstrumentation().waitForIdleSync();
                assertEquals("on",ConnectionService.status);assertEquals(initial,ConnectionService.activeApplications);
                pair(AppVpnPolicy.Mode.INCLUDE,"VPN_TCP");
            }
            settings.save(new AppVpnPolicy(AppVpnPolicy.Mode.INCLUDE,Set.of(),Set.of(ALPHA)));
            pair(AppVpnPolicy.Mode.INCLUDE,"VPN_TCP");assertEquals(initial,ConnectionService.activeApplications);
            String retained=context.getSharedPreferences("connection-request",0).getString("app-policy",null);
            assertEquals(initial,AppVpnStore.decode(retained));
            context.startService(disconnect);helper.waitState("off");helper.clean();
            context.startForegroundService(new Intent(connect).putExtra("resume-app-policy",true));
            helper.waitState("on");pair(AppVpnPolicy.Mode.INCLUDE,"VPN_TCP");assertEquals(initial,ConnectionService.activeApplications);
            context.startService(disconnect);helper.waitState("off");helper.clean();
            settings.save(new AppVpnPolicy(AppVpnPolicy.Mode.EXCLUDE,Set.of(ALPHA),Set.of(ALPHA)));
            context.startForegroundService(connect);helper.waitState("on");route(ALPHA,"DIRECT");route(BETA,"VPN_TCP");
            assertEquals(AppVpnPolicy.Mode.EXCLUDE,ConnectionService.activeApplications.mode);
        }finally{
            context.startService(disconnect);helper.waitState("off");helper.clean();settings.save(previous);
            if(previousProfile==null)profile.clear();else profile.save(previousProfile);receipt("service");
        }
    }
    @Test public void screenSavesRealRoutingAndPendingSelection()throws Exception{
        org.junit.Assume.assumeTrue("Dedicated distinct-UID routing fixture", "true".equals(InstrumentationRegistry.getArguments().getString("fc_app_vpn")));
        prepare();AppVpnStore settings=new AppVpnStore(context);AppVpnPolicy previous=settings.read();settings.save(AppVpnPolicy.all());
        String language=AppLanguage.selected(context);String requested=InstrumentationRegistry.getArguments().getString("app_vpn_language");
        if(requested!=null)AppLanguage.select(context,requested);
        try(androidx.test.core.app.ActivityScenario<AppVpnActivity> screen=androidx.test.core.app.ActivityScenario.launch(AppVpnActivity.class)){
            screen.onActivity(activity->{
                android.view.View root=activity.getWindow().getDecorView();assertEquals("The whole phone uses the VPN, so there is nothing to choose",1,((android.widget.ListView)root.findViewWithTag("app_vpn_list")).getCount());
                assertFalse(root.findViewWithTag("app_vpn_search").isShown());
            });
            assertTrue("Installed package inventory",inventory(screen)>1);
            screen.onActivity(activity->((android.widget.EditText)activity.getWindow().getDecorView().findViewWithTag("app_vpn_search")).setText(ALPHA));
            InstrumentationRegistry.getInstrumentation().waitForIdleSync();
            scroll(screen,1);
            screen.onActivity(activity->{
                android.widget.ListView list=activity.getWindow().getDecorView().findViewWithTag("app_vpn_list");assertEquals(2,list.getCount());
                list.getChildAt(1-list.getFirstVisiblePosition()).performClick();
            });
            captureScreen(screen,"choosing",true);assertEquals("Nothing changes before it is saved",AppVpnPolicy.Mode.ALL,settings.read().mode);
            screen.onActivity(activity->activity.getWindow().getDecorView().findViewWithTag("app_vpn_save").performClick());
            captureScreen(screen,"selected",false);
            assertEquals(Set.of(ALPHA),settings.read().selected());assertEquals(AppVpnPolicy.Mode.INCLUDE,settings.read().mode);
            AppVpnAndroid snapshot=new AppVpnAndroid(context,settings.read());ConnectionService.activeApplications=snapshot.policy;
            AutomaticVpnOwner owner=new AutomaticVpnOwner(context,snapshot);AutomaticNormalEngine engine=new AutomaticNormalEngine(context,owner,Transport.TCP);
            try{
                owner.open(()->{});engine.up(TcpRuntimeTest.profile());SystemClock.sleep(700);pair(AppVpnPolicy.Mode.INCLUDE,"VPN_TCP");
                scroll(screen,0);
                screen.onActivity(activity->choose(activity,AppVpnPolicy.Mode.EXCLUDE));
                InstrumentationRegistry.getInstrumentation().waitForIdleSync();
                scroll(screen,1);
                screen.onActivity(activity->{
                    android.widget.ListView list=activity.getWindow().getDecorView().findViewWithTag("app_vpn_list");list.getChildAt(1-list.getFirstVisiblePosition()).performClick();
                    activity.getWindow().getDecorView().findViewWithTag("app_vpn_save").performClick();
                });
                scroll(screen,0);
                screen.onActivity(activity->{
                    assertTrue(((android.widget.TextView)activity.getWindow().getDecorView().findViewWithTag("app_vpn_summary")).getText().toString().contains(activity.getString(R.string.app_vpn_pending)));
                });
                captureScreen(screen,"pending",false);
                pair(AppVpnPolicy.Mode.INCLUDE,"VPN_TCP");assertEquals(Set.of(ALPHA),settings.read().excluded);
            }finally{engine.down();owner.close();ConnectionService.activeApplications=null;helper.clean();}
        }finally{settings.save(previous);AppLanguage.select(context,language);ConnectionService.activeApplications=null;receipt("screen");}
    }
    /** Taps the row of a mode, as a person does. The rows stand at the top of the list, so it must not be scrolled. */
    static void choose(AppVpnActivity activity,AppVpnPolicy.Mode mode){
        android.view.View row=activity.getWindow().getDecorView().findViewWithTag("app_vpn_mode_"+mode.ordinal());assertNotNull("The row of "+mode,row);assertTrue(row.performClick());
    }
    /** Opens the list of the applications, which is there only while some of them are chosen, and waits for it. Returns the number of its rows; the first one is the top of the page. */
    private int inventory(androidx.test.core.app.ActivityScenario<AppVpnActivity> screen){
        java.util.concurrent.atomic.AtomicInteger count=new java.util.concurrent.atomic.AtomicInteger();long deadline=SystemClock.elapsedRealtime()+10000;
        screen.onActivity(activity->choose(activity,AppVpnPolicy.Mode.INCLUDE));
        while(count.get()<=1&&SystemClock.elapsedRealtime()<deadline){screen.onActivity(activity->count.set(((android.widget.ListView)activity.getWindow().getDecorView().findViewWithTag("app_vpn_list")).getCount()));SystemClock.sleep(100);}
        return count.get();
    }
    private void scroll(androidx.test.core.app.ActivityScenario<AppVpnActivity> screen,int position){
        screen.onActivity(activity->{android.widget.ListView list=activity.getWindow().getDecorView().findViewWithTag("app_vpn_list");list.setSelection(position);});
        InstrumentationRegistry.getInstrumentation().waitForIdleSync();SystemClock.sleep(200);
    }
    @Test public void catalogMatchesCurrentProfileLaunchersNotSystemFlag()throws Exception{
        org.junit.Assume.assumeTrue("Dedicated fixture", "true".equals(InstrumentationRegistry.getArguments().getString("fc_app_vpn")));
        prepare();android.content.pm.PackageManager manager=context.getPackageManager();
        assertTrue(java.util.Arrays.asList(manager.getPackageInfo(context.getPackageName(),android.content.pm.PackageManager.GET_PERMISSIONS).requestedPermissions).contains("android.permission.QUERY_ALL_PACKAGES"));
        if(android.os.Build.VERSION.SDK_INT>=30)assertEquals(android.content.pm.PackageManager.PERMISSION_GRANTED,manager.checkPermission("android.permission.QUERY_ALL_PACKAGES",context.getPackageName()));
        java.util.List<AppVpnCatalog.Entry> catalog=AppVpnCatalog.read(manager,Set.of("not.available.saved.package"));
        java.util.Set<String> actual=new java.util.HashSet<>(),expected=new java.util.HashSet<>();int preinstalled=0,components=0;
        for(android.content.pm.ResolveInfo entry:manager.queryIntentActivities(new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER),0))
            if(entry.activityInfo!=null&&entry.activityInfo.enabled)expected.add(entry.activityInfo.packageName);
        for(AppVpnCatalog.Entry entry:catalog){
            if(entry.visible(false,false,Set.of(),"")){assertTrue(actual.add(entry.name));if(entry.system())preinstalled++;}
            if(!entry.launcher&&entry.info!=null){components++;assertFalse(entry.visible(false,false,Set.of(),""));assertTrue(entry.visible(true,false,Set.of(),""));assertTrue(entry.visible(false,true,Set.of(entry.name),""));}
            assertTrue(entry.visible(true,false,Set.of(),entry.name));
        }
        assertEquals(expected,actual);assertTrue("Real preinstalled launcher apps",preinstalled>0);assertTrue("Real non-launcher components",components>0);
        AppVpnStore settings=new AppVpnStore(context);AppVpnPolicy previous=settings.read();settings.save(AppVpnPolicy.all());
        try{
            String preinstalledName=catalog.stream().filter(entry->entry.launcher&&entry.system()).findFirst().get().name;
            try(androidx.test.core.app.ActivityScenario<AppVpnActivity> screen=androidx.test.core.app.ActivityScenario.launch(AppVpnActivity.class)){
                assertEquals(expected.size()+1,inventory(screen));
                screen.onActivity(activity->{
                    assertFalse("The parts of Android stay out until they are asked for",((android.widget.CheckBox)activity.getWindow().getDecorView().findViewWithTag("app_vpn_categories")).isChecked());
                    ((android.widget.EditText)activity.getWindow().getDecorView().findViewWithTag("app_vpn_search")).setText(preinstalledName);
                });InstrumentationRegistry.getInstrumentation().waitForIdleSync();
                screen.onActivity(activity->assertEquals(2,((android.widget.ListView)activity.getWindow().getDecorView().findViewWithTag("app_vpn_list")).getCount()));
            }
            String shared=catalog.stream().filter(entry->entry.launcher&&entry.info!=null&&entry.info.enabled)
                .filter(entry->{String[] names=manager.getPackagesForUid(entry.info.uid);return names!=null&&names.length>1;}).map(entry->entry.name).findFirst().orElse(null);
            if(shared!=null){saveFromScreen(AppVpnPolicy.Mode.INCLUDE,shared);assertEquals(Set.of(shared),settings.read().selected());new AppVpnAndroid(context,settings.read());}
        }finally{settings.save(previous);}
        assertTrue(actual.contains(ALPHA));assertEquals(1,catalog.stream().filter(entry->entry.name.equals(ALPHA)).count());
        AppVpnCatalog.Entry unavailable=catalog.stream().filter(entry->entry.name.equals("not.available.saved.package")).findFirst().get();
        assertEquals(AppVpnCatalog.Availability.UNAVAILABLE,unavailable.availability);assertTrue(unavailable.visible(false,true,Set.of(unavailable.name),""));
        android.content.pm.ApplicationInfo updated=new android.content.pm.ApplicationInfo();updated.flags=android.content.pm.ApplicationInfo.FLAG_UPDATED_SYSTEM_APP;updated.enabled=true;
        AppVpnCatalog.Entry updatedEntry=new AppVpnCatalog.Entry("fixture.updated","Updated system app",updated,true);
        assertTrue(updatedEntry.system());assertTrue(updatedEntry.visible(false,false,Set.of(),"updated system"));
        try{
            shell("pm disable-user --user 0 "+ALPHA);
            AppVpnCatalog.Entry disabled=AppVpnCatalog.read(manager,Set.of(ALPHA)).stream().filter(entry->entry.name.equals(ALPHA)).findFirst().get();
            assertEquals(AppVpnCatalog.Availability.DISABLED,disabled.availability);assertTrue(disabled.visible(false,true,Set.of(ALPHA),""));
            assertThrows(IllegalArgumentException.class,()->new AppVpnAndroid(context,policy(AppVpnPolicy.Mode.INCLUDE)));
        }finally{shell("pm enable "+ALPHA);}
        results.put(new JSONObject().put("api",android.os.Build.VERSION.SDK_INT).put("launcher_count",actual.size()).put("preinstalled",preinstalled).put("components",components).put("launcher_set_equal",true));receipt("catalog");
    }
    private void saveFromScreen(AppVpnPolicy.Mode mode,String packageName)throws Exception{
        try(androidx.test.core.app.ActivityScenario<AppVpnActivity> screen=androidx.test.core.app.ActivityScenario.launch(AppVpnActivity.class)){
            assertTrue(inventory(screen)>1);screen.onActivity(activity->{
                choose(activity,mode);
                ((android.widget.EditText)activity.getWindow().getDecorView().findViewWithTag("app_vpn_search")).setText(packageName==null?"":packageName);
            });InstrumentationRegistry.getInstrumentation().waitForIdleSync();
            if(packageName!=null){scroll(screen,1);screen.onActivity(activity->{
                android.widget.ListView list=activity.getWindow().getDecorView().findViewWithTag("app_vpn_list");assertEquals(2,list.getCount());list.getChildAt(1-list.getFirstVisiblePosition()).performClick();
            });}
            screen.onActivity(activity->{
                activity.getWindow().getDecorView().findViewWithTag("app_vpn_save").performClick();
                if(ConnectionService.activeApplications!=null&&!ConnectionService.activeApplications.equals(new AppVpnStore(activity).read()))
                    assertTrue(((android.widget.TextView)activity.getWindow().getDecorView().findViewWithTag("app_vpn_summary")).getText().toString().contains(activity.getString(R.string.app_vpn_pending)));
            });
        }
    }
    private void connectFromScreen()throws Exception{
        try(androidx.test.core.app.ActivityScenario<MainActivity> screen=androidx.test.core.app.ActivityScenario.launch(MainActivity.class)){
            screen.onActivity(activity->{
                try{java.lang.reflect.Field button=MainActivity.class.getDeclaredField("toggle");button.setAccessible(true);assertTrue(((android.view.View)button.get(activity)).performClick());}
                catch(ReflectiveOperationException failure){throw new AssertionError(failure);}
            });
            InstrumentationRegistry.getInstrumentation().waitForIdleSync();SystemClock.sleep(300);
        }
    }
    @Test public void rejectedIncludeRecoversThroughScreenServiceAndTraffic()throws Exception{
        org.junit.Assume.assumeTrue("Dedicated fixture", "true".equals(InstrumentationRegistry.getArguments().getString("fc_app_vpn")));
        prepare();AppVpnStore settings=new AppVpnStore(context);AppVpnPolicy previous=settings.read();
        ProfileStore profile=new ProfileStore(context,Transport.TCP);String priorProfile=profile.exists()?profile.load():null;
        android.content.SharedPreferences preferences=context.getSharedPreferences(MainActivity.class.getName(),0);String priorTransport=preferences.getString("transport","wg");boolean priorAuto=preferences.getBoolean("auto",true);
        Intent disconnect=new Intent(context,ConnectionService.class).setAction("disconnect");
        try{
            assertTrue(preferences.edit().putString("transport","tcp").putBoolean("auto",false).commit());profile.save(TcpRuntimeTest.profile());settings.save(AppVpnPolicy.all());
            saveFromScreen(AppVpnPolicy.Mode.INCLUDE,null);assertTrue(settings.read().selected().isEmpty());
            connectFromScreen();helper.waitState("off");assertTrue(ConnectionService.failed);assertEquals(R.string.app_vpn_invalid,ConnectionService.failureMessage);
            ControlOperations.APP.requireIdle();assertNull(ConnectionService.activeApplications);
            saveFromScreen(AppVpnPolicy.Mode.ALL,null);context.startService(disconnect);helper.waitState("off");SystemClock.sleep(500);
            connectFromScreen();helper.waitState("on");pair(AppVpnPolicy.Mode.ALL,"VPN_TCP");
            saveFromScreen(AppVpnPolicy.Mode.INCLUDE,ALPHA);assertEquals(AppVpnPolicy.Mode.ALL,ConnectionService.activeApplications.mode);pair(AppVpnPolicy.Mode.ALL,"VPN_TCP");
            context.startService(disconnect);helper.waitState("off");SystemClock.sleep(500);
            connectFromScreen();helper.waitState("on");pair(AppVpnPolicy.Mode.INCLUDE,"VPN_TCP");
            saveFromScreen(AppVpnPolicy.Mode.EXCLUDE,BETA);assertEquals(AppVpnPolicy.Mode.INCLUDE,ConnectionService.activeApplications.mode);pair(AppVpnPolicy.Mode.INCLUDE,"VPN_TCP");
            context.startService(disconnect);helper.waitState("off");context.startService(disconnect);helper.waitState("off");SystemClock.sleep(500);
            connectFromScreen();helper.waitState("on");assertEquals(AppVpnPolicy.Mode.EXCLUDE,ConnectionService.activeApplications.mode);pair(AppVpnPolicy.Mode.EXCLUDE,"VPN_TCP");
        }finally{
            context.startService(disconnect);helper.waitState("off");helper.clean();settings.save(previous);
            preferences.edit().putString("transport",priorTransport).putBoolean("auto",priorAuto).commit();
            if(priorProfile==null)profile.clear();else profile.save(priorProfile);receipt("ui-recovery");
        }
    }
    private void captureScreen(androidx.test.core.app.ActivityScenario<AppVpnActivity> screen,String name,boolean unsaved){
        scroll(screen,0);screen.onActivity(activity->render(activity,name+"-controls",unsaved));
        scroll(screen,1);screen.onActivity(activity->render(activity,name,unsaved));
    }
    /** unsaved: the button that saves is on the screen exactly as long as it has something to save. */
    private void render(AppVpnActivity activity,String name,boolean unsaved){
        assertTrue((activity.getWindow().getAttributes().flags&android.view.WindowManager.LayoutParams.FLAG_SECURE)!=0);
        android.view.View root=activity.findViewById(android.R.id.content);
        assertTrue(root.getWidth()>0&&root.getHeight()>0);
        android.widget.ListView list=root.findViewWithTag("app_vpn_list");assertTrue("App list remains reachable",list.getHeight()>80*activity.getResources().getDisplayMetrics().density);
        assertEquals("Only a change can be saved",unsaved,root.findViewWithTag("app_vpn_save").isShown());
        for(String tag:unsaved?new String[]{"app_vpn_save","app_vpn_back"}:new String[]{"app_vpn_back"}){
            android.view.View button=root.findViewWithTag(tag);android.graphics.Rect bounds=new android.graphics.Rect();
            assertTrue("Action remains visible",button.getGlobalVisibleRect(bounds));assertEquals(button.getHeight(),bounds.height());
        }
        android.graphics.Bitmap image=android.graphics.Bitmap.createBitmap(root.getWidth(),root.getHeight(),android.graphics.Bitmap.Config.ARGB_8888);
        root.draw(new android.graphics.Canvas(image));
        try(var output=new java.io.FileOutputStream(new java.io.File(activity.getExternalFilesDir("app-vpn-visual"),name+".png"))){assertTrue(image.compress(android.graphics.Bitmap.CompressFormat.PNG,100,output));}
        catch(Exception failure){throw new AssertionError("VISUAL_RECEIPT",failure);}finally{image.recycle();}
    }
}
