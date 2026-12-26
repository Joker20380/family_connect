package com.familyconnect.app;

/** Sizes of the main screen in dp. The frames with words keep their height; the wheel and the map share what is left. */
final class HomeSizes {
    /** Free space between the top frame and the wheel: the load and the switch of the modes stand there. */
    static final int AIR=24;
    /** Below this room for the wheel and the map the screen scrolls. */
    static final int LOW=318;
    /** The least height of the map. */
    static final int LEAST=98;
    /** Side of the square of the wheel, the free space above it and below it, and the height of the map. */
    final int wheel,above,below,map;
    /** The radius of the ring of sections. */
    final float radius;
    /** The whole screen is higher than the window, so it scrolls. */
    final boolean scroll;
    private HomeSizes(int wheel,float radius,int above,int below,int map,boolean scroll){this.wheel=wheel;this.radius=radius;this.above=above;this.below=below;this.map=map;this.scroll=scroll;}
    private static int between(int least,int value,int most){return Math.max(least,Math.min(most,value));}
    /** The map shows the whole world without empty edges. */
    static int world(int width){return (int)Math.ceil(WorldMap.height(width-2*RouteMapView.INSET))+2*RouteMapView.INSET;}

    /**
     * width: of the page; room: what the words leave in the window for the wheel, the map and {@link #AIR}; more: how much higher the words are now than
     * usual, for example with a message; large: the phone shows very large text.
     */
    static HomeSizes full(int width,int room,int more,boolean large){
        int most=Math.min(width-20,376),world=world(width);room-=AIR;
        if(large)return new HomeSizes(most,Wheel.fitting(most),6,0,world,true);
        // On a low screen the wheel is seen in full together with the readings, and the map lies one movement below.
        if(room<LOW){int wheel=Math.min(most,Math.max(236,room-6));return new HomeSizes(wheel,Wheel.fitting(wheel),6,0,world,true);}
        int size=Math.min(most,Math.max(236,room-5-Math.max(LEAST,Math.round((room-5)*.25f)))),map=Math.min(world,Math.max(LEAST,room-236)),wheel=Math.min(size,room-map),air=room-map-wheel;
        // The wheel keeps its size when the state changes: longer words take the free space first, then a part of the map.
        int taken=Math.min(air,more),cut=between(0,more-taken,map-LEAST);
        return new HomeSizes(wheel,Math.min(Wheel.fitting(size),(wheel-10)/2/Wheel.REACH),AIR+(air-taken)/2,air-taken-(air-taken)/2,map-cut,more>taken+cut);
    }
    /** A phone on its side: the wheel stands at the left when the words still have enough room beside it, otherwise 0. */
    static int beside(int width,int height){int wheel=Math.min(height-12,376);return width>height&&wheel>=160&&width-wheel>=300?wheel:0;}
    /** The mode with one button. words: the usual height of everything but the wheel; longer words are reached by a movement of the finger. */
    static int simple(int width,int height,int words,boolean large){return large?Math.min(width-16,376):between(200,Math.min(width-16,height-words),380);}
}
