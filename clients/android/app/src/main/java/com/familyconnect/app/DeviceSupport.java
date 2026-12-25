package com.familyconnect.app;

import android.content.*;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.function.Consumer;

final class DeviceSupport {
    private static final AtomicBoolean running=new AtomicBoolean();
    private static volatile String observed;
    static String observed(){return observed;}
    static String cached(Context context){
        try(ControlIdentity identity=new FriendsIdentityVault(context).load()){
            android.content.SharedPreferences prefs=context.getSharedPreferences("device-support",Context.MODE_PRIVATE);
            String value=prefs.getString("support_id",null);
            observed=identity.reference().equals(prefs.getString("registration",null))&&SupportId.valid(value)?value:null;
            return observed;
        }catch(Exception failure){observed=null;return null;}
    }
    static void store(Context context,String registration,String support){
        if(!context.getSharedPreferences("device-support",Context.MODE_PRIVATE).edit().putString("registration",registration)
            .putString("support_id",SupportId.require(support)).commit())throw new IllegalStateException("Support storage");
        observed=support;
    }
    static void refresh(Context source,boolean force,Consumer<String> completed){
        Context context=source.getApplicationContext();
        android.content.SharedPreferences prefs=context.getSharedPreferences("device-support",Context.MODE_PRIVATE);
        long age=System.currentTimeMillis()-prefs.getLong("checked_at",0);
        if(!running.compareAndSet(false,true)){completed.accept(cached(context));return;}
        new Thread(()->{
            try{
                if(force||age<0||age>=6*3600000L){
                    prefs.edit().putLong("checked_at",System.currentTimeMillis()).apply();
                    new FriendsAccessAndroid(context,android.os.SystemClock.elapsedRealtime()+15000).supportId();
                }
            }catch(Exception ignored){}finally{running.set(false);completed.accept(cached(context));}
        },"device-support").start();
    }
}
