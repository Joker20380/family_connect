package com.familyconnect.app;

import android.content.Context;
import android.os.ParcelFileDescriptor;
import android.os.SystemClock;
import androidx.test.platform.app.InstrumentationRegistry;
import org.junit.Test;
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.util.Random;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;

/** Temporary measurement, never merged: what the phone's own DNS does while the VPN starts. */
public class AwgSoakTest {
    private final AwgRuntimeTest helper=new AwgRuntimeTest();
    private final Context context=helper.context;
    private final Random random=new Random();
    private final ExecutorService pool=Executors.newCachedThreadPool(work->{Thread thread=new Thread(work,"soak");thread.setDaemon(true);return thread;});
    private int longSilences;

    private static void note(String text){android.util.Log.i("FCSOAK",text);}
    private static String shell(String command)throws Exception{
        try(ParcelFileDescriptor descriptor=InstrumentationRegistry.getInstrumentation().getUiAutomation().executeShellCommand(command);
            InputStream stream=new ParcelFileDescriptor.AutoCloseInputStream(descriptor)){
            ByteArrayOutputStream bytes=new ByteArrayOutputStream();byte[] buffer=new byte[4096];int count;
            while((count=stream.read(buffer))!=-1)if(bytes.size()<400000)bytes.write(buffer,0,count);
            return bytes.toString("UTF-8");
        }
    }
    private String name(){return "q"+Integer.toHexString(random.nextInt())+Integer.toHexString(random.nextInt())+".example.com";}
    /** The way every application asks: through the resolver of Android. */
    private String resolver(long millis){
        long started=SystemClock.elapsedRealtime();String name=name();
        try{
            InetAddress[] found=pool.submit(()->InetAddress.getAllByName(name)).get(millis,TimeUnit.MILLISECONDS);
            return (found[0].getHostAddress().startsWith("198.19.")||found[0].getHostAddress().startsWith("fd79")?"vpn":"DIRECT")+" "+(SystemClock.elapsedRealtime()-started);
        }catch(TimeoutException silent){return "silent "+millis;}
        catch(ExecutionException refused){return "refused "+(SystemClock.elapsedRealtime()-started);}
        catch(InterruptedException stopped){return "stopped";}
    }
    /** The same question in a packet of this application, past the resolver: does the tunnel carry DNS? */
    private String packet(long millis){
        long started=SystemClock.elapsedRealtime();
        while(SystemClock.elapsedRealtime()-started<millis){
            try(DatagramSocket socket=new DatagramSocket()){
                byte[] query=VpnHealth.query(123,"diagnostic");socket.connect(InetAddress.getByAddress(new byte[]{1,1,1,1}),53);socket.setSoTimeout(500);
                socket.send(new DatagramPacket(query,query.length));socket.receive(new DatagramPacket(new byte[1232],1232));
                return "answered "+(SystemClock.elapsedRealtime()-started);
            }catch(Exception silence){SystemClock.sleep(50);}
        }
        return "silent "+millis;
    }
    private void session(String mode,boolean load,int number)throws Exception{
        AppVpnAndroid everything=new AppVpnAndroid(context,AppVpnPolicy.all());
        Transport transport=mode.equals("tcp")?Transport.TCP:Transport.AWG;
        String profile=transport==Transport.TCP?TcpRuntimeTest.profile():ProfileValidator.validate(AwgRuntimeTest.profile(transport),transport);
        AtomicBoolean asking=new AtomicBoolean(load);AtomicInteger asked=new AtomicInteger(),answered=new AtomicInteger();
        // Applications of a real phone look names up all the time, also while the VPN starts.
        for(int i=0;load&&i<4;i++)pool.submit(()->{
            while(asking.get()){asked.incrementAndGet();try{InetAddress.getAllByName(name());}catch(Exception unknown){}answered.incrementAndGet();SystemClock.sleep(3);}
        });
        SystemClock.sleep(200);
        AutomaticVpnOwner owner=mode.equals("auto")?new AutomaticVpnOwner(context,everything):null;
        TunnelEngine engine=owner==null?TunnelEngine.create(context,transport,up->{},everything):new AutomaticNormalEngine(context,owner,transport);
        note("START mode="+mode+" load="+load+" number="+number);
        try{
            long before=SystemClock.elapsedRealtime();
            if(owner!=null)owner.open(()->{});
            engine.up(profile);long up=SystemClock.elapsedRealtime();
            while(!engine.handshakeConfirmed()&&SystemClock.elapsedRealtime()-up<12000)SystemClock.sleep(5);
            long handshake=engine.handshakeConfirmed()?SystemClock.elapsedRealtime()-up:-1;
            SystemClock.sleep(Math.max(0,1200-(SystemClock.elapsedRealtime()-up)));asking.set(false);
            String tunnel=packet(8000),system=resolver(5000);
            long silent=0;
            if(tunnel.startsWith("answered")&&system.startsWith("silent")){
                note("SILENT mode="+mode+" number="+number+" packet="+tunnel+" resolver="+system);
                if(longSilences++<2){
                    for(String line:shell("dumpsys dnsresolver").split("\n"))note("DUMP "+line);
                    String again="silent";
                    while(again.startsWith("silent")&&SystemClock.elapsedRealtime()-up<150000)again=resolver(5000);
                    note("SILENT_END "+again+" packet="+packet(3000));
                }
                silent=SystemClock.elapsedRealtime()-up;
            }
            note("RESULT mode="+mode+" load="+load+" number="+number+" up_ms="+(up-before)+" handshake_ms="+handshake+" packet="+tunnel.replace(' ',':')
                +" resolver="+system.replace(' ',':')+" silent_ms="+silent+" asked="+asked+" pending="+(asked.get()-answered.get()));
        }catch(Exception failed){note("RESULT mode="+mode+" load="+load+" number="+number+" error="+failed.getClass().getSimpleName()+":"+failed.getMessage());}
        finally{asking.set(false);engine.down();if(owner!=null)owner.close();helper.clean();}
    }
    @Test public void sessions()throws Exception{
        helper.clean();shell("appops set "+context.getPackageName()+" ACTIVATE_VPN allow");
        if(android.os.Build.VERSION.SDK_INT>=33)shell("pm grant "+context.getPackageName()+" android.permission.POST_NOTIFICATIONS");
        int rounds=Integer.parseInt(InstrumentationRegistry.getArguments().getString("fc_rounds","3"));
        for(int number=1;number<=rounds;number++){
            for(String mode:new String[]{"awg","tcp","auto"})session(mode,true,number);
            session("awg",false,number);
        }
    }
}
