using System.Net.Http;
using System.Text;
using System.Text.Json;

namespace FamilyConnect;

/// <summary>
/// Keeps the public list of servers on this computer: the last one verified, and its sequence and digest, so that an older list
/// or another list with the same sequence is refused later. The list is public and signed with the key of the server templates;
/// it lies on the server of the load. A computer that has never fetched a list, or whose server publishes none yet, offers the
/// two built-in servers and shows no error. Nothing here throws to the window: any trouble leaves the list of before.
/// </summary>
internal static class ServerListStore
{
    internal const string Address = "https://185.251.89.19:8443/status/servers.json";
    internal const int Limit = 16384;
    static readonly object Gate = new();
    static bool loaded;
    static readonly HttpClient Http = new(new HttpClientHandler { AllowAutoRedirect = false }) { Timeout = TimeSpan.FromSeconds(5), MaxResponseContentBufferSize = Limit };

    /// <summary>Where the list and its floor are kept for the user of this window.</summary>
    internal static string Root => Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "FamilyConnect");
    /// <summary>The key of the server templates, packaged beside the program; null when the package is not whole.</summary>
    internal static byte[]? Anchor()
    {
        try
        {
            string path = Path.Combine(AppContext.BaseDirectory, "update.pub");
            if (new FileInfo(path).Length > 128) return null;
            var anchor = ControlProtocol.Base64(File.ReadAllText(path).Trim(), true); return anchor.Length == 32 ? anchor : null;
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException or FormatException or ArgumentException) { return null; }
    }

    static string ListPath(string root) => Path.Combine(root, "server-list.json");
    static string FloorPath(string root) => Path.Combine(root, "server-list.floor");
    static (long Sequence, string? Digest) Floor(string root)
    {
        try
        {
            using var document = JsonDocument.Parse(File.ReadAllBytes(FloorPath(root)));
            long sequence = ControlProtocol.Integer(document.RootElement.GetProperty("sequence"), 0);
            string digest = ControlProtocol.Text(document.RootElement.GetProperty("digest"));
            return sequence <= ServerList.MaxSequence && ControlProtocol.Matches(digest, "[0-9a-f]{64}") ? (sequence, digest) : (0, null);
        }
        catch (Exception e) when (e is IOException or UnauthorizedAccessException or JsonException or FormatException or KeyNotFoundException or InvalidOperationException) { return (0, null); }
    }
    static void Write(string path, byte[] raw)
    {
        Directory.CreateDirectory(Path.GetDirectoryName(path)!);
        string tmp = path + "." + Guid.NewGuid().ToString("N") + ".tmp";
        try
        {
            using (var stream = new FileStream(tmp, FileMode.CreateNew, FileAccess.Write, FileShare.None)) { stream.Write(raw); stream.Flush(true); }
            File.Move(tmp, path, true);
        }
        finally { File.Delete(tmp); }
    }

    /// <summary>A list as it was saved or fetched: offered when it is signed and not older than the last one; the floor rises with it.</summary>
    static ServerList Take(string root, byte[] anchor, byte[] raw)
    {
        var (sequence, digest) = Floor(root);
        var listed = ServerList.Verify(raw, anchor, sequence, digest);
        if (listed.Sequence > sequence)
            Write(FloorPath(root), JsonSerializer.SerializeToUtf8Bytes(new { sequence = listed.Sequence, digest = listed.Digest }));
        ServerList.Offer(listed); return listed;
    }

    /// <summary>The saved list becomes the one offered. Any trouble leaves the built-in servers. Once per process.</summary>
    internal static void Load(string? root = null, byte[]? anchor = null)
    {
        lock (Gate)
        {
            if (loaded) return; loaded = true;
            try { Take(root ?? Root, anchor ?? Anchor() ?? throw new FormatException("No anchor"), File.ReadAllBytes(ListPath(root ?? Root))); }
            catch (Exception e) when (e is not OutOfMemoryException) { /* No list yet, or not one this program may show: the built-in servers. */ }
        }
    }

    /// <summary>
    /// Asks the server for the list. True when the list the window offers has changed. Nothing fails loudly: an error, an older
    /// list or a list signed with another key leaves the list of before.
    /// </summary>
    internal static async Task<bool> Refresh(string? root = null, byte[]? anchor = null, HttpClient? http = null)
    {
        byte[] raw;
        try
        {
            using var response = await (http ?? Http).GetAsync(Address, HttpCompletionOption.ResponseHeadersRead);
            if (response.StatusCode != System.Net.HttpStatusCode.OK) return false;
            await using var stream = await response.Content.ReadAsStreamAsync();
            using var buffer = new MemoryStream(); var chunk = new byte[4096]; int count;
            while ((count = await stream.ReadAsync(chunk)) > 0) { if (buffer.Length + count > Limit) return false; buffer.Write(chunk, 0, count); }
            raw = buffer.ToArray();
        }
        catch (Exception e) when (e is not OutOfMemoryException) { return false; }
        lock (Gate)
        {
            Load(root, anchor); var before = ServerList.Current;
            try
            {
                string where = root ?? Root; var key = anchor ?? Anchor() ?? throw new FormatException("No anchor");
                // Judged against the floor before anything is written. The same list once more changes nothing.
                var (sequence, digest) = Floor(where);
                var fetched = ServerList.Verify(raw, key, sequence, digest);
                if (fetched.Digest == before.Digest) return false;
                Write(ListPath(where), raw);
                Take(where, key, raw); return true;
            }
            catch (Exception e) when (e is not OutOfMemoryException) { ServerList.Offer(before); return false; }
        }
    }

    /// <summary>For the checks of the program: the next Load reads the files again.</summary>
    internal static void Forget() { lock (Gate) { loaded = false; ServerList.Offer(null); } }
}
