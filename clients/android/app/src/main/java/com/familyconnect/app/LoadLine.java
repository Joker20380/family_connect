package com.familyconnect.app;

import android.content.Context;
import android.view.View;
import android.view.ViewGroup;
import android.widget.TextView;

/** The load of the server in words. The wheel shows the same on its sections: the whole circle is 100 %. */
final class LoadLine extends ViewGroup {
    final TextView name,value;
    /** Large letters take a line of their own: the name at its left end and the number at its right one. */
    private final boolean row;
    LoadLine(Context context){
        super(context);row=TerminalUi.large(context);name=TerminalUi.text(context,12,TerminalUi.MUTED);value=TerminalUi.text(context,12,TerminalUi.MUTED);value.setFontFeatureSettings("tnum");
        for(TextView text:new TextView[]{name,value}){text.setSingleLine(true);text.setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);addView(text);}
    }
    void show(ServerLoadPresentation load){
        Rows.set(name,load.name);Rows.set(value,load.percent==null?"—":load.figure(),ServerLoadMeter.color(load));setContentDescription(load.label());name.setTooltipText(load.details);
    }
    @Override protected void onMeasure(int widthSpec,int heightSpec){
        int any=MeasureSpec.makeMeasureSpec(0,MeasureSpec.UNSPECIFIED);name.measure(any,any);value.measure(any,any);
        setMeasuredDimension(row?MeasureSpec.getSize(widthSpec):name.getMeasuredWidth()+gap()+value.getMeasuredWidth(),Math.max(TerminalUi.dp(getContext(),20),Math.max(name.getMeasuredHeight(),value.getMeasuredHeight())));
    }
    private int gap(){return TerminalUi.dp(getContext(),4);}
    @Override protected void onLayout(boolean changed,int left,int top,int right,int bottom){
        int at=row?right-left-value.getMeasuredWidth():name.getMeasuredWidth()+gap();place(name,0,bottom-top);place(value,at,bottom-top);
    }
    private static void place(View view,int left,int height){int top=(height-view.getMeasuredHeight())/2;view.layout(left,top,left+view.getMeasuredWidth(),top+view.getMeasuredHeight());}
}
