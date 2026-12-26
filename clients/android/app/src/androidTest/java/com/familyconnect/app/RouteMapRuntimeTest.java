package com.familyconnect.app;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.location.Location;
import android.os.Build;
import android.os.SystemClock;
import android.view.MotionEvent;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;
import org.junit.Test;
import org.junit.runner.RunWith;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.io.File;
import java.io.FileOutputStream;
import java.util.Locale;
import static org.junit.Assert.*;

/** Real Canvas checks using synthetic coordinates, no permissions/network/VPN. */
@RunWith(AndroidJUnit4.class)
public class RouteMapRuntimeTest {
    private static final int INK=0xffe2eee8,MINT=0xffa8dfce,AMBER=0xffdbb674,CORAL=0xffe78c80,MUTED=0xffa4bab2,MARGIN=24;
    private static final double[] PHONE={69,41};
    private static Object field(RouteMapView view,String name){
        try{Field field=RouteMapView.class.getDeclaredField(name);field.setAccessible(true);return field.get(view);}catch(Exception e){throw new AssertionError(e);}
    }
    private static void field(RouteMapView view,String name,Object value){
        try{Field field=RouteMapView.class.getDeclaredField(name);field.setAccessible(true);field.set(view,value);}catch(Exception e){throw new AssertionError(e);}
    }
    private static Context context(){return InstrumentationRegistry.getInstrumentation().getTargetContext();}
    /** An ordinary phone has 480 dpi. The emulators of CI have 160: a line of 1.7 dp is a blur there, and its pixels say nothing about its shape. */
    private static Context screen(int dpi){
        android.content.res.Configuration configuration=new android.content.res.Configuration(context().getResources().getConfiguration());configuration.densityDpi=dpi;
        return context().createConfigurationContext(configuration);
    }
    private static void onScreen(Runnable test){InstrumentationRegistry.getInstrumentation().runOnMainSync(test);}
    private static RouteMapView view(boolean flat,RouteSign sign,int server,double[] phone){return view(480,flat,sign,server,phone);}
    private static RouteMapView view(int dpi,boolean flat,RouteSign sign,int server,double[] phone){
        Context screen=screen(dpi);RouteMapView view=new RouteMapView(screen);if(flat)view.compactPreview();
        if(phone!=null){Location location=new Location("synthetic");location.setLongitude(phone[0]);location.setLatitude(phone[1]);view.locate(location);}
        view.update("nl-amsterdam-"+server,context().getString(server==1?R.string.gateway_amsterdam_1:R.string.gateway_amsterdam_2),sign,false);
        int w=TerminalUi.dp(screen,336);view.layout(0,0,w,TerminalUi.dp(screen,flat?142:347));return view;
    }
    /** The picture of the view with an empty margin around it: anything drawn there has left the view. */
    private static Bitmap render(RouteMapView view){
        Bitmap image=Bitmap.createBitmap(view.getWidth()+2*MARGIN,view.getHeight()+2*MARGIN,Bitmap.Config.ARGB_8888);
        Canvas canvas=new Canvas(image);canvas.translate(MARGIN,MARGIN);view.draw(canvas);return image;
    }
    private static Bitmap render(boolean flat,RouteSign sign,int server,double[] phone){return render(view(flat,sign,server,phone));}
    private static int[] pixels(Bitmap image){int[] all=new int[image.getWidth()*image.getHeight()];image.getPixels(all,0,image.getWidth(),0,0,image.getWidth(),image.getHeight());return all;}
    private static boolean alike(int color,int other){return Math.abs(Color.red(color)-Color.red(other))+Math.abs(Color.green(color)-Color.green(other))+Math.abs(Color.blue(color)-Color.blue(other))<40;}
    private static int count(Bitmap image,int color){int found=0;for(int pixel:pixels(image))if(alike(pixel,color))found++;return found;}
    /** Pixels of a colour with the same colour all around them: a mark or a line. Dots of the land that lie on each other at the edge of the globe give single pixels only. */
    private static int solid(Bitmap image,int color){
        int[] all=pixels(image);int w=image.getWidth(),h=image.getHeight(),found=0;
        for(int y=1;y<h-1;y++)for(int x=1;x<w-1;x++){boolean whole=true;for(int dy=-1;whole&&dy<=1;dy++)for(int dx=-1;whole&&dx<=1;dx++)whole=alike(all[(y+dy)*w+x+dx],color);if(whole)found++;}
        return found;
    }
    /** Where a place stands on the flat map. */
    private static float[] spot(RouteMapView view,double lon,double lat){
        try{float[] spot=new float[2];for(int i=0;i<2;i++){Method method=RouteMapView.class.getDeclaredMethod(i==0?"mapX":"mapY",double[].class);method.setAccessible(true);spot[i]=(float)method.invoke(view,(Object)Globe.at(lon,lat));}return spot;}catch(ReflectiveOperationException e){throw new AssertionError(e);}
    }
    /** How many of the 32 points of the curve between the circles of the phone and the server are painted with the colour of the route. Its line is a row of separate dots. */
    private static int dots(RouteMapView view,int color){
        Bitmap image=render(view);float[] from=spot(view,PHONE[0],PHONE[1]),to=spot(view,4.9,52.37);float top=Math.min(from[1],to[1])-view.getHeight()*.16f;int found=0;
        for(int i=0;i<32;i++){
            float t=.15f+.7f*i/31,back=1-t,x=(back*back*back+3*back*back*t)*from[0]+(3*back*t*t+t*t*t)*to[0],y=back*back*back*from[1]+3*back*t*top+t*t*t*to[1];
            boolean lit=false;for(int dx=-1;dx<=1;dx++)for(int dy=-1;dy<=1;dy++)lit|=alike(image.getPixel(MARGIN+Math.round(x)+dx,MARGIN+Math.round(y)+dy),color);
            if(lit)found++;
        }
        image.recycle();return found;
    }
    /** How many of the 32 points between the marks of the phone and the server are really painted with the colour of the route on the globe. */
    private static int route(RouteMapView view,int color){
        Bitmap image=render(view);float[] way=(float[])field(view,"way");int steps=(int)field(view,"steps"),found=0;assertEquals("The whole way is in sight",49,steps);
        for(int i=8;i<steps-9;i++){
            boolean lit=false;for(int dx=-1;dx<=1;dx++)for(int dy=-1;dy<=1;dy++)lit|=alike(image.getPixel(MARGIN+Math.round(way[i*2])+dx,MARGIN+Math.round(way[i*2+1])+dy),color);
            if(lit)found++;
        }
        image.recycle();return found;
    }
    private static void save(Bitmap image,String name){
        File folder=context().getExternalFilesDir("ui-acceptance");assertNotNull(folder);
        try(FileOutputStream output=new FileOutputStream(new File(folder,name))){assertTrue(image.compress(Bitmap.CompressFormat.PNG,100,output));}catch(Exception e){throw new AssertionError(e);}
    }

