package com.familyconnect.app;

import android.content.Context;
import android.os.Bundle;
import android.os.ParcelFileDescriptor;
import android.os.SystemClock;
import android.util.Log;
import androidx.test.platform.app.InstrumentationRegistry;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.NetworkInterface;
import java.net.Socket;
import org.junit.Test;

/** Temporary, never merged: how often Android loses the VPN when its interfaces follow each other at once. */
public class ReplacementStressTest {
    private final AwgRuntimeTest helper=new AwgRuntimeTest();
    private final Context context=helper.context;
    /** The state before the change: an interface was closed as soon as it had been replaced. */
    private static void release(AutomaticVpnOwner owner)throws Exception{
        java.lang.reflect.Field field=AutomaticVpnOwner.class.getDeclaredField("replaced");field.setAccessible(true);
        ParcelFileDescriptor old=(ParcelFileDescriptor)field.get(owner);if(old!=null){old.close();field.set(owner,null);}
    }
    private static String own(){
        try(DatagramSocket socket=new DatagramSocket()){socket.connect(new InetSocketAddress("1.1.1.1",53));return socket.getLocalAddress().getHostAddress();}
        catch(java.net.SocketException changing){return "none";}
    }
    private static boolean outside(int port){
        for(int attempt=0;attempt<2;attempt++)try(Socket socket=new Socket()){socket.connect(new InetSocketAddress("10.0.2.2",port),2000);return true;}
            catch(java.io.IOException none){SystemClock.sleep(200);}
        return false;
    }
    @Test public void stress()throws Exception{
        Bundle arguments=InstrumentationRegistry.getArguments();boolean reused="reused".equals(arguments.getString("variant"));
        int rounds=Integer.parseInt(arguments.getString("rounds")),port=Integer.parseInt(arguments.getString("port"));
        try(ParcelFileDescriptor allowed=InstrumentationRegistry.getInstrumentation().getUiAutomation().executeShellCommand("appops set "+context.getPackageName()+" ACTIVATE_VPN allow")){SystemClock.sleep(500);}
        for(String step:arguments.getString("gaps").split("_")){
            long gap=Long.parseLong(step);int lost=0,cut=0,errors=0;long slowest=0;java.util.Map<String,Integer> names=new java.util.TreeMap<>();
            for(int round=0;round<rounds;round++){
                AutomaticVpnOwner owner=new AutomaticVpnOwner(context);String note="";
                try{
                    owner.open(()->{});if(reused)release(owner);
                    owner.hold();if(reused)release(owner);
                    if(gap>0)SystemClock.sleep(gap);
                    owner.replace(owner.service().new Builder().setSession("Family Connect").setMtu(1280).addAddress("10.79.0.3",32).addAddress("fd79:fc::3",128)
                        .addRoute("0.0.0.0",0).addRoute("::",0).addDnsServer("10.79.0.1").setBlocking(false));if(reused)release(owner);
                    long began=SystemClock.elapsedRealtime();String address;
                    NetworkInterface last=NetworkInterface.getByInetAddress(InetAddress.getByName("10.79.0.3"));names.merge(last==null?"none":last.getName(),1,Integer::sum);
                    while(!(address=own()).equals("10.79.0.3")&&SystemClock.elapsedRealtime()-began<3000)SystemClock.sleep(5);
                    if(address.equals("10.79.0.3"))slowest=Math.max(slowest,SystemClock.elapsedRealtime()-began);else{lost++;note+=" lost("+address+")";}
                }catch(Exception failure){errors++;note+=" error("+failure+")";}
                finally{try{owner.close();}catch(Exception failure){errors++;note+=" close("+failure+")";}}
                try{helper.clean();}catch(AssertionError remains){errors++;note+=" clean("+remains.getMessage()+")";}
                if(!outside(port)){cut++;note+=" no network after the VPN";}
                if(!note.isEmpty())Log.i("FcStress",(reused?"reused":"kept")+" gap="+gap+" round="+round+note);
            }
            Log.i("FcStress","TOTAL "+(reused?"reused":"kept")+" gap_ms="+gap+" rounds="+rounds+" traffic_past_the_vpn="+lost+" no_network_after="+cut+" errors="+errors+" slowest_ms="+slowest+" last_interface="+names);
        }
    }
}
