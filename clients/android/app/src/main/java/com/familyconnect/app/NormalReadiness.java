package com.familyconnect.app;

import java.io.IOException;
import java.io.InterruptedIOException;

/** A started engine alone is not evidence that the remote VPN carries traffic. */
final class NormalReadiness {
    static final long MANUAL_TIMEOUT_MS=15000;
    /** How often the handshake of a mode is looked at while other modes are asked beside it. */
    static final long POLL_MS=50;
    interface Probe {
        long now();
        boolean cancelled();
        boolean dns(long deadline);
        boolean handshake();
        default boolean handshakeNeedsDns(){return false;}
        /** So long without any sign of life is enough, although the deadline is later. */
        default long patience(){return Long.MAX_VALUE;}
        /**
         * Nothing has come from the mode so far. Tells how long it may be waited for before this is said again, so that
         * the start hears in time of another mode that answers meanwhile, and throws when it goes on with that one.
         * Without a limit nobody is asked beside this mode, and this is not said again.
         */
        default long silent()throws IOException{return Long.MAX_VALUE;}
        default void dnsStarted(){}
        default void dnsResult(boolean good,long duration){}
        default void accepted(long duration){}
        void pause(long millis)throws InterruptedException;
    }
    static void await(Probe probe,long deadline)throws IOException,InterruptedException{
        long started=probe.now();boolean reported=false,dnsReported=false,dnsStarted=false,alive=false,alone=false,beside=false;
        while(probe.now()<deadline){
            if(probe.cancelled())throw new InterruptedIOException("Connection cancelled");
            // While nothing has come from the mode, the start may go on with another one that answers meanwhile. A mode
            // that has given a sign of life is not left, and nothing changes for one beside which nobody is asked.
            long look=Long.MAX_VALUE;
            if(!alone){
                if(beside&&!probe.handshakeNeedsDns()&&probe.handshake()){
                    alone=alive=true;if(!reported){probe.accepted(probe.now()-started);reported=true;}
                }else{
                    try{look=probe.silent();}
                    catch(IOException another){if(dnsStarted&&!dnsReported)probe.dnsResult(false,probe.now()-started);throw another;}
                    beside=look!=Long.MAX_VALUE;alone=!beside;
                }
            }
            if(!alone&&dnsStarted&&!probe.handshakeNeedsDns()){
                // The first question has made the engine begin its handshake, which shows by itself when it comes. A new
                // question at every look would only be cut off before its answer.
                probe.pause(Math.max(1,Math.min(Math.min(look,POLL_MS),deadline-probe.now())));
                if(probe.now()>=until(started,probe.patience(),deadline)&&!probe.handshake())break;
                continue;
            }
            if(!dnsStarted){probe.dnsStarted();dnsStarted=true;}
            // The patience is for a mode that says nothing. One whose handshake has come is asked for as long as before it.
            long asked=probe.now(),patient=alive?deadline:until(started,probe.patience(),deadline);
            boolean cut=look<patient-asked;
            boolean dns=probe.dns(Math.max(asked+1,cut?asked+look:patient));
            if(probe.cancelled())throw new InterruptedIOException("Connection cancelled");
            long observed=probe.now();if(dns&&observed<deadline&&!dnsReported){probe.dnsResult(true,observed-started);dnsReported=true;}
            if(observed>=deadline)break;
            // A fresh tunnel-bound DNS reply also proves TCP server acceptance.
            // AWG additionally requires the native handshake from this engine start.
            boolean accepted=probe.handshake()&&(dns||!probe.handshakeNeedsDns());
            alive|=accepted;alone|=dns||accepted;
            if(probe.cancelled())throw new InterruptedIOException("Connection cancelled");
            long remaining=deadline-probe.now();if(remaining<=0)break;
            if(accepted&&!reported){probe.accepted(probe.now()-started);reported=true;}
            if(dns&&accepted){if(probe.cancelled())throw new InterruptedIOException("Connection cancelled");if(probe.now()>=deadline)break;return;}
            if(!dns&&!accepted&&probe.now()>=until(started,probe.patience(),deadline))break;
            // A look that was cut short for another mode has made the pause itself, unless it ended before its time.
            long rest=cut?asked+look-probe.now():100;
            if(rest>0)probe.pause(Math.min(Math.min(100,rest),remaining));
        }
        if(!dnsReported)probe.dnsResult(false,probe.now()-started);
        throw new java.net.SocketTimeoutException("VPN response unavailable");
    }
    private static long until(long started,long patience,long deadline){return patience<deadline-started?started+patience:deadline;}
    static boolean freshHandshake(String nativeConfig,long startedSeconds){
        if(nativeConfig==null||nativeConfig.length()>32768||startedSeconds<=0)return false;
        long handshake=0;int count=0;
        for(String line:nativeConfig.split("\n"))if(line.startsWith("last_handshake_time_sec=")){
            if(++count!=1)return false;
            String value=line.substring("last_handshake_time_sec=".length());
            if(!value.matches("[0-9]{1,19}"))return false;
            try{handshake=Long.parseLong(value);}catch(NumberFormatException invalid){return false;}
        }
        return count==1&&handshake>=startedSeconds;
    }
    static java.util.Map<String,Long> counters(String nativeConfig){
        java.util.Map<String,Long> result=new java.util.LinkedHashMap<>();
        if(nativeConfig==null||nativeConfig.length()>32768)return result;
        for(String line:nativeConfig.split("\n")){
            int equal=line.indexOf('=');if(equal<0)continue;String name=line.substring(0,equal);
            if(!java.util.Set.of("last_handshake_time_sec","rx_bytes","tx_bytes").contains(name))continue;
            String field=name.equals("last_handshake_time_sec")?"handshake_at_ms":name;
            if(result.containsKey(field))return java.util.Collections.emptyMap();
            String value=line.substring(equal+1);if(!value.matches("[0-9]{1,19}"))return java.util.Collections.emptyMap();
            try{
                long number=Long.parseLong(value);long maximum=9007199254740991L;
                if(field.equals("handshake_at_ms")){if(number>maximum/1000)return java.util.Collections.emptyMap();number*=1000;}
                result.put(field,Math.min(maximum,number));
            }catch(NumberFormatException invalid){return java.util.Collections.emptyMap();}
        }
        return result;
    }
}
