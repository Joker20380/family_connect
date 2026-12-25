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
import java.io.File;
import java.io.FileOutputStream;
import java.util.Locale;
import static org.junit.Assert.*;

/** Real Canvas checks using synthetic coordinates, no permissions/network/VPN. */
@RunWith(AndroidJUnit4.class)
public class RouteMapRuntimeTest {
    private static final int INK=0xffdcefe7,MARGIN=24;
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
    private static RouteMapView view(boolean near,RouteSign sign,int server,double[] phone){return view(480,near,sign,server,phone);}
    private static RouteMapView view(int dpi,boolean near,RouteSign sign,int server,double[] phone){
        Context screen=screen(dpi);RouteMapView view=new RouteMapView(screen);if(near)view.compactPreview();
        if(phone!=null){Location location=new Location("synthetic");location.setLongitude(phone[0]);location.setLatitude(phone[1]);view.locate(location);}
        view.update("nl-amsterdam-"+server,context().getString(server==1?R.string.gateway_amsterdam_1:R.string.gateway_amsterdam_2),sign,false);
        int w=TerminalUi.dp(screen,336);view.layout(0,0,w,TerminalUi.dp(screen,near?142:347));return view;
    }
    /** The picture of the view with an empty margin around it: anything drawn there has left the view. */
    private static Bitmap render(RouteMapView view){
        Bitmap image=Bitmap.createBitmap(view.getWidth()+2*MARGIN,view.getHeight()+2*MARGIN,Bitmap.Config.ARGB_8888);
        Canvas canvas=new Canvas(image);canvas.translate(MARGIN,MARGIN);view.draw(canvas);return image;
    }
    private static Bitmap render(boolean near,RouteSign sign,int server,double[] phone){return render(view(near,sign,server,phone));}
    private static int[] pixels(Bitmap image){int[] all=new int[image.getWidth()*image.getHeight()];image.getPixels(all,0,image.getWidth(),0,0,image.getWidth(),image.getHeight());return all;}
    private static boolean alike(int color,int other){return Math.abs(Color.red(color)-Color.red(other))+Math.abs(Color.green(color)-Color.green(other))+Math.abs(Color.blue(color)-Color.blue(other))<40;}
    private static int count(Bitmap image,int color){int found=0;for(int pixel:pixels(image))if(alike(pixel,color))found++;return found;}
    /** How many of the 32 points between the marks of the phone and the server are really painted with the colour of the route. */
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
                    RouteMapView view=view(dpi,true,RouteSign.FAILED,1,phone);view.layout(0,0,view.getWidth(),TerminalUi.dp(view.getContext(),height));staysInside(view,"near view "+height+", "+dpi+" dpi");
                }
            }
        });
    }
    private static void staysInside(RouteMapView view,String what){
        Bitmap image=render(view);int w=image.getWidth(),h=image.getHeight();int[] all=pixels(image);image.recycle();
        for(int y=0;y<h;y++)for(int x=0;x<w;x++)if(x<MARGIN||y<MARGIN||x>=w-MARGIN||y>=h-MARGIN)assertEquals("Route escaped the view: "+what+" at "+x+" "+y,0,all[y*w+x]);
    }
    @Test public void landStandsStillWithoutLocation(){
        onScreen(()->{
            for(boolean near:new boolean[]{false,true})for(boolean motion:new boolean[]{true,false}){
                RouteMapView view=view(near,RouteSign.OFF,1,null);view.update("nl-amsterdam-1",context().getString(R.string.gateway_amsterdam_1),RouteSign.OFF,motion);
                Bitmap first=render(view);SystemClock.sleep(60);Bitmap next=render(view);
                assertTrue("Nothing moves without a press",first.sameAs(next));
                for(String animation:new String[]{"turning","marching","waving"})assertNull(animation,field(view,animation));
                int[] all=pixels(first);java.util.Set<Integer> colors=new java.util.HashSet<>();for(int pixel:all)colors.add(pixel);assertTrue("Land is drawn without a location",colors.size()>50);
                first.recycle();next.recycle();
            }
        });
    }
    @Test public void amsterdamOneAndTwoDifferByNameAtOnePlace(){
        onScreen(()->{
            String one=context().getString(R.string.gateway_amsterdam_1),two=context().getString(R.string.gateway_amsterdam_2);assertNotEquals(one,two);
            for(boolean near:new boolean[]{false,true}){
                RouteMapView first=view(near,RouteSign.OFF,1,null),second=view(near,RouteSign.OFF,2,null);Bitmap a=render(first),b=render(second);
                assertFalse("The chosen server must be seen",a.sameAs(b));a.recycle();b.recycle();
                assertTrue(first.getContentDescription().toString().contains(one));assertTrue(second.getContentDescription().toString().contains(two));
                assertFalse(second.getContentDescription().toString().contains(one));
            }
            assertSame("One mark for the city",Globe.server("nl-amsterdam-1"),Globe.server("nl-amsterdam-2"));
        });
    }
    @Test public void serverWithoutAConfirmedCityIsNotDrawnAnywhere(){
        onScreen(()->{
            for(boolean near:new boolean[]{false,true}){
                RouteMapView view=view(near,RouteSign.CONNECTED,1,PHONE);String russia=context().getString(R.string.gateway_russia);
                view.update("ru",russia,RouteSign.CONNECTED,false);Bitmap image=render(view);
                assertEquals("A place was invented",0,count(image,0xff84e6c8));image.recycle();assertTrue(view.getContentDescription().toString().contains(russia));
            }
        });
    }
    @Test public void placeOfThePhoneIsNotInventedWithoutPermission(){
        onScreen(()->{
            for(boolean near:new boolean[]{false,true}){
                Bitmap without=render(near,RouteSign.CONNECTED,1,null),with=render(near,RouteSign.CONNECTED,1,PHONE);
                assertEquals("The phone has no place yet",0,count(without,INK));assertTrue(count(with,INK)>40);
                RouteMapView view=view(near,RouteSign.CONNECTED,1,null);render(view).recycle();assertEquals("No place, no line",0,(int)field(view,"steps"));without.recycle();with.recycle();
            }
            java.util.List<Integer> said=new java.util.ArrayList<>();java.util.List<Location> found=new java.util.ArrayList<>();
            RouteLocation location=new RouteLocation(context(),found::add,said::add);
            if(!location.permitted()){location.start();assertTrue(found.isEmpty());assertEquals(java.util.List.of(R.string.route_location_permission),said);}
            location.stop();
        });
    }
    @Test public void lineAppearsOnlyWithAConnection(){
        onScreen(()->{
            for(boolean near:new boolean[]{false,true}){
                assertEquals("There is no line while the VPN is off",0,route(view(near,RouteSign.OFF,1,PHONE),0xfff0b05c));
                assertEquals(0,route(view(near,RouteSign.OFFLINE,1,PHONE),0xff97b7ab));assertEquals(0,route(view(near,RouteSign.UNFINISHED,1,PHONE),0xfff2917d));
                int whole=route(view(near,RouteSign.CONNECTED,1,PHONE),0xff84e6c8),dashes=route(view(near,RouteSign.CONNECTING,1,PHONE),0xfff0b05c),silent=route(view(near,RouteSign.SILENT,1,PHONE),0xfff0b05c),broken=route(view(near,RouteSign.FAILED,1,PHONE),0xfff2917d);
                assertEquals("The line is whole after the check",32,whole);
                for(int part:new int[]{dashes,silent,broken})assertTrue("The line is not whole: "+part,part>2&&part<32);
            }
        });
    }
    @Test public void everyStateHasItsOwnShapeAndWords(){
        onScreen(()->{
            for(boolean near:new boolean[]{false,true}){
                RouteSign[] signs=RouteSign.values();boolean[][] shapes=new boolean[signs.length][];java.util.Set<String> words=new java.util.HashSet<>();
                for(int i=0;i<signs.length;i++){
                    RouteMapView view=view(near,signs[i],1,PHONE);Bitmap image=render(view);int[] all=pixels(image);image.recycle();shapes[i]=new boolean[all.length];
                    for(int j=0;j<all.length;j++)shapes[i][j]=Color.luminance(all[j])>.3f;
                    assertTrue(signs[i].name(),words.add(view.getContentDescription().toString()));
                }
                for(int i=0;i<signs.length;i++)for(int j=i+1;j<signs.length;j++){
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
        });
    }
    /** Pictures for review; the time of drawing is written on them, because an emulator cannot stand for a real phone. */
    @Test public void picturesForReview(){
        onScreen(()->{
            RouteMapView globe=view(false,RouteSign.CONNECTED,1,PHONE),near=view(true,RouteSign.CONNECTED,1,PHONE);globe.layout(0,0,1080,1047);near.layout(0,0,1080,430);
            Bitmap page=Bitmap.createBitmap(1080,1047,Bitmap.Config.ARGB_8888);Canvas canvas=new Canvas(page);long started=SystemClock.elapsedRealtimeNanos();
            for(int i=0;i<60;i++){field(globe,"turn",new Globe.Turn(i*6,20));globe.draw(canvas);}
            float turning=(SystemClock.elapsedRealtimeNanos()-started)/60e6f;field(globe,"turn",null);
            started=SystemClock.elapsedRealtimeNanos();near.draw(canvas);float first=(SystemClock.elapsedRealtimeNanos()-started)/1e6f;
            started=SystemClock.elapsedRealtimeNanos();for(int i=0;i<60;i++)near.draw(canvas);float again=(SystemClock.elapsedRealtimeNanos()-started)/60e6f;
            for(RouteMapView view:new RouteMapView[]{globe,near}){
                Bitmap image=Bitmap.createBitmap(1080,view.getHeight()+60,Bitmap.Config.ARGB_8888);canvas=new Canvas(image);canvas.drawColor(0xff000000);view.draw(canvas);
                Paint paint=new Paint(Paint.ANTI_ALIAS_FLAG);paint.setColor(-1);paint.setTextSize(30);
                canvas.drawText(view==globe?String.format(Locale.ROOT,"API %d, without GPU: one turned frame %.1f ms",Build.VERSION.SDK_INT,turning):String.format(Locale.ROOT,"API %d, without GPU: first %.1f ms, then %.1f ms",Build.VERSION.SDK_INT,first,again),20,view.getHeight()+42,paint);
                save(image,view==globe?"route-globe.png":"route-near.png");image.recycle();
            }
            page.recycle();
        });
    }
}
