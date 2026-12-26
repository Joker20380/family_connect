package com.familyconnect.app;

import android.content.Context;
import android.content.SharedPreferences;
import android.util.AtomicFile;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.URL;
import javax.net.ssl.HttpsURLConnection;

/**
 * Keeps the public list of servers on the phone: the last one verified, and its sequence, so that an older list or
 * another list with the same sequence is refused later. The list is public and signed; the settings server where it
 * lies is the one of the load of the servers. A phone that has never fetched a list, or whose settings server does not
 * publish one yet, offers the two built-in servers and shows no error.
 */
final class ServerListStore {
    static final String ADDRESS="https://185.251.89.19:8443/status/servers.json";
    static final int LIMIT=16384;
    private static final Object LOCK=new Object();
    private static boolean loaded;
    private ServerListStore(){}

    private static SharedPreferences floor(Context context){return context.getSharedPreferences("server-list",Context.MODE_PRIVATE);}
    private static String digest(SharedPreferences saved){String value=saved.getString("digest",null);return value!=null&&value.matches("[0-9a-f]{64}")?value:null;}
    private static AtomicFile file(Context context){return new AtomicFile(new File(context.getNoBackupFilesDir(),"server-list.json"));}

    /** The saved list becomes the one offered. Any trouble leaves the built-in servers. Once per process. */
    static void load(Context context){
        synchronized(LOCK){
            if(loaded)return;loaded=true;
            try{take(context,file(context).readFully());}
            catch(Exception absent){/* No list yet, or not one this application may show: the built-in servers. */}
        }
    }

    /** A list as it was saved or fetched: offered when it is signed and not older than the last one; the floor rises with it. */
    private static ServerList take(Context context,byte[] raw)throws Exception{
        SharedPreferences saved=floor(context);long sequence=saved.getLong("sequence",0);
        ServerList listed=ServerList.verify(raw,ControlTrust.anchor(context),sequence,digest(saved));
        if(listed.sequence>sequence&&!saved.edit().putLong("sequence",listed.sequence).putString("digest",listed.digest).commit())throw new IOException("Floor not saved");
        ServerList.offer(listed);return listed;
    }

    /**
     * Asks the settings server for the list. True when the list the application offers has changed. Nothing fails loudly:
     * an error, an older list or a list signed with another key leaves the list of before.
     */
    static boolean refresh(Context context){
        byte[] raw;
        try{raw=fetch();}catch(Exception unavailable){return false;}
        synchronized(LOCK){
            load(context);ServerList before=ServerList.current();
            try{
                SharedPreferences saved=floor(context);
                // Judged against the floor before anything is written. The same list once more changes nothing.
                ServerList fetched=ServerList.verify(raw,ControlTrust.anchor(context),saved.getLong("sequence",0),digest(saved));
                if(fetched.digest.equals(before.digest))return false;
                AtomicFile file=file(context);FileOutputStream output=file.startWrite();
                try{output.write(raw);file.finishWrite(output);}catch(Exception failure){file.failWrite(output);throw failure;}
                take(context,raw);return true;
            }catch(Exception refused){ServerList.offer(before);return false;}
        }
    }

    private static byte[] fetch()throws IOException{
        HttpsURLConnection connection=(HttpsURLConnection)new URL(ADDRESS).openConnection();
        connection.setConnectTimeout(5000);connection.setReadTimeout(5000);connection.setInstanceFollowRedirects(false);connection.setUseCaches(false);
        try{
            if(connection.getResponseCode()!=200)throw new IOException("No list");
            ByteArrayOutputStream out=new ByteArrayOutputStream();byte[] buffer=new byte[1024];
            try(InputStream in=connection.getInputStream()){int n;while((n=in.read(buffer))!=-1){out.write(buffer,0,n);if(out.size()>LIMIT)throw new IOException("List too large");}}
            return out.toByteArray();
        }finally{connection.disconnect();}
    }
}
