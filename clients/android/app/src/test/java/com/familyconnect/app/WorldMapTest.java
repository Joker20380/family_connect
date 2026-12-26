package com.familyconnect.app;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.HashSet;
import java.util.Set;
import org.junit.BeforeClass;
import org.junit.Test;
import static org.junit.Assert.*;

public final class WorldMapTest {
    private static double[][] land;
    @BeforeClass public static void read()throws IOException{
        Path file=Path.of("src/main/assets/maps/coast.bin");land=Globe.outline(Files.readAllBytes(Files.exists(file)?file:Path.of("app").resolve(file)));
    }
    private static final float[][] MAPS={{284,115},{324,130.5f},{324,86},{376,151.4f},{700,150},{324,240}};
    private static double nearest(float[] dots,float x,float y){double best=1e9;for(int i=0;i<dots.length;i+=2)best=Math.min(best,Math.hypot(dots[i]-x,dots[i+1]-y));return best;}

    @Test public void theMapHoldsTheWholeWorldAtOneScale(){
        assertEquals(0,WorldMap.x(-180,360),0);assertEquals(360,WorldMap.x(180,360),0);assertEquals(0,WorldMap.y(WorldMap.NORTH,145),0);assertEquals(145,WorldMap.y(WorldMap.SOUTH,145),0);
        float width=324,height=(float)WorldMap.height(width);
        assertEquals("A degree is as long to the east as to the north",WorldMap.x(10,width)-WorldMap.x(0,width),WorldMap.y(40,height)-WorldMap.y(50,height),.001f);
        // The server stands to the west of a phone in Tashkent and a little above it.
        assertTrue(WorldMap.x(Globe.longitude(Globe.AMSTERDAM),width)<WorldMap.x(69,width));assertTrue(WorldMap.y(Globe.latitude(Globe.AMSTERDAM),height)<WorldMap.y(41,height));
    }
    @Test public void theLandIsDottedAndTheSeaIsEmpty(){
        float width=324,height=(float)WorldMap.height(width);float[] dots=WorldMap.dots(land,width,height,2.3f);
        for(double[] place:new double[][]{{4.9,52.1},{2.35,48.86},{69,41},{37.6,55.75},{-100,40},{20,0},{135,-25},{-42,70},{-60,-10},{100,62},{80,20},{138,36}})
            assertTrue("Land at "+place[0]+" "+place[1],nearest(dots,WorldMap.x(place[0],width),WorldMap.y(place[1],height))<1.6);
        for(double[] place:new double[][]{{-30,45},{-140,20},{75,-20},{0,-40},{-160,-30},{170,10},{-5,75}})
            assertTrue("Sea at "+place[0]+" "+place[1],nearest(dots,WorldMap.x(place[0],width),WorldMap.y(place[1],height))>4);
        // About three tenths of the Earth are land; this projection makes the northern part of it larger.
        double cell=2.3*2.3*WorldMap.ROW,part=dots.length/2*cell/(width*height);assertTrue("Part of the land "+part,part>.25&&part<.42);
    }
    @Test public void theDotsStandInOneNetInsideTheMap(){
        for(float[] map:MAPS)for(float step:new float[]{1.7f,2.3f,4}){
            float[] dots=WorldMap.dots(land,map[0],map[1],step);Set<Long> seen=new HashSet<>();assertTrue(dots.length>200);
            for(int i=0;i<dots.length;i+=2){
                float x=dots[i],y=dots[i+1];assertTrue("A dot has left the map",x>=0&&x<map[0]&&y>=0&&y<map[1]);
                double row=y/(step*WorldMap.ROW),place=x/step-(Math.round(row)&1)/2.0;assertEquals(Math.round(row),row,.01);assertEquals("Out of its row",Math.round(place),place,.01);
                assertTrue("Two dots at one place",seen.add(Math.round(row)<<32|Math.round(place)));
            }
        }
    }
    @Test public void landThatGoesOnPastOneEdgeComesInAtTheOther(){
        float width=360,height=(float)WorldMap.height(width);float[] dots=WorldMap.dots(land,width,height,2.3f);
        // Chukotka lies on both sides of the 180th meridian.
        for(double lon:new double[]{176,179,-179,-175})assertTrue("Chukotka at "+lon,nearest(dots,WorldMap.x(lon,width),WorldMap.y(67.5,height))<2.4);
    }
    @Test public void aMapWithoutLandIsEmpty(){assertEquals(0,WorldMap.dots(new double[0][],324,130,2.3f).length);}
}
