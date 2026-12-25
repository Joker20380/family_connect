package com.familyconnect.app;

import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.RadialGradient;
import android.graphics.RectF;
import android.graphics.Shader;
import android.graphics.Typeface;

/** Draws the round button: thin rings, sections, the clockwork behind a dark glass, and the sign with the words on it. Sizes are in dp. */
final class WheelArt {
    /** Signs above the words. */
    enum Sign{OPEN,CLOSED,CROSS,NO_NETWORK}
    private static final int GEAR_LINE=0xff43796b,GEAR_FILL=0xff0a211b,BRIDGE=0xff0d2720,GEM=0xff8d7044,SIMPLE_TICKS=0xff6fae9b,NIGHT=0xff0a1e18;
    private static final float HAIR=.6f,GEAR_HAIR=.55f,TICK=.56f;
    private final Paint line=new Paint(Paint.ANTI_ALIAS_FLAG),fill=new Paint(Paint.ANTI_ALIAS_FLAG),gear=new Paint(Paint.ANTI_ALIAS_FLAG),words=new Paint(Paint.ANTI_ALIAS_FLAG);
    private final RectF box=new RectF();
    private final Path main=ring(90,175.4f,1.24f,183.68f,.44f,5,162,26,4.5f),side=ring(64,98.72f,1.74f,105.35f,.619f,5,89.4f,18,3.4f),far=ring(60,86.54f,1.863f,92.77f,.664f,4,79,16,3);
    private final Path escape=escapeWheel(),rim=new Path(),spokes=new Path(),fork=new Path(),gems=new Path(),bridge=new Path(),spring=new Path(),sign=new Path(),lock=new Path();
    private final float[] screws=new float[48];
    private final boolean simple;
    private Wheel wheel;private float place;private boolean large;
    private float[] sections,ticks,marks,crossing;private int lit;
    private Shader glow,glass;private int glowInk;

