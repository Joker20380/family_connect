using System.Diagnostics;
using System.Net.NetworkInformation;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
namespace FamilyConnect;

// The broker's MESH session: one worker-backed tunnel for one user at a time. The rules are in
// MeshSupervisor and MeshMaterials; this class supplies Windows: the verified worker, the
// adapter's network settings, protected storage and the journal that survives a crash.
internal sealed class MeshSession
{
    static readonly Stopwatch Clock=Stopwatch.StartNew();
    static readonly Version Build=typeof(MeshSession).Assembly.GetName().Version??new Version(0,0,0,0);
    static string AppVersion=>"windows-"+Build.Major+"."+Build.Minor+"."+Math.Max(0,Build.Build);
    static long VersionCode=>Math.Max(1,Build.Major*1000000L+Build.Minor*1000L+Math.Max(0,Build.Build));
    static string Marker=>Path.Combine(Store.Root,"mesh-session.json");
    sealed record Journal(int Version,string Adapter);

    readonly object gate=new();
    // One access-material owner per user for the life of the service, so that what is reported
    // once per service start stays once.
    readonly Dictionary<string,MeshMaterials> owners=new(StringComparer.Ordinal);
    string? owner;MeshSupervisor? supervisor;Task? worker;CancellationTokenSource? cancel;bool stopping;

    public (string State,string? Owner,string? Error,string Transport) Status
    {
        get {
            lock(gate){
                if(supervisor is null)return("off",owner,null,"mesh");
                var current=supervisor.Status;
                return(stopping&&current.State=="on"?"pending":current.State,owner,current.Error,"mesh");
            }
        }
    }
    // The native reason behind Status.Error, for the owner of the session only.
    public string? Detail(string sid){lock(gate)return owner==sid?supervisor?.Status.Detail:null;}
    // The stage of a connection that is still being established.
    public string? Notice(string sid){lock(gate)return owner==sid&&!stopping?supervisor?.Status.Notice:null;}
    public void ClearError(){lock(gate){if(supervisor is not null&&supervisor.Status.State=="off")supervisor=null;}}

    // Removes what a session left behind when the service ended without stopping it.
    public static async Task Recover()
    {
        if(!File.Exists(Marker))return;
        if(new FileInfo(Marker).Length>4096)throw new IOException("session journal size");
        var record=JsonSerializer.Deserialize<Journal>(File.ReadAllText(Marker),Activation.Json)??throw new FormatException("session journal");
        if(record.Version!=1||record.Adapter!=MeshWire.Interface)throw new FormatException("session journal version");
        await MeshNetwork.Cleanup();File.Delete(Marker);
    }

    // The identity this computer registered with. Throws FileNotFoundException when there is none.
    static MeshIdentity Identity(string sid)
    {
        // The same packaged anchor that verifies the Friends catalog.
        var anchorPath=Path.Combine(AppContext.BaseDirectory,"update.pub");
        var packaged=new FileInfo(anchorPath);
        if(!packaged.Exists||packaged.Length>128)throw new IOException("Invalid packaged anchor");
        var anchor=ControlProtocol.Base64(File.ReadAllText(anchorPath).Trim(),true);
        using var identity=Store.FriendsIdentity(sid,false);
        byte[] secret=identity.ExportForProtection(),part=secret.AsSpan(0,64).ToArray();
        try{return new MeshIdentity(part,Convert.FromBase64String(identity.WireguardPublicKey),anchor);}
        finally{CryptographicOperations.ZeroMemory(secret);CryptographicOperations.ZeroMemory(part);}
    }

