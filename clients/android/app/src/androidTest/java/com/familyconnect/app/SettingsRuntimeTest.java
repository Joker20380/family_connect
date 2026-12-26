package com.familyconnect.app;

import android.app.Instrumentation;
import android.content.Context;
import android.content.SharedPreferences;
import android.content.res.Configuration;
import android.content.res.Resources;
import android.graphics.Rect;
import android.os.SystemClock;
import android.util.DisplayMetrics;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowManager;
import android.view.accessibility.AccessibilityNodeInfo;
import android.widget.Button;
import android.widget.TextView;
import androidx.test.core.app.ActivityScenario;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;
import com.google.gson.JsonNull;
import com.google.gson.JsonObject;
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;
import static com.familyconnect.app.HomeViewsRuntimeTest.part;
import static com.familyconnect.app.HomeViewsRuntimeTest.save;
import static com.familyconnect.app.HomeViewsRuntimeTest.show;
import static com.familyconnect.app.HomeViewsRuntimeTest.whole;
import static org.junit.Assert.*;
import static org.junit.Assume.assumeFalse;
import static org.junit.Assume.assumeTrue;

/** The settings by sections: every page and window on small and large phones, with usual and with very large text, and every setting of the earlier versions. Everything is only shown: nothing connects, nothing is sent and no consent is given. */
@RunWith(AndroidJUnit4.class)
public class SettingsRuntimeTest {
    private static final long DAY=86400;
    private final Instrumentation instrument=InstrumentationRegistry.getInstrumentation();
    private final Context context=instrument.getTargetContext();
    @Before public void disposableFriendsOnly(){
        assumeTrue(context.getPackageName().endsWith(".friends"));
        assumeFalse("Disposable unactivated device required",preferences().getBoolean("activated",false));assertEquals("off",ConnectionService.status);
    }
    private SharedPreferences preferences(){return context.getSharedPreferences(FriendsActivity.class.getName(),0);}
    private void settle(){instrument.waitForIdleSync();SystemClock.sleep(250);instrument.waitForIdleSync();}
    private static void set(Object owner,String name,Object value){
        try{Field field=owner.getClass().getDeclaredField(name);field.setAccessible(true);field.set(owner,value);}catch(ReflectiveOperationException failure){throw new AssertionError(failure);}
    }
    private static void call(Object owner,String name,Class<?> kind,Object value){
        try{Method method=owner.getClass().getDeclaredMethod(name,kind);method.setAccessible(true);method.invoke(owner,value);}catch(ReflectiveOperationException failure){throw new AssertionError(failure);}
    }

    /* ---------- every page and window on every phone ---------- */

