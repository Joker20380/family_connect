package com.familyconnect.app;

import android.app.Activity;
import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.Path;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

/** The screen «Маршрут»: the whole globe, the servers with one button, and what the phone knows about the connection. On a phone on its side the globe stays at the left. */
final class RoutePage extends LinearLayout {
    final RouteMapView map;
    /** The rows of the servers; the activity fills them. */
    final LinearLayout servers;
    final TextView message;
    private final Tag tag;private final android.widget.ImageView placeIcon;private final TextView placeName,placeNote,address,way,network,traffic,battery,messages,check;private final View addressRow,wave;
    private boolean on;

    RoutePage(Activity activity,NetworkReadings readings,Button press,Runnable locate,Runnable checkAddress){
        super(activity);boolean aside=TerminalUi.aside(activity)&&getResources().getConfiguration().screenWidthDp>=600;setOrientation(aside?HORIZONTAL:VERTICAL);
        LinearLayout left=this;
        if(aside){left=new LinearLayout(activity);left.setOrientation(VERTICAL);LayoutParams place=new LayoutParams(dp(338),-1);place.rightMargin=dp(8);addView(left,place);}
        tag=new Tag(activity);TerminalUi.titleHeader(left,R.string.dashboard_route_short).addView(tag);map=new RouteMapView(activity);
        LinearLayout column=new LinearLayout(activity);column.setOrientation(VERTICAL);
        LayoutParams place=aside?new LayoutParams(-1,0,1):new LayoutParams(-1,dp(Ui60Presentation.globeHeight(getResources().getConfiguration().screenWidthDp,getResources().getConfiguration().screenHeightDp)));place.topMargin=-dp(1);
        if(aside)left.addView(map,place);else{place.topMargin=0;place.bottomMargin=dp(8);column.addView(map,place);}
        ScrollView scroll=new ScrollView(activity);scroll.setVerticalScrollBarEnabled(false);scroll.addView(column);LayoutParams rest=aside?new LayoutParams(0,-1,1):new LayoutParams(-1,0,1);if(!aside)rest.topMargin=-dp(1);addView(scroll,rest);

        LinearLayout choice=Rows.frame(column);
        LinearLayout row=Rows.row(activity,54);placeIcon=Rows.icon(row,R.drawable.ic_place,TerminalUi.AMBER,20,13);LinearLayout words=Rows.words(row);placeName=Rows.name(words,"",TerminalUi.TEXT);placeNote=Rows.note(words,"",TerminalUi.MUTED);Rows.press(row,locate);choice.addView(row);
        servers=Rows.list(activity);choice.addView(servers);
        LinearLayout last=new LinearLayout(activity);last.setOrientation(VERTICAL);last.setPadding(dp(12),dp(10),dp(12),dp(12));choice.addView(last);
        message=TerminalUi.text(activity,12,TerminalUi.TEXT);message.setLineSpacing(0,1.2f);message.setPadding(dp(2),0,dp(2),dp(10));message.setVisibility(GONE);last.addView(message);
        if(press.getParent()!=null)((ViewGroup)press.getParent()).removeView(press);last.addView(press,new LayoutParams(-1,-2));

        LinearLayout list=Rows.frame(column);Rows.heading(list,R.string.route_details);
        address=Rows.fact(list,R.string.route_ip);addressRow=(View)address.getParent().getParent();check=Rows.link((LinearLayout)addressRow,R.string.route_ip_check);Rows.press(addressRow,checkAddress);
        way=Rows.fact(list,R.string.route_now);network=Rows.fact(list,R.string.live_network);traffic=Rows.fact(list,R.string.live_traffic);
        wave=new View(activity){
            private final Paint paint=new Paint(Paint.ANTI_ALIAS_FLAG);private final Path line=new Path();
            @Override protected void onDraw(Canvas canvas){float d=getResources().getDisplayMetrics().density;readings.wave(canvas,paint,line,0,d/2,getWidth(),getHeight()-d/2,d);}
        };
        if(!TerminalUi.large(activity)){place=new LayoutParams(dp(112),dp(28));place.leftMargin=dp(10);((LinearLayout)traffic.getParent().getParent()).addView(wave,place);}
        battery=Rows.fact(list,R.string.live_battery);messages=Rows.fact(list,R.string.route_messages);
        Rows.say(list,activity.getString(R.string.route_note),12,TerminalUi.MUTED,11,13);this.readings=readings;
    }
    private final NetworkReadings readings;
    private int dp(float value){return TerminalUi.dp(getContext(),value);}

