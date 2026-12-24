package com.familyconnect.app;

import android.content.Context;
import java.util.Arrays;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

final class FriendsRestricted {
    private static final class Selection {
        final boolean attempted;
        private final byte[] response;
        private final boolean availabilityFailure;
        private final com.google.gson.JsonObject diagnostic;
        Selection(boolean attempted,byte[] response,boolean availabilityFailure,ReadinessFetchTrace trace){this.attempted=attempted;this.response=response==null?null:response.clone();this.availabilityFailure=availabilityFailure;diagnostic=trace.json();}
        byte[] copy()throws ConnectivityOrchestrator.Rejected{return RestrictedBootstrap.select(response,availabilityFailure);}
        /** What the server has sent. Without an answer the response is the copy that the phone keeps. */
        byte[] newer(){return availabilityFailure||response==null?null:response.clone();}
    }
    private static final class Scope {
        CompletableFuture<Selection> running;
        final AtomicBoolean reconciled=new AtomicBoolean();
        /** When the settings server last sent settings for this gateway. */
        volatile long answeredAt;
        volatile String refresh="NOT_ATTEMPTED";
        volatile boolean denied;
        volatile OwnerPrewarmReceipt observation;
        volatile ReadinessFetchTrace trace;
    }
    private static final Scope primary=new Scope(),secondary=new Scope();
    /** When the settings server, which is one for both gateways, was last out of reach. */
    private static volatile long silentAt;
    private static Scope scope(String gateway){return RestrictedGateway.PRIMARY.equals(RestrictedGateway.target(gateway))?primary:secondary;}
    static boolean denied(String gateway){return scope(gateway).denied;}
    static RestrictedCache cache(Context context,ControlIdentity identity)throws Exception{
        return cache(context,identity,null);
    }
    static RestrictedCache cache(Context context,ControlIdentity identity,String gateway)throws Exception{
        byte[] publicIdentity=identity.publicIdentity(),anchor=ControlTrust.anchor(context);
        return RestrictedCache.detailed(new RestrictedVault(context,gateway),raw->{NativeRestricted.load();int code=NativeRestricted.validationCode(raw,publicIdentity,anchor);return code==0?ReadinessImportResult.Code.READY:code==2?ReadinessImportResult.Code.BOOTSTRAP_VALIDATION_FAILED:ReadinessImportResult.Code.NATIVE_VALIDATION_FAILED;});
    }
    /**
     * The settings for a start, or null when there are none. With valid ones at hand the start waits only a little for the
     * settings server, and not at all while they are fresh; the request goes on meanwhile.
     */
    static MeshSettings ready(Context context,ControlIdentity identity,long deadline,java.util.function.BooleanSupplier cancelled,String gateway,String attempt)throws Exception{
        final long started=android.os.SystemClock.elapsedRealtime();
        Scope current=scope(gateway);
        check(deadline,cancelled,current);
        byte[] kept=MeshSettings.arrived(started,current.answeredAt)?kept(context,identity,gateway):null;
        if(kept!=null){cached(context,attempt,started);return MeshSettings.confirmed(kept);}
        long until=started+MeshSettings.patience(started,current.answeredAt,silentAt);
        CompletableFuture<Selection> request=start(context,true,gateway);
        Selection selected=await(request,until,deadline,cancelled,current);
        // A request that was under way for the screen may have found that it was too early to ask again.
        for(int again=0;again<3&&selected!=null&&!selected.attempted;again++){
            request=start(context,true,gateway);
            selected=await(request,until,deadline,cancelled,current);
        }
        if(selected==null){
            if(android.os.SystemClock.elapsedRealtime()-started>=MeshSettings.WAIT_MS)silentAt=android.os.SystemClock.elapsedRealtime();
            kept=kept(context,identity,gateway);
            if(kept!=null){
                cached(context,attempt,started);
                request.thenAccept(late->{if(late.attempted)Diagnostics.readinessAttempt(context,attempt,late.diagnostic,android.os.SystemClock.elapsedRealtime()-started,true);});
                return MeshSettings.kept(kept,request.thenApply(Selection::newer));
            }
            selected=await(request,Long.MAX_VALUE,deadline,cancelled,current);
        }
        if(selected.attempted)Diagnostics.readinessAttempt(context,attempt,selected.diagnostic,android.os.SystemClock.elapsedRealtime()-started,false);
        check(deadline,cancelled,current);
        byte[] response=selected.copy();
        if(response!=null&&!selected.availabilityFailure)return MeshSettings.confirmed(response);
        if(response==null){
            // A handshake that was cut or an unreadable answer ends the access as little as silence. A refusal was found above.
            response=kept(context,identity,gateway);
            if(response==null)return null;
            cached(context,attempt,started);
        }
        return MeshSettings.kept(response,CompletableFuture.completedFuture(null));
    }
    private static void cached(Context context,String attempt,long started){
        Diagnostics.attempt(context,attempt,ConnectionAttempts.Stage.CONFIG_FETCH,"restricted",ConnectionAttempts.Result.OK,ConnectionAttempts.Code.CONFIG_CACHED,ConnectionAttempts.Source.CACHE,0,android.os.SystemClock.elapsedRealtime()-started);
    }
    /** Valid settings that the phone has now, or null. */
    private static byte[] kept(Context context,ControlIdentity identity,String gateway){
        try{synchronized(RestrictedVault.LOCK){return cache(context,identity,gateway).usable(System.currentTimeMillis()/1000);}}
        catch(Exception|LinkageError unavailable){return null;} // The answer of the server decides, as without a copy.
    }
    /** Whether a start through this gateway could begin without the settings server. */
    static boolean prepared(Context context,String gateway){
        try(ControlIdentity identity=new FriendsIdentityVault(context).load()){
            byte[] kept=scope(gateway).denied?null:kept(context,identity,gateway);
            if(kept!=null)Arrays.fill(kept,(byte)0);
            return kept!=null;
        }catch(Exception|LinkageError unavailable){return false;}
    }
    private static void check(long deadline,java.util.function.BooleanSupplier cancelled,Scope current)throws ConnectivityOrchestrator.Rejected{
        if(current.denied)throw new ConnectivityOrchestrator.Rejected(ConnectivityOrchestrator.Failure.AUTH);
        if(cancelled.getAsBoolean())throw new ConnectivityOrchestrator.Rejected(ConnectivityOrchestrator.Failure.CANCELLED);
        if(android.os.SystemClock.elapsedRealtime()>=deadline)throw new ConnectivityOrchestrator.Rejected(ConnectivityOrchestrator.Failure.NETWORK);
    }
    /** Null when nothing has come until then. */
    private static Selection await(CompletableFuture<Selection> pending,long until,long deadline,java.util.function.BooleanSupplier cancelled,Scope current)throws Exception{
        while(true){
            check(deadline,cancelled,current);
            long now=android.os.SystemClock.elapsedRealtime();
            if(now>=until&&!pending.isDone())return null;
            try{return pending.get(Math.min(100,Math.max(1,Math.min(until,deadline)-now)),TimeUnit.MILLISECONDS);}
            catch(TimeoutException waiting){}
        }
    }
    static void prewarm(Context source){
        prewarm(source,null);
    }
    static void prewarm(Context source,String gateway){
        if(source.getPackageName().equals("com.familyconnect.app.friends"))start(source,false,gateway);
    }
    /** Renews what the phone keeps for every server, so that it is ready for a network without the settings server. */
    static void keep(Context source)throws Exception{
        if(!source.getPackageName().equals("com.familyconnect.app.friends"))return;
        boolean missing=false;
        for(String gateway:MeshServers.of(null)){
            start(source,false,gateway).get(60,TimeUnit.SECONDS);
            long at=scope(gateway).answeredAt;missing|=at==0||android.os.SystemClock.elapsedRealtime()-at>=MeshSettings.KEEP_MS;
        }
        if(missing)throw new java.io.IOException("Settings server unavailable");
    }
    static CompletableFuture<byte[]> renewal(Context source,String gateway){
        return start(source,false,gateway).thenApply(selected->{
            if(!selected.attempted||selected.availabilityFailure||scope(gateway).denied)return null;
            return selected.response==null?null:selected.response.clone();
        });
    }
    private static synchronized CompletableFuture<Selection> start(Context source,boolean required,String requested){
        String gateway=RestrictedGateway.target(requested);Scope current=scope(gateway);
        if(current.running!=null&&!current.running.isDone())return current.running;
        CompletableFuture<Selection> pending=new CompletableFuture<>();current.running=pending;
        Context context=source.getApplicationContext();
        String startedConnection=Diagnostics.readinessConnection(context);
        new Thread(()->{
            boolean attempted=false;
            boolean availabilityFailure=false;
            byte[] selected=null;
            OwnerPrewarmReceipt receipt=new OwnerPrewarmReceipt();
            ReadinessFetchTrace trace=new ReadinessFetchTrace(receipt,startedConnection,System.currentTimeMillis());
            current.trace=trace;
            ReadinessProduct product=null;
            try(ProvisioningTestGate.Permit permit=ProvisioningTestGate.enter(context);
                    ControlIdentity identity=new FriendsIdentityVault(context).load()){
                RestrictedCache cache=cache(context,identity,gateway).observed(trace::importStage);
                product=new ReadinessProduct(cache,new ReadinessReceiptStore(context,gateway),BuildConfig.VERSION_NAME,BuildConfig.VERSION_CODE);
                boolean coldProvisioning=false;
                if(ProvisioningCarrier.configured(context,gateway))synchronized(RestrictedVault.LOCK){byte[] usable=cache.usable(System.currentTimeMillis()/1000);coldProvisioning=usable==null;if(usable!=null)Arrays.fill(usable,(byte)0);}
                if(!permit.blocked()&&current.reconciled.compareAndSet(false,true)){
                    ReadinessImportResult restored;OwnerPrewarmReceipt previous;
                    synchronized(RestrictedVault.LOCK){restored=product.restart(System.currentTimeMillis()/1000);previous=cache.context();}
                    Diagnostics.readinessResult(context,restored.code());
                    if(previous==null)product.record(restored);
                    else if(coldProvisioning)product.deferAcknowledgement(restored);
                    else product.publish(restored,payload->new FriendsAccessAndroid(context,android.os.SystemClock.elapsedRealtime()+15000).readinessAck(identity,payload,gateway));
                }
                if(!permit.blocked())synchronized(RestrictedVault.LOCK){if(!cache.attempt(System.currentTimeMillis()/1000,required))return;}
                attempted=true;
                current.refresh="IN_PROGRESS";
                current.observation=receipt;ReadinessImportResult result;
                long fetchDeadline=android.os.SystemClock.elapsedRealtime()+30000;
                trace.budget(fetchDeadline-android.os.SystemClock.elapsedRealtime());
                FriendsAccessAndroid fetch=new FriendsAccessAndroid(context,fetchDeadline,trace);
                RestrictedBootstrap.Selection startup=RestrictedBootstrap.refresh(cache,product,receipt,
                    ()->{permit.requireAvailable();return fetch.restrictedReadiness(identity,receipt,gateway);},
                    RestrictedVault.LOCK,()->System.currentTimeMillis()/1000);
                result=startup.result;selected=startup.response;current.refresh=startup.status;
                synchronized(RestrictedVault.LOCK){trace.cache(cache.diagnostic(System.currentTimeMillis()/1000));}
                trace.complete(result.code(),selected!=null,current.refresh.equals("SUCCESS"),System.currentTimeMillis());
                Diagnostics.readinessFetch(context,trace);
                availabilityFailure=startup.availabilityFailure;
                if(availabilityFailure)silentAt=android.os.SystemClock.elapsedRealtime();
                else if(current.refresh.equals("SUCCESS")){current.answeredAt=android.os.SystemClock.elapsedRealtime();silentAt=0;}
                if(startup.authorizationRejected)current.denied=true;
                else if(result.code()==ReadinessImportResult.Code.READY)current.denied=false;
                Diagnostics.readinessResult(context,result.code());
                if(permit.blocked())product.record(result);
                else if(fetch.usedProvisioning())product.deferAcknowledgement(result);
                else product.publish(result,payload->new FriendsAccessAndroid(context,android.os.SystemClock.elapsedRealtime()+15000).readinessAck(identity,payload,gateway));
            }catch(Exception | LinkageError failure){availabilityFailure=false;if(selected!=null){Arrays.fill(selected,(byte)0);selected=null;}current.refresh="UNAVAILABLE";
                trace.failed(failure);trace.complete(ReadinessImportResult.Code.INTERNAL_ERROR,false,false,System.currentTimeMillis());Diagnostics.readinessFetch(context,trace);
                ReadinessImportResult result=new ReadinessImportResult(receipt,ReadinessImportResult.Code.INTERNAL_ERROR,null,System.currentTimeMillis()/1000,"import",BuildConfig.VERSION_NAME,BuildConfig.VERSION_CODE);
                if(product==null)product=new ReadinessProduct(null,new ReadinessReceiptStore(context,gateway),BuildConfig.VERSION_NAME,BuildConfig.VERSION_CODE);
                product.record(result);Diagnostics.readinessResult(context,result.code());
            }
            finally{pending.complete(new Selection(attempted,selected,availabilityFailure,trace));if(selected!=null)Arrays.fill(selected,(byte)0);}
        },"friends-readiness").start();
        return pending;
    }
    static String summary(Context context){
        return summary(context,null);
    }
    static String summary(Context context,String gateway){
        try(ControlIdentity identity=new FriendsIdentityVault(context).load()){
            Scope current=scope(gateway);
            synchronized(RestrictedVault.LOCK){OwnerPrewarmReceipt receipt=current.observation;return cache(context,identity,gateway).summary()+"\nrefresh: "+current.refresh+(receipt==null?"":"\nowner_acceptance: "+receipt.summary());}
        }catch(Exception failure){return "NOT READY — identity unavailable";}
    }
}
