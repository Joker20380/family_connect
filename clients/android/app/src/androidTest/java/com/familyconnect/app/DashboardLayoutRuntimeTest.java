package com.familyconnect.app;

import android.graphics.Bitmap;
import android.graphics.Canvas;
import android.graphics.Rect;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.ScrollView;
import android.app.Activity;
import android.app.Instrumentation;
import android.os.SystemClock;
import androidx.test.platform.app.InstrumentationRegistry;
import androidx.test.runner.lifecycle.ActivityLifecycleMonitorRegistry;
import androidx.test.runner.lifecycle.Stage;
import java.util.concurrent.atomic.AtomicReference;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import org.junit.Test;
import org.junit.Before;
import static org.junit.Assume.assumeTrue;
import org.junit.runner.RunWith;
import java.io.File;
import java.io.FileOutputStream;
import static org.junit.Assert.*;

/** Measures and draws real app views; never activates accounts or changes VPN state. */
@RunWith(AndroidJUnit4.class)
public class DashboardLayoutRuntimeTest {
    @Before public void friendsVariantOnly(){
        assumeTrue(InstrumentationRegistry.getInstrumentation().getTargetContext().getPackageName().endsWith(".friends"));
    }

    private android.widget.Spinner picker(FriendsActivity activity,String fieldName){
        try{
            java.lang.reflect.Field field=FriendsActivity.class.getDeclaredField(fieldName);field.setAccessible(true);
            return (android.widget.Spinner)field.get(activity);
        }catch(ReflectiveOperationException failure){throw new AssertionError(failure);}
    }
    /** The CI device has no access, and without it the screen offers no server. Shows the screen of a person who has it; nothing is saved or sent. */
    private void withAccess(FriendsActivity activity){
        try{
            java.lang.reflect.Field access=FriendsActivity.class.getDeclaredField("access");access.setAccessible(true);access.setBoolean(activity,true);
            java.lang.reflect.Method refresh=FriendsActivity.class.getDeclaredMethod("render");refresh.setAccessible(true);refresh.invoke(activity);
        }catch(ReflectiveOperationException failure){throw new AssertionError(failure);}
    }
    private Object part(Object owner,String name)throws ReflectiveOperationException{java.lang.reflect.Field field=owner.getClass().getDeclaredField(name);field.setAccessible(true);return field.get(owner);}
    private void assertGatewayPicker(FriendsActivity activity,String target,String... expected){
        android.widget.Spinner servers=picker(activity,"countries");
        assertEquals(expected.length,servers.getCount());
        for(int index=0;index<expected.length;index++)assertEquals(expected[index],servers.getItemAtPosition(index));
        assertEquals(target,servers.getSelectedItem());assertEquals("off",ConnectionService.status);
    }
    @Test public void gatewayChoicesStayIdenticalAndRetainEveryNodeWithoutConnecting() throws Exception {
        assumeTrue("true".equals(InstrumentationRegistry.getArguments().getString("fcInvitationCi")));
        Instrumentation instrument=InstrumentationRegistry.getInstrumentation();
        android.content.SharedPreferences preferences=instrument.getTargetContext().getSharedPreferences(FriendsActivity.class.getName(),0);
        assertFalse("Disposable unactivated CI device required",preferences.getBoolean("activated",false));
        assertEquals("off",ConnectionService.status);long previousSession=ConnectionService.sessionId;
        String[] keys={"country","transport","gateway_id"};
        java.util.Map<String,String> previous=new java.util.HashMap<>();
        for(String key:keys)previous.put(key,preferences.getString(key,null));
        try{
            assertTrue(preferences.edit().putString("country","nl").putString("transport","tcp").putString("gateway_id","nl-amsterdam-2").commit());
            try(androidx.test.core.app.ActivityScenario<FriendsActivity> scenario=androidx.test.core.app.ActivityScenario.launch(FriendsActivity.class)){
                instrument.waitForIdleSync();scenario.onActivity(this::withAccess);instrument.waitForIdleSync();
                scenario.onActivity(activity->{
                    assertSame(preferences,activity.getPreferences(0));
                    assertGatewayPicker(activity,"nl-amsterdam-2","ru","nl-amsterdam-1","nl-amsterdam-2");
                    assertEquals("nl",preferences.getString("country",""));assertEquals("tcp",preferences.getString("transport",""));
                    assertEquals("nl-amsterdam-2",preferences.getString("gateway_id",""));
                });
                for(int transportIndex:new int[]{0,3,1,2}){
                    scenario.onActivity(activity->picker(activity,"transports").setSelection(transportIndex));
                    instrument.waitForIdleSync();SystemClock.sleep(200);instrument.waitForIdleSync();
                    scenario.onActivity(activity->{
                        assertGatewayPicker(activity,"nl-amsterdam-2","ru","nl-amsterdam-1","nl-amsterdam-2");
                        assertEquals("nl-amsterdam-2",preferences.getString("gateway_id",""));
                    });
                }
                scenario.onActivity(activity->picker(activity,"countries").setSelection(0));
                instrument.waitForIdleSync();SystemClock.sleep(200);instrument.waitForIdleSync();
                scenario.recreate();instrument.waitForIdleSync();scenario.onActivity(this::withAccess);instrument.waitForIdleSync();
                scenario.onActivity(activity->{
                    assertGatewayPicker(activity,"ru","ru","nl-amsterdam-1","nl-amsterdam-2");
                    assertEquals("ru",preferences.getString("country",""));assertEquals("nl-amsterdam-2",preferences.getString("gateway_id",""));
                    picker(activity,"transports").setSelection(3);
                });
                instrument.waitForIdleSync();SystemClock.sleep(200);instrument.waitForIdleSync();
                scenario.onActivity(activity->{
                    assertGatewayPicker(activity,"ru","ru","nl-amsterdam-1","nl-amsterdam-2");
                    try{
                        java.lang.reflect.Method connect=FriendsActivity.class.getDeclaredMethod("prepareConnect");connect.setAccessible(true);connect.invoke(activity);
                        assertTrue(containsText(activity.getWindow().getDecorView(),activity.getString(R.string.gateway_mesh_unavailable)));
                    }catch(ReflectiveOperationException failure){throw new AssertionError(failure);}
                    assertEquals(previousSession,ConnectionService.sessionId);assertEquals("off",ConnectionService.status);
                    picker(activity,"transports").setSelection(0);
                });
                instrument.waitForIdleSync();SystemClock.sleep(200);instrument.waitForIdleSync();
                scenario.onActivity(activity->{assertGatewayPicker(activity,"ru","ru","nl-amsterdam-1","nl-amsterdam-2");picker(activity,"countries").setSelection(1);});
                instrument.waitForIdleSync();SystemClock.sleep(200);instrument.waitForIdleSync();
                scenario.onActivity(activity->{assertGatewayPicker(activity,"nl-amsterdam-1","ru","nl-amsterdam-1","nl-amsterdam-2");picker(activity,"transports").setSelection(2);});
                instrument.waitForIdleSync();SystemClock.sleep(200);instrument.waitForIdleSync();
                scenario.recreate();instrument.waitForIdleSync();scenario.onActivity(this::withAccess);instrument.waitForIdleSync();
                scenario.onActivity(activity->{
                    assertGatewayPicker(activity,"nl-amsterdam-1","ru","nl-amsterdam-1","nl-amsterdam-2");
                    assertEquals("nl-amsterdam-1",preferences.getString("gateway_id",""));
                    assertEquals(previousSession,ConnectionService.sessionId);
                    picker(activity,"transports").setSelection(3);
                });
                instrument.waitForIdleSync();SystemClock.sleep(200);instrument.waitForIdleSync();
                scenario.recreate();instrument.waitForIdleSync();scenario.onActivity(this::withAccess);instrument.waitForIdleSync();
                scenario.onActivity(activity->{
                    assertGatewayPicker(activity,"nl-amsterdam-1","ru","nl-amsterdam-1","nl-amsterdam-2");
                    picker(activity,"countries").setSelection(2);
                });
                instrument.waitForIdleSync();SystemClock.sleep(200);instrument.waitForIdleSync();
                scenario.recreate();instrument.waitForIdleSync();scenario.onActivity(this::withAccess);instrument.waitForIdleSync();
                scenario.onActivity(activity->{
                    assertGatewayPicker(activity,"nl-amsterdam-2","ru","nl-amsterdam-1","nl-amsterdam-2");
                    assertEquals("telemost",preferences.getString("transport",""));
                    assertEquals("nl",preferences.getString("country",""));
                    assertEquals("nl-amsterdam-2",preferences.getString("gateway_id",""));
                    assertEquals(previousSession,ConnectionService.sessionId);
                });
            }
        }finally{
            android.content.SharedPreferences.Editor restore=preferences.edit();
            for(String key:keys){String value=previous.get(key);if(value==null)restore.remove(key);else restore.putString(key,value);}
            assertTrue(restore.commit());
        }
    }