    WheelArt(boolean simple,Typeface letters){
        this.simple=simple;words.setTypeface(letters);words.setTextAlign(Paint.Align.CENTER);
        line.setStyle(Paint.Style.STROKE);gear.setStyle(Paint.Style.STROKE);gear.setColor(GEAR_LINE);
        rim.setFillType(Path.FillType.EVEN_ODD);rim.addCircle(0,0,98,Path.Direction.CW);rim.addCircle(0,0,88,Path.Direction.CW);
        for(int index=0;index<12;index++){float x=Wheel.cos(15+index*30),y=Wheel.sin(15+index*30);screws[index*4]=x*98;screws[index*4+1]=y*98;screws[index*4+2]=x*104;screws[index*4+3]=y*104;}
        for(int x=-1;x<=1;x+=2)for(int y=-1;y<=1;y+=2){spokes.moveTo(89*x,3*y);spokes.cubicTo(50*x,3*y,30*x,9*y,12*x,9*y);}
        spokes.addCircle(0,0,15,Path.Direction.CW);
        fork.moveTo(0,-7);fork.cubicTo(-8,-22,-14,-30,-24,-35);fork.lineTo(-16,-40);fork.cubicTo(-5,-32,5,-20,7,-4);fork.lineTo(70,-2.5f);fork.lineTo(76,-8);fork.lineTo(81,-6);fork.lineTo(77,0);
        fork.lineTo(81,6);fork.lineTo(76,8);fork.lineTo(70,2.5f);fork.lineTo(7,4);fork.cubicTo(5,20,-5,32,-16,40);fork.lineTo(-24,35);fork.cubicTo(-14,30,-8,22,0,7);fork.close();
        for(int y=-1;y<=1;y+=2){gems.moveTo(-25,37*y);gems.lineTo(-20,41*y);gems.lineTo(-16,35*y);gems.lineTo(-21,31*y);gems.close();}
        gems.addCircle(0,0,3,Path.Direction.CW);
        bridge.moveTo(8,-20);bridge.cubicTo(40,-13,66,-19,104,-30);bridge.lineTo(108,30);bridge.cubicTo(66,21,40,15,8,20);bridge.arcTo(-21.5f,-21.5f,21.5f,21.5f,68.2f,223.6f,false);bridge.close();
        // The hairspring: half circles, each a little wider than the last one.
        spring.moveTo(12,0);float edge=12;
        for(int turn=0;turn<13;turn++){float next=turn%2==0?-(14.5f+turn*2.5f):14.5f+turn*2.5f;spring.arcTo(Math.min(edge,next),-Math.abs(next-edge)/2,Math.max(edge,next),Math.abs(next-edge)/2,turn%2==0?0:180,180,false);edge=next;}
        lock.setFillType(Path.FillType.EVEN_ODD);lock.addRoundRect(-11,-20,11,-7.5f,1.5f,1.5f,Path.Direction.CW);
        lock.moveTo(0,-17.2f);lock.arcTo(-2,-17.2f,2,-13.2f,-90,-150,false);lock.lineTo(-1,-10.2f);lock.lineTo(1,-10.2f);lock.arcTo(-2,-17.2f,2,-13.2f,60,-150,false);lock.close();
    }
    /** A gear: teeth between the two radii, with half of their width at the foot and at the tip in degrees, and windows between the spokes. */
    private static Path ring(int teeth,float foot,float footHalf,float tip,float tipHalf,int windows,float outer,float inner,float spoke){
        Path path=new Path();path.setFillType(Path.FillType.EVEN_ODD);
        for(int tooth=0;tooth<teeth;tooth++)for(int corner=0;corner<4;corner++){
            float angle=tooth*360f/teeth+(corner==0?-footHalf:corner==1?-tipHalf:corner==2?tipHalf:footHalf);
            to(path,corner==0||corner==3?foot:tip,angle,tooth==0&&corner==0);
        }
        path.close();windows(path,windows,outer,inner,spoke);return path;
    }
    private static Path escapeWheel(){
        Path path=new Path();path.setFillType(Path.FillType.EVEN_ODD);
        float[] radius={45,58,62,61.5f,55,45},angle={0,12,17,20,19,21};
        for(int tooth=0;tooth<15;tooth++)for(int corner=0;corner<6;corner++)to(path,radius[corner],tooth*24+angle[corner],tooth==0&&corner==0);
        path.close();windows(path,4,38,10,2.2f);return path;
    }
    private static void windows(Path path,int count,float outer,float inner,float spoke){
        float wide=360f/count,near=(float)Math.toDegrees(Math.asin(spoke/outer)),deep=(float)Math.toDegrees(Math.asin(spoke/inner));
        for(int index=0;index<count;index++){
            to(path,outer,index*wide+near,true);path.arcTo(-outer,-outer,outer,outer,index*wide+near,wide-2*near,false);
            to(path,inner,(index+1)*wide-deep,false);path.arcTo(-inner,-inner,inner,inner,(index+1)*wide-deep,2*deep-wide,false);path.close();
        }
    }
    private static void to(Path path,float radius,float angle,boolean start){float x=radius*Wheel.cos(angle),y=radius*Wheel.sin(angle);if(start)path.moveTo(x,y);else path.lineTo(x,y);}
    private static float[] rays(int count,float from,float to,float first){
        float[] rays=new float[count*4];
        for(int index=0;index<count;index++){float x=Wheel.cos(first+index*360f/count),y=Wheel.sin(first+index*360f/count);rays[index*4]=x*from;rays[index*4+1]=y*from;rays[index*4+2]=x*to;rays[index*4+3]=y*to;}
        return rays;
    }
    Wheel size(float place,boolean large){
        if(wheel!=null&&this.place==place&&this.large==large)return wheel;
        this.place=place;this.large=large;wheel=new Wheel(place,simple,large);glow=null;
        float u=Wheel.SHARE,c=wheel.sections;
        sections=rays(wheel.count,c-u*3.15f,c+u*3.15f,-90+wheel.step/2);lit=Math.round(wheel.count*.3f);
        ticks=rays(wheel.count*2,c-u*13.2f,c-u*10.5f,0);marks=rays(wheel.count/3,c-u*13.2f,c-u*8.4f,0);
        crossing=new float[32];float[] deep=rays(4,c-u*21.6f,c-u*14.4f,0),high=rays(4,c+u*1.2f,c+u*15,0);System.arraycopy(deep,0,crossing,0,16);System.arraycopy(high,0,crossing,16,16);
        glass=new RadialGradient(0,-.2f*wheel.middle,1.5f*wheel.middle,0xff0d2a22,0xff071812,Shader.TileMode.CLAMP);
        return wheel;
    }
    private static int alpha(int color,float alpha){return color&0xffffff|Math.round(255*alpha)<<24;}
    private void stroke(int color,float alpha,float width){line.setColor(alpha(color,alpha));line.setStrokeWidth(width);line.setStrokeCap(Paint.Cap.BUTT);line.setStrokeJoin(Paint.Join.MITER);}

