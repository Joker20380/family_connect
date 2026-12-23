using System.Text.Json;
namespace FamilyConnect;

// Windows network settings of the MESH adapter. The worker creates fcmesh0; the fixed script
// gives it an address, the default routes and DNS, and removes exactly those again.
internal static class MeshNetwork
{
#if TCP_SESSION_TEST
    const bool Test=true;
#else
    const bool Test=false;
#endif
    static Task<JsonElement> Call(string operation,TimeSpan limit)=>
        TcpNetwork.Script("FamilyConnect.MeshNetwork.ps1",JsonSerializer.Serialize(new{operation,test=Test}),operation,limit);
    // Refuses settings that MESH would collide with and changes nothing. Returns the interface
    // index of the physical uplink, or 0 when the computer has no default route.
    public static async Task<int> Preflight()=>(await Call("preflight",TimeSpan.FromSeconds(55))).GetProperty("index").GetInt32();
    // The worker waits 30 seconds for its routes, so this is bounded more tightly than the other calls.
    public static Task Apply()=>Call("apply",TimeSpan.FromSeconds(25));
    public static Task Cleanup()=>Call("cleanup",TimeSpan.FromSeconds(55));
}
