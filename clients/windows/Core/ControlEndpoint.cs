namespace FamilyConnect;

internal static class ControlEndpoint
{
    internal const string Origin = "https://185.10.158.212:8443";
    internal static string Url(string path)
    {
        if (path is null || !System.Text.RegularExpressions.Regex.IsMatch(path,
                @"\A/(?:friends/[a-z0-9/-]+|status/server-load\.json)\z")
                || path.Contains("//") || path.EndsWith('/'))
            throw new ArgumentException("Invalid control path");
        return Origin + path;
    }
}
