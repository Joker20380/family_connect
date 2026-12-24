package com.familyconnect.app;

import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import java.util.Collections;
import java.util.List;
import org.junit.Test;
import static org.junit.Assert.*;
import static com.familyconnect.app.ConnectivityOrchestrator.*;

public class AuthenticatedBootstrapRecoveryTest {
    private static final String TAG="a".repeat(64);
    private static JsonObject startup() {
        JsonObject value=new JsonObject();
        value.addProperty("schema",1);value.addProperty("attempt",4);
        value.addProperty("started_unix_ms",1000);value.addProperty("complete",true);
        value.addProperty("status","FAILED");value.addProperty("stage","HELLO_RECEIVE");
        value.addProperty("cause","CLOSED_PIPE");value.addProperty("bootstrap_exchanges_dropped",0);
        JsonObject observation=new JsonObject();observation.addProperty("point","FAMILY_RECEIVE");
        observation.addProperty("error_category","CLOSED_PIPE");observation.addProperty("context_state","LIVE");
        observation.addProperty("stop_at_observation","NONE");observation.addProperty("elapsed_ms",14939);
        observation.addProperty("bootstrap_exchange_tag",TAG);value.add("observation",observation);
        JsonObject exchange=new JsonObject();exchange.addProperty("bootstrap_exchange_tag",TAG);
        exchange.addProperty("family_authenticated",true);JsonArray exchanges=new JsonArray();exchanges.add(exchange);
        value.add("bootstrap_exchanges",exchanges);
        JsonObject cleanup=new JsonObject();cleanup.addProperty("source","CLEANUP");cleanup.addProperty("elapsed_ms",14944);
        value.add("local_stop",cleanup);return value;
    }
    private static String snapshot(JsonObject startup) {
        JsonObject value=new JsonObject();value.add("owner_startup",startup);return value.toString();
    }
    private static boolean recoverable(JsonObject value) {
        return RestrictedRecovery.bootstrapRetryable(4,3,false,false,snapshot(value));
    }
    private static JsonObject failed(String stage,String cause) {
        JsonObject value=startup();value.addProperty("stage",stage);value.addProperty("cause",cause);
        value.getAsJsonObject("observation").addProperty("error_category",cause);return value;
    }
    private static final List<String> ENTERING=List.of("SEED_CONNECT","SEED_ADMISSION","DEDICATED_CONNECT");
    private static final List<String> TALKING=List.of("SEED_READ","FAMILY_AUTH","HELLO_RECEIVE","REQUEST_SEND","DESCRIPTOR_RECEIVE","BYE_SEND","BYE_RECEIVE","DEDICATED_AUTH","DEDICATED_BIND");
    private static final List<String> OWN=List.of("STARTUP","OWNERSHIP_DRAIN","PROFILE","DIRECTORY","SEED_CREATE","DESCRIPTOR_VALIDATE","DEDICATED_CREATE","DEDICATED_MUX","CONTROL_REFRESH","UNKNOWN","");
    private static final List<String> CUT=List.of("DEADLINE","IO_DEADLINE","TIMEOUT_UNQUALIFIED","CLOSED_PIPE","EOF","CARRIER_CLOSED","EXCHANGE_CLOSED");
    private static final List<String> REFUSED=List.of("NONE","CANCELLED","CERTIFICATE_TIME_INVALID","CERTIFICATE_INVALID","CERTIFICATE_AUTHORITY","CERTIFICATE_HOSTNAME","PROTOCOL_REJECTED","CREDENTIALS_REJECTED","DESCRIPTOR_REJECTED");

