package com.familyconnect.app;

import android.content.Context;
import com.google.gson.JsonObject;
import java.io.IOException;
import java.util.Arrays;
import javax.net.ssl.HttpsURLConnection;

final class ConnectionService {
    static String status = "off", healthStatus = "off";
}
final class Diagnostics {
    static final java.util.List<String> events=new java.util.concurrent.CopyOnWriteArrayList<>();
    static final ConnectionAttempts journal=new ConnectionAttempts();
    static void attempt(Context context,String id,ConnectionAttempts.Stage stage,String transport,ConnectionAttempts.Result result,ConnectionAttempts.Code code,ConnectionAttempts.Source source,int status,long duration){
        events.add(id+":"+stage+":"+code+":"+status);
        journal.event(id,stage,transport,"WIFI",result,code,source,status,System.currentTimeMillis(),duration,null);
    }
}

final class ChatNetworkAndroid {
    ChatNetworkAndroid(Context context) {}
    HttpsURLConnection openHttps(String address, ReadinessFetchTrace trace) throws Exception {
        if (trace != null) trace.network("CELLULAR", 1);
        return (HttpsURLConnection) new java.net.URL(address).openConnection();
    }
    boolean bindSocket(int descriptor) { throw new AssertionError("No native socket expected"); }
}

final class VpnHealth {
    static final String SOURCE = "10.79.0.2";
    static android.net.Network network;
    VpnHealth(Context context) {}
    android.net.Network find(String source) { return SOURCE.equals(source) ? network : null; }
}

final class ControlRnsAndroid {
    static int opens;
    ControlRnsAndroid(Context context, long deadline) {}
    void openReadiness(ReadinessFetchTrace trace) throws FriendsReadinessProtocol.Unavailable {
        opens++;
        throw new FriendsReadinessProtocol.Unavailable();
    }
    byte[] requestReadiness(String path, byte[] raw) { throw new AssertionError("Relay must not open"); }
    void cancel() {}
    void close() {}
}

final class FriendsIdentityVault {
    static byte[] saved;
    static int creates;
    FriendsIdentityVault(Context context) {}
    ControlIdentity create() {
        if (saved != null) throw new AssertionError("Unexpected identity replacement");
        ControlIdentity identity = ControlIdentity.generate();
        saved = identity.material();
        creates++;
        return identity;
    }
    ControlIdentity load() throws IOException {
        if (saved == null) throw new IOException("Synthetic identity absent");
        return ControlIdentity.restore(saved);
    }
    static void reset() {
        if (saved != null) Arrays.fill(saved, (byte) 0);
        saved = null;
        creates = 0;
    }
}

final class FriendsConfigurationVault {
    static final Object LOCK = new Object();
    static volatile byte[] saved;
    static boolean failRead, failWrite;
    static volatile int writes;
    static int failAfter=-1;
    /** The journal of the servers of the signed list (SERVER-LIST-20261226): its own names, its own synthetic storage. */
    static final String SERVERS_ALIAS = "family-connect-friends-server-configuration-v1", SERVERS_FILE = "friends-server-configuration.enc";
    static volatile byte[] savedServers;
    private final boolean servers;
    FriendsConfigurationVault(Context context) { this(context, false); }
    FriendsConfigurationVault(Context context, boolean explicit) { servers = false; }
    private FriendsConfigurationVault(boolean servers) { this.servers = servers; }
    static FriendsConfigurationVault servers(Context context) { return new FriendsConfigurationVault(true); }
    byte[] read() throws IOException {
        byte[] current = servers ? savedServers : saved;
        if(failRead||current==null)throw new IOException("Synthetic storage read failure");
        return current.clone();
    }
    void create(byte[] raw) throws IOException { write(raw); }
    void write(byte[] raw) throws IOException {
        if(failWrite||failAfter>=0&&writes>=failAfter)throw new IOException("Synthetic storage write failure");
        if(servers)savedServers=raw.clone();else saved=raw.clone();
        writes++;
    }
}

final class FriendsRestricted {
    static void prewarm(Context context) {}
    static RestrictedCache cache(Context context,ControlIdentity identity,String gateway){throw new AssertionError("No MESH fetch in this fixture");}
}

final class ControlTrust {
    static byte[] anchor(Context context) { return ConfigurationAccessTest.anchor(); }
}

final class RestrictedVault implements RestrictedCache.Storage {
    static final Object LOCK = new Object();
    RestrictedVault(Context context) {}
    public byte[] read() { return null; }
    public void write(byte[] raw) { throw new AssertionError("Chat cannot provision missing readiness"); }
}

final class NativeRestricted {
    static int acquisitions;
    static void load() {}
    static boolean validateDelivery(byte[] raw, byte[] identity, byte[] anchor) { throw new AssertionError("Missing cache cannot reach validation"); }
    static long chatAcquire(byte[] raw, byte[] identity, byte[] anchor, String resolver, ChatNetworkAndroid network) {
        acquisitions++;
        throw new AssertionError("Missing cache cannot reach native carrier");
    }
    static int chatState(long handle) { throw new AssertionError(); }
    static void chatRelease(long handle) { throw new AssertionError(); }
    static int chatOpen(long handle, int timeout) { throw new AssertionError(); }
    static String chatRequest(long handle, String path, String body, int timeout) { throw new AssertionError(); }
}

final class BuildConfig {
    static final String VERSION_NAME = "isolated-test";
    static final int VERSION_CODE = 113;
}

final class DeviceSupport {
    static void store(Context context, String device, String support) { throw new AssertionError(); }
}

final class ChatLocalAndroid {
    com.google.gson.JsonElement call(String method, JsonObject args) { throw new AssertionError(); }
    JsonObject enrollmentProof(String device, String nonce) { throw new AssertionError(); }
    void acceptSupport(JsonObject response,String device){throw new AssertionError();}
}

final class ProvisioningCarrier {
    ProvisioningCarrier(Context context,String gateway,long deadline,ReadinessFetchTrace trace){throw new AssertionError();}
    JsonObject post(String path,JsonObject body,String id){throw new AssertionError();}
    void close(){}
}
final class ChatCarrier {
    JsonObject request(String path,String body,int timeout){throw new AssertionError();}
}
