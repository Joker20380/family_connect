package com.familyconnect.app;

import com.google.gson.JsonElement;
import com.google.gson.JsonObject;
import java.nio.charset.StandardCharsets;
import java.util.Base64;
import org.junit.Test;
import static org.junit.Assert.*;

public class ServerCatalogTest {
    private static JsonObject fixture(String name)throws Exception{
        try(var input=ServerCatalogTest.class.getResourceAsStream("/"+name)){assertNotNull(input);return ControlJson.parse(input.readAllBytes()).getAsJsonObject();}
    }
    private static byte[] bytes(JsonObject value){return value.toString().getBytes(StandardCharsets.UTF_8);}

    @Test public void everyVectorOfTheCatalogueIsJudgedAsThePythonCheckJudgesIt()throws Exception{
        JsonObject vectors=fixture("server-list-v1.json");byte[] anchor=Base64.getDecoder().decode(vectors.get("anchor").getAsString());
        String device=vectors.get("device").getAsString();byte[] key=Base64.getDecoder().decode(vectors.get("wireguard_key").getAsString());
        int accepted=0,refused=0;
        for(JsonElement entry:vectors.getAsJsonArray("configurations")){
            JsonObject sample=entry.getAsJsonObject();String name=sample.get("name").getAsString(),target=sample.get("target").getAsString();
            JsonObject reply=sample.getAsJsonObject("reply");long floor=sample.get("floor").getAsLong();
            String previous=sample.has("previous_hash")?sample.get("previous_hash").getAsString():null;
            if(!sample.get("valid").getAsBoolean()){assertThrows(name,Exception.class,()->ServerCatalog.verifyConfiguration(reply,anchor,device,target,key,floor,previous));refused++;continue;}
            ServerCatalog.Configuration made=ServerCatalog.verifyConfiguration(reply,anchor,device,target,key,floor,previous);accepted++;
            assertEquals(name,target,made.ident);assertEquals(name,target.substring(0,2),made.country);assertEquals(name,7,made.sequence);
            String credential=reply.get("tcp_id").getAsString(),address=reply.get("address").getAsString();
            assertTrue(name,made.tcp.contains("\"id\":\""+credential+"\"")&&!made.tcp.contains("DEVICE_CREDENTIAL"));
            assertTrue(name,made.awg.contains("Address = "+address+"\n")&&!made.awg.contains("LOCAL_DEVICE_KEY")&&!made.awg.contains("ASSIGNED_ADDRESS"));
            assertFalse(name,made.toString().contains(made.tcp)||made.toString().contains(made.awg)||made.toString().contains(Base64.getEncoder().encodeToString(key)));
            ServerCatalog catalog=ServerCatalog.verify(bytes(reply.getAsJsonObject("catalog")),anchor,0,null);
            assertEquals(name,made.sequence,catalog.sequence);assertEquals(name,made.digest,catalog.digest);assertTrue(name,catalog.servers.containsKey(target));
            // The check of the two built-in servers knows nothing of schema 4, and this check nothing of schema 3.
            assertThrows(name,Exception.class,()->ControlFriendsCatalog.verify(bytes(reply.getAsJsonObject("catalog")),anchor,0,3));
        }
        assertTrue(accepted>=2&&refused>=15);
    }
    @Test public void aCatalogueOfTheTwoBuiltInServersIsNotACatalogueOfTheList()throws Exception{
        JsonObject earlier=fixture("friends-selection-v3.json");byte[] anchor=Base64.getDecoder().decode(earlier.get("anchor").getAsString());
        JsonObject reply=earlier.getAsJsonArray("cases").get(0).getAsJsonObject().getAsJsonObject("reply");
        ControlFriendsCatalog.verify(bytes(reply.getAsJsonObject("catalog")),anchor,0,3);
        assertThrows(Exception.class,()->ServerCatalog.verify(bytes(reply.getAsJsonObject("catalog")),anchor,0,null));
        byte[] key=new byte[32];java.util.Arrays.fill(key,(byte)1);
        assertThrows(Exception.class,()->ServerCatalog.verifyConfiguration(reply,anchor,earlier.get("device").getAsString(),"nl-amsterdam-1",key,0,null));
    }
    @Test public void anotherKeySignsNothing()throws Exception{
        JsonObject vectors=fixture("server-list-v1.json");
        JsonObject reply=vectors.getAsJsonArray("configurations").get(0).getAsJsonObject().getAsJsonObject("reply");
        assertThrows(Exception.class,()->ServerCatalog.verify(bytes(reply.getAsJsonObject("catalog")),new byte[32],0,null));
    }
}
