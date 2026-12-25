package com.familyconnect.app;

import android.content.Context;
import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.security.cert.Certificate;
import java.util.*;
import java.util.concurrent.*;
import javax.net.ssl.HttpsURLConnection;
import org.bouncycastle.crypto.params.Ed25519PrivateKeyParameters;
import org.bouncycastle.crypto.signers.Ed25519Signer;
import org.junit.*;
import static org.junit.Assert.*;

/** Real configuration adapter, identity, signature and profile validation; memory/platform/HTTPS seams only. */
public final class ConfigurationAccessTest {
    static final Ed25519PrivateKeyParameters signer=new Ed25519PrivateKeyParameters(new byte[32],0);
    static String target="nl-amsterdam-1";
    static String failure="NETWORK";
    static String vpnFailure="OK";
    static Runnable received;
    static int calls, vpnCalls, maximumTimeout;
    static boolean failConfigurationOnly;
    static JsonObject response;
    static CountDownLatch blockedRelease,blockedEntered;
    static byte[] anchor(){return signer.generatePublicKey().getEncoded();}
    final Context context=new Context(new File(System.getProperty("fixture.state")));

    public static final class MemoryKeyStore extends KeyStoreSpi {
        public Key engineGetKey(String a,char[] p){return null;}
        public Certificate[] engineGetCertificateChain(String a){return null;}
        public Certificate engineGetCertificate(String a){return null;}
        public Date engineGetCreationDate(String a){return null;}
        public void engineSetKeyEntry(String a,Key k,char[] p,Certificate[] c){throw new AssertionError();}
        public void engineSetKeyEntry(String a,byte[] k,Certificate[] c){throw new AssertionError();}
        public void engineSetCertificateEntry(String a,Certificate c){throw new AssertionError();}
        public void engineDeleteEntry(String a){throw new AssertionError();}
        public Enumeration<String> engineAliases(){return Collections.emptyEnumeration();}
        public boolean engineContainsAlias(String a){
            if(a.equals("family-connect-friends-identity-v1"))return FriendsIdentityVault.saved!=null;
            return a.equals("family-connect-friends-gateway-configuration-v1")&&FriendsConfigurationVault.saved!=null;
        }
        public int engineSize(){return 0;}
        public boolean engineIsKeyEntry(String a){return false;}
        public boolean engineIsCertificateEntry(String a){return false;}
        public String engineGetCertificateAlias(Certificate c){return null;}
        public void engineStore(OutputStream o,char[] p){throw new AssertionError();}
        public void engineLoad(InputStream i,char[] p){}
    }

    @BeforeClass public static void platform(){
        Provider provider=new Provider("ConfigurationMemoryVault","1","Synthetic test storage"){};
        provider.put("KeyStore.AndroidKeyStore",MemoryKeyStore.class.getName());Security.addProvider(provider);
        URL.setURLStreamHandlerFactory(protocol->{
            if(protocol.equals("file")||protocol.equals("jar"))return null;
            return new URLStreamHandler(){protected URLConnection openConnection(URL url){
                assertEquals("https",protocol);calls++;
                final boolean vpn=android.net.Network.opening.get();if(vpn)vpnCalls++;
                return new HttpsURLConnection(url){
                    String failure(){return vpn?vpnFailure:failure;}
                    public void setConnectTimeout(int value){super.setConnectTimeout(value);maximumTimeout=Math.max(maximumTimeout,value);}
                    public void setReadTimeout(int value){super.setReadTimeout(value);maximumTimeout=Math.max(maximumTimeout,value);}
                    public OutputStream getOutputStream()throws IOException{
                        if(blockedRelease!=null&&url.getPath().contains("gateway-configuration")){
                            blockedEntered.countDown();
                            try{blockedRelease.await();}catch(InterruptedException interrupted){throw new java.io.InterruptedIOException();}
                        }
                        if(failure().equals("NETWORK")&&(!failConfigurationOnly||url.getPath().contains("gateway-configuration")))throw new IOException("Synthetic unavailable network");
                        if(failure().equals("TIMEOUT")){
                            android.os.SystemClock.now+=getConnectTimeout();
                            throw new SocketTimeoutException("Synthetic timeout");
                        }
                        return new ByteArrayOutputStream();
                    }
                    public int getResponseCode(){return failure().matches("[0-9]{3}")&&(!failConfigurationOnly||url.getPath().contains("gateway-configuration"))?Integer.parseInt(failure()):200;}
                    public InputStream getInputStream(){
                        JsonObject body=response;
                        if(url.getPath().equals("/friends/challenge")){
                            body=new JsonObject();body.addProperty("challenge",Base64.getEncoder().encodeToString(new byte[32]));
                            body.addProperty("expires_at",System.currentTimeMillis()/1000+60);
                            body.addProperty("audience","family-connect/enrollment/v1");
                        }
                        return new ByteArrayInputStream(body.toString().getBytes(StandardCharsets.UTF_8));
                    }
                    public void disconnect(){
                        Runnable action=received;if(action!=null&&url.getPath().contains("gateway-configuration")){received=null;action.run();}
                    }
                    public void connect(){throw new AssertionError();}
                    public boolean usingProxy(){return false;}
                    public String getCipherSuite(){throw new AssertionError();}
                    public Certificate[] getLocalCertificates(){throw new AssertionError();}
                    public Certificate[] getServerCertificates(){throw new AssertionError();}
                };
            }};
        });
    }

