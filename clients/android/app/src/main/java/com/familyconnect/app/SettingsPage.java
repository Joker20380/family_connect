package com.familyconnect.app;

import android.app.Activity;
import android.content.Context;
import android.content.res.Configuration;
import android.view.Gravity;
import android.widget.ImageButton;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

/** A page of the settings: its name and, below it, thin frames one after another. */
final class SettingsPage extends LinearLayout {
    /** The frames of the page. When there is room to spare, the last one may stand at the bottom. */
    final LinearLayout column;
    SettingsPage(Activity activity,int title,Runnable back){
        super(activity);setOrientation(VERTICAL);if(android.os.Build.VERSION.SDK_INT>=28)setAccessibilityPaneTitle(activity.getString(title));column=new LinearLayout(activity);column.setOrientation(VERTICAL);top(low(activity)?column:this,title,back);
        ScrollView scroll=new ScrollView(activity);scroll.setVerticalScrollBarEnabled(false);scroll.setFillViewport(true);scroll.addView(column);addView(scroll,new LayoutParams(-1,0,1));
    }
    /** A low window needs its place for the content: there the name goes up together with the page. */
    static boolean low(Context context){Configuration window=context.getResources().getConfiguration();return window.screenHeightDp<480||window.fontScale>=1.3f&&window.screenHeightDp<620;}
    /** back: null on the first page, which is a section of the menu and needs no arrow. */
    static LinearLayout top(LinearLayout page,int title,Runnable back){
        Context context=page.getContext();LinearLayout top;
        if(back==null)top=TerminalUi.titleHeader(page,title);
        else{
            top=new LinearLayout(context);top.setGravity(Gravity.CENTER_VERTICAL);top.setMinimumHeight(TerminalUi.dp(context,52));top.setPadding(TerminalUi.dp(context,1),0,TerminalUi.dp(context,12),0);top.setBackground(TerminalUi.frame(context,TerminalUi.BACKGROUND,TerminalUi.FRAME));
            ImageButton arrow=new ImageButton(context);arrow.setTag("settings_back");arrow.setImageResource(R.drawable.ic_back);arrow.setColorFilter(TerminalUi.AMBER);arrow.setBackground(TerminalUi.ripple(null));arrow.setContentDescription(context.getString(R.string.route_back));arrow.setOnClickListener(view->back.run());
            top.addView(arrow,new LayoutParams(TerminalUi.dp(context,48),TerminalUi.dp(context,50)));
            TextView name=TerminalUi.dotted(context,19,TerminalUi.TEXT);name.setText(title);name.setPadding(0,TerminalUi.dp(context,8),0,TerminalUi.dp(context,8));if(android.os.Build.VERSION.SDK_INT>=28)name.setAccessibilityHeading(true);
            top.addView(name,new LayoutParams(0,-2,1));page.addView(top,new LayoutParams(-1,-2));
        }
        ((LayoutParams)top.getLayoutParams()).bottomMargin=TerminalUi.dp(context,8);return top;
    }
}
