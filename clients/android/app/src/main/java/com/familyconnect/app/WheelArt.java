package com.familyconnect.app;

import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.RadialGradient;
import android.graphics.RectF;
import android.graphics.Shader;
import android.graphics.Typeface;

/** Draws the round button: thin rings, ticks, 64 sections with the load of the server on them, and the sign with the words. Sizes are in dp. */
final class WheelArt {
    /** Signs above the words. */
    enum Sign{OPEN,CLOSED,CROSS,NO_NETWORK}
    /** How bright the parts are that follow the state: the sections, the marks, the load, its halo, the runner and the glow. */
    static final int LIGHTS=6;
    static float[] lights(HomeState look){
        boolean on=look.on(),busy=look.busy();
        return new float[]{on?.275f:busy?.157f:.235f,on||busy?.941f:.392f,busy?.5f:.85f,on?.09f:0,busy?1:0,look==HomeState.OFFLINE?0:1};
    }
    private final Paint line=new Paint(Paint.ANTI_ALIAS_FLAG),fill=new Paint(Paint.ANTI_ALIAS_FLAG),words=new Paint(Paint.ANTI_ALIAS_FLAG);
    private final RectF box=new RectF();
    private final Path ring=new Path(),runner=new Path(),load=new Path(),sign=new Path();
    private final boolean simple;
    private float r;private boolean large;private int loaded;
    private float[] ticks,marks,crossing;
    private Shader glow;private int glowInk;

    WheelArt(boolean simple,Typeface letters){this.simple=simple;words.setTypeface(letters);words.setTextAlign(Paint.Align.CENTER);line.setStyle(Paint.Style.STROKE);}
    private static float[] rays(int count,float from,float to){
        float[] rays=new float[count*4];
        for(int index=0;index<count;index++){float x=Wheel.cos(index*360f/count),y=Wheel.sin(index*360f/count);rays[index*4]=x*from;rays[index*4+1]=y*from;rays[index*4+2]=x*to;rays[index*4+3]=y*to;}
        return rays;
    }
    /** Sections clockwise from the top. */
    private void sections(Path path,int count){box.set(-r,-r,r,r);path.rewind();for(int index=0;index<count;index++)path.addArc(box,-90+index*Wheel.STEP,Wheel.WIDE);}
    void size(float radius,boolean large){
        this.large=large;if(r==radius)return;
        r=radius;glow=null;loaded=0;load.rewind();sections(ring,Wheel.SECTIONS);sections(runner,Wheel.RUNNER);
        // Every fifth tick is longer: it takes the place of a short one.
        float[] all=rays(120,.78f*r,.825f*r);ticks=new float[96*4];for(int index=0,next=0;index<120;index++)if(index%5!=0){System.arraycopy(all,index*4,ticks,next,4);next+=4;}
        marks=rays(24,.78f*r,.86f*r);
        crossing=new float[32];System.arraycopy(rays(4,1.02f*r,Wheel.REACH*r),0,crossing,0,16);System.arraycopy(rays(4,.64f*r,.76f*r),0,crossing,16,16);
    }
    private static int alpha(int color,float alpha){return color&0xffffff|Math.round(255*alpha)<<24;}
    private Paint pen(int color,float alpha,float width){line.setColor(alpha(color,alpha));line.setStrokeWidth(width);line.setStrokeCap(Paint.Cap.BUTT);line.setStrokeJoin(Paint.Join.MITER);return line;}
    private void circle(Canvas canvas,float radius,int ink,float alpha,float width){canvas.drawCircle(0,0,radius*r,pen(ink,alpha,width));}
    private void lit(Canvas canvas,Path path,int ink,float alpha,float halo){
        if(halo>0)canvas.drawPath(path,pen(ink,halo,.15f*r));
        canvas.drawPath(path,pen(ink,alpha,.105f*r));
    }

