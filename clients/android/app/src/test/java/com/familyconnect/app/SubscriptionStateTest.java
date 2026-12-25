package com.familyconnect.app;

import com.google.gson.JsonNull;
import com.google.gson.JsonObject;
import com.google.gson.JsonParser;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import org.junit.Test;
import static com.familyconnect.app.SubscriptionState.Kind.*;
import static org.junit.Assert.*;

public class SubscriptionStateTest {
    private static final ZoneId MOSCOW=ZoneId.of("Europe/Moscow");
    private static final long DAY=86400,NOW=at(24,22,30);

    private static long at(int day,int hour,int minute){return ZonedDateTime.of(2026,12,day,hour,minute,0,0,MOSCOW).toEpochSecond();}
    private static JsonObject view(String state,long start,long paid,long grace,long entitled){
        JsonObject saved=new JsonObject(),view=new JsonObject();saved.addProperty("effective_state",state);saved.addProperty("period_start",start);saved.addProperty("paid_until",paid);saved.addProperty("grace_until",grace);
        if(entitled>0)saved.addProperty("entitlement_until",entitled);else saved.add("entitlement_until",JsonNull.INSTANCE);saved.addProperty("updated_at",NOW-3*DAY);
        view.addProperty("cohort",true);view.add("snapshot",saved);view.addProperty("confirmed_at",NOW-600);return view;
    }
    private static SubscriptionState of(JsonObject view){return SubscriptionState.of(view,MOSCOW,NOW);}

    @Test public void whatIsNotKnownIsNeverCalledPaid(){
        JsonObject nothing=new JsonObject();nothing.add("snapshot",JsonNull.INSTANCE);
        for(JsonObject view:new JsonObject[]{new JsonObject(),nothing,view("paid",NOW-DAY,NOW+DAY,NOW+2*DAY,NOW+DAY),view("active",NOW-DAY,NOW+DAY,NOW+2*DAY,0),
            JsonParser.parseString("{\"snapshot\":{\"effective_state\":\"active\",\"entitlement_until\":\"soon\"}}").getAsJsonObject(),JsonParser.parseString("{\"snapshot\":7}").getAsJsonObject()}){
            SubscriptionState state=of(view);assertEquals(view.toString(),UNKNOWN,state.kind);assertEquals(0,state.until);assertEquals(0,state.days);assertEquals(-1,state.left,0);assertFalse(state.asks());
        }
    }
    @Test public void daysAreCountedByMidnightsOfThePhone(){
        for(long[] pair:new long[][]{{at(24,23,59),0},{at(25,0,0),1},{at(25,23,59),1},{at(26,0,1),2},{at(31,12,0),7}}){
            SubscriptionState state=of(view("active",NOW-DAY,pair[0],pair[0]+DAY,pair[0]));assertEquals(ACTIVE,state.kind);assertEquals(pair[0],state.until);assertEquals("until "+pair[0],pair[1],state.days);
        }
        // The same moment belongs to different days in different places.
        JsonObject view=view("active",NOW-DAY,at(25,1,0),at(26,1,0),at(25,1,0));assertEquals(1,of(view).days);assertEquals(0,SubscriptionState.of(view,ZoneId.of("Europe/Paris"),NOW).days);
    }
    @Test public void theLineShowsThePartOfThePeriodThatIsLeft(){
        SubscriptionState active=of(view("active",NOW-10*DAY,NOW+30*DAY,NOW+33*DAY,NOW+30*DAY));assertEquals(.75,active.left,1e-9);assertFalse(active.asks());assertFalse(active.slow);assertEquals(NOW-600,active.confirmed);
        SubscriptionState trial=of(view("trial",NOW-2*DAY,NOW+2*DAY,NOW+2*DAY,NOW+2*DAY));assertEquals(TRIAL,trial.kind);assertEquals(.5,trial.left,1e-9);
        // The days of grace begin when the paid period ends.
        SubscriptionState grace=of(view("grace",NOW-40*DAY,NOW-DAY,NOW+2*DAY,NOW+2*DAY));assertEquals(GRACE,grace.kind);assertEquals(NOW-DAY,grace.paid);assertEquals(2/3.0,grace.left,1e-9);assertTrue(grace.asks());
        assertEquals("Nothing is drawn without a beginning",-1,of(view("active",0,NOW+DAY,NOW+DAY,NOW+DAY)).left,0);assertEquals("Not more than everything",1,of(view("active",NOW+3600,NOW+DAY,NOW+DAY,NOW+DAY)).left,0);
    }
    @Test public void aDayThatHasComeIsNotCalledAnEndOfTheAccess(){
        SubscriptionState state=of(view("active",NOW-31*DAY,NOW,NOW+3*DAY,NOW));assertEquals("Nothing is known yet about a renewal",ELAPSED,state.kind);assertEquals(0,state.left,0);assertFalse(state.asks());
    }
    @Test public void theEndAndTheStopOfTheAccessAreDifferentThings(){
        SubscriptionState expired=of(view("expired",NOW-40*DAY,NOW-9*DAY,NOW-6*DAY,0));assertEquals(EXPIRED,expired.kind);assertEquals("With the days of grace",NOW-6*DAY,expired.until);assertTrue(expired.asks());
        assertEquals(NOW-9*DAY,of(view("expired",NOW-40*DAY,NOW-9*DAY,0,0)).until);
        SubscriptionState revoked=of(view("revoked",NOW-4*DAY,NOW+9*DAY,NOW+9*DAY,0));assertEquals(REVOKED,revoked.kind);assertEquals("When it was stopped",NOW-3*DAY,revoked.until);assertTrue(revoked.asks());
    }
    @Test public void aDeviceOutsideTheTestHasNothingToRenew(){
        JsonObject view=new JsonObject();view.addProperty("cohort",false);view.add("snapshot",JsonNull.INSTANCE);view.addProperty("confirmed_at",NOW-60);
        SubscriptionState state=of(view);assertEquals(OUTSIDE,state.kind);assertEquals(NOW-60,state.confirmed);assertFalse(state.asks());
    }
    @Test public void aSlowClockCountsNoDays(){
        JsonObject view=view("active",NOW-DAY,NOW+30*DAY,NOW+33*DAY,NOW+30*DAY);view.addProperty("confirmed_at",NOW+600);
        SubscriptionState state=of(view);assertTrue(state.slow);assertEquals(ACTIVE,state.kind);assertEquals(0,state.days);assertEquals(-1,state.left,0);
    }
}
