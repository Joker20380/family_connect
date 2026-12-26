package com.familyconnect.app;

import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import org.junit.Test;
import static org.junit.Assert.*;

public class ServerListTest {
    private static JsonObject vectors()throws Exception{
        try(var input=ServerListTest.class.getResourceAsStream("/server-list-v1.json")){assertNotNull(input);return ControlJson.parse(input.readAllBytes()).getAsJsonObject();}
    }
    @Test public void everyVectorOfTheListIsJudgedAsThePythonCheckJudgesIt()throws Exception{
        JsonObject fixture=vectors();byte[] anchor=Base64.getDecoder().decode(fixture.get("anchor").getAsString());int accepted=0,refused=0;
        for(JsonElement entry:fixture.getAsJsonArray("lists")){
            JsonObject sample=entry.getAsJsonObject();String name=sample.get("name").getAsString();
            byte[] envelope=sample.getAsJsonObject("envelope").toString().getBytes(StandardCharsets.UTF_8);long floor=sample.get("floor").getAsLong();
            String previous=sample.has("previous_hash")?sample.get("previous_hash").getAsString():null;
            if("SAME".equals(previous))previous=ControlProtocol.hash(Base64.getDecoder().decode(sample.getAsJsonObject("envelope").get("payload").getAsString()));
            String earlier=previous;
            if(!sample.get("valid").getAsBoolean()){assertThrows(name,Exception.class,()->ServerList.verify(envelope,anchor,floor,earlier));refused++;continue;}
            ServerList listed=ServerList.verify(envelope,anchor,floor,earlier);accepted++;
            assertEquals(name,sample.getAsJsonArray("ids").size(),listed.servers.size());
            for(int index=0;index<listed.servers.size();index++)assertEquals(name,sample.getAsJsonArray("ids").get(index).getAsString(),listed.idents()[index]);
        }
        assertTrue(accepted>=3&&refused>=15);
    }
    @Test public void aListNamesAndPlacesEveryServer()throws Exception{
        JsonObject fixture=vectors();byte[] anchor=Base64.getDecoder().decode(fixture.get("anchor").getAsString());
        byte[] envelope=fixture.getAsJsonArray("lists").get(0).getAsJsonObject().getAsJsonObject("envelope").toString().getBytes(StandardCharsets.UTF_8);
        ServerList listed=ServerList.verify(envelope,anchor,0,null);ServerList.Server third=listed.find("de-frankfurt-1");
        assertEquals("Франкфурт",third.name(true));assertEquals("Frankfurt",third.name(false));assertEquals("de",third.country);
        assertEquals(50.11,third.latitude,1e-9);assertEquals(8.68,third.longitude,1e-9);assertEquals(3,listed.sequence);assertNull(listed.find("ru"));
        assertThrows(Exception.class,()->ServerList.verify(envelope,new byte[32],0,null));
    }
    @Test public void withoutAListTheApplicationOffersTheServersItWasBuiltWith(){
        assertArrayEquals(ControlFriendsCatalog.GATEWAYS.toArray(new String[0]),ServerList.BUILT_IN.idents());
        for(String target:ServerList.BUILT_IN.idents())assertTrue(ServerList.ident(target));
        for(String wrong:new String[]{"ru","nl",null,"","nl-amsterdam-0","NL-amsterdam-1","nl-amsterdam-1 ","../nl-amsterdam-1"})assertFalse(String.valueOf(wrong),ServerList.ident(wrong));
    }

    /** The three-server list of the shared vectors: the two built-in servers and Frankfurt. */
    static ServerList threeServers()throws Exception{
        try(var input=ServerListTest.class.getResourceAsStream("/server-list-v1.json")){
            var fixture=ControlJson.parse(input.readAllBytes()).getAsJsonObject();
            byte[] anchor=java.util.Base64.getDecoder().decode(fixture.get("anchor").getAsString());
            return ServerList.verify(fixture.getAsJsonArray("lists").get(0).getAsJsonObject().getAsJsonObject("envelope").toString().getBytes(java.nio.charset.StandardCharsets.UTF_8),anchor,0,null);
        }
    }
    @Test public void theListOfferedIsTheBuiltInOneUntilAnotherIsOffered()throws Exception{
        assertSame(ServerList.BUILT_IN,ServerList.current());
        try{ServerList.offer(threeServers());assertArrayEquals(new String[]{"nl-amsterdam-1","nl-amsterdam-2","de-frankfurt-1"},ServerList.current().idents());}
        finally{ServerList.offer(null);}
        assertSame(ServerList.BUILT_IN,ServerList.current());
    }
}
