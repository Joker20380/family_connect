package com.familyconnect.app;

final class GatewayPicker {
    private GatewayPicker(){}

    static boolean manual(String transport){return "awg".equals(transport)||"tcp".equals(transport)||"telemost".equals(transport);}

    static String[] targets(String transport){
        java.util.List<String> targets=new java.util.ArrayList<>();
        targets.addAll(ControlFriendsCatalog.GATEWAYS);
        return targets.toArray(new String[0]);
    }

    /** MESH goes on through the other server when the chosen one does not answer, so the phone needs the settings of both. */
    static String[] readinessTargets(String target,String transport){
        return ("telemost".equals(transport)||"auto".equals(transport))&&meshSupported(target)
            ?new String[]{RestrictedGateway.PRIMARY,RestrictedGateway.SECONDARY}:new String[]{RestrictedGateway.PRIMARY};
    }

    /** «Россия» was offered until beta132. Nobody can connect to it any more, so a saved choice of it becomes Amsterdam. */
    static boolean retired(String country){return "ru".equals(country);}

    static String target(String country,String gateway,String transport){
        if(ControlFriendsCatalog.explicit(country))return country;
        return ControlFriendsCatalog.explicit(gateway)?gateway:"nl-amsterdam-1";
    }

    /** Name of a server for the screen. */
    static int label(String target){return "nl-amsterdam-1".equals(target)?R.string.gateway_amsterdam_1:"nl-amsterdam-2".equals(target)?R.string.gateway_amsterdam_2:"ru".equals(target)?R.string.gateway_russia:R.string.gateway_assigned;}
    static int country(String target){return "ru".equals(target)?R.string.gateway_russia:R.string.gateway_netherlands;}

    static boolean meshSupported(String target){return target==null||"nl".equals(target)||ControlFriendsCatalog.explicit(target);}
    static boolean available(String target,String transport){return !"telemost".equals(transport)||meshSupported(target);}
}
