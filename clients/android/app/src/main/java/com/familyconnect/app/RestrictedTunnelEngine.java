package com.familyconnect.app;

import android.content.Context;
import android.content.Intent;
import android.content.pm.ApplicationInfo;
import android.net.ConnectivityManager;
import android.net.LinkProperties;
import android.net.NetworkCapabilities;
import android.net.VpnService;
import android.os.Debug;
import android.os.ParcelFileDescriptor;
import android.os.SystemClock;
import java.io.File;
import java.io.FileOutputStream;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;
import java.util.function.BooleanSupplier;
import java.util.function.Consumer;
import org.json.JSONObject;

final class RestrictedTunnelEngine implements TunnelEngine {
    private final Context context;
    private final BooleanSupplier cancelled;
    private final Consumer<Boolean> state;
    private TcpVpnService service;
    private ParcelFileDescriptor tun;
    private long handle;
    /** MESH VPN sessions that are up: while one is, the messenger borrows it instead of entering on its own. */
    static final java.util.concurrent.atomic.AtomicInteger LIVE = new java.util.concurrent.atomic.AtomicInteger();
    private volatile boolean revoked;
    private final AutomaticVpnOwner automaticOwner;
    private final long connectDeadline;
    private final String gateway;
    private boolean temporaryBootstrap;
    private CredentialRefresh credentials;
    private volatile String startupStage="NOT_STARTED";
    private AppVpnAndroid applications;
    private String diagnosticAttempt="";
    private ConnectionAttempts.Stage diagnosticStage=ConnectionAttempts.Stage.ENGINE;
    private long diagnosticStarted;
    private MeshServers.Silence silence=new MeshServers.Silence(0);
    private long nextStep;
    private MeshSettings settings;
    private MeshMeetings meetings;
    RestrictedTunnelEngine observed(String attempt){diagnosticAttempt=attempt;return this;}
    /** Another server is left: this one is given up once it has been silent in the shared room for so long. */
    RestrictedTunnelEngine answeredWithin(long patience){silence=new MeshServers.Silence(patience);return this;}
    private void stage(ConnectionAttempts.Stage next){diagnosticStage=next;diagnosticStarted=SystemClock.elapsedRealtime();note(ConnectionAttempts.Result.STARTED,ConnectionAttempts.Code.NONE);}
    private void note(ConnectionAttempts.Result result,ConnectionAttempts.Code code){Diagnostics.attempt(context,diagnosticAttempt,diagnosticStage,"restricted",result,code,ConnectionAttempts.Source.NONE,0,SystemClock.elapsedRealtime()-diagnosticStarted);}

    RestrictedTunnelEngine(Context context, BooleanSupplier cancelled, Consumer<Boolean> state) {
        this(context,cancelled,state,null,Long.MAX_VALUE);
    }
    RestrictedTunnelEngine(Context context, BooleanSupplier cancelled, Consumer<Boolean> state,AppVpnAndroid applications) {
        this(context,cancelled,state);this.applications=applications;
    }

    RestrictedTunnelEngine(Context context, BooleanSupplier cancelled, Consumer<Boolean> state,AutomaticVpnOwner owner,long deadline) {
        this(context,cancelled,state,owner,deadline,null);
    }
    RestrictedTunnelEngine(Context context, BooleanSupplier cancelled, Consumer<Boolean> state,AutomaticVpnOwner owner,long deadline,String gateway) {
        this.context=context; this.cancelled=cancelled; this.state=state;
        applications=new AppVpnAndroid(context,AppVpnPolicy.all());
        automaticOwner=owner;connectDeadline=deadline;
        this.gateway=RestrictedGateway.target(gateway);
    }

    static ParcelFileDescriptor establishOwnedTun(AutomaticVpnOwner owner)throws Exception{
        return owner.attach();
    }

