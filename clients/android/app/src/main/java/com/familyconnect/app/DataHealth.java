package com.familyconnect.app;

import java.util.List;

/** Decides when to repeat the bounded download and what its results say about the VPN. */
final class DataHealth {
    static final long REPEAT_MS=600000,NETWORK_REPEAT_MS=60000;
    enum Verdict { HEALTHY, STALLED, INCONCLUSIVE }
    private static final String OWN="https://185.251.89.19:8443/downloads/FamilyConnect-Test-";
    private static final String CDNJS="https://cdnjs.cloudflare.com/ajax/libs/jquery/3.7.1/jquery.min.js";
    private static final String JSDELIVR="https://cdn.jsdelivr.net/npm/jquery@3.7.1/dist/jquery.min.js";

    private boolean wanted=true,failureSeen;
    private long startedAt=Long.MIN_VALUE,notBefore=Long.MIN_VALUE;

    /** Unrelated operators of public files that never change; the published APK is the project's own one. */
    static List<String> addresses(String gateway,String version){
        String own=OWN+version+".apk";
        // Filters in Russia freeze some foreign networks too, so behind that gateway the own server decides first.
        return "ru".equals(gateway)?List.of(own,JSDELIVR,DataTransferProbe.RESOURCE):List.of(CDNJS,own,DataTransferProbe.RESOURCE);
    }
    /** One finished transfer proves the route; two independent freezes are needed against it. */
    static Verdict verdict(List<DataTransferProbe.Result> results){
        int frozen=0;
        for(DataTransferProbe.Result result:results){
            if(result.outcome==DataTransferProbe.Outcome.COMPLETE)return Verdict.HEALTHY;
            if(result.frozen)frozen++;
        }
        return frozen>=2?Verdict.STALLED:Verdict.INCONCLUSIVE;
    }
    /** Another address helps only while this one failed by itself and the route is still the same. */
    static boolean undecided(List<DataTransferProbe.Result> results){
        if(verdict(results)!=Verdict.INCONCLUSIVE)return false;
        if(results.isEmpty())return true;
        DataTransferProbe.Outcome last=results.get(results.size()-1).outcome;
        return last==DataTransferProbe.Outcome.INCOMPLETE||last==DataTransferProbe.Outcome.UNAVAILABLE;
    }

    /** Claims the next check: one after connecting, later only on suspicion and not more often than REPEAT_MS. */
    synchronized boolean begin(long now){
        if(!wanted||now<notBefore)return false;
        wanted=false;startedAt=now;notBefore=now+REPEAT_MS;return true;
    }
    /** Nothing was downloaded, so the same check may start at the next opportunity. */
    synchronized void postpone(){wanted=true;notBefore=Long.MIN_VALUE;}
    synchronized void suspect(){wanted=true;}
    /** The native engine keeps its first cause, so the same code is one suspicion and not a new one each time. */
    synchronized void failure(ConnectionAttempts.Code code){if(code!=ConnectionAttempts.Code.NONE&&!failureSeen){failureSeen=true;wanted=true;}}
    /** Another network is another route. The pause only keeps a flapping network from repeating the download. */
    synchronized void networkChanged(){
        wanted=true;failureSeen=false;
        if(startedAt!=Long.MIN_VALUE)notBefore=Math.min(notBefore,startedAt+NETWORK_REPEAT_MS);
    }
    /** A frozen route is checked again so that a warning disappears after recovery. */
    synchronized void finish(Verdict verdict){if(verdict==Verdict.STALLED)wanted=true;}
}
