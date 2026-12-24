package com.familyconnect.app;

import com.google.gson.JsonElement;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Base64;
import java.util.concurrent.CompletableFuture;
import static com.familyconnect.app.ControlJson.*;

/**
 * The settings of one MESH start. The phone keeps valid ones, and they are enough to begin with: a network that lets only
 * allowed sites through closes the way to the settings server, while MESH works there. The server is asked all the same. Its
 * answer may come during the start and has the last word about the shared room and about the access of this phone.
 */
final class MeshSettings {
    /** Kept settings of an unknown age are worth as much waiting for the server as those of AWG and TCP. */
    static final long WAIT_MS=ConfigurationRefresh.WAIT_MS,FRESH_MS=1800000;
    /** A server that was silent a moment ago is not waited for again. */
    static final long SILENT_MS=60000;
    /** What has only just arrived is not asked for once more. */
    static final long ARRIVED_MS=15000;
    /** A running VPN renews what the phone keeps for both servers so often. */
    static final long KEEP_MS=1200000;

    /** Whoever begins the session wipes them. */
    final byte[] response;
    private final String rooms;
    private final CompletableFuture<byte[]> answer;
    private boolean compared,moved,taken;

    private MeshSettings(byte[] response,CompletableFuture<byte[]> answer){
        this.response=response;this.answer=answer;rooms=answer==null?null:rooms(response);
    }
    /** They have just come from the settings server. */
    static MeshSettings confirmed(byte[] response){return new MeshSettings(response,null);}
    /** They were kept by the phone. The answer completes with newer ones, or with null when the server has none to give. */
    static MeshSettings kept(byte[] response,CompletableFuture<byte[]> answer){return new MeshSettings(response,answer);}

    /** How long a start waits for the server although it could begin at once. Times of zero mean never. */
    static long patience(long now,long answeredAt,long silentAt){
        return answeredAt>0&&now-answeredAt<FRESH_MS||silentAt>0&&now-silentAt<SILENT_MS?0:WAIT_MS;
    }
    static boolean arrived(long now,long answeredAt){return answeredAt>0&&now-answeredAt<ARRIVED_MS;}

    /** The start goes on without knowing what the server says about them. */
    boolean open(){return answer!=null&&!answer.isDone();}
    /**
     * What the end of a start means. Kept settings can be outdated, so with them no gateway refuses for good: newer ones
     * are tried at once, and without them the start is repeated later. Only confirmed settings make a refusal final.
     */
    Exception failed(ConnectivityOrchestrator.Rejected failure){
        boolean last=!failure.temporaryBootstrap&&(failure.category==ConnectivityOrchestrator.Failure.AUTH||failure.category==ConnectivityOrchestrator.Failure.BOOTSTRAP_UNAVAILABLE);
        if(moved()||last&&newer()!=null)return new MeshServers.Outdated();
        return last&&answer!=null?new ConnectivityOrchestrator.Rejected(ConnectivityOrchestrator.Failure.BOOTSTRAP_UNAVAILABLE,true):failure;
    }
    /** The newer settings name another shared room, so nobody will answer in this one. */
    boolean moved(){
        if(compared||answer==null||!answer.isDone())return moved;
        compared=true;byte[] next=newer();String named=next==null?null:rooms(next);
        moved=rooms!=null&&named!=null&&!named.equals(rooms);
        return moved;
    }
    /** For the session that has begun with the kept settings: the newer ones, only once. */
    CompletableFuture<byte[]> takeAnswer(){
        if(answer==null||taken)return null;
        taken=true;return answer;
    }
    private byte[] newer(){
        if(answer==null||taken||!answer.isDone()||answer.isCompletedExceptionally())return null;
        return answer.getNow(null);
    }
    /** The addresses let anybody into a room, so only a digest of them stays in memory. */
    private static String rooms(byte[] response){
        try{
            MessageDigest digest=MessageDigest.getInstance("SHA-256");
            for(JsonElement seed:parse(response).getAsJsonObject().getAsJsonObject("directory").getAsJsonArray("seeds"))
                digest.update((text(seed.getAsJsonObject().get("join_url"))+"\n").getBytes(StandardCharsets.UTF_8));
            return Base64.getEncoder().encodeToString(digest.digest());
        }catch(Exception unreadable){return null;}
    }
}
