package com.familyconnect.app;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Typeface;
import android.graphics.drawable.Drawable;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import java.util.function.IntConsumer;

/** The main screen with one button: the state in large letters, what to do next and, at the very bottom, the server and the protocol. It has no menu. */
final class HomeSimple extends ViewGroup {
    final TerminalUi.Dial dial;final TextView title,hint,detail;final HomeHead head;final LoadLine load;final ModeSwitch mode;
    final Field server,method;
    private final ScrollView page;private final View shade;private final Paint edge=new Paint();
    private final boolean large=TerminalUi.large(getContext());

    HomeSimple(Context context,TerminalUi.Dial dial,Runnable change){
        super(context);this.dial=dial;head=new HomeHead(context,true);load=new LoadLine(context);mode=new ModeSwitch(context,true,change);
        title=TerminalUi.dotted(context,36,TerminalUi.AMBER);title.setMaxLines(3);title.setLineSpacing(0,1.04f);title.setAccessibilityLiveRegion(ACCESSIBILITY_LIVE_REGION_POLITE);
        hint=words(context);detail=words(context);StateBlock.instead(detail,hint);
        page=new ScrollView(context);page.setVerticalScrollBarEnabled(false);page.setFillViewport(true);page.addView(new Body(context),new FrameLayout.LayoutParams(-1,-2));addView(page);
        shade=new View(context);shade.setBackgroundColor(0xb8071211);shade.setContentDescription(context.getString(R.string.sheet_close));shade.setOnClickListener(view->close());addView(shade);
        server=new Field(context);method=new Field(context);for(Field field:new Field[]{server,method})addView(field.list);
        for(Field field:new Field[]{server,method})addView(field);
        close();
    }
    private static TextView words(Context context){TextView words=TerminalUi.text(context,21,TerminalUi.TEXT);words.setLineSpacing(0,1.16f);return words;}
    private int dp(float value){return TerminalUi.dp(getContext(),value);}

    /** target: the server in use; protocol: the name of the chosen one; closed: the lists cannot be opened now. */
    void show(HomeState state,String target,String protocol,boolean closed){
        Context context=getContext();Rows.set(title,context.getString(state.easyTitle),TerminalUi.ink(state.route));Rows.set(hint,context.getString(state.easyHint));
        String name=context.getString(GatewayPicker.label(target)),country=context.getString(GatewayPicker.country(target));
        server.show(country.equals(name)?context.getString(R.string.pick_server):country,name);method.show(context.getString(R.string.pick_method),protocol);
        server.setContentDescription(country+". "+context.getString(R.string.pick_server)+": "+name+". "+context.getString(R.string.easy_choose));
        if(closed&&open())close();
        int shown=state.open()?VISIBLE:GONE;
        for(Field field:new Field[]{server,method}){field.setEnabled(!closed);field.arrow.setAlpha(closed?.4f:1);if(field.getVisibility()!=shown){field.setVisibility(shown);close();}}
        if(load.getVisibility()!=shown)load.setVisibility(shown);
    }
    boolean open(){return server.open()||method.open();}
    void close(){open(null);}
    private void open(Field chosen){
        for(Field field:new Field[]{server,method})field.open(field==chosen);
        shade.setVisibility(chosen!=null?VISIBLE:GONE);page.setImportantForAccessibility(chosen!=null?IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS:IMPORTANT_FOR_ACCESSIBILITY_AUTO);invalidate();
    }

