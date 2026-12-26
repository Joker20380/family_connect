package com.familyconnect.app;

import java.util.EnumSet;
import java.util.Set;
import org.junit.Test;
import static org.junit.Assert.*;

public final class HomeStateTest {
    private static final String[] STATES={"off","connecting","reconnecting","restoring","on","disconnecting","failed","cleanup-required"},HEALTH={"checking","ok","unavailable","off"};
    private static HomeState state(String state,String health){return HomeState.of(state,health,false,true,true,false);}
    @Test public void everyStateOfTheVpnHasItsOwnWords(){
        assertEquals(HomeState.OFF,state("off","checking"));assertEquals(HomeState.CONNECTING,state("connecting","checking"));
        for(String again:new String[]{"restoring","reconnecting"})assertEquals(HomeState.RESTORING,state(again,"checking"));
        assertEquals(HomeState.DISCONNECTING,state("disconnecting","checking"));assertEquals(HomeState.CONNECTED,state("on","ok"));assertEquals(HomeState.CHECKING,state("on","checking"));
        assertEquals(HomeState.SILENT,state("on","unavailable"));assertEquals(HomeState.STUCK,state("failed","unavailable"));assertEquals(HomeState.UNFINISHED,state("cleanup-required","checking"));
        assertEquals(HomeState.FAILED,HomeState.of("off","off",true,true,true,false));
    }
    @Test public void thePhoneItselfIsNotAFailureOfTheVpn(){
        assertEquals(HomeState.OFFLINE,HomeState.of("off","off",false,false,true,false));assertEquals(HomeState.OFFLINE,HomeState.of("off","off",true,false,true,false));
        assertEquals(HomeState.CLOSED,HomeState.of("off","off",false,true,false,false));assertEquals(HomeState.ASKING,HomeState.of("off","off",false,true,false,true));
        // With access the check of the access is not worth a word.
        assertEquals(HomeState.OFF,HomeState.of("off","off",false,true,true,true));
    }
    @Test public void onIsSaidOnlyWhenItIsOnAndCheckedOnlyAfterTheCheck(){
        for(String state:STATES)for(String health:HEALTH)for(int flags=0;flags<16;flags++){
            HomeState shown=HomeState.of(state,health,(flags&1)>0,(flags&2)>0,(flags&4)>0,(flags&8)>0);
            assertEquals(state,state.equals("on"),shown.on());assertEquals(shown==HomeState.CONNECTED,shown.route.line==RouteSign.Line.WHOLE);
            if(shown==HomeState.CONNECTED){assertEquals("ok",health);assertEquals(0,flags&1);}
            assertEquals(state,Set.of("connecting","reconnecting","restoring").contains(state),shown.busy());
        }
    }
    @Test public void theMapSaysTheSameAsTheWords(){
        for(String state:STATES)for(String health:HEALTH)for(int flags=0;flags<4;flags++){
            boolean failed=(flags&1)>0,network=(flags&2)>0;HomeState shown=HomeState.of(state,health,failed,network,true,false);
            // Two things only the words of the main screen know: a stalled transfer, and a failed connection that still has to be closed.
            if(state.equals("on")&&failed)assertEquals(RouteSign.SILENT,shown.route);
            else if(state.equals("failed"))assertEquals(RouteSign.FAILED,shown.route);
            else assertEquals(state+" "+health,RouteSign.of(state,health,failed,network,true),shown.route);
        }
    }
    @Test public void onlyAFailureGoesWithoutANoteBecauseItsReasonIsTold(){
        for(HomeState state:HomeState.values()){
            assertEquals(state.name(),state.broken(),state.note==0);
            for(int words:new int[]{state.title,state.tag,state.word,state.act,state.easyTitle,state.easyHint,state.easyAct})assertNotEquals(state.name(),0,words);
        }
        assertEquals(EnumSet.of(HomeState.FAILED,HomeState.STUCK),EnumSet.copyOf(java.util.Arrays.stream(HomeState.values()).filter(HomeState::broken).collect(java.util.stream.Collectors.toList())));
    }
    @Test public void aTapThatEndsSomethingIsKnownFromOneThatStartsIt(){
        assertEquals(EnumSet.of(HomeState.OFF,HomeState.FAILED,HomeState.OFFLINE,HomeState.CLOSED,HomeState.ASKING),EnumSet.copyOf(java.util.Arrays.stream(HomeState.values()).filter(state->!state.ends()).collect(java.util.stream.Collectors.toList())));
        for(HomeState state:HomeState.values())if(state.act==R.string.wheel_disconnect||state.on()||state.busy())assertTrue(state.name(),state.ends());
    }
    @Test public void withoutAccessNoServerIsShown(){for(HomeState state:HomeState.values())assertEquals(state!=HomeState.CLOSED&&state!=HomeState.ASKING,state.open());}
}
