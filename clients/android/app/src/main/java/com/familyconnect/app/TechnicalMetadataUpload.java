package com.familyconnect.app;

import android.content.Context;
import android.content.SharedPreferences;
import android.net.ConnectivityManager;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import com.google.gson.JsonObject;

final class TechnicalMetadataUpload {
    private static TechnicalMetadataUpload instance;
    private final Context context;
    private final SharedPreferences prefs;
    private final Handler main=new Handler(Looper.getMainLooper());
    private final TechnicalMetadataSchedule schedule=new TechnicalMetadataSchedule();
    private final Runnable flush=this::flush;
    private FriendsAccessAndroid request;
    private ConnectivityManager.NetworkCallback callback;
    private boolean dirty;
    private boolean forcedOff;
    private volatile boolean storageFault;
    private volatile String status="OFF";
    private TechnicalMetadataUpload(Context context){this.context=context.getApplicationContext();prefs=context.getSharedPreferences("technical-metadata-v1",Context.MODE_PRIVATE);}
    private static synchronized TechnicalMetadataUpload get(Context context){if(instance==null)instance=new TechnicalMetadataUpload(context);return instance;}
    static void start(Context context){get(context).changed();}
    static void changed(Context context){get(context).changed();}
    private synchronized boolean enabled(){return !forcedOff&&prefs.getBoolean("enabled",false);}
    private synchronized void changed(){
        boolean enabled=enabled(),revoke=prefs.getBoolean("revoke_pending",false);
        ConnectionTerminal.VPN.observeTechnical(enabled);
        if(!enabled&&!revoke){detach();return;}
        if(callback==null){
            ConnectivityManager manager=context.getSystemService(ConnectivityManager.class);
            if(manager!=null){
                ConnectivityManager.NetworkCallback candidate=new ConnectivityManager.NetworkCallback(){
                    @Override public void onAvailable(Network network){changed();}
                    @Override public void onLost(Network network){changed();}
                    @Override public void onCapabilitiesChanged(Network network,NetworkCapabilities capabilities){changed();}
                };
                try{manager.registerDefaultNetworkCallback(candidate);callback=candidate;}catch(RuntimeException ignored){}
            }
        }
        dirty=true;main.removeCallbacks(flush);main.postDelayed(flush,schedule.delay(SystemClock.elapsedRealtime(),revoke));
    }
    private synchronized void detach(){
        main.removeCallbacks(flush);dirty=false;
        if(callback!=null){try{context.getSystemService(ConnectivityManager.class).unregisterNetworkCallback(callback);}catch(RuntimeException ignored){}callback=null;}
    }
    private synchronized boolean consent(boolean enabled){
        if(!enabled){forcedOff=true;ConnectionTerminal.VPN.observeTechnical(false);if(request!=null)request.cancel();}
        long epoch=prefs.getLong("epoch",0)+1;
        storageFault=!prefs.edit().putLong("epoch",epoch).putBoolean("enabled",enabled).putBoolean("revoke_pending",!enabled).commit();
        if(storageFault){forcedOff=true;prefs.edit().putBoolean("enabled",false).putBoolean("revoke_pending",true).apply();status="LOCAL_STORAGE_FAILURE";schedule.revoke();changed();return false;}
        forcedOff=!enabled;
        if(request!=null)request.cancel();status=enabled?"PENDING":"REVOCATION_PENDING";
        schedule.revoke();changed();return true;
    }
    private synchronized void flush(){
        if(storageFault){
            if(!prefs.edit().putBoolean("enabled",false).putBoolean("revoke_pending",true).commit()){main.postDelayed(flush,60000);return;}
            storageFault=false;
        }
        boolean enabled=enabled(),revoke=prefs.getBoolean("revoke_pending",false);
        if(!enabled&&!revoke){detach();return;}
        if(!schedule.begin(SystemClock.elapsedRealtime(),revoke)){main.postDelayed(flush,schedule.delay(SystemClock.elapsedRealtime(),revoke));return;}
        long epoch=prefs.getLong("epoch",0),sequence=prefs.getLong("sequence",0)+1;
        if(!prefs.edit().putLong("sequence",sequence).commit()){schedule.finish(SystemClock.elapsedRealtime(),false);changed();return;}
        status=revoke?"REVOCATION_PENDING":"SENDING";dirty=false;
        new Thread(()->send(epoch,sequence,enabled),"technical-metadata-upload").start();
    }
    private void send(long epoch,long sequence,boolean enabled){
        boolean success=false;String result="UNAVAILABLE";
        try{
            JsonObject report;
            FriendsAccessAndroid client;
            synchronized(this){
                if(epoch!=prefs.getLong("epoch",0)||enabled!=enabled())return;
                report=TechnicalMetadataSnapshot.report(epoch,sequence,enabled,enabled?TechnicalMetadataAndroid.sample(context):new JsonObject());
                client=new FriendsAccessAndroid(context);request=client;
            }
            client.technicalMetadata(report);success=true;result=enabled?"STORED":"REVOKED";
        }catch(FriendsAccessAndroid.SupportRateLimited limited){result="RATE_LIMITED";}
        catch(FriendsAccessAndroid.Denied denied){result="AUTH_REJECTED";}
        catch(Exception unavailable){result="UNAVAILABLE";}
        finally{
            synchronized(this){
                request=null;schedule.finish(SystemClock.elapsedRealtime(),success);
                if(epoch==prefs.getLong("epoch",0)){
                    status=!enabled&&!success?"REVOCATION_PENDING":result;
                    if(!enabled&&success)prefs.edit().putBoolean("revoke_pending",false).commit();
                    dirty=dirty||!success;
                }else schedule.revoke();
                if(!enabled()&&!prefs.getBoolean("revoke_pending",false)){detach();return;}
                main.removeCallbacks(flush);main.postDelayed(flush,dirty||prefs.getBoolean("revoke_pending",false)?schedule.delay(SystemClock.elapsedRealtime(),prefs.getBoolean("revoke_pending",false)):6L*3600000);
            }
        }
    }
    /** The person has read what is sent and has allowed it until the switch is turned off again. */
    static boolean consent(Context context,boolean enabled){TechnicalMetadataUpload upload=get(context);return !enabled&&!upload.enabled()||upload.consent(enabled);}
    static boolean allowed(Context context){return get(context).enabled();}
    /** It is off, but the service does not know that yet: there was no connection. */
    static boolean revoking(Context context){return get(context).prefs.getBoolean("revoke_pending",false);}
    /** It is off, but the phone could not write that down yet. */
    static boolean unsaved(Context context){return get(context).storageFault;}
    /** What became of the last report. */
    static String state(Context context){return get(context).status;}
}