    /** What is known about the place of the phone: a text of {@link RouteLocation}. */
    void place(int state){
        boolean asked=state!=R.string.route_location_permission;placeIcon.setColorFilter(asked?TerminalUi.MINT:TerminalUi.AMBER);placeName.setText(asked?R.string.route_place:R.string.route_locate);
        placeNote.setText(!asked?R.string.route_place_ask:state==R.string.route_location_ready?R.string.route_place_note:state);
    }
    /** way: the method in use or being tried; seen: the answer about the address, empty when it was not asked. */
    void show(HomeState state,boolean busy,String chosen,String way,String seen){
        Context context=getContext();tag.show(state);on=state.on();
        Rows.set(this.way,on?chosen.equals("auto")?context.getString(R.string.route_now_auto,way):way:state.busy()?context.getString(R.string.route_now_busy,way):context.getString(R.string.home_off));
        Rows.set(address,seen.isEmpty()?context.getString(on?R.string.route_ip_on:R.string.route_ip_off):seen);check.setVisibility(on?VISIBLE:GONE);addressRow.setEnabled(on&&!busy);check.setAlpha(busy?.45f:1);
        boolean offline=readings.kind==NetworkReadings.Kind.NONE;network.setTextColor(offline?TerminalUi.CORAL:TerminalUi.MUTED);
        Rows.set(network,readings.signal==NetworkReadings.UNKNOWN?readings.network(context):context.getString(R.string.route_network,readings.network(context),readings.strength(context)));
        Rows.set(traffic,readings.down<0?"—":context.getString(R.string.route_traffic,NetworkReadings.amount(context,readings.down),NetworkReadings.amount(context,readings.up)));wave.invalidate();
        int level=context.getSystemService(android.os.BatteryManager.class).getIntProperty(android.os.BatteryManager.BATTERY_PROPERTY_CAPACITY);Rows.set(battery,level>=0&&level<=100?level+"%":"—");
        String path=path(context);Rows.set(messages,context.getString(R.string.route_messages_note,path.isEmpty()?"—":path));
    }
    /** The path of the messages in plain words, or nothing while they are not connected. */
    static String path(Context context){
        String route=ChatRuntime.configuredRoute();
        return route.equals("DIRECT")?context.getString(R.string.path_direct):route.equals("SERVICE_ONLY")?TransportPresentation.MESH:route.equals("EXISTING_EXIT")?context.getString(R.string.path_existing,TransportPresentation.MESH):route.equals("—")?"":route;
    }

    /** One word about the state with a sign of its own: the colour alone never says it. */
    static final class Tag extends TextView {
        private HomeState state;
        Tag(Context context){super(context);TerminalUi.textStyle(this,13,TerminalUi.MUTED);setIncludeFontPadding(false);setSingleLine(true);LinearLayout.LayoutParams place=new LinearLayout.LayoutParams(-2,-2);place.leftMargin=TerminalUi.dp(context,8);setLayoutParams(place);setGravity(Gravity.CENTER_VERTICAL);}
        void show(HomeState next){
            if(state==next)return;
            state=next;boolean idle=next==HomeState.OFF||next==HomeState.DISCONNECTING||next==HomeState.OFFLINE||!next.open();setText(next.tag);
            Sign.before(this,idle?Sign.Shape.SQUARE:next.route==RouteSign.CONNECTED?Sign.Shape.LAMP:next.broken()||next==HomeState.UNFINISHED?Sign.Shape.CROSS:Sign.Shape.DIAMOND,idle?TerminalUi.MUTED:TerminalUi.ink(next.route));
        }
    }
}
