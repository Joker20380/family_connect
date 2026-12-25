package com.familyconnect.app;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

/**
 * The round Earth of the route, without Android: places, shores, turning, the arc between two places and the near view of the main screen.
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
    static double dot(double[] a,double[] b){return a[0]*b[0]+a[1]*b[1]+a[2]*b[2];}
    /** Degrees of the great circle between two places. */
    static double angle(double[] a,double[] b){return Math.acos(Math.max(-1,Math.min(1,dot(a,b))))/D;}
    /** Where a server stands; null when nobody has confirmed its city: the app does not guess. */
    static double[] server(String target){return target!=null&&(target.equals("nl")||ControlFriendsCatalog.explicit(target))?AMSTERDAM:null;}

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

    /** Shores of the whole Earth from coast.bin, each closed. Long steps are divided, so that they follow the ball. */
    static float[][] shores(byte[] data){
        List<float[]> rings=new ArrayList<>();int[] next={0};
        while(next[0]<data.length){
            double[][] points=new double[number(data,next)][];int x=0,y=0;
            for(int i=0;i<points.length;i++){x+=step(data,next);y+=step(data,next);points[i]=new double[]{x/(double)QUANTUM,y/(double)QUANTUM};}
            float[] ring=new float[points.length*6];int size=0;
            for(int i=0;i<points.length;i++){
                double[] from=points[i],to=points[(i+1)%points.length];
                double lon=((to[0]-from[0])%360+540)%360-180,lat=to[1]-from[1];int parts=Math.max(1,(int)Math.ceil(Math.max(Math.abs(lon),Math.abs(lat))/3));
                if(size+parts*3>ring.length)ring=Arrays.copyOf(ring,Math.max(ring.length*2,size+parts*3));
                for(int k=0;k<parts;k++)for(double v:at(from[0]+lon*k/parts,from[1]+lat*k/parts))ring[size++]=(float)v;
            }
            rings.add(Arrays.copyOf(ring,size));
        }
        return rings.toArray(new float[0][]);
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

    /**
     * The near view of the main screen: about a sixteenth of the globe. A camera stands to the south of the place and looks at it from the side,
     * so that the horizon is just seen at the top. It is chosen for the server and the phone together; north stays at the top.
     */
    static final class Near {
        /** Height of the window to its width, then the angle of the camera, its turn and the usual scale. */
        private static final double[][] CAMERAS={{.35,53,4,2.13},{.5,48,2,2.16},{.64,36,-5,2.24},{Double.MAX_VALUE,28,-10,2.36}};
        private static final double FAR=2,CLOSEST=2.5,FARTHEST=.45,WIDEST=80;
        /** False when the phone is too far to be seen together with the server: then only the line goes to its side. */
        final boolean both;
        /** The side of the server where the phone is: 1 right, -1 left. */
        final int side;
        final double[] eye;
        private final double[] look,high,east,centre;private final double scale,left,top,edge;

        /**
         * @param arc the line from the phone to the server, or null without a phone
         * @param room free space around the marks in the units of the window: above and below the server, above and below the phone
         */
        Near(double width,double height,double[] server,double[] phone,float[] arc,double[] room){
            double tall=height/width;int row=0;while(tall>=CAMERAS[row][0])row++;
            double[] camera=CAMERAS[row],city=server==null?AMSTERDAM:server;double usual=camera[3]*width,size=0,x=0,y=0;
            side=phone!=null&&((longitude(phone)-longitude(city))%360+540)%360<180?-1:1;
            double[][] pose=null;boolean fits=phone!=null&&angle(city,phone)<=WIDEST;
            if(fits){
                double[] middle=mix(city,phone,1,1);double length=Math.sqrt(dot(middle,middle));
                pose=stand(mix(middle,middle,1/length,0),camera[1],camera[2]*side);
                double[] a=flat(pose,phone),b=flat(pose,city);double dx=Math.abs(a[0]-b[0]),dy=a[1]-b[1],peak=0;
                for(int i=0;i<arc.length;i+=3)peak=Math.max(peak,b[1]-flat(pose,new double[]{arc[i],arc[i+1],arc[i+2]})[1]);
                size=Math.min(CLOSEST*usual,.75*width/Math.max(dx,1e-9));double up=0,down=0;
                for(;size>=FARTHEST*usual;size*=.98){
                    up=Math.max(Math.max(room[0],room[2]-dy*size),peak*size+room[2]/2);down=Math.max(room[1],dy*size+room[3]);if(up+down<=height)break;
                }
                fits=size>=FARTHEST*usual&&a[2]>.02&&b[2]>.02;
                // The pair stands as in the approved picture; when it takes less than the usual width, it moves towards the middle.
                double from=.145*width+(.75*width-dx*size)*.3;
                x=(side>0?from:width-from)-size*b[0];y=(height-up-down)/2+up-size*b[1];
            }
            if(!fits){
                pose=stand(at(18,50),Math.min(camera[1],34),camera[2]);size=usual*1.3;double[] b=flat(pose,city);
                x=(side>0?.38:.62)*width-size*b[0];y=.52*height-size*b[1];
            }
            both=fits;eye=pose[0];look=pose[1];high=pose[2];east=pose[3];scale=size;left=x;top=y;
            double length=Math.sqrt(dot(eye,eye));centre=mix(eye,eye,1/length,0);edge=Math.sqrt(1-1/(length*length));
        }
        /** Eye, direction of the look, up and right for a camera that looks at a place from the south. */
        private static double[][] stand(double[] up,double angle,double turn){
            double flat=Math.hypot(up[0],up[2]),s=Math.sin(angle*D),c=Math.cos(angle*D),st=Math.sin(turn*D),ct=Math.cos(turn*D);
            double[] right={up[2]/flat,0,-up[0]/flat},north={-up[1]*up[0]/flat,flat,-up[1]*up[2]/flat};
            double[] n=mix(north,right,ct,st),e=mix(right,north,ct,-st);
            return new double[][]{mix(up,n,1+FAR*c,-FAR*s),mix(up,n,-c,s),mix(n,up,c,s),e};
        }
        private static double[] mix(double[] a,double[] b,double m,double n){return new double[]{a[0]*m+b[0]*n,a[1]*m+b[1]*n,a[2]*m+b[2]*n};}
        private static double[] flat(double[][] pose,double[] p){
            double[] v=mix(p,pose[0],1,-1);double z=dot(v,pose[1]);
            return new double[]{dot(v,pose[3])/z,-dot(v,pose[2])/z,dot(p,pose[0])-1};
        }
        /** Right and down in the window, then a number above zero when the point is on the side that is seen. */
        void place(double x,double y,double z,float[] out){
            double vx=x-eye[0],vy=y-eye[1],vz=z-eye[2],depth=vx*look[0]+vy*look[1]+vz*look[2];
            out[0]=(float)(left+scale*(vx*east[0]+vy*east[1]+vz*east[2])/depth);
            out[1]=(float)(top-scale*(vx*high[0]+vy*high[1]+vz*high[2])/depth);
            out[2]=(float)(x*eye[0]+y*eye[1]+z*eye[2]-1);
        }
        void place(double[] p,float[] out){place(p[0],p[1],p[2],out);}
        boolean front(float x,float y,float z){return x*eye[0]+y*eye[1]+z*eye[2]>1;}
        /** A point behind the horizon moves to the horizon, so that the land is closed there. */
        void rim(float x,float y,float z,float[] out){
            if(front(x,y,z)){place(x,y,z,out);return;}
            double along=x*centre[0]+y*centre[1]+z*centre[2],a=x-along*centre[0],b=y-along*centre[1],c=z-along*centre[2],length=Math.sqrt(a*a+b*b+c*c),in=Math.sqrt(1-edge*edge);
            if(length<1e-9){a=east[0];b=east[1];c=east[2];length=1;}
            place(centre[0]*in+a/length*edge,centre[1]*in+b/length*edge,centre[2]*in+c/length*edge,out);out[2]=-1;
        }
        /** The horizon: the edge of the side that is seen. */
        float[] horizon(int parts){
            double[] across={centre[1]*east[2]-centre[2]*east[1],centre[2]*east[0]-centre[0]*east[2],centre[0]*east[1]-centre[1]*east[0]};
            double in=Math.sqrt(1-edge*edge);float[] line=new float[parts*2],point=new float[3];
            for(int i=0;i<parts;i++){
                double c=Math.cos(2*Math.PI*i/parts)*edge,s=Math.sin(2*Math.PI*i/parts)*edge;
                place(centre[0]*in+east[0]*c+across[0]*s,centre[1]*in+east[1]*c+across[1]*s,centre[2]*in+east[2]*c+across[2]*s,point);line[i*2]=point[0];line[i*2+1]=point[1];
            }
            return line;
        }
    }
}
