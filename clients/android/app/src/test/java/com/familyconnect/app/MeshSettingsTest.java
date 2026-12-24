package com.familyconnect.app;

import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.CompletableFuture;
import org.junit.Test;
import static org.junit.Assert.*;
import static com.familyconnect.app.ConnectivityOrchestrator.*;

public class MeshSettingsTest {
    private static byte[] response(long issued,String... rooms){
        JsonObject value=new JsonObject(),directory=new JsonObject();JsonArray seeds=new JsonArray();
        for(String room:rooms){JsonObject seed=new JsonObject();seed.addProperty("transport","telemost");seed.addProperty("join_url",room);seeds.add(seed);}
        directory.add("seeds",seeds);value.addProperty("issued_at",issued);value.add("directory",directory);
        return value.toString().getBytes(StandardCharsets.UTF_8);
    }
    private static final String OLD="https://room.invalid/j/1",NEW="https://room.invalid/j/2";
    private static Rejected refused(Failure reason){return new Rejected(reason);}
    private static Rejected cut(){return new Rejected(Failure.BOOTSTRAP_UNAVAILABLE,true);}

    @Test public void aStartWaitsOnlyForNewsThatItMayNeed(){
        long now=10_000_000;
        assertEquals("nobody knows how old the copy is",MeshSettings.WAIT_MS,MeshSettings.patience(now,0,0));
        assertEquals(0,MeshSettings.patience(now,now-MeshSettings.FRESH_MS+1,0));
        assertEquals(MeshSettings.WAIT_MS,MeshSettings.patience(now,now-MeshSettings.FRESH_MS,0));
        assertEquals("the server was silent a moment ago",0,MeshSettings.patience(now,0,now-MeshSettings.SILENT_MS+1));
        assertEquals(MeshSettings.WAIT_MS,MeshSettings.patience(now,0,now-MeshSettings.SILENT_MS));
        assertFalse(MeshSettings.arrived(now,0));assertTrue(MeshSettings.arrived(now,now));
        assertFalse(MeshSettings.arrived(now,now-MeshSettings.ARRIVED_MS));
        // The phone has fresh settings of both servers when it leaves a network after any longer session.
        assertTrue(MeshSettings.KEEP_MS<MeshSettings.FRESH_MS);
        assertEquals("AWG and TCP wait as long",3000,MeshSettings.WAIT_MS);
    }

    @Test public void confirmedSettingsLeaveEveryFailureAsItIs(){
        MeshSettings settings=MeshSettings.confirmed(response(1,OLD));
        assertFalse(settings.open());assertFalse(settings.moved());assertNull(settings.takeAnswer());
        for(Failure reason:Failure.values()){Rejected failure=refused(reason);assertSame(failure,settings.failed(failure));}
        Rejected cut=cut();assertSame(cut,settings.failed(cut));
    }

    @Test public void withKeptSettingsOnlyTheSettingsServerRefusesForGood(){
        CompletableFuture<byte[]> answer=new CompletableFuture<>();
        MeshSettings settings=MeshSettings.kept(response(1,OLD),answer);
        assertTrue(settings.open());
        for(Failure reason:new Failure[]{Failure.AUTH,Failure.BOOTSTRAP_UNAVAILABLE}){
            Exception failure=settings.failed(refused(reason));
            assertEquals(Failure.BOOTSTRAP_UNAVAILABLE,classify(failure));assertTrue(((Rejected)failure).temporaryBootstrap);
        }
        // A stop, a loss of the network and faults of the phone have nothing to do with the settings.
        for(Failure reason:new Failure[]{Failure.CANCELLED,Failure.NETWORK,Failure.CONFIGURATION,Failure.INTERNAL,Failure.TRANSPORT_UNAVAILABLE}){
            Rejected failure=refused(reason);assertSame(failure,settings.failed(failure));
        }
        Rejected cut=cut();assertSame(cut,settings.failed(cut));
        // No answer in the end: the kept settings are all there is, and the start is repeated later.
        answer.complete(null);assertFalse(settings.open());assertFalse(settings.moved());
        assertTrue(((Rejected)settings.failed(refused(Failure.AUTH))).temporaryBootstrap);
    }

