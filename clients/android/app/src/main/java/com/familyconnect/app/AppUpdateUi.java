package com.familyconnect.app;

import android.app.Activity;
import android.content.*;
import android.content.pm.*;
import android.net.Uri;
import android.os.*;
import android.provider.Settings;
import android.widget.*;
import java.io.*;
import java.util.*;
import java.util.concurrent.*;
import javax.net.ssl.HttpsURLConnection;

final class AppUpdateUi {
    private final Activity activity;private final Handler main=new Handler(Looper.getMainLooper());
    private final ExecutorService worker=Executors.newSingleThreadExecutor();
    private volatile boolean closed,cancelled;private boolean busy;private AppUpdate candidate;private File ready;
    private LinearLayout frame;private TextView title,note;private Button action,cancel;private LoadTicks progress;private int message=R.string.update_hint,percent;
    /** When the last answer about a new version came, in milliseconds since 1970. */
    private long checked;private Boolean plain;private Sheet notice;
    private boolean foreground;private Runnable openSettings;
    AppUpdateUi(Activity activity){this.activity=activity;}
    /** The version as people read it: without the name of the test series behind it. */
    static String brief(String version){int end=version.indexOf('-');return end<0?version:version.substring(0,end);}
    /** The version with the number of the build: two builds of one version are told apart by it. */
    static String name(Context context,String version,long build){return context.getString(R.string.about_build,brief(version),build);}
    static long build(Context context){try{return code(context.getPackageManager().getPackageInfo(context.getPackageName(),0));}catch(PackageManager.NameNotFoundException impossible){return 0;}}
    /** The name of a newer version, or null when none is known. */
    String found(){return candidate==null?null:name(activity,candidate.version,candidate.code);}
    void attach(LinearLayout column){
        frame=Rows.frame(column);frame.setTag("update_card");LinearLayout card=Rows.pad(frame,12,12);plain=null;
        title=Rows.line(card,14.5f,TerminalUi.TEXT,0);title.setTag("update_title");title.setAccessibilityLiveRegion(android.view.View.ACCESSIBILITY_LIVE_REGION_POLITE);note=Rows.line(card,13,TerminalUi.MUTED,4);note.setTag("update_note");
        progress=new LoadTicks(activity,60);LinearLayout.LayoutParams line=new LinearLayout.LayoutParams(-1,TerminalUi.dp(activity,9));line.topMargin=TerminalUi.dp(activity,11);card.addView(progress,line);progress.ink(TerminalUi.AMBER);
        action=Rows.button(card,R.string.update_check,TerminalUi.TEXT,false,this::act);cancel=Rows.button(card,R.string.update_cancel,TerminalUi.AMBER,false,()->{cancelled=true;});
        for(Button button:new Button[]{action,cancel})((LinearLayout.LayoutParams)button.getLayoutParams()).topMargin=TerminalUi.dp(activity,12);
        Rows.line(card,12,TerminalUi.MUTED,11).setText(R.string.friends_hint);render();
    }
    void render(){
        if(title==null||closed)return;
        // The words of a state: its name with a sign, and one line about it.
        String name=candidate==null?"":found(),told=activity.getString(R.string.about_updates),words=activity.getString(message);int ink=TerminalUi.AMBER;Sign.Shape sign=Sign.Shape.DIAMOND;
        if(message==R.string.update_checking){told=activity.getString(R.string.about_checking);words="";}
        else if(message==R.string.update_current){told=activity.getString(R.string.about_current);ink=TerminalUi.MINT;sign=Sign.Shape.LAMP;words=Moments.checked(activity,checked);}
        else if(message==R.string.update_available&&candidate!=null){told=activity.getString(R.string.about_new,name);words=activity.getString(R.string.about_new_note,megabytes(100));}
        else if(message==R.string.update_downloading&&candidate!=null){told=activity.getString(R.string.about_loading,name);words=activity.getString(R.string.about_loading_note,megabytes(percent),megabytes(100));}
        else if(message==R.string.update_verifying&&candidate!=null){told=activity.getString(R.string.about_verifying,name);words="";}
        else if(ready!=null&&message!=R.string.update_install_failed){told=activity.getString(R.string.about_ready,name);if(message==R.string.update_ready)words=activity.getString(ConnectionService.status.equals("off")?R.string.about_ready_note:R.string.about_ready_vpn_note);}
        else if(message==R.string.update_check_failed||message==R.string.update_download_failed||message==R.string.update_install_failed){told=activity.getString(R.string.about_failed);ink=TerminalUi.CORAL;sign=Sign.Shape.CROSS;}
        else{sign=null;ink=TerminalUi.TEXT;}
        if(!told.contentEquals(title.getText())||title.getCurrentTextColor()!=ink){title.setText(told);if(sign==null){title.setTextColor(ink);title.setCompoundDrawables(null,null,null,null);}else Sign.before(title,sign,ink);}
        Rows.set(note,words);note.setVisibility(words.isEmpty()?android.view.View.GONE:android.view.View.VISIBLE);
        // Looking for a version is a quiet thing; a new version is the main thing on the page.
        boolean quiet=candidate==null&&ready==null;if(plain==null||plain!=quiet){plain=quiet;TerminalUi.outline(action,quiet?TerminalUi.TEXT:TerminalUi.MINT,quiet?android.graphics.Color.TRANSPARENT:TerminalUi.FILL);Rows.edge(frame,!quiet);}
        action.setText(ready!=null?R.string.update_install:candidate!=null?R.string.update_download:R.string.update_check);action.setVisibility(busy?android.view.View.GONE:android.view.View.VISIBLE);cancel.setVisibility(busy?android.view.View.VISIBLE:android.view.View.GONE);
        progress.setVisibility(busy&&message==R.string.update_downloading?android.view.View.VISIBLE:android.view.View.GONE);progress.setProgress(percent*10);progress.setContentDescription(percent+"%");
    }
    private int megabytes(int part){return (int)Math.ceil(candidate.size/1e6*part/100);}
    private void post(Runnable action){main.post(()->{if(!closed)action.run();});}
    private void act(){if(busy)return;if(ready!=null){install();return;}if(candidate==null)check();else download();}
    private long installedCode()throws Exception{PackageInfo p=activity.getPackageManager().getPackageInfo(activity.getPackageName(),0);return code(p);}
    private static long code(PackageInfo p){return Build.VERSION.SDK_INT>=28?p.getLongVersionCode():p.versionCode;}
    private void check(){candidate=null;busy=true;cancelled=false;message=R.string.update_checking;render();worker.execute(()->{
        try{android.content.SharedPreferences prefs=activity.getSharedPreferences("app-updates",Context.MODE_PRIVATE);
            AndroidUpdateManifest manifest=AndroidUpdateManifest.verify(AppUpdate.fetchManifest(),System.currentTimeMillis()/1000,prefs.getLong("sequence",0),prefs.getString("digest",""));
            if(!prefs.edit().putLong("sequence",manifest.sequence).putString("digest",manifest.digest).commit())throw new IOException("Update state");
            AppUpdate found=manifest.update;long current=installedCode();boolean supported=Arrays.asList(Build.SUPPORTED_ABIS).contains("arm64-v8a")&&activity.getPackageName().equals("com.familyconnect.app.friends");post(()->{busy=false;checked=System.currentTimeMillis();if(cancelled){message=R.string.update_cancelled;}else if(!supported){message=R.string.update_unsupported;}else if(found.code<=current){message=R.string.update_current;}else if(!found.supportsSdk(Build.VERSION.SDK_INT)){message=R.string.update_android_unsupported;}else{candidate=found;message=R.string.update_available;if(foreground)notice(manifest.required(current,System.currentTimeMillis()/1000));}foreground=false;render();});}
        catch(Exception e){post(()->{busy=false;message=cancelled?R.string.update_cancelled:R.string.update_check_failed;render();});}
    });}
    private void download(){if(!candidate.supportsSdk(Build.VERSION.SDK_INT)){candidate=null;message=R.string.update_android_unsupported;render();return;}busy=true;cancelled=false;percent=0;message=R.string.update_downloading;render();AppUpdate update=candidate;worker.execute(()->{
        File part=null;HttpsURLConnection connection=null;
        try{
            part=File.createTempFile("update-",".part",activity.getCacheDir());connection=AppUpdate.open(update.url);
            long length=connection.getContentLengthLong();if(length!=-1&&length!=update.size)throw new IOException();
            try(InputStream in=connection.getInputStream();FileOutputStream out=new FileOutputStream(part)){
                update.receive(in,out,p->{if(cancelled||closed)throw new InterruptedIOException();post(()->{percent=p;render();});});out.getFD().sync();
            }
            if(cancelled||closed)throw new InterruptedIOException();post(()->{message=R.string.update_verifying;render();});verifyApk(activity,part,update,installedCode());
            File target=new File(activity.getCacheDir(),"update-"+update.sha256+".apk");if(!part.renameTo(target))throw new IOException();part=null;
            post(()->{busy=false;ready=target;message=R.string.update_ready;render();});
        }catch(Exception e){post(()->{busy=false;message=cancelled?R.string.update_cancelled:R.string.update_download_failed;render();});}
        finally{if(connection!=null)connection.disconnect();if(part!=null)part.delete();}
    });}
    static void verifyApk(Context context,File file,AppUpdate update,long installed)throws Exception{
        if(!update.supportsSdk(Build.VERSION.SDK_INT))throw new SecurityException("Android SDK requirement");
        PackageManager pm=context.getPackageManager();int flags=Build.VERSION.SDK_INT>=28?PackageManager.GET_SIGNING_CERTIFICATES:PackageManager.GET_SIGNATURES;
        PackageInfo apk=pm.getPackageArchiveInfo(file.getAbsolutePath(),flags),own=pm.getPackageInfo(context.getPackageName(),flags);
        if(apk==null||!context.getPackageName().equals(apk.packageName)||code(apk)!=update.code||code(apk)<=installed||!update.version.equals(apk.versionName))throw new SecurityException("APK identity");
        android.content.pm.Signature[] a=signatures(apk),b=signatures(own);
        if(a==null||b==null||a.length!=1||b.length!=1||!a[0].equals(b[0]))throw new SecurityException("APK signer");
        if(!AndroidUpdateManifest.SIGNER.equals(AppUpdate.hex(java.security.MessageDigest.getInstance("SHA-256").digest(a[0].toByteArray()))))throw new SecurityException("Expected APK signer");
    }
    private static android.content.pm.Signature[] signatures(PackageInfo p){return Build.VERSION.SDK_INT>=28?(p.signingInfo==null?null:p.signingInfo.getApkContentsSigners()):p.signatures;}
    private void install(){
        if(!ConnectionService.status.equals("off")){message=R.string.update_disconnect;render();return;}
        if(!ready.isFile()){ready=null;message=R.string.update_download_failed;render();return;}
        try{
            if(!activity.getPackageManager().canRequestPackageInstalls()){
                message=R.string.update_allow;render();activity.startActivity(new Intent(Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES,Uri.parse("package:"+activity.getPackageName())));return;
            }
            Uri uri=new Uri.Builder().scheme("content").authority(activity.getPackageName()+".updates").appendPath(ready.getName()).build();
            Intent intent=new Intent(Intent.ACTION_INSTALL_PACKAGE).setDataAndType(uri,"application/vnd.android.package-archive").addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);intent.setClipData(ClipData.newRawUri("APK",uri));activity.startActivity(intent);message=R.string.update_ready;render();
        }catch(Exception e){message=R.string.update_install_failed;render();}
    }
    void onForeground(Runnable settings){
        openSettings=settings;if(closed||busy||ready!=null)return;
        android.content.SharedPreferences prefs=activity.getSharedPreferences("app-updates",Context.MODE_PRIVATE);long now=System.currentTimeMillis();
        if(now-prefs.getLong("checked_at",0)<6*3600000L)return;
        prefs.edit().putLong("checked_at",now).apply();foreground=true;check();
    }
    private void notice(boolean required){
        android.content.SharedPreferences prefs=activity.getSharedPreferences("app-updates",Context.MODE_PRIVATE);long now=System.currentTimeMillis();
        if(now-prefs.getLong("notified_at",0)<24*3600000L||activity.isFinishing()||activity.isDestroyed())return;
        prefs.edit().putLong("notified_at",now).apply();
        notice=new Sheet(activity,activity.getString(R.string.update_notice_title),"");notice.say(activity.getString(required?R.string.update_required_notice:R.string.update_optional_notice));
        notice.button(R.string.about_open,true,()->{if(openSettings!=null)openSettings.run();});notice.button(R.string.update_later,false,()->{});notice.show();
    }
    void close(){closed=true;cancelled=true;worker.shutdownNow();main.removeCallbacksAndMessages(null);if(notice!=null)notice.dismiss();}
}
