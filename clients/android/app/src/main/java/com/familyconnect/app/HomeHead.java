package com.familyconnect.app;

import android.content.Context;
import android.view.Gravity;
import android.widget.LinearLayout;
import android.widget.TextView;

/** The top of the main screen: the name of the app. The switch of the modes stands under it or, on a phone on its side, at its right end. */
final class HomeHead extends LinearLayout {
    HomeHead(Context context,boolean simple){
        super(context);setGravity(Gravity.CENTER_VERTICAL);setBackground(TerminalUi.frame(context,TerminalUi.BACKGROUND,TerminalUi.FRAME));
        boolean high=simple&&!TerminalUi.aside(context);setMinimumHeight(TerminalUi.dp(context,high?62:simple?56:52));setPadding(TerminalUi.dp(context,simple?12:9),0,TerminalUi.dp(context,12),0);
        addView(simple?TerminalUi.marks(context,5,26,6):TerminalUi.marks(context,4,18,4));TerminalUi.brand(this,simple?40:28,simple?26:18);
    }
    /** Both captions under the header have letters of one size. Where they are too wide for one line, as with larger text on a narrow phone, both get smaller together. */
    static void letters(LoadLine load,ModeSwitch mode,int width){
        Context context=load.getContext();float usual=TerminalUi.size(context,12),least=TerminalUi.dp(context,12);android.text.TextPaint paint=new android.text.TextPaint(load.name.getPaint());paint.setTextSize(usual);
        // The place for the number is always the widest one, so the letters do not change together with it.
        float words=paint.measureText(load.name.getText()+"≈ 100%"+mode.caption.getText()),room=width-TerminalUi.dp(context,12+4+12+9+38+12),size=words<=room?usual:Math.max(least,(float)Math.floor(usual*room/words));
        for(TextView text:new TextView[]{load.name,load.value,mode.caption})if(Math.abs(text.getTextSize()-size)>.01f)text.setTextSize(android.util.TypedValue.COMPLEX_UNIT_PX,size);
    }
    /** Under the header, in both modes: the load of the server at the left and the switch at the right, on one line over the corners of the wheel. */
    static void corners(LoadLine load,ModeSwitch mode,int top,int width){
        Context context=load.getContext();int side=TerminalUi.dp(context,12),line=top+TerminalUi.dp(context,TerminalUi.large(context)?37:18);
        mode.layout(width-mode.getMeasuredWidth(),line-mode.getMeasuredHeight()/2,width,line-mode.getMeasuredHeight()/2+mode.getMeasuredHeight());
        if(!TerminalUi.large(context))load.layout(side,line-load.getMeasuredHeight()/2,side+load.getMeasuredWidth(),line-load.getMeasuredHeight()/2+load.getMeasuredHeight());
    }
}