    /** What is chosen now. A tap opens a list above both fields. */
    final class Field extends LinearLayout {
        private final TextView caption,value;private final ImageView arrow;private final LinearLayout rows;private final ScrollView list;
        private final boolean low=TerminalUi.aside(getContext());
        private String listed="";
        Field(Context context){
            super(context);setGravity(Gravity.CENTER_VERTICAL);setMinimumHeight(dp(72));setPadding(dp(13),dp(9),dp(9),dp(9));setFocusable(true);setBackground(TerminalUi.ripple(TerminalUi.frame(context,TerminalUi.SURFACE,TerminalUi.FRAME)));
            setOnClickListener(view->HomeSimple.this.open(open()?null:this));
            LinearLayout names=Rows.words(this);caption=line(context,16,TerminalUi.MUTED);value=line(context,context.getResources().getConfiguration().screenWidthDp>400&&!low?22:19,TerminalUi.MINT);value.setTypeface(Typeface.create("sans-serif-medium",Typeface.NORMAL));
            names.addView(caption);LayoutParams place=new LayoutParams(-1,-2);place.topMargin=dp(3);names.addView(value,place);
            arrow=Rows.icon(this,R.drawable.ic_open,TerminalUi.MINT,20,0);((LayoutParams)arrow.getLayoutParams()).leftMargin=dp(4);
            rows=Rows.list(context);list=new ScrollView(context);list.setVerticalScrollBarEnabled(false);int line=dp(1);list.setPadding(line,line,line,line);list.setBackground(TerminalUi.frame(context,TerminalUi.SURFACE,TerminalUi.AMBER));list.addView(rows);
        }
        /** One line; its letters get smaller when the place is too narrow for them. */
        private TextView line(Context context,float size,int ink){TextView line=new TerminalUi.FitText(context);TerminalUi.textStyle(line,size,ink);line.setIncludeFontPadding(false);line.setMaxLines(1);return line;}
        void show(String title,String chosen){
            Rows.set(caption,title);Rows.set(value,chosen);setContentDescription(title+": "+chosen+". "+getContext().getString(R.string.easy_choose));
        }
        /** The things to choose from. Rows that say the same stay as they are, under the finger and under TalkBack. */
        void fill(String[] names,String[] notes,int chosen,IntConsumer choose){
            String next=chosen+java.util.Arrays.toString(names)+java.util.Arrays.toString(notes);if(next.equals(listed))return;
            listed=next;rows.removeAllViews();Context context=getContext();
            for(int index=0;index<names.length;index++){
                int at=index;LinearLayout row=Rows.row(context,low?54:70);Rows.lamp(row,at==chosen,26,15);LinearLayout words=Rows.words(row);
                TextView name=TerminalUi.text(context,low?19:22,TerminalUi.TEXT);name.setText(names[at]);name.setTypeface(value.getTypeface());words.addView(name);
                if(!notes[at].equals(names[at])){TextView note=TerminalUi.text(context,low?14:16,TerminalUi.MUTED);note.setText(notes[at]);note.setLineSpacing(0,1.1f);LayoutParams place=new LayoutParams(-1,-2);place.topMargin=dp(2);words.addView(note,place);}
                Rows.choice(row,at==chosen,()->{close();choose.accept(at);});rows.addView(row,new LayoutParams(-1,-2));
            }
        }
        boolean open(){return list.getVisibility()==VISIBLE;}
        private void open(boolean shown){list.setVisibility(shown?VISIBLE:GONE);arrow.setImageResource(shown?R.drawable.ic_open_up:R.drawable.ic_open);}
    }

    /** A phone on its side with enough room: the words and the choice stand at the right of the wheel. */
    private boolean aside(int width,int height){return width>height&&width-wheelAside(height)-dp(104)>=dp(200);}
    private int wheelAside(int height){return Math.max(dp(200),Math.min(dp(320),height-dp(76)));}
    /** Left edge and width of the words beside the wheel. */
    private int[] beside(int width,int wheel){int most=width-dp(86)-wheel,wide=Math.min(dp(360),most);return new int[]{dp(25)+wheel+dp(36)+(most-wide)/2,wide};}
    /** The two fields stand side by side and share a line; with large letters one is under the other. */
    private int fields(){return server.getVisibility()==GONE?0:large?server.getMeasuredHeight()+method.getMeasuredHeight()-dp(1):server.getMeasuredHeight();}
    /** Where the fields begin. Beside the wheel there is some space below them. */
    private int place(int width,int height){return height-fields()-(aside(width,height)?dp(14):0);}

