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
        String silent,used="chosen";
        Failure stop;
        int open;
        boolean cleanupFails;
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
            Exception refusal=refusals.get(server);if(refusal!=null)throw refusal;
        }
        public void close()throws Exception{steps.add("close");if(cleanupFails)throw new IllegalStateException();open=0;}
        public void uses(String server){used=server;steps.add("uses "+server);}
        public String avoided(){return MeshServers.avoided(since,wall)?silent:null;}
        public void avoid(String server){silent=server;since=wall;}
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
        Phone closing=new Phone(){@Override public void close()throws Exception{super.close();stop=Failure.CANCELLED;}};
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

    @Test public void aRestoredSessionBeginsWithTheServerThatWorked(){
        Phone phone=new Phone().refuses(FIRST,silence());
        MeshServers servers=new MeshServers(phone,MeshServers.of(FIRST));
        assertEquals(SECOND,phone.result(servers,200000));
        phone.wall+=2*MeshServers.AVOID_MS;phone.steps.clear();
        assertEquals(SECOND,phone.result(servers,200000));
        assertEquals(List.of("uses "+SECOND,"open "+SECOND),phone.steps);
        // When that one dies, the session returns to the chosen server.
        phone.refusals.clear();phone.refuses(SECOND,silence());phone.steps.clear();
        assertEquals(FIRST,phone.result(servers,200000));assertEquals(FIRST,phone.used);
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
        assertFalse(silence.over(Long.MAX_VALUE));assertFalse(silence.watches());

        MeshServers.Silence patient=new MeshServers.Silence(0);
        patient.step("bootstrap_carrier_connected",1);assertFalse(patient.watches());assertFalse(patient.over(Long.MAX_VALUE));
    }
}
