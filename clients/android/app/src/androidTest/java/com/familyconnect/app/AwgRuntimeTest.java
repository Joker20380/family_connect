package com.familyconnect.app;
import android.app.Activity;
import android.content.*;
import android.net.*;
import android.os.ParcelFileDescriptor;
import androidx.test.platform.app.InstrumentationRegistry;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import org.junit.Test;
import org.junit.runner.RunWith;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.util.*;
import static org.junit.Assert.*;
@RunWith(AndroidJUnit4.class)
public class AwgRuntimeTest {
    final Context context=InstrumentationRegistry.getInstrumentation().getTargetContext();
    static String profile(Transport type){
        String address=type==Transport.WG?"10.77.0.4/32, fd77:92::4/128":"10.78.0.4/32, fd78:92::4/128";
        String awg=type==Transport.WG?"":"Jc = 3\nJmin = 40\nJmax = 80\nS1 = 16\nS2 = 16\nS3 = 16\nS4 = 16\nH1 = 1\nH2 = 2\nH3 = 3\nH4 = 4\nHeaderProtectionKey = AwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwMDAwM=\nContentPaddingAddition = 0-32\nRandomTrailers = true\nDisableCookies = false\nI1 = <b 0x11223344><r 16>\n";
        return "[Interface]\nPrivateKey = AQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQEBAQE=\nAddress = "+address+"\nDNS = 1.1.1.1\nMTU = 1280\n"+awg+"[Peer]\nPublicKey = zo060cy2M+x7cMF4FKXHbs0CloUFDTRHRboFhw5YfVk=\nEndpoint = 10.0.2.2:"+(type==Transport.WG?51820:51821)+"\nAllowedIPs = 0.0.0.0/0, ::/0\nPersistentKeepalive = 25\n";
    }
    void shell(String command)throws Exception{try(ParcelFileDescriptor fd=InstrumentationRegistry.getInstrumentation().getUiAutomation().executeShellCommand(command);InputStream in=new ParcelFileDescriptor.AutoCloseInputStream(fd)){while(in.read()!=-1){}}}
    void waitState(String state)throws Exception{
        long until=System.currentTimeMillis()+30000;
        while(System.currentTimeMillis()<until){if(ConnectionService.status.equals(state))return;if(ConnectionService.failed&&!ConnectionService.status.equals("off"))fail("Service failed: "+ConnectionService.status);Thread.sleep(100);}
        fail("State timeout: "+ConnectionService.status);
    }
    boolean vpn(){ConnectivityManager cm=context.getSystemService(ConnectivityManager.class);for(Network n:cm.getAllNetworks()){NetworkCapabilities c=cm.getNetworkCapabilities(n);if(c!=null&&c.hasTransport(NetworkCapabilities.TRANSPORT_VPN))return true;}return false;}
    /**
     * Android tells about a new VPN and about its end some time later, so one that was open for a moment can still appear
     * here. It also checks the ordinary network again then, and the emulator may connect that anew: the next test needs it.
     */
    void clean()throws Exception{
        ConnectivityManager manager=context.getSystemService(ConnectivityManager.class);
        long until=System.currentTimeMillis()+15000;boolean vpn=true,network=false;
        for(int quiet=0;quiet<3&&System.currentTimeMillis()<until;){
            vpn=vpn();network=!UnderlayAndroid.ordered(manager).isEmpty();quiet=vpn||!network?0:quiet+1;
            if(quiet<3)Thread.sleep(100);
        }
        assertFalse("VPN remains",vpn);assertTrue("No ordinary network",network);
    }
    Network readyNetwork(String source)throws Exception{
        ConnectivityManager manager=context.getSystemService(ConnectivityManager.class);
        java.util.concurrent.CountDownLatch ready=new java.util.concurrent.CountDownLatch(1);
        java.util.concurrent.atomic.AtomicReference<Network> selected=new java.util.concurrent.atomic.AtomicReference<>();
        ConnectivityManager.NetworkCallback callback=new ConnectivityManager.NetworkCallback(){
            @Override public void onLinkPropertiesChanged(Network network,LinkProperties properties){
                boolean address=properties.getLinkAddresses().stream().anyMatch(link->link.getAddress().getHostAddress().equals(source));
                boolean ipv4=properties.getRoutes().stream().anyMatch(route->route.isDefaultRoute()&&route.getDestination().getAddress() instanceof Inet4Address);
                boolean ipv6=properties.getRoutes().stream().anyMatch(route->route.isDefaultRoute()&&route.getDestination().getAddress() instanceof Inet6Address);
                if(address&&ipv4&&ipv6){selected.set(network);ready.countDown();}
            }
        };
        manager.registerNetworkCallback(new NetworkRequest.Builder().removeCapability(NetworkCapabilities.NET_CAPABILITY_NOT_VPN).addTransportType(NetworkCapabilities.TRANSPORT_VPN).build(),callback);
        try{assertTrue("VPN routes not published for "+source,ready.await(15,java.util.concurrent.TimeUnit.SECONDS));return selected.get();}
        finally{manager.unregisterNetworkCallback(callback);}
    }
    void traffic(Transport type)throws Exception{
        android.util.Log.i("FamilyConnect","Traffic "+type);
        String[] sources=type==Transport.WG?new String[]{"10.77.0.4","fd77:92::4"}:new String[]{"10.78.0.4","fd78:92::4"};
        String[] targets={"198.19.0.1","fd78:fccc::1"};
        Network network=readyNetwork(sources[0]);
        for(int family=0;family<2;family++)try(DatagramSocket socket=new DatagramSocket(null)){
            network.bindSocket(socket);socket.bind(new InetSocketAddress(InetAddress.getByName(sources[family]),0));
            socket.setSoTimeout(2500);
            for(int i=0;i<3;i++){
                byte[] nonce=UUID.randomUUID().toString().getBytes(StandardCharsets.US_ASCII);boolean received=false;
                for(int attempt=0;attempt<4&&!received;attempt++){
                    socket.send(new DatagramPacket(nonce,nonce.length,InetAddress.getByName(targets[family]),18765));
                    DatagramPacket reply=new DatagramPacket(new byte[128],128);
                    try{socket.receive(reply);received=Arrays.equals(nonce,Arrays.copyOf(reply.getData(),reply.getLength()));}catch(SocketTimeoutException ignored){}
                }
                assertTrue("Encrypted UDP echo failed: "+type+" family="+family,received);
            }
        }
    }
    void revokeThroughSystemDialog()throws Exception{
        assertTrue(android.os.Build.FINGERPRINT.contains("generic")||android.os.Build.MODEL.contains("sdk"));
        android.os.PowerManager power=context.getSystemService(android.os.PowerManager.class);
        android.app.KeyguardManager keyguard=context.getSystemService(android.app.KeyguardManager.class);
        shell("input keyevent 224");
        shell("wm dismiss-keyguard");
        long awakeUntil=android.os.SystemClock.elapsedRealtime()+15000;
        while((!power.isInteractive()||keyguard.isKeyguardLocked())&&android.os.SystemClock.elapsedRealtime()<awakeUntil)Thread.sleep(100);
        assertTrue("System VPN consent requires an interactive display",power.isInteractive());
        assertFalse("System VPN consent blocked by keyguard",keyguard.isKeyguardLocked());
        android.app.UiAutomation automation=InstrumentationRegistry.getInstrumentation().getUiAutomation();
        android.accessibilityservice.AccessibilityServiceInfo info=automation.getServiceInfo();
        info.flags|=android.accessibilityservice.AccessibilityServiceInfo.FLAG_REPORT_VIEW_IDS|android.accessibilityservice.AccessibilityServiceInfo.FLAG_RETRIEVE_INTERACTIVE_WINDOWS|android.accessibilityservice.AccessibilityServiceInfo.FLAG_INCLUDE_NOT_IMPORTANT_VIEWS;
        automation.setServiceInfo(info);
        String testPackage=InstrumentationRegistry.getInstrumentation().getContext().getPackageName();
        android.util.Log.i("FCConsent","begin interactive="+power.isInteractive()+" locked="+keyguard.isKeyguardLocked());
        // Each test must exercise a fresh system confirmation, even after another handover.
        shell("appops set "+testPackage+" ACTIVATE_VPN deny");
        consentCommand("appops get "+testPackage+" ACTIVATE_VPN");
        consentCommand("am start -W -n "+testPackage+"/"+RevokeVpnActivity.class.getName());
        long until=android.os.SystemClock.elapsedRealtime()+15000;boolean clicked=false;
        int observedRoots=0,systemRoots=0,observedButtons=0,enabledButtons=0;
        java.util.Set<String> packages=new java.util.TreeSet<>(),covering=new java.util.TreeSet<>();
        while(android.os.SystemClock.elapsedRealtime()<until&&!clicked){
            java.util.List<android.view.accessibility.AccessibilityNodeInfo> roots=new java.util.ArrayList<>();
            roots.add(automation.getRootInActiveWindow());
            for(android.view.accessibility.AccessibilityWindowInfo window:automation.getWindows()){
                android.view.accessibility.AccessibilityNodeInfo root=window.getRoot();roots.add(root);
                if(root!=null&&"android".contentEquals(root.getPackageName()))keepWaiting(root,String.valueOf(window.getTitle()),covering);
            }
            for(android.view.accessibility.AccessibilityNodeInfo root:roots)if(root!=null){
                observedRoots++;
                if(packages.size()<8&&root.getPackageName()!=null)packages.add(root.getPackageName().toString());
                if("com.android.vpndialogs".contentEquals(root.getPackageName()))systemRoots++;
                for(android.view.accessibility.AccessibilityNodeInfo node:root.findAccessibilityNodeInfosByViewId("android:id/button1")){
                    if(!"com.android.vpndialogs".contentEquals(node.getPackageName()))continue;
                    observedButtons++;
                    if(!node.isEnabled()||!node.isVisibleToUser())continue;
                    enabledButtons++;
                    android.graphics.Rect bounds=new android.graphics.Rect();node.getBoundsInScreen(bounds);
                    if(bounds.isEmpty())continue;
                    long pressed=android.os.SystemClock.uptimeMillis();
                    android.view.MotionEvent down=android.view.MotionEvent.obtain(pressed,pressed,android.view.MotionEvent.ACTION_DOWN,bounds.centerX(),bounds.centerY(),0);
                    android.view.MotionEvent up=android.view.MotionEvent.obtain(pressed,pressed+100,android.view.MotionEvent.ACTION_UP,bounds.centerX(),bounds.centerY(),0);
                    down.setSource(android.view.InputDevice.SOURCE_TOUCHSCREEN);up.setSource(android.view.InputDevice.SOURCE_TOUCHSCREEN);
                    try{clicked=automation.injectInputEvent(down,true)&&automation.injectInputEvent(up,true);}
                    finally{down.recycle();up.recycle();}
                    if(clicked)break;
                }
                if(clicked)break;
            }
            if(!clicked)Thread.sleep(100);
        }
        android.util.Log.i("FCConsent","observation clicked="+clicked+" roots="+observedRoots+" system_roots="+systemRoots+" buttons="+observedButtons+" enabled="+enabledButtons+" packages="+packages+" covering="+covering);
        if(!clicked)automation.performGlobalAction(android.accessibilityservice.AccessibilityService.GLOBAL_ACTION_BACK);
        assertTrue("System VPN confirmation not found: roots="+observedRoots+", system_roots="+systemRoots+", buttons="+observedButtons+", enabled="+enabledButtons+", interactive="+power.isInteractive()+", locked="+keyguard.isKeyguardLocked()+", covering="+covering,clicked);
    }
    /** On a busy emulator the launcher or System UI can stop responding. Android's window about it hides the confirmation until it is answered. */
    void keepWaiting(android.view.accessibility.AccessibilityNodeInfo root,String title,java.util.Set<String> covering){
        String name=title.substring(0,Math.min(title.length(),120));
        if(covering.size()<4)covering.add(name);
        for(android.view.accessibility.AccessibilityNodeInfo button:root.findAccessibilityNodeInfosByViewId("android:id/aerr_wait")){
            assertFalse("The tested application stopped responding",title.contains(context.getApplicationInfo().loadLabel(context.getPackageManager())));
            android.util.Log.i("FCConsent","not_responding window="+name+" answered="+button.performAction(android.view.accessibility.AccessibilityNodeInfo.ACTION_CLICK));
        }
    }
    void consentCommand(String command)throws Exception{
        try(ParcelFileDescriptor descriptor=InstrumentationRegistry.getInstrumentation().getUiAutomation().executeShellCommand(command);
            InputStream input=new ParcelFileDescriptor.AutoCloseInputStream(descriptor)){
            java.io.ByteArrayOutputStream captured=new java.io.ByteArrayOutputStream();
            byte[] buffer=new byte[1024];int count;
            while(captured.size()<16384&&(count=input.read(buffer,0,Math.min(buffer.length,16384-captured.size())))!=-1)captured.write(buffer,0,count);
            byte[] output=captured.toByteArray();
            String text=new String(output,java.nio.charset.StandardCharsets.UTF_8);
            for(String line:text.split("\\n")){
                String trimmed=line.trim();
                if(trimmed.startsWith("Status:")||trimmed.startsWith("Activity:")||trimmed.startsWith("Error:")||trimmed.startsWith("Warning:")||trimmed.startsWith("ACTIVATE_VPN:"))
                    android.util.Log.i("FCConsent","command="+(command.startsWith("appops")?"appops":"launch")+" "+trimmed.substring(0,Math.min(trimmed.length(),256)));
            }
            android.util.Log.i("FCConsent","command_bytes="+output.length);
        }
    }
    void quietNotification(){
        android.app.NotificationManager manager=context.getSystemService(android.app.NotificationManager.class);
        for(android.service.notification.StatusBarNotification posted:manager.getActiveNotifications())if(posted.getId()==1){
            int flags=posted.getNotification().flags;
            assertTrue("VPN notification may repeatedly alert",(flags&android.app.Notification.FLAG_ONLY_ALERT_ONCE)!=0);
            assertTrue("VPN notification lost ongoing status",(flags&android.app.Notification.FLAG_ONGOING_EVENT)!=0);
            return;
        }
        fail("VPN foreground notification missing");
    }
    @Test public void profilesDataSwitchCancelAndRevoke()throws Exception{
        assertTrue(android.os.Build.FINGERPRINT.contains("generic")||android.os.Build.MODEL.contains("sdk"));assertFalse(vpn());
        shell("appops set "+context.getPackageName()+" ACTIVATE_VPN allow");shell("pm grant "+context.getPackageName()+" android.permission.POST_NOTIFICATIONS");
        Activity activity=InstrumentationRegistry.getInstrumentation().startActivitySync(new Intent(context,MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
        ProfileStore wg=new ProfileStore(context,Transport.WG),awg=new ProfileStore(context,Transport.AWG);
        try{
            wg.save(ProfileValidator.validate(profile(Transport.WG),Transport.WG));awg.save(ProfileValidator.validate(profile(Transport.AWG),Transport.AWG));
            assertEquals(ProfileValidator.validate(profile(Transport.WG),Transport.WG),wg.load());assertTrue(awg.load().contains("Jc = 3"));
            awg.clear();assertTrue(wg.exists());assertFalse(awg.exists());awg.save(ProfileValidator.validate(profile(Transport.AWG),Transport.AWG));
            for(Transport type:new Transport[]{Transport.WG,Transport.AWG,Transport.WG,Transport.AWG}){
                android.util.Log.i("FamilyConnect","Connect "+type);
                context.startForegroundService(new Intent(context,ConnectionService.class).setAction("connect").putExtra("transport",type.id));
                waitState("on");assertEquals(type.id,ConnectionService.activeTransport);quietNotification();traffic(type);quietNotification();
                android.util.Log.i("FamilyConnect","Disconnect "+type);
                context.startService(new Intent(context,ConnectionService.class).setAction("disconnect"));waitState("off");clean();
            }
            context.startForegroundService(new Intent(context,ConnectionService.class).setAction("connect").putExtra("transport","awg"));
            context.startService(new Intent(context,ConnectionService.class).setAction("disconnect"));Thread.sleep(500);waitState("off");clean();
            context.startForegroundService(new Intent(context,ConnectionService.class).setAction("connect").putExtra("transport","awg"));waitState("on");
            android.util.Log.i("FamilyConnect","System VPN revoke");
            shell("appops set "+context.getPackageName()+" ACTIVATE_VPN deny");
            revokeThroughSystemDialog();waitState("off");clean();
            assertNotNull("VPN authorization remains",android.net.VpnService.prepare(context));
            android.util.Log.i("FamilyConnect","PASS: 24 encrypted UDP, 4 stops, pending cancel, system revoke");
            assertTrue(wg.exists());assertTrue(awg.exists());
        }finally{
            context.stopService(new Intent(context,ConnectionService.class));wg.clear();awg.clear();
            InstrumentationRegistry.getInstrumentation().runOnMainSync(activity::finish);
        }
    }
}
