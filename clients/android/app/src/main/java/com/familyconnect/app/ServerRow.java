package com.familyconnect.app;

import android.content.Context;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;

/** One server in the lists of the app: its name, its load and a lamp beside the chosen one. */
final class ServerRow {
    /** In the window with the choice, or in one line on the Route screen. */
    enum Form{WINDOW,LINE}

    static LinearLayout show(ViewGroup parent,View recycled,Form form,String name,boolean chosen,boolean reachable,ServerLoadPresentation load){
        Context context=parent.getContext();LinearLayout row=recycled==null?new LinearLayout(context):(LinearLayout)recycled;Rows.prepare(row,form==Form.WINDOW?62:54);
        row.setActivated(chosen);Rows.lamp(row,chosen,20,13);
        LinearLayout words=Rows.words(row);Rows.name(words,name,chosen?TerminalUi.AMBER:TerminalUi.TEXT);
        if(!reachable)Rows.note(words,context.getString(R.string.gateway_mesh_unavailable_short),TerminalUi.MUTED);
        TextView figure=TerminalUi.text(context,12,load.warning()?TerminalUi.AMBER:TerminalUi.MUTED);figure.setText(load.percent==null?"—":load.value);figure.setTooltipText(load.details);figure.setFontFeatureSettings("tnum");figure.setSingleLine(true);
        if(form==Form.WINDOW){
            LinearLayout line=new LinearLayout(context);TextView caption=TerminalUi.text(context,12,TerminalUi.MUTED);caption.setText(R.string.pick_load);caption.setSingleLine(true);line.addView(caption);
            LinearLayout.LayoutParams place=new LinearLayout.LayoutParams(-2,-2);place.leftMargin=TerminalUi.dp(context,4);line.addView(figure,place);
            place=new LinearLayout.LayoutParams(-2,-2);place.topMargin=TerminalUi.dp(context,2);words.addView(line,place);
        }
        if(!TerminalUi.large(context)){
            LinearLayout.LayoutParams place=new LinearLayout.LayoutParams(TerminalUi.dp(context,form==Form.WINDOW?78:60),TerminalUi.dp(context,7));place.leftMargin=TerminalUi.dp(context,10);row.addView(new ServerLoadMeter(context,load),place);
        }
        if(form==Form.LINE){
            figure.setMinWidth(TerminalUi.dp(context,30));figure.setGravity(Gravity.END);LinearLayout.LayoutParams place=new LinearLayout.LayoutParams(-2,-2);place.leftMargin=TerminalUi.dp(context,10);row.addView(figure,place);
        }
        return row;
    }
    /** What is chosen now, in a narrow frame that opens the choice. */
    static LinearLayout field(ViewGroup parent,View recycled,int caption,int ink,String name){
        Context context=parent.getContext();LinearLayout row=recycled==null?new LinearLayout(context):(LinearLayout)recycled;Rows.prepare(row,TerminalUi.large(context)?56:50);
        row.setPadding(TerminalUi.dp(context,12),TerminalUi.dp(context,TerminalUi.large(context)?10:4),TerminalUi.dp(context,8),TerminalUi.dp(context,TerminalUi.large(context)?10:4));row.setContentDescription(null);row.setActivated(false);
        LinearLayout words=Rows.words(row);TextView small=TerminalUi.text(context,10.5f,ink),large=TerminalUi.text(context,14,TerminalUi.TEXT);small.setText(caption);large.setText(name);words.addView(small);
        LinearLayout.LayoutParams place=new LinearLayout.LayoutParams(-1,-2);place.topMargin=TerminalUi.dp(context,3);words.addView(large,place);
        ImageView arrow=Rows.icon(row,R.drawable.ic_open,TerminalUi.AMBER,16,0);arrow.setTag("server_choice_arrow");return row;
    }
}
