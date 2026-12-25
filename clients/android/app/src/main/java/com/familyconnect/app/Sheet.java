package com.familyconnect.app;

import android.app.Activity;
import android.app.Dialog;
import android.graphics.Color;
import android.graphics.drawable.ColorDrawable;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.LayerDrawable;
import android.view.Gravity;
import android.view.View;
import android.view.Window;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.ImageButton;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

/** A window over the screen. It stands at the bottom or, on a phone on its side, at the right; Back and a tap beside it close it. */
final class Sheet extends Dialog {
    private final Activity activity;private final LinearLayout body;private int buttons;

    Sheet(Activity activity,CharSequence title,CharSequence lead){
        super(activity,android.R.style.Theme_DeviceDefault_Dialog_NoActionBar);this.activity=activity;
        setTitle(title);setCanceledOnTouchOutside(true);
        body=new LinearLayout(activity);body.setOrientation(LinearLayout.VERTICAL);body.setPadding(0,dp(6),0,dp(16));
        LinearLayout top=new LinearLayout(activity);top.setPadding(dp(14),0,dp(4),dp(10));body.addView(top);
        LinearLayout words=new LinearLayout(activity);words.setOrientation(LinearLayout.VERTICAL);words.setPadding(0,dp(9),0,0);top.addView(words,new LinearLayout.LayoutParams(0,-2,1));
        TextView name=TerminalUi.text(activity,17,TerminalUi.AMBER);name.setText(title);name.setLineSpacing(0,1.1f);if(android.os.Build.VERSION.SDK_INT>=28)name.setAccessibilityHeading(true);words.addView(name);
        if(lead.length()>0)((LinearLayout.LayoutParams)Rows.note(words,lead,TerminalUi.MUTED).getLayoutParams()).topMargin=dp(4);
        ImageButton close=new ImageButton(activity);close.setImageResource(R.drawable.ic_close);close.setColorFilter(TerminalUi.MUTED);close.setBackground(TerminalUi.ripple(null));
        close.setContentDescription(activity.getString(R.string.sheet_close));close.setOnClickListener(view->dismiss());top.addView(close,new LinearLayout.LayoutParams(dp(48),dp(48)));
        ScrollView scroll=new ScrollView(activity);scroll.setVerticalScrollBarEnabled(false);scroll.addView(body);setContentView(scroll);
        boolean aside=TerminalUi.aside(activity);int line=Math.max(1,dp(1)),room=activity.getResources().getDisplayMetrics().widthPixels-dp(24);
        LayerDrawable frame=new LayerDrawable(new Drawable[]{TerminalUi.frame(activity,TerminalUi.SURFACE,TerminalUi.FRAME),new ColorDrawable(TerminalUi.AMBER)});
        if(aside){frame.setLayerWidth(1,line);frame.setLayerGravity(1,Gravity.START|Gravity.FILL_VERTICAL);}else{frame.setLayerHeight(1,line);frame.setLayerGravity(1,Gravity.TOP|Gravity.FILL_HORIZONTAL);}
        scroll.setBackground(frame);scroll.setPadding(line,line,line,line);
        Window window=getWindow();window.addFlags(WindowManager.LayoutParams.FLAG_SECURE|WindowManager.LayoutParams.FLAG_DIM_BEHIND);window.setDimAmount(.78f);window.setBackgroundDrawable(new ColorDrawable(Color.TRANSPARENT));
        window.setGravity(aside?Gravity.END|Gravity.CENTER_VERTICAL:Gravity.BOTTOM|Gravity.CENTER_HORIZONTAL);if(aside){WindowManager.LayoutParams place=window.getAttributes();place.x=dp(12);window.setAttributes(place);}
        window.setLayout(Math.min(room,dp(aside?440:560)),aside?-1:-2);if(!TerminalUi.moves(activity))window.setWindowAnimations(0);
    }
    private int dp(float value){return TerminalUi.dp(activity,value);}
    /** A list to choose from. */
    LinearLayout rows(){
        LinearLayout rows=Rows.list(activity);rows.setShowDividers(LinearLayout.SHOW_DIVIDER_BEGINNING|LinearLayout.SHOW_DIVIDER_MIDDLE|LinearLayout.SHOW_DIVIDER_END);body.addView(rows,new LinearLayout.LayoutParams(-1,-2));return rows;
    }
    /** A name and what is known about it. */
    void line(LinearLayout rows,int name,CharSequence value){
        LinearLayout line=new LinearLayout(activity);line.setPadding(dp(14),dp(9),dp(14),dp(9));boolean large=TerminalUi.large(activity);line.setOrientation(large?LinearLayout.VERTICAL:LinearLayout.HORIZONTAL);
        TextView left=TerminalUi.text(activity,13,TerminalUi.MUTED),right=TerminalUi.text(activity,13,TerminalUi.TEXT);left.setText(name);right.setText(value);right.setLineSpacing(0,1.1f);
        line.addView(left);LinearLayout.LayoutParams place=large?new LinearLayout.LayoutParams(-1,-2):new LinearLayout.LayoutParams(0,-2,1);if(large)place.topMargin=dp(2);else{place.leftMargin=dp(14);right.setGravity(Gravity.END);}
        line.addView(right,place);rows.addView(line);
    }
    Button button(int text,boolean main,Runnable action){
        Button button=new Button(activity);button.setText(text);TerminalUi.outline(button,main?TerminalUi.AMBER:TerminalUi.TEXT,main?0xff1a1d12:Color.TRANSPARENT);
        button.setOnClickListener(view->{dismiss();action.run();});
        LinearLayout.LayoutParams place=new LinearLayout.LayoutParams(-1,-2);place.leftMargin=place.rightMargin=dp(14);place.topMargin=dp(buttons++==0?16:10);body.addView(button,place);return button;
    }
}
