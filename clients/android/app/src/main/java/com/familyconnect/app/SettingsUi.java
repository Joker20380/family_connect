package com.familyconnect.app;

import android.content.ActivityNotFoundException;
import android.content.Context;
import android.content.Intent;
import android.content.res.Configuration;
import android.net.Uri;
import android.view.Gravity;
import android.view.View;
import android.view.accessibility.AccessibilityNodeInfo;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;
import android.widget.Toast;
import com.google.gson.JsonObject;
import java.util.EnumMap;

/** The settings by sections. The first page tells what is set now and leads on; every section is a page of its own with an arrow back. */
final class SettingsUi {
    enum Section {
        ALL(R.string.dashboard_settings_short,0),SUBSCRIPTION(R.string.set_subscription,R.drawable.ic_set_subscription),CONNECTION(R.string.set_connection,R.drawable.ic_set_connection),MESSAGES(R.string.set_messages,R.drawable.ic_set_messages),
        LOOK(R.string.set_look,R.drawable.ic_set_look),HELP(R.string.set_help,R.drawable.ic_set_help),ABOUT(R.string.set_about,R.drawable.ic_set_about),EXPERT(R.string.set_expert,0);
        final int title,icon;
        Section(int title,int icon){this.title=title;this.icon=icon;}
    }
    /** What a page does while it is open. live: twice a second, for what changes by itself. stored: when the page opens and when the person comes back to the app. */
    interface Part {
        default void live(){}
        default void stored(){}
    }
    private final FriendsActivity activity;private Section section=Section.ALL;private Part part;
    SettingsUi(FriendsActivity activity){this.activity=activity;}
    Section section(){return section;}

    void show(Section next){
        if(next==Section.CONNECTION){activity.startActivity(new Intent(activity,AppVpnActivity.class));return;}
        Section before=part==null?Section.ALL:section;section=next;
        SettingsPage page=new SettingsPage(activity,next.title,next==Section.ALL?null:this::back);
        switch(next){
            case SUBSCRIPTION:SubscriptionUi.fill(activity,page);part=new Part(){};break;
            case MESSAGES:part=messages(page);break;
            case LOOK:part=look(page);break;
            case HELP:part=new HelpPage(activity,page);break;
            case ABOUT:part=about(page);break;
            case EXPERT:part=new ExpertPage(activity,page);break;
            default:part=new First(page);
        }
        TerminalUi.show(activity,page);TerminalUi.tabs(page,activity,3);part.stored();part.live();
        // After the way back the person goes on from the row that led away.
        View row=part instanceof First&&before!=Section.ALL?((First)part).row(before):null;
        if(row!=null)row.post(()->{row.requestRectangleOnScreen(new android.graphics.Rect(0,0,row.getWidth(),row.getHeight()),true);row.performAccessibilityAction(AccessibilityNodeInfo.ACTION_ACCESSIBILITY_FOCUS,null);});
    }
    /** One step up. Nothing is above the first page. */
    boolean back(){
        if(part==null||section==Section.ALL)return false;
        show(section==Section.EXPERT?Section.ABOUT:Section.ALL);return true;
    }
    /** Another screen has taken the place of the settings. */
    void leave(){part=null;section=Section.ALL;}
    void render(){if(part!=null)part.live();}
    void resume(){if(part!=null)part.stored();}

    /** The person writes to the support in Telegram; the app itself sends nothing. */
    static void support(Context context){
        try{context.startActivity(new Intent(Intent.ACTION_VIEW,Uri.parse("https://t.me/connectfamily_bot")));}
        catch(ActivityNotFoundException missing){Toast.makeText(context,R.string.help_write_failed,Toast.LENGTH_LONG).show();}
    }
    /** Says where that leads. The lines get the same length, so that the address of the bot is not torn apart. */
    static void where(TextView note){note.setBreakStrategy(android.graphics.text.LineBreaker.BREAK_STRATEGY_BALANCED);note.setText(R.string.help_write_note);}

