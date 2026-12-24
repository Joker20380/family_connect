package com.familyconnect.app;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import org.junit.Test;
import static org.junit.Assert.*;
import static com.familyconnect.app.ConnectivityOrchestrator.*;

public class MeshServersTest {
    private static final String FIRST="nl-amsterdam-1",SECOND="nl-amsterdam-2";

    private static class Phone implements MeshServers.Host {
        long time=1000;
        long wall=5_000_000_000L,since;
        String silent,used="chosen",busy;
        Failure stop;
        int open;
        boolean cleanupFails;
        final List<String> prepared=new ArrayList<>(List.of(FIRST,SECOND));
        final Map<String,Integer> outdated=new HashMap<>();
        final Map<String,Exception> refusals=new HashMap<>();
        final Map<String,Long> cost=new HashMap<>(),deadlines=new HashMap<>(),patience=new HashMap<>();
        final List<String> steps=new ArrayList<>();
        public long now(){return time;}
        public void check(long deadline)throws Exception{
            if(stop!=null)throw new Rejected(stop);
            if(time>=deadline)throw new Rejected(Failure.NETWORK);
        }
        public void open(String server,long deadline,long patience)throws Exception{
            assertEquals("only one MESH session at a time",0,open);assertEquals(server,used);
            open++;steps.add("open "+server);deadlines.put(server,deadline);this.patience.put(server,patience);
            time=Math.min(deadline,time+cost.getOrDefault(server,10L));
            if(outdated.merge(server,-1,Integer::sum)>=0)throw new MeshServers.Outdated();
            Exception refusal=refusals.get(server);if(refusal!=null)throw refusal;
        }
        public void close(boolean fault)throws Exception{steps.add(fault?"close":"renew");if(cleanupFails)throw new IllegalStateException();open=0;}
        public void uses(String server){used=server;steps.add("uses "+server);}
        public String avoided(){return MeshServers.avoided(since,wall)?silent:null;}
        public void avoid(String server){silent=server;since=wall;}
        public boolean prepared(String server){return prepared.contains(server);}
        public boolean busier(String server,String other){return server.equals(busy);}
        Phone refuses(String server,Exception failure){refusals.put(server,failure);return this;}
        String result(MeshServers servers,long budget){
            open=0;
            try{servers.open(time+budget);return used;}catch(Exception failure){return classify(failure).name();}
        }
    }
    private static Exception silence(){return new Rejected(Failure.BOOTSTRAP_UNAVAILABLE,true);}
    private static Exception refusal(){return new Rejected(Failure.BOOTSTRAP_UNAVAILABLE);}

    @Test public void theChosenServerIsTheOnlyOneAskedWhileItWorks(){
        for(String chosen:List.of(FIRST,SECOND)){
            Phone phone=new Phone();MeshServers servers=new MeshServers(phone,MeshServers.of(chosen));
            assertEquals(chosen,phone.result(servers,200000));
            assertEquals(List.of("uses "+chosen,"open "+chosen),phone.steps);assertNull(phone.silent);
            assertEquals(MeshServers.ANSWER_MS,(long)phone.patience.get(chosen));
        }
        assertEquals(List.of(FIRST,SECOND),MeshServers.of(null));assertEquals(List.of(FIRST,SECOND),MeshServers.of("nl"));
        assertThrows(IllegalArgumentException.class,()->MeshServers.of("ru"));
    }

    @Test public void aSilentOrFullServerIsReplacedByTheOtherOne(){
        for(String chosen:List.of(FIRST,SECOND))for(Exception failure:List.of(silence(),refusal(),new Rejected(Failure.NETWORK),new java.io.IOException())){
            String other=chosen.equals(FIRST)?SECOND:FIRST;
            Phone phone=new Phone().refuses(chosen,failure);
            assertEquals(other,phone.result(new MeshServers(phone,MeshServers.of(chosen)),200000));
            // The first session is gone before the second one begins, and the screen knows the server from its beginning.
            assertEquals(List.of("uses "+chosen,"open "+chosen,"close","uses "+other,"open "+other),phone.steps);
            assertEquals("the last server gets all the time that is left",0,(long)phone.patience.get(other));
            assertEquals(chosen,phone.silent);
        }
    }

