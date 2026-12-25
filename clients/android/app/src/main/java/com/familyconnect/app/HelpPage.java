package com.familyconnect.app;

import android.content.Context;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.ImageButton;
import android.widget.LinearLayout;
import android.widget.TextView;
import com.google.gson.JsonObject;

/** The page «Помощь»: how to reach the support, the code of this device, the last failure and what the person allows the support to see. */
final class HelpPage implements SettingsUi.Part {
    private final FriendsActivity activity;
    private final TextView code,codeNote,failure,online,technical;private final Button copy;private final ImageButton renew;private final View failureArrow;private final Knob onlineKnob,technicalKnob;
    private String support;private JsonObject failed;private boolean renewing;
    HelpPage(FriendsActivity activity,SettingsPage page){
        this.activity=activity;
        LinearLayout write=Rows.pad(Rows.frame(page.column),12,12);Rows.button(write,R.string.help_write,TerminalUi.AMBER,true,()->SettingsUi.support(activity)).setTag("help_write");SettingsUi.where(Rows.line(write,12,TerminalUi.MUTED,8));

        LinearLayout own=Rows.pad(Rows.frame(page.column),12,14);Rows.title(own,R.string.help_code);own.setClipToPadding(false);
        LinearLayout line=new LinearLayout(activity);line.setGravity(Gravity.CENTER_VERTICAL);LinearLayout.LayoutParams place=new LinearLayout.LayoutParams(-1,-2);place.rightMargin=-dp(10);own.addView(line,place);
        code=Rows.hero(activity,22);code.setTag("help_code");code.setMaxLines(1);code.setLetterSpacing(.02f);code.setFontFeatureSettings("tnum");line.addView(code,new LinearLayout.LayoutParams(0,-2,1));
        renew=new ImageButton(activity);renew.setTag("help_renew");renew.setImageResource(R.drawable.ic_renew);renew.setColorFilter(TerminalUi.AMBER);renew.setBackground(TerminalUi.ripple(null));renew.setContentDescription(activity.getString(R.string.help_code_renew));renew.setOnClickListener(view->renew());
        place=new LinearLayout.LayoutParams(dp(48),dp(48));place.leftMargin=dp(8);line.addView(renew,place);
        codeNote=Rows.line(own,12,TerminalUi.MUTED,2);codeNote.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        copy=Rows.copy(own,R.string.help_copy,false,"Tact VPN Support ID",()->support);copy.setTag("help_copy");((LinearLayout.LayoutParams)copy.getLayoutParams()).topMargin=dp(12);

        LinearLayout records=Rows.frame(page.column);failure=Rows.way(records,R.string.fail_title,()->{if(failed!=null)activity.openFailure(failed);});LinearLayout row=Rows.rowOf(failure);row.setTag("help_failure");failureArrow=row.getChildAt(row.getChildCount()-1);
        TextView send=Rows.way(records,R.string.diagnostics_send,()->activity.open(Diagnostics.window(activity)));send.setText(R.string.help_send_note);Rows.rowOf(send).setTag("help_send");

        LinearLayout data=Rows.frame(page.column),lead=Rows.pad(data,12,11);Rows.title(lead,R.string.help_data);Rows.line(lead,12,TerminalUi.MUTED,8).setText(R.string.help_data_note);
        onlineKnob=new Knob(activity,false);online=Rows.flip(data,R.string.online_title,onlineKnob,this::flipOnline);Rows.rowOf(online).setTag("help_online");
        technicalKnob=new Knob(activity,false);technical=Rows.flip(data,R.string.tech_title,technicalKnob,this::flipTechnical);Rows.rowOf(technical).setTag("help_technical");
        code(null);
    }
    private int dp(float value){return TerminalUi.dp(activity,value);}

    /* ---------- the code of this device ---------- */

    private void code(String value){
        support=SupportId.valid(value)?value:null;code.setText(support==null?activity.getString(R.string.help_code_none):support);code.setTextColor(support==null?TerminalUi.MUTED:TerminalUi.TEXT);
        codeNote.setText(renewing?R.string.help_code_renewing:support==null?R.string.help_code_none_note:R.string.help_code_note);copy.setEnabled(support!=null);renew.setEnabled(!renewing);renew.setAlpha(renewing?.45f:1);
    }
    private void renew(){
        if(renewing)return;
        renewing=true;code(support);
        DeviceSupport.refresh(activity,true,value->activity.runOnUiThread(()->{renewing=false;if(!activity.isDestroyed())code(value);}));
    }

