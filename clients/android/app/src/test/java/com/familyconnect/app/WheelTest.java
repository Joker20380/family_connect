package com.familyconnect.app;

import org.junit.Test;
import static org.junit.Assert.*;

public final class WheelTest {
    private static final float[] PLACES={160,180,200,236,264,284,300,326,344,360,376,380};
    private interface Check{void look(String name,float place,boolean simple,boolean large,Wheel wheel);}
    private static void every(Check check){
        for(float place:PLACES)for(boolean simple:new boolean[]{false,true})for(boolean large:new boolean[]{false,true})
            check.look(place+(simple?" simple":" full")+(large?" large":""),place,simple,large,new Wheel(place,simple,large));
    }
    @Test public void theRingsLieInsideEachOtherAndInsideThePlace(){
        every((name,place,simple,large,wheel)->{
            assertTrue(name,wheel.outer+1<place/2);
            assertTrue(name,wheel.outer>wheel.inner&&wheel.inner>wheel.sections&&wheel.sections>wheel.scale&&wheel.scale>wheel.edge);
            assertTrue(name,wheel.edge>wheel.middle&&wheel.middle>24);
        });
    }
    @Test public void aLargerWheelHasMoreSectionsNotThickerOnes(){
        every((name,place,simple,large,wheel)->{
            assertEquals(name,0,wheel.count%24);assertEquals(name,360,wheel.count*wheel.step,.01f);
            float wide=2*(float)Math.PI*wheel.sections/wheel.count;assertTrue(name+": "+wide,wide>4&&wide<6.2f);
        });
        assertTrue(new Wheel(360,false,false).count>new Wheel(236,false,false).count);
    }
    @Test public void theGearsOfTheFullViewStayBesideTheWords(){
        for(float place:PLACES)for(boolean large:new boolean[]{false,true}){
            Wheel wheel=new Wheel(place,false,large);if(wheel.unit==0)continue;
            assertTrue(place+"",wheel.axes-63*wheel.unit>wheel.middle);assertTrue(place+"",wheel.axes+105*wheel.unit<wheel.edge);
        }
        // An ordinary phone shows them, on every width.
        for(float place:new float[]{264,300,326,344,376})assertTrue(place+"",new Wheel(place,false,false).unit>.14f);
    }
    @Test public void theMiddleCircleOfTheSimpleViewIsLargerAndCoversAPartOfTheGears(){
        for(float place:new float[]{180,236,300,344,380}){
            Wheel full=new Wheel(place,false,false),simple=new Wheel(place,true,false);
            assertTrue(place+"",simple.middle>full.middle);assertTrue(place+"",simple.middle>simple.axes-63*simple.unit);
            assertEquals(full.sections,simple.sections,0);assertEquals(full.count,simple.count);
        }
    }
    @Test public void theGearsAndTheForkTouchTheirNeighbours(){
        Wheel wheel=new Wheel(344,false,false);float radius=wheel.axes/wheel.unit;
        assertEquals(120,apart(radius,wheel.far,wheel.escape),.2f);assertEquals(153.5f,apart(radius,wheel.side,wheel.far),.2f);assertEquals(162,apart(radius,wheel.escape,wheel.balance),.2f);
        float x=wheel.forkX-radius*Wheel.cos(wheel.escape),y=wheel.forkY-radius*Wheel.sin(wheel.escape);
        assertEquals(74,Math.hypot(x,y),.2f);
        double toBalance=Math.hypot(wheel.forkX-radius*Wheel.cos(wheel.balance),wheel.forkY-radius*Wheel.sin(wheel.balance));
        assertTrue(""+toBalance,toBalance>76&&toBalance<100);
    }
    private static double apart(float radius,float first,float second){return Math.hypot(radius*(Wheel.cos(first)-Wheel.cos(second)),radius*(Wheel.sin(first)-Wheel.sin(second)));}
    @Test public void theRoomForAWordEndsAtTheCircle(){
        Wheel wheel=new Wheel(344,false,false);
        assertEquals(2*wheel.middle,wheel.chord(0),.001f);assertEquals(0,wheel.chord(wheel.middle),0);assertEquals(0,wheel.chord(wheel.middle+5),0);
        assertTrue(wheel.chord(20)>wheel.chord(30));assertEquals(wheel.chord(20),wheel.chord(-20),0);
    }
}