    @Override protected void onMeasure(int widthSpec,int heightSpec){
        int width=MeasureSpec.getSize(widthSpec),height=MeasureSpec.getSize(heightSpec),any=MeasureSpec.makeMeasureSpec(0,MeasureSpec.UNSPECIFIED);
        int wide=aside(width,height)?beside(width,wheelAside(height))[1]:width,half=(wide+dp(1))/2,tall=0;
        for(Field field:new Field[]{server,method}){field.measure(MeasureSpec.makeMeasureSpec(large?wide:field==server?half:wide+dp(1)-half,MeasureSpec.EXACTLY),any);tall=Math.max(tall,field.getMeasuredHeight());}
        if(!large)for(Field field:new Field[]{server,method})TerminalUi.exact(field,field.getMeasuredWidth(),tall);
        for(Field field:new Field[]{server,method})field.list.measure(MeasureSpec.makeMeasureSpec(wide,MeasureSpec.EXACTLY),MeasureSpec.makeMeasureSpec(Math.max(0,place(width,height)-dp(9)),MeasureSpec.AT_MOST));
        ((Body)page.getChildAt(0)).window(width,height);TerminalUi.exact(page,width,aside(width,height)||fields()==0?height:height-fields()+dp(1));TerminalUi.exact(shade,width,height);
        setMeasuredDimension(width,height);
    }
    @Override protected void onLayout(boolean changed,int left,int top,int right,int bottom){
        int width=right-left,height=bottom-top;page.layout(0,0,width,page.getMeasuredHeight());shade.layout(0,0,width,height);boolean aside=aside(width,height);
        int x=aside?beside(width,wheelAside(height))[0]:0,y=place(width,height);
        for(Field field:new Field[]{server,method}){
            int from=!large&&field==method?x+server.getMeasuredWidth()-dp(1):x,at=large&&field==method?y+server.getMeasuredHeight()-dp(1):y;
            field.layout(from,at,from+field.getMeasuredWidth(),at+field.getMeasuredHeight());field.list.layout(x,y+dp(1)-field.list.getMeasuredHeight(),x+field.list.getMeasuredWidth(),y+dp(1));
        }
    }
    /** The field whose list is open has an amber edge, also on the line that it shares with the other one. */
    @Override protected void dispatchDraw(Canvas canvas){
        super.dispatchDraw(canvas);if(!open())return;
        Field field=server.open()?server:method;float line=TerminalUi.stroke(getContext(),1),half=line/2;edge.setStyle(Paint.Style.STROKE);edge.setColor(TerminalUi.AMBER);edge.setStrokeWidth(line);
        canvas.drawRect(field.getLeft()+half,field.getTop()+half,field.getRight()-half,field.getBottom()-half,edge);
    }

