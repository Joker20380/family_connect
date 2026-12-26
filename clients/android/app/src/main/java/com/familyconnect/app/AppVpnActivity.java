package com.familyconnect.app;

import android.content.res.ColorStateList;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.ColorFilter;
import android.graphics.Paint;
import android.graphics.PixelFormat;
import android.graphics.Rect;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.StateListDrawable;
import android.os.Bundle;
import android.text.Editable;
import android.text.TextWatcher;
import android.util.LruCache;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowManager;
import android.view.inputmethod.EditorInfo;
import android.widget.*;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** The page «Подключение»: which applications use the VPN. What is chosen here is a draft until the person saves it. */
public final class AppVpnActivity extends LocalizedActivity {
    private final ExecutorService loader=Executors.newSingleThreadExecutor();
    private final List<AppVpnCatalog.Entry> entries=new ArrayList<>(),visible=new ArrayList<>();
    private final Set<String> included=new HashSet<>(),excluded=new HashSet<>();
    private AppVpnPolicy.Mode mode=AppVpnPolicy.Mode.ALL;
    private AppVpnStore store;
    private Rows.Choice modes;
    private TextView summary,nothing;
    private EditText search;
    /** selected: only the chosen applications. system: also the parts of Android that have no icon of their own. */
    private CheckBox selected,system;
    private LinearLayout finder,bottom;private Side finderSide;
    private Apps apps;
    private boolean loaded;

