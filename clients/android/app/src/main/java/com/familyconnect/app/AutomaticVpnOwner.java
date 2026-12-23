package com.familyconnect.app;

import android.content.Context;
import android.content.Intent;
import android.net.ConnectivityManager;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.net.VpnService;
import android.os.Build;
import android.os.ParcelFileDescriptor;
import java.util.concurrent.TimeUnit;

final class AutomaticVpnOwner {
    private final Context context;
    private TcpVpnService service;
    private ParcelFileDescriptor tun;
    private Network underlay;
    private final AppVpnAndroid applications;
    private final WaitingDns waiting=new WaitingDns(android.os.SystemClock::elapsedRealtime);
    private enum Stage { OPENING, BLOCKING, TUNNEL }
    private Stage stage=Stage.TUNNEL;
    AutomaticVpnOwner(Context context) { this(context,new AppVpnAndroid(context,AppVpnPolicy.all())); }
    AutomaticVpnOwner(Context context,AppVpnAndroid applications) { this.context=context;this.applications=applications; }
    void open(Runnable revoked) throws Exception { open(revoked,false); }
    /** {@code waits}: no tunnel follows at once, so the names wait from the beginning, in the only interface. */
    void open(Runnable revoked,boolean waits) throws Exception {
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
        // Android 9 looks only at the first interface to see whether the VPN has a DNS server. Named later, it would never
        // be asked, and every name would go past the VPN until the end, so there the names wait from the beginning.
        if(waits||Build.VERSION.SDK_INT==Build.VERSION_CODES.P)block();
        else { replace(closed());stage=Stage.OPENING; }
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
    /**
     * The first interface takes all traffic but names no DNS server. Android uses a new server before the interface that
     * leads to it, and a question of that moment is lost for five seconds. Without one the phone keeps its ordinary DNS
     * for a fraction of a second longer, and a tunnel that follows at once brings its own. Every other way goes through
     * {@link #hold}, so that no name leaves the phone while it waits.
     */
    private VpnService.Builder closed() {
        return service.new Builder().setSession("Family Connect").setMtu(1280)
            .addAddress("10.79.0.2",32).addAddress("fd79:fc::2",128)
            .addRoute("0.0.0.0",0).addRoute("::",0).setBlocking(false);
    }
    private VpnService.Builder builder() { return closed().addDnsServer("10.79.0.1"); }
    ParcelFileDescriptor replace(VpnService.Builder builder) throws Exception {
        ParcelFileDescriptor next=applications.establish(builder);
        if(next==null)throw new ConnectivityOrchestrator.Rejected(ConnectivityOrchestrator.Failure.AUTH);
        waiting.finish();
        stage=Stage.TUNNEL;
        synchronized(waiting) { ParcelFileDescriptor previous=tun;tun=next;if(previous!=null)previous.close(); }
        Diagnostics.vpn(context,true);
        return next;
    }
    /** Holds all traffic back while there is no tunnel. DNS questions wait for one instead of being lost. */
    void block() throws Exception {
        if(service==null||stage==Stage.BLOCKING)return;
        waiting.listen(replace(builder()).getFileDescriptor());stage=Stage.BLOCKING;
    }
    /** No tunnel follows at once: from now on the names wait as well. */
    void hold() throws Exception { if(stage==Stage.OPENING)block(); }
    /** MESH works in the interface that holds the traffic back: replacing it with the same one loses what is on its way. */
    ParcelFileDescriptor attach() throws Exception {
        if(stage!=Stage.BLOCKING)return replace(builder());
        waiting.finish();stage=Stage.TUNNEL;return tun;
    }
    /** The tunnel in the current interface works: it answers what applications asked before it. */
    void answerWaiting(VpnHealth.CarrierProbe tunnel) {
        ParcelFileDescriptor current=tun;
        waiting.answer(tunnel,packet->{ synchronized(waiting) { if(tun==current)android.system.Os.write(current.getFileDescriptor(),packet,0,packet.length); } });
    }
    void close() throws Exception {
        waiting.finish();stage=Stage.TUNNEL;
        if(tun!=null) { synchronized(waiting) { tun.close();tun=null; } Diagnostics.vpn(context,false); }
        if(service!=null) { service.revoked=null;service.stopSelf();service.stopped.get(3,TimeUnit.SECONDS);service=null; }
        underlay=null;
    }
}
