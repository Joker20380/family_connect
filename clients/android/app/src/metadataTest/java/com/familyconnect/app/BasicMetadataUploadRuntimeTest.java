package com.familyconnect.app;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.os.SystemClock;
import androidx.test.platform.app.InstrumentationRegistry;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import com.google.gson.JsonArray;
import java.io.ByteArrayInputStream;
import java.lang.reflect.Constructor;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.cert.CertificateFactory;
import java.util.Base64;
import java.net.DatagramSocket;
import java.net.DatagramPacket;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.URL;
import java.util.Arrays;
import java.util.UUID;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;
import javax.net.ssl.HttpsURLConnection;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLSocketFactory;
import javax.net.ssl.TrustManagerFactory;
import org.junit.Test;
import static org.junit.Assert.*;

public class BasicMetadataUploadRuntimeTest {
    private static final class Traffic implements AutoCloseable {
        final AwgRuntimeTest helper=new AwgRuntimeTest();
        final AtomicInteger completed=new AtomicInteger();
        final AtomicReference<Throwable> failed=new AtomicReference<>();
        final JsonArray receipts=new JsonArray();
        volatile boolean stopped;
        Thread worker;
        void start() throws Exception {
            assertFalse(helper.vpn());
            helper.shell("appops set "+BuildConfig.APPLICATION_ID+" ACTIVATE_VPN allow");
            assertNull(android.net.VpnService.prepare(helper.context));
            new ProfileStore(helper.context,Transport.AWG).save(ProfileValidator.validate(AwgRuntimeTest.profile(Transport.AWG),Transport.AWG));
            helper.context.startForegroundService(new Intent(helper.context,ConnectionService.class).setAction("connect").putExtra("transport","awg"));
            helper.waitState("on");
            android.net.Network network=helper.readyNetwork("10.78.0.4");
            worker=new Thread(()->{
                try {
                    while(!stopped) {
                        for(String target:new String[]{"198.19.0.1","fd78:fccc::1"})try(DatagramSocket socket=new DatagramSocket(null)) {
                            network.bindSocket(socket);socket.bind(new InetSocketAddress(0));socket.setSoTimeout(2500);
                            byte[] nonce=UUID.randomUUID().toString().getBytes(StandardCharsets.US_ASCII);
                            socket.send(new DatagramPacket(nonce,nonce.length,InetAddress.getByName(target),18765));
                            DatagramPacket reply=new DatagramPacket(new byte[128],128);socket.receive(reply);
                            assertArrayEquals(nonce,Arrays.copyOf(reply.getData(),reply.getLength()));completed.incrementAndGet();
                        }
                        SystemClock.sleep(50);
                    }
                } catch(Throwable error) {failed.set(error);}
            },"metadata-real-vpn-traffic");
            worker.start();
        }
        void phase(String name,int before) throws Exception {
            long deadline=SystemClock.elapsedRealtime()+5000;
            while(completed.get()-before<6&&failed.get()==null&&SystemClock.elapsedRealtime()<deadline)SystemClock.sleep(20);
            assertNull("Real VPN traffic failed during "+name,failed.get());
            assertTrue("No completed traffic during "+name,completed.get()-before>=6);
            JsonObject row=new JsonObject();row.addProperty("phase",name);row.addProperty("completed",completed.get()-before);
            row.addProperty("failed",0);row.addProperty("at_ms",SystemClock.elapsedRealtime());receipts.add(row);
        }
        public void close() throws Exception {
            stopped=true;
            if(worker!=null)worker.join(3000);
            try(java.io.FileOutputStream stream=helper.context.openFileOutput("metadata-traffic.json",Context.MODE_PRIVATE)) {
                stream.write(receipts.toString().getBytes(StandardCharsets.UTF_8));
            }
            helper.context.startService(new Intent(helper.context,ConnectionService.class).setAction("disconnect"));
            helper.waitState("off");helper.clean();
            new ProfileStore(helper.context,Transport.AWG).clear();
            assertNull("Real VPN traffic failed",failed.get());
            assertFalse(worker!=null&&worker.isAlive());
        }
    }
    private static void fault(JsonObject settings,String mode) throws Exception {
        HttpsURLConnection connection=(HttpsURLConnection)new URL("https://185.251.89.19:8443/fixture/fault").openConnection();
        connection.setConnectTimeout(5000);connection.setReadTimeout(5000);connection.setRequestMethod("POST");connection.setDoOutput(true);
        JsonObject request=new JsonObject();request.addProperty("token",settings.get("control_token").getAsString());request.addProperty("mode",mode);
        byte[] bytes=request.toString().getBytes(StandardCharsets.UTF_8);connection.setFixedLengthStreamingMode(bytes.length);
        try {try(java.io.OutputStream output=connection.getOutputStream()){output.write(bytes);}assertEquals(200,connection.getResponseCode());}
        finally {connection.disconnect();}
    }
    private static void waitStatus(TechnicalMetadataUpload upload,Field status,String expected) throws Exception {
        long deadline=SystemClock.elapsedRealtime()+20000;
        while(!expected.equals(status.get(upload))&&SystemClock.elapsedRealtime()<deadline)SystemClock.sleep(50);
        assertEquals(expected,status.get(upload));
    }
    private static void trigger(TechnicalMetadataUpload upload) throws Exception {
        Field field=TechnicalMetadataUpload.class.getDeclaredField("schedule");field.setAccessible(true);
        ((TechnicalMetadataSchedule)field.get(upload)).revoke();
        Method flush=TechnicalMetadataUpload.class.getDeclaredMethod("flush");flush.setAccessible(true);flush.invoke(upload);
    }
    @Test public void authenticatedAutomaticSampleAndRevoke() throws Exception {
        assertEquals("ranchu", android.os.Build.HARDWARE);
        assertEquals("com.familyconnect.app.metadata", BuildConfig.APPLICATION_ID);
        assertTrue(BuildConfig.BASIC_METADATA_APPROVED);
        String input = InstrumentationRegistry.getArguments().getString("fc_metadata_input");
        assertNotNull(input);
        assertTrue(input.matches("/data/local/tmp/fc-metadata-[a-f0-9]{32}.json"));
        JsonObject settings = JsonParser.parseString(new String(Files.readAllBytes(Path.of(input)), StandardCharsets.UTF_8)).getAsJsonObject();
        KeyStore roots = KeyStore.getInstance(KeyStore.getDefaultType());
        roots.load(null);
        roots.setCertificateEntry("disposable-metadata", CertificateFactory.getInstance("X.509").generateCertificate(
            new ByteArrayInputStream(Base64.getDecoder().decode(settings.get("ca").getAsString()))));
        TrustManagerFactory trust = TrustManagerFactory.getInstance(TrustManagerFactory.getDefaultAlgorithm());
        trust.init(roots);
        SSLContext tls = SSLContext.getInstance("TLS");
        tls.init(null, trust.getTrustManagers(), null);
        SSLSocketFactory previous = HttpsURLConnection.getDefaultSSLSocketFactory();
        HttpsURLConnection.setDefaultSSLSocketFactory(tls.getSocketFactory());
        BasicMetadataStorageRuntimeTest.Storage storage = new BasicMetadataStorageRuntimeTest.Storage("metadata-authenticated");
        TechnicalMetadataUpload upload = null;
        Activity activity = null;
        Traffic traffic = null;
        Throwable refused = null;
        try {
            new FriendsAccessAndroid(storage).activate(settings.get("invitation").getAsString());
            if(settings.get("traffic").getAsBoolean()){traffic=new Traffic();traffic.start();}
            Constructor<TechnicalMetadataUpload> constructor = TechnicalMetadataUpload.class.getDeclaredConstructor(Context.class);
            constructor.setAccessible(true);
            upload = constructor.newInstance(storage);
            Field singleton = TechnicalMetadataUpload.class.getDeclaredField("instance");
            singleton.setAccessible(true);
            singleton.set(null, upload);
            Field status = TechnicalMetadataUpload.class.getDeclaredField("status");
            status.setAccessible(true);
            Context context = InstrumentationRegistry.getInstrumentation().getTargetContext();
            Intent launch = context.getPackageManager().getLaunchIntentForPackage(context.getPackageName());
            assertNotNull(launch);
            activity = InstrumentationRegistry.getInstrumentation().startActivitySync(launch.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            long deadline = SystemClock.elapsedRealtime() + 20000;
            while (!"BASIC_STORED_NO_CONSENT_CLAIM".equals(status.get(upload)) && SystemClock.elapsedRealtime() < deadline) SystemClock.sleep(50);
            assertEquals("BASIC_STORED_NO_CONSENT_CLAIM", status.get(upload));
            assertEquals(TechnicalMetadataPolicy.POLICY, storage.actual().getString("notice_policy", ""));
            assertEquals(2, storage.actual().getLong("sequence", 0));
            JsonObject delayed=traffic==null?null:TechnicalMetadataSnapshot.basicReport(1,999,TechnicalMetadataAndroid.sample(storage,true));
            if(traffic!=null) {
                traffic.phase("sample-accepted",0);
                for(String mode:new String[]{"unavailable","rate","error"}) {
                    int before=traffic.completed.get();fault(settings,mode);trigger(upload);
                    waitStatus(upload,status,mode.equals("rate")?"RATE_LIMITED":"UNAVAILABLE");
                    traffic.phase(mode,before);
                }
                fault(settings,"unavailable");
                status.set(upload,"TEST_WAITING_FOR_OFFLINE_REVOKE");
            }
            Method object = TechnicalMetadataUpload.class.getDeclaredMethod("object");
            object.setAccessible(true);
            object.invoke(upload);
            if(traffic!=null) {
                int before=traffic.completed.get();waitStatus(upload,status,"UNAVAILABLE");
                assertTrue(storage.actual().getBoolean("revoke_pending",false));
                traffic.phase("offline-revoke",before);fault(settings,"none");trigger(upload);
            }
            deadline = SystemClock.elapsedRealtime() + 20000;
            while (!"REVOKED".equals(status.get(upload)) && SystemClock.elapsedRealtime() < deadline) SystemClock.sleep(50);
            assertEquals("REVOKED", status.get(upload));
            assertFalse(storage.actual().getBoolean("revoke_pending", true));
            assertEquals("OFF", storage.actual().getString("mode", ""));
            assertEquals(2, storage.actual().getLong("epoch", 0));
            if(traffic!=null)traffic.phase("revoke-delivered",traffic.completed.get());
            if(traffic!=null) {
                int before=traffic.completed.get();
                try {new FriendsAccessAndroid(storage).technicalMetadata(delayed);fail("Late old-epoch sample accepted");}
                catch(FriendsAccessAndroid.Denied denied) {assertFalse(storage.actual().getBoolean("revoke_pending",true));}
                traffic.phase("late-sample-refused",before);
            }
        } catch(Exception|AssertionError error) {
            refused=error;throw error;
        } finally {
            try {
            if (upload != null) {
                Method detach = TechnicalMetadataUpload.class.getDeclaredMethod("detach");
                detach.setAccessible(true);
                detach.invoke(upload);
            }
            if (activity != null) {
                Activity owned = activity;
                InstrumentationRegistry.getInstrumentation().runOnMainSync(owned::finish);
            }
            if(traffic!=null)traffic.close();
            } catch(Exception|AssertionError cleanup) {
                if(refused!=null)refused.addSuppressed(cleanup);else throw cleanup;
            } finally {HttpsURLConnection.setDefaultSSLSocketFactory(previous);}
        }
    }
}
