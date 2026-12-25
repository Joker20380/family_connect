package com.familyconnect.app;

import android.app.Activity;
import android.graphics.*;
import android.os.*;
import android.view.*;
import android.widget.*;
import androidx.test.platform.app.InstrumentationRegistry;
import androidx.test.runner.lifecycle.*;
import com.google.gson.*;
import java.io.*;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.Test;
import static org.junit.Assert.*;

/** Long synthetic history: no real contacts, messages or microphone. */
public class ChatScrollRuntimeTest {
    @org.junit.Before public void friendsVariantOnly(){
        org.junit.Assume.assumeTrue(InstrumentationRegistry.getInstrumentation().getTargetContext().getPackageName().endsWith(".friends"));
    }
    private JsonObject page(int count,String status){
        JsonObject page=new JsonObject();page.addProperty("offset",0);page.add("next_offset",JsonNull.INSTANCE);
        JsonArray messages=new JsonArray();
        for(int i=0;i<count;i++){JsonObject m=new JsonObject();m.addProperty("id","synthetic-"+i);m.addProperty("text","Сообщение "+i+"\nПроверка прокрутки истории");m.addProperty("outgoing",true);m.addProperty("timestamp",1789992000);m.addProperty("status",status);messages.add(m);}
        page.add("messages",messages);return page;
    }
    private Button submit(View view,String label){if(view instanceof Button&&label.equals(view.getContentDescription()))return (Button)view;
        if(view instanceof ViewGroup)for(int i=0;i<((ViewGroup)view).getChildCount();i++){Button button=submit(((ViewGroup)view).getChildAt(i),label);if(button!=null)return button;}return null;}
    @Test public void newMessageScrollsAfterLayoutAndStatusPreservesPosition()throws Exception{
        var ins=InstrumentationRegistry.getInstrumentation();var context=ins.getTargetContext();
        try(ParcelFileDescriptor cmd=ins.getUiAutomation().executeShellCommand("am start -W -n "+context.getPackageName()+"/com.familyconnect.app.FriendsActivity")){
            try(InputStream in=new FileInputStream(cmd.getFileDescriptor())){while(in.read()!=-1){}}
        }
        AtomicReference<Activity> activity=new AtomicReference<>();AtomicReference<ChatThreadView> view=new AtomicReference<>();
        ins.runOnMainSync(()->{for(Activity a:ActivityLifecycleMonitorRegistry.getInstance().getActivitiesInStage(Stage.RESUMED))activity.set(a);});assertNotNull(activity.get());
        ins.runOnMainSync(()->{
            LinearLayout root=new LinearLayout(context);root.setOrientation(LinearLayout.VERTICAL);root.setPadding(24,36,24,24);root.setBackgroundColor(TerminalUi.BACKGROUND);
            ChatThreadView thread=new ChatThreadView(context,"",v->{},v->{});view.set(thread);root.addView(thread,new LinearLayout.LayoutParams(-1,-1));activity.get().setContentView(root);
            Button send=submit(thread,context.getString(R.string.chat_send));assertNotNull(send);assertEquals(View.VISIBLE,send.getVisibility());assertFalse(send.isEnabled());
            thread.composer.setText("Текст");assertTrue(send.isEnabled());assertEquals(View.VISIBLE,thread.voice.getVisibility());thread.composer.setText("");assertEquals(View.VISIBLE,send.getVisibility());
            thread.show(page(30,"queued"),()->{},()->{});
        });
        ins.waitForIdleSync();SystemClock.sleep(150);
        ins.runOnMainSync(()->{assertFalse(view.get().history.canScrollVertically(1));view.get().history.scrollTo(0,0);assertTrue(view.get().history.canScrollVertically(1));view.get().revealLatest();view.get().show(page(31,"queued"),()->{},()->{});});
        ins.waitForIdleSync();SystemClock.sleep(150);
        ins.runOnMainSync(()->{assertFalse("New message must be visible after layout",view.get().history.canScrollVertically(1));view.get().history.scrollTo(0,80);view.get().show(page(31,"relayed"),()->{},()->{});});
        ins.waitForIdleSync();SystemClock.sleep(150);
        ins.runOnMainSync(()->{assertEquals("Delivery status must preserve reading position",80,view.get().history.getScrollY());view.get().revealLatest();view.get().show(page(31,"relayed"),()->{},()->{});});
        ins.waitForIdleSync();SystemClock.sleep(150);
        ins.runOnMainSync(()->{assertFalse("Explicit reveal also works without data changes",view.get().history.canScrollVertically(1));});
        AtomicReference<Bitmap> render=new AtomicReference<>();
        ins.runOnMainSync(()->{View root=(View)view.get().getParent();Bitmap bitmap=Bitmap.createBitmap(root.getWidth(),root.getHeight(),Bitmap.Config.ARGB_8888);root.draw(new Canvas(bitmap));render.set(bitmap);});
        try(ByteArrayOutputStream out=new ByteArrayOutputStream()){render.get().compress(Bitmap.CompressFormat.PNG,100,out);Bundle result=new Bundle();result.putString("fc_synthetic_render",android.util.Base64.encodeToString(out.toByteArray(),android.util.Base64.NO_WRAP));ins.sendStatus(0,result);}finally{render.get().recycle();}
    }
    /** Messages ``from`` to ``to`` of one long conversation, as the screen gives a window of it to the view. */
    private JsonObject window(int from,int to,boolean earlier,boolean later){
        JsonObject page=new JsonObject();page.addProperty("offset",earlier?1:0);if(later)page.addProperty("next_offset",1);else page.add("next_offset",JsonNull.INSTANCE);
        JsonArray messages=new JsonArray();
        for(int i=from;i<to;i++){JsonObject m=new JsonObject();m.addProperty("id","synthetic-"+i);m.addProperty("seq",i+1);m.addProperty("kind","text");m.addProperty("text","Сообщение "+i+"\nПроверка окна переписки");m.addProperty("outgoing",i%2==0);m.addProperty("timestamp",1789992000+i);m.addProperty("status",i%2==0?"delivered":"received");messages.add(m);}
        page.add("messages",messages);return page;
    }
    private View described(View view,String label){if(label.contentEquals(view.getContentDescription()==null?"":view.getContentDescription()))return view;
        if(view instanceof ViewGroup)for(int i=0;i<((ViewGroup)view).getChildCount();i++){View found=described(((ViewGroup)view).getChildAt(i),label);if(found!=null)return found;}return null;}
    @Test public void aWindowOfALongConversationKeepsThePlaceOfReadingAndTheBubblesThatDidNotChange()throws Exception{
        var ins=InstrumentationRegistry.getInstrumentation();var context=ins.getTargetContext();
        try(ParcelFileDescriptor cmd=ins.getUiAutomation().executeShellCommand("am start -W -n "+context.getPackageName()+"/com.familyconnect.app.FriendsActivity")){
            try(InputStream in=new FileInputStream(cmd.getFileDescriptor())){while(in.read()!=-1){}}
        }
        AtomicReference<Activity> activity=new AtomicReference<>();AtomicReference<ChatThreadView> view=new AtomicReference<>();
        AtomicReference<JsonObject> held=new AtomicReference<>(),opened=new AtomicReference<>(),edited=new AtomicReference<>();
        AtomicReference<View> bubble=new AtomicReference<>();AtomicReference<Integer> place=new AtomicReference<>();
        ins.runOnMainSync(()->{for(Activity a:ActivityLifecycleMonitorRegistry.getInstance().getActivitiesInStage(Stage.RESUMED))activity.set(a);});assertNotNull(activity.get());
        ins.runOnMainSync(()->{
            LinearLayout root=new LinearLayout(context);root.setOrientation(LinearLayout.VERTICAL);root.setPadding(24,36,24,24);root.setBackgroundColor(TerminalUi.BACKGROUND);
            ChatThreadView thread=new ChatThreadView(context,"",v->{},v->{});view.set(thread);thread.messageMenu=held::set;thread.openFile=opened::set;thread.editMessage=edited::set;
            root.addView(thread,new LinearLayout.LayoutParams(-1,-1));activity.get().setContentView(root);
            thread.show(window(40,70,true,false),()->{},()->{});
        });
        ins.waitForIdleSync();SystemClock.sleep(150);
        // The person goes to the top and asks for earlier messages: thirty more come above what they read.
        ins.runOnMainSync(()->{
            ScrollView history=view.get().history;LinearLayout list=(LinearLayout)history.getChildAt(0);
            assertFalse("A conversation opens at its newest message",history.canScrollVertically(1));
            assertEquals(31,list.getChildCount());
            history.scrollTo(0,0);assertTrue(history.canScrollVertically(1));
            bubble.set(list.getChildAt(1));place.set(bubble.get().getTop()-history.getScrollY());
            view.get().show(window(10,70,true,false),()->{},()->{});
        });
        ins.waitForIdleSync();SystemClock.sleep(150);
        ins.runOnMainSync(()->{
            ScrollView history=view.get().history;LinearLayout list=(LinearLayout)history.getChildAt(0);
            assertEquals(61,list.getChildCount());
            assertSame("A message that did not change keeps its bubble",bubble.get(),list.getChildAt(31));
            assertEquals("Earlier messages must not move what the person reads",place.get().intValue(),bubble.get().getTop()-history.getScrollY());
            assertTrue(history.getScrollY()>0);
            // The same messages in a window that does not reach the newest one: "Next 50" stands below them.
            view.get().show(window(10,70,true,true),()->{},()->{});
        });
        ins.waitForIdleSync();SystemClock.sleep(150);
        // At the very end the person asks for later messages: the window lets its oldest go and takes thirty newer.
        ins.runOnMainSync(()->{
            ScrollView history=view.get().history;LinearLayout list=(LinearLayout)history.getChildAt(0);
            assertEquals(62,list.getChildCount());
            assertEquals("Adding the button must not move what the person reads",place.get().intValue(),bubble.get().getTop()-history.getScrollY());
            history.scrollTo(0,list.getHeight());assertFalse(history.canScrollVertically(1));
            bubble.set(list.getChildAt(60));place.set(bubble.get().getTop()-history.getScrollY());
            view.get().show(window(40,100,true,false),()->{},()->{});
        });
        ins.waitForIdleSync();SystemClock.sleep(150);
        ins.runOnMainSync(()->{
            ScrollView history=view.get().history;LinearLayout list=(LinearLayout)history.getChildAt(0);
            assertEquals(61,list.getChildCount());
            assertSame(bubble.get(),list.getChildAt(30));
            assertEquals("After Next 50 the person reads on from where they were",place.get().intValue(),bubble.get().getTop()-history.getScrollY());
            assertTrue("The list must not jump to its new end",history.canScrollVertically(1));
            // A file is opened by a tap on its line; a long press on any message opens the list of what can be done.
            JsonObject page=window(98,100,false,false);
            JsonObject file=new JsonObject();file.addProperty("id","synthetic-file");file.addProperty("seq",101);file.addProperty("kind","file");file.addProperty("name","report.pdf");file.addProperty("size",2048);file.addProperty("text","");file.addProperty("outgoing",false);file.addProperty("timestamp",1789992100);file.addProperty("status","received");
            page.getAsJsonArray("messages").add(file);
            View kept=list.getChildAt(59);
            view.get().show(page,()->{},()->{});
            assertEquals(3,list.getChildCount());
            assertSame("A message that stays in a shorter list keeps its bubble too",kept,list.getChildAt(0));
            View line=described(list.getChildAt(2),context.getString(R.string.chat_file_save)+": report.pdf");
            assertNotNull(line);assertTrue(((TextView)line).getText().toString().contains("report.pdf"));
            assertTrue(line.performClick());assertEquals("synthetic-file",opened.get().get("id").getAsString());
            assertTrue(list.getChildAt(2).performLongClick());assertEquals("synthetic-file",held.get().get("id").getAsString());
            // Where the screen gives such a list, a long press on one's own text opens it and not the editor.
            held.set(null);assertTrue(list.getChildAt(0).performLongClick());assertEquals("synthetic-98",held.get().get("id").getAsString());assertNull(edited.get());
        });
    }
}
