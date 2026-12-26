package com.familyconnect.app;

import org.junit.Test;
import static org.junit.Assert.*;

public final class WheelMotionTest {
    private static final float THREE=3*WheelMotion.ROUND;
    /** Lets the clock run as the screen does and tells how long it has moved. */
    private static float run(WheelMotion motion){
        float from=motion.time();int frames=0;
        while(motion.moving()){motion.advance(1/60f);assertTrue("The wheel must stop by itself",++frames<60*28);}
        return motion.time()-from;
    }
    private static void rests(WheelMotion motion){
        float time=motion.time();assertFalse(motion.moving());assertEquals("At the end of a round",Math.round(time/WheelMotion.ROUND),time/WheelMotion.ROUND,0);
        motion.advance(30);assertEquals("It stands until the next tap",time,motion.time(),0);
        assertEquals("The marks are back at their places",0,motion.marks(),0);assertEquals(0,motion.runner(),0);
    }
    @Test public void nothingMovesWithoutATap(){
        WheelMotion motion=new WheelMotion();assertFalse(motion.moving());
        motion.advance(10);motion.finish();motion.end();motion.advance(10);
        assertFalse(motion.moving());assertEquals(0,motion.time(),0);assertEquals(0,motion.marks(),0);assertEquals(0,motion.arc(),0);
    }
    @Test public void aTapGivesThreeFullRounds(){
        WheelMotion motion=new WheelMotion();motion.start();assertTrue(motion.moving());
        assertEquals(THREE,run(motion),.001f);rests(motion);assertEquals("The arc has made its round too",0,motion.arc(),0);
        motion.start();assertEquals(THREE,run(motion),.001f);rests(motion);
    }
    @Test public void moreTapsDoNotAddUp(){
        WheelMotion motion=new WheelMotion();for(int tap=0;tap<40;tap++)motion.start();
        assertEquals(THREE,run(motion),.001f);
        for(float tapped:new float[]{.3f,1,1.9f,4,8.9f,12,26}){
            motion=new WheelMotion();motion.start();motion.advance(tapped);for(int tap=0;tap<40;tap++)motion.start();
            assertTrue("After "+tapped,run(motion)<=THREE);rests(motion);
        }
    }
    @Test public void aLongConnectionDoesNotWakeTheWheelAgain(){
        WheelMotion motion=new WheelMotion();motion.start();run(motion);float time=motion.time();
        for(int second=0;second<100;second++){motion.advance(1);assertFalse(motion.moving());}
        assertEquals(time,motion.time(),0);
    }
    @Test public void switchingOffOnlyFinishesTheRoundThatGoesOn(){
        for(float tapped:new float[]{.02f,1,8.9f,9.1f,17,26.5f}){
            WheelMotion motion=new WheelMotion();motion.start();motion.advance(tapped);motion.finish();motion.finish();
            float left=run(motion);assertTrue("After "+tapped,left<WheelMotion.ROUND&&motion.time()>=tapped);rests(motion);
        }
        // Between two rounds, and before the first of them, nothing more has to move.
        for(int round=0;round<3;round++){WheelMotion motion=new WheelMotion();motion.start();motion.advance(round*WheelMotion.ROUND);motion.finish();assertEquals(0,run(motion),0);rests(motion);}
    }
    @Test public void withoutAnimationsTheWheelStandsAtTheEndAtOnce(){
        WheelMotion shown=new WheelMotion(),still=new WheelMotion();shown.start();run(shown);still.start();still.end();
        assertEquals(shown.time(),still.time(),.001f);assertEquals(shown.arc(),still.arc(),.01f);rests(still);
    }
    @Test public void theRunnerStaysOnTheSections(){
        WheelMotion motion=new WheelMotion();motion.start();boolean[] seen=new boolean[Wheel.SECTIONS];int before=0;
        while(motion.time()<WheelMotion.ROUND-.01f){
            float place=motion.runner()/Wheel.STEP;int section=Math.round(place);assertEquals("Between two sections",section,place,0);
            assertTrue(section>=before&&section-before<=1&&section<Wheel.SECTIONS);seen[before=section]=true;motion.advance(.005f);
        }
        for(boolean lit:seen)assertTrue(lit);
    }
    private static float turn(float from,float to){return ((to-from)%360+540)%360-180;}
    @Test public void nothingJumpsBetweenTwoFrames(){
        WheelMotion motion=new WheelMotion();motion.start();float marks=motion.marks(),arc=motion.arc();
        while(motion.moving()){
            motion.advance(1/60f);float on=turn(marks,motion.marks()),back=turn(arc,motion.arc());
            assertTrue("The marks go clockwise",on>=0&&on<1);assertTrue("The arc goes the other way, and slower",back<=0&&back>-.4f);
            marks=motion.marks();arc=motion.arc();
        }
    }
}
