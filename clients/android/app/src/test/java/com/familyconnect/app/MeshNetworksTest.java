package com.familyconnect.app;

import java.util.List;
import org.junit.Test;
import static org.junit.Assert.*;

public final class MeshNetworksTest {
    private static final String HOME=name("home"),WORK=name("work");
    private static final long DAY=1_800_000_000_000L;
    private static String name(String sign) { return MeshNetworks.name("phone",List.of(sign)); }

    @Test public void networkIsKeptForHalfADayAndSurvivesARestart() {
        MeshNetworks known=new MeshNetworks();known.add(HOME,DAY,false);
        MeshNetworks read=MeshNetworks.decode(known.encode());
        assertTrue(read.holds(HOME,DAY));assertTrue(read.holds(HOME,DAY+MeshNetworks.KEEP_MS-1));
        assertFalse(read.holds(HOME,DAY+MeshNetworks.KEEP_MS));assertFalse(read.holds(WORK,DAY));assertFalse(read.holds(null,DAY));
        // A clock that was set back must not keep it for longer.
        assertFalse(read.holds(HOME,DAY-1));
    }
    @Test public void frozenTcpIsRememberedWithTheNetworkOnly() {
        MeshNetworks known=new MeshNetworks();known.add(HOME,DAY,true);known.add(WORK,DAY,false);
        MeshNetworks read=MeshNetworks.decode(known.encode());
        assertTrue(read.freezes(HOME,DAY));assertFalse(read.freezes(WORK,DAY));assertTrue(read.holds(WORK,DAY));
        assertFalse(read.freezes(HOME,DAY+MeshNetworks.KEEP_MS));assertFalse(read.freezes(null,DAY));
        read.add(HOME,DAY+5,false);assertFalse(read.freezes(HOME,DAY+5));
    }
    @Test public void networkIsForgottenOnce() {
        MeshNetworks known=new MeshNetworks();known.add(HOME,DAY,false);known.add(WORK,DAY,false);
        assertTrue(known.remove(HOME));assertFalse(known.remove(HOME));assertFalse(known.remove(null));
        assertFalse(known.holds(HOME,DAY));assertTrue(known.holds(WORK,DAY));
    }
    @Test public void onlyTheLastFewNetworksAreKept() {
        MeshNetworks known=new MeshNetworks();
        for(int index=0;index<MeshNetworks.LIMIT;index++)known.add(name("n"+index),DAY+index,false);
        known.add(name("n0"),DAY+20,false); // Seen again, so it is not the oldest one any more.
        known.add(HOME,DAY+21,false);
        MeshNetworks read=MeshNetworks.decode(known.encode());
        assertFalse(read.holds(name("n1"),DAY+30));assertTrue(read.holds(name("n0"),DAY+30));assertTrue(read.holds(HOME,DAY+30));
        assertEquals(MeshNetworks.LIMIT,read.encode().split(" ").length);
    }
    @Test public void damagedListIsAnEmptyOne() {
        for(String damaged:new String[]{null,""," ","x",HOME,HOME+":1",HOME+":-1:0",HOME+":1:2",HOME+":1:0:0",HOME.toUpperCase(java.util.Locale.ROOT)+":1:0",HOME+":9999999999999999:0"}) {
            assertEquals("",MeshNetworks.decode(damaged).encode());
        }
        String good=HOME+":"+DAY+":0";
        assertEquals(good,MeshNetworks.decode("junk "+good+" "+WORK+":").encode());
    }
    @Test public void nameTellsNetworksApartAndNothingElse() {
        assertEquals(HOME,name("home"));assertNotEquals(HOME,WORK);
        assertTrue(HOME.matches("[0-9a-f]{32}"));
        // The same network has another name on another phone, so the names cannot be looked up in a list.
        assertNotEquals(HOME,MeshNetworks.name("other phone",List.of("home")));
        assertNotEquals(MeshNetworks.name("phone",List.of("wifi","gateway 192.168.0.1")),MeshNetworks.name("phone",List.of("cellular","25001")));
        assertNull(MeshNetworks.name("phone",List.of()));
    }
}
