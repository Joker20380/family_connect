package com.familyconnect.app;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.net.ConnectivityManager;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.net.NetworkRequest;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowManager;
import android.widget.*;
import com.google.gson.*;
import java.nio.charset.StandardCharsets;
import java.text.DateFormat;
import java.util.Date;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.function.Consumer;

/** Native local chat UI. No bootstrap is inferred from contacts or invitation codes. */
public final class ChatActivity extends LocalizedActivity {
    // FIFO across Activity recreation: previous close finishes before the next open.
    private static final ExecutorService WORKER = ChatRuntime.WORKER;
    private volatile int generation;
    private volatile boolean visible;
    private ChatLocalAndroid chat; // Worker only.
    private LinearLayout content;
    private TextView notice;
    private LinearLayout page;
    private ChatThreadView thread;
    private String screen="loading";
    private JsonObject peer;
    private String draft = "";
    private java.util.Map<String,String> drafts=new java.util.HashMap<>();
    private static final class DraftCommit { volatile String text; }
    private static final class Retained {
        final JsonObject peer; final String draft; final ChatWindow window; final DraftCommit commit; final java.util.Map<String,String> drafts; final String saving;
        Retained(JsonObject peer, String draft, ChatWindow window, DraftCommit commit,java.util.Map<String,String> drafts,String saving) {
            this.drafts=drafts;this.saving=saving;
            this.peer = peer; this.draft = draft; this.window = window; this.commit = commit;
        }
    }
    private DraftCommit committed = new DraftCommit();
    private ChatWindow window=new ChatWindow();
    private LinearLayout toolbar;
    // What is on the screen now: the list of chats as it was drawn, or the messages of the open conversation.
    private String shownChats,shownEvents;
    private JsonArray shownMessages;
    // The number of the newest message shown while the screen reaches the end of the conversation, else -1.
    private long shownNewest=-1;
    // Whose conversation the composer and the list of messages on the screen belong to.
    private String threadPeer;
    // The store's count of changes and its own number at the moment the screen was last read from it.
    private long shownChanges=-1,shownRevision=-1;
    private boolean reading,readAgain,reopenOffered;
    private long nextNotices; // Worker only.
    private final Runnable storeListener=this::refresh;
    // What a file chooser returned waits here until the conversation is on the screen again.
    private android.net.Uri pendingAttach,pendingSave;
    private String savingId;
    private boolean revealLatestMessage;
    private boolean busy;
    private volatile boolean deliveryAttached;
    private volatile int deliveryLabel = R.string.chat_local_notice;
    private ConnectivityManager connectivity;
    private final Handler handler = new Handler(Looper.getMainLooper());
    private ChatAudio audio;
    private byte[] voiceDraft;
    private boolean recordingVoice,voiceSending;
    private Runnable voiceSendTimer;
    private long recordingStarted;
    private Runnable voiceTimer;
    private long renderedEventsRevision;
    private ChatPollPolicy polling=new ChatPollPolicy();
    private final ConnectivityManager.NetworkCallback networks = new ConnectivityManager.NetworkCallback() {
        @Override public void onAvailable(Network network) { updateNetwork(); }
        @Override public void onLost(Network network) { updateNetwork(); }
        @Override public void onCapabilitiesChanged(Network network, NetworkCapabilities caps) { updateNetwork(); }
    };
    private void updateNetwork() {
        final int expected = generation;
        if (!visible) return;
        WORKER.execute(() -> {
            if (chat != null && deliveryAttached && visible && generation == expected) {
                try { chat.deliveryUpdate(new ChatNetworkAndroid(this).available(), true); }
                catch (Exception ignored) { /* Local history remains available. */ }
            }
        });
    }
    private JsonObject activateDelivery() throws Exception {
        JsonObject result = ChatRuntime.enroll(this,chat);
        if (result.get("status").getAsString().equals("active")) {
            deliveryAttached=true;
            chat.deliveryUpdate(new ChatNetworkAndroid(this).available(), true);
            deliveryLabel=R.string.chat_delivery_ready;
        } else deliveryLabel=R.string.chat_registered_pending;
        return result;
    }
    private final Runnable deliveryTick = new Runnable() {
        public void run() {
            if (!visible) return;
            handler.postDelayed(this, 2000);
            if(!busy&&chat!=null&&getIntent().hasExtra("chat_peer")){openNotification();return;}
            if (busy || chat==null) return;
            final int expected = generation;
            WORKER.execute(() -> {
                try {
                    if (chat == null || !visible || generation != expected) return;
                    ChatRuntime.syncEvents(ChatActivity.this,chat,false);
                    JsonObject state = chat.call("delivery_state", args()).getAsJsonObject();
                    // The store tells the screen about every change by itself. Its number is read here as well:
                    // a screen that was not told, whatever the reason, catches up within two seconds.
                    final long revision=chat.call("revision",args()).getAsLong();
                    long now=android.os.SystemClock.elapsedRealtime();
                    // What is notified because of the date alone, such as a subscription that is about to end.
                    if(now>=nextNotices){nextNotices=now+30000;ChatRuntime.deliverNotifications(ChatActivity.this,chat);}
                    if(!state.get("attached").getAsBoolean()){
                        runOnUiThread(()->{
                            if(!visible||generation!=expected||busy)return;
                            if(screen.equals("contacts")||screen.equals("conversation"))notice.setText(R.string.chat_local_only);
                            if(revision!=shownRevision&&!reading)refresh();
                        });
                        return;
                    }
                    if(deliveryAttached&&!ChatRuntime.watching(state)&&polling.poll(now,visible&&generation==expected,
                            state.get("online").getAsBoolean(),state.get("running").getAsBoolean(),
                            state.get("pending").getAsBoolean(),state.get("error").isJsonNull()))
                        chat.call("request_sync",args());
                    runOnUiThread(() -> {
                        if (!visible || generation != expected || busy) return;
                        boolean running = state.get("running").getAsBoolean();
                        deliveryLabel = !state.get("online").getAsBoolean() ? R.string.chat_network_wait
                            : running ? R.string.chat_exchanging : !state.get("error").isJsonNull()
                            ? R.string.chat_exchange_error : R.string.chat_delivery_ready;
                        if(screen.equals("contacts")||screen.equals("conversation"))notice.setText(deliveryLabel);
                        // Notices also change by the date and by what the server of subscriptions said.
                        if(renderedEventsRevision!=ChatRuntime.eventsRevision){
                            renderedEventsRevision=ChatRuntime.eventsRevision;
                            if(screen.equals("events")||screen.equals("contacts")){refresh();return;}
                        }
                        if(revision!=shownRevision&&!reading)refresh();
                    });
                } catch (Exception ignored) { }
            });
        }
    };

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        ChatAudio.cleanOld(this);audio=new ChatAudio(this);
        Object previous = getLastNonConfigurationInstance();
        if (previous instanceof Retained) {
            Retained retained = (Retained) previous;
            peer = retained.peer; draft = retained.draft; window = retained.window; committed = retained.commit; drafts=retained.drafts; savingId=retained.saving;
        }
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        getWindow().setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE);
        shell();
    }
    @Override public Object onRetainNonConfigurationInstance() {
        // Rotation retains only UI data in RAM; process death does not persist a draft.
        return new Retained(peer, draft, window, committed,drafts,savingId);
    }
    @Override protected void onStart() {
        super.onStart(); ChatNotifications.request(this); visible = true;ChatRuntime.uiVisible=true; generation++; busy = false;
        connectivity = getSystemService(ConnectivityManager.class);
        if (connectivity != null) connectivity.registerNetworkCallback(new NetworkRequest.Builder()
            .addCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)
            .addCapability(NetworkCapabilities.NET_CAPABILITY_NOT_VPN).build(), networks);
        handler.post(deliveryTick);ChatRuntime.storeScreen(storeListener);
        job(() -> {
            chat = null;
            deliveryAttached = false; polling=new ChatPollPolicy();
            if (!ChatLocalAndroid.hasState(this)) return JsonNull.INSTANCE;
            chat = ChatRuntime.open(this, false);
            {
                try { activateDelivery(); }
                catch (Exception unavailable) { deliveryLabel = R.string.chat_enrollment_unavailable; }
            }
            return chat.call("profile", args());
        }, result -> {
            if (draft.equals(committed.text)) draft = "";
            committed.text = null;
            if (result.isJsonNull()) welcome(); else {
                ChatDeliveryService.start(this);
                if(getIntent().hasExtra("chat_peer"))openNotification();else if (peer != null) conversation(); else contacts();
            }
        });
    }
    @Override protected void onStop() {
        clearVoice();
        visible = false; generation++;
        handler.removeCallbacks(deliveryTick);ChatRuntime.storeScreenGone(storeListener);
        if (connectivity != null) { connectivity.unregisterNetworkCallback(networks); connectivity = null; }
        ChatRuntime.visiblePeer=null;ChatRuntime.uiVisible=false;
        WORKER.execute(()->{if(!ChatRuntime.uiVisible&&!ChatDeliveryService.enabled(this)&&chat!=null)try{chat.deliveryUpdate(false,false);}catch(Exception ignored){}});
        if(thread!=null)thread.setForeground(false);
        super.onStop();
    }
    private void shell() { shell(getString(R.string.chat_title),null,null); }
    private void shell(String title,Runnable back,Runnable menu) {
        if(recordingVoice||voiceDraft!=null)clearVoice();
        ChatRuntime.visiblePeer=null;
        if(thread!=null)thread.setForeground(false);thread=null;threadPeer=null;
        shownChats=null;shownMessages=null;shownNewest=-1;reopenOffered=false;
        page=TerminalUi.dashboard(this);LinearLayout header=TerminalUi.titleHeader(page,R.string.dashboard_chats);
        toolbar=new LinearLayout(this);toolbar.setGravity(Gravity.CENTER_VERTICAL);
        if(back==null&&menu!=null)options(header,menu);else line(title,back,menu);
        notice=TerminalUi.label(page,getString(deliveryLabel),11,TerminalUi.MUTED);notice.setMaxLines(2);
        ScrollView scroll=new ScrollView(this);scroll.setFillViewport(true);content=new LinearLayout(this);content.setOrientation(LinearLayout.VERTICAL);scroll.addView(content);page.addView(scroll,new LinearLayout.LayoutParams(-1,0,1));
        if(getPackageName().endsWith(".friends"))TerminalUi.tabs(page,this,1);
    }
    /** The list of chats is named by the header itself, so its menu stands there too. This header stays also where the others make room for the content. */
    private void options(LinearLayout header,Runnable menu){
        header.setTag(null);header.setPadding(header.getPaddingLeft(),0,0,0);
        View edge=new View(this);edge.setBackgroundColor(TerminalUi.FRAME);header.addView(edge,new LinearLayout.LayoutParams(TerminalUi.dp(this,1),-1));
        Button button=options(menu);button.setBackground(TerminalUi.ripple(null));button.setMinimumHeight(TerminalUi.dp(this,50));
        LinearLayout.LayoutParams place=new LinearLayout.LayoutParams(-2,-1);place.topMargin=place.bottomMargin=place.rightMargin=TerminalUi.dp(this,1);header.addView(button,place);
    }
    private Button options(Runnable menu){
        Button button=ChatThreadView.small(this,getString(R.string.chat_menu),null);button.setMinimumWidth(TerminalUi.dp(this,48));button.setPadding(TerminalUi.dp(this,13),0,TerminalUi.dp(this,13),0);button.setOnClickListener(v->menu.run());return button;
    }
    /** What is open now, with a way back and, where there is one, a menu. */
    private void line(String title,Runnable back,Runnable menu){
        if(back!=null){Button button=ChatThreadView.small(this,"‹",getString(R.string.chat_dialogs));button.setOnClickListener(v->back.run());toolbar.addView(button,new LinearLayout.LayoutParams(TerminalUi.dp(this,48),TerminalUi.dp(this,48)));}
        // Large letters may shrink to the usual size, so that the title is read whole; a name that is still too long ends with dots.
        TextView heading=new TextView(this);TerminalUi.textStyle(heading,20,TerminalUi.TEXT);heading.setText(title);heading.setMaxLines(1);heading.setEllipsize(android.text.TextUtils.TruncateAt.END);heading.setGravity(Gravity.CENTER_VERTICAL);
        int size=Math.round(heading.getTextSize()),usual=TerminalUi.dp(this,20);if(size>usual)heading.setAutoSizeTextTypeUniformWithConfiguration(usual,size,1,android.util.TypedValue.COMPLEX_UNIT_PX);
        if(back!=null)heading.setPadding(TerminalUi.dp(this,12),0,TerminalUi.dp(this,6),0);toolbar.addView(heading,new LinearLayout.LayoutParams(0,TerminalUi.dp(this,48),1));
        if(menu!=null)toolbar.addView(options(menu),new LinearLayout.LayoutParams(-2,TerminalUi.dp(this,48)));
        page.addView(toolbar);
    }
    /** A menu of the chats: thin lines between its names and no spare space around them. */
    private void choose(String[] names,java.util.function.IntConsumer action){
        AlertDialog dialog=new AlertDialog.Builder(this).setItems(names,(window,which)->action.accept(which)).show();
        ListView list=dialog.getListView();list.setPadding(0,0,0,0);list.setDivider(new android.graphics.drawable.ColorDrawable(TerminalUi.LINE));list.setDividerHeight(TerminalUi.dp(this,1));
    }
    private void chatMenu(){
        if(busy)return;
        choose(new String[]{getString(R.string.chat_add),getString(R.string.chat_profile),getString(R.string.chat_register),getString(R.string.chat_background)},which->{if(which==0)addContact();else if(which==1)profile();else if(which==2)registerDelivery();else notificationSettings();});
    }
    private void notificationSettings(){
        screen="notifications";ChatRuntime.visiblePeer=null;shell(getString(R.string.chat_notifications),this::contacts,null);
        Knob background=new Knob(this,false);background.put(ChatDeliveryService.enabled(this));
        Rows.flip(Rows.frame(content),R.string.chat_background_hint,background,()->{
            boolean value=!background.on();background.set(value);getSharedPreferences("chat-notifications",MODE_PRIVATE).edit().putBoolean("background",value).apply();
            if(value)ChatDeliveryService.start(this);else stopService(new android.content.Intent(this,ChatDeliveryService.class));
        }).setVisibility(View.GONE);
        TerminalUi.button(content,R.string.chat_enable_notifications,()->startActivity(new android.content.Intent(android.provider.Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(android.provider.Settings.EXTRA_APP_PACKAGE,getPackageName())));
    }
    private void registerDelivery(){job(()->{
        try{return activateDelivery();}catch(FriendsAccessAndroid.Denied failure){throw new ChatLocalAndroid.ChatException("invitation_required");}
        catch(Exception failure){throw new ChatLocalAndroid.ChatException("enrollment_unavailable");}
    },result->{if(result.getAsJsonObject().get("status").getAsString().equals("active"))getPreferences(MODE_PRIVATE).edit().putBoolean("chat_registered",true).apply();notice.setText(deliveryLabel);});}
    private void welcome() {
        screen="welcome";shell();
        TerminalUi.label(content, getString(R.string.chat_welcome), 15, TerminalUi.TEXT);
        TerminalUi.button(content, R.string.chat_create, () -> job(() -> {
            chat = ChatRuntime.open(this, true);
            try { JsonObject registration=activateDelivery();if(registration.get("status").getAsString().equals("active"))getPreferences(MODE_PRIVATE).edit().putBoolean("chat_registered",true).apply(); }
            catch(Exception unavailable){deliveryLabel=R.string.chat_enrollment_unavailable;}
            return chat.call("profile", args());
        }, result -> {ChatDeliveryService.start(this);contacts();}));
    }
    private void contacts() {
        if(busy)return;
        if(peer!=null)drafts.put(peer.get("address").getAsString(),draft);
        ChatRuntime.visiblePeer=null;peer=null;draft="";window.reset();pendingAttach=pendingSave=null;savingId=null;screen="contacts";
        shell(getString(R.string.chat_dialogs),null,this::chatMenu);
        TerminalUi.button(content,R.string.chat_add,this::addContact);
        refresh();
    }
    /** Brings the list of chats, the open conversation or the notices up to the store, in one request.
     *
     * The person is not held meanwhile: what they do goes first, and a reading that comes back to another
     * screen is thrown away. The store asks for this after every change; nothing asks by the clock.
     */
    private void refresh(){
        if(!visible)return;
        final String shown=screen;
        final String address=shown.equals("conversation")&&peer!=null?peer.get("address").getAsString():null;
        if(!(shown.equals("contacts")||shown.equals("events")||address!=null))return;
        if(reading){readAgain=true;return;}
        reading=true;readAgain=false;
        final int expected=generation;
        final long end=address==null?0:window.end();final int pages=address==null?1:window.pages();
        final long changes=ChatRuntime.storeChanges();
        WORKER.execute(()->{
            JsonObject value=null;String error=null;
            try{
                if(chat!=null&&shown.equals("events")){
                    // The number is read before the notices, as the store does it for the other screens.
                    long revision=chat.call("revision",args()).getAsLong();String events=eventsShown(ChatRuntime.serviceEvents(this,chat));
                    value=new JsonObject();value.addProperty("revision",revision);value.addProperty("events",events);
                }else if(chat!=null){
                    JsonObject request=new JsonObject();request.addProperty("address",address);
                    if(end==0)request.add("end",JsonNull.INSTANCE);else request.addProperty("end",end);
                    request.addProperty("pages",pages);
                    value=chat.call("view",request).getAsJsonObject();
                    if(address==null){int unread=0;for(JsonElement entry:ChatRuntime.serviceEvents(this,chat))if(!entry.getAsJsonObject().get("read").getAsBoolean())unread++;value.addProperty("notices",unread);}
                }
            }catch(ChatLocalAndroid.ChatException failure){error=failure.code;}
            catch(Exception failure){error="store_unavailable";}
            final JsonObject result=value;final String code=error;
            runOnUiThread(()->{
                reading=false;boolean again=readAgain;readAgain=false;
                if(!visible||isDestroyed())return;
                String current=screen.equals("conversation")&&peer!=null?peer.get("address").getAsString():null;
                if(generation==expected&&screen.equals(shown)&&java.util.Objects.equals(current,address)&&(address==null||(window.end()==end&&window.pages()==pages))){
                    if(shown.equals("events")){
                        // The notices are drawn again only when they are other notices, and not while the person is held.
                        if(code!=null||result==null){/* The screen keeps what it shows; the next change asks again. */}
                        else if(result.get("events").getAsString().equals(shownEvents)){shownChanges=changes;shownRevision=result.get("revision").getAsLong();}
                        else if(!busy)serviceEvents(false);
                    }else if(code!=null){
                        notice.setText(errorText(code));
                        if(!reopenOffered&&shown.equals("contacts")&&(code.equals("store_unavailable")||code.equals("busy"))){reopenOffered=true;TerminalUi.button(content,R.string.chat_reopen,this::recreate);}
                    }else if(result!=null){
                        shownChanges=changes;shownRevision=result.get("revision").getAsLong();
                        if(address==null)showChats(result);else showConversation(result);
                        again|=ChatRuntime.storeChanges()!=changes;
                    }
                }
                if(again)refresh();
            });
        });
    }
    /** The notices as the screen shows them: which they are and what they say, not whether they were read. */
    private static String eventsShown(JsonArray events){
        StringBuilder shown=new StringBuilder();
        for(JsonElement item:events){JsonObject event=item.getAsJsonObject().deepCopy();event.remove("read");event.remove("notified");shown.append(event).append('\n');}
        return shown.toString();
    }
    /** Opens the conversation with this contact at its newest message. What was typed to another contact stays theirs. */
    private void openConversation(JsonObject card){
        String address=card.get("address").getAsString(),before=peer==null?null:peer.get("address").getAsString();
        if(!address.equals(before)){if(before!=null)drafts.put(before,draft);draft=drafts.getOrDefault(address,"");}
        peer=card;window.reset();revealLatestMessage=true;conversation();
    }
    private void showChats(JsonObject view){
        JsonArray cards=view.getAsJsonArray("conversations");int notices=view.get("notices").getAsInt();
        boolean notified=getSystemService(android.app.NotificationManager.class).areNotificationsEnabled();
        // Drawn again only when something of it changed: a change in another place of the store costs nothing here.
        String signature=cards.toString()+'|'+notices+'|'+notified+'|'+deliveryAttached;
        if(signature.equals(shownChats))return;
        shownChats=signature;content.removeAllViews();
        TerminalUi.button(content,R.string.chat_add,this::addContact);
        Button events=TerminalUi.button(content,R.string.service_events,this::serviceEvents);if(notices>0)events.setText(getString(R.string.service_events)+" · "+notices);
        if(!notified)TerminalUi.button(content,R.string.chat_enable_notifications,()->startActivity(new android.content.Intent(android.provider.Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(android.provider.Settings.EXTRA_APP_PACKAGE,getPackageName())));
        if(!deliveryAttached)TerminalUi.button(content,R.string.chat_enable_delivery,this::registerDelivery);
        if(cards.isEmpty())TerminalUi.label(content,getString(R.string.chat_empty_simple),15,TerminalUi.MUTED);
        // The store gives the chats in order: the one with the latest message first.
        for(JsonElement item:cards){
            JsonObject card=item.getAsJsonObject(),last=card.get("last").isJsonNull()?null:card.getAsJsonObject("last");
            String address=card.get("address").getAsString();
            LinearLayout row=new LinearLayout(this);row.setGravity(Gravity.CENTER_VERTICAL);int pad=TerminalUi.dp(this,12);row.setPadding(pad,pad,pad,pad);row.setMinimumHeight(TerminalUi.dp(this,80));row.setBackground(TerminalUi.frame(this,TerminalUi.SURFACE,TerminalUi.FRAME));
            TextView avatar=TerminalUi.dotted(this,25,TerminalUi.AMBER);avatar.setMaxLines(1);avatar.setPadding(0,0,TerminalUi.dp(this,6),0);avatar.setText(address.substring(0,2));row.addView(avatar,new LinearLayout.LayoutParams(TerminalUi.dp(this,48),-2));
            LinearLayout text=new LinearLayout(this);text.setOrientation(LinearLayout.VERTICAL);row.addView(text,new LinearLayout.LayoutParams(0,-2,1));
            TextView title=TerminalUi.label(text,contactTitle(card)+(card.get("unread").getAsInt()>0?" · "+card.get("unread").getAsInt():""),16,TerminalUi.TEXT);title.setGravity(Gravity.START);
            String words=last==null?getString(R.string.chat_no_messages):last.get("text").getAsString();
            if(last!=null&&last.get("kind").getAsString().equals("audio"))words=getString(R.string.chat_voice_play);
            else if(last!=null&&last.get("kind").getAsString().equals("file"))words="\uD83D\uDCCE "+(words.isEmpty()?getString(R.string.chat_file):words);
            TextView preview=TerminalUi.label(text,words,13,TerminalUi.MUTED);preview.setGravity(Gravity.START);preview.setMaxLines(1);preview.setEllipsize(android.text.TextUtils.TruncateAt.END);
            if(last!=null){String stamp=DateFormat.getTimeInstance(DateFormat.SHORT).format(new Date((long)(last.get("timestamp").getAsDouble()*1000)));TerminalUi.label(text,stamp+(last.get("outgoing").getAsBoolean()?" · "+getString(status(last.get("status").getAsString())):""),12,TerminalUi.MUTED);}
            row.setFocusable(true);row.setContentDescription(contactTitle(card));row.setOnClickListener(v->{if(!busy)openConversation(card);});content.addView(row,new LinearLayout.LayoutParams(-1,-2));
        }
    }
    private String contactTitle(JsonObject card){
        if(card.has("official_support")&&card.get("official_support").getAsBoolean())return getString(R.string.chat_official_support);
        if(card.has("support_unavailable")&&card.get("support_unavailable").getAsBoolean())return getString(R.string.chat_support_unavailable);
        return card.has("name")&&!card.get("name").getAsString().isEmpty()?card.get("name").getAsString():getString(R.string.chat_contact)+" "+card.get("address").getAsString().substring(0,8);
    }
    private void profile() {
        if(busy)return;
        screen="profile";
        job(() -> chat.call("profile", args()), result -> {
            shell(getString(R.string.chat_profile),this::contacts,null);
            LinearLayout panel = TerminalUi.section(content, null);
            JsonObject card = result.getAsJsonObject();
            showCard(panel, card);
            TerminalUi.button(panel, R.string.chat_copy_key, () -> {
                ClipboardManager clipboard = getSystemService(ClipboardManager.class);
                clipboard.setPrimaryClip(ClipData.newPlainText(getString(R.string.chat_public_key), card.get("public").getAsString()));
                notice.setText(R.string.chat_copied);
            });
            TerminalUi.button(panel, R.string.chat_contacts, this::contacts);
        });
    }
    private void showCard(LinearLayout panel, JsonObject card) {
        selectable(panel, getString(R.string.chat_address), card.get("address").getAsString());
        selectable(panel, getString(R.string.chat_fingerprint), groups(card.get("fingerprint").getAsString()));
        selectable(panel, getString(R.string.chat_public_key), card.get("public").getAsString());
    }
    private void selectable(LinearLayout panel, String title, String value) {
        TerminalUi.label(panel, title, 12, TerminalUi.MUTED);
        TextView text = TerminalUi.label(panel, value, 13, TerminalUi.TEXT);
        text.setTextIsSelectable(true); text.setGravity(Gravity.START);
    }
    private void addContact() {
        if(busy)return;
        screen="add";shell(getString(R.string.chat_add),this::contacts,null);
        LinearLayout panel = TerminalUi.section(content, null);
        EditText key = input(panel, R.string.chat_key_hint, false);
        TerminalUi.button(panel, R.string.chat_preview, () -> {
            String value = key.getText().toString().trim().toLowerCase(java.util.Locale.ROOT);
            job(() -> chat.call("preview_contact", args("public", value)), result -> verifyContact(result.getAsJsonObject()));
        });
        TerminalUi.button(panel, R.string.chat_contacts, this::contacts);
    }
    private void verifyContact(JsonObject card) {
        screen="verify";shell(getString(R.string.chat_verify),this::contacts,null);
        LinearLayout panel = TerminalUi.section(content, null);
        showCard(panel, card);
        TerminalUi.label(panel, getString(R.string.chat_verify_hint), 14, TerminalUi.AMBER);
        CheckBox checked = new CheckBox(this);
        checked.setButtonTintList(new android.content.res.ColorStateList(new int[][]{new int[]{android.R.attr.state_checked},new int[]{}},new int[]{TerminalUi.SWITCH_ON,TerminalUi.SWITCH_OFF}));
        checked.setText(R.string.chat_verified); TerminalUi.textStyle(checked, 14, TerminalUi.TEXT);
        checked.setMinHeight(TerminalUi.dp(this, 48)); panel.addView(checked);
        Button save = TerminalUi.button(panel, R.string.chat_save_contact, () -> {
            if (!checked.isChecked()) return;
            job(() -> chat.call("trust_contact", args("public", card.get("public").getAsString(),
                "fingerprint", card.get("fingerprint").getAsString())), result -> {
                    openConversation(result.getAsJsonObject());
                });
        });
        save.setEnabled(false);
        checked.setOnCheckedChangeListener((button, yes) -> save.setEnabled(yes && !busy));
        TerminalUi.button(panel, R.string.chat_contacts, this::contacts);
    }
    /** Opens the conversation with ``peer`` at once; its messages come a moment later, in one request. */
    private void conversation() {
        if (peer == null) { contacts(); return; }
        String address = peer.get("address").getAsString();
        // Built anew for another contact too: what is typed must never go to the one who was here before.
        if(thread==null||!screen.equals("conversation")||!address.equals(threadPeer)){
            screen="conversation";
            shell(contactTitle(peer),this::contacts,this::conversationMenu);threadPeer=address;
            Button attach=ChatThreadView.small(this,"\uD83D\uDCCE",getString(R.string.chat_attach));attach.setOnClickListener(v->attachFile());
            toolbar.addView(attach,toolbar.getChildCount()-1,new LinearLayout.LayoutParams(TerminalUi.dp(this,48),TerminalUi.dp(this,48)));
            View scroll=(View)content.getParent();int index=page.indexOfChild(scroll);page.removeView(scroll);
            thread=new ChatThreadView(this,draft,value->draft=value,text->sendMessage(address,text));
            thread.editMessage=this::editChatMessage;thread.messageMenu=this::messageMenu;thread.openFile=this::saveFile;thread.voice.listener=new VoiceHoldButton.Listener(){
                public boolean start(){return startVoice();}
                public void lock(){if(recordingVoice&&thread!=null)thread.recordingState(VoiceHoldButton.LOCKED);}
                public void release(){stopVoice(false);}
                public void cancel(){clearVoice();}
                public void send(){if(recordingVoice)stopVoice(false);else sendVoiceDraft();}
            };thread.playAudio=this::playVoice;thread.audio=audio;
            thread.preview=()->{if(voiceDraft!=null)try{audio.play(voiceDraft,()->{});}catch(Exception failure){notice.setText(R.string.chat_voice_failed);}};
            page.addView(thread,index,new LinearLayout.LayoutParams(-1,0,1));
            thread.setForeground(visible);
        }
        refresh();
    }
    private void conversationMenu(){
        if(peer==null)return;
        choose(new String[]{getString(R.string.chat_verify),getString(R.string.chat_refresh_history),getString(R.string.chat_rename),getString(R.string.chat_clear_conversation)},which->{
            if(peer==null)return;
            if(which==0)new AlertDialog.Builder(this).setTitle(R.string.chat_fingerprint).setMessage(groups(peer.get("fingerprint").getAsString())).setPositiveButton(android.R.string.ok,null).show();
            else if(which==2)renameContact();
            else if(which==3)clearConversation();
            else if(deliveryAttached)job(()->chat.call("request_sync",args()),ignored->conversation());else conversation();
        });
    }
    private void showConversation(JsonObject view){
        JsonObject data=view.getAsJsonObject("page");String address=peer.get("address").getAsString();
        // The card as the store has it now: the name, what the contact's application can take, how much is unread.
        int unread=0;
        for(JsonElement item:view.getAsJsonArray("conversations"))if(item.getAsJsonObject().get("address").getAsString().equals(address)){peer=item.getAsJsonObject();unread=peer.get("unread").getAsInt();break;}
        shownMessages=data.getAsJsonArray("messages");
        boolean latest=window.latest();
        long newest=shownMessages.isEmpty()?0:shownMessages.get(shownMessages.size()-1).getAsJsonObject().get("seq").getAsLong();
        // While the person reads far back, what arrives is not on the screen: it stays unread and is notified.
        ChatRuntime.visiblePeer=latest?address:null;
        if(latest){
            ChatNotifications.cancel(this,address);
            if(unread>0)WORKER.execute(()->{try{if(chat!=null)chat.call("mark_conversation",args("address",address,"flag","read"));}catch(Exception ignored){}});
            // A message that arrives is brought into view, as it always was.
            if(shownNewest>=0&&newest>shownNewest)revealLatestMessage=true;
        }
        shownNewest=latest?newest:-1;
        // The view takes a page as it always did: an offset above 0 means earlier messages, a next offset later ones.
        JsonObject history=new JsonObject();history.addProperty("offset",data.get("before").isJsonNull()?0:1);
        if(latest)history.add("next_offset",JsonNull.INSTANCE);else history.addProperty("next_offset",1);
        history.add("messages",shownMessages);
        if(revealLatestMessage){thread.revealLatest();revealLatestMessage=false;}
        thread.setForeground(visible);thread.show(history,this::earlier,this::later);
        pendingFiles();
    }
    private void earlier(){
        if(shownMessages==null)return;
        window.earlier(shownMessages.size()>=ChatWindow.PAGE?shownMessages.get(shownMessages.size()-ChatWindow.PAGE).getAsJsonObject().get("seq").getAsLong():0);
        refresh();
    }
    private void later(){window.later();refresh();}
    private void say(int text){Toast.makeText(this,text,Toast.LENGTH_LONG).show();}
    private String fileSize(long bytes){return ChatFiles.size(bytes,getString(R.string.chat_size_bytes),getString(R.string.chat_size_kilobytes),getResources().getConfiguration().getLocales().get(0));}
    private void messageMenu(JsonObject message){
        if(busy||peer==null||!screen.equals("conversation"))return;
        String kind=message.has("kind")?message.get("kind").getAsString():"text",text=message.has("text")?message.get("text").getAsString():"";
        java.util.List<String> labels=new java.util.ArrayList<>();java.util.List<Runnable> actions=new java.util.ArrayList<>();
        if(kind.equals("file")){labels.add(getString(R.string.chat_file_save));actions.add(()->saveFile(message));}
        if(!kind.equals("audio")&&!text.isEmpty()){labels.add(getString(R.string.chat_copy_text));actions.add(()->{
            getSystemService(ClipboardManager.class).setPrimaryClip(ClipData.newPlainText(getString(R.string.chat_title),text));
            // From Android 13 the system says by itself that something was copied.
            if(android.os.Build.VERSION.SDK_INT<33)say(R.string.chat_text_copied);
        });}
        if(kind.equals("text")&&message.get("outgoing").getAsBoolean()){labels.add(getString(R.string.chat_edit_message));actions.add(()->editChatMessage(message));}
        labels.add(getString(R.string.chat_delete_message));actions.add(()->new AlertDialog.Builder(this).setMessage(R.string.chat_delete_message_confirm).setNegativeButton(android.R.string.cancel,null).setPositiveButton(R.string.chat_delete,(dialog,which)->{
            String id=message.get("id").getAsString();
            if(audio.selected(id))audio.stopPlayback();
            job(()->chat.call("delete_message",args("message_id",id)),result->conversation());
        }).show());
        choose(labels.toArray(new String[0]),which->actions.get(which).run());
    }
    private void clearConversation(){
        if(busy||peer==null)return;
        String address=peer.get("address").getAsString();
        new AlertDialog.Builder(this).setMessage(R.string.chat_clear_conversation_confirm).setNegativeButton(android.R.string.cancel,null).setPositiveButton(R.string.chat_delete,(dialog,which)->{
            audio.stopPlayback();
            job(()->chat.call("delete_conversation",args("address",address)),result->{window.reset();conversation();});
        }).show();
    }
    // Files. The system's own chooser gives one document to read or one place to write: no permission is asked for.
    private void attachFile(){
        if(busy||peer==null||thread==null||!screen.equals("conversation"))return;
        try{startActivityForResult(new android.content.Intent(android.content.Intent.ACTION_OPEN_DOCUMENT).addCategory(android.content.Intent.CATEGORY_OPENABLE).setType("*/*"),82);}
        catch(android.content.ActivityNotFoundException missing){say(R.string.chat_file_unreadable);}
    }
    private void saveFile(JsonObject message){
        if(busy||peer==null||!screen.equals("conversation"))return;
        String name=message.get("name").getAsString();int dot=name.lastIndexOf('.');
        String type=dot<0?null:android.webkit.MimeTypeMap.getSingleton().getMimeTypeFromExtension(name.substring(dot+1).toLowerCase(java.util.Locale.ROOT));
        savingId=message.get("id").getAsString();
        try{startActivityForResult(new android.content.Intent(android.content.Intent.ACTION_CREATE_DOCUMENT).addCategory(android.content.Intent.CATEGORY_OPENABLE).setType(type==null?"application/octet-stream":type).putExtra(android.content.Intent.EXTRA_TITLE,name),83);}
        catch(android.content.ActivityNotFoundException missing){savingId=null;say(R.string.chat_file_save_failed);}
    }
    @Override protected void onActivityResult(int request,int result,android.content.Intent data){
        super.onActivityResult(request,result,data);
        android.net.Uri chosen=result==RESULT_OK&&data!=null?data.getData():null;
        if(request==82)pendingAttach=chosen;
        else if(request==83){pendingSave=chosen;if(chosen==null)savingId=null;}
        pendingFiles();
    }
    /** What a file chooser returned is used once the conversation is on the screen again and nothing else goes on. */
    private void pendingFiles(){
        if(!visible||busy||peer==null||thread==null||!screen.equals("conversation"))return;
        if(pendingAttach!=null){android.net.Uri chosen=pendingAttach;pendingAttach=null;offerFile(chosen);}
        else if(pendingSave!=null){android.net.Uri chosen=pendingSave;String id=savingId;pendingSave=null;savingId=null;if(id!=null)writeFile(id,chosen);}
    }
    private void offerFile(android.net.Uri chosen){
        final String address=peer.get("address").getAsString();
        job(()->{
            JsonObject file=new JsonObject();String name=null;
            try(android.database.Cursor cursor=getContentResolver().query(chosen,new String[]{android.provider.OpenableColumns.DISPLAY_NAME},null,null,null)){
                if(cursor!=null&&cursor.moveToFirst()&&!cursor.isNull(0))name=cursor.getString(0);
            }catch(Exception unnamed){}
            if(name==null||name.trim().isEmpty())name=chosen.getLastPathSegment();
            file.addProperty("name",name==null||name.trim().isEmpty()?"file":name);
            byte[] bytes;
            // One byte over the limit at most: a large file is recognised without being read whole.
            try(java.io.InputStream input=getContentResolver().openInputStream(chosen)){
                if(input==null)throw new java.io.IOException("No stream");
                bytes=ChatFiles.read(input);
            }catch(Exception unreadable){file.addProperty("unreadable",true);return file;}
            file.addProperty("size",bytes.length);
            if(bytes.length>0&&bytes.length<=ChatFiles.LIMIT)file.addProperty("data",java.util.Base64.getEncoder().encodeToString(bytes));
            java.util.Arrays.fill(bytes,(byte)0);
            return file;
        },result->{
            JsonObject file=result.getAsJsonObject();
            if(file.has("unreadable")){say(R.string.chat_file_unreadable);return;}
            int size=file.get("size").getAsInt();
            if(size==0){say(R.string.chat_file_empty);return;}
            if(size>ChatFiles.LIMIT){Toast.makeText(this,getString(R.string.chat_file_too_large,fileSize(ChatFiles.LIMIT)),Toast.LENGTH_LONG).show();return;}
            if(peer==null||!address.equals(peer.get("address").getAsString())||!screen.equals("conversation"))return;
            String name=file.get("name").getAsString(),caption=draft.trim().isEmpty()?"":draft;
            if(caption.getBytes(StandardCharsets.UTF_8).length>4096){say(R.string.chat_invalid_message);return;}
            StringBuilder question=new StringBuilder(getString(R.string.chat_file_confirm,name,fileSize(size)));
            if(!caption.isEmpty())question.append("\n\n").append(getString(R.string.chat_file_caption));
            // The file is kept and goes by itself when the contact's application learns to take files.
            if(peer.has("files")&&!peer.get("files").getAsBoolean())question.append("\n\n").append(getString(R.string.chat_file_wait_update));
            new AlertDialog.Builder(this).setMessage(question).setNegativeButton(android.R.string.cancel,null).setPositiveButton(R.string.chat_send,(dialog,which)->{
                boolean started=job(()->{JsonElement saved=chat.call("queue_file",args("address",address,"name",name,"data",file.get("data").getAsString(),"text",caption));if(!caption.isEmpty())committed.text=caption;return saved;},saved->{
                    if(!caption.isEmpty()&&draft.equals(caption)){draft="";if(thread!=null)thread.composer.setText("");}
                    committed.text=null;window.reset();revealLatestMessage=true;conversation();
                });
                if(!started)say(R.string.chat_not_saved);
            }).show();
        });
    }
    private void writeFile(String id,android.net.Uri place){
        boolean started=job(()->{
            byte[] bytes=null;
            try{
                bytes=java.util.Base64.getDecoder().decode(chat.call("file",args("message_id",id)).getAsJsonObject().get("data").getAsString());
                try(java.io.OutputStream output=getContentResolver().openOutputStream(place)){
                    if(output==null)throw new java.io.IOException("No stream");
                    output.write(bytes);
                }
                return new JsonPrimitive(true);
            }catch(Exception failure){
                // The chooser has already made an empty document: it is not left behind.
                try{android.provider.DocumentsContract.deleteDocument(getContentResolver(),place);}catch(Exception kept){}
                return new JsonPrimitive(false);
            }finally{if(bytes!=null)java.util.Arrays.fill(bytes,(byte)0);}
        },result->say(result.getAsBoolean()?R.string.chat_file_saved:R.string.chat_file_save_failed));
        if(!started)say(R.string.chat_file_save_failed);
    }
    @Override protected void onNewIntent(android.content.Intent intent){super.onNewIntent(intent);setIntent(intent);if(visible&&chat!=null&&!busy)openNotification();}
    private void openNotification(){
        String address=getIntent().getStringExtra("chat_peer");getIntent().removeExtra("chat_peer");
        if("service".equals(address)){serviceEvents();return;}
        job(()->chat.call("contacts",args()),result->{
            for(JsonElement item:result.getAsJsonArray())if(item.getAsJsonObject().get("address").getAsString().equals(address)){openConversation(item.getAsJsonObject());return;}
            contacts();
        });
    }
    private void serviceEvents(){serviceEvents(true);}
    private void serviceEvents(boolean refresh){
        if(busy)return;
        screen="events";
        job(()->{if(refresh)ChatRuntime.syncEvents(this,chat,true);return ChatRuntime.serviceEvents(this,chat);},result->{
            shell(getString(R.string.service_events),this::contacts,this::noticeAdmin);ChatRuntime.visiblePeer="service";
            renderedEventsRevision=ChatRuntime.eventsRevision;
            if(ChatRuntime.eventsUnavailable)notice.setText(R.string.service_events_unavailable);
            JsonArray events=result.getAsJsonArray(),ids=new JsonArray();shownEvents=eventsShown(events);
            if(events.isEmpty())TerminalUi.label(content,getString(R.string.service_events_empty),15,TerminalUi.MUTED);
            for(int i=events.size()-1;i>=0;i--){JsonObject event=events.get(i).getAsJsonObject();ids.add(event.get("id"));
                LinearLayout card=TerminalUi.section(content,null);
                if(event.has("subscription_event")){
                    TerminalUi.label(card,getString(R.string.subscription_title),18,TerminalUi.MINT);
                    TerminalUi.label(card,SubscriptionPresentation.event(event,SubscriptionUi.text(this)),15,TerminalUi.TEXT);
                    TerminalUi.button(card,R.string.subscription_title,()->startActivity(SubscriptionUi.intent(this)));
                    continue;
                }
                if(event.has("publisher"))TerminalUi.label(card,getString(R.string.exit_official),12,TerminalUi.AMBER);
                if(event.has("kind")){String kind=event.get("kind").getAsString();TerminalUi.label(card,getString(kind.equals("update")?R.string.event_update:kind.equals("maintenance")?R.string.event_maintenance:kind.equals("server_change")?R.string.event_server_change:R.string.event_information),12,TerminalUi.MUTED);}
                TerminalUi.label(card,event.get("title").getAsString(),18,TerminalUi.MINT);
                TerminalUi.label(card,event.get("body").getAsString(),15,TerminalUi.TEXT);
                if(event.has("expires"))TerminalUi.label(card,getString(R.string.event_valid_until,DateFormat.getDateTimeInstance().format(new Date(event.get("expires").getAsLong()*1000))),12,TerminalUi.MUTED);
                if(event.has("platforms")){java.util.List<String> targets=new java.util.ArrayList<>();for(JsonElement target:event.getAsJsonArray("platforms"))targets.add(target.getAsString());TerminalUi.label(card,String.join(" · ",targets)+(event.has("min_version")?" · "+getString(R.string.event_builds,event.get("min_version").getAsString(),event.get("max_version").getAsString()):""),12,TerminalUi.MUTED);}
                if(event.has("kind")&&"update".equals(event.get("kind").getAsString()))TerminalUi.button(card,R.string.update_check,()->TerminalUi.goTab(this,3));
                if(event.has("revision")&&event.get("revision").getAsInt()>1)TerminalUi.label(card,getString(R.string.notice_edited),11,TerminalUi.MUTED);
                TerminalUi.label(card,event.get("author").getAsString()+" · "+DateFormat.getDateTimeInstance().format(new Date(event.get("created").getAsLong()*1000)),11,TerminalUi.MUTED);
            }
            ChatNotifications.cancel(this,"service");
            ChatNotifications.cancel(this,"subscription");
            WORKER.execute(()->{try{ChatRuntime.mark(chat,"mark_events",ids,"read");}catch(Exception ignored){}});
        });
    }
    private String announcementTitle="",announcementBody="";
    private void noticeAdmin(){noticeList(0);}
    private void noticeList(int offset){
        if(busy)return;
        screen="notice-admin";ChatRuntime.visiblePeer=null;
        shell(getString(R.string.notice_admin),this::serviceEvents,null);
        notice.setText(R.string.notice_role_check);
        noticeJob(()->new FriendsAccessAndroid(this,true).listNotices(offset),result->{
            notice.setText(R.string.notice_admin_active);
            TerminalUi.button(content,R.string.notice_new,()->{announcementTitle="";announcementBody="";noticeCompose(null);});
            TerminalUi.label(content,getString(R.string.notice_published_list),16,TerminalUi.AMBER);
            JsonObject page=result.getAsJsonObject();JsonArray events=page.getAsJsonArray("events");
            if(events.isEmpty())TerminalUi.label(content,getString(R.string.service_events_empty),14,TerminalUi.MUTED);
            for(JsonElement item:events){JsonObject event=item.getAsJsonObject();
                LinearLayout card=TerminalUi.section(content,null);
                Button open=TerminalUi.button(card,R.string.notice_edit,()->{announcementTitle=event.get("title").getAsString();announcementBody=event.get("body").getAsString();noticeCompose(event);});
                open.setText(event.get("title").getAsString());
                TerminalUi.label(card,event.get("author").getAsString()+" · "+DateFormat.getDateTimeInstance().format(new Date(event.get("created").getAsLong()*1000)),12,TerminalUi.MUTED);
                if(event.get("expires").getAsLong()<=System.currentTimeMillis()/1000)TerminalUi.label(card,getString(R.string.notice_expired),12,TerminalUi.MUTED);
            }
            if(offset>0)TerminalUi.button(content,R.string.notice_recent,()->noticeList(0));
            if(!page.get("next_offset").isJsonNull())TerminalUi.button(content,R.string.notice_older,()->noticeList(page.get("next_offset").getAsInt()));
        });
    }
    private void noticeCompose(JsonObject original){
        screen="notice-compose";shell(getString(original==null?R.string.notice_new:R.string.notice_edit),this::noticeAdmin,null);
        if(original!=null)TerminalUi.label(content,getString(R.string.notice_revision,original.get("revision").getAsInt()),12,TerminalUi.MUTED);
        EditText title=input(content,R.string.notice_title,false);title.setSingleLine(true);title.setFilters(new android.text.InputFilter[]{new android.text.InputFilter.LengthFilter(160)});title.setText(announcementTitle);
        EditText body=input(content,R.string.notice_body,true);body.setFilters(new android.text.InputFilter[]{new android.text.InputFilter.LengthFilter(4000)});body.setText(announcementBody);
        TerminalUi.label(content,getString(original==null?R.string.notice_audience:R.string.notice_edit_hint),13,TerminalUi.MUTED);
        TerminalUi.button(content,R.string.notice_preview,()->{
            announcementTitle=title.getText().toString().trim();announcementBody=body.getText().toString().trim();
            if(announcementTitle.isEmpty()||announcementBody.isEmpty()){notice.setText(R.string.notice_required);return;}
            JsonObject value=args("title",announcementTitle,"body",announcementBody);
            if(original==null){
                value.addProperty("id",java.util.UUID.randomUUID().toString().replace("-",""));value.addProperty("kind","information");
                JsonArray platforms=new JsonArray();for(String platform:new String[]{"android","windows","linux"})platforms.add(platform);value.add("platforms",platforms);value.addProperty("days",30);
            }else{
                value.add("id",original.get("id"));value.add("revision",original.get("revision"));value.addProperty("request_id",java.util.UUID.randomUUID().toString().replace("-",""));
            }
            noticePreview(value,original);
        });
    }
    private void noticePreview(JsonObject value,JsonObject original){
        screen="notice-preview";shell(getString(R.string.notice_preview),()->noticeCompose(original),null);
        TerminalUi.label(content,value.get("title").getAsString(),18,TerminalUi.MINT);
        TerminalUi.label(content,value.get("body").getAsString(),15,TerminalUi.TEXT);
        TerminalUi.label(content,getString(original==null?R.string.notice_audience:R.string.notice_edit_hint),13,TerminalUi.AMBER);
        TerminalUi.button(content,original==null?R.string.notice_publish:R.string.notice_save_edit,()->noticeJob(()->{
            FriendsAccessAndroid api=new FriendsAccessAndroid(this,true);
            JsonObject result=original==null?api.publishNotice(value):api.editNotice(value);
            ChatRuntime.syncEvents(this,chat,true);return result;
        },result->{announcementTitle="";announcementBody="";noticeAdmin();}));
    }
    private void noticeJob(Work work,Consumer<JsonElement> success){
        job(()->{
            JsonObject result=new JsonObject();
            try{result.add("value",work.run());}
            catch(FriendsAccessAndroid.Conflict conflict){result.addProperty("failure","conflict");}
            catch(FriendsAccessAndroid.Denied denied){result.addProperty("failure","denied");}
            catch(Exception unavailable){result.addProperty("failure","unavailable");}
            return result;
        },result->{JsonObject reply=result.getAsJsonObject();if(reply.has("failure"))notice.setText(reply.get("failure").getAsString().equals("conflict")?R.string.notice_conflict:reply.get("failure").getAsString().equals("denied")?R.string.notice_denied:R.string.notice_unavailable);else success.accept(reply.get("value"));});
    }
    private void renameContact(){
        if(busy||peer==null)return;
        screen="rename";ChatRuntime.visiblePeer=null;
        shell(getString(R.string.chat_rename),this::conversation,null);
        EditText name=input(content,R.string.chat_name,false);name.setSingleLine(true);
        name.setFilters(new android.text.InputFilter[]{new android.text.InputFilter.LengthFilter(80)});
        name.setText(peer.has("name")?peer.get("name").getAsString():"");
        TerminalUi.label(content,getString(R.string.chat_name_hint),13,TerminalUi.MUTED);
        TerminalUi.button(content,R.string.chat_save_name,()->{String value=name.getText().toString(),address=peer.get("address").getAsString();job(()->chat.call("rename_contact",args("address",address,"name",value)),result->{peer=result.getAsJsonObject();conversation();});});
    }
    private void editChatMessage(JsonObject message){
        if(busy||peer==null||!message.get("outgoing").getAsBoolean())return;
        screen="message-edit";shell(getString(R.string.chat_edit_message),this::conversation,null);
        EditText text=input(content,R.string.chat_message_hint,true);text.setText(message.get("text").getAsString());
        TerminalUi.button(content,R.string.notice_save_edit,()->{
            String value=text.getText().toString();if(value.trim().isEmpty()||value.getBytes(StandardCharsets.UTF_8).length>4096){notice.setText(R.string.chat_invalid_message);return;}
            job(()->chat.call("edit_message",args("address",peer.get("address").getAsString(),"message_id",message.get("id").getAsString(),"text",value)),result->conversation());
        });
    }
    private void clearVoice(){
        if(voiceTimer!=null)handler.removeCallbacks(voiceTimer);voiceTimer=null;
        if(voiceSendTimer!=null)handler.removeCallbacks(voiceSendTimer);voiceSendTimer=null;
        recordingVoice=false;voiceSending=false;
        if(audio!=null)audio.close();if(voiceDraft!=null){java.util.Arrays.fill(voiceDraft,(byte)0);voiceDraft=null;}
        if(thread!=null)thread.recordingState(VoiceHoldButton.IDLE);
        getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
    }
    private boolean startVoice(){
        if(!visible||busy||peer==null||thread==null||!screen.equals("conversation")||recordingVoice||voiceSending)return false;
        if(checkSelfPermission(android.Manifest.permission.RECORD_AUDIO)!=android.content.pm.PackageManager.PERMISSION_GRANTED){requestPermissions(new String[]{android.Manifest.permission.RECORD_AUDIO},81);return false;}
        // A light mode is recorded only for a contact whose application plays it; anyone else gets 1600 bit/s.
        int chosen=RadioSettings.mode(this),selected=VoiceCompatibility.record(chosen,voiceModes(peer));String confirmation="peer-"+peer.get("address").getAsString();
        // An application that told about itself is not asked about: only an earlier one cannot say that it plays Codec2.
        if(selected!=16&&!told(peer)&&!RadioSettings.preferences(this).getBoolean(confirmation,false)){
            new AlertDialog.Builder(this).setTitle(R.string.radio_confirm).setMessage(R.string.radio_confirm_body).setNegativeButton(android.R.string.cancel,null).setPositiveButton(android.R.string.ok,(dialog,which)->RadioSettings.preferences(this).edit().putBoolean(confirmation,true).apply()).show();return false;
        }
        clearVoice();
        try{
            audio.start(selected,()->stopVoice(false));recordingVoice=true;recordingStarted=android.os.SystemClock.elapsedRealtime();
            if(selected!=chosen)notice.setText(R.string.voice_light_replaced);
            getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
            thread.recordingElapsed(0);thread.recordingState(VoiceHoldButton.HOLDING);
            voiceTimer=new Runnable(){public void run(){if(!recordingVoice||thread==null)return;thread.recordingElapsed(android.os.SystemClock.elapsedRealtime()-recordingStarted);handler.postDelayed(this,200);}};handler.post(voiceTimer);
            return true;
        }catch(Exception error){clearVoice();notice.setText(R.string.chat_voice_failed);return false;}
    }
    private void stopVoice(boolean send){
        if(!recordingVoice)return;recordingVoice=false;
        if(voiceTimer!=null)handler.removeCallbacks(voiceTimer);voiceTimer=null;
        getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        long elapsed=android.os.SystemClock.elapsedRealtime()-recordingStarted;
        if(elapsed<400){clearVoice();notice.setText(R.string.chat_voice_hold);return;}
        if(thread!=null)thread.recordingState(VoiceHoldButton.SENDING);
        audio.finishAsync(value->{
            voiceDraft=value;
            if(thread!=null){thread.recordingState(VoiceHoldButton.READY);thread.recordingElapsed(Math.min(elapsed,ChatAudio.MAX_MILLIS));}
        },()->{clearVoice();notice.setText(R.string.chat_voice_failed);});
    }
    private void sendVoiceDraft(){
        if(!visible||!screen.equals("conversation")||voiceDraft==null||voiceSending||peer==null)return;
        if(thread!=null)thread.recordingState(VoiceHoldButton.SENDING);
        if(busy){if(voiceSendTimer==null){voiceSendTimer=()->{voiceSendTimer=null;sendVoiceDraft();};handler.postDelayed(voiceSendTimer,100);}return;}
        busy=true;voiceSending=true;final int expected=generation;
        final String encoded=java.util.Base64.getEncoder().encodeToString(voiceDraft),address=peer.get("address").getAsString();
        final int selectedMode=audio.mode();final boolean told=told(peer);
        WORKER.execute(()->{
            String error=null;
            try{JsonObject request=args("address",address,"audio",encoded);if(selectedMode!=16){request.addProperty("mode",selectedMode);request.addProperty("confirmed",told||RadioSettings.preferences(this).getBoolean("peer-"+address,false));}chat.call(selectedMode==16?"queue_audio":"queue_radio",request);}
            catch(ChatLocalAndroid.ChatException failure){error=failure.code.equals("invalid_input")?"invalid_audio":failure.code;}
            catch(Exception failure){error="store_unavailable";}
            final String code=error;
            runOnUiThread(()->{
                if(!visible||generation!=expected||isDestroyed())return;
                busy=false;voiceSending=false;
                if(code==null){clearVoice();window.reset();revealLatestMessage=true;conversation();}
                else{if(thread!=null)thread.recordingState(VoiceHoldButton.READY);notice.setText(errorText(code));}
            });
        });
    }
    /** The voice modes that the application of this contact plays, as the card of the store names them. */
    private static int[] voiceModes(JsonObject card){
        if(!card.has("audio_modes")||!card.get("audio_modes").isJsonArray())return new int[0];
        JsonArray named=card.getAsJsonArray("audio_modes");int[] modes=new int[named.size()];
        for(int index=0;index<modes.length;index++)modes[index]=named.get(index).getAsInt();
        return modes;
    }
    /** Whether the contact's application told about itself, as only one with the new messenger does. */
    private static boolean told(JsonObject card){return card.has("files")&&card.get("files").getAsBoolean();}
    private void playVoice(JsonObject message){
        if(busy||recordingVoice||voiceDraft!=null)return;
        String id=message.get("id").getAsString();
        if(audio.selected(id)){audio.toggle(id);return;}
        job(()->chat.call("audio",args("message_id",message.get("id").getAsString())),result->{
            byte[] bytes=java.util.Base64.getDecoder().decode(result.getAsJsonObject().get("audio").getAsString());
            int selected=result.getAsJsonObject().has("mode")?result.getAsJsonObject().get("mode").getAsInt():16;
            try{audio.playMessage(id,bytes,selected,()->{});}catch(Exception error){notice.setText(R.string.chat_voice_failed);}finally{java.util.Arrays.fill(bytes,(byte)0);}
        });
    }
    @Override public void onRequestPermissionsResult(int request,String[] permissions,int[] results){
        super.onRequestPermissionsResult(request,permissions,results);
        if(request==81&&visible&&screen.equals("conversation")){notice.setText(results.length>0&&results[0]==android.content.pm.PackageManager.PERMISSION_GRANTED?R.string.chat_voice_hold:R.string.chat_voice_permission);}
    }
    private void sendMessage(String address,String text){
        if(text.trim().isEmpty()||text.getBytes(StandardCharsets.UTF_8).length>4096){notice.setText(R.string.chat_invalid_message);return;}
        job(()->{JsonElement result=chat.call("queue",args("address",address,"text",text));committed.text=text;return result;},saved->{
            if(draft.equals(text)){draft="";if(thread!=null)thread.composer.setText("");}committed.text=null;window.reset();revealLatestMessage=true;conversation();
        });
    }
    @Override public void onBackPressed(){clearVoice();if(!screen.equals("contacts")&&!screen.equals("welcome"))contacts();else super.onBackPressed();}
    private EditText input(LinearLayout parent, int hint, boolean multiline) {
        EditText edit = new EditText(this); TerminalUi.textStyle(edit, 16, TerminalUi.TEXT);
        edit.setHint(hint); edit.setHintTextColor(TerminalUi.MUTED);
        edit.setInputType(InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS |
            (multiline ? InputType.TYPE_TEXT_FLAG_MULTI_LINE : InputType.TYPE_TEXT_VARIATION_VISIBLE_PASSWORD));
        edit.setMinLines(multiline ? 3 : 2); edit.setMaxLines(6);
        edit.setSaveEnabled(false); // Never put drafts/public cards in Activity saved-state.
        if (android.os.Build.VERSION.SDK_INT >= 26) edit.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO);
        parent.addView(edit, new LinearLayout.LayoutParams(-1, -2)); return edit;
    }
    private interface Work { JsonElement run() throws Exception; }
    private boolean job(Work work, Consumer<JsonElement> success) {
        if (!visible || busy) return false;
        busy = true;
        final int expected = generation;
        WORKER.execute(() -> {
            JsonElement value = null; String error = null;
            try { value = work.run(); }
            catch (ChatLocalAndroid.ChatException failure) { error = failure.code; }
            catch (Exception failure) { error = "store_unavailable"; }
            final JsonElement result = value; final String code = error;
            runOnUiThread(() -> {
                if (!visible || generation != expected || isDestroyed()) return;
                busy = false;
                if (code == null) success.accept(result);
                else {
                    notice.setText(errorText(code));
                    if (code.equals("store_unavailable") || code.equals("busy"))
                        TerminalUi.button(content, R.string.chat_reopen, this::recreate);
                }
                // What the store changed while the person was held, and what a chooser of files brought.
                if(!reading&&ChatRuntime.storeChanges()!=shownChanges)refresh();
                pendingFiles();
            });
        });
        return true;
    }
    private static void enable(View view, boolean enabled) {
        view.setEnabled(enabled);
        if (view instanceof ViewGroup) for (int i=0; i<((ViewGroup)view).getChildCount(); i++) enable(((ViewGroup)view).getChildAt(i), enabled);
    }
    private static JsonObject args(String... pairs) {
        JsonObject result = new JsonObject();
        for (int i=0; i<pairs.length; i+=2) result.addProperty(pairs[i], pairs[i+1]); return result;
    }
    private static String shortAddress(String address) { return address.substring(0,8) + "…" + address.substring(address.length()-8); }
    private static String groups(String value) { return value.replaceAll("(.{4})(?!$)", "$1 "); }
    static int status(String value) {
        switch (value) {
            case "queued": return R.string.chat_queued;
            case "sending": return R.string.chat_sending;
            case "relayed": return R.string.chat_relayed;
            case "recipient_stored": return R.string.chat_recipient_stored;
            case "expired": return R.string.chat_expired;
            case "delivered": return R.string.chat_delivered;
            case "received": return R.string.chat_received;
            default: return R.string.chat_unknown;
        }
    }
    private static int errorText(String code) {
        switch (code) {
            case "invitation_required": return R.string.chat_invitation_required;
            case "enrollment_unavailable": return R.string.chat_enrollment_unavailable;
            case "invalid_input": return R.string.chat_invalid_input;
            case "invalid_audio": return R.string.chat_voice_invalid;
            case "own_contact": return R.string.chat_own_contact;
            case "message_not_saved": return R.string.chat_not_saved;
            case "contact_not_saved": return R.string.chat_contact_not_saved;
            default: return R.string.chat_storage_error;
        }
    }
}
