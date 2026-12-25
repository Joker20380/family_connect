package com.familyconnect.app;

import android.content.Context;
import android.graphics.Typeface;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import java.util.function.Consumer;

/** The main screen with one button: the state in large letters, what to do next and, at the very bottom, the server. It is brighter than the full view and has no menu. */
final class HomeSimple extends ViewGroup {
    static final int NIGHT=0xff020a08,PANEL=0xff07201a,EDGE=0xff6fae9b,QUIET=0xffb9d6cb;
    private static final int AMBER=0xffffbe5c;
    final TerminalUi.Dial dial;final TextView title,hint,detail;final HomeHead head;
    private final ScrollView page;private final View shade;private final LinearLayout field,rows;private final ScrollView list;
    private final TextView country,server;private final ImageView globe,arrow;
    private final boolean large=TerminalUi.large(getContext());
    private String listed="";

    HomeSimple(Context context,TerminalUi.Dial dial,Runnable change){
        super(context);this.dial=dial;head=new HomeHead(context,true,change);
        title=TerminalUi.dotted(context,36,AMBER);title.setMaxLines(3);title.setLineSpacing(0,1.04f);title.setAccessibilityLiveRegion(ACCESSIBILITY_LIVE_REGION_POLITE);
        hint=words(context);detail=words(context);StateBlock.instead(detail,hint);
        page=new ScrollView(context);page.setVerticalScrollBarEnabled(false);page.setFillViewport(true);page.addView(new Body(context),new FrameLayout.LayoutParams(-1,-2));addView(page);
        shade=new View(context);shade.setBackgroundColor(0xa8010806);shade.setContentDescription(context.getString(R.string.sheet_close));shade.setOnClickListener(view->open(false));addView(shade);
        rows=Rows.list(context);list=new ScrollView(context);list.setVerticalScrollBarEnabled(false);int line=dp(1);list.setPadding(line,line,line,line);list.setBackground(TerminalUi.frame(context,PANEL,AMBER));list.addView(rows);addView(list);
        field=new LinearLayout(context);field.setGravity(Gravity.CENTER_VERTICAL);field.setMinimumHeight(dp(71));field.setPadding(dp(14),dp(8),dp(14),dp(8));field.setFocusable(true);field.setOnClickListener(view->open(!open()));
        globe=Rows.icon(field,R.drawable.ic_country,AMBER,28,14);LinearLayout names=Rows.words(field);country=line(context,16,QUIET);server=line(context,22,0xffffffff);server.setTypeface(Typeface.create("sans-serif-medium",Typeface.NORMAL));
        names.addView(country);LinearLayout.LayoutParams place=new LinearLayout.LayoutParams(-1,-2);place.topMargin=dp(2);names.addView(server,place);arrow=Rows.icon(field,R.drawable.ic_open,0xffffffff,24,0);addView(field);
        open(false);
    }
    /** One line; its letters get smaller when the place is too narrow for them. */
    private static TextView line(Context context,float size,int ink){TextView line=new TerminalUi.FitText(context);TerminalUi.textStyle(line,size,ink);line.setIncludeFontPadding(false);line.setMaxLines(1);return line;}
    private static TextView words(Context context){TextView words=TerminalUi.text(context,21,0xffffffff);words.setLineSpacing(0,1.16f);return words;}
    private int dp(float value){return TerminalUi.dp(getContext(),value);}