    public void up(String control) throws Exception {
        diagnosticStarted=SystemClock.elapsedRealtime();
        try{start(control);}catch(MeshServers.Outdated newer){note(ConnectionAttempts.Result.SKIPPED,ConnectionAttempts.Code.CONFIG_CACHED);throw newer;}
        catch(Exception|LinkageError failure){
            ConnectivityOrchestrator.Failure reason=ConnectivityOrchestrator.classify(failure);
            ConnectionAttempts.Code code=reason==ConnectivityOrchestrator.Failure.AUTH?ConnectionAttempts.Code.ACCESS_DENIED:reason==ConnectivityOrchestrator.Failure.CANCELLED?ConnectionAttempts.Code.CANCELLED:reason==ConnectivityOrchestrator.Failure.CONFIGURATION?ConnectionAttempts.Code.CONFIG_INVALID:reason==ConnectivityOrchestrator.Failure.INTERNAL?ConnectionAttempts.Code.INTERNAL:ConnectionAttempts.Code.SERVER_NO_REPLY;
            note(code==ConnectionAttempts.Code.CANCELLED?ConnectionAttempts.Result.CANCELLED:ConnectionAttempts.Result.FAILED,code);throw failure;
        }
    }
    private void start(String control)throws Exception{
        checkAccess();
        if (automaticOwner==null && (context.getApplicationInfo().flags & ApplicationInfo.FLAG_DEBUGGABLE)==0)
            throw new IllegalStateException("Diagnostic only");
        if (VpnService.prepare(context)!=null) throw new IllegalStateException("VPN permission required");
        ConnectivityManager manager=context.getSystemService(ConnectivityManager.class);
        NetworkCapabilities capabilities=manager.getNetworkCapabilities(manager.getActiveNetwork());
        LinkProperties link=manager.getLinkProperties(manager.getActiveNetwork());
        if (automaticOwner==null && (capabilities==null || capabilities.hasTransport(NetworkCapabilities.TRANSPORT_VPN) || link==null))
            throw new IllegalStateException("Direct underlay required");
        android.net.Network selected=automaticOwner==null?UnderlayAndroid.select(manager):null;
        try { NativeRestricted.load(); }
        catch(UnsatisfiedLinkError absent) { throw new ConnectivityOrchestrator.Rejected(ConnectivityOrchestrator.Failure.BOOTSTRAP_UNAVAILABLE); }
        if(automaticOwner!=null)service=automaticOwner.service();
        else {
            context.startService(new Intent(context,TcpVpnService.class));
            service=TcpVpnService.ready.get(3,TimeUnit.SECONDS);
            service.revoked=()->{revoked=true; state.accept(false);};
        }
        UnderlayAndroid underlay=automaticOwner!=null?automaticOwner.meshUnderlay():new UnderlayAndroid(manager,selected,service);
        String resolver;
        try { resolver=underlay.resolver(); }
        catch(java.io.IOException unavailable) { throw new ConnectivityOrchestrator.Rejected(ConnectivityOrchestrator.Failure.TRANSPORT_UNAVAILABLE); }
        File directory=new File(context.getNoBackupFilesDir(),"restricted");
        long deadline=Math.min(connectDeadline,SystemClock.elapsedRealtime()+200000);
        if(context.getPackageName().equals("com.familyconnect.app.friends")) {
            try(ControlIdentity identity=new FriendsIdentityVault(context).load()) {
                startupStage="READINESS_WAIT";
                stage(ConnectionAttempts.Stage.CONFIG_FETCH);
                settings=FriendsRestricted.ready(context,identity,connectDeadline,cancelled,gateway,diagnosticAttempt);
                startupStage="READINESS_RETURNED";
                Diagnostics.readiness(context,settings!=null);
                if(settings==null)throw new ConnectivityOrchestrator.Rejected(ConnectivityOrchestrator.Failure.BOOTSTRAP_UNAVAILABLE);
                byte[] response=settings.response;
                meetings=MeshMeetings.of(context,gateway);
                byte[] full=identity.material(),material=java.util.Arrays.copyOf(full,64);java.util.Arrays.fill(full,(byte)0);
                try{checkAccess();stage(ConnectionAttempts.Stage.ENGINE);startupStage="NATIVE_BEGIN_READY";handle=NativeRestricted.beginReady(response,material,ControlTrust.anchor(context),resolver,deadline-SystemClock.elapsedRealtime(),underlay,SpeedProfile.read(context),meetings.known());}
                finally{java.util.Arrays.fill(material,(byte)0);java.util.Arrays.fill(response,(byte)0);}
            }
        } else {
            if (!directory.isDirectory()) throw new ConnectivityOrchestrator.Rejected(ConnectivityOrchestrator.Failure.BOOTSTRAP_UNAVAILABLE);
            checkAccess();
            stage(ConnectionAttempts.Stage.ENGINE);
            handle=NativeRestricted.begin(directory.getAbsolutePath(),automaticOwner==null?control:"auto",resolver,deadline-SystemClock.elapsedRealtime(),underlay);
        }
        if (handle<=0) throw new IllegalStateException("Restricted startup rejected");
        LIVE.incrementAndGet();
        note(ConnectionAttempts.Result.OK,ConnectionAttempts.Code.NONE);stage(ConnectionAttempts.Stage.HANDSHAKE);
        startupStage="NATIVE_HANDLE";
        StartupDiagnostics.begin(context,handle);
        int phase;
        while ((phase=NativeRestricted.state(handle))==0 && SystemClock.elapsedRealtime()<deadline && !cancelled.getAsBoolean() && !authorizationDenied() && !silent() && !moved()) Thread.sleep(100);
        evidence();
        credentials=new CredentialRefresh(handle);
        checkAccess();
        if (!control.isEmpty() && phase==4) return;
        if (phase!=1) {
            ConnectivityOrchestrator.Rejected original=StartupDiagnostics.rejected(handle,phase==5?ConnectivityOrchestrator.Failure.AUTH:ConnectivityOrchestrator.Failure.BOOTSTRAP_UNAVAILABLE);
            // A start that is still under way here ran out of time, or its server stays silent.
            Exception failure=new ConnectivityOrchestrator.Rejected(original.category,temporaryBootstrap||phase==0);
            if(settings!=null) {
                if(!temporaryBootstrap&&phase!=0)awaitSettings(deadline); // Perhaps only the kept settings were refused.
                failure=settings.failed((ConnectivityOrchestrator.Rejected)failure);
            }
            if(original.getCause()!=null)failure.initCause(original.getCause());
            throw failure;
        }
        note(ConnectionAttempts.Result.OK,ConnectionAttempts.Code.NONE);
        startupStage="TUN_ATTACH";
        stage(ConnectionAttempts.Stage.ENGINE);
        if(automaticOwner!=null)tun=establishOwnedTun(automaticOwner);
        else tun=applications.establish(service.new Builder().setSession("Family restricted diagnostic").setMtu(1280)
            .addAddress("10.79.0.2",32).addAddress("fd79:fc::2",128)
            .addRoute("0.0.0.0",0).addRoute("::",0).addDnsServer("10.79.0.1")
            .setBlocking(false));
        if (tun==null || revoked || !NativeRestricted.attach(handle,tun.getFd())) {
            checkAccess();
            if(NativeRestricted.state(handle)==3)throw new ConnectivityOrchestrator.Rejected(ConnectivityOrchestrator.Failure.NETWORK); // It was cut off right here.
            throw new IllegalStateException("Packet attachment failed");
        }
        evidence();
        note(ConnectionAttempts.Result.OK,ConnectionAttempts.Code.NONE);
        state.accept(true);
        startupStage="READY";
        if(meetings!=null)meetings.told(NativeRestricted.meetings(handle));
    }

