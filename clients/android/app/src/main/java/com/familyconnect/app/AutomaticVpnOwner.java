package com.familyconnect.app;

import android.content.Context;
import android.content.Intent;
import android.net.ConnectivityManager;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.net.VpnService;
import android.os.ParcelFileDescriptor;
import java.util.concurrent.TimeUnit;

final class AutomaticVpnOwner {
    private final Context context;
    private TcpVpnService service;
    private ParcelFileDescriptor tun;
    private Network underlay;
    private final AppVpnAndroid applications;
    AutomaticVpnOwner(Context context) { this(context,new AppVpnAndroid(context,AppVpnPolicy.all())); }
    AutomaticVpnOwner(Context context,AppVpnAndroid applications) { this.context=context;this.applications=applications; }
    void open(Runnable revoked) throws Exception {
        if(service!=null)throw new IllegalStateException("Owner already open");
        if(VpnService.prepare(context)!=null)throw new ConnectivityOrchestrator.Rejected(ConnectivityOrchestrator.Failure.AUTH);
        ConnectivityManager manager=context.getSystemService(ConnectivityManager.class);
        if(manager==null)throw new ConnectivityOrchestrator.Rejected(ConnectivityOrchestrator.Failure.TRANSPORT_UNAVAILABLE);
        Network active=manager.getActiveNetwork();
        NetworkCapabilities current=manager.getNetworkCapabilities(active);
        if(current!=null&&current.hasTransport(NetworkCapabilities.TRANSPORT_VPN))
            throw new ConnectivityOrchestrator.Rejected(ConnectivityOrchestrator.Failure.CONFIGURATION);
        try { underlay=UnderlayAndroid.select(manager); }
        catch(java.io.IOException unavailable) { throw new ConnectivityOrchestrator.Rejected(ConnectivityOrchestrator.Failure.TRANSPORT_UNAVAILABLE); }
        context.startService(new Intent(context,TcpVpnService.class));
        service=TcpVpnService.ready.get(3,TimeUnit.SECONDS);service.revoked=revoked;
        replace(builder());
    }
    TcpVpnService service() { return service; }
    UnderlayAndroid meshUnderlay() {
        return new UnderlayAndroid(context.getSystemService(ConnectivityManager.class),underlay,service);
    }
    /** Every new MESH attempt starts on the current network instead of one that may have gone. */
    void refreshUnderlay() throws ConnectivityOrchestrator.Rejected {
        try { underlay=UnderlayAndroid.select(context.getSystemService(ConnectivityManager.class)); }
        catch(java.io.IOException unavailable) { throw new ConnectivityOrchestrator.Rejected(ConnectivityOrchestrator.Failure.TRANSPORT_UNAVAILABLE); }
    }
    boolean underlayAvailable() { return underlay!=null&&meshUnderlay().available(); }
    String resolver() throws ConnectivityOrchestrator.Rejected {
        try { return meshUnderlay().resolver(); }
        catch(java.io.IOException unavailable) { throw new ConnectivityOrchestrator.Rejected(ConnectivityOrchestrator.Failure.TRANSPORT_UNAVAILABLE); }
    }
    VpnService.Builder builder() {
        return service.new Builder().setSession("Family Connect").setMtu(1280)
            .addAddress("10.79.0.2",32).addAddress("fd79:fc::2",128)
            .addRoute("0.0.0.0",0).addRoute("::",0).addDnsServer("10.79.0.1").setBlocking(false);
    }
    ParcelFileDescriptor replace(VpnService.Builder builder) throws Exception {
        ParcelFileDescriptor next=applications.establish(builder);
        if(next==null)throw new ConnectivityOrchestrator.Rejected(ConnectivityOrchestrator.Failure.AUTH);
        ParcelFileDescriptor previous=tun;tun=next;Diagnostics.vpn(context,true);
        if(previous!=null)previous.close();
        return next;
    }
    void block() throws Exception { if(service!=null)replace(builder()); }
    void close() throws Exception {
        if(tun!=null) { tun.close();tun=null;Diagnostics.vpn(context,false); }
        if(service!=null) { service.revoked=null;service.stopSelf();service.stopped.get(3,TimeUnit.SECONDS);service=null; }
        underlay=null;
    }
}
