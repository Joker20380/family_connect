package com.familyconnect.app;

import android.graphics.Canvas;
import android.graphics.ColorFilter;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.PixelFormat;
import android.graphics.drawable.Drawable;
import android.widget.TextView;

/** The sign before a word about a state: its shape says the same as its colour. */
final class Sign extends Drawable {
    /** SQUARE: nothing happens. DIAMOND: something goes on or needs attention. LAMP: all is well. CROSS: something is wrong. */
    enum Shape { SQUARE, DIAMOND, LAMP, CROSS }
    private final Paint paint=new Paint(Paint.ANTI_ALIAS_FLAG);private final Shape shape;private final float d;private final Path path=new Path();
    private Sign(Shape shape,int ink,float density){this.shape=shape;d=density;paint.setColor(ink);}
    /** The words get the same colour as the sign. */
    static void before(TextView words,Shape shape,int ink){
        words.setTextColor(ink);Sign sign=new Sign(shape,ink,words.getResources().getDisplayMetrics().density);sign.setBounds(0,0,sign.getIntrinsicWidth(),sign.getIntrinsicHeight());
        words.setCompoundDrawablePadding(TerminalUi.dp(words.getContext(),7));words.setCompoundDrawablesRelative(sign,null,null,null);
    }
    @Override public int getIntrinsicWidth(){return Math.round(9*d);}
    @Override public int getIntrinsicHeight(){return Math.round(9*d);}
    @Override public void draw(Canvas canvas){
        float x=getBounds().exactCenterX(),y=getBounds().exactCenterY(),r=3.5f*d;boolean line=shape==Shape.SQUARE||shape==Shape.CROSS;
        paint.setStyle(line?Paint.Style.STROKE:Paint.Style.FILL);paint.setStrokeWidth(shape==Shape.CROSS?1.7f*d:Math.max(1,d));
        switch(shape){
            case SQUARE:canvas.drawRect(x-r+d/2,y-r+d/2,x+r-d/2,y+r-d/2,paint);break;
            case LAMP:canvas.drawCircle(x,y,r,paint);break;
            case DIAMOND:path.rewind();float half=r*1.41f;path.moveTo(x,y-half);path.lineTo(x+half,y);path.lineTo(x,y+half);path.lineTo(x-half,y);path.close();canvas.drawPath(path,paint);break;
            default:float arm=3.7f*d;canvas.drawLine(x-arm,y-arm,x+arm,y+arm,paint);canvas.drawLine(x+arm,y-arm,x-arm,y+arm,paint);
        }
    }
    @Override public void setAlpha(int alpha){paint.setAlpha(alpha);}
    @Override public void setColorFilter(ColorFilter filter){paint.setColorFilter(filter);}
    @SuppressWarnings("deprecation") @Override public int getOpacity(){return PixelFormat.TRANSLUCENT;}
}
