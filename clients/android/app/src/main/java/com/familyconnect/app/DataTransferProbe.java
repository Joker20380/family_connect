package com.familyconnect.app;

import java.io.InputStream;
import java.net.URL;
import java.util.function.BooleanSupplier;
import java.util.function.LongSupplier;
import javax.net.ssl.HttpsURLConnection;

/** One bounded measurement, never a VPN health verdict or an unbound-route retry. */
final class DataTransferProbe implements AutoCloseable {
    static final int BYTES=65536, BUDGET_MS=15000;
    static final String RESOURCE="https://httpbin.org/bytes/65536";
    enum Outcome { COMPLETE, INCOMPLETE, UNAVAILABLE, CANCELLED, NETWORK_CHANGED, ROUTE_UNAVAILABLE }
    static final class Result {
        final Outcome outcome;
        final int bytes,http;
        final long duration;
        Result(Outcome outcome,int bytes,int http,long duration){this.outcome=outcome;this.bytes=bytes;this.http=http;this.duration=duration;}
    }
    interface Route { HttpsURLConnection open(URL resource)throws Exception; }
    private final Route route;
    private final BooleanSupplier current;
    private final LongSupplier clock;
    private final long started,deadline;
    private HttpsURLConnection active;
    private volatile boolean cancelled,expired;
    DataTransferProbe(Route route,BooleanSupplier current,LongSupplier clock){
        this.route=route;this.current=current;this.clock=clock;started=clock.getAsLong();deadline=started+BUDGET_MS;
    }
    private void disconnect(){
        HttpsURLConnection connection;synchronized(this){connection=active;active=null;}
        if(connection!=null)connection.disconnect();
    }
    @Override public void close(){cancelled=true;disconnect();}
    void expire(){expired=true;disconnect();}
    private synchronized boolean own(HttpsURLConnection connection){
        if(cancelled||expired)return false;active=connection;return true;
    }
    private Outcome stopped(){
        if(cancelled)return Outcome.CANCELLED;
        try{if(!current.getAsBoolean())return Outcome.NETWORK_CHANGED;}catch(Exception lost){return Outcome.NETWORK_CHANGED;}
        return expired||clock.getAsLong()>=deadline?Outcome.INCOMPLETE:null;
    }
    private Result result(Outcome outcome,int bytes,int http){
        Outcome stopped=stopped();return new Result(stopped==null?outcome:stopped,bytes,http,Math.max(0,clock.getAsLong()-started));
    }
    Result run(){
        int bytes=0,http=0;HttpsURLConnection connection=null;
        try{
            if(stopped()!=null)return result(Outcome.CANCELLED,0,0);
            connection=route.open(new URL(RESOURCE));
            if(connection==null)return result(Outcome.ROUTE_UNAVAILABLE,0,0);
            if(!own(connection)||stopped()!=null)return result(Outcome.CANCELLED,0,0);
            connection.setConnectTimeout((int)Math.max(1,deadline-clock.getAsLong()));
            connection.setReadTimeout((int)Math.max(1,deadline-clock.getAsLong()));
            connection.setUseCaches(false);connection.setInstanceFollowRedirects(false);
            connection.setRequestProperty("Accept-Encoding","identity");
            http=connection.getResponseCode();
            String encoding=connection.getContentEncoding();long length=connection.getContentLengthLong();
            if(http!=200||(length>=0&&length!=BYTES)||(encoding!=null&&!encoding.equalsIgnoreCase("identity")))
                return result(Outcome.UNAVAILABLE,0,http);
            try(InputStream input=connection.getInputStream()){
                byte[] buffer=new byte[4096];
                while(bytes<BYTES){
                    if(stopped()!=null)return result(Outcome.INCOMPLETE,bytes,http);
                    connection.setReadTimeout((int)Math.max(1,deadline-clock.getAsLong()));
                    int count=input.read(buffer,0,Math.min(buffer.length,BYTES-bytes));
                    if(count<0)return result(Outcome.INCOMPLETE,bytes,http);
                    bytes+=count;
                }
            }
            return result(Outcome.COMPLETE,bytes,http);
        }catch(Exception unavailable){return result(http==200?Outcome.INCOMPLETE:Outcome.UNAVAILABLE,bytes,http);}
        finally{if(connection!=null)connection.disconnect();synchronized(this){if(active==connection)active=null;}}
    }
}