    private final class First implements Part {
        private final EnumMap<Section,TextView> values=new EnumMap<>(Section.class);private final boolean access=activity.access();
        First(SettingsPage page){
            LinearLayout gift=Rows.frame(page.column,TerminalUi.SURFACE,TerminalUi.AMBER);
            TextView note=Rows.way(gift,access?R.string.set_invite:R.string.friends_activate,()->{if(access)activity.startActivity(new Intent(activity,ReferralActivity.class));else activity.activate();});
            note.setText(access?R.string.set_invite_note:R.string.set_access_note);Rows.nameOf(note).setTextColor(TerminalUi.AMBER);
            LinearLayout first=Rows.rowOf(note);first.setTag("settings_invite");first.setMinimumHeight(TerminalUi.dp(activity,64));Rows.lead(first,R.drawable.ic_qr,TerminalUi.AMBER,40,14);
            LinearLayout list=Rows.frame(page.column),pair=null;Configuration window=activity.getResources().getConfiguration();boolean aside=TerminalUi.aside(activity),two=aside&&!TerminalUi.large(activity)&&window.screenWidthDp>=600;
            for(Section way:Section.values()){
                if(way.icon==0)continue;
                // On a phone on its side the rows stand in two columns, so that all of them are seen at once.
                if(two&&(pair==null||pair.getChildCount()==2)){pair=new LinearLayout(activity);list.addView(pair,new LinearLayout.LayoutParams(-1,-2));}
                TextView value=Rows.way(two?pair:list,way.title,()->show(way));LinearLayout row=Rows.rowOf(value);if(two)row.setLayoutParams(new LinearLayout.LayoutParams(0,-1,1));
                row.setTag("settings_"+way.name().toLowerCase(java.util.Locale.ROOT));row.setMinimumHeight(TerminalUi.dp(activity,aside||window.screenHeightDp<700?56:62));Rows.lead(row,way.icon,TerminalUi.MINT,22,13);values.put(way,value);
            }
        }
        /** The row that leads to a section. */
        View row(Section to){TextView value=values.get(to==Section.EXPERT?Section.ABOUT:to);return value==null?null:Rows.rowOf(value);}
        private void set(Section of,CharSequence words,int ink){Rows.set(values.get(of),words,ink);}
        private void code(String value){
            activity.runOnUiThread(()->{if(!activity.isDestroyed())set(Section.HELP,SupportId.valid(value)?activity.getString(R.string.set_code,value):activity.getString(R.string.set_code_none),TerminalUi.MUTED);});
        }
        @Override public void stored(){
            if(access!=activity.access()){show(Section.ALL);return;}
            Context app=activity.getApplicationContext();
            if(!access)set(Section.SUBSCRIPTION,activity.getString(R.string.home_closed),TerminalUi.AMBER);
            else ChatRuntime.WORKER.execute(()->{
                JsonObject saved=new JsonObject();
                try{if(ChatLocalAndroid.hasState(app))saved=ChatRuntime.subscription(app,ChatRuntime.open(app,false));}catch(Exception|LinkageError unavailable){}
                JsonObject answer=saved;activity.runOnUiThread(()->{if(!activity.isDestroyed())SubscriptionUi.brief(values.get(Section.SUBSCRIPTION),answer);});
            });
            try{
                AppVpnPolicy policy=new AppVpnStore(activity).read();policy.requireConnectable();
                set(Section.CONNECTION,activity.getString(R.string.set_apps,activity.getResources().getStringArray(R.array.set_apps_modes)[policy.mode.ordinal()]),TerminalUi.MUTED);
            }catch(IllegalArgumentException invalid){set(Section.CONNECTION,activity.getString(R.string.brief_apps_invalid),TerminalUi.CORAL);}
            set(Section.MESSAGES,activity.getString(R.string.set_voice,activity.getResources().getStringArray(R.array.set_voice_modes)[RadioSettings.place(RadioSettings.mode(activity))]),TerminalUi.MUTED);
            set(Section.LOOK,activity.getString(R.string.set_look_value,activity.getString(activity.simple()?R.string.look_simple:R.string.look_full),activity.getString(R.string.set_look_language),activity.getString(activity.motion()?R.string.set_look_moves:R.string.set_look_still)),TerminalUi.MUTED);
            activity.worker().execute(()->code(DeviceSupport.cached(app)));DeviceSupport.refresh(activity,false,this::code);
        }
        @Override public void live(){
            String found=activity.update().found();
            set(Section.ABOUT,found==null?activity.getString(R.string.product_version,AppUpdateUi.brief(TerminalUi.version(activity))):activity.getString(R.string.about_new,found),found==null?TerminalUi.MUTED:TerminalUi.AMBER);
        }
    }

