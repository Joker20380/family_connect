package com.familyconnect.app;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.accessibility.AccessibilityNodeInfo;
import android.widget.LinearLayout;
import android.widget.TextView;

/** The top of the main screen: the name of the app and the switch between its two views. The switch takes its own line when the first one is full. */
final class HomeHead extends ViewGroup {
    private final Paint paint=new Paint(Paint.ANTI_ALIAS_FLAG);
    private final LinearLayout brand;private final Flip flip;private final boolean simple;
    private int first;private boolean apart;

    HomeHead(Context context,boolean simple,Runnable change){
        super(context);this.simple=simple;setWillNotDraw(false);setBackground(TerminalUi.frame(context,simple?HomeSimple.NIGHT:TerminalUi.BACKGROUND,simple?HomeSimple.EDGE:TerminalUi.FRAME));
        brand=new LinearLayout(context);brand.setGravity(Gravity.CENTER_VERTICAL);brand.addView(simple?TerminalUi.marks(context,5,26,6):TerminalUi.marks(context,4,18,4));
        TerminalUi.brand(brand,simple?40:28,simple?26:18);flip=new Flip(context);flip.setOnClickListener(view->change.run());addView(brand);addView(flip);
    }
    View flip(){return flip;}
    private int dp(float value){return TerminalUi.dp(getContext(),value);}
    @Override protected void onMeasure(int widthSpec,int heightSpec){
        int width=MeasureSpec.getSize(widthSpec),any=MeasureSpec.makeMeasureSpec(0,MeasureSpec.UNSPECIFIED);brand.measure(any,any);flip.measure(any,any);
        apart=simple&&!TerminalUi.aside(getContext())||brand.getMeasuredWidth()+flip.getMeasuredWidth()+dp(25)>width;
        first=simple?brand.getMeasuredHeight()+dp(apart?20:16):dp(52);if(!apart)first=Math.max(first,flip.getMeasuredHeight()+dp(2));
        if(apart){flip.fit(width-dp(2));flip.measure(MeasureSpec.makeMeasureSpec(width-dp(2),MeasureSpec.EXACTLY),any);}
        setMeasuredDimension(width,first+(apart?flip.getMeasuredHeight()+dp(1):0));
    }
    @Override protected void onLayout(boolean changed,int left,int top,int right,int bottom){
        int x=dp(simple?12:9),y=(first-brand.getMeasuredHeight())/2;brand.layout(x,y,x+brand.getMeasuredWidth(),y+brand.getMeasuredHeight());
        if(apart)flip.layout(dp(1),first,dp(1)+flip.getMeasuredWidth(),first+flip.getMeasuredHeight());
        else{int end=right-left-dp(simple?12:10);y=(first-flip.getMeasuredHeight())/2;flip.layout(end-flip.getMeasuredWidth(),y,end,y+flip.getMeasuredHeight());}
    }
    @Override protected void onDraw(Canvas canvas){
        if(!apart)return;
        float line=TerminalUi.stroke(getContext(),1);paint.setStyle(Paint.Style.STROKE);paint.setStrokeWidth(line);paint.setColor(simple?HomeSimple.EDGE:TerminalUi.LINE);canvas.drawLine(line,first-line/2,getWidth()-line,first-line/2,paint);
    }

    /** One switch for TalkBack: on means the full view. */
    private final class Flip extends LinearLayout {
        private final TextView[] words;private float size;
        Flip(Context context){
            super(context);setGravity(Gravity.CENTER);setMinimumHeight(dp(simple&&!TerminalUi.aside(context)?64:50));setPadding(dp(simple?6:4),0,dp(simple?6:2),0);setFocusable(true);
            setBackground(TerminalUi.ripple(null));setContentDescription(context.getString(R.string.view_full_name));
            words=new TextView[]{word(R.string.view_simple,simple,Gravity.END),word(R.string.view_full,!simple,Gravity.START)};addView(words[0]);
            View capsule=new View(context){
                @Override protected void onDraw(Canvas canvas){
                    float line=dp(simple?2:1),r=getHeight()/2f;paint.setStyle(Paint.Style.STROKE);paint.setStrokeWidth(line);paint.setColor(simple?HomeSimple.EDGE:TerminalUi.FRAME);
                    canvas.drawRoundRect(line/2,line/2,getWidth()-line/2,getHeight()-line/2,r,r,paint);paint.setStyle(Paint.Style.FILL);paint.setColor(simple?0xff7dffd8:TerminalUi.MINT);
                    canvas.drawCircle(simple?r:getWidth()-r,r,dp(simple?11:6),paint);
                }
            };
            LayoutParams place=simple?new LayoutParams(dp(60),dp(34)):new LayoutParams(dp(36),dp(20));place.leftMargin=place.rightMargin=dp(simple?10:7);addView(capsule,place);
            addView(words[1]);
        }
        /** On a narrow phone both words get a little smaller together, so that the longer one stays whole. */
        void fit(int room){
            float wide=0;for(TextView word:words){Paint letters=new Paint(word.getPaint());letters.setTextSize(size);float longest=0;for(String line:word.getText().toString().split("\n"))longest=Math.max(longest,letters.measureText(line));wide+=longest;}
            float free=room-dp(simple?80:50)-getPaddingLeft()-getPaddingRight()-2,letters=wide>free?(float)Math.floor(size*free/wide):size;
            for(TextView word:words)if(word.getTextSize()!=letters)word.setTextSize(android.util.TypedValue.COMPLEX_UNIT_PX,letters);
        }
        private TextView word(int text,boolean chosen,int side){
            boolean large=TerminalUi.large(getContext());TextView word=TerminalUi.text(getContext(),0,chosen?simple?0xffffffff:TerminalUi.TEXT:simple?HomeSimple.QUIET:0xff7d9e92);
            // Two short words beside the switch: their size stops where they would no longer fit.
            size=dp(simple?large?22:Math.min(20,17*getResources().getConfiguration().fontScale):large?21:Math.min(14,10.5f*getResources().getConfiguration().fontScale));
            word.setTextSize(android.util.TypedValue.COMPLEX_UNIT_PX,size);word.setText(text);word.setGravity(side);word.setLineSpacing(0,1.05f);
            if(simple&&chosen)word.setTypeface(android.graphics.Typeface.create("sans-serif-medium",android.graphics.Typeface.NORMAL));
            word.setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);return word;
        }
        @Override public CharSequence getAccessibilityClassName(){return android.widget.Switch.class.getName();}
        @Override public void onInitializeAccessibilityNodeInfo(AccessibilityNodeInfo info){super.onInitializeAccessibilityNodeInfo(info);info.setCheckable(true);info.setChecked(!simple);}
    }
}
