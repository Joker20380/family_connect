package com.familyconnect.app;

import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import static com.familyconnect.app.ConnectivityOrchestrator.Failure;

/**
 * Tells what the end of a MESH start or session means for the next step. A cut connection refuses nobody: it is made
 * again, and every new attempt first asks the settings server whether this phone still has access.
 */
final class RestrictedRecovery {
    private static final String CUT="DEADLINE|IO_DEADLINE|TIMEOUT_UNQUALIFIED|CLOSED_PIPE|EOF|CARRIER_CLOSED|EXCHANGE_CLOSED";
    /** On the way into a room nobody has checked anybody yet, so only the network and the call service can fail. */
    private static final String ENTERING="SEED_CONNECT|SEED_ADMISSION|DEDICATED_CONNECT";
    /** From here on an unknown error may be a refusal, so it stays final. */
    private static final String TALKING="SEED_READ|FAMILY_AUTH|HELLO_RECEIVE|REQUEST_SEND|DESCRIPTOR_RECEIVE|BYE_SEND|BYE_RECEIVE|DEDICATED_AUTH|DEDICATED_BIND";

    /** Whether a failed start is repeated without the person. */
    static boolean bootstrapRetryable(long handle,int phase,boolean cancelled,boolean denied,String snapshot) {
        if(handle<=0||phase!=3||cancelled||denied||snapshot==null)return false;
        try {
            JsonObject source=JsonParser.parseString(snapshot).getAsJsonObject().getAsJsonObject("owner_startup");
            JsonObject startup=RestrictedStartup.project(source);
            if(startup==null||startup.get("attempt").getAsLong()!=handle||!startup.get("complete").getAsBoolean())return false;
            JsonObject stop=startup.getAsJsonObject("local_stop"),observation=startup.getAsJsonObject("observation");
            if(stop==null?source.has("local_stop"):!stop.has("elapsed_ms"))return false;
            if(stop!=null&&"STARTUP_BUDGET".equals(RestrictedTrace.text(stop,"source")))return true;
            if(observation==null||!"FAILED".equals(RestrictedTrace.text(startup,"status"))
                ||!"NONE".equals(RestrictedTrace.text(observation,"stop_at_observation"))
                ||!RestrictedTrace.allowed(RestrictedTrace.text(observation,"context_state"),"LIVE|DEADLINE")
                ||!RestrictedTrace.text(startup,"cause").equals(RestrictedTrace.text(observation,"error_category")))return false;
            if(stop!=null&&(!"CLEANUP".equals(RestrictedTrace.text(stop,"source"))||!observation.has("elapsed_ms")
                ||stop.get("elapsed_ms").getAsLong()<observation.get("elapsed_ms").getAsLong()))return false;
            String stage=RestrictedTrace.text(startup,"stage"),cause=RestrictedTrace.text(startup,"cause");
            return RestrictedTrace.allowed(stage,ENTERING)&&RestrictedTrace.allowed(cause,CUT+"|PROVIDER_API|UNKNOWN")
                ||RestrictedTrace.allowed(stage,TALKING)&&RestrictedTrace.allowed(cause,CUT)
                ||"DESCRIPTOR_VALIDATE".equals(stage)&&"DESCRIPTOR_EXPIRED".equals(cause);
        } catch(RuntimeException invalid) { return false; }
    }
    /** What ended a session that carried traffic, or null while it goes on. */
    static Failure failure(int phase,boolean cancelled,boolean denied) {
        if(denied||phase==5)return Failure.AUTH;
        if(cancelled)return Failure.CANCELLED;
        if(phase==2)return null;
        return phase==3?Failure.NETWORK:Failure.INTERNAL;
    }
}
