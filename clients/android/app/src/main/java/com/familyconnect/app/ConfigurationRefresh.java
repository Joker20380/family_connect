package com.familyconnect.app;

import java.io.InterruptedIOException;
import java.net.SocketTimeoutException;
import java.util.concurrent.*;
import java.util.function.Consumer;
import java.util.function.Predicate;

/** One connection owns one bounded refresh; late results never replace its selected profiles. */
final class ConfigurationRefresh<T> {
    static final long WAIT_MS=3000, FIRST_WAIT_MS=10000, FRESH_SECONDS=24*60*60;
    private static final Executor EXECUTOR=new ThreadPoolExecutor(1,1,0,TimeUnit.SECONDS,
        new ArrayBlockingQueue<>(1),task->{Thread thread=new Thread(task,"fc-configuration");thread.setDaemon(true);return thread;});
    static final class Selection<T> {
        final T value;
        final boolean cached;
        Selection(T value,boolean cached){this.value=value;this.cached=cached;}
    }
    private final Object lock=new Object();
    private final FutureTask<T> task;
    private final Executor executor;
    private final Runnable abort;
    private final Predicate<Throwable> transientFailure;
    private boolean started,cancelled;
    ConfigurationRefresh(Callable<T> fetch,Runnable abort,Consumer<Throwable> completedFailure,Predicate<Throwable> transientFailure){
        this(fetch,abort,completedFailure,transientFailure,EXECUTOR);
    }
    ConfigurationRefresh(Callable<T> fetch,Runnable abort,Consumer<Throwable> completedFailure,Predicate<Throwable> transientFailure,Executor executor){
        this.abort=abort;this.transientFailure=transientFailure;this.executor=executor;
        task=new FutureTask<T>(fetch){
            @Override protected void done(){
                try{get();}
                catch(ExecutionException failed){synchronized(lock){if(!cancelled)completedFailure.accept(failed.getCause());}}
                catch(InterruptedException interrupted){Thread.currentThread().interrupt();}
                catch(CancellationException ignored){}
            }
        };
    }
    Selection<T> select(T cached,boolean fresh,long budgetMillis)throws Exception{
        long until=System.nanoTime()+TimeUnit.MILLISECONDS.toNanos(Math.max(0,Math.min(limit(cached!=null),budgetMillis)));
        synchronized(lock){
            check();if(started)throw new IllegalStateException("Configuration already selected");started=true;
            try{executor.execute(task);}catch(RejectedExecutionException busy){
                task.cancel(false);
                if(cached!=null)return new Selection<>(cached,true);
                throw new java.io.IOException("Configuration refresh busy");
            }
        }
        if(cached!=null&&fresh&&!task.isDone()){synchronized(lock){check();return new Selection<>(cached,true);}}
        try{
            T value=task.get(Math.max(0,until-System.nanoTime()),TimeUnit.NANOSECONDS);
            synchronized(lock){check();return new Selection<>(value,false);}
        }catch(TimeoutException timeout){
            synchronized(lock){check();if(cached!=null)return new Selection<>(cached,true);}
            throw new SocketTimeoutException("Configuration deadline");
        }catch(ExecutionException failed){
            Throwable cause=failed.getCause();
            synchronized(lock){check();if(cached!=null&&transientFailure.test(cause))return new Selection<>(cached,true);}
            if(cause instanceof Exception)throw (Exception)cause;
            if(cause instanceof Error)throw (Error)cause;
            throw new IllegalStateException(cause);
        }catch(InterruptedException interrupted){cancel();Thread.currentThread().interrupt();throw interrupted;}
        catch(CancellationException cancelled){throw new InterruptedIOException("Configuration cancelled");}
    }
    /** Without a usable saved copy there is nothing else to start with, so the first settings may take longer. */
    static long limit(boolean saved){return saved?WAIT_MS:FIRST_WAIT_MS;}
    boolean running(){return !task.isDone();}
    private void check()throws InterruptedIOException{if(cancelled||Thread.currentThread().isInterrupted())throw new InterruptedIOException("Configuration cancelled");}
    void cancel(){
        synchronized(lock){if(cancelled)return;cancelled=true;task.cancel(true);}
        abort.run();
    }
}