    @Test public void aRefusedAccessAStopAndFaultsOfThePhoneEndTheAttempt(){
        for(Failure reason:List.of(Failure.AUTH,Failure.CANCELLED,Failure.CONFIGURATION,Failure.TRANSPORT_UNAVAILABLE,Failure.INTERNAL)){
            Phone phone=new Phone().refuses(FIRST,new Rejected(reason));
            assertEquals(reason.name(),phone.result(new MeshServers(phone,MeshServers.of(FIRST)),200000));
            assertEquals(List.of("uses "+FIRST,"open "+FIRST),phone.steps);assertNull(phone.silent);
        }
        for(Exception fault:List.of(new IllegalStateException(),new SecurityException(),new IllegalArgumentException())){
            Phone phone=new Phone().refuses(FIRST,fault);
            assertEquals(classify(fault).name(),phone.result(new MeshServers(phone,MeshServers.of(FIRST)),200000));
            assertEquals(1,phone.deadlines.size());
        }
    }

    @Test public void aStopBetweenTheServersWins(){
        for(Failure reason:List.of(Failure.CANCELLED,Failure.AUTH)){
            Phone phone=new Phone(){
                @Override public void open(String server,long deadline,long patience)throws Exception{stop=reason;super.open(server,deadline,patience);}
            };
            phone.refuses(FIRST,silence());
            assertEquals(reason.name(),phone.result(new MeshServers(phone,MeshServers.of(FIRST)),200000));
            assertEquals(1,phone.deadlines.size());
        }
        Phone closing=new Phone(){@Override public void close(boolean fault)throws Exception{super.close(fault);stop=Failure.CANCELLED;}};
        closing.refuses(FIRST,silence());
        assertEquals("CANCELLED",closing.result(new MeshServers(closing,MeshServers.of(FIRST)),200000));
        assertFalse(closing.deadlines.containsKey(SECOND));
    }

    @Test public void aSessionThatCannotBeClosedIsNotFollowedByAnother(){
        Phone phone=new Phone().refuses(FIRST,silence());phone.cleanupFails=true;
        assertEquals("INTERNAL",phone.result(new MeshServers(phone,MeshServers.of(FIRST)),200000));
        assertFalse(phone.deadlines.containsKey(SECOND));
    }

    @Test public void theOtherServerAlwaysKeepsTimeForItself(){
        for(long budget:new long[]{200000,120000,60000,20000}){
            Phone phone=new Phone().refuses(FIRST,new Rejected(Failure.NETWORK));phone.cost.put(FIRST,Long.MAX_VALUE/2);
            assertEquals(SECOND,phone.result(new MeshServers(phone,MeshServers.of(FIRST)),budget));
            assertEquals(1000+budget-Math.min(MeshServers.OTHER_MS,budget/2),(long)phone.deadlines.get(FIRST));
            assertEquals(1000+budget,(long)phone.deadlines.get(SECOND));
        }
        // What the first one does not use belongs to the second one as well.
        assertTrue(RESTRICTED_TIMEOUT_MS-MeshServers.OTHER_MS>=120000);
    }

    @Test public void afterTwoFailuresTheChoiceStaysAndTheOrchestratorMayTryAgain(){
        Phone phone=new Phone().refuses(FIRST,silence()).refuses(SECOND,refusal());
        MeshServers servers=new MeshServers(phone,MeshServers.of(FIRST));
        phone.open=0;
        Exception last=assertThrows(Exception.class,()->servers.open(phone.time+200000));
        assertTrue("a silent server is asked again by itself",((Rejected)last).temporaryBootstrap);
        assertEquals(FIRST,phone.used);assertNull("the network may be at fault, not a server",phone.silent);

        Phone reversed=new Phone().refuses(FIRST,refusal()).refuses(SECOND,silence());
        Exception second=assertThrows(Exception.class,()->new MeshServers(reversed,MeshServers.of(FIRST)).open(201000));
        assertTrue(((Rejected)second).temporaryBootstrap);

        // The access decision of the second server is as final as that of the first one.
        Phone denied=new Phone().refuses(FIRST,silence()).refuses(SECOND,new Rejected(Failure.AUTH));
        assertEquals("AUTH",denied.result(new MeshServers(denied,MeshServers.of(FIRST)),200000));
    }

