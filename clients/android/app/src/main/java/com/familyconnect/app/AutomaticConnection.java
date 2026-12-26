package com.familyconnect.app;

import android.content.Context;
import android.os.SystemClock;
import android.util.AtomicFile;
import java.io.File;
import java.io.FileOutputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.function.Consumer;
import org.json.JSONArray;
import org.json.JSONObject;

final class AutomaticConnection implements TunnelEngine,ConnectivityOrchestrator.Host {
    private final Context context;
    private final String country;
    private final Consumer<ConnectivityOrchestrator.Event> changed;
    private final AutomaticVpnOwner owner;
    private final ConnectivityOrchestrator orchestrator=new ConnectivityOrchestrator(this);
    private final Map<Transport,String> profiles=new LinkedHashMap<>();
    private volatile TunnelEngine candidate;
    private volatile VpnHealth health;
    private volatile FriendsAccessAndroid access;
    private volatile ConnectivityOrchestrator.Failure interrupted;
    private int unhealthy;
    private RestrictedHealthPolicy restrictedHealth=new RestrictedHealthPolicy();
    private MeshServers mesh;
    private String gateway;
    private long nextHealth;
    private boolean ownerOpen;
    private boolean starting;
    private boolean transferWarning;
    private final boolean debug;
    private final boolean restrictedOnly;
    private final boolean applicationUsesVpn;
    private String diagnosticAttempt="";
    private long candidateStarted;
    private boolean candidateFailureRecorded;
    private Boolean restrictedDns;
    private final TcpBeside beside=new TcpBeside();
    private final ReturnTimes returnTimes=new ReturnTimes();
    private RestrictedHealthPolicy.Sample traffic;
    /** While MESH is only being opened, an answer of TCP ends that. Later the return has a time of its own. */
    private volatile boolean meshOpening;
    private Knock knock;
    /**
     * A MESH session begins with a question to the first of these services or, if the phone knows a meeting where its server
     * waits, to the second one. That either of them answers shows that the network itself is alive.
     */
    static final String MESH_SERVICE="cloud-api.yandex.ru",MEETING_SERVICE="gw.mts-link.ru";
    private List<Knock> serviceKnocks=List.of();
    /** A changed network was no good for AWG and TCP earlier, so the first silence is enough now. */
    private boolean doubtful;
    private volatile ConnectionAttempts.Actor diagnosticActor=ConnectionAttempts.Actor.UNKNOWN;
    void stopActor(ConnectionAttempts.Actor actor){if(actor!=ConnectionAttempts.Actor.UNKNOWN)diagnosticActor=actor;}
    AutomaticConnection observed(String attempt){diagnosticAttempt=attempt;return this;}
    AutomaticConnection(Context context,String country,Consumer<ConnectivityOrchestrator.Event> changed) {
        this(context,country,false,changed);
    }
    AutomaticConnection(Context context,String country,boolean restrictedOnly,Consumer<ConnectivityOrchestrator.Event> changed) {
        this(context,country,restrictedOnly,changed,new AppVpnAndroid(context,AppVpnPolicy.all()));
    }
    AutomaticConnection(Context context,String country,boolean restrictedOnly,Consumer<ConnectivityOrchestrator.Event> changed,AppVpnAndroid applications) {
        this.restrictedOnly=restrictedOnly;
        applicationUsesVpn=applications.routesOwnUid();
        this.context=context;this.country=country;this.changed=changed;owner=new AutomaticVpnOwner(context,applications);
        gateway=country;
        debug=(context.getApplicationInfo().flags&android.content.pm.ApplicationInfo.FLAG_DEBUGGABLE)!=0;
    }
    public void up(String preferred) {
        String hint=context.getSharedPreferences("connectivity",Context.MODE_PRIVATE).getString("normal_hint",null);
        orchestrator.connect(new ArrayList<>(),preferred,hint);
    }
    public long now() { return SystemClock.elapsedRealtime(); }
    public long jitter(long maximum) { return java.util.concurrent.ThreadLocalRandom.current().nextLong(maximum+1); }
    public boolean networkAvailable() {
        android.net.ConnectivityManager manager=context.getSystemService(android.net.ConnectivityManager.class);
        for(android.net.Network network:manager.getAllNetworks()) {
            android.net.NetworkCapabilities capabilities=manager.getNetworkCapabilities(network);
            if(capabilities!=null&&capabilities.hasCapability(android.net.NetworkCapabilities.NET_CAPABILITY_INTERNET)
                &&capabilities.hasCapability(android.net.NetworkCapabilities.NET_CAPABILITY_NOT_VPN))return true;
        }
        return false;
    }
    public void pause(long millis) throws InterruptedException { Thread.sleep(millis); }
    private android.content.SharedPreferences hints() { return context.getSharedPreferences("connectivity",Context.MODE_PRIVATE); }
    private MeshNetworks meshNetworks() { return MeshNetworks.decode(hints().getString("mesh_networks",null)); }
    public String network() {
        try { return restrictedOnly?null:PhoneNetwork.name(context); }
        catch(RuntimeException unavailable) { return null; } // A phone that does not tell it keeps the usual order.
    }
    public boolean onlyRestricted(String network) { return meshNetworks().holds(network,System.currentTimeMillis()); }
    public void onlyRestricted(String network,boolean only) {
        MeshNetworks known=meshNetworks();
        if(only)known.add(network,System.currentTimeMillis(),orchestrator.stalledRecently(Transport.TCP.id));
        else if(!known.remove(network))return;
        hints().edit().putString("mesh_networks",known.encode()).apply();
    }
    public List<String> configure(List<String> ignored,long deadline) throws Exception {
        orchestrator.check(deadline);starting=false;
        owner.open(()->{diagnosticActor=ConnectionAttempts.Actor.SYSTEM;interrupt(ConnectivityOrchestrator.Failure.AUTH);});ownerOpen=true;
        orchestrator.check(deadline);
        if(restrictedOnly)return List.of();
        if(country!=null) {
            access=new FriendsAccessAndroid(context,deadline).observed(diagnosticAttempt,"auto");
            try { profiles.putAll(access.sessionProfiles(country,()->interrupt(ConnectivityOrchestrator.Failure.AUTH),owner::hold)); }
            catch(FriendsAccessAndroid.Denied denied) { throw new ConnectivityOrchestrator.Rejected(ConnectivityOrchestrator.Failure.AUTH); }
        } else {
            for(Transport type:Transport.values()) {
                ProfileStore store=new ProfileStore(context,type);
                if(store.exists())profiles.put(type,ProfileValidator.validate(store.load(),type));
            }
        }
        List<String> configured=new ArrayList<>();for(Transport type:profiles.keySet())configured.add(type.id);
        starting=!configured.isEmpty();
        return configured;
    }
    public void open(String id,long deadline) throws Exception {
        orchestrator.check(deadline);ConnectionService.activeTransport=id;
        if(ConnectivityOrchestrator.RESTRICTED.equals(id)) {
            if(!GatewayPicker.meshSupported(country))throw new ConnectivityOrchestrator.Rejected(ConnectivityOrchestrator.Failure.TRANSPORT_UNAVAILABLE);
            owner.hold();openMesh(deadline);ConnectionService.vpnSource="10.79.0.2";restrictedDns=null;
        } else {
            uses(country);beside.end();
            if(debug&&context.getSharedPreferences("orchestrator-diagnostic",Context.MODE_PRIVATE).getBoolean("deny_"+id,false))
                throw new ConnectivityOrchestrator.Rejected(ConnectivityOrchestrator.Failure.TRANSPORT_UNAVAILABLE);
            Transport transport=Transport.parse(id);
            if(knock==null||!knock.recent())knock=knock();
            final Knock knocked=knock;
            AutomaticNormalEngine normal=new AutomaticNormalEngine(context,owner,transport);
            candidate=normal;normal.up(profiles.get(transport));ConnectionService.vpnSource=normal.source;
            engineReady(id);
            health=new VpnHealth(context,applicationUsesVpn?null:normal::probeDns);
            final long readinessStarted=now();
            Diagnostics.attempt(context,diagnosticAttempt,ConnectionAttempts.Stage.HANDSHAKE,id,ConnectionAttempts.Result.STARTED,ConnectionAttempts.Code.NONE,ConnectionAttempts.Source.NONE,0,0);
            try{NormalReadiness.await(new NormalReadiness.Probe(){
                public long now(){return AutomaticConnection.this.now();}
                public boolean cancelled(){return interrupted!=null;}
                public boolean dns(long until){boolean good=health.check(normal.source,until);Diagnostics.dns(context,good);return good;}
                public boolean handshake(){return normal.handshakeConfirmed();}
                public boolean handshakeNeedsDns(){return transport==Transport.TCP;}
                public long patience(){return knocked==null?Long.MAX_VALUE:knocked.patience(transport==Transport.TCP);}
                public long silent()throws java.io.IOException{
                    // TCP gives no sign of life before its first answer. Where its server has taken the empty connection, or
                    // nobody can tell, it is not silent, and no other mode is asked beside it.
                    if(transport==Transport.TCP&&(knocked==null||knocked.took()>=0))return Long.MAX_VALUE;
                    return orchestrator.silent();
                }
                public void dnsStarted(){Diagnostics.attempt(context,diagnosticAttempt,ConnectionAttempts.Stage.DNS,id,ConnectionAttempts.Result.STARTED,ConnectionAttempts.Code.NONE,ConnectionAttempts.Source.NONE,0,0);}
                public void dnsResult(boolean good,long duration){Diagnostics.attempt(context,diagnosticAttempt,ConnectionAttempts.Stage.DNS,id,good?ConnectionAttempts.Result.OK:ConnectionAttempts.Result.FAILED,ConnectionAttempts.Code.NONE,ConnectionAttempts.Source.NONE,0,duration);}
                public void accepted(long duration){Diagnostics.attempt(context,diagnosticAttempt,ConnectionAttempts.Stage.HANDSHAKE,id,ConnectionAttempts.Result.OK,ConnectionAttempts.Code.NONE,ConnectionAttempts.Source.NONE,0,duration,normal.normalStats());}
                public void pause(long millis)throws InterruptedException{AutomaticConnection.this.pause(millis);}
            },deadline);}catch(java.io.IOException unavailable){
                // A mode that gives way to one that has answered has not failed.
                if(interrupted==null&&!(unavailable instanceof ConnectivityOrchestrator.Heard)){
                    ConnectionAttempts.Code code=transport!=Transport.TCP&&normal.handshakeConfirmed()?ConnectionAttempts.Code.DNS_FAILED:ConnectionAttempts.Code.SERVER_NO_REPLY;
                    ConnectionAttempts.Code nativeCode=normal.normalFailure();if(nativeCode!=ConnectionAttempts.Code.NONE)code=nativeCode;
                    Diagnostics.attempt(context,diagnosticAttempt,code==ConnectionAttempts.Code.DNS_FAILED?ConnectionAttempts.Stage.DNS:ConnectionAttempts.Stage.HANDSHAKE,id,ConnectionAttempts.Result.FAILED,code,ConnectionAttempts.Source.NONE,0,now()-readinessStarted,normal.normalStats());
                    candidateFailureRecorded=true;
                }
                throw unavailable;
            }
        }
        orchestrator.check(deadline);unhealthy=0;doubtful=false;nextHealth=0;restrictedHealth=new RestrictedHealthPolicy();
        transferWarning=false;
        if(health==null)health=new VpnHealth(context,applicationUsesVpn?null:candidate::probeDns);
        owner.answerWaiting(candidate::probeDns);
    }
    void interrupt(ConnectivityOrchestrator.Failure reason) {
        if(reason==ConnectivityOrchestrator.Failure.AUTH)ConnectionService.forgetRequest(context);
        interrupted=reason;orchestrator.interrupt(reason);
        VpnHealth probe=health;if(probe!=null)probe.cancel();
        FriendsAccessAndroid pending=access;if(pending!=null)pending.cancel();
        beside.cancel();
    }
    /** Connection worker. Where MESH goes first, TCP is asked at the same time, in case the network has changed its mind. */
    private void openMesh(long deadline) throws Exception {
        boolean asked=orchestrator.restrictedAhead()&&returnTimes.worth(now())&&askTcp();
        meshOpening=true;
        try { meshServers().open(deadline); }
        catch(Exception|LinkageError failure) {
            if(asked&&interrupted==null&&beside.answered()) { returnTimes.returned(now());throw new ConnectivityOrchestrator.Heard(Transport.TCP.id); }
            throw failure;
        }
        finally { meshOpening=false; }
        returnTimes.begin(now(),asked);traffic=null;
    }
    /** False where the answer would be worth nothing: there are no settings of TCP, or it has frozen in this network. */
    private boolean askTcp() throws Exception {
        String profile=profiles.get(Transport.TCP);
        if(profile==null||meshNetworks().freezes(network(),System.currentTimeMillis())
            ||debug&&context.getSharedPreferences("orchestrator-diagnostic",Context.MODE_PRIVATE).getBoolean("deny_tcp",false))return false;
        beside.ask(TcpBeside.through(context,owner.service(),ProfileValidator.validate(profile,Transport.TCP),now()+TcpBeside.BUDGET_MS));return true;
    }
    /** MESH is the slowest of the modes, so it gives way as soon as TCP passes again. */
    private void returnToTcp(RestrictedHealthPolicy.Sample sample) {
        boolean quiet=RestrictedHealthPolicy.quiet(traffic,sample);traffic=sample;
        try {
            if(beside.answered()) { beside.end();returnTimes.returned(now());orchestrator.heard(Transport.TCP.id); }
            else if(beside.finished()) { beside.end();returnTimes.silent(now()); }
            else if(!beside.asking()&&returnTimes.due(now(),quiet)&&!askTcp())returnTimes.silent(now());
        } catch(Exception unavailable) { returnTimes.silent(now()); } // MESH goes on.
    }
    /** Connection worker, like the three after it. AWG says nothing without an interface and a tunnel of its own. */
    public boolean askable(String id) {
        if(ConnectivityOrchestrator.RESTRICTED.equals(id))return GatewayPicker.meshSupported(country);
        if(!Transport.TCP.id.equals(id))return false;
        String profile=profiles.get(Transport.TCP);
        // As beside MESH: an answer is worth nothing where TCP has frozen, and a test that denies TCP denies it here too.
        if(profile==null||meshNetworks().freezes(network(),System.currentTimeMillis())
            ||debug&&context.getSharedPreferences("orchestrator-diagnostic",Context.MODE_PRIVATE).getBoolean("deny_tcp",false))return false;
        if(knock!=null&&knock.recent())return true;
        try { return !TcpProfile.isQuic(TcpProfile.parse(profile)); }
        catch(Exception unusable) { return false; }
    }
    public long ask(String id) {
        if(ConnectivityOrchestrator.RESTRICTED.equals(id)) {
            if(serviceKnocks.isEmpty())serviceKnocks=serviceKnocks();
            return serviceKnocks.isEmpty()?-1:serviceKnocks.get(0).elapsed();
        }
        if(!Transport.TCP.id.equals(id))return -1;
        // The empty connection that began with the first of AWG and TCP speaks for this question as well.
        if(knock==null||!knock.recent())knock=knock();
        return knock==null?-1:knock.elapsed();
    }
    public long answered(String id) {
        if(ConnectivityOrchestrator.RESTRICTED.equals(id))return Knock.took(serviceKnocks);
        return !Transport.TCP.id.equals(id)||knock==null?-1:knock.took();
    }
    public void askNoMore() { List<Knock> last=serviceKnocks;serviceKnocks=List.of();for(Knock each:last)each.close(); }
    /** MESH works where one of its services lets the phone in. */
    private List<Knock> serviceKnocks() {
        boolean meetings=MeshMeetings.of(context,meshServer()).known().length>0;
        List<Knock> asked=new ArrayList<>();
        for(String name:meetings?List.of(MEETING_SERVICE,MESH_SERVICE):List.of(MESH_SERVICE)) { Knock next=serviceKnock(name);if(next!=null)asked.add(next); }
        return asked;
    }
    /**
     * An empty connection to a service of MESH, outside the VPN. It sends nothing and joins no conference. Null where
     * the phone has no network to ask in.
     */
    private Knock serviceKnock(String name) {
        try {
            TcpVpnService service=owner.service();
            android.net.Network outside=UnderlayAndroid.select(context.getSystemService(android.net.ConnectivityManager.class));
            return new Knock(new Knock.Door() {
                private volatile java.net.Socket current;
                private volatile boolean ended;
                public void open(int timeoutMs) throws java.io.IOException {
                    // The name is asked in the network of the phone: in the VPN nothing answers yet.
                    java.net.InetAddress address=outside.getAllByName(name)[0];
                    try(java.net.Socket socket=new java.net.Socket()) {
                        current=socket;
                        if(ended)throw new java.io.IOException("Knock ended");
                        socket.bind(new java.net.InetSocketAddress(0)); // Only a bound socket exists and can be taken out of the VPN.
                        if(!service.protect(socket))throw new java.io.IOException("Knock refused");
                        outside.bindSocket(socket);
                        socket.connect(new java.net.InetSocketAddress(address,443),timeoutMs);
                    }
                }
                public void close() throws java.io.IOException { ended=true;java.net.Socket last=current;if(last!=null)last.close(); }
            },this::now,TcpBeside.EXECUTOR);
        } catch(Exception unusable) { return null; }
    }
    /** Null where the address of TCP cannot be tried this way. */
    private Knock knock() {
        String profile=profiles.get(Transport.TCP);
        if(profile==null)return null;
        try {
            Map<String,String> address=TcpProfile.parse(profile);
            if(TcpProfile.isQuic(address))return null;
            java.net.InetSocketAddress server=new java.net.InetSocketAddress(java.net.InetAddress.getByName(address.get("server")),Integer.parseInt(address.get("port")));
            TcpVpnService service=owner.service();
            return new Knock(new Knock.Door() {
                private volatile java.net.Socket current;
                public void open(int timeoutMs) throws java.io.IOException {
                    try(java.net.Socket socket=new java.net.Socket()) {
                        current=socket;
                        socket.bind(new java.net.InetSocketAddress(0)); // Only a bound socket exists and can be taken out of the VPN.
                        if(!service.protect(socket))throw new java.io.IOException("Knock refused");
                        socket.connect(server,timeoutMs);
                    }
                }
                public void close() throws java.io.IOException { java.net.Socket last=current;if(last!=null)last.close(); }
            },this::now,TcpBeside.EXECUTOR);
        } catch(Exception unusable) { return null; }
    }
    private String meshServer() { return country!=null&&ControlFriendsCatalog.explicit(country)?country:RestrictedGateway.PRIMARY; }
    private MeshServers meshServers() {
        if(mesh!=null)return mesh;
        String chosen=meshServer();
        // Only the product has the settings of both servers, a diagnostic build has those of one.
        boolean both=context.getPackageName().equals("com.familyconnect.app.friends");
        return mesh=new MeshServers(new MeshServers.Host(){
            public long now(){return AutomaticConnection.this.now();}
            public void check(long deadline)throws Exception{orchestrator.check(deadline);}
            public void open(String server,long deadline,long patience)throws Exception{
                owner.refreshUnderlay();
                RestrictedTunnelEngine restricted=new RestrictedTunnelEngine(context,()->interrupted!=null||meshOpening&&beside.answered(),up->{},owner,deadline,server);
                candidate=restricted;
                try{restricted.observed(diagnosticAttempt).answeredWithin(patience).up("");}
                catch(Exception|LinkageError failure){candidateFailureRecorded=true;throw failure;}
            }
            public void close(boolean fault)throws Exception{
                if(fault)changed.accept(step("candidate_failed",ConnectivityOrchestrator.Failure.BOOTSTRAP_UNAVAILABLE));
                closeCandidate();
                changed.accept(step("candidate_attempted",null));
            }
            private ConnectivityOrchestrator.Event step(String name,ConnectivityOrchestrator.Failure failure){
                return new ConnectivityOrchestrator.Event(name,ConnectivityOrchestrator.RESTRICTED,failure,orchestrator.state(),0);
            }
            public void uses(String server){AutomaticConnection.this.uses(server.equals(chosen)?country:server);}
            public String avoided(){
                android.content.SharedPreferences saved=context.getSharedPreferences("connectivity",Context.MODE_PRIVATE);
                return MeshServers.avoided(saved.getLong("mesh_silent_at",0),System.currentTimeMillis())?saved.getString("mesh_silent",null):null;
            }
            public void avoid(String server){
                context.getSharedPreferences("connectivity",Context.MODE_PRIVATE).edit().putString("mesh_silent",server).putLong("mesh_silent_at",System.currentTimeMillis()).apply();
            }
            public boolean prepared(String server){return FriendsRestricted.prepared(context,server);}
            public boolean busier(String server,String other){
                if(!RestrictedGateway.PRIMARY.equals(server)||context.getSharedPreferences("connectivity",Context.MODE_PRIVATE).getBoolean("server_by_hand",false))return false;
                return ServerLoad.busier(server,other,System.currentTimeMillis()/1000.0);
            }
        },both?MeshServers.of(chosen):List.of(chosen));
    }
    /** A server was chosen by hand, so it is asked first whatever happened before and however busy it is. */
    static void serverChosen(Context context) {
        context.getSharedPreferences("connectivity",Context.MODE_PRIVATE).edit().remove("mesh_silent").remove("mesh_silent_at").putBoolean("server_by_hand",true).apply();
    }
    /** Reports and the screen name the server that is really used. */
    private void uses(String server) {
        if(java.util.Objects.equals(gateway,server))return;
        gateway=server;ConnectionService.substituteGateway=java.util.Objects.equals(country,server)?null:server;
        Diagnostics.attemptGateway(context,diagnosticAttempt,server);
    }
    /** Connection worker: AWG and TCP continue on the new network, MESH only if its own one is gone. */
    void networkChanged(boolean available) {
        if(!available||interrupted!=null)return;
        orchestrator.networkChanged();returnTimes.networkChanged(now());
        if(orchestrator.state()==ConnectivityOrchestrator.State.CONNECTED&&candidate instanceof AutomaticNormalEngine) {
            networkNote(orchestrator.selected());unhealthy=0;doubtful=onlyRestricted(network());candidate.networkChanged();
        }
        poll();
    }
    private void networkNote(String id){
        Diagnostics.attempt(context,diagnosticAttempt,ConnectionAttempts.Stage.HANDSHAKE,id,ConnectionAttempts.Result.STARTED,ConnectionAttempts.Code.NETWORK_CHANGED,ConnectionAttempts.Source.NONE,0,0);
    }
    /** Connection worker: the conclusion about real downloads through the current AWG or TCP tunnel. */
    void transferChecked(boolean frozen) {
        TunnelEngine active=candidate;
        if(!(active instanceof AutomaticNormalEngine)||!connected())return;
        if(!frozen){if(transferWarning){transferWarning=false;orchestrator.transferRestored();}return;}
        android.content.SharedPreferences hints=context.getSharedPreferences("connectivity",Context.MODE_PRIVATE);
        if(orchestrator.selected().equals(hints.getString("normal_hint",null)))hints.edit().remove("normal_hint").apply();
        orchestrator.transferStalled();transferWarning=candidate==active;
    }
    void poll() {
        if(orchestrator.state()==ConnectivityOrchestrator.State.RESTORING){orchestrator.retryIfDue();return;}
        if(orchestrator.state()!=ConnectivityOrchestrator.State.CONNECTED)return;
        if(interrupted!=null) { orchestrator.lost(interrupted);return; }
        if(debug&&context.getSharedPreferences("orchestrator-diagnostic",Context.MODE_PRIVATE).getBoolean("fail_active",false)) {
            context.getSharedPreferences("orchestrator-diagnostic",Context.MODE_PRIVATE).edit().remove("fail_active").apply();
            orchestrator.lost(ConnectivityOrchestrator.Failure.NETWORK);return;
        }
        TunnelEngine active=candidate;
        if(active instanceof RestrictedTunnelEngine) {
            RestrictedTunnelEngine restricted=(RestrictedTunnelEngine)active;
            ConnectivityOrchestrator.Failure failure=restricted.connectionFailure();
            if(failure!=null){orchestrator.lost(failure);return;}
            if(!networkAvailable()){orchestrator.lost(ConnectivityOrchestrator.Failure.NETWORK);return;}
            if(!owner.underlayAvailable()){networkNote(ConnectivityOrchestrator.RESTRICTED);orchestrator.networkLost();return;}
            if(now()>=nextHealth){
                restrictedHealth.begin(restricted.healthSample());
                long dnsStarted=now();
                boolean good=health.check("10.79.0.2");nextHealth=now()+30000;
                Diagnostics.dns(context,good);
                if(restrictedDns==null||restrictedDns!=good){Diagnostics.attempt(context,diagnosticAttempt,ConnectionAttempts.Stage.DNS,"restricted",good?ConnectionAttempts.Result.OK:ConnectionAttempts.Result.FAILED,good?ConnectionAttempts.Code.NONE:ConnectionAttempts.Code.DNS_FAILED,ConnectionAttempts.Source.NONE,0,now()-dnsStarted);restrictedDns=good;}
                failure=restricted.connectionFailure();
                if(interrupted!=null){orchestrator.lost(interrupted);return;}
                if(failure!=null){orchestrator.lost(failure);return;}
                RestrictedHealthPolicy.Decision decision=restrictedHealth.observe(good,restricted.healthSample());
                if(!good&&decision.progress)Diagnostics.dnsProgress(context);
                orchestrator.trafficHealthy(good||decision.progress);
                if(decision.recover){if(mesh!=null)mesh.carriesNothing();orchestrator.lost(ConnectivityOrchestrator.Failure.NETWORK);return;}
            }
            returnToTcp(restricted.healthSample());
        } else if(active instanceof AutomaticNormalEngine) {
            boolean good=health.check(((AutomaticNormalEngine)active).source);
            Diagnostics.dns(context,good);
            orchestrator.trafficHealthy(good);
            if(interrupted!=null)orchestrator.lost(interrupted);
            else if(good){unhealthy=0;if(doubtful){doubtful=false;onlyRestricted(network(),false);}}
            else if(++unhealthy>=(doubtful?1:2))orchestrator.lost(ConnectivityOrchestrator.Failure.NETWORK);
        }
    }
    boolean connected() { return orchestrator.state()==ConnectivityOrchestrator.State.CONNECTED; }
    boolean refreshingConfiguration() { FriendsAccessAndroid request=access;return request!=null&&request.refreshingConfiguration(); }
    /** DNS answered at the last check, so a download can tell something about the route. */
    boolean answering() { return candidate instanceof RestrictedTunnelEngine?!Boolean.FALSE.equals(restrictedDns):unhealthy==0; }
    public ConnectionAttempts.Code normalFailure() { TunnelEngine active=candidate;return active==null?ConnectionAttempts.Code.NONE:active.normalFailure(); }
    public Map<String,Long> normalStats() { TunnelEngine active=candidate;return active==null?java.util.Collections.emptyMap():active.normalStats(); }
    boolean needsPolling() { return orchestrator.needsPolling(); }
    public void closeCandidate() throws Exception {
        VpnHealth probe=health;if(probe!=null) { probe.cancel();health=null; }
        if(candidate!=null) {
            Exception blocked=null;
            try { owner.block(); }catch(Exception failure) { blocked=failure; }
            candidate.down();candidate=null;
            if(blocked!=null)throw blocked;
        } else if(starting)starting=false; // The first of AWG and TCP comes next, with an interface of its own.
        else owner.hold();
    }
    public void release() throws Exception { FriendsAccessAndroid request=access;if(request!=null)request.cancel();access=null;Knock last=knock;if(last!=null)last.close();askNoMore();beside.end();owner.close();ownerOpen=false;profiles.clear(); }
    public void down() throws Exception {
        orchestrator.disconnect();
        if(ownerOpen)throw new IllegalStateException("Owner cleanup required");
    }
    public void remember(String id) {
        Transport.parse(id);context.getSharedPreferences("connectivity",Context.MODE_PRIVATE).edit().putString("normal_hint",id).apply();
    }
    private void engineReady(String id){
        Diagnostics.attempt(context,diagnosticAttempt,ConnectionAttempts.Stage.ENGINE,id,ConnectionAttempts.Result.OK,ConnectionAttempts.Code.NONE,ConnectionAttempts.Source.NONE,0,now()-candidateStarted);
    }
    private static ConnectionAttempts.Code failureCode(ConnectivityOrchestrator.Failure failure){
        if(failure==ConnectivityOrchestrator.Failure.AUTH)return ConnectionAttempts.Code.ACCESS_DENIED;
        if(failure==ConnectivityOrchestrator.Failure.CANCELLED)return ConnectionAttempts.Code.CANCELLED;
        if(failure==ConnectivityOrchestrator.Failure.CONFIGURATION)return ConnectionAttempts.Code.CONFIG_INVALID;
        if(failure==ConnectivityOrchestrator.Failure.INTERNAL)return ConnectionAttempts.Code.INTERNAL;
        return ConnectionAttempts.Code.SERVER_NO_REPLY;
    }
    public void event(ConnectivityOrchestrator.Event event) {
        Diagnostics.attemptState(context,diagnosticAttempt,event.state==ConnectivityOrchestrator.State.DISCONNECTING?"STOPPING":event.state.name());
        if("candidate_attempted".equals(event.name)){
            candidateStarted=now();candidateFailureRecorded=false;if(!ConnectivityOrchestrator.RESTRICTED.equals(event.candidate))Diagnostics.attempt(context,diagnosticAttempt,ConnectionAttempts.Stage.ENGINE,event.candidate,ConnectionAttempts.Result.STARTED,ConnectionAttempts.Code.NONE,ConnectionAttempts.Source.NONE,0,0);
        }
        // A mode that gave way to another one has not failed: the report tells only how long it said nothing.
        if("candidate_passed".equals(event.name))Diagnostics.attempt(context,diagnosticAttempt,ConnectionAttempts.Stage.HANDSHAKE,event.candidate,ConnectionAttempts.Result.SKIPPED,ConnectionAttempts.Code.SERVER_NO_REPLY,ConnectionAttempts.Source.NONE,0,now()-candidateStarted);
        if("candidate_skipped".equals(event.name))Diagnostics.attempt(context,diagnosticAttempt,ConnectionAttempts.Stage.ENGINE,event.candidate,ConnectionAttempts.Result.SKIPPED,ConnectionAttempts.Code.CONFIG_NETWORK,ConnectionAttempts.Source.NONE,0,0);
        if("candidate_failed".equals(event.name)&&!candidateFailureRecorded)Diagnostics.attempt(context,diagnosticAttempt,ConnectionAttempts.Stage.ENGINE,event.candidate,event.failure==ConnectivityOrchestrator.Failure.CANCELLED?ConnectionAttempts.Result.CANCELLED:ConnectionAttempts.Result.FAILED,failureCode(event.failure),ConnectionAttempts.Source.NONE,0,now()-candidateStarted);
        if("connect_failed".equals(event.name)||"restoration_failed".equals(event.name)||"disconnected".equals(event.name)){
            ConnectionAttempts.Code code=failureCode(event.failure);
            Diagnostics.terminated(context,diagnosticAttempt,event.candidate,event.failure==ConnectivityOrchestrator.Failure.CANCELLED?ConnectionAttempts.Result.CANCELLED:ConnectionAttempts.Result.FAILED,code,diagnosticActor,event.elapsedMs);
        }
        Diagnostics.event(context,event);
        if(event.failure==ConnectivityOrchestrator.Failure.AUTH||event.failure==ConnectivityOrchestrator.Failure.CONFIGURATION)
            context.getSharedPreferences("connectivity",Context.MODE_PRIVATE).edit().remove("normal_hint").apply();
        changed.accept(event);
        AtomicFile file=new AtomicFile(new File(context.getFilesDir(),"connectivity-events.json"));
        FileOutputStream stream=null;
        try {
            JSONArray records=new JSONArray();
            for(ConnectivityOrchestrator.Event item:orchestrator.events()) {
                JSONObject record=new JSONObject();record.put("event",item.name);record.put("state",item.state.name());
                record.put("candidate",item.candidate);record.put("category",item.failure==null?null:item.failure.name());
                record.put("elapsed_ms",item.elapsedMs);records.put(record);
            }
            stream=file.startWrite();stream.write(records.toString().getBytes(StandardCharsets.UTF_8));file.finishWrite(stream);
        }catch(Exception ignored) { if(stream!=null)file.failWrite(stream); }
    }
}
