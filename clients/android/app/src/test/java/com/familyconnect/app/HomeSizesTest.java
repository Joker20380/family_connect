package com.familyconnect.app;

import org.junit.Test;
import static org.junit.Assert.*;

public final class HomeSizesTest {
    private static final int[] WIDTHS={296,336,364,388,412};
    private static int least(){return HomeSizes.LOW+HomeSizes.AIR;}
    private static void whole(String name,HomeSizes sizes){assertTrue(name+": the lines of the wheel leave its place",2*sizes.radius*Wheel.REACH+8<=sizes.wheel);}
    @Test public void aUsualPhoneShowsEverythingWithoutScrolling(){
        for(int width:WIDTHS)for(int room=least();room<760;room+=3){
            HomeSizes sizes=HomeSizes.full(width,room,0,false);String name=width+" wide, room "+room;whole(name,sizes);
            assertFalse(name,sizes.scroll);assertEquals(name,room,sizes.above+sizes.wheel+sizes.below+sizes.map);
            assertTrue(name,sizes.above>=HomeSizes.AIR&&sizes.below>=0);
            assertTrue(name,sizes.wheel>=220&&sizes.wheel<=Math.min(width-20,376)&&sizes.radius>=73);assertTrue(name,sizes.map>=98&&sizes.map<=HomeSizes.world(width));
        }
    }
    @Test public void moreRoomNeverMakesAnythingSmaller(){
        for(int width:WIDTHS){
            HomeSizes before=HomeSizes.full(width,least(),0,false);
            for(int room=least()+1;room<760;room++){
                HomeSizes sizes=HomeSizes.full(width,room,0,false);assertTrue(width+" wide, room "+room,sizes.wheel>=before.wheel&&sizes.map>=before.map&&sizes.radius>=before.radius);before=sizes;
            }
        }
    }
    @Test public void longerWordsDoNotChangeTheWheel(){
        for(int width:WIDTHS)for(int room=least();room<760;room+=11){
            HomeSizes usual=HomeSizes.full(width,room,0,false);
            for(int more=1;more<120;more+=7){
                HomeSizes sizes=HomeSizes.full(width,room,more,false);String name=width+" wide, room "+room+", "+more+" more";
                assertEquals(name,usual.wheel,sizes.wheel);assertEquals(name,usual.radius,sizes.radius,0);assertTrue(name,sizes.map>=98);
                int taken=sizes.above+sizes.wheel+sizes.below+sizes.map;
                if(sizes.scroll)assertTrue(name+": it scrolls only when the free space and the map have given what they can",sizes.map==98&&sizes.above==HomeSizes.AIR&&sizes.below==0&&taken>room-more);
                else assertEquals(name,room-more,taken);
            }
        }
    }
    @Test public void onALowPhoneTheWheelIsWholeAndTheMapLiesBelow(){
        for(int height=60;height<least();height+=7){
            HomeSizes sizes=HomeSizes.full(296,height,0,false);whole("room "+height,sizes);
            assertTrue(sizes.scroll);assertEquals(HomeSizes.world(296),sizes.map);assertTrue(sizes.wheel>=236&&sizes.wheel<=276);
        }
    }
    @Test public void theMapShowsTheWholeWorldAndNothingAroundIt(){
        for(int width:WIDTHS){int inside=width-2*RouteMapView.INSET;assertEquals(WorldMap.height(inside)+2*RouteMapView.INSET,HomeSizes.world(width),1);}
        assertEquals(143,HomeSizes.world(336));
    }
    @Test public void veryLargeTextGetsAPageThatScrolls(){
        HomeSizes sizes=HomeSizes.full(336,114,0,true);whole("large",sizes);assertTrue(sizes.scroll);assertEquals(316,sizes.wheel);assertEquals(HomeSizes.world(336),sizes.map);
    }
    @Test public void aTabletDoesNotGetAnEndlessWheel(){assertEquals(376,HomeSizes.full(800,940,0,false).wheel);assertEquals(376,HomeSizes.beside(1200,800));assertEquals(380,HomeSizes.simple(800,1200,300,false));}
    @Test public void onItsSideThePhoneKeepsRoomForTheWords(){
        assertEquals(0,HomeSizes.beside(336,714));assertEquals(0,HomeSizes.beside(800,160));
        for(int width=400;width<=1000;width+=20)for(int height=200;height<=420;height+=10){int wheel=HomeSizes.beside(width,height);if(wheel>0)assertTrue(wheel>=160&&wheel<=height-12&&width-wheel>=300);}
        assertTrue(HomeSizes.beside(708,324)>300);
    }
    @Test public void theOneButtonIsNeverTooSmallToHit(){
        for(int width:new int[]{304,344,396,600})for(int height=300;height<=900;height+=25)for(boolean large:new boolean[]{false,true}){
            int wheel=HomeSizes.simple(width,height,320,large);assertTrue(wheel>=200&&wheel<=width-16&&wheel<=380);
        }
    }
}
