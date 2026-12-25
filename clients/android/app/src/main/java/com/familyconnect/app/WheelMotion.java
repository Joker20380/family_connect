package com.familyconnect.app;

/**
 * The clock of the round button. It starts from a tap only and stops by itself: three full swings of the balance after a tap,
 * not more than three rounds of the runner while the VPN connects. Then the wheel stands until the next tap.
 */
final class WheelMotion {
    /** Half a swing of the balance in seconds. The clock always stops at the end of one. */
    static final float SWING=.7f;
    static final int TAP=6,CONNECT=11,READY=3;
    /** Seconds of one round of the runner. */
    static final float ROUND=2.6f;
    private float time,start;
    private int stop;
    boolean moving(){return time<stop*SWING;}
    /** Seconds the wheel has moved since it was first touched. Pauses are not counted. */
    float time(){return time;}
    void tap(){if(!moving())start=time;stop=swings(time,TAP);}
    /** The tap has started a connection: the runner may make its three rounds, counted from the tap. */
    void connecting(){if(moving())stop=Math.max(stop,swings(start,CONNECT));}
    /** The connection is ready: the wheel comes to rest. */
    void ready(){if(moving())stop=swings(time,READY);}
    void end(){time=stop*SWING;}
    void advance(float seconds){time=Math.min(stop*SWING,time+Math.max(0,seconds));}
    private static int swings(float from,int more){return (int)Math.ceil(from/SWING-1e-3f)+more;}

    /** Turn of the large gears; the smaller one goes twice as fast the other way. */
    float gears(){return time*360/126;}
    float smallGear(){return -time*360/63;}
    /** The escape wheel moves by a tooth at a time, in the middle of each swing. */
    float escape(){return (float)Math.floor(time/SWING+.5f)*12;}
    /** Marks on the outer ring. */
    float marks(){return time*4;}
    /** The first lit section of the runner. */
    int runner(int count){return (int)(time/ROUND*count)%count;}
    /** From 0 to 1 and back, one way for each half a swing. */
    private float swing(){float phase=time/SWING;int half=(int)Math.floor(phase+1e-4f);float part=Math.max(0,phase-half);return half%2==0?part:1-part;}
    float balance(){return -120*(float)Math.cos(Math.PI*swing());}
    float spring(){return -(float)Math.cos(Math.PI*swing());}
    /** The fork waits at each side and jumps over in the middle of the swing. */
    float fork(){
        float part=swing();
        return 7*(part<=0?-1:part>=1?1:part<.5f?(float)Math.pow(2,20*part-10)-1:1-(float)Math.pow(2,10-20*part));
    }
}
