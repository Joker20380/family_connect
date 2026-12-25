package com.familyconnect.app;

final class RadioCodec {
    /** The audio modes of a message. 700C and 1200 play only in an application that said so. */
    static final int OPUS=16, C700=3, C1200=4, C1600=7, C2400=8, C3200=9;
    static { System.loadLibrary("exit_audio"); }
    static native byte[] encode(short[] pcm, int mode);
    static native short[] decode(byte[] data, int mode);
    private RadioCodec() {}
}
