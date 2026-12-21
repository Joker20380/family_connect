package com.familyconnect.app;

import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import java.util.List;
import org.junit.Test;
import static org.junit.Assert.*;

public class AwgDiagnosticSampleTest {
    private static final String PEER="03".repeat(32);
    private String raw(long rx,long tx){return "private_key=DO_NOT_EXPORT\nheader_protection_key=DO_NOT_EXPORT\npublic_key="+PEER+"\npreshared_key=DO_NOT_EXPORT\nendpoint=192.0.2.1:51823\nrx_bytes="+rx+"\ntx_bytes="+tx+"\nlast_handshake_time_sec=100\nlast_handshake_time_nsec=250000000\n";}
    @Test public void capturesNativeFactsAndMonotonicDeltaWithoutSecrets(){
        AwgDiagnosticSample observer=new AwgDiagnosticSample(PEER);
        JsonObject first=observer.sample(raw(10,20),1000000,500,true);
        JsonObject second=observer.sample(raw(13,25),900000,700,true);
        assertEquals("OBSERVED",first.get("status").getAsString());assertEquals(100250,first.get("last_handshake_ms").getAsLong());
        assertFalse(first.has("delta_rx_bytes"));assertEquals(3,second.get("delta_rx_bytes").getAsLong());assertEquals(5,second.get("delta_tx_bytes").getAsLong());
        assertEquals(200,second.get("delta_elapsed_ms").getAsLong());assertEquals(first.get("attempt"),second.get("attempt"));
        assertFalse(second.toString().contains("DO_NOT_EXPORT"));assertFalse(second.toString().contains(PEER));
    }
    @Test public void refusesMissingDuplicateForeignAndContradictoryStats(){
        for(String broken:new String[]{null,"",raw(1,2).replace(PEER,"04".repeat(32)),raw(1,2)+"public_key="+PEER+"\n",raw(1,2)+"rx_bytes=4\n",
                raw(1,2).replace("rx_bytes=1\n",""),raw(1,2).replace("rx_bytes=1","rx_bytes=-1"),raw(1,2).replace("250000000","1000000000"),raw(1,2).replace("192.0.2.1:51823","secret.invalid:51823"),"x".repeat(131073)}){
            JsonObject sample=new AwgDiagnosticSample(PEER).sample(broken,1000,500,true);
            assertEquals("UNAVAILABLE",sample.get("status").getAsString());assertFalse(sample.has("endpoint"));assertFalse(sample.has("rx_bytes"));
        }
    }
    @Test public void neverReusesPreviousObservationAfterLossOrCounterReset(){
        AwgDiagnosticSample observer=new AwgDiagnosticSample(PEER);observer.sample(raw(10,20),1000,500,true);
        assertFalse(observer.sample(null,1001,600,false).has("rx_bytes"));
        assertFalse(observer.sample(raw(12,21),1002,700,true).has("delta_rx_bytes"));
        assertFalse(observer.sample(raw(1,1),1003,800,true).has("delta_rx_bytes"));
        assertFalse(observer.sample(raw(2,2),1004,800,true).has("delta_rx_bytes"));
        assertEquals(0,new AwgDiagnosticSample(PEER).sample(raw(0,0).replace("time_sec=100","time_sec=0").replace("time_nsec=250000000","time_nsec=0"),1000,500,true).get("last_handshake_ms").getAsLong());
    }
    @Test public void exportIsExplicitAllowlistAndNumericNetworkMetadataOnly(){
        JsonObject input=new AwgDiagnosticSample(PEER).sample(raw(1,2),1000,500,true);
        input.addProperty("profile","DO_NOT_EXPORT");input.addProperty("private_key","DO_NOT_EXPORT");input.addProperty("gateway","DO_NOT_EXPORT");
        JsonArray routes=new JsonArray();routes.add("0.0.0.0/0");routes.add("DO_NOT_EXPORT");routes.add("192.0.2.0/99");input.add("vpn_routes",routes);
        JsonObject safe=AwgDiagnosticSample.safe(input);assertFalse(safe.toString().contains("DO_NOT_EXPORT"));assertEquals(1,safe.getAsJsonArray("vpn_routes").size());
        assertTrue(AwgDiagnosticSample.endpoint("[2001:db8::1]:51823"));assertFalse(AwgDiagnosticSample.endpoint("[:::]:51823"));
        assertFalse(AwgDiagnosticSample.endpoint("999.1.1.1:51823"));assertFalse(AwgDiagnosticSample.endpoint("192.0.2.1:65536"));
        assertEquals(1,AwgDiagnosticSample.networkValues(List.of("1.1.1.1","secret.example","192.0.2.1/32"),false).size());
    }
    @Test public void ringBoundsHistoryAndAutomaticUploadDoesNotExpand(){
        DiagnosticRing ring=new DiagnosticRing(null,"test",1,27);AwgDiagnosticSample observer=new AwgDiagnosticSample(PEER);
        for(int index=0;index<20;index++){JsonObject sample=observer.sample(raw(index,index),1000+index,500+index,true);sample.addProperty("secret","DO_NOT_EXPORT");ring.awg(sample);}
        JsonObject result=ring.snapshot();assertEquals(16,result.getAsJsonArray("awg_history").size());assertEquals(4,result.get("awg_omitted_samples").getAsLong());
        assertFalse(result.toString().contains("DO_NOT_EXPORT"));assertFalse(result.toString().contains(PEER));
        String upload=SupportSnapshot.project(result,1,1000).toString();assertFalse(upload.contains("awg_history"));assertFalse(upload.contains("192.0.2.1"));
    }
    @Test public void readinessSaveInNewProcessPreservesHistoricalAttemptForManualExport()throws Exception{
        java.nio.file.Path disk=java.nio.file.Files.createTempFile("awg-diagnostic-", ".json");
        try{
            DiagnosticRing original=new DiagnosticRing(null,"test",1,27);
            JsonObject sample=new AwgDiagnosticSample(PEER).sample(raw(11,23),123456,789,true);
            AwgNetworkObservation.attach(sample,true,true,1,123457,790);original.awg(sample);
            java.nio.file.Files.write(disk,original.snapshot().toString().getBytes(java.nio.charset.StandardCharsets.UTF_8));
            DiagnosticRing restarted=new DiagnosticRing(null,"test",1,27);
            restarted.restoreAwg(java.nio.file.Files.readAllBytes(disk));
            restarted.network("CELLULAR");restarted.readiness(true,234567);
            java.nio.file.Files.write(disk,restarted.snapshot().toString().getBytes(java.nio.charset.StandardCharsets.UTF_8));
            JsonObject bundle=new JsonObject();DiagnosticRing.exportRecord(bundle,"ring",java.nio.file.Files.readAllBytes(disk),null);
            JsonObject exported=com.google.gson.JsonParser.parseString(new String(DiagnosticRing.exportBytes(bundle),java.nio.charset.StandardCharsets.UTF_8)).getAsJsonObject();
            JsonObject historical=exported.getAsJsonObject("ring").getAsJsonArray("awg_history").get(0).getAsJsonObject();
            for(String key:new String[]{"attempt","sequence","observed_at_ms","elapsed_realtime_ms","physical_network_class","physical_network_observed_at_ms"})assertEquals(sample.get(key),historical.get(key));
            assertEquals("RESTORED_HISTORY",historical.get("record_origin").getAsString());
            assertEquals("DISCONNECTED",exported.getAsJsonObject("ring").get("state").getAsString());
            JsonObject fresh=new AwgDiagnosticSample(PEER).sample(raw(99,99),345678,999,true);
            restarted.awg(fresh);assertNotEquals(sample.get("attempt"),fresh.get("attempt"));assertFalse(fresh.has("delta_rx_bytes"));
            DiagnosticRing again=new DiagnosticRing(null,"test",1,27);again.restoreAwg(restarted.snapshot().toString().getBytes(java.nio.charset.StandardCharsets.UTF_8));
            assertEquals(2,again.snapshot().getAsJsonArray("awg_history").size());
        }finally{java.nio.file.Files.deleteIfExists(disk);}
    }
    @Test public void restoreRefusesMalformedOversizedAndIncompleteHistoryWithoutPartialImport()throws Exception{
        for(String broken:new String[]{"{", "x".repeat(DiagnosticRing.RECORD_LIMIT+1),"{\"awg_history\":[{}]}","{\"awg_omitted_samples\":-1}"}){
            DiagnosticRing ring=new DiagnosticRing(null,"test",1,27);
            assertThrows(java.io.IOException.class,()->ring.restoreAwg(broken.getBytes(java.nio.charset.StandardCharsets.UTF_8)));
            assertEquals(0,ring.snapshot().getAsJsonArray("awg_history").size());
        }
    }
    @Test public void physicalObservationBelongsToSampleAndNeverFallsBackToGlobalClass(){
        for(int mask:new int[]{0,1,2,3,4,7})for(boolean own:new boolean[]{false,true})for(boolean stable:new boolean[]{false,true}){
            JsonObject sample=new AwgDiagnosticSample(PEER).sample(raw(1,2),1000,500,true);
            AwgNetworkObservation.attach(sample,own,stable,mask,1001,501);
            JsonObject safe=AwgDiagnosticSample.safe(sample);
            boolean observed=own&&stable&&(mask==1||mask==2||mask==4);
            assertEquals(observed?"OBSERVED":"UNKNOWN",safe.get("physical_network_status").getAsString());
            if(!observed)assertEquals("UNKNOWN",safe.get("physical_network_class").getAsString());
            assertEquals(sample.get("attempt"),safe.get("attempt"));assertEquals(1001,safe.get("physical_network_observed_at_ms").getAsLong());
        }
    }
    @Test public void budgetPreservesFirstAndLastSampleAndCountsOmissions(){
        JsonObject record=new JsonObject();record.addProperty("other_detail","x".repeat(DiagnosticRing.RECORD_LIMIT-1800));
        JsonArray history=new JsonArray();AwgDiagnosticSample observer=new AwgDiagnosticSample(PEER);
        for(int index=0;index<16;index++)history.add(observer.sample(raw(index,index),1000+index,500+index,true));
        JsonObject first=history.get(0).getAsJsonObject().deepCopy(),last=history.get(15).getAsJsonObject().deepCopy();
        record.add("awg_history",history);DiagnosticRecordBudget.apply(record);
        assertTrue(DiagnosticRecordBudget.size(record)<=DiagnosticRing.RECORD_LIMIT);
        assertEquals(first,history.get(0));assertEquals(last,history.get(history.size()-1));
        assertEquals(16-history.size(),record.getAsJsonObject("record_budget").getAsJsonObject("omitted_detail_items").get("awg_history").getAsInt());
    }
}
