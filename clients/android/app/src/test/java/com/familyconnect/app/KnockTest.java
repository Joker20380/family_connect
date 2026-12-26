package com.familyconnect.app;

import java.io.IOException;
import java.net.ConnectException;
import java.net.SocketTimeoutException;
import java.util.List;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;
import org.junit.Test;
import static org.junit.Assert.*;

public final class KnockTest {
    private static final long ALL=Long.MAX_VALUE,NEVER=1000000;
    private long time=5000;
    private int opened,closed;
    private Runnable waiting;
    private final Executor later=task->waiting=task;
    /** The server takes the connection after so long. Until {@code refusedFor} has passed every one ends at once. */
    private Knock knock(long answer,long refusedFor,Executor executor) {
        long from=time;
        return new Knock(new Knock.Door() {
            public void open(int timeoutMs) throws IOException {
                opened++;
                if(time-from<refusedFor) { time+=10;throw new ConnectException(); }
                time+=Math.min(answer,timeoutMs);
                if(answer>timeoutMs)throw new SocketTimeoutException();
            }
            public void pause(long millis) { time+=millis; }
            public void close() { closed++; }
        },()->time,executor);
    }
    @Test public void quickServerGivesEveryModeTheShorterTime() {
        Knock knock=knock(300,0,Runnable::run);
        assertEquals(Knock.SILENT_MS,knock.patience(false));assertEquals(Knock.SILENT_MS,knock.patience(true));
        time+=15000;assertEquals(Knock.SILENT_MS,knock.patience(true));assertEquals(1,closed);assertEquals(1,opened);
    }
    @Test public void slowNetworkKeepsTheWholeTime() {
        Knock knock=knock(Knock.SLOW_MS+1,0,Runnable::run);
        assertEquals(ALL,knock.patience(false));assertEquals(ALL,knock.patience(true));
    }
    @Test public void silenceLeavesTcpOnlyALastLook() {
        Knock knock=knock(0,0,later);
        assertEquals(Knock.SILENT_MS,knock.patience(true));
        time+=Knock.SILENT_MS-1;assertEquals(Knock.SILENT_MS,knock.patience(true));
        time++;assertEquals(Knock.LAST_LOOK_MS,knock.patience(true));assertEquals(Knock.SILENT_MS,knock.patience(false));
        // It answers after all, but late: such a network is slow, not closed.
        waiting.run();assertEquals(ALL,knock.patience(true));assertEquals(ALL,knock.patience(false));
    }
    @Test public void silentServerEndsAsSilence() {
        Knock knock=knock(NEVER,0,Runnable::run);
        assertEquals(Knock.LAST_LOOK_MS,knock.patience(true));assertEquals(Knock.SILENT_MS,knock.patience(false));
        assertEquals(1,opened);assertEquals(1,closed);
    }
    @Test public void refusalIsAskedAgainAndThenCountsAsSilence() {
        Knock knock=knock(0,NEVER,Runnable::run);
        assertTrue(opened>10);assertEquals(1,closed);
        assertEquals(Knock.LAST_LOOK_MS,knock.patience(true));assertEquals(Knock.SILENT_MS,knock.patience(false));
    }
    @Test public void networkThatComesALittleLaterKeepsTheWholeTime() {
        Knock knock=knock(100,3000,Runnable::run);
        assertEquals(ALL,knock.patience(true));assertEquals(ALL,knock.patience(false));
    }
    @Test public void withoutAFreeThreadNothingIsShortened() {
        Knock knock=knock(10,0,task->{throw new RejectedExecutionException();});
        assertEquals(ALL,knock.patience(true));assertEquals(ALL,knock.patience(false));
    }
    @Test public void itSpeaksForTheModesOfOneTurn() {
        Knock knock=knock(100,0,later);
        assertTrue(knock.recent());time+=ConnectivityOrchestrator.NORMAL_TIMEOUT_MS+1000;assertTrue(knock.recent());
        time+=ConnectivityOrchestrator.NORMAL_TIMEOUT_MS;assertFalse(knock.recent());
    }
    @Test public void closedKnockDoesNotKnockAnyMore() {
        Knock knock=knock(100,0,later);
        knock.close();assertEquals(1,closed);waiting.run();assertEquals(0,opened);
    }
    @Test public void itTellsHowLongTheServerNeededAndSinceWhenItIsAsked() {
        Knock knock=knock(300,0,later);
        assertEquals(-1,knock.took());assertEquals(0,knock.elapsed());
        time+=200;assertEquals(200,knock.elapsed());assertEquals(-1,knock.took());
        waiting.run();assertEquals(500,knock.took());
        time+=4000;assertEquals(500,knock.took());assertEquals(4500,knock.elapsed());
        // A server that says nothing has not answered, however long it is asked.
        assertEquals(-1,knock(NEVER,0,Runnable::run).took());
        // Where nothing is known, nobody may take that for silence.
        assertEquals(ALL,knock(10,0,task->{throw new RejectedExecutionException();}).took());
    }
    @Test public void theFirstOfTwoServicesSpeaksForBoth() {
        assertEquals(-1,Knock.took(List.of()));
        Knock silent=knock(NEVER,0,later),other=knock(300,0,later);Runnable answer=waiting;
        assertEquals(-1,Knock.took(List.of(silent,other)));
        answer.run();
        assertEquals(300,Knock.took(List.of(silent,other)));assertEquals(300,Knock.took(List.of(other,silent)));
        Knock quicker=knock(80,0,Runnable::run);
        assertEquals(80,Knock.took(List.of(other,quicker,silent)));assertEquals(80,Knock.took(List.of(quicker,other)));
        // Without a free thread nothing is known of one of them, and the other one still answers for both.
        Knock unknown=knock(10,0,task->{throw new RejectedExecutionException();});
        assertEquals(ALL,Knock.took(List.of(unknown,silent)));assertEquals(300,Knock.took(List.of(unknown,other)));
    }
}
