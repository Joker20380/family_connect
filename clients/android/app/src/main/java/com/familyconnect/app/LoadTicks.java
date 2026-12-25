package com.familyconnect.app;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.widget.ProgressBar;

/** The load of the server as a scale of 44 thin marks. */
final class LoadTicks extends ProgressBar {
    private static final int MARKS=44;
    private final Paint paint=new Paint();private int ink=TerminalUi.MINT;
    LoadTicks(Context context){super(context,null,android.R.attr.progressBarStyleHorizontal);setMax(1000);setProgressDrawable(null);}
    void ink(int colour){if(ink!=colour){ink=colour;invalidate();}}
    @Override protected void onDraw(Canvas canvas){TerminalUi.ticks(canvas,paint,getWidth(),getHeight(),MARKS,(int)Math.ceil(MARKS*getProgress()/(double)getMax()),ink);}
}