    @Test public void newerSettingsAreTriedAtOnceAfterARefusal(){
        CompletableFuture<byte[]> answer=new CompletableFuture<>();
        MeshSettings settings=MeshSettings.kept(response(1,OLD),answer);answer.complete(response(2,OLD));
        assertFalse("the room is the same",settings.moved());
        assertTrue(settings.failed(refused(Failure.AUTH)) instanceof MeshServers.Outdated);
        assertTrue(settings.failed(refused(Failure.BOOTSTRAP_UNAVAILABLE)) instanceof MeshServers.Outdated);
        assertEquals("the orchestrator may repeat it",Failure.NETWORK,classify(settings.failed(refused(Failure.AUTH))));
        // A cut connection would be cut with the newer ones as well.
        Rejected cut=cut();assertSame(cut,settings.failed(cut));
        Rejected cancelled=refused(Failure.CANCELLED);assertSame(cancelled,settings.failed(cancelled));
    }

    @Test public void anotherRoomEndsTheWaitingInTheOldOne(){
        CompletableFuture<byte[]> answer=new CompletableFuture<>();
        MeshSettings settings=MeshSettings.kept(response(1,OLD),answer);assertFalse(settings.moved());
        answer.complete(response(2,NEW));
        assertTrue(settings.moved());assertTrue(settings.moved());
        assertTrue(settings.failed(cut()) instanceof MeshServers.Outdated);
        // The digest of the rooms does not depend on whoever wipes the settings.
        CompletableFuture<byte[]> later=new CompletableFuture<>();byte[] kept=response(1,OLD);
        MeshSettings wiped=MeshSettings.kept(kept,later);java.util.Arrays.fill(kept,(byte)0);later.complete(response(2,OLD));
        assertFalse(wiped.moved());
        // One seed more or less is another set of rooms, and unreadable settings never move anybody.
        assertTrue(MeshSettings.kept(response(1,OLD),CompletableFuture.completedFuture(response(2,OLD,NEW))).moved());
        for(byte[] broken:new byte[][]{new byte[0],"{}".getBytes(StandardCharsets.UTF_8),"null".getBytes(StandardCharsets.UTF_8)}){
            assertFalse(MeshSettings.kept(broken,CompletableFuture.completedFuture(response(2,OLD))).moved());
            assertFalse(MeshSettings.kept(response(1,OLD),CompletableFuture.completedFuture(broken)).moved());
        }
    }

    @Test public void aFailedRequestIsNoAnswer(){
        CompletableFuture<byte[]> answer=new CompletableFuture<>();answer.completeExceptionally(new IllegalStateException());
        MeshSettings settings=MeshSettings.kept(response(1,OLD),answer);
        assertFalse(settings.open());assertFalse(settings.moved());
        assertTrue(((Rejected)settings.failed(refused(Failure.AUTH))).temporaryBootstrap);
    }

    @Test public void theRunningSessionTakesTheAnswerOnce(){
        CompletableFuture<byte[]> answer=new CompletableFuture<>();
        MeshSettings settings=MeshSettings.kept(response(1,OLD),answer);
        assertSame(answer,settings.takeAnswer());assertNull(settings.takeAnswer());
        // From now on it belongs to the session, which wipes it.
        answer.complete(response(2,NEW));assertFalse(settings.moved());

        java.util.List<byte[]> delivered=new java.util.ArrayList<>();CredentialRefresh refresh=new CredentialRefresh(7);
        CompletableFuture<byte[]> late=new CompletableFuture<>();MeshSettings kept=MeshSettings.kept(response(1,OLD),late);
        int[] requests={0};
        java.util.function.Supplier<CompletableFuture<byte[]>> fetch=()->{
            CompletableFuture<byte[]> first=kept.takeAnswer();if(first!=null)return first;
            requests[0]++;return CompletableFuture.completedFuture(null);
        };
        refresh.poll(7,0,fetch,raw->delivered.add(raw.clone()));refresh.poll(7,20000,fetch,raw->delivered.add(raw.clone()));
        assertEquals(0,delivered.size());late.complete(response(2,OLD));
        refresh.poll(7,25000,fetch,raw->delivered.add(raw.clone()));
        assertArrayEquals(response(2,OLD),delivered.get(0));assertEquals("no second request beside the first one",0,requests[0]);
        refresh.poll(7,30000,fetch,raw->delivered.add(raw.clone()));assertEquals(1,requests[0]);
    }
}
