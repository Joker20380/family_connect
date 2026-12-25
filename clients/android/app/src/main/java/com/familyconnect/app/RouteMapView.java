package com.familyconnect.app;

import android.animation.ValueAnimator;
import android.content.Context;
import android.graphics.*;
import android.view.*;
import android.view.accessibility.AccessibilityNodeInfo;
import android.view.animation.LinearInterpolator;
import java.io.*;
import java.util.Arrays;

/**
 * The route on the round Earth: the whole globe on the Route screen and a near view of the same globe on the main one.
 * The line joins two places; it is not the real way of the traffic. The place of the phone is only drawn: it is never saved, sent or logged.
 * Nothing moves by itself: a turn, a wave around the server and the dashes of a connection follow a press and stop. At rest nothing is redrawn.
 */
final class RouteMapView extends View {
    private static final int NIGHT=0xff04100d,SKY=0xff0a1f19,FRAME=0xff3b685c,INK=0xffdcefe7,MUTED=0xff97b7ab,AMBER=0xfff0b05c,MINT=0xff84e6c8,CORAL=0xfff2917d,PLATE=0xff06150f;
    private static final int LINES=0xff5f9f8f,LAND=0xff78b9a8,SHORE=0xff7fc9ba;
    /** The ball of the drawing; every other size of the globe is given for this radius. */
    private static final float BALL=265;
    private static final int ARC=48;
    private static float[] dots;private static float[][] shores;

    private final Paint fill=new Paint(Paint.ANTI_ALIAS_FLAG),pen=new Paint(Paint.ANTI_ALIAS_FLAG),words=new Paint(Paint.ANTI_ALIAS_FLAG|Paint.SUBPIXEL_TEXT_FLAG);
    private final Path shape=new Path(),route=new Path(),ticks=new Path(),marks=new Path(),rimBack=new Path(),rimFront=new Path(),rimTicks=new Path();
    private final RectF oval=new RectF();private final float[] spot=new float[3];
    private final float d,text;
    private final float[][] net=Globe.grid(20,8);
    private float[] seen=new float[0];
    private final Shader sea=new RadialGradient(-42,-85,413,new int[]{0xff0b352c,0xff071f19,0xff092a22},new float[]{0,.7f,1},Shader.TileMode.CLAMP);
    private final Shader beam=new LinearGradient(0,402,0,218,0x298fd9c6,0x008ff5dc,Shader.TileMode.CLAMP);
    private Shader card;
    private final ScaleGestureDetector pinch;private final GestureDetector gestures;

    private boolean compact,motion=true;
    private RouteSign sign=RouteSign.OFF;private String name="";
    private double[] server=Globe.AMSTERDAM,phone;
    /** How a finger or an animation has turned the globe; null while it stands at the server. */
    private Globe.Turn turn;
    private float zoom=1,radius,cx,cy,march,wave=-1;
    private Globe.Near near;private Bitmap ground;
    /** The line as points of the window, and the box that the phone takes together with its word. */
    private final float[] way=new float[ARC*2+2],box=new float[4];
    /** How many points of the line are seen, where the name of the server stands and where the word of the phone does. */
    private int steps,corner,beside;
    private ValueAnimator turning,marching,waving;