    private java.util.List<View> activityWindows(){
        java.util.List<View> windows=new java.util.ArrayList<>();
        for(Activity activity:ActivityLifecycleMonitorRegistry.getInstance().getActivitiesInStage(Stage.RESUMED))windows.add(activity.getWindow().getDecorView());
        return windows;
    }
    private void bounds(View root,View view){
        if(view.getVisibility()!=View.VISIBLE)return;
        if(view instanceof ScrollView){
            Rect viewport=new Rect();view.getDrawingRect(viewport);((ViewGroup)root).offsetDescendantRectToMyCoords(view,viewport);
            assertTrue("Scroll viewport must fit",viewport.top>=0&&viewport.bottom<=root.getHeight()&&viewport.left>=0&&viewport.right<=root.getWidth());
            ScrollView scroll=(ScrollView)view;assertEquals("One scroll workspace",1,scroll.getChildCount());
            View content=scroll.getChildAt(0);assertTrue("Scroll content measured",content.getHeight()>0);
            bounds(content,content);return;
        }
        if(view instanceof Button){
            Rect rect=new Rect();view.getDrawingRect(rect);((ViewGroup)root).offsetDescendantRectToMyCoords(view,rect);
            assertTrue("Control extends below viewport",rect.bottom<=root.getHeight());
            assertTrue("Control extends above viewport",rect.top>=0);
            assertTrue("Control extends outside width",rect.left>=0&&rect.right<=root.getWidth());
            assertTrue("Control touch height",view.getHeight()>=TerminalUi.dp(view.getContext(),48));
        }
        if(view instanceof ViewGroup)for(int i=0;i<((ViewGroup)view).getChildCount();i++)bounds(root,((ViewGroup)view).getChildAt(i));
    }
    private void render(FriendsActivity activity,View root,int width,int height,String name){
        root.measure(View.MeasureSpec.makeMeasureSpec(width,View.MeasureSpec.EXACTLY),View.MeasureSpec.makeMeasureSpec(height,View.MeasureSpec.EXACTLY));
        root.layout(0,0,width,height);bounds(root,root);
        save(activity,root,width,height,name);
    }
    private void save(FriendsActivity activity,View root,int width,int height,String name){
        Bitmap image=Bitmap.createBitmap(width,height,Bitmap.Config.ARGB_8888);root.draw(new Canvas(image));
        File dir=activity.getExternalFilesDir("ui-acceptance");assertNotNull(dir);
        try(FileOutputStream out=new FileOutputStream(new File(dir,name))){assertTrue(image.compress(Bitmap.CompressFormat.PNG,100,out));}
        catch(Exception failure){throw new AssertionError("Could not save UI rendering",failure);}finally{image.recycle();}
    }
    private void verifyLoadRendering(FriendsActivity activity,View root,int width,int height) throws ReflectiveOperationException {
        java.lang.reflect.Field samplesField=FriendsActivity.class.getDeclaredField("serverLoads");samplesField.setAccessible(true);
        java.util.Map<String,ServerLoad> samples=(java.util.Map<String,ServerLoad>)samplesField.get(activity);
        java.util.Map<String,ServerLoad> previous=new java.util.HashMap<>(samples);
        java.lang.reflect.Method refresh=FriendsActivity.class.getDeclaredMethod("renderLoad");refresh.setAccessible(true);
        // The words under the header and the sections of the wheel are the scale of the server in use.
        LoadLine line=(LoadLine)part(activity,"loadLine");TerminalUi.Dial dial=(TerminalUi.Dial)part(activity,"dial");
        android.widget.TextView label=line.name,value=line.value;
        try{
            double now=System.currentTimeMillis()/1000.0;
            for(String country:new String[]{"ru","nl","nl-amsterdam-1","nl-amsterdam-2"})samples.put(country,new ServerLoad(country,now,13.8,12.5,7.3,null,false));
            refresh.invoke(activity);
            assertTrue("Unknown channel capacity must show measured CPU",label.getText().toString().contains("CPU"));
            assertEquals("14%",value.getText().toString());assertEquals("13.8 % of the circle",9,dial.lit());
            assertTrue("The load must stay on the screen",label.isShown()&&value.isShown()&&dial.isShown());
            String said=line.getContentDescription().toString();assertTrue("The load is spoken in full: "+said,said.contains("CPU")&&said.endsWith(" · "+value.getText()));
            java.lang.reflect.Method rowMethod=FriendsActivity.class.getDeclaredMethod("serverRow",String.class,View.class,ViewGroup.class,boolean.class);rowMethod.setAccessible(true);
            android.widget.LinearLayout parent=new android.widget.LinearLayout(activity);
            View row=(View)rowMethod.invoke(activity,"nl",null,parent,false);
            assertTrue("Dropdown must label CPU rather than total load",containsText(row,"CPU 14%"));
            render(activity,root,width,height,"dashboard-cpu-load.png");
            render(activity,row,TerminalUi.dp(activity,280),TerminalUi.dp(activity,56),"server-row-cpu-load.png");
            java.lang.reflect.Field countriesField=FriendsActivity.class.getDeclaredField("countries");countriesField.setAccessible(true);
            android.widget.Spinner countries=(android.widget.Spinner)countriesField.get(activity);
            assertTrue("No duplicate assigned Netherlands row beside explicit nodes",countries.getCount()<=3);
            for(int index=1;index<=2;index++){
                String gatewayLabel=activity.getString(index==1?R.string.gateway_amsterdam_1:R.string.gateway_amsterdam_2);
                String gateway="nl-amsterdam-"+index;
                View collapsedRow=(View)rowMethod.invoke(activity,gateway,null,parent,true);
                assertTrue("Collapsed row names the server",containsText(collapsedRow,gatewayLabel));
                assertEquals("Collapsed country label retains disclosure arrow",View.VISIBLE,collapsedRow.findViewWithTag("server_choice_arrow").getVisibility());
                View gatewayRow=(View)rowMethod.invoke(activity,gateway,null,parent,false);
                assertTrue("Exact country/node label",containsText(gatewayRow,gatewayLabel));
                assertTrue("Explicit node CPU measurement is visible",containsText(gatewayRow,"CPU 14%"));
                assertNotNull(gatewayRow.findViewWithTag("server_load_meter"));assertNull("Only the collapsed row opens the choice",gatewayRow.findViewWithTag("server_choice_arrow"));
                boolean selected=gateway.equals(countries.getSelectedItem());
                assertEquals(selected,gatewayRow.isActivated());
                assertEquals(selected?View.VISIBLE:View.INVISIBLE,gatewayRow.findViewWithTag("server_selected").getVisibility());
                assertEquals(selected,gatewayRow.getContentDescription().toString().contains(activity.getString(R.string.gateway_selected)));
                double percent=index==1?84:85;
                samples.put(gateway,new ServerLoad(gateway,now,percent,12.5,7.3,percent,false));
                gatewayRow=(View)rowMethod.invoke(activity,gateway,null,parent,false);
                ServerLoadPresentation presentation=ServerLoadPresentation.from(samples.get(gateway),gateway,now,false);
                assertEquals(index==1?ServerLoadMeter.GREEN:ServerLoadMeter.ORANGE,ServerLoadMeter.color(presentation));
                assertTrue(containsText(gatewayRow,(int)percent+"%"));
                line.show(presentation);dial.load(presentation);assertEquals((int)percent+"%",value.getText().toString());assertEquals(index==1?54:55,dial.lit());
                assertEquals("The number has the colour of the load",ServerLoadMeter.color(presentation),value.getCurrentTextColor());
                render(activity,gatewayRow,TerminalUi.dp(activity,312),TerminalUi.dp(activity,64),"server-netherlands-"+index+".png");
                View meter=gatewayRow.findViewWithTag("server_load_meter");
                assertTrue(meter.getWidth()>=TerminalUi.dp(activity,76));assertTrue(meter.getHeight()>=TerminalUi.dp(activity,6));
                View recycled=(View)rowMethod.invoke(activity,gateway,gatewayRow,parent,true);
                assertNull("Collapsed row must not retain the dropdown check",recycled.findViewWithTag("server_selected"));
                assertNull(recycled.findViewWithTag("server_load_meter"));assertFalse(recycled.isActivated());
            }
            android.widget.LinearLayout list=new android.widget.LinearLayout(activity);list.setOrientation(android.widget.LinearLayout.VERTICAL);list.setBackgroundColor(TerminalUi.SURFACE);
            for(String target:GatewayPicker.targets("auto"))list.addView((View)rowMethod.invoke(activity,target,null,list,false),new android.widget.LinearLayout.LayoutParams(-1,TerminalUi.dp(activity,64)));
            render(activity,list,TerminalUi.dp(activity,312),TerminalUi.dp(activity,192),"server-list.png");
            for(String country:new String[]{"ru","nl","nl-amsterdam-1","nl-amsterdam-2"})samples.put(country,new ServerLoad(country,now-60,13.8,12.5,7.3,null,false));
            refresh.invoke(activity);
            assertFalse("Stale CPU must not remain visible",label.getText().toString().contains("CPU")||value.getText().toString().contains("14%"));assertEquals(0,dial.lit());
            assertFalse(line.getContentDescription().toString().contains("14%"));assertEquals("Unknown load is not zero","—",value.getText().toString());
            assertEquals(TerminalUi.MUTED,ServerLoadMeter.color(ServerLoadPresentation.from(samples.get("nl-amsterdam-2"),"nl-amsterdam-2",now,false)));
            View unknown=(View)rowMethod.invoke(activity,"nl-amsterdam-2",null,parent,false);
            assertTrue("Unknown load is not zero",containsText(unknown,"—"));
        }finally{samples.clear();samples.putAll(previous);refresh.invoke(activity);}
    }
    void verifyPickerLanguage(FriendsActivity activity,String language) throws ReflectiveOperationException {
        if(!"true".equals(InstrumentationRegistry.getArguments().getString("fcInvitationCi")))return;
        assertFalse(activity.getPreferences(0).getBoolean("activated",false));assertEquals("off",ConnectionService.status);
        java.lang.reflect.Field samplesField=FriendsActivity.class.getDeclaredField("serverLoads");samplesField.setAccessible(true);
        java.util.Map<String,ServerLoad> samples=(java.util.Map<String,ServerLoad>)samplesField.get(activity);
        java.util.Map<String,ServerLoad> previous=new java.util.HashMap<>(samples);
        java.lang.reflect.Method rowMethod=FriendsActivity.class.getDeclaredMethod("serverRow",String.class,View.class,ViewGroup.class,boolean.class);rowMethod.setAccessible(true);
        try{
            double now=System.currentTimeMillis()/1000.0;
            String[] targets=GatewayPicker.targets("auto");double[] percentages={24,58,87};
            for(int index=0;index<targets.length;index++)samples.put(targets[index],new ServerLoad(targets[index],now,10,12,7,percentages[index],false));
            for(boolean large:new boolean[]{false,true}){
                android.content.res.Configuration configuration=new android.content.res.Configuration(activity.getResources().getConfiguration());
                configuration.fontScale=large?1.3f:1f;
                android.content.Context context=activity.createConfigurationContext(configuration);
                android.widget.LinearLayout list=new android.widget.LinearLayout(context);list.setOrientation(android.widget.LinearLayout.VERTICAL);list.setBackgroundColor(TerminalUi.SURFACE);
                for(String target:targets)list.addView((View)rowMethod.invoke(activity,target,null,list,false),new android.widget.LinearLayout.LayoutParams(-1,-2));
                int width=TerminalUi.dp(context,large?264:312);
                list.measure(View.MeasureSpec.makeMeasureSpec(width,View.MeasureSpec.EXACTLY),View.MeasureSpec.makeMeasureSpec(0,View.MeasureSpec.UNSPECIFIED));
                render(activity,list,width,list.getMeasuredHeight(),"server-list-"+language+(large?"-large":"")+".png");
                assertPickerTextFits(list);
            }
        }finally{samples.clear();samples.putAll(previous);}
    }
    private void assertPickerTextFits(View view){
        if(view instanceof android.widget.TextView){
            android.widget.TextView text=(android.widget.TextView)view;
            assertNotNull(text.getLayout());assertTrue(text.getMeasuredWidth()>text.getCompoundPaddingLeft()+text.getCompoundPaddingRight());
            assertTrue("Server row text must not clip vertically",text.getLayout().getHeight()<=text.getHeight()-text.getCompoundPaddingTop()-text.getCompoundPaddingBottom());
            for(int line=0;line<text.getLineCount();line++)assertEquals("Server names remain complete",0,text.getLayout().getEllipsisCount(line));
        }
        if(view instanceof ViewGroup)for(int index=0;index<((ViewGroup)view).getChildCount();index++)assertPickerTextFits(((ViewGroup)view).getChildAt(index));
    }
    private void verifyFailureControls(FriendsActivity activity,View root,int width,int height) throws ReflectiveOperationException {
        if(!"true".equals(InstrumentationRegistry.getArguments().getString("fcInvitationCi")))return;
        assertFalse("Synthetic failure requires an empty CI device",activity.getPreferences(0).getBoolean("activated",false));
        assertEquals("off",ConnectionService.status);
        java.lang.reflect.Field busyField=FriendsActivity.class.getDeclaredField("busy");busyField.setAccessible(true);
        java.lang.reflect.Field reconnectField=FriendsActivity.class.getDeclaredField("reconnect");reconnectField.setAccessible(true);
        assertFalse(busyField.getBoolean(activity));assertFalse(reconnectField.getBoolean(activity));
        java.lang.reflect.Method refresh=FriendsActivity.class.getDeclaredMethod("render");refresh.setAccessible(true);
        java.lang.reflect.Field dialField=FriendsActivity.class.getDeclaredField("dial");dialField.setAccessible(true);
        TerminalUi.Dial dial=(TerminalUi.Dial)dialField.get(activity);
        java.lang.reflect.Field statusField=FriendsActivity.class.getDeclaredField("status");statusField.setAccessible(true);
        View statusLabel=(View)statusField.get(activity);
        ConnectionTerminal.Snapshot previous=ConnectionTerminal.VPN.snapshot();boolean previousFailed=ConnectionService.failed;
        try{
            long attempt=ConnectionTerminal.VPN.begin(ConnectionTerminal.Stage.TELEMOST);
            ConnectionTerminal.VPN.end(attempt,ConnectionTerminal.Stage.AUTH,false);ConnectionService.failed=true;
            for(String state:new String[]{"failed","cleanup-required","off","connecting"}){
                ConnectionService.status=state;refresh.invoke(activity);root.measure(View.MeasureSpec.makeMeasureSpec(width,View.MeasureSpec.EXACTLY),View.MeasureSpec.makeMeasureSpec(height,View.MeasureSpec.EXACTLY));root.layout(0,0,width,height);
                for(String fieldName:new String[]{"countries","transports"}){
                    java.lang.reflect.Field field=FriendsActivity.class.getDeclaredField(fieldName);field.setAccessible(true);
                    View selector=(View)field.get(activity);
                    assertTrue(state,selector.isShown());
                    assertEquals(state,"failed".equals(state)||"off".equals(state),selector.isEnabled());
                }
                assertEquals(activity.getString("off".equals(state)?R.string.connect:"connecting".equals(state)?android.R.string.cancel:R.string.disconnect),dial.getContentDescription());
                if("failed".equals(state)){
                    assertTrue("Failure history remains reachable",statusLabel.isShown()&&statusLabel.hasOnClickListeners());
                    android.widget.TextView reason=((StateBlock)part(part(activity,"full"),"state")).note;
                    assertTrue("The reason of the failure and the way to its details stay in sight",reason.isShown()&&reason.hasOnClickListeners()&&reason.getText().toString().contains(activity.getString(R.string.what_happened).replace(' ','\u00a0')));
                    render(activity,root,width,height,"dashboard-failed-controls.png");
                }
            }
            ConnectionService.status="failed";busyField.setBoolean(activity,true);refresh.invoke(activity);
            for(String fieldName:new String[]{"countries","transports"}){
                java.lang.reflect.Field field=FriendsActivity.class.getDeclaredField(fieldName);field.setAccessible(true);
                assertFalse(((View)field.get(activity)).isEnabled());
            }
            assertEquals(ConnectionTerminal.Stage.AUTH,ConnectionTerminal.VPN.snapshot().lines.get(1));
        }finally{
            ConnectionService.status="off";ConnectionService.failed=previousFailed;busyField.setBoolean(activity,false);
            for(String fieldName:new String[]{"attempt","finished","success"}){
                java.lang.reflect.Field field=ConnectionTerminal.class.getDeclaredField(fieldName);field.setAccessible(true);
                if("attempt".equals(fieldName))field.setLong(ConnectionTerminal.VPN,previous.attempt);
                else field.setBoolean(ConnectionTerminal.VPN,"finished".equals(fieldName)?previous.finished:previous.success);
            }
            java.lang.reflect.Field linesField=ConnectionTerminal.class.getDeclaredField("lines");linesField.setAccessible(true);
            java.util.List<ConnectionTerminal.Stage> lines=(java.util.List<ConnectionTerminal.Stage>)linesField.get(ConnectionTerminal.VPN);
            lines.clear();lines.addAll(previous.lines);refresh.invoke(activity);
        }
    }
    /** MESH may go on through another server by itself; the screen then names both of them, also in large text on a small phone. */
    private void verifySubstitute(FriendsActivity activity,View root,int width,int height) throws ReflectiveOperationException {
        if(!"true".equals(InstrumentationRegistry.getArguments().getString("fcInvitationCi")))return;
        assertFalse("Synthetic connection requires an empty CI device",activity.getPreferences(0).getBoolean("activated",false));
        assertEquals("off",ConnectionService.status);
        java.lang.reflect.Field detailField=FriendsActivity.class.getDeclaredField("detail");detailField.setAccessible(true);
        java.lang.reflect.Field chosenField=FriendsActivity.class.getDeclaredField("activeCountry");chosenField.setAccessible(true);
        java.lang.reflect.Method refresh=FriendsActivity.class.getDeclaredMethod("render");refresh.setAccessible(true);
        android.widget.TextView detail=(android.widget.TextView)detailField.get(activity);View map=(View)part(activity,"dashboardMap");
        Object previousChosen=chosenField.get(activity);String previousTransport=ConnectionService.activeTransport;CharSequence previousText=detail.getText();
        String first=activity.getString(R.string.gateway_amsterdam_1),second=activity.getString(R.string.gateway_amsterdam_2);
        try{
            chosenField.set(activity,"nl-amsterdam-1");ConnectionService.activeTransport="restricted";ConnectionService.status="connecting";detail.setText("");
            refresh.invoke(activity);
            assertEquals("The chosen server needs no remark","",detail.getText().toString());assertTrue(map.getContentDescription().toString().contains(first));
            ConnectionService.substituteGateway="nl-amsterdam-2";refresh.invoke(activity);
            assertEquals(activity.getString(R.string.gateway_mesh_substitute,first,second),detail.getText().toString());
            assertTrue("The replaced server must be named on the screen",detail.isShown());
            assertTrue("The server in use must be the shown one",map.getContentDescription().toString().contains(second)&&!map.getContentDescription().toString().contains(first));
            render(activity,root,TerminalUi.dp(activity,320),TerminalUi.dp(activity,512),"dashboard-mesh-substitute-320x512.png");
            for(String language:new String[]{"ru","en"}){
                android.content.res.Configuration configuration=new android.content.res.Configuration(activity.getResources().getConfiguration());
                configuration.setLocale(java.util.Locale.forLanguageTag(language));configuration.fontScale=1.3f;
                android.content.Context context=activity.createConfigurationContext(configuration);
                android.widget.TextView line=TerminalUi.compactLabel(new android.widget.LinearLayout(context),context.getString(R.string.gateway_mesh_substitute,
                    context.getString(R.string.gateway_amsterdam_1),context.getString(R.string.gateway_amsterdam_2)),12,TerminalUi.MUTED);
                line.setMaxLines(detail.getMaxLines());line.setEllipsize(detail.getEllipsize());
                line.measure(View.MeasureSpec.makeMeasureSpec(detail.getWidth(),View.MeasureSpec.EXACTLY),View.MeasureSpec.makeMeasureSpec(0,View.MeasureSpec.UNSPECIFIED));
                line.layout(0,0,line.getMeasuredWidth(),line.getMeasuredHeight());assertPickerTextFits(line);
            }
            render(activity,root,width,height,"dashboard-mesh-substitute.png");
            ConnectionService.substituteGateway=null;refresh.invoke(activity);
            assertEquals("The remark ends together with the use of the other server","",detail.getText().toString());
        }finally{
            ConnectionService.status="off";ConnectionService.substituteGateway=null;ConnectionService.activeTransport=previousTransport;
            chosenField.set(activity,previousChosen);refresh.invoke(activity);detail.setText(previousText);
        }
    }
    @Test public void workspaceScrollsIndependentlyAndNavigationFits() throws Exception {
        Instrumentation instrument=InstrumentationRegistry.getInstrumentation();
        String pkg=instrument.getTargetContext().getPackageName();
        android.content.SharedPreferences preferences=instrument.getTargetContext().getSharedPreferences(FriendsActivity.class.getName(),0);
        String priorCountry=preferences.getString("country","ru"),priorTransport=preferences.getString("transport","tcp");
        // MIUI may block startActivitySync from a background test runner. Launch through
        // the standard shell activity command, then inspect this instrumented process.
        try(android.os.ParcelFileDescriptor command=instrument.getUiAutomation().executeShellCommand(
                "am start -n "+pkg+"/com.familyconnect.app.FriendsActivity")){
            try(java.io.FileInputStream input=new java.io.FileInputStream(command.getFileDescriptor())){while(input.read()!=-1){}}
        }
        AtomicReference<FriendsActivity> found=new AtomicReference<>();
        long deadline=SystemClock.uptimeMillis()+15000;
        while(found.get()==null&&SystemClock.uptimeMillis()<deadline){
            instrument.runOnMainSync(()->{
                for(Activity activity:ActivityLifecycleMonitorRegistry.getInstance().getActivitiesInStage(Stage.RESUMED)){
                    if(activity instanceof FriendsActivity&&activity.findViewById(android.R.id.content).getWidth()>0)found.set((FriendsActivity)activity);
                }
            });
            if(found.get()==null)SystemClock.sleep(100);
        }
        assertNotNull("Friends dashboard did not resume within 15 seconds",found.get());
        instrument.runOnMainSync(()->found.get().navigate(0));
        SystemClock.sleep(1300);
        if(!preferences.getBoolean("activated",false)){
            instrument.runOnMainSync(()->{
                FriendsActivity activity=found.get();View root=((ViewGroup)activity.findViewById(android.R.id.content)).getChildAt(0);
                assertTrue("Without access the screen asks for an invitation",containsText(root,activity.getString(R.string.home_closed)));
                assertFalse("Without access there is no server to choose",picker(activity,"countries").isShown()||picker(activity,"transports").isShown());
                try{assertEquals(activity.getString(R.string.friends_activate),((View)part(activity,"dial")).getContentDescription().toString());}catch(ReflectiveOperationException failure){throw new AssertionError(failure);}
                render(activity,root,root.getWidth(),root.getHeight(),"dashboard-no-access.png");withAccess(activity);
            });
            SystemClock.sleep(500);
        }
        instrument.runOnMainSync(()->{
            FriendsActivity activity=found.get();
            View root=((ViewGroup)activity.findViewById(android.R.id.content)).getChildAt(0);
            int w=root.getWidth(),h=root.getHeight();assertTrue(w>0&&h>0);
            try{
                for(String fieldName:new String[]{"countries","transports"}){
                    java.lang.reflect.Field f=FriendsActivity.class.getDeclaredField(fieldName);f.setAccessible(true);
                    View selector=(View)f.get(activity);assertTrue("Selectors belong beside the readings",selector.getParent() instanceof LiveNetworkPanel);
                    assertTrue("Inline selector must be visible",selector.isShown());
                    assertTrue("Inline selector must have usable width",selector.getWidth()>TerminalUi.dp(activity,80));
                    android.widget.Spinner picker=(android.widget.Spinner)selector;
                    assertNotNull("Selected label must exist",picker.getSelectedView());
                    assertTrue("Selected label must be measured",picker.getSelectedView().getMeasuredWidth()>TerminalUi.dp(activity,60));
                }
                verifyLoadRendering(activity,root,w,h);
                verifyFailureControls(activity,root,w,h);
                verifySubstitute(activity,root,w,h);
            }catch(ReflectiveOperationException e){throw new AssertionError(e);}

            assertNull("No duplicate route button",findButton(root,activity.getString(R.string.dashboard_route)));
            assertNull("Activation moved to settings",findButton(root,activity.getString(R.string.friends_activate)));
            assertFalse("Version belongs in settings",containsText(root,TerminalUi.version(activity)));
            try{
                render(activity,root,w,h,"dashboard-native.png");
                render(activity,root,TerminalUi.dp(activity,320),TerminalUi.dp(activity,512),"dashboard-320x512.png");
                View navigation=root.findViewWithTag("exit_navigation");assertNotNull("Navigation remains outside workspace",navigation);
                assertSame("Navigation is a fixed root child",root,navigation.getParent());
                ScrollView workspace=null;
                for(int index=0;index<((ViewGroup)root).getChildCount();index++)if(((ViewGroup)root).getChildAt(index) instanceof ScrollView)workspace=(ScrollView)((ViewGroup)root).getChildAt(index);
                assertNotNull("Dashboard has an independent workspace",workspace);
                assertTrue("Workspace must not cover navigation",workspace.getBottom()<=navigation.getTop());
                int navigationTop=navigation.getTop();workspace.scrollTo(0,workspace.getChildAt(0).getHeight());
                assertEquals("Navigation must not scroll",navigationTop,navigation.getTop());workspace.scrollTo(0,0);
            }finally{root.measure(View.MeasureSpec.makeMeasureSpec(w,View.MeasureSpec.EXACTLY),View.MeasureSpec.makeMeasureSpec(h,View.MeasureSpec.EXACTLY));root.layout(0,0,w,h);root.requestLayout();}
            // Draw both switch states without changing preferences or the real VPN.
            android.widget.LinearLayout states=new android.widget.LinearLayout(activity);states.setOrientation(1);states.setBackgroundColor(TerminalUi.BACKGROUND);
            for(boolean checked:new boolean[]{false,true}){
                TerminalToggle toggle=new TerminalToggle(activity);toggle.setText(R.string.dashboard_motion);toggle.setMotion(false);toggle.setChecked(checked);
                states.addView(toggle,new android.widget.LinearLayout.LayoutParams(-1,TerminalUi.dp(activity,52)));
            }
            render(activity,states,TerminalUi.dp(activity,360),TerminalUi.dp(activity,104),"switch-states.png");
            // Synthetic conversation only: never send messages to real contacts.
            java.util.concurrent.atomic.AtomicReference<String> sent=new java.util.concurrent.atomic.AtomicReference<>();
            ChatThreadView sample=new ChatThreadView(activity,"Привет ",ignored->{},sent::set);
            com.google.gson.JsonObject history=new com.google.gson.JsonObject();history.addProperty("offset",0);history.addProperty("total",2);history.add("next_offset",com.google.gson.JsonNull.INSTANCE);
            com.google.gson.JsonArray messages=new com.google.gson.JsonArray();
            for(boolean outgoing:new boolean[]{false,true}){com.google.gson.JsonObject m=new com.google.gson.JsonObject();m.addProperty("text",outgoing?"UI TEST: ICQ :) ;)":"UI TEST: Привет! :D");m.addProperty("timestamp",1_790_000_000);m.addProperty("status",outgoing?"delivered":"received");m.addProperty("outgoing",outgoing);messages.add(m);}history.add("messages",messages);
            sample.show(history,()->{},()->{});sample.insertSmiley(":)");assertEquals("Привет :)",sample.composer.getText().toString());
            sample.composer.setSelection(3);sample.show(history,()->{},()->{});assertEquals("Refresh must preserve cursor",3,sample.composer.getSelectionStart());
            assertEquals("Refresh must preserve draft","Привет :)",sample.composer.getText().toString());
            assertTrue("ICQ GIF spans must be bound",countSmileySpans(sample)>=3);
            // First and subsequent text lines must reserve the full animated frame.
            ChatSmileyTextView multiline=new ChatSmileyTextView(activity);TerminalUi.textStyle(multiline,24,TerminalUi.TEXT);multiline.setMessage(":)\n*DANCE*");multiline.setTextIsSelectable(true);
            multiline.measure(View.MeasureSpec.makeMeasureSpec(TerminalUi.dp(activity,200),View.MeasureSpec.EXACTLY),View.MeasureSpec.makeMeasureSpec(0,View.MeasureSpec.UNSPECIFIED));multiline.layout(0,0,multiline.getMeasuredWidth(),multiline.getMeasuredHeight());
            android.text.Spanned spanText=(android.text.Spanned)multiline.getText();
            for(android.text.style.ImageSpan span:spanText.getSpans(0,spanText.length(),android.text.style.ImageSpan.class)){int line=multiline.getLayout().getLineForOffset(spanText.getSpanStart(span));assertTrue("Full GIF top fits the line",multiline.getLayout().getLineBaseline(line)-span.getDrawable().getBounds().height()>=multiline.getLayout().getLineTop(line));}

            findButton(sample,"➤").performClick();assertEquals("Send preserves original token text","Привет :)",sent.get());
            for(int height:new int[]{512,320}){int width=TerminalUi.dp(activity,320),pixels=TerminalUi.dp(activity,height);sample.measure(View.MeasureSpec.makeMeasureSpec(width,View.MeasureSpec.EXACTLY),View.MeasureSpec.makeMeasureSpec(pixels,View.MeasureSpec.EXACTLY));sample.layout(0,0,width,pixels);Rect composerBounds=new Rect();sample.composer.getDrawingRect(composerBounds);sample.offsetDescendantRectToMyCoords(sample.composer,composerBounds);assertTrue("Composer fits resized viewport",composerBounds.bottom<=pixels&&composerBounds.top>=0);if(height==512)save(activity,sample,width,pixels,"conversation-synthetic.png");}
            sample.setForeground(false);
            Button settings=findButton(root,activity.getString(R.string.dashboard_settings_short));assertNotNull(settings);settings.performClick();
        });
        {
            SystemClock.sleep(400);
            instrument.runOnMainSync(()->{
                FriendsActivity activity=found.get();
                for(View window:activityWindows()){
                    if(window==activity.getWindow().getDecorView()&&window.isShown()&&window.getWidth()>0){
                        save(activity,window,window.getWidth(),window.getHeight(),"settings-native.png");
                        Button close=findButton(window,activity.getString(R.string.dashboard_status));if(close!=null)close.performClick();
                    }
                }
            });
            instrument.runOnMainSync(()->{
                FriendsActivity activity=found.get();View root=activity.findViewById(android.R.id.content);
                Button route=findButton(root,activity.getString(R.string.dashboard_route_short));assertNotNull(route);route.performClick();
            });
            AtomicReference<Bitmap> globe=new AtomicReference<>();
            SystemClock.sleep(400);
            instrument.runOnMainSync(()->{
                FriendsActivity activity=found.get();boolean captured=false;
                for(View window:activityWindows()){
                    RouteMapView visibleMap=findMap(window);
                    if(window==found.get().getWindow().getDecorView()&&window.isShown()&&visibleMap!=null){
                        assertTrue("Route must occupy the full viewport",window.getHeight()>=activity.findViewById(android.R.id.content).getHeight());
                        save(activity,window,window.getWidth(),window.getHeight(),"route-native.png");captured=true;
                        RouteMapView map=findMap(window);assertNotNull(map);
                        assertNull("Navigation replaces back button",findButton(window,activity.getString(R.string.route_back)));
                        String server=activity.getString(R.string.gateway_amsterdam_2);map.update("nl-amsterdam-2",server,RouteSign.OFF,false);
                        assertTrue("The globe must name the chosen server",map.getContentDescription().toString().contains(server));globe.set(smallPicture(map));
                        float x=map.getWidth()/2f,y=map.getHeight()/2f;long time=SystemClock.uptimeMillis();
                        for(int step=0;step<=8;step++)touch(map,time,time+step*16,step==0?0:step==8?1:2,x-step*map.getWidth()/24f,y);
                        assertFalse("A finger must turn the globe",globe.get().sameAs(smallPicture(map)));time+=1000;
                        touch(map,time,time,0,x,y);touch(map,time,time+30,1,x,y);touch(map,time+130,time+130,0,x,y);touch(map,time+130,time+160,1,x,y);
                        assertTrue("A double tap must return the globe to the server",globe.get().sameAs(smallPicture(map)));
                    }
                }
                assertTrue("Route rendering missing",captured);
            });
            SystemClock.sleep(400);
            instrument.runOnMainSync(()->{
                FriendsActivity activity=found.get();
                for(View window:activityWindows()){
                    RouteMapView visibleMap=findMap(window);
                    if(window==found.get().getWindow().getDecorView()&&window.isShown()&&visibleMap!=null){
                        assertTrue("The line must not pass for the real way of the traffic",containsText(window,activity.getString(R.string.route_note)));
                        assertTrue("The globe must describe itself",visibleMap.getContentDescription().toString().startsWith(activity.getString(R.string.globe_title)));
                        findButton(window,activity.getString(R.string.dashboard_status)).performClick();
                    }
                }
            });
        }
        instrument.runOnMainSync(()->{
            FriendsActivity activity=found.get();
            assertTabs(activity.findViewById(android.R.id.content),activity,0);
            android.widget.ImageView icon=new android.widget.ImageView(activity);
            icon.setImageDrawable(activity.getApplicationInfo().loadIcon(activity.getPackageManager()));
            render(activity,icon,TerminalUi.dp(activity,144),TerminalUi.dp(activity,144),"launcher-icon.png");
            findButton(activity.findViewById(android.R.id.content),activity.getString(R.string.dashboard_chats)).performClick();
        });
        AtomicReference<ChatActivity> chat=new AtomicReference<>();
        long chatDeadline=SystemClock.uptimeMillis()+20000;
        while(chat.get()==null&&SystemClock.uptimeMillis()<chatDeadline){
            instrument.runOnMainSync(()->{for(Activity a:ActivityLifecycleMonitorRegistry.getInstance().getActivitiesInStage(Stage.RESUMED))if(a instanceof ChatActivity&&a.findViewById(android.R.id.content).getWidth()>0)chat.set((ChatActivity)a);});
            if(chat.get()==null)SystemClock.sleep(100);
        }
        assertNotNull("Messenger tab must open",chat.get());SystemClock.sleep(500);
        instrument.runOnMainSync(()->{
            View root=chat.get().findViewById(android.R.id.content);assertTabs(root,chat.get(),1);
            save(found.get(),root,root.getWidth(),root.getHeight(),"messenger-native.png");
            findButton(root,chat.get().getString(R.string.dashboard_route_short)).performClick();
        });
        SystemClock.sleep(700);
        instrument.runOnMainSync(()->{
            boolean routeFound=false;
            for(View window:activityWindows()){
                RouteMapView visibleMap=findMap(window);
                if(window==found.get().getWindow().getDecorView()&&window.isShown()&&visibleMap!=null){assertTabs(window,found.get(),2);findButton(window,found.get().getString(R.string.dashboard_settings_short)).performClick();routeFound=true;}
            }
            assertTrue("Messenger must navigate directly to route",routeFound);
        });
        SystemClock.sleep(400);
        instrument.runOnMainSync(()->{
            boolean settingsFound=false;
            for(View window:activityWindows()){
                Button settings=findButton(window,found.get().getString(R.string.dashboard_settings_short));
                if(window.isShown()&&settings!=null&&settings.isSelected()){assertTabs(window,found.get(),3);findButton(window,found.get().getString(R.string.dashboard_status)).performClick();settingsFound=true;}
            }
            assertTrue("Settings must retain navigation",settingsFound);
        });
        // Real attached/focused selectable text: validate the animation clock before
        // taking software snapshots, so snapshots themselves cannot drive the test.
        AtomicReference<android.app.Dialog> animationDialog=new AtomicReference<>();
        AtomicReference<ChatSmileyTextView> animated=new AtomicReference<>();
        instrument.runOnMainSync(()->{
            FriendsActivity activity=found.get();android.app.Dialog dialog=new android.app.Dialog(activity);
            ChatSmileyTextView smiley=new ChatSmileyTextView(activity);TerminalUi.textStyle(smiley,30,TerminalUi.TEXT);smiley.setBackgroundColor(TerminalUi.BACKGROUND);smiley.setMessage("UI TEST *DANCE* :D");smiley.setTextIsSelectable(true);smiley.setForegroundActive(true);
            dialog.setContentView(smiley);dialog.show();dialog.getWindow().setLayout(TerminalUi.dp(activity,300),TerminalUi.dp(activity,100));animationDialog.set(dialog);animated.set(smiley);
        });
        try{
            // A GIF moves only in the window in front, and a slow emulator may need a while to bring the new window there.
            AtomicReference<Boolean> front=new AtomicReference<>(false);long frontDeadline=SystemClock.uptimeMillis()+15000;
            while(!front.get()&&SystemClock.uptimeMillis()<frontDeadline){instrument.runOnMainSync(()->front.set(animated.get().hasWindowFocus()));if(!front.get())SystemClock.sleep(50);}
            assertTrue("The window with the GIF must come to the front",front.get());
            SystemClock.sleep(400);long first=smileyTime(instrument,animated.get());SystemClock.sleep(500);long second=smileyTime(instrument,animated.get());assertTrue("Visible GIF clock must advance without external drawing",second>first);
            AtomicReference<Bitmap> firstFrame=new AtomicReference<>();instrument.runOnMainSync(()->firstFrame.set(smileyFrame(animated.get())));
            boolean different=false;
            for(int attempt=0;attempt<8&&!different;attempt++){SystemClock.sleep(250);AtomicReference<Bitmap> later=new AtomicReference<>();instrument.runOnMainSync(()->later.set(smileyFrame(animated.get())));different=!firstFrame.get().sameAs(later.get());later.get().recycle();}
            firstFrame.get().recycle();assertTrue("GIF pixels must change across frames",different);
            instrument.runOnMainSync(()->animated.get().setForegroundActive(false));long paused=smileyTime(instrument,animated.get());SystemClock.sleep(300);assertEquals("Inactive GIF clock must stop",paused,smileyTime(instrument,animated.get()));
            instrument.runOnMainSync(()->animated.get().setForegroundActive(true));SystemClock.sleep(400);assertTrue("GIF must resume",smileyTime(instrument,animated.get())>paused);
            // The picture of *DANCE* lasts 1.6 seconds. After its three rounds it stands on its first frame until the message is touched.
            instrument.runOnMainSync(()->smileyTime(animated.get(),3*1600-1));SystemClock.sleep(600);long rest=smileyTime(instrument,animated.get());
            assertTrue("The last round must end",rest>=3*1600);SystemClock.sleep(400);assertEquals("A GIF must rest after three rounds",rest,smileyTime(instrument,animated.get()));
            instrument.runOnMainSync(()->{
                Bitmap resting=smileyFrame(animated.get());animated.get().setForegroundActive(false);smileyTime(animated.get(),0);
                Bitmap opening=smileyFrame(animated.get());assertTrue("A resting GIF must show its first frame",resting.sameAs(opening));resting.recycle();opening.recycle();
                smileyTime(animated.get(),rest);animated.get().setForegroundActive(true);animated.get().performClick();
            });
            SystemClock.sleep(400);long again=smileyTime(instrument,animated.get());assertTrue("A tap must start the GIF again",again>0&&again<rest);
        }finally{instrument.runOnMainSync(()->animationDialog.get().dismiss());}
        assertEquals("Opening screens must preserve country",priorCountry,preferences.getString("country","ru"));
        assertEquals("Opening screens must preserve transport",priorTransport,preferences.getString("transport","tcp"));
    }
    private long smileyTime(Instrumentation instrument,ChatSmileyTextView view){
        java.util.concurrent.atomic.AtomicLong time=new java.util.concurrent.atomic.AtomicLong();instrument.runOnMainSync(()->{try{java.lang.reflect.Field field=ChatSmileyTextView.class.getDeclaredField("time");field.setAccessible(true);time.set(field.getLong(view));}catch(Exception failure){throw new AssertionError(failure);}});return time.get();
    }
    private void smileyTime(ChatSmileyTextView view,long time){try{java.lang.reflect.Field field=ChatSmileyTextView.class.getDeclaredField("time");field.setAccessible(true);field.setLong(view,time);}catch(Exception failure){throw new AssertionError(failure);}}
    private Bitmap smileyFrame(ChatSmileyTextView view){Bitmap bitmap=Bitmap.createBitmap(view.getWidth(),view.getHeight(),Bitmap.Config.ARGB_8888);view.draw(new Canvas(bitmap));return bitmap;}
    private int countSmileySpans(View view){
        int count=0;if(view instanceof ChatSmileyTextView&&((ChatSmileyTextView)view).getText() instanceof android.text.Spanned){android.text.Spanned text=(android.text.Spanned)((ChatSmileyTextView)view).getText();count=text.getSpans(0,text.length(),android.text.style.ImageSpan.class).length;}
        if(view instanceof ViewGroup)for(int i=0;i<((ViewGroup)view).getChildCount();i++)count+=countSmileySpans(((ViewGroup)view).getChildAt(i));return count;
    }
    private void assertTabs(View root,Activity activity,int selected){
        int[] ids={R.string.dashboard_status,R.string.dashboard_chats,R.string.dashboard_route_short,R.string.dashboard_settings_short};
        for(int i=0;i<ids.length;i++){Button button=findButton(root,activity.getString(ids[i]));assertNotNull("Missing persistent tab",button);assertTrue(button.isShown());assertEquals(i==selected,button.isSelected());}
    }
    private void touch(View view,long down,long time,int action,float x,float y){android.view.MotionEvent event=android.view.MotionEvent.obtain(down,time,action,x,y,0);view.dispatchTouchEvent(event);event.recycle();}
    private Bitmap smallPicture(View view){Bitmap image=Bitmap.createBitmap(view.getWidth()/2,view.getHeight()/2,Bitmap.Config.ARGB_8888);Canvas canvas=new Canvas(image);canvas.scale(.5f,.5f);view.draw(canvas);return image;}
    private RouteMapView findMap(View view){
        if(view instanceof RouteMapView)return (RouteMapView)view;
        if(view instanceof ViewGroup)for(int i=0;i<((ViewGroup)view).getChildCount();i++){RouteMapView found=findMap(((ViewGroup)view).getChildAt(i));if(found!=null)return found;}
        return null;
    }
    private boolean containsText(View view,String text){
        if(view instanceof android.widget.TextView&&text.contentEquals(((android.widget.TextView)view).getText()))return true;
        if(view instanceof ViewGroup)for(int i=0;i<((ViewGroup)view).getChildCount();i++)if(containsText(((ViewGroup)view).getChildAt(i),text))return true;
        return false;
    }
    private Button findButton(View view,String text){
        if(view instanceof Button&&text.contentEquals(((Button)view).getText()))return (Button)view;
        if(view instanceof ViewGroup)for(int i=0;i<((ViewGroup)view).getChildCount();i++){
            Button found=findButton(((ViewGroup)view).getChildAt(i),text);if(found!=null)return found;
        }
        return null;
    }
    @Test public void switchesFollowStateWithoutTriggeringConnection(){
        Instrumentation instrument=InstrumentationRegistry.getInstrumentation();
        // Packaging regression: compressed APK libraries must load in the target process.
        NativeTcp.load(instrument.getTargetContext());
        instrument.runOnMainSync(()->{
            TerminalToggle toggle=new TerminalToggle(instrument.getTargetContext());toggle.setText(R.string.dashboard_motion);toggle.setMotion(false);
            toggle.setControlled(true);toggle.performClick();assertFalse(toggle.isChecked());
            toggle.setChecked(true);assertTrue(toggle.isChecked());
            toggle.setControlled(false);toggle.performClick();assertFalse(toggle.isChecked());
            toggle.performClick();assertTrue(toggle.isChecked());
        });
    }
}
