package com.familyconnect.app;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;
import org.junit.Test;
import static com.familyconnect.app.ConnectivityOrchestrator.*;
import static org.junit.Assert.*;

/** Auto in networks where only MESH gets through, and its way back to AWG and TCP. */
public final class MeshFirstTest {
    private static final long AWG_MS=7000,TCP_MS=2500,MESH_MS=8000,GOOD_MS=600;
    private static final class Phone implements Host {
        long time=100000;
        String network="home";
        boolean online=true;
        /** So many modes find the phone without a network, then it is back. */
        int missed;
        /** What gets through in the present network. */
        final Set<String> passes=new HashSet<>(Set.of(RESTRICTED));
        final Set<String> meshOnly=new HashSet<>();
        /** TCP is asked beside a leading MESH and answers so long after its beginning. */
        long tcpAnswers=-1;
        Runnable during=()->{};
        /** How long a mode that does not get through takes to find out, or its usual time. */
        long silence=-1;
        Failure meshFailure=Failure.BOOTSTRAP_UNAVAILABLE;
        final List<String> tried=new ArrayList<>();
        final List<Long> begun=new ArrayList<>(),limits=new ArrayList<>();
        final List<Boolean> ahead=new ArrayList<>();
        int active;
        final ConnectivityOrchestrator core=new ConnectivityOrchestrator(this);
        public long now(){return time;}
        public boolean networkAvailable(){return online&&missed--<=0;}
        public String network(){return online&&missed<=0?network:null;}
        public boolean onlyRestricted(String name){return name!=null&&meshOnly.contains(name);}
        public void onlyRestricted(String name,boolean only){assertNotNull(name);if(only)meshOnly.add(name);else meshOnly.remove(name);}
        public void pause(long millis){time+=millis;}
        public void open(String mode,long deadline)throws Exception{
            assertEquals(0,active);active++;
            tried.add(mode);begun.add(time);limits.add(deadline-time);ahead.add(core.restrictedAhead());
            during.run();core.check(deadline);
            boolean mesh=RESTRICTED.equals(mode);
            if(mesh&&core.restrictedAhead()&&tcpAnswers>=0){time+=tcpAnswers;throw new Heard("tcp");}
            if(passes.contains(mode)){time+=mesh?MESH_MS:GOOD_MS;return;}
            time+=silence>=0?silence:mesh?20000:mode.equals("awg")?AWG_MS:TCP_MS;
            throw mesh?new Rejected(meshFailure,true):new java.net.SocketTimeoutException();
        }
        public void closeCandidate(){active=0;}
        public void release(){}
        public void remember(String mode){}
        public void event(Event event){}
        /** Presses the button and tells after how long the phone was connected. */
        long connect(){long from=time;core.connect(Arrays.asList("awg","tcp"),"awg",null);return time-from;}
        void disconnect(){core.disconnect();forget();}
        void forget(){tried.clear();begun.clear();limits.clear();ahead.clear();}
        void on(String mode){assertEquals(State.CONNECTED,core.state());assertEquals(mode,core.selected());}
        List<String> events(){return core.events().stream().map(event->event.name+(event.candidate==null?"":" "+event.candidate)).collect(Collectors.toList());}
    }
    private static Phone closedNetwork(){Phone phone=new Phone();phone.connect();phone.on(RESTRICTED);phone.disconnect();return phone;}