    RouteMapView(Context context){
        super(context);d=getResources().getDisplayMetrics().density;text=Math.max(.85f,Math.min(1.8f,getResources().getConfiguration().fontScale));
        setClickable(true);pen.setStyle(Paint.Style.STROKE);words.setTypeface(Typeface.create("sans-serif",Typeface.NORMAL));
        for(int a=0;a<360;a+=5){double x=Math.cos(Math.toRadians(a)),y=Math.sin(Math.toRadians(a));int end=a%10==0?314:308;Path to=a%10==0?marks:ticks;to.moveTo((float)(302*x),(float)(302*y));to.lineTo((float)(end*x),(float)(end*y));}
        for(int r=0;r<2;r++){oval.set(r==0?-228:-244,r==0?140:137,r==0?228:244,r==0?180:183);rimBack.addArc(oval,180,180);rimFront.addArc(oval,0,180);}
        for(int a=2;a<180;a+=4){double x=Math.cos(Math.toRadians(a)),y=Math.sin(Math.toRadians(a));rimTicks.moveTo((float)(228*x),(float)(160+20*y));rimTicks.lineTo((float)(244*x),(float)(160+23*y));}
        pinch=new ScaleGestureDetector(context,new ScaleGestureDetector.SimpleOnScaleGestureListener(){
            @Override public boolean onScale(ScaleGestureDetector detector){stopTurning();turn=turn();zoom=Math.max(1,Math.min(3,zoom*detector.getScaleFactor()));invalidate();return true;}
        });
        gestures=new GestureDetector(context,new GestureDetector.SimpleOnGestureListener(){
            @Override public boolean onDown(MotionEvent e){stopTurning();return true;}
            @Override public boolean onScroll(MotionEvent first,MotionEvent last,float dx,float dy){
                if(pinch.isInProgress())return true;
                double step=56/(radius*zoom);turn=turn().by(dx*step,-dy*step);invalidate();return true;
            }
            @Override public boolean onDoubleTap(MotionEvent e){goBack();return true;}
        });
    }
    /** The near view for the main screen: it does not turn, a press opens the route. */
    void compactPreview(){compact=true;describe();}
    int compactHeight(int width){return Ui60Presentation.mapHeight(width,TerminalUi.dp(getContext(),6),145/360f);}

    /** The approximate place that Android has given with the permission of the person. */
    void locate(android.location.Location location){
        double[] place=Globe.at(location.getLongitude(),location.getLatitude());
        if(phone!=null&&Globe.angle(phone,place)<.2)return;
        Globe.Turn from=turn==null&&!compact?turn():null;phone=place;ground=null;
        if(from!=null)turnTo(from);
        invalidate();
    }
    void update(String target,String name,RouteSign sign,boolean motion){
        if(this.name.equals(name)&&this.sign==sign&&this.motion==motion)return;
        boolean other=!this.name.isEmpty()&&!this.name.equals(name),started=sign==RouteSign.CONNECTING&&this.sign!=RouteSign.CONNECTING;
        if(other||(sign==RouteSign.CLOSED)!=(this.sign==RouteSign.CLOSED)||(sign==RouteSign.OFFLINE)!=(this.sign==RouteSign.OFFLINE))ground=null;
        Globe.Turn from=turn();
        this.motion=motion;this.sign=sign;this.name=name;server=Globe.server(target);describe();
        if(!motion)stop();
        if(sign!=RouteSign.CONNECTING)marching=end(marching);
        else if(started&&allowed()){end(marching);marching=play(4200,new LinearInterpolator(),part->march=part*60%10);}
        if(other){if(!compact)turnTo(from);if(allowed()){end(waving);waving=play(3900,new LinearInterpolator(),part->wave=part<1?part*3%1:-1);}}
        invalidate();
    }
    private void describe(){
        String title=getContext().getString(compact?R.string.map_title:R.string.globe_title),state=sign.words==0||name.isEmpty()?"":" "+getContext().getString(sign.words,name);
        setContentDescription(title+"."+state);
    }
    @Override public void onInitializeAccessibilityNodeInfo(AccessibilityNodeInfo info){
        super.onInitializeAccessibilityNodeInfo(info);
        info.addAction(new AccessibilityNodeInfo.AccessibilityAction(AccessibilityNodeInfo.ACTION_CLICK,getContext().getString(compact?R.string.map_open:R.string.globe_back)));
    }

