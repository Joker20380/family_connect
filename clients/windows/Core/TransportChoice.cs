namespace FamilyConnect;
// What the main window lists, what it asks the service for and how it words a MESH result.
// No window code here, so these rules are tested without a window (Tests/ChoiceTests.cs).
internal static class TransportChoice
{
    internal const string Default = "awg";

    internal static bool Known(string? key) => key is "tcp" or "awg" or "http2" or "http3" or "mesh";

    internal static string Name(string key) => key switch
    {
        "tcp" => "TCP REALITY",
        "awg" => "AWG 3.1",
        "http2" => "HTTP/2 · TLS",
        "http3" => "HTTP/3 · QUIC",
        "mesh" => "MESH",
        _ => throw new ArgumentOutOfRangeException(nameof(key))
    };

    // TCP REALITY and AWG are always listed, in the positions they have always had. HTTP/2 and
    // HTTP/3 are listed when a signed profile is stored for this user, MESH when the service
    // reports its worker installed. A session that exists is listed whatever else is true, so
    // it can be seen and stopped.
    internal static List<string> Offered(bool http2, bool http3, bool mesh, string state, string? transport)
    {
        bool live = state is "on" or "pending";
        var list = new List<string> { "tcp", "awg" };
        if (http2 || (live && transport == "http2")) list.Add("http2");
        if (http3 || (live && transport == "http3")) list.Add("http3");
        if (mesh || (live && transport == "mesh")) list.Add("mesh");
        return list;
    }

    // While a session exists the list shows what it runs on, which for HTTP/3 may be HTTP/2.
    // Otherwise it shows the user's own choice, or the default when that choice is not offered.
    internal static string Shown(IReadOnlyList<string> offered, string preferred, string state, string? transport)
    {
        if (state is "on" or "pending" && transport is not null && offered.Contains(transport)) return transport;
        return offered.Contains(preferred) ? preferred : Default;
    }

    // The country and gateway choice applies to TCP REALITY and AWG. An HTTP profile names its
    // own server and a MESH route is assigned by the signed catalog.
    internal static bool TakesTarget(string selected) => selected is "tcp" or "awg";

    internal static string Connect(string selected, bool registered, string target) => selected switch
    {
        "mesh" => "friends-connect-mesh",
        "http2" => "connect-http2",
        "http3" => "connect-http3",
        "tcp" => registered ? "friends-connect-tcp-" + target : "connect-tcp",
        _ => registered ? "friends-connect-awg-" + target : "connect-awg"
    };

    // Whether Connect is offered for this choice while nothing is running. MESH access is
    // decided by the gateway for a registered device; an unregistered one is asked to register.
    internal static bool Available(string selected, bool registered, bool tcp, bool awg, bool http2, bool http3, bool mesh) => selected switch
    {
        "mesh" => mesh && registered,
        "http2" => http2,
        "http3" => http3,
        "tcp" => registered || tcp,
        _ => registered || awg
    };

    // A connection that is still being established can be cancelled when the service names
    // what it is establishing.
    internal static bool Cancellable(bool automatic, string? transport) => automatic || Known(transport);

    // The native reason behind a MESH error, in words. The code stays visible for support.
    internal static string Reason(string? code, bool russian)
    {
        if (string.IsNullOrEmpty(code)) return "";
        string? text = code switch
        {
            "WORKER_UNAVAILABLE" => russian ? "компонент MESH не запустился или не прошёл проверку" : "the MESH component did not start or failed verification",
            "WORKER_EXITED" or "PACKET_OR_IPC_FAILED" => russian ? "компонент MESH остановился" : "the MESH component stopped",
            "NETWORK_SETUP_FAILED" => russian ? "не удалось настроить сеть Windows" : "Windows network setup failed",
            "UNDERLAY_UNAVAILABLE" => russian ? "нет подключения к сети" : "no network connection",
            "UNDERLAY_CHANGED" => russian ? "сеть компьютера сменилась" : "the computer's network changed",
            "DEADLINE" or "NETWORK_TIMEOUT" or "CHALLENGE_TIMEOUT" => russian ? "шлюз не ответил вовремя" : "the gateway did not answer in time",
            "NETWORK_ERROR" or "FETCH_NETWORK_FAILURE" or "EOF" or "IO_CLOSED" or "REMOTE_RESET" or "RELIABLE_CLOSED" or "RELIABLE_EXHAUSTED"
                => russian ? "связь со шлюзом прервалась" : "the connection to the gateway was lost",
            "ROUTING_INTERRUPTED" => russian ? "подключение прервалось во время настройки маршрутов" : "the connection ended while routes were being set",
            "HEALTH_UNAVAILABLE" => russian ? "туннель не прошёл проверку связи" : "the tunnel failed its connectivity check",
            "CHALLENGE_TEMPORARY_SERVER_FAILURE" or "FETCH_TEMPORARY_SERVER_FAILURE"
                => russian ? "сервер доступа временно недоступен" : "the access server is temporarily unavailable",
            "AUTHORIZATION_REJECTED" or "FAMILY_REJECTED" => russian ? "шлюз отказал этому устройству" : "the gateway refused this device",
            "PERSISTENCE_FAILED" => russian ? "не удалось сохранить данные доступа" : "access data could not be saved",
            _ => null
        };
        return text is null
            ? (russian ? " Код причины: " : " Reason code: ") + code + "."
            : (russian ? " Причина: " : " Reason: ") + text + " (" + code + ").";
    }
}
