package com.familyconnect.app;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.drawable.Drawable;
import android.view.View;
import android.view.ViewGroup;
import android.widget.ScrollView;

/** The main screen with the readings: the wheel, the state, the network with the choice of a server, and the map. */
final class HomeFull extends ScrollView {
    final TerminalUi.Dial dial;final StateBlock state;final LiveNetworkPanel readings;final RouteMapView map;final HomeHead head;
    private final Body body;
    HomeFull(Context context,TerminalUi.Dial dial,LiveNetworkPanel readings,RouteMapView map,Runnable change){
        super(context);this.dial=dial;this.readings=readings;this.map=map;state=new StateBlock(context);head=new HomeHead(context,false,change);
        map.compactPreview();setVerticalScrollBarEnabled(false);body=new Body(context);addView(body,new LayoutParams(-1,-2));
    }
    /** Without access there is nothing to choose and nothing to measure. */
    void show(HomeState home){
        state.load(home.open());int shown=home.open()?VISIBLE:GONE;if(readings.getVisibility()!=shown)readings.setVisibility(shown);readings.advice(home.advice());
        String title=getContext().getString(home.title);if(!title.contentEquals(state.title.getText()))state.title.setText(title);
        state.title.setTextColor(TerminalUi.ink(home.route));
    }
    @Override protected void onMeasure(int width,int height){body.window=MeasureSpec.getSize(height);body.forceLayout();super.onMeasure(width,height);}

    private final class Body extends ViewGroup {
        private final Drawable frame;private int window,wheel,gap,left,mapHeight;private boolean beside,scroll;
        Body(Context context){
            super(context);setWillNotDraw(false);frame=TerminalUi.frame(context,TerminalUi.SURFACE,TerminalUi.FRAME);
            for(View child:new View[]{head,dial,state,readings,map})addView(child);
        }
        private int dp(float value){return TerminalUi.dp(getContext(),value);}
        private int asDp(int pixels){return (int)Math.floor(pixels/getResources().getDisplayMetrics().density);}
        private void fit(View view,int width){view.measure(MeasureSpec.makeMeasureSpec(width,MeasureSpec.EXACTLY),MeasureSpec.makeMeasureSpec(0,MeasureSpec.UNSPECIFIED));}
        private int readings(){return readings.getVisibility()==GONE?0:readings.getMeasuredHeight()+gap;}
        @Override protected void onMeasure(int widthSpec,int heightSpec){
            int width=MeasureSpec.getSize(widthSpec),height;gap=dp(8);
            int side=TerminalUi.large(getContext())?0:HomeSizes.beside(asDp(width),asDp(window));beside=side>0;state.beside=beside;left=beside?dp(side)+dp(2)+gap:0;wheel=dp(side);
            fit(head,width-left);fit(state,width-left);if(readings.getVisibility()!=GONE)fit(readings,width-left);
            // The frames share their lines: each next one begins on the last line of the one above.
            int words=head.getMeasuredHeight()-dp(1)+state.getMeasuredHeight()+dp(1)+readings()+gap;
            if(beside){mapHeight=Math.max(dp(72),window-words);height=words+mapHeight;scroll=height>window;}
            else{
                words+=dp(6);HomeSizes sizes=HomeSizes.full(asDp(width),asDp(window),(int)Math.ceil((words-state.getMeasuredHeight()+state.usual())/getResources().getDisplayMetrics().density),TerminalUi.large(getContext()));
                wheel=dp(sizes.wheel);int rest=window-words-wheel;scroll=sizes.scroll||rest<dp(80);mapHeight=scroll?dp(sizes.scroll?sizes.map:98):rest;height=words+wheel+mapHeight+(scroll?gap:0);
            }
            TerminalUi.exact(dial,wheel,wheel);TerminalUi.exact(map,width-left,mapHeight);map.joined(!scroll&&!beside);setMeasuredDimension(width,Math.max(height,beside?window:0));
        }
        @Override protected void onLayout(boolean changed,int l,int t,int r,int b){
            int width=r-l,y=head.getMeasuredHeight();head.layout(left,0,width,y);
            if(beside){int x=dp(1),top=(b-t-wheel)/2;dial.layout(x,top,x+wheel,top+wheel);}
            else{y+=dp(6);int x=(width-wheel)/2;dial.layout(x,y,x+wheel,y+wheel);y+=wheel;}
            state.layout(left,y,width,y+state.getMeasuredHeight());y+=state.getMeasuredHeight()+gap;
            if(readings.getVisibility()!=GONE){readings.layout(left,y,width,y+readings.getMeasuredHeight());y+=readings.getMeasuredHeight()+gap;}
            map.layout(left,y,width,y+mapHeight);
        }
        @Override protected void onDraw(Canvas canvas){
            int line=dp(1);
            if(beside){frame.setBounds(0,0,left-gap,getHeight());frame.draw(canvas);}
            frame.setBounds(left,head.getBottom()-line,getWidth(),state.getBottom());frame.draw(canvas);
        }
    }
}
