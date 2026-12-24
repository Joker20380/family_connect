package com.familyconnect.app;

import android.content.Context;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.security.KeyStore;
import org.junit.After;
import org.junit.Before;
import org.junit.Test;
import org.junit.runner.RunWith;
import static org.junit.Assert.*;

/** The links of the second call service in the real key store, apart from those that the application itself keeps. */
@RunWith(AndroidJUnit4.class)
public class MeshMeetingsRuntimeTest {
    private static final String CONTENT="test-meetings",LINKS="{\"links\":[\"https://room.invalid/j/1/1\"]}";
    private final Context context=InstrumentationRegistry.getInstrumentation().getTargetContext();
    private final File file=new File(context.getNoBackupFilesDir(),CONTENT+".enc");

    private RestrictedVault vault(String gateway){return new RestrictedVault(context,CONTENT,gateway);}
    private MeshMeetings first(){return new MeshMeetings(vault(RestrictedGateway.PRIMARY),vault(RestrictedGateway.SECONDARY));}
    private MeshMeetings second(){return new MeshMeetings(vault(RestrictedGateway.SECONDARY),vault(RestrictedGateway.PRIMARY));}
    private static String known(MeshMeetings meetings){return new String(meetings.known(),StandardCharsets.UTF_8);}

    @Before @After public void forget()throws Exception{
        vault(RestrictedGateway.PRIMARY).discard();vault(RestrictedGateway.SECONDARY).discard();
    }

    @Test public void linksAreEncryptedAndSurviveAFaultOfTheStorage()throws Exception{
        first().told("");assertFalse(file.exists());assertEquals("",known(first()));
        first().told(LINKS);assertEquals(LINKS,known(first()));assertEquals(LINKS,known(second()));
        assertFalse(new String(Files.readAllBytes(file.toPath()),StandardCharsets.ISO_8859_1).contains("room.invalid"));
        second().told("");assertEquals("",known(second()));assertEquals(LINKS,known(first()));

        Files.write(file.toPath(),new byte[]{1,2,3});assertEquals("",known(first()));
        first().told(LINKS);assertEquals(LINKS,known(first()));
        KeyStore keys=KeyStore.getInstance("AndroidKeyStore");keys.load(null);
        keys.deleteEntry("family-connect-"+CONTENT+"-v1");assertEquals("",known(first()));
        first().told(LINKS);assertEquals(LINKS,known(first()));
        assertTrue(file.delete());assertEquals("",known(first()));
        first().told(LINKS);assertEquals(LINKS,known(first()));

        // The settings of the server are kept somewhere else.
        assertNotEquals(file,new File(context.getNoBackupFilesDir(),"restricted-readiness.enc"));
        first().told("");assertEquals("",known(first()));
    }
}