    /** state: the words for it; chosen: the server in use; closed: the list cannot be opened now. */
    void show(HomeState state,String chosen,boolean closed){
        Context context=getContext();int ink=TerminalUi.Dial.bright(state);text(title,context.getString(state.easyTitle));title.setTextColor(ink);text(hint,context.getString(state.easyHint));globe.setColorFilter(ink);
        text(country,context.getString(R.string.easy_country,context.getString(GatewayPicker.country(chosen))));text(server,context.getString(GatewayPicker.label(chosen)));
        field.setContentDescription(country.getText()+". "+context.getString(R.string.pick_server)+": "+server.getText()+". "+context.getString(R.string.easy_choose));
        field.setEnabled(!closed);arrow.setAlpha(closed?.4f:1f);if(closed&&open())open(false);
        int shown=state.open()?VISIBLE:GONE;if(field.getVisibility()!=shown){field.setVisibility(shown);open(false);}
    }
    private static void text(TextView view,String value){if(!value.contentEquals(view.getText()))view.setText(value);}
    /** The servers of the list. Rows that say the same stay as they are, under the finger and under TalkBack. */
    void servers(String[] targets,String chosen,Consumer<String> choose){
        String next=chosen+java.util.Arrays.toString(targets);if(next.equals(listed))return;
        listed=next;rows.removeAllViews();Context context=getContext();
        for(String target:targets){
            LinearLayout row=Rows.row(context,70);Rows.lamp(row,target.equals(chosen),26,15);LinearLayout names=Rows.words(row);
            TextView name=TerminalUi.text(context,22,target.equals(chosen)?AMBER:0xffffffff),land=TerminalUi.text(context,16,QUIET);name.setText(GatewayPicker.label(target));name.setTypeface(server.getTypeface());land.setText(GatewayPicker.country(target));names.addView(name);if(!land.getText().toString().contentEquals(name.getText()))names.addView(land);
            Rows.choice(row,target.equals(chosen),()->{open(false);choose.accept(target);});rows.addView(row,new LinearLayout.LayoutParams(-1,-2));
        }
    }
    boolean open(){return list.getVisibility()==VISIBLE;}
    void open(boolean shown){
        list.setVisibility(shown?VISIBLE:GONE);shade.setVisibility(shown?VISIBLE:GONE);arrow.setImageResource(shown?R.drawable.ic_open_up:R.drawable.ic_open);
        field.setBackground(TerminalUi.ripple(TerminalUi.frame(getContext(),PANEL,shown?AMBER:EDGE)));
        page.setImportantForAccessibility(shown?IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS:IMPORTANT_FOR_ACCESSIBILITY_AUTO);
    }

    /** A phone on its side with enough room: the words and the server stand at the right of the wheel. */
    private boolean aside(int width,int height){return width>height&&width-wheelAside(height)-dp(104)>=dp(200);}
    private int wheelAside(int height){return Math.max(dp(160),Math.min(dp(320),height-dp(76)));}
    /** Left edge and width of the words beside the wheel. */
    private int[] beside(int width,int wheel){int most=width-dp(84)-wheel,wide=Math.min(dp(360),most);return new int[]{dp(24)+wheel+dp(36)+(most-wide)/2,wide};}

    @Override protected void onMeasure(int widthSpec,int heightSpec){
        int width=MeasureSpec.getSize(widthSpec),height=MeasureSpec.getSize(heightSpec),any=MeasureSpec.makeMeasureSpec(0,MeasureSpec.UNSPECIFIED);
        int wide=aside(width,height)?beside(width,wheelAside(height))[1]:width;
        field.measure(MeasureSpec.makeMeasureSpec(wide,MeasureSpec.EXACTLY),any);
        list.measure(MeasureSpec.makeMeasureSpec(wide,MeasureSpec.EXACTLY),MeasureSpec.makeMeasureSpec(Math.max(0,height-field.getMeasuredHeight()-dp(10)),MeasureSpec.AT_MOST));
        ((Body)page.getChildAt(0)).window(width,height);TerminalUi.exact(page,width,aside(width,height)||field.getVisibility()==GONE?height:height-field.getMeasuredHeight()+dp(1));TerminalUi.exact(shade,width,height);
        setMeasuredDimension(width,height);
    }
    @Override protected void onLayout(boolean changed,int left,int top,int right,int bottom){
        int width=right-left,height=bottom-top;page.layout(0,0,width,page.getMeasuredHeight());shade.layout(0,0,width,height);boolean aside=aside(width,height);
        int x=aside?beside(width,wheelAside(height))[0]:0,y=height-field.getMeasuredHeight()-(aside?dp(14):0);
        field.layout(x,y,x+field.getMeasuredWidth(),y+field.getMeasuredHeight());list.layout(x,y+dp(1)-list.getMeasuredHeight(),x+list.getMeasuredWidth(),y+dp(1));
    }

