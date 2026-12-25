package com.familyconnect.app;

/** What the chat store calls after every change that a screen may show.
 *
 * The call comes on the thread that made the change, and that thread may still hold the lock of the store.
 * So the receiver only takes note and returns: it never asks the store for anything and never waits.
 */
public final class ChatStoreListener {
    private final Runnable receiver;
    ChatStoreListener(Runnable receiver) { this.receiver = receiver; }
    /** ``revision`` is the store's number of the change. A new store counts from the start again. */
    public void changed(long revision) { receiver.run(); }
}
