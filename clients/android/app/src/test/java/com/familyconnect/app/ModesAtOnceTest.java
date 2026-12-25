package com.familyconnect.app;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import org.junit.Test;
import static com.familyconnect.app.ConnectivityOrchestrator.*;
import static org.junit.Assert.*;

/**
 * Auto asks the modes after the one that it is opening, and goes on with the first that answers. The phone here has the
 * real order of the modes and the real wait for AWG and TCP; the network, the engines and the clock are imitated.
 */
public final class ModesAtOnceTest {
    /** A mode that gets through is up after so long, and a question through it comes back after so long again. */
    private static final long UP_MS=150,GOOD_MS=300,MESH_MS=8000;
    private static class Phone implements Host {
        long time=100000;
        String network="home";
        /** The application before this change: it asks nobody beside the mode that it opens. */
        boolean old;
        /** When the tunnel of a mode is up here, counted from its start, and how long a question through it takes. */
        final Map<String,Long> up=new HashMap<>(),trip=new HashMap<>();
        /** How long the server of TCP and the service of MESH need to take an empty connection. Without it they never do. */
        final Map<String,Long> door=new HashMap<>();
        /** Whether the address of TCP can be tried with an empty connection: over QUIC it cannot. */
        boolean knocks=true;
        boolean meshPasses=true;
        /** TCP is asked through its real engine beside a leading MESH and answers so long after its beginning. */
        long tcpBeside=-1;
        volatile boolean stopped;
        final Set<String> meshOnly=new HashSet<>();
        final List<String> tried=new ArrayList<>(),asked=new ArrayList<>();
        final List<Long> begun=new ArrayList<>(),limits=new ArrayList<>();
        final List<Boolean> ahead=new ArrayList<>();
        final Map<String,Long> askedAt=new HashMap<>();
        final Map<String,Runnable> before=new HashMap<>();
        long knockAt=-1;
        int active,peak,ended;
        final ConnectivityOrchestrator core=new ConnectivityOrchestrator(this);
        public long now(){return time;}
        public String network(){return network;}
        public boolean onlyRestricted(String name){return name!=null&&meshOnly.contains(name);}
        public void onlyRestricted(String name,boolean only){if(only)meshOnly.add(name);else meshOnly.remove(name);}
        public void pause(long millis){time+=millis;}
        /** As in the application: one empty connection speaks for twenty seconds. */
        private void knock(){if(knocks&&(knockAt<0||time-knockAt>=20000))knockAt=time;}
        /** AWG says nothing without an interface of its own. */
        public boolean askable(String mode){return mode.equals("tcp")?knocks:RESTRICTED.equals(mode);}
        public long ask(String mode){
            asked.add(mode);
            if(mode.equals("tcp")){knock();return knockAt<0?-1:time-knockAt;}
            askedAt.putIfAbsent(mode,time);return time-askedAt.get(mode);
        }
        public long answered(String mode){
            Long at=mode.equals("tcp")?knockAt<0?null:Long.valueOf(knockAt):askedAt.get(mode),took=door.get(mode);
            return at!=null&&took!=null&&time-at>=took?took:-1;
        }
        public void askNoMore(){askedAt.clear();ended++;}
        /** What the empty connection to the address of TCP says about a mode that is silent, as in {@link Knock}. */
        private long patience(boolean tcp){
            if(knockAt<0)return Long.MAX_VALUE;
            long took=answered("tcp");
            if(took>Knock.SLOW_MS)return Long.MAX_VALUE;
            return tcp&&took<0&&time-knockAt>=Knock.SILENT_MS?Knock.LAST_LOOK_MS:Knock.SILENT_MS;
        }
        public void open(String mode,long deadline)throws Exception{
            Runnable first=before.get(mode);if(first!=null)first.run();
            assertEquals(0,active);active++;peak=Math.max(peak,active);
            tried.add(mode);begun.add(time);limits.add(deadline-time);ahead.add(core.restrictedAhead());
            core.check(deadline);
            if(RESTRICTED.equals(mode)){
                if(core.restrictedAhead()&&tcpBeside>=0){time+=tcpBeside;throw new Heard("tcp");}
                if(meshPasses){time+=MESH_MS;return;}
                time+=20000;throw new Rejected(Failure.BOOTSTRAP_UNAVAILABLE,true);
            }
            // The empty connection to the address of TCP begins with the first of AWG and TCP, as in the application.
            knock();
            final long from=time;final boolean tcp=mode.equals("tcp");
            NormalReadiness.await(new NormalReadiness.Probe(){
                public long now(){return time;}
                public boolean cancelled(){return stopped;}
                /** A question that is cut off is lost: the next one begins anew. */
                public boolean dns(long until){
                    Long ready=up.get(mode);long limit=Math.min(until,time+2500);
                    if(ready!=null&&Math.max(time,from+ready)+trip.get(mode)<=limit){time=Math.max(time,from+ready)+trip.get(mode);return true;}
                    time=limit;return false;
                }
                public boolean handshake(){Long ready=up.get(mode);return tcp||ready!=null&&time>=from+ready;}
                public boolean handshakeNeedsDns(){return tcp;}
                public long patience(){return Phone.this.patience(tcp);}
                public long silent()throws java.io.IOException{
                    // TCP shows no sign of life before its first answer; where its own server has taken a connection, it is not silent.
                    if(old||tcp&&(knockAt<0||answered("tcp")>=0))return Long.MAX_VALUE;
                    return core.silent();
                }
                public void pause(long millis){time+=millis;}
            },deadline);
        }
        public void closeCandidate(){active=0;}
        public void release(){}
        public void remember(String mode){}
        public void event(Event event){}
        /** The mode gets through: its tunnel is up after one way there and back, a question takes as long again. */
        Phone passes(String mode){return passes(mode,UP_MS);}
        Phone passes(String mode,long way){up.put(mode,way);trip.put(mode,way);if(mode.equals("tcp"))door.put(mode,way);return this;}
        Phone before(){old=true;return this;}
        /** Presses the button and tells after how long the phone was connected. */
        long connect(String... order){
            long from=time;core.connect(Arrays.asList(order.length==0?new String[]{"awg","tcp"}:order),order.length==0?"awg":order[0],null);return time-from;
        }
        void disconnect(){core.disconnect();tried.clear();begun.clear();limits.clear();ahead.clear();asked.clear();knockAt=-1;}
        void on(String mode){assertEquals(State.CONNECTED,core.state());assertEquals(mode,core.selected());assertEquals(1,peak);}
        List<String> events(){
            List<String> names=new ArrayList<>();
            for(Event event:core.events())names.add(event.name+(event.candidate==null?"":" "+event.candidate));
            return names;
        }
    }
    /** AWG is closed here and TCP gets through. */
    private static Phone awgClosed(){Phone phone=new Phone().passes("tcp");phone.door.put(RESTRICTED,80L);return phone;}
    /** Nothing but MESH gets through, and its service answers at once. */
    private static Phone closed(){Phone phone=new Phone();phone.door.put(RESTRICTED,80L);return phone;}