    private double[] place(){return sign==RouteSign.CLOSED?null:phone;}
    private Globe.Turn turn(){return turn!=null?turn:Globe.Turn.start(server,place());}
    /** Back to the server: a double tap, or a press in TalkBack. */
    private void goBack(){Globe.Turn from=turn();turnTo(from);}
    private void turnTo(Globe.Turn from){
        stopTurning();turn=null;Globe.Turn to=turn();float size=zoom;
        if(!allowed()||from.way(to)+Math.abs(from.tilt-to.tilt)<.5&&size==1){zoom=1;invalidate();return;}
        turn=from;
        turning=play(1100+Math.round(6*from.way(to)),t->t<.5f?4*t*t*t:1-(2-2*t)*(2-2*t)*(2-2*t)/2,part->{turn=part<1?from.towards(to,part):null;zoom=size+(1-size)*part;});
    }
    private interface Step{void at(float part);}
    private ValueAnimator play(long time,android.animation.TimeInterpolator pace,Step step){
        ValueAnimator animator=ValueAnimator.ofFloat(0,1);animator.setDuration(time);animator.setInterpolator(pace);
        animator.addUpdateListener(a->{step.at((float)a.getAnimatedValue());invalidate();});animator.start();return animator;
    }
    private boolean allowed(){return motion&&isAttachedToWindow()&&getWindowVisibility()==VISIBLE&&isShown()&&ValueAnimator.areAnimatorsEnabled();}
    /** Jumps to the last frame: what was moving stands where it was going. */
    private static ValueAnimator end(ValueAnimator animator){if(animator!=null&&animator.isRunning())animator.end();return null;}
    private void stopTurning(){if(turning!=null){turning.cancel();turning=null;}}
    private void stop(){turning=end(turning);marching=end(marching);waving=end(waving);}
    @Override protected void onDetachedFromWindow(){stop();super.onDetachedFromWindow();}
    @Override protected void onWindowVisibilityChanged(int visibility){super.onWindowVisibilityChanged(visibility);if(visibility!=VISIBLE)stop();}
    @Override protected void onVisibilityChanged(View changed,int visibility){super.onVisibilityChanged(changed,visibility);if(!isShown())stop();}

    @android.annotation.SuppressLint("ClickableViewAccessibility") // A press belongs to TalkBack here: it returns to the server like a double tap.
    @Override public boolean onTouchEvent(MotionEvent event){
        if(compact)return super.onTouchEvent(event);
        // Outside the ring the finger still scrolls the screen.
        if(event.getActionMasked()==MotionEvent.ACTION_DOWN&&getParent()!=null)getParent().requestDisallowInterceptTouchEvent(Math.hypot(event.getX()-cx,event.getY()-cy)<radius*zoom*302/BALL);
        pinch.onTouchEvent(event);gestures.onTouchEvent(event);return true;
    }
    @Override public boolean performClick(){super.performClick();if(!compact)goBack();return true;}

    @Override protected void onSizeChanged(int w,int h,int oldw,int oldh){
        super.onSizeChanged(w,h,oldw,oldh);ground=null;
        radius=Math.max(1,Math.min(w*.37f,(h-14*d)*BALL/652));cx=w/2f;cy=14*d+radius*326/BALL;
        card=new RadialGradient(0,0,1,new int[]{0xff0b3129,0xff08221b,0xff061611},new float[]{0,.48f,1},Shader.TileMode.CLAMP);
        Matrix place=new Matrix();place.setScale(w*.7f,h*.64f);place.postTranslate(w*.5f,h*.45f);card.setLocalMatrix(place);
    }
    @Override protected void onDraw(Canvas c){
        int all=c.save();c.clipRect(0,0,getWidth(),getHeight());
        if(compact)drawNear(c);else drawGlobe(c);
        c.restoreToCount(all);pen(FRAME,1,d);c.drawRect(d/2,d/2,getWidth()-d/2,getHeight()-d/2,pen);
    }
    private Paint pen(int color,float alpha,float width){pen.setColor(color);pen.setAlpha(Math.round(255*alpha));pen.setStrokeWidth(width);pen.setStrokeCap(Paint.Cap.BUTT);pen.setPathEffect(null);return pen;}
    private Paint fill(int color,float alpha){fill.setShader(null);fill.setColor(color);fill.setAlpha(Math.round(255*alpha));return fill;}
    private Paint fill(Shader shader){fill.setColor(0xffffffff);fill.setShader(shader);return fill;}
    private int ink(){switch(sign){case CONNECTED:return MINT;case FAILED:case UNFINISHED:return CORAL;case OFFLINE:return MUTED;default:return AMBER;}}

    /* ---------- the whole globe ---------- */

