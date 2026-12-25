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
    @Test public void anAttemptThatIsOverIsCalledByWhatCameOfIt(){
        ConnectionAttempts history=new ConnectionAttempts();String id=history.begin("auto","nl-amsterdam-1","WIFI",1000);
        history.terminated(id,"auto","WIFI",ConnectionAttempts.Result.CANCELLED,ConnectionAttempts.Code.CANCELLED,ConnectionAttempts.Actor.USER,1500,500);history.state(id,"DISCONNECTED");
        assertEquals("Stopped before there was a connection",R.string.brief_cancelled,AttemptView.outcome(history.latest(9000)));

        id=history.begin("auto","nl-amsterdam-1","WIFI",2000);history.event(id,ConnectionAttempts.Stage.DNS,"awg","WIFI",ConnectionAttempts.Result.OK,ConnectionAttempts.Code.NONE,ConnectionAttempts.Source.NONE,0,2100,50,null);
        history.terminated(id,"awg","WIFI",ConnectionAttempts.Result.CANCELLED,ConnectionAttempts.Code.CANCELLED,ConnectionAttempts.Actor.USER,3000,900);history.state(id,"DISCONNECTED");
        assertEquals("A connection that the person has closed",R.string.steps_done,AttemptView.outcome(history.latest(9000)));

        id=history.begin("auto","nl-amsterdam-1","WIFI",4000);history.event(id,ConnectionAttempts.Stage.HANDSHAKE,"awg","WIFI",ConnectionAttempts.Result.FAILED,ConnectionAttempts.Code.SERVER_NO_REPLY,ConnectionAttempts.Source.NONE,0,4900,900,null);
        history.terminated(id,"awg","WIFI",ConnectionAttempts.Result.FAILED,ConnectionAttempts.Code.INTERNAL,ConnectionAttempts.Actor.SERVICE,5000,1000);
        for(String state:new String[]{"FAILED","DISCONNECTED"}){history.state(id,state);assertEquals("A failure stays one after it is closed",R.string.brief_server_no_reply,AttemptView.outcome(history.latest(9000)));}
    }
    @Test public void aStageIsNamedWithoutTheMarkOfTheTerminal(){
        assertEquals("Сервер ответил",AttemptView.words("[ OK ] Сервер ответил"));assertEquals("Проверка защиты",AttemptView.words("[ .. ] Проверка защиты"));assertEquals("Без метки [ OK ]",AttemptView.words("Без метки [ OK ]"));
    }
}
