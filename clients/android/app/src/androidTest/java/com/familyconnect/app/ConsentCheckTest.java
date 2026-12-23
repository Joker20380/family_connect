package com.familyconnect.app;
import android.content.Context;
import android.content.Intent;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;
import org.junit.Test;
import org.junit.runner.RunWith;
import static org.junit.Assume.assumeTrue;
/** Temporary measurement, removed before merge: only the VPN confirmation, without a VPN. */
@RunWith(AndroidJUnit4.class)
public class ConsentCheckTest {
    @Test public void confirm()throws Exception{
        assumeTrue(InstrumentationRegistry.getArguments().containsKey("fc_consent_check"));
        AwgRuntimeTest helper=new AwgRuntimeTest();Context context=helper.context;
        InstrumentationRegistry.getInstrumentation().startActivitySync(new Intent(context,MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
        helper.revokeThroughSystemDialog();
    }
}
