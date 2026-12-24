package com.familyconnect.app;

import org.junit.Test;
import static com.familyconnect.app.ReturnTimes.*;
import static org.junit.Assert.*;

public final class ReturnTimesTest {
    private static final long START=1000,MINUTE=60000;
    private final ReturnTimes times=new ReturnTimes();
    private static void dueAt(ReturnTimes times,long at,boolean quiet) {
        assertFalse(times.due(at-1,quiet));assertTrue(times.due(at,quiet));
    }
    @Test public void firstQuestionComesSoonAndWaitsForNobody() {
        assertFalse(times.due(START,true));
        times.begin(START,false);dueAt(times,START+FIRST_MS,false);
    }
    @Test public void questionsBecomeRareAndWaitForAQuietMoment() {
        times.begin(START,false);long now=START+FIRST_MS;
        for(long pause:new long[]{2*MINUTE,5*MINUTE,10*MINUTE,10*MINUTE,10*MINUTE}) {
            times.silent(now);now+=pause;
            dueAt(times,now,true);assertFalse(times.due(now,false));
            assertFalse(times.due(now+QUIET_MS-1,false));assertTrue(times.due(now+QUIET_MS,false));
        }
    }
    @Test public void questionBesideTheStartIsTheFirstOne() {
        times.begin(START,true);assertFalse(times.due(START+10*QUIET_MS,true));
        times.silent(START+4000);dueAt(times,START+4000+2*MINUTE,true);
    }
    @Test public void returnInVainIsNotRepeatedSoon() {
        long now=START;times.begin(now,false);assertTrue(times.worth(now));
        for(long pause:new long[]{30*MINUTE,60*MINUTE,120*MINUTE,240*MINUTE,240*MINUTE}) {
            now+=FIRST_MS;times.returned(now);assertFalse(times.due(now+HELD_MS,true));
            now+=HELD_MS-1;times.begin(now,false);
            assertFalse(times.worth(now+pause-1));assertTrue(times.worth(now+pause));
            dueAt(times,now+pause,true);assertFalse(times.due(now+pause,false));
            // A MESH session that is restored meanwhile changes nothing.
            times.begin(now+MINUTE,false);dueAt(times,now+pause,true);
            now+=pause;
        }
    }
    @Test public void sessionThatHeldWasAReturn() {
        times.begin(START,false);times.returned(START+FIRST_MS);
        times.begin(START+FIRST_MS+MINUTE,false);assertFalse(times.worth(START+FIRST_MS+2*MINUTE));
        long later=START+40*MINUTE;times.returned(later);
        times.begin(later+HELD_MS,false);assertTrue(times.worth(later+HELD_MS));dueAt(times,later+HELD_MS+FIRST_MS,false);
    }
    @Test public void anotherNetworkBeginsAnew() {
        times.begin(START,false);times.returned(START+FIRST_MS);times.begin(START+MINUTE,false);
        assertFalse(times.worth(START+2*MINUTE));
        times.networkChanged(START+2*MINUTE);
        assertTrue(times.worth(START+2*MINUTE));assertTrue(times.due(START+2*MINUTE,false));
        // The network changed under a TCP session: its end is no return in vain.
        times.returned(START+3*MINUTE);times.networkChanged(START+4*MINUTE);times.begin(START+5*MINUTE,false);
        dueAt(times,START+5*MINUTE+FIRST_MS,false);
    }
}
