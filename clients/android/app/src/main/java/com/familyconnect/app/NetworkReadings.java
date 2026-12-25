package com.familyconnect.app;

import android.content.Context;
import android.net.ConnectivityManager;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.net.TrafficStats;
import android.os.Build;
import android.os.SystemClock;

/**
 * What the phone says about its own network: the kind, the strength of Wi-Fi and the traffic of this app.
 * The traffic counts everything the app sends, not only the VPN. Nothing is kept after the screen is closed and nothing is sent.
 */
final class NetworkReadings {
    enum Kind{NONE,WIFI,MOBILE,OTHER}
    static final int UNKNOWN=Integer.MIN_VALUE;
    /** One value a second. */
    static final int SAMPLES=48;
    Kind kind=Kind.NONE;
    /** Strength of the signal in dBm, or UNKNOWN: Android tells it for Wi-Fi only, from version 10 on. */
    int signal=UNKNOWN;
    /** KB in a second; below zero while there is nothing to tell. */
    float down=-1,up=-1;
    final float[] samples=new float[SAMPLES];int count;
    private long asked,time,received=-1,sent=-1;

    /** Asks the phone at most once a second. Returns whether there is something new to draw. */
    boolean sample(Context context,boolean connected){
        long now=SystemClock.elapsedRealtime();if(asked>0&&now-asked<900)return false;
        asked=now;ConnectivityManager manager=context.getSystemService(ConnectivityManager.class);
        NetworkCapabilities network=manager.getNetworkCapabilities(manager.getActiveNetwork());
        accept(kind(network),strength(manager,network),connected,now,TrafficStats.getUidRxBytes(android.os.Process.myUid()),TrafficStats.getUidTxBytes(android.os.Process.myUid()));
        return true;
    }
    private static Kind kind(NetworkCapabilities network){
        return network==null?Kind.NONE:network.hasTransport(NetworkCapabilities.TRANSPORT_WIFI)?Kind.WIFI:network.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR)?Kind.MOBILE:Kind.OTHER;
    }
    @SuppressWarnings("deprecation") // The callback that replaces it would run all the time; this asks only while the screen is open.
    private static int strength(ConnectivityManager manager,NetworkCapabilities network){
        if(Build.VERSION.SDK_INT<29||kind(network)!=Kind.WIFI)return UNKNOWN;
        if(!network.hasTransport(NetworkCapabilities.TRANSPORT_VPN))return network.getSignalStrength();
        // The VPN stands on top of Wi-Fi and does not know its strength.
        for(Network under:manager.getAllNetworks()){
            NetworkCapabilities wifi=manager.getNetworkCapabilities(under);
            if(kind(wifi)==Kind.WIFI&&!wifi.hasTransport(NetworkCapabilities.TRANSPORT_VPN))return wifi.getSignalStrength();
        }
        return UNKNOWN;
    }
    void accept(Kind kind,int signal,boolean connected,long now,long rx,long tx){
        this.kind=kind;this.signal=signal;
        if(!connected){forget();return;}
        if(time>0&&now>time&&received>=0&&sent>=0&&rx>=received&&tx>=sent){
            down=(rx-received)*1000f/(now-time)/1024;up=(tx-sent)*1000f/(now-time)/1024;
            if(count==SAMPLES){System.arraycopy(samples,1,samples,0,SAMPLES-1);count--;}
            samples[count++]=down+up;
        }else{count=0;down=up=-1;}
        time=now;received=rx;sent=tx;
    }
    /** Another connection has begun: its traffic is counted anew. */
    void forget(){time=0;received=sent=-1;count=0;down=up=-1;}

    String network(Context context){return context.getString(kind==Kind.NONE?R.string.live_offline:kind==Kind.WIFI?R.string.read_wifi:kind==Kind.MOBILE?R.string.read_mobile:R.string.read_other);}
    String strength(Context context){return signal==UNKNOWN?"—":context.getString(R.string.read_dbm,signal).replace('-','−');}
    /** The whole traffic of the app in a second. */
    String traffic(Context context){return down<0?"—":context.getString(R.string.read_rate,amount(context,down+up));}
    static String amount(Context context,float value){return rounded(value,context.getResources().getConfiguration().getLocales().get(0));}
    /** One figure after the point only while the number is small. */
    static String rounded(float value,java.util.Locale language){return value<0?"0":value<9.95f&&value>=.05f?String.format(language,"%.1f",value):Integer.toString(Math.round(value));}

    /** The line of the last seconds; the newest value stands at the right edge. */
    void wave(android.graphics.Canvas canvas,android.graphics.Paint paint,android.graphics.Path line,float left,float top,float right,float bottom,float density){
        paint.setStyle(android.graphics.Paint.Style.STROKE);paint.setStrokeWidth(Math.max(1,.6f*density));paint.setColor(TerminalUi.LINE);
        for(int index=0;index<3;index++){float y=top+(bottom-top)*index/2;canvas.drawLine(left,y,right,y,paint);}
        if(count==0)return;
        float most=1;for(int index=0;index<count;index++)most=Math.max(most,samples[index]);
        line.rewind();
        for(int index=0;index<count;index++){float x=right-(count-1-index)*(right-left)/(SAMPLES-1),y=bottom-samples[index]/most*(bottom-top);if(index==0)line.moveTo(x,y);else line.lineTo(x,y);}
        paint.setColor(TerminalUi.MINT);paint.setStrokeWidth(Math.max(1,.8f*density));canvas.drawPath(line,paint);
    }
}
