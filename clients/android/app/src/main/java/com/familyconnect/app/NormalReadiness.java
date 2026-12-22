package com.familyconnect.app;

import java.io.IOException;
import java.io.InterruptedIOException;

/** A started engine alone is not evidence that the remote VPN carries traffic. */
final class NormalReadiness {
    static final long MANUAL_TIMEOUT_MS=15000;
    interface Probe {
        long now();
        boolean cancelled();
        boolean dns(long deadline);
        boolean handshake();
        void pause(long millis)throws InterruptedException;
    }
    static void await(Probe probe,long deadline)throws IOException,InterruptedException{
        while(probe.now()<deadline){
            if(probe.cancelled())throw new InterruptedIOException("Connection cancelled");
            boolean dns=probe.dns(deadline);
            if(probe.cancelled())throw new InterruptedIOException("Connection cancelled");
            if(probe.now()>=deadline)break;
            // A fresh tunnel-bound DNS reply also proves TCP server acceptance.
            // AWG additionally requires the native handshake from this engine start.
            boolean accepted=dns&&probe.handshake();
            if(probe.cancelled())throw new InterruptedIOException("Connection cancelled");
            long remaining=deadline-probe.now();if(remaining<=0)break;
            if(accepted)return;
            probe.pause(Math.min(100,remaining));
        }
        throw new java.net.SocketTimeoutException("VPN response unavailable");
    }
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
}
