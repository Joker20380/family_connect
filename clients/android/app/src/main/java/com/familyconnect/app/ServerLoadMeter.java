package com.familyconnect.app;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.view.View;

/** The load of a server in a list: a short scale of thin marks. */
final class ServerLoadMeter extends View {
    static final int GREEN=TerminalUi.LOAD,ORANGE=TerminalUi.HOT;
    private static final int MARKS=20;
    private final Paint paint=new Paint();
    private final ServerLoadPresentation load;private final float wide;private final int beside;

    ServerLoadMeter(Context context){this(context,ServerLoadPresentation.from(null,"",0,false));}
    ServerLoadMeter(Context context,ServerLoadPresentation load){this(context,load,78,0);}
    /** wide: in dp. beside: what the rest of its line takes, in pixels. When both do not fit, the scale gives way to the name of the server: the figure says the same. */
    ServerLoadMeter(Context context,ServerLoadPresentation load,float wide,int beside){
        super(context);this.load=load;this.wide=wide;this.beside=beside;setTag("server_load_meter");
        setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);
    }
    static int color(ServerLoadPresentation load){return load.percent==null?TerminalUi.MUTED:load.warning()?ORANGE:GREEN;}
    @Override protected void onMeasure(int width,int height){
        int wanted=getPaddingLeft()+TerminalUi.dp(getContext(),wide);boolean room=beside==0||MeasureSpec.getMode(width)==MeasureSpec.UNSPECIFIED||MeasureSpec.getSize(width)>=wanted+beside;
        setMeasuredDimension(room?resolveSize(wanted,width):0,resolveSize(TerminalUi.dp(getContext(),7),height));
    }
    @Override protected void onDraw(Canvas canvas){
        canvas.translate(getPaddingLeft(),0);TerminalUi.ticks(canvas,paint,getWidth()-getPaddingLeft(),getHeight(),MARKS,load.filled(MARKS),color(load));
    }
}
