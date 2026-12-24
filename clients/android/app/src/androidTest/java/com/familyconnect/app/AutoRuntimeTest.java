package com.familyconnect.app;
import android.app.Activity;
import android.content.*;
import android.net.*;
import androidx.test.platform.app.InstrumentationRegistry;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import org.junit.Test;
import org.junit.runner.RunWith;
import java.net.Socket;
import java.nio.charset.StandardCharsets;
import static org.junit.Assert.*;
@RunWith(AndroidJUnit4.class)
public class AutoRuntimeTest {
 final AwgRuntimeTest helper=new AwgRuntimeTest();final Context context=helper.context;
 private static boolean reached;
 /** An emulator sometimes starts with a network that leads nowhere. Until the first answer only that can be the reason. */
 void control(String mode)throws Exception{
  long until=android.os.SystemClock.elapsedRealtime()+(reached?0:60000);
  for(boolean switched=false;;switched=true)try{request(mode);reached=true;return;}
  catch(java.io.IOException unavailable){
   if(android.os.SystemClock.elapsedRealtime()>=until)throw unavailable;
   if(!switched)for(String radio:new String[]{"svc wifi disable","svc data disable","svc data enable","svc wifi enable"})helper.shell(radio);
   Thread.sleep(2000);
  }
 }
 private void request(String mode)throws Exception{
  ConnectivityManager manager=context.getSystemService(ConnectivityManager.class);
  java.io.IOException unavailable=new java.io.IOException("No reachable emulator control network");
  for(Network network:manager.getAllNetworks()){
   NetworkCapabilities c=manager.getNetworkCapabilities(network);if(c==null||c.hasTransport(NetworkCapabilities.TRANSPORT_VPN)||!c.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET))continue;
   try(Socket s=network.getSocketFactory().createSocket()){
    s.connect(new java.net.InetSocketAddress("10.0.2.2",51902),3000);s.setSoTimeout(3000);
    s.getOutputStream().write(("GET /"+mode+" HTTP/1.0\r\nHost: fixture\r\n\r\n").getBytes(StandardCharsets.US_ASCII));
    byte[] b=new byte[512];int n=s.getInputStream().read(b);assertTrue(n>0&&new String(b,0,n,StandardCharsets.US_ASCII).contains(" 200 "));return;
   }catch(java.io.IOException failure){unavailable.addSuppressed(failure);}
  }throw unavailable;
 }
 void start(){context.startForegroundService(new Intent(context,ConnectionService.class).setAction("connect").putExtra("transport","auto"));}
 void on(String type)throws Exception{
  long until=System.currentTimeMillis()+90000;while(System.currentTimeMillis()<until){if(ConnectionService.status.equals("on")&&ConnectionService.activeTransport.equals(type))return;Thread.sleep(100);}fail("Auto did not reach "+type+": "+ConnectionService.status+"/"+ConnectionService.activeTransport);
 }
 void off()throws Exception{
  long until=System.currentTimeMillis()+90000;while(!ConnectionService.status.equals("off")&&System.currentTimeMillis()<until)Thread.sleep(100);
  assertEquals("off",ConnectionService.status);helper.clean();assertEquals(0,NativeTcp.connections(0));Thread.sleep(500);
 }
 void stop()throws Exception{context.startService(new Intent(context,ConnectionService.class).setAction("disconnect"));off();}
 void failed()throws Exception{
  long until=System.currentTimeMillis()+150000;while(!ConnectionService.status.equals("failed")&&System.currentTimeMillis()<until)Thread.sleep(100);
  assertEquals("failed",ConnectionService.status);assertTrue(ConnectionService.failed);
 }
 @Test public void automaticFallbackHealthLossExhaustionCancelAndRevoke()throws Throwable{
  assertTrue(android.os.Build.FINGERPRINT.contains("generic")||android.os.Build.MODEL.contains("sdk"));helper.clean();
  helper.shell("appops set "+context.getPackageName()+" ACTIVATE_VPN allow");helper.shell("pm grant "+context.getPackageName()+" android.permission.POST_NOTIFICATIONS");
  Activity activity=InstrumentationRegistry.getInstrumentation().startActivitySync(new Intent(context,MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
  android.content.SharedPreferences connectivity=context.getSharedPreferences("connectivity",Context.MODE_PRIVATE);
  String previousHint=connectivity.getString("normal_hint",null);connectivity.edit().remove("normal_hint").commit();
  ProfileStore wg=new ProfileStore(context,Transport.WG),awg=new ProfileStore(context,Transport.AWG),tcp=new ProfileStore(context,Transport.TCP);
  Throwable primary=null;
  try{
   wg.save(ProfileValidator.validate(AwgRuntimeTest.profile(Transport.WG)));awg.save(ProfileValidator.validate(AwgRuntimeTest.profile(Transport.AWG),Transport.AWG));tcp.save(TcpProfile.validate(TcpRuntimeTest.profile()));
   control("wg-down");start();on("awg");helper.traffic(Transport.AWG);
   control("udp-down");on("tcp");new TcpRuntimeTest().traffic();stop();
   control("up");start();on("tcp");new TcpRuntimeTest().traffic();stop();
   context.getSharedPreferences("connectivity",Context.MODE_PRIVATE).edit().remove("normal_hint").commit();
   start();on("wg");helper.traffic(Transport.WG);stop();
   control("all-down");start();failed();assertNotNull(new VpnHealth(context).find("10.79.0.2"));stop();
   start();Thread.sleep(1500);long cancelledAt=System.currentTimeMillis();
   java.util.concurrent.atomic.AtomicBoolean cancelled=new java.util.concurrent.atomic.AtomicBoolean();
   java.util.concurrent.atomic.AtomicReference<String> blocked=new java.util.concurrent.atomic.AtomicReference<>("");
   Thread diagnostic=new Thread(()->{try{Thread.sleep(2000);if(!cancelled.get()){
    StringBuilder frames=new StringBuilder();
    for(var entry:Thread.getAllStackTraces().entrySet())if(entry.getKey().getName().equals("main")||entry.getKey().getName().equals("fc-vpn-worker")){
     frames.append(entry.getKey().getName()).append(':');for(StackTraceElement frame:entry.getValue())frames.append('\n').append(frame);
    }blocked.set(frames.toString());
   }}catch(InterruptedException ignored){}});diagnostic.setDaemon(true);diagnostic.start();
   try{stop();}finally{cancelled.set(true);diagnostic.interrupt();}
   long cancelElapsed=System.currentTimeMillis()-cancelledAt;
   assertTrue("Cancel exceeded socket timeout budget: "+cancelElapsed+"ms\n"+blocked.get(),cancelElapsed<5000);Thread.sleep(3000);assertEquals("off",ConnectionService.status);helper.clean();
   control("up");wg.clear();start();on("awg");try{wg.save(ProfileValidator.validate(AwgRuntimeTest.profile(Transport.WG)));fail("Active VPN must reject profile edits");}catch(java.io.IOException expected){}helper.shell("appops set "+context.getPackageName()+" ACTIVATE_VPN deny");helper.revokeThroughSystemDialog();failed();stop();assertNotNull(VpnService.prepare(context));wg.save(ProfileValidator.validate(AwgRuntimeTest.profile(Transport.WG)));
   assertTrue(wg.exists());assertTrue(awg.exists());assertTrue(tcp.exists());
   android.util.Log.i("FamilyConnect","AUTO PASS: blocked WG to AWG, live AWG loss to TCP, WG priority, missing WG, exhaustion, in-flight cancel, system revoke; 12 UDP, 6 REALITY HTTP, 1 OS DNS; 5 cleanup scenarios");
  }catch(Throwable failure){primary=failure;throw failure;}
  finally{
   TcpTrafficDiagnostics.cleanup(primary,()->control("up"),()->{stop();wg.clear();awg.clear();tcp.clear();},()->{connectivity.edit().putString("normal_hint",previousHint).commit();},()->InstrumentationRegistry.getInstrumentation().runOnMainSync(activity::finish));
  }
 }
}
