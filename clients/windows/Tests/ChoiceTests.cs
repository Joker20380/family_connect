using FamilyConnect;

// Which transports the main window lists, what it asks the service for and how it explains
// a MESH result. Run on every platform; the window itself is checked on Windows only.
internal static class ChoiceTests
{
    static int checks;
    static void Check(bool condition, string what)
    {
        checks++;
        if (!condition) throw new Exception("Transport choice check failed: " + what);
    }

    static string List(bool http2, bool http3, bool mesh, string state, string? transport) =>
        string.Join(",", TransportChoice.Offered(http2, http3, mesh, state, transport));

    internal static void Run()
    {
        // Nothing is listed that the service has not reported.
        foreach (var state in new[] { "unknown", "inactive", "off", "other-user" })
            Check(List(false, false, false, state, "wg") == "tcp,awg", "bare list in state " + state);
        Check(List(true, false, false, "off", "wg") == "tcp,awg,http2", "HTTP/2 listed with a profile");
        Check(List(false, true, false, "off", "wg") == "tcp,awg,http3", "HTTP/3 listed with a profile");
        Check(List(false, false, true, "inactive", "wg") == "tcp,awg,mesh", "MESH listed with a worker");
        Check(List(true, true, true, "off", null) == "tcp,awg,http2,http3,mesh", "fixed order");
        // A transport named by an idle service is not a session.
        foreach (var name in new[] { "http2", "http3", "mesh" })
            foreach (var state in new[] { "off", "inactive", "unknown", "other-user" })
                Check(List(false, false, false, state, name) == "tcp,awg", name + " not listed while " + state);
        // A session that exists is listed even if its profile or worker has gone meanwhile.
        foreach (var state in new[] { "on", "pending" })
        {
            Check(List(false, false, false, state, "http2") == "tcp,awg,http2", "running HTTP/2 listed, " + state);
            Check(List(false, false, false, state, "http3") == "tcp,awg,http3", "running HTTP/3 listed, " + state);
            Check(List(false, false, false, state, "mesh") == "tcp,awg,mesh", "running MESH listed, " + state);
            Check(List(false, false, false, state, "wg") == "tcp,awg", "unknown session adds nothing, " + state);
        }
        foreach (var key in new[] { "tcp", "awg", "http2", "http3", "mesh" })
            Check(TransportChoice.Known(key) && TransportChoice.Name(key).Length > 0, "name of " + key);
        Check(TransportChoice.Name("tcp") == "TCP REALITY" && TransportChoice.Name("awg") == "AWG 3.1", "existing names kept");
        foreach (var key in new string?[] { null, "", "wg", "auto", "telemost", "HTTP2", "mesh " })
            Check(!TransportChoice.Known(key), "unknown key " + (key ?? "null"));
        try { TransportChoice.Name("telemost"); Check(false, "unknown transport has no name"); }
        catch (ArgumentOutOfRangeException) { checks++; }

        // The list shows the session while there is one, otherwise the user's own choice.
        var all = TransportChoice.Offered(true, true, true, "off", "wg");
        var bare = TransportChoice.Offered(false, false, false, "off", "wg");
        Check(TransportChoice.Shown(all, "http3", "off", "wg") == "http3", "own choice while idle");
        Check(TransportChoice.Shown(all, "http3", "on", "http2") == "http2", "HTTP/3 running on HTTP/2 is shown as HTTP/2");
        Check(TransportChoice.Shown(all, "http3", "pending", "http3") == "http3", "pending session shown");
        Check(TransportChoice.Shown(all, "mesh", "on", "awg") == "awg", "another running transport shown");
        Check(TransportChoice.Shown(all, "tcp", "on", "wg") == "tcp", "unlisted session keeps the choice");
        Check(TransportChoice.Shown(all, "tcp", "on", null) == "tcp", "unnamed session keeps the choice");
        Check(TransportChoice.Shown(bare, "mesh", "off", "wg") == "awg", "default when the choice is not offered");
        Check(TransportChoice.Shown(bare, "http2", "inactive", "wg") == "awg", "default without a profile");
        Check(TransportChoice.Shown(bare, "tcp", "off", "mesh") == "tcp", "idle service does not move the choice");
        Check(TransportChoice.Shown(bare, "nonsense", "off", "wg") == "awg", "default for an unknown saved value");
        Check(TransportChoice.Default == "awg", "default unchanged");

        // Actions. TCP and AWG keep the requests they have always sent.
        foreach (var target in new[] { "nl", "ru", "nl-amsterdam-1", "nl-amsterdam-2" })
        {
            Check(TransportChoice.Connect("tcp", true, target) == "friends-connect-tcp-" + target, "registered TCP to " + target);
            Check(TransportChoice.Connect("awg", true, target) == "friends-connect-awg-" + target, "registered AWG to " + target);
            foreach (bool registered in new[] { false, true })
            {
                Check(TransportChoice.Connect("mesh", registered, target) == "friends-connect-mesh", "MESH names no target");
                Check(TransportChoice.Connect("http2", registered, target) == "connect-http2", "HTTP/2 uses the stored profile");
                Check(TransportChoice.Connect("http3", registered, target) == "connect-http3", "HTTP/3 uses the stored profile");
            }
        }
        Check(TransportChoice.Connect("tcp", false, "nl") == "connect-tcp" && TransportChoice.Connect("awg", false, "ru") == "connect-awg", "stored TCP and AWG profiles");
        Check(TransportChoice.TakesTarget("tcp") && TransportChoice.TakesTarget("awg"), "TCP and AWG take a country");
        Check(!TransportChoice.TakesTarget("http2") && !TransportChoice.TakesTarget("http3") && !TransportChoice.TakesTarget("mesh"), "HTTP and MESH take no country");

        // Connect is offered only for something the service can start.
        Check(!TransportChoice.Available("tcp", false, false, true, true, true, true), "TCP needs a profile or registration");
        Check(TransportChoice.Available("tcp", false, true, false, false, false, false), "TCP with a profile");
        Check(TransportChoice.Available("tcp", true, false, false, false, false, false), "TCP when registered");
        Check(!TransportChoice.Available("awg", false, true, false, true, true, true), "AWG needs a profile or registration");
        Check(TransportChoice.Available("awg", false, false, true, false, false, false), "AWG with a profile");
        Check(TransportChoice.Available("awg", true, false, false, false, false, false), "AWG when registered");
        Check(!TransportChoice.Available("http2", true, true, true, false, true, true), "HTTP/2 needs its own profile");
        Check(TransportChoice.Available("http2", false, false, false, true, false, false), "HTTP/2 with a profile, registered or not");
        Check(!TransportChoice.Available("http3", true, true, true, true, false, true), "HTTP/3 needs its own profile");
        Check(TransportChoice.Available("http3", false, false, false, false, true, false), "HTTP/3 with a profile, registered or not");
        Check(!TransportChoice.Available("mesh", false, true, true, true, true, true), "MESH needs a registered device");
        Check(!TransportChoice.Available("mesh", true, true, true, true, true, false), "MESH needs its worker");
        Check(TransportChoice.Available("mesh", true, false, false, false, false, true), "MESH when registered and installed");

        foreach (var key in new[] { "tcp", "awg", "http2", "http3", "mesh" })
            Check(TransportChoice.Cancellable(false, key), "pending " + key + " can be cancelled");
        Check(TransportChoice.Cancellable(true, null) && TransportChoice.Cancellable(true, "wg"), "automatic selection can be cancelled");
        Check(!TransportChoice.Cancellable(false, "wg") && !TransportChoice.Cancellable(false, null), "unknown pending work is not cancelled blindly");

        // Every reason the session can report has words in both languages and keeps its code.
        foreach (var code in new[] {
            "DEADLINE", "NETWORK_TIMEOUT", "NETWORK_ERROR", "EOF", "IO_CLOSED", "RELIABLE_CLOSED", "REMOTE_RESET",
            "RELIABLE_EXHAUSTED", "WORKER_EXITED", "UNDERLAY_UNAVAILABLE", "UNDERLAY_CHANGED", "HEALTH_UNAVAILABLE",
            "CHALLENGE_TIMEOUT", "CHALLENGE_TEMPORARY_SERVER_FAILURE", "FETCH_TEMPORARY_SERVER_FAILURE", "FETCH_NETWORK_FAILURE",
            "ROUTING_INTERRUPTED" })
        {
            Check(MeshSupervisor.IsTransient(code), code + " is a reason the session retries");
            foreach (bool russian in new[] { true, false })
            {
                string text = TransportChoice.Reason(code, russian);
                Check(text.EndsWith(" (" + code + ").", StringComparison.Ordinal) && text.StartsWith(russian ? " Причина: " : " Reason: ", StringComparison.Ordinal), "words for " + code);
            }
        }
        foreach (var code in new[] { "WORKER_UNAVAILABLE", "PACKET_OR_IPC_FAILED", "NETWORK_SETUP_FAILED", "AUTHORIZATION_REJECTED", "FAMILY_REJECTED", "PERSISTENCE_FAILED" })
            foreach (bool russian in new[] { true, false })
                Check(TransportChoice.Reason(code, russian).Contains(" (" + code + ").", StringComparison.Ordinal), "words for " + code);
        Check(TransportChoice.Reason("MUX_PROTOCOL", true) == " Код причины: MUX_PROTOCOL." && TransportChoice.Reason("MUX_PROTOCOL", false) == " Reason code: MUX_PROTOCOL.", "unknown reason shows its code");
        Check(TransportChoice.Reason(null, true) == "" && TransportChoice.Reason("", false) == "", "no reason, no text");
        Console.WriteLine($"Transport choice: {checks} checks passed.");
    }
}
