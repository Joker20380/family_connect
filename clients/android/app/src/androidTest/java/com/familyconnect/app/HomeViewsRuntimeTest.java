package com.familyconnect.app;

import android.app.Activity;
import android.app.Instrumentation;
import android.content.Context;
import android.content.SharedPreferences;
import android.content.res.Configuration;
import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Rect;
import android.os.SystemClock;
import android.view.ContextThemeWrapper;
import android.view.View;
import android.view.ViewGroup;
import android.view.accessibility.AccessibilityNodeInfo;
import android.widget.BaseAdapter;
import android.widget.ScrollView;
import android.widget.Spinner;
import android.widget.TextView;
import androidx.test.core.app.ActivityScenario;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;
import java.io.File;
import java.io.FileOutputStream;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;
import static org.junit.Assert.*;
import static org.junit.Assume.assumeFalse;
import static org.junit.Assume.assumeTrue;

/** Both modes of the main screen on small and large phones, with usual and with very large text. Every state is only shown: nothing connects and nothing is sent. */
@RunWith(AndroidJUnit4.class)
public class HomeViewsRuntimeTest {
    static final int[][] WINDOWS={{320,512},{320,640},{360,640},{360,800},{411,731},{640,320},{800,360}};
    private final Instrumentation instrument=InstrumentationRegistry.getInstrumentation();
    @Before public void friendsVariantOnly(){assumeTrue(instrument.getTargetContext().getPackageName().endsWith(".friends"));}

