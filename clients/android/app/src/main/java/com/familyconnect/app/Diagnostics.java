package com.familyconnect.app;

import android.content.*;
import android.net.*;
import android.os.Build;
import android.util.AtomicFile;
import com.google.gson.*;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.UUID;

final class Diagnostics {
    private static Diagnostics instance;
    private final Context context;
    private final DiagnosticRing ring;
    private final ConnectionAttempts attempts=new ConnectionAttempts();
    private Diagnostics(Context context){
        this.context=context.getApplicationContext();String support=DeviceSupport.cached(context);
        ring=new DiagnosticRing(support,BuildConfig.VERSION_NAME,BuildConfig.VERSION_CODE,Build.VERSION.SDK_INT);
        try{attempts.restore(file("attempts").readFully(),System.currentTimeMillis());}catch(Exception unavailable){}
    }
    private static synchronized Diagnostics get(Context context){if(instance==null)instance=new Diagnostics(context);return instance;}
    static String beginAttempt(Context context,String mode,String gateway){
        String id="";
        try{Diagnostics store=get(context);synchronized(store){
            id=store.attempts.begin(mode,gateway,store.physicalNetwork(),System.currentTimeMillis());
            if(!"auto".equals(mode)&&!"telemost".equals(mode)){
                store.ring.event(new ConnectivityOrchestrator.Event("connect_requested",mode,null,ConnectivityOrchestrator.State.CONNECTING,0),System.currentTimeMillis());
                try{store.save(false);}catch(IOException unavailable){}
            }
            store.saveAttempts();
        }}catch(Exception unavailable){}
        // Persistence failure must not detach later events from the in-memory attempt.
        return id;
    }
    static void attempt(Context context,String id,ConnectionAttempts.Stage stage,String transport,ConnectionAttempts.Result result,ConnectionAttempts.Code code,ConnectionAttempts.Source source,int status,long duration){
        attempt(context,id,stage,transport,result,code,source,status,duration,null);
    }
    static void attempt(Context context,String id,ConnectionAttempts.Stage stage,String transport,ConnectionAttempts.Result result,ConnectionAttempts.Code code,ConnectionAttempts.Source source,int status,long duration,java.util.Map<String,Long> counters){
        try{Diagnostics store=get(context);synchronized(store){store.attempts.event(id,stage,transport,store.physicalNetwork(),result,code,source,status,System.currentTimeMillis(),duration,counters);store.saveAttempts();}SupportAutomation.tick(context);}catch(Exception unavailable){}
    }
    static void attemptGateway(Context context,String id,String gateway){
        try{Diagnostics store=get(context);synchronized(store){store.attempts.gateway(id,gateway);store.saveAttempts();}}catch(Exception unavailable){}
    }
    static void attemptState(Context context,String id,String state){
        try{Diagnostics store=get(context);synchronized(store){store.attempts.state(id,state);store.saveAttempts();}}catch(Exception unavailable){}
    }
    static void dataAttempt(Context context,String id,String mode,DataTransferProbe.Result result){
        try{Diagnostics store=get(context);synchronized(store){store.attempts.data(id,mode,store.physicalNetwork(),result,System.currentTimeMillis());store.saveAttempts();}SupportAutomation.tick(context);}catch(Exception unavailable){}
    }
    /** A late answer comes when the start has already gone on with the settings that the phone keeps. */
    static void readinessAttempt(Context context,String id,JsonObject trace,long waiting,boolean late){
        try{Diagnostics store=get(context);synchronized(store){store.attempts.readiness(id,trace,store.physicalNetwork(),System.currentTimeMillis(),waiting,late);store.saveAttempts();}}catch(Exception unavailable){}
    }
    static void terminated(Context context,String id,String mode,ConnectionAttempts.Result result,ConnectionAttempts.Code code,ConnectionAttempts.Actor actor,long duration){
        try{Diagnostics store=get(context);synchronized(store){store.attempts.terminated(id,mode,store.physicalNetwork(),result,code,actor,System.currentTimeMillis(),duration);store.saveAttempts();}SupportAutomation.tick(context);}catch(Exception unavailable){}
    }
    static JsonObject latestAttempt(Context context){try{Diagnostics store=get(context);synchronized(store){return store.attempts.latest(System.currentTimeMillis());}}catch(Exception unavailable){return null;}}
    static JsonObject lastFailure(Context context){try{Diagnostics store=get(context);synchronized(store){return store.attempts.failure(System.currentTimeMillis());}}catch(Exception unavailable){return null;}}
    private void saveAttempts()throws IOException{write(file("attempts"),attempts.encode(System.currentTimeMillis()));}
    private String physicalNetwork(){
        ConnectivityManager manager=context.getSystemService(ConnectivityManager.class);
        if(manager==null)return "NONE";
        for(Network network:UnderlayAndroid.ordered(manager)){
            NetworkCapabilities caps=manager.getNetworkCapabilities(network);if(caps==null)continue;
            if(caps.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR))return "CELLULAR";
            if(caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI))return "WIFI";
            if(caps.hasTransport(NetworkCapabilities.TRANSPORT_ETHERNET))return "ETHERNET";
        }
        return "NONE";
    }
    static void event(Context context,ConnectivityOrchestrator.Event event){
        try{Diagnostics store=get(context);synchronized(store){store.network();boolean incident=store.ring.event(event,System.currentTimeMillis());store.save(incident);}}catch(Exception ignored){}
    }
    static void readiness(Context context,boolean ready){try{Diagnostics store=get(context);synchronized(store){store.ring.readiness(ready,System.currentTimeMillis());store.save(false);}}catch(Exception ignored){}}
    static void readinessResult(Context context,ReadinessImportResult.Code code){try{Diagnostics store=get(context);synchronized(store){store.ring.readinessResult(code,System.currentTimeMillis());store.save(false);}}catch(Exception ignored){}}
    static void vpn(Context context,boolean open){try{Diagnostics store=get(context);synchronized(store){store.ring.vpn(open,System.currentTimeMillis());store.save(false);}}catch(Exception ignored){}}
    static void dns(Context context,boolean good){try{Diagnostics store=get(context);synchronized(store){store.ring.dns(good,System.currentTimeMillis());store.save(false);}}catch(Exception ignored){}}
    static void dnsProgress(Context context){try{Diagnostics store=get(context);synchronized(store){store.ring.dnsProgress(System.currentTimeMillis());store.save(false);}}catch(Exception ignored){}}
    static void cleanup(Context context,boolean success){try{Diagnostics store=get(context);synchronized(store){store.ring.cleanup(success,System.currentTimeMillis());store.save(false);}}catch(Exception ignored){}}
    static String readinessConnection(Context context){try{return get(context).ring.readinessConnection();}catch(Exception failure){return "";}}
    static void readinessFetch(Context context,ReadinessFetchTrace trace){try{Diagnostics store=get(context);synchronized(store){store.ring.readinessFetch(trace);store.save(false);}}catch(Exception ignored){}}
    static void nativeStats(Context context,org.json.JSONObject stats){
        try{Diagnostics store=get(context);synchronized(store){
            org.json.JSONObject startup=stats.optJSONObject("owner_startup");
            if(startup!=null)nativeStartup(store.ring,startup.toString());
            org.json.JSONArray events=stats.optJSONArray("events");
            if(events!=null)for(int index=0;index<Math.min(32,events.length());index++)store.ring.nativeEvent(events.optString(index),System.currentTimeMillis());
            for(String name:new String[]{"protect_ok","protect_denied"})store.ring.counter(name,stats.optLong(name,-1));
            org.json.JSONObject packet=stats.optJSONObject("packet");
            if(packet!=null)nativePacket(store.ring,packet.toString());
            org.json.JSONObject diagnostic=packet==null?null:packet.optJSONObject("diagnostic");
            JsonObject safeInput=diagnostic==null?new JsonObject():JsonParser.parseString(diagnostic.toString()).getAsJsonObject();
            store.ring.restricted(safeInput,stats.optInt("state",-1),stats.optBoolean("authorization_denied",false),System.currentTimeMillis());
            store.save(false);
        }SupportAutomation.tick(context);}catch(Exception ignored){}
    }
    static void nativePacket(DiagnosticRing ring,String packet){
        try{JsonObject source=JsonParser.parseString(packet).getAsJsonObject();
            for(String name:new String[]{"dns","tcp","tcp_active","tcp_peak","limit_denied","udp_denied","ipv6_denied"}){
                JsonElement value=source.get(name);
                if(value!=null&&value.isJsonPrimitive()&&value.getAsJsonPrimitive().isNumber()){
                    try{ring.counter(name,value.getAsBigDecimal().longValueExact());}catch(ArithmeticException|NumberFormatException ignored){}
                }
            }
        }catch(Exception ignored){}
    }
    static void nativeStartup(DiagnosticRing ring,String startup){
        JsonObject input=new JsonObject();input.add("owner_startup",JsonParser.parseString(startup));ring.startupStats(input);
    }
    private void network(){
        ConnectivityManager manager=context.getSystemService(ConnectivityManager.class);NetworkCapabilities caps=manager.getNetworkCapabilities(manager.getActiveNetwork());
        ring.network(caps==null?"NONE":caps.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR)?"CELLULAR":caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI)?"WIFI":caps.hasTransport(NetworkCapabilities.TRANSPORT_VPN)?"VPN":caps.hasTransport(NetworkCapabilities.TRANSPORT_ETHERNET)?"ETHERNET":"UNKNOWN");
    }
    private AtomicFile file(String name){return new AtomicFile(new File(context.getNoBackupFilesDir(),"diag-"+name+".json"));}
    private void save(boolean incident)throws IOException{
        ring.support(DeviceSupport.observed());
        byte[] raw=ring.snapshot().toString().getBytes(StandardCharsets.UTF_8);write(file("ring"),raw);if(incident)write(file("incident"),raw);
    }
    private static void write(AtomicFile file,byte[] raw)throws IOException{
        if(raw.length>DiagnosticRing.RECORD_LIMIT)throw new IOException("Diagnostic bound");FileOutputStream output=file.startWrite();
        try{output.write(raw);file.finishWrite(output);}catch(IOException failure){file.failWrite(output);throw failure;}
    }
    static JsonObject supportSnapshot(Context context){
        Diagnostics store=get(context);synchronized(store){store.network();JsonObject result=store.ring.snapshot();JsonObject latest=store.attempts.latest(System.currentTimeMillis());if(latest!=null)result.add("connection_attempt",latest);return result;}
    }
    static void share(android.app.Activity activity){window(activity).show();}
    /** Says what the file holds; it leaves the phone only through an app that the person chooses. */
    static Sheet window(android.app.Activity activity){
        Sheet sheet=new Sheet(activity,activity.getString(R.string.diagnostics_send),"");sheet.say(activity.getString(R.string.diagnostics_privacy));
        sheet.button(R.string.help_send_to,true,()->export(activity));sheet.button(R.string.not_now,false,()->{});return sheet;
    }
    private static void export(android.app.Activity activity){
        try{Diagnostics store=get(activity);String support=DeviceSupport.cached(activity);JsonObject bundle=new JsonObject();String filename="diagnostics-"+UUID.randomUUID().toString().replace("-","")+".json";synchronized(store){
            store.ring.support(support);
            for(String name:new String[]{"ring","incident"}){
                try{DiagnosticRing.exportRecord(bundle,name,store.file(name).readFully(),support);}
                catch(FileNotFoundException missing){if(name.equals("ring"))bundle.add(name,store.ring.snapshot());}
            }
            bundle.add("attempts",store.attempts.snapshot(System.currentTimeMillis()));
            File[] previous=activity.getCacheDir().listFiles((directory,name)->name.matches("diagnostics-[0-9a-f]{32}\\.json"));
            if(previous!=null)for(File file:previous){
                activity.revokeUriPermission(Uri.parse("content://"+activity.getPackageName()+".diagnostics/"+file.getName()),Intent.FLAG_GRANT_READ_URI_PERMISSION);
                if(!file.delete())throw new IOException("Diagnostic cleanup");
            }
            byte[] encoded=DiagnosticRing.exportBytes(bundle);
            File target=new File(activity.getCacheDir(),filename);try(FileOutputStream output=new FileOutputStream(target)){output.write(encoded);}
        }
        Uri uri=Uri.parse("content://"+activity.getPackageName()+".diagnostics/"+filename);
        Intent send=new Intent(Intent.ACTION_SEND).setType("application/json").putExtra(Intent.EXTRA_STREAM,uri).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        send.setClipData(ClipData.newRawUri("Diagnostics",uri));activity.startActivity(Intent.createChooser(send,activity.getString(R.string.diagnostics_send)));
        }catch(Exception failure){android.widget.Toast.makeText(activity,R.string.diagnostics_failed,android.widget.Toast.LENGTH_LONG).show();}
    }
}
