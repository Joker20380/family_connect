package com.familyconnect.app;

import android.content.*;
import android.os.*;
import com.google.gson.*;
import java.util.concurrent.*;

final class SupportAutomation {
    interface Host { String command(String method,String argument); }
    static final SupportAccess ACCESS=new SupportAccess();
    private static Host host;
    private static final SupportUploadSchedule UPLOAD=new SupportUploadSchedule();
    private static volatile String uploadState="OFF";
    private static volatile FriendsAccessAndroid request;
    private static final Handler MAIN=new Handler(Looper.getMainLooper());
    static void attach(Host current){host=current;}
    static void detach(){host=null;}
    /** The person has read what is sent and has allowed it for seven days. */
    static void allow(Context context){context.getSharedPreferences("support-upload",Context.MODE_PRIVATE).edit().putLong("until",System.currentTimeMillis()+7L*86400000).commit();tick(context);}
    static void withdraw(Context context){context.getSharedPreferences("support-upload",Context.MODE_PRIVATE).edit().remove("until").commit();FriendsAccessAndroid active=request;if(active!=null)active.cancel();uploadState="OFF";}
    /** When the permission ends by itself, in milliseconds since 1970. */
    static long until(Context context){return context.getSharedPreferences("support-upload",Context.MODE_PRIVATE).getLong("until",0);}
    /** What became of the last report. */
    static String state(){return uploadState;}
    static boolean consented(Context context){long remaining=context.getSharedPreferences("support-upload",Context.MODE_PRIVATE).getLong("until",0)-System.currentTimeMillis();return remaining>0&&remaining<=7L*86400000;}
    static Bundle command(Context context,String method,String argument){
        if(!java.util.Arrays.asList("status","connect","disconnect","profile","disable").contains(method))throw new IllegalArgumentException("Unsupported support operation");
        if("profile".equals(method)&&!java.util.Arrays.asList("P0","P1","P2").contains(argument))throw new IllegalArgumentException("Profile required");
        if(!"profile".equals(method)&&argument!=null)throw new IllegalArgumentException("Unexpected argument");
        Bundle result=new Bundle();
        if("disable".equals(method)){ACCESS.disable();result.putString("result","DISABLED");return result;}
        if("status".equals(method)){result.putString("result",ConnectionService.status);result.putString("upload",uploadState);return result;}
        FutureTask<String> task=new FutureTask<>(()->{
            if(!ACCESS.active(SystemClock.elapsedRealtime()))return "DISABLED";
            return host==null?"FOREGROUND_REQUIRED":host.command(method,argument);
        });MAIN.post(task);
        try{result.putString("result",task.get(3,TimeUnit.SECONDS));}
        catch(Exception failure){task.cancel(false);result.putString("result","UNKNOWN_READ_STATUS_BEFORE_RETRY");}
        return result;
    }
    static synchronized void tick(Context supplied){
        Context context=supplied.getApplicationContext();long now=SystemClock.elapsedRealtime();
        if(!UPLOAD.start(now,consented(context)))return;
        uploadState="SENDING";
        new Thread(()->{
            boolean success=false;
            try{
                JsonObject report=SupportSnapshot.project(Diagnostics.supportSnapshot(context),BuildConfig.VERSION_CODE,System.currentTimeMillis());
                FriendsAccessAndroid client=new FriendsAccessAndroid(context);request=client;
                if(!consented(context)){uploadState="OFF";return;}
                client.supportDiagnostics(report);success=true;uploadState="STORED";
            }catch(FriendsAccessAndroid.SupportRateLimited failure){uploadState="RATE_LIMITED";}
            catch(FriendsAccessAndroid.Denied failure){uploadState="AUTH_REJECTED";}
            catch(java.net.SocketTimeoutException failure){uploadState="TIMEOUT";}
            catch(Exception failure){uploadState="UNAVAILABLE";}
            finally{request=null;UPLOAD.finish(SystemClock.elapsedRealtime(),success);}
        },"support-upload").start();
    }
}
