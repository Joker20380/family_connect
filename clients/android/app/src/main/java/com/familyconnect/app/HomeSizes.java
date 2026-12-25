package com.familyconnect.app;

/** Sizes of the main screen in dp. The frames with words keep their height; the wheel and the map share what is left. */
final class HomeSizes {
    /** Side of the square of the wheel and height of the map. */
    final int wheel,map;
    /** The whole screen is higher than the window, so it scrolls. */
    final boolean scroll;
    private HomeSizes(int wheel,int map,boolean scroll){this.wheel=wheel;this.map=map;this.scroll=scroll;}
    private static int between(int least,int value,int most){return Math.max(least,Math.min(most,value));}

    /** width and height of the window, words: height of everything else, large: the phone shows very large text. */
    static HomeSizes full(int width,int height,int words,boolean large){
        int most=Math.min(width-20,376),room=height-words;
        if(large)return new HomeSizes(most,220,true);
        // On a low screen the wheel is seen in full together with the readings, and the map lies one movement below.
        if(room<340)return new HomeSizes(Math.min(most,between(236,room-1,most)),160,true);
        int wheel=Math.min(most,Math.max(236,room-Math.max(98,Math.round(room*.25f))));
        return new HomeSizes(wheel,room-wheel,false);
    }
    /** A phone on its side: the wheel stands at the left when the words still have enough room beside it, otherwise 0. */
    static int beside(int width,int height){int wheel=Math.min(height-12,376);return width>height&&wheel>=160&&width-wheel>=300?wheel:0;}
    /** The view with one button. words: the usual height of everything but the wheel; longer words are reached by a movement of the finger. */
    static int simple(int width,int height,int words,boolean large){return Math.min(Math.min(width-16,380),Math.max(large?200:180,height-words));}
}
