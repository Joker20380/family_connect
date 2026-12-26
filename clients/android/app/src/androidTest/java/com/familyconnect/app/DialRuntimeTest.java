package com.familyconnect.app;
import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Color;
import android.view.MotionEvent;
import android.os.SystemClock;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;
import org.junit.Test;
import org.junit.runner.RunWith;
import java.io.File;
import java.io.FileOutputStream;
import java.util.concurrent.atomic.AtomicInteger;
import static org.junit.Assert.*;

@RunWith(AndroidJUnit4.class)
public class DialRuntimeTest {
    private void touch(TerminalUi.Dial dial,float x,float y){
        long now=SystemClock.uptimeMillis();
        MotionEvent down=MotionEvent.obtain(now,now,MotionEvent.ACTION_DOWN,x,y,0);
        MotionEvent up=MotionEvent.obtain(now,now+30,MotionEvent.ACTION_UP,x,y,0);
        dial.dispatchTouchEvent(down);dial.dispatchTouchEvent(up);down.recycle();up.recycle();
    }
    private void draw(TerminalUi.Dial dial,Bitmap image){Canvas canvas=new Canvas(image);canvas.drawColor(TerminalUi.BACKGROUND);dial.draw(canvas);}
    private static boolean alike(int color,int other){return Math.abs(Color.red(color)-Color.red(other))+Math.abs(Color.green(color)-Color.green(other))+Math.abs(Color.blue(color)-Color.blue(other))<60;}
    /** The colour in the middle of each section, clockwise from the top. */
    private int[] sections(TerminalUi.Dial dial){
        Bitmap image=Bitmap.createBitmap(720,720,Bitmap.Config.ARGB_8888);draw(dial,image);int[] found=new int[Wheel.SECTIONS];
        for(int index=0;index<found.length;index++){float angle=-90+index*Wheel.STEP+Wheel.WIDE/2,radius=Wheel.fitting(720);found[index]=image.getPixel(Math.round(360+radius*Wheel.cos(angle)),Math.round(360+radius*Wheel.sin(angle)));}
        image.recycle();return found;
    }
    /** The whole circle is a hundred percent: the taken sections are green, from 85 % on orange, and nothing is lit without a server. */
    @Test public void theLoadOfTheServerLiesOnTheRing(){
        InstrumentationRegistry.getInstrumentation().runOnMainSync(()->{
            Context c=InstrumentationRegistry.getInstrumentation().getTargetContext();
            for(boolean simple:new boolean[]{false,true}){
                TerminalUi.Dial dial=new TerminalUi.Dial(c,simple);dial.setMotion(false);dial.layout(0,0,720,720);
                int[][] loads={{0,0},{1,1},{34,22},{84,54},{85,55},{100,64}};
                for(HomeState state:new HomeState[]{HomeState.OFF,HomeState.CONNECTED,HomeState.SILENT,HomeState.FAILED})for(int[] load:loads){
                    dial.show("off",state);dial.load(ServerLoadPresentation.from(new ServerLoad("nl-amsterdam-1",1000,load[0],9,7,(double)load[0],true),"nl-amsterdam-1",1000,true));
                    assertEquals(load[1],dial.lit());int[] ring=sections(dial);
                    for(int index=0;index<ring.length;index++)for(boolean hot:new boolean[]{false,true})
                        assertEquals(state+" "+load[0]+" %, section "+index+(hot?" orange":" green"),index<load[1]&&hot==load[0]>84,alike(ring[index],hot?0xffffa34d:0xff59d69d));
                }
                // Without a network or without access there is no server to speak about.
                for(HomeState state:new HomeState[]{HomeState.OFFLINE,HomeState.CLOSED,HomeState.ASKING}){
                    dial.show("off",state);for(int color:sections(dial))assertFalse(state+" shows a load",alike(color,0xffffa34d)||alike(color,0xff59d69d));
                }
                dial.show("off",HomeState.OFF);dial.load(ServerLoadPresentation.from(null,"nl-amsterdam-1",1000,true));assertEquals("Unknown is not lit",0,dial.lit());
                for(int color:sections(dial))assertFalse(alike(color,0xffffa34d)||alike(color,0xff59d69d));
            }
        });
    }
    @Test public void dialDrawsRealStatesAndDispatchesOnlyEnabledCenterClicks(){
        InstrumentationRegistry.getInstrumentation().runOnMainSync(()->{
            Context c=InstrumentationRegistry.getInstrumentation().getTargetContext();
            TerminalUi.Dial dial=new TerminalUi.Dial(c);dial.setMotion(false);dial.layout(0,0,720,720);
            AtomicInteger calls=new AtomicInteger();dial.setOnClickListener(v->calls.incrementAndGet());
            assertEquals(android.widget.Button.class.getName(),dial.getAccessibilityClassName());
            assertTrue(dial.performClick());assertEquals(1,calls.get());
            touch(dial,1,1);assertEquals("Corners must not toggle VPN",1,calls.get());
            dial.setEnabled(false);touch(dial,360,360);assertEquals("Disabled dial cannot connect",1,calls.get());dial.setEnabled(true);
            Bitmap off=Bitmap.createBitmap(720,720,Bitmap.Config.ARGB_8888);draw(dial,off);
            dial.update("on","ok");assertEquals(c.getString(R.string.disconnect),dial.getContentDescription());
            Bitmap on=Bitmap.createBitmap(720,720,Bitmap.Config.ARGB_8888);draw(dial,on);assertFalse(off.sameAs(on));
            Bitmap repeat=Bitmap.createBitmap(720,720,Bitmap.Config.ARGB_8888);draw(dial,repeat);assertTrue("Disabled motion stays still",on.sameAs(repeat));
            File folder=c.getExternalFilesDir("ui-acceptance");assertNotNull(folder);
            try(FileOutputStream a=new FileOutputStream(new File(folder,"dial-reference-on.png"));FileOutputStream b=new FileOutputStream(new File(folder,"dial-reference-off.png"))){on.compress(Bitmap.CompressFormat.PNG,100,a);off.compress(Bitmap.CompressFormat.PNG,100,b);}
            catch(Exception e){throw new AssertionError(e);}
            finally{off.recycle();on.recycle();repeat.recycle();}
        });
    }
}
