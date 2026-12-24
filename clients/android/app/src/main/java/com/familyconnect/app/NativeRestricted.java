package com.familyconnect.app;

final class NativeRestricted {
    static void load() { System.loadLibrary("fc_restricted"); }
    static native long provisionBegin(byte[] locator,byte[] anchor,String gateway,String resolver,long budgetMillis,Object protector,String[] diagnostic);
    static native String provisionPost(long handle,String path,String body,String requestId,String[] diagnostic);
    static native String provisionClose(long handle);
    static native long begin(String directory, String control, String resolver, long budgetMillis, Object protector);
    static native boolean attach(long handle, int tunFd);
    static native int state(long handle);
    static native String stats(long handle);
    static native String dns(long handle,String query,int budgetMillis);
    static native String readiness(String directory);
    static native boolean validateDelivery(byte[] response, byte[] publicIdentity, byte[] anchor);
    static native int validationCode(byte[] response, byte[] publicIdentity, byte[] anchor);
    static native long beginReady(byte[] response, byte[] identity, byte[] anchor, String resolver, long budgetMillis, Object protector, int speedProfile, byte[] meetings);
    /** Where the server waits from now on: empty for nowhere, null as long as it has not said it. */
    static native String meetings(long handle);
    static native boolean stop(long handle);
    static native boolean renew(long handle, byte[] response, byte[] identity);
    static native long chatAcquire(byte[] response, byte[] identity, byte[] anchor, String resolver, Object protector);
    static native int chatState(long handle);
    static native void chatRelease(long handle);
    static native int chatOpen(long handle, int timeoutMillis);
    static native String chatRequest(long handle, String path, String body, int timeoutMillis);
}
