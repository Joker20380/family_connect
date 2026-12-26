package com.familyconnect.app;

import android.app.Instrumentation;
import android.content.Context;
import android.content.res.Configuration;
import android.content.res.Resources;
import android.graphics.Rect;
import android.os.SystemClock;
import android.util.DisplayMetrics;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.TextView;
import androidx.test.core.app.ActivityScenario;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;
import static org.junit.Assert.*;
import static org.junit.Assume.assumeFalse;
import static org.junit.Assume.assumeTrue;

/** «Options» of the chats on every phone. The pages are only shown: without a profile there is nobody to write to and nothing is exchanged. */
@RunWith(AndroidJUnit4.class)
public class ChatMenuRuntimeTest {
    private final Instrumentation instrument=InstrumentationRegistry.getInstrumentation();
    private final Context context=instrument.getTargetContext();
    @Before public void disposableFriendsOnly()throws Exception{
        assumeTrue(context.getPackageName().endsWith(".friends"));
        // The messenger answers only on a worker thread.
        assumeFalse("Disposable device without a messenger profile required",ChatRuntime.WORKER.submit(()->ChatLocalAndroid.hasState(context)).get());
    }
    private static void shell(ChatActivity activity,String title,Runnable back,Runnable menu){
        try{Method shell=ChatActivity.class.getDeclaredMethod("shell",String.class,Runnable.class,Runnable.class);shell.setAccessible(true);shell.invoke(activity,title,back,menu);}catch(ReflectiveOperationException failure){throw new AssertionError(failure);}
    }
    private static boolean busy(ChatActivity activity){
        try{Field busy=ChatActivity.class.getDeclaredField("busy");busy.setAccessible(true);return busy.getBoolean(activity);}catch(ReflectiveOperationException failure){throw new AssertionError(failure);}
    }
    private static View page(ChatActivity activity){return ((ViewGroup)activity.findViewById(android.R.id.content)).getChildAt(0);}
    private static void texts(View view,String words,List<TextView> found){
        if(view.getVisibility()!=View.VISIBLE)return;
        if(view instanceof TextView&&words.contentEquals(((TextView)view).getText()))found.add((TextView)view);
        if(view instanceof ViewGroup)for(int index=0;index<((ViewGroup)view).getChildCount();index++)texts(((ViewGroup)view).getChildAt(index),words,found);
    }
    private interface Look{void at(ChatActivity activity);}
    /** Shows the real screen in another size, font and language, which live only in the memory of this screen. */
    @SuppressWarnings("deprecation") private static void as(ChatActivity activity,String language,float font,int[] window,Look look){
        Resources resources=activity.getResources();Configuration real=new Configuration(resources.getConfiguration()),phone=new Configuration(real);DisplayMetrics screen=new DisplayMetrics(),metrics=new DisplayMetrics();screen.setTo(resources.getDisplayMetrics());metrics.setTo(screen);
        phone.setLocale(Locale.forLanguageTag(language));phone.fontScale=font;phone.densityDpi=320;phone.screenWidthDp=window[0];phone.screenHeightDp=window[1];phone.orientation=window[0]>window[1]?Configuration.ORIENTATION_LANDSCAPE:Configuration.ORIENTATION_PORTRAIT;
        metrics.densityDpi=320;metrics.density=2;metrics.scaledDensity=2*font;metrics.widthPixels=window[0]*2;metrics.heightPixels=window[1]*2;
        try{resources.updateConfiguration(phone,metrics);look.at(activity);HomeViewsRuntimeTest.show(page(activity),activity,window[0],window[1]);}finally{resources.updateConfiguration(real,screen);}
    }
    @Test public void theMenuIsWithinReachOnEveryPhone(){
        try(ActivityScenario<ChatActivity> scenario=ActivityScenario.launch(ChatActivity.class)){
            // The screen first asks whether there is a profile, and then opens its start page by itself.
            AtomicBoolean asking=new AtomicBoolean(true);long until=SystemClock.uptimeMillis()+15000;
            while(asking.get()&&SystemClock.uptimeMillis()<until){SystemClock.sleep(100);instrument.waitForIdleSync();scenario.onActivity(activity->asking.set(busy(activity)));}
            assertFalse("The messenger did not open within 15 seconds",asking.get());
            // The list of the chats has its menu in the header, a conversation has it beside the name.
            for(boolean list:new boolean[]{true,false})for(String language:new String[]{"ru","en"})for(float font:new float[]{1,2})for(int[] window:HomeViewsRuntimeTest.WINDOWS){
                String name=(list?"list ":"conversation ")+language+" "+window[0]+"x"+window[1]+" font "+font;AtomicInteger opened=new AtomicInteger();
                scenario.onActivity(activity->as(activity,language,font,window,screen->shell(screen,list?screen.getString(R.string.dashboard_chats):"Проверка",list?null:()->{},opened::incrementAndGet)));
                // A low window puts the header away only after it has been measured.
                instrument.waitForIdleSync();
                scenario.onActivity(activity->as(activity,language,font,window,screen->{
                    View page=page(screen);HomeViewsRuntimeTest.show(page,screen,window[0],window[1]);List<TextView> menus=new ArrayList<>(),titles=new ArrayList<>();
                    texts(page,screen.getString(R.string.chat_menu),menus);assertEquals(name+": one menu",1,menus.size());TextView menu=menus.get(0);assertTrue(name,menu instanceof Button);
                    Rect place=new Rect(0,0,menu.getWidth(),menu.getHeight());((ViewGroup)page).offsetDescendantRectToMyCoords(menu,place);int least=TerminalUi.dp(screen,48);
                    assertTrue(name+": the menu is on the screen: "+place,place.left>=0&&place.top>=0&&place.right<=page.getWidth()&&place.bottom<=page.getHeight());assertTrue(name+": the menu is large enough for a finger: "+place,place.width()>=least&&place.height()>=least);
                    HomeViewsRuntimeTest.whole(name,menu,page);assertTrue(menu.performClick());assertEquals(name+": a tap opens the menu",1,opened.get());
                    // The word «Chats» stands once at the top and once in the bottom menu.
                    texts(page,screen.getString(R.string.dashboard_chats),titles);if(list)assertEquals(name+": the title is not repeated",2,titles.size());
                }));
            }
        }
    }
}
