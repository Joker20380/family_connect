using System.Globalization;
using System.Text;
using System.Text.Json;
using static FamilyConnect.ControlProtocol;

namespace FamilyConnect;

/// <summary>One server of the public list: its identifier, its names and its place on the map. No address, key or credential.</summary>
internal sealed record ServerEntry(string Ident, string Country, string NameRu, string NameEn, double Latitude, double Longitude)
{
    internal string Name(bool russian) => russian ? NameRu : NameEn;
}

/// <summary>
/// The servers that the application offers, from the public list signed with the key of the server templates. An
/// application that has never fetched one offers the servers it was built with. An older list, or another list with the
/// same sequence, is refused.
/// </summary>
internal sealed class ServerList
{
    internal const int MaxServers = 16;
    internal const long MaxSequence = 9007199254740991;
    /// <summary>Two letters of the country, a place, a number: nl-amsterdam-1, de-frankfurt-12.</summary>
    internal static bool Ident(string? value) => value is not null && Matches(value, "[a-z]{2}-[a-z]{2,20}-[1-9][0-9]?");
    /// <summary>What every application offers before it has seen a list.</summary>
    internal static readonly ServerList BuiltIn = new(0, "", new[] {
        new ServerEntry("nl-amsterdam-1", "nl", "Амстердам 1", "Amsterdam 1", 52.37, 4.9),
        new ServerEntry("nl-amsterdam-2", "nl", "Амстердам 2", "Amsterdam 2", 52.37, 4.9) });

    static volatile ServerList current = BuiltIn;
    /// <summary>The list that the application offers now: the last one verified and kept, or the built-in servers.</summary>
    internal static ServerList Current => current;
    /// <summary>The one place where the offered list changes. Null brings the built-in servers back.</summary>
    internal static void Offer(ServerList? listed) => current = listed ?? BuiltIn;

    internal long Sequence { get; }
    internal string Digest { get; }
    internal IReadOnlyList<ServerEntry> Servers { get; }
    private ServerList(long sequence, string digest, IReadOnlyList<ServerEntry> servers) { Sequence = sequence; Digest = digest; Servers = servers; }

    internal ServerEntry? Find(string? target) => Servers.FirstOrDefault(server => server.Ident == target);
    internal string[] Idents() => Servers.Select(server => server.Ident).ToArray();

    // The countries where a server may stand, in the two languages of the window. A code that is not here is shown as it is, in capitals.
    static readonly Dictionary<string, (string Ru, string En)> Countries = new(StringComparer.Ordinal)
    {
        ["nl"] = ("Нидерланды", "Netherlands"), ["de"] = ("Германия", "Germany"), ["fr"] = ("Франция", "France"), ["gb"] = ("Великобритания", "United Kingdom"),
        ["fi"] = ("Финляндия", "Finland"), ["se"] = ("Швеция", "Sweden"), ["no"] = ("Норвегия", "Norway"), ["dk"] = ("Дания", "Denmark"), ["pl"] = ("Польша", "Poland"),
        ["cz"] = ("Чехия", "Czechia"), ["at"] = ("Австрия", "Austria"), ["ch"] = ("Швейцария", "Switzerland"), ["be"] = ("Бельгия", "Belgium"), ["lu"] = ("Люксембург", "Luxembourg"),
        ["ie"] = ("Ирландия", "Ireland"), ["es"] = ("Испания", "Spain"), ["pt"] = ("Португалия", "Portugal"), ["it"] = ("Италия", "Italy"), ["gr"] = ("Греция", "Greece"),
        ["ro"] = ("Румыния", "Romania"), ["bg"] = ("Болгария", "Bulgaria"), ["hu"] = ("Венгрия", "Hungary"), ["sk"] = ("Словакия", "Slovakia"), ["si"] = ("Словения", "Slovenia"),
        ["hr"] = ("Хорватия", "Croatia"), ["rs"] = ("Сербия", "Serbia"), ["ee"] = ("Эстония", "Estonia"), ["lv"] = ("Латвия", "Latvia"), ["lt"] = ("Литва", "Lithuania"),
        ["md"] = ("Молдова", "Moldova"), ["ua"] = ("Украина", "Ukraine"), ["ge"] = ("Грузия", "Georgia"), ["am"] = ("Армения", "Armenia"), ["az"] = ("Азербайджан", "Azerbaijan"),
        ["kz"] = ("Казахстан", "Kazakhstan"), ["uz"] = ("Узбекистан", "Uzbekistan"), ["kg"] = ("Киргизия", "Kyrgyzstan"), ["tr"] = ("Турция", "Türkiye"), ["il"] = ("Израиль", "Israel"),
        ["ae"] = ("ОАЭ", "United Arab Emirates"), ["us"] = ("США", "United States"), ["ca"] = ("Канада", "Canada"), ["br"] = ("Бразилия", "Brazil"), ["jp"] = ("Япония", "Japan"),
        ["kr"] = ("Южная Корея", "South Korea"), ["sg"] = ("Сингапур", "Singapore"), ["hk"] = ("Гонконг", "Hong Kong"), ["in"] = ("Индия", "India"), ["au"] = ("Австралия", "Australia"),
        ["ru"] = ("Россия", "Russia"), ["by"] = ("Беларусь", "Belarus"),
    };
    /// <summary>The country of a server by the two letters of its identifier.</summary>
    internal static string Country(string code, bool russian) =>
        Countries.TryGetValue(code, out var names) && names.Ru.Length > 0 ? (russian ? names.Ru : names.En) : code.ToUpperInvariant();

