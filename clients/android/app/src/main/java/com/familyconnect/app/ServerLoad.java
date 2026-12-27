package com.familyconnect.app;

import com.google.gson.*;
import java.net.URL;
import javax.net.ssl.HttpsURLConnection;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.*;

/**
 * Host utilization for the screen. It says nothing about the health of the VPN; only a new MESH connection, which works
 * through either server, begins with the one that has clearly less to do.
 */
final class ServerLoad {
    /** So many points of difference are more than a passing download of one phone. */
    static final double BUSIER=30;
    private static volatile Map<String,ServerLoad> latest=Map.of();
    final String country;final double observed,cpu,rx,tx;final Double percent;final boolean estimated;
    ServerLoad(String c,double t,double p,double r,double x,Double v,boolean e){country=c;observed=t;cpu=p;rx=r;tx=x;percent=v;estimated=e;}
    boolean fresh(double now){return now-observed>=-15&&now-observed<=45;}
    /** By what the screen has shown last. Without fresh numbers of both servers neither counts as busier. */
    static boolean busier(String server,String other,double now){return busier(latest.get(server),latest.get(other),now);}
    static boolean busier(ServerLoad server,ServerLoad other,double now){
        if(server==null||other==null||!server.fresh(now)||!other.fresh(now))return false;
        boolean whole=server.percent!=null&&other.percent!=null;
        return (whole?server.percent-other.percent:server.cpu-other.cpu)>=BUSIER;
    }
    static double number(JsonObject o,String name,double min,double max){
        JsonElement e=o.get(name);if(e==null||!e.isJsonPrimitive()||!e.getAsJsonPrimitive().isNumber())throw new IllegalArgumentException();
        double v=e.getAsDouble();if(!Double.isFinite(v)||v<min||v>max)throw new IllegalArgumentException();return v;
    }
    private static ServerLoad gateway(JsonObject o,String country,String target,double now){
        if(!country.equals(o.get("country").getAsString()))throw new IllegalArgumentException();
        if(ServerList.ident(target)&&(!o.has("gateway_id")||!target.equals(o.get("gateway_id").getAsString())))throw new IllegalArgumentException();
        double t=number(o,"observed_at",0,1e12),cpu=number(o,"cpu_percent",0,100),rx=number(o,"rx_mbps",0,1e12),tx=number(o,"tx_mbps",0,1e12);
        String direction=o.has("capacity_direction")?o.get("capacity_direction").getAsString():"duplex";
        if(!direction.equals("duplex")&&!direction.equals("egress"))throw new IllegalArgumentException();
        Double value=null;
        if(o.has("capacity_mbps")&&!o.get("capacity_mbps").isJsonNull())value=Math.min(100,Math.max(cpu,100*(direction.equals("egress")?tx:Math.max(rx,tx))/number(o,"capacity_mbps",.001,1e9)));
        boolean estimated=o.has("capacity_basis")&&"provider-default-estimate".equals(o.get("capacity_basis").getAsString());
        ServerLoad result=new ServerLoad(target,t,cpu,rx,tx,value,estimated);if(!result.fresh(now))throw new IllegalArgumentException();return result;
    }
    static ServerLoad parse(String raw,String country,double now){
        ServerLoad result=parseAll(raw,now).get(country);
        if(result==null)throw new IllegalArgumentException();return result;
    }
    static Map<String,ServerLoad> parseAll(String raw,double now){
        if(raw.length()>8192)throw new IllegalArgumentException();
        JsonObject root=JsonParser.parseString(raw).getAsJsonObject();if(number(root,"schema",1,1)!=1)throw new IllegalArgumentException();
        Map<String,ServerLoad> result=new LinkedHashMap<>();
        JsonObject gateways=root.getAsJsonObject("gateways");
        for(String country:new String[]{"ru","nl"}){
            try{if(gateways!=null&&gateways.has(country))result.put(country,gateway(gateways.getAsJsonObject(country),country,country,now));}catch(RuntimeException ignored){}
        }
        JsonObject nodes=root.has("nodes")&&root.get("nodes").isJsonObject()?root.getAsJsonObject("nodes"):null;
        // Every server by its identifier, the two built-in ones and those of the signed list: the country is the first two letters.
        if(nodes!=null)for(String target:nodes.keySet()){
            if(!ServerList.ident(target))continue;
            try{result.put(target,gateway(nodes.getAsJsonObject(target),target.substring(0,2),target,now));}catch(RuntimeException ignored){}
        }
        return result;
    }
    static Map<String,ServerLoad> fetchAll()throws IOException {
        HttpsURLConnection c=(HttpsURLConnection)new URL("https://185.251.89.19:8443/status/server-load.json").openConnection();
        c.setConnectTimeout(5000);c.setReadTimeout(5000);c.setInstanceFollowRedirects(false);c.setUseCaches(false);
        try{if(c.getResponseCode()!=200)throw new IOException();
            ByteArrayOutputStream out=new ByteArrayOutputStream();byte[] buffer=new byte[1024];
            try(InputStream in=c.getInputStream()){int n;while((n=in.read(buffer))!=-1){out.write(buffer,0,n);if(out.size()>8192)throw new IOException();}}
            Map<String,ServerLoad> result=parseAll(out.toString(StandardCharsets.UTF_8.name()),System.currentTimeMillis()/1000.0);
            if(result.isEmpty())throw new IOException();latest=result;return result;
        }finally{c.disconnect();}
    }
    static ServerLoad fetch(String country)throws IOException {
        HttpsURLConnection c=(HttpsURLConnection)new URL("https://185.251.89.19:8443/status/server-load.json").openConnection();
        c.setConnectTimeout(5000);c.setReadTimeout(5000);c.setInstanceFollowRedirects(false);c.setUseCaches(false);
        try{if(c.getResponseCode()!=200)throw new IOException();
            ByteArrayOutputStream out=new ByteArrayOutputStream();byte[] buffer=new byte[1024];
            try(InputStream in=c.getInputStream()){int n;while((n=in.read(buffer))!=-1){out.write(buffer,0,n);if(out.size()>8192)throw new IOException();}}
            return parse(out.toString(StandardCharsets.UTF_8.name()),country,System.currentTimeMillis()/1000.0);
        }finally{c.disconnect();}
    }
}
