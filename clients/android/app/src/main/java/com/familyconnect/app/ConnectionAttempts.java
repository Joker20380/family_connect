package com.familyconnect.app;

import com.google.gson.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import static com.familyconnect.app.ControlJson.*;

/** Local bounded technical history. All strings are enums or random attempt IDs. */
final class ConnectionAttempts {
    static final int LIMIT=20, EVENTS=32, BYTES=256*1024;
    static final long RETENTION_MS=7L*86400000, MAX_NUMBER=9007199254740991L;
    enum Stage { CONFIG_FETCH, CONFIG_VERIFY, CONFIG_SAVE, ENGINE, HANDSHAKE, DNS, DATA, TERMINATED }
    enum Code { NONE, CONFIG_NETWORK, CONFIG_SERVICE, CONFIG_CACHED, ACCESS_DENIED, CONFIG_INVALID,
        STORAGE_FAILED, SERVER_NO_REPLY, CONNECTION_RESET, CONNECTION_REFUSED, TLS_FAILED, DNS_FAILED, DATA_STALLED,
        NETWORK_CHANGED, CANCELLED, INTERNAL }
    enum Result { STARTED, OK, SKIPPED, FAILED, CANCELLED }
    enum Source { NONE, SERVER, CACHE }
    enum Actor { USER, SYSTEM, SERVICE, ACCESS, UNKNOWN }
    static final Set<String> MODES=Set.of("auto","wg","awg","tcp","restricted","none");
    static final Set<String> GATEWAYS=Set.of("nl-amsterdam-1","nl-amsterdam-2","ru","nl","UNKNOWN");
    static final Set<String> NETWORKS=Set.of("WIFI","CELLULAR","ETHERNET","VPN","NONE","UNKNOWN");
    static final Set<String> STATES=Set.of("DISCONNECTED","CONNECTING","CONNECTED","RESTORING","FAILED","STOPPING","UNKNOWN");
    private final ArrayDeque<JsonObject> attempts=new ArrayDeque<>();
    static String mode(String value){return "telemost".equals(value)?"restricted":MODES.contains(value==null?"":value)?value:"none";}
    static String gateway(String value){return GATEWAYS.contains(value==null?"":value)||ServerList.ident(value)?value:"UNKNOWN";}
    static String network(String value){return NETWORKS.contains(value==null?"":value)?value:"UNKNOWN";}
    static long number(long value){return Math.max(0,Math.min(MAX_NUMBER,value));}
    // Fixed JNI codes from tcp-android.go; unknown native values never become text.
    static Code tcpFailure(int code){switch(code){case 1:return Code.SERVER_NO_REPLY;case 2:return Code.CONNECTION_RESET;case 3:return Code.CONNECTION_REFUSED;case 4:return Code.TLS_FAILED;default:return Code.NONE;}}
    synchronized String begin(String mode,String gateway,String network,long now){
        prune(now);JsonObject entry=new JsonObject();String id=UUID.randomUUID().toString().replace("-","");
        entry.addProperty("id",id);entry.addProperty("started_at_ms",number(now));entry.addProperty("mode",mode(mode));
        entry.addProperty("gateway",gateway(gateway));entry.addProperty("network",network(network));
        entry.addProperty("state","CONNECTING");entry.addProperty("first_error","NONE");entry.add("events",new JsonArray());
        if(attempts.size()==LIMIT)attempts.removeFirst();attempts.addLast(entry);
        event(id,Stage.CONFIG_FETCH,mode,network,Result.STARTED,Code.NONE,Source.NONE,0,now,0,null);
        return id;
    }
    private JsonObject current(String id){return !attempts.isEmpty()&&text(attempts.getLast().get("id")).equals(id)?attempts.getLast():null;}
    synchronized void event(String id,Stage stage,String transport,String network,Result result,Code code,Source source,int http,long now,long duration,Map<String,Long> counters){
        JsonObject entry=current(id);if(entry==null)return;
        JsonObject event=new JsonObject();event.addProperty("stage",stage.name());event.addProperty("at_ms",number(now));
        event.addProperty("duration_ms",Math.max(0,Math.min(86400000,duration)));event.addProperty("transport",mode(transport));
        event.add("gateway",entry.get("gateway"));event.addProperty("network",network(network));event.addProperty("result",result.name());
        event.addProperty("code",code.name());event.addProperty("source",source.name());event.addProperty("http_status",http>=100&&http<=599?http:0);
        if(stage==Stage.TERMINATED)event.addProperty("actor",(code==Code.ACCESS_DENIED?Actor.ACCESS:code==Code.CANCELLED?Actor.UNKNOWN:Actor.SERVICE).name());
        if(counters!=null)for(String key:List.of("handshake_at_ms","rx_bytes","tx_bytes"))if(counters.containsKey(key)&&counters.get(key)!=null&&counters.get(key)>=0)event.addProperty(key,number(counters.get(key)));
        JsonArray events=entry.getAsJsonArray("events");if(events.size()==EVENTS)events.remove(0);events.add(event);
        if(result==Result.FAILED&&code!=Code.NONE&&code!=Code.CONFIG_CACHED&&code!=Code.CANCELLED&&text(entry.get("first_error")).equals("NONE"))entry.addProperty("first_error",code.name());
    }
    /** The attempt goes on through another server; what has happened until now stays with the first one. */
    synchronized void gateway(String id,String gateway){JsonObject entry=current(id);if(entry!=null)entry.addProperty("gateway",gateway(gateway));}
    synchronized void state(String id,String state){JsonObject entry=current(id);if(entry!=null)entry.addProperty("state",STATES.contains(state)?state:"UNKNOWN");}
    synchronized void data(String id,String mode,String network,DataTransferProbe.Result result,long now){
        Result outcome=result.outcome==DataTransferProbe.Outcome.COMPLETE?Result.OK:
            result.outcome==DataTransferProbe.Outcome.CANCELLED?Result.CANCELLED:
            result.outcome==DataTransferProbe.Outcome.INCOMPLETE?Result.FAILED:Result.SKIPPED;
        event(id,Stage.DATA,mode,network,outcome,Code.NONE,Source.NONE,result.http,now,result.duration,null);
        JsonObject entry=current(id);if(entry==null)return;
        JsonArray events=entry.getAsJsonArray("events");JsonObject event=events.get(events.size()-1).getAsJsonObject();
        event.addProperty("data_bytes",Math.max(0,Math.min(DataTransferProbe.BYTES,result.bytes)));
        event.addProperty("data_outcome",result.outcome.name());
    }
    synchronized void terminated(String id,String mode,String network,Result result,Code code,Actor actor,long now,long duration){
        event(id,Stage.TERMINATED,mode,network,result,code,Source.NONE,0,now,duration,null);
        JsonObject entry=current(id);if(entry!=null&&actor!=Actor.UNKNOWN){JsonArray events=entry.getAsJsonArray("events");events.get(events.size()-1).getAsJsonObject().addProperty("actor",actor.name());}
    }
    static Code readinessCode(String value,int http){
        switch(value){
            case "READY":return Code.NONE;
            case "AUTHORIZATION_REJECTED":return Code.ACCESS_DENIED;
            case "ATOMIC_IMPORT_FAILED":case "PERSISTENCE_FAILED":return Code.STORAGE_FAILED;
            case "NATIVE_VALIDATION_FAILED":case "BOOTSTRAP_VALIDATION_FAILED":case "EXPIRED_ON_IMPORT":case "STALE_STATE":case "ORCHESTRATOR_NOT_USABLE":return Code.CONFIG_INVALID;
            case "FETCH_FAILED":return http==401||http==403?Code.ACCESS_DENIED:http>=400?Code.CONFIG_SERVICE:Code.CONFIG_NETWORK;
            default:return Code.INTERNAL;
        }
    }
    synchronized void readiness(String id,JsonObject trace,String network,long now,long waiting){readiness(id,trace,network,now,waiting,false);}
    /** Without a late answer the start goes on all the same, so this must not become the reason of a later failure. */
    synchronized void readiness(String id,JsonObject trace,String network,long now,long waiting,boolean late){
        if(current(id)==null)return;
        String outcome=trace.has("refresh_result")?text(trace.get("refresh_result")):"INTERNAL_ERROR";
        int http=trace.has("http_status")?trace.get("http_status").getAsInt():0;
        String selected=trace.has("selected_source")?text(trace.get("selected_source")):"NONE";
        Source source="CACHE".equals(selected)?Source.CACHE:"REFRESH".equals(selected)||http!=0?Source.SERVER:Source.NONE;
        boolean failedFetch="FETCH_FAILED".equals(outcome)||"AUTHORIZATION_REJECTED".equals(outcome)||"INTERNAL_ERROR".equals(outcome);
        boolean goesOn=late&&"FETCH_FAILED".equals(outcome);
        event(id,Stage.CONFIG_FETCH,"restricted",network,goesOn?Result.SKIPPED:failedFetch?Result.FAILED:Result.OK,failedFetch?readinessCode(outcome,http):Code.NONE,Source.SERVER,http,now,waiting,null);
        if(source==Source.CACHE&&!late)event(id,Stage.CONFIG_FETCH,"restricted",network,Result.OK,Code.CONFIG_CACHED,source,0,now,waiting,null);
        if(trace.has("import_stages"))for(JsonElement raw:trace.getAsJsonArray("import_stages")){
            JsonObject item=raw.getAsJsonObject();String stage=text(item.get("stage"));if(!stage.equals("CONFIG_VERIFY")&&!stage.equals("CONFIG_SAVE"))continue;
            Code code=readinessCode(text(item.get("result")),0);
            event(id,Stage.valueOf(stage),"restricted",network,code==Code.NONE?Result.OK:Result.FAILED,code,source,0,item.get("at_ms").getAsLong(),item.get("duration_ms").getAsLong(),null);
        }
        if(!failedFetch&&!outcome.equals("READY")){
            Code code=readinessCode(outcome,http);event(id,code==Code.STORAGE_FAILED?Stage.CONFIG_SAVE:Stage.CONFIG_VERIFY,"restricted",network,Result.FAILED,code,source,0,now,0,null);
        }
    }
    private void prune(long now){attempts.removeIf(entry->{long at=entry.get("started_at_ms").getAsLong();return at<now-RETENTION_MS||at>now+300000;});}
    synchronized JsonObject latest(long now){prune(now);return attempts.isEmpty()?null:attempts.getLast().deepCopy();}
    /** The newest attempt that has not worked. */
    synchronized JsonObject failure(long now){
        prune(now);
        for(Iterator<JsonObject> newest=attempts.descendingIterator();newest.hasNext();){JsonObject entry=newest.next();if(failed(entry)||transferStalled(entry))return entry.deepCopy();}
        return null;
    }
    /** A failed attempt stays one after the person has closed it. */
    static boolean failed(JsonObject attempt){
        if(text(attempt.get("state")).equals("FAILED"))return true;
        for(JsonElement raw:attempt.getAsJsonArray("events")){JsonObject event=raw.getAsJsonObject();if(text(event.get("stage")).equals(Stage.TERMINATED.name())&&text(event.get("result")).equals(Result.FAILED.name()))return true;}
        return false;
    }
    synchronized JsonObject snapshot(long now){
        prune(now);JsonObject result=new JsonObject();result.addProperty("schema",1);JsonArray records=new JsonArray();
        for(JsonObject entry:attempts)records.add(entry.deepCopy());result.add("attempts",records);return result;
    }
    synchronized byte[] encode(long now){
        byte[] raw=snapshot(now).toString().getBytes(StandardCharsets.UTF_8);require(raw.length<=BYTES);return raw;
    }
    synchronized void restore(byte[] raw,long now)throws Exception{
        require(raw.length<=BYTES);JsonObject root=parse(raw).getAsJsonObject();fields(root,"schema attempts");require(integer(root.get("schema"),1)==1);
        JsonArray records=root.getAsJsonArray("attempts");require(records.size()<=LIMIT);ArrayDeque<JsonObject> accepted=new ArrayDeque<>();Set<String> ids=new HashSet<>();
        for(JsonElement record:records){JsonObject safe=validate(record.getAsJsonObject(),EVENTS);require(ids.add(text(safe.get("id"))));accepted.addLast(safe);}
        attempts.clear();attempts.addAll(accepted);prune(now);
    }
    private static void choice(JsonObject object,String field,Set<String> allowed){require(allowed.contains(text(object.get(field))));}
    private static void numeric(JsonObject object,String field,long maximum){long value=integer(object.get(field),0);require(value<=maximum);}
    static JsonObject validate(JsonObject entry,int maximumEvents){
        fields(entry,"id started_at_ms mode gateway network state first_error events");require(text(entry.get("id")).matches("[0-9a-f]{32}"));
        numeric(entry,"started_at_ms",MAX_NUMBER);choice(entry,"mode",MODES);choice(entry,"gateway",GATEWAYS);choice(entry,"network",NETWORKS);choice(entry,"state",STATES);Code.valueOf(text(entry.get("first_error")));
        JsonArray events=entry.getAsJsonArray("events");require(events.size()>0&&events.size()<=maximumEvents);
        for(JsonElement raw:events){
            JsonObject event=raw.getAsJsonObject();String extra="";for(String key:List.of("handshake_at_ms","rx_bytes","tx_bytes"))if(event.has(key)){numeric(event,key,MAX_NUMBER);extra+=" "+key;}
            if(event.has("actor")){require(text(event.get("stage")).equals("TERMINATED"));Actor.valueOf(text(event.get("actor")));extra+=" actor";}
            if(event.has("data_bytes")||event.has("data_outcome")){
                require(text(event.get("stage")).equals("DATA"));numeric(event,"data_bytes",DataTransferProbe.BYTES);
                DataTransferProbe.Outcome.valueOf(text(event.get("data_outcome")));extra+=" data_bytes data_outcome";
            }
            fields(event,"stage at_ms duration_ms transport gateway network result code source http_status"+extra);
            Stage.valueOf(text(event.get("stage")));Result.valueOf(text(event.get("result")));Code.valueOf(text(event.get("code")));Source.valueOf(text(event.get("source")));
            choice(event,"transport",MODES);choice(event,"gateway",GATEWAYS);choice(event,"network",NETWORKS);
            numeric(event,"at_ms",MAX_NUMBER);numeric(event,"duration_ms",86400000);numeric(event,"http_status",599);
            long status=integer(event.get("http_status"),0);require(status==0||status>=100);
        }
        return entry.deepCopy();
    }
    /** DNS keeps working when transfers freeze, so such an attempt still counts as connected. */
    static boolean transferStalled(JsonObject attempt){
        if(attempt==null||!text(attempt.get("state")).equals("CONNECTED"))return false;
        JsonArray events=attempt.getAsJsonArray("events");
        for(int index=events.size()-1;index>=0;index--){
            JsonObject event=events.get(index).getAsJsonObject();
            switch(Stage.valueOf(text(event.get("stage")))){
                case DATA:
                    if(text(event.get("code")).equals(Code.DATA_STALLED.name()))return true;
                    if(text(event.get("result")).equals(Result.OK.name()))return false;
                    break; // One unfinished download says nothing yet.
                case ENGINE:case HANDSHAKE:return false; // Another mode or network was started afterwards.
                default:
            }
        }
        return false;
    }
    static JsonObject online(JsonObject entry){
        if(entry==null)return null;
        JsonObject safe=validate(entry,EVENTS);JsonArray events=safe.getAsJsonArray("events");while(events.size()>8)events.remove(0);return safe;
    }
}
