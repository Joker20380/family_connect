package com.familyconnect.app;

import android.content.Context;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.drawable.GradientDrawable;
import android.view.Gravity;
import android.view.View;
import android.view.accessibility.AccessibilityNodeInfo;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.RadioButton;
import android.widget.Switch;
import android.widget.TextView;
import java.util.ArrayList;
import java.util.List;
import java.util.function.IntConsumer;

/** Lists inside a thin frame: a row has a name, one line about it and, at its side, a lamp, an arrow, a link or a switch that says what a tap does. */
final class Rows {
    /** A thin frame of a page, with thin lines between the things in it. */
    static LinearLayout frame(LinearLayout column){return frame(column,TerminalUi.SURFACE,TerminalUi.FRAME);}
    static LinearLayout frame(LinearLayout column,int fill,int edge){
        Context context=column.getContext();LinearLayout frame=list(context);frame.setBackground(TerminalUi.frame(context,fill,edge));int line=Math.max(1,TerminalUi.dp(context,1));frame.setPadding(line,line,line,line);
        LinearLayout.LayoutParams place=new LinearLayout.LayoutParams(-1,-2);place.bottomMargin=TerminalUi.dp(context,8);column.addView(frame,place);return frame;
    }
    /** The line around a frame: amber when something in it asks for attention. */
    static void edge(View frame,boolean asks){frame.setBackground(TerminalUi.frame(frame.getContext(),TerminalUi.SURFACE,asks?TerminalUi.AMBER:TerminalUi.FRAME));}
    /** What the rows below it are about. */
    static TextView heading(LinearLayout frame,int title){return heading(frame,frame.getContext().getString(title));}
    static TextView heading(LinearLayout frame,CharSequence title){
        TextView heading=say(frame,title,12,TerminalUi.AMBER,12,8);if(android.os.Build.VERSION.SDK_INT>=28)heading.setAccessibilityHeading(true);return heading;
    }
    /** A part of a frame that is not a row, with space around it. */
    static LinearLayout pad(LinearLayout frame,float above,float below){
        Context context=frame.getContext();LinearLayout pad=new LinearLayout(context);pad.setOrientation(LinearLayout.VERTICAL);int side=TerminalUi.dp(context,14);
        pad.setPadding(side,TerminalUi.dp(context,above),side,TerminalUi.dp(context,below));frame.addView(pad,new LinearLayout.LayoutParams(-1,-2));return pad;
    }
    /** What the words and buttons in such a part are about. */
    static TextView title(LinearLayout pad,int words){TextView title=line(pad,12,TerminalUi.AMBER,0);title.setText(words);if(android.os.Build.VERSION.SDK_INT>=28)title.setAccessibilityHeading(true);return title;}
    /** Words in such a part, one text below another. */
    static TextView line(LinearLayout pad,float size,int ink,float above){
        TextView text=TerminalUi.text(pad.getContext(),size,ink);text.setLineSpacing(0,1.2f);LinearLayout.LayoutParams place=new LinearLayout.LayoutParams(-1,-2);place.topMargin=TerminalUi.dp(pad.getContext(),above);pad.addView(text,place);return text;
    }
    /** Large thin letters for the one thing that matters most on a page. */
    static TextView hero(Context context,float size){
        TextView hero=new TerminalUi.FitText(context);TerminalUi.textStyle(hero,size,TerminalUi.TEXT);hero.setTypeface(android.graphics.Typeface.create("sans-serif-light",android.graphics.Typeface.NORMAL));hero.setIncludeFontPadding(false);hero.setLineSpacing(0,1.05f);return hero;
    }
    /** Writes only what has changed: a page asks twice a second. */
    static void set(TextView view,CharSequence words){if(!android.text.TextUtils.equals(words,view.getText()))view.setText(words);}
    static void set(TextView view,CharSequence words,int ink){set(view,words);if(view.getCurrentTextColor()!=ink)view.setTextColor(ink);}
    /** Plain words in a frame, with their own space above and below. */
    static TextView say(LinearLayout frame,CharSequence words,float size,int ink,float above,float below){
        Context context=frame.getContext();TextView text=TerminalUi.text(context,size,ink);text.setText(words);text.setLineSpacing(0,1.2f);int side=TerminalUi.dp(context,14);text.setPadding(side,TerminalUi.dp(context,above),side,TerminalUi.dp(context,below));frame.addView(text,new LinearLayout.LayoutParams(-1,-2));return text;
    }
    /** A button in a frame; the filled one is the main thing to do on a page. */
    static Button button(LinearLayout parent,int text,int ink,boolean filled,Runnable action){
        Button button=new Button(parent.getContext());button.setText(text);TerminalUi.outline(button,ink,filled?TerminalUi.FILL:Color.TRANSPARENT);button.setOnClickListener(view->action.run());parent.addView(button,new LinearLayout.LayoutParams(-1,-2));return button;
    }
    /** A button that copies a text; for a moment it says itself that this is done. */
    static Button copy(LinearLayout parent,int text,boolean filled,String label,java.util.function.Supplier<String> value){
        Context context=parent.getContext();Button button=button(parent,text,TerminalUi.MINT,filled,()->{});button.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);Runnable back=()->button.setText(text);
        button.setOnClickListener(view->{
            String words=value.get();if(words==null)return;
            context.getSystemService(android.content.ClipboardManager.class).setPrimaryClip(android.content.ClipData.newPlainText(label,words));
            button.setText(R.string.help_copied);button.removeCallbacks(back);button.postDelayed(back,2600);
        });
        return button;
    }
    /** Rows with thin lines between them. */
    static LinearLayout list(Context context){
        LinearLayout list=new LinearLayout(context);list.setOrientation(LinearLayout.VERTICAL);
        GradientDrawable divider=new GradientDrawable();divider.setColor(TerminalUi.LINE);divider.setSize(1,Math.max(1,TerminalUi.dp(context,1)));
        list.setDividerDrawable(divider);list.setShowDividers(LinearLayout.SHOW_DIVIDER_MIDDLE);return list;
    }
    static LinearLayout row(Context context,float least){
        LinearLayout row=new LinearLayout(context);prepare(row,least);return row;
    }
    static void prepare(LinearLayout row,float least){
        Context context=row.getContext();int side=TerminalUi.dp(context,14),air=TerminalUi.dp(context,8);
        row.removeAllViews();row.setGravity(Gravity.CENTER_VERTICAL);row.setMinimumHeight(TerminalUi.dp(context,least));row.setPadding(side,air,side,air);
    }
    /** The place for the name and, below it, for one line about it. */
    static LinearLayout words(LinearLayout row){
        LinearLayout words=new LinearLayout(row.getContext());words.setOrientation(LinearLayout.VERTICAL);row.addView(words,new LinearLayout.LayoutParams(0,-2,1));return words;
    }
    static TextView name(LinearLayout words,CharSequence text,int ink){
        TextView name=TerminalUi.whole(words.getContext(),text,14.5f,ink);name.setLineSpacing(0,1.1f);words.addView(name);return name;
    }
    static TextView note(LinearLayout words,CharSequence text,int ink){
        TextView note=TerminalUi.text(words.getContext(),12,ink);note.setText(text);note.setLineSpacing(0,1.15f);
        LinearLayout.LayoutParams place=new LinearLayout.LayoutParams(-1,-2);place.topMargin=TerminalUi.dp(words.getContext(),2);words.addView(note,place);return note;
    }
    /** A row that only tells something. Returns the place for what is known. */
    static TextView fact(LinearLayout list,int name){
        LinearLayout row=row(list.getContext(),54),words=words(row);name(words,list.getContext().getString(name),TerminalUi.TEXT);TextView value=note(words,"",TerminalUi.MUTED);list.addView(row);return value;
    }
    /** A row that leads further. Returns the place for the line under the name. */
    static TextView way(LinearLayout list,int name,Runnable action){
        TextView note=fact(list,name);LinearLayout row=rowOf(note);next(row);press(row,action);return note;
    }
    /** A row with a switch at its end. Returns the place for the line under the name. */
    static TextView flip(LinearLayout list,int name,Knob knob,Runnable action){
        TextView note=fact(list,name);LinearLayout row=rowOf(note);LinearLayout.LayoutParams place=new LinearLayout.LayoutParams(-2,-2);place.leftMargin=TerminalUi.dp(list.getContext(),13);row.addView(knob,place);flip(row,knob,action);return note;
    }
    /** The row in which a name or a line stands. */
    static LinearLayout rowOf(TextView words){return (LinearLayout)words.getParent().getParent();}
    /** The name above such a line. */
    static TextView nameOf(TextView note){return (TextView)((LinearLayout)note.getParent()).getChildAt(0);}
    /** A sign before the words of a row that is ready. */
    static void lead(LinearLayout row,int drawable,int ink,float size,float gap){ImageView icon=icon(row,drawable,ink,size,gap);row.removeView(icon);row.addView(icon,0);}
    /** The lamp burns beside the chosen one. */
    static View lamp(LinearLayout row,boolean chosen,float width,float gap){
        Context context=row.getContext();FrameLayout lamp=new FrameLayout(context);
        for(int part=0;part<2;part++){
            ImageView image=new ImageView(context);image.setImageResource(part==0?R.drawable.ic_lamp:R.drawable.ic_lamp_on);if(part==1)image.setTag("server_selected");lamp.addView(image,new FrameLayout.LayoutParams(-1,-1));
        }
        light(lamp,chosen);lamp.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS);
        LinearLayout.LayoutParams place=new LinearLayout.LayoutParams(TerminalUi.dp(context,width),TerminalUi.dp(context,width*1.1f));place.rightMargin=TerminalUi.dp(context,gap);row.addView(lamp,place);return lamp;
    }
    private static void light(FrameLayout lamp,boolean chosen){
        for(int part=0;part<2;part++)((ImageView)lamp.getChildAt(part)).setColorFilter(chosen?TerminalUi.MINT:TerminalUi.FRAME);
        lamp.getChildAt(1).setVisibility(chosen?View.VISIBLE:View.INVISIBLE);
    }
    /** The arrow at the end of a row: a tap leads to another screen or opens a window. */
    static void next(LinearLayout row){
        ImageView arrow=icon(row,R.drawable.ic_next,TerminalUi.MINT,16,0);((LinearLayout.LayoutParams)arrow.getLayoutParams()).leftMargin=TerminalUi.dp(row.getContext(),10);
    }
    /** An underlined word at the end of a row: it names what a tap on the row does. The words of the row must be in it already. */
    static TextView link(LinearLayout row,int text){
        Context context=row.getContext();TextView link=TerminalUi.text(context,13,TerminalUi.MINT);link.setText(text);link.setPaintFlags(link.getPaintFlags()|Paint.UNDERLINE_TEXT_FLAG);
        // Large letters need the whole width of the row for the words, so the link stands under them.
        LinearLayout.LayoutParams place=new LinearLayout.LayoutParams(-2,-2);boolean below=TerminalUi.large(context);if(below)place.topMargin=TerminalUi.dp(context,6);else place.leftMargin=TerminalUi.dp(context,10);
        (below?(LinearLayout)row.getChildAt(row.getChildCount()-1):row).addView(link,place);return link;
    }
    static ImageView icon(LinearLayout row,int drawable,int ink,float size,float gap){
        Context context=row.getContext();ImageView icon=new ImageView(context);icon.setImageResource(drawable);icon.setColorFilter(ink);icon.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        LinearLayout.LayoutParams place=new LinearLayout.LayoutParams(TerminalUi.dp(context,size),TerminalUi.dp(context,size));place.rightMargin=TerminalUi.dp(context,gap);row.addView(icon,place);return icon;
    }
    static void press(View row,Runnable action){
        row.setBackground(TerminalUi.ripple(null));row.setFocusable(true);row.setOnClickListener(view->action.run());
    }
    /** The chosen row has a ground of its own. TalkBack calls the row one of several and says whether it is the chosen one. */
    static void choice(View row,boolean chosen,Runnable action){
        press(row,action);ground(row,chosen);speak(row,RadioButton.class,()->chosen);
    }
    private static void ground(View row,boolean chosen){row.setBackground(TerminalUi.ripple(chosen?new android.graphics.drawable.ColorDrawable(TerminalUi.CHOSEN):null));}
    /** TalkBack calls the whole row one switch. */
    static void flip(View row,Knob knob,Runnable action){press(row,action);speak(row,Switch.class,knob::on);}
    private static void speak(View row,Class<?> kind,java.util.function.BooleanSupplier on){
        row.setAccessibilityDelegate(new View.AccessibilityDelegate(){
            @Override public void onInitializeAccessibilityNodeInfo(View host,AccessibilityNodeInfo info){
                super.onInitializeAccessibilityNodeInfo(host,info);info.setClassName(kind.getName());info.setCheckable(true);info.setChecked(on.getAsBoolean());
            }
        });
    }

    /** Several rows of which one is chosen: the lamp moves to it without building the list anew. */
    static final class Choice {
        private final LinearLayout list;private final IntConsumer action;private final List<LinearLayout> rows=new ArrayList<>();
        private int chosen=-1;
        Choice(LinearLayout list,IntConsumer action){this.list=list;this.action=action;}
        /** note: null when the name says everything. */
        LinearLayout add(CharSequence name,CharSequence note){
            int index=rows.size();LinearLayout row=row(list.getContext(),54);lamp(row,false,20,13);LinearLayout words=words(row);name(words,name,TerminalUi.TEXT);if(note!=null)note(words,note,TerminalUi.MUTED);
            press(row,()->action.accept(index));speak(row,RadioButton.class,()->chosen==index);rows.add(row);list.addView(row);return row;
        }
        void choose(int index){
            chosen=index;
            for(int at=0;at<rows.size();at++){LinearLayout row=rows.get(at);light((FrameLayout)row.getChildAt(0),at==index);ground(row,at==index);}
        }
        /** While nothing may be changed, the rows are pale and a tap does nothing. */
        void enable(boolean value){for(int at=0;at<rows.size();at++){View row=rows.get(at);row.setEnabled(value);row.setAlpha(value||at==chosen?1:.55f);}}
    }
}
