package com.familyconnect.app;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.drawable.Drawable;
import android.view.View;
import android.view.ViewGroup;
import android.widget.ScrollView;

/** The main screen with the readings: the wheel with the load of the server, the state, the network with the choice of a server, and the map. */
final class HomeFull extends ScrollView {
    final TerminalUi.Dial dial;final StateBlock state;final LiveNetworkPanel readings;final RouteMapView map;final HomeHead head;final LoadLine load;final ModeSwitch mode;
    private final Body body;private final boolean large=TerminalUi.large(getContext());
    HomeFull(Context context,TerminalUi.Dial dial,LiveNetworkPanel readings,RouteMapView map,Runnable change){
        super(context);this.dial=dial;this.readings=readings;this.map=map;state=new StateBlock(context);head=new HomeHead(context,false);load=new LoadLine(context);mode=new ModeSwitch(context,false,change);
        map.compactPreview();setVerticalScrollBarEnabled(false);body=new Body(context);addView(body,new LayoutParams(-1,-2));
    }
    /** Without access there is nothing to choose and nothing to measure. */
    void show(HomeState home){
        state.closed(!home.open());int shown=home.open()?VISIBLE:GONE;for(View part:new View[]{readings,load})if(part.getVisibility()!=shown)part.setVisibility(shown);readings.advice(home.advice());
        Rows.set(state.title,getContext().getString(home.title),TerminalUi.ink(home.route));
    }
    @Override protected void onMeasure(int width,int height){body.window=MeasureSpec.getSize(height);body.forceLayout();super.onMeasure(width,height);}

    private final class Body extends ViewGroup {
        private final Drawable frame;private int window,wheel,start,below,gap,left,mapHeight,loadHeight;private boolean beside;
        Body(Context context){
            super(context);setWillNotDraw(false);frame=TerminalUi.frame(context,TerminalUi.SURFACE,TerminalUi.FRAME);
            for(View child:new View[]{head,dial,state,readings,map,load,mode})addView(child);
        }
        private int dp(float value){return TerminalUi.dp(getContext(),value);}
        private int asDp(int pixels){return (int)Math.floor(pixels/getResources().getDisplayMetrics().density);}
        private void fit(View view,int width){view.measure(MeasureSpec.makeMeasureSpec(width,MeasureSpec.EXACTLY),MeasureSpec.makeMeasureSpec(0,MeasureSpec.UNSPECIFIED));}
        private boolean shown(View view){return view.getVisibility()!=GONE;}
        @Override protected void onMeasure(int widthSpec,int heightSpec){
            int width=MeasureSpec.getSize(widthSpec),any=MeasureSpec.makeMeasureSpec(0,MeasureSpec.UNSPECIFIED),height;gap=dp(8);
            int side=large?0:HomeSizes.beside(asDp(width),asDp(window));beside=side>0;state.beside=beside;left=beside?dp(side)+dp(2)+gap:0;
            fit(head,width-left);fit(state,width-left);if(shown(readings))fit(readings,width-left);
            HomeHead.letters(load,mode,beside||large?Integer.MAX_VALUE:width);mode.measure(any,any);if(shown(load))load.measure(MeasureSpec.makeMeasureSpec(width-dp(24),MeasureSpec.AT_MOST),any);loadHeight=large&&shown(load)?load.getMeasuredHeight()+dp(7):0;
            // The frames share their lines: each next one begins on the last line of the one above.
            int words=head.getMeasuredHeight()+(beside?-dp(1):0)+state.getMeasuredHeight()+loadHeight+dp(1)+(shown(readings)?readings.getMeasuredHeight()+gap:0)+gap;
            if(beside){wheel=dp(side);dial.radius(Wheel.fitting(side));mapHeight=Math.max(dp(72),window-words);height=words+mapHeight;map.joined(false);}
            else{
                int more=state.getMeasuredHeight()-state.usual();HomeSizes sizes=HomeSizes.full(asDp(width),asDp(window-words+more),(int)Math.ceil(more/getResources().getDisplayMetrics().density),large);
                wheel=dp(sizes.wheel);start=dp(sizes.above)+(large?mode.getMeasuredHeight():0);below=dp(sizes.below);dial.radius(sizes.radius);
                // What the rounding to whole pixels leaves belongs to the map, so its frame always ends where the menu begins.
                int rest=window-words-start-wheel-below;mapHeight=sizes.scroll||rest<dp(sizes.map)-gap?dp(sizes.map):rest;map.joined(!sizes.scroll&&mapHeight==rest);height=words+start+wheel+below+mapHeight+(mapHeight==rest&&!sizes.scroll?0:gap);
            }
            TerminalUi.exact(dial,wheel,wheel);TerminalUi.exact(map,width-left,mapHeight);setMeasuredDimension(width,Math.max(height,beside?window:0));
        }
        @Override protected void onLayout(boolean changed,int l,int t,int r,int b){
            int width=r-l,y=head.getMeasuredHeight(),tall=mode.getMeasuredHeight(),from=width-mode.getMeasuredWidth();head.layout(left,0,width,y);
            if(beside){
                int x=dp(1),top=(b-t-wheel)/2;dial.layout(x,top,x+wheel,top+wheel);mode.layout(from,(y-tall)/2,width,(y-tall)/2+tall);
                load.layout(dp(12),dp(8),dp(12)+load.getMeasuredWidth(),dp(8)+load.getMeasuredHeight());
            }else{
                HomeHead.corners(load,mode,large?y-dp(6):y,width);
                y+=start;int x=(width-wheel)/2;dial.layout(x,y,x+wheel,y+wheel);y+=wheel+below;
            }
            state.layout(left,y,width,y+state.getMeasuredHeight());y+=state.getMeasuredHeight();
            if(loadHeight>0)load.layout(dp(12),y-dp(2),width-dp(12),y-dp(2)+load.getMeasuredHeight());y+=loadHeight+gap;
            if(shown(readings)){readings.layout(left,y,width,y+readings.getMeasuredHeight());y+=readings.getMeasuredHeight()+gap;}
            map.layout(left,y,width,y+mapHeight);
        }
        @Override protected void onDraw(Canvas canvas){
            int line=dp(1);
            if(beside){frame.setBounds(0,0,left-gap,getHeight());frame.draw(canvas);}
            frame.setBounds(left,head.getBottom()-line,getWidth(),state.getBottom()+loadHeight);frame.draw(canvas);
        }
    }
}
