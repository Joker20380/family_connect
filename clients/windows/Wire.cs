using System.Buffers.Binary;
using System.IO.Pipes;
using System.Text.Json;
namespace FamilyConnect;
public sealed record Request(string Action, string? Activation=null);
// Http2Ready/Http3Ready: a signed HTTP profile is stored for this user. MeshAvailable: the MESH
// worker is installed. Notice is information about a working session, never a failure.
// Detail is the native reason code behind a MESH Error, for the user and for support.
public sealed record Reply(bool Ok, string State, string? Code=null, string? Error=null, bool TcpReady=false, string? Transport=null, bool AwgReady=false,bool Automatic=false,bool FriendsReady=false,string? Device=null,
    bool Http2Ready=false,bool Http3Ready=false,bool MeshAvailable=false,string? Notice=null,string? Detail=null);
public static class Wire
{
    public const string Pipe="FamilyConnect.Broker.v1";
    public static async Task<T> Read<T>(Stream stream,CancellationToken token)
    {
        byte[] header=new byte[4]; await stream.ReadExactlyAsync(header,token);
        int length=BinaryPrimitives.ReadInt32LittleEndian(header);
        if(length<1 || length>16384)throw new IOException("size");
        byte[] data=new byte[length];await stream.ReadExactlyAsync(data,token);
        return JsonSerializer.Deserialize<T>(data,Activation.Json) ?? throw new IOException("message");
    }
    public static async Task Write<T>(Stream stream,T value,CancellationToken token)
    {
        byte[] data=JsonSerializer.SerializeToUtf8Bytes(value,Activation.Json),header=new byte[4];
        if(data.Length>16384)throw new IOException("size");
        BinaryPrimitives.WriteInt32LittleEndian(header,data.Length);
        await stream.WriteAsync(header,token);await stream.WriteAsync(data,token);await stream.FlushAsync(token);
    }
    public static async Task<Reply> Call(Request request)
    {
        using var timeout=new CancellationTokenSource(TimeSpan.FromSeconds(35));
        using var pipe=new NamedPipeClientStream(".",Pipe,PipeAccessRights.ReadWrite,PipeOptions.Asynchronous,
            System.Security.Principal.TokenImpersonationLevel.Impersonation,HandleInheritability.None);
        await pipe.ConnectAsync(timeout.Token);
        Native.VerifyPipeServer(pipe.SafePipeHandle);
        await Write(pipe,request,timeout.Token);return await Read<Reply>(pipe,timeout.Token);
    }
}
