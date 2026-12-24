package com.familyconnect.app;

import java.util.Arrays;
import java.util.List;
import org.junit.Test;
import static org.junit.Assert.*;
import static com.familyconnect.app.ConnectivityOrchestrator.Failure;

public class RestrictedRecoveryTest {
    private static final int FAILED=3,REFUSED=5;

    /** The service ends the call, the certificates run out while the settings server is away, the server restarts: all of it is state 3. */
    @Test public void aSessionThatWorkedIsMadeAgainWhateverEndedIt() {
        assertNull("it goes on",RestrictedRecovery.failure(2,false,false));
        assertEquals(Failure.NETWORK,RestrictedRecovery.failure(FAILED,false,false));
        assertEquals(Failure.AUTH,RestrictedRecovery.failure(REFUSED,false,false));
        for(int phase:new int[]{-1,0,1,4})assertEquals("no session at all",Failure.INTERNAL,RestrictedRecovery.failure(phase,false,false));
    }
    @Test public void aRefusedAccessAndTheWishOfThePersonComeFirst() {
        for(int phase:new int[]{-1,0,1,2,FAILED,4,REFUSED}) {
            assertEquals(Failure.AUTH,RestrictedRecovery.failure(phase,false,true));
            assertEquals(Failure.AUTH,RestrictedRecovery.failure(phase,true,true));
            assertEquals(phase==REFUSED?Failure.AUTH:Failure.CANCELLED,RestrictedRecovery.failure(phase,true,false));
        }
    }
    /** The next attempt asks the settings server first, so a phone whose access is over does not return by this way. */
    @Test public void aPhoneWithoutAccessDoesNotReturn() {
        NightRecoveryTest.Fixture fixture=new NightRecoveryTest.Fixture();fixture.connect(false);
        fixture.failure=Failure.AUTH;fixture.core.lost(RestrictedRecovery.failure(FAILED,false,false));
        assertEquals(ConnectivityOrchestrator.State.FAILED,fixture.core.state());assertEquals(2,fixture.opens);
        fixture.time+=ConnectivityOrchestrator.RECOVERY_COOLDOWN_MS;fixture.core.retryIfDue();
        assertEquals(2,fixture.opens);
    }
    /** A session that ends right after every start costs one attempt in half a minute, then in one minute and in two. */
    @Test public void aSessionThatNeverLastsIsMadeAgainMoreAndMoreRarely() {
        NightRecoveryTest.Fixture fixture=new NightRecoveryTest.Fixture();fixture.connect(false);
        fixture.core.lost(RestrictedRecovery.failure(FAILED,false,false));assertEquals("once at once",2,fixture.opens);
        List<Long> waits=Arrays.asList(30000L,60000L,120000L,120000L);
        for(int index=0;index<waits.size();index++) {
            fixture.core.lost(RestrictedRecovery.failure(FAILED,false,false));
            assertEquals(ConnectivityOrchestrator.State.RESTORING,fixture.core.state());
            fixture.time+=waits.get(index)-1;fixture.core.retryIfDue();assertEquals(index+2,fixture.opens);
            fixture.time++;fixture.core.retryIfDue();assertEquals(index+3,fixture.opens);
        }
        assertEquals("the traffic stays behind the interface",0,fixture.releases);
    }
}
