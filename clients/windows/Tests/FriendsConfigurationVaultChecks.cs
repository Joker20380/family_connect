using System.Security.Cryptography;
using System.Text.Json;
using System.Text.Json.Nodes;
using FamilyConnect;

internal static class FriendsConfigurationVaultChecks
{
    internal static void Run()
    {
        if (!OperatingSystem.IsWindows()) { Console.WriteLine("SKIP Friends configuration DPAPI runtime (non-Windows host)."); return; }
        var root=Path.Combine(Path.GetTempPath(),"fc-config-vault-"+Guid.NewGuid().ToString("N"));Directory.CreateDirectory(root);
        using var identity=ControlIdentity.Restore(Enumerable.Range(0,96).Select(i=>(byte)i).ToArray());
        using var fixture=JsonDocument.Parse(File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory,"fixtures","desktop-friends-catalog-v2.json")));
        var f=fixture.RootElement;var anchor=Convert.FromBase64String(f.GetProperty("anchor").GetString()!);
        const string alice="S-1-5-21-1-2-3-1001",bob="S-1-5-21-1-2-3-1002";
        JsonElement Reply(string country,string name="valid_nl")
        {
            var item=f.GetProperty("vectors").EnumerateArray().Single(v=>v.GetProperty("name").GetString()==name);
            var node=JsonNode.Parse(item.GetProperty("reply").GetRawText())!;
            node["device"]=identity.Reference;node["country"]=country;node["address"]=country=="ru"?"10.84.0.2/32":"10.83.0.2/32";
            return JsonSerializer.SerializeToElement(node);
        }
        int checks=0;
        void Reject(Action action)
        {
            try { action(); }
            catch(Exception e) when(e is IOException or CryptographicException or FormatException) { checks++;return; }
            throw new Exception("Unsafe configuration accepted");
        }
        try
        {
            var first=FriendsConfigurationVault.Accept(root,alice,identity,anchor,"nl",(floor,hash)=>{
                if(floor!=0||hash is not null)throw new Exception("Unexpected first floor");return Reply("nl"); });
            FriendsConfigurationVault.Accept(root,alice,identity,anchor,"ru",(floor,hash)=>{
                if(floor!=2||hash!=first.CatalogHash)throw new Exception("Missing shared floor");return Reply("ru"); });
            Parallel.For(0,8,i=>{
                if(!OperatingSystem.IsWindows())throw new PlatformNotSupportedException();
                string country=i%2==0?"nl":"ru";
                FriendsConfigurationVault.Accept(root,alice,identity,anchor,country,(floor,hash)=>{
                    if(floor!=2||hash!=first.CatalogHash)throw new Exception("Concurrent floor lost");return Reply(country); });
            });
            string path=FriendsConfigurationVault.ConfigPath(root,alice);var saved=File.ReadAllBytes(path);
            if(System.Text.Encoding.UTF8.GetString(saved).Contains("tcp_id"))throw new Exception("Plaintext cache");
            using(var choices=JsonDocument.Parse(File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory,"fixtures","friends-selection-v3.json")))){
                var selectedAnchor=Convert.FromBase64String(choices.RootElement.GetProperty("anchor").GetString()!);
                string? selectedHash=null;
                foreach(string target in new[]{"nl-amsterdam-1","nl-amsterdam-2","nl-amsterdam-1"}){
                    var node=JsonNode.Parse(choices.RootElement.GetProperty("cases")[0].GetProperty("reply").GetRawText())!;
                    node["device"]=identity.Reference;node["gateway_id"]=target;
                    var reply=JsonSerializer.SerializeToElement(node);
                    var selected=FriendsConfigurationVault.Accept(root,alice,identity,selectedAnchor,target,(floor,hash)=>{
                        if(floor!=(selectedHash is null?0:1)||hash!=selectedHash)throw new Exception("Selected gateway floor lost");
                        return reply;
                    });
                    selectedHash=selected.CatalogHash;
                    if(selected.GatewayId!=target)throw new Exception("Selected gateway binding lost");
                }
                if(!saved.SequenceEqual(File.ReadAllBytes(path)))throw new Exception("Legacy configuration changed by explicit selection");
                string selectionPath=path+".gateways";var selectedSaved=File.ReadAllBytes(selectionPath);
                Reject(()=>FriendsConfigurationVault.Accept(root,alice,identity,selectedAnchor,"nl-amsterdam-2",(_,_)=>throw new IOException("network denied")));
                if(!selectedSaved.SequenceEqual(File.ReadAllBytes(selectionPath)))throw new Exception("Selection floor reset on network failure");
                File.Delete(selectionPath);
                Reject(()=>FriendsConfigurationVault.Accept(root,alice,identity,selectedAnchor,"nl-amsterdam-2",(_,_)=>throw new Exception("Selection cache recreated")));
            }
            // The servers of the signed list (schema 4) have a journal of their own; the two built-in servers never take schema 4.
            using(var vectors=JsonDocument.Parse(File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory,"fixtures","server-list-v1.json")))){
                var listAnchor=Convert.FromBase64String(vectors.RootElement.GetProperty("anchor").GetString()!);
                JsonElement Listed(string name){
                    var sample=vectors.RootElement.GetProperty("configurations").EnumerateArray().Single(v=>v.GetProperty("name").GetString()==name);
                    var node=JsonNode.Parse(sample.GetProperty("reply").GetRawText())!;node["device"]=identity.Reference;return JsonSerializer.SerializeToElement(node);
                }
                var frankfurt=FriendsConfigurationVault.Accept(root,alice,identity,listAnchor,"de-frankfurt-1",(floor,hash)=>{
                    if(floor!=0||hash is not null)throw new Exception("Unexpected first floor of the list");return Listed("de-frankfurt-1"); });
                if(frankfurt.GatewayId!="de-frankfurt-1"||frankfurt.Country!="de"||frankfurt.Sequence!=7||frankfurt.Address!="10.91.4.7/32")throw new Exception("Listed server binding lost");
                FriendsConfigurationVault.Accept(root,alice,identity,listAnchor,"de-frankfurt-1",(floor,hash)=>{
                    if(floor!=7||hash!=frankfurt.CatalogHash)throw new Exception("Listed floor lost");return Listed("de-frankfurt-1"); });
                string listedPath=path+".servers";
                if(!File.Exists(listedPath)||!File.Exists(listedPath+".initialized"))throw new Exception("Journal of the listed servers missing");
                if(!saved.SequenceEqual(File.ReadAllBytes(path)))throw new Exception("Legacy configuration changed by a listed server");
                if(System.Text.Encoding.UTF8.GetString(File.ReadAllBytes(listedPath)).Contains("tcp_id"))throw new Exception("Plaintext journal of the list");
                Reject(()=>FriendsConfigurationVault.Accept(root,alice,identity,listAnchor,"nl-amsterdam-2",(_,_)=>Listed("nl-amsterdam-2")));
                // The same catalogue again (the vector refuses it only against another previous hash) is accepted and keeps the floor; the journal is
                // written again (DPAPI never writes the same bytes twice), so the bytes a refusal must leave alone are taken after it.
                if(FriendsConfigurationVault.Accept(root,alice,identity,listAnchor,"de-frankfurt-1",(_,_)=>Listed("same-sequence-other-catalogue")).CatalogHash!=frankfurt.CatalogHash)throw new Exception("The same catalogue again changed the floor");
                var listedSaved=File.ReadAllBytes(listedPath);
                // Another catalogue of the same sequence is refused, as is a server the catalogue does not name.
                Reject(()=>FriendsConfigurationVault.Accept(root,alice,identity,listAnchor,"de-frankfurt-1",(_,_)=>ServerListChecks.OtherCatalogueOfTheSameSequence(Listed("de-frankfurt-1"))));
                Reject(()=>FriendsConfigurationVault.Accept(root,alice,identity,listAnchor,"de-frankfurt-1",(_,_)=>Listed("server-not-in-the-catalogue")));
                Reject(()=>FriendsConfigurationVault.Accept(root,alice,identity,listAnchor,"de-frankfurt-1",(_,_)=>throw new IOException("network denied")));
                if(!listedSaved.SequenceEqual(File.ReadAllBytes(listedPath)))throw new Exception("Journal of the list changed by a refusal");
                if(!saved.SequenceEqual(File.ReadAllBytes(path)))throw new Exception("Legacy configuration changed by a refused listed server");
            }
            Reject(()=>FriendsConfigurationVault.Accept(root,alice,identity,anchor,"nl",(_,_)=>Reply("nl","valid_flags")));
            if(!saved.SequenceEqual(File.ReadAllBytes(path)))throw new Exception("Rejected replacement modified cache");
            Reject(()=>FriendsConfigurationVault.Accept(root,alice,identity,anchor,"nl",(_,_)=>throw new IOException("network denied")));
            if(!saved.SequenceEqual(File.ReadAllBytes(path)))throw new Exception("Network error modified cache");
            string other=FriendsConfigurationVault.ConfigPath(root,bob);
            File.Copy(path,other);File.Copy(path+".initialized",other+".initialized");
            Reject(()=>FriendsConfigurationVault.Accept(root,bob,identity,anchor,"nl",(_,_)=>throw new Exception("Corrupt cache reached network")));
            File.WriteAllBytes(path,new byte[]{1,2,3});
            Reject(()=>FriendsConfigurationVault.Accept(root,alice,identity,anchor,"nl",(_,_)=>throw new Exception("Corrupt cache reached network")));
            File.Delete(path);
            Reject(()=>FriendsConfigurationVault.Accept(root,alice,identity,anchor,"nl",(_,_)=>throw new Exception("Missing cache recreated")));
            File.WriteAllBytes(path,saved);File.Delete(path+".initialized");
            Reject(()=>FriendsConfigurationVault.Accept(root,alice,identity,anchor,"nl",(_,_)=>throw new Exception("Missing marker recreated")));
            Console.WriteLine($"Friends configuration DPAPI: save/resume, parallel/global floor, the journal of the listed servers and {checks} refusal checks passed.");
        }
        finally { Directory.Delete(root,true); }
    }
}
