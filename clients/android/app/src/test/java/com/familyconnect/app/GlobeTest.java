package com.familyconnect.app;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;
import org.junit.Test;
import static org.junit.Assert.*;

public final class GlobeTest {
    private static final double[] AMSTERDAM=Globe.AMSTERDAM,TASHKENT=Globe.at(69,41),PARIS=Globe.at(2.35,48.86);
    private static byte[] asset(String name)throws IOException{
        Path file=Path.of("src/main/assets/maps",name);return Files.readAllBytes(Files.exists(file)?file:Path.of("app").resolve(file));
    }
    private static double nearest(float[] points,double[] place){
        double best=-1;for(int i=0;i<points.length;i+=3)best=Math.max(best,points[i]*place[0]+points[i+1]*place[1]+points[i+2]*place[2]);
        return Math.toDegrees(Math.acos(Math.min(1,best)));
    }
    private static float[] place(Globe.Turn turn,double[] place){float[] out=new float[3];turn.place((float)place[0],(float)place[1],(float)place[2],out);return out;}

    @Test public void bothAmsterdamServersShareTheCityAndAnUnconfirmedOneHasNoPlace(){
        assertSame(Globe.server("nl-amsterdam-1"),Globe.server("nl-amsterdam-2"));
        assertEquals(4.9,Globe.longitude(Globe.server("nl")),1e-9);assertEquals(52.37,Globe.latitude(AMSTERDAM),1e-9);
        for(String unknown:new String[]{"ru","",null,"de-frankfurt-1"})assertNull(unknown,Globe.server(unknown));
    }
    @Test public void aServerOfTheListStandsWhereTheListSays()throws Exception{
        ServerList.offer(ServerListTest.threeServers());
        try{
            double[] frankfurt=Globe.server("de-frankfurt-1");assertEquals(8.68,Globe.longitude(frankfurt),1e-9);assertEquals(50.11,Globe.latitude(frankfurt),1e-9);
            assertSame(AMSTERDAM,Globe.server("nl-amsterdam-2"));assertNull(Globe.server("de-berlin-1"));
        }finally{ServerList.offer(null);}
        assertNull(Globe.server("de-frankfurt-1"));
    }
    @Test public void landHasTheContinentsAndTheirSmallIsles()throws IOException{
        float[] dots=Globe.dots(asset("land-dots.bin"));assertEquals(6694*3,dots.length);
        double[][] land={AMSTERDAM,PARIS,TASHKENT,Globe.at(37.6,55.75),Globe.at(-100,40),Globe.at(20,0),Globe.at(135,-25),Globe.at(-18.5,65),Globe.at(9,40),Globe.at(14.2,37.6),Globe.at(33,35)};
        for(double[] place:land)assertTrue("Land at "+Globe.longitude(place),nearest(dots,place)<1.2);
        for(double[] place:new double[][]{Globe.at(-30,45),Globe.at(-140,20),Globe.at(75,-20),Globe.at(0,-40)})assertTrue("Sea at "+Globe.longitude(place),nearest(dots,place)>3);
        for(int i=0;i<dots.length;i+=3)assertEquals(1,Math.sqrt(dots[i]*dots[i]+dots[i+1]*dots[i+1]+dots[i+2]*dots[i+2]),1e-5);
    }
    @Test public void theOutlineHasTheShoresOfTheWholeEarth()throws IOException{
        double[][] shores=Globe.outline(asset("coast.bin"));assertTrue(shores.length>400);int points=0;double best[]={180,180,180,180,180};
        // Shores of the places where the old map of 1:110m had none or missed them by a degree.
        double[][] near={Globe.at(4.5,52.4),Globe.at(-5.7,50.1),Globe.at(12.1,54.2),Globe.at(33.5,44.6),Globe.at(14.9,55.1)};
        for(double[] ring:shores){
            assertTrue(ring.length>=6&&ring.length%2==0);points+=ring.length/2;
            for(int i=0;i<ring.length;i+=2){
                int next=(i+2)%ring.length;assertTrue("Off the Earth",Math.abs(ring[i+1])<=90&&Math.abs(ring[i])<540);
                // Only the shore of the Antarctic goes round the whole Earth; it lies below the map of the main screen.
                assertTrue("The ring is not closed or jumps across the map",Math.hypot(ring[next]-ring[i],ring[next+1]-ring[i+1])<7||Math.max(ring[i+1],ring[next+1])<WorldMap.SOUTH);
                double[] from=Globe.at(ring[i],ring[i+1]),to=Globe.at(ring[next],ring[next+1]);int parts=Math.max(1,(int)Math.ceil(Globe.angle(from,to)));
                for(int k=0;k<parts;k++){double t=k/(double)parts;double[] at=Globe.at(ring[i]+(ring[next]-ring[i])*t,ring[i+1]+(ring[next+1]-ring[i+1])*t);for(int place=0;place<near.length;place++)best[place]=Math.min(best[place],Globe.angle(at,near[place]));}
            }
        }
        assertTrue(points>14000);for(int place=0;place<near.length;place++)assertTrue("Shore at "+Globe.longitude(near[place])+": "+best[place],best[place]<.35);
    }
    @Test public void aPlaceGivesItsDegreesBack(){
        for(int lon=-179;lon<180;lon+=17)for(int lat=-89;lat<90;lat+=13){double[] place=Globe.at(lon,lat);assertEquals(lon,Globe.longitude(place),1e-9);assertEquals(lat,Globe.latitude(place),1e-6);}
    }
    @Test(expected=IllegalStateException.class) public void cutLandIsNotDrawn()throws IOException{byte[] bits=asset("land-dots.bin");Globe.dots(Arrays.copyOf(bits,bits.length-1));}