    private void drawGlobe(Canvas c){
        Globe.Turn turn=turn();float r=radius*zoom,k=r/BALL,thin=d/k;
        c.drawRect(0,0,getWidth(),getHeight(),fill(card));
        c.save();c.translate(cx,cy);c.scale(k,k);
        if(getHeight()>getWidth()*.9f)drawTable(c,thin);
        c.drawPath(rimBack,pen(LINES,.35f,thin));c.drawCircle(0,0,BALL,fill(sea));c.drawCircle(0,0,BALL,pen(LINES,1,thin));
        c.restore();
        c.save();c.translate(cx,cy);
        int size=net(turn,r);c.drawLines(seen,0,size,pen(LINES,.16f,d));
        if(dots==null)dots=Globe.dots(read("maps/land-dots.bin"));
        if(seen.length<dots.length)seen=new float[dots.length];
        size=turn.dots(dots,r,seen);
        pen(LAND,sign==RouteSign.OFFLINE?.5f:.85f,2.7f*k).setStrokeCap(Paint.Cap.ROUND);c.drawPoints(seen,0,size,pen);
        boolean known=server!=null&&sign!=RouteSign.CLOSED;float shown=0,x=0,y=0;
        if(known){turn.place((float)server[0],(float)server[1],(float)server[2],spot);shown=Math.max(0,Math.min(1,spot[2]*6));x=spot[0]*r;y=spot[1]*r;}
        if(shown>0){
            float across=(float)Math.sqrt(Math.max(0,r*r-y*y)),along=(float)Math.sqrt(Math.max(0,r*r-x*x));pen(ink(),.45f*shown,d);
            line(c,-across,y,x-26*k,y);line(c,x+26*k,y,across,y);line(c,x,-along,x,y-30*k);line(c,x,y+30*k,x,along);
        }
        c.scale(k,k);
        c.drawCircle(0,0,273,pen(LINES,.45f,thin));
        c.save();c.rotate((float)-turn.lon);c.drawCircle(0,0,302,pen(LINES,.5f,thin));c.drawPath(ticks,pen);c.drawPath(marks,pen(LINES,1,thin));
        words.setTextSize(9.5f*thin);words.setTextAlign(Paint.Align.CENTER);words.setColor(0xff8fc0b1);words.setStyle(Paint.Style.FILL);
        for(int a=0;a<360;a+=30){c.drawText(a+"°",0,-326,words);c.rotate(30);}
        c.restore();
        shape.rewind();shape.moveTo(0,-296);shape.lineTo(-9,-278);shape.lineTo(9,-278);shape.close();c.drawPath(shape,fill(AMBER,1));
        c.drawPath(rimFront,pen(LINES,.7f,thin));c.drawPath(rimTicks,pen(LINES,.45f,thin));
        c.restore();
        if(!known)return;
        double[] place=place();steps=0;Arrays.fill(box,-1);
        if(place!=null){
            float[] arc=Globe.arc(place,server,ARC,.13);route.rewind();boolean drawing=false;
            for(int i=0;i<=ARC;i++){
                turn.place(arc[i*3],arc[i*3+1],arc[i*3+2],spot);boolean front=spot[2]>0||Math.hypot(spot[0],spot[1])>1;
                if(front)step(cx+spot[0]*r,cy+spot[1]*r,drawing);drawing=front;
            }
            drawRoute(c,1.7f,.38f,9);
            turn.place((float)place[0],(float)place[1],(float)place[2],spot);float px=cx+spot[0]*r,py=cy+spot[1]*r,there=Math.max(0,Math.min(1,spot[2]*6));
            if(there>0){beside=beside(px,py,1,cx+x,cy+y,text>1.3f,this.turn==null?-1:beside);drawPhone(c,px,py,1,there,beside);}
        }
        if(shown>0){
            float rise=plateHeight()/2+18.5f*d;corner(cx+x,cy+y,1,27*d,rise,this.turn==null?-1:corner,0,1);
            drawServer(c,cx+x,cy+y,1,shown,corner<2?1:-1,corner%2==0?rise:-rise);
        }
    }
    private void step(float x,float y,boolean drawing){if(drawing)route.lineTo(x,y);else route.moveTo(x,y);way[steps*2]=x;way[steps*2+1]=y;steps++;}
    private void line(Canvas c,float x,float y,float x2,float y2){if(x2>x||y2>y)c.drawLine(x,y,x2,y2,pen);}
    /** Meridians and parallels of the side that is seen, as separate short lines. */
    private int net(Globe.Turn turn,float r){
        int size=0;for(float[] row:net)size+=row.length/3*4;
        if(seen.length<size)seen=new float[size];
        size=0;
        for(float[] row:net){
            boolean drawing=false;float x=0,y=0;
            for(int i=0;i<row.length;i+=3){
                turn.place(row[i],row[i+1],row[i+2],spot);
                boolean front=spot[2]>=0;if(front&&drawing){seen[size++]=x;seen[size++]=y;seen[size++]=spot[0]*r;seen[size++]=spot[1]*r;}
                drawing=front;x=spot[0]*r;y=spot[1]*r;
            }
        }
        return size;
    }
    /** The lit table under the globe. */
    private void drawTable(Canvas c,float thin){
        c.save();c.translate(0,-14);
        polygon(-440,372,-240,292,240,292,440,372,262,452,-262,452);c.drawPath(shape,fill(0xff06231c,1));c.drawPath(shape,pen(0xff2f6a58,1,thin));
        shape.rewind();shape.moveTo(-440,372);shape.lineTo(-440,396);shape.lineTo(-262,476);shape.lineTo(262,476);shape.lineTo(440,396);shape.lineTo(440,372);
        shape.moveTo(-262,452);shape.lineTo(-262,476);shape.moveTo(262,452);shape.lineTo(262,476);c.drawPath(shape,pen);
        polygon(-392,372,-214,304,214,304,392,372,234,438,-234,438);c.drawPath(shape,fill(0xff8fd9c6,.05f));c.drawPath(shape,pen(LINES,.7f,thin));
        for(int i=0;i<3;i++){int w=i==0?250:i==1?196:96,h=i==0?42:i==1?32:15;oval.set(-w,370-h,w,370+h);c.drawOval(oval,pen(LINES,i==1?.7f:.5f,thin));}
        pen(LINES,.25f,thin);c.drawLine(-392,372,392,372,pen);c.drawLine(0,304,0,438,pen);
        shape.rewind();shape.moveTo(-150,218);shape.lineTo(150,218);shape.lineTo(196,370);oval.set(-196,338,196,402);shape.arcTo(oval,0,180);shape.close();c.drawPath(shape,fill(beam));
        c.restore();
    }
    private void polygon(float... points){shape.rewind();shape.moveTo(points[0],points[1]);for(int i=2;i<points.length;i+=2)shape.lineTo(points[i],points[i+1]);shape.close();}

