package com.familyconnect.app;

import android.content.Context;
import com.google.gson.*;
import java.io.*;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.security.KeyStore;
import java.util.*;
import javax.net.ssl.HttpsURLConnection;
import static com.familyconnect.app.ControlJson.*;

/** One-use invitation activation; later requests prove the persisted device identity. */
final class FriendsAccessAndroid {
    static final int CONFIGURATION_BUDGET_MS=3000;
    // Also retain a known refusal if Android cannot persist its encrypted tombstone.
    // Access is serialized with the configuration vault by FriendsConfigurationVault.LOCK.
    private static final Set<String> configurationRefusals=new HashSet<>();
    private final Context context;
    private final boolean direct;
    private ChatCarrier chatCarrier;
    private long deadline=Long.MAX_VALUE;
    private volatile HttpsURLConnection pending;
    private volatile boolean cancelled;
    private volatile ControlRnsAndroid readinessRelay;
    private volatile ProvisioningCarrier provisioningCarrier;
    private ReadinessFetchTrace fetchTrace;
    private volatile ConfigurationRefresh<?> configurationRefresh;
    private String diagnosticId="",diagnosticMode="none";
    private volatile int configurationStatus;
    private String tunnelSource;
    static final class Denied extends FriendsReadinessProtocol.AuthorizationFailure {}
    static final class Conflict extends Exception {}
    static final class SupportRateLimited extends IOException {}
    static final class ConfigurationUnavailable extends IOException {
        final int status;
        ConfigurationUnavailable(int status){super("Configuration service unavailable");this.status=status;}
    }
    static final class ConfigurationStorage extends IOException { ConfigurationStorage(Exception cause){super("Configuration storage unavailable",cause);} }
    FriendsAccessAndroid observed(String id,String mode){diagnosticId=id;diagnosticMode=mode;return this;}
    /** Settings only, and only inside the running VPN with this address: no physical network is used instead. */
    FriendsAccessAndroid throughTunnel(String source){tunnelSource=source;return this;}
    int configurationStatus(){return configurationStatus;}
    boolean refreshingConfiguration(){ConfigurationRefresh<?> refresh=configurationRefresh;return refresh!=null&&refresh.running();}
    static ConnectionAttempts.Code configurationCode(Throwable failure){
        if(failure instanceof Denied)return ConnectionAttempts.Code.ACCESS_DENIED;
        if(failure instanceof ConfigurationStorage)return ConnectionAttempts.Code.STORAGE_FAILED;
        if(failure instanceof ConfigurationUnavailable)return ConnectionAttempts.Code.CONFIG_SERVICE;
        if(failure instanceof IllegalArgumentException||failure instanceof SecurityException)return ConnectionAttempts.Code.CONFIG_INVALID;
        if(failure instanceof IOException)return ConnectionAttempts.Code.CONFIG_NETWORK;
        if(failure instanceof InterruptedException)return ConnectionAttempts.Code.CANCELLED;
        return ConnectionAttempts.Code.INTERNAL;
    }
    private void configurationNote(ConnectionAttempts.Stage stage,ConnectionAttempts.Result result,ConnectionAttempts.Code code,ConnectionAttempts.Source source,long duration){
        if(!diagnosticId.isEmpty())Diagnostics.attempt(context,diagnosticId,stage,diagnosticMode,result,code,source,configurationStatus,duration);
    }
    FriendsAccessAndroid(Context context){this(context,false);}
    FriendsAccessAndroid(Context context,boolean direct){this.context=context;this.direct=direct;}
    FriendsAccessAndroid(Context context,long deadline){this(context,true);this.deadline=deadline;}
    FriendsAccessAndroid(Context context,long deadline,ReadinessFetchTrace trace){this(context,deadline);fetchTrace=trace;}
    FriendsAccessAndroid(Context context,ChatCarrier carrier){this(context,true);this.chatCarrier=carrier;this.deadline=android.os.SystemClock.elapsedRealtime()+60000;}
    void cancel(){cancelled=true;ConfigurationRefresh<?> refresh=configurationRefresh;if(refresh!=null)refresh.cancel();HttpsURLConnection connection=pending;if(connection!=null)connection.disconnect();ControlRnsAndroid relay=readinessRelay;if(relay!=null)relay.cancel();ProvisioningCarrier carrier=provisioningCarrier;if(carrier!=null)carrier.close();}
    boolean usedProvisioning(){return provisioningCarrier!=null;}
    private int remaining(int maximum)throws IOException{
        long remaining=deadline-android.os.SystemClock.elapsedRealtime();
        if(cancelled||Thread.currentThread().isInterrupted())throw new IOException("Cancelled");
        if(remaining<=0)throw new java.net.SocketTimeoutException("Expired");
        return (int)Math.min(maximum,remaining);
    }
    private boolean present(String name,String alias)throws Exception{
        File file=new File(context.getNoBackupFilesDir(),name);KeyStore keys=KeyStore.getInstance("AndroidKeyStore");keys.load(null);
        return keys.containsAlias(alias)||file.exists()||new File(file+".bak").exists()||new File(file+".new").exists();
    }
    private ControlIdentity identity(boolean create)throws Exception{
        FriendsIdentityVault vault=new FriendsIdentityVault(context);
        if(present("friends-identity.enc","family-connect-friends-identity-v1"))return vault.load();
        if(!create)throw new Denied();return vault.create();
    }
    private JsonObject post(String path,JsonObject body)throws Exception{
        return post(path,body,null);
    }
    private JsonObject post(String path,JsonObject body,String requestId)throws Exception{
        if(chatCarrier!=null){
            require(path.equals("/friends/chat/challenge")||path.equals("/friends/chat/register"));
            try{return directPost(path,body,requestId);}
            catch(javax.net.ssl.SSLException trustFailure){throw trustFailure;}
            catch(IOException unavailable){return chatCarrier.request(path,body.toString(),remaining(30000));}
        }
        return directPost(path,body,requestId);
    }
    private JsonObject directPost(String path,JsonObject body,String requestId)throws Exception{
        try{return directPostObserved(path,body,requestId);}
        catch(Exception failure){if(fetchTrace!=null)fetchTrace.failed(failure);throw failure;}
    }
    private JsonObject directPostObserved(String path,JsonObject body,String requestId)throws Exception{
        boolean configuration=path.startsWith("/friends/gateway-configuration/")||path.startsWith("/friends/configuration/")||path.startsWith("/friends/server-configuration/")
            ||path.equals("/friends/challenge")&&body.has("purpose")&&(body.get("purpose").getAsString().startsWith("gateway:")||body.get("purpose").getAsString().startsWith("server:")||body.get("purpose").getAsString().matches("ru|nl"));
        if(configuration)configurationStatus=0;
        require(tunnelSource==null||configuration);
        remaining(5000);
        require(path.matches("/friends/(challenge|activate|restricted-readiness(/(challenge|ack-challenge|ack))?|configuration/(ru|nl)|gateway-configuration/nl-amsterdam-[12]|server-configuration/[a-z]{2}-[a-z]{2,20}-[1-9][0-9]?|chat/(challenge|register)|referral/(issue|claim)|device/(status|subscription|support|diagnostics)|notices/device/(role|publish|list|edit))")||path.equals("/friends/device/technical-metadata/v1"));
        boolean viaVpn=ReadinessBootstrapRoute.allowed(path)&&"on".equals(ConnectionService.status)&&"ok".equals(ConnectionService.healthStatus);
        if(fetchTrace!=null){fetchTrace.request(path,direct&&!viaVpn?ReadinessFetchTrace.Route.HTTPS_UNDERLAY:ReadinessFetchTrace.Route.HTTPS_VPN);fetchTrace.stage(ReadinessFetchTrace.Stage.OPEN_NETWORK);}
        HttpsURLConnection connection=tunnelSource!=null?tunnelHttps("https://185.251.89.19:8443"+path):direct&&!viaVpn?new ChatNetworkAndroid(context).openHttps("https://185.251.89.19:8443"+path,fetchTrace):(HttpsURLConnection)new URL("https://185.251.89.19:8443"+path).openConnection();
        pending=connection;
        try{
            connection.setConnectTimeout(remaining(5000));connection.setReadTimeout(remaining(15000));connection.setInstanceFollowRedirects(false);connection.setUseCaches(false);connection.setRequestMethod("POST");connection.setDoOutput(true);connection.setRequestProperty("Content-Type","application/json");
            for(Map.Entry<String,String> header:FriendsReadinessProtocol.wireHeaders(requestId).entrySet())connection.setRequestProperty(header.getKey(),header.getValue());
            byte[] raw=FriendsReadinessProtocol.wireBytes(body);require(raw.length<=((path.equals("/friends/notices/device/publish")||path.equals("/friends/notices/device/edit"))?32768:8192));connection.setFixedLengthStreamingMode(raw.length);
            if(fetchTrace!=null)fetchTrace.stage(ReadinessFetchTrace.Stage.CONNECT_TLS_WRITE);
            try(OutputStream out=connection.getOutputStream()){out.write(raw);}finally{Arrays.fill(raw,(byte)0);}
            connection.setReadTimeout(remaining(15000));int status=connection.getResponseCode();SubscriptionRequest.status(path,status);if((path.equals("/friends/device/diagnostics")||path.equals("/friends/device/technical-metadata/v1"))&&status==429)throw new SupportRateLimited();if(fetchTrace!=null)fetchTrace.status(status);if(path.equals("/friends/restricted-readiness/challenge"))FriendsReadinessProtocol.challengeStatus(status);if(status==409)throw new Conflict();
            if(configuration)configurationStatus=status;
            if(status==401||status==403||status==400&&!configuration&&!path.startsWith("/friends/restricted-readiness"))throw new Denied();
            if(configuration&&status!=200)throw new ConfigurationUnavailable(status);
            if(path.equals("/friends/restricted-readiness")&&(status==429||status>=500&&status<=599))throw new FriendsReadinessProtocol.Unavailable();if(status!=200)throw new IOException("Test access unavailable");
            ByteArrayOutputStream bytes=new ByteArrayOutputStream();long deadline=System.nanoTime()+20_000_000_000L;
            if(fetchTrace!=null)fetchTrace.stage(ReadinessFetchTrace.Stage.READ_BODY);
            try(InputStream input=connection.getInputStream()){byte[] buffer=new byte[1024];while(true){connection.setReadTimeout(remaining(15000));int count=input.read(buffer);if(count==-1)break;
                if(bytes.size()+count>(path.equals("/friends/notices/device/list")?1048576:path.equals("/friends/restricted-readiness")?65536:16384)){
                    if(path.equals(SubscriptionRequest.PATH))throw new SubscriptionRequest.InvalidResponse();
                    if(path.equals("/friends/restricted-readiness/challenge"))throw new FriendsReadinessProtocol.ChallengeFailure(FriendsReadinessProtocol.ChallengeCode.CHALLENGE_INCOMPATIBLE_RESPONSE);throw new IOException();}
                if(System.nanoTime()>deadline)throw new java.net.SocketTimeoutException();if(Thread.currentThread().isInterrupted())throw new IOException();bytes.write(buffer,0,count);}}
            if(fetchTrace!=null)fetchTrace.stage(ReadinessFetchTrace.Stage.PARSE);
            try{return parse(bytes.toByteArray()).getAsJsonObject();}
            catch(Exception failure){if(path.equals(SubscriptionRequest.PATH))throw new SubscriptionRequest.InvalidResponse();if(path.equals("/friends/restricted-readiness/challenge"))throw new FriendsReadinessProtocol.ChallengeFailure(FriendsReadinessProtocol.ChallengeCode.CHALLENGE_INCOMPATIBLE_RESPONSE);throw failure;}
        }finally{connection.disconnect();pending=null;}
    }
    private HttpsURLConnection tunnelHttps(String address)throws IOException{
        android.net.Network tunnel=new VpnHealth(context).find(tunnelSource);
        if(tunnel==null)throw new IOException("VPN network unavailable");
        return (HttpsURLConnection)tunnel.openConnection(new URL(address));
    }
    private JsonObject proof(ControlIdentity identity,String purpose,String invitation)throws Exception{
        JsonObject request=new JsonObject();request.addProperty("public_identity",Base64.getEncoder().encodeToString(identity.publicIdentity()));request.addProperty("wireguard_public_key",identity.wireguardPublicKey());request.addProperty("purpose",purpose);request.addProperty("invitation",invitation);
        JsonObject challenge=post("/friends/challenge",request);fields(challenge,"challenge expires_at audience");
        long now=System.currentTimeMillis()/1000,expiry=integer(challenge.get("expires_at"),1);require(expiry>now&&expiry-now<=120&&text(challenge.get("audience")).equals("family-connect/enrollment/v1"));
        return identity.proveTransportKey(text(challenge.get("challenge")));
    }
    JsonObject subscription(ControlIdentity identity)throws Exception{
        String device=identity.reference();
        return SubscriptionRequest.fetch(new SubscriptionRequest.Exchange(){
            public String device(){return device;}
            public JsonObject proof(String purpose)throws Exception{
                try{return FriendsAccessAndroid.this.proof(identity,purpose,"");}
                catch(Denied rejected){throw new SubscriptionRequest.IdentityRejected();}
                catch(IllegalArgumentException invalid){throw new SubscriptionRequest.InvalidResponse();}
            }
            public JsonObject post(String path,JsonObject proof)throws Exception{
                try{return FriendsAccessAndroid.this.post(path,proof);}
                catch(Denied rejected){throw new SubscriptionRequest.IdentityRejected();}
            }
        });
    }
    byte[] restrictedReadiness(ControlIdentity identity,OwnerPrewarmReceipt receipt)throws Exception{
        return restrictedReadiness(identity,receipt,null);
    }
    byte[] restrictedReadiness(ControlIdentity identity,OwnerPrewarmReceipt receipt,String gateway)throws Exception{
        try(ProvisioningTestGate.Permit permit=ProvisioningTestGate.enter(context)){
            permit.requireAvailable();
            ReadinessBootstrapRoute route=new ReadinessBootstrapRoute(this::post,this::relayPost,(path,body,id)->{
                remaining(1);
                if(provisioningCarrier==null)synchronized(RestrictedVault.LOCK){
                    byte[] usable=FriendsRestricted.cache(context,identity,gateway).usable(System.currentTimeMillis()/1000);
                    if(usable!=null){java.util.Arrays.fill(usable,(byte)0);throw new FriendsReadinessProtocol.Unavailable();}
                }
                if(provisioningCarrier==null)provisioningCarrier=new ProvisioningCarrier(context,gateway,deadline,fetchTrace);
                try{remaining(1);if(fetchTrace!=null)fetchTrace.request(path,ReadinessFetchTrace.Route.PROVISIONING);return provisioningCarrier.post(path,body,id);}
                catch(Exception failure){if(fetchTrace!=null)fetchTrace.failed(failure);provisioningCarrier.close();throw failure;}
            });
            try{
                byte[] result=FriendsReadinessProtocol.fetch(RestrictedGateway.route(route::post,gateway),identity,receipt);
                if(provisioningCarrier!=null){
                    try(ControlIdentity current=new FriendsIdentityVault(context).load()){
                        remaining(1);
                        if(!java.security.MessageDigest.isEqual(current.publicIdentity(),identity.publicIdentity())||!current.wireguardPublicKey().equals(identity.wireguardPublicKey()))throw new SecurityException("Provisioning recipient changed");
                    }catch(Exception failure){java.util.Arrays.fill(result,(byte)0);throw failure;}
                }
                if(fetchTrace!=null)fetchTrace.stage(ReadinessFetchTrace.Stage.COMPLETE);
                return result;
            }catch(Exception failure){if(fetchTrace!=null)fetchTrace.failed(failure);throw failure;}
        }finally{closeReadinessRelay();ProvisioningCarrier carrier=provisioningCarrier;if(carrier!=null)carrier.close();}
    }
    void readinessAck(ControlIdentity identity,JsonObject receipt)throws Exception{
        readinessAck(identity,receipt,null);
    }
    void readinessAck(ControlIdentity identity,JsonObject receipt,String gateway)throws Exception{
        try(ProvisioningTestGate.Permit permit=ProvisioningTestGate.enter(context)){
            permit.requireAvailable();
            ReadinessBootstrapRoute route=new ReadinessBootstrapRoute(this::post,this::relayPost);
            FriendsReadinessProtocol.acknowledge(RestrictedGateway.route(route::post,gateway),identity,receipt);
        }finally{closeReadinessRelay();}
    }
    private JsonObject relayPost(String path,JsonObject body,String requestId)throws Exception{
        if(fetchTrace!=null)fetchTrace.request(path,ReadinessFetchTrace.Route.RNS);
        try{return relayPostObserved(path,body,requestId);}
        catch(Exception failure){if(fetchTrace!=null)fetchTrace.failed(failure);throw failure;}
    }
    private JsonObject relayPostObserved(String path,JsonObject body,String requestId)throws Exception{
        remaining(1);
        if(fetchTrace!=null)fetchTrace.stage(ReadinessFetchTrace.Stage.RELAY_OPEN);
        if(readinessRelay==null){readinessRelay=new ControlRnsAndroid(context,deadline);readinessRelay.openReadiness(fetchTrace);}
        if(fetchTrace!=null)fetchTrace.stage(ReadinessFetchTrace.Stage.RELAY_REQUEST);
        JsonObject envelope=parse(readinessRelay.requestReadiness(path,FriendsReadinessProtocol.wireBytes(body))).getAsJsonObject();
        fields(envelope,"status body");int status=(int)integer(envelope.get("status"),100);require(status<=599);
        if(fetchTrace!=null)fetchTrace.status(status);
        if(path.equals("/friends/restricted-readiness/challenge"))FriendsReadinessProtocol.challengeStatus(status);
        if(status==401||status==403)throw new Denied();
        if(status==409)throw new Conflict();
        if(status==429||status>=500)throw new FriendsReadinessProtocol.Unavailable();
        if(status!=200)throw new IOException("Readiness relay rejected request");
        byte[] raw=ControlProtocol.base64(text(envelope.get("body")),true);
        require(raw.length>0&&raw.length<=65536);remaining(1);
        try{return parse(raw).getAsJsonObject();}finally{Arrays.fill(raw,(byte)0);}
    }
    private void closeReadinessRelay(){ControlRnsAndroid relay=readinessRelay;readinessRelay=null;if(relay!=null)relay.close();}
    void activate(String invitation)throws Exception{
        try(ControlIdentity identity=identity(true)){
            JsonObject result=post("/friends/activate",proof(identity,"activate",invitation));fields(result,"device status");
            require(text(result.get("device")).equals(identity.reference())&&text(result.get("status")).equals("active"));
        }
    }
    String register(String invitationToken) throws Exception {
        try(ControlIdentity identity=identity(true)) {
            String invitation="";
            if(!invitationToken.isEmpty()){
                require(invitationToken.matches("[0-9a-f]{64}"));
                JsonObject request=new JsonObject();request.addProperty("token",invitationToken);request.addProperty("request_id",identity.reference());
                JsonObject claim=post("/friends/referral/claim",request);fields(claim,"invitation status");
                invitation=text(claim.get("invitation"));require(invitation.matches("FC-(?:[A-F0-9]{4}-){7}[A-F0-9]{4}"));
                require(text(claim.get("status")).equals("issued")||text(claim.get("status")).equals("activated"));
            }
            JsonObject result=post("/friends/activate",proof(identity,"activate",invitation));
            fields(result,"device status");
            require(text(result.get("device")).equals(identity.reference())&&text(result.get("status")).equals("active"));
            return identity.reference();
        }
    }
    String deviceStatus() throws Exception {
        try(ControlIdentity identity=identity(false)) {
            JsonObject request=new JsonObject();
            request.addProperty("public_identity",Base64.getEncoder().encodeToString(identity.publicIdentity()));
            request.addProperty("wireguard_public_key",identity.wireguardPublicKey());
            request.addProperty("purpose","status");
            request.addProperty("invitation","");
            JsonObject challenge=post("/friends/challenge",request);fields(challenge,"challenge expires_at audience");
            long now=System.currentTimeMillis()/1000,expiry=integer(challenge.get("expires_at"),1);
            require(expiry>now&&expiry-now<=120&&text(challenge.get("audience")).equals("family-connect/enrollment/v1"));
            JsonObject result=post("/friends/device/status",identity.proveTransportKey(text(challenge.get("challenge"))));
            fields(result,"device registered revoked active");
            require(text(result.get("device")).equals(identity.reference()));
            require(result.get("registered").isJsonPrimitive()&&result.get("registered").getAsJsonPrimitive().isBoolean());
            require(result.get("revoked").isJsonPrimitive()&&result.get("revoked").getAsJsonPrimitive().isBoolean());
            require(result.get("active").isJsonPrimitive()&&result.get("active").getAsJsonPrimitive().isBoolean());
            return result.get("active").getAsBoolean()?text(result.get("device")):"";
        }
    }
    void supportDiagnostics(JsonObject report)throws Exception{
        deadline=android.os.SystemClock.elapsedRealtime()+15000;
        String raw=report.toString();byte[] encoded=raw.getBytes(StandardCharsets.UTF_8);require(encoded.length<=4096);
        byte[] digest=java.security.MessageDigest.getInstance("SHA-256").digest(encoded);StringBuilder hash=new StringBuilder();
        for(byte value:digest)hash.append(String.format(java.util.Locale.ROOT,"%02x",value&255));
        try(ControlIdentity identity=identity(false)){
            JsonObject request=new JsonObject();request.add("proof",proof(identity,"diagnostics:"+hash,""));request.addProperty("report",raw);
            JsonObject result=post("/friends/device/diagnostics",request);fields(result,"schema report_id stored_at");
            require(integer(result.get("schema"),1)==1&&text(result.get("report_id")).equals(text(report.get("report_id"))));
            integer(result.get("stored_at"),1);
        }
    }
    void technicalMetadata(JsonObject report)throws Exception{
        deadline=android.os.SystemClock.elapsedRealtime()+15000;
        String raw=report.toString();byte[] encoded=raw.getBytes(StandardCharsets.UTF_8);require(encoded.length<=6144);
        byte[] digest=java.security.MessageDigest.getInstance("SHA-256").digest(encoded);StringBuilder hash=new StringBuilder();
        for(byte value:digest)hash.append(String.format(java.util.Locale.ROOT,"%02x",value&255));
        try(ControlIdentity identity=identity(false)){
            JsonObject request=new JsonObject();request.add("proof",proof(identity,"technical-metadata-v1:"+hash,""));request.addProperty("report",raw);
            JsonObject result=post("/friends/device/technical-metadata/v1",request);
            fields(result,"schema report_id received_at consent retention_seconds");
            require(integer(result.get("schema"),1)==1&&text(result.get("report_id")).equals(text(report.get("report_id"))));
            require(text(result.get("consent")).equals("revoke".equals(text(report.get("operation")))?"revoked":"enabled"));
            require(integer(result.get("retention_seconds"),1)==604800);integer(result.get("received_at"),1);
        }
    }
    String supportId() throws Exception {
        try(ControlIdentity identity=identity(false)){
            JsonObject request=new JsonObject();request.add("proof",proof(identity,"support",""));
            request.addProperty("platform","android");request.addProperty("app_version",BuildConfig.VERSION_NAME);request.addProperty("version_code",BuildConfig.VERSION_CODE);
            JsonObject result=post("/friends/device/support",request);fields(result,"schema device_support_id");require(integer(result.get("schema"),1)==1);
            String support=SupportId.require(text(result.get("device_support_id")));DeviceSupport.store(context,identity.reference(),support);return support;
        }
    }
    JsonObject referral() throws Exception {
        try(ControlIdentity identity=identity(false)) {
            JsonObject result=post("/friends/referral/issue",proof(identity,"refer",""));
            fields(result,"url pool_limit remaining");
            require(text(result.get("url")).matches("https://185\\.251\\.89\\.19:8443/(?:invite|i)/#[0-9a-f]{64}"));
            require(integer(result.get("pool_limit"),1)==500&&integer(result.get("remaining"),0)<=500);
            return result;
        }
    }
    JsonObject noticeRole() throws Exception {
        try(ControlIdentity identity=identity(false)) {
            JsonObject request=new JsonObject();request.add("proof",proof(identity,"notices-role",""));
            JsonObject result=post("/friends/notices/device/role",request);fields(result,"device role name");
            require(text(result.get("device")).equals(identity.reference()));
            require(text(result.get("role")).equals("administrator")||text(result.get("role")).equals("member"));
            return result;
        }
    }
    JsonObject publishNotice(JsonObject notice) throws Exception {
        try(ControlIdentity identity=identity(false)) {
            JsonObject request=new JsonObject();request.add("proof",proof(identity,"notices-publish",""));request.add("notice",notice);
            JsonObject result=post("/friends/notices/device/publish",request);fields(result,"id status");
            require(text(result.get("id")).equals(text(notice.get("id")))&&text(result.get("status")).equals("published"));return result;
        }
    }
    JsonObject listNotices(int offset) throws Exception {
        try(ControlIdentity identity=identity(false)) {
            JsonObject request=new JsonObject();request.add("proof",proof(identity,"notices-list",""));request.addProperty("offset",offset);
            JsonObject result=post("/friends/notices/device/list",request);fields(result,"events next_offset");return result;
        }
    }
    JsonObject editNotice(JsonObject notice) throws Exception {
        try(ControlIdentity identity=identity(false)) {
            JsonObject request=new JsonObject();request.add("proof",proof(identity,"notices-edit",""));request.add("notice",notice);
            JsonObject result=post("/friends/notices/device/edit",request);fields(result,"id revision status");
            require(text(result.get("id")).equals(text(notice.get("id")))&&text(result.get("status")).equals("updated"));return result;
        }
    }
    JsonObject registerChat(ChatLocalAndroid chat)throws Exception {
        try { return registerChat(chat, true); }
        catch (Denied unsupported) { return registerChat(chat, false); }
    }
    private JsonObject registerChat(ChatLocalAndroid chat, boolean supportProtocol)throws Exception {
        try(ControlIdentity identity=identity(false)) {
            String publicKey=chat.call("profile",new JsonObject()).getAsJsonObject().get("public").getAsString();
            JsonObject request=new JsonObject();
            request.addProperty("public_identity",Base64.getEncoder().encodeToString(identity.publicIdentity()));
            request.addProperty("wireguard_public_key",identity.wireguardPublicKey());
            request.addProperty("chat_public",publicKey);
            JsonObject challenge=post("/friends/chat/challenge",request);
            fields(challenge,"challenge expires_at audience device chat_public");
            long now=System.currentTimeMillis()/1000,expiry=integer(challenge.get("expires_at"),1);
            require(expiry>now&&expiry-now<=120&&text(challenge.get("audience")).equals("family-connect/enrollment/v1"));
            require(text(challenge.get("device")).equals(identity.reference())&&text(challenge.get("chat_public")).equals(publicKey));
            String nonce=text(challenge.get("challenge"));
            JsonObject body=chat.enrollmentProof(identity.reference(),nonce);
            fields(body,"chat_public chat_signature");require(text(body.get("chat_public")).equals(publicKey));
            body.add("proof",identity.proveTransportKey(nonce));
            if(supportProtocol)body.addProperty("support_protocol",1);
            JsonObject result=post("/friends/chat/register",body);
            String status=text(result.get("status"));
            boolean support=result.has("support_configuration");
            boolean publishers=result.has("publisher_configuration");
            require(!support||supportProtocol&&status.equals("active"));
            require(!publishers||status.equals("active"));
            fields(result,(status.equals("active")?"device chat_public status node":"device chat_public status")+(support?" support_configuration":"")+(publishers?" publisher_configuration":""));
            require(text(result.get("device")).equals(identity.reference())&&text(result.get("chat_public")).equals(publicKey)
                &&(status.equals("pending-node")||status.equals("active")));
            if(status.equals("active")) {
                JsonObject node=result.getAsJsonObject("node");fields(node,"sequence expires_at host port public_key");
                require(integer(node.get("sequence"),1)>0);
                long until=integer(node.get("expires_at"),1),current=System.currentTimeMillis()/1000;
                require(until>current&&until-current<=120);
                require(text(node.get("host")).matches("[0-9]+(\\.[0-9]+){3}")
                    &&integer(node.get("port"),1)<=65535&&text(node.get("public_key")).matches("[0-9a-f]{128}"));
                if(publishers)ChatPublisherConfiguration.validate(result.getAsJsonObject("publisher_configuration"),identity.reference(),publicKey,current);
                if(support)chat.acceptSupport(result.getAsJsonObject("support_configuration"),identity.reference());
            }
            return result;
        }
    }
    /**
     * Which settings a target needs: a country of the first versions, one of the two built-in servers chosen by name, or a
     * server of the signed list. Each kind has its own request, its own schema of the catalogue and its own journal.
     */
    enum Kind {
        COUNTRY("/friends/configuration/",2,2,"friends-configuration.enc","family-connect-friends-configuration-v1"),
        GATEWAY("/friends/gateway-configuration/",3,2,"friends-gateway-configuration.enc","family-connect-friends-gateway-configuration-v1"),
        SERVER("/friends/server-configuration/",4,ServerList.MAX_SERVERS,FriendsConfigurationVault.SERVERS_FILE,FriendsConfigurationVault.SERVERS_ALIAS);
        final String path,file,alias;final int schema,limit;
        Kind(String path,int schema,int limit,String file,String alias){this.path=path;this.schema=schema;this.limit=limit;this.file=file;this.alias=alias;}
        /** The two built-in servers keep the proven way whatever list the application has. */
        static Kind of(String target){
            if(ControlFriendsCatalog.explicit(target))return GATEWAY;
            if(ServerList.ident(target))return SERVER;
            require("ru".equals(target)||"nl".equals(target));return COUNTRY;
        }
        /** A journal entry is judged by the form of its name, not by the list of the day: the journal stays readable when a server is taken out. */
        boolean accepts(String target){return this==SERVER?ServerList.ident(target)&&!ControlFriendsCatalog.explicit(target):this==GATEWAY?ControlFriendsCatalog.explicit(target):"ru".equals(target)||"nl".equals(target);}
        String purpose(String target){return this==GATEWAY?"gateway:"+target:this==SERVER?"server:"+target:target;}
        FriendsConfigurationVault vault(Context context){return this==SERVER?FriendsConfigurationVault.servers(context):new FriendsConfigurationVault(context,this==GATEWAY);}
    }
    private static final class Verified{final long sequence;final String digest;Verified(long sequence,String digest){this.sequence=sequence;this.digest=digest;}}
    /** The sequence and the digest of the catalogue of a saved reply, whatever its kind. */
    private Verified verified(JsonObject reply,Kind kind)throws Exception{
        byte[] catalog=reply.getAsJsonObject("catalog").toString().getBytes(StandardCharsets.UTF_8);
        if(kind==Kind.SERVER){ServerCatalog verified=ServerCatalog.verify(catalog,ControlTrust.anchor(context),0,null);return new Verified(verified.sequence,verified.digest);}
        ControlFriendsCatalog verified=ControlFriendsCatalog.verify(catalog,ControlTrust.anchor(context),0,kind.schema);return new Verified(verified.sequence,verified.digest);
    }
    /** The two profiles of this device for a server of the list; the AWG one holds the private key of the device. */
    private ServerCatalog.Configuration serverConfiguration(JsonObject reply,ControlIdentity identity,String target,long floor,String previousHash)throws Exception{
        byte[] key=identity.wireguardPrivateKey();
        try{return ServerCatalog.verifyConfiguration(reply,ControlTrust.anchor(context),identity.reference(),target,key,floor,previousHash);}
        finally{Arrays.fill(key,(byte)0);}
    }
    private String materialize(JsonObject reply,ControlIdentity identity,String country,String transport,long floor)throws Exception{
        if(Kind.of(country)==Kind.SERVER){
            require(transport.equals("tcp")||transport.equals("awg"));
            ServerCatalog.Configuration made=serverConfiguration(reply,identity,country,floor,null);return transport.equals("tcp")?made.tcp:made.awg;
        }
        boolean explicit=ControlFriendsCatalog.explicit(country);
        fields(reply,"device country address tcp_id catalog"+(explicit?" gateway_id":""));require(text(reply.get("device")).equals(identity.reference())&&text(reply.get("country")).equals(explicit?"nl":country));
        if(explicit)require(text(reply.get("gateway_id")).equals(country));
        ControlFriendsCatalog catalog=ControlFriendsCatalog.verify(reply.getAsJsonObject("catalog").toString().getBytes(StandardCharsets.UTF_8),ControlTrust.anchor(context),floor,explicit?3:2);
        String id=text(reply.get("tcp_id"));require(id.matches("[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}")&&!id.equals("00000000-0000-0000-0000-000000000000"));
        if(transport.equals("tcp"))return TcpProfile.validate(catalog.profiles.get(country).replace("DEVICE_CREDENTIAL",id));
        require(transport.equals("awg"));String address=text(reply.get("address")),prefix=country.equals("ru")?"10.84.":"10.83.";
        require(address.startsWith(prefix)&&address.matches("10\\.(83|84)\\.[0-9]{1,3}\\.[0-9]{1,3}/32"));
        String[] parts=address.substring(0,address.length()-3).split("\\.");for(String part:parts)require(Integer.parseInt(part)<=255&&Integer.toString(Integer.parseInt(part)).equals(part));
        require(!(parts[2].equals("0")&&(parts[3].equals("0")||parts[3].equals("1")))&&!(parts[2].equals("255")&&parts[3].equals("255")));
        byte[] key=identity.wireguardPrivateKey();try{return ProfileValidator.validate(catalog.awgProfiles.get(country).replace("LOCAL_DEVICE_KEY",Base64.getEncoder().encodeToString(key)).replace("ASSIGNED_ADDRESS",address),Transport.AWG);}finally{Arrays.fill(key,(byte)0);}
    }
    private static Set<String> configurationDenials(JsonObject cache,Kind kind){
        Set<String> denied=new LinkedHashSet<>();
        if(cache.has("_denied")){
            JsonArray stored=cache.getAsJsonArray("_denied");require(stored.size()<=kind.limit);
            for(JsonElement item:stored){String target=text(item);require(kind.accepts(target));require(denied.add(target));}
        }
        return denied;
    }
    private static void writeConfiguration(FriendsConfigurationVault vault,boolean exists,JsonObject cache,Set<String> denied)throws Exception{
        if(denied.isEmpty())cache.remove("_denied");
        else{JsonArray values=new JsonArray();for(String target:denied)values.add(target);cache.add("_denied",values);}
        for(String key:List.of("_pending","_checked_at"))if(cache.has(key)&&cache.getAsJsonObject(key).size()==0)cache.remove(key);
        byte[] raw=cache.toString().getBytes(StandardCharsets.UTF_8);
        try{if(exists)vault.write(raw);else vault.create(raw);}finally{Arrays.fill(raw,(byte)0);}
    }
    private final class Configuration {
        final FriendsConfigurationVault vault;
        final boolean exists,explicit;
        final Kind kind;
        final JsonObject cache,prior,pending,checked;
        final Set<String> denied;
        long floor,checkedAt;
        String digest;
        Configuration(ControlIdentity identity,String country)throws Exception{
            kind=Kind.of(country);explicit=kind==Kind.GATEWAY;
            vault=kind.vault(context);
            exists=present(kind.file,kind.alias);
            byte[] raw;
            try{raw=exists?vault.read():null;}catch(Exception storage){throw new ConfigurationStorage(storage);}
            try{cache=exists?parse(raw).getAsJsonObject():new JsonObject();}finally{if(raw!=null)Arrays.fill(raw,(byte)0);}
            prior=cache.has(country)?cache.getAsJsonObject(country):null;
            denied=configurationDenials(cache,kind);
            if(configurationRefusals.contains(identity.reference()+":"+country))denied.add(country);
            pending=cache.has("_pending")?cache.getAsJsonObject("_pending"):new JsonObject();
            checked=cache.has("_checked_at")?cache.getAsJsonObject("_checked_at"):new JsonObject();
            for(JsonObject metadata:List.of(pending,checked)){
                require(metadata.size()<=kind.limit);
                for(String node:metadata.keySet()){
                    require(kind.accepts(node));
                    if(metadata==pending)require(text(metadata.get(node)).matches("[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}"));
                    else integer(metadata.get(node),1);
                }
            }
            if(checked.has(country))checkedAt=integer(checked.get(country),1);
            int entries=0;
            for(String target:cache.keySet()){
                if(List.of("_denied","_pending","_checked_at").contains(target))continue;
                require(kind.accepts(target));require(++entries<=kind.limit);
                JsonObject saved=cache.getAsJsonObject(target);Verified verified;
                if(kind==Kind.SERVER){ServerCatalog.Configuration made=serverConfiguration(saved,identity,target,0,null);verified=new Verified(made.sequence,made.digest);}
                else{materialize(saved,identity,target,"awg",0);materialize(saved,identity,target,"tcp",0);verified=verified(saved,kind);}
                // One catalogue names every server of its kind, so its floor is shared by all of them.
                if(kind!=Kind.COUNTRY||target.equals(country)){
                    if(verified.sequence>floor){floor=verified.sequence;digest=verified.digest;}
                    else if(verified.sequence==floor)require(verified.digest.equals(digest));
                }
            }
        }
        Map<Transport,String> profiles(JsonObject reply,ControlIdentity identity,String country)throws Exception{
            Map<Transport,String> result=new LinkedHashMap<>();
            if(kind==Kind.SERVER){
                // One verification gives both profiles; the floor and the digest keep an older or a different catalogue out.
                ServerCatalog.Configuration made=serverConfiguration(reply,identity,country,floor,digest);
                result.put(Transport.AWG,made.awg);result.put(Transport.TCP,made.tcp);return Collections.unmodifiableMap(result);
            }
            if(explicit)ControlFriendsCatalog.verifySelection(reply,ControlTrust.anchor(context),identity.reference(),country,floor,digest);
            result.put(Transport.AWG,materialize(reply,identity,country,"awg",floor));
            result.put(Transport.TCP,materialize(reply,identity,country,"tcp",floor));
            return Collections.unmodifiableMap(result);
        }
        Map<Transport,String> cached(ControlIdentity identity,String country)throws Exception{
            if(denied.contains(country))throw new Denied();
            // An unfinished exchange may have received a refusal before a process/storage failure.
            if(prior==null||pending.has(country))return null;
            if(olderThanFloor())return null;
            return profiles(prior,identity,country);
        }
        boolean olderThanFloor()throws Exception{return prior!=null&&verified(prior,kind).sequence<floor;}
        void save()throws Exception{
            cache.add("_pending",pending);cache.add("_checked_at",checked);
            try{writeConfiguration(vault,exists,cache,denied);}catch(Exception storage){
                configurationNote(ConnectionAttempts.Stage.CONFIG_SAVE,ConnectionAttempts.Result.FAILED,ConnectionAttempts.Code.STORAGE_FAILED,ConnectionAttempts.Source.NONE,0);
                throw new ConfigurationStorage(storage);
            }
        }
    }
    private void sameConfigurationIdentity(ControlIdentity identity)throws Exception{
        try(ControlIdentity current=identity(false)){
            require(current.reference().equals(identity.reference())&&current.wireguardPublicKey().equals(identity.wireguardPublicKey()));
        }
    }
    private static boolean configurationTransient(Throwable failure){
        return failure instanceof IOException&&!(failure instanceof ConfigurationStorage)&&(!(failure instanceof ConfigurationUnavailable)
            ||((ConfigurationUnavailable)failure).status>=500&&((ConfigurationUnavailable)failure).status<=599);
    }
    private Map<Transport,String> fetchConfiguration(String country,boolean allowFallback,long fallbackDeadline)throws Exception{
        long fetchStarted=android.os.SystemClock.elapsedRealtime();
        configurationNote(ConnectionAttempts.Stage.CONFIG_FETCH,ConnectionAttempts.Result.STARTED,ConnectionAttempts.Code.NONE,ConnectionAttempts.Source.SERVER,0);
        try(ControlIdentity identity=identity(false)){
            Configuration initial;
            String request=UUID.randomUUID().toString();
            String previousRequest;
            Map<Transport,String> fallback=null;
            synchronized(FriendsConfigurationVault.LOCK){
                remaining(1);initial=new Configuration(identity,country);
                if(allowFallback)try{fallback=initial.cached(identity,country);}catch(Denied known){}
                previousRequest=initial.pending.has(country)?text(initial.pending.get(country)):null;
                initial.pending.addProperty(country,request);initial.save();
            }
            JsonObject reply;
            try{reply=post(initial.kind.path+country,proof(identity,initial.kind.purpose(country),""));}
            catch(Denied rejected){
                configurationNote(ConnectionAttempts.Stage.CONFIG_FETCH,ConnectionAttempts.Result.FAILED,ConnectionAttempts.Code.ACCESS_DENIED,ConnectionAttempts.Source.SERVER,android.os.SystemClock.elapsedRealtime()-fetchStarted);
                synchronized(FriendsConfigurationVault.LOCK){
                    configurationRefusals.add(identity.reference()+":"+country);
                    try{
                        sameConfigurationIdentity(identity);Configuration current=new Configuration(identity,country);
                        current.denied.add(country);
                        if(current.pending.has(country)&&text(current.pending.get(country)).equals(request))current.pending.remove(country);
                        current.save();
                    }catch(Exception storageFailure){rejected.addSuppressed(storageFailure);}
                }
                throw rejected;
            }
            catch(Exception unavailable){
                synchronized(FriendsConfigurationVault.LOCK){
                    sameConfigurationIdentity(identity);Configuration current=new Configuration(identity,country);
                    if(current.denied.contains(country))throw new Denied();
                    require(current.pending.has(country)&&text(current.pending.get(country)).equals(request));
                    // Do not clear an older indeterminate request on a mere network error.
                    if(previousRequest!=null)current.pending.addProperty(country,previousRequest);else current.pending.remove(country);
                    current.save();
                    if(current.olderThanFloor())throw new IllegalArgumentException("Configuration below accepted floor");
                    if(allowFallback&&fallback!=null&&configurationTransient(unavailable)&&!cancelled&&!Thread.currentThread().isInterrupted()&&android.os.SystemClock.elapsedRealtime()<fallbackDeadline)
                        return current.profiles(current.prior,identity,country);
                }
                throw unavailable;
            }
            configurationNote(ConnectionAttempts.Stage.CONFIG_FETCH,ConnectionAttempts.Result.OK,ConnectionAttempts.Code.NONE,ConnectionAttempts.Source.SERVER,android.os.SystemClock.elapsedRealtime()-fetchStarted);
            synchronized(FriendsConfigurationVault.LOCK){
                // The end of the MESH session does not spoil settings that have already arrived.
                if(tunnelSource==null)remaining(1);
                sameConfigurationIdentity(identity);Configuration current=new Configuration(identity,country);
                require(current.pending.has(country)&&text(current.pending.get(country)).equals(request));
                long verified=System.nanoTime();Map<Transport,String> result;
                try{result=current.profiles(reply,identity,country);}
                catch(Exception invalid){configurationNote(ConnectionAttempts.Stage.CONFIG_VERIFY,ConnectionAttempts.Result.FAILED,configurationCode(invalid),ConnectionAttempts.Source.SERVER,(System.nanoTime()-verified)/1_000_000);throw invalid;}
                configurationNote(ConnectionAttempts.Stage.CONFIG_VERIFY,ConnectionAttempts.Result.OK,ConnectionAttempts.Code.NONE,ConnectionAttempts.Source.SERVER,(System.nanoTime()-verified)/1_000_000);
                current.cache.add(country,reply);current.denied.remove(country);current.pending.remove(country);
                current.checked.addProperty(country,System.currentTimeMillis()/1000);long saved=System.nanoTime();current.save();
                configurationNote(ConnectionAttempts.Stage.CONFIG_SAVE,ConnectionAttempts.Result.OK,ConnectionAttempts.Code.NONE,ConnectionAttempts.Source.SERVER,(System.nanoTime()-saved)/1_000_000);
                configurationRefusals.remove(identity.reference()+":"+country);
                return result;
            }
        }
    }
    String profile(String country,String transport)throws Exception{
        require(transport.equals("awg")||transport.equals("tcp"));
        long original=deadline;
        deadline=Math.min(original,android.os.SystemClock.elapsedRealtime()+CONFIGURATION_BUDGET_MS);
        try{return fetchConfiguration(country,true,original).get(Transport.parse(transport));}
        finally{deadline=original;}
    }
    interface Pause{void begin()throws Exception;}
    Map<Transport,String> sessionProfiles(String country,Runnable denied)throws Exception{return sessionProfiles(country,denied,()->{});}
    /** {@code waiting} runs before the start has to wait for the settings server. */
    Map<Transport,String> sessionProfiles(String country,Runnable denied,Pause waiting)throws Exception{
        long started=System.nanoTime();
        try{
        remaining(1);
        Map<Transport,String> cached=null;long checked=0;
        synchronized(FriendsConfigurationVault.LOCK){
            try(ControlIdentity identity=identity(false)){
                Configuration saved=new Configuration(identity,country);
                try{cached=saved.cached(identity,country);}catch(Denied known){}
                checked=saved.checkedAt;
            }
        }
        final long age=System.currentTimeMillis()/1000-checked;
        final boolean fresh=checked>0&&age>=0&&age<ConfigurationRefresh.FRESH_SECONDS;
        if(cached==null||!fresh)waiting.begin();
        if(cached!=null)configurationNote(ConnectionAttempts.Stage.CONFIG_VERIFY,ConnectionAttempts.Result.OK,ConnectionAttempts.Code.NONE,ConnectionAttempts.Source.CACHE,(System.nanoTime()-started)/1_000_000);
        FriendsAccessAndroid request=new FriendsAccessAndroid(context,Math.min(deadline,android.os.SystemClock.elapsedRealtime()+30000)).observed(diagnosticId,diagnosticMode);
        final boolean copy=cached!=null;
        ConfigurationRefresh<Map<Transport,String>> refresh=new ConfigurationRefresh<>(()->request.fetchConfiguration(country,false,Long.MAX_VALUE),request::cancel,failure->{
            boolean refused=failure instanceof Denied;
            // The start goes on with the saved copy, so this failure must not become the reason of a later one.
            request.configurationNote(ConnectionAttempts.Stage.CONFIG_FETCH,copy&&!refused?ConnectionAttempts.Result.SKIPPED:ConnectionAttempts.Result.FAILED,configurationCode(failure),ConnectionAttempts.Source.SERVER,(System.nanoTime()-started)/1_000_000);
            if(refused)denied.run();
        },FriendsAccessAndroid::configurationTransient);
        configurationRefresh=refresh;
        if(cancelled){refresh.cancel();throw new IOException("Cancelled");}
        long limit=ConfigurationRefresh.limit(copy);
        long budget=Math.min(remaining((int)limit),Math.max(0,limit-(System.nanoTime()-started)/1_000_000));
        var selected=refresh.select(cached,fresh,budget);
        configurationStatus=request.configurationStatus;
        configurationNote(ConnectionAttempts.Stage.CONFIG_FETCH,ConnectionAttempts.Result.OK,selected.cached?ConnectionAttempts.Code.CONFIG_CACHED:ConnectionAttempts.Code.NONE,selected.cached?ConnectionAttempts.Source.CACHE:ConnectionAttempts.Source.SERVER,(System.nanoTime()-started)/1_000_000);
        return selected.value;
        }catch(Exception failure){
            boolean stopped=cancelled||Thread.currentThread().isInterrupted();
            configurationNote(ConnectionAttempts.Stage.CONFIG_FETCH,stopped?ConnectionAttempts.Result.CANCELLED:ConnectionAttempts.Result.FAILED,stopped?ConnectionAttempts.Code.CANCELLED:configurationCode(failure),ConnectionAttempts.Source.NONE,(System.nanoTime()-started)/1_000_000);throw failure;
        }
    }
    /** Saves the AWG and TCP settings for later connections. False: the saved ones are usable and fresh. */
    boolean renewConfiguration(String country)throws Exception{
        remaining(1);
        synchronized(FriendsConfigurationVault.LOCK){
            try(ControlIdentity identity=identity(false)){
                Configuration saved=new Configuration(identity,country);
                long age=System.currentTimeMillis()/1000-saved.checkedAt;
                try{if(saved.checkedAt>0&&age>=0&&age<ConfigurationRefresh.FRESH_SECONDS&&saved.cached(identity,country)!=null)return false;}
                catch(Denied known){} // Access may have been granted again.
            }
        }
        fetchConfiguration(country,false,Long.MAX_VALUE);
        return true;
    }
    boolean cachedProvisioningUsable()throws Exception{
        synchronized(FriendsConfigurationVault.LOCK){
            try(ControlIdentity identity=identity(false)){
                for(String country:List.of("ru","nl")){
                    Configuration saved=new Configuration(identity,country);
                    try{if(saved.cached(identity,country)!=null)return true;}catch(Denied rejected){}
                }
                return false;
            }
        }
    }
    Map<Transport,String> normalProfiles(String country)throws Exception{
        Kind kind=Kind.of(country);boolean explicit=kind==Kind.GATEWAY;
        profile(country,"awg");remaining(1);
        try(ControlIdentity identity=identity(false)){
            JsonObject reply=parse(kind.vault(context).read()).getAsJsonObject().getAsJsonObject(country);
            if(kind==Kind.SERVER){
                ServerCatalog.Configuration made=serverConfiguration(reply,identity,country,0,null);
                Map<Transport,String> profiles=new LinkedHashMap<>();profiles.put(Transport.AWG,made.awg);profiles.put(Transport.TCP,made.tcp);return profiles;
            }
            ControlFriendsCatalog catalog=ControlFriendsCatalog.verify(reply.getAsJsonObject("catalog").toString().getBytes(StandardCharsets.UTF_8),ControlTrust.anchor(context),0,explicit?3:2);
            Map<Transport,String> profiles=new LinkedHashMap<>();
            if(catalog.awgProfiles.containsKey(country))profiles.put(Transport.AWG,materialize(reply,identity,country,"awg",catalog.sequence));
            if(catalog.profiles.containsKey(country))profiles.put(Transport.TCP,materialize(reply,identity,country,"tcp",catalog.sequence));
            return profiles;
        }
    }
}