    @Override public void onCreate(Bundle state){
        super.onCreate(state);getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);setTitle(R.string.set_connection);
        store=new AppVpnStore(this);
        boolean invalid=false;
        try{
            AppVpnPolicy saved=state==null?store.read():AppVpnStore.decode(state.getString("draft"));
            mode=saved.mode;included.addAll(saved.included);excluded.addAll(saved.excluded);
        }catch(IllegalArgumentException damaged){invalid=true;}
        LinearLayout page=new LinearLayout(this);page.setOrientation(LinearLayout.VERTICAL);SettingsPage.top(page,R.string.set_connection,this::finish).findViewWithTag("settings_back").setTag("app_vpn_back");
        LinearLayout header=new LinearLayout(this);header.setOrientation(LinearLayout.VERTICAL);
        header(header,invalid);finder(header);
        ListView list=new ListView(this);list.setTag("app_vpn_list");list.setVerticalScrollBarEnabled(false);list.setDivider(null);list.setSelector(new android.graphics.drawable.ColorDrawable(Color.TRANSPARENT));list.setCacheColorHint(Color.TRANSPARENT);
        list.addHeaderView(header,null,false);apps=new Apps();list.setAdapter(apps);page.addView(list,new LinearLayout.LayoutParams(-1,0,1));
        bottom=new LinearLayout(this);bottom.setOrientation(LinearLayout.VERTICAL);bottom.setPadding(0,dp(8),0,dp(8));Rows.button(bottom,R.string.apps_save,TerminalUi.MINT,true,this::save).setTag("app_vpn_save");bottom.setVisibility(View.GONE);page.addView(bottom,new LinearLayout.LayoutParams(-1,-2));
        if(state!=null){search.setText(state.getString("search",""));selected.setChecked(state.getBoolean("selected"));system.setChecked(state.getBoolean("system"));}
        choose(mode);TerminalUi.show(this,page);
        // The managed technical launcher has no Friends activity in its manifest.
        if(getPackageName().endsWith(".friends"))TerminalUi.tabs(page,this,3);
        Set<String> retained=new HashSet<>(included);retained.addAll(excluded);
        loader.execute(()->{
            List<AppVpnCatalog.Entry> found=AppVpnCatalog.read(getPackageManager(),retained);
            runOnUiThread(()->{
                if(isFinishing()||isDestroyed())return;
                entries.addAll(found);
                loaded=true;filter();updateSummary();
            });
        });
    }
    private int dp(float value){return TerminalUi.dp(this,value);}

    /** What is chosen now, what comes of it and where Android sets its own limits. */
    private void header(LinearLayout header,boolean invalid){
        LinearLayout which=Rows.frame(header);which.setTag("app_vpn_modes");Rows.heading(which,R.string.apps_title);String[] names=getResources().getStringArray(R.array.apps_modes),notes=getResources().getStringArray(R.array.apps_modes_notes);
        modes=new Rows.Choice(which,index->choose(AppVpnPolicy.Mode.values()[index]));for(int index=0;index<names.length;index++)modes.add(names[index],notes[index]).setTag("app_vpn_mode_"+index);
        LinearLayout end=Rows.pad(Rows.frame(header),11,0);summary=Rows.line(end,12,TerminalUi.MUTED,0);summary.setTag("app_vpn_summary");summary.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);tell(getString(invalid?R.string.app_vpn_invalid:R.string.app_vpn_loading),invalid?TerminalUi.CORAL:TerminalUi.MUTED);
        TextView limits=TerminalUi.text(this,13,TerminalUi.MINT);limits.setTag("app_vpn_limits");limits.setText(R.string.app_vpn_details);limits.setPaintFlags(limits.getPaintFlags()|Paint.UNDERLINE_TEXT_FLAG);limits.setGravity(Gravity.CENTER_VERTICAL);limits.setMinHeight(dp(48));
        limits.setOnClickListener(view->{Sheet sheet=new Sheet(this,getString(R.string.apps_limits),getString(R.string.apps_limits_lead));for(int words:new int[]{R.string.app_vpn_warning,R.string.apps_limits_profile,R.string.apps_limits_lock})sheet.say(getString(words));sheet.show();});
        end.addView(limits,new LinearLayout.LayoutParams(-2,-2));
    }
    /** The top of the frame with the applications: the search and two filters. */
    private void finder(LinearLayout header){
        finder=new LinearLayout(this);finder.setOrientation(LinearLayout.VERTICAL);finder.setPadding(dp(12),dp(12),dp(12),dp(12));finderSide=new Side(true);finder.setBackground(finderSide);header.addView(finder,new LinearLayout.LayoutParams(-1,-2));
        search=new EditText(this);search.setTag("app_vpn_search");search.setSingleLine();search.setHint(R.string.apps_find);TerminalUi.textStyle(search,14,TerminalUi.TEXT);search.setHintTextColor(TerminalUi.MUTED);search.setImeOptions(EditorInfo.IME_ACTION_SEARCH);search.setBackground(TerminalUi.frame(this,TerminalUi.BACKGROUND,TerminalUi.FRAME));
        Drawable glass=getDrawable(R.drawable.ic_search);glass.setTint(TerminalUi.MINT);search.setCompoundDrawablesRelativeWithIntrinsicBounds(glass,null,null,null);search.setCompoundDrawablePadding(dp(11));search.setPadding(dp(13),dp(8),dp(13),dp(8));search.setMinimumHeight(dp(48));finder.addView(search,new LinearLayout.LayoutParams(-1,-2));
        LinearLayout chips=new LinearLayout(this);boolean large=TerminalUi.large(this);chips.setOrientation(large?LinearLayout.VERTICAL:LinearLayout.HORIZONTAL);LinearLayout.LayoutParams place=new LinearLayout.LayoutParams(-1,-2);place.topMargin=dp(10);finder.addView(chips,place);
        selected=chip("app_vpn_selected",R.string.apps_only_via);system=chip("app_vpn_categories",R.string.apps_system);chips.addView(selected,new LinearLayout.LayoutParams(-2,-2));place=new LinearLayout.LayoutParams(-2,-2);if(large)place.topMargin=dp(8);else place.leftMargin=dp(8);chips.addView(system,place);
        nothing=Rows.line(finder,13,TerminalUi.MUTED,14);nothing.setText(R.string.apps_nothing);nothing.setTag("app_vpn_nothing");nothing.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);nothing.setVisibility(View.GONE);
        search.addTextChangedListener(new TextWatcher(){
            public void beforeTextChanged(CharSequence text,int start,int count,int after){}
            public void onTextChanged(CharSequence text,int start,int before,int count){filter();}
            public void afterTextChanged(Editable text){}
        });
    }
    private CheckBox chip(String tag,int text){
        CheckBox chip=new CheckBox(this);chip.setTag(tag);TerminalUi.textStyle(chip,13,TerminalUi.MUTED);chip.setText(text);chip.setButtonDrawable((Drawable)null);chip.setGravity(Gravity.CENTER);chip.setPadding(dp(14),dp(8),dp(14),dp(8));chip.setMinHeight(dp(48));chip.setMinimumHeight(dp(48));chip.setMinWidth(dp(48));
        int[] on={android.R.attr.state_checked},off={};chip.setTextColor(new ColorStateList(new int[][]{on,off},new int[]{TerminalUi.MINT,TerminalUi.MUTED}));
        StateListDrawable frames=new StateListDrawable();frames.addState(on,TerminalUi.frame(this,TerminalUi.CHOSEN,TerminalUi.MINT));frames.addState(off,TerminalUi.frame(this,Color.TRANSPARENT,TerminalUi.FRAME));chip.setBackground(TerminalUi.ripple(frames));
        chip.setOnCheckedChangeListener((button,checked)->filter());return chip;
    }
    private void choose(AppVpnPolicy.Mode next){
        mode=next;modes.choose(mode.ordinal());selected.setText(mode==AppVpnPolicy.Mode.EXCLUDE?R.string.apps_only_direct:R.string.apps_only_via);
        // When the whole phone uses the VPN, there is nothing to choose.
        finder.setVisibility(mode==AppVpnPolicy.Mode.ALL?View.GONE:View.VISIBLE);filter();updateSummary();
    }
    private void save(){
        try{store.save(draft());updateSummary();Toast.makeText(this,R.string.app_vpn_saved,Toast.LENGTH_SHORT).show();}
        catch(IllegalArgumentException|IllegalStateException failed){tell(getString(R.string.app_vpn_invalid),TerminalUi.CORAL);}
    }
    private AppVpnPolicy draft(){return new AppVpnPolicy(mode,included,excluded);}
    private Set<String> selection(){return mode==AppVpnPolicy.Mode.INCLUDE?included:excluded;}
    private void tell(String words,int ink){Rows.set(summary,words,ink);}
    private void updateSummary(){
        if(!loaded)return;
        AppVpnPolicy policy=draft();int problem=0;
        try{if(!policy.equals(store.read()))problem=R.string.app_vpn_unsaved;}catch(IllegalArgumentException damaged){problem=R.string.app_vpn_invalid;}
        // The button is there only while it has something to save.
        bottom.setVisibility(problem==0?View.GONE:View.VISIBLE);
        if(problem!=0){tell(getString(problem),problem==R.string.app_vpn_invalid?TerminalUi.CORAL:TerminalUi.AMBER);return;}
        boolean pending=ConnectionService.activeApplications!=null&&!policy.equals(ConnectionService.activeApplications);String count=policy.mode==AppVpnPolicy.Mode.ALL?"":getString(R.string.apps_count,policy.selected().size())+" ";
        try{new AppVpnAndroid(this,policy);tell(count+getString(pending?R.string.app_vpn_pending:policy.mode==AppVpnPolicy.Mode.ALL?R.string.apps_next:R.string.apps_next_some),pending?TerminalUi.AMBER:TerminalUi.MUTED);}
        catch(IllegalArgumentException invalid){tell(getString(R.string.app_vpn_invalid)+(pending?"\n"+getString(R.string.app_vpn_pending):""),TerminalUi.CORAL);}
    }
    private void filter(){
        if(apps==null)return;
        find();apps.notifyDataSetChanged();
    }
    private void find(){
        String query=search.getText().toString().trim().toLowerCase(Locale.ROOT);visible.clear();
        if(mode!=AppVpnPolicy.Mode.ALL)for(AppVpnCatalog.Entry entry:entries)if(entry.visible(system.isChecked(),selected.isChecked(),selection(),query))visible.add(entry);
        nothing.setVisibility(loaded&&visible.isEmpty()?View.VISIBLE:View.GONE);finderSide.last(visible.isEmpty());
    }
    @Override protected void onSaveInstanceState(Bundle state){
        super.onSaveInstanceState(state);state.putString("draft",AppVpnStore.encode(draft()));state.putString("search",search.getText().toString());state.putBoolean("selected",selected.isChecked());state.putBoolean("system",system.isChecked());
    }
    @Override protected void onDestroy(){loader.shutdownNow();super.onDestroy();}

    /** A part of a frame that goes on from one row of the list to the next. */
    private final class Side extends Drawable {
        private final Paint paint=new Paint();private final boolean first;private boolean last=true;
        Side(boolean first){this.first=first;}
        void last(boolean value){if(last!=value){last=value;invalidateSelf();}}
        @Override public void draw(Canvas canvas){
            Rect box=getBounds();float line=TerminalUi.stroke(AppVpnActivity.this,TerminalUi.STROKE_FRAME);paint.setColor(TerminalUi.SURFACE);canvas.drawRect(box,paint);
            paint.setColor(first?TerminalUi.FRAME:TerminalUi.LINE);canvas.drawRect(box.left,box.top,box.right,box.top+line,paint);paint.setColor(TerminalUi.FRAME);
            canvas.drawRect(box.left,box.top,box.left+line,box.bottom,paint);canvas.drawRect(box.right-line,box.top,box.right,box.bottom,paint);if(last)canvas.drawRect(box.left,box.bottom-line,box.right,box.bottom,paint);
        }
        @Override public void setAlpha(int alpha){}
        @Override public void setColorFilter(ColorFilter filter){}
        @SuppressWarnings("deprecation") @Override public int getOpacity(){return PixelFormat.OPAQUE;}
    }
    /** One application: its icon, its name, how it reaches the network and a switch. */
    private final class App extends LinearLayout {
        private final ImageView icon;private final TextView name,way,more;private final Knob knob=new Knob(AppVpnActivity.this,true);private final Side side=new Side(false);
        App(){
            super(AppVpnActivity.this);Rows.prepare(this,54);icon=new ImageView(AppVpnActivity.this);icon.setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);LayoutParams place=new LayoutParams(dp(28),dp(28));place.rightMargin=dp(13);addView(icon,place);
            LinearLayout words=Rows.words(this);name=Rows.name(words,"",TerminalUi.TEXT);way=Rows.note(words,"",TerminalUi.MINT);more=Rows.note(words,"",TerminalUi.MUTED);place=new LayoutParams(-2,-2);place.leftMargin=dp(13);addView(knob,place);
        }
        void show(AppVpnCatalog.Entry entry,boolean last){
            String[] group=entry.info==null?null:getPackageManager().getPackagesForUid(entry.info.uid);boolean chosen=selection().contains(entry.name);if(group!=null)for(String member:group)chosen|=selection().contains(member);
            boolean through=chosen==(mode==AppVpnPolicy.Mode.INCLUDE),mark=chosen;
            icon.setImageDrawable(entry.info==null?null:picture(entry));name.setText(entry.label);way.setText(through?R.string.apps_via:R.string.apps_direct);way.setTextColor(through?TerminalUi.MINT:TerminalUi.AMBER);
            // A setting that does not work as expected is always explained; the technical name is only for those who look among the parts of Android.
            StringBuilder words=new StringBuilder();boolean odd=entry.availability!=AppVpnCatalog.Availability.AVAILABLE||group!=null&&group.length>1;
            if(system.isChecked()&&!entry.label.equals(entry.name))words.append(entry.name);
            if(entry.availability==AppVpnCatalog.Availability.UNAVAILABLE)line(words,R.string.app_vpn_missing);else if(entry.availability==AppVpnCatalog.Availability.DISABLED)line(words,R.string.app_vpn_disabled);else if(system.isChecked()&&entry.system())line(words,R.string.app_vpn_system);
            if(group!=null&&group.length>1)line(words,R.string.app_vpn_shared);
            more.setText(words);more.setTextColor(odd?TerminalUi.AMBER:TerminalUi.MUTED);more.setVisibility(words.length()==0?GONE:VISIBLE);
            Rows.flip(this,knob,()->{
                Set<String> names=selection();
                if(!mark)names.add(entry.name);else{
                    names.remove(entry.name);
                    if(group!=null)for(String member:group)names.remove(member);
                }
                // The switch slides when only this row has changed; otherwise the list is made anew.
                List<AppVpnCatalog.Entry> before=new ArrayList<>(visible);find();
                if(before.equals(visible)&&(group==null||group.length<2)){knob.set(!through);show(entry,last);}else apps.notifyDataSetChanged();
                updateSummary();
            });
            side.last(last);setBackground(TerminalUi.ripple(side));if(knob.on()!=through)knob.put(through);
        }
        private void line(StringBuilder words,int text){if(words.length()>0)words.append('\n');words.append(getString(text));}
    }
    private final LruCache<String,Drawable> pictures=new LruCache<>(64);
    private Drawable picture(AppVpnCatalog.Entry entry){
        Drawable picture=pictures.get(entry.name);if(picture==null)pictures.put(entry.name,picture=getPackageManager().getApplicationIcon(entry.info));
        return picture;
    }
    private final class Apps extends BaseAdapter {
        public int getCount(){return visible.size();}
        public AppVpnCatalog.Entry getItem(int position){return visible.get(position);}
        public long getItemId(int position){return position;}
        public View getView(int position,View convert,ViewGroup parent){
            App row=convert instanceof App?(App)convert:new App();row.show(getItem(position),position==visible.size()-1);return row;
        }
    }
}
