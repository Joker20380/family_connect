package com.familyconnect.app;

import java.util.List;
import static com.familyconnect.app.ConnectivityOrchestrator.*;

/**
 * MESH works through either of the two servers. When the chosen one is silent or takes no more phones, the attempt goes
 * on through the other one, and the application names the server that is really used.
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
        /** Leaves nothing of a failed attempt but the interface that holds the traffic back. */
        void close() throws Exception;
        /** Everything from now on concerns this server. */
        void uses(String server);
        /** The server that is asked second at the moment, or null. */
        String avoided();
        void avoid(String server);
    }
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
        String chosen=servers.get(0),first=working!=null?working:chosen;
        if(servers.size()<2) { host.uses(chosen);host.open(chosen,deadline,0);return; }
        String other=servers.get(1);
        if(working==null&&chosen.equals(host.avoided()))first=other;
        String second=first.equals(chosen)?other:chosen;
        host.uses(first);
        Exception refusal;
        try {
            long left=deadline-host.now();
            host.open(first,deadline-Math.min(OTHER_MS,left/2),ANSWER_MS);
            working=first;return;
        } catch(Exception failure) {
            if(!concernsServer(failure))throw failure;
            refusal=failure;
        }
        host.check(deadline);host.close();host.check(deadline);
        host.uses(second);
        try { host.open(second,deadline,0); }
        catch(Exception failure) {
            // Neither of them answered, so this says nothing about the servers and the choice stays as it was.
            host.uses(chosen);working=null;
            throw concernsServer(failure)&&repeats(refusal)?refusal:failure;
        }
        working=second;host.avoid(first);
    }
    /** A refused access, a stop or a fault of the phone itself would be the same with every server. */
    private static boolean concernsServer(Exception failure) {
        Failure reason=classify(failure);return reason==Failure.BOOTSTRAP_UNAVAILABLE||reason==Failure.NETWORK;
    }
    /** The orchestrator tries again by itself after such a failure. */
    private static boolean repeats(Exception failure) {
        return classify(failure)==Failure.NETWORK||failure instanceof Rejected&&((Rejected)failure).temporaryBootstrap;
    }

    /** Tells from the steps of a start whether the server in the shared room says anything. */
    static final class Silence {
        private final long patience;
        private long joined=-1;
        private boolean answered;
        Silence(long patience) { this.patience=patience; }
        boolean watches() { return patience>0&&!answered; }
        void step(String name,long now) {
            if("bootstrap_carrier_connected".equals(name)&&joined<0)joined=now;
            else if("bootstrap_family_auth".equals(name))answered=true;
        }
        boolean over(long now) { return watches()&&joined>=0&&now-joined>=patience; }
    }
}
