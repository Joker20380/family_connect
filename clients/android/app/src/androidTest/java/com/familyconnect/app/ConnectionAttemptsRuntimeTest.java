package com.familyconnect.app;

import android.app.AlertDialog;
import android.content.Context;
import android.content.ContextWrapper;
import android.os.Build;
import android.widget.TextView;
import androidx.test.core.app.ActivityScenario;
import androidx.test.platform.app.InstrumentationRegistry;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;
import java.io.File;
import java.io.FileOutputStream;
import java.lang.reflect.Field;
import java.util.UUID;
import com.google.gson.JsonObject;
import org.junit.Test;
import static org.junit.Assert.*;

public final class ConnectionAttemptsRuntimeTest {
    @Test public void failedDiskWritesKeepAttemptOwnershipAndRecoverPersistence()throws Exception{
        Context context=InstrumentationRegistry.getInstrumentation().getTargetContext();
        org.junit.Assume.assumeTrue(context.getPackageName().endsWith(".friends"));
        assertTrue(Build.FINGERPRINT.contains("generic")||Build.MODEL.contains("sdk"));
        assertFalse(SupportAutomation.consented(context));
        File location=new File(context.getCacheDir(),"attempt-storage-"+UUID.randomUUID());
        try(FileOutputStream file=new FileOutputStream(location)){file.write(1);}
        Context blocked=new ContextWrapper(context){
            @Override public Context getApplicationContext(){return this;}
            @Override public File getNoBackupFilesDir(){return location;}
        };
        Field singleton=Diagnostics.class.getDeclaredField("instance");singleton.setAccessible(true);
        Object previous=singleton.get(null);singleton.set(null,null);
        try{
            String last="";
            for(String mode:new String[]{"awg","tcp","auto","telemost"}){
                String id=Diagnostics.beginAttempt(blocked,mode,"nl-amsterdam-1");
                assertTrue("Disk failure must retain the owning ID",id.matches("[0-9a-f]{32}"));assertNotEquals(last,id);last=id;
                Diagnostics.attempt(blocked,id,ConnectionAttempts.Stage.CONFIG_FETCH,mode,ConnectionAttempts.Result.FAILED,ConnectionAttempts.Code.CONFIG_SERVICE,ConnectionAttempts.Source.SERVER,503,300);
                Diagnostics.attempt(blocked,id,ConnectionAttempts.Stage.TERMINATED,mode,ConnectionAttempts.Result.FAILED,ConnectionAttempts.Code.INTERNAL,ConnectionAttempts.Source.NONE,0,350);
                Diagnostics.attemptState(blocked,id,"FAILED");
                JsonObject actual=Diagnostics.latestAttempt(blocked);
                assertEquals(id,actual.get("id").getAsString());assertEquals("FAILED",actual.get("state").getAsString());
                assertEquals("CONFIG_SERVICE",actual.get("first_error").getAsString());assertEquals(3,actual.getAsJsonArray("events").size());
            }
            assertTrue(location.isFile());assertTrue(location.delete());assertTrue(location.mkdir());
            Diagnostics.attemptState(blocked,last,"FAILED");
            ConnectionAttempts restored=new ConnectionAttempts();
            restored.restore(new android.util.AtomicFile(new File(location,"diag-attempts.json")).readFully(),System.currentTimeMillis());
            assertEquals(4,restored.snapshot(System.currentTimeMillis()).getAsJsonArray("attempts").size());
            JsonObject latest=restored.latest(System.currentTimeMillis());
            assertEquals(last,latest.get("id").getAsString());assertEquals("CONFIG_SERVICE",latest.get("first_error").getAsString());
        }finally{
            singleton.set(null,previous);
            File[] files=location.listFiles();if(files!=null)for(File file:files)assertTrue(file.delete());
            assertTrue(location.delete());
        }
    }
    @Test public void actualLocalizedAttemptDialogKeepsCauseAndRequiresModeChoice(){
        Context context=InstrumentationRegistry.getInstrumentation().getTargetContext();
        org.junit.Assume.assumeTrue(context.getPackageName().endsWith(".friends"));
        assertTrue(Build.FINGERPRINT.contains("generic")||Build.MODEL.contains("sdk"));
        assertFalse(context.getSharedPreferences(FriendsActivity.class.getName(),Context.MODE_PRIVATE).getBoolean("activated",false));
        assertFalse(SupportAutomation.consented(context));
        String language=AppLanguage.selected(context);
        try{
            for(String selected:new String[]{"ru","en"}){
                AppLanguage.select(context,selected);
                try(ActivityScenario<FriendsActivity> scenario=ActivityScenario.launch(FriendsActivity.class)){
                    AtomicBoolean chosen=new AtomicBoolean();
                    AtomicReference<AlertDialog> opened=new AtomicReference<>();
                    try{
                        scenario.onActivity(activity->{
                            String attempt=Diagnostics.beginAttempt(activity,"tcp","nl-amsterdam-1");
                            Diagnostics.attempt(activity,attempt,ConnectionAttempts.Stage.CONFIG_FETCH,"tcp",ConnectionAttempts.Result.FAILED,ConnectionAttempts.Code.CONFIG_SERVICE,ConnectionAttempts.Source.SERVER,503,300);
                            Diagnostics.attempt(activity,attempt,ConnectionAttempts.Stage.TERMINATED,"tcp",ConnectionAttempts.Result.FAILED,ConnectionAttempts.Code.INTERNAL,ConnectionAttempts.Source.NONE,0,350);
                            Diagnostics.attemptState(activity,attempt,"FAILED");
                            String before=ConnectionService.requestedTransport;
                            AlertDialog dialog=AttemptView.show(activity,()->chosen.set(true));
                            opened.set(dialog);
                            TextView body=dialog.findViewById(android.R.id.message);assertNotNull(body);
                            String text=body.getText().toString();assertTrue(text.contains("CONFIG_SERVICE"));assertTrue(text.contains("HTTP 503"));
                            assertTrue(text.contains(activity.getString(R.string.attempt_config_service)));assertFalse(chosen.get());assertEquals(before,ConnectionService.requestedTransport);
                            assertEquals(activity.getString(R.string.diagnostics_send),dialog.getButton(AlertDialog.BUTTON_POSITIVE).getText().toString());
                            assertEquals(activity.getString(R.string.attempt_other_mode),dialog.getButton(AlertDialog.BUTTON_NEUTRAL).getText().toString());
                            assertTrue(dialog.getButton(AlertDialog.BUTTON_NEUTRAL).performClick());
                        });
                        // AlertDialog dispatches its listener through the main looper.
                        InstrumentationRegistry.getInstrumentation().waitForIdleSync();
                        assertTrue("Explicit mode choice must reach the listener",chosen.get());
                    }finally{
                        InstrumentationRegistry.getInstrumentation().runOnMainSync(()->{if(opened.get()!=null)opened.get().dismiss();});
                    }
                }
            }
        }finally{AppLanguage.select(context,language);}
    }
}
