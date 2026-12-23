package com.familyconnect.app;

import android.content.Context;
import android.net.ConnectivityManager;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.net.NetworkRequest;
import android.os.Handler;
import android.os.Looper;
import java.util.List;
import java.util.function.Consumer;

/** Reports a different preferred physical network, including the loss of the last one. VPNs are never counted. */
final class NetworkWatcher extends ConnectivityManager.NetworkCallback {
    // Android announces one move as several events and validates the new network a moment later.
    private static final long SETTLE_MS=1000;
    private final ConnectivityManager manager;
    private final Consumer<Boolean> changed;
    private final Handler main=new Handler(Looper.getMainLooper());
    private final Runnable compare=this::compare;
    private Network current;
    private boolean watching;
    /** The callback receives whether any physical network is available; it runs on the main thread. */
    NetworkWatcher(Context context,Consumer<Boolean> changed){manager=context.getSystemService(ConnectivityManager.class);this.changed=changed;}
    private Network preferred(){List<Network> networks=UnderlayAndroid.ordered(manager);return networks.isEmpty()?null:networks.get(0);}
    synchronized void start(){
        if(manager==null||watching)return;
        current=preferred();
        try{
            manager.registerNetworkCallback(new NetworkRequest.Builder().addCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET)
                .addCapability(NetworkCapabilities.NET_CAPABILITY_NOT_VPN).build(),this);
            watching=true;
        }catch(RuntimeException unavailable){} // The periodic health check still works without early notice.
    }
    synchronized void stop(){
        if(!watching)return;
        watching=false;main.removeCallbacks(compare);manager.unregisterNetworkCallback(this);
    }
    private synchronized void settle(){if(watching){main.removeCallbacks(compare);main.postDelayed(compare,SETTLE_MS);}}
    private void compare(){
        final Network next;
        synchronized(this){
            if(!watching)return;
            next=preferred();if(next==null?current==null:next.equals(current))return;
            current=next;
        }
        changed.accept(next!=null);
    }
    @Override public void onAvailable(Network network){settle();}
    @Override public void onLost(Network network){settle();}
    @Override public void onCapabilitiesChanged(Network network,NetworkCapabilities capabilities){settle();}
}
