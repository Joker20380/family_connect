package com.familyconnect.app;

import android.content.Context;
import android.os.ParcelFileDescriptor;
import android.os.SystemClock;
import androidx.test.platform.app.InstrumentationRegistry;
import org.junit.Test;
import java.io.InputStream;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Random;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;

/** Temporary measurement, never merged: what becomes of the names that applications ask for while Auto and MESH start. */
public class AutoDnsSoakTest {
    private final AwgRuntimeTest helper=new AwgRuntimeTest();
    private final Context context=helper.context;
    private final Random random=new Random();
    private final ExecutorService pool=Executors.newCachedThreadPool(work->{Thread thread=new Thread(work,"soak");thread.setDaemon(true);return thread;});
    private static final class Lookup{final String name;final long began=SystemClock.elapsedRealtime();volatile long ended;volatile String answer="";Lookup(String name){this.name=name;}
        long took(){return (ended==0?SystemClock.elapsedRealtime():ended)-began;}}

    private static void note(String text){android.util.Log.i("FCSOAK",text);}
    private static void shell(String command)throws Exception{
        try(ParcelFileDescriptor descriptor=InstrumentationRegistry.getInstrumentation().getUiAutomation().executeShellCommand(command);
            InputStream stream=new ParcelFileDescriptor.AutoCloseInputStream(descriptor)){while(stream.read()!=-1){}}
    }
    private String name(){return "q"+Integer.toHexString(random.nextInt())+Integer.toHexString(random.nextInt())+".example.com";}
    private String answer(String name,long millis){
        long started=SystemClock.elapsedRealtime();
        try{pool.submit(()->InetAddress.getAllByName(name)).get(millis,TimeUnit.MILLISECONDS);return "answered:"+(SystemClock.elapsedRealtime()-started);}
        catch(TimeoutException silent){return "silent:"+millis;}catch(ExecutionException refused){return "refused:"+(SystemClock.elapsedRealtime()-started);}catch(InterruptedException stopped){return "stopped";}
    }
    private static String part(String title,List<Lookup> lookups){
        int hung=0,failed=0,vpn=0;List<Long> took=new ArrayList<>();
        for(Lookup lookup:lookups){long time=lookup.took();took.add(time);if(time>2000)hung++;if(lookup.answer.isEmpty())failed++;if(lookup.answer.contains("198.19.1.1"))vpn++;}
        Collections.sort(took);
        return " "+title+"="+lookups.size()+" "+title+"_hung="+hung+" "+title+"_failed="+failed+" "+title+"_vpn="+vpn+" "+title+"_ms="+took.toString().replace(" ","");
    }
    private void start(String mode,int number)throws Exception{
        AppVpnAndroid everything=new AppVpnAndroid(context,AppVpnPolicy.all());
        String awg=ProfileValidator.validate(AwgRuntimeTest.profile(Transport.AWG),Transport.AWG),tcp=TcpRuntimeTest.profile();
        context.getSharedPreferences("connectivity",Context.MODE_PRIVATE).edit().remove("normal_hint").commit();
        new ProfileStore(context,Transport.TCP).clear();new ProfileStore(context,Transport.AWG).clear();
        if(mode.equals("auto-awg"))new ProfileStore(context,Transport.AWG).save(awg);
        if(mode.equals("auto-tcp")||mode.equals("auto-fallback"))new ProfileStore(context,Transport.TCP).save(tcp);
        // An AWG server that never answers: Auto goes on with TCP after twelve seconds.
        if(mode.equals("auto-fallback"))new ProfileStore(context,Transport.AWG).save(ProfileValidator.validate(awg.replaceFirst("(Endpoint = 10\\.0\\.2\\.2:)\\d+","$19"),Transport.AWG));
        List<Lookup> lookups=Collections.synchronizedList(new ArrayList<>());AtomicBoolean asking=new AtomicBoolean(true);AtomicLong routed=new AtomicLong();
        for(int i=0;i<8;i++)pool.submit(()->{
            while(asking.get()){
                Lookup lookup=new Lookup(name());lookups.add(lookup);
                try{lookup.answer=java.util.Arrays.toString(InetAddress.getAllByName(lookup.name));}catch(Exception unknown){}
                lookup.ended=SystemClock.elapsedRealtime();SystemClock.sleep(20);
            }
        });
        SystemClock.sleep(200);
        note("START mode="+mode+" number="+number);
        long before=SystemClock.elapsedRealtime();
        pool.submit(()->{ // The moment when Android begins to send this application into the VPN.
            while(routed.get()==0&&asking.get()){
                try(DatagramSocket socket=new DatagramSocket()){
                    socket.connect(new InetSocketAddress("1.1.1.1",53));String own=socket.getLocalAddress().getHostAddress();
                    if(own.startsWith("10.79.")||own.startsWith("10.78."))routed.set(SystemClock.elapsedRealtime());
                }catch(Exception changing){}
                SystemClock.sleep(1);
            }
        });
        AutomaticConnection automatic=null;AutomaticVpnOwner owner=null;TunnelEngine manual=null;final long[] carrier={0};boolean connected;
        try{
            if(mode.startsWith("auto-")){
                automatic=new AutomaticConnection(context,null,false,event->{},everything);automatic.up(mode.equals("auto-tcp")?"tcp":"awg");connected=automatic.connected();
            }else if(mode.equals("mesh")){ // The interface of MESH after three seconds of its start, with another carrier behind it.
                owner=new AutomaticVpnOwner(context,everything);
                try{java.lang.reflect.Method open=AutomaticVpnOwner.class.getDeclaredMethod("open",Runnable.class,boolean.class);open.setAccessible(true);open.invoke(owner,(Runnable)()->{},true);}
                catch(NoSuchMethodException older){ // As in the application: MESH closes the names at once, without a pause.
                    owner.open(()->{});
                    try{java.lang.reflect.Method hold=AutomaticVpnOwner.class.getDeclaredMethod("hold");hold.setAccessible(true);hold.invoke(owner);}catch(NoSuchMethodException before132){}
                }
                NativeTcp.load(context);SystemClock.sleep(3000);
                carrier[0]=NativeTcp.start(RestrictedTunnelEngine.establishOwnedTun(owner).getFd(),tcp,owner.service());
                VpnHealth.CarrierProbe probe=(query,budget)->NativeTcp.tcpDns(carrier[0],query,budget);VpnHealth health=new VpnHealth(context,probe);
                connected=false;for(int attempt=0;attempt<100&&!connected;attempt++){connected=health.check("10.79.0.2");if(!connected)SystemClock.sleep(20);}
                try{java.lang.reflect.Method waiting=AutomaticVpnOwner.class.getDeclaredMethod("answerWaiting",VpnHealth.CarrierProbe.class);waiting.setAccessible(true);waiting.invoke(owner,probe);}
                catch(NoSuchMethodException older){}
            }else{
                manual=TunnelEngine.create(context,Transport.AWG,up->{},everything);manual.up(awg);
                while(!manual.handshakeConfirmed()&&SystemClock.elapsedRealtime()-before<12000)SystemClock.sleep(5);connected=manual.handshakeConfirmed();
            }
            long up=SystemClock.elapsedRealtime();
            Lookup stuck=null;synchronized(lookups){for(Lookup lookup:lookups)if(stuck==null&&lookup.began>=before&&lookup.ended==0&&up-lookup.began>30)stuck=lookup;}
            String fresh=answer(name(),25000),repeated=stuck==null?"none":answer(stuck.name,25000);
            asking.set(false);long until=SystemClock.elapsedRealtime()+25000;int waiting=1;
            while(waiting>0&&SystemClock.elapsedRealtime()<until){waiting=0;synchronized(lookups){for(Lookup lookup:lookups)if(lookup.ended==0)waiting++;}SystemClock.sleep(20);}
            List<Lookup> window=new ArrayList<>(),blocked=new ArrayList<>();
            synchronized(lookups){for(Lookup lookup:lookups){
                if(lookup.ended!=0&&lookup.ended<before||lookup.began>up)continue;
                if(routed.get()==0||lookup.began<routed.get()){if(lookup.took()>1000)window.add(lookup);}else blocked.add(lookup);
            }}
            List<Long> later=new ArrayList<>(); // How long applications still wait after the tunnel works.
            synchronized(lookups){for(Lookup lookup:lookups)if(lookup.began<=up&&(lookup.ended==0||lookup.ended>up))later.add((lookup.ended==0?SystemClock.elapsedRealtime():lookup.ended)-up);}
            Collections.sort(later);
            List<Lookup> slow=new ArrayList<>(window);slow.addAll(blocked);int told=0;
            for(Lookup lookup:slow)if(lookup.took()>2000&&told++<12)note("HUNG mode="+mode+" number="+number+" name="+lookup.name+" asked_ms="+(lookup.began-before)+" routed_ms="+(routed.get()-before)+" up_ms="+(up-before)+" took_ms="+lookup.took()+" answer="+lookup.answer.replace(' ','_'));
            note("RESULT mode="+mode+" number="+number+" connected="+connected+" routed_ms="+(routed.get()-before)+" up_ms="+(up-before)+" fresh="+fresh+" repeated="+repeated
                +" waiting="+waiting+" later_ms="+later.toString().replace(" ","")+part("early",window)+part("blocked",blocked));
        }catch(Exception failed){note("RESULT mode="+mode+" number="+number+" error="+failed.getClass().getSimpleName()+":"+failed.getMessage());}
        finally{
            asking.set(false);
            if(automatic!=null)automatic.down();if(manual!=null)manual.down();if(carrier[0]>0)NativeTcp.stop(carrier[0]);if(owner!=null)owner.close();
            new ProfileStore(context,Transport.AWG).clear();new ProfileStore(context,Transport.TCP).clear();helper.clean();
        }
    }
    @Test public void starts()throws Exception{
        helper.clean();shell("appops set "+context.getPackageName()+" ACTIVATE_VPN allow");
        if(android.os.Build.VERSION.SDK_INT>=33)shell("pm grant "+context.getPackageName()+" android.permission.POST_NOTIFICATIONS");
        int rounds=Integer.parseInt(InstrumentationRegistry.getArguments().getString("fc_rounds","2"));
        for(int number=1;number<=rounds;number++)for(String mode:InstrumentationRegistry.getArguments().getString("fc_modes","auto-awg,auto-tcp,mesh,manual-awg").split(","))start(mode,number);
    }
}
