package com.familyconnect.app;

import android.content.Context;
import android.content.Intent;
import android.view.View;
import android.view.ViewTreeObserver;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;
import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import java.time.ZoneId;

/** The page «Подписка»: until when the access lasts and what to do when it has ended. It shows the last answer of the service that was confirmed and asks for a new one. */
final class SubscriptionUi {
    private static volatile View foreground;
    /** While the page is before the eyes of the person, a notification about the same is not needed. */
    static boolean visible(){return foreground!=null;}
    static SubscriptionPresentation.Text text(Context context){
        Context localized=AppLanguage.wrap(context);
        return (name,arguments)->localized.getString(localized.getResources().getIdentifier(name,"string",localized.getPackageName()),arguments);
    }
    static Intent intent(Context context){
        return new Intent(context,FriendsActivity.class).setAction("subscription-access")
            .putExtra("subscription_access",true).addFlags(Intent.FLAG_ACTIVITY_CLEAR_TOP|Intent.FLAG_ACTIVITY_SINGLE_TOP);
    }
    static void show(FriendsActivity activity){activity.settings().show(SettingsUi.Section.SUBSCRIPTION);}

    /** The saved answer in a few words, for the row on the first page of the settings. */
    static void brief(TextView value,JsonObject saved){
        Context context=value.getContext();SubscriptionState state=SubscriptionState.of(saved,ZoneId.systemDefault(),System.currentTimeMillis()/1000);String day=state.until>0?Moments.day(context,state.until):"";
        switch(state.kind){
            case ACTIVE:Rows.set(value,context.getString(R.string.sub_value_active,day),TerminalUi.MINT);break;
            case TRIAL:Rows.set(value,context.getString(R.string.sub_value_trial,day),TerminalUi.MINT);break;
            case GRACE:Rows.set(value,context.getString(R.string.sub_value_grace,state.slow?context.getString(R.string.sub_until,day):more(context,state.days)),TerminalUi.AMBER);break;
            case ELAPSED:Rows.set(value,context.getString(R.string.sub_value_elapsed,day),TerminalUi.AMBER);break;
            case EXPIRED:Rows.set(value,context.getString(R.string.sub_value_ended,day),TerminalUi.CORAL);break;
            case REVOKED:Rows.set(value,context.getString(R.string.subscription_state_revoked),TerminalUi.CORAL);break;
            case OUTSIDE:Rows.set(value,context.getString(R.string.sub_value_outside),TerminalUi.MUTED);break;
            default:Rows.set(value,context.getString(R.string.sub_value_unknown),TerminalUi.MUTED);
        }
    }
    private static String more(Context context,int days){return days<1?context.getString(R.string.sub_last_day):context.getResources().getQuantityString(R.plurals.sub_more,days,days);}

    private final FriendsActivity activity;private final SettingsPage page;
    private final LinearLayout card;private final TextView tag,until,note,outcome,event;private final LoadTicks scale;private final Button write,check;
    private JsonObject shown=new JsonObject();private SubscriptionRefreshGate.Request pending;private boolean open=true;

