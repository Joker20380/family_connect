package com.familyconnect.app;

import android.app.AlertDialog;
import android.content.Context;
import android.graphics.Typeface;
import android.view.Gravity;
import android.view.View;
import android.widget.*;
import com.google.gson.*;
import java.text.DateFormat;
import java.util.Date;
import java.util.function.Consumer;

/** Conversation viewport: updates never replace the composer or steal its selection. */
final class ChatThreadView extends LinearLayout {
    final EditText composer;
    final ScrollView history;
    private final LinearLayout messages;
    private boolean foreground=true;
    private AlertDialog smileyDialog;
    private String rendered="";
    private android.view.ViewTreeObserver.OnGlobalLayoutListener pendingScroll;
    private boolean revealLatest;
    // Whether what is shown reaches the newest message. Only then does a list that stands at its end follow what arrives.
    private boolean live=true;
    Consumer<JsonObject> editMessage,playAudio;
    /** What a long press on a message opens, and what a tap on a file does. */
    Consumer<JsonObject> messageMenu,openFile;
    // What is on the screen: each message as it was drawn, its id and its bubble. A bubble whose message did not
    // change stays as it is when the conversation is shown again.
    private final java.util.List<String> drawn=new java.util.ArrayList<>(),idents=new java.util.ArrayList<>();
    private final java.util.List<View> bubbles=new java.util.ArrayList<>();
    private Runnable previous,next;
    private Button earlier,later;
    private TextView empty;
    final VoiceHoldButton voice;
    private final Button faces,submit,cancelVoice;
    private final TextView recordingInfo;
    private long recordingMillis;
    ChatAudio audio;
    Runnable preview;
    private final Button previewButton;
    ChatThreadView(Context c,String draft,Consumer<String> changed,Consumer<String> send){
        super(c);setOrientation(VERTICAL);
        history=new ScrollView(c);history.setFillViewport(true);
        messages=new LinearLayout(c);messages.setOrientation(VERTICAL);messages.setPadding(0,TerminalUi.dp(c,8),0,TerminalUi.dp(c,8));
        history.addView(messages,new ScrollView.LayoutParams(-1,-2));addView(history,new LayoutParams(-1,0,1));
        LinearLayout row=new LinearLayout(c);row.setGravity(Gravity.BOTTOM);row.setPadding(0,TerminalUi.dp(c,6),0,TerminalUi.dp(c,6));
        faces=small(c,"☺",c.getString(R.string.chat_smileys));row.addView(faces,new LayoutParams(TerminalUi.dp(c,48),TerminalUi.dp(c,52)));
        cancelVoice=small(c,"×",c.getString(R.string.chat_voice_cancel));cancelVoice.setVisibility(GONE);row.addView(cancelVoice,new LayoutParams(TerminalUi.dp(c,48),TerminalUi.dp(c,52)));
        previewButton=small(c,"▶",c.getString(R.string.voice_preview));previewButton.setVisibility(GONE);previewButton.setOnClickListener(view->{if(preview!=null)preview.run();});row.addView(previewButton,new LayoutParams(TerminalUi.dp(c,48),TerminalUi.dp(c,52)));
        composer=new EditText(c);TerminalUi.textStyle(composer,16,TerminalUi.TEXT);composer.setTypeface(Typeface.create("sans-serif",Typeface.NORMAL));
        composer.setHint(R.string.chat_message_hint);composer.setHintTextColor(TerminalUi.MUTED);composer.setMinLines(1);composer.setMaxLines(4);
        composer.setInputType(android.text.InputType.TYPE_CLASS_TEXT|android.text.InputType.TYPE_TEXT_FLAG_MULTI_LINE|android.text.InputType.TYPE_TEXT_FLAG_CAP_SENTENCES);
        composer.setSaveEnabled(false);composer.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO);composer.setMinHeight(TerminalUi.dp(c,52));
        composer.setText(draft);composer.setSelection(composer.length());row.addView(composer,new LayoutParams(0,-2,1));
        recordingInfo=new TextView(c);TerminalUi.textStyle(recordingInfo,12,TerminalUi.MINT);recordingInfo.setGravity(Gravity.CENTER_VERTICAL);recordingInfo.setMinHeight(TerminalUi.dp(c,52));recordingInfo.setMaxLines(2);recordingInfo.setVisibility(GONE);row.addView(recordingInfo,new LayoutParams(0,-2,1));
        voice=new VoiceHoldButton(c);
        submit=small(c,"➤",c.getString(R.string.chat_send));row.addView(submit,new LayoutParams(TerminalUi.dp(c,52),TerminalUi.dp(c,52)));
        submit.setVisibility(VISIBLE);voice.setVisibility(VISIBLE);submit.setEnabled(!draft.trim().isEmpty());submit.setOnClickListener(v->send.accept(composer.getText().toString()));
        composer.addTextChangedListener(new android.text.TextWatcher(){
            public void beforeTextChanged(CharSequence s,int start,int count,int after){}
            public void onTextChanged(CharSequence s,int start,int before,int count){changed.accept(s.toString());submit.setEnabled(!s.toString().trim().isEmpty());}
            public void afterTextChanged(android.text.Editable s){}
        });
        faces.setOnClickListener(v->showSmileys());addView(row,new LayoutParams(-1,-2));
        row.addView(voice,new LayoutParams(TerminalUi.dp(c,52),TerminalUi.dp(c,52)));
        cancelVoice.setOnClickListener(v->{if(voice.listener!=null)voice.listener.cancel();});
    }
    void recordingState(int state){
        voice.setState(state);boolean idle=state==VoiceHoldButton.IDLE;
        faces.setVisibility(idle?VISIBLE:GONE);composer.setVisibility(idle?VISIBLE:GONE);
        recordingInfo.setVisibility(idle?GONE:VISIBLE);
        cancelVoice.setVisibility(state==VoiceHoldButton.LOCKED||state==VoiceHoldButton.READY?VISIBLE:GONE);
        submit.setVisibility(idle?VISIBLE:GONE);
        previewButton.setVisibility(state==VoiceHoldButton.READY?VISIBLE:GONE);
        voice.setVisibility(VISIBLE);
        if(!idle)recordingElapsed(recordingMillis);
    }
    void recordingElapsed(long millis){
        recordingMillis=millis;String time=String.format(java.util.Locale.ROOT,"%d:%02d",millis/60000,(millis/1000)%60);
        int state=voice.state();
        int text=state==VoiceHoldButton.HOLDING?R.string.chat_voice_hold_status:state==VoiceHoldButton.LOCKED?R.string.chat_voice_locked_status:state==VoiceHoldButton.SENDING?R.string.chat_voice_sending:R.string.chat_voice_ready_status;
        recordingInfo.setText(getContext().getString(text,time));
    }
    static Button small(Context c,String text,String description){Button b=new Button(c);TerminalUi.actionStyle(b);b.setText(text);b.setContentDescription(description);b.setMinWidth(0);b.setMinimumWidth(0);b.setPadding(0,0,0,0);return b;}
    void insertSmiley(String token){int start=Math.max(0,composer.getSelectionStart()),end=Math.max(start,composer.getSelectionEnd());String before=start>0&&!Character.isWhitespace(composer.getText().charAt(start-1))?" ":"";String after=end<composer.length()&&!Character.isWhitespace(composer.getText().charAt(end))?" ":"";composer.getText().replace(start,end,before+token+after);composer.requestFocus();}
    private void showSmileys(){
        Context c=getContext();GridLayout grid=new GridLayout(c);grid.setColumnCount(5);int size=TerminalUi.dp(c,52);
        ScrollView scroll=new ScrollView(c);scroll.addView(grid);
        AlertDialog dialog=new AlertDialog.Builder(c).setView(scroll).setNegativeButton(android.R.string.cancel,null).create();
        for(ChatSmileys.Face face:ChatSmileys.FACES){
            ChatSmileyTextView item=new ChatSmileyTextView(c);TerminalUi.textStyle(item,22,TerminalUi.TEXT);item.setGravity(Gravity.CENTER);item.setMessage(face.token);item.setContentDescription(face.label+" "+face.token);
            item.setBackground(TerminalUi.frame(c,TerminalUi.SURFACE,TerminalUi.FRAME));item.setOnClickListener(v->{insertSmiley(face.token);dialog.dismiss();});grid.addView(item,new android.view.ViewGroup.LayoutParams(size,size));
        }
        smileyDialog=dialog;dialog.setOnDismissListener(d->{activate(grid,false);smileyDialog=null;});
        dialog.show();activate(grid,foreground);dialog.getWindow().setBackgroundDrawable(TerminalUi.frame(c,TerminalUi.BACKGROUND,TerminalUi.FRAME));
    }
    void setForeground(boolean active){active=active&&getContext().getSharedPreferences(FriendsActivity.class.getName(),Context.MODE_PRIVATE).getBoolean("motion",true)&&android.animation.ValueAnimator.areAnimatorsEnabled();foreground=active;if(smileyDialog!=null)activate(smileyDialog.getWindow().getDecorView(),active);for(int i=0;i<messages.getChildCount();i++)activate(messages.getChildAt(i),active);}
    @Override protected void onDetachedFromWindow(){if(smileyDialog!=null)smileyDialog.dismiss();clearPendingScroll();super.onDetachedFromWindow();}
    private void activate(View v,boolean active){if(v instanceof ChatSmileyTextView)((ChatSmileyTextView)v).setForegroundActive(active);if(v instanceof android.view.ViewGroup)for(int i=0;i<((android.view.ViewGroup)v).getChildCount();i++)activate(((android.view.ViewGroup)v).getChildAt(i),active);}
    void revealLatest(){revealLatest=true;}
    private void clearPendingScroll(){
        if(pendingScroll!=null&&history.getViewTreeObserver().isAlive())history.getViewTreeObserver().removeOnGlobalLayoutListener(pendingScroll);
        pendingScroll=null;
    }
    private void scrollAfterLayout(boolean bottom,int position,View anchor,int shift){
        clearPendingScroll();
        pendingScroll=()->{clearPendingScroll();history.scrollTo(0,bottom?messages.getHeight():anchor!=null&&anchor.getParent()==messages?anchor.getTop()-shift:position);};
        history.getViewTreeObserver().addOnGlobalLayoutListener(pendingScroll);
        history.requestLayout();
    }
    /** ``offset`` above 0 says that there are earlier messages, a ``next_offset`` that there are later ones. */
    void show(JsonObject data,Runnable previous,Runnable next){
        this.previous=previous;this.next=next;
        String signature=data.toString();if(signature.equals(rendered)){if(revealLatest){revealLatest=false;scrollAfterLayout(true,0,null,0);}return;}
        // After "Next 50" the person reads on from where they were: the list does not jump to its new end.
        boolean bottom=revealLatest||rendered.isEmpty()||(live&&!history.canScrollVertically(1));revealLatest=false;int position=history.getScrollY();rendered=signature;
        live=data.get("next_offset").isJsonNull();
        // The message at the top of what is seen stays where it is, whatever is added or taken away around it.
        String held=null;int shift=0;
        for(int i=0;i<bubbles.size();i++){View bubble=bubbles.get(i);if(bubble.getBottom()>position){held=idents.get(i);shift=bubble.getTop()-position;break;}}
        java.util.Map<String,java.util.ArrayDeque<View>> kept=new java.util.HashMap<>();
        for(int i=0;i<bubbles.size();i++)kept.computeIfAbsent(drawn.get(i),key->new java.util.ArrayDeque<>()).add(bubbles.get(i));
        drawn.clear();idents.clear();bubbles.clear();
        java.util.List<View> wanted=new java.util.ArrayList<>();View anchor=null;
        JsonArray list=data.getAsJsonArray("messages");
        if(data.get("offset").getAsInt()>0){if(earlier==null)earlier=pager(R.string.chat_previous,()->{if(this.previous!=null)this.previous.run();});wanted.add(earlier);}
        for(JsonElement entry:list){
            JsonObject message=entry.getAsJsonObject();String key=message.toString(),ident=message.has("id")?message.get("id").getAsString():null;
            java.util.ArrayDeque<View> same=kept.get(key);
            View bubble=same==null||same.isEmpty()?bubble(message):same.poll();
            drawn.add(key);idents.add(ident);bubbles.add(bubble);wanted.add(bubble);
            if(held!=null&&held.equals(ident))anchor=bubble;
        }
        if(list.isEmpty()){if(empty==null){empty=TerminalUi.label(messages,getContext().getString(R.string.chat_no_messages),14,TerminalUi.MUTED);messages.removeView(empty);}wanted.add(empty);}
        if(!data.get("next_offset").isJsonNull()){if(later==null)later=pager(R.string.chat_next,()->{if(this.next!=null)this.next.run();});wanted.add(later);}
        place(wanted);
        scrollAfterLayout(bottom,position,anchor,shift);
    }
    private Button pager(int text,Runnable action){Button button=TerminalUi.button(messages,text,action);messages.removeView(button);return button;}
    /** Makes the list hold exactly these views in this order. A view that stays is not touched: a selection in
     * its text, its animation and the place of the voice player go on. */
    private void place(java.util.List<View> wanted){
        java.util.Set<View> staying=java.util.Collections.newSetFromMap(new java.util.IdentityHashMap<>());staying.addAll(wanted);
        for(int i=messages.getChildCount()-1;i>=0;i--)if(!staying.contains(messages.getChildAt(i)))messages.removeViewAt(i);
        for(int i=0;i<wanted.size();i++){
            View view=wanted.get(i);
            if(i<messages.getChildCount()&&messages.getChildAt(i)==view)continue;
            if(view.getParent()==messages)messages.removeView(view);
            messages.addView(view,i);
        }
    }
    private View bubble(JsonObject message){
        Context c=getContext();boolean outgoing=message.get("outgoing").getAsBoolean();
        String kind=message.has("kind")?message.get("kind").getAsString():"text";
        LinearLayout bubble=new LinearLayout(c);bubble.setOrientation(VERTICAL);int pad=TerminalUi.dp(c,10);bubble.setPadding(pad,pad,pad,pad);
        bubble.setBackground(TerminalUi.frame(c,outgoing?0xff1b3430:TerminalUi.SURFACE,outgoing?TerminalUi.FRAME:0xff29453f));
        LayoutParams bp=new LayoutParams(-1,-2);bp.topMargin=TerminalUi.dp(c,6);if(outgoing)bp.leftMargin=TerminalUi.dp(c,38);else bp.rightMargin=TerminalUi.dp(c,38);bubble.setLayoutParams(bp);
        // A long press opens what can be done with the message. Where nobody gave such a list, a long press on
        // one's own text opens it for editing and one on a contact's text selects it.
        View.OnLongClickListener held=v->{
            if(messageMenu!=null){messageMenu.accept(message);return true;}
            if(!outgoing||kind.equals("audio"))return false;
            if(editMessage!=null)editMessage.accept(message);
            return true;
        };
        bubble.setOnLongClickListener(held);
        if(kind.equals("audio")){
            ChatVoiceView player=new ChatVoiceView(c,message.get("id").getAsString(),message.get("duration_ms").getAsInt(),audio,
                ()->{if(playAudio!=null)playAudio.accept(message);});
            player.setOnLongClickListener(held);bubble.addView(player,new LayoutParams(-1,-2));
        }else{
            String body=message.has("text")?message.get("text").getAsString():"";
            if(kind.equals("file")){
                String name=message.get("name").getAsString();
                TextView file=new TextView(c);TerminalUi.textStyle(file,16,TerminalUi.MINT);file.setMinHeight(TerminalUi.dp(c,48));file.setGravity(Gravity.CENTER_VERTICAL);
                file.setText(c.getString(R.string.chat_file_line,name,ChatFiles.size(message.get("size").getAsLong(),c.getString(R.string.chat_size_bytes),c.getString(R.string.chat_size_kilobytes),c.getResources().getConfiguration().getLocales().get(0))));
                file.setContentDescription(c.getString(R.string.chat_file_save)+": "+name);
                file.setOnClickListener(v->{if(openFile!=null)openFile.accept(message);});file.setOnLongClickListener(held);
                bubble.addView(file,new LayoutParams(-1,-2));
            }
            if(!kind.equals("file")||!body.isEmpty()){
                ChatSmileyTextView text=new ChatSmileyTextView(c);TerminalUi.textStyle(text,17,TerminalUi.TEXT);text.setMinHeight(TerminalUi.dp(c,48));text.setTypeface(Typeface.create("sans-serif",Typeface.NORMAL));text.setMessage(body);text.setTextIsSelectable(true);text.setForegroundActive(foreground);
                text.setOnLongClickListener(held);bubble.addView(text,new LayoutParams(-1,-2));
            }
        }
        String timestamp=DateFormat.getDateTimeInstance(DateFormat.SHORT,DateFormat.SHORT).format(new Date((long)(message.get("timestamp").getAsDouble()*1000)));
        // A message that waits for the contact's application to be updated says so in place of its status.
        TextView meta=new TextView(c);TerminalUi.textStyle(meta,12,TerminalUi.MUTED);meta.setGravity(Gravity.END);meta.setText(timestamp+(message.has("edited")?" · "+c.getString(R.string.notice_edited):"")+(outgoing?" · "+c.getString(message.has("hold")?R.string.chat_hold_update:ChatActivity.status(message.get("status").getAsString())):""));bubble.addView(meta);
        return bubble;
    }
}