    private Context phone(String language,float font,int width,int height){
        Context app=instrument.getTargetContext();Configuration configuration=new Configuration(app.getResources().getConfiguration());
        configuration.setLocale(Locale.forLanguageTag(language));configuration.fontScale=font;configuration.densityDpi=320;configuration.screenWidthDp=width;configuration.screenHeightDp=height;
        configuration.orientation=width>height?Configuration.ORIENTATION_LANDSCAPE:Configuration.ORIENTATION_PORTRAIT;
        return new ContextThemeWrapper(app.createConfigurationContext(configuration),app.getApplicationInfo().theme);
    }
    private static Rect place(View view,View parent){Rect place=new Rect(0,0,view.getWidth(),view.getHeight());if(view!=parent)((ViewGroup)parent).offsetDescendantRectToMyCoords(view,place);return place;}
    /** Every text is whole and every control lies inside the page, is large enough for a finger and has a name for TalkBack. */
    static void whole(String name,View view,View page){
        if(view.getVisibility()!=View.VISIBLE)return;
        String what=name+": "+view.getClass().getSimpleName();Rect place=place(view,page);
        assertTrue(what+" leaves the page: "+place+" of "+page.getWidth(),place.left>=0&&place.right<=page.getWidth());
        if(view instanceof TextView&&((TextView)view).length()>0&&view.getWidth()>0){
            TextView text=(TextView)view;what+=" «"+text.getText()+"»";assertNotNull(what,text.getLayout());
            assertTrue(what+" is cut in height",text.getLayout().getHeight()<=text.getHeight()-text.getCompoundPaddingTop()-text.getCompoundPaddingBottom());
            int room=text.getWidth()-text.getCompoundPaddingLeft()-text.getCompoundPaddingRight();
            for(int line=0;line<text.getLineCount();line++){
                assertEquals(what+" is shortened",0,text.getLayout().getEllipsisCount(line));assertTrue(what+" is wider than its place",text.getLayout().getLineMax(line)<=room+1);
                // A word that is longer than the line is torn apart by Android.
                if(line>0){char last=text.getText().charAt(text.getLayout().getLineStart(line)-1);assertTrue(what+": a word is torn apart before line "+(line+1)+" in "+room+" px",Character.isWhitespace(last)||last=='-'||last=='/');}
            }
        }
        if(view.isClickable()){
            float least=48*view.getResources().getDisplayMetrics().density-1;
            assertTrue(what+" is too small for a finger: "+place.width()+"x"+place.height(),place.width()>=least&&place.height()>=least);
            assertTrue(what+" has no name",named(view));
        }
        if(view instanceof ScrollView){for(int index=0;index<((ViewGroup)view).getChildCount();index++){View inside=((ViewGroup)view).getChildAt(index);whole(name,inside,inside);}return;}
        if(view instanceof ViewGroup)for(int index=0;index<((ViewGroup)view).getChildCount();index++)whole(name,((ViewGroup)view).getChildAt(index),page);
    }
    private static boolean named(View view){
        if(view.getContentDescription()!=null&&view.getContentDescription().length()>0||view instanceof TextView&&((TextView)view).length()>0)return true;
        // TalkBack reads the hint of an empty field for writing.
        if(view instanceof android.widget.EditText&&((TextView)view).getHint()!=null&&((TextView)view).getHint().length()>0)return true;
        if(view instanceof ViewGroup)for(int index=0;index<((ViewGroup)view).getChildCount();index++)if(named(((ViewGroup)view).getChildAt(index)))return true;
        return false;
    }
    private static void apart(String name,View... blocks){
        List<View> shown=new ArrayList<>();for(View block:blocks)if(block.getVisibility()==View.VISIBLE)shown.add(block);
        for(int first=0;first<shown.size();first++)for(int second=first+1;second<shown.size();second++){
            View one=shown.get(first),two=shown.get(second);Rect a=place(one,(View)one.getParent()),b=place(two,(View)two.getParent());
            // Neighbouring frames share one line.
            a.inset(2,2);b.inset(2,2);assertFalse(name+": "+one.getClass().getSimpleName()+" "+a+" lies on "+two.getClass().getSimpleName()+" "+b,Rect.intersects(a,b));
        }
    }
    /** Neither the load nor the switch lies on the wheel: its drawing is round and leaves the corners of its square free. */
    private static void beside(String name,TerminalUi.Dial dial,View page,LoadLine load,ModeSwitch mode){
        float density=dial.getResources().getDisplayMetrics().density,ring=((Float)part(dial,"radius"))*density;Rect wheel=place(dial,page);
        // Both captions look the same in both modes and never get smaller than usual text.
        for(TextView text:new TextView[]{load.name,load.value})assertEquals(name+": letters of one size",mode.caption.getTextSize(),text.getTextSize(),.01f);
        assertTrue(name+": small letters "+mode.caption.getTextSize(),mode.caption.getTextSize()>=12*density-.5f);
        assertTrue(name+": the wheel leaves its place",2*ring*Wheel.REACH<=dial.getWidth());
        List<View> words=new ArrayList<>();if(load.getVisibility()==View.VISIBLE){words.add(load.name);words.add(load.value);}for(int index=0;index<mode.getChildCount();index++)words.add(mode.getChildAt(index));
        for(View word:words){Rect at=place(word,page);assertTrue(name+": "+at+" lies on the wheel "+wheel,far(wheel,at)>=1.18f*ring);}
        // A finger beside the switch still reaches the button: only the outer lines may lie under the place for the finger.
        assertTrue(name+": the switch covers the button",far(wheel,place(mode,page))>=.98f*ring);
    }
    /** From the middle of the wheel to the nearest point of a rectangle. */
    private static double far(Rect wheel,Rect other){return Math.hypot(Math.max(0,Math.max(other.left-wheel.exactCenterX(),wheel.exactCenterX()-other.right)),Math.max(0,Math.max(other.top-wheel.exactCenterY(),wheel.exactCenterY()-other.bottom)));}
    private static ServerLoadPresentation load(Context phone,double percent){
        ServerLoad sample=new ServerLoad("nl-amsterdam-1",1000,percent,9,7,percent,true);return ServerLoadPresentation.from(sample,"nl-amsterdam-1",1000,phone.getResources().getConfiguration().getLocales().get(0).getLanguage().equals("ru"));
    }
    static void show(View view,Context phone,int width,int height){
        float density=phone.getResources().getDisplayMetrics().density;width=Math.round(width*density);height=Math.round(height*density);
        for(int pass=0;pass<2;pass++){view.measure(View.MeasureSpec.makeMeasureSpec(width,View.MeasureSpec.EXACTLY),View.MeasureSpec.makeMeasureSpec(height,View.MeasureSpec.EXACTLY));view.layout(0,0,width,height);}
    }
    private static Spinner choice(Context context,int caption,int name){
        Spinner choice=new Spinner(context,Spinner.MODE_DIALOG);choice.setBackground(null);choice.setPadding(0,0,0,0);choice.setContentDescription(context.getString(caption));
        choice.setAdapter(new BaseAdapter(){
            public int getCount(){return 1;}public Object getItem(int position){return "";}public long getItemId(int position){return position;}
            public View getView(int position,View recycled,ViewGroup parent){return ServerRow.field(parent,recycled,caption,TerminalUi.MUTED,context.getString(name));}
        });
        return choice;
    }
    private interface Look{void at(String name,Context phone,int width,int height);}
    /** One phone at a time, so that a slow device can answer Android in between. */
    private void everyPhone(Look look){
        for(String language:new String[]{"ru","en"})for(float font:new float[]{1,1.3f,2})for(int[] window:WINDOWS)
            instrument.runOnMainSync(()->look.at(language+" "+window[0]+"x"+window[1]+" font "+font,phone(language,font,window[0],window[1]),window[0],window[1]));
    }
    @Test public void everyStateOfTheFullViewIsReadableOnEveryPhone(){
        everyPhone((name,phone,width,height)->{
            NetworkReadings readings=new NetworkReadings();readings.accept(NetworkReadings.Kind.MOBILE,-104,true,1000,0,0);readings.accept(NetworkReadings.Kind.MOBILE,-104,true,2000,1024*1900,1024*88);
            LiveNetworkPanel panel=new LiveNetworkPanel(phone,readings);panel.selectors(choice(phone,R.string.pick_server,R.string.gateway_amsterdam_2),choice(phone,R.string.pick_method_other,R.string.method_auto));
            HomeFull full=new HomeFull(phone,new TerminalUi.Dial(phone),panel,new RouteMapView(phone),()->{});boolean aside=width>height,usual=phone.getResources().getConfiguration().fontScale==1;int room=0;float density=phone.getResources().getDisplayMetrics().density;
            full.load.show(load(phone,100));full.dial.load(load(phone,100));assertEquals("The full circle is a hundred percent",Wheel.SECTIONS,full.dial.lit());
            for(HomeState state:HomeState.values())for(String message:new String[]{"",phone.getString(R.string.gateway_mesh_unavailable)}){
                String look=name+" "+state;full.show(state);full.dial.show("off",state);full.state.detail.setText(message);
                full.state.note(state.broken()?phone.getString(R.string.brief_config_invalid):state==HomeState.CONNECTED?phone.getString(state.note,"TCP REALITY"):phone.getString(state.note),state.broken()?R.string.what_happened:0,state.broken()?()->{}:null);
                show(full,phone,width-(aside?112:24),height-(aside?20:76));whole(look,full,full);apart(look,full.head,full.dial,full.state,panel,full.map);apart(look,full.load,full.mode);apart(look,full.head,full.load);
                assertEquals(look,state.open(),panel.getVisibility()==View.VISIBLE);assertEquals(look,state.open(),full.load.getVisibility()==View.VISIBLE);assertEquals(look,View.VISIBLE,full.mode.getVisibility());
                beside(look,full.dial,(View)full.dial.getParent(),full.load,full.mode);
                // The wheel does not jump when the state changes.
                if(state.open()&&message.isEmpty()){if(room==0)room=full.dial.getWidth();assertEquals(look,room,full.dial.getWidth(),1);}
                assertTrue(look,full.dial.getWidth()>=Math.min(220,Math.min(width,height)-90)*density);
                // An ordinary phone shows the wheel, the readings and the map at once.
                if(usual&&!aside&&height>=720&&message.isEmpty())assertTrue(look+": the page is higher than the window",full.getChildAt(0).getHeight()<=full.getHeight());
            }
        });
    }
    @Test public void everyStateOfTheSimpleViewIsReadableOnEveryPhone(){
        everyPhone((name,phone,width,height)->{
            HomeSimple easy=new HomeSimple(phone,new TerminalUi.Dial(phone,true),()->{});boolean aside=width>height;int room=0;float density=phone.getResources().getDisplayMetrics().density;
            String[] servers={phone.getString(R.string.gateway_russia),phone.getString(R.string.gateway_amsterdam_1),phone.getString(R.string.gateway_amsterdam_2)},places={phone.getString(R.string.gateway_russia),phone.getString(R.string.gateway_netherlands),phone.getString(R.string.gateway_netherlands)};
            String[] methods={phone.getString(R.string.method_auto),"AWG 3.1","TCP REALITY","MESH"},notes={phone.getString(R.string.method_auto_note),phone.getString(R.string.method_awg_note),phone.getString(R.string.method_tcp_note),phone.getString(R.string.method_mesh_note)};
            easy.server.fill(servers,places,1,at->{});easy.method.fill(methods,notes,0,at->{});easy.load.show(load(phone,100));easy.dial.load(load(phone,100));
            for(HomeState state:HomeState.values())for(String message:new String[]{"",phone.getString(R.string.friends_invite_hint)}){
                String look=name+" "+state;easy.show(state,"nl-amsterdam-1","TCP REALITY",false);easy.dial.show("off",state);easy.detail.setText(message);
                show(easy,phone,width-24,height-(aside?32:20));whole(look,easy,easy);View words=message.isEmpty()?easy.hint:easy.detail;apart(look,easy.head,easy.dial,easy.title,words);apart(look,easy.load,easy.mode);apart(look,easy.head,easy.load);
                ScrollView page=(ScrollView)easy.dial.getParent().getParent();View body=page.getChildAt(0);beside(look,easy.dial,body,easy.load,easy.mode);assertEquals(look,View.VISIBLE,easy.mode.getVisibility());
                for(View part:new View[]{easy.server,easy.method,easy.load})assertEquals(look+": without access there is nothing to choose and nothing to measure",state.open(),part.getVisibility()==View.VISIBLE);
                if(state.open()){
                    apart(look,easy.server,easy.method);assertTrue(look+": both choices stand at the bottom",easy.getHeight()-easy.method.getBottom()<=16*density&&easy.method.getTop()>=easy.server.getTop()&&easy.method.getTop()<=easy.server.getBottom());
                    int more=body.getHeight()-page.getHeight();assertTrue(look+": the words must not stay behind the choice",words.getRight()<=easy.server.getLeft()||words.getBottom()-Math.max(0,more)<=easy.server.getTop()+2);
                }
                if(state.open()&&message.isEmpty()){if(room==0)room=easy.dial.getWidth();assertEquals(look,room,easy.dial.getWidth(),1);}
                if(!state.open())continue;
                for(HomeSimple.Field field:new HomeSimple.Field[]{easy.server,easy.method}){
                    field.performClick();assertTrue(look,field.open());show(easy,phone,width-24,height-(aside?32:20));whole(look+" list",easy,easy);
                    View list=(View)part(field,"list");assertTrue(look+": the list is not whole: "+list.getTop(),list.getTop()>=0&&list.getBottom()<=field.getTop()+density+1);
                    assertFalse(look+": one list at a time",easy.server.open()&&easy.method.open());easy.close();assertFalse(easy.open());
                }
            }
        });
    }
    static Object part(Object owner,String name){
        try{java.lang.reflect.Field field=owner.getClass().getDeclaredField(name);field.setAccessible(true);return field.get(owner);}catch(ReflectiveOperationException failure){throw new AssertionError(failure);}
    }
    /** The CI device has no access. Shows the screen of a person who has it; nothing is saved or sent. */
    static void withAccess(FriendsActivity activity){
        try{
            java.lang.reflect.Field access=FriendsActivity.class.getDeclaredField("access");access.setAccessible(true);access.setBoolean(activity,true);
            java.lang.reflect.Method render=FriendsActivity.class.getDeclaredMethod("render");render.setAccessible(true);render.invoke(activity);
        }catch(ReflectiveOperationException failure){throw new AssertionError(failure);}
    }
    private void settle(){instrument.waitForIdleSync();SystemClock.sleep(250);instrument.waitForIdleSync();}
    /** The knob slides first, then the other mode opens. */
    private void slide(){instrument.waitForIdleSync();SystemClock.sleep(500);instrument.waitForIdleSync();}
    private static void switched(ModeSwitch mode,boolean on){
        AccessibilityNodeInfo info=AccessibilityNodeInfo.obtain();mode.onInitializeAccessibilityNodeInfo(info);assertTrue(info.isCheckable());assertEquals("The switch is on in the simple mode only",on,info.isChecked());
        assertEquals(android.widget.Switch.class.getName(),info.getClassName().toString());assertEquals(mode.getContext().getString(R.string.view_simple),mode.getContentDescription().toString());
    }
    /** Where a server stands in the list; the list itself may grow. */
    private static int place(String server){int index=java.util.Arrays.asList(GatewayPicker.targets("auto")).indexOf(server);assertTrue(server,index>=0);return index;}
    private static ViewGroup chosen(HomeSimple.Field field,int count,int at){
        ViewGroup rows=(ViewGroup)part(field,"rows");assertEquals(count,rows.getChildCount());
        for(int index=0;index<count;index++){AccessibilityNodeInfo info=AccessibilityNodeInfo.obtain();rows.getChildAt(index).onInitializeAccessibilityNodeInfo(info);assertEquals("TalkBack says which one is chosen",index==at,info.isChecked());}
        return rows;
    }
    static void save(Activity activity,View view,String name){
        Bitmap image=Bitmap.createBitmap(view.getWidth(),view.getHeight(),Bitmap.Config.ARGB_8888);view.draw(new Canvas(image));File folder=activity.getExternalFilesDir("ui-acceptance");assertNotNull(folder);
        try(FileOutputStream out=new FileOutputStream(new File(folder,name))){assertTrue(image.compress(Bitmap.CompressFormat.PNG,100,out));}catch(Exception failure){throw new AssertionError("Could not save UI rendering",failure);}finally{image.recycle();}
    }
    @Test public void theSwitchChangesTheViewIsRememberedAndNeverConnects(){
        assumeTrue("true".equals(InstrumentationRegistry.getArguments().getString("fcInvitationCi")));
        SharedPreferences preferences=instrument.getTargetContext().getSharedPreferences(FriendsActivity.class.getName(),0);
        assumeFalse("Disposable unactivated CI device required",preferences.getBoolean("activated",false));assertEquals("off",ConnectionService.status);
        long session=ConnectionService.sessionId;String[] keys={"country","gateway_id","transport"};String[] saved=new String[keys.length];for(int index=0;index<keys.length;index++)saved[index]=preferences.getString(keys[index],null);boolean view=preferences.getBoolean("simple_view",false);
        try{
            assertTrue(preferences.edit().putString("country","nl").putString("gateway_id","nl-amsterdam-1").putString("transport","auto").remove("simple_view").commit());
            try(ActivityScenario<FriendsActivity> scenario=ActivityScenario.launch(FriendsActivity.class)){
                scenario.onActivity(HomeViewsRuntimeTest::withAccess);settle();
                scenario.onActivity(activity->{
                    HomeFull full=(HomeFull)part(activity,"full");assertNotNull("The view with the readings opens first",full);
                    switched(full.mode,false);full.mode.performClick();full.mode.performClick();
                });slide();
                scenario.onActivity(activity->{
                    HomeSimple easy=(HomeSimple)part(activity,"easy");assertNotNull(easy);assertNull(part(activity,"full"));assertTrue(preferences.getBoolean("simple_view",false));assertTrue(easy.isShown());switched(easy.mode,true);
                    assertNull("One button and no sections",activity.getWindow().getDecorView().findViewWithTag("exit_navigation"));assertFalse("A tap on the words leads nowhere",easy.title.hasOnClickListeners());
                    save(activity,easy.getRootView(),"home-simple.png");
                });
                scenario.recreate();settle();scenario.onActivity(HomeViewsRuntimeTest::withAccess);settle();
                scenario.onActivity(activity->{
                    HomeSimple easy=(HomeSimple)part(activity,"easy");assertNotNull("The view is remembered",easy);
                    assertTrue(easy.server.getContentDescription().toString().contains(activity.getString(R.string.gateway_amsterdam_1)));assertTrue(easy.method.getContentDescription().toString().contains(activity.getString(R.string.method_auto)));
                    for(HomeSimple.Field field:new HomeSimple.Field[]{easy.server,easy.method}){
                        assertTrue(field.isShown()&&field.isEnabled());assertTrue(field.getContentDescription().toString().contains(activity.getString(R.string.easy_choose)));
                        field.performClick();assertTrue(easy.open());activity.onBackPressed();assertFalse("Back closes the list and not the app",easy.open()||activity.isFinishing());
                    }
                    easy.server.performClick();
                });settle();
                scenario.onActivity(activity->{
                    HomeSimple easy=(HomeSimple)part(activity,"easy");save(activity,easy.getRootView(),"home-simple-list.png");
                    chosen(easy.server,GatewayPicker.targets("auto").length,place("nl-amsterdam-1")).getChildAt(place("nl-amsterdam-2")).performClick();assertFalse(easy.open());
                });settle();
                scenario.onActivity(activity->{
                    assertEquals("nl-amsterdam-2",preferences.getString("gateway_id",""));HomeSimple easy=(HomeSimple)part(activity,"easy");
                    assertTrue(easy.server.getContentDescription().toString().contains(activity.getString(R.string.gateway_amsterdam_2)));easy.method.performClick();
                });settle();
                scenario.onActivity(activity->{
                    HomeSimple easy=(HomeSimple)part(activity,"easy");save(activity,easy.getRootView(),"home-simple-protocol.png");
                    chosen(easy.method,4,0).getChildAt(2).performClick();assertFalse(easy.open());
                });settle();
                scenario.onActivity(activity->{
                    assertEquals("tcp",preferences.getString("transport",""));HomeSimple easy=(HomeSimple)part(activity,"easy");
                    assertTrue(easy.method.getContentDescription().toString().contains("TCP REALITY"));easy.mode.performClick();
                });slide();
                scenario.onActivity(activity->{
                    assertNotNull(part(activity,"full"));assertNull(part(activity,"easy"));assertFalse(preferences.getBoolean("simple_view",true));assertNotNull(activity.getWindow().getDecorView().findViewWithTag("exit_navigation"));
                    assertEquals("nl-amsterdam-2",((Spinner)part(activity,"countries")).getSelectedItem());assertEquals("tcp",((Spinner)part(activity,"transports")).getSelectedItem());
                });
            }
            assertEquals("off",ConnectionService.status);assertEquals("A view never connects",session,ConnectionService.sessionId);
        }finally{
            SharedPreferences.Editor restore=preferences.edit().putBoolean("simple_view",view);for(int index=0;index<keys.length;index++)if(saved[index]==null)restore.remove(keys[index]);else restore.putString(keys[index],saved[index]);assertTrue(restore.commit());
        }
    }
    @Test public void theChoiceOpensInAWindowOfTheApp(){
        assumeTrue("true".equals(InstrumentationRegistry.getArguments().getString("fcInvitationCi")));
        SharedPreferences preferences=instrument.getTargetContext().getSharedPreferences(FriendsActivity.class.getName(),0);
        assumeFalse("Disposable unactivated CI device required",preferences.getBoolean("activated",false));assertEquals("off",ConnectionService.status);
        long session=ConnectionService.sessionId;String[] keys={"country","gateway_id","transport"};String[] saved=new String[keys.length];for(int index=0;index<keys.length;index++)saved[index]=preferences.getString(keys[index],null);
        try{
            assertTrue(preferences.edit().putString("country","nl").putString("gateway_id","nl-amsterdam-1").putString("transport","auto").putBoolean("simple_view",false).commit());
            try(ActivityScenario<FriendsActivity> scenario=ActivityScenario.launch(FriendsActivity.class)){
                scenario.onActivity(HomeViewsRuntimeTest::withAccess);settle();
                for(String choice:new String[]{"countries","transports"}){
                    scenario.onActivity(activity->((View)part(activity,choice)).performClick());settle();
                    scenario.onActivity(activity->{
                        Sheet sheet=(Sheet)part(activity,"sheet");assertTrue(sheet.isShowing());View window=sheet.getWindow().getDecorView();assertTrue(window.getWidth()>0);
                        assertTrue("A window with the settings must stay out of pictures of the screen",(sheet.getWindow().getAttributes().flags&android.view.WindowManager.LayoutParams.FLAG_SECURE)!=0);
                        whole(choice,window,window);save(activity,window,"window-"+choice+".png");
                        List<View> rows=new ArrayList<>();choices(window,rows);assertEquals(choice.equals("countries")?GatewayPicker.targets("auto").length:4,rows.size());int chosen=choice.equals("countries")?place("nl-amsterdam-1"):0;
                        for(int index=0;index<rows.size();index++){AccessibilityNodeInfo info=AccessibilityNodeInfo.obtain();rows.get(index).onInitializeAccessibilityNodeInfo(info);assertEquals(choice+index,index==chosen,info.isChecked());}
                        rows.get(choice.equals("countries")?place("nl-amsterdam-2"):2).performClick();assertFalse("The choice closes the window",sheet.isShowing());
                    });settle();
                }
                scenario.onActivity(activity->{assertEquals("nl-amsterdam-2",((Spinner)part(activity,"countries")).getSelectedItem());assertEquals("tcp",((Spinner)part(activity,"transports")).getSelectedItem());});
                assertEquals("nl-amsterdam-2",preferences.getString("gateway_id",""));assertEquals("tcp",preferences.getString("transport",""));
            }
            assertEquals("off",ConnectionService.status);assertEquals("A choice never connects by itself",session,ConnectionService.sessionId);
        }finally{
            SharedPreferences.Editor restore=preferences.edit();for(int index=0;index<keys.length;index++)if(saved[index]==null)restore.remove(keys[index]);else restore.putString(keys[index],saved[index]);assertTrue(restore.commit());
        }
    }
    static void choices(View view,List<View> rows){
        AccessibilityNodeInfo info=AccessibilityNodeInfo.obtain();view.onInitializeAccessibilityNodeInfo(info);
        if(info.isCheckable()&&android.widget.RadioButton.class.getName().contentEquals(info.getClassName())){rows.add(view);return;}
        if(view instanceof ViewGroup)for(int index=0;index<((ViewGroup)view).getChildCount();index++)choices(((ViewGroup)view).getChildAt(index),rows);
    }
    @Test public void theWheelMovesOnlyAfterATapAndStopsByItself(){
        try(ActivityScenario<FriendsActivity> scenario=ActivityScenario.launch(FriendsActivity.class)){
            settle();SystemClock.sleep(1600);AtomicBoolean moves=new AtomicBoolean(),began=new AtomicBoolean();
            scenario.onActivity(activity->{
                TerminalUi.Dial dial=(TerminalUi.Dial)part(activity,"dial");assertFalse("At rest nothing may move",dial.moving());dial.wind();began.set(dial.moving());moves.set(TerminalUi.moves(activity)&&dial.isShown());
            });
            assertEquals(moves.get(),began.get());SystemClock.sleep(1000L*Math.round(WheelMotion.ROUNDS*WheelMotion.ROUND)+1500);
            scenario.onActivity(activity->{
                TerminalUi.Dial dial=(TerminalUi.Dial)part(activity,"dial");assertFalse("Three rounds after a tap and no more",dial.moving());
                dial.wind();dial.setMotion(false);assertFalse("Switched off animations stop at once",dial.moving());dial.wind();assertFalse(dial.moving());
            });
        }
    }
    @Test public void theNetworkIsReadWithoutAPermissionAndWithoutTheVpn(){
        NetworkReadings readings=new NetworkReadings();Context context=instrument.getTargetContext();
        assertTrue(readings.sample(context,false));assertFalse("Not more than once a second",readings.sample(context,false));
        assertEquals("—",readings.traffic(context));assertFalse(readings.network(context).isEmpty());
        if(android.os.Build.VERSION.SDK_INT<29)assertEquals(NetworkReadings.UNKNOWN,readings.signal);
    }
}
