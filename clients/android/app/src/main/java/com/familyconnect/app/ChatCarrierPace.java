package com.familyconnect.app;

/**
 * How often the messenger may enter MESH on its own. Each entry makes the gateway create a video meeting,
 * so a phone without a direct path must not make one for every look into its mailbox, nor a new one seconds
 * after each break. A session borrowed from a connected MESH VPN costs nothing and is not counted here.
 */
final class ChatCarrierPace {
    static final long STAY = 90_000, GAP_SEEN = 300_000, GAP_AWAY = 1_800_000, GAP_MOST = 21_600_000;
    private long began = -1;
    private boolean worked = true, urged;
    private int empty;

    /** The person has just sent something: the next entry does not wait. */
    synchronized void urge() { urged = true; }

    /** The entry that began has carried something. */
    synchronized void worked() { worked = true; empty = 0; }

    /** In the background a session of the messenger's own is let go when its stay is over. */
    synchronized boolean over(long now, boolean seen) { return !seen && began >= 0 && now >= began + STAY; }

    /** May a session of the messenger's own begin now? A true answer begins the stay. */
    synchronized boolean begin(long now, boolean seen) {
        if (began >= 0) {
            int failures = empty + (worked ? 0 : 1);
            long gap = Math.min(GAP_MOST, (seen ? GAP_SEEN : GAP_AWAY) << Math.min(failures, 8));
            if (!urged && now < began + gap) return false;
            empty = worked ? 0 : failures;
        }
        urged = false; worked = false; began = now;
        return true;
    }
}
