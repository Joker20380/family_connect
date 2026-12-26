package com.familyconnect.app;

/**
 * Sizes of the round button in dp, measured from its middle. Everything follows from one radius, that of the ring of sections;
 * the lines stay thin whatever the size is. Plain arithmetic only, the drawing is in {@link WheelArt}.
 */
final class Wheel {
    /** Parts of the ring and the turn from one to the next in degrees; the rest of the turn is the gap between two of them. */
    static final int SECTIONS=64;
    static final float STEP=360f/SECTIONS,WIDE=4.3f;
    /** The runner of a connection: how many sections it lights and where it stands before the first tap, clockwise from the top. */
    static final int RUNNER=19;static final float REST=202.5f;
    /** How far the outermost lines reach, in radii. */
    static final float REACH=1.25f;
    private static final float DEGREE=(float)(Math.PI/180);

    final float radius;
    /** The sign stands above the words: half of its width and the top of the body of the lock. */
    final float half,top;
    /** Size and line of the first and of the second word. */
    final float first,firstLine,second,secondLine;

    /**
     * simple: the simple mode, with one word; large: the phone shows text at 150 % or more; phrase: both words are one action, so they are of one size.
     */
    Wheel(float radius,boolean simple,boolean large,boolean phrase){
        this.radius=radius;boolean high=phrase&&(simple||large);
        half=radius*(simple&&!phrase?.23f:.19f);top=radius*(high?-.36f:large&&!simple?-.35f:-.30f);
        if(phrase){first=second=radius*(high?.2f:.15f);firstLine=radius*(high?.1f:.15f);secondLine=radius*.34f;}
        else if(simple){first=radius*1.18f/6;firstLine=radius*.245f;second=secondLine=0;}
        else if(large){first=radius*.27f;firstLine=radius*.13f;second=radius*1.1f/6;secondLine=radius*.37f;}
        else{first=radius*.29f;firstLine=radius*.2f;second=Math.max(.13f*radius,Math.min(14,radius*1.06f/6));secondLine=radius*.405f;}
    }
    /** The radius for a square of this side when nothing else is asked for. */
    static float fitting(float side){return Math.max(8,side*.3348f);}
    static float cos(float degrees){return (float)Math.cos(degrees*DEGREE);}
    static float sin(float degrees){return (float)Math.sin(degrees*DEGREE);}
    /** The innermost ring: the words stay inside it. */
    float inner(){return .67f*radius;}
    /** The widest line of words that stays inside the innermost ring at this height. */
    float chord(float y){float edge=inner();return edge<=Math.abs(y)?0:2*(float)Math.sqrt(edge*edge-y*y);}
    /** The size of a word that has its place between two heights: a long one gets smaller instead of being cut. */
    float fit(float size,float line,float width){
        float room=chord(Math.max(Math.abs(line),Math.abs(line-size*.7f)))-.05f*radius;
        return width>room&&room>0?size*room/width:size;
    }
}
