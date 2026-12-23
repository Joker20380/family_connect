using System.Security.AccessControl;
using System.Security.Cryptography;
using System.Security.Principal;
using System.Text;
using Org.BouncyCastle.Crypto.Parameters;
using Org.BouncyCastle.Security;
namespace FamilyConnect;
internal static class Store
{
    public static string Root=>Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.CommonApplicationData),"FamilyConnect");
    public static string TunnelPath=>Path.Combine(Root,"fc-native.conf.dpapi");
    public static string OwnerPath=>Path.Combine(Root,"owner");
    public static void SecureRoot()
    {
        var dir=Directory.CreateDirectory(Root);
        if((dir.Attributes&FileAttributes.ReparsePoint)!=0)throw new IOException("unsafe store");
        var administrators=new SecurityIdentifier(WellKnownSidType.BuiltinAdministratorsSid,null);
        var system=new SecurityIdentifier(WellKnownSidType.LocalSystemSid,null);
        var owner=dir.GetAccessControl(AccessControlSections.Owner).GetOwner(typeof(SecurityIdentifier));
        // Reject an unprivileged pre-created directory: removing its DACL alone
        // would still let its owner restore access to subsequently stored keys.
        if(!administrators.Equals(owner)&&!system.Equals(owner)
            && !(Native.Admin&&WindowsIdentity.GetCurrent().User?.Equals(owner)==true))throw new IOException("unsafe store owner");
        var acl=new DirectorySecurity();acl.SetAccessRuleProtection(true,false);
        acl.SetOwner(administrators);
        foreach(var role in new[]{WellKnownSidType.LocalSystemSid,WellKnownSidType.BuiltinAdministratorsSid})
            acl.AddAccessRule(new FileSystemAccessRule(new SecurityIdentifier(role,null),FileSystemRights.FullControl,
                InheritanceFlags.ContainerInherit|InheritanceFlags.ObjectInherit,PropagationFlags.None,AccessControlType.Allow));
        dir.SetAccessControl(acl);
    }
    public static string UserPath(string sid,string suffix)=>Path.Combine(Root,Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(sid)))+suffix);
    public static void Atomic(string path,byte[] bytes)
    {
        var temp=Path.Combine(Root,Guid.NewGuid().ToString("N")+".tmp");
        try{using(var file=new FileStream(temp,FileMode.CreateNew,FileAccess.Write,FileShare.None)){file.Write(bytes);file.Flush(true);}File.Move(temp,path,true);}
        finally{File.Delete(temp);}
    }
    public static byte[] Key(string sid)
    {
        string path=UserPath(sid,".key.dpapi");
        if(!File.Exists(path)){
            if(FriendsIdentityVault.HasState(Root,sid))throw new IOException("Enrolled WG key recovery required");
            var key=new X25519PrivateKeyParameters(new SecureRandom()).GetEncoded();
            try{Atomic(path,ProtectedData.Protect(key,null,DataProtectionScope.CurrentUser));}
            finally{CryptographicOperations.ZeroMemory(key);}
        }
        var info=new FileInfo(path);
        if((info.Attributes&FileAttributes.ReparsePoint)!=0||info.Length<1||info.Length>4096)
            throw new IOException("Unsafe WG key file");
        return ProtectedData.Unprotect(File.ReadAllBytes(path),null,DataProtectionScope.CurrentUser);
    }
    internal static ControlIdentity FriendsIdentity(string sid, bool create) =>
        FriendsIdentityVault.Load(Root, sid, create, mayCreate =>
        {
            if (mayCreate) return Key(sid);
            // Do not use Key(): its legacy create-on-missing behavior is forbidden
            // when resuming an already registered friends identity.
            var path = UserPath(sid, ".key.dpapi");
            var info = new FileInfo(path);
            if (!info.Exists || (info.Attributes & FileAttributes.ReparsePoint) != 0
                || info.Length < 1 || info.Length > 4096) throw new IOException("WG key recovery required");
            return ProtectedData.Unprotect(File.ReadAllBytes(path), null, DataProtectionScope.CurrentUser);
        });

    public static string Public(string sid)
    {
        var key=Key(sid);try{return Convert.ToBase64String(new X25519PrivateKeyParameters(key,0).GeneratePublicKey().GetEncoded());}
        finally{CryptographicOperations.ZeroMemory(key);}
    }
    public static void Activate(string sid,string envelope)
    {
        string publicKey=Public(sid);
        var root=Convert.FromBase64String(File.ReadAllText(Path.Combine(AppContext.BaseDirectory,"activation.pub")).Trim());
        var grant=Activation.Verify(envelope,root,publicKey,DateTimeOffset.UtcNow.ToUnixTimeSeconds());
        var key=Key(sid);
        try{Atomic(UserPath(sid,".conf.dpapi"),Native.EncryptTunnel(Encoding.UTF8.GetBytes(Activation.Config(grant,Convert.ToBase64String(key)))));}
        finally{CryptographicOperations.ZeroMemory(key);}
    }
    static byte[] ActivationRoot()=>Convert.FromBase64String(File.ReadAllText(Path.Combine(AppContext.BaseDirectory,"activation.pub")).Trim());
    public static TcpGrant? Tcp(string sid)
    {
        var path=UserPath(sid,".tcp.dpapi");
        if(!File.Exists(path))return null;
        if(new FileInfo(path).Length>16384)throw new FormatException("stored profile size");
        // DPAPI runs as the broker (LocalSystem); per-user ownership is enforced by the pipe SID and protected store.
        var raw=ProtectedData.Unprotect(File.ReadAllBytes(path),null,DataProtectionScope.CurrentUser);
        try{return TcpProfile.Verify(Encoding.UTF8.GetString(raw),ActivationRoot(),Public(sid),null);}
        finally{CryptographicOperations.ZeroMemory(raw);}
    }
    public static void ActivateTcp(string sid,string envelope)
    {
        var next=TcpProfile.Verify(envelope,ActivationRoot(),Public(sid),DateTimeOffset.UtcNow.ToUnixTimeSeconds());
        // HTTP/2 and HTTP/3 profiles have their own slots; this one keeps its version 1/2 meaning.
        if(next.Version==3)throw new FormatException("TCP activation version");
        TcpProfile.CheckReplacement(next,Tcp(sid));
        var raw=Encoding.UTF8.GetBytes(envelope);
        try{Atomic(UserPath(sid,".tcp.dpapi"),ProtectedData.Protect(raw,null,DataProtectionScope.CurrentUser));}
        finally{CryptographicOperations.ZeroMemory(raw);}
    }

    // One slot per HTTP transport, so HTTP/3 can fall back to a stored HTTP/2 profile.
    static string HttpPath(string sid,string kind)=>UserPath(sid,kind switch{"http2"=>".http2.dpapi","http3"=>".http3.dpapi",_=>throw new FormatException("HTTP transport")});
    public static bool HttpReady(string sid,string kind)=>File.Exists(HttpPath(sid,kind));
    public static TcpGrant? Http(string sid,string kind)
    {
        var path=HttpPath(sid,kind);
        if(!File.Exists(path))return null;
        if(new FileInfo(path).Length>16384)throw new FormatException("stored profile size");
        var raw=ProtectedData.Unprotect(File.ReadAllBytes(path),null,DataProtectionScope.CurrentUser);
        try{
            var grant=TcpProfile.Verify(Encoding.UTF8.GetString(raw),ActivationRoot(),Public(sid),null);
            if(TcpProfile.Kind(grant)!=kind)throw new FormatException("stored HTTP transport");
            return grant;
        }finally{CryptographicOperations.ZeroMemory(raw);}
    }
    public static string ActivateHttp(string sid,string envelope)
    {
        var next=TcpProfile.Verify(envelope,ActivationRoot(),Public(sid),DateTimeOffset.UtcNow.ToUnixTimeSeconds());
        if(next.Version!=3)throw new FormatException("HTTP activation version");
        var kind=TcpProfile.Kind(next);
        TcpProfile.CheckReplacement(next,Http(sid,kind));
        var raw=Encoding.UTF8.GetBytes(envelope);
        try{Atomic(HttpPath(sid,kind),ProtectedData.Protect(raw,null,DataProtectionScope.CurrentUser));}
        finally{CryptographicOperations.ZeroMemory(raw);}
        return kind;
    }

    public static AwgGrant? Awg(string sid)
    {
        var path=UserPath(sid,".awg.dpapi");if(!File.Exists(path))return null;
        if(new FileInfo(path).Length>16384)throw new FormatException("stored profile size");
        var raw=ProtectedData.Unprotect(File.ReadAllBytes(path),null,DataProtectionScope.CurrentUser);
        try{return AwgProfile.Verify(Encoding.UTF8.GetString(raw),ActivationRoot(),Public(sid),null);}
        finally{CryptographicOperations.ZeroMemory(raw);}
    }
    public static void ActivateAwg(string sid,string envelope)
    {
        var next=AwgProfile.Verify(envelope,ActivationRoot(),Public(sid),DateTimeOffset.UtcNow.ToUnixTimeSeconds());
        AwgProfile.CheckReplacement(next,Awg(sid));var raw=Encoding.UTF8.GetBytes(envelope);
        try{Atomic(UserPath(sid,".awg.dpapi"),ProtectedData.Protect(raw,null,DataProtectionScope.CurrentUser));}
        finally{CryptographicOperations.ZeroMemory(raw);}
    }

}
