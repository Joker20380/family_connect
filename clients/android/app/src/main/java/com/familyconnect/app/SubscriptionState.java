package com.familyconnect.app;

import com.google.gson.JsonObject;
import java.time.ZoneId;
import java.time.temporal.ChronoUnit;

/** What the last answer of the service means today. It only reads what is saved: it opens and closes nothing. */
final class SubscriptionState {
    /** OUTSIDE: the device takes no part in the paid test. ELAPSED: the day has come, and nothing is known yet about a renewal. */
    enum Kind { UNKNOWN, OUTSIDE, ACTIVE, TRIAL, GRACE, ELAPSED, EXPIRED, REVOKED }
    final Kind kind;
    /** Seconds since 1970, or 0 when it is not known. until: the end of the access or of the last period. paid: the end of the period that was paid for. confirmed: when the service has answered. */
    final long until,paid,confirmed;
    /** How many midnights are left until the last day. */
    final int days;
    /** The part of the period that is still ahead, from 0 to 1, or -1 when it cannot be told. */
    final double left;
    /** The clock of the phone is behind the last answer, so no days can be counted with it. */
    final boolean slow;
    private SubscriptionState(Kind kind,long until,long paid,long confirmed,int days,double left,boolean slow){this.kind=kind;this.until=until;this.paid=paid;this.confirmed=confirmed;this.days=days;this.left=left;this.slow=slow;}

    /** view: the saved answer, as {@link SubscriptionPresentation} reads it. Anything that cannot be understood counts as unknown. */
    static SubscriptionState of(JsonObject view,ZoneId zone,long now){
        try{
            long confirmed=number(view,"confirmed_at");boolean slow=confirmed>0&&now<confirmed;
            if(view.has("cohort")&&!view.get("cohort").getAsBoolean())return new SubscriptionState(Kind.OUTSIDE,0,0,confirmed,0,-1,slow);
            if(!view.has("snapshot")||view.get("snapshot").isJsonNull())return new SubscriptionState(Kind.UNKNOWN,0,0,confirmed,0,-1,slow);
            JsonObject saved=view.getAsJsonObject("snapshot");long paid=number(saved,"paid_until"),grace=number(saved,"grace_until"),entitled=number(saved,"entitlement_until");
            Kind kind;
            switch(saved.get("effective_state").getAsString()){
                case "active":kind=Kind.ACTIVE;break;
                case "trial":kind=Kind.TRIAL;break;
                case "grace":kind=Kind.GRACE;break;
                case "expired":return new SubscriptionState(Kind.EXPIRED,grace>0?grace:paid,paid,confirmed,0,0,slow);
                case "revoked":return new SubscriptionState(Kind.REVOKED,number(saved,"updated_at"),paid,confirmed,0,0,slow);
                default:throw new IllegalArgumentException("Invalid subscription state");
            }
            if(entitled<=0)throw new IllegalArgumentException("Access without an end");
            if(slow)return new SubscriptionState(kind,entitled,paid,confirmed,0,-1,true);
            if(now>=entitled)return new SubscriptionState(Kind.ELAPSED,entitled,paid,confirmed,0,0,false);
            // The days of grace begin when the paid period ends.
            long from=kind==Kind.GRACE?paid:number(saved,"period_start");
            return new SubscriptionState(kind,entitled,paid,confirmed,(int)ChronoUnit.DAYS.between(Moments.date(now,zone),Moments.date(entitled,zone)),from>0&&from<entitled?Math.min(1,(entitled-now)/(double)(entitled-from)):-1,false);
        }catch(RuntimeException invalid){return new SubscriptionState(Kind.UNKNOWN,0,0,0,0,-1,false);}
    }
    private static long number(JsonObject from,String name){return from.has(name)&&!from.get(name).isJsonNull()?from.get(name).getAsLong():0;}
    /** The person has to do something about it. */
    boolean asks(){return kind==Kind.GRACE||kind==Kind.EXPIRED||kind==Kind.REVOKED;}
}
