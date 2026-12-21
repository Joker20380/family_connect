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
    private String connectionGateway;
    private volatile AutomaticConnection automaticConnection;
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
    private final java.util.concurrent.atomic.AtomicBoolean selectingGateway=new java.util.concurrent.atomic.AtomicBoolean();
    private volatile VpnHealth health;
    private ScheduledFuture<?> pending;
    private String source;
    @Override public void onCreate(){super.onCreate();ControlOperations.APP.beginAttempt(operationOwner);TechnicalMetadataUpload.start(this);}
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
        return new Intent(this,ConnectionService.class).setAction("connect").putExtra("transport",transport).putExtra("country",saved.getString("country",null)).putExtra("resume-app-policy",true);
    }
    @Override public int onStartCommand(Intent incomingIntent,int flags,int startId){
        final Intent intent=incomingIntent==null?resumeRequest():incomingIntent;
        if(intent==null){stopSelf();return START_NOT_STICKY;}
        startForeground(1,notification());
        if("disconnect".equals(intent.getAction())){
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
                connectionGateway=intent.getStringExtra("country");observedGateway="UNKNOWN";
                automatic="auto".equals(requestedTransport)||"telemost".equals(requestedTransport);
                terminalAttempt=ConnectionTerminal.VPN.begin(ConnectionTerminal.Stage.PREPARING);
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
    private void interruptWork(){stopping=true;AutomaticConnection connection=automaticConnection;if(connection!=null)connection.interrupt(ConnectivityOrchestrator.Failure.CANCELLED);rnsEnabled=false;ControlRnsAndroid transport=rnsCarrier;if(transport!=null)transport.cancel();VpnHealth h=health;if(h!=null)h.cancel();ControlTrafficHealth c=controlHealth;if(c!=null)c.cancel();}
    private void cancel(){interruptWork();ConnectionTerminal.VPN.end(terminalAttempt,failed?ConnectionTerminal.Stage.FAILED:ConnectionTerminal.Stage.CANCELLED,false);status="disconnecting";healthStatus="off";}
    private void schedule(Runnable action,int seconds){if(!stopping&&!closing)pending=worker.schedule(()->owned(action),seconds,TimeUnit.SECONDS);}
    private boolean cleanup(){
        sampleAwg("BEFORE_CLOSE");
        managedExpiry=0;Runnable lease=leaseTask;if(lease!=null){main.removeCallbacks(lease);leaseTask=null;}ControlTrafficHealth c=controlHealth;if(c!=null)c.cancel();
        ++generation;sessionId=sessionCounter.incrementAndGet();vpnSource=null;healthStatus="off";if(pending!=null)pending.cancel(false);if(health!=null){health.cancel();health=null;}
        try{if(engine!=null){engine.down();engine=null;}automaticConnection=null;
            if((closing||stopping)&&applications!=null&&activeApplications==applications.policy)activeApplications=null;
            return true;}
        catch(Exception|LinkageError e){failed=true;stopping=true;status="cleanup-required";main.post(this::notifyState);return false;}
    }
    private void startAutomatic(String country){
        final long token=++generation;sessionId=sessionCounter.incrementAndGet();
        AutomaticConnection connection=new AutomaticConnection(this,country,"telemost".equals(requestedTransport),event->{
            if(token!=generation||closing)return;
            if("recovery_wait".equals(event.name))terminalAttempt=ConnectionTerminal.VPN.begin(ConnectionTerminal.Stage.RETRY_WAIT);
            if(token==generation&&!closing){
                if("restoration_attempted".equals(event.name))terminalAttempt=ConnectionTerminal.VPN.begin(ConnectionTerminal.Stage.RESTORING);
                ConnectionTerminal.VPN.event(terminalAttempt,event);
            }
            if("restoration_attempted".equals(event.name)){sessionId=sessionCounter.incrementAndGet();vpnSource=null;}
            switch(event.state){
                case CONNECTED:observedGateway=TechnicalMetadataSnapshot.gateway(country);status="on";healthStatus="ok";break;
                case RESTORING:status="restoring";healthStatus="checking";break;
                case FAILED:status="failed";healthStatus="unavailable";failed=true;forgetRequest(this);break;
                case DISCONNECTED:status="disconnecting";healthStatus="off";break;
                case DISCONNECTING:status="disconnecting";break;
                default:status="connecting";healthStatus="checking";
            }
            main.post(this::notifyState);
        },applications);
        automaticConnection=connection;engine=connection;
        if(stopping||closing)connection.interrupt(ConnectivityOrchestrator.Failure.CANCELLED);
        connection.up(getSharedPreferences("connectivity",MODE_PRIVATE).getString("preferred",null));
        if(stopping||closing){stopConnection();return;}
        if(connection.needsPolling())schedule(()->automaticHealth(token,connection),5);
    }
    private void automaticHealth(long token,AutomaticConnection connection){
        if(token!=generation||stopping||closing||engine!=connection)return;
        connection.poll();
        if(connection.needsPolling())schedule(()->automaticHealth(token,connection),5);
    }
    private void start(Transport type)throws Exception{
        ConnectionTerminal.VPN.add(terminalAttempt,ConnectionTerminal.transport(type.id));
        String profile=ProfileValidator.validate(new ProfileStore(this,type).load(),type);
        if(stopping||closing){stopConnection();return;}
        activeTransport=type.id;status="connecting";main.post(this::notifyState);
        source=type==Transport.TCP?"10.79.0.2":org.amnezia.awg.config.Config.parse(new java.io.ByteArrayInputStream(profile.getBytes(java.nio.charset.StandardCharsets.UTF_8))).getInterface().getAddresses().stream().filter(a->a.getAddress() instanceof java.net.Inet4Address).findFirst().orElseThrow(()->new IllegalArgumentException("IPv4 required")).getAddress().getHostAddress();
        final long token=++generation;sessionId=sessionCounter.incrementAndGet();vpnSource=source;healthStatus="checking";
        engine=TunnelEngine.create(this,type,up->{if(!up&&token==generation&&!stopping&&!closing){cancel();worker.execute(()->owned(this::stopConnection));}},applications);
        engine.up(profile);
        observedGateway=TechnicalMetadataSnapshot.gateway(connectionGateway);
        if(stopping||closing){stopConnection();return;}
        health=new VpnHealth(this,applications.routesOwnUid()?null:engine::probeDns);if(!controlApplying)schedule(()->probe(token),1);
        sampleAwg("STARTED");
        if(!automatic&&!controlApplying){status="on";ConnectionTerminal.VPN.end(terminalAttempt,ConnectionTerminal.Stage.VPN_READY,true);main.post(this::notifyState);}
    }
    private void startRestricted(String control)throws Exception{
        ConnectionTerminal.VPN.add(terminalAttempt,ConnectionTerminal.Stage.TELEMOST);
        final long token=++generation;sessionId=sessionCounter.incrementAndGet();activeTransport="restricted";
        RestrictedTunnelEngine restricted=new RestrictedTunnelEngine(this,()->stopping||closing,up->{
            if(!up&&token==generation&&!stopping&&!closing){cancel();worker.execute(()->owned(this::stopConnection));}
        },applications);
        engine=restricted;
        boolean refresh="restricted-refresh".equals(requestedTransport);
        if(refresh&&(control==null||!control.startsWith("https://")))throw new IllegalArgumentException("Preparation endpoint required");
        restricted.up(refresh?control:"");
        if(refresh||stopping||closing){stopConnection();return;}
        status="on";healthStatus="ok";ConnectionTerminal.VPN.end(terminalAttempt,ConnectionTerminal.Stage.VPN_READY,true);main.post(this::notifyState);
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
        healthStatus=good?"ok":"unavailable";
        sampleAwg("HEALTH");
        status="on";
        main.post(this::notifyState);
        schedule(()->probe(token),good?15:5);
    }
    private void sampleAwg(String phase){
        try{
            if(engine==null||!"awg".equals(activeTransport))return;
            com.google.gson.JsonObject sample=engine.awgDiagnostic(System.currentTimeMillis(),android.os.SystemClock.elapsedRealtime());
            if(sample==null)return;
            sample.addProperty("phase",AwgDiagnosticSample.choice(phase,"STARTED","HEALTH","BEFORE_CLOSE"));
            sample.addProperty("gateway",TechnicalMetadataSnapshot.gateway(connectionGateway));
            sample.addProperty("dns_health",AwgDiagnosticSample.choice(healthStatus,"ok","unavailable","checking","off"));
            sample.addProperty("vpn_network_status","UNAVAILABLE");
            AwgNetworkObservation.attach(sample,false,false,0,System.currentTimeMillis(),android.os.SystemClock.elapsedRealtime());
            try{
                android.net.Network network=health==null?null:health.find(source);
                android.net.ConnectivityManager manager=getSystemService(android.net.ConnectivityManager.class);
                android.net.NetworkCapabilities before=network==null?null:manager.getNetworkCapabilities(network);
                android.net.LinkProperties links=network==null?null:manager.getLinkProperties(network);
                if(links!=null){
                    java.util.List<String> routes=new java.util.ArrayList<>(),dns=new java.util.ArrayList<>();
                    for(android.net.RouteInfo entry:links.getRoutes())routes.add(entry.getDestination().toString());
                    for(java.net.InetAddress entry:links.getDnsServers())dns.add(entry.getHostAddress());
                    if(network.equals(health.find(source))){
                        sample.add("vpn_routes",AwgDiagnosticSample.networkValues(routes,true));sample.add("vpn_dns",AwgDiagnosticSample.networkValues(dns,false));
                        sample.addProperty("vpn_network_status","OBSERVED");
                    }else sample.addProperty("vpn_network_status","CHANGED");
                }
                android.net.NetworkCapabilities after=network==null?null:manager.getNetworkCapabilities(network);
                boolean own=before!=null&&before.hasTransport(android.net.NetworkCapabilities.TRANSPORT_VPN);
                boolean stable=own&&before.equals(after)&&network.equals(health.find(source));
                int mask=before==null?0:(before.hasTransport(android.net.NetworkCapabilities.TRANSPORT_WIFI)?1:0)
                    |(before.hasTransport(android.net.NetworkCapabilities.TRANSPORT_CELLULAR)?2:0)
                    |(before.hasTransport(android.net.NetworkCapabilities.TRANSPORT_ETHERNET)?4:0);
                AwgNetworkObservation.attach(sample,own,stable,mask,System.currentTimeMillis(),android.os.SystemClock.elapsedRealtime());
            }catch(Exception unavailable){}
            Diagnostics.awg(this,sample);
        }catch(Exception|LinkageError unavailable){}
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
