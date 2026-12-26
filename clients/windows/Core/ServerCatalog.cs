using System.Net;
using System.Text;
using System.Text.Encodings.Web;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;
using static FamilyConnect.ControlProtocol;

namespace FamilyConnect;

/// <summary>
/// The catalogue of the servers of the signed list (schema 4): the TCP and AWG templates and the network of addresses
/// of every server, signed with the key of the earlier templates. It comes only in the authenticated reply to
/// /friends/server-configuration/&lt;id&gt;. The two built-in servers keep schema 3 and the earlier request; this check is
/// for the servers that the application learned from the list. An older catalogue, or another one with the same
/// sequence, is refused.
/// </summary>
internal static class ServerCatalog
{
    /// <summary>The templates of one server: they hold no credential of a device. Network is the second octet of 10.X.0.0/16.</summary>
    internal sealed record Entry(JsonElement Tcp, string Awg, int Network);

    internal sealed class Catalog
    {
        internal long Sequence { get; }
        internal string Digest { get; }
        internal IReadOnlyDictionary<string, Entry> Servers { get; }
        internal Catalog(long sequence, string digest, IReadOnlyDictionary<string, Entry> servers) { Sequence = sequence; Digest = digest; Servers = servers; }
    }

    static readonly Regex Endpoint = new("(?m)^Endpoint = ([0-9.]+):[0-9]+$", RegexOptions.CultureInvariant);
    static readonly JsonSerializerOptions Plain = new() { Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping };

    static int Octet(string value) { Require(Matches(value, "0|[1-9][0-9]{0,2}")); int number = int.Parse(value); Require(number <= 255); return number; }

    /// <summary>A catalogue envelope as it came. Throws on anything but a catalogue of schema 4 that this application may use.</summary>
    internal static Catalog Verify(byte[] raw, byte[] anchor, long floor = 0, string? previousHash = null)
    {
        try { return Check(raw, anchor, floor, previousHash); }
        catch (Exception e) when (e is not OutOfMemoryException) { throw new FormatException("Invalid server catalogue"); }
    }

    static Catalog Check(byte[] raw, byte[] anchor, long floor, string? previousHash)
    {
        Require(raw.Length > 0 && raw.Length <= 16384 && anchor.Length == 32 && floor >= 0 && floor <= ServerList.MaxSequence);
        var envelope = Parse(raw); Fields(envelope, "payload signature");
        var payload = Base64(Text(envelope.GetProperty("payload")), true); Require(payload.Length > 0 && payload.Length <= 8192);
        Require(Signature(anchor, Base64(Text(envelope.GetProperty("signature")), true), "family-connect/invited-test/v1", payload));
        var value = Parse(payload); Fields(value, "schema sequence access gateways");
        Require(Integer(value.GetProperty("schema"), 1) == 4 && Text(value.GetProperty("access")) == "invite-test");
        long sequence = Integer(value.GetProperty("sequence"), 1); Require(sequence >= floor && sequence <= ServerList.MaxSequence);
        string digest = Hash(payload);
        if (previousHash is not null) Require(Matches(previousHash, "[0-9a-f]{64}") && (sequence != floor || digest == previousHash));
        var gateways = value.GetProperty("gateways"); Require(gateways.ValueKind == JsonValueKind.Array && gateways.GetArrayLength() is >= 1 and <= ServerList.MaxServers);
        var servers = new Dictionary<string, Entry>(StringComparer.Ordinal); var hosts = new HashSet<string>(StringComparer.Ordinal);
        foreach (var gateway in gateways.EnumerateArray())
        {
            Fields(gateway, "country tcp awg gateway_id network");
            string target = Text(gateway.GetProperty("gateway_id")); Require(ServerList.Ident(target) && !servers.ContainsKey(target));
            Require(Text(gateway.GetProperty("country")) == target[..2]);
            var network = Regex.Match(Text(gateway.GetProperty("network")), "\\A10\\.([1-9][0-9]{0,2})\\.0\\.0/16\\z", RegexOptions.CultureInvariant);
            Require(network.Success); int second = Octet(network.Groups[1].Value); Require(second < 255);
            var tcp = gateway.GetProperty("tcp"); FriendsCatalog.Tcp(tcp); string host = Text(tcp.GetProperty("server"));
            string template = Text(gateway.GetProperty("awg")); var (face, peer) = FriendsCatalog.Awg(template);
            Require(face.ContainsKey("HeaderProtectionKey") && face.ContainsKey("ContentPaddingAddition"));
            foreach (var name in new[] { "Jc", "Jmin", "Jmax" }) Require(face.TryGetValue(name, out var count) && FriendsCatalog.Number(count, 1, 65535) >= 1);
            // One server, one address: both ways of a server lead to it, and no two servers share one.
            var endpoint = Endpoint.Match(template); Require(endpoint.Success && endpoint.Groups[1].Value == host && !endpoint.NextMatch().Success && hosts.Add(host));
            servers[target] = new(tcp, template, second);
        }
        return new(sequence, digest, servers);
    }

    /// <summary>The reply to /friends/server-configuration/&lt;target&gt;, turned into the two profiles of this device.</summary>
    internal static FriendsConfiguration VerifyConfiguration(JsonElement reply, byte[] anchor, string device, string target, byte[] wireguardKey,
        long floor = 0, string? previousHash = null)
    {
        try
        {
            Require(ServerList.Ident(target) && wireguardKey.Length == 32);
            // Reparse even injected/locally loaded JsonElements to reject nested duplicate properties.
            reply = Parse(Encoding.UTF8.GetBytes(reply.GetRawText()));
            Fields(reply, "device country address tcp_id catalog gateway_id");
            Require(Text(reply.GetProperty("device")) == device && Text(reply.GetProperty("gateway_id")) == target && Text(reply.GetProperty("country")) == target[..2]);
            var catalog = Check(Encoding.UTF8.GetBytes(reply.GetProperty("catalog").GetRawText()), anchor, floor, previousHash);
            Require(catalog.Servers.TryGetValue(target, out var entry));
            string address = Text(reply.GetProperty("address"));
            var parts = Regex.Match(address, "\\A10\\.([0-9]{1,3})\\.([0-9]{1,3})\\.([0-9]{1,3})/32\\z", RegexOptions.CultureInvariant); Require(parts.Success);
            int second = Octet(parts.Groups[1].Value), third = Octet(parts.Groups[2].Value), fourth = Octet(parts.Groups[3].Value);
            Require(second == entry!.Network && !(third == 0 && fourth <= 1) && !(third == 255 && fourth == 255));
            string credential = Text(reply.GetProperty("tcp_id"));
            Require(Guid.TryParseExact(credential, "D", out var id) && id != Guid.Empty && id.ToString("D") == credential);
            var tcp = JsonNode.Parse(entry.Tcp.GetRawText())!.AsObject(); tcp["id"] = credential;
            string awg = entry.Awg.Replace("LOCAL_DEVICE_KEY", Convert.ToBase64String(wireguardKey)).Replace("ASSIGNED_ADDRESS", address);
            return new(target[..2], catalog.Sequence, catalog.Digest, address, tcp.ToJsonString(Plain), awg, target);
        }
        catch (Exception e) when (e is not OutOfMemoryException) { throw new FormatException("Invalid server configuration"); }
    }
}
