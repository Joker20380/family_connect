package com.familyconnect.app;

import java.util.ArrayDeque;

/** Which messages of the open conversation are on the screen. Nothing of Android here.
 *
 * The screen holds a few pages of fifty messages and no more, however long the conversation is: the newest
 * ones, and after the person went far back, those before one message. The store numbers its messages
 * (``seq``); a window that does not reach the newest message ends before the message with the number ``end``.
 */
final class ChatWindow {
    static final int PAGE = 50;
    /** The most pages on the screen at once. */
    static final int MOST = 4;
    private long end;
    private int pages = 1;
    /** The ends this window had before each step back that moved it, the latest on top. */
    private final ArrayDeque<Long> ends = new ArrayDeque<>();

    /** 0 while the window reaches the newest message. */
    long end() { return end; }
    int pages() { return pages; }
    boolean latest() { return end == 0; }

    /** Back to the newest page: what opening a conversation and sending a message do. */
    void reset() { end = 0; pages = 1; ends.clear(); }

    /** One page further back. The window grows until it is full, then it moves and lets its newest page go.
     * ``newestPage`` is the number of the first message of the newest page on the screen. A step that is asked
     * for again before the screen showed the first one moves nothing: the screen still names the same message. */
    void earlier(long newestPage) {
        if (pages < MOST) pages++;
        else if (newestPage > 0 && newestPage != end) { ends.push(end); end = newestPage; }
    }

    /** One page forward again: where the window ended before its last step back. */
    void later() { end = ends.isEmpty() ? 0 : ends.pop(); }
}
