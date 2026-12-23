package com.familyconnect.app;

import java.io.IOException;
import java.util.ArrayDeque;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.Test;
import static org.junit.Assert.*;

public final class ConfigurationRefreshTest {
    private static final class Denied extends Exception {}
    @Test public void slowRefreshReturnsOldSelectionWithinBudgetAndPersistsForNextAttempt()throws Exception{
        CountDownLatch release=new CountDownLatch(1),finished=new CountDownLatch(1);
        AtomicInteger writes=new AtomicInteger();ExecutorService executor=Executors.newSingleThreadExecutor();
        try{
            ConfigurationRefresh<String> refresh=new ConfigurationRefresh<>(()->{release.await();writes.incrementAndGet();finished.countDown();return "new";},()->{},e->{},e->e instanceof IOException,executor);
            long start=System.nanoTime();var selected=refresh.select("old",false,40);
            assertTrue(selected.cached);assertEquals("old",selected.value);assertTrue(TimeUnit.NANOSECONDS.toMillis(System.nanoTime()-start)<1000);
            assertEquals(0,writes.get());release.countDown();assertTrue(finished.await(2,TimeUnit.SECONDS));
            assertEquals("old",selected.value);assertEquals(1,writes.get());refresh.cancel();
        }finally{release.countDown();executor.shutdownNow();}
    }
    @Test public void freshCacheDoesNotWaitForNetwork()throws Exception{
        CountDownLatch release=new CountDownLatch(1);ExecutorService executor=Executors.newSingleThreadExecutor();
        try{
            ConfigurationRefresh<String> refresh=new ConfigurationRefresh<>(()->{release.await();return "new";},release::countDown,e->{},e->true,executor);
            long start=System.nanoTime();assertEquals("old",refresh.select("old",true,3000).value);
            assertTrue(TimeUnit.NANOSECONDS.toMillis(System.nanoTime()-start)<1000);refresh.cancel();
        }finally{release.countDown();executor.shutdownNow();}
    }
    @Test public void earlyDenialNeverFallsBackAndNotifiesOwner()throws Exception{
        AtomicInteger refused=new AtomicInteger();
        ConfigurationRefresh<String> refresh=new ConfigurationRefresh<>(()->{throw new Denied();},()->{},e->refused.incrementAndGet(),e->e instanceof IOException,Runnable::run);
        assertThrows(Denied.class,()->refresh.select("old",false,3000));assertEquals(1,refused.get());
    }
    @Test public void lateDenialNotifiesOnlyItsLiveOwner()throws Exception{
        for(boolean cancel:new boolean[]{false,true}){
            CountDownLatch release=new CountDownLatch(1),entered=new CountDownLatch(1),finished=new CountDownLatch(1);
            ExecutorService executor=Executors.newSingleThreadExecutor();AtomicInteger refused=new AtomicInteger();
            try{
                ConfigurationRefresh<String> refresh=new ConfigurationRefresh<>(()->{
                    entered.countDown();
                    while(true)try{release.await();break;}catch(InterruptedException ignored){}
                    finished.countDown();throw new Denied();
                },release::countDown,e->refused.incrementAndGet(),e->false,executor);
                assertEquals("old",refresh.select("old",true,3000).value);
                assertTrue(entered.await(2,TimeUnit.SECONDS));
                if(cancel)refresh.cancel();else release.countDown();
                assertTrue(finished.await(2,TimeUnit.SECONDS));executor.shutdown();assertTrue(executor.awaitTermination(2,TimeUnit.SECONDS));
                assertEquals(cancel?0:1,refused.get());
            }finally{release.countDown();executor.shutdownNow();}
        }
    }
    @Test public void missingCacheTimesOutAndCancellationCannotReturnCache()throws Exception{
        Executor queued=task->{};
        ConfigurationRefresh<String> missing=new ConfigurationRefresh<>(()->"new",()->{},e->{},e->true,queued);
        assertThrows(java.net.SocketTimeoutException.class,()->missing.select(null,false,1));missing.cancel();
        ConfigurationRefresh<String> cancelled=new ConfigurationRefresh<>(()->"new",()->{},e->{},e->true,queued);
        cancelled.cancel();assertThrows(java.io.InterruptedIOException.class,()->cancelled.select("old",true,3000));
    }
    @Test public void runningCoversTheBackgroundWorkButNotARejectedOne()throws Exception{
        ArrayDeque<Runnable> waiting=new ArrayDeque<>();
        ConfigurationRefresh<String> refresh=new ConfigurationRefresh<>(()->"new",()->{},e->{},e->true,waiting::add);
        assertEquals("old",refresh.select("old",true,3000).value);assertTrue(refresh.running());
        waiting.remove().run();assertFalse(refresh.running());
        for(String cached:new String[]{"old",null}){
            ConfigurationRefresh<String> rejected=new ConfigurationRefresh<>(()->{throw new AssertionError();},()->{},e->{throw new AssertionError();},e->true,task->{throw new RejectedExecutionException();});
            if(cached==null)assertThrows(IOException.class,()->rejected.select(null,false,3000));
            else assertTrue(rejected.select(cached,false,3000).cached);
            assertFalse(rejected.running());
        }
    }
    @Test public void onlyTransientFailuresUseCache(){
        for(Exception failure:new Exception[]{new IOException(),new IllegalArgumentException(),new Denied()}){
            ConfigurationRefresh<String> refresh=new ConfigurationRefresh<>(()->{throw failure;},()->{},e->{},e->e instanceof IOException,Runnable::run);
            try{assertEquals("old",refresh.select("old",false,3000).value);assertTrue(failure instanceof IOException);}
            catch(Exception result){assertSame(failure,result);assertFalse(failure instanceof IOException);}
        }
    }
}
