package com.familyconnect.app;

import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Base64;
import java.util.Collections;
import java.util.List;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.Test;
import static org.junit.Assert.*;

public class WaitingDnsTest {
    private final AtomicLong now=new AtomicLong(1000);
    private final WaitingDns waiting=new WaitingDns(now::get,false);
    private final List<byte[]> written=Collections.synchronizedList(new ArrayList<>());

    /** What the resolver of the phone sends into the blocking interface. */
    private static byte[] question(int port,int number,String name){
        byte[] query=VpnHealth.query(number,name);
        ByteBuffer packet=ByteBuffer.allocate(28+query.length);
        packet.put((byte)0x45).put((byte)0).putShort((short)(28+query.length)).putInt(0).put((byte)64).put((byte)17).putShort((short)0);
        packet.put(new byte[]{10,79,0,2}).put(new byte[]{10,79,0,1}).putShort((short)port).putShort((short)53).putShort((short)(8+query.length)).putShort((short)0).put(query);
        return packet.array();
    }
    private void keep(byte[] packet){assertNull(waiting.keep(packet,packet.length));}
    /** A tunnel whose DNS returns the question marked as an answer. */
    private static String echo(String query){
        byte[] answer=Base64.getDecoder().decode(query);answer[2]|=(byte)0x80;return Base64.getEncoder().encodeToString(answer);
    }
    private List<byte[]> answered(VpnHealth.CarrierProbe tunnel,int expected)throws Exception{
        written.clear();waiting.answer(tunnel,written::add);
        for(int wait=0;wait<300&&written.size()<expected;wait++)TimeUnit.MILLISECONDS.sleep(10);
        TimeUnit.MILLISECONDS.sleep(50);assertEquals(expected,written.size());return written;
    }
    private static int sum(byte[] packet,int from,int to,int start){
        int sum=start;for(int index=from;index<to;index++)sum+=(packet[index]&255)<<(index%2==0?8:0);
        while(sum>>>16!=0)sum=(sum&0xffff)+(sum>>>16);return sum;
    }

