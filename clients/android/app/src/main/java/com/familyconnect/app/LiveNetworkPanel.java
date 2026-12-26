package com.familyconnect.app;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Path;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Spinner;
import android.widget.TextView;

/** The readings of the main screen: the network, the signal and the traffic on the left, the server and the method on the right. Large text turns it into a list. */
final class LiveNetworkPanel extends ViewGroup {
    /** Parts of the width that the three columns take. */
    private static final int FIRST=72,SECOND=96,THIRD=168,ALL=FIRST+SECOND+THIRD;
    private final Paint paint=new Paint(Paint.ANTI_ALIAS_FLAG);private final Path wave=new Path();
    private final Reading network,signal,traffic;
    private final NetworkReadings readings;
    private Spinner countries,transports;
    private boolean list,advice;

    LiveNetworkPanel(Context context,NetworkReadings readings){
        super(context);this.readings=readings;setWillNotDraw(false);setBackground(TerminalUi.frame(context,TerminalUi.SURFACE,TerminalUi.FRAME));
        network=new Reading(context,R.string.live_network,R.string.live_network);signal=new Reading(context,R.string.read_signal,R.string.read_signal);traffic=new Reading(context,R.string.read_traffic,R.string.live_traffic);
        signal.ink(TerminalUi.MINT);for(View child:new View[]{network,signal,traffic})addView(child);
        show();
    }
    void selectors(Spinner countries,Spinner transports){
        this.countries=countries;this.transports=transports;
        for(View child:new View[]{countries,transports}){if(child.getParent()!=null)((ViewGroup)child.getParent()).removeView(child);addView(child);}
    }
    void show(){
        Context context=getContext();network.value(readings.network(context));network.ink(readings.kind==NetworkReadings.Kind.NONE?TerminalUi.CORAL:TerminalUi.MINT);
        signal.value(readings.strength(context));traffic.value(readings.traffic(context));invalidate();
    }
    /** After a failure another method is worth trying: its frame says so. */
    void advice(boolean value){if(advice!=value){advice=value;invalidate();}}
    static int minimumHeight(Context context){return TerminalUi.dp(context,106);}