    @Test public void aStartThatWasCutOffIsRepeatedAtEveryStepBetweenThePhoneAndTheServer() {
        for(String cause:CUT) {
            for(String stage:ENTERING)assertTrue(stage+" "+cause,recoverable(failed(stage,cause)));
            for(String stage:TALKING)assertTrue(stage+" "+cause,recoverable(failed(stage,cause)));
            for(String stage:OWN)assertFalse(stage+" "+cause,recoverable(failed(stage,cause)));
        }
        for(List<String> stages:List.of(ENTERING,TALKING,OWN))for(String stage:stages)
            assertEquals("the room was offered too long ago","DESCRIPTOR_VALIDATE".equals(stage),recoverable(failed(stage,"DESCRIPTOR_EXPIRED")));
    }
    @Test public void refusalsStayFinalEverywhere() {
        for(String cause:REFUSED)for(List<String> stages:List.of(ENTERING,TALKING,OWN))for(String stage:stages)
            assertFalse(stage+" "+cause,recoverable(failed(stage,cause)));
    }
    @Test public void anUnknownErrorCanOnlyBeARefusalOnceTheTwoEndsTalk() {
        for(String cause:List.of("UNKNOWN","PROVIDER_API","A_CAUSE_OF_A_LATER_VERSION")) {
            for(String stage:ENTERING)assertTrue(stage+" "+cause,recoverable(failed(stage,cause)));
            for(String stage:TALKING)assertFalse(stage+" "+cause,recoverable(failed(stage,cause)));
            for(String stage:OWN)assertFalse(stage+" "+cause,recoverable(failed(stage,cause)));
        }
    }
    @Test public void aStartThatUsedUpItsTimeIsRepeatedWhereverItStood() {
        for(String stage:TALKING) {
            JsonObject value=failed(stage,"CANCELLED");value.addProperty("status","CANCELLED");
            value.getAsJsonObject("observation").addProperty("context_state","CANCELLED");
            value.getAsJsonObject("observation").addProperty("stop_at_observation","STARTUP_BUDGET");
            assertFalse(recoverable(value));
            value.getAsJsonObject("local_stop").addProperty("source","STARTUP_BUDGET");assertTrue(stage,recoverable(value));
            value.addProperty("complete",false);assertFalse("it is not over yet",recoverable(value));
        }
    }
    @Test public void aStopByThePersonIsNotRepeated() {
        assertTrue(recoverable(startup()));
        String raw=snapshot(startup());
        assertFalse(RestrictedRecovery.bootstrapRetryable(4,3,false,true,raw));
        assertFalse(RestrictedRecovery.bootstrapRetryable(4,3,true,false,raw));
        assertFalse("the report of another start",RestrictedRecovery.bootstrapRetryable(5,3,false,false,raw));
        assertFalse(RestrictedRecovery.bootstrapRetryable(4,5,false,false,raw));
        for(String context:new String[]{"CANCELLED","UNKNOWN"}) {
            JsonObject value=startup();value.getAsJsonObject("observation").addProperty("context_state",context);assertFalse(recoverable(value));
        }
        JsonObject value=startup();value.getAsJsonObject("observation").addProperty("stop_at_observation","CONNECT_CANCEL");assertFalse(recoverable(value));
        value=startup();value.getAsJsonObject("local_stop").addProperty("source","CONNECT_CANCEL");assertFalse(recoverable(value));
        value=startup();value.getAsJsonObject("local_stop").addProperty("elapsed_ms",14938);assertFalse("the stop came first",recoverable(value));
        value=startup();value.addProperty("complete",false);assertFalse(recoverable(value));
        value=startup();value.getAsJsonObject("observation").addProperty("error_category","PROTOCOL_REJECTED");assertFalse("two different causes",recoverable(value));
    }
    private static final class ProbeHost implements Host {
        long time;int opens;boolean recovered;
        public long now(){return time;}
        public void pause(long millis){time+=millis;}
        public void open(String candidate,long deadline)throws Exception {
            opens++;if(opens>1&&!recovered)throw new Rejected(Failure.BOOTSTRAP_UNAVAILABLE,recoverable(startup()));
        }
        public void closeCandidate(){}
        public void release(){}
        public void remember(String candidate){}
        public void event(Event event){}
    }
    @Test public void recoveryWaitsAndCanSucceedWithoutNewConnect() {
        ProbeHost host=new ProbeHost();ConnectivityOrchestrator owner=new ConnectivityOrchestrator(host);
        owner.connect(Collections.emptyList(),null,null);assertEquals(State.CONNECTED,owner.state());
        owner.lost(Failure.NETWORK);assertEquals(State.RESTORING,owner.state());
        int opens=host.opens;owner.retryIfDue();assertEquals(opens,host.opens);
        host.recovered=true;host.time+=RECOVERY_BACKOFF_MS;owner.retryIfDue();
        assertEquals(State.CONNECTED,owner.state());assertEquals(opens+1,host.opens);
    }
    @Test public void persistentFailureCoolsDownAndCancelStopsRetry() {
        ProbeHost host=new ProbeHost();ConnectivityOrchestrator owner=new ConnectivityOrchestrator(host);
        owner.connect(Collections.emptyList(),null,null);owner.lost(Failure.NETWORK);
        for(int attempt=0;attempt<MAX_BOOTSTRAP_RECOVERIES;attempt++){host.time+=MAX_RECOVERY_BACKOFF_MS;owner.retryIfDue();}
        assertEquals(State.RESTORING,owner.state());assertEquals(2+MAX_BOOTSTRAP_RECOVERIES,host.opens);
        int waiting=host.opens;host.time+=RECOVERY_COOLDOWN_MS-1;owner.retryIfDue();assertEquals(waiting,host.opens);
        host=new ProbeHost();owner=new ConnectivityOrchestrator(host);
        owner.connect(Collections.emptyList(),null,null);owner.lost(Failure.NETWORK);
        int opens=host.opens;owner.interrupt(Failure.CANCELLED);host.time+=MAX_RECOVERY_BACKOFF_MS;owner.retryIfDue();
        assertEquals(State.DISCONNECTED,owner.state());assertEquals(opens,host.opens);
    }
}
