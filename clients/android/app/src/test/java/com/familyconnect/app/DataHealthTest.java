package com.familyconnect.app;

import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.InetAddress;
import java.net.ServerSocket;
import java.net.Socket;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.security.cert.Certificate;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import javax.net.ssl.HttpsURLConnection;
import org.junit.Test;
import com.familyconnect.app.DataHealth.Verdict;
import static com.familyconnect.app.DataTransferProbe.*;
import static org.junit.Assert.*;

public class DataHealthTest {
    /** Sends one prepared answer and then stays silent, closes or resets the connection. */
    private static final class Peer implements AutoCloseable {
        private final ServerSocket server=new ServerSocket(0,1,InetAddress.getLoopbackAddress());
        private final CountDownLatch finish=new CountDownLatch(1);
        volatile String request="";
        Peer(String status,int length,int sent,String ending)throws IOException{
            Thread thread=new Thread(()->{
                try(Socket socket=server.accept()){
                    StringBuilder text=new StringBuilder();int value;
                    while(text.indexOf("\r\n\r\n")<0&&(value=socket.getInputStream().read())>=0)text.append((char)value);
                    request=text.toString();
                    OutputStream output=socket.getOutputStream();
                    if(status!=null){
                        output.write(("HTTP/1.1 "+status+"\r\nContent-Length: "+length+"\r\n\r\n").getBytes(StandardCharsets.US_ASCII));
                        output.write(new byte[sent]);output.flush();
                    }
                    if(ending.equals("silence"))finish.await(30,TimeUnit.SECONDS);
                    if(ending.equals("reset")){Thread.sleep(200);socket.setSoLinger(true,0);}
                }catch(Exception ignored){}
            });
            thread.setDaemon(true);thread.start();
        }
        HttpURLConnection open()throws IOException{return (HttpURLConnection)new URL("http://127.0.0.1:"+server.getLocalPort()+"/file").openConnection();}
        public void close()throws IOException{finish.countDown();server.close();}
    }
    /** A real plain connection behind the HTTPS interface; it shortens only the waiting for silence. */
    private static final class Impatient extends HttpsURLConnection {
        private final HttpURLConnection real;
        Impatient(HttpURLConnection real){super(real.getURL());this.real=real;}
        @Override public void setReadTimeout(int millis){assertTrue(millis>0&&millis<=DataTransferProbe.SILENCE_MS);real.setReadTimeout(Math.min(millis,300));}
        @Override public void setConnectTimeout(int millis){assertTrue(millis>0&&millis<=DataTransferProbe.CONNECT_MS);real.setConnectTimeout(Math.min(millis,1000));}
        @Override public void setInstanceFollowRedirects(boolean follow){real.setInstanceFollowRedirects(follow);}
        @Override public void setUseCaches(boolean use){real.setUseCaches(use);}
        @Override public void setRequestProperty(String key,String value){real.setRequestProperty(key,value);}
        @Override public void connect()throws IOException{real.connect();}
        @Override public int getResponseCode()throws IOException{return real.getResponseCode();}
        @Override public long getContentLengthLong(){return real.getContentLengthLong();}
        @Override public String getContentEncoding(){return real.getContentEncoding();}
        @Override public InputStream getInputStream()throws IOException{return real.getInputStream();}
        @Override public void disconnect(){real.disconnect();}
        @Override public boolean usingProxy(){return false;}
        @Override public String getCipherSuite(){return "fixture";}
        @Override public Certificate[] getLocalCertificates(){return null;}
        @Override public Certificate[] getServerCertificates(){return null;}
    }
    private static Result transfer(Peer peer){
        return new DataTransferProbe("https://file.example/64k",address->{assertEquals("https://file.example/64k",address.toString());return new Impatient(peer.open());},()->true,()->System.nanoTime()/1000000).run();
    }
    private static Result result(Outcome outcome,boolean frozen){return new Result(outcome,0,0,0,frozen);}
    @Test public void completeFileProvesTheRouteAndAsksForExactlySixtyFourKilobytes()throws Exception{
        try(Peer peer=new Peer("206 Partial Content",BYTES,BYTES,"close")){
            Result result=transfer(peer);assertEquals(Outcome.COMPLETE,result.outcome);assertEquals(206,result.http);assertEquals(BYTES,result.bytes);
            assertTrue(peer.request.contains("Range: bytes=0-65535\r\n"));assertTrue(peer.request.contains("Accept-Encoding: identity\r\n"));
            assertTrue(peer.request.contains("User-Agent: Mozilla/5.0\r\n"));assertTrue(peer.request.contains("Connection: close\r\n"));
        }
        try(Peer peer=new Peer("200 OK",10*BYTES,2*BYTES,"silence")){
            Result result=transfer(peer);assertEquals(Outcome.COMPLETE,result.outcome);assertEquals(BYTES,result.bytes);
        }
    }
    @Test public void routeThatFreezesAfterSixteenKilobytesIsRecognised()throws Exception{
        for(String ending:List.of("silence","reset"))try(Peer peer=new Peer("206 Partial Content",BYTES,16384,ending)){
            Result result=transfer(peer);assertEquals(Outcome.INCOMPLETE,result.outcome);assertTrue(ending,result.frozen);assertTrue(result.bytes<=16384);
        }
        try(Peer peer=new Peer(null,0,0,"silence")){Result result=transfer(peer);assertEquals(Outcome.UNAVAILABLE,result.outcome);assertTrue(result.frozen);}
    }
    @Test public void missingOrShortFileAndClosedPortSayNothingAboutTheVpn()throws Exception{
        for(String status:List.of("404 Not Found","403 Forbidden","429 Too Many Requests","503 Unavailable","302 Found"))
            try(Peer peer=new Peer(status,0,0,"close")){Result result=transfer(peer);assertEquals(status,Outcome.UNAVAILABLE,result.outcome);assertFalse(status,result.frozen);}
        try(Peer peer=new Peer("200 OK",1000,1000,"close")){Result result=transfer(peer);assertEquals(Outcome.UNAVAILABLE,result.outcome);assertFalse(result.frozen);}
        Peer closed=new Peer("200 OK",0,0,"close");closed.close();Result result=transfer(closed);assertEquals(Outcome.UNAVAILABLE,result.outcome);assertFalse(result.frozen);
    }
    @Test public void slowButMovingDataAndLostRouteAreNotAFreeze()throws Exception{
        try(Peer peer=new Peer("206 Partial Content",BYTES,BYTES,"silence")){
            long[] clock={0};Result result=new DataTransferProbe("https://file.example/64k",address->new Impatient(peer.open()),()->true,()->clock[0]+=1000).run();
            assertEquals(Outcome.INCOMPLETE,result.outcome);assertFalse(result.frozen);assertTrue(result.bytes>0);
        }
        try(Peer peer=new Peer("206 Partial Content",BYTES,16384,"silence")){
            int[] checks={0};Result result=new DataTransferProbe("https://file.example/64k",address->new Impatient(peer.open()),()->++checks[0]<4,()->0).run();
            assertEquals(Outcome.NETWORK_CHANGED,result.outcome);assertFalse(result.frozen);
        }
    }
    @Test public void twoIndependentFreezesAreNeededAndOneSuccessIsEnough(){
        Result frozen=result(Outcome.INCOMPLETE,true),slow=result(Outcome.INCOMPLETE,false),missing=result(Outcome.UNAVAILABLE,false),good=result(Outcome.COMPLETE,false);
        assertEquals(Verdict.INCONCLUSIVE,DataHealth.verdict(List.of()));
        assertEquals(Verdict.INCONCLUSIVE,DataHealth.verdict(List.of(frozen)));
        assertEquals(Verdict.INCONCLUSIVE,DataHealth.verdict(List.of(frozen,missing,slow)));
        assertEquals(Verdict.INCONCLUSIVE,DataHealth.verdict(List.of(missing,missing,missing)));
        assertEquals(Verdict.STALLED,DataHealth.verdict(List.of(frozen,missing,frozen)));
        assertEquals(Verdict.STALLED,DataHealth.verdict(List.of(result(Outcome.UNAVAILABLE,true),frozen)));
        assertEquals(Verdict.HEALTHY,DataHealth.verdict(List.of(frozen,good)));
    }
    @Test public void anotherAddressIsAskedOnlyWhileItCanDecide(){
        Result frozen=result(Outcome.INCOMPLETE,true),missing=result(Outcome.UNAVAILABLE,false);
        for(List<Result> open:List.of(List.<Result>of(),List.of(frozen),List.of(missing),List.of(frozen,missing)))assertTrue(DataHealth.undecided(open));
        assertFalse(DataHealth.undecided(List.of(frozen,frozen)));assertFalse(DataHealth.undecided(List.of(result(Outcome.COMPLETE,false))));
        for(Outcome ended:List.of(Outcome.CANCELLED,Outcome.NETWORK_CHANGED,Outcome.ROUTE_UNAVAILABLE))assertFalse(ended.name(),DataHealth.undecided(List.of(missing,result(ended,false))));
    }
    @Test public void addressesBelongToDifferentOperatorsAndRussiaStartsWithItsOwnServer(){
        for(String gateway:List.of("ru","nl","nl-amsterdam-1","nl-amsterdam-2")){
            List<String> addresses=DataHealth.addresses(gateway,"0.1.18-beta126");
            assertEquals(3,addresses.size());assertTrue(addresses.contains(DataTransferProbe.RESOURCE));assertTrue(addresses.contains("https://185.251.89.19:8443/downloads/FamilyConnect-Test-0.1.18-beta126.apk"));
            assertEquals(addresses.size(),addresses.stream().map(address->java.net.URI.create(address).getHost()).distinct().count());
            assertTrue(addresses.stream().allMatch(address->address.startsWith("https://")));
        }
        assertTrue(DataHealth.addresses("ru","1").get(0).startsWith("https://185.251.89.19:8443/"));
    }
    @Test public void oneCheckAfterConnectingThenOnlyOnSuspicionAndNotWithinTenMinutes(){
        DataHealth health=new DataHealth();
        assertTrue(health.begin(5000));health.finish(Verdict.HEALTHY);
        assertFalse(health.begin(5000+DataHealth.REPEAT_MS*5));
        health.suspect();assertTrue(health.begin(5000+DataHealth.REPEAT_MS*6));health.finish(Verdict.INCONCLUSIVE);
        health.suspect();
        assertFalse(health.begin(5000+DataHealth.REPEAT_MS*7-1));assertTrue(health.begin(5000+DataHealth.REPEAT_MS*7));
    }
    @Test public void checkThatCouldNotStartDoesNotUseUpTheTenMinutes(){
        DataHealth health=new DataHealth();assertTrue(health.begin(1000));health.postpone();
        assertTrue(health.begin(1001));health.finish(Verdict.HEALTHY);assertFalse(health.begin(1002));
    }
    @Test public void frozenRouteIsCheckedAgainSoThatTheWarningCanDisappear(){
        DataHealth health=new DataHealth();
        assertTrue(health.begin(0));health.finish(Verdict.STALLED);
        assertFalse(health.begin(DataHealth.REPEAT_MS-1));assertTrue(health.begin(DataHealth.REPEAT_MS));
    }
    @Test public void sameNativeCauseIsOneSuspicionUntilTheNetworkChanges(){
        DataHealth health=new DataHealth();health.begin(0);health.finish(Verdict.HEALTHY);
        health.failure(ConnectionAttempts.Code.NONE);assertFalse(health.begin(DataHealth.REPEAT_MS));
        health.failure(ConnectionAttempts.Code.CONNECTION_RESET);assertTrue(health.begin(DataHealth.REPEAT_MS));
        health.failure(ConnectionAttempts.Code.CONNECTION_RESET);assertFalse(health.begin(DataHealth.REPEAT_MS*3));
        health.networkChanged();assertTrue(health.begin(DataHealth.REPEAT_MS*3));
        health.failure(ConnectionAttempts.Code.CONNECTION_RESET);assertTrue(health.begin(DataHealth.REPEAT_MS*4));
    }
    @Test public void anotherNetworkIsCheckedSoonButAFlappingOneIsNot(){
        DataHealth health=new DataHealth();health.networkChanged();
        assertTrue(health.begin(1000));
        health.networkChanged();health.finish(Verdict.INCONCLUSIVE); // The network moved while the file was loading.
        assertFalse(health.begin(1000+DataHealth.NETWORK_REPEAT_MS-1));assertTrue(health.begin(1000+DataHealth.NETWORK_REPEAT_MS));
    }
}
