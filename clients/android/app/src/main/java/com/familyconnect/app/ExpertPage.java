package com.familyconnect.app;

import android.content.Context;
import android.os.SystemClock;
import android.widget.LinearLayout;
import android.widget.TextView;

/** The page «Для специалистов»: things that are needed only when the support asks for them. */
final class ExpertPage implements SettingsUi.Part {
    private static final int HOUR=3600000;
    private final FriendsActivity activity;private final TextView steps,ready,entitled,mesh,usb;private final Rows.Choice profiles;private final Knob knob;
    /** The last state of the VPN for which the line about the course of the connection was made. */
    private String told;private boolean checking,asking;private String usbUntil="";
    ExpertPage(FriendsActivity activity,SettingsPage page){
        this.activity=activity;
        Rows.say(Rows.frame(page.column),activity.getString(R.string.expert_lead),12,TerminalUi.MUTED,12,12);

        LinearLayout checks=Rows.frame(page.column);Rows.heading(checks,R.string.expert_checks);
        steps=Rows.way(checks,R.string.steps_title,activity::openSteps);Rows.rowOf(steps).setTag("expert_steps");
        ready=check(checks,R.string.readiness_title,"expert_ready",R.string.ready_note,this::inspect);entitled=check(checks,R.string.entitled_title,"expert_entitled",R.string.entitled_note,this::entitlement);

        LinearLayout profile=Rows.frame(page.column);profile.setTag("expert_mesh");Rows.heading(profile,R.string.mesh_title);String[] notes=activity.getResources().getStringArray(R.array.mesh_notes);
        profiles=new Rows.Choice(profile,this::profile);for(int index=0;index<notes.length;index++)profiles.add("P"+index,notes[index]);
        mesh=Rows.say(profile,"",12,TerminalUi.MUTED,11,13);

        LinearLayout support=Rows.frame(page.column);Rows.heading(support,"USB");knob=new Knob(activity,false);usb=Rows.flip(support,R.string.usb_title,knob,this::flipUsb);Rows.rowOf(usb).setTag("expert_usb");
    }
    private TextView check(LinearLayout list,int name,String tag,int note,Runnable action){
        TextView value=Rows.fact(list,name);LinearLayout row=Rows.rowOf(value);row.setTag(tag);Rows.link(row,R.string.expert_check);Rows.press(row,action);value.setText(note);value.setAccessibilityLiveRegion(android.view.View.ACCESSIBILITY_LIVE_REGION_POLITE);return value;
    }

    /** Reads what this phone keeps: settings, key and servers. Nothing is asked for in the network. */
    private void inspect(){
        if(checking)return;
        checking=true;Rows.set(ready,activity.getString(R.string.expert_checking),TerminalUi.MUTED);Context app=activity.getApplicationContext();boolean access=activity.access();
        activity.worker().execute(()->{
            String summary=FriendsReadiness.inspect(app,access);
            activity.runOnUiThread(()->{
                checking=false;if(activity.isFinishing()||activity.isDestroyed())return;
                boolean good=summary.contains("activated: true")&&summary.contains("identity: PRESENT\n")&&summary.contains("normal_provisioning: PRESENT_VALID")&&summary.contains("usable: true");
                Rows.set(ready,activity.getString(good?R.string.ready_good:R.string.ready_bad),good?TerminalUi.MINT:TerminalUi.AMBER);if(!ready.isAttachedToWindow())return;
                Sheet sheet=new Sheet(activity,activity.getString(R.string.readiness_title),activity.getString(R.string.ready_lead));sheet.say(summary);activity.open(sheet);
            });
        });
    }
    /** Asks the service whether the access of this device is open. */
    private void entitlement(){
        if(asking)return;
        asking=true;Rows.set(entitled,activity.getString(R.string.expert_checking),TerminalUi.MUTED);Context app=activity.getApplicationContext();
        activity.worker().execute(()->{
            int answer;
            try{answer=new FriendsAccessAndroid(app,SystemClock.elapsedRealtime()+20000).deviceStatus().isEmpty()?R.string.entitled_closed:R.string.entitled_open;}catch(Exception unavailable){answer=R.string.entitled_unknown;}
            int words=answer;activity.runOnUiThread(()->{asking=false;if(!activity.isDestroyed())Rows.set(entitled,activity.getString(words),words==R.string.entitled_open?TerminalUi.MINT:words==R.string.entitled_closed?TerminalUi.CORAL:TerminalUi.AMBER);});
        });
    }
    private void profile(int index){
        if(!SpeedProfile.canSelect(ConnectionService.status,activity.busy()))return;
        SpeedProfile.save(activity,index);live();
    }
    private void flipUsb(){
        if(SupportAutomation.ACCESS.active(SystemClock.elapsedRealtime())){SupportAutomation.ACCESS.disable();live();return;}
        activity.open(HelpPage.consent(activity,R.string.usb_window,R.string.usb_lead,()->{SupportAutomation.ACCESS.enable(SystemClock.elapsedRealtime());live();},R.string.usb_text));
    }

    @Override public void live(){
        boolean free=SpeedProfile.canSelect(ConnectionService.status,activity.busy());profiles.choose(SpeedProfile.read(activity));profiles.enable(free);Rows.set(mesh,activity.getString(free?R.string.mesh_speed_hint:R.string.mesh_shut));
        long left=SupportAutomation.ACCESS.left(SystemClock.elapsedRealtime());knob.set(left>0);
        // The time is worked out once: a few milliseconds must not make it jump to the next minute and back.
        if(left<=0)usbUntil="";else if(usbUntil.isEmpty()||left>HOUR-1000)usbUntil=activity.getString(R.string.usb_until,Moments.time(activity,System.currentTimeMillis()+left));
        Rows.set(usb,left>0?usbUntil:activity.getString(R.string.usb_note));
        ConnectionTerminal.Snapshot vpn=ConnectionTerminal.VPN.snapshot();String status=ConnectionService.status,now=status+" "+vpn.attempt+" "+vpn.lines.size();
        if(now.equals(told))return;
        told=now;
        if(status.equals("on"))Rows.set(steps,activity.getString(R.string.steps_on),TerminalUi.MUTED);
        else if(status.equals("failed"))Rows.set(steps,activity.getString(AttemptView.brief(ConnectionService.failureMessage)),TerminalUi.CORAL);
        else if(!status.equals("off"))Rows.set(steps,vpn.lines.isEmpty()?activity.getString(R.string.home_connecting):activity.getString(R.string.steps_now,AttemptView.words(activity.getResources().getStringArray(R.array.connection_terminal_stages)[vpn.lines.get(vpn.lines.size()-1).ordinal()])),TerminalUi.MUTED);
        else{
            com.google.gson.JsonObject last=Diagnostics.latestAttempt(activity);boolean bad=last!=null&&(ConnectionAttempts.failed(last)||ConnectionAttempts.transferStalled(last));
            Rows.set(steps,last==null?activity.getString(R.string.attempt_none):Moments.when(activity,last.get("started_at_ms").getAsLong())+". "+activity.getString(AttemptView.outcome(last)),bad?TerminalUi.CORAL:TerminalUi.MUTED);
        }
    }
    @Override public void stored(){told=null;}
}
