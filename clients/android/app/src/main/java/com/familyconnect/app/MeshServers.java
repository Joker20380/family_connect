package com.familyconnect.app;

import java.util.List;
import static com.familyconnect.app.ConnectivityOrchestrator.*;

/**
 * MESH works through either of the two servers. When the chosen one is silent or takes no more phones, the attempt goes
 * on through the other one, and the application names the server that is really used. A lost session goes on through the
 * other server at once: the first one may be gone, and after a change of the network it still holds the old session.
 */
final class MeshServers {
    /** The end of the time belongs to the other server, however slow the first one was. */
    static final long OTHER_MS=80000;
    /** A working server answers in the shared room within seconds, one of a version before the veil after about ten. */
    static final long ANSWER_MS=15000;
    /** A server that did not take the phone, while the other one did, is asked second for this long. */
    static final long AVOID_MS=1800000;

    interface Host {
        long now();
        /** Throws when the connection is no longer wanted or its time is over. */
        void check(long deadline) throws Exception;
        /** One attempt. A patience above zero ends it as soon as the server has been silent for so long. */
        void open(String server,long deadline,long patience) throws Exception;
        /** Leaves nothing of an attempt but the interface that holds the traffic back. The screen shows a fault of the server. */
        void close(boolean fault) throws Exception;
        /** Everything from now on concerns this server. */
        void uses(String server);
        /** The server that is asked second at the moment, or null. */
        String avoided();
        void avoid(String server);
        /** Whether the phone has valid settings for this server, so that a start need not wait for the settings server. */
        boolean prepared(String server);
        /** Whether this server, which nobody has picked by hand, has clearly more to do than the other one. */
        boolean busier(String server,String other);
    }
    /** The settings server sent newer settings during a start with those that the phone had kept. No server is at fault. */
    static final class Outdated extends java.io.IOException {}
    private final Host host;
    private final List<String> servers;
    private String working;

    /** The chosen server comes first, an empty rest means that there is no other one. */
    MeshServers(Host host,List<String> servers) { this.host=host;this.servers=List.copyOf(servers); }

    static List<String> of(String chosen) {
        String first=RestrictedGateway.target(chosen);
        return List.of(first,RestrictedGateway.PRIMARY.equals(first)?RestrictedGateway.SECONDARY:RestrictedGateway.PRIMARY);
    }
    static boolean avoided(long since,long now) { return since>0&&now>=since&&now-since<AVOID_MS; }

    void open(long deadline) throws Exception {
        String chosen=servers.get(0);
        if(servers.size()<2) { host.uses(chosen);ask(chosen,deadline,0);return; }
        String first=chosen;
        if(working!=null) { first=other(working);if(!host.prepared(first))first=working; }
        else if(host.busier(chosen,other(chosen)))first=other(chosen);
        if(first.equals(host.avoided()))first=other(first);
        String second=other(first);
        host.uses(first);
        Exception refusal;
        try {
            long left=deadline-host.now();
            ask(first,deadline-Math.min(OTHER_MS,left/2),ANSWER_MS);
            working=first;return;
        } catch(Exception failure) {
            if(!concernsServer(failure))throw failure;
            refusal=failure;
        }
        host.check(deadline);host.close(true);host.check(deadline);
        host.uses(second);
        try { ask(second,deadline,0); }
        catch(Exception failure) {
            // Neither of them answered, so this says nothing about the servers and the choice stays as it was.
            host.uses(chosen);working=null;
            throw concernsServer(failure)&&repeats(refusal)?refusal:failure;
        }
        working=second;host.avoid(first);
    }
    /** The server took the phone, but no traffic comes through it: the next attempts prefer the other one. */
    void carriesNothing() { if(working!=null&&servers.size()>1)host.avoid(working); }
    private String other(String server) { return servers.get(0).equals(server)?servers.get(1):servers.get(0); }
    /** One server. When only the settings were outdated, it is asked once more with the new ones. */
    private void ask(String server,long deadline,long patience) throws Exception {
        try { host.open(server,deadline,patience); }
        catch(Outdated newer) {
            host.check(deadline);host.close(false);host.check(deadline);
            host.open(server,deadline,patience);
        }
    }
    /** A refused access, a stop or a fault of the phone itself would be the same with every server. */
    private static boolean concernsServer(Exception failure) {
        Failure reason=classify(failure);return reason==Failure.BOOTSTRAP_UNAVAILABLE||reason==Failure.NETWORK;
    }
    /** The orchestrator tries again by itself after such a failure. */
    private static boolean repeats(Exception failure) {
        return classify(failure)==Failure.NETWORK||failure instanceof Rejected&&((Rejected)failure).temporaryBootstrap;
    }

    /** Tells from the steps of a start whether the server says anything where this phone looks for it. */
    static final class Silence {
        private final long patience;
        private long joined=-1;
        private boolean answered;
        Silence(long patience) { this.patience=patience; }
        boolean answered() { return answered; }
        void step(String name,long now) {
            if(("bootstrap_carrier_connected".equals(name)||"bootstrap_meeting_entered".equals(name))&&joined<0)joined=now;
            else if("bootstrap_family_auth".equals(name))answered=true;
        }
        boolean over(long now) { return patience>0&&!answered&&joined>=0&&now-joined>=patience; }
    }
}