    /* ---------- what the person allows the support to see ---------- */

    private void flipOnline(){
        if(SupportAutomation.consented(activity)){SupportAutomation.withdraw(activity);live();return;}
        consent(R.string.online_title,R.string.online_lead,()->SupportAutomation.allow(activity),R.string.online_text);
    }
    private void flipTechnical(){
        if(TechnicalMetadataUpload.allowed(activity)){TechnicalMetadataUpload.consent(activity,false);live();return;}
        consent(R.string.tech_title,R.string.tech_lead,()->TechnicalMetadataUpload.consent(activity,true),R.string.tech_text,R.string.tech_text_more);
    }
    private void consent(int title,int lead,Runnable allow,int... texts){activity.open(consent(activity,title,lead,()->{allow.run();live();},texts));}
    /** What exactly the person agrees to. Only the button turns it on: closing the window in any other way does not. */
    static Sheet consent(FriendsActivity activity,int title,int lead,Runnable allow,int... texts){
        Sheet sheet=new Sheet(activity,activity.getString(title),activity.getString(lead));for(int text:texts)sheet.say(activity.getString(text));
        sheet.button(R.string.allow,true,allow);sheet.button(R.string.not_now,false,()->{});return sheet;
    }
    /** What became of the last report, in one sentence. */
    private static int report(String state){
        switch(state){
            case "SENDING":return R.string.report_sending;
            case "STORED":return R.string.report_stored;
            case "RATE_LIMITED":return R.string.report_later;
            case "AUTH_REJECTED":return R.string.report_rejected;
            case "TIMEOUT":return R.string.report_timeout;
            case "UNAVAILABLE":return R.string.report_unavailable;
            default:return R.string.report_waiting;
        }
    }
    private String words(int... parts){StringBuilder words=new StringBuilder();for(int part:parts){if(words.length()>0)words.append(' ');words.append(activity.getString(part));}return words.toString();}

    @Override public void live(){
        boolean on=SupportAutomation.consented(activity);onlineKnob.set(on);
        Rows.set(online,on?activity.getString(R.string.online_until,Moments.day(activity,SupportAutomation.until(activity)/1000))+" "+words(report(SupportAutomation.state()),R.string.online_path):activity.getString(R.string.online_note));
        boolean allowed=TechnicalMetadataUpload.allowed(activity);technicalKnob.set(allowed);
        Rows.set(technical,TechnicalMetadataUpload.unsaved(activity)?words(R.string.tech_fault):allowed?words(R.string.tech_on,report(TechnicalMetadataUpload.state(activity))):words(TechnicalMetadataUpload.revoking(activity)?R.string.tech_revoking:R.string.tech_note),TechnicalMetadataUpload.unsaved(activity)?TerminalUi.CORAL:TerminalUi.MUTED);
    }
    @Override public void stored(){
        Context app=activity.getApplicationContext();
        activity.worker().execute(()->{
            String value=DeviceSupport.cached(app);JsonObject last=Diagnostics.lastFailure(app);
            activity.runOnUiThread(()->{if(activity.isDestroyed())return;code(value);failure(last);});
        });
        DeviceSupport.refresh(activity,false,value->activity.runOnUiThread(()->{if(!activity.isDestroyed())code(value);}));
    }
    private void failure(JsonObject last){
        failed=last;View row=Rows.rowOf(failure);row.setClickable(last!=null);row.setFocusable(last!=null);failureArrow.setVisibility(last==null?View.GONE:View.VISIBLE);
        if(last==null)Rows.set(failure,activity.getString(R.string.help_failures_none),TerminalUi.MUTED);
        else Rows.set(failure,Moments.when(activity,last.get("started_at_ms").getAsLong())+". "+activity.getString(AttemptView.brief(AttemptView.message(AttemptView.cause(last)))),TerminalUi.CORAL);
    }
}
