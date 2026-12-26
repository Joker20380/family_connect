package com.familyconnect.app;

import android.content.Context;
import android.net.VpnService;
import android.os.ParcelFileDescriptor;
import android.system.Os;
import android.system.OsConstants;
import java.io.FileDescriptor;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.SynchronousQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

/**
 * Finds out beside MESH whether TCP passes as well. Its engine really starts, but with an interface that leads nowhere, and
 * asks one DNS question through the server. The VPN of the phone and the session in it do not notice.
 */
final class TcpBeside {
    static final long BUDGET_MS=12000;
    /** The connection worker and this check never start the engine at the same time. */
    private static final long CLEANUP_MS=10000;
    static final Executor EXECUTOR=new ThreadPoolExecutor(0,5,30,TimeUnit.SECONDS,new SynchronousQueue<>(),
        task->{Thread thread=new Thread(task,"fc-beside");thread.setDaemon(true);return thread;});
    interface Question {
        /** Leaves nothing behind when it returns, which it does as soon as it has an answer or is ended. */
        boolean answered() throws Exception;
        /** Stops the engine, which may take a moment. It can come late and must not touch what has started since. */
        void end();
    }
    private static final class Asked {
        final Question question;
        final CountDownLatch done=new CountDownLatch(1);
        volatile boolean answered;
        Asked(Question question) { this.question=question; }
    }
    private final Executor executor;
    private volatile Asked asked;
    TcpBeside() { this(EXECUTOR); }
    TcpBeside(Executor executor) { this.executor=executor; }

    /** Connection worker. The answer to an earlier question is forgotten. */
    void ask(Question question) throws Exception {
        end();
        Asked next=new Asked(question);asked=next;
        try { executor.execute(()->{
            boolean answered=false;
            try { answered=question.answered(); }catch(Exception|LinkageError unavailable) {}
            finally { next.answered=answered;next.done.countDown(); }
        }); }catch(RejectedExecutionException busy) { next.done.countDown(); }
    }
    boolean asking() { Asked last=asked;return last!=null&&last.done.getCount()>0; }
    /** The question is over and nobody has looked at its result yet. */
    boolean finished() { Asked last=asked;return last!=null&&last.done.getCount()==0; }
    boolean answered() { Asked last=asked;return last!=null&&last.answered; }
    /** The connection is not wanted any more. From any thread, and none of them waits for the engine. */
    void cancel() {
        Asked last=asked;if(last==null||last.done.getCount()==0)return;
        try { executor.execute(last.question::end); }catch(RejectedExecutionException busy) { last.question.end(); }
    }
    /** Connection worker: afterwards the engine is free for the real start. */
    void end() throws Exception {
        Asked last=asked;if(last==null)return;
        if(last.done.getCount()>0)last.question.end();
        if(!last.done.await(CLEANUP_MS,TimeUnit.MILLISECONDS))throw new IllegalStateException("TCP check still runs");
        asked=null;
    }

    static Question through(Context context,VpnService service,String profile,long deadline) {
        return new Question() {
            private volatile boolean ended;
            private volatile long session;
            private long now() { return android.os.SystemClock.elapsedRealtime(); }
            public boolean answered() throws Exception {
                NativeTcp.load(context);
                FileDescriptor engine=new FileDescriptor(),nowhere=new FileDescriptor();
                Os.socketpair(OsConstants.AF_UNIX,OsConstants.SOCK_SEQPACKET,0,engine,nowhere);
                try(ParcelFileDescriptor descriptor=ParcelFileDescriptor.dup(engine)) {
                    session=NativeTcp.start(descriptor.getFd(),profile,service);
                    if(session<=0)return false;
                    VpnHealth dns=new VpnHealth(context,(query,budgetMillis)->NativeTcp.tcpDns(session,query,budgetMillis));
                    while(!ended&&now()<deadline) {
                        if(dns.check("",deadline))return !ended;
                        if(!ended)Thread.sleep(200);
                    }
                    return false;
                } finally {
                    if(session>0)NativeTcp.stop(session);
                    Os.close(engine);Os.close(nowhere);
                }
            }
            public void end() { ended=true;long current=session;if(current>0)NativeTcp.stop(current); }
        };
    }
}
