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
        assertEquals(4.9,Globe.longitude(Globe.server("nl")),1e-9);assertEquals(52.37,Math.toDegrees(Math.asin(AMSTERDAM[1])),1e-9);
        for(String unknown:new String[]{"ru","",null,"de-frankfurt-1"})assertNull(unknown,Globe.server(unknown));
    }
    @Test public void landHasTheContinentsAndTheirSmallIsles()throws IOException{
        float[] dots=Globe.dots(asset("land-dots.bin"));assertEquals(6694*3,dots.length);
        double[][] land={AMSTERDAM,PARIS,TASHKENT,Globe.at(37.6,55.75),Globe.at(-100,40),Globe.at(20,0),Globe.at(135,-25),Globe.at(-18.5,65),Globe.at(9,40),Globe.at(14.2,37.6),Globe.at(33,35)};
        for(double[] place:land)assertTrue("Land at "+Globe.longitude(place),nearest(dots,place)<1.2);
        for(double[] place:new double[][]{Globe.at(-30,45),Globe.at(-140,20),Globe.at(75,-20),Globe.at(0,-40)})assertTrue("Sea at "+Globe.longitude(place),nearest(dots,place)>3);
        for(int i=0;i<dots.length;i+=3)assertEquals(1,Math.sqrt(dots[i]*dots[i]+dots[i+1]*dots[i+1]+dots[i+2]*dots[i+2]),1e-5);
    }
    @Test public void shoresAreClosedAndFollowTheBall()throws IOException{
        float[][] shores=Globe.shores(asset("coast.bin"));assertTrue(shores.length>400);int points=0;
        for(float[] ring:shores){
            assertTrue(ring.length>=9&&ring.length%3==0);points+=ring.length/3;
            for(int i=0;i<ring.length;i+=3){
                int next=(i+3)%ring.length;assertEquals(1,Math.sqrt(ring[i]*ring[i]+ring[i+1]*ring[i+1]+ring[i+2]*ring[i+2]),1e-5);
                double step=Globe.angle(new double[]{ring[i],ring[i+1],ring[i+2]},new double[]{ring[next],ring[next+1],ring[next+2]});
                assertTrue("A long step would cut the ball: "+step,step<4.5);
            }
        }
        assertTrue(points>14000);
        // Shores of the places where the old map of 1:110m had none or missed them by a degree.
        for(double[] shore:new double[][]{Globe.at(4.5,52.4),Globe.at(-5.7,50.1),Globe.at(12.1,54.2),Globe.at(33.5,44.6),Globe.at(14.9,55.1)}){
            double best=180;for(float[] ring:shores)best=Math.min(best,nearest(ring,shore));assertTrue("Shore at "+Globe.longitude(shore)+": "+best,best<.35);
        }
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

    private static final double[] ROOM={43,15,15,16};
    private static Globe.Near near(double w,double h,double[] phone){return new Globe.Near(w,h,AMSTERDAM,phone,phone==null?null:Globe.arc(phone,AMSTERDAM,48,.045),ROOM);}
    @Test public void theNearViewKeepsTheApprovedPicture(){
        for(double[] size:new double[][]{{334,107},{334,142},{386,169},{334,190},{334,240}}){
            float[] out=new float[3];Globe.Near near=near(size[0],size[1],TASHKENT);assertTrue(near.both);assertEquals(1,near.side);
            near.place(AMSTERDAM,out);float x=out[0],y=out[1];assertEquals(.145*size[0],x,.5);near.place(TASHKENT,out);assertEquals(.895*size[0],out[0],.5);
            assertTrue("The phone stands below the server",out[1]>y);
            // The room above the server and below the phone is equal, so the pair stands in the middle.
            assertEquals(y-ROOM[0],size[1]-ROOM[3]-out[1],.5);
        }
    }
    @Test public void theNearViewShowsTheServerFromEveryPlaceOfThePhone(){
        float[] out=new float[3];int together=0;
        for(double[] size:new double[][]{{294,100},{334,107},{334,142},{386,200},{334,260},{700,160}})for(int lon=-180;lon<180;lon+=15)for(int lat=-75;lat<=75;lat+=15){
            double[] phone=Globe.at(lon,lat);Globe.Near near=near(size[0],size[1],phone);String at=lon+" "+lat+" in "+size[0]+"x"+size[1];
            near.place(AMSTERDAM,out);assertTrue("Server is hidden from "+at,out[2]>0);
            assertTrue("Server left the window for "+at,out[0]>10&&out[0]<size[0]-10&&out[1]>13&&out[1]<size[1]-13);
            if(!near.both)continue;
            together++;near.place(phone,out);assertTrue("Phone left the window for "+at,out[2]>0&&out[0]>10&&out[0]<size[0]-10&&out[1]>13&&out[1]<size[1]-13);
            near.place(AMSTERDAM,out);float x=out[0];near.place(phone,out);if(Math.abs(out[0]-x)>30)assertEquals("Wrong side for "+at,near.side>0,out[0]>x);
        }
        assertTrue(together>300);
        assertEquals(-1,near(334,142,PARIS).side);assertFalse("Too far to be seen together",near(334,142,Globe.at(151,-34)).both);
        Globe.Near alone=near(334,142,null);assertFalse(alone.both);alone.place(AMSTERDAM,out);assertEquals(.38*334,out[0],.5);assertEquals(.52*142,out[1],.5);
    }
    @Test public void landBehindTheHorizonEndsAtTheHorizon(){
        Globe.Near near=near(334,142,TASHKENT);float[] out=new float[3],edge=near.horizon(360);
        for(double[] place:new double[][]{Globe.at(-100,40),Globe.at(135,-25),Globe.at(30,-80),Globe.at(-170,-50)}){
            assertFalse(near.front((float)place[0],(float)place[1],(float)place[2]));near.rim((float)place[0],(float)place[1],(float)place[2],out);assertTrue(out[2]<0);
            double best=Double.MAX_VALUE;for(int i=0;i<edge.length;i+=2)best=Math.min(best,Math.hypot(edge[i]-out[0],edge[i+1]-out[1]));assertTrue("Not at the horizon: "+best,best<6);
        }
        near.rim((float)TASHKENT[0],(float)TASHKENT[1],(float)TASHKENT[2],out);float x=out[0];near.place(TASHKENT,out);assertEquals(x,out[0],0);
    }
}
