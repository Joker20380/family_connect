package com.familyconnect.app;

import android.graphics.Bitmap;
import android.os.Bundle;
import android.view.Gravity;
import android.view.View;
import android.view.WindowManager;
import android.widget.*;
import com.google.gson.JsonObject;
import com.google.zxing.BarcodeFormat;
import com.google.zxing.EncodeHintType;
import com.google.zxing.qrcode.QRCodeWriter;
import com.google.zxing.common.BitMatrix;
import java.util.Collections;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** The QR contains a referral link, never a batch of invitation codes. */
public final class ReferralActivity extends LocalizedActivity {
    private final ExecutorService worker=Executors.newSingleThreadExecutor();
    private LinearLayout content;
    private TextView status;
    private Button load;
    private boolean rendered;
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);setTitle(R.string.set_invite);
        SettingsPage page=new SettingsPage(this,R.string.set_invite,this::finish);content=Rows.pad(Rows.frame(page.column),14,16);
        Rows.line(content,13,TerminalUi.TEXT,0).setText(R.string.invite_how);
        status=Rows.line(content,13,TerminalUi.MUTED,12);status.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        load=Rows.button(content,R.string.referral_load,TerminalUi.AMBER,true,this::load);above(load,14);
        TerminalUi.show(this,page);
        // The managed technical launcher has no Friends activity in its manifest.
        if(getPackageName().endsWith(".friends"))TerminalUi.tabs(page,this,3);
        load();
    }
    private void above(View view,float space){((LinearLayout.LayoutParams)view.getLayoutParams()).topMargin=TerminalUi.dp(this,space);}
    private void load() {
        if(rendered)return;load.setVisibility(View.GONE);status.setText(R.string.referral_loading);int size=TerminalUi.dp(this,232);
        worker.execute(()->{
            try {
                JsonObject result=new FriendsAccessAndroid(this).referral();
                String url=result.get("url").getAsString();int remaining=result.get("remaining").getAsInt();
                BitMatrix matrix=new QRCodeWriter().encode(url,BarcodeFormat.QR_CODE,size,size,
                    Collections.singletonMap(EncodeHintType.MARGIN,4));
                int[] pixels=new int[size*size];
                for(int y=0;y<size;y++)for(int x=0;x<size;x++)pixels[y*size+x]=matrix.get(x,y)?TerminalUi.BACKGROUND:TerminalUi.TEXT;
                Bitmap bitmap=Bitmap.createBitmap(pixels,size,size,Bitmap.Config.ARGB_8888);
                runOnUiThread(()->{if(!isDestroyed())show(bitmap,url,remaining);});
            } catch(Exception failure) {
                runOnUiThread(()->{if(!isDestroyed()){status.setText(R.string.referral_unavailable);load.setVisibility(View.VISIBLE);}});
            }
        });
    }
    private void show(Bitmap code,String url,int remaining){
        rendered=true;status.setVisibility(View.GONE);
        ImageView qr=new ImageView(this);qr.setImageBitmap(code);qr.setAdjustViewBounds(true);qr.setTag("invite_qr");
        qr.setContentDescription(getString(R.string.referral_qr));LinearLayout.LayoutParams place=new LinearLayout.LayoutParams(-2,-2);place.gravity=Gravity.CENTER_HORIZONTAL;content.addView(qr,place);above(qr,16);
        Button copy=Rows.copy(content,R.string.invite_copy,true,"Tact VPN",()->url);copy.setTag("invite_copy");above(copy,16);
        TextView left=Rows.line(content,12,TerminalUi.MUTED,12);left.setText(getString(R.string.referral_remaining,remaining));left.setGravity(Gravity.CENTER_HORIZONTAL);
    }
    @Override protected void onDestroy(){worker.shutdownNow();super.onDestroy();}
}
