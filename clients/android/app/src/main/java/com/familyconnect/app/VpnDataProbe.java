package com.familyconnect.app;

import android.content.Context;
import android.net.Network;
import android.os.SystemClock;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.*;
import java.util.function.Consumer;
import javax.net.ssl.HttpsURLConnection;

/** One process-wide worker, no queue, no physical-network or default-route fallback. */
final class VpnDataProbe implements AutoCloseable {
    private static final ExecutorService WORKER=new ThreadPoolExecutor(1,1,30,TimeUnit.SECONDS,
        new SynchronousQueue<>(),task->{Thread thread=new Thread(task,"fc-vpn-data");thread.setDaemon(true);return thread;});
    private static final ScheduledExecutorService TIMER=Executors.newSingleThreadScheduledExecutor(task->{
        Thread thread=new Thread(task,"fc-vpn-data-deadline");thread.setDaemon(true);return thread;
    });
    private final VpnHealth locator;
    private final Network network;
    private final String source;
    private final List<String> resources;
    private DataTransferProbe active;
    private boolean closed;
    VpnDataProbe(Context context,String source,boolean ownUidRouted,List<String> resources){
        locator=new VpnHealth(context);this.source=source;this.resources=resources;
        network=ownUidRouted&&source!=null?locator.find(source):null;
    }
    private boolean current(){return network==null||network.equals(locator.find(source));}
    private DataTransferProbe.Result measure(String resource){
        DataTransferProbe probe=new DataTransferProbe(resource,url->network==null?null:(HttpsURLConnection)network.openConnection(url),this::current,SystemClock::elapsedRealtime);
        synchronized(this){if(closed)probe.close();active=probe;}
        ScheduledFuture<?> timer=TIMER.schedule(probe::expire,DataTransferProbe.BUDGET_MS,TimeUnit.MILLISECONDS);
        try{return probe.run();}finally{timer.cancel(false);}
    }
    /** Every download is reported at once, the conclusion after the last one. False: the previous check still occupies the worker. */
    boolean start(Consumer<DataTransferProbe.Result> measured,Consumer<DataHealth.Verdict> finished){
        try{WORKER.execute(()->{
            List<DataTransferProbe.Result> results=new ArrayList<>();
            for(String resource:resources){
                if(!DataHealth.undecided(results))break;
                DataTransferProbe.Result result=measure(resource);results.add(result);measured.accept(result);
            }
            DataHealth.Verdict verdict=DataHealth.verdict(results);
            // A lost network stops downloads as well; only a VPN that still answers DNS is frozen.
            finished.accept(verdict!=DataHealth.Verdict.STALLED||locator.check(source)&&current()?verdict:DataHealth.Verdict.INCONCLUSIVE);
        });return true;}catch(RejectedExecutionException occupied){return false;}
    }
    @Override public void close(){
        DataTransferProbe probe;synchronized(this){closed=true;probe=active;}
        locator.cancel();if(probe!=null)probe.close();
    }
}
