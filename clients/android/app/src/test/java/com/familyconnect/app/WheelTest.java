package com.familyconnect.app;

import org.junit.Test;
import static org.junit.Assert.*;

public final class WheelTest {
    private static final float[] PLACES={160,180,200,220,236,264,286,300,326,344,360,376,380};
    private interface Check{void look(String name,float place,boolean simple,boolean large,boolean phrase,Wheel wheel);}
    private static void every(Check check){
        for(float place:PLACES)for(int kind=0;kind<8;kind++){
            boolean simple=(kind&1)>0,large=(kind&2)>0,phrase=(kind&4)>0;
            check.look(place+(simple?" simple":" full")+(large?" large":"")+(phrase?" phrase":""),place,simple,large,phrase,new Wheel(Wheel.fitting(place),simple,large,phrase));
        }
    }
    @Test public void theOutermostLinesLieInsideThePlace(){
        every((name,place,simple,large,phrase,wheel)->{
            assertTrue(name,wheel.radius*Wheel.REACH+1<place/2);
            // The words have the innermost ring to themselves: the ticks, the arc and the sections lie farther out.
            assertTrue(name,wheel.inner()<.72f*wheel.radius&&wheel.inner()>35);
        });
        assertTrue("Even a very small place gives a wheel",Wheel.fitting(0)>0);
    }
    @Test public void theFullRingIsTheWholeLoad(){
        assertEquals(360,Wheel.SECTIONS*Wheel.STEP,0);assertTrue("The sections stay apart",Wheel.STEP-Wheel.WIDE>1);
        // The runner lights a part of the ring only, and it stands on the sections, not between them.
        assertTrue(Wheel.RUNNER>0&&Wheel.RUNNER*3<Wheel.SECTIONS);assertEquals(0,Wheel.REST%Wheel.STEP,0);
    }
    @Test public void theSignAndTheWordsStayInsideTheInnermostRing(){
        every((name,place,simple,large,phrase,wheel)->{
            float inner=wheel.inner(),bottom=wheel.top+1.15f*wheel.half;
            assertTrue(name+": the shackle",-(wheel.top-1.15f*wheel.half)<inner);
            for(float y:new float[]{wheel.top,bottom})assertTrue(name+": the lock",Math.hypot(wheel.half,y)<inner);
            assertTrue(name+": the first word touches the lock",wheel.firstLine-.7f*wheel.first>bottom);assertTrue(name,wheel.firstLine<inner&&wheel.chord(wheel.firstLine)>wheel.first);
            if(wheel.second==0){assertTrue(name,simple&&!phrase);return;}
            assertTrue(name+": the words touch each other",wheel.secondLine-.7f*wheel.second>wheel.firstLine);assertTrue(name,wheel.secondLine<inner&&wheel.chord(wheel.secondLine)>wheel.second);
        });
    }
    @Test public void twoWordsOfOneActionHaveOneSize(){
        every((name,place,simple,large,phrase,wheel)->{
            if(phrase)assertEquals(name,wheel.first,wheel.second,0);else if(!simple)assertTrue(name,wheel.first>wheel.second);
        });
    }
    @Test public void theOneWordOfTheSimpleModeIsLargerThanTheActionOfTheFullOne(){
        for(float place:PLACES)for(boolean large:new boolean[]{false,true}){
            Wheel full=new Wheel(Wheel.fitting(place),false,large,false),simple=new Wheel(Wheel.fitting(place),true,large,false);
            assertTrue(place+"",simple.first>full.second);assertTrue(place+"",simple.half>full.half);assertEquals(full.radius,simple.radius,0);
        }
    }
    @Test public void aLongWordGetsSmallerInsteadOfBeingCut(){
        every((name,place,simple,large,phrase,wheel)->{
            for(float[] word:new float[][]{{wheel.first,wheel.firstLine},{wheel.second,wheel.secondLine}})if(word[0]>0)for(float letters=1;letters<20;letters++){
                float width=letters*.6f*word[0],fit=wheel.fit(word[0],word[1],width),shown=width*fit/word[0];
                assertTrue(name,fit>0&&fit<=word[0]);
                assertTrue(name+", "+letters+" letters",shown<=wheel.chord(word[1])&&shown<=wheel.chord(word[1]-.7f*word[0]));
                if(shown<.8f*wheel.chord(Math.max(Math.abs(word[1]),Math.abs(word[1]-.7f*word[0]))))assertEquals("A short word keeps its size",word[0],fit,0);
            }
        });
    }
    @Test public void theRoomForAWordEndsAtTheCircle(){
        Wheel wheel=new Wheel(Wheel.fitting(344),false,false,false);float inner=wheel.inner();
        assertEquals(2*inner,wheel.chord(0),.001f);assertEquals(0,wheel.chord(inner),0);assertEquals(0,wheel.chord(inner+5),0);
        assertTrue(wheel.chord(20)>wheel.chord(30));assertEquals(wheel.chord(20),wheel.chord(-20),0);
    }
}
