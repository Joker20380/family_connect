package com.familyconnect.app;

import java.io.*;
import java.net.URL;
import java.security.cert.Certificate;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;
import javax.net.ssl.HttpsURLConnection;
import org.junit.Test;
import static org.junit.Assert.*;
import static com.familyconnect.app.DataTransferProbe.*;

public final class DataTransferProbeTest {
    private static final class Connection extends HttpsURLConnection {
        InputStream input=new ByteArrayInputStream(new byte[BYTES]);
        int status=200,opens,disconnects;long length=BYTES;String encoding;
        Runnable response=()->{};
        Connection()throws Exception{super(new URL(RESOURCE));}
        public int getResponseCode(){response.run();return status;}
        public long getContentLengthLong(){return length;}
        public String getContentEncoding(){return encoding;}
        public InputStream getInputStream(){opens++;return input;}
        public void disconnect(){disconnects++;try{input.close();}catch(IOException ignored){}}
        public void connect(){}public boolean usingProxy(){return false;}
        public String getCipherSuite(){return "fixture";}
        public Certificate[] getLocalCertificates(){return null;}
        public Certificate[] getServerCertificates(){return null;}
    }
    @Test public void exactSuccessIsBoundedAndDisablesRedirectCacheCompression()throws Exception{
        Connection c=new Connection();AtomicInteger count=new AtomicInteger();c.length=-1;
        c.input=new InputStream(){public int read(){count.incrementAndGet();return 1;}};
        DataTransferProbe probe=new DataTransferProbe(url->{assertEquals(RESOURCE,url.toString());return c;},()->true,()->100L);
        Result result=probe.run();assertEquals(Outcome.COMPLETE,result.outcome);assertEquals(BYTES,result.bytes);assertEquals(BYTES,count.get());
        assertFalse(c.getUseCaches());assertFalse(c.getInstanceFollowRedirects());assertEquals("identity",c.getRequestProperty("Accept-Encoding"));assertTrue(c.disconnects>0);
    }
    @Test public void missingResourceRedirectWrongLengthAndEncodingNeverReadBody()throws Exception{
        for(int variant=0;variant<5;variant++){
            Connection c=new Connection();if(variant==0)c.status=404;if(variant==1)c.status=503;if(variant==2)c.status=302;if(variant==3)c.length=123;if(variant==4)c.encoding="gzip";
            Result result=new DataTransferProbe(url->c,()->true,()->0).run();
            assertEquals(Outcome.UNAVAILABLE,result.outcome);assertEquals(0,c.opens);assertEquals(0,result.bytes);assertTrue(c.disconnects>0);
        }
    }
    @Test public void sixteenKiBThenStallRecordsPartialWithoutClaimingVpnFailure()throws Exception{
        Connection c=new Connection();AtomicInteger count=new AtomicInteger();c.input=new InputStream(){
            public int read()throws IOException{if(count.get()==16384)throw new java.net.SocketTimeoutException("not retained");count.incrementAndGet();return 1;}
        };
        Result result=new DataTransferProbe(url->c,()->true,()->0).run();assertEquals(Outcome.INCOMPLETE,result.outcome);assertEquals(16384,result.bytes);
    }
    @Test public void totalDeadlineStopsTrickleAndDoesNotRequireEof()throws Exception{
        Connection c=new Connection();AtomicLong clock=new AtomicLong();
        c.input=new InputStream(){public int read(){clock.addAndGet(100);return 1;}};
        Result result=new DataTransferProbe(url->c,()->true,clock::get).run();
        assertEquals(Outcome.INCOMPLETE,result.outcome);assertTrue(result.bytes<BYTES);assertTrue(c.disconnects>0);
    }
    @Test public void vanishedRouteAndMissingRouteNeverOpenDefaultConnection()throws Exception{
        AtomicInteger opens=new AtomicInteger();
        assertEquals(Outcome.NETWORK_CHANGED,new DataTransferProbe(url->{opens.incrementAndGet();return null;},()->false,()->0).run().outcome);
        assertEquals(0,opens.get());
        assertEquals(Outcome.ROUTE_UNAVAILABLE,new DataTransferProbe(url->{opens.incrementAndGet();return null;},()->true,()->0).run().outcome);
        assertEquals(1,opens.get());
    }
    @Test public void cancellationBetweenOpenAndOwnershipClosesConnection()throws Exception{
        Connection c=new Connection();AtomicReference<DataTransferProbe> owner=new AtomicReference<>();
        owner.set(new DataTransferProbe(url->{owner.get().close();return c;},()->true,()->0));
        assertEquals(Outcome.CANCELLED,owner.get().run().outcome);assertEquals(0,c.opens);assertTrue(c.disconnects>0);
    }
    @Test public void deadlineAndCancellationReleaseBlockedRead()throws Exception{
        for(boolean deadline:new boolean[]{false,true}){
            Connection c=new Connection();CountDownLatch entered=new CountDownLatch(1),closed=new CountDownLatch(1);
            c.input=new InputStream(){public int read()throws IOException{
                entered.countDown();try{if(!closed.await(2,TimeUnit.SECONDS))throw new IOException("fixture deadline");}catch(InterruptedException e){Thread.currentThread().interrupt();}throw new IOException("closed");
            }public void close(){closed.countDown();}};
            DataTransferProbe probe=new DataTransferProbe(url->c,()->true,()->0);AtomicReference<Result> result=new AtomicReference<>();
            Thread worker=new Thread(()->result.set(probe.run()));worker.start();assertTrue(entered.await(1,TimeUnit.SECONDS));
            if(deadline)probe.expire();else probe.close();worker.join(1000);assertFalse(worker.isAlive());
            assertEquals(deadline?Outcome.INCOMPLETE:Outcome.CANCELLED,result.get().outcome);assertTrue(c.disconnects>0);
        }
    }
    @Test public void networkLossOrCancellationAfterResponseCannotBecomeSuccess()throws Exception{
        Connection c=new Connection();AtomicBoolean current=new AtomicBoolean(true);c.response=()->current.set(false);
        assertEquals(Outcome.NETWORK_CHANGED,new DataTransferProbe(url->c,current::get,()->0).run().outcome);
        assertTrue(c.disconnects>0);
    }
}