    @Test public void theLineIsAnArcOfTheGreatCircle(){
        float[] line=Globe.arc(TASHKENT,AMSTERDAM,48,.13);assertEquals(49*3,line.length);
        double[] across={TASHKENT[1]*AMSTERDAM[2]-TASHKENT[2]*AMSTERDAM[1],TASHKENT[2]*AMSTERDAM[0]-TASHKENT[0]*AMSTERDAM[2],TASHKENT[0]*AMSTERDAM[1]-TASHKENT[1]*AMSTERDAM[0]};
        double highest=0;
        for(int i=0;i<line.length;i+=3){
            assertEquals("Off the great circle",0,line[i]*across[0]+line[i+1]*across[1]+line[i+2]*across[2],1e-6);
            highest=Math.max(highest,Math.sqrt(line[i]*line[i]+line[i+1]*line[i+1]+line[i+2]*line[i+2]));
        }
        for(int i=0;i<3;i++){assertEquals(TASHKENT[i],line[i],1e-6);assertEquals(AMSTERDAM[i],line[line.length-3+i],1e-6);}
        assertEquals(1.13,highest,.002);
        float[] near=Globe.arc(PARIS,AMSTERDAM,48,.13);double low=0;for(int i=0;i<near.length;i+=3)low=Math.max(low,Math.sqrt(near[i]*near[i]+near[i+1]*near[i+1]+near[i+2]*near[i+2]));
        assertTrue("A short line lies closer to the ground",low<1.02);
        for(float v:Globe.arc(AMSTERDAM,AMSTERDAM,48,.13))assertTrue(v==v&&Math.abs(v)<=1);
    }

    @Test public void theGlobeStartsWithTheServerInSightForEveryPlaceOfThePhone(){
        for(int lon=-180;lon<=180;lon+=10)for(int lat=-80;lat<=80;lat+=10){
            double[] phone=Globe.at(lon,lat);float[] server=place(Globe.Turn.start(AMSTERDAM,phone),AMSTERDAM);
            assertTrue("Server is hidden from "+lon+" "+lat,server[2]>.3);assertTrue("Server stands in the upper half",server[1]<-.3);
        }
        for(double[] phone:new double[][]{TASHKENT,Globe.at(37.6,55.75),Globe.at(-74,40.7),Globe.at(132,43),Globe.at(-58,-34.6),Globe.at(28,-26)}){
            Globe.Turn start=Globe.Turn.start(AMSTERDAM,phone);float[] server=place(start,AMSTERDAM),mark=place(start,phone);
            assertTrue("The phone is hidden",mark[2]>.05);
            boolean east=((Globe.longitude(phone)-4.9)%360+540)%360>180;assertEquals("The phone stands on its own side",east,mark[0]>server[0]);
        }
        Globe.Turn alone=Globe.Turn.start(AMSTERDAM,null);assertEquals(8.9,alone.lon,1e-9);assertEquals(Globe.Turn.start(null,null).tilt,alone.tilt,0);
    }
    @Test public void theGlobeTurnsByTheShortWayAndKeepsThePolesInside(){
        Globe.Turn from=new Globe.Turn(170,10),to=new Globe.Turn(-170,30);assertEquals(20,from.way(to),1e-9);
        assertEquals(180,from.towards(to,.5).lon,1e-9);assertEquals(20,from.towards(to,.5).tilt,1e-9);
        assertEquals(80,from.by(0,500).tilt,0);assertEquals(-60,from.by(0,-500).tilt,0);assertEquals(200,from.by(30,0).lon,1e-9);
        // The middle of the picture shows the place of the turn, north is above it.
        float[] middle=place(to,Globe.at(-170,30)),north=place(to,Globe.at(-170,50));assertEquals(0,middle[0],1e-6);assertEquals(0,middle[1],1e-6);assertEquals(1,middle[2],1e-6);assertTrue(north[1]<0);
    }
    @Test public void onlyTheSideThatIsSeenIsDrawn()throws IOException{
        float[] dots=Globe.dots(asset("land-dots.bin")),out=new float[dots.length];Globe.Turn turn=new Globe.Turn(36,28);int size=turn.dots(dots,100,out),front=0;
        for(int i=0;i<dots.length;i+=3)if(place(turn,new double[]{dots[i],dots[i+1],dots[i+2]})[2]>.09f)front++;
        assertEquals(front*2,size);assertTrue(size>dots.length/6);
        for(int i=0;i<size;i+=2)assertTrue("A dot has left the ball",Math.hypot(out[i],out[i+1])<100);
    }
}
