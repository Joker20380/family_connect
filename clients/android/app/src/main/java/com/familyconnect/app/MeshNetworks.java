package com.familyconnect.app;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * The networks where lately nothing but MESH got through. Auto begins with MESH there instead of waiting for AWG and TCP
 * again. The phone keeps only hashes made with a number of its own: they tell nobody where it has been.
 */
final class MeshNetworks {
    /** After that AWG and TCP get their full turn in such a network again. The checks beside MESH ask only TCP. */
    static final long KEEP_MS=12*3600000L;
    static final int LIMIT=8;
    private static final class Entry {
        final long since;
        /** TCP connected here and then froze, so its answer to a short question promises nothing. */
        final boolean freezes;
        Entry(long since,boolean freezes) { this.since=since;this.freezes=freezes; }
    }
    private final Map<String,Entry> entries=new LinkedHashMap<>();

    /** A damaged list is an empty one: the worst that follows is one slow start. */
    static MeshNetworks decode(String saved) {
        MeshNetworks result=new MeshNetworks();
        if(saved==null)return result;
        for(String item:saved.split(" ")) {
            String[] parts=item.split(":",-1);
            if(parts.length!=3||!parts[0].matches("[0-9a-f]{32}")||!parts[1].matches("[0-9]{1,15}")||!parts[2].matches("[01]"))continue;
            result.put(parts[0],new Entry(Long.parseLong(parts[1]),parts[2].equals("1")));
        }
        return result;
    }
    String encode() {
        StringBuilder result=new StringBuilder();
        entries.forEach((name,entry)->result.append(result.length()==0?"":" ").append(name).append(':').append(entry.since).append(':').append(entry.freezes?1:0));
        return result.toString();
    }
    private Entry valid(String network,long now) {
        Entry entry=network==null?null:entries.get(network);
        return entry!=null&&now>=entry.since&&now-entry.since<KEEP_MS?entry:null;
    }
    boolean holds(String network,long now) { return valid(network,now)!=null; }
    boolean freezes(String network,long now) { Entry entry=valid(network,now);return entry!=null&&entry.freezes; }
    void add(String network,long now,boolean freezes) { entries.remove(network);put(network,new Entry(now,freezes)); }
    boolean remove(String network) { return entries.remove(network)!=null; }
    private void put(String network,Entry entry) {
        entries.put(network,entry);
        for(Iterator<String> oldest=entries.keySet().iterator();entries.size()>LIMIT;) { oldest.next();oldest.remove(); }
    }

    /** The name of a network from the signs that Android tells without a permission. Without a sign it has no name. */
    static String name(String phone,List<String> signs) {
        if(signs.isEmpty())return null;
        try {
            byte[] hash=MessageDigest.getInstance("SHA-256").digest((phone+"\n"+String.join("\n",signs)).getBytes(StandardCharsets.UTF_8));
            StringBuilder result=new StringBuilder();
            for(int index=0;index<16;index++)result.append(String.format(java.util.Locale.ROOT,"%02x",hash[index]));
            return result.toString();
        } catch(java.security.NoSuchAlgorithmException impossible) { return null; }
    }
}
