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
    private final Activity activity;private final LinearLayout body;private int buttons,paragraphs;

    Sheet(Activity activity,CharSequence title,CharSequence lead){
        super(activity,android.R.style.Theme_DeviceDefault_Dialog_NoActionBar);this.activity=activity;
        setTitle(title);setCanceledOnTouchOutside(true);
        body=new LinearLayout(activity);body.setOrientation(LinearLayout.VERTICAL);body.setPadding(0,dp(6),0,dp(16));
        LinearLayout top=new LinearLayout(activity);top.setPadding(dp(14),0,dp(4),dp(10));body.addView(top);
        LinearLayout words=new LinearLayout(activity);words.setOrientation(LinearLayout.VERTICAL);words.setPadding(0,dp(9),0,0);top.addView(words,new LinearLayout.LayoutParams(0,-2,1));
        TextView name=TerminalUi.whole(activity,title,17,TerminalUi.AMBER);name.setLineSpacing(0,1.1f);if(android.os.Build.VERSION.SDK_INT>=28)name.setAccessibilityHeading(true);words.addView(name);
        if(lead.length()>0)((LinearLayout.LayoutParams)Rows.note(words,lead,TerminalUi.MUTED).getLayoutParams()).topMargin=dp(4);
        ImageButton close=new ImageButton(activity);close.setImageResource(R.drawable.ic_close);close.setColorFilter(TerminalUi.MUTED);close.setBackground(TerminalUi.ripple(null));
        close.setContentDescription(activity.getString(R.string.sheet_close));close.setOnClickListener(view->dismiss());top.addView(close,new LinearLayout.LayoutParams(dp(48),dp(48)));
        ScrollView scroll=new ScrollView(activity);scroll.setVerticalScrollBarEnabled(false);scroll.addView(body);setContentView(scroll);
        boolean aside=TerminalUi.aside(activity);int line=Math.max(1,dp(1)),room=dp(activity.getResources().getConfiguration().screenWidthDp-24);
        LayerDrawable frame=new LayerDrawable(new Drawable[]{TerminalUi.frame(activity,TerminalUi.SURFACE,TerminalUi.FRAME),new ColorDrawable(TerminalUi.AMBER)});
        if(aside){frame.setLayerWidth(1,line);frame.setLayerGravity(1,Gravity.START|Gravity.FILL_VERTICAL);}else{frame.setLayerHeight(1,line);frame.setLayerGravity(1,Gravity.TOP|Gravity.FILL_HORIZONTAL);}
        scroll.setBackground(frame);scroll.setPadding(line,line,line,line);
        Window window=getWindow();window.addFlags(WindowManager.LayoutParams.FLAG_SECURE|WindowManager.LayoutParams.FLAG_DIM_BEHIND);window.setDimAmount(.8f);window.setBackgroundDrawable(new ColorDrawable(Color.TRANSPARENT));
        window.setGravity(aside?Gravity.END|Gravity.CENTER_VERTICAL:Gravity.BOTTOM|Gravity.CENTER_HORIZONTAL);if(aside){WindowManager.LayoutParams place=window.getAttributes();place.x=dp(12);window.setAttributes(place);}
        window.setLayout(Math.min(room,dp(aside?440:560)),aside?-1:-2);if(!TerminalUi.moves(activity))window.setWindowAnimations(0);
    }
    private int dp(float value){return TerminalUi.dp(activity,value);}
    /** A list to choose from. */
    LinearLayout rows(){
        LinearLayout rows=Rows.list(activity);rows.setShowDividers(LinearLayout.SHOW_DIVIDER_BEGINNING|LinearLayout.SHOW_DIVIDER_MIDDLE|LinearLayout.SHOW_DIVIDER_END);body.addView(rows,new LinearLayout.LayoutParams(-1,-2));return rows;
    }
    /** Plain words, one paragraph below another. */
    TextView say(CharSequence words){
        TextView text=Rows.line(body,13,TerminalUi.TEXT,paragraphs++==0?0:10);text.setText(words);text.setLineSpacing(0,1.25f);LinearLayout.LayoutParams place=(LinearLayout.LayoutParams)text.getLayoutParams();place.leftMargin=place.rightMargin=dp(14);return text;
    }
    /** A name and what is known about it. */
    void line(LinearLayout rows,int name,CharSequence value){
        TextView left=TerminalUi.text(activity,13,TerminalUi.MUTED),right=TerminalUi.text(activity,13,TerminalUi.TEXT);left.setText(name);right.setText(value);pair(rows,left,right);
    }
    /** A step and what has become of it. The sign before its name says the same as the colour. more: what only specialists read, or nothing. */
    void step(LinearLayout rows,Sign.Shape sign,int ink,CharSequence name,CharSequence value,CharSequence more){
        TextView left=TerminalUi.text(activity,13,TerminalUi.TEXT),right=TerminalUi.text(activity,12,ink);left.setText(name);Sign.before(left,sign,ink);left.setTextColor(TerminalUi.TEXT);right.setText(value);LinearLayout line=pair(rows,left,right);
        if(more.length()==0)return;
        // The details stand below both words, in line with the name.
        LinearLayout step=new LinearLayout(activity);step.setOrientation(LinearLayout.VERTICAL);rows.removeView(line);line.setPadding(line.getPaddingLeft(),line.getPaddingTop(),line.getPaddingRight(),0);step.addView(line);
        TextView details=TerminalUi.text(activity,11,TerminalUi.MUTED);details.setText(more);details.setLineSpacing(0,1.2f);details.setPadding(dp(30),dp(3),dp(14),dp(9));step.addView(details);rows.addView(step);
    }
    private LinearLayout pair(LinearLayout rows,TextView left,TextView right){
        LinearLayout line=new Pair(activity,left,right);line.setPadding(dp(14),dp(9),dp(14),dp(9));right.setLineSpacing(0,1.1f);rows.addView(line);return line;
    }
    /** Two words side by side. With large letters, or where the second one would be torn apart in the place that is left, it stands below the first. */
    private static final class Pair extends LinearLayout {
        private final TextView left,right;
        Pair(android.content.Context context,TextView left,TextView right){super(context);this.left=left;this.right=right;addView(left);addView(right);place(TerminalUi.large(context));}
        private void place(boolean below){
            setOrientation(below?VERTICAL:HORIZONTAL);LayoutParams place=below?new LayoutParams(-1,-2):new LayoutParams(0,-2,1);if(below)place.topMargin=TerminalUi.dp(getContext(),2);else place.leftMargin=TerminalUi.dp(getContext(),14);
            right.setGravity(below?Gravity.START:Gravity.END);right.setLayoutParams(place);
        }
        @Override protected void onMeasure(int width,int height){
            if(!TerminalUi.large(getContext())){
                int any=MeasureSpec.makeMeasureSpec(0,MeasureSpec.UNSPECIFIED);left.measure(any,any);float longest=0;for(String word:right.getText().toString().split("\\s+"))longest=Math.max(longest,right.getPaint().measureText(word));
                boolean below=left.getMeasuredWidth()+TerminalUi.dp(getContext(),14)+Math.ceil(longest)>MeasureSpec.getSize(width)-getPaddingLeft()-getPaddingRight();if(below!=(getOrientation()==VERTICAL))place(below);
            }
            super.onMeasure(width,height);
        }
    }
    Button button(int text,boolean main,Runnable action){
        Button button=new Button(activity);button.setText(text);TerminalUi.outline(button,main?TerminalUi.MINT:TerminalUi.TEXT,main?TerminalUi.FILL:Color.TRANSPARENT);
        button.setOnClickListener(view->{dismiss();action.run();});
        LinearLayout.LayoutParams place=new LinearLayout.LayoutParams(-1,-2);place.leftMargin=place.rightMargin=dp(14);place.topMargin=dp(buttons++==0?16:10);body.addView(button,place);return button;
    }
}
