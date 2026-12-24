package com.familyconnect.app;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.After;
import org.junit.Test;
import static org.junit.Assert.*;

public final class TcpBesideTest {
    private final TcpBeside beside=new TcpBeside();
    /** Answers when it is told to and notices its end like the engine. */
    private static class Waiting implements TcpBeside.Question {
        final CountDownLatch started=new CountDownLatch(1),over=new CountDownLatch(1);
        final AtomicInteger ends=new AtomicInteger();
        volatile boolean answer,left;
        volatile Thread endedBy;
        public boolean answered() throws Exception {
            started.countDown();
            assertTrue(over.await(20,TimeUnit.SECONDS));left=true;return answer;
        }
        public void end() { ends.incrementAndGet();endedBy=Thread.currentThread();over.countDown(); }
        void answers(boolean value) { answer=value;over.countDown(); }
    }
    @After public void nothingIsLeft() throws Exception { beside.end();assertFalse(beside.asking()); }
    private void waitForResult() throws Exception { for(int turn=0;turn<2000&&!beside.finished();turn++)Thread.sleep(5);assertTrue(beside.finished()); }

    @Test public void answerIsKeptUntilSomebodyLooks() throws Exception {
        assertFalse(beside.asking());assertFalse(beside.finished());assertFalse(beside.answered());
        Waiting question=new Waiting();beside.ask(question);
        assertTrue(beside.asking());assertFalse(beside.finished());assertFalse(beside.answered());
        question.answers(true);waitForResult();
        assertFalse(beside.asking());assertTrue(beside.answered());assertTrue(beside.answered());
        beside.end();assertFalse(beside.answered());assertFalse(beside.finished());assertEquals(0,question.ends.get());
    }
    @Test public void silenceAndFailuresAreNoAnswer() throws Exception {
        Waiting question=new Waiting();beside.ask(question);question.answers(false);waitForResult();assertFalse(beside.answered());
        for(Throwable failure:new Throwable[]{new java.io.IOException(),new IllegalStateException(),new UnsatisfiedLinkError()}) {
            beside.ask(new TcpBeside.Question() {
                public boolean answered() throws Exception { if(failure instanceof Error)throw (Error)failure;throw (Exception)failure; }
                public void end() {}
            });
            waitForResult();assertFalse(beside.answered());
        }
    }
    @Test public void engineIsFreeWhenTheEndReturns() throws Exception {
        Waiting question=new Waiting();beside.ask(question);assertTrue(question.started.await(5,TimeUnit.SECONDS));
        beside.end();
        assertTrue(question.left);assertEquals(1,question.ends.get());assertFalse(beside.finished());beside.end();
    }
    @Test public void nextQuestionEndsTheOneBefore() throws Exception {
        Waiting first=new Waiting(),second=new Waiting();beside.ask(first);beside.ask(second);
        assertTrue(first.left);first.answer=true;assertFalse(beside.answered());
        second.answers(true);waitForResult();assertTrue(beside.answered());assertEquals(0,second.ends.get());
    }
    @Test public void screenDoesNotWaitForTheEngine() throws Exception {
        CountDownLatch release=new CountDownLatch(1);
        Waiting question=new Waiting() {
            @Override public void end() { try { release.await(5,TimeUnit.SECONDS); }catch(InterruptedException ignored) {} super.end(); }
        };
        beside.ask(question);beside.cancel();
        assertTrue(beside.asking());release.countDown();waitForResult();
        assertFalse(beside.answered());assertNotSame(Thread.currentThread(),question.endedBy);
        beside.cancel();assertEquals(1,question.ends.get());
    }
    @Test public void withoutAFreeThreadThereIsNoAnswer() throws Exception {
        TcpBeside busy=new TcpBeside(task->{throw new RejectedExecutionException();});
        busy.ask(new Waiting());assertTrue(busy.finished());assertFalse(busy.asking());assertFalse(busy.answered());busy.cancel();busy.end();
    }
}
