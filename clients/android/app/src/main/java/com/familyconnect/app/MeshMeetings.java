package com.familyconnect.app;

import android.content.Context;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.List;

/**
 * The meetings where a MESH server waits for this phone all the time. The server tells them in every session and also
 * whether a start begins there or in the usual call service, and the phone keeps it encrypted for the next start. Only
 * the native part reads what it says. MESH works without it as well, so no fault in here ends a start or a session.
 */
final class MeshMeetings {
    interface Storage extends RestrictedCache.Storage {
        /** Forgets everything, also what can no longer be read. */
        void discard() throws Exception;
    }
    private static final int LIMIT=4096;
    /** The server has said that it waits nowhere. */
    private static final byte[] NOWHERE={'-'};
    private final Storage own,other;

    MeshMeetings(Storage own,Storage other) { this.own=own;this.other=other; }
    static MeshMeetings of(Context context,String gateway) {
        List<String> servers=MeshServers.of(gateway);
        return new MeshMeetings(vault(context,servers.get(0)),vault(context,servers.get(1)));
    }
    private static Storage vault(Context context,String gateway) { return new RestrictedVault(context,"mesh-meetings",gateway); }

    /** For a start. A server that has not said anything yet may wait where the other one does. */
    byte[] known() {
        byte[] kept=read(own);
        if(kept==null)kept=read(other);
        return kept==null||Arrays.equals(kept,NOWHERE)?new byte[0]:kept;
    }
    /** From a session. Null means that the server has not said anything, and an empty text that it waits nowhere. */
    void told(String meetings) {
        if(meetings==null||meetings.length()>LIMIT||meetings.isEmpty()&&known().length==0)return;
        byte[] next=meetings.isEmpty()?NOWHERE:meetings.getBytes(StandardCharsets.UTF_8);
        if(Arrays.equals(next,read(own)))return;
        try { own.write(next); }
        catch(Exception damaged) {
            try { own.discard();own.write(next); }catch(Exception unavailable) {} // The next session tells it again.
        }
    }
    private static byte[] read(Storage storage) {
        try { return storage.read(); }catch(Exception damaged) { return null; }
    }
}
