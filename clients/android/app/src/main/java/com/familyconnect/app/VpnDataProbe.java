package com.familyconnect.app;

import android.content.Context;
import android.net.Network;
import android.os.SystemClock;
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
    private final DataTransferProbe probe;
    VpnDataProbe(Context context,String source,boolean ownUidRouted){
        VpnHealth locator=new VpnHealth(context);
        Network network=ownUidRouted&&source!=null?locator.find(source):null;
        probe=new DataTransferProbe(url->network==null?null:(HttpsURLConnection)network.openConnection(url),
            ()->network==null||network.equals(locator.find(source)),SystemClock::elapsedRealtime);
    }
    void start(Consumer<DataTransferProbe.Result> callback){
        try{WORKER.execute(()->{
            ScheduledFuture<?> timer=TIMER.schedule(probe::expire,DataTransferProbe.BUDGET_MS,TimeUnit.MILLISECONDS);
            try{callback.accept(probe.run());}finally{timer.cancel(false);}
        });}catch(RejectedExecutionException occupied){callback.accept(new DataTransferProbe.Result(DataTransferProbe.Outcome.ROUTE_UNAVAILABLE,0,0,0));}
    }
    @Override public void close(){probe.close();}
}
