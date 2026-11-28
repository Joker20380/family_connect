package com.familyconnect.app;

import android.app.Activity;
import android.content.Context;
import android.content.Intent;
import android.os.SystemClock;
import androidx.test.platform.app.InstrumentationRegistry;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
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
import javax.net.ssl.HttpsURLConnection;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLSocketFactory;
import javax.net.ssl.TrustManagerFactory;
import org.junit.Test;
import static org.junit.Assert.*;

public class BasicMetadataUploadRuntimeTest {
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
        try {
            new FriendsAccessAndroid(storage).activate(settings.get("invitation").getAsString());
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
            Method object = TechnicalMetadataUpload.class.getDeclaredMethod("object");
            object.setAccessible(true);
            object.invoke(upload);
            deadline = SystemClock.elapsedRealtime() + 20000;
            while (!"REVOKED".equals(status.get(upload)) && SystemClock.elapsedRealtime() < deadline) SystemClock.sleep(50);
            assertEquals("REVOKED", status.get(upload));
            assertFalse(storage.actual().getBoolean("revoke_pending", true));
            assertEquals("OFF", storage.actual().getString("mode", ""));
            assertEquals(2, storage.actual().getLong("epoch", 0));
        } finally {
            if (upload != null) {
                Method detach = TechnicalMetadataUpload.class.getDeclaredMethod("detach");
                detach.setAccessible(true);
                detach.invoke(upload);
            }
            if (activity != null) {
                Activity owned = activity;
                InstrumentationRegistry.getInstrumentation().runOnMainSync(owned::finish);
            }
            HttpsURLConnection.setDefaultSSLSocketFactory(previous);
        }
    }
}