    public void Start(string sid)
    {
        lock(gate){
            if(supervisor is not null&&supervisor.Status.State!="off"||File.Exists(Marker))throw new InvalidOperationException("MESH session busy or needs cleanup");
            var materials=Identity(sid);
            try {
                if(!owners.TryGetValue(sid,out var access)){
                    access=new MeshMaterials(Exchange,
                        new Vault(Store.UserPath(sid,".mesh.dpapi"),"family-connect/mesh-materials/v1\0"+sid,MeshWire.MaxCache),
                        new Vault(Store.UserPath(sid,".mesh-receipt.dpapi"),"family-connect/mesh-receipt/v1\0"+sid,MeshWire.MaxReceipt),
                        ()=>Clock.Elapsed,AppVersion,VersionCode,
                        new MeshMeetings(new Vault(Store.UserPath(sid,".mesh-meetings.dpapi"),"family-connect/mesh-meetings/v1\0"+sid,MeshWire.MaxMeetings)));
                    owners[sid]=access;
                }
                var next=new MeshSupervisor(new Windows(),access);
                cancel?.Dispose();cancel=new CancellationTokenSource();
                owner=sid;stopping=false;supervisor=next;
                worker=Run(next,materials,cancel.Token);
            }catch{materials.Dispose();throw;}
        }
    }
    static async Task Run(MeshSupervisor current,MeshIdentity materials,CancellationToken token)
    {
        // Yield before slow operations so the pipe can answer status and Disconnect while starting.
        await Task.Yield();
        try{await current.Run(materials,token);}
        finally{materials.Dispose();}
    }
    public void Stop()
    {
        lock(gate){
            if(supervisor is null||supervisor.Status.State=="off")return;
            if(worker is null or {IsCompleted:true}){
                // The session ended, but its network settings could not be removed. Disconnect tries again.
                if(supervisor.Status.Error=="mesh-cleanup-required")worker=Retry(supervisor);
                return;
            }
            stopping=true;cancel?.Cancel();
        }
    }
    static async Task Retry(MeshSupervisor current)
    {
        await Task.Yield();
        try{await Recover();current.Cleaned();}
        catch(Exception){}
    }
    public async Task Shutdown()
    {
        Task? task;
        lock(gate){
            if(worker is {IsCompleted:false}){stopping=true;cancel?.Cancel();}
            task=worker;
        }
        if(task is not null)await task;
    }

    // One access-material command to a fresh, verified worker process.
    static Task<byte[]> Exchange(byte[] frame,TimeSpan budget,CancellationToken token)
    {
        Process process;IDisposable resources;
        try{(process,resources)=MeshEngine.Launch("--materials-stdio");}
        catch(Exception){CryptographicOperations.ZeroMemory(frame);throw new MeshFailure("WORKER_UNAVAILABLE");}
        return MeshProcess.Exchange(process,resources,frame,budget,token);
    }

    sealed class Windows:IMeshPlatform
    {
        public TimeSpan Now=>Clock.Elapsed;
        public Task Delay(TimeSpan time,CancellationToken token)=>Task.Delay(time,token);
        public async Task<int> Prepare(CancellationToken token)
        {
            int index;
            try{index=await MeshNetwork.Preflight();}
            catch(OperationCanceledException){throw new MeshFailure("DEADLINE");}
            token.ThrowIfCancellationRequested();
            if(index<=0)throw new MeshFailure("UNDERLAY_UNAVAILABLE");
            // Nothing has changed yet. From here the worker may create its adapter, so a crash
            // of this service must find the record.
            Store.Atomic(Marker,JsonSerializer.SerializeToUtf8Bytes(new Journal(1,MeshWire.Interface),Activation.Json));
            return index;
        }
        public bool Usable(int underlying)
        {
            try {
                foreach(var adapter in NetworkInterface.GetAllNetworkInterfaces()){
                    if(adapter.OperationalStatus!=OperationalStatus.Up||adapter.Name==MeshWire.Interface)continue;
#if !TCP_SESSION_TEST
                    if(adapter.NetworkInterfaceType==NetworkInterfaceType.Loopback)continue;
#endif
                    try{if(adapter.GetIPProperties().GetIPv4Properties()?.Index==underlying)return true;}
                    catch(NetworkInformationException){}
                }
            }catch(NetworkInformationException){}
            return false;
        }
        public IMeshWorker Launch()
        {
            try{var(process,resources)=MeshEngine.Launch("--stdio");return new MeshProcess(process,resources);}
            catch(Exception){throw new MeshFailure("WORKER_UNAVAILABLE");}
        }
        public async Task Attach(CancellationToken token)
        {
            try{await MeshNetwork.Apply();}
            catch(OperationCanceledException){throw new MeshFailure("DEADLINE");}
        }
        public Task Detach()=>Recover();
    }

    // Protected per-user storage under the service's own root.
    sealed class Vault(string path,string purpose,int limit):IMeshStore
    {
        readonly byte[] entropy=SHA256.HashData(Encoding.UTF8.GetBytes(purpose));
        public byte[]? Read()
        {
            var info=new FileInfo(path);
            if(!info.Exists)return null;
            if((info.Attributes&FileAttributes.ReparsePoint)!=0||info.Length<1||info.Length>limit+4096)throw new IOException("Unsafe MESH store");
            return ProtectedData.Unprotect(File.ReadAllBytes(path),entropy,DataProtectionScope.CurrentUser);
        }
        public void Write(byte[] raw)
        {
            if(raw.Length<1||raw.Length>limit)throw new IOException("MESH store size");
            Store.Atomic(path,ProtectedData.Protect(raw,entropy,DataProtectionScope.CurrentUser));
        }
    }
}
