package com.familyconnect.app;

import java.util.concurrent.*;
import java.util.function.LongSupplier;
import java.util.function.LongUnaryOperator;

/** Decides when a working VPN session renews the settings for later connections, one attempt at a time. */
final class ConfigurationRenewal {
    static final long BUDGET_MS=45000, CHECK_MS=6*3600000L, RETRY_MS=60000, RETRY_LIMIT_MS=3600000, JITTER_MS=30000;
    private static final Executor EXECUTOR=new ThreadPoolExecutor(0,1,30,TimeUnit.SECONDS,new SynchronousQueue<>(),
        task->{Thread thread=new Thread(task,"fc-configuration-renewal");thread.setDaemon(true);return thread;});
    private final LongSupplier clock;
    private final LongUnaryOperator jitter;
    private final Executor executor;
    private final long period;
    private long next=Long.MIN_VALUE;
    private int failures;
    private boolean running;
    ConfigurationRenewal(LongSupplier clock){this(clock,CHECK_MS);}
    ConfigurationRenewal(LongSupplier clock,long period){this(clock,period,maximum->ThreadLocalRandom.current().nextLong(maximum+1),EXECUTOR);}
    ConfigurationRenewal(LongSupplier clock,LongUnaryOperator jitter,Executor executor){this(clock,CHECK_MS,jitter,executor);}
    ConfigurationRenewal(LongSupplier clock,long period,LongUnaryOperator jitter,Executor executor){this.clock=clock;this.period=period;this.jitter=jitter;this.executor=executor;}
    synchronized boolean due(){return !running&&clock.getAsLong()>=next;}
    /** The attempt runs outside the calling thread; an exception only postpones the next one. */
    void start(Callable<?> attempt){
        synchronized(this){if(!due())return;running=true;}
        try{executor.execute(()->{
            boolean done=false;
            try{attempt.call();done=true;}catch(Exception|LinkageError unavailable){}finally{finish(done);}
        });}catch(RejectedExecutionException busy){finish(false);}
    }
    private synchronized void finish(boolean done){
        failures=done?0:failures+1;
        next=clock.getAsLong()+(done?period:Math.min(RETRY_LIMIT_MS,RETRY_MS<<Math.min(failures-1,6))+jitter.applyAsLong(JITTER_MS));
        running=false;
    }
}
