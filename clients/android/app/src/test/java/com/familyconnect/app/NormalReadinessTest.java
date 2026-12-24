package com.familyconnect.app;

import java.net.SocketTimeoutException;
import org.junit.Test;
import static org.junit.Assert.*;

public final class NormalReadinessTest {
    static class Probe implements NormalReadiness.Probe {
        long time;
        boolean reply,accepted,cancelled,needsDns;
        long acceptedAt=-1,dnsDuration=-1;int dnsStarts,dnsResults;
        int checks;
        long patience=Long.MAX_VALUE,replyAt=Long.MAX_VALUE;
        public long now(){return time;}
        public boolean cancelled(){return cancelled;}
        public boolean dns(long deadline){checks++;time=Math.min(deadline,time+2500);return reply||time>=replyAt;}
        public long patience(){return patience;}
        public boolean handshake(){return accepted;}
        public boolean handshakeNeedsDns(){return needsDns;}
        public void dnsStarted(){dnsStarts++;}
        public void dnsResult(boolean good,long duration){dnsResults++;dnsDuration=duration;}
        public void accepted(long duration){acceptedAt=duration;}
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
    @Test public void silentModeGivesWayBeforeItsDeadline(){
        Probe awg=new Probe();awg.patience=7000;
        assertThrows(SocketTimeoutException.class,()->NormalReadiness.await(awg,12000));assertEquals(7000,awg.time);
        assertEquals(7000,awg.dnsDuration);assertEquals(1,awg.dnsResults);
        Probe tcp=new Probe();tcp.accepted=tcp.needsDns=true;tcp.patience=1000; // Its engine alone says nothing.
        assertThrows(SocketTimeoutException.class,()->NormalReadiness.await(tcp,12000));assertEquals(1000,tcp.time);
        Probe late=new Probe();late.patience=20000;
        assertThrows(SocketTimeoutException.class,()->NormalReadiness.await(late,12000));assertEquals(12000,late.time);
    }
    @Test public void anySignOfLifeKeepsTheWholeTime()throws Exception{
        Probe handshake=new Probe();handshake.patience=7000;handshake.accepted=true;handshake.replyAt=10000;
        NormalReadiness.await(handshake,12000);assertTrue(handshake.time>=10000&&handshake.time<12000);
        Probe answer=new Probe();answer.patience=2000;answer.reply=true;
        assertThrows(SocketTimeoutException.class,()->NormalReadiness.await(answer,12000));assertEquals(12000,answer.time);
    }
    @Test public void patienceMayChangeDuringTheAttempt(){
        // The server took the empty connection late: the network is slow and the mode keeps all its time.
        Probe slow=new Probe(){@Override public long patience(){return time<6000?7000:Long.MAX_VALUE;}};
        assertThrows(SocketTimeoutException.class,()->NormalReadiness.await(slow,12000));assertEquals(12000,slow.time);
        // It stayed silent for seven seconds: TCP has already had more than its last look.
        Probe closed=new Probe(){@Override public long patience(){return time<7000?7000:2500;}};
        assertThrows(SocketTimeoutException.class,()->NormalReadiness.await(closed,12000));assertEquals(7000,closed.time);
    }
    @Test public void nativeHandshakeMustBeUniqueValidAndFromThisStart(){
        assertTrue(NormalReadiness.freshHandshake("last_handshake_time_sec=100\n",100));
        for(String raw:new String[]{"", "last_handshake_time_sec=0\n", "last_handshake_time_sec=99\n",
            "last_handshake_time_sec=100\nlast_handshake_time_sec=100\n", "last_handshake_time_sec=-1\n", "last_handshake_time_sec=9999999999999999999\n"})
            assertFalse(NormalReadiness.freshHandshake(raw,100));
    }
    @Test public void onlyWhitelistedNativeCountersLeaveTheEngine(){
        var stats=NormalReadiness.counters("private_key=private\nendpoint=192.0.2.1:51823\nlast_handshake_time_sec=100\nrx_bytes=32\ntx_bytes=64\n");
        assertEquals(java.util.Map.of("handshake_at_ms",100000L,"rx_bytes",32L,"tx_bytes",64L),stats);
        for(String malformed:new String[]{"rx_bytes=-1\n","rx_bytes=1\nrx_bytes=2\n","last_handshake_time_sec=9999999999999999999\n"})assertTrue(NormalReadiness.counters(malformed).isEmpty());
    }
    @Test public void stageDurationsAreMeasuredWithoutInventingTcpAcceptance(){
        Probe awg=new Probe();awg.accepted=true;
        assertThrows(SocketTimeoutException.class,()->NormalReadiness.await(awg,12000));
        assertEquals(2500,awg.acceptedAt);assertEquals(12000,awg.dnsDuration);assertEquals(1,awg.dnsStarts);assertEquals(1,awg.dnsResults);
        Probe tcp=new Probe();tcp.accepted=tcp.needsDns=true;
        assertThrows(SocketTimeoutException.class,()->NormalReadiness.await(tcp,12000));assertEquals(-1,tcp.acceptedAt);
    }
}
