package com.familyconnect.app;

import java.util.HashSet;
import java.util.Set;
import org.junit.Test;
import static org.junit.Assert.*;

public final class RouteSignTest {
    private static RouteSign sign(String state,String health){return RouteSign.of(state,health,false,true,true);}
    @Test public void theLineIsDrawnOnlyForAConnection(){
        assertEquals(RouteSign.Line.NONE,sign("off","off").line);
        for(String state:new String[]{"connecting","reconnecting","restoring"})assertEquals(state,RouteSign.Line.DASHES,sign(state,"checking").line);
        assertEquals(RouteSign.Line.WHOLE,sign("on","ok").line);
        for(String state:new String[]{"disconnecting","cleanup-required"})assertEquals(state,RouteSign.Line.NONE,sign(state,"off").line);
        assertEquals(RouteSign.Line.BROKEN,sign("failed","unavailable").line);
        assertEquals(RouteSign.Line.BROKEN,RouteSign.of("off","off",true,true,true).line);
    }
    @Test public void theLineIsWholeOnlyAfterTheCheckHasPassed(){
        assertEquals(RouteSign.CONNECTED,sign("on","ok"));assertEquals(RouteSign.SILENT,sign("on","unavailable"));assertEquals(RouteSign.CONNECTING,sign("on","checking"));
        for(RouteSign sign:RouteSign.values())assertEquals(sign==RouteSign.CONNECTED,sign.line==RouteSign.Line.WHOLE);
    }
    @Test public void noInternetAndNoAccessAreNotFailuresOfTheServer(){
        assertEquals(RouteSign.OFFLINE,RouteSign.of("off","off",true,false,true));assertEquals(RouteSign.OFFLINE,RouteSign.of("failed","unavailable",true,false,true));
        assertEquals(RouteSign.CLOSED,RouteSign.of("off","off",false,true,false));assertEquals(RouteSign.CLOSED,RouteSign.of("off","off",false,false,false));
        // A connection that is on tells more than the list of networks.
        assertEquals(RouteSign.CONNECTED,RouteSign.of("on","ok",false,false,true));
    }
    @Test public void everyStateHasItsOwnWords(){
        Set<Integer> words=new HashSet<>();for(RouteSign sign:RouteSign.values())assertTrue(sign.name(),words.add(sign.words));
        assertEquals(0,RouteSign.CLOSED.words);
    }
}