    /**
     * ink: colour of the state; light: how bright the sections are; arc: where the short arc stands, in degrees; run: the runner is shown;
     * dark: there is no network, the clockwork steps back; pressed: a finger is on the button.
     */
    void draw(Canvas canvas,WheelMotion motion,int ink,float light,float arc,boolean run,boolean dark,boolean ready,boolean pressed){
        if(!dark){
            if(glow==null||glowInk!=ink){glowInk=ink;glow=new RadialGradient(0,0,wheel.outer,alpha(ink,1),alpha(ink,0),Shader.TileMode.CLAMP);}
            fill.setShader(glow);fill.setAlpha(Math.round(255*((ready?.22f:.16f)+(pressed?.14f:0))));canvas.drawCircle(0,0,wheel.outer,fill);fill.setShader(null);
        }
        if(wheel.unit>0)clockwork(canvas,motion,dark?.5f:.85f);
        stroke(ink,.4f,HAIR);canvas.drawCircle(0,0,wheel.outer,line);stroke(ink,.5f,HAIR);canvas.drawCircle(0,0,wheel.inner,line);
        stroke(ink,.7f,HAIR);canvas.drawCircle(0,0,wheel.scale,line);stroke(ink,.25f,HAIR);canvas.drawCircle(0,0,wheel.edge,line);
        stroke(simple?SIMPLE_TICKS:ink,simple?1:.45f,TICK);canvas.drawLines(ticks,line);stroke(ink,.8f,TICK);canvas.drawLines(marks,line);
        stroke(ink,.7f,HAIR);canvas.drawLines(crossing,line);
        box.set(-wheel.outer,-wheel.outer,wheel.outer,wheel.outer);stroke(ink,1,2);float half=(float)Math.toDegrees(1.2f*Wheel.SHARE/wheel.outer);
        for(int angle:new int[]{14,133,252})canvas.drawArc(box,angle-half+motion.marks(),2*half,false,line);
        float width=2*(float)Math.PI*wheel.sections/wheel.count*.764f;
        stroke(ink,light,width);canvas.drawLines(sections,line);
        if(run){stroke(ink,.9f,width);int first=motion.runner(wheel.count),before=Math.min(lit,wheel.count-first);canvas.drawLines(sections,first*4,before*4,line);if(before<lit)canvas.drawLines(sections,0,(lit-before)*4,line);}
        box.set(-wheel.scale,-wheel.scale,wheel.scale,wheel.scale);stroke(ink,1,1);canvas.drawArc(box,arc-90,94,false,line);
        fill.setColor(0xff000000);fill.setShader(glass);fill.setAlpha(204);canvas.drawCircle(0,0,wheel.middle,fill);fill.setShader(null);
        stroke(ink,1,simple?1.2f:.8f);canvas.drawCircle(0,0,wheel.middle,line);stroke(ink,.3f,HAIR);canvas.drawCircle(0,0,wheel.middle-(large||simple?3.5f:2.8f),line);
        if(pressed){stroke(ink,1,1.4f);canvas.drawCircle(0,0,wheel.outer+3,line);}
    }
    private void gear(Canvas canvas,Path path,float scale,float alpha){fill.setColor(alpha(GEAR_FILL,alpha));canvas.drawPath(path,fill);thin(scale,alpha);canvas.drawPath(path,gear);}
    private void thin(float scale,float alpha){gear.setAlpha(Math.round(255*alpha));gear.setStrokeWidth(GEAR_HAIR/scale);}
    private void hub(Canvas canvas,float outer,float inner,float jewel,float alpha){
        int strong=gear.getAlpha();gear.setAlpha(Math.round(strong*.5f));canvas.drawCircle(0,0,outer,gear);gear.setAlpha(Math.round(strong*.6f));canvas.drawCircle(0,0,inner,gear);gear.setAlpha(strong);
        fill.setColor(alpha(GEM,alpha));canvas.drawCircle(0,0,jewel,fill);
    }
    private void clockwork(Canvas canvas,WheelMotion motion,float alpha){
        float s=wheel.unit,radius=wheel.axes/s,big=wheel.ring()/184;
        canvas.save();canvas.scale(s,s);canvas.rotate(Wheel.CLOCKWORK);
        canvas.save();canvas.scale(big,big);canvas.rotate(motion.gears());gear(canvas,main,s*big,alpha);hub(canvas,168.8f,18.7f,5.2f,alpha);canvas.restore();
        canvas.save();canvas.translate(radius*Wheel.cos(wheel.side),radius*Wheel.sin(wheel.side));canvas.rotate(motion.gears());gear(canvas,side,s,alpha);hub(canvas,94.3f,13,3.6f,alpha);canvas.restore();
        canvas.save();canvas.translate(radius*Wheel.cos(wheel.far),radius*Wheel.sin(wheel.far));canvas.rotate(motion.smallGear());gear(canvas,far,s,alpha);hub(canvas,83.2f,11.5f,3.2f,alpha);canvas.restore();
        canvas.save();canvas.translate(radius*Wheel.cos(wheel.escape),radius*Wheel.sin(wheel.escape));canvas.rotate(motion.escape());gear(canvas,escape,s,alpha);fill.setColor(alpha(GEM,alpha));canvas.drawCircle(0,0,3.4f,fill);canvas.restore();
        canvas.save();canvas.translate(wheel.forkX,wheel.forkY);canvas.rotate(wheel.forkTurn+motion.fork());gear(canvas,fork,s,alpha);fill.setColor(alpha(GEM,alpha));canvas.drawPath(gems,fill);canvas.restore();
        canvas.save();canvas.translate(radius*Wheel.cos(wheel.balance),radius*Wheel.sin(wheel.balance));
        canvas.save();canvas.rotate(16*motion.spring());float wide=.99f+.06f*motion.spring();canvas.scale(wide,wide);thin(s*wide,alpha);canvas.drawPath(spring,gear);canvas.restore();
        canvas.save();canvas.rotate(motion.balance());gear(canvas,rim,s,alpha);canvas.drawPath(spokes,gear);gear.setStrokeWidth(3/s);canvas.drawLines(screws,gear);canvas.restore();
        canvas.rotate(wheel.balance);canvas.scale(.92f,.92f);fill.setColor(alpha(BRIDGE,alpha));canvas.drawPath(bridge,fill);thin(s*.92f,alpha);canvas.drawPath(bridge,gear);thin(s*.92f,alpha*.7f);canvas.drawCircle(0,0,13,gear);fill.setColor(alpha(GEM,alpha));canvas.drawCircle(0,0,7,fill);
        canvas.restore();canvas.restore();
    }
    /** The sign and one or two lines of words; they lie on the glass and are never transparent. phrase: both lines are one action, so they are of one size. */
    void words(Canvas canvas,Sign kind,String first,String second,boolean phrase,int ink,float alpha){
        float z=simple?wheel.middle/106:wheel.middle/55;boolean two=!second.isEmpty();
        canvas.save();
        if(simple){canvas.translate(0,(two&&!large?-19:large?1:-2)*z);canvas.scale((two?1.85f:2.2f)*z,(two?1.85f:2.2f)*z);}else{canvas.scale(z,z);canvas.translate(0,-1);}
        sign(canvas,kind,ink,alpha);canvas.restore();
        if(simple){
            float size=(float)Math.floor(wheel.middle*(large?.3f:.29f));
            word(canvas,first,(large?two?18:31:two?3:32)*z,size,0xffffffff,alpha,true);word(canvas,second,(large?53:33.5f)*z,size,0xffffffff,alpha,true);
        }else{
            word(canvas,first,(phrase?10:11)*z,(phrase?13:21)*z,ink,alpha,false);word(canvas,second,27*z,13*z,ink,alpha,false);
        }
    }
    private void sign(Canvas canvas,Sign kind,int ink,float alpha){
        boolean locked=kind==Sign.OPEN||kind==Sign.CLOSED;
        stroke(ink,alpha,locked?simple?2.2f:1.5f:simple?2.4f:1.7f);sign.rewind();
        if(locked){
            sign.moveTo(-7,kind==Sign.CLOSED?-19:-22.5f);sign.lineTo(-7,-26.5f);sign.arcTo(-7,-34,7,-19,180,180,false);sign.lineTo(7,-19);canvas.drawPath(sign,line);
            fill.setColor(alpha(ink,alpha));canvas.drawPath(lock,fill);return;
        }
        line.setStrokeCap(Paint.Cap.ROUND);line.setStrokeJoin(Paint.Join.ROUND);
        if(kind==Sign.CROSS){sign.moveTo(-7.5f,-26.5f);sign.lineTo(7.5f,-11.5f);sign.moveTo(7.5f,-26.5f);sign.lineTo(-7.5f,-11.5f);}
        else{
            sign.addArc(-18,-26.05f,18,9.95f,-134,88);sign.addArc(-10.5f,-18.17f,10.5f,2.83f,-131.8f,83.6f);
            sign.moveTo(-.5f,-10);sign.lineTo(.5f,-10);sign.moveTo(-12,-29);sign.lineTo(12,-7.5f);
        }
        canvas.drawPath(sign,line);
    }
    private void word(Canvas canvas,String text,float y,float size,int ink,float alpha,boolean outlined){
        if(text.isEmpty())return;
        words.setTextSize(size);words.setStyle(Paint.Style.FILL);
        // A long word is made smaller rather than cut: it has to stay inside the inner ring.
        float room=wheel.chord(Math.max(Math.abs(y),Math.abs(y-size*.7f)))-9,wide=words.measureText(text);
        if(wide>room&&room>0)words.setTextSize(size*room/wide);
        if(outlined){words.setStyle(Paint.Style.STROKE);words.setStrokeWidth(3);words.setStrokeJoin(Paint.Join.ROUND);words.setColor(alpha(NIGHT,.8f*alpha));canvas.drawText(text,0,y,words);words.setStyle(Paint.Style.FILL);}
        words.setColor(alpha(ink,alpha));canvas.drawText(text,0,y,words);
    }
}