    /** ink: colour of the state; light: see {@link #lights}; lit: how many sections the load takes; pressed: a finger is on the button or it has the focus. */
    void draw(Canvas canvas,WheelMotion motion,int ink,float[] light,int lit,int loadInk,boolean pressed){
        if(light[5]>0){
            if(glow==null||glowInk!=ink){glowInk=ink;glow=new RadialGradient(0,0,1.23f*r,alpha(ink,.188f),alpha(ink,0),Shader.TileMode.CLAMP);}
            fill.setStyle(Paint.Style.FILL);fill.setColor(0xff000000);fill.setShader(glow);fill.setAlpha(Math.round(255*light[5]*(pressed?1:.383f)));canvas.drawCircle(0,0,1.23f*r,fill);fill.setShader(null);
        }
        circle(canvas,1.18f,ink,.333f,.6f);circle(canvas,1.08f,ink,.431f,.5f);circle(canvas,.72f,ink,.667f,.65f);circle(canvas,.67f,ink,.216f,.4f);
        canvas.drawLines(ticks,pen(ink,.333f,.6f));canvas.drawLines(marks,pen(ink,.686f,.6f));canvas.drawLines(crossing,pen(ink,.627f,.6f));
        lit(canvas,ring,ink,light[0],0);
        if(lit>0){if(loaded!=lit){loaded=lit;sections(load,lit);}lit(canvas,load,loadInk,light[2],light[3]);}
        if(light[4]>0){canvas.save();canvas.rotate(Wheel.REST+motion.runner());lit(canvas,runner,ink,.902f*light[4],.078f*light[4]);canvas.restore();}
        box.set(-1.18f*r,-1.18f*r,1.18f*r,1.18f*r);pen(ink,light[1],2);for(int angle:new int[]{14,133,252})canvas.drawArc(box,angle+motion.marks(),1.8f,false,line);
        box.set(-.72f*r,-.72f*r,.72f*r,.72f*r);canvas.drawArc(box,-90+motion.arc(),94,false,pen(ink,.627f,.85f));
        if(pressed)circle(canvas,1.11f,ink,.941f,1.4f);
    }
    /** The sign and one or two lines of words. phrase: both lines are one action. */
    void words(Canvas canvas,Sign kind,String first,String second,boolean phrase,int ink){
        Wheel at=new Wheel(r,simple,large,phrase);sign(canvas,at,kind,ink);
        word(canvas,at,first,at.first,at.firstLine,ink);word(canvas,at,second,at.second,at.secondLine,ink);
    }
    private void sign(Canvas canvas,Wheel at,Sign kind,int ink){
        float w=at.half,y=at.top;sign.rewind();
        if(kind==Sign.OPEN||kind==Sign.CLOSED){
            float leg=.63f*w,middle=y-.475f*w,high=.675f*w;pen(ink,1,Math.max(1,.026f*r));
            sign.moveTo(-leg,kind==Sign.OPEN?y-.25f*w:y+.08f*w);sign.lineTo(-leg,middle);sign.arcTo(-leg,middle-high,leg,middle+high,180,180,false);sign.lineTo(leg,y+.08f*w);canvas.drawPath(sign,line);
            fill.setStyle(Paint.Style.FILL);fill.setColor(ink);canvas.drawRoundRect(-w,y,w,y+1.15f*w,.025f*r,.025f*r,fill);
            fill.setColor(TerminalUi.BACKGROUND);canvas.drawCircle(0,y+.43f*w,.033f*r,fill);canvas.drawRect(-.016f*r,y+.43f*w,.016f*r,y+.84f*w,fill);return;
        }
        pen(ink,1,Math.max(1.4f,.03f*r));line.setStrokeCap(Paint.Cap.ROUND);line.setStrokeJoin(Paint.Join.ROUND);
        if(kind==Sign.CROSS){float arm=7.5f*w/8.4f;canvas.drawLine(-arm,y-arm,arm,y+arm,line);canvas.drawLine(arm,y-arm,-arm,y+arm,line);return;}
        // Two waves of Wi-Fi and its point, crossed out.
        float k=w/11.5f,from=y-.02f*r;
        wave(18*k,12.5f*k,from-2.5f*k);wave(10.5f*k,7*k,from+3*k);
        sign.moveTo(-.5f*k,from+8.5f*k);sign.lineTo(.5f*k,from+8.5f*k);sign.moveTo(-12*k,from-10.5f*k);sign.lineTo(12*k,from+11*k);canvas.drawPath(sign,line);
    }
    /** The upper arc of a circle between two points at the same height. */
    private void wave(float radius,float half,float y){
        float down=(float)Math.sqrt(radius*radius-half*half),turn=(float)Math.toDegrees(Math.asin(half/radius));
        sign.addArc(-radius,y+down-radius,radius,y+down+radius,-90-turn,2*turn);
    }
    private void word(Canvas canvas,Wheel at,String text,float size,float y,int ink){
        if(text.isEmpty()||size<=0)return;
        words.setTextSize(size);float fit=at.fit(size,y,words.measureText(text));if(fit!=size)words.setTextSize(fit);
        words.setColor(ink);canvas.drawText(text,0,y,words);
    }
}