    @Test public void aServerThatWasSilentIsAskedSecondForHalfAnHour(){
        Phone phone=new Phone().refuses(FIRST,silence());
        assertEquals(SECOND,phone.result(new MeshServers(phone,MeshServers.of(FIRST)),200000));
        phone.steps.clear();
        assertEquals(SECOND,phone.result(new MeshServers(phone,MeshServers.of(FIRST)),200000));
        assertEquals("the next connection loses no time",List.of("uses "+SECOND,"open "+SECOND),phone.steps);
        // It does not move the end of that time, so a repaired server is found again.
        phone.wall+=MeshServers.AVOID_MS;phone.refusals.clear();phone.steps.clear();
        assertEquals(FIRST,phone.result(new MeshServers(phone,MeshServers.of(FIRST)),200000));
        assertEquals(List.of("uses "+FIRST,"open "+FIRST),phone.steps);
        // Nothing changes for a person who has chosen the other server.
        Phone other=new Phone();other.avoid(FIRST);
        assertEquals(SECOND,other.result(new MeshServers(other,MeshServers.of(SECOND)),200000));
        assertEquals(1,other.deadlines.size());
    }

    @Test public void theSubstituteHelpsOnlyWhileItWorksItself(){
        Phone phone=new Phone();phone.avoid(FIRST);phone.refuses(SECOND,silence());
        assertEquals(FIRST,phone.result(new MeshServers(phone,MeshServers.of(FIRST)),200000));
        assertEquals("now the other one is to be avoided",SECOND,phone.silent);
        assertFalse(MeshServers.avoided(0,phone.wall));
        assertFalse("the clock was set back",MeshServers.avoided(phone.wall+1,phone.wall));
        assertTrue(MeshServers.avoided(phone.wall,phone.wall));
    }

    @Test public void aLostSessionGoesOnThroughTheOtherServerAtOnce(){
        for(String chosen:List.of(FIRST,SECOND)){
            String other=chosen.equals(FIRST)?SECOND:FIRST;
            Phone phone=new Phone();MeshServers servers=new MeshServers(phone,MeshServers.of(chosen));
            assertEquals(chosen,phone.result(servers,200000));
            // The first one may be gone, and it still holds the session of a phone that has changed its network.
            for(String next:List.of(other,chosen,other)){
                phone.steps.clear();assertEquals(next,phone.result(servers,200000));
                assertEquals(List.of("uses "+next,"open "+next),phone.steps);
            }
            assertNull("a lost session says nothing about the server",phone.silent);
        }
    }

    @Test public void aLostSessionReturnsToItsServerWhenTheOtherOneIsNoHelp(){
        // Without valid settings the other one would have to wait for the settings server.
        Phone phone=new Phone();phone.prepared.remove(SECOND);
        MeshServers servers=new MeshServers(phone,MeshServers.of(FIRST));
        assertEquals(FIRST,phone.result(servers,200000));phone.steps.clear();
        assertEquals(FIRST,phone.result(servers,200000));
        assertEquals(List.of("uses "+FIRST,"open "+FIRST),phone.steps);
        // It is silent.
        phone.prepared.add(SECOND);phone.refuses(SECOND,silence());phone.steps.clear();
        assertEquals(FIRST,phone.result(servers,200000));
        assertEquals(List.of("uses "+SECOND,"open "+SECOND,"close","uses "+FIRST,"open "+FIRST),phone.steps);
        // And for half an hour it is not asked first again.
        phone.steps.clear();assertEquals(FIRST,phone.result(servers,200000));
        assertEquals(List.of("uses "+FIRST,"open "+FIRST),phone.steps);
        phone.wall+=MeshServers.AVOID_MS;phone.refusals.clear();
        assertEquals(SECOND,phone.result(servers,200000));
    }

    @Test public void aServerWithoutTrafficIsAskedSecondEvenAfterBothHaveFailed(){
        Phone phone=new Phone();MeshServers servers=new MeshServers(phone,MeshServers.of(FIRST));
        servers.carriesNothing();assertNull("nothing works yet",phone.silent);
        assertEquals(FIRST,phone.result(servers,200000));
        servers.carriesNothing();assertEquals(FIRST,phone.silent);
        phone.refuses(FIRST,silence()).refuses(SECOND,silence());
        assertEquals("BOOTSTRAP_UNAVAILABLE",phone.result(servers,200000));
        phone.refusals.clear();phone.steps.clear();
        assertEquals(SECOND,phone.result(servers,200000));
        assertEquals(List.of("uses "+SECOND,"open "+SECOND),phone.steps);
        // A single server is never avoided.
        Phone alone=new Phone();MeshServers one=new MeshServers(alone,List.of(FIRST));
        assertEquals(FIRST,alone.result(one,200000));one.carriesNothing();assertNull(alone.silent);
    }

