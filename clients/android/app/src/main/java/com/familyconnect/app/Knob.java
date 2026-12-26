package com.familyconnect.app;

import android.animation.ValueAnimator;
import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.view.View;

/** The switch at the end of a row: a ring while it is off, a bar while it is on. It slides once when it changes and then stands still. */
final class Knob extends View {
    private final Paint paint=new Paint(Paint.ANTI_ALIAS_FLAG);
    private final int edge,rest;private final float wide;
    private boolean on;private float place;private ValueAnimator slide;
    /** choice: «off» means something of its own, as «directly» for an application, and has the colour of a choice. */
    Knob(Context context,boolean choice){this(context,choice,46);}
    /** wide: in dp, the height follows it. */
    Knob(Context context,boolean choice,float wide){
        super(context);this.wide=wide;edge=choice?TerminalUi.AMBER:TerminalUi.FRAME;rest=choice?TerminalUi.AMBER:TerminalUi.FAINT;setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);
    }
    boolean on(){return on;}
    void set(boolean next){
        if(on==next)return;
        on=next;if(slide!=null)slide.cancel();float target=on?1:0;
        if(!isAttachedToWindow()||!isShown()||!TerminalUi.moves(getContext())){place=target;invalidate();return;}
        slide=ValueAnimator.ofFloat(place,target);slide.setDuration(250);slide.addUpdateListener(animator->{place=(float)animator.getAnimatedValue();invalidate();});slide.start();
    }
    /** The same without the slide: the switch belongs to another row now. */
    void put(boolean next){if(slide!=null){slide.cancel();slide=null;}on=next;place=on?1:0;invalidate();}
    @Override protected void onDetachedFromWindow(){if(slide!=null){slide.cancel();slide=null;}place=on?1:0;super.onDetachedFromWindow();}
    @Override protected void onMeasure(int width,int height){setMeasuredDimension(TerminalUi.dp(getContext(),wide),TerminalUi.dp(getContext(),wide*24/46));}
    @Override protected void onDraw(Canvas canvas){
        float d=getResources().getDisplayMetrics().density*wide/46,line=TerminalUi.stroke(getContext(),1),y=getHeight()/2f,x=y+(getWidth()-2*y)*place;
        paint.setStyle(Paint.Style.STROKE);paint.setStrokeWidth(line);paint.setColor(on?TerminalUi.MINT:edge);canvas.drawRoundRect(line/2,line/2,getWidth()-line/2,getHeight()-line/2,y,y,paint);
        paint.setStyle(Paint.Style.FILL);paint.setColor(on?TerminalUi.MINT:rest);canvas.drawCircle(x,y,7.5f*d,paint);
        paint.setStyle(Paint.Style.STROKE);paint.setColor(TerminalUi.BACKGROUND);if(on)canvas.drawLine(x,y-3*d,x,y+3*d,paint);else canvas.drawCircle(x,y,2.5f*d,paint);
    }
}
