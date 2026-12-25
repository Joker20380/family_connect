package com.familyconnect.app;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.widget.ProgressBar;

/** A scale of thin marks: the load of the server, the time that is left or the part of a file that has come. */
final class LoadTicks extends ProgressBar {
    private final Paint paint=new Paint();private final int marks;private int ink=TerminalUi.MINT;
    LoadTicks(Context context){this(context,44);}
    LoadTicks(Context context,int marks){super(context,null,android.R.attr.progressBarStyleHorizontal);this.marks=marks;setMax(1000);setProgressDrawable(null);}
    void ink(int colour){if(ink!=colour){ink=colour;invalidate();}}
    @Override protected void onDraw(Canvas canvas){TerminalUi.ticks(canvas,paint,getWidth(),getHeight(),marks,(int)Math.ceil(marks*getProgress()/(double)getMax()),ink);}
}
