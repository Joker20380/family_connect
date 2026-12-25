package com.familyconnect.app;

import java.util.EnumSet;
import java.util.HashSet;
import java.util.Set;
import org.junit.Test;
import static org.junit.Assert.*;

public final class AttemptViewTest {
    @Test public void everyReasonOfAFailureHasItsShortForm(){
        Set<Integer> brief=new HashSet<>();
        for(ConnectionAttempts.Code code:EnumSet.complementOf(EnumSet.of(ConnectionAttempts.Code.NONE,ConnectionAttempts.Code.CONFIG_CACHED,ConnectionAttempts.Code.INTERNAL))){
            int words=AttemptView.brief(AttemptView.message(code));
            assertNotEquals(code.name(),R.string.brief_unknown,words);assertTrue(code.name(),brief.add(words));
        }
        // The list of apps outside the VPN is checked before the attempt begins.
        assertNotEquals(R.string.brief_unknown,AttemptView.brief(R.string.app_vpn_invalid));
    }
    @Test public void anUnknownReasonIsNotReplacedByAGuess(){
        for(int message:new int[]{R.string.failed,R.string.attempt_success,0})assertEquals(R.string.brief_unknown,AttemptView.brief(message));
    }
}
