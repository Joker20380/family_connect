package com.familyconnect.app;

/**
 * When a MESH session in Auto finds out whether TCP passes again. Asking costs a few packets and nobody notices it, but the
 * return to TCP interrupts what applications are doing, so it waits for a quiet moment and is not repeated in vain.
 */
final class ReturnTimes {
    /** Often the phone had no network at all while AWG and TCP were being tried. */
    static final long FIRST_MS=20000;
    static final long LATER_MS=600000;
    /** So long the return waits for a moment without traffic. */
    static final long QUIET_MS=600000;
    /** A TCP session that lasted a shorter time was no return, although its server had answered. */
    static final long HELD_MS=900000;
    static final long VAIN_MS=1800000,VAIN_LIMIT_MS=4*3600000L;
    private static final long[] PAUSES_MS={120000,300000,LATER_MS};
    private long next=Long.MAX_VALUE,returned=-1,worthAt;
    private int silent,vain;
    /** Whether an answer of TCP would mean anything: soon after a return in vain it does not. */
    boolean worth(long now) { return vain==0||now>=worthAt; }
    /** MESH works now. While it was starting TCP may have been {@code asked} already; the answer decides what follows. */
    void begin(long now,boolean asked) {
        if(returned>=0) {
            vain=now-returned<HELD_MS?vain+1:0;returned=-1;
            if(vain>0)worthAt=now+Math.min(VAIN_LIMIT_MS,VAIN_MS<<Math.min(vain-1,3));
        }
        silent=0;next=asked?Long.MAX_VALUE:worth(now)?now+FIRST_MS:worthAt;
    }
    void silent(long now) { next=now+PAUSES_MS[Math.min(silent++,PAUSES_MS.length-1)]; }
    void returned(long now) { returned=now;next=Long.MAX_VALUE; }
    /** What was seen in the other network says nothing about this one. */
    void networkChanged(long now) { silent=vain=0;returned=-1;next=now; }
    boolean due(long now,boolean quiet) { return now>=next&&(quiet||silent==0&&vain==0||now-next>=QUIET_MS); }
}