    @Test public void aNewConnectionBeginsWithTheServerThatHasLessToDo(){
        Phone phone=new Phone();phone.busy=FIRST;
        MeshServers servers=new MeshServers(phone,MeshServers.of(FIRST));
        assertEquals(SECOND,phone.result(servers,200000));
        assertEquals("the screen names the server in use",List.of("uses "+SECOND,"open "+SECOND),phone.steps);
        assertNull(phone.silent);
        // It is only a preference: a silent server is worse than a busy one.
        Phone silent=new Phone();silent.busy=FIRST;silent.avoid(SECOND);
        assertEquals(FIRST,silent.result(new MeshServers(silent,MeshServers.of(FIRST)),200000));
        assertEquals(1,silent.deadlines.size());
        Phone gone=new Phone().refuses(SECOND,silence());gone.busy=FIRST;
        assertEquals(FIRST,gone.result(new MeshServers(gone,MeshServers.of(FIRST)),200000));
    }

    @Test public void newerSettingsStartTheSameServerOnceMore(){
        Phone phone=new Phone();phone.outdated.put(FIRST,1);
        assertEquals(FIRST,phone.result(new MeshServers(phone,MeshServers.of(FIRST)),200000));
        assertEquals("nobody is at fault",List.of("uses "+FIRST,"open "+FIRST,"renew","open "+FIRST),phone.steps);
        assertNull(phone.silent);
        // Not without an end: the other server takes over.
        Phone again=new Phone();again.outdated.put(FIRST,5);
        assertEquals(SECOND,again.result(new MeshServers(again,MeshServers.of(FIRST)),200000));
        assertEquals(List.of("uses "+FIRST,"open "+FIRST,"renew","open "+FIRST,"close","uses "+SECOND,"open "+SECOND),again.steps);
        // The same holds for the second server and for a single one.
        Phone second=new Phone().refuses(FIRST,silence());second.outdated.put(SECOND,1);
        assertEquals(SECOND,second.result(new MeshServers(second,MeshServers.of(FIRST)),200000));
        Phone alone=new Phone();alone.outdated.put(FIRST,1);
        assertEquals(FIRST,alone.result(new MeshServers(alone,List.of(FIRST)),200000));
        alone.outdated.put(FIRST,5);assertEquals("NETWORK",alone.result(new MeshServers(alone,List.of(FIRST)),200000));
        // A stop in between wins.
        Phone stopped=new Phone(){@Override public void close(boolean fault)throws Exception{super.close(fault);stop=Failure.CANCELLED;}};
        stopped.outdated.put(FIRST,1);
        assertEquals("CANCELLED",stopped.result(new MeshServers(stopped,MeshServers.of(FIRST)),200000));
        assertEquals(List.of("uses "+FIRST,"open "+FIRST,"renew"),stopped.steps);
    }

    @Test public void oneServerIsAskedAsBefore(){
        Phone phone=new Phone().refuses(FIRST,refusal());
        assertEquals("BOOTSTRAP_UNAVAILABLE",phone.result(new MeshServers(phone,List.of(FIRST)),200000));
        assertEquals(List.of("uses "+FIRST,"open "+FIRST),phone.steps);
        assertEquals(201000,(long)phone.deadlines.get(FIRST));assertEquals(0,(long)phone.patience.get(FIRST));
    }

    @Test public void onlyAServerThatIsAskedAndSaysNothingIsSilent(){
        MeshServers.Silence silence=new MeshServers.Silence(MeshServers.ANSWER_MS);
        silence.step("bootstrap_cache_loaded",1000);
        assertFalse("the way to the room is not the server's fault",silence.over(100000));
        silence.step("bootstrap_carrier_connected",100000);
        assertFalse(silence.over(100000+MeshServers.ANSWER_MS-1));assertTrue(silence.over(100000+MeshServers.ANSWER_MS));
        silence.step("bootstrap_family_auth",100000+MeshServers.ANSWER_MS);
        assertFalse(silence.over(Long.MAX_VALUE));assertTrue(silence.answered());

        MeshServers.Silence patient=new MeshServers.Silence(0);
        patient.step("bootstrap_carrier_connected",1);assertFalse(patient.answered());assertFalse(patient.over(Long.MAX_VALUE));
        patient.step("bootstrap_family_auth",2);assertTrue(patient.answered());

        // The first place where the phone can hear the server counts, whichever call service it belongs to.
        MeshServers.Silence elsewhere=new MeshServers.Silence(MeshServers.ANSWER_MS);
        elsewhere.step("bootstrap_meeting_entered",7000);elsewhere.step("bootstrap_carrier_connected",20000);
        assertFalse(elsewhere.over(7000+MeshServers.ANSWER_MS-1));assertTrue(elsewhere.over(7000+MeshServers.ANSWER_MS));
    }
}
