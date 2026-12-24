package com.familyconnect.app;
import android.content.Context;
import android.os.SystemClock;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import org.junit.Test;
import org.junit.runner.RunWith;
import static org.junit.Assert.*;
/** The real engine asks the real server of the fixture while the interface of the phone holds all traffic back, as beside MESH. */
@RunWith(AndroidJUnit4.class)
public class TcpBesideRuntimeTest {
 private final AutoRuntimeTest auto=new AutoRuntimeTest();private final AwgRuntimeTest helper=auto.helper;private final Context context=auto.context;
 private final TcpBeside beside=new TcpBeside();private AutomaticVpnOwner owner;
 private void ask()throws Exception{
  beside.ask(TcpBeside.through(context,owner.service(),TcpProfile.validate(TcpRuntimeTest.profile()),SystemClock.elapsedRealtime()+TcpBeside.BUDGET_MS));
 }
 private boolean answered()throws Exception{
  ask();long until=SystemClock.elapsedRealtime()+TcpBeside.BUDGET_MS+5000;
  while(beside.asking()&&SystemClock.elapsedRealtime()<until)Thread.sleep(50);
  assertTrue("The question does not end",beside.finished());assertEquals("The engine is left behind",0,NativeTcp.connections(0));
  return beside.answered();
 }
 @Test public void serverIsAskedBesideAnInterfaceThatHoldsTheTraffic()throws Exception{
  helper.clean();helper.shell("appops set "+context.getPackageName()+" ACTIVATE_VPN allow");
  try{
   auto.control("up");
   owner=new AutomaticVpnOwner(context);owner.open(()->{});owner.hold();
   long began=SystemClock.elapsedRealtime();assertTrue("The server answers",answered());long took=SystemClock.elapsedRealtime()-began;
   assertFalse("The interface of the phone leads nowhere meanwhile",new VpnHealth(context).check("10.79.0.2",SystemClock.elapsedRealtime()+1000));
   auto.control("all-down");assertFalse("Nothing comes through",answered());
   ask();Thread.sleep(700);began=SystemClock.elapsedRealtime();beside.end();
   assertTrue("The end waits for the answer",SystemClock.elapsedRealtime()-began<2000);assertEquals(0,NativeTcp.connections(0));
   auto.control("up");assertTrue("The next question is answered again",answered());beside.end();
   // The engine is free for the session that follows an answer.
   AutomaticNormalEngine engine=new AutomaticNormalEngine(context,owner,Transport.TCP);
   try{engine.up(TcpRuntimeTest.profile());assertTrue("TCP takes over",new VpnHealth(context,engine::probeDns).check("",SystemClock.elapsedRealtime()+5000));}finally{engine.down();}
   android.util.Log.i("FamilyConnect","TCP BESIDE PASS: first answer after "+took+" ms");
  }finally{beside.end();if(owner!=null)owner.close();auto.control("up");helper.clean();}
 }
}
