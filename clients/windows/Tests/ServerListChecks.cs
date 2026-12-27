using System.Net;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using FamilyConnect;
using Org.BouncyCastle.Crypto.Parameters;
using Org.BouncyCastle.Crypto.Signers;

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
        // Rollback protection with the real floor of a journal: the same catalogue again is accepted, another one of the same sequence is refused.
        var valid = fixture.GetProperty("configurations")[0].GetProperty("reply");
        var kept = ServerCatalog.VerifyConfiguration(valid, anchor, device, "de-frankfurt-1", key);
        if (ServerCatalog.VerifyConfiguration(valid, anchor, device, "de-frankfurt-1", key, kept.Sequence, kept.CatalogHash).CatalogHash != kept.CatalogHash) throw new Exception("The same catalogue again");
        var other = OtherCatalogueOfTheSameSequence(valid);
        var otherMade = ServerCatalog.VerifyConfiguration(other, anchor, device, "de-frankfurt-1", key);
        if (otherMade.Sequence != kept.Sequence || otherMade.CatalogHash == kept.CatalogHash) throw new Exception("The other catalogue of the same sequence is not another one");
        rejected = false;
        try { ServerCatalog.VerifyConfiguration(other, anchor, device, "de-frankfurt-1", key, kept.Sequence, kept.CatalogHash); } catch (FormatException) { rejected = true; }
        if (!rejected) throw new Exception("Another catalogue of the same sequence accepted over the floor");
        using var earlier = JsonDocument.Parse(File.ReadAllBytes(Path.Combine(AppContext.BaseDirectory, "fixtures", "friends-selection-v3.json")));
        var old = earlier.RootElement; var oldAnchor = Convert.FromBase64String(old.GetProperty("anchor").GetString()!);
        var oldReply = old.GetProperty("cases")[0].GetProperty("reply");
        rejected = false;
        try { ServerCatalog.Verify(Bytes(oldReply.GetProperty("catalog")), oldAnchor); } catch (FormatException) { rejected = true; }
        if (!rejected) throw new Exception("Schema 3 taken for schema 4");
        Console.WriteLine($"Server catalogue: {accepted} accepted and {refused} refused shared vectors judged as Python judges them.");

        Offered(fixture, anchor);
        Kept(fixture, anchor);
    }

    /// <summary>The list that the programs offer: the built-in servers until a verified list is offered, and the countries of the servers in two languages.</summary>
    static void Offered(JsonElement fixture, byte[] anchor)
    {
        if (!ReferenceEquals(ServerList.Current, ServerList.BuiltIn)) throw new Exception("The list offered at the start is not the built-in one");
        var three = ServerList.Verify(Bytes(fixture.GetProperty("lists")[0].GetProperty("envelope")), anchor);
        ServerList.Offer(three);
        try { if (!ServerList.Current.Idents().SequenceEqual(new[] { "nl-amsterdam-1", "nl-amsterdam-2", "de-frankfurt-1" })) throw new Exception("The offered list is not shown"); }
        finally { ServerList.Offer(null); }
        if (!ReferenceEquals(ServerList.Current, ServerList.BuiltIn)) throw new Exception("The built-in servers do not come back");
        if (ServerList.Country("de", true) != "Германия" || ServerList.Country("de", false) != "Germany" || ServerList.Country("nl", true) != "Нидерланды" || ServerList.Country("zz", true) != "ZZ")
            throw new Exception("The names of the countries");
        Console.WriteLine("Server list offered: the built-in servers, a verified list, the built-in servers again.");
    }

    sealed class Handler(Func<HttpRequestMessage, HttpResponseMessage> respond) : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken token) => Task.FromResult(respond(request));
    }
    static HttpClient Serving(Func<HttpResponseMessage> respond) => new(new Handler(_ => respond()));
    static HttpResponseMessage Body(string text, HttpStatusCode status = HttpStatusCode.OK) => new(status) { Content = new StringContent(text, Encoding.UTF8, "application/json") };

    /// <summary>A list signed with the synthetic seed of the shared vectors (never a release key), for lists the vectors do not hold.</summary>
    static string Signed(long sequence, params string[] idents)
    {
        var payload = JsonSerializer.SerializeToUtf8Bytes(new { schema = 1, sequence, servers = idents.Select(id => new { id, country = id[..2], name = new { ru = "Город", en = "Town" }, place = new[] { 50.11, 8.68 } }) });
        var signer = new Ed25519Signer(); signer.Init(true, new Ed25519PrivateKeyParameters(Enumerable.Range(0, 32).Select(i => (byte)i).ToArray(), 0));
        var domain = Encoding.UTF8.GetBytes("family-connect/server-list/v1\0"); signer.BlockUpdate(domain, 0, domain.Length); signer.BlockUpdate(payload, 0, payload.Length);
        return JsonSerializer.Serialize(new { payload = Convert.ToBase64String(payload), signature = Convert.ToBase64String(signer.GenerateSignature()) });
    }

    /// <summary>Another catalogue of the same sequence as the reply's own, signed with the synthetic seed of the shared vectors (never a release key):
    /// the first Amsterdam server leaves it, so its digest differs while it still names the server asked for.</summary>
    internal static JsonElement OtherCatalogueOfTheSameSequence(JsonElement reply)
    {
        var node = JsonNode.Parse(reply.GetRawText())!;
        var payload = JsonNode.Parse(Convert.FromBase64String(node["catalog"]!["payload"]!.GetValue<string>()))!.AsObject();
        payload["gateways"]!.AsArray().RemoveAt(0);
        var raw = JsonSerializer.SerializeToUtf8Bytes(payload);
        var signer = new Ed25519Signer(); signer.Init(true, new Ed25519PrivateKeyParameters(Enumerable.Range(0, 32).Select(i => (byte)i).ToArray(), 0));
        var domain = Encoding.UTF8.GetBytes("family-connect/invited-test/v1\0"); signer.BlockUpdate(domain, 0, domain.Length); signer.BlockUpdate(raw, 0, raw.Length);
        node["catalog"] = new JsonObject { ["payload"] = Convert.ToBase64String(raw), ["signature"] = Convert.ToBase64String(signer.GenerateSignature()) };
        return JsonSerializer.SerializeToElement(node);
    }

    /// <summary>The list kept on the computer: fetched, judged against the floor, saved, read again at the next start; every trouble leaves the list of before.</summary>
    static void Kept(JsonElement fixture, byte[] anchor)
    {
        string root = Path.Combine(Path.GetTempPath(), "fc-server-list-" + Guid.NewGuid().ToString("N"));
        JsonElement List(string name) => fixture.GetProperty("lists").EnumerateArray().Single(sample => sample.GetProperty("name").GetString() == name).GetProperty("envelope");
        // The vectors hold the list of sequence 3 and the list of sequence 4; the older list and the other list of sequence 3 are signed here with the seed of the vectors.
        string three = List("three-servers").GetRawText(), one = List("one-server").GetRawText(), foreign = List("signed-for-the-catalogue").GetRawText(),
            older = Signed(2, "nl-amsterdam-1", "nl-amsterdam-2"), other = Signed(3, "de-frankfurt-1");
        if (ServerList.Verify(Encoding.UTF8.GetBytes(older), anchor).Sequence != 2 || ServerList.Verify(Encoding.UTF8.GetBytes(other), anchor).Idents().Single() != "de-frankfurt-1")
            throw new Exception("The lists signed here are not read");
        int checks = 0;
        void Unchanged(Task<bool> refresh, string[] idents, string what)
        {
            if (refresh.GetAwaiter().GetResult() || !ServerList.Current.Idents().SequenceEqual(idents)) throw new Exception(what); checks++;
        }
        ServerListStore.Forget();
        try
        {
            // Nothing saved: the built-in servers, no error.
            ServerListStore.Load(root, anchor);
            if (!ReferenceEquals(ServerList.Current, ServerList.BuiltIn)) throw new Exception("A list from nowhere");
            Unchanged(ServerListStore.Refresh(root, anchor, Serving(() => throw new HttpRequestException("offline"))), ServerList.BuiltIn.Idents(), "A failed fetch changed the list");
            Unchanged(ServerListStore.Refresh(root, anchor, Serving(() => Body("", HttpStatusCode.NotFound))), ServerList.BuiltIn.Idents(), "A missing list changed the list");
            Unchanged(ServerListStore.Refresh(root, anchor, Serving(() => Body(new string('x', 16385)))), ServerList.BuiltIn.Idents(), "A list too large was read");
            Unchanged(ServerListStore.Refresh(root, anchor, Serving(() => Body(foreign))), ServerList.BuiltIn.Idents(), "A list signed with another key was taken");
            Unchanged(ServerListStore.Refresh(root, anchor, Serving(() => Body("{\"payload\":1}"))), ServerList.BuiltIn.Idents(), "A broken list was taken");
            if (Directory.Exists(root) && Directory.EnumerateFiles(root).Any()) throw new Exception("A refused list was written");
            // The list of the day: offered, saved, the floor raised.
            if (!ServerListStore.Refresh(root, anchor, Serving(() => Body(three))).GetAwaiter().GetResult()) throw new Exception("A good list is not taken");
            var idents = new[] { "nl-amsterdam-1", "nl-amsterdam-2", "de-frankfurt-1" };
            if (!ServerList.Current.Idents().SequenceEqual(idents) || ServerList.Current.Sequence != 3) throw new Exception("The fetched list is not offered");
            if (!File.Exists(Path.Combine(root, "server-list.json")) || !File.Exists(Path.Combine(root, "server-list.floor"))) throw new Exception("The list is not kept");
            Unchanged(ServerListStore.Refresh(root, anchor, Serving(() => Body(three))), idents, "The same list once more is news");
            Unchanged(ServerListStore.Refresh(root, anchor, Serving(() => Body(older))), idents, "An older list was taken");
            Unchanged(ServerListStore.Refresh(root, anchor, Serving(() => Body(other))), idents, "Another list of the same sequence was taken");
            Unchanged(ServerListStore.Refresh(root, anchor, Serving(() => throw new HttpRequestException("offline"))), idents, "A failed fetch changed the kept list");
            // The next start reads what was kept.
            ServerListStore.Forget(); ServerListStore.Load(root, anchor);
            if (!ServerList.Current.Idents().SequenceEqual(idents)) throw new Exception("The kept list is not read at the start");
            // A damaged file: the built-in servers, and the floor keeps an older or a different list out.
            File.WriteAllText(Path.Combine(root, "server-list.json"), "{}"); ServerListStore.Forget(); ServerListStore.Load(root, anchor);
            if (!ReferenceEquals(ServerList.Current, ServerList.BuiltIn)) throw new Exception("A damaged list is offered");
            Unchanged(ServerListStore.Refresh(root, anchor, Serving(() => Body(other))), ServerList.BuiltIn.Idents(), "The floor was lost with the file");
            if (!ServerListStore.Refresh(root, anchor, Serving(() => Body(three))).GetAwaiter().GetResult() || !ServerList.Current.Idents().SequenceEqual(idents)) throw new Exception("The list of the floor is refused");
            // A list with a higher sequence replaces it, even with fewer servers.
            if (!ServerListStore.Refresh(root, anchor, Serving(() => Body(one))).GetAwaiter().GetResult() || !ServerList.Current.Idents().SequenceEqual(new[] { "de-frankfurt-1" })) throw new Exception("A newer list is not taken");
            Unchanged(ServerListStore.Refresh(root, anchor, Serving(() => Body(three))), new[] { "de-frankfurt-1" }, "The list before the newer one came back");
            Console.WriteLine($"Server list kept: fetched, saved, read again; {checks} refusals left the list of before.");
        }
        finally { ServerListStore.Forget(); if (Directory.Exists(root)) Directory.Delete(root, true); }
    }
}