    @Test public void zoomedRouteAndDeviceStayInsideMap(){
        onScreen(()->{
            for(int dpi:new int[]{160,480}){
                for(int width:new int[]{320,720,1080})for(float zoom:new float[]{1,2,3})for(double[] turn:new double[][]{null,{0,0},{160,-60},{-120,80}}){
                    RouteMapView view=view(dpi,false,RouteSign.CONNECTED,1,new double[]{20,31});view.layout(0,0,width,width);
                    field(view,"zoom",zoom);if(turn!=null)field(view,"turn",new Globe.Turn(turn[0],turn[1]));
                    staysInside(view,"zoom "+zoom+" at "+width+", "+dpi+" dpi");
                }
                for(double[] phone:new double[][]{null,PHONE,{20,31},{-74,40.7},{151,-34},{4.9,52.3},{33,69}})for(int height:new int[]{100,142,240}){
                    RouteMapView view=view(dpi,true,RouteSign.FAILED,1,phone);view.layout(0,0,view.getWidth(),TerminalUi.dp(view.getContext(),height));staysInside(view,"flat map "+height+", "+dpi+" dpi");
                }
            }
        });
    }
    private static void staysInside(RouteMapView view,String what){
        Bitmap image=render(view);int w=image.getWidth(),h=image.getHeight();int[] all=pixels(image);image.recycle();
        for(int y=0;y<h;y++)for(int x=0;x<w;x++)if(x<MARGIN||y<MARGIN||x>=w-MARGIN||y>=h-MARGIN)assertEquals("Route escaped the view: "+what+" at "+x+" "+y,0,all[y*w+x]);
    }
    /** The painted pixels of the land around a place of the flat map; its lines of the grid are much darker. */
    private static int land(RouteMapView view,Bitmap image,double[] place){
        float[] spot=spot(view,place[0],place[1]);int side=TerminalUi.dp(screen(480),4),found=0;
        for(int dx=-side;dx<=side;dx++)for(int dy=-side;dy<=side;dy++)if(Color.luminance(image.getPixel(MARGIN+Math.round(spot[0])+dx,MARGIN+Math.round(spot[1])+dy))>.06f)found++;
        return found;
    }
    @Test public void landStandsStillWithoutLocation(){
        onScreen(()->{
            for(boolean flat:new boolean[]{false,true})for(boolean motion:new boolean[]{true,false}){
                RouteMapView view=view(flat,RouteSign.OFF,1,null);view.update("nl-amsterdam-1",context().getString(R.string.gateway_amsterdam_1),RouteSign.OFF,motion);
                Bitmap first=render(view);SystemClock.sleep(60);Bitmap next=render(view);
                assertTrue("Nothing moves without a press",first.sameAs(next));
                for(String animation:new String[]{"turning","marching","waving"})assertNull(animation,field(view,animation));
                if(flat){
                    // Dots stand on the land and only there.
                    for(double[] land:new double[][]{{10,22},{100,62},{-50,-10},{134,-25},{-100,42},{24,-28},{78,23}})assertTrue("Land at "+land[0]+" "+land[1],land(view,first,land)>40);
                    for(double[] water:new double[][]{{-38,28},{-150,0},{80,-32},{-20,-35},{175,30},{-110,-40}})assertEquals("Water at "+water[0]+" "+water[1],0,land(view,first,water));
                }else{int[] all=pixels(first);java.util.Set<Integer> colors=new java.util.HashSet<>();for(int pixel:all)colors.add(pixel);assertTrue("Land is drawn without a location",colors.size()>50);}
                first.recycle();next.recycle();
            }
        });
    }
    /** The sea of the flat map is as dark as the window. Its land is as light as on the map of the earlier programs, on every screen, and no dot is blurred. */
    @Test public void landOfTheFlatMapIsEquallyLightOnEveryScreen(){
        onScreen(()->{
            for(int dpi:new int[]{160,240,320,420,480,560,640})for(RouteSign sign:new RouteSign[]{RouteSign.OFF,RouteSign.FAILED,RouteSign.OFFLINE}){
                RouteMapView view=view(dpi,true,sign,1,PHONE);Bitmap image=render(view);String where=sign+", "+dpi+" dpi";float d=dpi/160f;int edge=MARGIN+(int)Math.ceil(2*d),width=image.getWidth(),height=image.getHeight(),sea=0,all=0,land=0,most=0,ink=0;
                java.util.Map<Integer,Integer> found=new java.util.HashMap<>();
                // The southern half has no marks and no line, and the lines of the grid are much darker than the land.
                for(int y=edge;y<height-edge;y++)for(int x=edge;x<width-edge;x++){
                    int pixel=image.getPixel(x,y);all++;if(pixel==TerminalUi.BACKGROUND)sea++;assertNotEquals("The lighter ground of the frames: "+where,TerminalUi.SURFACE,pixel);
                    if(y>height/2&&Color.green(pixel)>40){land++;int count=found.merge(pixel,1,Integer::sum);if(count>most){most=count;ink=pixel;}}
                }
                image.recycle();int side=Math.max(1,Math.round(d));
                assertTrue("The sea is not as dark as the window: "+where,sea>all/2);
                assertTrue("Dots of the land are not equally light: "+where+", "+most+" of "+land,most>land*.7f);
                assertEquals("The light of the land: "+where,sign==RouteSign.OFFLINE?50:84,(Color.green(ink)-Color.green(TerminalUi.BACKGROUND))*side*side/(d*d),3);
            }
        });
    }
    @Test public void amsterdamOneAndTwoDifferByNameAtOnePlace(){
        onScreen(()->{
            String one=context().getString(R.string.gateway_amsterdam_1),two=context().getString(R.string.gateway_amsterdam_2);assertNotEquals(one,two);
            for(boolean flat:new boolean[]{false,true}){
                RouteMapView first=view(flat,RouteSign.OFF,1,null),second=view(flat,RouteSign.OFF,2,null);Bitmap a=render(first),b=render(second);
                // There are no words on the flat map: the name of the server stands above it. The mark of the city must not move for the sake of a difference.
                assertEquals("The chosen server must be seen, and one city has one place",flat,a.sameAs(b));a.recycle();b.recycle();
                assertTrue(first.getContentDescription().toString().contains(one));assertTrue(second.getContentDescription().toString().contains(two));
                assertFalse(second.getContentDescription().toString().contains(one));
            }
            assertSame("One mark for the city",Globe.server("nl-amsterdam-1"),Globe.server("nl-amsterdam-2"));
        });
    }
    @Test public void serverWithoutAConfirmedCityIsNotDrawnAnywhere(){
        onScreen(()->{
            for(boolean flat:new boolean[]{false,true}){
                RouteMapView view=view(flat,RouteSign.CONNECTED,1,PHONE);String russia=context().getString(R.string.gateway_russia);
                Bitmap known=render(view);assertTrue(solid(known,MINT)>40);if(flat)assertTrue(solid(known,AMBER)>40);known.recycle();
                view.update("ru",russia,RouteSign.CONNECTED,false);Bitmap image=render(view);
                assertEquals("A place was invented",0,solid(image,MINT));if(flat)for(int color:new int[]{MINT,AMBER,CORAL,INK})assertEquals("A place was invented",0,count(image,color));image.recycle();assertTrue(view.getContentDescription().toString().contains(russia));
            }
        });
    }
    @Test public void placeOfThePhoneIsNotInventedWithoutPermission(){
        onScreen(()->{
            for(boolean flat:new boolean[]{false,true}){
                // On the globe the phone is a light sign with a word, on the flat map a circle in the colour of the line.
                int mark=flat?MINT:INK;Bitmap without=render(flat,RouteSign.CONNECTED,1,null),with=render(flat,RouteSign.CONNECTED,1,PHONE);
                assertEquals("The phone has no place yet",0,count(without,mark));assertTrue(count(with,mark)>40);
                RouteMapView view=view(flat,RouteSign.CONNECTED,1,null);render(view).recycle();assertEquals("No place, no line",0,flat?dots(view,MINT):(int)field(view,"steps"));without.recycle();with.recycle();
            }
            java.util.List<Integer> said=new java.util.ArrayList<>();java.util.List<Location> found=new java.util.ArrayList<>();
            RouteLocation location=new RouteLocation(context(),found::add,said::add);
            if(!location.permitted()){location.start();assertTrue(found.isEmpty());assertEquals(java.util.List.of(R.string.route_location_permission),said);}
            location.stop();
        });
    }
    @Test public void lineAppearsOnlyWithAConnection(){
        onScreen(()->{
            assertEquals("There is no line while the VPN is off",0,route(view(false,RouteSign.OFF,1,PHONE),AMBER));
            assertEquals(0,route(view(false,RouteSign.OFFLINE,1,PHONE),MUTED));assertEquals(0,route(view(false,RouteSign.UNFINISHED,1,PHONE),CORAL));
            int whole=route(view(false,RouteSign.CONNECTED,1,PHONE),MINT),dashes=route(view(false,RouteSign.CONNECTING,1,PHONE),AMBER),silent=route(view(false,RouteSign.SILENT,1,PHONE),AMBER),broken=route(view(false,RouteSign.FAILED,1,PHONE),CORAL);
            assertEquals("The line is whole after the check",32,whole);
            for(int part:new int[]{dashes,silent,broken})assertTrue("The line is not whole: "+part,part>2&&part<32);
            // The same on the flat map, where the line is always a row of separate dots and never passes for a real way.
            for(RouteSign none:new RouteSign[]{RouteSign.OFF,RouteSign.OFFLINE,RouteSign.UNFINISHED,RouteSign.CLOSED})for(int color:new int[]{MINT,AMBER,CORAL,MUTED,INK})assertEquals(none+" has no line on the flat map",0,dots(view(true,none,1,PHONE),color));
            Object[][] lines={{RouteSign.CONNECTING,AMBER},{RouteSign.CONNECTED,MINT},{RouteSign.SILENT,AMBER},{RouteSign.FAILED,CORAL}};
            for(Object[] line:lines)for(int color:new int[]{MINT,AMBER,CORAL}){
                int found=dots(view(true,(RouteSign)line[0],1,PHONE),color);
                if(color==(int)line[1])assertTrue(line[0]+": separate dots, "+found,found>5&&found<27);else assertEquals(line[0]+" in another colour",0,found);
            }
        });
    }
    /** What is seen on the flat map: only the land, two places, a row of dots between them, or the same row with a cross. */
    private static int shape(RouteSign sign){return sign==RouteSign.CLOSED?0:sign.line==RouteSign.Line.NONE?1:sign.line==RouteSign.Line.BROKEN?3:2;}
    @Test public void everyStateHasItsOwnShapeAndWords(){
        onScreen(()->{
            for(boolean flat:new boolean[]{false,true}){
                RouteSign[] signs=RouteSign.values();boolean[][] shapes=new boolean[signs.length][];java.util.Set<String> words=new java.util.HashSet<>();
                for(int i=0;i<signs.length;i++){
                    RouteMapView view=view(flat,signs[i],1,PHONE);Bitmap image=render(view);int[] all=pixels(image);image.recycle();shapes[i]=new boolean[all.length];
                    for(int j=0;j<all.length;j++)shapes[i][j]=Color.luminance(all[j])>.3f;
                    assertTrue(signs[i].name(),words.add(view.getContentDescription().toString()));
                }
                for(int i=0;i<signs.length;i++)for(int j=i+1;j<signs.length;j++){
                    // The flat map has fewer signs, as in the approved look: what happens is written above it. Its line, its cross and a map without access still differ in shape.
                    if(flat&&shape(signs[i])==shape(signs[j]))continue;
                    int different=0;for(int k=0;k<shapes[i].length;k++)if(shapes[i][k]!=shapes[j][k])different++;
                    assertTrue(signs[i]+" and "+signs[j]+" differ only by colour",different>TerminalUi.dp(screen(480),8));
                }
            }
        });
    }
    private static void touch(RouteMapView view,long down,long time,int action,float x,float y){MotionEvent event=MotionEvent.obtain(down,time,action,x,y,0);view.dispatchTouchEvent(event);event.recycle();}
    @Test public void fingerTurnsTheGlobeAndDoubleTapReturns(){
        onScreen(()->{
            RouteMapView view=view(false,RouteSign.OFF,1,PHONE);Bitmap start=render(view);float x=view.getWidth()/2f,y=view.getHeight()/2f;long time=SystemClock.uptimeMillis();
            touch(view,time,time,MotionEvent.ACTION_DOWN,x,y);for(int i=1;i<=6;i++)touch(view,time,time+i*16,MotionEvent.ACTION_MOVE,x-i*view.getWidth()/20f,y);touch(view,time,time+120,MotionEvent.ACTION_UP,x-view.getWidth()*.3f,y);
            Bitmap turned=render(view);assertFalse("A finger turns the globe",start.sameAs(turned));
            assertTrue("The land follows the finger",((Globe.Turn)field(view,"turn")).lon>Globe.Turn.start(Globe.AMSTERDAM,Globe.at(PHONE[0],PHONE[1])).lon+20);
            time+=1000;touch(view,time,time,MotionEvent.ACTION_DOWN,x,y);touch(view,time,time+30,MotionEvent.ACTION_UP,x,y);touch(view,time+130,time+130,MotionEvent.ACTION_DOWN,x,y);touch(view,time+130,time+160,MotionEvent.ACTION_UP,x,y);
            Bitmap back=render(view);assertTrue("A double tap returns to the server",start.sameAs(back));
            // The same with TalkBack, which has only a press.
            field(view,"turn",new Globe.Turn(-90,10));view.performClick();Bitmap pressed=render(view);assertTrue(start.sameAs(pressed));
            for(Bitmap image:new Bitmap[]{start,turned,back,pressed})image.recycle();
            // The flat map does not turn: a finger only presses it.
            RouteMapView flat=view(true,RouteSign.CONNECTED,1,PHONE);Bitmap still=render(flat);time+=1000;y=flat.getHeight()/2f;
            touch(flat,time,time,MotionEvent.ACTION_DOWN,x,y);for(int i=1;i<=6;i++)touch(flat,time,time+i*16,MotionEvent.ACTION_MOVE,x-i*flat.getWidth()/20f,y);touch(flat,time,time+120,MotionEvent.ACTION_UP,x-flat.getWidth()*.3f,y);
            Bitmap after=render(flat);assertTrue("The flat map does not follow a finger",still.sameAs(after));still.recycle();after.recycle();
        });
    }
    /** Pictures for review; the time of drawing is written on them, because an emulator cannot stand for a real phone. */
    @Test public void picturesForReview(){
        onScreen(()->{
            RouteMapView globe=view(false,RouteSign.CONNECTED,1,PHONE),flat=view(true,RouteSign.CONNECTED,1,PHONE);globe.layout(0,0,1080,1047);flat.layout(0,0,1080,430);
            Bitmap page=Bitmap.createBitmap(1080,1047,Bitmap.Config.ARGB_8888);Canvas canvas=new Canvas(page);long started=SystemClock.elapsedRealtimeNanos();
            for(int i=0;i<60;i++){field(globe,"turn",new Globe.Turn(i*6,20));globe.draw(canvas);}
            float turning=(SystemClock.elapsedRealtimeNanos()-started)/60e6f;field(globe,"turn",null);
            started=SystemClock.elapsedRealtimeNanos();flat.draw(canvas);float first=(SystemClock.elapsedRealtimeNanos()-started)/1e6f;
            started=SystemClock.elapsedRealtimeNanos();for(int i=0;i<60;i++)flat.draw(canvas);float again=(SystemClock.elapsedRealtimeNanos()-started)/60e6f;
            for(RouteMapView view:new RouteMapView[]{globe,flat}){
                Bitmap image=Bitmap.createBitmap(1080,view.getHeight()+60,Bitmap.Config.ARGB_8888);canvas=new Canvas(image);canvas.drawColor(0xff000000);view.draw(canvas);
                Paint paint=new Paint(Paint.ANTI_ALIAS_FLAG);paint.setColor(-1);paint.setTextSize(30);
                canvas.drawText(view==globe?String.format(Locale.ROOT,"API %d, without GPU: one turned frame %.1f ms",Build.VERSION.SDK_INT,turning):String.format(Locale.ROOT,"API %d, without GPU: first %.1f ms, then %.1f ms",Build.VERSION.SDK_INT,first,again),20,view.getHeight()+42,paint);
                save(image,view==globe?"route-globe.png":"route-flat.png");image.recycle();
            }
            page.recycle();
        });
    }
}
