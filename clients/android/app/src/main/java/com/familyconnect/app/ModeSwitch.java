package com.familyconnect.app;

import android.content.Context;
import android.view.Gravity;
import android.view.accessibility.AccessibilityNodeInfo;
import android.widget.LinearLayout;
import android.widget.Switch;
import android.widget.TextView;

/** «Simple mode»: the same words at the same place in both modes. The switch is on in the simple one. */
final class ModeSwitch extends LinearLayout {
    /** The knob slides before the other mode opens. */
    private static final int SLIDE=220;
    final TextView caption;private final Knob knob;private final boolean simple;private final Runnable change,open;
    private boolean turned,waiting;

    ModeSwitch(Context context,boolean simple,Runnable change){
        super(context);this.simple=simple;this.change=change;open=()->{waiting=false;change.run();};boolean large=TerminalUi.large(context);
        setGravity(Gravity.CENTER_VERTICAL);setMinimumHeight(TerminalUi.dp(context,large?62:48));setPadding(TerminalUi.dp(context,12),0,TerminalUi.dp(context,12),0);
        caption=TerminalUi.text(context,12,TerminalUi.MUTED);caption.setText(R.string.view_simple);caption.setSingleLine(true);caption.setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);addView(caption);
        knob=new Knob(context,false,large?60:38);knob.put(simple);LayoutParams place=new LayoutParams(-2,-2);place.leftMargin=TerminalUi.dp(context,large?12:9);addView(knob,place);
        setBackground(TerminalUi.ripple(null));setFocusable(true);setContentDescription(context.getString(R.string.view_simple));setOnClickListener(view->flip());
    }
    private void flip(){
        if(turned)return;
        // One switch changes the mode once: the other mode brings a switch of its own.
        turned=true;knob.set(!simple);waiting=isShown()&&TerminalUi.moves(getContext());if(waiting)postDelayed(open,SLIDE);else change.run();
    }
    /** Another screen came before the mode has changed: the switch shows what is true. */
    @Override protected void onDetachedFromWindow(){if(waiting){waiting=turned=false;removeCallbacks(open);knob.put(simple);}super.onDetachedFromWindow();}
    @Override public CharSequence getAccessibilityClassName(){return Switch.class.getName();}
    @Override public void onInitializeAccessibilityNodeInfo(AccessibilityNodeInfo info){super.onInitializeAccessibilityNodeInfo(info);info.setCheckable(true);info.setChecked(knob.on());}
}
