package com.familyconnect.app;

import android.net.*;
import java.io.IOException;

public final class UnderlayProbe {
    private static void require(boolean value,String label){if(!value)throw new AssertionError(label);}

    public static void main(String[] arguments)throws Exception {
        for(int sdk:new int[]{27,28,35}) {
            android.os.Build.VERSION.SDK_INT=sdk;
            selection();pinned();
        }
        System.out.println("PASS: multi-network preference, HTTPS selection, same-network MESH DNS/socket binding, denied/lost-network fail-closed; API27/28/35 stubs, not physical acceptance.");
    }

    private static void selection()throws Exception {
        android.content.Context context=new android.content.Context();
        ConnectivityManager manager=new ConnectivityManager();context.manager=manager;
        Network wifi=new Network(9),cell=new Network(2),vpn=new Network(3),ethernet=new Network(4);
        cell.caps.transport=NetworkCapabilities.TRANSPORT_CELLULAR;
        vpn.caps.notVpn=false;ethernet.caps.transport=NetworkCapabilities.TRANSPORT_ETHERNET;
        for(Network[] order:new Network[][]{{cell,wifi,vpn},{vpn,wifi,cell}}) {
            manager.networks=order;manager.active=wifi;
            require(UnderlayAndroid.select(manager)==wifi,"active Wi-Fi, independent of enumeration");
            ReadinessFetchTrace trace=new ReadinessFetchTrace();
            new ChatNetworkAndroid(context).openHttps("https://127.0.0.1:1/",trace).disconnect();
            require(trace.generation==9&&cell.opened==0&&vpn.opened==0,"HTTPS uses selected Wi-Fi");
            manager.active=cell;
            require(UnderlayAndroid.select(manager)==cell,"validated active cellular beats non-default Wi-Fi");
            manager.active=vpn;
            require(UnderlayAndroid.select(manager)==wifi,"VPN default excluded, validated Wi-Fi preferred");
            wifi.caps.validated=false;manager.active=wifi;
            require(UnderlayAndroid.select(manager)==cell,"validated cellular beats unvalidated Wi-Fi");
            cell.caps.validated=false;
            require(UnderlayAndroid.select(manager)==wifi,"restricted Internet retains active physical fallback");
            wifi.caps.validated=true;cell.caps.validated=true;
        }
        manager.active=vpn;manager.networks=new Network[]{cell,wifi,ethernet};
        require(UnderlayAndroid.select(manager)==ethernet,"validated Ethernet when VPN is default");
        Network otherWifi=new Network(8);
        for(Network[] order:new Network[][]{{wifi,otherWifi},{otherWifi,wifi}}) {
            manager.networks=order;
            require(UnderlayAndroid.select(manager)==otherWifi,"stable equal-priority tie, independent of enumeration");
        }
        manager.networks=new Network[]{cell,wifi};manager.active=wifi;
        wifi.caps.internet=false;
        require(UnderlayAndroid.select(manager)==cell,"no-Internet Wi-Fi excluded");
        wifi.caps.internet=true;
        wifi.beforeOpen=()->{throw new SecurityException("test denial");};
        try{new ChatNetworkAndroid(context).openHttps("https://127.0.0.1:1/");throw new AssertionError("must fail");}
        catch(SecurityException expected){require(cell.opened==0,"failed HTTPS must not replay on cellular");}
        wifi.beforeOpen=()->{};
        wifi.bindFailure=new IOException("test failure");
        require(!new ChatNetworkAndroid(context).protect(7)&&cell.bound==0,"failed selected bind must not switch networks");
        manager.networks=new Network[]{vpn};
        try{UnderlayAndroid.select(manager);throw new AssertionError("VPN must not be used");}catch(IOException expected){}
        require(UnderlayAndroid.ordered(null).isEmpty(),"missing manager");
    }

    private static void pinned()throws Exception {
        ConnectivityManager manager=new ConnectivityManager();
        Network wifi=new Network(9),cell=new Network(2),vpn=new Network(3);
        cell.caps.transport=NetworkCapabilities.TRANSPORT_CELLULAR;cell.link.resolver="192.0.2.54";vpn.caps.notVpn=false;
        manager.active=wifi;manager.networks=new Network[]{cell,wifi};
        VpnService service=new VpnService();
        UnderlayAndroid underlay=new UnderlayAndroid(manager,UnderlayAndroid.select(manager),service);
        manager.active=vpn;manager.networks=new Network[]{vpn,cell,wifi};
        require(underlay.resolver().equals("192.0.2.53:53")&&manager.dnsNetwork==wifi,"DNS retains pre-TUN network");
        require(underlay.protect(8)&&wifi.bound==1&&cell.bound==0&&vpn.bound==0,"protect then bind same network");
        service.allowed=false;
        require(!underlay.protect(8)&&wifi.bound==1,"VPN protect refusal prevents bind");
        service.allowed=true;wifi.bindFailure=new IOException("bind failed");
        require(!underlay.protect(8)&&cell.bound==0,"bind failure has no fallback");
        wifi.bindFailure=null;wifi.alive=false;manager.active=cell;
        int calls=service.protectedCount;
        require(!underlay.protect(8)&&service.protectedCount==calls&&cell.bound==0,"lost pinned network fails before protect");
        try{underlay.resolver();throw new AssertionError("lost DNS network");}catch(IOException expected){}
        UnderlayAndroid next=new UnderlayAndroid(manager,UnderlayAndroid.select(manager),service);
        require(next.resolver().equals("192.0.2.54:53")&&next.protect(9)&&cell.bound==1,"new session selects current cellular");
        cell.link.resolver="2001:db8::53";
        try{next.resolver();throw new AssertionError("no IPv4 resolver");}catch(IOException expected){}
        cell.link.resolver=null;
        try{next.resolver();throw new AssertionError("missing DNS");}catch(IOException expected){}
    }
}