    private void awaitSettings(long deadline) throws Exception {
        long until=Math.min(deadline,SystemClock.elapsedRealtime()+MeshServers.ANSWER_MS);
        while(settings.open()&&SystemClock.elapsedRealtime()<until&&!cancelled.getAsBoolean()&&!authorizationDenied())Thread.sleep(100);
        checkAccess();
    }

    private boolean silent() throws Exception {
        long now=SystemClock.elapsedRealtime();
        if(silence.answered()||now<nextStep)return false;
        nextStep=now+500;
        JSONObject snapshot=new JSONObject(NativeRestricted.stats(handle));
        org.json.JSONArray steps=snapshot.optJSONArray("events");
        if(steps!=null&&steps.length()>0) {
            for(int index=0;index<steps.length();index++)silence.step(steps.optString(index),now);
            evidence(snapshot); // The native part tells every step only once.
        }
        return silence.over(now);
    }

    /** The server has named another shared room and nobody has answered in this one yet. */
    private boolean moved() { return settings!=null&&!silence.answered()&&settings.moved(); }

    private RestrictedHealthPolicy.Sample healthSample;
    public String probeDns(String query,int budgetMillis){return healthy()?NativeRestricted.dns(handle,query,budgetMillis):null;}
    RestrictedHealthPolicy.Sample healthSample(){return healthSample;}

    boolean healthy() { return handle>0 && NativeRestricted.state(handle)==2 && (!context.getPackageName().equals("com.familyconnect.app.friends") || !FriendsRestricted.denied(gateway)); }

    private boolean authorizationDenied() {
        return revoked||(context.getPackageName().equals("com.familyconnect.app.friends")&&FriendsRestricted.denied(gateway));
    }

