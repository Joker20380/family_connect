package com.familyconnect.app;

import org.junit.Test;
import static org.junit.Assert.*;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import static com.familyconnect.app.ConnectivityOrchestrator.*;

public class ConnectivityOrchestratorTest {
    private static final class Fixture implements Host {
        long time;
        int active,peak,opens,releases;
        boolean guard=true,cleanupFailure;
        String hint,cancelCandidate,cancelPhase;
        Failure pauseInterruption;
        Exception configurationFailure;
        final List<String> attempts=new ArrayList<>(),phases=new ArrayList<>();
        final Map<String,Failure> failures=new HashMap<>();
        final Map<String,Long> deadlines=new HashMap<>();
        Failure observedBeforeCleanup;
        final ConnectivityOrchestrator core=new ConnectivityOrchestrator(this);
        public long now(){return time;}
        public List<String> configure(List<String> configured,long deadline)throws Exception{guard=true;if(configurationFailure!=null)throw configurationFailure;return configured;}
        public void pause(long millis){assertTrue(guard);time+=millis;if(pauseInterruption!=null)core.interrupt(pauseInterruption);}
        public void open(String candidate,long deadline)throws Exception{
            deadlines.put(candidate,deadline);
            assertTrue(guard);assertEquals(0,active);active++;peak=Math.max(peak,active);opens++;attempts.add(candidate);
            for(String phase:RESTRICTED.equals(candidate)?new String[]{"bootstrap","broker","dedicated"}:new String[]{"normal"}){
                phases.add(phase);time+=10;
                if(candidate.equals(cancelCandidate)&&(cancelPhase==null||cancelPhase.equals(phase)))core.interrupt(Failure.CANCELLED);
                core.check(deadline);
            }
            Failure failure=failures.get(candidate);
            if(failure!=null)throw new Rejected(failure);
        }
        public void closeCandidate()throws Exception{assertTrue(guard);if(cleanupFailure)throw new IllegalStateException();active=0;}
        public void release(){guard=false;releases++;}
        public void remember(String candidate){hint=candidate;}
        public void event(Event event){if(event.name.equals("candidate_failed")&&active==1)observedBeforeCleanup=event.failure;}
        void connect(){core.connect(Arrays.asList("awg","tcp"),"awg",hint);}
        long count(String name){return core.events().stream().filter(event->event.name.equals(name)).count();}
    }
    @Test public void unavailableConfigurationRecordsSkippedNormalsAndAttemptsMesh(){
        Fixture fixture=new Fixture();fixture.configurationFailure=new java.io.IOException();fixture.connect();
        assertEquals(List.of(RESTRICTED),fixture.attempts);assertEquals(State.CONNECTED,fixture.core.state());
        assertEquals(1,fixture.count("configuration_failed"));assertEquals(2,fixture.count("candidate_skipped"));
        assertTrue(fixture.core.events().stream().filter(e->e.name.equals("candidate_skipped")).allMatch(e->e.failure==Failure.NETWORK));
        assertTrue(fixture.guard);assertEquals(1,fixture.peak);
    }
    @Test public void configurationDenialCancellationAndCorruptionNeverFallBack(){
        for(Failure reason:List.of(Failure.AUTH,Failure.CANCELLED,Failure.CONFIGURATION,Failure.INTERNAL)){
            Fixture fixture=new Fixture();fixture.configurationFailure=new Rejected(reason);fixture.connect();
            assertTrue(fixture.attempts.isEmpty());assertEquals(0,fixture.count("candidate_skipped"));
            assertEquals(reason==Failure.CANCELLED?State.DISCONNECTED:State.FAILED,fixture.core.state());
        }
    }
    @Test public void normalDeadlineIsTwelveSecondsAndLastSuccessLeads(){
        Fixture fixture=new Fixture();fixture.hint="tcp";fixture.connect();
        assertEquals(List.of("tcp"),fixture.attempts);assertEquals(Long.valueOf(12000),fixture.deadlines.get("tcp"));
    }
    @Test public void restrictedCandidateGetsProductionDeadlineNotReadinessBudget(){
        Fixture fixture=new Fixture();fixture.time=123456;
        fixture.core.connect(List.of(),RESTRICTED,null);
        assertEquals(Long.valueOf(123456+RESTRICTED_TIMEOUT_MS),fixture.deadlines.get(RESTRICTED));
        assertEquals(State.CONNECTED,fixture.core.state());
    }
    @Test public void rejectedEnumSurvivesBeforeCandidateCleanup(){
        Fixture fixture=new Fixture();fixture.failures.put(RESTRICTED,Failure.BOOTSTRAP_UNAVAILABLE);
        fixture.core.connect(List.of(),RESTRICTED,null);
        assertEquals(Failure.BOOTSTRAP_UNAVAILABLE,fixture.observedBeforeCleanup);
        assertEquals(Failure.BOOTSTRAP_UNAVAILABLE,ConnectivityOrchestrator.classify(new Rejected(Failure.BOOTSTRAP_UNAVAILABLE)));
        assertEquals(0,fixture.active);
        fixture.core.disconnect();
    }
    @Test public void primaryNeverStartsBootstrap(){
        Fixture fixture=new Fixture();fixture.connect();assertEquals(State.CONNECTED,fixture.core.state());
        assertEquals(Arrays.asList("awg"),fixture.attempts);assertEquals("awg",fixture.hint);assertEquals(1,fixture.count("time_to_connected"));
    }
    @Test public void secondTemporaryLossDoesNotPermanentlyClearRequestedConnection(){
        Fixture fixture=new Fixture();fixture.core.connect(new ArrayList<>(),null,null);
        fixture.core.lost(Failure.NETWORK);
        assertEquals(State.CONNECTED,fixture.core.state());assertEquals(2,fixture.opens);
        fixture.core.lost(Failure.NETWORK);
        assertEquals(State.RESTORING,fixture.core.state());assertEquals(2,fixture.opens);
    }
    @Test public void alternateNeverStartsBootstrap(){
        Fixture fixture=new Fixture();fixture.failures.put("awg",Failure.TRANSPORT_UNAVAILABLE);fixture.connect();
        assertEquals(Arrays.asList("awg","tcp"),fixture.attempts);assertEquals("tcp",fixture.hint);assertEquals(1,fixture.count("fallback"));
    }
    @Test public void exhaustedNormalInvokesFreshBootstrapAndDedicated(){
        Fixture fixture=new Fixture();fixture.failures.put("awg",Failure.NETWORK);fixture.failures.put("tcp",Failure.TRANSPORT_UNAVAILABLE);fixture.connect();
        assertEquals(State.CONNECTED,fixture.core.state());assertEquals(RESTRICTED,fixture.core.selected());assertNull(fixture.hint);
        assertEquals(Arrays.asList("normal","normal","bootstrap","broker","dedicated"),fixture.phases);assertEquals(1,fixture.peak);
    }
    @Test public void unavailableBootstrapIsBoundedAndRetainsGuard(){
        Fixture fixture=new Fixture();for(String candidate:Arrays.asList("awg","tcp",RESTRICTED))fixture.failures.put(candidate,Failure.BOOTSTRAP_UNAVAILABLE);
        fixture.connect();assertEquals(State.FAILED,fixture.core.state());assertTrue(fixture.guard);assertEquals(3,fixture.opens);
        assertTrue(fixture.time<=CONNECT_TIMEOUT_MS);assertEquals(0,fixture.active);
        fixture.core.lost(Failure.NETWORK);fixture.core.connect(Arrays.asList("awg"),null,null);assertEquals(3,fixture.opens);
    }
    @Test public void cancellationEveryPhaseReleasesExactlyOnce(){
        for(String target:Arrays.asList("awg","tcp","bootstrap","broker","dedicated")){
            Fixture fixture=new Fixture();
            if(!target.equals("awg"))fixture.failures.put("awg",Failure.NETWORK);
            if(!target.equals("awg")&&!target.equals("tcp"))fixture.failures.put("tcp",Failure.NETWORK);
            fixture.cancelCandidate=target.equals("awg")||target.equals("tcp")?target:RESTRICTED;
            fixture.cancelPhase=fixture.cancelCandidate.equals(RESTRICTED)?target:null;fixture.connect();
            assertEquals(target,State.DISCONNECTED,fixture.core.state());assertEquals(0,fixture.active);assertEquals(1,fixture.releases);
            fixture.core.disconnect();assertEquals(1,fixture.releases);assertFalse(fixture.guard);
        }
    }
    @Test public void authorizationConfigurationAndInternalAreTerminal(){
        for(Failure reason:Arrays.asList(Failure.AUTH,Failure.CONFIGURATION,Failure.INTERNAL)){
            Fixture fixture=new Fixture();fixture.failures.put("awg",reason);fixture.connect();
            assertEquals(State.FAILED,fixture.core.state());assertEquals(Arrays.asList("awg"),fixture.attempts);assertTrue(fixture.guard);
        }
    }
    @Test public void failedRouteSwitchReleasesGuardOnlyOnExplicitDisconnect(){
        Fixture fixture=new Fixture();fixture.failures.put("awg",Failure.AUTH);fixture.connect();
        assertEquals(State.FAILED,fixture.core.state());assertFalse(fixture.core.needsPolling());
        assertTrue(fixture.guard);assertEquals(0,fixture.releases);assertEquals(1,fixture.opens);
        fixture.core.disconnect();assertEquals(State.DISCONNECTED,fixture.core.state());
        assertFalse(fixture.guard);assertEquals(1,fixture.releases);assertEquals(0,fixture.active);
        fixture.core.connect(Arrays.asList("tcp"),"tcp",null);
        assertEquals(State.CONNECTED,fixture.core.state());assertEquals("tcp",fixture.core.selected());
        assertEquals(Arrays.asList("awg","tcp"),fixture.attempts);assertEquals(1,fixture.peak);
    }
    @Test public void failedCleanupCannotStartSelectedReplacement(){
        Fixture fixture=new Fixture();fixture.connect();
        fixture.cleanupFailure=true;fixture.core.lost(Failure.AUTH);fixture.core.disconnect();
        assertEquals(State.FAILED,fixture.core.state());assertTrue(fixture.guard);assertEquals(0,fixture.releases);
        assertEquals(1,fixture.active);
        fixture.core.connect(Arrays.asList("tcp"),"tcp",null);assertEquals(1,fixture.opens);
        fixture.cleanupFailure=false;fixture.core.disconnect();
        assertEquals(State.DISCONNECTED,fixture.core.state());assertEquals(1,fixture.releases);assertEquals(0,fixture.active);
        fixture.core.connect(Arrays.asList("tcp"),"tcp",null);
        assertEquals(State.CONNECTED,fixture.core.state());assertEquals("tcp",fixture.core.selected());assertEquals(1,fixture.peak);
    }
    @Test public void oneRestorationPassThenCooldownNoFlapping(){
        Fixture fixture=new Fixture();fixture.connect();fixture.failures.put("awg",Failure.NETWORK);fixture.core.lost(Failure.NETWORK);
        assertEquals("tcp",fixture.core.selected());assertEquals(1,fixture.count("restoration_succeeded"));assertTrue(fixture.guard);
        fixture.core.lost(Failure.NETWORK);int count=fixture.opens;
        for(int index=0;index<1000;index++)fixture.core.lost(Failure.NETWORK);
        assertEquals(State.RESTORING,fixture.core.state());assertEquals(count,fixture.opens);assertEquals(0,fixture.active);assertEquals(1,fixture.peak);
        fixture.time+=RECOVERY_BACKOFF_MS;fixture.core.retryIfDue();
        assertEquals(State.CONNECTED,fixture.core.state());assertTrue(fixture.opens>count);assertEquals(1,fixture.peak);
    }
    @Test public void healthyPathHasNoProbeOrMigration(){
        Fixture fixture=new Fixture();fixture.failures.put("awg",Failure.NETWORK);fixture.connect();fixture.failures.clear();
        fixture.time+=24*3600000L;fixture.core.connect(Arrays.asList("awg","tcp"),"awg",null);
        assertEquals("tcp",fixture.core.selected());assertEquals(2,fixture.opens);
    }
    @Test public void restorationPrefersMostRecentlySuccessfulNormal(){
        Fixture fixture=new Fixture();fixture.failures.put("awg",Failure.NETWORK);fixture.connect();
        fixture.failures.remove("awg");fixture.failures.put("tcp",Failure.NETWORK);fixture.core.lost(Failure.NETWORK);
        assertEquals(Arrays.asList("awg","tcp","tcp","awg"),fixture.attempts);assertEquals("awg",fixture.core.selected());
    }
    @Test public void restoredAuthNeverCycles(){
        Fixture fixture=new Fixture();fixture.connect();fixture.core.lost(Failure.AUTH);
        assertEquals(State.FAILED,fixture.core.state());assertEquals(1,fixture.opens);assertTrue(fixture.guard);
        assertEquals(1,fixture.count("restoration_failed"));
    }
    @Test public void provenRestrictedRetryLossStartsOneFreshSessionAfterCleanup(){
        Fixture fixture=new Fixture();fixture.core.connect(new ArrayList<>(),null,null);
        Failure reason=RestrictedRecovery.failure(3,false,false,RestrictedRecoveryTest.snapshot().toString());
        fixture.core.lost(reason);
        assertEquals(State.CONNECTED,fixture.core.state());assertEquals(Arrays.asList(RESTRICTED,RESTRICTED),fixture.attempts);
        assertEquals(Arrays.asList("bootstrap","broker","dedicated","bootstrap","broker","dedicated"),fixture.phases);
        assertEquals(1,fixture.peak);assertTrue(fixture.guard);assertEquals(0,fixture.releases);
        assertEquals(1,fixture.count("restoration_succeeded"));
        fixture.core.lost(reason);
        assertEquals(State.RESTORING,fixture.core.state());assertEquals(2,fixture.opens);assertEquals(0,fixture.active);
        assertTrue(fixture.guard);assertEquals(1,fixture.count("restoration_failed"));
        fixture.time+=RECOVERY_BACKOFF_MS;fixture.core.retryIfDue();
        assertEquals(State.CONNECTED,fixture.core.state());assertEquals(3,fixture.opens);assertEquals(1,fixture.peak);
    }
    @Test public void exhaustedRecoverySeriesWaitsAndThenActuallyOpens(){
        Fixture fixture=new Fixture();fixture.core.connect(new ArrayList<>(),null,null);
        fixture.failures.put(RESTRICTED,Failure.NETWORK);fixture.core.lost(Failure.NETWORK);
        assertEquals(State.RESTORING,fixture.core.state());assertEquals(2,fixture.opens);assertEquals(0,fixture.active);
        long waiting=fixture.time;
        for(int index=0;index<1000;index++)fixture.core.retryIfDue();
        assertEquals(2,fixture.opens);assertEquals(waiting,fixture.time);
        fixture.time+=RECOVERY_BACKOFF_MS-1;fixture.core.retryIfDue();assertEquals(2,fixture.opens);
        fixture.failures.clear();fixture.time++;fixture.core.retryIfDue();
        assertEquals(3,fixture.opens);assertEquals(State.CONNECTED,fixture.core.state());assertEquals(1,fixture.peak);
    }
    @Test public void failedSeriesBackoffIsCappedWithoutGrowingAttemptDeadline(){
        Fixture fixture=new Fixture();fixture.core.connect(new ArrayList<>(),null,null);
        fixture.failures.put(RESTRICTED,Failure.NETWORK);fixture.core.lost(Failure.NETWORK);
        for(long delay:new long[]{30000,60000,120000,120000}){
            int opens=fixture.opens;fixture.time+=delay-1;fixture.core.retryIfDue();assertEquals(opens,fixture.opens);
            fixture.time++;fixture.core.retryIfDue();assertEquals(opens+1,fixture.opens);assertEquals(State.RESTORING,fixture.core.state());assertEquals(1,fixture.peak);
        }
    }
    @Test public void cancelDuringBackoffPreventsStalePollOpening(){
        Fixture fixture=new Fixture();fixture.core.connect(new ArrayList<>(),null,null);
        fixture.failures.put(RESTRICTED,Failure.NETWORK);fixture.core.lost(Failure.NETWORK);
        int count=fixture.opens;fixture.core.interrupt(Failure.CANCELLED);fixture.time+=MAX_RECOVERY_BACKOFF_MS;
        fixture.core.retryIfDue();fixture.core.retryIfDue();fixture.core.lost(Failure.NETWORK);
        assertEquals(State.DISCONNECTED,fixture.core.state());assertEquals(count,fixture.opens);assertEquals(1,fixture.releases);
    }
    @Test public void trustFailureDuringRecoveryStopsFutureSeries(){
        for(Failure reason:Arrays.asList(Failure.AUTH,Failure.CONFIGURATION,Failure.INTERNAL)){
            Fixture fixture=new Fixture();fixture.core.connect(new ArrayList<>(),null,null);
            fixture.failures.put(RESTRICTED,Failure.NETWORK);fixture.core.lost(Failure.NETWORK);
            fixture.failures.put(RESTRICTED,reason);fixture.time+=RECOVERY_BACKOFF_MS;fixture.core.retryIfDue();
            int count=fixture.opens;fixture.time+=MAX_RECOVERY_BACKOFF_MS;fixture.core.retryIfDue();
            assertEquals(State.FAILED,fixture.core.state());assertEquals(count,fixture.opens);assertTrue(fixture.guard);
        }
    }
    @Test public void cancellationInsideRetryOpenCannotPublishReady(){
        Fixture fixture=new Fixture();fixture.core.connect(new ArrayList<>(),null,null);
        fixture.failures.put(RESTRICTED,Failure.NETWORK);fixture.core.lost(Failure.NETWORK);
        fixture.failures.clear();fixture.cancelCandidate=RESTRICTED;fixture.cancelPhase="dedicated";
        fixture.time+=RECOVERY_BACKOFF_MS;fixture.core.retryIfDue();
        assertEquals(State.DISCONNECTED,fixture.core.state());assertEquals(0,fixture.count("restoration_succeeded"));assertEquals(0,fixture.active);
    }
    @Test public void restrictedRecoveryCannotBypassCleanupOrInterruption(){
        for(Failure interruption:new Failure[]{null,Failure.AUTH,Failure.CANCELLED}){
            Fixture fixture=new Fixture();fixture.core.connect(new ArrayList<>(),null,null);
            if(interruption==null)fixture.cleanupFailure=true;else fixture.core.interrupt(interruption);
            fixture.core.lost(RestrictedRecovery.failure(3,false,false,RestrictedRecoveryTest.snapshot().toString()));
            assertEquals(1,fixture.opens);assertEquals(0,fixture.count("restoration_succeeded"));
            assertEquals(interruption==Failure.CANCELLED?State.DISCONNECTED:State.FAILED,fixture.core.state());
        }
    }
    @Test public void freshRestrictedRecoveryRejectionNeverLoops(){
        for(Failure rejection:new Failure[]{Failure.AUTH,Failure.CONFIGURATION,Failure.BOOTSTRAP_UNAVAILABLE,Failure.INTERNAL}){
            Fixture fixture=new Fixture();fixture.core.connect(new ArrayList<>(),null,null);
            fixture.failures.put(RESTRICTED,rejection);
            fixture.core.lost(RestrictedRecovery.failure(3,false,false,RestrictedRecoveryTest.snapshot().toString()));
            assertEquals(State.FAILED,fixture.core.state());assertEquals(2,fixture.opens);assertEquals(0,fixture.active);
            assertEquals(1,fixture.count("restoration_failed"));assertTrue(fixture.guard);
            fixture.core.lost(Failure.NETWORK);assertEquals(2,fixture.opens);
        }
    }
    @Test public void revocationOrCancellationDuringRecoveryDelayPreventsFreshDescriptor(){
        for(Failure reason:new Failure[]{Failure.AUTH,Failure.CANCELLED}){
            Fixture fixture=new Fixture();fixture.core.connect(new ArrayList<>(),null,null);fixture.pauseInterruption=reason;
            fixture.core.lost(RestrictedRecovery.failure(3,false,false,RestrictedRecoveryTest.snapshot().toString()));
            assertEquals(1,fixture.opens);assertEquals(0,fixture.active);assertEquals(0,fixture.count("restoration_succeeded"));
            assertEquals(reason==Failure.CANCELLED?State.DISCONNECTED:State.FAILED,fixture.core.state());
        }
    }
    @Test public void ownerAuthInterruptionIsNotDowngradedBySnapshotCancellation(){
        Fixture fixture=new Fixture();fixture.core.connect(new ArrayList<>(),null,null);fixture.core.interrupt(Failure.AUTH);
        fixture.core.lost(RestrictedRecovery.failure(3,true,false,RestrictedRecoveryTest.snapshot().toString()));
        assertEquals(State.FAILED,fixture.core.state());assertEquals(1,fixture.opens);assertTrue(fixture.guard);
        assertEquals(0,fixture.releases);
        Event last=fixture.core.events().get(fixture.core.events().size()-1);
        assertEquals("restoration_failed",last.name);assertEquals(Failure.AUTH,last.failure);
    }
    @Test public void hintsAreFilteredAgainstCurrentConfig(){
        assertEquals(Arrays.asList("tcp","awg",RESTRICTED),order(Arrays.asList("awg","tcp","tcp"),"awg","tcp"));
        assertEquals(Arrays.asList("awg",RESTRICTED),order(Arrays.asList("awg"),"tcp",RESTRICTED));
        assertEquals(Arrays.asList(RESTRICTED),order(new ArrayList<>(),"https://room.invalid",null));
    }
    @Test public void restartNeverRestoresLiveState(){
        Fixture prior=new Fixture();prior.connect();Fixture restarted=new Fixture();restarted.hint=prior.hint;
        assertEquals(State.DISCONNECTED,restarted.core.state());assertNull(restarted.core.selected());assertEquals(0,restarted.opens);
        restarted.connect();assertEquals(Arrays.asList("awg"),restarted.attempts);
    }
    @Test public void cleanupFailureNeverOpensNextEngine(){
        Fixture fixture=new Fixture();fixture.cleanupFailure=true;fixture.connect();
        assertEquals(State.FAILED,fixture.core.state());assertEquals(0,fixture.opens);assertTrue(fixture.guard);
    }
    @Test public void ownerAuthIsRetainedWhenFinishCleanupFails(){
        Fixture fixture=new Fixture();fixture.connect();fixture.cleanupFailure=true;fixture.core.lost(Failure.AUTH);
        Event last=fixture.core.events().get(fixture.core.events().size()-1);
        assertEquals(State.FAILED,last.state);assertEquals(Failure.INTERNAL,last.failure);
        assertEquals(Failure.AUTH,last.triggerReason);assertEquals(Failure.INTERNAL,last.cleanupReason);
        assertEquals(1,fixture.opens);assertTrue(fixture.guard);
    }
    @Test public void candidateAuthIsRetainedWhenCleanupFails(){
        Fixture fixture=new Fixture();fixture.cancelCandidate="awg";fixture.cancelPhase="normal";
        Host host=new Host(){
            int closes;
            public long now(){return 0;}public void pause(long value){}public void open(String candidate,long deadline)throws Exception{throw new Rejected(Failure.AUTH);}
            public void closeCandidate()throws Exception{if(++closes>1)throw new java.io.IOException("private detail");}
            public void release(){}public void remember(String value){}public void event(Event event){}
        };
        ConnectivityOrchestrator core=new ConnectivityOrchestrator(host);core.connect(Arrays.asList("awg"),"awg",null);
        Event last=core.events().get(core.events().size()-1);
        assertEquals(Failure.INTERNAL,last.failure);assertEquals(Failure.AUTH,last.triggerReason);assertEquals(Failure.NETWORK,last.cleanupReason);
        assertEquals(State.FAILED,core.state());
    }
    @Test public void failureClassificationIsExplicit(){
        assertEquals(Failure.AUTH,classify(new SecurityException()));assertEquals(Failure.CONFIGURATION,classify(new IllegalArgumentException()));
        assertEquals(Failure.NETWORK,classify(new java.io.IOException()));assertEquals(Failure.INTERNAL,classify(new UnsatisfiedLinkError()));
    }
    @Test public void candidateAndWholeConnectDeadlinesAreEnforced(){
        List<Long> budgets=new ArrayList<>();final long[] time={0};final int[] opens={0};
        Host host=new Host(){
            public long now(){return time[0];} public void pause(long millis){time[0]+=millis;}
            public void open(String candidate,long deadline){budgets.add(deadline-time[0]);opens[0]++;time[0]=deadline;}
            public void closeCandidate(){}public void release(){}public void remember(String candidate){fail();}public void event(Event event){}
        };
        ConnectivityOrchestrator core=new ConnectivityOrchestrator(host);core.connect(Arrays.asList("wg","awg","tcp"),null,null);
        assertEquals(State.RESTORING,core.state());assertEquals(4,opens[0]);assertEquals(Long.valueOf(NORMAL_TIMEOUT_MS),budgets.get(0));
        assertTrue(budgets.get(3)<=RESTRICTED_TIMEOUT_MS);assertTrue(time[0]<=CONNECT_TIMEOUT_MS);
    }
    @Test public void crossThreadCancellationIsObservedWithoutWorkerQueue()throws Exception{
        CountDownLatch entered=new CountDownLatch(1),release=new CountDownLatch(1);
        Host host=new Host(){
            public long now(){return 0;}public void pause(long millis){}public void open(String candidate,long deadline)throws Exception{entered.countDown();assertTrue(release.await(2,TimeUnit.SECONDS));}
            public void closeCandidate(){}public void release(){}public void remember(String candidate){fail();}public void event(Event event){}
        };
        ConnectivityOrchestrator core=new ConnectivityOrchestrator(host);
        Thread worker=new Thread(()->core.connect(Arrays.asList("awg","tcp"),null,null));worker.start();
        assertTrue(entered.await(2,TimeUnit.SECONDS));core.interrupt(Failure.CANCELLED);release.countDown();worker.join(2000);
        assertFalse(worker.isAlive());assertEquals(State.DISCONNECTED,core.state());
    }
    @Test public void diagnosticsAreBoundedAndContainNoEndpoint(){
        Fixture fixture=new Fixture();
        for(int index=0;index<100;index++){fixture.connect();assertEquals(State.CONNECTED,fixture.core.state());fixture.core.disconnect();}
        assertEquals(MAX_EVENTS,fixture.core.events().size());
        for(Event event:fixture.core.events())if(event.candidate!=null)assertTrue(Arrays.asList("awg","tcp",RESTRICTED).contains(event.candidate));
    }
    @Test public void frozenTransferSwitchesAtOnceAndTriesThatModeLast(){
        Fixture fixture=new Fixture();fixture.connect();fixture.core.transferStalled();
        assertEquals(State.CONNECTED,fixture.core.state());assertEquals(Arrays.asList("awg","tcp"),fixture.attempts);
        assertEquals(1,fixture.count("transfer_stalled"));assertTrue(fixture.guard);assertEquals(1,fixture.peak);
        fixture.core.transferStalled();
        assertEquals(RESTRICTED,fixture.core.selected());assertEquals(Arrays.asList("awg","tcp",RESTRICTED),fixture.attempts);
        fixture.core.transferStalled();assertEquals(3,fixture.opens);assertEquals(2,fixture.count("transfer_stalled"));
    }
    @Test public void partlyWorkingModeIsKeptWhenEveryOtherModeFails(){
        Fixture fixture=new Fixture();fixture.failures.put("tcp",Failure.NETWORK);fixture.failures.put(RESTRICTED,Failure.NETWORK);
        fixture.connect();fixture.core.transferStalled();
        assertEquals("awg",fixture.core.selected());assertEquals(Arrays.asList("awg","tcp",RESTRICTED,"awg"),fixture.attempts);
        for(int index=0;index<100;index++)fixture.core.transferStalled();
        assertEquals(State.CONNECTED,fixture.core.state());assertEquals(4,fixture.opens);
        fixture.failures.clear();fixture.time+=STALL_MEMORY_MS;fixture.core.transferStalled();
        assertEquals("tcp",fixture.core.selected());assertEquals(5,fixture.opens);assertEquals(1,fixture.peak);
        fixture.core.transferRestored();assertEquals(1,fixture.count("transfer_restored"));
    }
    @Test public void frozenModeStaysLastAfterAnOrdinaryLossUntilItsMemoryEnds(){
        Fixture fixture=new Fixture();fixture.connect();fixture.core.transferStalled();
        fixture.core.trafficHealthy(true);fixture.time+=STABLE_TRAFFIC_MS;fixture.core.trafficHealthy(true);
        fixture.failures.put("tcp",Failure.NETWORK);fixture.core.lost(Failure.NETWORK);
        assertEquals(Arrays.asList("awg","tcp","tcp",RESTRICTED),fixture.attempts);
        fixture.core.trafficHealthy(true);fixture.time+=STALL_MEMORY_MS;fixture.core.trafficHealthy(true);fixture.core.lost(Failure.NETWORK);
        assertEquals(Arrays.asList("awg","tcp","tcp",RESTRICTED,"tcp","awg"),fixture.attempts);
    }
    @Test public void frozenTransferNeverRevivesACancelledOrLostSession(){
        Fixture fixture=new Fixture();fixture.core.transferStalled();fixture.core.transferRestored();
        assertEquals(0,fixture.opens);assertEquals(0,fixture.core.events().size());
        fixture.connect();fixture.core.interrupt(Failure.CANCELLED);fixture.core.transferStalled();
        assertEquals(State.DISCONNECTED,fixture.core.state());assertEquals(1,fixture.opens);assertEquals(1,fixture.releases);
    }
    @Test public void returnedNetworkRetriesAtOnceInsteadOfFinishingTheOldPause(){
        Fixture fixture=new Fixture();fixture.core.connect(new ArrayList<>(),null,null);
        fixture.failures.put(RESTRICTED,Failure.NETWORK);fixture.core.lost(Failure.NETWORK);
        int opens=fixture.opens;fixture.core.retryIfDue();assertEquals(opens,fixture.opens);
        fixture.failures.clear();fixture.core.networkChanged();fixture.core.retryIfDue();
        assertEquals(opens+1,fixture.opens);assertEquals(State.CONNECTED,fixture.core.state());
        fixture.core.networkChanged();fixture.core.retryIfDue();
        assertEquals(opens+1,fixture.opens);assertEquals(State.CONNECTED,fixture.core.state());
    }
    @Test public void anotherNetworkForgetsWhichModesFroze(){
        Fixture fixture=new Fixture();fixture.connect();
        fixture.failures.put("awg",Failure.NETWORK);fixture.failures.put("tcp",Failure.NETWORK);fixture.failures.put(RESTRICTED,Failure.NETWORK);
        fixture.core.transferStalled();assertEquals(Arrays.asList("awg","tcp",RESTRICTED,"awg"),fixture.attempts);
        fixture.attempts.clear();fixture.core.networkChanged();fixture.core.retryIfDue();
        assertEquals(RESTRICTED,fixture.attempts.get(2));assertEquals(3,fixture.attempts.size());
    }
    @Test public void networkChangeNeverRestartsACancelledOrDeniedSession(){
        for(Failure reason:Arrays.asList(Failure.CANCELLED,Failure.AUTH)){
            Fixture fixture=new Fixture();fixture.core.connect(new ArrayList<>(),null,null);
            fixture.failures.put(RESTRICTED,Failure.NETWORK);fixture.core.lost(Failure.NETWORK);
            int opens=fixture.opens;fixture.core.interrupt(reason);fixture.core.networkChanged();fixture.core.retryIfDue();
            assertEquals(opens,fixture.opens);
            assertEquals(reason==Failure.CANCELLED?State.DISCONNECTED:State.FAILED,fixture.core.state());
        }
    }
    @Test public void everyLostPhysicalNetworkGetsAnImmediateReplacement(){
        Fixture fixture=new Fixture();fixture.core.connect(new ArrayList<>(),null,null);
        for(int index=0;index<5;index++){fixture.core.networkLost();assertEquals(State.CONNECTED,fixture.core.state());}
        assertEquals(6,fixture.opens);assertEquals(0,fixture.count("recovery_wait"));assertEquals(1,fixture.peak);
    }
    @Test public void preStartCancellationNeverOpensCandidate(){
        Fixture fixture=new Fixture();fixture.core.interrupt(Failure.CANCELLED);fixture.connect();
        assertEquals(State.DISCONNECTED,fixture.core.state());assertEquals(0,fixture.opens);assertEquals(1,fixture.releases);
    }
}
