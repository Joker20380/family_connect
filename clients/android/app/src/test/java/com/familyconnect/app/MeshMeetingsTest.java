package com.familyconnect.app;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import org.junit.Test;
import static org.junit.Assert.*;

public class MeshMeetingsTest {
    private static final String HERE="{\"links\":[\"https://room.invalid/j/1/1\"]}",THERE="{\"links\":[\"https://room.invalid/j/2/2\"]}";
    /** As on the phone, what is damaged can be neither read nor written over. */
    private static final class Drawer implements MeshMeetings.Storage {
        byte[] content;boolean damaged,stuck;int writes;
        public byte[] read()throws IOException{if(damaged)throw new IOException();return content==null?null:content.clone();}
        public void write(byte[] raw)throws IOException{read();if(stuck)throw new IOException();content=raw.clone();writes++;}
        public void discard(){content=null;damaged=false;}
    }
    private final Drawer first=new Drawer(),second=new Drawer();
    private final MeshMeetings meetings=new MeshMeetings(first,second);
    private static String known(MeshMeetings meetings){return new String(meetings.known(),StandardCharsets.UTF_8);}

    @Test public void theNextStartKnowsWhatTheServerHasSaid(){
        assertEquals("",known(meetings));
        meetings.told(HERE);assertEquals(HERE,known(new MeshMeetings(first,second)));
        meetings.told(HERE);assertEquals("the same is not written again",1,first.writes);
        meetings.told(null);assertEquals("a session that has not heard anything changes nothing",HERE,known(meetings));
        meetings.told(new String(new char[5000]).replace('\0','x'));assertEquals(HERE,known(meetings));
        meetings.told(THERE);assertEquals(THERE,known(meetings));
        meetings.told("");assertEquals("the server waits nowhere any more","",known(meetings));
    }

    @Test public void aServerThatWasNotMetYetMayWaitWithTheOtherOne(){
        MeshMeetings other=new MeshMeetings(second,first);
        meetings.told(HERE);assertEquals(HERE,known(other));
        other.told("");assertEquals("it has said that it does not","",known(other));
        assertEquals(HERE,known(meetings));
        other.told(THERE);assertEquals(THERE,known(other));assertEquals(HERE,known(meetings));
    }

    @Test public void nothingIsStoredWhereNoServerHasAMeeting(){
        meetings.told("");new MeshMeetings(second,first).told("");
        assertNull(first.content);assertNull(second.content);
    }

    @Test public void aFaultOfTheStorageStopsNothingAndDoesNotLast(){
        meetings.told(HERE);
        first.damaged=true;assertEquals("",known(meetings));
        meetings.told(THERE);assertEquals(THERE,known(meetings));
        first.stuck=true;meetings.told(HERE);assertEquals("",known(meetings));
        first.stuck=false;meetings.told(HERE);assertEquals(HERE,known(meetings));
    }
}
