package com.familyconnect.app;

import com.google.gson.JsonObject;

final class AwgNetworkObservation {
    static void attach(JsonObject sample,boolean ownVpn,boolean stable,int physicalMask,long wall,long monotonic){
        sample.addProperty("physical_network_observed_at_ms",wall);
        sample.addProperty("physical_network_elapsed_realtime_ms",monotonic);
        String kind=physicalMask==1?"WIFI":physicalMask==2?"CELLULAR":physicalMask==4?"ETHERNET":"UNKNOWN";
        boolean observed=ownVpn&&stable&&!kind.equals("UNKNOWN");
        sample.addProperty("physical_network_class",observed?kind:"UNKNOWN");
        sample.addProperty("physical_network_status",observed?"OBSERVED":"UNKNOWN");
        sample.addProperty("physical_network_source",observed?"VPN_CAPABILITIES":"UNKNOWN");
    }
}
