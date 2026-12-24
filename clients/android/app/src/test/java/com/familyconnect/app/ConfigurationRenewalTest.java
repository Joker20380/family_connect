package com.familyconnect.app;

import java.io.IOException;
import java.util.ArrayDeque;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.Test;
import static org.junit.Assert.*;

public final class ConfigurationRenewalTest {
    private long now=5000;
    private final ConfigurationRenewal renewal=new ConfigurationRenewal(()->now,maximum->maximum,Runnable::run);
    private void fail(Throwable failure){
        renewal.start(()->{if(failure instanceof Error)throw (Error)failure;throw (Exception)failure;});
    }
    private long pause(){long begun=now;while(!renewal.due())now+=1000;return now-begun;}

    @Test public void firstAttemptIsDueAtOnceAndASuccessRestsForHours(){
        assertTrue(renewal.due());renewal.start(()->null);
        assertFalse(renewal.due());assertEquals(ConfigurationRenewal.CHECK_MS,pause());
    }
    @Test public void aRenewalOfItsOwnRhythmRepeatsFailuresTheSameWay(){
        long period=TimeUnit.MINUTES.toMillis(20);
        ConfigurationRenewal often=new ConfigurationRenewal(()->now,period,maximum->0,Runnable::run);
        often.start(()->null);now+=period-1;assertFalse(often.due());now++;assertTrue(often.due());
        often.start(()->{throw new IOException();});now+=ConfigurationRenewal.RETRY_MS-1;assertFalse(often.due());now++;assertTrue(often.due());
    }
    @Test public void failuresWaitLongerUpToAnHourAndASuccessForgetsThem(){
        long[] minutes={1,2,4,8,16,32,60,60,60};
        for(long expected:minutes){
            fail(expected%4==0?new LinkageError():new IOException());
            assertEquals(expected*60000+ConfigurationRenewal.JITTER_MS,pause());
        }
        renewal.start(()->null);assertEquals(ConfigurationRenewal.CHECK_MS,pause());
        fail(new IOException());assertEquals(ConfigurationRenewal.RETRY_MS+ConfigurationRenewal.JITTER_MS,pause());
    }
    @Test public void oneAttemptRunsAtATime(){
        ArrayDeque<Runnable> waiting=new ArrayDeque<>();AtomicInteger runs=new AtomicInteger();
        ConfigurationRenewal single=new ConfigurationRenewal(()->now,maximum->0,waiting::add);
        single.start(runs::incrementAndGet);now+=ConfigurationRenewal.CHECK_MS*2;
        assertFalse(single.due());single.start(runs::incrementAndGet);
        assertEquals(1,waiting.size());waiting.remove().run();assertEquals(1,runs.get());
        assertFalse(single.due());now+=ConfigurationRenewal.CHECK_MS;assertTrue(single.due());
    }
    @Test public void aBusyWorkerOnlyPostponesTheAttempt(){
        ConfigurationRenewal busy=new ConfigurationRenewal(()->now,maximum->0,task->{throw new RejectedExecutionException();});
        busy.start(()->{throw new AssertionError();});assertFalse(busy.due());
        now+=ConfigurationRenewal.RETRY_MS;assertTrue(busy.due());
    }
    @Test public void theCallerNeverWaitsForTheAttempt()throws Exception{
        CountDownLatch release=new CountDownLatch(1),entered=new CountDownLatch(1),finished=new CountDownLatch(1);
        ConfigurationRenewal background=new ConfigurationRenewal(()->now);
        try{
            background.start(()->{entered.countDown();release.await();finished.countDown();return null;});
            assertTrue(entered.await(2,TimeUnit.SECONDS));assertFalse(background.due());
            assertEquals(1,finished.getCount());
        }finally{release.countDown();}
        assertTrue(finished.await(2,TimeUnit.SECONDS));
    }
}