    private Part messages(SettingsPage page){
        RadioSettings.attach(page.column);
        LinearLayout delivery=Rows.frame(page.column);Rows.heading(delivery,R.string.delivery_title);TextView path=Rows.fact(delivery,R.string.delivery_path);
        Rows.way(delivery,R.string.delivery_more,()->activity.navigate(1)).setText(R.string.delivery_more_note);
        return new Part(){
            @Override public void live(){
                String way=RoutePage.path(activity);
                Rows.set(path,way.isEmpty()?activity.getString(R.string.delivery_path_none):activity.getString(R.string.delivery_path_note,way.substring(0,1).toUpperCase(Moments.locale(activity))+way.substring(1)));
            }
        };
    }

    private Part look(SettingsPage page){
        LinearLayout views=Rows.frame(page.column);views.setTag("app_view");Rows.heading(views,R.string.look_view);
        Rows.Choice[] view=new Rows.Choice[1];view[0]=new Rows.Choice(views,index->{view[0].choose(index);activity.view(index==0);});
        view[0].add(activity.getString(R.string.look_simple),activity.getString(R.string.look_simple_note));view[0].add(activity.getString(R.string.look_full),activity.getString(R.string.look_full_note));view[0].choose(activity.simple()?0:1);

        LinearLayout languages=Rows.frame(page.column);languages.setTag("app_language");Rows.heading(languages,R.string.language);
        String selectedLanguage=AppLanguage.selected(activity);String[] codes={"system","ru","en"};
        Rows.Choice language=new Rows.Choice(languages,index->{
            // A page that is already gone must not undo a newer choice.
            if(activity.isFinishing()||activity.isDestroyed()||!selectedLanguage.equals(AppLanguage.selected(activity))||codes[index].equals(AppLanguage.selected(activity)))return;
            AppLanguage.select(activity,codes[index]);activity.recreate();
        });
        language.add(activity.getString(R.string.look_language_phone),null);language.add("Русский",null);language.add("English",null);language.choose(java.util.Arrays.asList(codes).indexOf(selectedLanguage));

        LinearLayout motion=Rows.frame(page.column);Rows.heading(motion,R.string.look_motion);Knob knob=new Knob(activity,false);knob.set(activity.motion());
        TextView note=Rows.flip(motion,R.string.look_motion_name,knob,()->{activity.motion(!knob.on());knob.set(activity.motion());});note.setText(R.string.look_motion_note);Rows.rowOf(note).setTag("app_motion");
        return new Part(){};
    }

    private Part about(SettingsPage page){
        LinearLayout brand=new LinearLayout(activity);brand.setGravity(Gravity.CENTER_VERTICAL);int side=TerminalUi.dp(activity,14),air=TerminalUi.dp(activity,16),mark=TerminalUi.dp(activity,66);brand.setPadding(side,air,side,air);Rows.frame(page.column).addView(brand);
        ImageView logo=new ImageView(activity);logo.setImageResource(R.drawable.ic_brand);logo.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);LinearLayout.LayoutParams place=new LinearLayout.LayoutParams(mark,mark);place.rightMargin=air;brand.addView(logo,place);
        LinearLayout words=Rows.words(brand);TextView name=Rows.hero(activity,25);name.setTypeface(TerminalUi.solid(activity));name.setText("Tact VPN");words.addView(name);Rows.note(words,activity.getString(R.string.tagline),TerminalUi.MUTED);
        Rows.fact(Rows.frame(page.column),R.string.about_version).setText(AppUpdateUi.name(activity,TerminalUi.version(activity),AppUpdateUi.build(activity)));
        activity.update().attach(page.column);
        // When there is room to spare, the way to the technical things stands at the bottom, away from the rest.
        page.column.addView(new View(activity),new LinearLayout.LayoutParams(-1,0,1));
        TextView note=Rows.way(Rows.frame(page.column),R.string.set_expert,()->show(Section.EXPERT));note.setText(R.string.about_expert_note);Rows.rowOf(note).setTag("settings_expert");
        return new Part(){@Override public void stored(){activity.update().render();}};
    }
}