    private void checkAccess() throws ConnectivityOrchestrator.Rejected {
        if(authorizationDenied())throw StartupDiagnostics.rejected(handle,ConnectivityOrchestrator.Failure.AUTH);
        if(cancelled.getAsBoolean())throw StartupDiagnostics.rejected(handle,ConnectivityOrchestrator.Failure.CANCELLED);
    }

    ConnectivityOrchestrator.Failure connectionFailure() {
        CredentialRefresh refresh=credentials;
        long owner=handle;
        if(refresh!=null&&!cancelled.getAsBoolean()&&!authorizationDenied()&&context.getPackageName().equals("com.familyconnect.app.friends")){
            refresh.poll(owner,SystemClock.elapsedRealtime(),this::renewal,response->{
                try(ControlIdentity identity=new FriendsIdentityVault(context).load()){
                    if(cancelled.getAsBoolean()||authorizationDenied())return;
                    byte[] full=identity.material(),material=java.util.Arrays.copyOf(full,64);java.util.Arrays.fill(full,(byte)0);
                    try{NativeRestricted.renew(owner,response,material);}finally{java.util.Arrays.fill(material,(byte)0);}
                }catch(Exception|LinkageError unavailable){}
            });
        }
        int phase=-1;
        try {
            if(handle>0) {
                phase=NativeRestricted.state(handle);
                evidence();
            }
        } catch(Exception | LinkageError unavailable) {}
        return RestrictedRecovery.failure(phase,cancelled.getAsBoolean(),authorizationDenied());
    }

    /** The answer to the request of the start belongs to the session as well, when the start did not wait for it. */
    private java.util.concurrent.CompletableFuture<byte[]> renewal() {
        java.util.concurrent.CompletableFuture<byte[]> answer=settings==null?null:settings.takeAnswer();
        return answer!=null?answer:FriendsRestricted.renewal(context,gateway);
    }

    static void failure(Context context,Throwable failure) {
        try {
            JSONObject record=new JSONObject();record.put("state",3);record.put("java_failure",failure.getClass().getSimpleName());
            org.json.JSONArray frames=new org.json.JSONArray();
            for(StackTraceElement frame:failure.getStackTrace())if(frame.getClassName().startsWith("com.familyconnect.app."))frames.put(frame.toString());
            record.put("frames",frames);
            try(FileOutputStream output=context.openFileOutput("restricted-evidence.jsonl",Context.MODE_APPEND)) {
                output.write((record.toString()+"\n").getBytes(StandardCharsets.UTF_8));
            }
        }catch(Exception ignored){}
    }

    void evidence() throws Exception {
        if (handle<=0) return;
        evidence(new JSONObject(NativeRestricted.stats(handle)));
    }

    private void evidence(JSONObject snapshot) throws Exception {
        healthSample=RestrictedHealthPolicy.sample(snapshot.toString(),SystemClock.elapsedRealtime(),authorizationDenied());
        temporaryBootstrap=RestrictedRecovery.bootstrapRetryable(handle,snapshot.optInt("state",-1),cancelled.getAsBoolean(),authorizationDenied(),snapshot.toString());
        StartupDiagnostics.capture(context,handle,snapshot);
        File output=new File(context.getFilesDir(),"restricted-evidence.jsonl");
        snapshot.put("authorization_denied",FriendsRestricted.denied(gateway));
        Diagnostics.nativeStats(context,snapshot);
        if (output.length()>1024*1024) return;
        snapshot.put("elapsed_ms",SystemClock.elapsedRealtime());
        snapshot.put("pss_kib",Debug.getPss());
        snapshot.put("cpu_ms",android.os.Process.getElapsedCpuTime());
        snapshot.put("owner_status",ConnectionService.status);
        snapshot.put("owner_health",ConnectionService.healthStatus);
        try (FileOutputStream stream=new FileOutputStream(output,true)) {
            stream.write((snapshot.toString()+"\n").getBytes(StandardCharsets.UTF_8));
        }
    }

    public void down() throws Exception {
        if(credentials!=null){credentials.close();credentials=null;}
        if (handle>0) {
            try { evidence(); }catch(Exception ignored){}
            boolean stopped=NativeRestricted.stop(handle);
            StartupDiagnostics.stopped(context,handle);
            Diagnostics.cleanup(context,stopped);
            if (!stopped) throw new IllegalStateException("Restricted cleanup failed");
            LIVE.decrementAndGet();
            handle=0;
        }
        if (tun!=null) { if(automaticOwner==null)tun.close(); tun=null; }
        if (service!=null) { if(automaticOwner==null) { service.revoked=null; service.stopSelf(); } service=null; }
        state.accept(false);
    }
}