    /* ---------- the near view ---------- */

    private void drawNear(Canvas c){
        if(ground==null)drawGround();
        c.drawBitmap(ground,0,0,null);
        if(server==null||sign==RouteSign.CLOSED)return;
        near.place(server,spot);float x=spot[0],y=spot[1];
        if(phone!=null){
            if(near.both||steps>1)drawRoute(c,1.3f,.34f,8);
            if(near.both){near.place(phone,spot);drawPhone(c,spot[0],spot[1],10/12f,1,beside);}
        }
        drawServer(c,x,y,.82f,1,corner<2?near.side:-near.side,corner%2==0?rise():-rise());
    }
    private float rise(){return plateHeight()/2+(getHeight()<getWidth()*.35f?13.5f:16.5f)*d;}
    /** Looks at the server and the phone. The name stands above the server; where it would hide the line, the view leaves room for it below. */
    private void look(){float above=look(false);if(above>=1&&look(true)>=above)look(false);}
    private float look(boolean below){
        int w=getWidth(),h=getHeight();boolean low=h<w*.5f;double[] city=server==null?Globe.AMSTERDAM:server,place=place();
        float[] arc=place==null?null:Globe.arc(place,city,ARC,h<w*.35f?.012:low?.045:.06);
        float name=rise()+plateHeight()/2+3.5f*d,mark=15*d,under=low&&text<1.3f?16*d:(12+18*text)*d;
        near=new Globe.Near(w,h,server,place,arc,new double[]{below?mark:name,below?name:mark,mark,under});
        route.rewind();steps=0;Arrays.fill(box,-1);boolean drawing=false;
        for(int i=0;arc!=null&&i<=ARC;i++){
            near.place(arc[i*3],arc[i*3+1],arc[i*3+2],spot);boolean front=near.both||spot[2]>.02f&&spot[0]>-w&&spot[0]<2*w&&spot[1]>-h&&spot[1]<2*h;
            if(front)step(spot[0],spot[1],drawing);drawing=front;
        }
        near.place(city,spot);float x=spot[0],y=spot[1];
        if(near.both){near.place(place,spot);beside=beside(spot[0],spot[1],10/12f,x,y,!low,-1);}
        return corner(x,y,near.side,23*d,rise(),-1,below?1:0,2);
    }
    /** The Earth without the route is drawn once: it changes only with the size of the screen and the place of the phone. */
    private void drawGround(){
        int w=Math.max(1,getWidth()),h=Math.max(1,getHeight());look();
        ground=Bitmap.createBitmap(w,h,Bitmap.Config.ARGB_8888);Canvas c=new Canvas(ground);c.drawColor(SKY);
        polygon(near.horizon(180));
        c.drawPath(shape,fill(new LinearGradient(0,0,0,h,0xff061813,0xff04100c,Shader.TileMode.CLAMP)));c.drawPath(shape,pen(SHORE,.24f,d));
        Path lines=new Path();
        for(float[] row:Globe.grid(10,2)){
            boolean drawing=false;
            for(int i=0;i<row.length;i+=3){near.place(row[i],row[i+1],row[i+2],spot);boolean front=spot[2]>=0;if(front){if(drawing)lines.lineTo(spot[0],spot[1]);else lines.moveTo(spot[0],spot[1]);}drawing=front;}
        }
        c.drawPath(lines,pen(SHORE,.09f,.6f*d));
        if(shores==null)shores=Globe.shores(read("maps/coast.bin"));
        Path land=new Path(),coast=new Path();land.setFillType(Path.FillType.EVEN_ODD);float far=6*d;
        for(float[] ring:shores){
            boolean front=false;for(int i=0;i<ring.length&&!front;i+=3)front=near.front(ring[i],ring[i+1],ring[i+2]);
            if(!front)continue; // A land behind the horizon has no part here.
            boolean drawing=false,before=false;float x=0,y=0;
            for(int i=0;i<=ring.length;i+=3){
                int at=i%ring.length;near.rim(ring[at],ring[at+1],ring[at+2],spot);float nx=spot[0],ny=spot[1];boolean shown=spot[2]>.004f;
                if(i==0)land.moveTo(nx,ny);else if(i<ring.length)land.lineTo(nx,ny);
                boolean inside=Math.max(x,nx)>-far&&Math.min(x,nx)<w+far&&Math.max(y,ny)>-far&&Math.min(y,ny)<h+far;
                if(i>0&&shown&&before&&inside){if(!drawing)coast.moveTo(x,y);coast.lineTo(nx,ny);drawing=true;}else drawing=false;
                before=shown;x=nx;y=ny;
            }
            land.close();
        }
        float bright=sign==RouteSign.OFFLINE?.6f:1;
        c.drawPath(land,fill(0xff0a231d,bright));fill(comb()).setAlpha(Math.round(255*bright));c.drawPath(land,fill);
        pen(SHORE,.55f*bright,.6f*d).setStrokeJoin(Paint.Join.ROUND);c.drawPath(coast,pen);pen.setStrokeJoin(Paint.Join.MITER);
    }
    /** Fine honeycomb for the land; whole pixels keep its cells equal. */
    private Shader comb(){
        int w=Math.max(4,Math.round(4.85f*d)),h=Math.max(7,Math.round(8.4f*d));Bitmap cell=Bitmap.createBitmap(w,h,Bitmap.Config.ARGB_8888);Canvas c=new Canvas(cell);
        shape.rewind();shape.moveTo(.5f,0);shape.lineTo(.5f,1/6f);shape.lineTo(1,1/3f);shape.lineTo(1,2/3f);shape.lineTo(.5f,5/6f);shape.lineTo(.5f,1);
        shape.moveTo(.5f,1/6f);shape.lineTo(0,1/3f);shape.lineTo(0,2/3f);shape.lineTo(.5f,5/6f);
        Matrix size=new Matrix();size.setScale(w,h);shape.transform(size);
        pen(0xff305f53,1,.5f*d);for(int i=-1;i<=1;i++){c.save();c.translate(i*w,0);c.drawPath(shape,pen);c.restore();}
        return new BitmapShader(cell,Shader.TileMode.REPEAT,Shader.TileMode.REPEAT);
    }