    @Test public void silentFirstModeGivesWayWithinTwoSeconds(){
        // Before: seven seconds for AWG, because the address of TCP had answered, half a second and TCP itself.
        Phone before=awgClosed().before();
        assertEquals(Knock.SILENT_MS+NEXT_MODE_MS+GOOD_MS,before.connect());before.on("tcp");
        // And all the twelve where that address cannot be tried.
        Phone blind=awgClosed().before();blind.knocks=false;
        assertEquals(NORMAL_TIMEOUT_MS+NEXT_MODE_MS+GOOD_MS,blind.connect());blind.on("tcp");

        Phone phone=awgClosed();
        long took=phone.connect();phone.on("tcp");
        assertEquals(List.of("awg","tcp"),phone.tried);
        assertEquals(STAGGER_MS+UP_MS+NEXT_MODE_MS+GOOD_MS,took);assertEquals(1450,took);assertTrue(took<=2000);
        // The address of TCP was asked, the service of MESH was not: its stagger had not come.
        assertEquals(List.of("tcp"),phone.asked);
        // The interface of AWG was closed first, and Android had its moment before the next one.
        assertEquals(STAGGER_MS+UP_MS+NEXT_MODE_MS,phone.begun.get(1)-phone.begun.get(0));
        // Nothing is known to be wrong with AWG, so the report tells of no failure.
        List<String> events=phone.events();
        assertTrue(events.contains("candidate_passed awg"));assertFalse(events.contains("candidate_failed awg"));
        assertFalse(events.contains("fallback tcp"));assertTrue(phone.meshOnly.isEmpty());assertTrue(phone.ended>0);

        // Where the address of TCP cannot be tried, the service of MESH speaks for the network.
        Phone unasked=awgClosed();unasked.knocks=false;
        assertEquals(SILENT_BESIDE_MS+NEXT_MODE_MS+GOOD_MS,unasked.connect());unasked.on("tcp");
        assertEquals(List.of("awg","tcp"),unasked.tried);assertEquals(List.of(RESTRICTED),unasked.asked);
    }
    @Test public void modeThatAnswersIsNeverLeft(){
        assertEquals(GOOD_MS,new Phone().passes("awg").passes("tcp").before().connect());
        Phone phone=new Phone().passes("awg").passes("tcp");phone.door.put(RESTRICTED,80L);
        assertEquals(GOOD_MS,phone.connect());phone.on("awg");
        assertEquals(List.of("awg"),phone.tried);assertTrue(phone.asked.isEmpty());
        assertFalse(phone.events().contains("candidate_passed awg"));
        // Its handshake comes after TCP has answered and before the turn of TCP, its first answer a second later: it is
        // alive, it stays, and it is connected at the same moment as before.
        for(boolean old:new boolean[]{true,false}) {
            Phone late=new Phone().passes("tcp");late.old=old;late.door.put(RESTRICTED,80L);late.up.put("awg",550L);late.trip.put("awg",1000L);
            assertEquals(1550,late.connect());late.on("awg");assertEquals(List.of("awg"),late.tried);
        }
    }
    @Test public void firstQuestionThatIsCutOffIsAskedAgain(){
        // The first question of AWG has half a second, and one that is cut off begins anew. So a start is as fast as it
        // was where the answer comes within that time and where the handshake comes later than that. Between them it
        // loses what was left of the half second when the handshake came: a quarter of a second at most.
        long[][] awg={{100,0},{250,0},{260,240},{300,200},{400,100},{500,0},{600,0},{900,0}};
        for(long[] link:awg) {
            Phone before=new Phone().passes("awg",link[0]).passes("tcp",link[0]).before(),phone=new Phone().passes("awg",link[0]).passes("tcp",link[0]);
            phone.door.put(RESTRICTED,80L);
            long earlier=before.connect(),now=phone.connect();
            assertEquals(2*link[0],earlier);assertEquals("way "+link[0],link[1],now-earlier);phone.on("awg");assertEquals(List.of("awg"),phone.tried);
        }
        // TCP that goes first has a whole second, because AWG cannot be asked beside it. An answer that would have come
        // later than that is asked for once more, which costs one way there and back.
        long[][] tcp={{150,0},{300,0},{600,0},{800,200},{1200,0}};
        for(long[] link:tcp) {
            Phone before=new Phone().passes("tcp",link[0]).before(),phone=new Phone().passes("tcp",link[0]);
            before.trip.put("tcp",link[0]/2);phone.trip.put("tcp",link[0]/2);before.door.put("tcp",link[0]/3);phone.door.put("tcp",link[0]/3);
            phone.door.put(RESTRICTED,80L);
            long earlier=before.connect("tcp","awg"),now=phone.connect("tcp","awg");
            assertEquals(link[0]*3/2,earlier);assertEquals("way "+link[0],link[1],now-earlier);phone.on("tcp");assertEquals(List.of("tcp"),phone.tried);
        }
    }
    @Test public void slowNetworkKeepsTheOrderItHad(){
        // The address of TCP needs 700 ms for its answer: AWG has that much longer, and its handshake comes in time.
        for(boolean old:new boolean[]{true,false}) {
            Phone phone=new Phone().passes("tcp",700);phone.old=old;phone.up.put("awg",1000L);phone.trip.put("awg",800L);
            assertEquals(1800,phone.connect());phone.on("awg");assertEquals(List.of("awg"),phone.tried);
        }
        // An answer that took longer than a second and a half says nothing but that the network is slow.
        Phone slower=new Phone().passes("tcp",Knock.SLOW_MS+100);slower.up.put("awg",4000L);slower.trip.put("awg",300L);
        slower.connect();slower.on("awg");assertEquals(List.of("awg"),slower.tried);
        assertFalse(slower.events().contains("candidate_passed awg"));
    }
    @Test public void answerOfTcpThatPromisedTooMuchCostsOneTurn(){
        // The server takes an empty connection, but the tunnel of TCP carries nothing here. AWG works, only slowly.
        Phone phone=new Phone();phone.door.put("tcp",100L);phone.up.put("awg",900L);phone.trip.put("awg",600L);
        phone.connect();phone.on("awg");
        assertEquals(List.of("awg","tcp","awg"),phone.tried);
        // TCP had its usual time, and AWG is not left a second time for an answer of the same kind.
        assertEquals(Knock.SILENT_MS,phone.begun.get(2)-phone.begun.get(1)-NEXT_MODE_MS);
        assertEquals(List.of("candidate_passed awg","candidate_attempted tcp","candidate_failed tcp","fallback awg","candidate_attempted awg","candidate_succeeded awg"),
            phone.events().subList(2,8));
    }
    @Test public void unknownClosedNetworkComesToMeshAfterASecondAndAHalf(){
        Phone before=closed().before();
        assertEquals(Knock.SILENT_MS+NEXT_MODE_MS+Knock.LAST_LOOK_MS+NEXT_MODE_MS+MESH_MS,before.connect());before.on(RESTRICTED);
        assertEquals(Knock.SILENT_MS+NEXT_MODE_MS+Knock.LAST_LOOK_MS+NEXT_MODE_MS,before.begun.get(2)-before.begun.get(0));

        Phone phone=closed();
        long took=phone.connect();phone.on(RESTRICTED);
        assertEquals(List.of("awg",RESTRICTED),phone.tried);assertEquals(List.of("tcp",RESTRICTED),phone.asked);
        // The address of TCP has said nothing since AWG began, and the service of MESH has answered.
        assertEquals(SILENT_BESIDE_MS,phone.begun.get(1)-phone.begun.get(0));
        assertEquals(SILENT_BESIDE_MS+MESH_MS,took);
        // MESH leads as in a network that is remembered: TCP is asked beside it, and its time is the shorter one.
        assertEquals(List.of(false,true),phone.ahead);assertEquals(Long.valueOf(AHEAD_TIMEOUT_MS),phone.limits.get(1));
        assertTrue(phone.events().contains("candidate_passed awg"));assertFalse(phone.events().contains("candidate_failed awg"));
        // So short a silence is no reason to remember the network for half a day: the next start asks again.
        assertTrue(phone.meshOnly.isEmpty());
        phone.disconnect();
        assertEquals(SILENT_BESIDE_MS+MESH_MS,phone.connect());phone.on(RESTRICTED);assertEquals(List.of("awg",RESTRICTED),phone.tried);
    }
    @Test public void rememberedClosedNetworkBeginsWithMeshAndAsksNobody(){
        Phone before=closed().before();before.meshOnly.add("home");
        assertEquals(MESH_MS,before.connect());before.on(RESTRICTED);
        Phone phone=closed();phone.meshOnly.add("home");
        assertEquals(MESH_MS,phone.connect());phone.on(RESTRICTED);
        assertEquals(List.of(RESTRICTED),phone.tried);assertTrue(phone.asked.isEmpty());assertEquals(List.of(true),phone.ahead);
        // And TCP that answers beside it takes over, as it did.
        Phone back=closed().passes("tcp");back.meshOnly.add("home");back.tcpBeside=700;
        assertEquals(700+GOOD_MS,back.connect());back.on("tcp");assertEquals(List.of(RESTRICTED,"tcp"),back.tried);assertTrue(back.asked.isEmpty());
        assertTrue(back.meshOnly.isEmpty());
    }
    @Test public void serviceThatAnswersSlowlyChangesNothing(){
        Phone phone=closed();phone.door.put(RESTRICTED,STAGGER_MS+100);
        assertEquals(Knock.SILENT_MS+NEXT_MODE_MS+Knock.LAST_LOOK_MS+NEXT_MODE_MS+MESH_MS,phone.connect());phone.on(RESTRICTED);
        assertEquals(List.of("awg","tcp",RESTRICTED),phone.tried);assertEquals(List.of(false,false,false),phone.ahead);
        // Both modes were silent for their whole time, so the network is remembered as it was before.
        assertEquals(Set.of("home"),phone.meshOnly);
        // And a service that does not answer at all: the phone has no network yet, or MESH is closed here as well.
        Phone silent=new Phone();silent.meshPasses=false;silent.connect();
        assertEquals(List.of("awg","tcp",RESTRICTED),silent.tried);assertEquals(State.RESTORING,silent.core.state());
        assertEquals(Knock.SILENT_MS+NEXT_MODE_MS,silent.begun.get(1)-silent.begun.get(0));
    }
    @Test public void tcpThatAnswersBesideTheLeadingMeshTakesOver(){
        // The empty connection was lost once, the real engine of TCP gets its answer while MESH is being opened.
        Phone phone=closed().passes("tcp");phone.door.remove("tcp");phone.tcpBeside=700;
        assertEquals(SILENT_BESIDE_MS+700+GOOD_MS,phone.connect());phone.on("tcp");
        assertEquals(List.of("awg",RESTRICTED,"tcp"),phone.tried);assertTrue(phone.meshOnly.isEmpty());
        assertFalse(phone.events().contains("candidate_failed "+RESTRICTED));
    }
    @Test public void leadingMeshThatFailsGivesEveryModeItsWholeTime(){
        Phone phone=closed();phone.meshPasses=false;
        phone.connect();
        assertEquals(List.of("awg",RESTRICTED,"awg","tcp",RESTRICTED),phone.tried);
        assertEquals(List.of(false,true,false,false,false),phone.ahead);
        // Nobody is left early again: AWG and TCP are silent for as long as they always were.
        assertEquals(Knock.SILENT_MS,phone.begun.get(3)-phone.begun.get(2)-NEXT_MODE_MS);
        assertEquals(Long.valueOf(RESTRICTED_TIMEOUT_MS),phone.limits.get(4));
        assertEquals(State.RESTORING,phone.core.state());assertTrue(phone.meshOnly.isEmpty());
    }
    @Test public void modeThatCannotBeAskedHasItsOwnTurn(){
        // TCP worked last and is closed here; AWG cannot be asked beside it, so the service of MESH speaks for the network.
        Phone before=new Phone().passes("awg").before();before.door.put(RESTRICTED,80L);
        assertEquals(Knock.SILENT_MS+NEXT_MODE_MS+GOOD_MS,before.connect("tcp","awg"));before.on("awg");

        Phone phone=new Phone().passes("awg");phone.door.put(RESTRICTED,80L);
        long took=phone.connect("tcp","awg");phone.on("awg");
        assertEquals(List.of("tcp","awg"),phone.tried);assertEquals(List.of(RESTRICTED),phone.asked);
        assertEquals(SILENT_BESIDE_MS+NEXT_MODE_MS+GOOD_MS,took);
        assertTrue(phone.meshOnly.isEmpty());

        // And where AWG is closed as well, MESH follows after one more second and a half. Before, both had all their time.
        Phone slow=closed().before();
        slow.connect("tcp","awg");slow.on(RESTRICTED);
        assertEquals(Knock.SILENT_MS+NEXT_MODE_MS+Knock.SILENT_MS+NEXT_MODE_MS,slow.begun.get(2)-slow.begun.get(0));
        Phone closed=closed();
        long whole=closed.connect("tcp","awg");closed.on(RESTRICTED);
        assertEquals(List.of("tcp","awg",RESTRICTED),closed.tried);assertEquals(List.of(false,false,true),closed.ahead);
        assertEquals(SILENT_BESIDE_MS+NEXT_MODE_MS+SILENT_BESIDE_MS+MESH_MS,whole);
        assertEquals(SILENT_BESIDE_MS+NEXT_MODE_MS+SILENT_BESIDE_MS,closed.begun.get(2)-closed.begun.get(0));
    }
    @Test public void tcpThatPromisedTooMuchInAClosedNetworkStillLeadsToMesh(){
        // The server takes an empty connection, the tunnel of TCP carries nothing, AWG is closed.
        Phone phone=closed();phone.door.put("tcp",100L);
        phone.connect();phone.on(RESTRICTED);
        assertEquals(List.of("awg","tcp","awg",RESTRICTED),phone.tried);
        // AWG had half a second and then a second and a half; TCP its usual seven.
        assertEquals(STAGGER_MS+100,phone.begun.get(1)-phone.begun.get(0)-NEXT_MODE_MS);
        assertEquals(Knock.SILENT_MS,phone.begun.get(2)-phone.begun.get(1)-NEXT_MODE_MS);
        assertEquals(SILENT_BESIDE_MS,phone.begun.get(3)-phone.begun.get(2));
    }
    @Test public void answersFromAnotherNetworkAreForgotten(){
        // TCP gives way because the service of MESH answered at home. Then the phone is in a network where it does not.
        Phone phone=new Phone();phone.door.put(RESTRICTED,80L);
        phone.before.put("awg",()->{phone.network="work";phone.door.remove(RESTRICTED);});
        phone.connect("tcp","awg");
        assertEquals(List.of("tcp","awg","tcp",RESTRICTED),phone.tried);
        assertEquals(SILENT_BESIDE_MS,phone.begun.get(1)-phone.begun.get(0)-NEXT_MODE_MS);
        // The service is asked again there, says nothing, and AWG has its whole time.
        assertEquals(List.of(RESTRICTED,"tcp",RESTRICTED),phone.asked);
        assertEquals(Knock.SILENT_MS,phone.begun.get(2)-phone.begun.get(1)-NEXT_MODE_MS);
    }
    @Test public void stopEndsTheQuestionsToo(){
        Phone phone=new Phone(){
            @Override public long answered(String mode){if(RESTRICTED.equals(mode)){stopped=true;core.interrupt(Failure.CANCELLED);}return super.answered(mode);}
        };
        phone.door.put(RESTRICTED,80L);
        long took=phone.connect();
        assertEquals(State.DISCONNECTED,phone.core.state());assertEquals(List.of("awg"),phone.tried);assertTrue(phone.ended>0);
        assertEquals(2*STAGGER_MS+NormalReadiness.POLL_MS,took);assertEquals(0,phone.active);
    }
    @Test public void lostConnectionAsksTheSameWay(){
        for(boolean old:new boolean[]{true,false}) {
            Phone phone=new Phone().passes("awg").passes("tcp");phone.old=old;phone.door.put(RESTRICTED,80L);
            phone.connect();phone.on("awg");phone.tried.clear();phone.begun.clear();
            phone.up.remove("awg");
            long from=phone.time;phone.core.lost(Failure.NETWORK);
            phone.on("tcp");assertEquals(List.of("awg","tcp"),phone.tried);
            // One second before the first mode of a restoration, as always, and then no waiting for a silent AWG.
            assertEquals(1000+(old?Knock.SILENT_MS:STAGGER_MS+UP_MS)+NEXT_MODE_MS+GOOD_MS,phone.time-from);
        }
    }
}
