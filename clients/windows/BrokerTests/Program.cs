using System.Buffers.Binary;
using System.IO.Pipes;
using System.Security.Cryptography;
using System.Security.Principal;
using System.ServiceProcess;
using System.Text;
using System.Text.Json;
using FamilyConnect;
using Org.BouncyCastle.Crypto.Parameters;
using Org.BouncyCastle.Crypto.Signers;
using Org.BouncyCastle.Security;
if(Environment.GetEnvironmentVariable("GITHUB_ACTIONS")!="true"||!new WindowsPrincipal(WindowsIdentity.GetCurrent()).IsInRole(WindowsBuiltInRole.Administrator))
    throw new Exception("Isolated elevated Windows CI runner required");
var install=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles),"Tact VPN");
var anchor=Path.Combine(install,"activation.pub");var originalAnchor=File.ReadAllBytes(anchor);
var sid=WindowsIdentity.GetCurrent().User!.Value;
var store=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.CommonApplicationData),"FamilyConnect");
var profile=Path.Combine(store,Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(sid)))+".tcp.dpapi");
if(File.Exists(profile))throw new Exception("Refuse existing TCP profile");
var output=Path.GetFullPath(args[0]);
string friendsPath=Path.Combine(store,Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(sid)))+".friends-identity.dpapi");
string friendsMarker=friendsPath+".initialized";
if(File.Exists(friendsPath)||File.Exists(friendsMarker))throw new Exception("Refuse existing friends identity");
string http2Path=Path.Combine(store,Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(sid)))+".http2.dpapi");
string http3Path=Path.Combine(store,Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(sid)))+".http3.dpapi");
if(File.Exists(http2Path)||File.Exists(http3Path))throw new Exception("Refuse existing HTTP profile");
int checks=0;
JsonElement Call(string action,string? activation=null){
 using var timeout=new CancellationTokenSource(TimeSpan.FromSeconds(35));
 using var pipe=new NamedPipeClientStream(".","FamilyConnect.Broker.v1",PipeDirection.InOut,PipeOptions.Asynchronous,TokenImpersonationLevel.Impersonation);
 pipe.ConnectAsync(timeout.Token).GetAwaiter().GetResult();
 var raw=JsonSerializer.SerializeToUtf8Bytes(new{action,activation});byte[] header=new byte[4];BinaryPrimitives.WriteInt32LittleEndian(header,raw.Length);
 pipe.WriteAsync(header,timeout.Token).AsTask().GetAwaiter().GetResult();pipe.WriteAsync(raw,timeout.Token).AsTask().GetAwaiter().GetResult();
 pipe.ReadExactlyAsync(header,timeout.Token).AsTask().GetAwaiter().GetResult();int length=BinaryPrimitives.ReadInt32LittleEndian(header);
 if(length<1||length>16384)throw new Exception("reply size");
 byte[] result=new byte[length];pipe.ReadExactlyAsync(result,timeout.Token).AsTask().GetAwaiter().GetResult();
 using var document=JsonDocument.Parse(result);return document.RootElement.Clone();
}
void Check(bool passed,string label){if(!passed)throw new Exception(label);checks++;}
try {
 var device=Convert.ToBase64String(Convert.FromHexString(Call("request").GetProperty("code").GetString()![4..]));
 var key=new Ed25519PrivateKeyParameters(new SecureRandom());
 File.WriteAllText(anchor,Convert.ToBase64String(key.GeneratePublicKey().GetEncoded()));
 var grant=new TcpGrant(1,device,10,DateTimeOffset.UtcNow.ToUnixTimeSeconds()+3600,"192.0.2.10",443,
     Guid.NewGuid().ToString(),Convert.ToBase64String(RandomNumberGenerator.GetBytes(32)).TrimEnd('=').Replace('+','-').Replace('/','_'),"example.com","0123456789abcdef");
 string Sign(TcpGrant value){
   var raw=JsonSerializer.SerializeToUtf8Bytes(value,Activation.Json);var signer=new Ed25519Signer();signer.Init(true,key);
   signer.BlockUpdate(TcpProfile.Domain,0,TcpProfile.Domain.Length);signer.BlockUpdate(raw,0,raw.Length);
   return JsonSerializer.Serialize(new Envelope(Convert.ToBase64String(raw),Convert.ToBase64String(signer.GenerateSignature())),Activation.Json);
 }
 Check(Call("activate-tcp",Sign(grant)).GetProperty("ok").GetBoolean(),"broker signed import");
 Check(Call("status").GetProperty("tcpReady").GetBoolean(),"broker profile status");
 var encrypted=File.ReadAllBytes(profile);
 Check(!Encoding.UTF8.GetString(encrypted).Contains(grant.Id),"credential encrypted on disk");
 bool denied=false;try{ProtectedData.Unprotect(encrypted,null,DataProtectionScope.CurrentUser);}catch(CryptographicException){denied=true;}
 Check(denied,"profile bound to LocalSystem DPAPI");
 foreach(var invalid in new[]{grant with{Sequence=9},grant with{ServerName="other.example"},grant with{ExpiresAt=1},
   grant with{DevicePublicKey=Convert.ToBase64String(RandomNumberGenerator.GetBytes(32))},grant with{Server="127.0.0.1"}}){
   Check(!Call("activate-tcp",Sign(invalid)).GetProperty("ok").GetBoolean(),"broker rejects invalid replacement");
   Check(File.ReadAllBytes(profile).SequenceEqual(encrypted),"invalid replacement preserves accepted profile");
 }
 Check(Call("activate-tcp",Sign(grant)).GetProperty("ok").GetBoolean(),"idempotent import");
 Check(Call("activate-tcp",Sign(grant with{Sequence=11})).GetProperty("ok").GetBoolean(),"newer revision import");
 Check(!Call("activate-tcp",Sign(grant)).GetProperty("ok").GetBoolean(),"persisted sequence floor");
 Check(!Call("activate-tcp","{}").GetProperty("ok").GetBoolean(),"malformed import");

 // HTTP/2 and HTTP/3 profiles: activation version 3 only, one protected slot per transport.
 var accepted=File.ReadAllBytes(profile);
 var h2=new TcpGrant(3,device,20,DateTimeOffset.UtcNow.ToUnixTimeSeconds()+3600,"192.0.2.10",443,Guid.NewGuid().ToString(),"","example.com","",
     "/"+Convert.ToHexString(RandomNumberGenerator.GetBytes(16)).ToLowerInvariant()+"/","stream-one","h2");
 var h3=h2 with{Sequence=30,Id=Guid.NewGuid().ToString(),XhttpMode="packet-up",Http="h3"};
 var none=Call("status");
 Check(!none.GetProperty("http2Ready").GetBoolean()&&!none.GetProperty("http3Ready").GetBoolean(),"no HTTP profile before import");
 Check(Call("connect-http2").GetProperty("error").GetString()=="http-profile-required"&&Call("connect-http3").GetProperty("error").GetString()=="http-profile-required","HTTP connect needs a stored profile");
 Check(!Call("activate-tcp",Sign(h2)).GetProperty("ok").GetBoolean()&&File.ReadAllBytes(profile).SequenceEqual(accepted),"TCP slot refuses an HTTP profile");
 Check(!Call("activate-http",Sign(grant with{Sequence=40})).GetProperty("ok").GetBoolean()&&!File.Exists(http2Path)&&!File.Exists(http3Path),"HTTP slots refuse a TCP REALITY profile");
 var imported=Call("activate-http",Sign(h2));
 Check(imported.GetProperty("ok").GetBoolean()&&imported.GetProperty("transport").GetString()=="http2"&&imported.GetProperty("http2Ready").GetBoolean()&&!imported.GetProperty("http3Ready").GetBoolean(),"HTTP/2 profile import");
 var storedHttp2=File.ReadAllBytes(http2Path);
 Check(!Encoding.UTF8.GetString(storedHttp2).Contains(h2.Id)&&!File.Exists(http3Path)&&File.ReadAllBytes(profile).SequenceEqual(accepted),"HTTP/2 profile encrypted in its own slot");
 foreach(var invalid in new[]{h2 with{Sequence=19},h2 with{XhttpPath="/short/"},h2 with{Http="h1"},h2 with{XhttpMode="auto"},h2 with{PublicKey=grant.PublicKey},
   h2 with{DevicePublicKey=Convert.ToBase64String(RandomNumberGenerator.GetBytes(32))},h2 with{ExpiresAt=1}}){
   Check(!Call("activate-http",Sign(invalid)).GetProperty("ok").GetBoolean()&&File.ReadAllBytes(http2Path).SequenceEqual(storedHttp2),"broker rejects invalid HTTP profile");
 }
 imported=Call("activate-http",Sign(h3));
 Check(imported.GetProperty("ok").GetBoolean()&&imported.GetProperty("transport").GetString()=="http3"&&imported.GetProperty("http2Ready").GetBoolean()&&imported.GetProperty("http3Ready").GetBoolean(),"HTTP/3 profile import keeps the HTTP/2 profile");
 var storedHttp3=File.ReadAllBytes(http3Path);
 Check(!Encoding.UTF8.GetString(storedHttp3).Contains(h3.Id)&&File.ReadAllBytes(http2Path).SequenceEqual(storedHttp2),"HTTP/3 profile encrypted in its own slot");
 Check(!Call("activate-http",Sign(h3 with{Sequence=29})).GetProperty("ok").GetBoolean()&&File.ReadAllBytes(http3Path).SequenceEqual(storedHttp3),"HTTP/3 slot keeps its own sequence floor");
 Check(Call("activate-http",Sign(h2 with{Sequence=21})).GetProperty("ok").GetBoolean()&&File.ReadAllBytes(http3Path).SequenceEqual(storedHttp3),"a newer HTTP/2 profile does not touch the HTTP/3 slot");
 var both=Call("status");
 Check(both.GetProperty("http2Ready").GetBoolean()&&both.GetProperty("http3Ready").GetBoolean()&&both.GetProperty("tcpReady").GetBoolean()&&both.GetProperty("state").GetString()=="inactive","status reports stored HTTP profiles; nothing was started");

 Check(!Call("friends-identity").GetProperty("ok").GetBoolean(),"resume refuses missing friends identity");
 Check(!File.Exists(friendsPath)&&!File.Exists(friendsMarker),"resume does not create friends state");

 // MESH: the service offers it only with the worker it was built with, and only to a registered device.
 string meshWorker=Path.Combine(install,"mesh","fc-mesh.exe"),meshJournal=Path.Combine(store,"mesh-session.json");
 bool packaged=File.Exists(meshWorker);
 Check(Call("status").GetProperty("meshAvailable").GetBoolean()==packaged,"service recognizes exactly the packaged MESH worker");
 Check(Call("friends-connect-mesh","unexpected").GetProperty("error").GetString()=="unsupported-action","MESH connect takes no input");
 var unregistered=Call("friends-connect-mesh");
 Check(!unregistered.GetProperty("ok").GetBoolean()&&unregistered.GetProperty("error").GetString()==(packaged?"access_rejected":"mesh-engine-missing"),"MESH needs the worker and a registered device");
 Check(!File.Exists(meshJournal)&&!File.Exists(friendsPath)&&!File.Exists(friendsMarker)&&Call("status").GetProperty("state").GetString()=="inactive","a refused MESH connect starts and creates nothing");
 var identityReply=Call("friends-create");Check(identityReply.GetProperty("ok").GetBoolean(),"broker identity create");
 var publicIdentity=identityReply.GetProperty("code").GetString()!;
 using(var identity=JsonDocument.Parse(publicIdentity)) {
   Check(identity.RootElement.EnumerateObject().Count()==4,"only public identity fields leave broker");
   Check(identity.RootElement.GetProperty("wireguard_public_key").GetString()==device,"friends migration preserves existing WG key");
 }
 var identityCipher=File.ReadAllBytes(friendsPath);
 bool identityDenied=false;
 try{ProtectedData.Unprotect(identityCipher,SHA256.HashData(Encoding.UTF8.GetBytes("family-connect/friends-identity/v1\0"+sid)),DataProtectionScope.CurrentUser);}
 catch(CryptographicException){identityDenied=true;}
 Check(identityDenied,"friends identity bound to LocalSystem DPAPI, not UI user");
 using(var broker=new ServiceController("FamilyConnectBroker")) {
   broker.Stop();broker.WaitForStatus(ServiceControllerStatus.Stopped,TimeSpan.FromSeconds(130));
   broker.Start();broker.WaitForStatus(ServiceControllerStatus.Running,TimeSpan.FromSeconds(130));
 }
 Check(Call("friends-identity").GetProperty("code").GetString()==publicIdentity,"broker restart preserves friends identity");
 Check(File.ReadAllBytes(friendsPath).SequenceEqual(identityCipher),"restart leaves encrypted identity unchanged");
 File.WriteAllBytes(friendsPath,new byte[]{1,2,3});
 Check(!Call("friends-create").GetProperty("ok").GetBoolean(),"corrupt identity refuses recreate");
 Check(File.ReadAllBytes(friendsPath).SequenceEqual(new byte[]{1,2,3}),"corrupt identity preserved for recovery");
 File.WriteAllBytes(friendsPath,identityCipher);File.Delete(friendsPath);
 Check(!Call("friends-create").GetProperty("ok").GetBoolean(),"missing marked identity refuses recreate");
 Check(!File.Exists(friendsPath),"missing identity not silently regenerated");
 File.WriteAllBytes(friendsPath,identityCipher);
 Check(Call("friends-identity").GetProperty("code").GetString()==publicIdentity,"restored identity resumes");
 string wgPath=Path.Combine(store,Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(sid)))+".key.dpapi");
 var savedWg=File.ReadAllBytes(wgPath);
 try {
   File.Delete(wgPath);
   Check(!Call("request").GetProperty("ok").GetBoolean(),"legacy request cannot regenerate enrolled WG key");
   Check(!Call("friends-create").GetProperty("ok").GetBoolean(),"friends owner refuses missing WG key");
   Check(!File.Exists(wgPath),"missing WG key remains absent for recovery");
 } finally {File.WriteAllBytes(wgPath,savedWg);}

 if(packaged){
   // A worker that is not the packaged one is never started. The session ends before any
   // exchange with a gateway; preflight and cleanup run for real but change nothing.
   var genuine=File.ReadAllBytes(meshWorker);
   try {
     File.WriteAllBytes(meshWorker,genuine.Append((byte)0).ToArray());
     Check(Call("status").GetProperty("meshAvailable").GetBoolean(),"the folder still looks installed");
     var started=Call("friends-connect-mesh");
     Check(started.GetProperty("ok").GetBoolean()&&started.GetProperty("state").GetString()=="pending"&&started.GetProperty("transport").GetString()=="mesh","MESH connect is accepted for a device with an identity");
     Check(Call("connect-tcp").GetProperty("error").GetString()=="busy"&&Call("activate-http",Sign(h2 with{Sequence=22})).GetProperty("error").GetString()=="disconnect-first","a MESH session owns the connection while it is pending");
     JsonElement ended=default;var until=DateTime.UtcNow.AddSeconds(150);
     while(DateTime.UtcNow<until){ended=Call("status");if(ended.GetProperty("state").GetString()!="pending")break;Thread.Sleep(250);}
     string? reason=ended.GetProperty("detail").GetString();
     Check(ended.GetProperty("state").GetString()=="inactive"&&ended.GetProperty("error").GetString()=="mesh-session-failed"&&reason is "WORKER_UNAVAILABLE" or "NETWORK_SETUP_FAILED","a changed MESH worker ends the session: "+ended.GetRawText());
     Console.WriteLine(reason=="WORKER_UNAVAILABLE"?"MESH: changed worker refused by checksum; preflight, journal and cleanup ran on this Windows.":"MESH: this runner has network settings MESH refuses; the checksum refusal was not reached.");
     Check(!File.Exists(meshJournal),"ended MESH session leaves no journal");
     Check(!System.Diagnostics.Process.GetProcessesByName("fc-mesh").Any(),"no MESH worker process was left running");
     Check(Call("connect-http3","unexpected").GetProperty("error").GetString()=="unsupported-action"&&Call("status").GetProperty("error").ValueKind==JsonValueKind.Null,"a new connection attempt replaces the stored MESH result");
   } finally {
     // Restore the packaged worker whatever happened above; a scanner may hold the file for a moment.
     for(int attempt=0;;attempt++){
       try{File.WriteAllBytes(meshWorker,genuine);break;}
       catch(IOException) when(attempt<20){Thread.Sleep(250);}
     }
   }
   Check(SHA256.HashData(File.ReadAllBytes(meshWorker)).SequenceEqual(SHA256.HashData(genuine)),"packaged MESH worker restored");
 }

 Check(!Call("friends-referral","unexpected").GetProperty("ok").GetBoolean(),"referral rejects unsupported input without HTTP");
 Check(!Call("friends-connect-tcp-ru","unexpected").GetProperty("ok").GetBoolean(),"Friends connect rejects unsupported input without HTTP");
 Check(!Call("friends-activate","invalid").GetProperty("ok").GetBoolean(),"invalid invitation fails before HTTP");
 File.WriteAllText(output,$"PASS: {checks} broker TCP, HTTP/2, HTTP/3, MESH and Friends identity/DPAPI/restart/recovery checks. No tunnel started.\n");
 Console.WriteLine(File.ReadAllText(output));
}catch(Exception e){File.WriteAllText(output,"FAIL after "+checks+" checks: "+e.GetType().Name+": "+e.Message+"\n"+e.StackTrace+"\n");throw;}
finally{
 File.WriteAllBytes(anchor,originalAnchor);File.Delete(profile);File.Delete(http2Path);File.Delete(http3Path);File.Delete(friendsPath);File.Delete(friendsMarker);
 // A MESH session of this run never reaches a gateway, so these are normally absent.
 foreach(var suffix in new[]{".mesh.dpapi",".mesh-receipt.dpapi",".mesh-meetings.dpapi"})File.Delete(Path.Combine(store,Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(sid)))+suffix));
}
