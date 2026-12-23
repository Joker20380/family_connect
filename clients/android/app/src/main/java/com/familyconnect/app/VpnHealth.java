package com.familyconnect.app;
import android.content.Context;
import android.net.*;
import java.net.*;
import java.security.SecureRandom;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
/** DNS reachability through this VPN only; never falls back to a physical network. */
final class VpnHealth {
    private final ConnectivityManager manager;
    private volatile DatagramSocket active;
    private volatile boolean cancelled;
    interface CarrierProbe { String query(String encoded,int budgetMillis); }
    private final CarrierProbe carrier;
    VpnHealth(Context context){this(context,null);}
    VpnHealth(Context context,CarrierProbe carrier){manager=context.getSystemService(ConnectivityManager.class);this.carrier=carrier;}
    synchronized void cancel(){cancelled=true;if(active!=null)active.close();}
    private synchronized boolean own(DatagramSocket socket){if(cancelled){socket.close();return false;}active=socket;return true;}
    static byte[] query(int id,String label){
        byte[] name=(label+".example.com").getBytes(StandardCharsets.US_ASCII);
        java.io.ByteArrayOutputStream out=new java.io.ByteArrayOutputStream();
        byte[] header={(byte)(id>>8),(byte)id,1,0,0,1,0,0,0,0,0,0};out.write(header,0,12);
        for(String part:new String(name,StandardCharsets.US_ASCII).split("\\.")){byte[] b=part.getBytes(StandardCharsets.US_ASCII);out.write(b.length);out.write(b,0,b.length);}
        out.write(0);out.write(0);out.write(1);out.write(0);out.write(1);return out.toByteArray();
    }
    static boolean valid(byte[] query,byte[] reply,int length){
        if(length<query.length||length>reply.length||reply[0]!=query[0]||reply[1]!=query[1])return false;
        int flags=(reply[2]&255)*256+(reply[3]&255),rcode=flags&15;
        if((flags&0xfa00)!=0x8000||(rcode!=0&&rcode!=3)||reply[4]!=0||reply[5]!=1)return false;
        return Arrays.equals(Arrays.copyOfRange(query,12,query.length),Arrays.copyOfRange(reply,12,query.length));
    }
    Network find(String source){
        for(Network n:manager.getAllNetworks()){
            NetworkCapabilities c=manager.getNetworkCapabilities(n);LinkProperties p=manager.getLinkProperties(n);
            if(c==null||!c.hasTransport(NetworkCapabilities.TRANSPORT_VPN)||p==null)continue;
            for(LinkAddress a:p.getLinkAddresses())if(a.getAddress().getHostAddress().equals(source))return n;
        }return null;
    }
    boolean check(String source){
        return check(source,android.os.SystemClock.elapsedRealtime()+5000,2500);
    }
    /**
     * The start of a connection. A question that leaves while Android still replaces the interface is lost, and waiting
     * for its answer alone made a working tunnel look unfinished for two and a half seconds. Here it is soon repeated.
     */
    boolean check(String source,long deadline){return check(source,deadline,250);}
    private boolean check(String source,long deadline,long wait){
        if(carrier!=null){
            if(cancelled||android.os.SystemClock.elapsedRealtime()>=deadline)return false;
            byte[] request=query(new SecureRandom().nextInt(65536),"fc-"+java.util.UUID.randomUUID().toString().replace("-",""));
            try{
                int remaining=(int)Math.max(1,Math.min(2500,deadline-android.os.SystemClock.elapsedRealtime()));
                String encoded=carrier.query(android.util.Base64.encodeToString(request,android.util.Base64.NO_WRAP),remaining);
                if(encoded==null||encoded.length()>2048||cancelled||android.os.SystemClock.elapsedRealtime()>deadline)return false;
                byte[] answer=android.util.Base64.decode(encoded,android.util.Base64.NO_WRAP);
                return valid(request,answer,answer.length);
            }catch(Exception unavailable){return false;}
        }
        Network network=find(source);if(network==null||cancelled)return false;
        for(String target:new String[]{"1.1.1.1","9.9.9.9"}){
            if(cancelled||android.os.SystemClock.elapsedRealtime()>=deadline)return false;
            try(DatagramSocket socket=new DatagramSocket(null)){
                if(!own(socket))return false;
                network.bindSocket(socket);socket.bind(new InetSocketAddress(InetAddress.getByName(source),0));
                socket.connect(InetAddress.getByName(target),53);
                byte[] q=query(new SecureRandom().nextInt(65536),"fc-"+java.util.UUID.randomUUID().toString().replace("-",""));
                long until=Math.min(deadline,android.os.SystemClock.elapsedRealtime()+2500);
                if(answered(socket,q,until,wait)&&!cancelled&&network.equals(find(source)))return true;
            }catch(Exception ignored){}finally{active=null;}
        }return false;
    }
    /** An answer to any of the repetitions counts: on a slow link it comes after the next one has left. */
    private static boolean answered(DatagramSocket socket,byte[] question,long until,long wait)throws java.io.IOException{
        byte[] bytes=new byte[1232];
        for(long left;(left=until-android.os.SystemClock.elapsedRealtime())>0;wait*=2){
            socket.send(new DatagramPacket(question,question.length));
            socket.setSoTimeout((int)Math.min(wait,left));
            DatagramPacket reply=new DatagramPacket(bytes,bytes.length);
            try{socket.receive(reply);return valid(question,bytes,reply.getLength());}catch(SocketTimeoutException silent){}
        }
        return false;
    }
}
