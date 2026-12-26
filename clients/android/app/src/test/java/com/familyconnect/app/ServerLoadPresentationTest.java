package com.familyconnect.app;

import org.junit.Test;
import static org.junit.Assert.*;

public class ServerLoadPresentationTest {
    private ServerLoad sample(double cpu,Double percent,boolean estimated){
        return new ServerLoad("nl",1000,cpu,12.5,7.3,percent,estimated);
    }

    @Test public void freshUnknownCapacityShowsMeasuredCpuNotTotalLoad(){
        ServerLoad source=sample(13.8,null,false);
        ServerLoadPresentation result=ServerLoadPresentation.from(source,"nl",1010,true);
        assertEquals(13.8,result.percent,0);
        assertEquals("CPU сервера · 14%",result.label());
        assertEquals("CPU 14%",result.value);
        assertTrue(result.details.contains("↓ 12.5 / ↑ 7.3 Mbps"));
        assertTrue(result.details.contains("загрузка канала неизвестна"));
        assertNull(source.percent);
    }

    @Test public void englishCpuLabelIsExplicitAndNotAnEstimate(){
        ServerLoadPresentation result=ServerLoadPresentation.from(sample(40,null,true),"nl",1010,false);
        assertEquals("Server CPU · 40%",result.label());
        assertEquals("CPU 40%",result.value);
        assertTrue(result.details.contains("channel utilization unknown"));
        assertFalse(result.value.contains("≈"));
    }

    @Test public void knownCapacityRetainsAggregateAndEstimatedMarker(){
        ServerLoadPresentation result=ServerLoadPresentation.from(sample(30,75.0,true),"nl",1010,true);
        assertEquals(75,result.percent,0);
        assertEquals("Нагрузка сервера · ≈ 75%",result.label());
        assertFalse(result.details.contains("200"));
        assertEquals("Server load · 75%",ServerLoadPresentation.from(sample(30,75.0,false),"nl",1010,false).label());
    }

    @Test public void missingStaleFutureAndWrongCountryNeverShowZeroAsMeasurement(){
        for(ServerLoad source:new ServerLoad[]{null,sample(30,null,false),sample(30,75.0,true)}){
            for(double now:new double[]{1046,984}){
                ServerLoadPresentation result=ServerLoadPresentation.from(source,"nl",now,false);
                assertNull(result.percent);assertEquals("No data",result.value);
            }
            ServerLoadPresentation wrong=ServerLoadPresentation.from(source,"ru",1010,true);
            assertNull(wrong.percent);assertEquals("Нет данных",wrong.value);
        }
    }

    @Test public void zeroAndSaturatedCpuAreValidAndFreshnessBoundaryIsRetained(){
        assertEquals("CPU 0%",ServerLoadPresentation.from(sample(0,null,false),"nl",1045,false).value);
        assertEquals("CPU 100%",ServerLoadPresentation.from(sample(100,null,false),"nl",985,false).value);
    }
    @Test public void squareMeterWarnsAt85AndNeverInventsMissingLoad(){
        ServerLoadPresentation missing=ServerLoadPresentation.from(null,"nl",1010,false);
        assertFalse(missing.warning());assertEquals(0,missing.filled(10));
        assertEquals(0,ServerLoadPresentation.from(sample(0,0.0,false),"nl",1010,false).filled(10));
        for(double percent:new double[]{1,50,84,84.99})assertFalse(ServerLoadPresentation.from(sample(percent,percent,false),"nl",1010,false).warning());
        for(double percent:new double[]{85,90,100})assertTrue(ServerLoadPresentation.from(sample(percent,percent,false),"nl",1010,false).warning());
        assertEquals(9,ServerLoadPresentation.from(sample(85,85.0,false),"nl",1010,false).filled(10));
        assertEquals(10,ServerLoadPresentation.from(sample(100,100.0,false),"nl",1010,false).filled(10));
    }
    @Test public void everyMeasuredLoadLightsAtLeastOneMarkOfAnyScale(){
        for(int marks:new int[]{10,20,44,Wheel.SECTIONS})for(double percent:new double[]{.4,1,14,34,50,99.6,100}){
            int lit=ServerLoadPresentation.from(sample(percent,percent,false),"nl",1010,false).filled(marks);
            assertTrue(percent+" of "+marks,lit>=1&&lit<=marks);assertTrue(Math.abs(lit-percent*marks/100)<1);
        }
        assertEquals(0,ServerLoadPresentation.from(sample(30,75.0,false),"nl",1046,false).filled(44));
    }
    @Test public void theFigureStandsBesideATitleThatNamesWhatIsMeasured(){
        ServerLoadPresentation cpu=ServerLoadPresentation.from(sample(13.8,null,false),"nl",1010,true),channel=ServerLoadPresentation.from(sample(30,75.0,true),"nl",1010,true),missing=ServerLoadPresentation.from(null,"nl",1010,true);
        assertEquals("14%",cpu.figure());assertEquals("CPU сервера",cpu.title);assertEquals("≈ 75%",channel.figure());assertEquals("Нет данных",missing.figure());
        for(ServerLoadPresentation shown:new ServerLoadPresentation[]{cpu,channel,missing})assertEquals(shown.title+" · "+shown.figure(),shown.label());
        // The main screen has room for one word: it still tells the processor from the whole load.
        assertEquals("CPU",cpu.name);assertEquals("Нагрузка",channel.name);assertEquals("Нагрузка",missing.name);
        assertEquals("CPU",ServerLoadPresentation.from(sample(13.8,null,false),"nl",1010,false).name);assertEquals("Load",ServerLoadPresentation.from(sample(30,75.0,true),"nl",1010,false).name);
    }
    @Test public void theFullRingIsAHundredPercent(){
        for(double[] pair:new double[][]{{0,0},{.1,1},{13.8,9},{34,22},{50,32},{84,54},{99,64},{100,64}})
            assertEquals(pair[0]+"%",(int)pair[1],ServerLoadPresentation.from(sample(30,pair[0],false),"nl",1010,false).filled(Wheel.SECTIONS));
    }
}
