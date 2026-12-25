package com.familyconnect.app;

import org.junit.Test;
import static org.junit.Assert.*;

public class ChatWindowTest {
    @Test public void growsToItsLimitThenMovesBackAndComesForwardByTheSameSteps() {
        ChatWindow window = new ChatWindow();
        assertTrue(window.latest()); assertEquals(1, window.pages()); assertEquals(0, window.end());
        // The first steps back only add pages: the newest message stays on the screen.
        for (int pages = 2; pages <= ChatWindow.MOST; pages++) {
            window.earlier(951);
            assertTrue(window.latest()); assertEquals(pages, window.pages());
        }
        // A full window moves: it ends before the first message of what was its newest page.
        window.earlier(951);
        assertFalse(window.latest()); assertEquals(951, window.end()); assertEquals(ChatWindow.MOST, window.pages());
        window.earlier(901);
        assertEquals(901, window.end());
        // A second press before the screen changed names the same message: it is not a step of its own.
        window.earlier(901);
        assertEquals(901, window.end());
        // Forward by the same steps, and no further than the newest message.
        window.later(); assertEquals(951, window.end());
        window.later(); assertTrue(window.latest()); assertEquals(ChatWindow.MOST, window.pages());
        window.later(); assertTrue(window.latest());
    }
    @Test public void doesNotMoveWithoutAPageToLetGoAndStartsAnewOnReset() {
        ChatWindow window = new ChatWindow();
        for (int i = 0; i < ChatWindow.MOST + 2; i++) window.earlier(0);
        assertTrue(window.latest()); assertEquals(ChatWindow.MOST, window.pages());
        window.earlier(77); window.earlier(33);
        window.reset();
        assertTrue(window.latest()); assertEquals(1, window.pages());
        window.later(); assertTrue(window.latest());
    }
}
