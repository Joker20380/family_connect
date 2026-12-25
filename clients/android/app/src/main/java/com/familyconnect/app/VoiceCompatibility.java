package com.familyconnect.app;

/** Which voice modes this device records, which this application plays and which a contact may be sent. */
final class VoiceCompatibility {
    /** The codec as this class needs it: the native one in the application, a stand-in in a test. */
    interface Codec { byte[] encode(short[] pcm,int mode); short[] decode(byte[] data,int mode); }
    /** What every application plays, the released ones too: Opus and Codec2 at 1600, 2400 and 3200 bit/s. */
    private static final int[] EVERYWHERE={16,7,8,9};
    /** The light modes, 700C and 1200 bit/s: the audio mode, the bytes of a frame and its samples at 8 kHz. */
    private static final int[][] LIGHT={{3,4,320},{4,6,320}};
    static int mode(int stored,int sdk){
        if(stored==3||stored==4||stored==7||stored==8||stored==9)return stored;
        return sdk>=29?16:9;
    }
    static int[] modes(int sdk){return sdk>=29?new int[]{16,3,4,7,8,9}:new int[]{3,4,7,8,9};}
    /** The mode a recording for a contact is made in. A light mode goes only to a contact whose application
     * said that it plays it. For anyone else the recording is made at 1600 bit/s, which every application
     * plays, so the message leaves at once and does not wait for the contact to update. */
    static int record(int selected,int[] contact){
        if(selected!=3&&selected!=4)return selected;
        for(int mode:contact)if(mode==selected)return selected;
        return 7;
    }
    /** What this application tells the applications of its contacts that it plays. A light mode is named only
     * if the codec here really makes and reads its frames: a library without it names nothing it cannot play. */
    static int[] played(Codec codec){
        int[] played=java.util.Arrays.copyOf(EVERYWHERE,EVERYWHERE.length+LIGHT.length);int count=EVERYWHERE.length;
        for(int[] light:LIGHT){
            try{
                byte[] frame=codec.encode(new short[light[2]],light[0]);
                if(frame!=null&&frame.length==light[1]){short[] sound=codec.decode(frame,light[0]);if(sound!=null&&sound.length==light[2])played[count++]=light[0];}
            }catch(RuntimeException|LinkageError unavailable){}
        }
        return java.util.Arrays.copyOf(played,count);
    }
    /** The same with the codec of the application. Not on the main thread: it loads the library. */
    static int[] played(){
        return played(new Codec(){
            public byte[] encode(short[] pcm,int mode){return RadioCodec.encode(pcm,mode);}
            public short[] decode(byte[] data,int mode){return RadioCodec.decode(data,mode);}
        });
    }
    private VoiceCompatibility(){}
}