    @Before public void reset(){
        Diagnostics.events.clear();
        FriendsIdentityVault.reset();try(ControlIdentity identity=new FriendsIdentityVault(context).create()){}
        FriendsConfigurationVault.saved=null;FriendsConfigurationVault.failRead=false;FriendsConfigurationVault.failWrite=false;FriendsConfigurationVault.writes=0;FriendsConfigurationVault.failAfter=-1;
        blockedRelease=blockedEntered=null;
        VpnHealth.network=new android.net.Network();vpnFailure="OK";received=null;
        calls=vpnCalls=maximumTimeout=0;failConfigurationOnly=false;failure="NETWORK";target="nl-amsterdam-1";android.os.SystemClock.now=1000;
        response=reply(target,2);
    }

    static JsonObject catalog(long sequence){
        byte[] sample=new byte[32];Arrays.fill(sample,(byte)1);
        String key=Base64.getEncoder().encodeToString(sample);
        JsonObject payload=new JsonObject();payload.addProperty("schema",3);payload.addProperty("sequence",sequence);payload.addProperty("access","invite-test");
        JsonArray nodes=new JsonArray();
        for(int index=1;index<=2;index++){
            String host=index==1?"192.0.2.10":"198.51.100.10";
            JsonObject tcp=new JsonObject();tcp.addProperty("type","vless-reality-v1");tcp.addProperty("server",host);tcp.addProperty("port",443);
            tcp.addProperty("id","DEVICE_CREDENTIAL");tcp.addProperty("server_name","example.com");tcp.addProperty("public_key",Base64.getUrlEncoder().withoutPadding().encodeToString(sample));tcp.addProperty("short_id","abcd1234");
            JsonObject node=new JsonObject();node.addProperty("gateway_id","nl-amsterdam-"+index);node.addProperty("country","nl");node.add("tcp",tcp);
            node.addProperty("awg","[Interface]\nPrivateKey = LOCAL_DEVICE_KEY\nAddress = ASSIGNED_ADDRESS\nDNS = 1.1.1.1\nMTU = 1280\nJc = 4\nJmin = 40\nJmax = 100\nS1 = 16\nS2 = 16\nS3 = 16\nS4 = 16\nH1 = 1\nH2 = 2\nH3 = 3\nH4 = 4\nHeaderProtectionKey = "+key+"\nContentPaddingAddition = 0-32\n[Peer]\nPublicKey = "+key+"\nEndpoint = "+host+":51823\nAllowedIPs = 0.0.0.0/0, ::/0\nPersistentKeepalive = 25\n");nodes.add(node);
        }
        payload.add("gateways",nodes);
        byte[] raw=payload.toString().getBytes(StandardCharsets.UTF_8);
        Ed25519Signer signature=new Ed25519Signer();signature.init(true,signer);
        signature.update(ControlFriendsCatalog.DOMAIN,0,ControlFriendsCatalog.DOMAIN.length);signature.update(raw,0,raw.length);
        JsonObject envelope=new JsonObject();envelope.addProperty("payload",Base64.getEncoder().encodeToString(raw));envelope.addProperty("signature",Base64.getEncoder().encodeToString(signature.generateSignature()));
        return envelope;
    }
    JsonObject reply(String node,long sequence){
        try(ControlIdentity identity=new FriendsIdentityVault(context).load()){
            JsonObject value=new JsonObject();value.addProperty("device",identity.reference());value.addProperty("country","nl");value.addProperty("gateway_id",node);
            value.addProperty("address","10.83.0.2/32");value.addProperty("tcp_id","11111111-1111-4111-8111-111111111111");value.add("catalog",catalog(sequence));return value;
        }catch(Exception e){throw new AssertionError(e);}
    }
    void save(JsonObject... entries){
        JsonObject cache=new JsonObject();for(JsonObject entry:entries)cache.add(entry.get("gateway_id").getAsString(),entry);
        FriendsConfigurationVault.saved=cache.toString().getBytes(StandardCharsets.UTF_8);
    }
    void selected(String node,String mode)throws Exception{
        target=node;response=reply(node,2);save(response);failure=mode;
        byte[] identity=FriendsIdentityVault.saved.clone(),cache=FriendsConfigurationVault.saved.clone();
        for(String transport:List.of("awg","tcp")){
            String profile=new FriendsAccessAndroid(context).profile(node,transport);
            assertTrue(profile.contains(node.endsWith("1")?"192.0.2.10":"198.51.100.10"));
        }
        assertArrayEquals(identity,FriendsIdentityVault.saved);assertArrayEquals(cache,FriendsConfigurationVault.saved);
    }
    @Test public void bothNodesAndTransportsUseVerifiedCacheOnNetworkFailure()throws Exception{
        for(String node:ControlFriendsCatalog.GATEWAYS)selected(node,"NETWORK");
    }
    @Test public void challengeHttpSuccessDoesNotMaskMissingConfigurationResponse()throws Exception{
        failConfigurationOnly=true;failure="NETWORK";
        FriendsAccessAndroid request=new FriendsAccessAndroid(context,31000).observed("status-test","tcp");
        try{assertThrows(IOException.class,()->request.sessionProfiles(target,()->{}));
            assertEquals(2,calls);assertTrue(Diagnostics.events.stream().anyMatch(value->value.equals("status-test:CONFIG_FETCH:CONFIG_NETWORK:0")));
            assertFalse(Diagnostics.events.stream().anyMatch(value->value.equals("status-test:CONFIG_FETCH:CONFIG_NETWORK:200")));
        }finally{request.cancel();}
    }
    @Test public void bothNodesAndTransportsUseVerifiedCacheOn503()throws Exception{
        for(String node:ControlFriendsCatalog.GATEWAYS)selected(node,"503");
    }
    @Test public void timeoutIsAtMostThreeSecondsAndAutoCanReadBothProfiles()throws Exception{
        save(response);failure="TIMEOUT";
        var profiles=new FriendsAccessAndroid(context,31000).normalProfiles(target);
        assertEquals(Set.of(Transport.AWG,Transport.TCP),profiles.keySet());assertTrue(maximumTimeout<=3000);assertTrue(android.os.SystemClock.now<=4000);
    }
    @Test public void missingCacheRetainsNetworkAndServiceFailures(){
        for(String mode:List.of("NETWORK","503")){failure=mode;assertThrows(IOException.class,()->new FriendsAccessAndroid(context).profile(target,"tcp"));}
    }
    @Test public void denialDoesNotReturnCache(){
        save(response);for(String mode:List.of("401","403")){failure=mode;assertThrows(FriendsAccessAndroid.Denied.class,()->new FriendsAccessAndroid(context).profile(target,"tcp"));}
    }
    @Test public void configurationEndpointHasTheSameServiceAndDenialPolicy()throws Exception{
        failConfigurationOnly=true;selected(target,"503");
        failure="400";assertThrows(FriendsAccessAndroid.ConfigurationUnavailable.class,()->new FriendsAccessAndroid(context).profile(target,"tcp"));
        failure="403";assertThrows(FriendsAccessAndroid.Denied.class,()->new FriendsAccessAndroid(context).profile(target,"tcp"));
    }
    @Test public void rememberedDenialSurvivesNewAccessAndOutageUntilFreshValidatedSuccess()throws Exception{
        save(response);byte[] identity=FriendsIdentityVault.saved.clone();
        failure="403";assertThrows(FriendsAccessAndroid.Denied.class,()->new FriendsAccessAndroid(context).profile(target,"tcp"));
        failure="NETWORK";assertThrows(FriendsAccessAndroid.Denied.class,()->new FriendsAccessAndroid(context).profile(target,"tcp"));
        failure="OK";assertTrue(new FriendsAccessAndroid(context).profile(target,"tcp").contains("192.0.2.10"));
        failure="NETWORK";assertTrue(new FriendsAccessAndroid(context).profile(target,"tcp").contains("192.0.2.10"));
        assertArrayEquals(identity,FriendsIdentityVault.saved);
    }
    @Test public void denialMarkerDoesNotDiscardOtherNodesSequenceFloor(){
        save(reply(target,3),reply("nl-amsterdam-2",3));failure="403";
        assertThrows(FriendsAccessAndroid.Denied.class,()->new FriendsAccessAndroid(context).profile(target,"tcp"));
        failure="OK";assertThrows(IllegalArgumentException.class,()->new FriendsAccessAndroid(context).profile(target,"tcp"));
    }
    @Test public void failedDenialWriteStillRefusesCacheInTheCurrentProcess(){
        save(response);FriendsConfigurationVault.failAfter=1;failure="403";
        assertThrows(FriendsAccessAndroid.Denied.class,()->new FriendsAccessAndroid(context).profile(target,"tcp"));
        FriendsConfigurationVault.failAfter=-1;failure="NETWORK";
        assertThrows(FriendsAccessAndroid.Denied.class,()->new FriendsAccessAndroid(context).profile(target,"tcp"));
    }
    @Test public void freshHigherSequenceIsVerifiedAndSavedWithoutReplacingIdentity()throws Exception{
        save(reply(target,1));byte[] identity=FriendsIdentityVault.saved.clone();failure="OK";
        assertTrue(new FriendsAccessAndroid(context).profile(target,"tcp").contains("192.0.2.10"));
        assertEquals(2,FriendsConfigurationVault.writes);assertArrayEquals(identity,FriendsIdentityVault.saved);
        failure="NETWORK";assertTrue(new FriendsAccessAndroid(context).profile(target,"awg").contains("192.0.2.10"));
    }
    @Test public void badRequestIsServiceFailureInsteadOfAccessDenial(){
        save(response);failure="400";assertThrows(IOException.class,()->new FriendsAccessAndroid(context).profile(target,"tcp"));
    }
    @Test public void corruptedForeignAndWrongNodeCacheFailBeforeNetwork(){
        for(String kind:List.of("signature","device","node")){
            JsonObject entry=reply(target,2);
            if(kind.equals("signature"))entry.getAsJsonObject("catalog").addProperty("signature",Base64.getEncoder().encodeToString(new byte[64]));
            else entry.addProperty(kind.equals("device")?"device":"gateway_id",kind.equals("device")?"f".repeat(32):"nl-amsterdam-2");
            JsonObject cache=new JsonObject();cache.add(target,entry);FriendsConfigurationVault.saved=cache.toString().getBytes(StandardCharsets.UTF_8);
            assertThrows(IllegalArgumentException.class,()->new FriendsAccessAndroid(context).profile(target,"tcp"));assertEquals(0,calls);
        }
    }
    @Test public void lowerSequenceCacheCannotBypassOtherNodesAcceptedFloor(){
        save(reply(target,2),reply("nl-amsterdam-2",3));
        assertThrows(IllegalArgumentException.class,()->new FriendsAccessAndroid(context).profile(target,"tcp"));
    }
    @Test public void lowerSequenceCacheCanBeReplacedByFreshAcceptedSequence()throws Exception{
        save(reply(target,2),reply("nl-amsterdam-2",3));failure="OK";response=reply(target,3);
        assertTrue(new FriendsAccessAndroid(context).profile(target,"tcp").contains("192.0.2.10"));
    }
    @Test public void cancellationNeverStartsFromCache(){
        save(response);FriendsAccessAndroid access=new FriendsAccessAndroid(context);access.cancel();
        assertThrows(IOException.class,()->access.profile(target,"tcp"));assertEquals(0,calls);
    }
    @Test public void unreadableVaultCannotBecomeMissingCache(){
        save(response);FriendsConfigurationVault.failRead=true;
        assertThrows(IOException.class,()->new FriendsAccessAndroid(context).profile(target,"tcp"));assertEquals(0,calls);
    }
    @Test public void outerDeadlineCannotBeExtendedByCache(){
        save(response);failure="TIMEOUT";
        assertThrows(IOException.class,()->new FriendsAccessAndroid(context,1500).normalProfiles(target));
        assertEquals(1500,android.os.SystemClock.now);
    }
    @Test public void unresolvedRefreshAfterRestartCannotUseCache()throws Exception{
        save(response);JsonObject cache=ControlJson.parse(FriendsConfigurationVault.saved).getAsJsonObject();
        JsonObject pending=new JsonObject();pending.addProperty(target,UUID.randomUUID().toString());cache.add("_pending",pending);
        FriendsConfigurationVault.saved=cache.toString().getBytes(StandardCharsets.UTF_8);failure="NETWORK";
        assertThrows(IOException.class,()->new FriendsAccessAndroid(context).profile(target,"tcp"));
        assertTrue(ControlJson.parse(FriendsConfigurationVault.saved).getAsJsonObject().has("_pending"));
        failure="OK";assertTrue(new FriendsAccessAndroid(context).profile(target,"tcp").contains("192.0.2.10"));
        assertFalse(ControlJson.parse(FriendsConfigurationVault.saved).getAsJsonObject().has("_pending"));
    }
    @Test public void failedDenialWriteRemainsBlockedAfterProcessMemoryLoss()throws Exception{
        save(response);FriendsConfigurationVault.failAfter=1;failure="403";
        assertThrows(FriendsAccessAndroid.Denied.class,()->new FriendsAccessAndroid(context).profile(target,"tcp"));
        var refusals=FriendsAccessAndroid.class.getDeclaredField("configurationRefusals");refusals.setAccessible(true);
        ((Set<?>)refusals.get(null)).clear();FriendsConfigurationVault.failAfter=-1;failure="NETWORK";
        assertThrows(IOException.class,()->new FriendsAccessAndroid(context).profile(target,"tcp"));
        assertTrue(ControlJson.parse(FriendsConfigurationVault.saved).getAsJsonObject().has("_pending"));
    }
    @Test public void failedIntentPersistenceStopsBeforeNetwork(){
        save(response);FriendsConfigurationVault.failWrite=true;
        assertThrows(IOException.class,()->new FriendsAccessAndroid(context).profile(target,"tcp"));assertEquals(0,calls);
    }
    void freshCache()throws Exception{
        save(response);JsonObject cache=ControlJson.parse(FriendsConfigurationVault.saved).getAsJsonObject();
        JsonObject checked=new JsonObject();checked.addProperty(target,System.currentTimeMillis()/1000);cache.add("_checked_at",checked);
        FriendsConfigurationVault.saved=cache.toString().getBytes(StandardCharsets.UTF_8);
    }
    @Test public void freshCacheReturnsImmediatelyAndLateDenialReachesSession()throws Exception{
        freshCache();failure="403";failConfigurationOnly=true;blockedRelease=new CountDownLatch(1);blockedEntered=new CountDownLatch(1);
        CountDownLatch refused=new CountDownLatch(1);FriendsAccessAndroid access=new FriendsAccessAndroid(context,61000);
        try{
            long start=System.nanoTime();assertEquals(2,access.sessionProfiles(target,refused::countDown).size());
            assertTrue(TimeUnit.NANOSECONDS.toMillis(System.nanoTime()-start)<1000);assertTrue(blockedEntered.await(2,TimeUnit.SECONDS));
            blockedRelease.countDown();assertTrue(refused.await(2,TimeUnit.SECONDS));
            failure="NETWORK";assertThrows(FriendsAccessAndroid.Denied.class,()->new FriendsAccessAndroid(context).profile(target,"tcp"));
        }finally{blockedRelease.countDown();access.cancel();}
    }
    @Test public void namesWaitOnlyWhenTheStartHasToWaitForTheServer()throws Exception{
        List<String> waited=new ArrayList<>();
        for(String saved:List.of("fresh","old","none")){
            reset();if(saved.equals("fresh"))freshCache();else if(saved.equals("old"))save(response);
            FriendsAccessAndroid access=new FriendsAccessAndroid(context,31000);
            try{access.sessionProfiles(target,()->{},()->{assertEquals("Before the first request",0,calls);waited.add(saved);});assertNotEquals("none",saved);}
            catch(FriendsAccessAndroid.Denied refused){throw refused;}
            catch(IOException noCopy){assertEquals("none",saved);}
            finally{while(access.refreshingConfiguration())Thread.sleep(1);access.cancel();}
        }
        assertEquals(List.of("old","none"),waited);
        // A VPN that cannot be closed ends the start before the server is asked.
        reset();FriendsAccessAndroid access=new FriendsAccessAndroid(context,31000);
        assertThrows(ConnectivityOrchestrator.Rejected.class,()->access.sessionProfiles(target,()->{},()->{throw new ConnectivityOrchestrator.Rejected(ConnectivityOrchestrator.Failure.AUTH);}));
        assertEquals(0,calls);
    }
    FriendsAccessAndroid throughVpn(){return new FriendsAccessAndroid(context,46000).throughTunnel(VpnHealth.SOURCE);}
    /** A later start: the settings server cannot be reached directly, only a saved copy helps. */
    boolean startsWithoutServer()throws Exception{
        failure="NETWORK";FriendsAccessAndroid access=new FriendsAccessAndroid(context,31000);
        try{return access.sessionProfiles(target,()->{}).keySet().equals(Set.of(Transport.AWG,Transport.TCP));}
        catch(FriendsAccessAndroid.Denied refused){throw refused;}
        catch(IOException noCopy){return false;}
        finally{while(access.refreshingConfiguration())Thread.sleep(1);access.cancel();}
    }
    @Test public void blockedServerIsAskedThroughTheRunningVpnForLaterStarts()throws Exception{
        for(String node:ControlFriendsCatalog.GATEWAYS){
            reset();target=node;response=reply(node,2);
            assertFalse(startsWithoutServer());
            assertTrue(throughVpn().renewConfiguration(node));assertEquals(2,vpnCalls);
            assertTrue(startsWithoutServer());
        }
    }
    @Test public void withoutTheVpnNothingIsSentThroughThePhysicalNetwork()throws Exception{
        save(response);failure="OK";VpnHealth.network=null;
        assertThrows(IOException.class,()->throughVpn().renewConfiguration(target));
        assertThrows(IOException.class,()->new FriendsAccessAndroid(context,46000).throughTunnel("10.83.0.2").renewConfiguration(target));
        assertEquals(0,calls);assertTrue(startsWithoutServer());
    }
    @Test public void unavailableServerLeavesTheSavedCopyUsable()throws Exception{
        for(String mode:List.of("NETWORK","TIMEOUT","429","503")){
            reset();save(response);vpnFailure=mode;byte[] before=FriendsConfigurationVault.saved.clone();
            assertThrows(mode,IOException.class,()->throughVpn().renewConfiguration(target));
            assertArrayEquals(mode,before,FriendsConfigurationVault.saved);assertTrue(mode,startsWithoutServer());
        }
    }
    @Test public void freshCopyIsNotRequestedAgainAndAnOldOneIs()throws Exception{
        freshCache();assertFalse(throughVpn().renewConfiguration(target));assertEquals(0,calls);
        JsonObject cache=ControlJson.parse(FriendsConfigurationVault.saved).getAsJsonObject();
        cache.getAsJsonObject("_checked_at").addProperty(target,System.currentTimeMillis()/1000-ConfigurationRefresh.FRESH_SECONDS-1);
        FriendsConfigurationVault.saved=cache.toString().getBytes(StandardCharsets.UTF_8);
        assertTrue(throughVpn().renewConfiguration(target));assertEquals(2,vpnCalls);
        assertFalse(throughVpn().renewConfiguration(target));assertEquals(2,calls);
    }
    @Test public void unusableFreshCopyIsRequestedAgain()throws Exception{
        freshCache();JsonObject cache=ControlJson.parse(FriendsConfigurationVault.saved).getAsJsonObject();
        JsonObject pending=new JsonObject();pending.addProperty(target,UUID.randomUUID().toString());cache.add("_pending",pending);
        FriendsConfigurationVault.saved=cache.toString().getBytes(StandardCharsets.UTF_8);
        assertFalse(startsWithoutServer());assertTrue(throughVpn().renewConfiguration(target));assertTrue(startsWithoutServer());
    }
    @Test public void refusalThroughTheVpnIsRememberedUntilAValidatedAnswer()throws Exception{
        for(String code:List.of("401","403")){
            reset();save(response);vpnFailure=code;
            assertThrows(FriendsAccessAndroid.Denied.class,()->throughVpn().renewConfiguration(target));
            assertThrows(FriendsAccessAndroid.Denied.class,this::startsWithoutServer);
            vpnFailure="OK";assertTrue(throughVpn().renewConfiguration(target));assertTrue(startsWithoutServer());
        }
    }
    @Test public void refusalOfAFreshCopyIsCheckedAgainThroughTheVpn()throws Exception{
        freshCache();failure="403";
        assertThrows(FriendsAccessAndroid.Denied.class,()->new FriendsAccessAndroid(context).profile(target,"tcp"));
        assertThrows(FriendsAccessAndroid.Denied.class,this::startsWithoutServer);
        assertTrue(throughVpn().renewConfiguration(target));assertTrue(startsWithoutServer());
    }
    @Test public void answerThroughTheVpnPassesTheSameChecks()throws Exception{
        for(String kind:List.of("signature","device","node","sequence")){
            reset();save(reply(target,3));byte[] before=FriendsConfigurationVault.saved.clone();
            response=reply(target,kind.equals("sequence")?2:3);
            if(kind.equals("signature"))response.getAsJsonObject("catalog").addProperty("signature",Base64.getEncoder().encodeToString(new byte[64]));
            else if(!kind.equals("sequence"))response.addProperty(kind.equals("device")?"device":"gateway_id",kind.equals("device")?"f".repeat(32):"nl-amsterdam-2");
            assertThrows(kind,IllegalArgumentException.class,()->throughVpn().renewConfiguration(target));
            JsonObject cache=ControlJson.parse(FriendsConfigurationVault.saved).getAsJsonObject();cache.remove("_pending");
            assertEquals(kind,ControlJson.parse(before),cache);
        }
    }
    @Test public void onlySettingsUseTheVpnRoute(){
        failure="OK";assertThrows(IllegalArgumentException.class,()->throughVpn().deviceStatus());assertEquals(0,calls);
    }
    @Test public void endOfTheSessionKeepsAnAnswerThatHasArrived()throws Exception{
        FriendsAccessAndroid access=throughVpn();received=access::cancel;
        assertTrue(access.renewConfiguration(target));assertTrue(startsWithoutServer());
    }
    @Test public void endOfTheSessionStopsAWaitingRequestAndKeepsTheSavedCopy()throws Exception{
        save(response);blockedRelease=new CountDownLatch(1);blockedEntered=new CountDownLatch(1);
        FriendsAccessAndroid access=throughVpn();ExecutorService worker=Executors.newSingleThreadExecutor();
        try{
            Future<Boolean> waiting=worker.submit(()->access.renewConfiguration(target));
            assertTrue(blockedEntered.await(2,TimeUnit.SECONDS));access.cancel();blockedRelease.countDown();
            assertTrue(assertThrows(ExecutionException.class,()->waiting.get(2,TimeUnit.SECONDS)).getCause() instanceof IOException);
            blockedRelease=null;assertTrue(startsWithoutServer());
        }finally{if(blockedRelease!=null)blockedRelease.countDown();worker.shutdownNow();}
        FriendsAccessAndroid ended=throughVpn();ended.cancel();calls=0;
        assertThrows(IOException.class,()->ended.renewConfiguration(target));assertEquals(0,calls);
    }
    /** As in ConnectionService: an attempt holds the lock of the control journal from start to finish. */
    static <T> T attempt(Callable<T> action)throws Exception{
        Object owner=new Object();ControlOperations.APP.claim(owner);
        try{
            FutureTask<T> task=new FutureTask<>(action);ControlOperations.APP.session(owner,task);
            try{return task.get();}catch(ExecutionException failed){throw (Exception)failed.getCause();}
        }finally{ControlOperations.APP.release(owner);}
    }
    @Test public void theAttemptReceivesTheSettingsItWaitsFor()throws Exception{
        String renewed="22222222-2222-4222-8222-222222222222";
        for(String node:ControlFriendsCatalog.GATEWAYS)for(boolean copy:new boolean[]{false,true}){
            reset();target=node;if(copy)save(reply(node,2));
            failure="OK";response=reply(node,3);response.addProperty("tcp_id",renewed);
            FriendsAccessAndroid access=new FriendsAccessAndroid(context,31000);
            try{
                long start=System.nanoTime();var selected=attempt(()->access.sessionProfiles(node,()->{throw new AssertionError();}));
                assertTrue(TimeUnit.NANOSECONDS.toMillis(System.nanoTime()-start)<2000);
                assertEquals(Set.of(Transport.AWG,Transport.TCP),selected.keySet());assertTrue(selected.get(Transport.TCP).contains(renewed));assertEquals(2,calls);
            }finally{access.cancel();}
        }
    }
    @Test public void refusalReachesTheAttemptThatIsStillRunning()throws Exception{
        freshCache();failure="403";CountDownLatch refused=new CountDownLatch(1);FriendsAccessAndroid access=new FriendsAccessAndroid(context,31000);
        try{assertTrue(attempt(()->{access.sessionProfiles(target,refused::countDown);return refused.await(2,TimeUnit.SECONDS);}));}
        finally{access.cancel();}
    }
    @Test public void aFailedRefreshIsNotTheReasonOfAStartFromTheSavedCopy()throws Exception{
        for(boolean copy:new boolean[]{true,false})for(String mode:List.of("NETWORK","503")){
            reset();if(copy)save(response);failure=mode;String code=mode.equals("503")?"CONFIG_SERVICE":"CONFIG_NETWORK";
            FriendsAccessAndroid access=new FriendsAccessAndroid(context,31000).observed(Diagnostics.journal.begin("awg",target,"WIFI",System.currentTimeMillis()),"awg");
            try{
                if(copy){
                    assertEquals(2,access.sessionProfiles(target,()->{}).size());
                    // The refresh fails behind the start, in a thread of its own. A session closed before that says nothing about it.
                    long until=System.nanoTime()+TimeUnit.SECONDS.toNanos(5);
                    while(!Diagnostics.journal.latest(System.currentTimeMillis()).getAsJsonArray("events").toString().contains(code)&&System.nanoTime()<until)Thread.sleep(1);
                }
                else assertThrows(IOException.class,()->access.sessionProfiles(target,()->{}));
            }finally{access.cancel();}
            JsonObject attempt=Diagnostics.journal.latest(System.currentTimeMillis());
            assertTrue(attempt.getAsJsonArray("events").toString().contains(code));
            assertEquals(copy?"NONE":code,attempt.get("first_error").getAsString());
        }
    }
    @Test public void withoutASavedCopyTheAttemptWaitsLonger()throws Exception{
        failure="OK";blockedRelease=new CountDownLatch(1);blockedEntered=new CountDownLatch(1);
        ScheduledExecutorService server=Executors.newSingleThreadScheduledExecutor();FriendsAccessAndroid access=new FriendsAccessAndroid(context,31000);
        try{
            server.schedule(blockedRelease::countDown,ConfigurationRefresh.WAIT_MS+400,TimeUnit.MILLISECONDS);
            assertEquals(2,attempt(()->access.sessionProfiles(target,()->{throw new AssertionError();})).size());
        }finally{blockedRelease.countDown();access.cancel();server.shutdownNow();}
    }
    @Test public void slowRefreshDoesNotChangeTheSelectedSessionProfiles()throws Exception{
        save(response);failure="OK";response=reply(target,3);response.addProperty("tcp_id","22222222-2222-4222-8222-222222222222");
        blockedRelease=new CountDownLatch(1);blockedEntered=new CountDownLatch(1);FriendsAccessAndroid access=new FriendsAccessAndroid(context,61000);
        try{
            long start=System.nanoTime();var selected=access.sessionProfiles(target,()->{throw new AssertionError();});
            long elapsed=TimeUnit.NANOSECONDS.toMillis(System.nanoTime()-start);
            assertTrue(elapsed>=2900&&elapsed<4000);assertTrue(selected.get(Transport.TCP).contains("11111111-1111-4111-8111-111111111111"));
            assertTrue(blockedEntered.await(2,TimeUnit.SECONDS));blockedRelease.countDown();
            long until=System.nanoTime()+TimeUnit.SECONDS.toNanos(2);while(FriendsConfigurationVault.writes<2&&System.nanoTime()<until)Thread.sleep(5);
            assertEquals(2,FriendsConfigurationVault.writes);
            assertTrue(selected.get(Transport.TCP).contains("11111111-1111-4111-8111-111111111111"));
            failure="NETWORK";assertTrue(new FriendsAccessAndroid(context).profile(target,"tcp").contains("22222222-2222-4222-8222-222222222222"));
        }finally{blockedRelease.countDown();access.cancel();}
    }
}
