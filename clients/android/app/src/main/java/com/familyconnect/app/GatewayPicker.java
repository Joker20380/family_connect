package com.familyconnect.app;

import android.content.Context;
import java.util.Locale;

/** The servers a person may choose: the signed list when the application has one, the two built-in servers before that. */
final class GatewayPicker {
    private GatewayPicker(){}

    static boolean manual(String transport){return "awg".equals(transport)||"tcp".equals(transport)||"telemost".equals(transport);}

    static String[] targets(String transport){return ServerList.current().idents();}

    /** MESH goes on through the other server when the chosen one does not answer, so the phone needs the settings of both. */
    static String[] readinessTargets(String target,String transport){
        return ("telemost".equals(transport)||"auto".equals(transport))&&meshSupported(target)
            ?new String[]{RestrictedGateway.PRIMARY,RestrictedGateway.SECONDARY}:new String[]{RestrictedGateway.PRIMARY};
    }

    /**
     * «Россия» was offered until beta132, and a server of the list may be taken out of it. Nobody can connect to such a
     * server any more, so a saved choice of it becomes the first server of the list.
     */
    static boolean retired(String country){return "ru".equals(country)||ServerList.ident(country)&&ServerList.current().find(country)==null;}

    static String target(String country,String gateway,String transport){
        ServerList list=ServerList.current();
        if(list.find(country)!=null)return country;
        return list.find(gateway)!=null?gateway:list.servers.get(0).ident;
    }

    /** Name of one of the two built-in servers for the screen; {@link #name} knows the servers of the list too. */
    static int label(String target){return "nl-amsterdam-1".equals(target)?R.string.gateway_amsterdam_1:"nl-amsterdam-2".equals(target)?R.string.gateway_amsterdam_2:"ru".equals(target)?R.string.gateway_russia:R.string.gateway_assigned;}
    static int country(String target){return "ru".equals(target)?R.string.gateway_russia:R.string.gateway_netherlands;}

    static boolean russian(Context context){return context.getResources().getConfiguration().getLocales().get(0).getLanguage().equals("ru");}
    /** Name of a server for the screen, in the language of the screen: from the list, or from the resources for a server that is not in it. */
    static String name(Context context,String target){
        ServerList.Server server=ServerList.current().find(target);
        return server==null?context.getString(label(target)):server.name(russian(context));
    }
    /** The country of a server for the screen: the two built-in servers keep their resource, the country of a server of the list is named by Android. */
    static String place(Context context,String target){
        ServerList.Server server=ServerList.current().find(target);
        if(server==null||ControlFriendsCatalog.explicit(target))return context.getString(country(target));
        String code=server.country.toUpperCase(Locale.ROOT),shown=Locale.forLanguageTag("und-"+code).getDisplayCountry(context.getResources().getConfiguration().getLocales().get(0));
        return shown.isEmpty()?code:shown;
    }

    /** MESH is a pair of the two built-in servers: a server of the list has AWG, TCP and «Авто» but no MESH yet. */
    static boolean meshSupported(String target){return target==null||"nl".equals(target)||ControlFriendsCatalog.explicit(target);}
    static boolean available(String target,String transport){return !"telemost".equals(transport)||meshSupported(target);}
}
