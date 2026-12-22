package com.familyconnect.app;

import android.net.ConnectivityManager;
import android.net.LinkProperties;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.net.VpnService;
import android.os.ParcelFileDescriptor;
import java.io.IOException;
import java.net.Inet4Address;
import java.net.InetAddress;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public final class UnderlayAndroid {
    private final ConnectivityManager manager;
    private final Network network;
    private final VpnService service;

    UnderlayAndroid(ConnectivityManager manager, Network network, VpnService service) {
        this.manager=manager;this.network=network;this.service=service;
    }

    private static boolean eligible(NetworkCapabilities capabilities) {
        return capabilities!=null
            && capabilities.hasCapability(NetworkCapabilities.NET_CAPABILITY_NOT_VPN)
            && capabilities.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET);
    }

    static List<Network> ordered(ConnectivityManager manager) {
        List<Network> networks=new ArrayList<>();
        if(manager==null)return networks;
        Network active=manager.getActiveNetwork();
        Map<Network,Integer> scores=new HashMap<>();
        for(Network network:manager.getAllNetworks()) {
            NetworkCapabilities capabilities=manager.getNetworkCapabilities(network);
            if(!eligible(capabilities))continue;
            int score=capabilities.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED)?100:0;
            if(network.equals(active))score+=50;
            if(capabilities.hasTransport(NetworkCapabilities.TRANSPORT_ETHERNET))score+=30;
            else if(capabilities.hasTransport(NetworkCapabilities.TRANSPORT_WIFI))score+=20;
            else if(!capabilities.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR))score+=10;
            networks.add(network);scores.put(network,score);
        }
        networks.sort(Comparator.<Network>comparingInt(scores::get).reversed().thenComparingLong(Network::getNetworkHandle));
        return networks;
    }

    static Network select(ConnectivityManager manager)throws IOException {
        List<Network> networks=ordered(manager);
        if(networks.isEmpty())throw new IOException("Underlying network unavailable");
        return networks.get(0);
    }

    private boolean available() {
        return manager!=null&&network!=null&&eligible(manager.getNetworkCapabilities(network));
    }

    String resolver()throws IOException {
        if(!available())throw new IOException("Selected underlying network unavailable");
        LinkProperties link=manager.getLinkProperties(network);
        if(link!=null)for(InetAddress address:link.getDnsServers())
            if(address instanceof Inet4Address)return address.getHostAddress()+":53";
        throw new IOException("Selected underlying IPv4 resolver unavailable");
    }

    public boolean protect(int descriptor) {
        if(!available()||service==null||!service.protect(descriptor))return false;
        try(ParcelFileDescriptor socket=ParcelFileDescriptor.fromFd(descriptor)) {
            network.bindSocket(socket.getFileDescriptor());
            return true;
        }catch(IOException|SecurityException unavailable) { return false; }
    }
}