    private interface Look{void at(String name,FriendsActivity activity,int width,int height);}
    /** Gives the real screen of the app another size, font and language, one after another. They live only in the memory of this screen. */
    @SuppressWarnings("deprecation") private void everyPhone(Look look){
        try(ActivityScenario<FriendsActivity> scenario=ActivityScenario.launch(FriendsActivity.class)){
            scenario.onActivity(HomeViewsRuntimeTest::withAccess);settle();
            for(String language:new String[]{"ru","en"})for(float font:new float[]{1,1.3f,2})for(int[] window:HomeViewsRuntimeTest.WINDOWS)scenario.onActivity(activity->{
                Resources resources=activity.getResources();Configuration real=new Configuration(resources.getConfiguration()),phone=new Configuration(real);DisplayMetrics screen=new DisplayMetrics(),metrics=new DisplayMetrics();screen.setTo(resources.getDisplayMetrics());metrics.setTo(screen);
                phone.setLocale(Locale.forLanguageTag(language));phone.fontScale=font;phone.densityDpi=320;phone.screenWidthDp=window[0];phone.screenHeightDp=window[1];phone.orientation=window[0]>window[1]?Configuration.ORIENTATION_LANDSCAPE:Configuration.ORIENTATION_PORTRAIT;
                metrics.densityDpi=320;metrics.density=2;metrics.scaledDensity=2*font;metrics.widthPixels=window[0]*2;metrics.heightPixels=window[1]*2;
                try{resources.updateConfiguration(phone,metrics);look.at(language+" "+window[0]+"x"+window[1]+" font "+font,activity,window[0],window[1]);}finally{resources.updateConfiguration(real,screen);}
            });
        }
    }
    private static View page(FriendsActivity activity){return ((ViewGroup)activity.findViewById(android.R.id.content)).getChildAt(0);}
    private static void check(String name,FriendsActivity activity,int width,int height){View page=page(activity);show(page,activity,width,height);whole(name,page,page);}
    private static void window(String name,Sheet sheet,int height){
        View window=sheet.getWindow().getDecorView();WindowManager.LayoutParams place=sheet.getWindow().getAttributes();int most=Math.round(height*window.getResources().getDisplayMetrics().density);assertTrue(name,place.width>0);
        window.measure(View.MeasureSpec.makeMeasureSpec(place.width,View.MeasureSpec.EXACTLY),View.MeasureSpec.makeMeasureSpec(most,place.height==-1?View.MeasureSpec.EXACTLY:View.MeasureSpec.AT_MOST));window.layout(0,0,window.getMeasuredWidth(),window.getMeasuredHeight());
        assertTrue(name+" is empty",window.getHeight()>0);whole(name,window,window);
    }
    /** What the service may have said about the access. */
    private static JsonObject subscription(String state){
        long now=System.currentTimeMillis()/1000,start=now-DAY,paid=now+30*DAY,grace=paid+3*DAY,until=paid;String effective="active",event="renewed";JsonObject view=new JsonObject();
        switch(state){
            case "trial":effective="trial";start=now-2*DAY;paid=until=now+5*DAY;event="activated";break;
            case "grace":effective="grace";paid=now-DAY;grace=until=now+2*DAY;event="grace";break;
            case "elapsed":start=now-31*DAY;paid=until=now-DAY;break;
            case "expired":effective="expired";paid=now-9*DAY;grace=now-6*DAY;until=0;event="expire";break;
            case "revoked":effective="revoked";until=0;event="revoke";break;
            case "outside":view.addProperty("cohort",false);view.addProperty("confirmed_at",now);view.add("snapshot",JsonNull.INSTANCE);return view;
            case "unknown":view.add("snapshot",JsonNull.INSTANCE);view.addProperty("refresh_status","offline");return view;
            default:
        }
        JsonObject saved=new JsonObject(),notice=new JsonObject();saved.addProperty("effective_state",effective);saved.addProperty("period_start",start);saved.addProperty("paid_until",paid);saved.addProperty("grace_until",grace);if(until>0)saved.addProperty("entitlement_until",until);else saved.add("entitlement_until",JsonNull.INSTANCE);saved.addProperty("updated_at",now-DAY);
        notice.addProperty("id","test");notice.addProperty("subscription_event",event);notice.addProperty("created",now-DAY);view.addProperty("cohort",true);view.add("snapshot",saved);view.add("notice",notice);view.addProperty("confirmed_at",now-600);view.addProperty("refresh_status","unavailable");return view;
    }
    private static final String[] SUBSCRIPTIONS={"active","trial","grace","elapsed","expired","revoked","outside","unknown"};
    @Test public void theFirstPageIsReadableOnEveryPhone(){
        everyPhone((name,activity,width,height)->{
            for(String state:SUBSCRIPTIONS){
                activity.settings().show(SettingsUi.Section.ALL);Object first=part(activity.settings(),"part");@SuppressWarnings("unchecked") Map<SettingsUi.Section,TextView> values=(Map<SettingsUi.Section,TextView>)part(first,"values");
                SubscriptionUi.brief(values.get(SettingsUi.Section.SUBSCRIPTION),subscription(state));values.get(SettingsUi.Section.HELP).setText(activity.getString(R.string.set_code,"FC-0000-0000"));values.get(SettingsUi.Section.ABOUT).setText(activity.getString(R.string.about_new,"0.1.19"));
                check(name+" settings "+state,activity,width,height);
            }
            set(activity,"access",false);activity.settings().show(SettingsUi.Section.ALL);check(name+" settings without access",activity,width,height);set(activity,"access",true);
        });
    }
    @Test public void theSubscriptionIsReadableOnEveryPhone(){
        everyPhone((name,activity,width,height)->{
            try{
                Constructor<SubscriptionUi> make=SubscriptionUi.class.getDeclaredConstructor(FriendsActivity.class,SettingsPage.class);make.setAccessible(true);
                for(String state:SUBSCRIPTIONS){
                    // Made without its request to the service.
                    SettingsPage page=new SettingsPage(activity,R.string.set_subscription,()->{});call(make.newInstance(activity,page),"render",JsonObject.class,subscription(state));TerminalUi.show(activity,page);TerminalUi.tabs(page,activity,3);
                    check(name+" subscription "+state,activity,width,height);boolean asks=Set.of("grace","expired","revoked").contains(state);
                    assertEquals(name+" "+state+": the way to the support stands at the top when something has to be done",asks,find(page,view->view instanceof Button&&((Button)view).getText().toString().equals(activity.getString(R.string.help_write)))!=null);
                }
            }catch(ReflectiveOperationException failure){throw new AssertionError(failure);}
        });
    }
    @Test public void everyOtherPageIsReadableOnEveryPhone(){
        ConnectionAttempts attempts=new ConnectionAttempts();JsonObject failed=course(attempts,false);
        everyPhone((name,activity,width,height)->{
            for(SettingsUi.Section section:new SettingsUi.Section[]{SettingsUi.Section.MESSAGES,SettingsUi.Section.LOOK,SettingsUi.Section.EXPERT}){activity.settings().show(section);check(name+" "+section,activity,width,height);}
            ConnectionService.status="connecting";try{activity.settings().render();check(name+" EXPERT while the VPN connects",activity,width,height);}finally{ConnectionService.status="off";}
            for(boolean known:new boolean[]{false,true}){
                activity.settings().show(SettingsUi.Section.HELP);Object help=part(activity.settings(),"part");call(help,"code",String.class,known?"FC-0000-0000":null);call(help,"failure",JsonObject.class,known?failed:null);
                check(name+" HELP "+known,activity,width,height);
            }
            for(int state:new int[]{R.string.update_hint,R.string.update_checking,R.string.update_current,R.string.update_available,R.string.update_downloading,R.string.update_verifying,R.string.update_ready,R.string.update_disconnect,R.string.update_cancelled,R.string.update_check_failed,R.string.update_download_failed}){
                activity.settings().show(SettingsUi.Section.ABOUT);update(activity,state);check(name+" ABOUT "+activity.getResources().getResourceEntryName(state),activity,width,height);
            }
            update(activity,R.string.update_hint);
        });
    }
    /** Shows a state of the update without asking for one. */
    private static void update(FriendsActivity activity,int state){
        AppUpdateUi update=activity.update();boolean found=Set.of(R.string.update_available,R.string.update_downloading,R.string.update_verifying,R.string.update_ready,R.string.update_disconnect,R.string.update_download_failed).contains(state),ready=state==R.string.update_ready||state==R.string.update_disconnect;
        try{
            Constructor<?> make=AppUpdate.class.getDeclaredConstructors()[0];make.setAccessible(true);
            set(update,"candidate",found?make.newInstance(999,"0.1.19-beta999","0".repeat(64),"https://localhost/none",61_400_000L,26):null);
        }catch(ReflectiveOperationException failure){throw new AssertionError(failure);}
        set(update,"ready",ready?new java.io.File(activity.getCacheDir(),"none"):null);set(update,"busy",Set.of(R.string.update_checking,R.string.update_downloading,R.string.update_verifying).contains(state));set(update,"percent",42);set(update,"checked",System.currentTimeMillis());set(update,"message",state);update.render();
    }
    private static JsonObject course(ConnectionAttempts attempts,boolean good){
        long now=System.currentTimeMillis();String id=attempts.begin("auto","nl-amsterdam-1","WIFI",now-9000);
        for(int index=0;index<(good?8:4);index++)attempts.event(id,ConnectionAttempts.Stage.values()[index],index<3?"none":"awg","WIFI",ConnectionAttempts.Result.OK,ConnectionAttempts.Code.NONE,ConnectionAttempts.Source.SERVER,index==0?200:0,now-8000,120,null);
        if(!good)attempts.terminated(id,"awg","WIFI",ConnectionAttempts.Result.FAILED,ConnectionAttempts.Code.SERVER_NO_REPLY,ConnectionAttempts.Actor.SERVICE,now,9000);
        attempts.state(id,good?"CONNECTED":"FAILED");return attempts.latest(now);
    }
    @Test public void everyWindowIsReadableOnEveryPhone(){
        ConnectionAttempts attempts=new ConnectionAttempts();JsonObject failed=course(attempts,false),good=course(attempts,true);
        everyPhone((name,activity,width,height)->{
            window(name+" online diagnostics",HelpPage.consent(activity,R.string.online_title,R.string.online_lead,()->{},R.string.online_text),height);
            window(name+" technical information",HelpPage.consent(activity,R.string.tech_title,R.string.tech_lead,()->{},R.string.tech_text,R.string.tech_text_more),height);
            window(name+" USB",HelpPage.consent(activity,R.string.usb_window,R.string.usb_lead,()->{},R.string.usb_text),height);
            window(name+" export",Diagnostics.window(activity),height);
            window(name+" failure",AttemptView.failure(activity,failed,()->{},()->{}),height);
            for(JsonObject attempt:new JsonObject[]{null,failed,good})window(name+" steps",AttemptView.steps(activity,attempt,()->{}),height);
        });
    }

