package com.familyconnect.app;

/**
 * Sizes of the round button in dp, measured from its middle. Only the wheel grows with the screen: its sections, ticks and
 * rings stay as thin as they are. Everything here is plain arithmetic, the drawing is in {@link WheelArt}.
 */
final class Wheel {
    /** The wheel leaves this part of the place free, so that the texts around it have air. */
    static final float SHARE=.837f;
    /** Turn of the whole clockwork: the balance stands at the lower left. */
    static final float CLOCKWORK=94;
    private static final float DEGREE=(float)(Math.PI/180);
    /** Radius of the sections, of the four thin rings and of the middle circle with the words. */
    final float sections,outer,inner,scale,edge,middle;
    /** How many sections there are, and the turn from one to the next. */
    final int count;final float step;
    /** Size of one unit of the gears and the distance of their axes from the middle of the wheel. */
    final float unit,axes;
    /** Places of the gears: angles in degrees around the middle of the wheel. */
    final float side,far,escape,balance;
    /** The pallet fork stands between the escape wheel and the balance, in units of the gears, and looks at the balance. */
    final float forkX,forkY,forkTurn;

    /** place: side of the square the button gets; simple: the view with one button; large: the phone shows text at 150 % or more. */
    Wheel(float place,boolean simple,boolean large){
        sections=SHARE*Math.max(20,place/2-15);
        outer=sections+SHARE*10.8f;inner=sections+SHARE*4.8f;scale=sections-SHARE*16.8f;edge=sections-SHARE*19.8f;
        count=Math.max(2,Math.round(2*(float)Math.PI*sections/SHARE/5.95f/24))*24;step=360f/count;
        // The gears of the full view stay visible in full around the words; in the simple view the words cover a part of them.
        float free=simple?edge*.5f:large?Math.min(74,edge*.75f):Math.max(Math.min(52,edge*.7f),Math.min(66,edge*.5f));
        middle=simple?Math.max(edge*(large?.92f:.83f),Math.min(edge-5.5f,64)):free;
        unit=Math.max(0,(edge-free-4.3f)/168);axes=free+.4f+63*unit;
        float radius=unit>0?axes/unit:1;
        float toFar=turn(120,radius),toSide=turn(153.5f,radius),toBalance=turn(162,radius);
        escape=-3.65f+(toFar+toSide-toBalance)/2;far=escape-toFar;side=far-toSide;balance=escape+toBalance;
        float ex=radius*cos(escape),ey=radius*sin(escape),lean=(float)Math.atan2(radius*sin(balance)-ey,radius*cos(balance)-ex)/DEGREE,hook=lean-125.4f;
        forkX=ex-42.9f*cos(hook)-60.3f*sin(hook);forkY=ey-42.9f*sin(hook)+60.3f*cos(hook);forkTurn=lean;
    }
    /** The angle between two axes on one circle that stand this far apart. */
    private static float turn(float apart,float radius){return 2*(float)Math.asin(Math.min(1,apart/2/radius))/DEGREE;}
    static float cos(float degrees){return (float)Math.cos(degrees*DEGREE);}
    static float sin(float degrees){return (float)Math.sin(degrees*DEGREE);}
    /** Radius of the ring that turns with the gears around the words, in units of the gears. */
    float ring(){return unit>0?axes/unit-21:0;}
    /** The widest line of words that stays inside the middle circle at this height. */
    float chord(float y){return middle<=Math.abs(y)?0:2*(float)Math.sqrt(middle*middle-y*y);}
}
