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
    /** Other modes are asked beside this one: the start tells how long to wait before it hears again that nothing has come. */
    static class Beside extends Probe {
        long look=500,handshakeAt=Long.MAX_VALUE,leaveAt=Long.MAX_VALUE;
        int said;boolean instant;
        final java.util.List<Long> questions=new java.util.ArrayList<>();
        // What the start throws to leave. Any IOException will do here: this test is compiled without the start too.
        final java.io.IOException another=new java.io.IOException("another mode has answered");
        @Override public long silent()throws java.io.IOException{said++;if(time>=leaveAt)throw another;return look;}
        @Override public boolean dns(long deadline){questions.add(time);if(instant){checks++;return false;}return super.dns(deadline);}
        @Override public boolean handshake(){return accepted||time>=handshakeAt;}
    }
    @Test public void modeBesideWhichNobodyIsAskedHearsTheQuestionOnce(){
        int[] said={0};
        Probe probe=new Probe(){@Override public long silent(){said[0]++;return Long.MAX_VALUE;}};
        assertThrows(SocketTimeoutException.class,()->NormalReadiness.await(probe,12000));
        assertEquals(1,said[0]);assertEquals(12000,probe.time);assertEquals(5,probe.checks);
    }
    @Test public void firstQuestionIsCutAndAwgIsAskedAgainOnlyAfterItsHandshake()throws Exception{
        Beside awg=new Beside();awg.handshakeAt=1300;awg.replyAt=2000;
        NormalReadiness.await(awg,12000);
        // The first question made the engine begin its handshake. Until that came, the engine was only looked at.
        assertEquals(java.util.List.of(0L,1300L),awg.questions);assertEquals(3800,awg.time);
        assertEquals(1+(1300-500)/NormalReadiness.POLL_MS,awg.said);assertEquals(1300,awg.acceptedAt);
    }
    @Test public void signOfLifeDuringTheFirstQuestionKeepsTheMode()throws Exception{
        // At the end of its first question the start would go on with another mode, but the handshake has come.
        Beside awg=new Beside();awg.handshakeAt=300;awg.replyAt=700;awg.leaveAt=500;
        NormalReadiness.await(awg,12000);
        assertEquals(1,awg.said);assertEquals(java.util.List.of(0L,500L),awg.questions);assertEquals(3000,awg.time);
        // And one that comes while the engine is only looked at.
        Beside later=new Beside();later.handshakeAt=730;later.replyAt=700;later.leaveAt=750;
        NormalReadiness.await(later,12000);
        assertEquals(java.util.List.of(0L,750L),later.questions);
    }
    @Test public void tcpIsAskedInCutLooksUntilAnotherModeTakesItsTurn(){
        Beside tcp=new Beside();tcp.accepted=tcp.needsDns=true;tcp.leaveAt=1500;
        assertSame(tcp.another,assertThrows(java.io.IOException.class,()->NormalReadiness.await(tcp,12000)));
        // Its only sign of life is an answer, so it is asked at every look. What it was asked is reported as unanswered.
        assertEquals(java.util.List.of(0L,500L,1000L),tcp.questions);assertEquals(1500,tcp.time);
        assertEquals(1,tcp.dnsResults);assertEquals(1500,tcp.dnsDuration);assertEquals(-1,tcp.acceptedAt);
    }
    @Test public void modeThatIsLeftBeforeItsFirstQuestionReportsNone(){
        Beside awg=new Beside();awg.leaveAt=0;
        assertSame(awg.another,assertThrows(java.io.IOException.class,()->NormalReadiness.await(awg,12000)));
        assertEquals(0,awg.dnsStarts);assertEquals(0,awg.dnsResults);assertTrue(awg.questions.isEmpty());
    }
    @Test public void handshakeThatComesLateIsAskedForAsLongAsAnEarlyOne()throws Exception{
        // The patience ended the looks of a mode that had shaken hands as well: from then on each lasted a millisecond,
        // too short for any answer, and the mode failed although it worked.
        java.util.List<Long> looks=new java.util.ArrayList<>();
        Probe awg=new Probe(){
            @Override public boolean dns(long deadline){long from=time;boolean good=super.dns(deadline);looks.add(time-from);return good&&time-from>=300;}
            @Override public boolean handshake(){return time>=6900;}
        };
        awg.patience=7000;awg.replyAt=7300;
        NormalReadiness.await(awg,12000);
        assertEquals(java.util.List.of(2500L,2500L,1800L,2500L),looks);assertEquals(9600,awg.time);
    }
    @Test public void patienceEndsAModeBesideWhichOthersAreAsked(){
        Beside awg=new Beside();awg.patience=7000;
        assertThrows(SocketTimeoutException.class,()->NormalReadiness.await(awg,12000));
        assertEquals(7000,awg.time);assertEquals(java.util.List.of(0L),awg.questions);assertEquals(1,awg.dnsResults);
        // The handshake that comes at the last look still counts.
        Beside last=new Beside();last.patience=7000;last.handshakeAt=7000;last.replyAt=8000;
        assertThrows(SocketTimeoutException.class,()->NormalReadiness.await(last,7500));assertEquals(7500,last.time);
        assertEquals(java.util.List.of(0L,7000L),last.questions);
    }
    @Test public void lookThatEndsBeforeItsTimeMakesThePauseItself(){
        // The interface is not there yet and the question comes back at once: the next one waits as it always did.
        Beside tcp=new Beside();tcp.accepted=tcp.needsDns=tcp.instant=true;tcp.leaveAt=1000;
        assertThrows(java.io.IOException.class,()->NormalReadiness.await(tcp,12000));
        assertEquals(10,tcp.questions.size());assertEquals(1000,tcp.time);
        // And a look that lasts shorter than a pause is not made longer by one.
        Beside brief=new Beside();brief.accepted=brief.needsDns=brief.instant=true;brief.look=30;brief.leaveAt=300;
        assertThrows(java.io.IOException.class,()->NormalReadiness.await(brief,12000));
        assertEquals(10,brief.questions.size());assertEquals(300,brief.time);
    }
}
