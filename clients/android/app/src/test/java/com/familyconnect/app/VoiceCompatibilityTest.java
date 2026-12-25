package com.familyconnect.app;

import org.junit.Test;
import static org.junit.Assert.*;

public class VoiceCompatibilityTest {
    @Test public void legacyDevicesNeverChooseUnsupportedOpusRecording(){
        for(int sdk:new int[]{26,27,28}){
            assertEquals(9,VoiceCompatibility.mode(16,sdk));
            assertEquals(9,VoiceCompatibility.mode(-1,sdk));
            assertArrayEquals(new int[]{3,4,7,8,9},VoiceCompatibility.modes(sdk));
        }
    }
    @Test public void modernDefaultAndExplicitRadioChoicesArePreserved(){
        for(int sdk:new int[]{29,31,35}){
            assertEquals(16,VoiceCompatibility.mode(16,sdk));
            assertArrayEquals(new int[]{16,3,4,7,8,9},VoiceCompatibility.modes(sdk));
        }
        for(int sdk:new int[]{27,35})for(int selected:new int[]{3,4,7,8,9})assertEquals(selected,VoiceCompatibility.mode(selected,sdk));
        // A number that is no mode of a voice message is never kept as the choice.
        for(int sdk:new int[]{27,35})for(int stored:new int[]{0,1,2,5,6,10,15,17,Integer.MAX_VALUE})assertEquals(sdk>=29?16:9,VoiceCompatibility.mode(stored,sdk));
    }
    @Test public void aLightModeIsRecordedOnlyForAContactWhoseApplicationPlaysIt(){
        int[] updated={3,4,7,8,9,16},earlier={7,8,9,16},half={4,7,8,9,16},unknown={};
        assertEquals(3,VoiceCompatibility.record(3,updated));assertEquals(4,VoiceCompatibility.record(4,updated));
        // Anyone else is recorded for at 1600 bit/s, the lightest that every application plays.
        assertEquals(7,VoiceCompatibility.record(3,earlier));assertEquals(7,VoiceCompatibility.record(4,earlier));
        assertEquals(7,VoiceCompatibility.record(3,unknown));assertEquals(7,VoiceCompatibility.record(4,unknown));
        assertEquals(7,VoiceCompatibility.record(3,half));assertEquals(4,VoiceCompatibility.record(4,half));
        // The modes that every application plays do not depend on the contact.
        for(int mode:new int[]{16,7,8,9})for(int[] contact:new int[][]{updated,earlier,unknown})assertEquals(mode,VoiceCompatibility.record(mode,contact));
    }
    /** A codec as the native one answers: frames of the right size for the modes it has, a refusal for the others. */
    private static VoiceCompatibility.Codec codec(int... has){
        return new VoiceCompatibility.Codec(){
            private boolean knows(int mode){for(int known:has)if(known==mode)return true;return false;}
            public byte[] encode(short[] pcm,int mode){
                if(!knows(mode))throw new IllegalArgumentException("unsupported_codec");
                return new byte[(pcm.length+319)/320*(mode==3?4:6)];
            }
            public short[] decode(byte[] data,int mode){
                if(!knows(mode))throw new IllegalArgumentException("unsupported_codec");
                return new short[data.length/(mode==3?4:6)*320];
            }
        };
    }
    @Test public void theApplicationNamesOnlyTheLightModesThatItsCodecReallyMakes(){
        assertArrayEquals(new int[]{16,7,8,9,3,4},VoiceCompatibility.played(codec(3,4)));
        assertArrayEquals(new int[]{16,7,8,9,4},VoiceCompatibility.played(codec(4)));
        assertArrayEquals(new int[]{16,7,8,9,3},VoiceCompatibility.played(codec(3)));
        assertArrayEquals(new int[]{16,7,8,9},VoiceCompatibility.played(codec()));
        // A library that makes another frame under the same number, or reads its own frame differently, is not believed.
        assertArrayEquals(new int[]{16,7,8,9},VoiceCompatibility.played(new VoiceCompatibility.Codec(){
            public byte[] encode(short[] pcm,int mode){return new byte[7];}
            public short[] decode(byte[] data,int mode){return new short[320];}
        }));
        assertArrayEquals(new int[]{16,7,8,9},VoiceCompatibility.played(new VoiceCompatibility.Codec(){
            public byte[] encode(short[] pcm,int mode){return new byte[mode==3?4:6];}
            public short[] decode(byte[] data,int mode){return new short[160];}
        }));
        assertArrayEquals(new int[]{16,7,8,9},VoiceCompatibility.played(new VoiceCompatibility.Codec(){
            public byte[] encode(short[] pcm,int mode){return null;}
            public short[] decode(byte[] data,int mode){return null;}
        }));
        assertArrayEquals(new int[]{16,7,8,9},VoiceCompatibility.played(new VoiceCompatibility.Codec(){
            public byte[] encode(short[] pcm,int mode){return new byte[mode==3?4:6];}
            public short[] decode(byte[] data,int mode){return null;}
        }));
        // A native library that is not there at all.
        assertArrayEquals(new int[]{16,7,8,9},VoiceCompatibility.played(new VoiceCompatibility.Codec(){
            public byte[] encode(short[] pcm,int mode){throw new UnsatisfiedLinkError("exit_audio");}
            public short[] decode(byte[] data,int mode){throw new UnsatisfiedLinkError("exit_audio");}
        }));
    }
    @Test public void withoutTheNativeLibraryNoLightModeIsNamedAndNothingFails(){
        // The tests of this machine have no native library: the application then names what every application plays.
        assertArrayEquals(new int[]{16,7,8,9},VoiceCompatibility.played());
        assertArrayEquals(new int[]{16,7,8,9},VoiceCompatibility.played());
    }
    @Test public void everyNamedListIsOneThatTheStoreTakes(){
        // The store takes a list that has all four modes of every application, without a repeat.
        for(int[] named:new int[][]{VoiceCompatibility.played(codec(3,4)),VoiceCompatibility.played(codec(3)),VoiceCompatibility.played(codec())}){
            java.util.Set<Integer> seen=new java.util.HashSet<>();for(int mode:named)assertTrue(seen.add(mode));
            for(int mode:new int[]{16,7,8,9})assertTrue(seen.contains(mode));
            for(int mode:named)assertTrue(mode==16||mode==3||mode==4||mode==7||mode==8||mode==9);
        }
    }
}