    /** Fills an empty page of the settings. */
    static void fill(FriendsActivity activity,SettingsPage page){new SubscriptionUi(activity,page).begin();}
    private SubscriptionUi(FriendsActivity activity,SettingsPage page){
        this.activity=activity;this.page=page;
        card=Rows.frame(page.column);LinearLayout inside=Rows.pad(card,14,14);
        tag=Rows.line(inside,13,TerminalUi.MUTED,0);tag.setTag("subscription_state");until=Rows.hero(activity,25);inside.addView(until,place(4));
        scale=new LoadTicks(activity,60);scale.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);LinearLayout.LayoutParams line=place(11);line.height=TerminalUi.dp(activity,9);inside.addView(scale,line);
        note=Rows.line(inside,13,TerminalUi.MUTED,10);
        write=Rows.button(inside,R.string.help_write,TerminalUi.AMBER,true,()->SettingsUi.support(activity));write.setLayoutParams(place(14));
        check=Rows.button(inside,R.string.sub_check,TerminalUi.TEXT,false,this::refresh);check.setTag("subscription_check");check.setLayoutParams(place(14));
        outcome=Rows.line(inside,12,TerminalUi.TEXT,10);outcome.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        LinearLayout ended=Rows.frame(page.column),words=Rows.pad(ended,12,12);Rows.title(words,R.string.sub_ended_title);Rows.line(words,13,TerminalUi.TEXT,6).setText(R.string.sub_ended_how);
        SettingsUi.where(Rows.way(ended,R.string.help_write,()->SettingsUi.support(activity)));
        event=Rows.way(ended,R.string.sub_event,this::record);Rows.rowOf(event).setTag("subscription_record");
        render(shown);
    }
    private LinearLayout.LayoutParams place(float above){LinearLayout.LayoutParams place=new LinearLayout.LayoutParams(-1,-2);place.topMargin=TerminalUi.dp(activity,above);return place;}

    private void begin(){
        ViewTreeObserver.OnWindowFocusChangeListener focus=focused->{
            if(focused){foreground=page;read(shown);}
            else if(foreground==page)foreground=null;
        };
        page.addOnAttachStateChangeListener(new View.OnAttachStateChangeListener(){
            @Override public void onViewAttachedToWindow(View view){
                activity.getWindow().getDecorView().getViewTreeObserver().addOnWindowFocusChangeListener(focus);
                if(activity.getWindow().getDecorView().hasWindowFocus())focus.onWindowFocusChanged(true);
            }
            @Override public void onViewDetachedFromWindow(View view){
                open=false;if(foreground==page)foreground=null;
                activity.getWindow().getDecorView().getViewTreeObserver().removeOnWindowFocusChangeListener(focus);
                SubscriptionRefreshGate.Request request=pending;pending=null;if(request!=null)request.cancel();
                ChatRuntime.deliverSavedNotifications(activity);
            }
        });
        check.setEnabled(false);
        ChatRuntime.WORKER.execute(()->{
            JsonObject cached=new JsonObject();
            try{cached=ChatRuntime.subscription(activity,ChatRuntime.open(activity,false));}catch(Exception unavailable){}
            JsonObject saved=cached;
            activity.runOnUiThread(()->{if(gone())return;check.setEnabled(true);render(saved);refresh();});
        });
    }
    private boolean gone(){return !open||activity.isFinishing()||activity.isDestroyed();}
    private void refresh(){
        if(gone())return;
        SubscriptionRefreshGate.Request request=ChatRuntime.SUBSCRIPTION_REFRESH.begin();
        JsonObject loading=shown.deepCopy();
        if(request==null){loading.addProperty("refresh_status","busy");render(loading);return;}
        pending=request;check.setEnabled(false);
        loading.addProperty("refresh_status","refreshing");render(loading);
        ChatRuntime.refreshSubscription(activity,request,result->activity.runOnUiThread(()->{
            if(pending!=request||gone())return;
            pending=null;check.setEnabled(true);render(result);
        }));
    }
    private boolean connected(){try{return new ChatNetworkAndroid(activity).available();}catch(SecurityException unavailable){return false;}}
    private void render(JsonObject saved){
        shown=saved;SubscriptionState state=SubscriptionState.of(saved,ZoneId.systemDefault(),System.currentTimeMillis()/1000);
        String day=state.until>0?Moments.day(activity,state.until):"",words;int name,ink;Sign.Shape sign;
        switch(state.kind){
            case ACTIVE:case TRIAL:
                name=state.kind==SubscriptionState.Kind.TRIAL?R.string.subscription_state_trial:R.string.subscription_state_active;sign=Sign.Shape.LAMP;ink=TerminalUi.MINT;day=activity.getString(R.string.sub_until,day);
                words=state.days<1?activity.getString(R.string.sub_last_day_note):activity.getResources().getQuantityString(R.plurals.sub_left,state.days,state.days);break;
            case GRACE:name=R.string.subscription_state_grace;sign=Sign.Shape.DIAMOND;ink=TerminalUi.AMBER;words=activity.getString(R.string.sub_grace_note,Moments.day(activity,state.paid),day);day=state.slow?activity.getString(R.string.sub_until,day):more(activity,state.days);break;
            case ELAPSED:name=R.string.sub_tag_elapsed;sign=Sign.Shape.DIAMOND;ink=TerminalUi.AMBER;words=activity.getString(R.string.subscription_period_elapsed);break;
            case EXPIRED:name=R.string.sub_tag_ended;sign=Sign.Shape.CROSS;ink=TerminalUi.CORAL;words=activity.getString(R.string.sub_ended_note);break;
            case REVOKED:name=R.string.subscription_state_revoked;sign=Sign.Shape.CROSS;ink=TerminalUi.CORAL;words=activity.getString(R.string.subscription_event_revoke);break;
            case OUTSIDE:name=R.string.sub_value_outside;sign=Sign.Shape.SQUARE;ink=TerminalUi.MUTED;words=activity.getString(R.string.subscription_not_cohort);break;
            default:name=R.string.sub_value_unknown;sign=Sign.Shape.SQUARE;ink=TerminalUi.MUTED;words=activity.getString(R.string.subscription_unknown);
        }
        // Days cannot be counted while the clock of the phone stands before the time of the answer.
        if(state.slow)words=activity.getString(R.string.subscription_clock);
        if(state.confirmed>0)words+="\n"+Moments.checked(activity,state.confirmed*1000);
        tag.setText(name);Sign.before(tag,sign,ink);until.setText(day);until.setVisibility(day.isEmpty()?View.GONE:View.VISIBLE);note.setText(words);
        scale.setVisibility(state.left<0?View.GONE:View.VISIBLE);scale.ink(ink);scale.setProgress((int)Math.round(state.left*1000));
        card.setBackground(TerminalUi.frame(activity,TerminalUi.SURFACE,ink==TerminalUi.AMBER||ink==TerminalUi.CORAL?TerminalUi.AMBER:TerminalUi.FRAME));write.setVisibility(state.asks()?View.VISIBLE:View.GONE);
        // «Проверено сегодня в 22:10» says enough about a check that has succeeded.
        boolean fresh=!saved.has("refresh_status")||saved.get("refresh_status").getAsString().equals("current");
        outcome.setVisibility(fresh?View.GONE:View.VISIBLE);if(!fresh)outcome.setText(SubscriptionPresentation.availability(saved,true,text(activity)));
        event.setText(lastEvent(saved));read(saved);
    }
    private String lastEvent(JsonObject saved){
        if(!saved.has("notice")||saved.get("notice").isJsonNull())return activity.getString(R.string.sub_event_none);
        JsonObject notice=saved.getAsJsonObject("notice");int words;
        switch(notice.get("subscription_event").getAsString()){
            case "activated":words=R.string.sub_event_activated;break;
            case "renewed":words=R.string.sub_event_renewed;break;
            case "confirmed":words=R.string.sub_event_confirmed;break;
            case "grace":words=R.string.sub_event_grace;break;
            case "expire":words=R.string.sub_event_expire;break;
            case "revoke":words=R.string.sub_event_revoke;break;
            default:return activity.getString(R.string.sub_event_none);
        }
        return activity.getString(R.string.sub_event_value,Moments.day(activity,notice.get("created").getAsLong()),activity.getString(words));
    }
    /** The person has the news before the eyes, so it counts as read. */
    private void read(JsonObject saved){
        if(gone()||!page.isAttachedToWindow())return;
        if(activity.getWindow().getDecorView().hasWindowFocus()&&saved.has("notice")&&!saved.get("notice").isJsonNull()){
            JsonArray ids=new JsonArray();ids.add(saved.getAsJsonObject("notice").get("id"));
            ChatNotifications.cancel(activity,"subscription");
            ChatRuntime.WORKER.execute(()->{try{ChatRuntime.mark(ChatRuntime.open(activity,false),"mark_events",ids,"read");}catch(Exception unavailable){}});
        }
    }
    /** Everything the service has said, to the second and with the time zone. */
    private void record(){
        Sheet sheet=new Sheet(activity,activity.getString(R.string.sub_record),"");String words;
        try{words=SubscriptionPresentation.summary(shown,connected(),activity.getResources().getConfiguration().getLocales().get(0),ZoneId.systemDefault(),System.currentTimeMillis()/1000,text(activity));}
        catch(Exception invalid){words=activity.getString(R.string.subscription_unknown);}
        sheet.say(words);activity.open(sheet);
    }
}