    /* ---------- what the pages do ---------- */

    private interface Test1{boolean fits(View view);}
    private static View find(View view,Test1 test){
        if(view.getVisibility()!=View.VISIBLE)return null;if(test.fits(view))return view;
        if(view instanceof ViewGroup)for(int index=0;index<((ViewGroup)view).getChildCount();index++){View found=find(((ViewGroup)view).getChildAt(index),test);if(found!=null)return found;}
        return null;
    }
    private static boolean says(View view,CharSequence words){return find(view,part->part instanceof TextView&&((TextView)part).getText().toString().contains(words))!=null;}
    private static View tagged(View root,String tag){View view=root.findViewWithTag(tag);assertNotNull("Missing: "+tag,view);return view;}
    private static void tap(View root,String tag){assertTrue(tag+" does nothing",tagged(root,tag).performClick());}
    private static AccessibilityNodeInfo node(View view){AccessibilityNodeInfo info=AccessibilityNodeInfo.obtain();view.onInitializeAccessibilityNodeInfo(info);return info;}
    private static void button(Sheet sheet,int text){
        String words=sheet.getContext().getString(text);View button=find(sheet.getWindow().getDecorView(),view->view instanceof Button&&((Button)view).getText().toString().equals(words));assertNotNull("No button "+words,button);assertTrue(button.performClick());
    }
    /** The table «where it was, where it is» as a test: every setting of the versions before is on its page, says what it is and can be tapped. */
    @Test public void everyEarlierSettingHasItsPlace(){
        try(ActivityScenario<FriendsActivity> scenario=ActivityScenario.launch(FriendsActivity.class)){
            scenario.onActivity(HomeViewsRuntimeTest::withAccess);settle();
            scenario.onActivity(activity->{
                activity.navigate(3);assertSame(SettingsUi.Section.ALL,activity.settings().section());
                has(activity,SettingsUi.Section.ALL,new String[]{"settings_invite","settings_subscription","settings_connection","settings_messages","settings_look","settings_help","settings_about"},
                    R.string.set_invite,R.string.set_subscription,R.string.set_connection,R.string.set_messages,R.string.set_look,R.string.set_help,R.string.set_about);
                has(activity,SettingsUi.Section.MESSAGES,new String[]{},R.string.voice_title,R.string.delivery_path,R.string.delivery_more);choices(activity,"voice_modes",android.os.Build.VERSION.SDK_INT<29?5:6);
                has(activity,SettingsUi.Section.LOOK,new String[]{"app_motion"},R.string.look_view,R.string.language,R.string.look_motion_name);choices(activity,"app_view",2);choices(activity,"app_language",3);
                has(activity,SettingsUi.Section.HELP,new String[]{"help_write","help_renew","help_copy","help_send","help_online","help_technical"},R.string.help_code,R.string.fail_title,R.string.diagnostics_send,R.string.online_title,R.string.tech_title);tagged(page(activity),"help_code");tagged(page(activity),"help_failure");
                has(activity,SettingsUi.Section.ABOUT,new String[]{"settings_expert"},R.string.about_version,R.string.tagline,R.string.set_expert);tagged(page(activity),"update_card");assertTrue(says(page(activity),AppUpdateUi.name(activity,TerminalUi.version(activity),AppUpdateUi.build(activity))));
                has(activity,SettingsUi.Section.EXPERT,new String[]{"expert_steps","expert_ready","expert_entitled","expert_usb"},R.string.steps_title,R.string.readiness_title,R.string.entitled_title,R.string.mesh_title,R.string.usb_title);choices(activity,"expert_mesh",3);
                // One step up at a time, and the way out of the settings is the main screen.
                activity.onBackPressed();assertSame(SettingsUi.Section.ABOUT,activity.settings().section());activity.onBackPressed();assertSame(SettingsUi.Section.ALL,activity.settings().section());
                activity.onBackPressed();assertEquals(0,part(activity,"currentTab"));assertFalse(activity.isFinishing());
                // Without access the first thing in the settings is the way to get it.
                set(activity,"access",false);activity.navigate(3);assertTrue(says(tagged(page(activity),"settings_invite"),activity.getString(R.string.friends_activate)));
            });
        }
        assertEquals("off",ConnectionService.status);
    }
    private static void has(FriendsActivity activity,SettingsUi.Section section,String[] tags,int... words){
        activity.settings().show(section);View page=page(activity);assertSame(section,activity.settings().section());
        for(String tag:tags)assertTrue(section+": "+tag+" cannot be tapped",tagged(page,tag).hasOnClickListeners());
        for(int text:words)assertTrue(section+" does not name "+activity.getString(text),says(page,activity.getString(text)));
        assertEquals(section+": the arrow back",section!=SettingsUi.Section.ALL,page.findViewWithTag("settings_back")!=null);assertTrue("The menu stays",tagged(page,"exit_navigation").getVisibility()==View.VISIBLE);
    }
    private static void choices(FriendsActivity activity,String tag,int count){
        List<View> rows=new ArrayList<>();HomeViewsRuntimeTest.choices(tagged(page(activity),tag),rows);int chosen=0;for(View row:rows)if(node(row).isChecked())chosen++;assertEquals(tag,count,rows.size());assertEquals(tag+": exactly one is chosen",1,chosen);
    }
    @Test public void aTurnOfThePhoneKeepsThePage(){
        try(ActivityScenario<FriendsActivity> scenario=ActivityScenario.launch(FriendsActivity.class)){
            for(SettingsUi.Section section:new SettingsUi.Section[]{SettingsUi.Section.HELP,SettingsUi.Section.EXPERT,SettingsUi.Section.ALL}){
                scenario.onActivity(activity->{activity.navigate(3);activity.settings().show(section);});scenario.recreate();settle();
                scenario.onActivity(activity->{assertEquals(3,part(activity,"currentTab"));assertSame(section,activity.settings().section());assertNotNull(tagged(page(activity),"exit_navigation"));});
            }
        }
    }
    @Test public void theLookIsChosenInTheSettingsAndRemembered(){
        SharedPreferences saved=preferences();boolean had=saved.contains("simple_view"),view=saved.getBoolean("simple_view",false),motion=saved.getBoolean("motion",true);
        try(ActivityScenario<FriendsActivity> scenario=ActivityScenario.launch(FriendsActivity.class)){
            scenario.onActivity(activity->{
                activity.view(false);activity.motion(true);activity.navigate(3);activity.settings().show(SettingsUi.Section.LOOK);View page=page(activity);
                assertTrue(node(tagged(page,"app_motion")).isChecked());tap(page,"app_motion");assertFalse(node(tagged(page,"app_motion")).isChecked());assertFalse(saved.getBoolean("motion",true));assertFalse(TerminalUi.moves(activity));tap(page,"app_motion");assertTrue(saved.getBoolean("motion",false));
                List<View> views=new ArrayList<>();HomeViewsRuntimeTest.choices(tagged(page,"app_view"),views);views.get(0).performClick();
                assertTrue(saved.getBoolean("simple_view",false));assertNotNull("The simple view opens at once",part(activity,"easy"));assertEquals(0,part(activity,"currentTab"));
            });settle();
            // The switch slides first, then the other view opens.
            scenario.onActivity(activity->assertTrue(((HomeSimple)part(activity,"easy")).mode.performClick()));SystemClock.sleep(700);settle();
            scenario.onActivity(activity->{assertFalse(saved.getBoolean("simple_view",true));assertNotNull(part(activity,"full"));assertNull(part(activity,"easy"));});
        }finally{
            SharedPreferences.Editor restore=saved.edit().putBoolean("motion",motion);if(had)restore.putBoolean("simple_view",view);else restore.remove("simple_view");assertTrue(restore.commit());
        }
    }
    @SuppressWarnings("deprecation") private static void letters(FriendsActivity activity,float size){Resources resources=activity.getResources();Configuration phone=new Configuration(resources.getConfiguration());phone.fontScale=size;resources.updateConfiguration(phone,resources.getDisplayMetrics());}
    @Test public void aPhoneWithLargeLettersIsOfferedTheSimpleViewOnce(){
        SharedPreferences saved=preferences();boolean had=saved.contains("simple_view"),view=saved.getBoolean("simple_view",false);
        try{
            for(boolean yes:new boolean[]{false,true}){
                assertTrue(saved.edit().remove("simple_view").commit());
                try(ActivityScenario<FriendsActivity> scenario=ActivityScenario.launch(FriendsActivity.class)){
                    settle();
                    scenario.onActivity(activity->{
                        float before=activity.getResources().getConfiguration().fontScale;Sheet usual=(Sheet)part(activity,"sheet");if(before<1.3f)assertNull("Usual letters need no offer",usual);if(usual!=null)usual.dismiss();
                        assertTrue(saved.edit().remove("simple_view").commit());letters(activity,1.5f);activity.navigate(3);activity.offerSimple();assertFalse("Only on the main screen",showing(activity));activity.navigate(0);activity.offerSimple();assertTrue(showing(activity));letters(activity,before);
                    });settle();
                    scenario.onActivity(activity->{Sheet offer=(Sheet)part(activity,"sheet");save(activity,offer.getWindow().getDecorView(),"settings-offer.png");button(offer,yes?R.string.look_offer_yes:R.string.look_offer_no);});settle();
                    scenario.onActivity(activity->{
                        assertEquals("Any answer is remembered",yes,saved.getBoolean("simple_view",!yes));assertEquals(yes,part(activity,"easy")!=null);
                        letters(activity,1.5f);activity.offerSimple();assertFalse("Asked once and not again",showing(activity));
                    });
                }
            }
        }finally{
            SharedPreferences.Editor restore=saved.edit();if(had)restore.putBoolean("simple_view",view);else restore.remove("simple_view");assertTrue(restore.commit());
        }
    }
    private static boolean showing(FriendsActivity activity){Sheet sheet=(Sheet)part(activity,"sheet");return sheet!=null&&sheet.isShowing();}
    /** The two consents are separate and off until a person turns each of them on. */
    @Test public void aConsentIsGivenOnlyByItsOwnButton(){
        assertFalse(SupportAutomation.consented(context));assertFalse(TechnicalMetadataUpload.allowed(context));AtomicInteger given=new AtomicInteger();
        try(ActivityScenario<FriendsActivity> scenario=ActivityScenario.launch(FriendsActivity.class)){
            for(String row:new String[]{"help_online","help_technical"})scenario.onActivity(activity->{
                activity.navigate(3);activity.settings().show(SettingsUi.Section.HELP);View page=page(activity);assertEquals(android.widget.Switch.class.getName(),node(tagged(page,row)).getClassName().toString());assertFalse(row+" must be off",node(tagged(page,row)).isChecked());
                tap(page,row);Sheet window=(Sheet)part(activity,"sheet");assertTrue(window.isShowing());assertTrue((window.getWindow().getAttributes().flags&WindowManager.LayoutParams.FLAG_SECURE)!=0);
                for(int text:row.equals("help_online")?new int[]{R.string.online_text}:new int[]{R.string.tech_text,R.string.tech_text_more})assertTrue("The window tells everything that is sent",says(window.getWindow().getDecorView(),activity.getString(text)));
                if(row.equals("help_online"))window.dismiss();else button(window,R.string.not_now);assertFalse(window.isShowing());
                assertFalse(SupportAutomation.consented(activity));assertFalse(TechnicalMetadataUpload.allowed(activity));activity.settings().render();assertFalse(node(tagged(page,row)).isChecked());
            });
            scenario.onActivity(activity->{
                for(int answer:new int[]{R.string.not_now,R.string.allow}){
                    Sheet window=HelpPage.consent(activity,R.string.online_title,R.string.online_lead,given::incrementAndGet,R.string.online_text);activity.open(window);assertEquals(0,given.get());button(window,answer);assertFalse(window.isShowing());
                }
                assertEquals(1,given.get());
            });
        }
        assertFalse(SupportAutomation.consented(context));assertFalse(TechnicalMetadataUpload.allowed(context));
    }
    @Test public void theOwnerTestOfMeshIsClosedWhileTheVpnWorks(){
        int before=SpeedProfile.read(context);
        try(ActivityScenario<FriendsActivity> scenario=ActivityScenario.launch(FriendsActivity.class)){
            scenario.onActivity(activity->{
                activity.navigate(3);activity.settings().show(SettingsUi.Section.EXPERT);List<View> rows=new ArrayList<>();HomeViewsRuntimeTest.choices(tagged(page(activity),"expert_mesh"),rows);assertEquals(3,rows.size());
                rows.get(1).performClick();assertEquals(1,SpeedProfile.read(activity));assertTrue(node(rows.get(1)).isChecked());
                ConnectionService.status="connecting";
                try{activity.settings().render();assertFalse(rows.get(2).isEnabled());rows.get(2).performClick();assertEquals("The choice belongs to the next connection",1,SpeedProfile.read(activity));}finally{ConnectionService.status="off";}
                activity.settings().render();assertTrue(rows.get(2).isEnabled());
            });
        }finally{SpeedProfile.save(context,before);}
    }
    @Test public void theChoiceOfTheAppsIsADraftUntilItIsSaved(){
        AppVpnStore store=new AppVpnStore(context);AppVpnPolicy before=store.read();
        try{
            store.save(AppVpnPolicy.all());
            try(ActivityScenario<AppVpnActivity> scenario=ActivityScenario.launch(AppVpnActivity.class)){
                scenario.onActivity(activity->{
                    View root=activity.getWindow().getDecorView();assertFalse(tagged(root,"app_vpn_save").isShown());assertFalse(tagged(root,"app_vpn_search").isShown());whole("apps",root,root);save(activity,root,"settings-apps.png");
                    AppVpnRuntimeTest.choose(activity,AppVpnPolicy.Mode.INCLUDE);
                });settle();
                scenario.onActivity(activity->{
                    View root=activity.getWindow().getDecorView();Rect place=new Rect();assertTrue("What has changed can be saved",tagged(root,"app_vpn_save").getGlobalVisibleRect(place));assertTrue(tagged(root,"app_vpn_search").getVisibility()==View.VISIBLE);
                    assertEquals("Nothing is saved by itself",AppVpnPolicy.Mode.ALL,store.read().mode);whole("chosen apps",root,root);save(activity,root,"settings-apps-chosen.png");
                });
                scenario.recreate();settle();
                scenario.onActivity(activity->{
                    View root=activity.getWindow().getDecorView();assertTrue("A turn of the phone keeps the draft",node(tagged(root,"app_vpn_mode_1")).isChecked());assertEquals(AppVpnPolicy.Mode.ALL,store.read().mode);
                    tap(root,"app_vpn_save");assertEquals(AppVpnPolicy.Mode.INCLUDE,store.read().mode);
                    tap(root,"app_vpn_limits");
                });
            }
        }finally{store.save(before);}
    }
    /** The pages as this device shows them, for the people who look at the result. */
    @Test public void thePagesAreDrawn(){
        try(ActivityScenario<FriendsActivity> scenario=ActivityScenario.launch(FriendsActivity.class)){
            scenario.onActivity(HomeViewsRuntimeTest::withAccess);settle();scenario.onActivity(activity->activity.navigate(3));
            for(SettingsUi.Section section:SettingsUi.Section.values()){
                if(section==SettingsUi.Section.CONNECTION)continue;
                scenario.onActivity(activity->activity.settings().show(section));settle();
                scenario.onActivity(activity->{View window=activity.getWindow().getDecorView();whole("settings "+section,window,window);save(activity,window,"settings-"+section.name().toLowerCase(Locale.ROOT)+".png");});
            }
        }
    }
}
