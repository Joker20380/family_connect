package com.familyconnect.app;

import java.util.Locale;
import org.junit.Test;
import static org.junit.Assert.*;

public final class NetworkReadingsTest {
    private static void add(NetworkReadings readings,long now,long rx,long tx){readings.accept(NetworkReadings.Kind.WIFI,-52,true,now,rx,tx);}
    @Test public void aRateNeedsTwoReadings(){
        NetworkReadings readings=new NetworkReadings();add(readings,1000,5_000_000,700_000);
        assertTrue(readings.down<0&&readings.up<0);assertEquals(0,readings.count);
        add(readings,3000,5_000_000+200*1024,700_000+50*1024);
        assertEquals(100,readings.down,.01f);assertEquals(25,readings.up,.01f);assertEquals(1,readings.count);assertEquals(125,readings.samples[0],.01f);
    }
    @Test public void onlyTheLastSecondsAreKeptAndTheNewestIsTheLast(){
        NetworkReadings readings=new NetworkReadings();long rx=0;
        for(int second=0;second<=200;second++){rx+=second*1024;add(readings,1000L*(second+1),rx,0);}
        assertEquals(NetworkReadings.SAMPLES,readings.count);assertEquals(200,readings.samples[readings.count-1],.01f);assertEquals(200-NetworkReadings.SAMPLES+1,readings.samples[0],.01f);
    }
    @Test public void withoutTheVpnThereIsNoTrafficButTheNetworkIsStillNamed(){
        NetworkReadings readings=new NetworkReadings();add(readings,1000,0,0);add(readings,2000,9000,0);assertEquals(1,readings.count);
        readings.accept(NetworkReadings.Kind.MOBILE,NetworkReadings.UNKNOWN,false,3000,18000,0);
        assertEquals(0,readings.count);assertTrue(readings.down<0&&readings.up<0);assertEquals(NetworkReadings.Kind.MOBILE,readings.kind);assertEquals(NetworkReadings.UNKNOWN,readings.signal);
        // The next connection is counted from its own first reading.
        add(readings,4000,900_000,0);assertEquals(0,readings.count);add(readings,5000,900_000+1024,0);assertEquals(1,readings.down,.01f);
    }
    @Test public void aRestartedOrMissingCounterGivesNoFalseNumber(){
        NetworkReadings readings=new NetworkReadings();add(readings,1000,9_000_000,9_000_000);add(readings,2000,9_000_100,9_000_100);
        add(readings,3000,10,10);assertTrue(readings.down<0);assertEquals(0,readings.count);
        // Some phones do not count: Android answers -1.
        NetworkReadings silent=new NetworkReadings();for(int second=1;second<5;second++)add(silent,1000L*second,-1,-1);assertTrue(silent.down<0);assertEquals(0,silent.count);
        // The same moment twice must not divide by zero.
        NetworkReadings still=new NetworkReadings();add(still,1000,0,0);add(still,1000,5000,0);assertTrue(still.down<0);
    }
    @Test public void smallRatesHaveAFractionInTheLanguageOfTheApp(){
        Locale russian=Locale.forLanguageTag("ru");
        assertEquals("0",NetworkReadings.rounded(0,russian));assertEquals("0",NetworkReadings.rounded(-1,russian));assertEquals("3,1",NetworkReadings.rounded(3.14f,russian));assertEquals("3.1",NetworkReadings.rounded(3.14f,Locale.ENGLISH));
        assertEquals("10",NetworkReadings.rounded(9.97f,russian));assertEquals("276",NetworkReadings.rounded(276.4f,russian));
    }
}
