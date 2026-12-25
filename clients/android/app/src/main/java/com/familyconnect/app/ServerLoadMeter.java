package com.familyconnect.app;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.view.View;

/** The load of a server in a list: a short scale of thin marks. */
final class ServerLoadMeter extends View {
    static final int GREEN=TerminalUi.MINT,ORANGE=TerminalUi.AMBER;
    private static final int MARKS=20;
    private final Paint paint=new Paint();
    private final ServerLoadPresentation load;

    ServerLoadMeter(Context context){this(context,ServerLoadPresentation.from(null,"",0,false));}
    ServerLoadMeter(Context context,ServerLoadPresentation load){
        super(context);this.load=load;setTag("server_load_meter");
        setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);
    }
    static int color(ServerLoadPresentation load){return load.percent==null?TerminalUi.MUTED:load.warning()?ORANGE:GREEN;}
    @Override protected void onMeasure(int width,int height){
        setMeasuredDimension(resolveSize(TerminalUi.dp(getContext(),78),width),resolveSize(TerminalUi.dp(getContext(),7),height));
    }
    @Override protected void onDraw(Canvas canvas){
        TerminalUi.ticks(canvas,paint,getWidth(),getHeight(),MARKS,load.filled(MARKS),color(load));
    }
}
