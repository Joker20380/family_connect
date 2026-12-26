using System.Text;
using System.Text.Json;
using FamilyConnect;

/// <summary>The public list of servers and its catalogue (schema 4), judged by the vectors that Python and Android judge.</summary>
internal static class ServerListChecks
{
    static byte[] Bytes(JsonElement value) => Encoding.UTF8.GetBytes(value.GetRawText());
    static string? Previous(JsonElement sample, JsonElement envelope)
    {
        if (!sample.TryGetProperty("previous_hash", out var value)) return null;
        return value.GetString() == "SAME" ? ControlProtocol.Hash(Convert.FromBase64String(envelope.GetProperty("payload").GetString()!)) : value.GetString();
    }

    internal static void Run()
    {
        using var document = JsonDocument.Parse(File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory, "fixtures", "server-list-v1.json")));
        var fixture = document.RootElement;
        var anchor = Convert.FromBase64String(fixture.GetProperty("anchor").GetString()!);
        int accepted = 0, refused = 0;
        foreach (var sample in fixture.GetProperty("lists").EnumerateArray())
        {
            string name = sample.GetProperty("name").GetString()!;
            var envelope = sample.GetProperty("envelope"); long floor = sample.GetProperty("floor").GetInt64();
            ServerList? listed = null;
            try { listed = ServerList.Verify(Bytes(envelope), anchor, floor, Previous(sample, envelope)); }
            catch (FormatException e) when (e.Message == "Invalid server list") { }
            if ((listed is not null) != sample.GetProperty("valid").GetBoolean()) throw new Exception("List vector mismatch: " + name);
            if (listed is null) { refused++; continue; }
            accepted++;
            var ids = sample.GetProperty("ids").EnumerateArray().Select(id => id.GetString()).ToArray();
            if (!ids.SequenceEqual(listed.Idents())) throw new Exception("List order mismatch: " + name);
            if (listed.Find(ids[0])?.Country != ids[0]![..2] || listed.Find("ru") is not null) throw new Exception("List lookup: " + name);
        }
        if (accepted < 3 || refused < 15) throw new Exception("Too few list vectors");
        var first = fixture.GetProperty("lists")[0].GetProperty("envelope");
        var three = ServerList.Verify(Bytes(first), anchor);
        var third = three.Find("de-frankfurt-1")!;
        if (third.Name(true) != "Франкфурт" || third.Name(false) != "Frankfurt" || third.Latitude != 50.11 || third.Longitude != 8.68 || three.Sequence != 3 || three.Digest.Length != 64)
            throw new Exception("List names and places");
        bool rejected = false;
        try { ServerList.Verify(Bytes(first), new byte[32]); } catch (FormatException) { rejected = true; }
        if (!rejected) throw new Exception("Another key signed a list");
        if (!ServerList.BuiltIn.Idents().SequenceEqual(new[] { "nl-amsterdam-1", "nl-amsterdam-2" }) || !ServerList.BuiltIn.Idents().All(FriendsCatalog.Explicit))
            throw new Exception("Built-in servers");
        foreach (var wrong in new[] { "ru", "nl", "", "nl-amsterdam-0", "NL-amsterdam-1", "nl-amsterdam-1 ", "../nl-amsterdam-1" })
            if (ServerList.Ident(wrong)) throw new Exception("Identifier accepted: " + wrong);
        Console.WriteLine($"Server list: {accepted} accepted and {refused} refused shared vectors judged as Python judges them.");

        string device = fixture.GetProperty("device").GetString()!;
        var key = Convert.FromBase64String(fixture.GetProperty("wireguard_key").GetString()!);
        accepted = refused = 0;
        foreach (var sample in fixture.GetProperty("configurations").EnumerateArray())
        {
            string name = sample.GetProperty("name").GetString()!, target = sample.GetProperty("target").GetString()!;
            var reply = sample.GetProperty("reply"); long floor = sample.GetProperty("floor").GetInt64();
            string? previous = sample.TryGetProperty("previous_hash", out var hash) ? hash.GetString() : null;
            FriendsConfiguration? made = null;
            try { made = ServerCatalog.VerifyConfiguration(reply, anchor, device, target, key, floor, previous); }
            catch (FormatException e) when (e.Message == "Invalid server configuration") { }
            if ((made is not null) != sample.GetProperty("valid").GetBoolean()) throw new Exception("Configuration vector mismatch: " + name);
            if (made is null) { refused++; continue; }
            accepted++;
            string credential = reply.GetProperty("tcp_id").GetString()!, address = reply.GetProperty("address").GetString()!;
            if (made.GatewayId != target || made.Country != target[..2] || made.Sequence != 7 || made.Address != address) throw new Exception("Configuration binding: " + name);
            if (!made.Tcp.Contains("\"id\":\"" + credential + "\"") || made.Tcp.Contains("DEVICE_CREDENTIAL")) throw new Exception("TCP credential: " + name);
            if (!made.Awg.Contains("Address = " + address + "\n") || made.Awg.Contains("LOCAL_DEVICE_KEY") || made.Awg.Contains("ASSIGNED_ADDRESS")) throw new Exception("AWG materialization: " + name);
            if (made.ToString().Contains(made.Tcp) || made.ToString().Contains(made.Awg) || made.ToString().Contains(Convert.ToBase64String(key))) throw new Exception("Redaction: " + name);
            var native = FriendsCatalog.NativeAwg(made);
            if (native.Address != address[..^3] || native.ToString().Contains(Convert.ToBase64String(key))) throw new Exception("Native AWG: " + name);
            var grant = FriendsCatalog.NativeTcp(made, fixture.GetProperty("wireguard_key").GetString()!);
            if (grant.Sequence != made.Sequence || grant.Id != credential) throw new Exception("Native TCP: " + name);
            var catalog = ServerCatalog.Verify(Bytes(reply.GetProperty("catalog")), anchor);
            if (catalog.Sequence != made.Sequence || catalog.Digest != made.CatalogHash || !catalog.Servers.ContainsKey(target)) throw new Exception("Catalogue floor: " + name);
            // The check of the two built-in servers knows nothing of schema 4.
            rejected = false;
            try { FriendsCatalog.Verify(reply, anchor, device, FriendsCatalog.Explicit(target) ? target : "nl-amsterdam-1", key); } catch (FormatException) { rejected = true; }
            if (!rejected) throw new Exception("Schema 4 taken for schema 3: " + name);
        }
        if (accepted < 2 || refused < 15) throw new Exception("Too few configuration vectors");
        using var earlier = JsonDocument.Parse(File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory, "fixtures", "friends-selection-v3.json")));
        var old = earlier.RootElement; var oldAnchor = Convert.FromBase64String(old.GetProperty("anchor").GetString()!);
        var oldReply = old.GetProperty("cases")[0].GetProperty("reply");
        rejected = false;
        try { ServerCatalog.Verify(Bytes(oldReply.GetProperty("catalog")), oldAnchor); } catch (FormatException) { rejected = true; }
        if (!rejected) throw new Exception("Schema 3 taken for schema 4");
        Console.WriteLine($"Server catalogue: {accepted} accepted and {refused} refused shared vectors judged as Python judges them.");
    }
}
