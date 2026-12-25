package com.familyconnect.app;

import org.junit.Test;
import static org.junit.Assert.*;

public final class WheelMotionTest {
    /** Lets the clock run as the screen does and tells how long it has moved. */
    private static float run(WheelMotion motion){
        float from=motion.time();int frames=0;
        while(motion.moving()){motion.advance(1/60f);assertTrue("The wheel must stop by itself",++frames<60*20);}
        return motion.time()-from;
    }
    private static void rests(WheelMotion motion){
        float time=motion.time(),half=time/WheelMotion.SWING;assertFalse(motion.moving());assertEquals("At the end of a swing",Math.round(half),half,.001f);
        motion.advance(30);assertEquals("It stands until the next tap",time,motion.time(),0);
        assertEquals(1,Math.abs(motion.spring()),.001f);assertEquals(120,Math.abs(motion.balance()),.1f);assertEquals(7,Math.abs(motion.fork()),.01f);
    }
    @Test public void nothingMovesWithoutATap(){
        WheelMotion motion=new WheelMotion();assertFalse(motion.moving());
        motion.advance(10);motion.connecting();motion.ready();motion.advance(10);
        assertFalse(motion.moving());assertEquals(0,motion.time(),0);assertEquals(0,motion.gears(),0);assertEquals(0,motion.marks(),0);
    }
    @Test public void aTapGivesThreeFullSwings(){
        WheelMotion motion=new WheelMotion();motion.tap();assertTrue(motion.moving());
        assertEquals(3*2*WheelMotion.SWING,run(motion),.001f);rests(motion);
        motion.tap();assertEquals(3*2*WheelMotion.SWING,run(motion),.001f);rests(motion);
    }
    @Test public void moreTapsDoNotAddUp(){
        WheelMotion motion=new WheelMotion();for(int tap=0;tap<40;tap++)motion.tap();
        assertEquals(6*WheelMotion.SWING,run(motion),.001f);
        motion.tap();motion.advance(1);for(int tap=0;tap<40;tap++)motion.tap();
        assertTrue(run(motion)<=7*WheelMotion.SWING);rests(motion);
    }
    @Test public void theRunnerNeverMakesMoreThanThreeRounds(){
        for(float tapped:new float[]{0,.3f,1.9f,4}){
            WheelMotion motion=new WheelMotion();motion.tap();float start=motion.time();motion.advance(tapped);for(int asked=0;asked<20;asked++)motion.connecting();
            run(motion);assertTrue(motion.time()-start>2*WheelMotion.ROUND);assertTrue(motion.time()-start<=3*WheelMotion.ROUND);rests(motion);
        }
        // An endless connection does not wake the wheel again.
        WheelMotion motion=new WheelMotion();motion.tap();motion.connecting();run(motion);float time=motion.time();
        for(int asked=0;asked<100;asked++){motion.connecting();motion.advance(1);}
        assertEquals(time,motion.time(),0);
    }
    @Test public void aFinishedConnectionLetsTheWheelComeToRest(){
        WheelMotion motion=new WheelMotion();motion.tap();motion.connecting();motion.advance(1);motion.ready();
        assertTrue(run(motion)<=(WheelMotion.READY+1)*WheelMotion.SWING);rests(motion);
    }
    @Test public void withoutAnimationsTheWheelStandsAtTheEndAtOnce(){
        WheelMotion shown=new WheelMotion(),still=new WheelMotion();shown.tap();run(shown);still.tap();still.end();
        assertEquals(shown.time(),still.time(),.001f);assertEquals(shown.gears(),still.gears(),.01f);rests(still);
    }
    @Test public void theRunnerStaysOnTheSections(){
        WheelMotion motion=new WheelMotion();motion.tap();motion.connecting();boolean[] seen=new boolean[168];
        while(motion.moving()){int section=motion.runner(168);assertTrue(section>=0&&section<168);seen[section]=true;motion.advance(.005f);}
        for(boolean lit:seen)assertTrue(lit);
    }
    @Test public void nothingJumpsBetweenTwoFrames(){
        WheelMotion motion=new WheelMotion();motion.tap();float balance=motion.balance(),spring=motion.spring(),gears=motion.gears();
        while(motion.moving()){
            motion.advance(1/60f);assertTrue(Math.abs(motion.balance()-balance)<12);assertTrue(Math.abs(motion.spring()-spring)<.1f);assertTrue(motion.gears()>=gears&&motion.gears()-gears<.1f);
            balance=motion.balance();spring=motion.spring();gears=motion.gears();
        }
    }
}