    @Test public void networkWhereOnlyMeshPassesBeginsWithMeshNextTime(){
        Phone phone=new Phone();
        assertEquals(AWG_MS+NEXT_MODE_MS+TCP_MS+NEXT_MODE_MS+MESH_MS,phone.connect());
        assertEquals(List.of("awg","tcp",RESTRICTED),phone.tried);assertEquals(Set.of("home"),phone.meshOnly);
        assertEquals(List.of(false,false,false),phone.ahead);
        phone.disconnect();
        assertEquals(MESH_MS,phone.connect());phone.on(RESTRICTED);
        assertEquals(List.of(RESTRICTED),phone.tried);assertEquals(List.of(true),phone.ahead);
        assertEquals(List.of(AHEAD_TIMEOUT_MS),phone.limits);
    }
    @Test public void lostMeshComesBackAtOnceThere(){
        Phone phone=closedNetwork();phone.connect();phone.forget();
        long from=phone.time;phone.core.lost(Failure.NETWORK);
        phone.on(RESTRICTED);assertEquals(List.of(RESTRICTED),phone.tried);assertTrue(phone.time-from<=MESH_MS+1000);
    }
    @Test public void otherNetworkKeepsTheUsualOrder(){
        Phone phone=closedNetwork();phone.network="work";phone.passes.add("awg");
        assertEquals(GOOD_MS,phone.connect());phone.on("awg");assertEquals(List.of("awg"),phone.tried);
        assertEquals(Set.of("home"),phone.meshOnly);
    }
    @Test public void leadingMeshThatFailsLeavesTheTurnToTheOthers(){
        Phone phone=closedNetwork();phone.passes.clear();phone.passes.add("tcp");
        phone.connect();phone.on("tcp");
        assertEquals(List.of(RESTRICTED,"awg","tcp"),phone.tried);assertEquals(List.of(true,false,false),phone.ahead);
        assertTrue(phone.meshOnly.isEmpty());
    }
    @Test public void meshHasItsWholeTimeAtTheEndEvenIfItWasFirst(){
        Phone phone=closedNetwork();phone.passes.clear();phone.connect();
        assertEquals(List.of(RESTRICTED,"awg","tcp",RESTRICTED),phone.tried);
        assertEquals(Long.valueOf(RESTRICTED_TIMEOUT_MS),phone.limits.get(3));
        assertEquals(State.RESTORING,phone.core.state());assertEquals(Set.of("home"),phone.meshOnly);
    }
    @Test public void tcpThatAnswersBesideMeshTakesOver(){
        Phone phone=closedNetwork();phone.passes.add("tcp");phone.tcpAnswers=700;
        assertEquals(700+GOOD_MS,phone.connect());phone.on("tcp");
        assertEquals(List.of(RESTRICTED,"tcp"),phone.tried);assertTrue(phone.meshOnly.isEmpty());
        // Nothing was wrong with MESH, so the report must not tell of a failure.
        assertFalse(phone.events().contains("candidate_failed "+RESTRICTED));
        phone.disconnect();phone.connect();assertEquals("awg",phone.tried.get(0));
    }
    @Test public void answerThatPromisedTooMuchCostsOneTurn(){
        Phone phone=closedNetwork();phone.tcpAnswers=700;
        phone.connect();phone.on(RESTRICTED);
        assertEquals(List.of(RESTRICTED,"tcp",RESTRICTED),phone.tried);assertEquals(List.of(true,false,false),phone.ahead);
        assertEquals(Long.valueOf(RESTRICTED_TIMEOUT_MS),phone.limits.get(2));assertEquals(Set.of("home"),phone.meshOnly);
    }
    @Test public void runningMeshGivesWayToTcp(){
        Phone phone=new Phone();phone.connect();phone.forget();
        phone.passes.add("tcp");long from=phone.time;phone.core.heard("tcp");
        phone.on("tcp");assertEquals(List.of("tcp"),phone.tried);assertEquals(GOOD_MS,phone.time-from);assertTrue(phone.meshOnly.isEmpty());
        List<String> events=phone.events();
        assertEquals(List.of("restoration_attempted "+RESTRICTED,"candidate_attempted tcp","candidate_succeeded tcp","time_to_connected tcp","restoration_succeeded tcp"),
            events.subList(events.size()-5,events.size()));
    }
    @Test public void meshComesBackWhenTheReturnFails(){
        Phone phone=new Phone();phone.connect();phone.forget();
        phone.core.heard("tcp");
        phone.on(RESTRICTED);assertEquals(List.of("tcp",RESTRICTED),phone.tried);assertEquals(Set.of("home"),phone.meshOnly);
        // A return in vain is no loss of the session: the next real one is still restored at once.
        phone.forget();phone.core.lost(Failure.NETWORK);phone.on(RESTRICTED);
    }
    @Test public void answerCountsOnlyWhileMeshWorks(){
        Phone phone=new Phone();phone.core.heard("tcp");assertTrue(phone.tried.isEmpty());
        phone.passes.add("awg");phone.connect();phone.forget();
        phone.core.heard("tcp");assertTrue(phone.tried.isEmpty());phone.on("awg");
        Phone chosen=new Phone();chosen.core.connect(List.of(),RESTRICTED,null);chosen.forget();
        chosen.core.heard("tcp");chosen.core.heard(RESTRICTED);assertTrue(chosen.tried.isEmpty());chosen.on(RESTRICTED);
        Phone stopped=new Phone();stopped.connect();stopped.forget();stopped.core.interrupt(Failure.CANCELLED);
        stopped.core.heard("tcp");assertTrue(stopped.tried.isEmpty());
    }
    @Test public void meshChosenByHandNeverLearnsAboutNetworks(){
        Phone phone=new Phone();phone.core.connect(List.of(),RESTRICTED,null);
        phone.on(RESTRICTED);assertTrue(phone.meshOnly.isEmpty());assertEquals(List.of(false),phone.ahead);
        assertEquals(List.of(RESTRICTED_TIMEOUT_MS),phone.limits);
    }
    @Test public void silenceInAnotherNetworkProvesNothing(){
        Phone phone=new Phone();
        phone.during=()->{if(phone.tried.size()==2)phone.network="work";}; // On the way out of the house, while TCP is being tried.
        phone.connect();phone.on(RESTRICTED);
        assertEquals(List.of("awg","tcp",RESTRICTED),phone.tried);assertTrue(phone.meshOnly.isEmpty());
    }
    @Test public void phoneWithoutANetworkProvesNothing(){
        Phone phone=new Phone();phone.online=false;
        phone.core.connect(Arrays.asList("awg","tcp"),"awg",null);
        assertTrue(phone.tried.isEmpty());assertEquals(State.RESTORING,phone.core.state());
        // In a tunnel of the underground AWG and TCP have no chance, and MESH works after it.
        Phone late=new Phone();late.during=()->{if(late.tried.size()==1)late.missed=1;};
        late.connect();late.on(RESTRICTED);
        assertEquals(List.of("awg",RESTRICTED),late.tried);assertTrue(late.meshOnly.isEmpty());
    }
    @Test public void networkWithoutANameKeepsTheUsualOrder(){
        Phone phone=new Phone();phone.network=null;
        phone.connect();phone.on(RESTRICTED);assertTrue(phone.meshOnly.isEmpty());phone.disconnect();
        phone.connect();assertEquals(List.of("awg","tcp",RESTRICTED),phone.tried);
    }
    @Test public void frozenTcpAndSilentAwgAreReasonEnough(){
        Phone phone=new Phone();phone.passes.add("tcp");phone.connect();phone.on("tcp");
        phone.forget();phone.core.transferStalled();
        phone.on(RESTRICTED);assertEquals(List.of("awg",RESTRICTED),phone.tried);assertEquals(Set.of("home"),phone.meshOnly);
        assertTrue(phone.core.stalledRecently("tcp"));
    }
    @Test public void modeThatWasNotAskedKeepsTheNetworkOpen(){
        // AWG worked here a while ago and was lost, TCP has just been silent, and MESH took over.
        Phone phone=new Phone();phone.passes.add("awg");phone.connect();phone.on("awg");phone.forget();
        phone.passes.remove("awg");phone.core.lost(Failure.NETWORK);
        phone.on(RESTRICTED);assertEquals(List.of("awg","tcp",RESTRICTED),phone.tried);assertEquals(Set.of("home"),phone.meshOnly);
        // Now only a part of them was asked: TCP answered beside MESH and failed, AWG had no turn since the network changed.
        Phone moved=new Phone();moved.connect();moved.network="work";moved.forget();
        moved.core.heard("tcp");moved.on(RESTRICTED);assertEquals(List.of("tcp",RESTRICTED),moved.tried);
        assertEquals(Set.of("home"),moved.meshOnly);
    }
    @Test public void silentModeHasAlreadyMadeThePause(){
        Phone phone=new Phone();phone.connect();
        assertEquals(NEXT_MODE_MS,phone.begun.get(1)-phone.begun.get(0)-AWG_MS);
        assertEquals(NEXT_MODE_MS,phone.begun.get(2)-phone.begun.get(1)-TCP_MS);
        // One that failed at once has not: the next one waits as it always did.
        Phone quick=new Phone();quick.silence=10;quick.connect();
        assertEquals(2000,quick.begun.get(1)-quick.begun.get(0));assertEquals(2000,quick.begun.get(2)-quick.begun.get(1));
    }
    @Test public void stopAndRefusedAccessEndTheLeadingMeshForGood(){
        for(Failure reason:List.of(Failure.CANCELLED,Failure.AUTH)){
            Phone phone=closedNetwork();phone.tcpAnswers=700;phone.during=()->phone.core.interrupt(reason);
            phone.connect();assertEquals(List.of(RESTRICTED),phone.tried);
            assertEquals(reason==Failure.CANCELLED?State.DISCONNECTED:State.FAILED,phone.core.state());
        }
        Phone refused=closedNetwork();refused.passes.clear();refused.meshFailure=Failure.AUTH;
        refused.connect();assertEquals(List.of(RESTRICTED),refused.tried);assertEquals(State.FAILED,refused.core.state());
    }
}
