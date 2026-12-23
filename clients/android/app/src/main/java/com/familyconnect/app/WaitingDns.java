package com.familyconnect.app;

import android.system.ErrnoException;
import android.system.Os;
import android.system.OsConstants;
import android.system.StructPollfd;
import java.io.FileDescriptor;
import java.io.IOException;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Base64;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Queue;
import java.util.concurrent.ConcurrentLinkedQueue;
import java.util.function.LongSupplier;

/**
 * DNS questions that applications ask while the blocking interface holds them back.
 *
 * Android sends a question to the DNS server that the VPN has at that moment, waits five seconds, repeats it once to the
 * same server and gives up after five more. The blocking interface has no DNS behind it, so an application that asked for a
 * name in the first moments of a connection waited for all that time, although the tunnel had long been working. Such
 * questions wait here instead, and the first tunnel that works answers them. They stay in memory and are never recorded.
 */
final class WaitingDns {
    interface Writer { void write(byte[] packet) throws IOException,ErrnoException; }
    static final class Question {
        private final byte[] client,query;
        private final long asked;
        private Question(byte[] client,byte[] query,long asked){this.client=client;this.query=query;this.asked=asked;}
    }
    static final long LIFE_MS=10000;
    static final int LIMIT=64;
    private static final int WORKERS=8,TRIES=4,FIRST_MS=1000,PROBE_MS=2500,MAX_ANSWER=1232;
    private static final byte[] SERVER={10,79,0,1};
    private final LongSupplier clock;
    private final boolean ipv4Only;
    private final Map<List<Byte>,Question> questions=new LinkedHashMap<>();
    private Thread reader;
    private FileDescriptor stop,stopped;
    /**
     * Before version 12 Android asks for the IPv4 address of a name only after the answer about the IPv6 one. If that answer
     * comes from the tunnel, the second question is too late: version 8.1 has already removed the network that it belongs to,
     * and the others may still send it to the DNS server of the blocking interface, where nobody is left to answer. With
     * {@code ipv4Only} such a phone hears at once that a name has no IPv6 address, so that the question for the IPv4 one is
     * there when the tunnel begins to answer.
     */
    WaitingDns(LongSupplier clock,boolean ipv4Only){this.clock=clock;this.ipv4Only=ipv4Only;}

    /** Reads the blocking interface until {@link #finish}; whatever is not a question is dropped, as before. */
    void listen(FileDescriptor tun){
        finish();
        try{FileDescriptor[] pipe=Os.pipe();stopped=pipe[0];stop=pipe[1];}
        catch(ErrnoException exhausted){return;} // The interface blocks without this help as well.
        StructPollfd traffic=new StructPollfd(),end=new StructPollfd();
        traffic.fd=tun;end.fd=stopped;traffic.events=end.events=(short)OsConstants.POLLIN;
        reader=new Thread(()->{
            byte[] packet=new byte[2048];
            try{
                while(true){
                    Os.poll(new StructPollfd[]{traffic,end},-1);
                    if(end.revents!=0||(traffic.revents&OsConstants.POLLIN)==0)return;
                    int length=0;
                    try{length=Os.read(tun,packet,0,packet.length);}catch(ErrnoException failed){if(failed.errno!=OsConstants.EAGAIN)return;}
                    byte[] immediate=keep(packet,length);
                    if(immediate!=null)Os.write(tun,immediate,0,immediate.length);
                }
            }catch(ErrnoException|IOException gone){}
        },"fc-waiting-dns");
        reader.setDaemon(true);reader.start();
    }
    /** Has to come before the interface is closed: afterwards nobody reads its descriptor. */
    void finish(){
        if(reader==null)return;
        close(stop);
        boolean interrupted=false;
        while(true)try{reader.join();break;}catch(InterruptedException later){interrupted=true;}
        if(interrupted)Thread.currentThread().interrupt();
        close(stopped);reader=null;
    }
    private static void close(FileDescriptor descriptor){try{Os.close(descriptor);}catch(ErrnoException gone){}}

