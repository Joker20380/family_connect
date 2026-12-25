package com.familyconnect.app;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

final class ConnectivityOrchestrator {
    enum State { DISCONNECTED, CONNECTING, CONNECTED, RESTORING, FAILED, DISCONNECTING }
    enum Failure { CANCELLED, AUTH, CONFIGURATION, NETWORK, TRANSPORT_UNAVAILABLE, BOOTSTRAP_UNAVAILABLE, INTERNAL }
    static final long NORMAL_TIMEOUT_MS=12000, RESTRICTED_TIMEOUT_MS=200000, CONNECT_TIMEOUT_MS=300000;
    static final int MAX_EVENTS=128, MAX_RESTORATIONS=1;
    static final int MAX_BOOTSTRAP_RECOVERIES=2;
    static final long RECOVERY_BACKOFF_MS=30000, MAX_RECOVERY_BACKOFF_MS=120000;
    static final long RECOVERY_COOLDOWN_MS=300000, STABLE_TRAFFIC_MS=120000;
    static final long STALL_MEMORY_MS=600000;
    /** MESH that goes first has so long: the other modes are still waiting for their turn. */
    static final long AHEAD_TIMEOUT_MS=60000;
    /** Android needs a moment between two interfaces, however long the mode before was silent. */
    static final long NEXT_MODE_MS=500;
    /**
     * While the mode that is being opened says nothing, the modes after it are asked beside it, each so much later than
     * the one before. A question costs a few packets and opens no tunnel. The first answer tells where the start goes on,
     * and the mode that is being opened keeps this much of a lead over every answer.
     */
    static final long STAGGER_MS=500;
    /** How soon the host comes back while an answer that would count at once may arrive at any moment. */
    static final long LOOK_MS=200;
    /**
     * Where the service of MESH answers within a stagger, a mode that has said nothing for so long is not waited for any
     * longer. A later answer means a slow network, and there every mode keeps all its time. A mode like the silent one
     * that needed longer than this for its own answer says the same.
     */
    static final long SILENT_BESIDE_MS=1500;
    /** In place of the time since when a mode has been asked: it cannot be asked, or its stagger has not come yet. */
    private static final long NEVER=Long.MIN_VALUE,LATER=NEVER+1;
    static final String RESTRICTED="restricted";
    static final class Rejected extends Exception {
        final Failure category;
        final boolean temporaryBootstrap;
        Rejected(Failure category) { this(category,false); }
        Rejected(Failure category,boolean temporaryBootstrap) {
            super(category.name());this.category=category;
            this.temporaryBootstrap=category==Failure.BOOTSTRAP_UNAVAILABLE&&temporaryBootstrap;
        }
    }
    /** Another mode has answered beside the one that is being opened, so the connection goes on with that one. */
    static final class Heard extends java.io.IOException {
        final String mode;
        Heard(String mode) { super("Another mode answers");this.mode=mode; }
    }
    static final class Event {
        final String name,candidate;
        final Failure failure;
        final Failure triggerReason,cleanupReason;
        final State state;
        final long elapsedMs;
        Event(String name,String candidate,Failure failure,State state,long elapsedMs) {
            this(name,candidate,failure,state,elapsedMs,failure,null);
        }
        Event(String name,String candidate,Failure failure,State state,long elapsedMs,Failure triggerReason,Failure cleanupReason) {
            this.name=name;this.candidate=candidate;this.failure=failure;this.state=state;this.elapsedMs=elapsedMs;
            this.triggerReason=triggerReason;this.cleanupReason=cleanupReason;
        }
    }
    interface Host {
        long now();
        default long jitter(long maximum) { return 0; }
        default boolean networkAvailable() { return true; }
        /** The name of the present network of the phone, the same whenever it comes back there, or null. */
        default String network() { return null; }
        /** Whether lately nothing but MESH has worked in this network. */
        default boolean onlyRestricted(String network) { return false; }
        /** What has just been seen in this network. */
        default void onlyRestricted(String network,boolean only) {}
        default List<String> configure(List<String> configured,long deadline) throws Exception { return configured; }
        /**
         * Whether one can find out, beside the mode that is being opened, if this one would answer in the present network.
         * A mode that says nothing without an interface and a tunnel of its own cannot be asked.
         */
        default boolean askable(String candidate) { return false; }
        /**
         * Asks it. Tells how long ago the question left: zero for one that leaves now, less than zero if it could not
         * be asked after all.
         */
        default long ask(String candidate) { return -1; }
        /** How long the answer of a mode that was asked took, or less than zero while there is none. */
        default long answered(String candidate) { return -1; }
        /** Nobody waits for an answer any more, and nothing of the questions is left. */
        default void askNoMore() {}
        void pause(long millis) throws Exception;
        void open(String candidate,long deadline) throws Exception;
        void closeCandidate() throws Exception;
        void release() throws Exception;
        void remember(String candidate);
        void event(Event event);
    }
    private final Host host;
    private final ArrayDeque<Event> events=new ArrayDeque<>();
    private List<String> candidates=Collections.emptyList();
    private volatile Failure interrupted;
    private volatile State state=State.DISCONNECTED;
    private String selected;
    private long started;
    private int restorations;
    private volatile boolean requested;
    private long retryAt;
    private int failedSeries;
    private Failure retryReason;
    private int bootstrapRecoveries;
    private long healthySince=-1;
    // Modes whose real transfers froze, until the time when they may lead again.
    private final Map<String,Long> stalled=new HashMap<>();
    // The network where AWG and TCP were last in vain. It says nothing about any other network.
    private final Map<String,String> silentIn=new HashMap<>();
    private boolean restrictedAhead;
    // The modes after the one that is being opened, since when that one is open, and since when each of them has been
    // asked: NEVER for one that cannot be asked.
    private List<String> rivals=Collections.emptyList();
    private String opening;
    private long opened;
    private final Map<String,Long> askedAt=new HashMap<>();
    // The network where they were asked. In another one their answers say nothing.
    private String askedIn;
    // A mode gives way to an answer of one like it only once in a start: the second time it has its whole time.
    private final Set<String> passed=new HashSet<>();
    // The modes that said nothing while the service of MESH answered at once.
    private final Set<String> quiet=new HashSet<>();
    // MESH has had its lead in this start. If it fails, the others get their whole time.
    private boolean led;
    private Heard passing;
    ConnectivityOrchestrator(Host host) { this.host=host; }
    State state() { return state; }
    String selected() { return selected; }
    synchronized List<Event> events() { return new ArrayList<>(events); }
    static List<String> order(List<String> configured,String preferred,String lastGood) {
        LinkedHashSet<String> allowed=new LinkedHashSet<>();
        for(String candidate:configured) { Transport.parse(candidate);allowed.add(candidate); }
        List<String> ordered=new ArrayList<>();
        if(allowed.remove(lastGood))ordered.add(lastGood);
        if(allowed.remove(preferred))ordered.add(preferred);
        ordered.addAll(allowed);ordered.add(RESTRICTED);
        return Collections.unmodifiableList(ordered);
    }
    /** MESH is being opened before the other modes, because lately nothing else has worked in this network. */
    boolean restrictedAhead() { return restrictedAhead; }
    boolean stalledRecently(String candidate) {
        Long until=stalled.get(candidate);return until!=null&&host.now()<until;
    }
    /** A mode that recently froze stays available, but only after every other mode. */
    private List<String> stalledLast(List<String> ordered) {
        List<String> result=new ArrayList<>(),last=new ArrayList<>();
        for(String candidate:ordered)(stalledRecently(candidate)?last:result).add(candidate);
        result.addAll(last);return Collections.unmodifiableList(result);
    }
    void connect(List<String> configured,String preferred,String lastGood) {
        if(state!=State.DISCONNECTED)return;
        stalled.clear();silentIn.clear();started=host.now();restorations=0;failedSeries=0;bootstrapRecoveries=0;retryAt=0;requested=true;state=State.CONNECTING;emit("connect_requested",null,null);
        try { candidates=order(host.configure(configured,started+30000),preferred,lastGood);check(started+CONNECT_TIMEOUT_MS); }
        catch(Exception|LinkageError failure) {
            Failure reason=interrupted!=null?interrupted:classify(failure);
            emit("configuration_failed",null,reason);
            if(reason!=Failure.NETWORK){finish(reason,false);return;}
            for(String normal:List.of("awg","tcp"))emit("candidate_skipped",normal,reason);
            candidates=order(Collections.emptyList(),preferred,lastGood);
        }
        run(false);
    }
    void interrupt(Failure reason) {
        if(reason!=Failure.CANCELLED&&reason!=Failure.AUTH)throw new IllegalArgumentException();
        interrupted=reason;
        requested=false;
    }
    void check(long deadline) throws Rejected {
        if(interrupted!=null)throw new Rejected(interrupted);
        if(host.now()>=deadline)throw new Rejected(Failure.NETWORK);
    }
    void lost(Failure reason) {
        if(state!=State.CONNECTED)return;
        if(interrupted!=null)reason=interrupted;
        emit("transport_lost",selected,reason);
        state=State.RESTORING;started=host.now();
        if(!retryable(reason)||restorations++>=MAX_RESTORATIONS) { finish(reason,true);return; }
        emit("restoration_attempted",selected,reason);
        List<String> normal=new ArrayList<>(candidates);normal.remove(RESTRICTED);
        candidates=stalledLast(order(normal,selected,selected));
        run(true);
    }
    /** DNS answers but real transfers freeze: continue with another mode while one is left. */
    void transferStalled() {
        if(state!=State.CONNECTED||RESTRICTED.equals(selected))return;
        emit("transfer_stalled",selected,Failure.NETWORK);
        // Every other mode has already failed: a partly working route is better than none.
        if(stalledRecently(selected))return;
        stalled.put(selected,host.now()+STALL_MEMORY_MS);
        restorations=0;lost(Failure.NETWORK);
    }
    void transferRestored() {
        if(state==State.CONNECTED)emit("transfer_restored",selected,null);
    }
    /** AWG or TCP has answered beside a working MESH session, which is much slower: the connection goes on there. */
    void heard(String mode) {
        if(state!=State.CONNECTED||!RESTRICTED.equals(selected)||interrupted!=null||RESTRICTED.equals(mode)||!candidates.contains(mode))return;
        state=State.RESTORING;started=host.now();restorations=0;
        emit("restoration_attempted",selected,null);
        run(true,mode);
    }
    /** The phone dropped the network under this session; the server is not at fault, so reconnect at once. */
    void networkLost() { restorations=0;lost(Failure.NETWORK); }
    /** Results from the previous network say nothing about this one, so do not wait for them either. */
    void networkChanged() {
        stalled.clear();
        if(state!=State.RESTORING||retryAt==0)return;
        List<String> normal=new ArrayList<>(candidates);normal.remove(RESTRICTED);
        candidates=order(normal,null,null);
        failedSeries=0;retryAt=Math.min(retryAt,Math.max(1,host.now()));
    }
    void retryIfDue() {
        if(state!=State.RESTORING)return;
        if(interrupted!=null){finish(interrupted,true);return;}
        if(!requested||retryAt==0||host.now()<retryAt)return;
        retryAt=0;restorations=1;started=host.now();
        emit("restoration_attempted",selected,retryReason);
        run(true);
    }
    boolean needsPolling(){return state==State.CONNECTED||state==State.RESTORING;}
    void trafficHealthy(boolean good) {
        if(state!=State.CONNECTED||!good){healthySince=-1;return;}
        if(healthySince<0)healthySince=host.now();
        if(host.now()-healthySince>=STABLE_TRAFFIC_MS){restorations=0;failedSeries=0;bootstrapRecoveries=0;}
    }
    /**
     * The host says that the mode which is being opened has given no sign of life yet, and learns how long it may wait
     * for one before it says so again. Meanwhile the modes after it are asked, one stagger after another. AWG or TCP
     * that answers has the next turn, as if it had been started one stagger later and had needed as long as its answer
     * took. The service of MESH proves only that the network is alive: then nobody who stays silent is waited for long,
     * and the turn goes to the first mode whose answer nobody has, at last to MESH.
     */
    long silent() throws Heard {
        if(rivals.isEmpty()||interrupted!=null)return Long.MAX_VALUE;
        long now=host.now(),waited=now-opened,soon=Long.MAX_VALUE;
        boolean open=false;
        for(int index=0;index<rivals.size();index++) {
            String rival=rivals.get(index);
            Long asked=askedAt.get(rival);
            if(asked==null)askedAt.put(rival,asked=stalledRecently(rival)||!host.askable(rival)?NEVER:LATER);
            if(asked==LATER) {
                long turn=(index+1)*STAGGER_MS;
                if(waited<turn) { soon=Math.min(soon,turn-waited);open=true;continue; }
                long ago=host.ask(rival);askedAt.put(rival,asked=ago<0?NEVER:now-ago);
            }
            open|=asked!=NEVER;
        }
        if(!open)return Long.MAX_VALUE;
        int mesh=rivals.indexOf(RESTRICTED);
        if(!passed.contains(opening))for(int index=0;index<rivals.size();index++) {
            long asked=index==mesh?NEVER:askedAt.get(rivals.get(index));
            if(asked==NEVER||asked==LATER)continue;
            long turn=(index+1)*STAGGER_MS,took=host.answered(rivals.get(index));
            if(took<0) {
                // Its answer may come at any moment, and counts one stagger after the question at the earliest. One
                // that has not come for so long would say nothing but that the network is slow.
                long lead=turn-(asked-opened);
                if(now-asked<=SILENT_BESIDE_MS)soon=Math.min(soon,lead>0?lead:LOOK_MS);
            } else if(took<=SILENT_BESIDE_MS) {
                if(waited>=turn+took)throw passing=new Heard(rivals.get(index));
                soon=Math.min(soon,turn+took-waited);
            }
        }
        long service=led||mesh<0?NEVER:askedAt.get(RESTRICTED);
        if(service==NEVER||service==LATER)return Math.max(1,soon);
        long took=host.answered(RESTRICTED);
        if(took<0) {
            // It may still answer in time, and then nothing follows before the mode has been silent long enough.
            if(now-service<=STAGGER_MS)soon=Math.min(soon,Math.max(LOOK_MS,SILENT_BESIDE_MS-waited));
            return Math.max(1,soon);
        }
        if(took>STAGGER_MS)return Math.max(1,soon);
        long left=SILENT_BESIDE_MS-waited;
        List<String> silent=new ArrayList<>(List.of(opening));
        String next=RESTRICTED;
        for(int index=0;index<mesh;index++) {
            String rival=rivals.get(index);
            if(quiet.contains(rival))continue;
            long asked=askedAt.get(rival);
            // It cannot be asked beside another mode, or it has answered after all: its own turn tells.
            if(asked==NEVER||asked!=LATER&&host.answered(rival)>=0) { next=rival;break; }
            if(asked==LATER)return Math.max(1,soon); // Its stagger has not come yet.
            left=Math.max(left,asked+SILENT_BESIDE_MS-now);
            silent.add(rival);
        }
        if(left>0)return Math.max(1,Math.min(soon,left));
        quiet.addAll(silent);
        throw passing=new Heard(next);
    }
    /** What was asked in another network, or in an earlier start, says nothing any more. */
    private void forget() {
        askedAt.clear();passed.clear();quiet.clear();
        try { host.askNoMore(); }catch(RuntimeException|LinkageError ignored) {}
    }
    /** The questions of a start end with it. */
    private void settle() { rivals=Collections.emptyList();opening=null;askedIn=null;led=false;passing=null;forget(); }
    private void run(boolean restoring) { run(restoring,null); }
    private void run(boolean restoring,String heard) {
        long deadline=started+CONNECT_TIMEOUT_MS,attempted=host.now();
        Failure last=Failure.TRANSPORT_UNAVAILABLE;
        boolean temporaryBootstrap=false,switched=false;
        List<String> pass=heard!=null?heardFirst(heard):new ArrayList<>(candidates);
        boolean ahead=heard==null&&candidates.size()>1&&host.onlyRestricted(host.network());
        if(ahead)pass.add(0,RESTRICTED);
        settle();led=ahead;
        for(int index=0;index<pass.size();index++) {
            String candidate=pass.get(index),network=null;
            restrictedAhead=ahead&&index==0;
            try {
                check(deadline);host.closeCandidate();check(deadline);
                if(!host.networkAvailable())throw new Rejected(Failure.TRANSPORT_UNAVAILABLE);
                if(switched) {
                    // The mode before this one was only silent and its interface has just been closed: Android needs
                    // its moment before the next interface, and nothing else is waited for.
                    switched=false;
                    long until=Math.min(deadline,host.now()+NEXT_MODE_MS);
                    while(host.now()<until) { check(deadline);host.pause(Math.min(100,until-host.now())); }
                } else if(index>0||restoring&&heard==null) {
                    emit("fallback",candidate,last);
                    // A mode that was silent for its whole time has already made the pause for the next one.
                    long pause=index==0?1000:2000,until=Math.min(deadline,Math.max(attempted+pause,host.now()+Math.min(pause,NEXT_MODE_MS)));
                    while(host.now()<until) { check(deadline);host.pause(Math.min(100,until-host.now())); }
                }
                check(deadline);emit("candidate_attempted",candidate,null);
                attempted=host.now();network=host.network();
                if(!java.util.Objects.equals(network,askedIn)) { forget();askedIn=network; }
                long limit=!RESTRICTED.equals(candidate)?NORMAL_TIMEOUT_MS:restrictedAhead?AHEAD_TIMEOUT_MS:RESTRICTED_TIMEOUT_MS;
                long candidateDeadline=Math.min(deadline,attempted+limit);
                // The modes after this one may answer beside it. Not beside a leading MESH, which asks TCP by itself,
                // and not on the way back from MESH, where the answer has been given already.
                opening=candidate;opened=attempted;passing=null;
                rivals=heard!=null||restrictedAhead?Collections.emptyList():new ArrayList<>(pass.subList(index+1,pass.size()));
                try { host.open(candidate,candidateDeadline); }
                finally { rivals=Collections.emptyList(); }
                check(candidateDeadline);
                selected=candidate;state=State.CONNECTED;retryAt=0;healthySince=-1;
                if(!RESTRICTED.equals(candidate))host.remember(candidate);
                worked(candidate);settle();
                emit("candidate_succeeded",candidate,null);emit("time_to_connected",candidate,null);
                if(restoring)emit("restoration_succeeded",candidate,null);
                return;
            } catch(Exception|LinkageError failure) {
                if(failure instanceof Heard&&restrictedAhead&&interrupted==null) {
                    // Nothing is wrong with MESH, and the next mode need not wait: its server has just answered.
                    heard=((Heard)failure).mode;pass=heardFirst(heard);ahead=false;index=-1;continue;
                }
                if(failure==passing&&interrupted==null) {
                    // Nothing is known to be wrong with this mode either: it was silent while another one answered.
                    String next=passing.mode;passing=null;
                    emit("candidate_passed",candidate,null);
                    if(RESTRICTED.equals(next)) {
                        // As in a network that is remembered: MESH leads, TCP is asked beside it, and if MESH fails
                        // everybody has a whole turn. So short a silence is no reason to remember the network.
                        led=ahead=true;pass=new ArrayList<>(candidates);pass.add(0,RESTRICTED);
                    } else {
                        if(!quiet.contains(candidate))passed.add(candidate);
                        List<String> rest=new ArrayList<>(pass.subList(index,pass.size()));
                        rest.remove(next);rest.add(0,next);pass=rest;switched=true;
                    }
                    index=-1;continue;
                }
                last=interrupted!=null?interrupted:classify(failure);
                temporaryBootstrap=interrupted==null&&failure instanceof Rejected&&((Rejected)failure).temporaryBootstrap;
                emit("candidate_failed",candidate,last);
                try { host.closeCandidate(); }
                catch(Exception|LinkageError cleanup) { finish(Failure.INTERNAL,restoring,false,last,classify(cleanup));return; }
                if(terminal(last)||host.now()>=deadline) { finish(last,restoring,temporaryBootstrap);return; }
                if(!RESTRICTED.equals(candidate)) {
                    if(network!=null&&network.equals(host.network()))silentIn.put(candidate,network);
                    else silentIn.remove(candidate); // The phone had no network or has moved to another one.
                }
            }
        }
        finish(last,restoring,temporaryBootstrap);
    }
    /** If the mode that has just answered fails all the same, MESH is still the surest way. */
    private List<String> heardFirst(String heard) {
        LinkedHashSet<String> result=new LinkedHashSet<>(List.of(heard,RESTRICTED));
        result.addAll(candidates);return new ArrayList<>(result);
    }
    /** Remembers for the next start where MESH alone gets through, and forgets it as soon as another mode does. */
    private void worked(String candidate) {
        String network=host.network();
        if(!RESTRICTED.equals(candidate)) {
            silentIn.remove(candidate);
            if(network!=null)host.onlyRestricted(network,false);
            return;
        }
        if(network==null||restrictedAhead||candidates.size()<2)return; // Nobody has asked the other modes this time.
        for(String normal:candidates)
            if(!RESTRICTED.equals(normal)&&!network.equals(silentIn.get(normal))&&!stalledRecently(normal))return;
        host.onlyRestricted(network,true);
    }
    static Failure classify(Throwable failure) {
        if(failure instanceof Rejected)return ((Rejected)failure).category;
        if(failure instanceof Heard)return Failure.TRANSPORT_UNAVAILABLE;
        if(failure instanceof SecurityException)return Failure.AUTH;
        if(failure instanceof IllegalArgumentException)return Failure.CONFIGURATION;
        if(failure instanceof java.io.IOException)return Failure.NETWORK;
        return Failure.INTERNAL;
    }
    private static boolean terminal(Failure reason) {
        return reason==Failure.CANCELLED||reason==Failure.AUTH||reason==Failure.CONFIGURATION||reason==Failure.INTERNAL;
    }
    private static boolean retryable(Failure reason){return reason==Failure.NETWORK||reason==Failure.TRANSPORT_UNAVAILABLE;}
    private void finish(Failure reason,boolean restoring) {
        finish(reason,restoring,false);
    }
    private void finish(Failure reason,boolean restoring,boolean temporaryBootstrap) {
        finish(reason,restoring,temporaryBootstrap,reason,null);
    }
    private void finish(Failure reason,boolean restoring,boolean temporaryBootstrap,Failure triggerReason,Failure cleanupReason) {
        settle();
        try { host.closeCandidate(); } catch(Exception|LinkageError failure) { reason=Failure.INTERNAL;if(cleanupReason==null)cleanupReason=classify(failure); }
        selected=null;
        if(reason==Failure.CANCELLED) { disconnect();return; }
        boolean bootstrapRetry=reason==Failure.BOOTSTRAP_UNAVAILABLE&&temporaryBootstrap;
        if(requested&&(retryable(reason)||bootstrapRetry)&&!candidates.isEmpty()){
            if(bootstrapRetry)bootstrapRecoveries++;
            long delay=Math.min(MAX_RECOVERY_BACKOFF_MS,RECOVERY_BACKOFF_MS<<Math.min(failedSeries,2));
            if(bootstrapRetry&&bootstrapRecoveries>MAX_BOOTSTRAP_RECOVERIES){delay=RECOVERY_COOLDOWN_MS;bootstrapRecoveries=0;}
            delay+=Math.max(0,Math.min(5000,host.jitter(5000)));
            failedSeries=Math.min(2,failedSeries+1);retryReason=reason;retryAt=host.now()+delay;
            state=State.RESTORING;emit("restoration_failed",null,reason);emit("recovery_wait",null,reason);return;
        }
        requested=false;retryAt=0;
        state=State.FAILED;
        emit(restoring?"restoration_failed":"connect_failed",null,reason,triggerReason,cleanupReason);
    }
    void disconnect() {
        requested=false;retryAt=0;
        if(state==State.DISCONNECTED)return;
        interrupted=Failure.CANCELLED;state=State.DISCONNECTING;emit("disconnect_requested",selected,Failure.CANCELLED);
        try { host.closeCandidate();host.release();selected=null;state=State.DISCONNECTED;emit("disconnected",null,Failure.CANCELLED);interrupted=null; }
        catch(Exception|LinkageError failure) { state=State.FAILED;emit("cleanup_failed",selected,Failure.INTERNAL,Failure.CANCELLED,classify(failure)); }
    }
    private synchronized void emit(String name,String candidate,Failure failure) {
        emit(name,candidate,failure,failure,null);
    }
    private synchronized void emit(String name,String candidate,Failure failure,Failure triggerReason,Failure cleanupReason) {
        Event event=new Event(name,candidate,failure,state,Math.max(0,host.now()-started),triggerReason,cleanupReason);
        if(events.size()==MAX_EVENTS)events.removeFirst();events.addLast(event);host.event(event);
    }
}
