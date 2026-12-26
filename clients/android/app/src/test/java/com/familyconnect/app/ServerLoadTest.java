package com.familyconnect.app;
import org.junit.Test;
import static org.junit.Assert.*;
public class ServerLoadTest {
    private static final String JSON="{\"schema\":1,\"gateways\":{\"nl\":{\"country\":\"nl\",\"observed_at\":1000,\"cpu_percent\":30,\"rx_mbps\":900,\"tx_mbps\":100,\"capacity_mbps\":200,\"capacity_direction\":\"egress\",\"capacity_basis\":\"provider-default-estimate\"}}}";
    @Test public void egressEstimate(){ServerLoad s=ServerLoad.parse(JSON,"nl",1010);assertEquals(50,s.percent,0);assertTrue(s.estimated);}
    @Test public void unknownCapacity(){assertNull(ServerLoad.parse(JSON.replace("\"capacity_mbps\":200","\"capacity_mbps\":null"),"nl",1010).percent);}
    @Test public void staleAndWrongServer(){for(String country:new String[]{"ru","xx"}){try{ServerLoad.parse(JSON,country,1010);fail();}catch(RuntimeException expected){}}for(double now:new double[]{1046,980}){try{ServerLoad.parse(JSON,"nl",now);fail();}catch(RuntimeException expected){}}}
    private String nodes(){
        com.google.gson.JsonObject root=com.google.gson.JsonParser.parseString(JSON).getAsJsonObject();
        com.google.gson.JsonObject nodes=new com.google.gson.JsonObject();
        for(int index=1;index<=2;index++){
            String target="nl-amsterdam-"+index;
            com.google.gson.JsonObject node=root.getAsJsonObject("gateways").getAsJsonObject("nl").deepCopy();
            node.addProperty("gateway_id",target);node.addProperty("cpu_percent",index*40);
            nodes.add(target,node);
        }
        root.add("nodes",nodes);return root.toString();
    }
    @Test public void explicitNodesHaveIndependentLoadAndIdentity(){
        assertEquals(50,ServerLoad.parse(nodes(),"nl-amsterdam-1",1010).percent,0);
        ServerLoad secondary=ServerLoad.parse(nodes(),"nl-amsterdam-2",1010);
        assertEquals(80,secondary.percent,0);assertEquals("nl-amsterdam-2",secondary.country);
    }
    private static ServerLoad sample(double at,double cpu,Double percent){return new ServerLoad("nl",at,cpu,0,0,percent,true);}
    @Test public void onlyAClearAndFreshDifferenceMakesAServerBusier(){
        assertTrue(ServerLoad.busier(sample(1000,10,70.0),sample(1000,10,40.0),1010));
        assertFalse(ServerLoad.busier(sample(1000,10,69.9),sample(1000,10,40.0),1010));
        assertFalse("the other one is the busy one",ServerLoad.busier(sample(1000,10,40.0),sample(1000,10,70.0),1010));
        assertFalse(ServerLoad.busier(sample(1000,10,90.0),null,1010));assertFalse(ServerLoad.busier(null,sample(1000,10,0.0),1010));
        assertFalse(ServerLoad.busier(sample(1000,10,90.0),sample(1000,10,0.0),1046));
        assertFalse(ServerLoad.busier(sample(1000,10,90.0),sample(950,10,0.0),1010));
        // A share of the line is comparable only with another one, the processor always.
        assertTrue(ServerLoad.busier(sample(1000,80,null),sample(1000,50,50.0),1010));
        assertFalse(ServerLoad.busier(sample(1000,20,95.0),sample(1000,10,null),1010));
        assertFalse("nothing was shown yet",ServerLoad.busier("nl-amsterdam-1","nl-amsterdam-2",1010));
    }
    @Test public void aServerOfTheListHasItsOwnLoadByItsCountry(){
        com.google.gson.JsonObject root=com.google.gson.JsonParser.parseString(nodes()).getAsJsonObject();
        com.google.gson.JsonObject frankfurt=root.getAsJsonObject("nodes").getAsJsonObject("nl-amsterdam-1").deepCopy();
        frankfurt.addProperty("gateway_id","de-frankfurt-1");frankfurt.addProperty("country","de");frankfurt.addProperty("cpu_percent",60);
        root.getAsJsonObject("nodes").add("de-frankfurt-1",frankfurt);
        com.google.gson.JsonObject berlin=frankfurt.deepCopy();berlin.addProperty("gateway_id","de-berlin-1");berlin.addProperty("country","nl");
        root.getAsJsonObject("nodes").add("de-berlin-1",berlin);
        root.getAsJsonObject("nodes").add("DE-berlin-2",frankfurt.deepCopy());
        java.util.Map<String,ServerLoad> result=ServerLoad.parseAll(root.toString(),1010);
        ServerLoad load=result.get("de-frankfurt-1");assertEquals(60,load.percent,0);assertEquals("de-frankfurt-1",load.country);
        assertFalse("the country must be the one of the identifier",result.containsKey("de-berlin-1"));
        assertFalse("not the form of an identifier",result.containsKey("DE-berlin-2"));
        assertTrue(result.containsKey("nl-amsterdam-1")&&result.containsKey("nl-amsterdam-2"));
    }
    @Test public void countryAggregateNeverSubstitutesForMissingNode(){
        assertFalse(ServerLoad.parseAll(JSON,1010).containsKey("nl-amsterdam-1"));
        assertFalse(ServerLoad.parseAll(JSON,1010).containsKey("nl-amsterdam-2"));
    }
    @Test public void wrongBindingStaleAndMalformedNodesAreIsolated(){
        for(String mutation:new String[]{"wrong-id","stale","country","malformed","missing-id"}){
            com.google.gson.JsonObject root=com.google.gson.JsonParser.parseString(nodes()).getAsJsonObject();
            com.google.gson.JsonObject node=root.getAsJsonObject("nodes").getAsJsonObject("nl-amsterdam-2");
            if(mutation.equals("wrong-id"))node.addProperty("gateway_id","nl-amsterdam-1");
            if(mutation.equals("stale"))node.addProperty("observed_at",900);
            if(mutation.equals("country"))node.addProperty("country","ru");
            if(mutation.equals("malformed"))node.add("cpu_percent",new com.google.gson.JsonArray());
            if(mutation.equals("missing-id"))node.remove("gateway_id");
            java.util.Map<String,ServerLoad> result=ServerLoad.parseAll(root.toString(),1010);
            assertTrue(result.containsKey("nl-amsterdam-1"));assertTrue(result.containsKey("nl"));
            assertFalse(mutation,result.containsKey("nl-amsterdam-2"));
        }
    }
}
