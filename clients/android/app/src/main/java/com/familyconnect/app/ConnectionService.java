package com.familyconnect.app;
import android.app.*;
import android.content.Intent;
import android.net.VpnService;
import android.os.*;
import java.util.concurrent.*;

public final class ConnectionService extends Service {
    static volatile String status="off",activeTransport="wg",requestedTransport="wg";
    static volatile boolean failed=false;
    static volatile int failureMessage=R.string.failed;
    static volatile String healthStatus="off",vpnSource=null;
    static volatile long sessionId=0;
    static volatile String controlOutcome;
    static volatile long controlResultId;
    private static final java.util.concurrent.atomic.AtomicLong sessionCounter=new java.util.concurrent.atomic.AtomicLong();
    private final Object operationOwner=new Object();
    private TunnelEngine engine;
    private AppVpnAndroid applications;
    static volatile AppVpnPolicy activeApplications;
    static volatile String observedGateway="UNKNOWN";
    /** The server that carries MESH in place of the chosen one, otherwise null. */
    static volatile String substituteGateway;
    private String connectionGateway;
    private volatile AutomaticConnection automaticConnection;
    private volatile FriendsAccessAndroid configurationAccess;
    private final ConfigurationRenewal renewal=new ConfigurationRenewal(SystemClock::elapsedRealtime);
    private final ConfigurationRenewal meshRenewal=new ConfigurationRenewal(SystemClock::elapsedRealtime,MeshSettings.KEEP_MS);
    private boolean renewalNoted;
    private final ScheduledExecutorService rnsWorker=Executors.newSingleThreadScheduledExecutor();
    private volatile ControlRnsAndroid rnsCarrier;
    private volatile boolean rnsEnabled;