    /** Remembers a question. Returns the packet that answers it at once, if it does not have to wait. */
    synchronized byte[] keep(byte[] packet,int length){
        if(length<28+17||length>28+512||packet[0]!=0x45||number(packet,2)!=length||(number(packet,6)&0x3fff)!=0||packet[9]!=17)return null;
        if(!Arrays.equals(Arrays.copyOfRange(packet,16,20),SERVER)||number(packet,22)!=53||number(packet,24)!=length-20)return null;
        // A single question, not an answer.
        if((packet[30]&0x80)!=0||number(packet,32)!=1)return null;
        byte[] client={packet[12],packet[13],packet[14],packet[15],packet[20],packet[21]};
        Question question=new Question(client,Arrays.copyOfRange(packet,28,length),clock.getAsLong());
        if(ipv4Only){byte[] none=noIpv6(question.query);if(none!=null)return reply(question,none);}
        // Android repeats a question from the same port with the same number.
        List<Byte> key=new ArrayList<>();for(byte value:client)key.add(value);key.add(packet[28]);key.add(packet[29]);
        if(questions.size()>=LIMIT&&!questions.containsKey(key))questions.remove(questions.keySet().iterator().next());
        questions.putIfAbsent(key,question);return null;
    }
    /** The answer "this name has no such address" to a question for an IPv6 address, or nothing for any other question. */
    private static byte[] noIpv6(byte[] query){
        int name=12;while(name<query.length&&query[name]!=0)name+=1+(query[name]&255);
        int end=name+5;if(end>query.length||number(query,name+1)!=28)return null;
        byte[] answer=Arrays.copyOf(query,end);
        answer[2]|=(byte)0x80;answer[3]=(byte)0x80; // An answer without an error, from a server that asks others.
        Arrays.fill(answer,6,12,(byte)0);return answer;
    }
    /** The questions that somebody still waits for, the newest first. */
    private synchronized List<Question> take(){
        List<Question> due=new ArrayList<>();
        for(Question question:questions.values())if(remaining(question)>0)due.add(0,question);
        questions.clear();return due;
    }
    private long remaining(Question question){return question.asked+LIFE_MS-clock.getAsLong();}
    /** Asks the tunnel in the background, because the connection itself does not depend on these answers. */
    void answer(VpnHealth.CarrierProbe tunnel,Writer writer){
        Queue<Question> due=new ConcurrentLinkedQueue<>(take());
        for(int worker=Math.min(WORKERS,due.size());worker>0;worker--){
            Thread thread=new Thread(()->{for(Question question;(question=due.poll())!=null;)answer(question,tunnel,writer);},"fc-waiting-dns");
            thread.setDaemon(true);thread.start();
        }
    }
    private void answer(Question question,VpnHealth.CarrierProbe tunnel,Writer writer){
        String query=Base64.getEncoder().encodeToString(question.query);
        try{
            for(int attempt=0;attempt<TRIES&&remaining(question)>0;attempt++){
                String answer=tunnel.query(query,(int)Math.min(Math.min(PROBE_MS,FIRST_MS<<attempt),Math.max(1,remaining(question))));
                byte[] packet=answer==null?null:reply(question,Base64.getDecoder().decode(answer));
                if(packet!=null){writer.write(packet);return;}
                Thread.sleep(100); // A tunnel that is busy at this moment refuses at once.
            }
        }catch(IOException|ErrnoException|IllegalArgumentException gone){}
        catch(InterruptedException stopped){Thread.currentThread().interrupt();}
    }
    /** The packet that the application expects: from the DNS server of the blocking interface to the port that asked. */
    static byte[] reply(Question question,byte[] answer){
        if(answer.length<12||answer.length>MAX_ANSWER||answer[0]!=question.query[0]||answer[1]!=question.query[1]||(answer[2]&0x80)==0)return null;
        byte[] packet=new byte[28+answer.length];
        packet[0]=0x45;number(packet,2,packet.length);packet[6]=0x40;packet[8]=64;packet[9]=17;
        System.arraycopy(SERVER,0,packet,12,4);System.arraycopy(question.client,0,packet,16,4);
        number(packet,10,~sum(packet,0,20,0));
        number(packet,20,53);System.arraycopy(question.client,4,packet,22,2);number(packet,24,8+answer.length);
        System.arraycopy(answer,0,packet,28,answer.length);
        int checksum=~sum(packet,12,packet.length,17+8+answer.length)&0xffff;
        number(packet,26,checksum==0?0xffff:checksum);
        return packet;
    }
    private static int sum(byte[] packet,int from,int to,int start){
        int sum=start;
        for(int index=from;index<to;index+=2)sum+=(packet[index]&255)<<8|(index+1<to?packet[index+1]&255:0);
        while(sum>>>16!=0)sum=(sum&0xffff)+(sum>>>16);
        return sum;
    }
    private static int number(byte[] packet,int at){return (packet[at]&255)<<8|packet[at+1]&255;}
    private static void number(byte[] packet,int at,int value){packet[at]=(byte)(value>>8);packet[at+1]=(byte)value;}
}
