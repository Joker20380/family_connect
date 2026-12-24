package com.familyconnect.app;

import android.content.Context;
import android.content.SharedPreferences;
import android.net.ConnectivityManager;
import android.net.LinkProperties;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.net.RouteInfo;
import android.telephony.SubscriptionManager;
import android.telephony.TelephonyManager;
import java.net.Inet4Address;
import java.net.InetAddress;
import java.util.ArrayList;
import java.util.List;
import java.util.TreeSet;
import java.util.UUID;

/** Recognises the network where the phone is, so that Auto knows what has worked there. Android wants no permission for it. */
final class PhoneNetwork {
    private PhoneNetwork() {}
    /** The network that a new connection would use, without the VPN itself. Null when there is none or it shows no signs. */
    static String name(Context context) {
        ConnectivityManager manager=context.getSystemService(ConnectivityManager.class);
        List<Network> networks=UnderlayAndroid.ordered(manager);
        if(networks.isEmpty())return null;
        List<String> signs=signs(context,manager.getNetworkCapabilities(networks.get(0)),manager.getLinkProperties(networks.get(0)));
        return signs.isEmpty()?null:MeshNetworks.name(phone(context),signs);
    }
    static List<String> signs(Context context,NetworkCapabilities capabilities,LinkProperties link) {
        if(capabilities==null)return List.of();
        // The addresses of a mobile network change with every connection, its operator does not.
        if(capabilities.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR))return List.of("cellular",operator(context));
        if(link==null)return List.of();
        TreeSet<String> found=new TreeSet<>();
        for(RouteInfo route:link.getRoutes()) {
            InetAddress gateway=route.isDefaultRoute()?route.getGateway():null;
            if(gateway instanceof Inet4Address&&!gateway.isAnyLocalAddress())found.add("gateway "+gateway.getHostAddress());
        }
        for(InetAddress server:link.getDnsServers())if(server instanceof Inet4Address)found.add("dns "+server.getHostAddress());
        if(link.getDomains()!=null)found.add("domain "+link.getDomains());
        if(found.isEmpty())return List.of();
        List<String> result=new ArrayList<>(found);
        result.add(0,capabilities.hasTransport(NetworkCapabilities.TRANSPORT_WIFI)?"wifi":"other");
        return result;
    }
    /** The operator whose network carries the data now: abroad it is another one. */
    private static String operator(Context context) {
        try {
            TelephonyManager phone=context.getSystemService(TelephonyManager.class);
            int card=SubscriptionManager.getDefaultDataSubscriptionId();
            if(phone!=null&&card!=SubscriptionManager.INVALID_SUBSCRIPTION_ID)phone=phone.createForSubscriptionId(card);
            String code=phone==null?null:phone.getNetworkOperator();
            return code==null?"":code;
        } catch(RuntimeException unavailable) { return ""; }
    }
    private static String phone(Context context) {
        SharedPreferences saved=context.getSharedPreferences("connectivity",Context.MODE_PRIVATE);
        String number=saved.getString("network_key",null);
        if(number==null)saved.edit().putString("network_key",number=UUID.randomUUID().toString()).apply();
        return number;
    }
}
