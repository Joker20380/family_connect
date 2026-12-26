package com.familyconnect.app;

/**
 * The clock of the round button. It starts from a tap only and stops by itself: three rounds after a tap that connects,
 * and the end of the round that goes on after a tap that disconnects. Then the wheel stands until the next tap.
 */
final class WheelMotion {
    /** Seconds of one round of the marks and of the runner; the arc needs three of them. */
    static final float ROUND=9;
    static final int ROUNDS=3;
    private float time;
    private int stop;
    boolean moving(){return time<stop*ROUND;}
    /** Seconds the wheel has moved since it was first touched. Pauses are not counted. */
    float time(){return time;}
    /** Three rounds. When the wheel is already moving, the one that goes on is the first of them, so taps do not add up. */
    void start(){stop=(int)Math.floor(time/ROUND+1e-4f)+ROUNDS;}
    /** The marks go on to their places and stay there. At rest nothing begins. */
    void finish(){if(moving())stop=(int)Math.ceil(time/ROUND-1e-4f);}
    void end(){time=stop*ROUND;}
    void advance(float seconds){time=Math.min(stop*ROUND,time+Math.max(0,seconds));}

    /** Degrees the three marks have gone in this round. */
    float marks(){return time%ROUND/ROUND*360;}
    /** The runner goes from section to section and never stands between two of them. */
    float runner(){return (int)(time%ROUND/ROUND*Wheel.SECTIONS+1e-3f)*Wheel.STEP;}
    /** The arc turns the other way, three times slower. */
    float arc(){return -(time%(ROUNDS*ROUND))/(ROUNDS*ROUND)*360;}
}
