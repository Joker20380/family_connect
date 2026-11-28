package com.familyconnect.appprobe;

import android.app.Activity;
import android.os.Bundle;
import android.os.Process;
import android.net.ConnectivityManager;
import android.net.NetworkCapabilities;
import android.net.Network;
import android.net.LinkProperties;
import java.io.File;
import java.io.FileOutputStream;
import java.net.InetAddress;
import java.net.URL;
import java.security.KeyStore;
import java.security.cert.CertificateFactory;
import javax.net.ssl.HttpsURLConnection;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;
import org.json.JSONArray;
import org.json.JSONObject;

public final class ProbeActivity extends Activity {
    private JSONObject fault(Exception failure)throws Exception{
        JSONObject value=new JSONObject().put("category",failure.getClass().getSimpleName());
        Throwable cause=failure;
        for(int depth=0;cause!=null&&depth<5;depth++,cause=cause.getCause()){
            if(cause instanceof android.system.ErrnoException)value.put("errno",((android.system.ErrnoException)cause).errno);
            String message=cause.getMessage();
            if(message!=null)for(String code:new String[]{"ENETUNREACH","EHOSTUNREACH","ECONNREFUSED","EPERM","EACCES","EBADF","ETIMEDOUT"})
                if(message.contains(code))value.put("native_category",code);
        }
        return value;
    }
    private JSONObject networks(ConnectivityManager manager)throws Exception{
        JSONObject value=new JSONObject();
        Network active=manager.getActiveNetwork();
        value.put("active",active==null?JSONObject.NULL:active.toString());
        JSONArray available=new JSONArray();
        for(Network candidate:manager.getAllNetworks()){
            JSONObject item=new JSONObject().put("net_id",candidate.toString()).put("handle",candidate.getNetworkHandle());
            NetworkCapabilities capabilities=manager.getNetworkCapabilities(candidate);
            item.put("vpn",capabilities!=null&&capabilities.hasTransport(NetworkCapabilities.TRANSPORT_VPN));
            LinkProperties properties=manager.getLinkProperties(candidate);
            if(properties!=null){
                JSONArray servers=new JSONArray();
                for(InetAddress server:properties.getDnsServers())servers.put(server.getHostAddress());
                item.put("interface",properties.getInterfaceName()).put("dns_servers",servers);
                item.put("routes",properties.getRoutes().toString()).put("addresses",properties.getLinkAddresses().toString());
                if(android.os.Build.VERSION.SDK_INT>=28){
                    item.put("private_dns_active",properties.isPrivateDnsActive());
                    item.put("private_dns_name",properties.getPrivateDnsServerName()==null?JSONObject.NULL:properties.getPrivateDnsServerName());
                }
            }
            available.put(item);
        }
        return value.put("available",available).put("elapsed_ms",android.os.SystemClock.elapsedRealtime());
    }

    @Override public void onCreate(Bundle state){
        super.onCreate(state);
        String nonce=getIntent().getStringExtra("nonce");
        if(nonce==null||!nonce.matches("[a-f0-9-]{36}")||!(android.os.Build.FINGERPRINT.contains("generic")||android.os.Build.MODEL.contains("sdk"))){finish();return;}
        new Thread(()->{
            JSONObject result=new JSONObject();
            try{
                result.put("nonce",nonce).put("uid",Process.myUid()).put("package",getPackageName());
                ConnectivityManager manager=getSystemService(ConnectivityManager.class);
                NetworkCapabilities network=manager.getNetworkCapabilities(manager.getActiveNetwork());
                result.put("vpn_capability",network!=null&&network.hasTransport(NetworkCapabilities.TRANSPORT_VPN));
                result.put("network_before_dns",networks(manager));
                JSONArray dns=new JSONArray();
                long dnsStarted=android.os.SystemClock.elapsedRealtime();
                java.util.concurrent.ExecutorService resolver=java.util.concurrent.Executors.newSingleThreadExecutor();
                String query=nonce+".routing.test";result.put("dns_query",query);
                java.util.concurrent.Future<InetAddress[]> lookup=resolver.submit(()->InetAddress.getAllByName(query));
                try{for(InetAddress address:lookup.get(8,java.util.concurrent.TimeUnit.SECONDS))dns.put(address.getHostAddress());result.put("dns",dns);}
                catch(Exception failure){result.put("dns_error",failure.getClass().getSimpleName()).put("dns_fault",fault(failure));if(failure.getCause()!=null)result.put("dns_cause",failure.getCause().getClass().getSimpleName());}
                finally{lookup.cancel(true);resolver.shutdownNow();}
                result.put("dns_elapsed_ms",android.os.SystemClock.elapsedRealtime()-dnsStarted);
                result.put("network_after_dns",networks(manager));
                KeyStore trust=KeyStore.getInstance(KeyStore.getDefaultType());trust.load(null);
                try(var certificate=getAssets().open("routing-ca.pem")){trust.setCertificateEntry("fixture",CertificateFactory.getInstance("X.509").generateCertificate(certificate));}
                TrustManagerFactory factory=TrustManagerFactory.getInstance(TrustManagerFactory.getDefaultAlgorithm());factory.init(trust);
                SSLContext tls=SSLContext.getInstance("TLS");tls.init(null,factory.getTrustManagers(),null);
                for(String family:new String[]{"ipv4","ipv6"}){
                    HttpsURLConnection connection=null;
                    try{
                        URL url=new URL("https://"+(family.equals("ipv4")?"10.0.2.2":"[fd79:fc::1]")+":51904/"+nonce);
                        connection=(HttpsURLConnection)url.openConnection();connection.setSSLSocketFactory(tls.getSocketFactory());connection.setConnectTimeout(4000);connection.setReadTimeout(4000);
                        try(var body=connection.getInputStream()){
                            java.io.ByteArrayOutputStream bytes=new java.io.ByteArrayOutputStream();byte[] buffer=new byte[256];int count;
                            while((count=body.read(buffer))!=-1){if(bytes.size()+count>1024)throw new java.io.IOException("RESPONSE_LIMIT");bytes.write(buffer,0,count);}
                            result.put(family,bytes.toString("UTF-8"));
                            result.put(family+"_tls",connection.getCipherSuite());
                        }
                    }catch(Exception failure){result.put(family+"_error",failure.getClass().getSimpleName()).put(family+"_fault",fault(failure));}
                    finally{if(connection!=null)connection.disconnect();}
                }
            }catch(Exception failure){try{result.put("setup_error",failure.getClass().getSimpleName());}catch(Exception ignored){}}
            try{
                File pending=new File(getFilesDir(),"routing-result.pending");
                try(FileOutputStream output=new FileOutputStream(pending)){output.write(result.toString().getBytes(java.nio.charset.StandardCharsets.UTF_8));output.getFD().sync();}
                java.nio.file.Files.move(pending.toPath(),new File(getFilesDir(),"routing-result.json").toPath(),java.nio.file.StandardCopyOption.ATOMIC_MOVE,java.nio.file.StandardCopyOption.REPLACE_EXISTING);
            }
            catch(Exception ignored){}
            runOnUiThread(this::finish);
        },"routing-probe").start();
    }
}
