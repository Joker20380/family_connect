package com.familyconnect.app;

import java.io.Closeable;
import java.io.IOException;
import java.net.SocketTimeoutException;
import java.util.List;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;
import java.util.function.LongSupplier;

/**
 * An empty connection to the address of the TCP mode, opened while the first mode is being tried. A network that closes the
 * way to a server drops everything without a word. How soon the server takes this connection tells whether a mode that
 * stays silent is worth waiting for: in a slow network it is, in a fast or a closed one it is not. The same question
 * goes to the services of MESH when the modes before it say nothing: an answer shows that the network itself is alive.
 */
final class Knock implements AutoCloseable {
    /** Until then AWG has sent its handshake twice, and a connection has been tried four times. */
    static final long SILENT_MS=7000;
    /** Whoever needs so long for one answer needs all the time for a whole start. */
    static final long SLOW_MS=1500;
    /** After a silent knock TCP is not left out: its own first questions have the last word. */
    static final long LAST_LOOK_MS=2500;
    /** After a refusal. Just as often the phone has no network yet, and in a moment it will. */
    static final long AGAIN_MS=500;
    private static final long RECENT_MS=20000,GIVE_UP_MS=20000;
    interface Door extends Closeable {
        void open(int timeoutMs) throws IOException;
        default void pause(long millis) throws InterruptedException { Thread.sleep(millis); }
    }
    private final LongSupplier clock;
    private final long started;
    private final Door door;
    private volatile long answered=-1;
    private volatile boolean closed;
    Knock(Door door,LongSupplier clock,Executor executor) {
        this.door=door;this.clock=clock;started=clock.getAsLong();
        try { executor.execute(this::knock); }
        catch(RejectedExecutionException busy) { answered=Long.MAX_VALUE; } // Nothing is known, so nothing is shortened.
    }
    private void knock() {
        try {
            for(long left;!closed&&(left=GIVE_UP_MS-elapsed())>0;) {
                try { door.open((int)left);answered=elapsed();return; }
                catch(SocketTimeoutException silent) {}
                catch(IOException|RuntimeException refused) { door.pause(AGAIN_MS); }
            }
        } catch(InterruptedException stopped) { Thread.currentThread().interrupt(); }
        finally { close(); }
    }
    /** How long ago the connection was begun. */
    long elapsed() { return clock.getAsLong()-started; }
    /** It speaks for the modes that are tried one after another now, not for a later attempt. */
    boolean recent() { return elapsed()<RECENT_MS; }
    /** How long the server needed to take the connection: less than zero while it has not, without a limit where nothing is known. */
    long took() { return answered; }
    /** The same for whichever of them was answered first. */
    static long took(List<Knock> asked) {
        long first=-1;
        for(Knock each:asked) { long took=each.took();if(took>=0&&(first<0||took<first))first=took; }
        return first;
    }
    /** How long a mode may give no sign of life before the next one has its turn. Without a limit it keeps all its time. */
    long patience(boolean tcp) {
        long answer=answered;
        if(answer>SLOW_MS)return Long.MAX_VALUE;
        return tcp&&answer<0&&elapsed()>=SILENT_MS?LAST_LOOK_MS:SILENT_MS;
    }
    @Override public void close() { closed=true;try { door.close(); }catch(IOException ignored) {} }
}
