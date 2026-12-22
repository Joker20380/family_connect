package com.familyconnect.app;

import android.app.AlertDialog;
import android.content.Context;
import android.os.Build;
import android.widget.TextView;
import androidx.test.core.app.ActivityScenario;
import androidx.test.platform.app.InstrumentationRegistry;
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.Test;
import static org.junit.Assert.*;

public final class ConnectionAttemptsRuntimeTest {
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
                    scenario.onActivity(activity->{
                        String attempt=Diagnostics.beginAttempt(activity,"tcp","nl-amsterdam-1");
                        Diagnostics.attempt(activity,attempt,ConnectionAttempts.Stage.CONFIG_FETCH,"tcp",ConnectionAttempts.Result.FAILED,ConnectionAttempts.Code.CONFIG_SERVICE,ConnectionAttempts.Source.SERVER,503,300);
                        Diagnostics.attempt(activity,attempt,ConnectionAttempts.Stage.TERMINATED,"tcp",ConnectionAttempts.Result.FAILED,ConnectionAttempts.Code.INTERNAL,ConnectionAttempts.Source.NONE,0,350);
                        Diagnostics.attemptState(activity,attempt,"FAILED");
                        AtomicBoolean chosen=new AtomicBoolean();String before=ConnectionService.requestedTransport;
                        AlertDialog dialog=AttemptView.show(activity,()->chosen.set(true));
                        try{
                            TextView body=dialog.findViewById(android.R.id.message);assertNotNull(body);
                            String text=body.getText().toString();assertTrue(text.contains("CONFIG_SERVICE"));assertTrue(text.contains("HTTP 503"));
                            assertTrue(text.contains(activity.getString(R.string.attempt_config_service)));assertFalse(chosen.get());assertEquals(before,ConnectionService.requestedTransport);
                            assertEquals(activity.getString(R.string.diagnostics_send),dialog.getButton(AlertDialog.BUTTON_POSITIVE).getText().toString());
                            dialog.getButton(AlertDialog.BUTTON_NEUTRAL).performClick();assertTrue(chosen.get());
                        }finally{dialog.dismiss();}
                    });
                }
            }
        }finally{AppLanguage.select(context,language);}
    }
}