    /** The name with the switch and one frame with the wheel and the words. */
    private final class Body extends ViewGroup {
        private final Drawable frame=TerminalUi.frame(getContext(),TerminalUi.SURFACE,TerminalUi.FRAME);
        private int windowWidth,windowHeight,wheel,gap,start,wordsWidth,wordsLeft,titleLine;private boolean aside;
        Body(Context context){super(context);setWillNotDraw(false);for(View child:new View[]{head,dial,title,hint,detail,load,mode})addView(child);}
        /** The size of the whole view; on a low window the words are smaller. */
        void window(int width,int height){
            if(windowWidth==width&&windowHeight==height)return;
            windowWidth=width;windowHeight=height;float scale=getResources().getConfiguration().fontScale,density=getResources().getDisplayMetrics().density;
            title.setTextSize(android.util.TypedValue.COMPLEX_UNIT_PX,((low()?30:36)+6*Math.max(0,Math.min(1,scale-1)))*density);titleLine=title.getLineHeight();
            for(TextView words:new TextView[]{hint,detail})words.setTextSize(android.util.TypedValue.COMPLEX_UNIT_PX,TerminalUi.size(getContext(),low()?18:21));requestLayout();
        }
        private boolean low(){return !large&&!HomeSimple.this.aside(windowWidth,windowHeight)&&windowHeight<dp(696);}
        private TextView words(){return detail.getVisibility()==VISIBLE?detail:hint;}
        private float density(){return getResources().getDisplayMetrics().density;}
        /** With large letters the load is a line of its own under the words. */
        private int loadHeight(){return large&&load.getVisibility()!=GONE?load.getMeasuredHeight()+dp(12):0;}
        @Override protected void onMeasure(int widthSpec,int heightSpec){
            int width=MeasureSpec.getSize(widthSpec),any=MeasureSpec.makeMeasureSpec(0,MeasureSpec.UNSPECIFIED);aside=HomeSimple.this.aside(windowWidth,windowHeight);
            HomeHead.letters(load,mode,aside||large?Integer.MAX_VALUE:width);mode.measure(any,any);head.measure(MeasureSpec.makeMeasureSpec(width,MeasureSpec.EXACTLY),any);if(aside&&head.getMeasuredHeight()<mode.getMeasuredHeight()+dp(2))TerminalUi.exact(head,width,mode.getMeasuredHeight()+dp(2));
            int[] beside=aside?beside(width,wheelAside(windowHeight)):null;
            wordsWidth=aside?beside[1]:Math.min(dp(420),width-dp(30));wordsLeft=aside?beside[0]:(width-wordsWidth)/2;int side=aside?Gravity.START:Gravity.CENTER_HORIZONTAL;
            title.setGravity(side);words().setGravity(side);for(View text:new View[]{title,words()})text.measure(MeasureSpec.makeMeasureSpec(wordsWidth,MeasureSpec.EXACTLY),any);load.measure(MeasureSpec.makeMeasureSpec(wordsWidth,MeasureSpec.AT_MOST),any);
            gap=dp(low()?6:10);int texts=title.getMeasuredHeight()+gap+words().getMeasuredHeight()+loadHeight(),height;
            if(aside){
                wheel=wheelAside(windowHeight);dial.radius(Wheel.fitting(wheel/density()));int least=head.getMeasuredHeight()-dp(1)+Math.max(wheel+dp(18),texts+dp(16)+(fields()==0?0:fields()+dp(22)));height=Math.max(least,windowHeight);
            }else{
                // The place for a usual title and hint is always the same, so the wheel keeps its size when the state changes.
                int around=head.getMeasuredHeight()+dp(66),usual=large?dp(18)+titleLine+gap+3*hint.getLineHeight():dp(low()?120:166),least=Math.max(usual,texts+dp(low()?8:18));
                int size=HomeSizes.simple((int)(width/density()),(int)(windowHeight/density()),(int)Math.ceil((around+usual+fields())/density())+(low()?34:46),large);
                wheel=dp(size);dial.radius(low()?Math.min(107,(size-8)/2/Wheel.REACH):Wheel.fitting(size));
                height=Math.max(around+wheel+least,fields()==0?windowHeight:windowHeight-fields()+dp(1));start=head.getMeasuredHeight()+dp(48)+(height-around-wheel-least)/2;
            }
            TerminalUi.exact(dial,wheel,wheel);setMeasuredDimension(width,height);
        }
        @Override protected void onLayout(boolean changed,int left,int top,int right,int bottom){
            int width=right-left,height=bottom-top,from=head.getMeasuredHeight(),y;head.layout(0,0,width,from);TextView words=words();HomeHead.corners(load,mode,from,width);
            if(aside){
                int high=mode.getMeasuredHeight(),at=from+(Math.min(height,windowHeight)-from-wheel)/2;mode.layout(width-mode.getMeasuredWidth(),(from-high)/2,width,(from-high)/2+high);dial.layout(dp(25),at,dp(25)+wheel,at+wheel);
                int free=height-from-(fields()==0?0:fields()+dp(22))-title.getMeasuredHeight()-gap-words.getMeasuredHeight()-loadHeight();y=from+Math.max(dp(8),free/2);
            }else{int x=(width-wheel)/2;dial.layout(x,start,x+wheel,start+wheel);y=start+wheel+dp(low()?8:18);}
            title.layout(wordsLeft,y,wordsLeft+wordsWidth,y+title.getMeasuredHeight());y+=title.getMeasuredHeight()+gap;words.layout(wordsLeft,y,wordsLeft+wordsWidth,y+words.getMeasuredHeight());y+=words.getMeasuredHeight();
            if(loadHeight()>0)load.layout(wordsLeft,y+dp(12),wordsLeft+wordsWidth,y+loadHeight());
        }
        @Override protected void onDraw(Canvas canvas){frame.setBounds(0,head.getBottom()-dp(1),getWidth(),getHeight());frame.draw(canvas);}
    }
}