    static string Name(JsonElement value)
    {
        string name = Text(value);
        Require(name.Length > 0 && name.EnumerateRunes().Count() <= 40 && name == name.Trim() && !name.Contains("  ") && name.IsNormalized(NormalizationForm.FormC));
        // Letters, digits, a space, a hyphen and a full stop: nothing that could draw a control, a link or another direction of writing.
        foreach (var rune in name.EnumerateRunes())
        {
            var category = Rune.GetUnicodeCategory(rune);
            Require(rune.Value is ' ' or '-' or '.' || category is UnicodeCategory.UppercaseLetter or UnicodeCategory.LowercaseLetter
                or UnicodeCategory.TitlecaseLetter or UnicodeCategory.OtherLetter or UnicodeCategory.DecimalDigitNumber);
        }
        return name;
    }
    static double Number(JsonElement value, double limit)
    {
        // Plain decimal notation with at most six places, so that every program reads the same number.
        Require(value.ValueKind == JsonValueKind.Number && Matches(value.GetRawText(), "-?(0|[1-9][0-9]{0,2})(\\.[0-9]{1,6})?"));
        double number = double.Parse(value.GetRawText(), CultureInfo.InvariantCulture); Require(number >= -limit && number <= limit); return number;
    }

    /// <summary>A list as it was fetched. Throws on anything but a list that this application may show.</summary>
    internal static ServerList Verify(byte[] raw, byte[] anchor, long floor = 0, string? previousHash = null)
    {
        try
        {
            Require(raw.Length > 0 && raw.Length <= 16384 && anchor.Length == 32 && floor >= 0 && floor <= MaxSequence);
            var envelope = Parse(raw); Fields(envelope, "payload signature");
            var payload = Base64(Text(envelope.GetProperty("payload")), true); Require(payload.Length > 0 && payload.Length <= 8192);
            Require(Signature(anchor, Base64(Text(envelope.GetProperty("signature")), true), "family-connect/server-list/v1", payload));
            var value = Parse(payload); Fields(value, "schema sequence servers");
            Require(Integer(value.GetProperty("schema"), 1) == 1);
            long sequence = Integer(value.GetProperty("sequence"), 1); Require(sequence >= floor && sequence <= MaxSequence);
            string digest = Hash(payload);
            if (previousHash is not null) Require(Matches(previousHash, "[0-9a-f]{64}") && (sequence != floor || digest == previousHash));
            var listed = value.GetProperty("servers"); Require(listed.ValueKind == JsonValueKind.Array && listed.GetArrayLength() is >= 1 and <= MaxServers);
            var servers = new List<ServerEntry>(); var seen = new HashSet<string>(StringComparer.Ordinal);
            foreach (var item in listed.EnumerateArray())
            {
                Fields(item, "id country name place"); string target = Text(item.GetProperty("id"));
                Require(Ident(target) && seen.Add(target) && Text(item.GetProperty("country")) == target[..2]);
                var names = item.GetProperty("name"); Fields(names, "ru en");
                var place = item.GetProperty("place"); Require(place.ValueKind == JsonValueKind.Array && place.GetArrayLength() == 2);
                servers.Add(new(target, target[..2], Name(names.GetProperty("ru")), Name(names.GetProperty("en")), Number(place[0], 90), Number(place[1], 180)));
            }
            return new(sequence, digest, servers);
        }
        catch (Exception e) when (e is not OutOfMemoryException) { throw new FormatException("Invalid server list"); }
    }
}