    /** The name with the switch and one frame with the wheel and the words. */
    private final class Body extends ViewGroup {
        private final android.graphics.drawable.Drawable frame=TerminalUi.frame(getContext(),PANEL,EDGE);
        private int windowWidth,windowHeight,wheel,gap,start,wordsWidth,wordsLeft,titleLine;private boolean aside;
        Body(Context context){super(context);setWillNotDraw(false);for(View child:new View[]{head,dial,title,hint,detail})addView(child);}
        /** The size of the whole view; on a low window the words are smaller. */
        void window(int width,int height){
            if(windowWidth==width&&windowHeight==height)return;
            windowWidth=width;windowHeight=height;float scale=getResources().getConfiguration().fontScale,density=getResources().getDisplayMetrics().density;
            title.setTextSize(android.util.TypedValue.COMPLEX_UNIT_PX,((low()?30:36)+6*Math.max(0,Math.min(1,scale-1)))*density);titleLine=title.getLineHeight();
            for(TextView words:new TextView[]{hint,detail})words.setTextSize(android.util.TypedValue.COMPLEX_UNIT_PX,TerminalUi.size(getContext(),low()?18:21));requestLayout();
        }
        private boolean low(){return !large&&!HomeSimple.this.aside(windowWidth,windowHeight)&&windowHeight<dp(696);}
        private TextView words(){return detail.getVisibility()==VISIBLE?detail:hint;}
        private int fieldHeight(){return field.getMeasuredHeight();}
        @Override protected void onMeasure(int widthSpec,int heightSpec){
            int width=MeasureSpec.getSize(widthSpec),any=MeasureSpec.makeMeasureSpec(0,MeasureSpec.UNSPECIFIED);aside=HomeSimple.this.aside(windowWidth,windowHeight);
            head.measure(MeasureSpec.makeMeasureSpec(width,MeasureSpec.EXACTLY),any);int[] beside=aside?beside(width,wheelAside(windowHeight)):null;
            wordsWidth=aside?beside[1]:Math.min(dp(420),width-dp(30));wordsLeft=aside?beside[0]:(width-wordsWidth)/2;int side=aside?Gravity.START:Gravity.CENTER_HORIZONTAL;
            title.setGravity(side);words().setGravity(side);title.measure(MeasureSpec.makeMeasureSpec(wordsWidth,MeasureSpec.EXACTLY),any);words().measure(MeasureSpec.makeMeasureSpec(wordsWidth,MeasureSpec.EXACTLY),any);
            gap=dp(low()?6:10);int texts=title.getMeasuredHeight()+gap+words().getMeasuredHeight(),height;
            if(aside){
                wheel=wheelAside(windowHeight);int least=head.getMeasuredHeight()-dp(1)+Math.max(wheel+dp(18),texts+dp(16)+(field.getVisibility()==GONE?0:fieldHeight()+dp(22)));height=Math.max(least,windowHeight);
            }else{
                // The place for a usual title and hint is always the same, so the wheel keeps its size when the state changes.
                int around=head.getMeasuredHeight()+dp(35),usual=large?dp(18)+titleLine+gap+3*hint.getLineHeight():dp(low()?120:166),least=Math.max(usual,texts+dp(low()?8:18));
                wheel=dp(HomeSizes.simple((int)(width/density()),(int)(windowHeight/density()),(int)Math.ceil((around+usual+fieldHeight())/density()),large));
                height=Math.max(around+wheel+least,field.getVisibility()==GONE?windowHeight:windowHeight-fieldHeight()+dp(1));start=head.getMeasuredHeight()+dp(16)+(height-around-wheel-least)/2;
            }
            TerminalUi.exact(dial,wheel,wheel);setMeasuredDimension(width,height);
        }
        private float density(){return getResources().getDisplayMetrics().density;}
        @Override protected void onLayout(boolean changed,int left,int top,int right,int bottom){
            int width=right-left,height=bottom-top,y;head.layout(0,0,width,head.getMeasuredHeight());TextView words=words();
            if(aside){
                int from=head.getMeasuredHeight(),at=from+(Math.min(height,windowHeight)-from-wheel)/2;dial.layout(dp(24),at,dp(24)+wheel,at+wheel);
                int free=height-from-(field.getVisibility()==GONE?0:fieldHeight()+dp(22))-title.getMeasuredHeight()-gap-words.getMeasuredHeight();y=from+Math.max(dp(8),free/2);
            }else{int x=(width-wheel)/2;dial.layout(x,start,x+wheel,start+wheel);y=start+wheel+dp(low()?8:18);}
            title.layout(wordsLeft,y,wordsLeft+wordsWidth,y+title.getMeasuredHeight());y+=title.getMeasuredHeight()+gap;words.layout(wordsLeft,y,wordsLeft+wordsWidth,y+words.getMeasuredHeight());
        }
        @Override protected void onDraw(android.graphics.Canvas canvas){frame.setBounds(0,head.getBottom()-dp(1),getWidth(),getHeight());frame.draw(canvas);}
    }
}
