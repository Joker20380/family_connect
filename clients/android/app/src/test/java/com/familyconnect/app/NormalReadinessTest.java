package com.familyconnect.app;

import java.net.SocketTimeoutException;
import org.junit.Test;
import static org.junit.Assert.*;

public final class NormalReadinessTest {
    static final class Probe implements NormalReadiness.Probe {
        long time;
        boolean reply,accepted,cancelled;
        int checks;
        public long now(){return time;}
        public boolean cancelled(){return cancelled;}
        public boolean dns(long deadline){checks++;time=Math.min(deadline,time+2500);return reply;}
        public boolean handshake(){return accepted;}
        public void pause(long millis){time+=millis;}
    }
    @Test public void engineStartWithoutDnsNeverBecomesConnected(){
        Probe probe=new Probe();probe.accepted=true;
        assertThrows(SocketTimeoutException.class,()->NormalReadiness.await(probe,15000));assertEquals(15000,probe.time);
    }
    @Test public void dnsWithoutCurrentAwgHandshakeCannotPass(){
        Probe probe=new Probe();probe.reply=true;
        assertThrows(SocketTimeoutException.class,()->NormalReadiness.await(probe,12000));assertEquals(12000,probe.time);
    }
    @Test public void currentHandshakeAndFreshDnsPass()throws Exception{
        Probe probe=new Probe();probe.reply=probe.accepted=true;
        NormalReadiness.await(probe,15000);assertEquals(1,probe.checks);assertEquals(2500,probe.time);
    }
    @Test public void cancellationAndLateReplyCannotPass(){
        Probe cancelled=new Probe();cancelled.cancelled=true;cancelled.reply=cancelled.accepted=true;
        assertThrows(java.io.InterruptedIOException.class,()->NormalReadiness.await(cancelled,15000));assertEquals(0,cancelled.checks);
        Probe late=new Probe();late.reply=late.accepted=true;
        assertThrows(SocketTimeoutException.class,()->NormalReadiness.await(late,2000));
    }
    @Test public void nativeHandshakeMustBeUniqueValidAndFromThisStart(){
        assertTrue(NormalReadiness.freshHandshake("last_handshake_time_sec=100\n",100));
        for(String raw:new String[]{"", "last_handshake_time_sec=0\n", "last_handshake_time_sec=99\n",
            "last_handshake_time_sec=100\nlast_handshake_time_sec=100\n", "last_handshake_time_sec=-1\n", "last_handshake_time_sec=9999999999999999999\n"})
            assertFalse(NormalReadiness.freshHandshake(raw,100));
    }
}