    /** A name and a value: one above the other or, in the list and for the traffic, at the two ends of a line. */
    private static final class Reading extends ViewGroup {
        private final TextView name,value;private final String title;private boolean line;
        Reading(Context context,int name,int title){
            super(context);this.title=context.getString(title);this.name=TerminalUi.text(context,10.5f,TerminalUi.MUTED);this.name.setText(name);this.name.setSingleLine(true);
            value=TerminalUi.text(context,14,TerminalUi.TEXT);value.setSingleLine(true);value.setFontFeatureSettings("tnum");addView(this.name);addView(value);
            for(View text:new View[]{this.name,value})text.setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_NO);
        }
        void value(String text){if(!text.contentEquals(value.getText())){value.setText(text);setContentDescription(title+": "+text);}}
        void ink(int colour){value.setTextColor(colour);}
        void line(boolean line,float size){this.line=line;value.setTextSize(android.util.TypedValue.COMPLEX_UNIT_PX,TerminalUi.size(getContext(),size));}
        /** The width without a squeeze. */
        int wanted(){
            int any=MeasureSpec.makeMeasureSpec(0,MeasureSpec.UNSPECIFIED);name.measure(any,any);value.measure(any,any);
            return getPaddingLeft()+getPaddingRight()+(line?name.getMeasuredWidth()+TerminalUi.dp(getContext(),10)+value.getMeasuredWidth():Math.max(name.getMeasuredWidth(),value.getMeasuredWidth()));
        }
        @Override protected void onMeasure(int width,int height){
            int room=Math.max(0,MeasureSpec.getSize(width)-getPaddingLeft()-getPaddingRight()),any=MeasureSpec.makeMeasureSpec(0,MeasureSpec.UNSPECIFIED);
            value.measure(MeasureSpec.makeMeasureSpec(room,MeasureSpec.AT_MOST),any);name.measure(MeasureSpec.makeMeasureSpec(line?Math.max(0,room-value.getMeasuredWidth()):room,MeasureSpec.AT_MOST),any);
            int tall=line?Math.max(name.getMeasuredHeight(),value.getMeasuredHeight()):name.getMeasuredHeight()+TerminalUi.dp(getContext(),3)+value.getMeasuredHeight();
            setMeasuredDimension(MeasureSpec.getSize(width),resolveSize(tall+getPaddingTop()+getPaddingBottom(),height));
        }
        @Override protected void onLayout(boolean changed,int left,int top,int right,int bottom){
            int x=getPaddingLeft(),y=getPaddingTop();
            if(line){
                int base=y+Math.max(name.getBaseline(),value.getBaseline()),end=right-left-getPaddingRight();
                name.layout(x,base-name.getBaseline(),x+name.getMeasuredWidth(),base-name.getBaseline()+name.getMeasuredHeight());value.layout(end-value.getMeasuredWidth(),base-value.getBaseline(),end,base-value.getBaseline()+value.getMeasuredHeight());
            }else{name.layout(x,y,x+name.getMeasuredWidth(),y+name.getMeasuredHeight());y+=name.getMeasuredHeight()+TerminalUi.dp(getContext(),3);value.layout(x,y,x+value.getMeasuredWidth(),y+value.getMeasuredHeight());}
        }
    }
    private int dp(float value){return TerminalUi.dp(getContext(),value);}
    /** Side by side only while every value fits its column in full. */
    private boolean narrow(int width){
        if(TerminalUi.large(getContext()))return true;
        for(Reading cell:new Reading[]{network,signal,traffic}){cell.line(cell==traffic,cell==traffic?12:14);cell.setPadding(dp(12),dp(8),cell==traffic?dp(12):0,0);}
        return network.wanted()>width*FIRST/ALL||signal.wanted()>width*SECOND/ALL||traffic.wanted()>width*(FIRST+SECOND)/ALL;
    }
    @Override protected void onMeasure(int widthSpec,int heightSpec){
        int width=MeasureSpec.getSize(widthSpec),any=MeasureSpec.makeMeasureSpec(0,MeasureSpec.UNSPECIFIED),height;list=narrow(width);
        if(list){
            height=dp(2);
            for(Reading cell:new Reading[]{network,signal,traffic}){cell.line(true,12);cell.setPadding(dp(12),dp(9),dp(12),dp(9));cell.measure(MeasureSpec.makeMeasureSpec(width,MeasureSpec.EXACTLY),any);height+=cell.getMeasuredHeight();}
            for(Spinner choice:new Spinner[]{countries,transports})if(choice!=null){choice.measure(MeasureSpec.makeMeasureSpec(width,MeasureSpec.EXACTLY),any);height+=choice.getMeasuredHeight();}
        }else{
            int row=dp(52);
            if(countries!=null){
                int side=width-width*(FIRST+SECOND)/ALL;
                for(Spinner choice:new Spinner[]{countries,transports}){choice.measure(MeasureSpec.makeMeasureSpec(side,MeasureSpec.EXACTLY),any);row=Math.max(row,choice.getMeasuredHeight());}
                for(Spinner choice:new Spinner[]{countries,transports})TerminalUi.exact(choice,side,row);
            }
            TerminalUi.exact(network,width*FIRST/ALL,row);TerminalUi.exact(signal,width*SECOND/ALL,row);TerminalUi.exact(traffic,width*(FIRST+SECOND)/ALL,row);
            height=2*row+dp(2);
        }
        setMeasuredDimension(width,height);
    }
    @Override protected void onLayout(boolean changed,int left,int top,int right,int bottom){
        int y=dp(1);
        if(list){for(View child:new View[]{network,signal,traffic,countries,transports})if(child!=null)y=place(child,0,y);return;}
        int row=network.getMeasuredHeight(),side=(right-left)*(FIRST+SECOND)/ALL;
        place(network,0,y);place(signal,network.getMeasuredWidth(),y);place(traffic,0,y+row);
        if(countries!=null){place(countries,side,y);place(transports,side,y+row);}
    }
    private static int place(View view,int left,int top){view.layout(left,top,left+view.getMeasuredWidth(),top+view.getMeasuredHeight());return top+view.getMeasuredHeight();}
    @Override protected void onDraw(Canvas canvas){
        float d=getResources().getDisplayMetrics().density,line=TerminalUi.stroke(getContext(),1);
        paint.setStyle(Paint.Style.STROKE);paint.setColor(TerminalUi.LINE);paint.setStrokeWidth(line);
        if(list){for(View child:new View[]{signal,traffic,countries,transports})if(child!=null)canvas.drawLine(line,child.getTop()+line/2,getWidth()-line,child.getTop()+line/2,paint);return;}
        float side=traffic.getRight(),middle=traffic.getTop()+line/2;
        canvas.drawLine(line,middle,getWidth()-line,middle,paint);canvas.drawLine(side+line/2,line,side+line/2,getHeight()-line,paint);
        readings.wave(canvas,paint,wave,12*d,traffic.getBottom()-26*d,side-12*d,traffic.getBottom()-8*d,d);
    }
    @Override protected void dispatchDraw(Canvas canvas){
        super.dispatchDraw(canvas);if(!advice||transports==null)return;
        float line=TerminalUi.stroke(getContext(),1);paint.setStyle(Paint.Style.STROKE);paint.setColor(TerminalUi.AMBER);paint.setStrokeWidth(line);
        canvas.drawRect(transports.getLeft()+(list?line/2:line*1.5f),transports.getTop()+line/2,getWidth()-line/2,getHeight()-line/2,paint);
    }
}
