package com.familyconnect.app;

import android.content.Context;
import android.text.SpannableStringBuilder;
import android.text.Spanned;
import android.text.style.ForegroundColorSpan;
import android.text.style.UnderlineSpan;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.TextView;

/** What the VPN does now: its state in dotted letters and one line about it. */
final class StateBlock extends ViewGroup {
    /** detail holds a passing message; while there is one, it stands in the place of the note. */
    final TextView title,note,detail;
    /** The phone lies on its side: the words begin at the left. */
    boolean beside;
    private boolean link,closed;
    /** The title and the link are thin lines, but a finger needs 48 dp: their places reach over the lines next to them. */
    private final int reach=dp(22);
    StateBlock(Context context){
        super(context);
        title=TerminalUi.dotted(context,22,TerminalUi.AMBER);title.setMaxLines(2);title.setGravity(Gravity.CENTER);title.setPadding(0,0,0,reach);
        note=line(context);detail=line(context);detail.setMaxLines(TerminalUi.large(context)?12:4);detail.setEllipsize(android.text.TextUtils.TruncateAt.END);detail.setTextColor(TerminalUi.TEXT);
        for(View child:new View[]{title,note,detail})addView(child);
        instead(detail,note);title.setAccessibilityLiveRegion(ACCESSIBILITY_LIVE_REGION_POLITE);
    }
    /** While there is a message, it stands in the place of the usual words. */
    static void instead(TextView message,TextView usual){
        message.setVisibility(GONE);
        message.addTextChangedListener(new android.text.TextWatcher(){
            public void beforeTextChanged(CharSequence text,int start,int count,int after){}
            public void onTextChanged(CharSequence text,int start,int before,int count){message.setVisibility(text.length()>0?VISIBLE:GONE);usual.setVisibility(text.length()>0?GONE:VISIBLE);}
            public void afterTextChanged(android.text.Editable value){}
        });
    }
    private static TextView line(Context context){TextView line=TerminalUi.text(context,12,TerminalUi.MUTED);line.setLineSpacing(0,1.25f);return line;}
    void note(String words,int more,Runnable action){
        write(note,words,more,action);link=action!=null;
        note.setPadding(0,link?dp(14):0,0,link?dp(20):0);
    }
    /** Words and, when something can be done about it, an underlined link after them. The whole text is one button then. */
    static void write(TextView view,String words,int more,Runnable action){
        SpannableStringBuilder text=new SpannableStringBuilder(words);
        if(action!=null){
            int from=text.length()+(words.isEmpty()?0:1);text.append(words.isEmpty()?"":" ").append(view.getContext().getString(more).replace(' ','\u00a0'));
            text.setSpan(new ForegroundColorSpan(TerminalUi.MINT),from,text.length(),Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);text.setSpan(new UnderlineSpan(),from,text.length(),Spanned.SPAN_EXCLUSIVE_EXCLUSIVE);
        }
        if(!text.toString().contentEquals(view.getText()))view.setText(text);
        view.setOnClickListener(action==null?null:target->action.run());view.setClickable(action!=null);
    }
    /** Without access the words are longer: two lines are kept for them. */
    void closed(boolean value){if(closed!=value){closed=value;requestLayout();}}
    private int dp(float value){return TerminalUi.dp(getContext(),value);}
    private boolean large(){return TerminalUi.large(getContext());}
    private TextView words(){return detail.getVisibility()==VISIBLE?detail:note;}
    @Override protected void onMeasure(int widthSpec,int heightSpec){
        int width=MeasureSpec.getSize(widthSpec),room=MeasureSpec.makeMeasureSpec(Math.max(0,width-dp(24)),MeasureSpec.EXACTLY),any=MeasureSpec.makeMeasureSpec(0,MeasureSpec.UNSPECIFIED);
        title.setGravity(beside?Gravity.START|Gravity.CENTER_VERTICAL:Gravity.CENTER);words().setGravity(beside?Gravity.START:Gravity.CENTER_HORIZONTAL);
        title.setMinimumHeight(reach+(large()?0:dp(26)));title.measure(room,any);words().measure(room,any);
        setMeasuredDimension(width,measured());
    }
    /** Height of the words without the finger's share of the link. */
    private int lines(){TextView words=words();return Math.max(dp(closed?36:18),words.getMeasuredHeight()-words.getPaddingTop()-words.getPaddingBottom());}
    private int measured(){return (beside?dp(14):dp(9))+title.getMeasuredHeight()-reach+lines();}
    /** The same height with the usual lines of explanation: the wheel does not change its size when the state changes. */
    int usual(){return measured()-lines()+Math.min(lines(),Math.max(dp(closed?36:18),note.getPaint().getFontMetricsInt(null)));}
    @Override protected void onLayout(boolean changed,int left,int top,int right,int bottom){
        int x=dp(12),y=beside?dp(7):0;TextView words=words();
        title.layout(x,y,x+title.getMeasuredWidth(),y+title.getMeasuredHeight());y+=title.getMeasuredHeight()-reach;
        words.layout(x,y-words.getPaddingTop(),x+words.getMeasuredWidth(),y-words.getPaddingTop()+words.getMeasuredHeight());
    }
}
