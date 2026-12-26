package com.familyconnect.app;

import java.util.Arrays;

/** The flat map of the main screen, without Android: the whole world from 85 degrees north to 60 south, its land in small dots. */
final class WorldMap {
    static final double NORTH=85,SOUTH=-60;
    /** The rows of dots stand closer than the dots in a row, and every second one is moved by half a step. */
    static final double ROW=Math.sqrt(3)/2;
    private WorldMap(){}

    /** The height that the world needs at this width. */
    static double height(double width){return width*(NORTH-SOUTH)/360;}
    static float x(double lon,float width){return (float)((lon+180)/360*width);}
    static float y(double lat,float height){return (float)((NORTH-lat)/(NORTH-SOUTH)*height);}

    /** Dots of the land on a map of this size: x and y of the first one, of the second one and so on. rings: see {@link Globe#outline}. */
    static float[] dots(double[][] rings,float width,float height,float step){
        double row=step*ROW,turn=width/step;int rows=(int)Math.ceil(height/row),size=0;
        double[][] cuts=new double[rows][8];int[] found=new int[rows];
        for(double[] ring:rings)for(int i=0,before=ring.length-2;i<ring.length;before=i,i+=2){
            double from=y(ring[before+1],height)/row,to=y(ring[i+1],height)/row;
            // This piece of the shore crosses the rows between its two ends.
            for(int at=(int)Math.max(0,Math.ceil(Math.min(from,to)));at<rows&&at<Math.max(from,to);at++){
                double x=(ring[before]+(at-from)/(to-from)*(ring[i]-ring[before])+180)/360*turn-shift(at);
                // What goes on past one edge of the map comes in at the other.
                if(found[at]+2>cuts[at].length)cuts[at]=Arrays.copyOf(cuts[at],cuts[at].length*2);
                cuts[at][found[at]++]=x;cuts[at][found[at]++]=x+turn;
            }
        }
        float[] dots=new float[1024];
        for(int at=0;at<rows;at++){
            Arrays.sort(cuts[at],0,found[at]);int last=(int)Math.ceil(turn-shift(at))-1;
            for(int k=0;k+1<found[at];k+=2)for(int dot=(int)Math.max(0,Math.ceil(cuts[at][k]));dot<=Math.min(last,Math.floor(cuts[at][k+1]));dot++){
                if(size==dots.length)dots=Arrays.copyOf(dots,size*2);
                dots[size++]=(float)((dot+shift(at))*step);dots[size++]=(float)(at*row);
            }
        }
        return Arrays.copyOf(dots,size);
    }
    private static double shift(int row){return (row&1)/2.0;}
}