    private volatile Thread workerThread;
    private final ScheduledExecutorService worker=Executors.newSingleThreadScheduledExecutor(task->{
        Thread thread=new Thread(task,"fc-vpn-worker");workerThread=thread;return thread;
    });
    private volatile ControlTrafficHealth controlHealth;
    private boolean controlApplying;
    private volatile long managedExpiry;
    private volatile Runnable leaseTask;
    private final Handler main=new Handler(Looper.getMainLooper());
    private volatile boolean stopping=false,closing=false,claimed=false;
    private volatile long generation=0;
    private boolean started=false,automatic=false;
    private long terminalAttempt;
    private String diagnosticAttempt="";
    private long diagnosticStarted;
    private ConnectionAttempts.Code diagnosticFailure=ConnectionAttempts.Code.NONE;
    private volatile ConnectionAttempts.Actor diagnosticActor=ConnectionAttempts.Actor.UNKNOWN;
    private final java.util.concurrent.atomic.AtomicBoolean selectingGateway=new java.util.concurrent.atomic.AtomicBoolean();
    private volatile VpnHealth health;
    private volatile VpnDataProbe dataProbe;
    private long dataSession=-1;
    private DataHealth transfers=new DataHealth();
    private boolean transferStalled;
    private NetworkWatcher networkWatcher;
    private ScheduledFuture<?> pending;
    private String source;
    @Override public void onCreate(){super.onCreate();ControlOperations.APP.beginAttempt(operationOwner);TechnicalMetadataUpload.start(this);ServerListStore.load(this);}
    private void unclaimedOff(){ControlOperations.APP.unclaimed(operationOwner,()->{status="off";});}
    private void rejectPolicy(){
        ControlOperations.APP.unclaimed(operationOwner,()->{
            failed=true;failureMessage=R.string.app_vpn_invalid;status="off";forgetRequest(this);
        });
        android.widget.Toast.makeText(this,R.string.app_vpn_invalid,android.widget.Toast.LENGTH_LONG).show();
        stopSelf();
    }
    static void forgetRequest(android.content.Context context){context.getSharedPreferences("connection-request",MODE_PRIVATE).edit().putBoolean("requested",false).commit();}
    private int restartMode(){return getSharedPreferences("connection-request",MODE_PRIVATE).getBoolean("requested",false)?START_STICKY:START_NOT_STICKY;}
    private Intent resumeRequest(){
        android.content.SharedPreferences saved=getSharedPreferences("connection-request",MODE_PRIVATE);
        String transport=saved.getString("transport",null);
        if(!ConnectionResume.allowed(saved.getBoolean("requested",false),VpnService.prepare(this)==null,transport)){forgetRequest(this);return null;}
        // A connection that Android brings back by itself may have been asked of «Россия» by an earlier version: it goes to Amsterdam, as in the window.
        String country=saved.getString("country",null);ServerListStore.load(this);
        if(GatewayPicker.retired(country))country=GatewayPicker.target(country,getSharedPreferences(FriendsActivity.class.getName(),MODE_PRIVATE).getString("gateway_id",""),transport);
        return new Intent(this,ConnectionService.class).setAction("connect").putExtra("transport",transport).putExtra("country",country).putExtra("resume-app-policy",true);
    }
    @Override public int onStartCommand(Intent incomingIntent,int flags,int startId){
        final Intent intent=incomingIntent==null?resumeRequest():incomingIntent;
        if(intent==null){stopSelf();return START_NOT_STICKY;}
        startForeground(1,notification());
        if("disconnect".equals(intent.getAction())){
            diagnosticActor=ConnectionAttempts.Actor.USER;
            interruptWork();
            if(!claimed)ControlOperations.APP.unclaimed(operationOwner,()->{forgetRequest(this);status="off";});
            if(!started){stopSelf();return START_NOT_STICKY;}
            worker.execute(()->{if(claimed)owned(()->{forgetRequest(this);cancel();stopConnection();});else{unclaimedOff();main.post(this::stopSelf);}});
            return START_NOT_STICKY;
        }
        final boolean sync=intent!=null&&"sync-control".equals(intent.getAction());
        final boolean intake=intent!=null&&"apply-control".equals(intent.getAction());
        final boolean selection=intent!=null&&"select-gateway".equals(intent.getAction());
        final String gateway=selection?intent.getStringExtra("gateway"):null;
        if(selection&&(gateway==null||!gateway.matches("[a-zA-Z0-9_-]{1,64}"))){reportControl("FAILED");if(!started)stopSelf();return START_NOT_STICKY;}
        if(selection&&started&&!stopping&&!closing){
            if(!selectingGateway.compareAndSet(false,true)){reportControl("BUSY");return START_NOT_STICKY;}
            worker.execute(()->{try{owned(()->{
                try{reportControl(controlNow(null,false,false,gateway));}
                catch(Exception|LinkageError failure){reportControl("FAILED");failed=true;cancel();stopConnection();}
                if(engine==null&&!rnsEnabled&&!stopping&&!closing)stopConnection();
            });}finally{selectingGateway.set(false);}});
            return START_NOT_STICKY;
        }
        if(started||stopping||closing){if(intake||sync||selection)reportControl("BUSY");return restartMode();}
        final boolean connectRequested="connect".equals(intent.getAction());
        try{
            AppVpnPolicy policy=!connectRequested?AppVpnPolicy.all():intent.getBooleanExtra("resume-app-policy",false)
                ?AppVpnStore.decode(getSharedPreferences("connection-request",MODE_PRIVATE).getString("app-policy",null))
                :new AppVpnStore(this).read();
            applications=new AppVpnAndroid(this,policy);
        }catch(IllegalArgumentException|ClassCastException invalid){
            rejectPolicy();return START_NOT_STICKY;
        }
        byte[] received=null;
        if(intake){try{received=ControlIntake.copy(intent.getByteArrayExtra("envelope"));}
            catch(Exception invalid){reportControl("FAILED");stopSelf();return START_NOT_STICKY;}}
        final byte[] incoming=received;
        started=true;
        worker.execute(()->{
            if(stopping||closing)return;
            try{ControlOperations.APP.claim(operationOwner);claimed=true;}
            catch(Exception busy){if(intake||selection)reportControl("BUSY");main.post(this::stopSelf);return;}
            owned(()->{
                if(stopping||closing){stopConnection();return;}
                status="connecting";failed=false;failureMessage=R.string.failed;
                String id=intent.getStringExtra("transport");requestedTransport=id==null?"auto":id;
                connectionGateway=intent.getStringExtra("country");observedGateway="UNKNOWN";substituteGateway=null;
                automatic="auto".equals(requestedTransport)||"telemost".equals(requestedTransport);
                terminalAttempt=ConnectionTerminal.VPN.begin(ConnectionTerminal.Stage.PREPARING);
                diagnosticStarted=SystemClock.elapsedRealtime();diagnosticFailure=ConnectionAttempts.Code.NONE;
                diagnosticAttempt=connectRequested?Diagnostics.beginAttempt(this,requestedTransport,connectionGateway):"";
                if(connectRequested){
                    boolean retain=ConnectionResume.allowed(true,true,requestedTransport);
                    if(!getSharedPreferences("connection-request",MODE_PRIVATE).edit().putBoolean("requested",retain)
                        .putString("app-policy",AppVpnStore.encode(applications.policy))
                        .putString("transport",requestedTransport).putString("country",intent.getStringExtra("country")).commit()){
                        failed=true;forgetRequest(this);cancel();stopConnection();return;
                    }
                    activeApplications=applications.policy;
                }
                try{
                    if(selection){reportControl(controlNow(null,false,false,gateway));}
                    else if(sync){
                        try(ControlIdentity identity=new ControlIdentityVault(this).load()){
                            com.google.gson.JsonObject enrolled=new ControlEnrollmentAndroid(this).read();
                            if(!"ENROLLED".equals(ControlJson.text(enrolled.get("phase")))||!identity.reference().equals(ControlJson.text(enrolled.get("device"))))
                                throw new java.io.IOException("Enrollment required");
                        }
                        if("FAILED".equals(controlNow(null,true)))return;
                        if(!stopping&&!closing){rnsEnabled=true;rnsWorker.execute(this::syncControl);}
                    } else if(intake){
                        if(stopping||closing)throw new java.io.IOException("Control intake cancelled");
                        reportControl(controlNow(ControlIntake.copy(incoming),false));
                    } else if(connectRequested && ("restricted".equals(requestedTransport)||"restricted-refresh".equals(requestedTransport))) {
                        if((getApplicationInfo().flags & android.content.pm.ApplicationInfo.FLAG_DEBUGGABLE)==0 || ControlMutationGate.managed(this))
                            throw new IllegalStateException("Unmanaged diagnostic only");
                        startRestricted(intent.getStringExtra("control"));
                    } else ControlStartup.run(connectRequested,()->ControlMutationGate.managed(this),
                        ()->controlNow(null,true),()->controlNow(null,true,true),
                        ()->{if(automatic)startAutomatic(intent.getStringExtra("country"));else start(Transport.parse(requestedTransport));});
                    if(engine==null&&!rnsEnabled&&!stopping&&!closing)stopConnection();
                }
                catch(Exception|LinkageError e){
                    if(connectRequested&&!automatic&&(stopping||closing)&&!failed){cancel();stopConnection();return;}
                    if(diagnosticFailure==ConnectionAttempts.Code.NONE)diagnosticFailure=engine==null?FriendsAccessAndroid.configurationCode(e):ConnectionAttempts.Code.INTERNAL;
                    failureMessage=AttemptView.message(diagnosticFailure);
                    if("restricted".equals(requestedTransport)||"restricted-refresh".equals(requestedTransport))RestrictedTunnelEngine.failure(this,e);
                    if(intake||sync||selection)reportControl("FAILED");failed=true;forgetRequest(this);cancel();stopConnection();
                }
            });
        });
        return restartMode();
    }
    private void syncControl(){
        if(!rnsEnabled||stopping||closing)return;
        ControlRnsAndroid transport=new ControlRnsAndroid(this);rnsCarrier=transport;
        try(ControlIdentity identity=new ControlIdentityVault(this).load()){
            transport.open();ControlCarrier carrier=new ControlCarrier(transport,identity,()->System.currentTimeMillis()/1000);
            ControlTransaction core=new ControlTransaction(controlJournal(identity),application(identity),()->System.currentTimeMillis()/1000,operationOwner);
            // flush() releases its journal monitor around each network request.
            core.flush(carrier);
            if(stopping||closing)return;
            byte[] raw=carrier.receive();
            if(stopping||closing)return;
            String result=control(raw,false).get();reportControl(result);
            if(!stopping&&!closing)core.flush(carrier);
        }catch(Exception|LinkageError unavailable){
            if(!stopping&&!closing)reportControl("UNAVAILABLE"); // Carrier outage must not stop a working VPN.
        }finally{
            try{transport.close();}catch(Exception|LinkageError ignored){}
            rnsCarrier=null;
            if(rnsEnabled&&!stopping&&!closing){try{rnsWorker.schedule(this::syncControl,60,TimeUnit.SECONDS);}catch(RejectedExecutionException closed){}}
        }
    }
    private ControlJournal controlJournal(ControlIdentity identity)throws Exception{
        String version=getPackageManager().getPackageInfo(getPackageName(),0).versionName;
        if(version==null)throw new java.io.IOException("Missing application version");
        version=version.split("-",2)[0];ControlProtocol.version(version);
        return new ControlJournal(new ControlJournalVault(this),identity,ControlTrust.anchor(this),version);
    }
    private static synchronized void reportControl(String result){controlOutcome=result;++controlResultId;}
    private void owned(Runnable action){
        try{ControlOperations.APP.session(operationOwner,action);}
        catch(ControlOperations.Stale ignored){/* Late callback belongs to a released service. */}
    }
    private void interruptWork(){stopping=true;cancelDataProbe();FriendsAccessAndroid configuration=configurationAccess;if(configuration!=null)configuration.cancel();AutomaticConnection connection=automaticConnection;if(connection!=null){connection.stopActor(diagnosticActor);connection.interrupt(ConnectivityOrchestrator.Failure.CANCELLED);}rnsEnabled=false;ControlRnsAndroid transport=rnsCarrier;if(transport!=null)transport.cancel();VpnHealth h=health;if(h!=null)h.cancel();ControlTrafficHealth c=controlHealth;if(c!=null)c.cancel();}
    private void cancelDataProbe(){VpnDataProbe probe=dataProbe;dataProbe=null;if(probe!=null)probe.close();}
    /** One check after connecting, later ones only on suspicion. The connection never waits for it. */
    private void measureData(){
        if(stopping||closing||engine==null||diagnosticAttempt.isEmpty())return;
        final long token=sessionId;
        if(dataSession!=token){cancelDataProbe();dataSession=token;transfers=new DataHealth();}
        transfers.failure(engine.normalFailure());
        if(dataProbe!=null||!transfers.begin(SystemClock.elapsedRealtime()))return;
        final String attempt=diagnosticAttempt,mode=activeTransport;final long begun=SystemClock.elapsedRealtime();
        try{
        final VpnDataProbe probe=new VpnDataProbe(this,vpnSource,applications.routesOwnUid(),DataHealth.addresses(connectionGateway,BuildConfig.VERSION_NAME));dataProbe=probe;
        if(stopping||closing||sessionId!=token){cancelDataProbe();return;}
        Diagnostics.attempt(this,attempt,ConnectionAttempts.Stage.DATA,mode,ConnectionAttempts.Result.STARTED,ConnectionAttempts.Code.NONE,ConnectionAttempts.Source.NONE,0,0);
        if(!probe.start(result->measured(probe,token,()->Diagnostics.dataAttempt(this,attempt,mode,result)),
            verdict->measured(probe,token,()->{dataProbe=null;dataChecked(attempt,mode,verdict,SystemClock.elapsedRealtime()-begun);}))){dataProbe=null;transfers.postpone();}
        }catch(Exception unavailable){dataProbe=null;Diagnostics.dataAttempt(this,attempt,mode,new DataTransferProbe.Result(DataTransferProbe.Outcome.ROUTE_UNAVAILABLE,0,0,0));}
    }
    private void measured(VpnDataProbe probe,long token,Runnable action){
        try{worker.execute(()->owned(()->{
            if(dataProbe==probe&&sessionId==token&&!stopping&&!closing&&engine!=null&&"on".equals(status))action.run();
        }));}catch(RejectedExecutionException closed){}
    }
    private void dataChecked(String attempt,String mode,DataHealth.Verdict verdict,long duration){
        transfers.finish(verdict);
        if(verdict==DataHealth.Verdict.INCONCLUSIVE)return;
        boolean frozen=verdict==DataHealth.Verdict.STALLED;
        if(frozen)Diagnostics.attempt(this,attempt,ConnectionAttempts.Stage.DATA,mode,ConnectionAttempts.Result.FAILED,ConnectionAttempts.Code.DATA_STALLED,ConnectionAttempts.Source.NONE,0,duration,engine.normalStats());
        if(automaticConnection!=null){automaticConnection.transferChecked(frozen);return;}
        if("restricted".equals(mode)||transferStalled==frozen)return;
        transferWarning(frozen);healthStatus=frozen?"unavailable":"ok";main.post(this::notifyState);
    }
    private void cancel(){
        // A frozen transfer was advice about the mode, not the reason why this session ends.
        if(transferStalled&&diagnosticFailure==ConnectionAttempts.Code.NONE)failed=false;
        transferStalled=false;
        if(failed&&diagnosticFailure==ConnectionAttempts.Code.NONE)diagnosticFailure=ConnectionAttempts.Code.INTERNAL;
        Diagnostics.terminated(this,diagnosticAttempt,activeTransport,failed?ConnectionAttempts.Result.FAILED:ConnectionAttempts.Result.CANCELLED,failed?diagnosticFailure:ConnectionAttempts.Code.CANCELLED,diagnosticActor,SystemClock.elapsedRealtime()-diagnosticStarted);
        Diagnostics.attemptState(this,diagnosticAttempt,failed?"FAILED":"DISCONNECTED");
        if(!automatic)Diagnostics.event(this,new ConnectivityOrchestrator.Event(failed?"connect_failed":"disconnected",requestedTransport,failed?(diagnosticFailure==ConnectionAttempts.Code.ACCESS_DENIED?ConnectivityOrchestrator.Failure.AUTH:ConnectivityOrchestrator.Failure.NETWORK):ConnectivityOrchestrator.Failure.CANCELLED,failed?ConnectivityOrchestrator.State.FAILED:ConnectivityOrchestrator.State.DISCONNECTED,SystemClock.elapsedRealtime()-diagnosticStarted));
        interruptWork();ConnectionTerminal.VPN.end(terminalAttempt,failed?ConnectionTerminal.Stage.FAILED:ConnectionTerminal.Stage.CANCELLED,false);status="disconnecting";healthStatus="off";
    }
    private void schedule(Runnable action,int seconds){if(!stopping&&!closing)pending=worker.schedule(()->owned(action),seconds,TimeUnit.SECONDS);}
    private boolean cleanup(){
        cancelDataProbe();if(networkWatcher!=null){networkWatcher.stop();networkWatcher=null;}
        FriendsAccessAndroid configuration=configurationAccess;if(configuration!=null)configuration.cancel();configurationAccess=null;
        managedExpiry=0;Runnable lease=leaseTask;if(lease!=null){main.removeCallbacks(lease);leaseTask=null;}ControlTrafficHealth c=controlHealth;if(c!=null)c.cancel();
        ++generation;sessionId=sessionCounter.incrementAndGet();vpnSource=null;substituteGateway=null;healthStatus="off";if(pending!=null)pending.cancel(false);if(health!=null){health.cancel();health=null;}
        try{if(engine!=null){engine.down();engine=null;}automaticConnection=null;
            if((closing||stopping)&&applications!=null&&activeApplications==applications.policy)activeApplications=null;
            return true;}
        catch(Exception|LinkageError e){failed=true;stopping=true;status="cleanup-required";main.post(this::notifyState);return false;}
    }
    private void startAutomatic(String country){
        final long token=++generation;sessionId=sessionCounter.incrementAndGet();
        AutomaticConnection connection=new AutomaticConnection(this,country,"telemost".equals(requestedTransport),event->{
            if(token!=generation||closing)return;
            transferWarning("transfer_stalled".equals(event.name));
            if("recovery_wait".equals(event.name))terminalAttempt=ConnectionTerminal.VPN.begin(ConnectionTerminal.Stage.RETRY_WAIT);
            if(token==generation&&!closing){
                if("restoration_attempted".equals(event.name))terminalAttempt=ConnectionTerminal.VPN.begin(ConnectionTerminal.Stage.RESTORING);
                ConnectionTerminal.VPN.event(terminalAttempt,event);
            }
            if("restoration_attempted".equals(event.name)){sessionId=sessionCounter.incrementAndGet();vpnSource=null;}
            if(event.state!=ConnectivityOrchestrator.State.CONNECTED){cancelDataProbe();cancelRenewal();}
            switch(event.state){
                case CONNECTED:observedGateway=TechnicalMetadataSnapshot.gateway(substituteGateway==null?country:substituteGateway);status="on";healthStatus=transferStalled?"unavailable":"ok";measureData();break;
                case RESTORING:status="restoring";healthStatus="checking";break;
                case FAILED:status="failed";healthStatus="unavailable";failed=true;failureMessage=AttemptView.message(AttemptView.reason(Diagnostics.latestAttempt(this)));forgetRequest(this);break;
                case DISCONNECTED:status="disconnecting";healthStatus="off";break;
                case DISCONNECTING:status="disconnecting";break;
                default:status="connecting";healthStatus="checking";
            }
            main.post(this::notifyState);
        },applications).observed(diagnosticAttempt);
        automaticConnection=connection;engine=connection;
        if(stopping||closing)connection.interrupt(ConnectivityOrchestrator.Failure.CANCELLED);
        watchNetwork(token);
        connection.up(getSharedPreferences("connectivity",MODE_PRIVATE).getString("preferred",null));
        if(stopping||closing){stopConnection();return;}
        if(connection.needsPolling())schedule(()->automaticHealth(token,connection),5);
    }
    private void automaticHealth(long token,AutomaticConnection connection){
        if(token!=generation||stopping||closing||engine!=connection)return;
        connection.poll();
        if(connection.connected()){if(connection.answering()){measureData();renewConfiguration();renewMeshSettings();}else transfers.suspect();}
        if(connection.needsPolling())schedule(()->automaticHealth(token,connection),5);
    }
    private void start(Transport type)throws Exception{
        ConnectionTerminal.VPN.add(terminalAttempt,ConnectionTerminal.transport(type.id));
        String raw;
        if(!controlApplying&&connectionGateway!=null&&(type==Transport.AWG||type==Transport.TCP)){
            FriendsAccessAndroid request=new FriendsAccessAndroid(this,SystemClock.elapsedRealtime()+30000).observed(diagnosticAttempt,type.id);configurationAccess=request;
            raw=request.sessionProfiles(connectionGateway,()->configurationDenied(request)).get(type);
        }else raw=new ProfileStore(this,type).load();
        String profile=ProfileValidator.validate(raw,type);
        if(stopping||closing){stopConnection();return;}
        activeTransport=type.id;status="connecting";main.post(this::notifyState);
        source=type==Transport.TCP?"10.79.0.2":org.amnezia.awg.config.Config.parse(new java.io.ByteArrayInputStream(profile.getBytes(java.nio.charset.StandardCharsets.UTF_8))).getInterface().getAddresses().stream().filter(a->a.getAddress() instanceof java.net.Inet4Address).findFirst().orElseThrow(()->new IllegalArgumentException("IPv4 required")).getAddress().getHostAddress();
        final long token=++generation;sessionId=sessionCounter.incrementAndGet();vpnSource=source;healthStatus="checking";
        engine=TunnelEngine.create(this,type,up->{if(!up&&token==generation&&!stopping&&!closing){cancel();worker.execute(()->owned(this::stopConnection));}},applications);
        final long readinessDeadline=SystemClock.elapsedRealtime()+NormalReadiness.MANUAL_TIMEOUT_MS;
        Diagnostics.attempt(this,diagnosticAttempt,ConnectionAttempts.Stage.ENGINE,type.id,ConnectionAttempts.Result.STARTED,ConnectionAttempts.Code.NONE,ConnectionAttempts.Source.NONE,0,0);
        if(!controlApplying)Diagnostics.event(this,new ConnectivityOrchestrator.Event("candidate_attempted",type.id,null,ConnectivityOrchestrator.State.CONNECTING,SystemClock.elapsedRealtime()-diagnosticStarted));
        engine.up(profile);
        Diagnostics.attempt(this,diagnosticAttempt,ConnectionAttempts.Stage.ENGINE,type.id,ConnectionAttempts.Result.OK,ConnectionAttempts.Code.NONE,ConnectionAttempts.Source.NONE,0,SystemClock.elapsedRealtime()-(readinessDeadline-NormalReadiness.MANUAL_TIMEOUT_MS));
        observedGateway=TechnicalMetadataSnapshot.gateway(connectionGateway);
        if(stopping||closing){stopConnection();return;}
        health=new VpnHealth(this,applications.routesOwnUid()?null:engine::probeDns);
        if(!automatic&&!controlApplying){
            Diagnostics.attempt(this,diagnosticAttempt,ConnectionAttempts.Stage.HANDSHAKE,type.id,ConnectionAttempts.Result.STARTED,ConnectionAttempts.Code.NONE,ConnectionAttempts.Source.NONE,0,0);
            try{NormalReadiness.await(new NormalReadiness.Probe(){
                public long now(){return SystemClock.elapsedRealtime();}
                public boolean cancelled(){return token!=generation||stopping||closing;}
                public boolean dns(long until){boolean good=health.check(source,until);Diagnostics.dns(ConnectionService.this,good);return good;}
                public boolean handshake(){return engine.handshakeConfirmed();}
                public boolean handshakeNeedsDns(){return type==Transport.TCP;}
                public void dnsStarted(){Diagnostics.attempt(ConnectionService.this,diagnosticAttempt,ConnectionAttempts.Stage.DNS,type.id,ConnectionAttempts.Result.STARTED,ConnectionAttempts.Code.NONE,ConnectionAttempts.Source.NONE,0,0);}
                public void dnsResult(boolean good,long duration){Diagnostics.attempt(ConnectionService.this,diagnosticAttempt,ConnectionAttempts.Stage.DNS,type.id,good?ConnectionAttempts.Result.OK:ConnectionAttempts.Result.FAILED,ConnectionAttempts.Code.NONE,ConnectionAttempts.Source.NONE,0,duration);}
                public void accepted(long duration){Diagnostics.attempt(ConnectionService.this,diagnosticAttempt,ConnectionAttempts.Stage.HANDSHAKE,type.id,ConnectionAttempts.Result.OK,ConnectionAttempts.Code.NONE,ConnectionAttempts.Source.NONE,0,duration,engine.normalStats());}
                public void pause(long millis)throws InterruptedException{Thread.sleep(millis);}
            },readinessDeadline);}catch(java.io.IOException unavailable){
                if(!stopping&&!closing){
                    diagnosticFailure=type!=Transport.TCP&&engine.handshakeConfirmed()?ConnectionAttempts.Code.DNS_FAILED:ConnectionAttempts.Code.SERVER_NO_REPLY;
                    ConnectionAttempts.Code nativeCode=engine.normalFailure();if(nativeCode!=ConnectionAttempts.Code.NONE)diagnosticFailure=nativeCode;
                    Diagnostics.attempt(this,diagnosticAttempt,diagnosticFailure==ConnectionAttempts.Code.DNS_FAILED?ConnectionAttempts.Stage.DNS:ConnectionAttempts.Stage.HANDSHAKE,type.id,ConnectionAttempts.Result.FAILED,diagnosticFailure,ConnectionAttempts.Source.NONE,0,SystemClock.elapsedRealtime()-(readinessDeadline-NormalReadiness.MANUAL_TIMEOUT_MS),engine.normalStats());
                }
                throw unavailable;
            }
            Diagnostics.attemptState(this,diagnosticAttempt,"CONNECTED");
            Diagnostics.event(this,new ConnectivityOrchestrator.Event("candidate_succeeded",type.id,null,ConnectivityOrchestrator.State.CONNECTED,SystemClock.elapsedRealtime()-diagnosticStarted));
            status="on";healthStatus="ok";ConnectionTerminal.VPN.end(terminalAttempt,ConnectionTerminal.Stage.VPN_READY,true);main.post(this::notifyState);
            measureData();
        }
        if(!controlApplying){watchNetwork(token);schedule(()->probe(token),15);}
    }
    private void watchNetwork(long token){
        if(networkWatcher!=null)networkWatcher.stop();
        networkWatcher=new NetworkWatcher(this,available->{
            cancelDataProbe(); // It would still measure the previous network.
            if(stopping||closing)return;
            try{worker.execute(()->owned(()->networkChanged(token,available)));}catch(RejectedExecutionException closed){}
        });
        networkWatcher.start();
    }
    private void networkChanged(long token,boolean available){
        if(token!=generation||stopping||closing||engine==null)return;
        if(available)transfers.networkChanged();
        if(automaticConnection!=null){automaticConnection.networkChanged(available);return;}
        if(!available||health==null)return;
        final long started=SystemClock.elapsedRealtime();
        Diagnostics.attempt(this,diagnosticAttempt,ConnectionAttempts.Stage.HANDSHAKE,activeTransport,ConnectionAttempts.Result.STARTED,ConnectionAttempts.Code.NETWORK_CHANGED,ConnectionAttempts.Source.NONE,0,0);
        // The TUN stays up all the time, so nothing leaves the phone outside the VPN meanwhile.
        engine.networkChanged();transferWarning(false);
        healthStatus="checking";main.post(this::notifyState);
        boolean recovered=true;
        try{NormalReadiness.await(new NormalReadiness.Probe(){
            public long now(){return SystemClock.elapsedRealtime();}
            public boolean cancelled(){return token!=generation||stopping||closing;}
            public boolean dns(long until){return health.check(source,until);}
            public boolean handshake(){return true;} // The existing keys stay valid on another network.
            public void pause(long millis)throws InterruptedException{Thread.sleep(millis);}
        },started+NormalReadiness.MANUAL_TIMEOUT_MS);}
        catch(java.io.IOException unavailable){recovered=false;}
        catch(InterruptedException interrupted){Thread.currentThread().interrupt();return;}
        if(token!=generation||stopping||closing)return;
        Diagnostics.attempt(this,diagnosticAttempt,ConnectionAttempts.Stage.DNS,activeTransport,recovered?ConnectionAttempts.Result.OK:ConnectionAttempts.Result.FAILED,recovered?ConnectionAttempts.Code.NONE:ConnectionAttempts.Code.SERVER_NO_REPLY,ConnectionAttempts.Source.NONE,0,SystemClock.elapsedRealtime()-started,engine.normalStats());
        healthStatus=recovered?"ok":"unavailable";main.post(this::notifyState);
    }
    /** Advice in the existing status text; the tunnel and the chosen mode stay as they are. */
    private void transferWarning(boolean stalled){
        if(stalled==transferStalled||stopping||diagnosticFailure!=ConnectionAttempts.Code.NONE)return;
        transferStalled=stalled;failed=stalled;if(stalled)failureMessage=AttemptView.message(ConnectionAttempts.Code.DATA_STALLED);
    }
    /** The VPN answers, so the settings server can be asked through it even when it is out of reach directly.
     * AWG and TCP use the result on their next start; this session stays as it is.
     */
    private void renewConfiguration(){
        final String source=vpnSource,country=connectionGateway,attempt=diagnosticAttempt;
        if(!renewal.due()||stopping||closing||source==null||country==null)return;
        // The request made at the start of this session may still be waiting for a direct answer.
        final AutomaticConnection connection=automaticConnection;final FriendsAccessAndroid first=configurationAccess;
        if(first!=null&&first.refreshingConfiguration()||connection!=null&&connection.refreshingConfiguration())return;
        final long begun=SystemClock.elapsedRealtime();
        final FriendsAccessAndroid request=new FriendsAccessAndroid(this,begun+ConfigurationRenewal.BUDGET_MS).throughTunnel(source);
        configurationAccess=request;if(stopping||closing)return;
        renewal.start(()->{
            if(!applications.routesOwnUid())return null; // This phone keeps the application outside its VPN.
            try{
                if(request.renewConfiguration(country))renewalNote(attempt,ConnectionAttempts.Stage.CONFIG_SAVE,ConnectionAttempts.Result.OK,request,begun);
            }catch(FriendsAccessAndroid.Denied refused){
                // The refusal is saved like any other. An explicit MESH session is checked by its own gateway.
                if(connection==null)configurationDenied(request);
                else if(!"telemost".equals(requestedTransport))connection.interrupt(ConnectivityOrchestrator.Failure.AUTH);
            }catch(Exception|LinkageError unavailable){
                // Not a failure of the running session, so it must not become the reason of a later one.
                if(!renewalNoted&&!stopping&&!closing){renewalNoted=true;renewalNote(attempt,ConnectionAttempts.Stage.CONFIG_FETCH,ConnectionAttempts.Result.SKIPPED,request,begun);}
                throw unavailable;
            }
            return null;
        });
    }
    /** The next network may let only allowed sites through. MESH works there, but only with settings that the phone has kept. */
    private void renewMeshSettings(){
        if(!meshRenewal.due()||stopping||closing||connectionGateway==null||!GatewayPicker.meshSupported(connectionGateway))return;
        meshRenewal.start(()->{FriendsRestricted.keep(this);return null;});
    }
    private void renewalNote(String attempt,ConnectionAttempts.Stage stage,ConnectionAttempts.Result result,FriendsAccessAndroid request,long begun){
        Diagnostics.attempt(this,attempt,stage,"awg",result,ConnectionAttempts.Code.NONE,ConnectionAttempts.Source.SERVER,request.configurationStatus(),SystemClock.elapsedRealtime()-begun);
    }
    private void cancelRenewal(){FriendsAccessAndroid request=configurationAccess;if(request!=null)request.cancel();}
    private void configurationDenied(FriendsAccessAndroid request){
        if(configurationAccess!=request||stopping||closing)return;
        failed=true;diagnosticFailure=ConnectionAttempts.Code.ACCESS_DENIED;failureMessage=AttemptView.message(diagnosticFailure);forgetRequest(this);ConnectionTerminal.VPN.end(terminalAttempt,ConnectionTerminal.Stage.AUTH,false);
        Diagnostics.attempt(this,diagnosticAttempt,ConnectionAttempts.Stage.TERMINATED,requestedTransport,ConnectionAttempts.Result.FAILED,diagnosticFailure,ConnectionAttempts.Source.NONE,0,SystemClock.elapsedRealtime()-diagnosticStarted);
        Diagnostics.attemptState(this,diagnosticAttempt,"FAILED");
        Diagnostics.event(this,new ConnectivityOrchestrator.Event("connect_failed",requestedTransport,ConnectivityOrchestrator.Failure.AUTH,ConnectivityOrchestrator.State.FAILED,SystemClock.elapsedRealtime()-diagnosticStarted));
        interruptWork();status="failed";healthStatus="unavailable";main.post(this::notifyState);
        try{worker.execute(()->owned(this::stopConnection));}catch(RejectedExecutionException closed){}
    }
    private void startRestricted(String control)throws Exception{
        ConnectionTerminal.VPN.add(terminalAttempt,ConnectionTerminal.Stage.TELEMOST);
        final long token=++generation;sessionId=sessionCounter.incrementAndGet();activeTransport="restricted";
        RestrictedTunnelEngine restricted=new RestrictedTunnelEngine(this,()->stopping||closing,up->{
            if(!up&&token==generation&&!stopping&&!closing){cancel();worker.execute(()->owned(this::stopConnection));}
        },applications).observed(diagnosticAttempt);
        engine=restricted;
        boolean refresh="restricted-refresh".equals(requestedTransport);
        if(refresh&&(control==null||!control.startsWith("https://")))throw new IllegalArgumentException("Preparation endpoint required");
        restricted.up(refresh?control:"");
        if(refresh||stopping||closing){stopConnection();return;}
        vpnSource="10.79.0.2";
        status="on";healthStatus="ok";ConnectionTerminal.VPN.end(terminalAttempt,ConnectionTerminal.Stage.VPN_READY,true);main.post(this::notifyState);
        measureData();
        schedule(()->restrictedHealth(token,restricted),5);
    }
    private void restrictedHealth(long token,RestrictedTunnelEngine restricted){
        if(token!=generation||stopping||closing||engine!=restricted)return;
        if(!restricted.healthy()){failed=true;status="on";healthStatus="unavailable";main.post(this::notifyState);}
        try{restricted.evidence();}catch(Exception ignored){}
        schedule(()->restrictedHealth(token,restricted),15);
    }
    private void probe(long token){
        if(token!=generation||stopping||closing)return;
        if(managedExpiry>0&&System.currentTimeMillis()/1000>=managedExpiry){cancel();stopConnection();return;}
        boolean good=health.check(source);
        if(token!=generation||stopping||closing)return;
        if(good){measureData();renewConfiguration();renewMeshSettings();}else transfers.suspect();
        healthStatus=good&&!transferStalled?"ok":"unavailable";
        status="on";
        main.post(this::notifyState);
        schedule(()->probe(token),good?15:5);
    }
    private void armLease(long expiry){
        Runnable previous=leaseTask;if(previous!=null)main.removeCallbacks(previous);
        leaseTask=null;if(expiry==0)return;final long token=generation;
        Runnable expire=()->{
            if(token!=generation||managedExpiry!=expiry||stopping||closing)return;
            cancel();try{worker.execute(()->owned(this::stopConnection));}catch(RejectedExecutionException closed){}
        };
        leaseTask=expire;main.postDelayed(expire,Math.max(0,expiry-System.currentTimeMillis()/1000)*1000);
    }
    private void controlWorker(){
        if(Thread.currentThread()!=workerThread)throw new IllegalStateException("Control requires service worker");
        ControlOperations.APP.requireOwner(operationOwner);
    }
    private ControlApplication application(ControlIdentity identity){
        return new ControlApplication(new ControlApplication.Host(){
            public com.google.gson.JsonObject capture()throws Exception{
                controlWorker();com.google.gson.JsonObject saved=new com.google.gson.JsonObject(),profiles=new com.google.gson.JsonObject();
                for(Transport type:Transport.values()){
                    ProfileStore store=new ProfileStore(ConnectionService.this,type);
                    profiles.addProperty(type.id,store.present()?store.load():null);
                }
                saved.addProperty("schema",1);saved.add("profiles",profiles);
                saved.addProperty("active",engine==null?null:activeTransport);saved.addProperty("lease",engine==null?0:managedExpiry);return saved;
            }
            public void validate(String transport,String profile)throws Exception{
                controlWorker();Transport type=Transport.parse(transport);ProfileValidator.validate(profile,type);
                if(type!=Transport.TCP)org.amnezia.awg.config.Config.parse(new java.io.ByteArrayInputStream(profile.getBytes(java.nio.charset.StandardCharsets.UTF_8)));
            }
            public void stop()throws Exception{controlWorker();if(!cleanup())throw new java.io.IOException("VPN cleanup failed");}
            public void save(String transport,String profile)throws Exception{
                controlWorker();new ProfileStore(ConnectionService.this,Transport.parse(transport)).restoreOwned(operationOwner,profile);
            }
            public void start(String transport,long expiry)throws Exception{
                controlWorker();if(cancelled()||(expiry>0&&System.currentTimeMillis()/1000>=expiry))throw new java.io.IOException("Control start no longer permitted");
                automatic=false;requestedTransport=transport;ConnectionService.this.start(Transport.parse(transport));managedExpiry=expiry;armLease(expiry);
                if(cancelled()||engine==null)throw new java.io.IOException("Control start interrupted");
            }
            public boolean healthy(){
                controlWorker();ControlTrafficHealth check=new ControlTrafficHealth(ConnectionService.this);controlHealth=check;
                try{return !cancelled()&&check.check(source)&&!cancelled();}finally{check.cancel();controlHealth=null;}
            }
            public boolean cancelled(){return stopping||closing||VpnService.prepare(ConnectionService.this)!=null;}
        },identity,()->getSharedPreferences("gateway-selection",MODE_PRIVATE).getString("gateway",""));
    }
    /** Internal dispatch only. Trust comes from the packaged offline anchor, never an Intent.
     * Service startup supports explicit local signed-file intake. Network carrier remains separate.
     */
    CompletableFuture<String> control(byte[] envelope,boolean recoveryOnly){
        CompletableFuture<String> result=new CompletableFuture<>();
        if(!recoveryOnly&&(envelope==null||envelope.length>65536)){
            result.completeExceptionally(new IllegalArgumentException("Invalid control input"));return result;
        }
        final byte[] raw=envelope==null?null:envelope.clone();
        try{worker.execute(()->{
            try{ControlOperations.APP.session(operationOwner,()->{
                try{result.complete(controlNow(raw,recoveryOnly));}
                catch(Exception|LinkageError failure){failed=true;cancel();stopConnection();result.completeExceptionally(failure);}
            });}catch(ControlOperations.Stale stale){result.completeExceptionally(stale);}
        });}catch(RejectedExecutionException closed){result.completeExceptionally(closed);}
        return result;
    }
    private String controlNow(byte[] raw,boolean recoveryOnly)throws Exception{
        return controlNow(raw,recoveryOnly,false);
    }
    private String controlNow(byte[] raw,boolean recoveryOnly,boolean resume)throws Exception{
        return controlNow(raw,recoveryOnly,resume,null);
    }
    private String controlNow(byte[] raw,boolean recoveryOnly,boolean resume,String gateway)throws Exception{
        controlWorker();
        if(gateway!=null&&(stopping||closing))throw new java.io.IOException("Gateway selection cancelled");
        controlApplying=true;if(pending!=null)pending.cancel(false);
        try(ControlIdentity identity=new ControlIdentityVault(this).load()){
            ControlJournal journal=controlJournal(identity);
            ControlTransaction core=new ControlTransaction(journal,application(identity),()->System.currentTimeMillis()/1000,operationOwner);
            String outcome;
            if(gateway!=null)outcome=ControlSelection.select(core,identity,new ControlEnrollmentAndroid(this).read(),gateway,()->engine!=null);
            else if(resume)outcome=core.resume();
            else if(recoveryOnly)outcome=core.recover();
            else outcome=ControlIntake.apply(core,identity,new ControlEnrollmentAndroid(this).read(),raw,()->engine!=null);
            if(outcome.equals("FAILED")){failed=true;cancel();stopConnection();}
            // Presentation cache only. Journal remains authoritative after process death.
            com.google.gson.JsonObject record=journal.read();
            if(record.has("selected_gateway"))getSharedPreferences("gateway-selection",MODE_PRIVATE).edit()
                .putString("gateway",record.get("selected_gateway").isJsonNull()?"":ControlJson.text(record.get("selected_gateway"))).apply();
            return outcome;
        }
        finally{
            controlApplying=false;
            if(engine!=null&&!stopping&&!closing){status="on";long token=generation;schedule(()->probe(token),1);main.post(this::notifyState);}
        }
    }
    private void stopConnection(){if(cleanup())main.post(()->{if(!closing)stopSelf();});}
    private Notification notification(){
        NotificationManager manager=getSystemService(NotificationManager.class);
        manager.createNotificationChannel(new NotificationChannel("vpn",getString(R.string.notification),NotificationManager.IMPORTANCE_LOW));
        PendingIntent open=PendingIntent.getActivity(this,0,getPackageManager().getLaunchIntentForPackage(getPackageName()),PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);
        PendingIntent stop=PendingIntent.getService(this,1,new Intent(this,ConnectionService.class).setAction("disconnect"),PendingIntent.FLAG_IMMUTABLE|PendingIntent.FLAG_UPDATE_CURRENT);
        return new Notification.Builder(this,"vpn").setSmallIcon(R.drawable.ic_shield).setContentTitle(getString(R.string.notification))
            .setContentText(automatic?getString(status.equals("on")?R.string.on:status.equals("restoring")?R.string.restoring:status.equals("failed")?R.string.unable_connect:R.string.connecting):activeTransport.toUpperCase(java.util.Locale.ROOT)+" · "+getString(status.equals("on")?(healthStatus.equals("unavailable")?R.string.health_unavailable:R.string.on):R.string.connecting)).setContentIntent(open)
            .setOngoing(true).setOnlyAlertOnce(true).addAction(new Notification.Action.Builder(null,getString(R.string.disconnect),stop).build()).build();
    }
    private void notifyState(){TechnicalMetadataUpload.changed(this);if(!closing)getSystemService(NotificationManager.class).notify(1,notification());}
    @Override public void onDestroy(){
        if(engine!=null&&!stopping&&!closing)diagnosticActor=ConnectionAttempts.Actor.SYSTEM;
        closing=true;rnsEnabled=false;ControlRnsAndroid transport=rnsCarrier;if(transport!=null)transport.cancel();rnsWorker.shutdownNow();
        interruptWork();
        worker.execute(()->{
            if(claimed)owned(()->{cancel();if(cleanup()){ControlOperations.APP.release(operationOwner);claimed=false;status="off";}});
            else unclaimedOff();
        });
        worker.shutdown();stopForeground(STOP_FOREGROUND_REMOVE);super.onDestroy();
    }
    @Override public IBinder onBind(Intent intent){return null;}
}