    @Test public void theFirstTunnelAnswersTheApplicationThatAsked()throws Exception{
        byte[] asked=question(40000,7,"waiting");keep(asked);
        byte[] answer=answered((query,budget)->echo(query),1).get(0);
        assertEquals(asked.length,answer.length);assertEquals(0x45,answer[0]);assertEquals(17,answer[9]);
        assertArrayEquals(new byte[]{10,79,0,1,10,79,0,2},Arrays.copyOfRange(answer,12,20));
        ByteBuffer ports=ByteBuffer.wrap(answer,20,4);assertEquals(53,ports.getShort());assertEquals((short)40000,ports.getShort());
        assertEquals((byte)0x81,answer[30]);assertArrayEquals(Arrays.copyOfRange(asked,40,asked.length),Arrays.copyOfRange(answer,40,answer.length));
        assertEquals("IPv4 checksum",0xffff,sum(answer,0,20,0));
        assertEquals("UDP checksum",0xffff,sum(answer,12,answer.length,17+answer.length-20));
        answered((query,budget)->{throw new AssertionError("Nobody waits any more");},0);
    }
    @Test public void oddLengthKeepsItsChecksum()throws Exception{
        for(String name:new String[]{"even","evens"}){
            keep(question(41000,8,name));byte[] answer=answered((query,budget)->echo(query),1).get(0);
            assertEquals(name,0xffff,sum(answer,12,answer.length,17+answer.length-20));
        }
    }
    @Test public void theRepeatedQuestionOfAndroidIsAnsweredOnce()throws Exception{
        keep(question(40000,7,"waiting"));now.addAndGet(5000);keep(question(40000,7,"waiting"));keep(question(40001,7,"waiting"));keep(question(40000,8,"waiting"));
        answered((query,budget)->echo(query),3);
    }
    @Test public void nobodyWaitsLongerThanAndroid()throws Exception{
        keep(question(40000,1,"old"));now.addAndGet(WaitingDns.LIFE_MS-1);keep(question(40001,2,"new"));
        AtomicInteger budgets=new AtomicInteger();
        answered((query,budget)->{budgets.addAndGet(budget);return echo(query);},2);assertEquals(1+1000,budgets.get());
        keep(question(40000,1,"old"));now.addAndGet(WaitingDns.LIFE_MS);answered((query,budget)->echo(query),0);
    }
    @Test public void aBusyTunnelIsAskedAgainAndABrokenOneIsLeft()throws Exception{
        List<Integer> budgets=Collections.synchronizedList(new ArrayList<>());
        keep(question(40000,1,"busy"));answered((query,budget)->{budgets.add(budget);return budgets.size()<3?null:echo(query);},1);assertEquals(List.of(1000,2000,2500),budgets);
        keep(question(40000,1,"broken"));budgets.clear();answered((query,budget)->{budgets.add(budget);return null;},0);
        TimeUnit.MILLISECONDS.sleep(600);assertEquals(List.of(1000,2000,2500,2500),budgets);assertEquals(0,written.size());
    }
    @Test public void onlyDnsQuestionsForTheBlockingInterfaceWait()throws Exception{
        byte[] good=question(40000,1,"good");
        List<byte[]> others=new ArrayList<>();
        for(int[] change:new int[][]{{0,0x46},{0,0x65},{3,good.length-1},{6,0x20},{7,1},{9,6},{19,2},{23,54},{25,good.length-21},{30,0x81},{33,2},{33,0}}){
            byte[] packet=good.clone();packet[change[0]]=(byte)change[1];others.add(packet);
        }
        others.add(Arrays.copyOf(good,20));others.add(new byte[0]);others.add(question(40000,1,"n".repeat(520)));
        for(byte[] packet:others)keep(packet);
        assertNull(waiting.keep(good,good.length-1));assertNull(waiting.keep(good,-1));
        answered((query,budget)->{throw new AssertionError("Not a question");},0);
        byte[] dontFragment=good.clone();dontFragment[6]=0x40;keep(dontFragment);answered((query,budget)->echo(query),1);
    }
    /** An older Android asks for the IPv4 address after the answer about the IPv6 one, and by then nobody may hear it. */
    @Test public void beforeAndroid12OnlyTheIpv4AddressWaits()throws Exception{
        byte[] ipv4=question(40000,7,"waiting"),ipv6=question(40001,8,"waiting");int type=ipv6.length-3;ipv6[type]=28;
        keep(ipv6);assertArrayEquals(new byte[]{0,8},Arrays.copyOfRange(answered((query,budget)->echo(query),1).get(0),28,30));
        WaitingDns older=new WaitingDns(now::get,true);
        // The phone may add a record of its own behind the question; the answer has only the question.
        byte[] more=Arrays.copyOf(ipv6,ipv6.length+11);more[3]+=11;more[25]+=11;more[39]=1;more[ipv6.length+2]=41;
        for(byte[] asked:new byte[][]{ipv6,more}){
            byte[] none=older.keep(asked,asked.length);
            assertEquals(ipv6.length,none.length);assertArrayEquals(new byte[]{10,79,0,1,10,79,0,2,0,53,(byte)(40001>>8),(byte)40001},Arrays.copyOfRange(none,12,24));
            assertArrayEquals("An answer without an error and without an address",new byte[]{0,8,(byte)0x81,(byte)0x80,0,1,0,0,0,0,0,0},Arrays.copyOfRange(none,28,40));
            assertArrayEquals(Arrays.copyOfRange(ipv6,40,ipv6.length),Arrays.copyOfRange(none,40,none.length));
            assertEquals("UDP checksum",0xffff,sum(none,12,none.length,17+none.length-20));
        }
        byte[] cut=Arrays.copyOf(ipv6,ipv6.length-2);cut[3]-=2;cut[25]-=2;
        for(byte[] asked:new byte[][]{ipv4,cut})assertNull(older.keep(asked,asked.length));
        written.clear();older.answer((query,budget)->echo(query),written::add);
        for(int wait=0;wait<300&&written.size()<2;wait++)TimeUnit.MILLISECONDS.sleep(10);
        TimeUnit.MILLISECONDS.sleep(50);assertEquals(2,written.size());
    }
    @Test public void aFloodKeepsTheNewestQuestions()throws Exception{
        for(int number=0;number<WaitingDns.LIMIT+10;number++){now.incrementAndGet();keep(question(40000+number,number,"flood"));}
        List<Integer> numbers=new ArrayList<>();
        for(byte[] packet:answered((query,budget)->echo(query),WaitingDns.LIMIT))numbers.add((packet[28]&255)<<8|packet[29]&255);
        assertEquals(10,(int)Collections.min(numbers));assertEquals(WaitingDns.LIMIT+9,(int)Collections.max(numbers));
    }
    @Test public void aStrangeAnswerIsNotPassedOn()throws Exception{
        for(byte[] strange:new byte[][]{new byte[0],new byte[11],{0,2,(byte)0x80,0,0,1,0,0,0,0,0,0},{0,1,0,0,0,1,0,0,0,0,0,0},new byte[1233]}){
            keep(question(40000,1,"strange"));answered((query,budget)->Base64.getEncoder().encodeToString(strange),0);TimeUnit.MILLISECONDS.sleep(400);assertEquals(0,written.size());
        }
    }
}