    /* ---------- the route: the same marks on both views ---------- */

    private void drawRoute(Canvas c,float width,float at,float size){
        if(sign.line==RouteSign.Line.NONE)return;
        pen(ink(),1,width*d);
        if(sign.line==RouteSign.Line.DASHES)pen.setPathEffect(new DashPathEffect(new float[]{6*d,4*d},(10-march)*d));
        else if(sign.line==RouteSign.Line.BROKEN)pen.setPathEffect(new DashPathEffect(new float[]{2*d,4*d},0));
        c.drawPath(route,pen);
        if(sign.line!=RouteSign.Line.BROKEN)return;
        // The cross stands on the part of the line that is seen, when the line is long enough for it.
        int first=0,last=steps-1;while(first<last&&!inside(first))first++;
        if(last<0||Math.hypot(way[last*2]-way[first*2],way[last*2+1]-way[first*2+1])<56*d)return;
        int middle=first+Math.round((last-first)*at);float x=way[middle*2],y=way[middle*2+1],s=size*.38f*d;
        c.drawCircle(x,y,size*d,fill(NIGHT,1));c.drawCircle(x,y,size*d,pen(CORAL,1,d));pen(CORAL,1,1.5f*d);c.drawLine(x-s,y-s,x+s,y+s,pen);c.drawLine(x+s,y-s,x-s,y+s,pen);
    }
    private boolean inside(int step){float x=way[step*2],y=way[step*2+1];return x>0&&x<getWidth()&&y>0&&y<getHeight();}
    /** How many points of the line a box would hide. */
    private int points(float left,float top,float right,float bottom){
        float gap=1.5f*d;int found=0;
        for(int i=0;i<steps;i++)if(way[i*2]>left-gap&&way[i*2]<right+gap&&way[i*2+1]>top-gap&&way[i*2+1]<bottom+gap)found++;
        return found;
    }
    private float hides(float left,float top,float right,float bottom){return points(left,top,right,bottom)+(left<4*d||right>getWidth()-4*d||top<d||bottom>getHeight()-d?100:0);}
    /**
     * Finds the corner beside the server where its name hides neither the line nor the phone: 0 is above on the usual side, 1 below, 2 and 3 the same on the other side.
     * While the globe is being turned, the name stays where it is until another corner is really better.
     */
    private float corner(float x,float y,int side,float from,float rise,int now,int first,int by){
        float w=plate(),h=plateHeight(),least=Float.MAX_VALUE;
        for(int i=first;i<4;i+=by){
            boolean right=(i<2?side:-side)>0,above=i%2==0;float left=right?x+from:x-from-w,top=y+(above?-rise:rise)-h/2,cost=(i==now?0:.1f+i*.1f)+hides(left,top,left+w,top+h);
            cost+=.4f*points(right?x+7*d:x-from,above?y-rise:y+9*d,right?x+from:x-7*d,above?y-9*d:y+rise); // The short line to the name should not run along the route.
            if(box[2]>left&&box[0]<left+w&&box[3]>top&&box[1]<top+h)cost+=50;
            if(cost<least){least=cost;corner=i;}
        }
        return least;
    }
    /** The word of the phone: 0 to the right of its mark, 1 to the left, 2 below, 3 above. It keeps to the outer side of the route and off the line and the server. */
    private int beside(float x,float y,float size,float serverX,float serverY,boolean under,int now){
        float r=12*size*d,word=wordWidth(),from=17*size*d,up=9*text*d,down=4*text*d,least=Float.MAX_VALUE;int best=0,outer=x<serverX?1:0;
        int[] order=under?new int[]{2,outer,1-outer,3}:new int[]{outer,1-outer,2,3};
        for(int i=0;i<4;i++){
            int at=order[i];float left=x+(at==0?from:at==1?-from-word:-word/2),base=y+wordLine(at,size),cost=(at==now?0:.1f+i*.1f)+hides(left,base-up,left+word,base+down);
            if(left<serverX+9*d&&left+word>serverX-9*d&&base-up<serverY+11*d&&base+down>serverY-11*d)cost+=50;
            if(cost<least){least=cost;best=at;box[0]=Math.min(x-r,left);box[1]=Math.min(y-r,base-up);box[2]=Math.max(x+r,left+word);box[3]=Math.max(y+r,base+down);}
        }
        return best;
    }
    /** The line of the word under the middle of the mark. */
    private float wordLine(int beside,float size){return beside<2?4*text*d:beside==2?(12*size+13*text)*d:-(12*size+4*text)*d;}
    private float wordWidth(){words.setTextSize(12*text*d);return words.measureText(getContext().getString(R.string.route_device));}
    private void drawPhone(Canvas c,float x,float y,float size,float shown,int beside){
        c.save();c.translate(x,y);
        pen(INK,.7f*shown,d).setPathEffect(new DashPathEffect(new float[]{2*d,3*d},0));c.drawCircle(0,0,12*size*d,pen);
        float w=3.5f*size*d,h=6*size*d;c.drawRect(-w,-h,w,h,fill(NIGHT,shown));pen(INK,shown,d);c.drawRect(-w,-h,w,h,pen);c.drawLine(-d,4*size*d,d,4*size*d,pen);
        String word=getContext().getString(R.string.route_device);words.setTextSize(12*text*d);words.setTextAlign(beside==0?Paint.Align.LEFT:beside==1?Paint.Align.RIGHT:Paint.Align.CENTER);
        float from=beside==0?17*size*d:beside==1?-17*size*d:0,base=wordLine(beside,size);
        words.setStyle(Paint.Style.STROKE);words.setStrokeWidth(4.5f*d);words.setStrokeJoin(Paint.Join.ROUND);words.setColor(0xff06211a);words.setAlpha(Math.round(255*shown));c.drawText(word,from,base,words);
        words.setStyle(Paint.Style.FILL);words.setColor(INK);words.setAlpha(Math.round(255*shown));c.drawText(word,from,base,words);
        c.restore();
    }
    private float plate(){words.setTextSize(13*text*d);return words.measureText(name)+13*d;}
    private float plateHeight(){return (8+15*text)*d;}
    private void drawServer(Canvas c,float x,float y,float size,float shown,int side,float rise){
        float s=size*d;c.save();c.translate(x,y);
        if(wave>=0){float out=1-(1-wave)*(1-wave);c.drawCircle(0,0,12*s*(1+1.6f*out),pen(ink(),.9f*(1-out)*shown,d));}
        polygon(0,-11.5f*s,10*s,-5.75f*s,10*s,5.75f*s,0,11.5f*s,-10*s,5.75f*s,-10*s,-5.75f*s);
        c.drawPath(shape,fill(sign==RouteSign.CONNECTED?MINT:NIGHT,.92f*shown));c.drawPath(shape,pen(ink(),shown,1.2f*d));
        pen(sign==RouteSign.CONNECTED?NIGHT:ink(),shown,1.6f*d);
        switch(sign){
            case CONNECTED:shape.rewind();shape.moveTo(-4.5f*s,0);shape.lineTo(-1.5f*s,3.5f*s);shape.lineTo(5*s,-3.5f*s);c.drawPath(shape,pen);break;
            case CONNECTING:for(int i=-1;i<=1;i++)c.drawLine((i*4.5f-.6f)*s,0,(i*4.5f+.6f)*s,0,pen);break;
            case SILENT:c.drawLine(0,-5.5f*s,0,1.5f*s,pen);c.drawLine(0,3.8f*s,0,5.4f*s,pen);break;
            case FAILED:case UNFINISHED:c.drawLine(-3.5f*s,-3.5f*s,3.5f*s,3.5f*s,pen);c.drawLine(3.5f*s,-3.5f*s,-3.5f*s,3.5f*s,pen);break;
            case OFFLINE:c.drawLine(-4*s,0,4*s,0,pen);break;
            default:c.drawCircle(0,0,2.5f*s,pen);
        }
        float w=plate(),h=plateHeight(),from=side*(9*s+18*d);
        shape.rewind();shape.moveTo(side*7*s,rise>0?-9*s:9*s);shape.lineTo(side*(9*s+9*d),-rise);shape.lineTo(from,-rise);c.drawPath(shape,pen(ink(),shown,d));
        float left=side>0?from:from-w;c.drawRect(left,-rise-h/2,left+w,-rise+h/2,fill(PLATE,shown));c.drawRect(left,-rise-h/2,left+w,-rise+h/2,pen);
        words.setTextAlign(Paint.Align.CENTER);words.setStyle(Paint.Style.FILL);words.setColor(sign==RouteSign.OFFLINE?INK:ink());words.setAlpha(Math.round(255*shown));c.drawText(name,left+w/2,-rise-(words.ascent()+words.descent())/2,words);
        c.restore();
    }

    private byte[] read(String asset){
        try(InputStream input=getContext().getAssets().open(asset);ByteArrayOutputStream all=new ByteArrayOutputStream()){
            byte[] part=new byte[8192];for(int size;(size=input.read(part))>0;)all.write(part,0,size);return all.toByteArray();
        }catch(IOException failure){throw new IllegalStateException("Bundled map unavailable",failure);}
    }
}
