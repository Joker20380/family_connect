package com.familyconnect.app;

import com.google.gson.*;
import java.util.*;
import org.junit.Test;
import static org.junit.Assert.*;
import static com.familyconnect.app.ConnectionAttempts.*;

public final class ConnectionAttemptsTest {
    @Test public void singleDataFailureNeverMarksVpnFailedOrReplacesCause()throws Exception{
        ConnectionAttempts history=new ConnectionAttempts();String id=history.begin("tcp","nl-amsterdam-1","WIFI",1000);
        history.state(id,"CONNECTED");history.data(id,"tcp","WIFI",new DataTransferProbe.Result(DataTransferProbe.Outcome.INCOMPLETE,16384,200,15000),16000);
        JsonObject entry=history.latest(16000);assertEquals("CONNECTED",entry.get("state").getAsString());assertEquals("NONE",entry.get("first_error").getAsString());
        JsonObject event=entry.getAsJsonArray("events").get(1).getAsJsonObject();assertEquals(16384,event.get("data_bytes").getAsInt());assertEquals("INCOMPLETE",event.get("data_outcome").getAsString());
        ConnectionAttempts restored=new ConnectionAttempts();restored.restore(history.encode(16000),16000);assertEquals(entry,restored.latest(16000));
        event.addProperty("stage","DNS");assertThrows(IllegalArgumentException.class,()->online(entry));
        String newer=history.begin("awg","nl-amsterdam-2","WIFI",17000);history.data(id,"tcp","WIFI",new DataTransferProbe.Result(DataTransferProbe.Outcome.COMPLETE,65536,200,100),18000);
        assertEquals(newer,history.latest(18000).get("id").getAsString());assertEquals(1,history.latest(18000).getAsJsonArray("events").size());
    }
    @Test public void everyEventKeepsTheServerItBelongsTo()throws Exception{
        ConnectionAttempts history=new ConnectionAttempts();String id=history.begin("telemost","nl-amsterdam-1","WIFI",1000);
        history.event(id,Stage.HANDSHAKE,"restricted","WIFI",Result.FAILED,Code.SERVER_NO_REPLY,Source.NONE,0,16000,15000,null);
        history.gateway(id,"nl-amsterdam-2");
        history.event(id,Stage.HANDSHAKE,"restricted","WIFI",Result.OK,Code.NONE,Source.NONE,0,20000,3000,null);
        JsonObject entry=history.latest(20000);List<String> servers=new ArrayList<>();
        for(JsonElement event:entry.getAsJsonArray("events"))servers.add(event.getAsJsonObject().get("gateway").getAsString());
        assertEquals(List.of("nl-amsterdam-1","nl-amsterdam-1","nl-amsterdam-2"),servers);
        assertEquals("nl-amsterdam-2",entry.get("gateway").getAsString());assertEquals("SERVER_NO_REPLY",entry.get("first_error").getAsString());
        ConnectionAttempts restored=new ConnectionAttempts();restored.restore(history.encode(20000),20000);assertEquals(entry,restored.latest(20000));
        assertNotNull(online(entry));
        history.gateway(id,"https://example.invalid");assertEquals("UNKNOWN",history.latest(20000).get("gateway").getAsString());
        history.gateway(id,"de-frankfurt-1");assertEquals("de-frankfurt-1",history.latest(20000).get("gateway").getAsString());
        String newer=history.begin("telemost","nl-amsterdam-1","WIFI",21000);history.gateway(id,"nl-amsterdam-2");
        assertEquals("a late event of an old attempt changes nothing","nl-amsterdam-1",history.latest(21000).get("gateway").getAsString());
        assertEquals(newer,history.latest(21000).get("id").getAsString());
    }
    @Test public void terminationActorIsBoundedAndIndependentOfFirstCause(){
        ConnectionAttempts history=new ConnectionAttempts();String id=history.begin("tcp","nl-amsterdam-1","WIFI",1000);
        history.event(id,Stage.HANDSHAKE,"tcp","WIFI",Result.FAILED,Code.TLS_FAILED,Source.NONE,0,1100,100,null);
        history.terminated(id,"tcp","WIFI",Result.CANCELLED,Code.CANCELLED,Actor.USER,1200,200);
        JsonObject entry=history.latest(1200);assertEquals("TLS_FAILED",entry.get("first_error").getAsString());
        assertEquals("USER",entry.getAsJsonArray("events").get(2).getAsJsonObject().get("actor").getAsString());
        assertNotNull(online(entry));entry.getAsJsonArray("events").get(0).getAsJsonObject().addProperty("actor","USER");
        assertThrows(IllegalArgumentException.class,()->online(entry));
    }
    @Test public void nativeTcpCodesHaveDistinctSafeMeaning(){
        assertEquals(Code.NONE,tcpFailure(0));assertEquals(Code.NONE,tcpFailure(-1));assertEquals(Code.NONE,tcpFailure(999));
        assertEquals(Code.SERVER_NO_REPLY,tcpFailure(1));assertEquals(Code.CONNECTION_RESET,tcpFailure(2));
        assertEquals(Code.CONNECTION_REFUSED,tcpFailure(3));assertEquals(Code.TLS_FAILED,tcpFailure(4));
    }
    @Test public void selectedMeshTraceRetainsSourceHttpAndImportCause(){
        ConnectionAttempts history=new ConnectionAttempts();String id=history.begin("auto","nl-amsterdam-1","WIFI",1000);
        JsonObject trace=JsonParser.parseString("{\"refresh_result\":\"FETCH_FAILED\",\"selected_source\":\"CACHE\",\"http_status\":503,\"private_key\":\"never copied\",\"import_stages\":[{\"stage\":\"CONFIG_VERIFY\",\"result\":\"READY\",\"at_ms\":1100,\"duration_ms\":13}]}").getAsJsonObject();
        history.readiness(id,trace,"WIFI",1200,200);JsonObject entry=history.latest(1200);
        assertEquals("CONFIG_SERVICE",entry.get("first_error").getAsString());assertFalse(entry.toString().contains("never copied"));
        JsonArray events=entry.getAsJsonArray("events");assertEquals("CONFIG_CACHED",events.get(2).getAsJsonObject().get("code").getAsString());
        assertEquals(13,events.get(3).getAsJsonObject().get("duration_ms").getAsInt());
        String newer=history.begin("tcp","nl-amsterdam-2","CELLULAR",1300);history.readiness(id,trace,"WIFI",1400,300);
        assertEquals(newer,history.latest(1400).get("id").getAsString());assertEquals(1,history.latest(1400).getAsJsonArray("events").size());
        trace.addProperty("refresh_result","PERSISTENCE_FAILED");trace.addProperty("selected_source","NONE");trace.addProperty("http_status",200);
        history.readiness(newer,trace,"CELLULAR",1500,100);assertEquals("STORAGE_FAILED",history.latest(1500).get("first_error").getAsString());
    }
    @Test public void aLateOutageOfTheSettingsServerIsNotTheReasonOfALaterFailure(){
        ConnectionAttempts history=new ConnectionAttempts();String id=history.begin("telemost","nl-amsterdam-1","CELLULAR",1000);
        JsonObject trace=JsonParser.parseString("{\"refresh_result\":\"FETCH_FAILED\",\"selected_source\":\"CACHE\",\"http_status\":0}").getAsJsonObject();
        history.readiness(id,trace,"CELLULAR",31000,30000,true);
        JsonArray events=history.latest(31000).getAsJsonArray("events");assertEquals("the kept settings were named before",2,events.size());
        JsonObject late=events.get(1).getAsJsonObject();
        assertEquals("SKIPPED",late.get("result").getAsString());assertEquals("CONFIG_NETWORK",late.get("code").getAsString());
        assertEquals("NONE",history.latest(31000).get("first_error").getAsString());
        history.event(id,Stage.HANDSHAKE,"restricted","CELLULAR",Result.FAILED,Code.SERVER_NO_REPLY,Source.NONE,0,40000,9000,null);
        assertEquals("SERVER_NO_REPLY",history.latest(40000).get("first_error").getAsString());
        // The settings server speaks about the access of this phone, also when it answers late.
        String refused=history.begin("telemost","nl-amsterdam-1","CELLULAR",50000);
        trace.addProperty("refresh_result","AUTHORIZATION_REJECTED");trace.addProperty("http_status",403);trace.addProperty("selected_source","NONE");
        history.readiness(refused,trace,"CELLULAR",56000,6000,true);
        assertEquals("ACCESS_DENIED",history.latest(56000).get("first_error").getAsString());
        String renewed=history.begin("telemost","nl-amsterdam-1","CELLULAR",60000);
        trace.addProperty("refresh_result","READY");trace.addProperty("http_status",200);trace.addProperty("selected_source","REFRESH");
        history.readiness(renewed,trace,"CELLULAR",66000,6000,true);
        late=history.latest(66000).getAsJsonArray("events").get(1).getAsJsonObject();
        assertEquals("OK",late.get("result").getAsString());assertEquals("SERVER",late.get("source").getAsString());
    }
    @Test public void beginPrecedesConfigurationAndNewModeDoesNotInheritMesh(){
        ConnectionAttempts history=new ConnectionAttempts();String old=history.begin("telemost","nl-amsterdam-1","WIFI",1000);
        history.event(old,Stage.ENGINE,"restricted","WIFI",Result.FAILED,Code.SERVER_NO_REPLY,Source.NONE,0,1100,100,null);
        String current=history.begin("awg","nl-amsterdam-2","CELLULAR",1200);
        history.event(old,Stage.TERMINATED,"restricted","WIFI",Result.FAILED,Code.INTERNAL,Source.NONE,0,1300,100,null);
        JsonObject latest=history.latest(1300);assertEquals(current,latest.get("id").getAsString());
        assertEquals("awg",latest.get("mode").getAsString());assertEquals("NONE",latest.get("first_error").getAsString());
        assertEquals(1,latest.getAsJsonArray("events").size());assertEquals("CONFIG_FETCH",latest.getAsJsonArray("events").get(0).getAsJsonObject().get("stage").getAsString());
    }
    @Test public void firstCauseSurvivesCleanupAndCancellation(){
        ConnectionAttempts history=new ConnectionAttempts();String id=history.begin("auto","nl-amsterdam-1","WIFI",1000);
        history.event(id,Stage.CONFIG_FETCH,"auto","WIFI",Result.FAILED,Code.CONFIG_SERVICE,Source.SERVER,503,1200,200,null);
        history.event(id,Stage.TERMINATED,"auto","WIFI",Result.FAILED,Code.INTERNAL,Source.NONE,0,1300,100,null);
        history.event(id,Stage.TERMINATED,"auto","WIFI",Result.CANCELLED,Code.CANCELLED,Source.NONE,0,1400,0,null);
        assertEquals("CONFIG_SERVICE",history.latest(1400).get("first_error").getAsString());
    }
    @Test public void frozenTransferIsOfferedOnlyForTheModeAndNetworkThatAreStillInUse(){
        ConnectionAttempts history=new ConnectionAttempts();String id=history.begin("auto","nl-amsterdam-1","CELLULAR",1000);
        assertFalse(transferStalled(null));assertFalse(transferStalled(history.latest(1000)));
        history.event(id,Stage.DNS,"tcp","CELLULAR",Result.OK,Code.NONE,Source.NONE,0,1100,0,null);
        history.event(id,Stage.DATA,"tcp","CELLULAR",Result.FAILED,Code.DATA_STALLED,Source.NONE,0,1200,0,null);
        assertFalse(transferStalled(history.latest(1200)));
        history.state(id,"CONNECTED");assertTrue(transferStalled(history.latest(1200)));assertEquals("DATA_STALLED",history.latest(1200).get("first_error").getAsString());
        history.event(id,Stage.HANDSHAKE,"tcp","WIFI",Result.STARTED,Code.NETWORK_CHANGED,Source.NONE,0,1300,0,null);assertFalse(transferStalled(history.latest(1300)));
        history.event(id,Stage.DATA,"tcp","WIFI",Result.FAILED,Code.DATA_STALLED,Source.NONE,0,1400,0,null);assertTrue(transferStalled(history.latest(1400)));
        history.event(id,Stage.DATA,"tcp","WIFI",Result.STARTED,Code.NONE,Source.NONE,0,1450,0,null);
        history.data(id,"tcp","WIFI",new DataTransferProbe.Result(DataTransferProbe.Outcome.INCOMPLETE,16384,206,5000,true),1460);assertTrue(transferStalled(history.latest(1460)));
        history.data(id,"tcp","WIFI",new DataTransferProbe.Result(DataTransferProbe.Outcome.COMPLETE,65536,206,900),1500);assertFalse(transferStalled(history.latest(1500)));
        history.state(id,"FAILED");assertFalse(transferStalled(history.latest(1500)));
    }
    @Test public void twentyAttemptsSevenDaysAndBoundedStagesSurviveRestore()throws Exception{
        ConnectionAttempts history=new ConnectionAttempts();String id="";
        for(int index=0;index<25;index++)id=history.begin("tcp","nl-amsterdam-1","WIFI",1000+index);
        for(int index=0;index<100;index++)history.event(id,Stage.DNS,"tcp","WIFI",Result.OK,Code.NONE,Source.NONE,0,2000+index,100,Map.of("rx_bytes",(long)index));
        assertEquals(20,history.snapshot(2200).getAsJsonArray("attempts").size());assertEquals(EVENTS,history.latest(2200).getAsJsonArray("events").size());
        ConnectionAttempts copy=new ConnectionAttempts();copy.restore(history.encode(2200),2200);assertEquals(history.snapshot(2200),copy.snapshot(2200));
        assertNull(copy.latest(RETENTION_MS+3000));
    }
    @Test public void unknownFieldsPrivateTextAndCorruptStorageCannotBeExported()throws Exception{
        ConnectionAttempts history=new ConnectionAttempts();String id=history.begin("private-profile","192.0.2.1","private-wifi",1000);
        history.event(id,Stage.HANDSHAKE,"tcp","WIFI",Result.OK,Code.NONE,Source.NONE,0,1100,0,Map.of("site",123L,"rx_bytes",20L));
        String encoded=history.snapshot(1200).toString();assertFalse(encoded.contains("private"));assertFalse(encoded.contains("192.0.2.1"));assertFalse(encoded.contains("site"));
        JsonObject poisoned=history.latest(1200);poisoned.addProperty("profile","secret");assertThrows(IllegalArgumentException.class,()->online(poisoned));
        JsonObject event=history.latest(1200);event.getAsJsonArray("events").get(0).getAsJsonObject().addProperty("code","private.example");assertThrows(IllegalArgumentException.class,()->online(event));
        assertThrows(Exception.class,()->history.restore(new byte[]{1,2,3},1200));
    }
    @Test public void onlineProjectionIsBoundedAndOldVersionKeepsLegacyContract()throws Exception{
        ConnectionAttempts history=new ConnectionAttempts();String id=history.begin("auto","nl-amsterdam-1","CELLULAR",1000000);
        for(int index=0;index<32;index++)history.event(id,Stage.HANDSHAKE,"awg","CELLULAR",Result.OK,Code.NONE,Source.CACHE,200,1000100+index,100,
            Map.of("handshake_at_ms",MAX_NUMBER,"rx_bytes",MAX_NUMBER,"tx_bytes",MAX_NUMBER));
        history.data(id,"awg","CELLULAR",new DataTransferProbe.Result(DataTransferProbe.Outcome.COMPLETE,65536,200,1234),1000800);
        JsonObject ring=new JsonObject();ring.add("connection_attempt",history.latest(1001000));
        assertFalse(SupportSnapshot.project(ring,126,1001000).has("attempt"));
        JsonObject report=SupportSnapshot.project(ring,129,1001000);assertTrue(report.has("attempt"));
        assertTrue(report.getAsJsonObject("attempt").getAsJsonArray("events").size()<=8);assertTrue(report.toString().getBytes(java.nio.charset.StandardCharsets.UTF_8).length<=4096);
        String output=System.getProperty("fixture.attempt.report");if(output!=null)java.nio.file.Files.write(new java.io.File(output).toPath(),report.toString().getBytes(java.nio.charset.StandardCharsets.UTF_8));
    }
    @Test public void theLastFailureStaysAfterTheNextConnection()throws Exception{
        ConnectionAttempts history=new ConnectionAttempts();assertNull(history.failure(1000));
        String closed=history.begin("auto","nl-amsterdam-1","WIFI",1000);history.terminated(closed,"auto","WIFI",Result.CANCELLED,Code.CANCELLED,Actor.USER,2000,1000);history.state(closed,"DISCONNECTED");
        assertNull("What the person has stopped is no failure",history.failure(3000));
        String failed=history.begin("tcp","nl-amsterdam-1","WIFI",4000);history.event(failed,Stage.HANDSHAKE,"tcp","WIFI",Result.FAILED,Code.SERVER_NO_REPLY,Source.NONE,0,5000,900,null);
        assertNull("The attempt still goes on",history.failure(5000));
        history.terminated(failed,"tcp","WIFI",Result.FAILED,Code.INTERNAL,Actor.SERVICE,6000,2000);history.state(failed,"FAILED");
        assertEquals(failed,history.failure(6000).get("id").getAsString());
        history.state(failed,"DISCONNECTED");assertEquals("It stays one after the person has closed it",failed,history.failure(6000).get("id").getAsString());
        String good=history.begin("awg","nl-amsterdam-2","WIFI",7000);history.event(good,Stage.DATA,"awg","WIFI",Result.OK,Code.NONE,Source.NONE,0,8000,100,null);history.state(good,"CONNECTED");
        assertEquals(failed,history.failure(9000).get("id").getAsString());assertEquals(good,history.latest(9000).get("id").getAsString());
        // Nobody can change the history through what is shown.
        history.failure(9000).addProperty("state","CONNECTED");assertEquals("DISCONNECTED",history.failure(9000).get("state").getAsString());
        ConnectionAttempts restored=new ConnectionAttempts();restored.restore(history.encode(9000),9000);assertEquals(history.failure(9000),restored.failure(9000));
        assertNull("It is forgotten with the rest",history.failure(4000+RETENTION_MS+3001));
    }
}
