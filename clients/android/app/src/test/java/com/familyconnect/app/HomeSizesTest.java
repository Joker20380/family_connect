package com.familyconnect.app;

import org.junit.Test;
import static org.junit.Assert.*;

public final class HomeSizesTest {
    @Test public void aUsualPhoneShowsEverythingWithoutScrolling(){
        for(int[] window:new int[][]{{336,714,253},{388,829,253},{336,656,253},{412,860,260}}){
            HomeSizes sizes=HomeSizes.full(window[0],window[1],window[2],false);String name=window[0]+"x"+window[1];
            assertFalse(name,sizes.scroll);assertEquals(name,window[1],window[2]+sizes.wheel+sizes.map);
            assertTrue(name,sizes.wheel>=236&&sizes.wheel<=window[0]-20&&sizes.map>=98);
        }
    }
    @Test public void onALowPhoneTheWheelIsWholeAndTheMapLiesBelow(){
        for(int height=300;height<253+340;height+=7){
            HomeSizes sizes=HomeSizes.full(296,height,253,false);
            assertTrue(sizes.scroll);assertEquals(160,sizes.map);assertTrue(sizes.wheel>=236&&sizes.wheel<=276);
        }
    }
    @Test public void veryLargeTextGetsAPageThatScrolls(){
        HomeSizes sizes=HomeSizes.full(336,714,600,true);assertTrue(sizes.scroll);assertEquals(316,sizes.wheel);assertEquals(220,sizes.map);
    }
    @Test public void aTabletDoesNotGetAnEndlessWheel(){assertEquals(376,HomeSizes.full(800,1200,260,false).wheel);assertEquals(376,HomeSizes.beside(1200,800));assertEquals(380,HomeSizes.simple(800,1200,300,false));}
    @Test public void onItsSideThePhoneKeepsRoomForTheWords(){
        assertEquals(0,HomeSizes.beside(336,714));assertEquals(0,HomeSizes.beside(800,160));
        for(int width=400;width<=1000;width+=20)for(int height=200;height<=420;height+=10){int wheel=HomeSizes.beside(width,height);if(wheel>0)assertTrue(wheel>=160&&wheel<=height-12&&width-wheel>=300);}
        assertTrue(HomeSizes.beside(708,324)>300);
    }
    @Test public void theOneButtonIsNeverTooSmallToHit(){
        for(int width:new int[]{304,344,396,600})for(int height=300;height<=900;height+=25)for(boolean large:new boolean[]{false,true}){
            int wheel=HomeSizes.simple(width,height,320,large);assertTrue(wheel>=(large?200:180)&&wheel<=width-16&&wheel<=380);
        }
    }
}
