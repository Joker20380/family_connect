package com.familyconnect.app;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

/**
 * The round Earth of the route, without Android: places, the land, turning and the arc between two places.
 * A place is a point of a ball of radius 1: x points to 90 degrees east, y to the North Pole, z to Greenwich on the equator.
 * Lists of points are flat: x, y, z of the first, x, y, z of the second and so on.
 */
final class Globe {
    /** The centre of the city. Both servers of Amsterdam share this mark and differ by the name beside it. */
    static final double[] AMSTERDAM=at(4.9,52.37);
    private static final double D=Math.PI/180,STEP=1.35;
    private static final int ROWS=66,QUANTUM=20;
    private Globe(){}

    static double[] at(double lon,double lat){return new double[]{Math.cos(lat*D)*Math.sin(lon*D),Math.sin(lat*D),Math.cos(lat*D)*Math.cos(lon*D)};}
    static double longitude(double[] place){return Math.atan2(place[0],place[2])/D;}
    static double latitude(double[] place){return Math.asin(Math.max(-1,Math.min(1,place[1])))/D;}
    static double dot(double[] a,double[] b){return a[0]*b[0]+a[1]*b[1]+a[2]*b[2];}
    /** Degrees of the great circle between two places. */
    static double angle(double[] a,double[] b){return Math.acos(Math.max(-1,Math.min(1,dot(a,b))))/D;}
    /** Where a server stands: the city of the two built-in servers, or the place of the signed list; null when nobody has confirmed its city: the app does not guess. */
    static double[] server(String target){
        if(target==null)return null;
        if(target.equals("nl")||ControlFriendsCatalog.explicit(target))return AMSTERDAM;
        ServerList.Server server=ServerList.current().find(target);return server==null?null:at(server.longitude,server.latitude);
    }

    /** Dots of the land from land-dots.bin: rows 1.35 degrees apart from south to north, one bit for each dot. */
    static float[] dots(byte[] bits){
        float[] found=new float[bits.length*24];int size=0,index=0;
        for(int row=-ROWS;row<=ROWS;row++){
            double lat=row*STEP;int count=Math.max(1,(int)Math.floor(360*Math.cos(lat*D)/STEP+.5));
            for(int k=0;k<count;k++,index++){
                if((index>>3)>=bits.length)throw new IllegalStateException("Land dots are cut");
                if((bits[index>>3]>>(index&7)&1)==0)continue;
                for(double v:at(-180+(k+Math.abs(row%2)/2.0)*360/count,lat))found[size++]=(float)v;
            }
        }
        return Arrays.copyOf(found,size);
    }

    /** Shores of the whole Earth from coast.bin: closed rings of longitude and latitude. A land on the 180th meridian goes on past it. */
    static double[][] outline(byte[] data){
        List<double[]> rings=new ArrayList<>();int[] next={0};
        while(next[0]<data.length){
            double[] ring=new double[number(data,next)*2];int x=0,y=0;
            for(int i=0;i<ring.length;i+=2){x+=step(data,next);y+=step(data,next);ring[i]=x/(double)QUANTUM;ring[i+1]=y/(double)QUANTUM;}
            rings.add(ring);
        }
        return rings.toArray(new double[0][]);
    }
    private static int number(byte[] data,int[] next){
        int value=0,shift=0,part;
        do{part=data[next[0]++];value|=(part&127)<<shift;shift+=7;}while(part<0);
        return value;
    }
    private static int step(byte[] data,int[] next){int value=number(data,next);return (value>>>1)^-(value&1);}

    /** Meridians and parallels. */
    static float[][] grid(int apart,int step){
        List<float[]> rows=new ArrayList<>();
        for(int lon=-180;lon<180;lon+=apart){float[] row=new float[(160/step+1)*3];for(int i=0;i<row.length;i+=3)put(row,i,at(lon,-80+i/3*step));rows.add(row);}
        for(int lat=-60;lat<=80;lat+=apart){float[] row=new float[(360/step+1)*3];for(int i=0;i<row.length;i+=3)put(row,i,at(-180+i/3*step,lat));rows.add(row);}
        return rows.toArray(new float[0][]);
    }
    private static void put(float[] row,int at,double[] point){for(int i=0;i<3;i++)row[at+i]=(float)point[i];}

    /** The arc of the great circle from one place to another. It rises above the ground in the middle: {@code lift} is for 44 degrees, a short arc is lower. */
    static float[] arc(double[] from,double[] to,int parts,double lift){
        double turn=Math.acos(Math.max(-1,Math.min(1,dot(from,to)))),full=Math.sin(turn);float[] line=new float[(parts+1)*3];lift*=Math.min(1.2,turn/D/44);
        for(int i=0;i<=parts;i++){
            double t=i/(double)parts,a=full<1e-6?1-t:Math.sin((1-t)*turn)/full,b=full<1e-6?t:Math.sin(t*turn)/full,up=1+lift*Math.sin(Math.PI*t);
            for(int j=0;j<3;j++)line[i*3+j]=(float)((from[j]*a+to[j]*b)*up);
        }
        return line;
    }

    /** How the whole globe is turned: the longitude in the middle and the tilt of the North Pole towards the reader. */
    static final class Turn {
        final double lon,tilt;private final float cl,sl,ct,st;
        Turn(double lon,double tilt){this.lon=lon;this.tilt=tilt;cl=(float)Math.cos(lon*D);sl=(float)Math.sin(lon*D);ct=(float)Math.cos(tilt*D);st=(float)Math.sin(tilt*D);}
        /** The server stands above the middle; when the place of the phone is known, the globe stops halfway between them. */
        static Turn start(double[] server,double[] phone){
            double[] city=server==null?AMSTERDAM:server;double lon=longitude(city),by=4;
            if(phone!=null)by=Math.max(-65,Math.min(65,(((longitude(phone)-lon)%360+540)%360-180)/2));
            double a=city[1],b=Math.hypot(city[0],city[2])*Math.cos(by*D),tilt=(Math.acos(Math.min(1,.45/Math.hypot(a,b)))-Math.atan2(b,a))/D;
            return new Turn(lon+by,Math.max(-14,Math.min(40,tilt)));
        }
        /** Part of the way to another turn, by the short side. */
        Turn towards(Turn to,double part){double by=((to.lon-lon)%360+540)%360-180;return new Turn(lon+by*part,tilt+(to.tilt-tilt)*part);}
        double way(Turn to){return Math.abs(((to.lon-lon)%360+540)%360-180);}
        /** Turns the globe by hand; the poles never go over the edge. */
        Turn by(double lon,double tilt){return new Turn(this.lon+lon,Math.max(-60,Math.min(80,this.tilt+tilt)));}
        /** Right, down and towards the reader. */
        void place(float x,float y,float z,float[] out){float front=z*cl+x*sl;out[0]=x*cl-z*sl;out[1]=st*front-ct*y;out[2]=st*y+ct*front;}
        /** Puts the dots of the side that is seen into {@code out}: x, y, x, y. Returns how many numbers there are. */
        int dots(float[] points,float radius,float[] out){
            int size=0;
            for(int i=0;i<points.length;i+=3){
                float x=points[i],y=points[i+1],z=points[i+2],front=z*cl+x*sl;
                if(st*y+ct*front<=.09f)continue;
                out[size++]=(x*cl-z*sl)*radius;out[size++]=(st*front-ct*y)*radius;
            }
            return size;
        }
    }
}
