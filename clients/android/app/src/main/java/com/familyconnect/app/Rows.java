package com.familyconnect.app;

import android.content.Context;
import android.graphics.drawable.GradientDrawable;
import android.view.Gravity;
import android.view.View;
import android.view.accessibility.AccessibilityNodeInfo;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;

/** Lists inside a thin frame: a row has a name, one line about it and, when it is one of several to choose from, a lamp. */
final class Rows {
    /** Rows with thin lines between them. */
    static LinearLayout list(Context context){return list(context,TerminalUi.LINE);}
    static LinearLayout list(Context context,int line){
        LinearLayout list=new LinearLayout(context);list.setOrientation(LinearLayout.VERTICAL);
        GradientDrawable divider=new GradientDrawable();divider.setColor(line);divider.setSize(1,Math.max(1,TerminalUi.dp(context,1)));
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
        TextView name=TerminalUi.text(words.getContext(),14.5f,ink);name.setText(text);name.setLineSpacing(0,1.1f);words.addView(name);return name;
    }
    static TextView note(LinearLayout words,CharSequence text,int ink){
        TextView note=TerminalUi.text(words.getContext(),12,ink);note.setText(text);note.setLineSpacing(0,1.15f);
        LinearLayout.LayoutParams place=new LinearLayout.LayoutParams(-1,-2);place.topMargin=TerminalUi.dp(words.getContext(),2);words.addView(note,place);return note;
    }
    /** The lamp burns beside the chosen one. */
    static View lamp(LinearLayout row,boolean chosen,float width,float gap){
        Context context=row.getContext();FrameLayout lamp=new FrameLayout(context);
        for(int part=0;part<2;part++){
            ImageView image=new ImageView(context);image.setImageResource(part==0?R.drawable.ic_lamp:R.drawable.ic_lamp_on);image.setColorFilter(chosen?TerminalUi.AMBER:TerminalUi.FRAME);
            if(part==1){image.setTag("server_selected");image.setVisibility(chosen?View.VISIBLE:View.INVISIBLE);}
            lamp.addView(image,new FrameLayout.LayoutParams(-1,-1));
        }
        lamp.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS);
        LinearLayout.LayoutParams place=new LinearLayout.LayoutParams(TerminalUi.dp(context,width),TerminalUi.dp(context,width*1.1f));place.rightMargin=TerminalUi.dp(context,gap);row.addView(lamp,place);return lamp;
    }
    static ImageView icon(LinearLayout row,int drawable,int ink,float size,float gap){
        Context context=row.getContext();ImageView icon=new ImageView(context);icon.setImageResource(drawable);icon.setColorFilter(ink);icon.setImportantForAccessibility(View.IMPORTANT_FOR_ACCESSIBILITY_NO);
        LinearLayout.LayoutParams place=new LinearLayout.LayoutParams(TerminalUi.dp(context,size),TerminalUi.dp(context,size));place.rightMargin=TerminalUi.dp(context,gap);row.addView(icon,place);return icon;
    }
    static void press(View row,Runnable action){
        row.setBackground(TerminalUi.ripple(null));row.setFocusable(true);row.setOnClickListener(view->action.run());
    }
    /** TalkBack calls the row one of several and says whether it is the chosen one. */
    static void choice(View row,boolean chosen,Runnable action){
        press(row,action);
        row.setAccessibilityDelegate(new View.AccessibilityDelegate(){
            @Override public void onInitializeAccessibilityNodeInfo(View host,AccessibilityNodeInfo info){
                super.onInitializeAccessibilityNodeInfo(host,info);info.setClassName(android.widget.RadioButton.class.getName());info.setCheckable(true);info.setChecked(chosen);
            }
        });
    }
}
