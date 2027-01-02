package com.familyconnect.app;
import org.junit.Test;
import static org.junit.Assert.*;
public class ChatCarrierPaceTest {
    @Test public void aDayInTheBackgroundIsAnEntryEachHalfHourNotEachLook(){
        ChatCarrierPace pace=new ChatCarrierPace();
        int entries=0;
        for(long now=0;now<86_400_000L;now+=15_000){if(pace.begin(now,false)){entries++;pace.worked();}}
        assertEquals(48,entries);
    }
    @Test public void entriesThatBringNothingComeLessOftenUpToSixHours(){
        ChatCarrierPace pace=new ChatCarrierPace();
        long last=-1,gap=0;int entries=0;
        for(long now=0;now<86_400_000L;now+=15_000){
            if(!pace.begin(now,false))continue;
            if(last>=0){assertTrue(now-last>=gap);gap=now-last;}
            last=now;entries++;
        }
        assertTrue(entries<=8);
        assertTrue(gap<=ChatCarrierPace.GAP_MOST+15_000);
        pace.worked();
        assertFalse(pace.begin(last+ChatCarrierPace.GAP_AWAY-1,false));
        assertTrue(pace.begin(last+ChatCarrierPace.GAP_AWAY,false));
    }
    @Test public void onScreenTheWaitIsShorterAndSendingDoesNotWait(){
        ChatCarrierPace pace=new ChatCarrierPace();
        assertTrue(pace.begin(0,true));pace.worked();
        assertFalse(pace.begin(ChatCarrierPace.GAP_SEEN-1,true));
        assertFalse(pace.begin(ChatCarrierPace.GAP_SEEN,false));
        assertTrue(pace.begin(ChatCarrierPace.GAP_SEEN,true));pace.worked();
        long now=ChatCarrierPace.GAP_SEEN+1000;
        assertFalse(pace.begin(now,true));
        pace.urge();
        assertTrue(pace.begin(now,true));pace.worked();
        assertFalse(pace.begin(now+1000,true));
    }
    @Test public void aStayEndsOnlyInTheBackground(){
        ChatCarrierPace pace=new ChatCarrierPace();
        assertFalse(pace.over(0,false));
        assertTrue(pace.begin(0,false));
        assertFalse(pace.over(ChatCarrierPace.STAY-1,false));
        assertTrue(pace.over(ChatCarrierPace.STAY,false));
        assertFalse(pace.over(ChatCarrierPace.STAY*100,true));
    }
}
