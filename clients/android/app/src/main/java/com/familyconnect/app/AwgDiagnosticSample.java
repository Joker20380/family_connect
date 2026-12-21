package com.familyconnect.app;

import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import java.util.Arrays;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;

final class AwgDiagnosticSample {
    private final String peer;
    private final String attempt=UUID.randomUUID().toString();
    private long sequence,previousRx=-1,previousTx=-1,previousMono=-1;
    AwgDiagnosticSample(String peer){this.peer=peer;}
    static String choice(String value,String... choices){return Arrays.asList(choices).contains(value)?value:"UNKNOWN";}
    static boolean address(String value){
        if(value==null||value.length()>45)return false;
        if(value.contains(":")){
            if(!value.matches("[0-9a-fA-F:]+"))return false;
            String[] halves=value.split("::",-1);if(halves.length>2)return false;int groups=0;
            for(String half:halves){if(half.isEmpty())continue;for(String group:half.split(":",-1)){if(!group.matches("[0-9a-fA-F]{1,4}"))return false;groups++;}}
            return halves.length==2?groups<8:groups==8;
        }
        String[] parts=value.split("\\.",-1);if(parts.length!=4)return false;
        for(String part:parts)try{if(!part.matches("[0-9]{1,3}")||Integer.parseInt(part)>255)return false;}catch(NumberFormatException invalid){return false;}
        return true;
    }
    static boolean endpoint(String value){
        if(value==null||value.length()>54)return false;
        int separator=value.lastIndexOf(':');if(separator<1)return false;
        String host=value.substring(0,separator),port=value.substring(separator+1);
        if(host.startsWith("[")&&host.endsWith("]"))host=host.substring(1,host.length()-1);
        try{return address(host)&&port.matches("[0-9]{1,5}")&&Integer.parseInt(port)>0&&Integer.parseInt(port)<=65535;}catch(NumberFormatException invalid){return false;}
    }
    private static long number(Map<String,String> values,String key){
        String value=values.get(key);if(value==null||!value.matches("[0-9]{1,16}"))throw new IllegalArgumentException();
        long result=Long.parseLong(value);if(result>9007199254740991L)throw new IllegalArgumentException();return result;
    }
    synchronized JsonObject sample(String raw,long wall,long monotonic,boolean active){
        JsonObject result=new JsonObject();result.addProperty("schema",1);result.addProperty("attempt",attempt);
        result.addProperty("sequence",++sequence);result.addProperty("observed_at_ms",wall);result.addProperty("elapsed_realtime_ms",monotonic);
        result.addProperty("backend_state",active?"UP":"DOWN");result.addProperty("status","UNAVAILABLE");
        try{
            if(!active||raw==null||raw.length()>131072)throw new IllegalArgumentException();
            Map<String,String> values=new HashMap<>();boolean inPeer=false;
            for(String line:raw.split("\n")){
                int separator=line.indexOf('=');if(separator<0)continue;
                String key=line.substring(0,separator),value=line.substring(separator+1);
                if(key.equals("public_key")){if(inPeer||!peer.equals(value))throw new IllegalArgumentException();inPeer=true;}
                if(inPeer&&Arrays.asList("endpoint","rx_bytes","tx_bytes","last_handshake_time_sec","last_handshake_time_nsec").contains(key))
                    if(values.put(key,value)!=null)throw new IllegalArgumentException();
            }
            if(!inPeer||!endpoint(values.get("endpoint")))throw new IllegalArgumentException();
            long rx=number(values,"rx_bytes"),tx=number(values,"tx_bytes"),seconds=number(values,"last_handshake_time_sec"),nanos=number(values,"last_handshake_time_nsec");
            if(nanos>=1000000000L||seconds>9007199254740L)throw new IllegalArgumentException();
            result.addProperty("status","OBSERVED");result.addProperty("endpoint",values.get("endpoint"));
            result.addProperty("rx_bytes",rx);result.addProperty("tx_bytes",tx);
            result.addProperty("last_handshake_ms",seconds*1000+nanos/1000000);
            if(previousMono>=0&&monotonic>previousMono&&rx>=previousRx&&tx>=previousTx){
                result.addProperty("delta_rx_bytes",rx-previousRx);result.addProperty("delta_tx_bytes",tx-previousTx);
                result.addProperty("delta_elapsed_ms",monotonic-previousMono);
            }
            previousRx=rx;previousTx=tx;previousMono=monotonic;
        }catch(RuntimeException invalid){previousRx=previousTx=previousMono=-1;}
        return result;
    }
    static JsonArray networkValues(Iterable<String> values,boolean routes){
        JsonArray result=new JsonArray();int count=0;
        for(String value:values){
            if(++count>16)break;
            String[] parts=value.split("/",-1);
            if(!routes&&parts.length==1&&address(value))result.add(value);
            if(routes&&parts.length==2&&address(parts[0]))try{
                int prefix=Integer.parseInt(parts[1]);if(prefix>=0&&prefix<=(parts[0].contains(":")?128:32))result.add(value);
            }catch(NumberFormatException invalid){}
        }
        return result;
    }
    static JsonObject safe(JsonObject input){
        JsonObject result=new JsonObject();result.addProperty("schema",1);
        if(input==null)return result;
        for(String key:new String[]{"sequence","observed_at_ms","elapsed_realtime_ms","rx_bytes","tx_bytes","last_handshake_ms","delta_rx_bytes","delta_tx_bytes","delta_elapsed_ms","physical_network_observed_at_ms","physical_network_elapsed_realtime_ms"}){
            try{var value=input.get(key);if(value!=null&&value.isJsonPrimitive()&&value.getAsJsonPrimitive().isNumber()){
                long number=value.getAsBigDecimal().longValueExact();if(number>=0&&number<=9007199254740991L)result.addProperty(key,number);
            }}catch(RuntimeException invalid){}
        }
        for(String[] field:new String[][]{{"status","OBSERVED","UNAVAILABLE"},{"backend_state","UP","DOWN"},
                {"phase","STARTED","HEALTH","BEFORE_CLOSE"},{"gateway","gateway-ru","nl-amsterdam-1","nl-amsterdam-2"},
                {"dns_health","ok","unavailable","checking","off"},{"vpn_network_status","OBSERVED","UNAVAILABLE","CHANGED"},
                {"record_origin","CAPTURED_IN_PROCESS","RESTORED_HISTORY"},{"physical_network_status","OBSERVED","UNKNOWN"},
                {"physical_network_class","WIFI","CELLULAR","ETHERNET","UNKNOWN"},{"physical_network_source","VPN_CAPABILITIES","UNKNOWN"}}){
            var value=input.get(field[0]);String text=value!=null&&value.isJsonPrimitive()&&value.getAsJsonPrimitive().isString()?value.getAsString():null;
            result.addProperty(field[0],choice(text,Arrays.copyOfRange(field,1,field.length)));
        }
        var attempt=input.get("attempt");if(attempt!=null&&attempt.isJsonPrimitive()&&attempt.getAsJsonPrimitive().isString()&&attempt.getAsString().matches("[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}"))result.add("attempt",attempt);
        var endpoint=input.get("endpoint");if(endpoint!=null&&endpoint.isJsonPrimitive()&&endpoint.getAsJsonPrimitive().isString()&&endpoint(endpoint.getAsString()))result.add("endpoint",endpoint);
        for(String key:new String[]{"vpn_routes","vpn_dns"}){
            var values=input.get(key);if(values==null||!values.isJsonArray())continue;
            java.util.List<String> strings=new java.util.ArrayList<>();int count=0;
            for(var value:values.getAsJsonArray()){if(++count>16)break;if(value.isJsonPrimitive()&&value.getAsJsonPrimitive().isString())strings.add(value.getAsString());}
            result.add(key,networkValues(strings,key.equals("vpn_routes")));
        }
        return result;
    }
}
