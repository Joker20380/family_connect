using System.IO.Pipes;
using System.Security.AccessControl;
using System.Security.Principal;
using System.ServiceProcess;
namespace FamilyConnect;
internal sealed class Broker:ServiceBase
{
    readonly CancellationTokenSource stop=new();Task? loop;readonly TcpSession tcp=new();readonly AutoSession automatic;readonly MeshSession mesh=new();
    public Broker(){automatic=new(tcp);ServiceName=Native.BrokerName;CanStop=true;CanShutdown=true;AutoLog=false;}
    protected override void OnStart(string[] args)
    {
        Store.SecureRoot();RequestAdditionalTime(120000);AutoSession.Recover().GetAwaiter().GetResult();MeshSession.Recover().GetAwaiter().GetResult();loop=Task.Run(Listen);
    }
    protected override void OnStop()
    {
        RequestAdditionalTime(120000);ShutdownCore();
    }
    void ShutdownCore(){stop.Cancel();loop?.GetAwaiter().GetResult();automatic.Shutdown().GetAwaiter().GetResult();mesh.Shutdown().GetAwaiter().GetResult();tcp.Shutdown().GetAwaiter().GetResult();Native.StopTunnel();}
    protected override void OnShutdown()=>ShutdownCore();
    async Task Listen()
    {
        var acl=new PipeSecurity();
        acl.AddAccessRule(new PipeAccessRule(new SecurityIdentifier(WellKnownSidType.NetworkSid,null),PipeAccessRights.FullControl,AccessControlType.Deny));
        acl.AddAccessRule(new PipeAccessRule(new SecurityIdentifier(WellKnownSidType.LocalSystemSid,null),PipeAccessRights.FullControl,AccessControlType.Allow));
        acl.AddAccessRule(new PipeAccessRule(new SecurityIdentifier(WellKnownSidType.AuthenticatedUserSid,null),
            PipeAccessRights.ReadWrite|PipeAccessRights.Synchronize,AccessControlType.Allow));
        while(!stop.IsCancellationRequested){
            try{
                using var pipe=NamedPipeServerStreamAcl.Create(Wire.Pipe,PipeDirection.InOut,1,PipeTransmissionMode.Byte,
                    PipeOptions.Asynchronous|PipeOptions.FirstPipeInstance,16384,16384,acl);
                await pipe.WaitForConnectionAsync(stop.Token);
                using var deadline=CancellationTokenSource.CreateLinkedTokenSource(stop.Token);deadline.CancelAfter(TimeSpan.FromSeconds(35));
                var request=await Wire.Read<Request>(pipe,deadline.Token);
                string? sid=null;pipe.RunAsClient(()=>sid=WindowsIdentity.GetCurrent().User?.Value);
                if(sid is null)throw new UnauthorizedAccessException();
                Reply answer;
                try{answer=Handle(sid,request);}
                catch(FriendsAccessError error){answer=new(false,"unknown",Error:error.Message);}
                catch(FormatException){answer=new(false,"unknown",Error:"activation-invalid");}
                catch(System.Text.Json.JsonException){answer=new(false,"unknown",Error:"activation-invalid");}
                catch(Exception){answer=new(false,"unknown",Error:"system-failed");}
                await Wire.Write(pipe,answer,deadline.Token);
            }
            catch(OperationCanceledException) when(stop.IsCancellationRequested){break;}
            catch(Exception){try{await Task.Delay(200,stop.Token);}catch(OperationCanceledException){break;}}
        }
    }
    /// <summary>Whether the action names a server of the signed list, by the form of its identifier. The two built-in servers have their own cases.</summary>
    static bool Listed(string action,string prefix)=>action.StartsWith(prefix,StringComparison.Ordinal)&&ServerList.Ident(action[prefix.Length..])&&!FriendsCatalog.Explicit(action[prefix.Length..]);
    Reply Handle(string sid,Request request)
    {
        var auto=automatic.Status;bool autoActive=auto.State!="off";
        // At most one of the three session owners is active; MESH never runs under Auto.
        var meshed=mesh.Status;bool meshActive=!autoActive&&meshed.State!="off";
        var session=autoActive?auto:meshActive?meshed:tcp.Status;
        var state=session.State!="off"?session.State:Native.TunnelState();
        var owner=session.State!="off"?session.Owner:File.Exists(Store.OwnerPath)?File.ReadAllText(Store.OwnerPath):null;
        var ready=File.Exists(Store.UserPath(sid,".conf.dpapi"));
        if(request.Action=="status"){
            // A MESH session that has ended keeps its error, and the reason behind it, for its owner.
            bool meshFailed=!autoActive&&meshed.Owner==sid&&meshed.Error is not null;
            string? failure=auto.Owner==sid&&auto.Error is not null?auto.Error:meshFailed?meshed.Error:session.Owner==sid?session.Error:null;
            return new(true,state!="off"&&owner!=sid?"other-user":state!="off"?state:ready?"off":"inactive",Error:failure,TcpReady:File.Exists(Store.UserPath(sid,".tcp.dpapi")),Transport:session.State!="off"?session.Transport:"wg",AwgReady:File.Exists(Store.UserPath(sid,".awg.dpapi")),Automatic:autoActive,FriendsReady:FriendsOwner.Registered(sid),Device:FriendsOwner.Reference(sid),
                Http2Ready:Store.HttpReady(sid,"http2"),Http3Ready:Store.HttpReady(sid,"http3"),MeshAvailable:MeshEngine.Installed,
                Notice:autoActive?null:meshActive?mesh.Notice(sid):tcp.Notice(sid),Detail:meshFailed&&failure==meshed.Error?mesh.Detail(sid):null);
        }
        if(request.Action=="request")return new(true,"inactive",Code:"FC1-"+Convert.ToHexString(Convert.FromBase64String(Store.Public(sid))));
        if(state!="off"&&owner!=sid)return new(false,"other-user",Error:"other-user");
        if(request.Action.StartsWith("connect",StringComparison.Ordinal)&&state=="off")automatic.ClearError();
        // A new connection replaces the result of the previous one, whichever owner reported it.
        if((request.Action.StartsWith("connect",StringComparison.Ordinal)||request.Action.StartsWith("friends-connect-",StringComparison.Ordinal))&&state=="off"){tcp.ClearError();mesh.ClearError();}
        switch(request.Action){
            case "load-country":
                if(request.Activation is not ("tcp" or "awg" or "wg" or "auto" or "http2" or "http3" or "mesh"))return new(false,state,Error:"unsupported-action");
                // A MESH route is assigned by the signed catalog; it has no country to show a load for.
                if(meshActive||request.Activation=="mesh")return new(true,state);
                string? loadTarget=null;
                if(session.State!="off")loadTarget=tcp.LoadCountry(sid);
                else if(request.Activation==session.Transport)loadTarget=tcp.LoadCountry(sid);
                if(loadTarget is null&&state=="off"){
                    string? endpoint=request.Activation switch{"tcp"=>Store.Tcp(sid)?.Server,"awg"=>Store.Awg(sid)?.Server,"http2" or "http3"=>Store.Http(sid,request.Activation)?.Server,_=>null};
                    loadTarget=ServerLoad.Country(endpoint);
                }
                return new(true,state,Code:loadTarget);

            case "friends-create":
            case "friends-identity":
                if(request.Activation is not null)return new(false,state,Error:"unsupported-action");
                using(var identity=Store.FriendsIdentity(sid,request.Action=="friends-create"))
                    return new(true,state!="off"?state:ready?"off":"inactive",Code:System.Text.Json.JsonSerializer.Serialize(new {
                        schema_version=1,device=identity.Reference,
                        public_identity=Convert.ToBase64String(identity.PublicIdentity()),
                        wireguard_public_key=identity.WireguardPublicKey
                    }));

            case "friends-register":
                if(state!="off")return new(false,state,Error:"disconnect-first");
                FriendsOwner.Register(sid,stop.Token,request.Activation??"");
                return new(true,ready?"off":"inactive",FriendsReady:true,Device:FriendsOwner.Reference(sid));
            case "friends-activate":
                if(state!="off")return new(false,state,Error:"disconnect-first");
                FriendsOwner.Activate(sid,request.Activation??"",stop.Token);
                return new(true,ready?"off":"inactive");
            case "friends-referral":
                if(request.Activation is not null)return new(false,state,Error:"unsupported-action");
                return new(true,state,Code:FriendsOwner.Referral(sid,stop.Token));
            case "friends-connect-tcp-ru":
            case "friends-connect-tcp-nl":
            case "friends-connect-tcp-nl-amsterdam-1":
            case "friends-connect-tcp-nl-amsterdam-2":
            // A server of the signed list, by the form of its identifier: the window knows the list, the service asks for the settings of the one named.
            case string when Listed(request.Action,"friends-connect-tcp-"):
                if(state!="off")return new(false,state,Error:"busy");
                if(request.Activation is not null)return new(false,state,Error:"unsupported-action");
                if(!Directory.Exists(Path.Combine(AppContext.BaseDirectory,"tcp")))return new(false,"off",Error:"tcp-engine-missing");
                var friendsGrant=FriendsOwner.Tcp(sid,request.Action["friends-connect-tcp-".Length..],stop.Token);
                tcp.Start(sid,friendsGrant);
                return new(true,"pending",Transport:"tcp");

            case "friends-connect-awg-ru":
            case "friends-connect-awg-nl":
            case "friends-connect-awg-nl-amsterdam-1":
            case "friends-connect-awg-nl-amsterdam-2":
            case string when Listed(request.Action,"friends-connect-awg-"):
                if(state!="off")return new(false,state,Error:"busy");
                if(request.Activation is not null)return new(false,state,Error:"unsupported-action");
                if(!File.Exists(Path.Combine(AppContext.BaseDirectory,"awg","fc-awg.exe")))return new(false,"off",Error:"awg-engine-missing");
                string awgTarget=request.Action["friends-connect-awg-".Length..];
                // The load of a server of the list is known by its identifier; the two built-in servers keep their country.
                tcp.StartFriendsAwg(sid,FriendsOwner.Awg(sid,awgTarget,stop.Token),Listed(request.Action,"friends-connect-awg-")?awgTarget:awgTarget.EndsWith("-ru",StringComparison.Ordinal)||awgTarget=="ru"?"ru":"nl");
                return new(true,"pending",Transport:"awg");

            case "friends-connect-mesh":
                if(state!="off")return new(false,state,Error:"busy");
                if(request.Activation is not null)return new(false,state,Error:"unsupported-action");
                if(!MeshEngine.Installed)return new(false,"off",Error:"mesh-engine-missing");
                // The gateway decides whether this device may use MESH. Without a registered
                // identity there is nothing to ask it with.
                try{mesh.Start(sid);}
                catch(FileNotFoundException){return new(false,ready?"off":"inactive",Error:"access_rejected",MeshAvailable:true);}
                return new(true,"pending",Transport:"mesh",MeshAvailable:true);

            case "connect-auto":
                if(state!="off")return new(false,state,Error:"busy");
                var autoAwg=Store.Awg(sid);var autoTcp=Store.Tcp(sid);
                if(!ready&&autoAwg is null&&autoTcp is null)return new(false,"inactive",Error:"activation-required");
                automatic.Start(sid,ready,autoAwg,autoTcp);
                return new(true,"pending",Transport:automatic.Status.Transport,Automatic:true);
            case "connect-awg":
                if(state!="off")return new(false,state,Error:"busy");
                var awg=Store.Awg(sid);if(awg is null)return new(false,"inactive",Error:"activation-required");
                if(!Directory.Exists(Path.Combine(AppContext.BaseDirectory,"awg")))return new(false,"off",Error:"awg-engine-missing");
                var key=Store.Key(sid);
                try{tcp.StartAwg(sid,awg,Convert.ToBase64String(key));}finally{System.Security.Cryptography.CryptographicOperations.ZeroMemory(key);}
                return new(true,"pending",Transport:"awg",AwgReady:true);
            case "activate-awg":
                if(state!="off")return new(false,state,Error:"disconnect-first");
                Store.ActivateAwg(sid,request.Activation??"");return new(true,ready?"off":"inactive",AwgReady:true);
            case "connect-tcp":
                if(state!="off")return new(false,state,Error:"busy");
                var profile=Store.Tcp(sid);
                if(profile is null)return new(false,"inactive",Error:"activation-required");
                if(!Directory.Exists(Path.Combine(AppContext.BaseDirectory,"tcp")))return new(false,"off",Error:"tcp-engine-missing");
                tcp.Start(sid,profile);return new(true,"pending",TcpReady:true,Transport:"tcp");
            case "activate-tcp":
                if(state!="off")return new(false,state,Error:"disconnect-first");
                Store.ActivateTcp(sid,request.Activation??"");return new(true,ready?"off":"inactive",TcpReady:true);
            case "connect-http2":
            case "connect-http3":
                if(state!="off")return new(false,state,Error:"busy");
                if(request.Activation is not null)return new(false,state,Error:"unsupported-action");
                string kind=request.Action["connect-".Length..];
                var http=Store.Http(sid,kind);
                if(http is null)return new(false,ready?"off":"inactive",Error:"http-profile-required");
                if(!Directory.Exists(Path.Combine(AppContext.BaseDirectory,"tcp")))return new(false,"off",Error:"tcp-engine-missing");
                // HTTP/3 needs UDP to reach the gateway. A stored HTTP/2 profile is its fallback;
                // an unreadable one only removes the fallback.
                TcpGrant? spare=null;
                if(kind=="http3")try{spare=Store.Http(sid,"http2");}
                    catch(Exception e) when(e is FormatException or System.Text.Json.JsonException or System.Security.Cryptography.CryptographicException or IOException){}
                tcp.StartHttp(sid,http,spare);
                return new(true,"pending",Transport:kind,Http2Ready:kind=="http2"||spare is not null,Http3Ready:kind=="http3");
            case "activate-http":
                if(state!="off")return new(false,state,Error:"disconnect-first");
                string stored=Store.ActivateHttp(sid,request.Activation??"");
                return new(true,ready?"off":"inactive",Transport:stored,Http2Ready:Store.HttpReady(sid,"http2"),Http3Ready:Store.HttpReady(sid,"http3"));
            case "activate":
                if(state!="off")return new(false,state,Error:"disconnect-first");
                Store.Activate(sid,request.Activation??"");return new(true,"off");
            case "connect":
                if(session.State!="off")return new(false,state,Error:"busy");
                if(!ready)return new(false,"inactive",Error:"activation-required");
                if(state=="on")return new(true,"on");
                if(state!="off")return new(false,state,Error:"busy");
                Store.Atomic(Store.TunnelPath,File.ReadAllBytes(Store.UserPath(sid,".conf.dpapi")));
                Store.Atomic(Store.OwnerPath,System.Text.Encoding.UTF8.GetBytes(sid));
                try{Native.StartTunnel(Store.TunnelPath);}catch{Native.StopTunnel();throw;}
                return new(true,Native.TunnelState());
            case "disconnect":
                if(autoActive){automatic.Stop();return new(true,"pending",Transport:auto.Transport,Automatic:true);}
                if(meshActive){mesh.Stop();return new(true,mesh.Status.State,Transport:"mesh",MeshAvailable:true);}
                if(session.State!="off"){tcp.Stop();return new(true,tcp.Status.State,Transport:tcp.Status.Transport);}
                Native.StopTunnel();return new(true,"off");
            default:return new(false,"unknown",Error:"unsupported-action");
        }
    }
}
