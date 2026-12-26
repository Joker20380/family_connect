using FamilyConnect;

// The QR code of an invitation link. The expected squares were drawn by libqrencode 4.1.1 for the
// same link (qrencode -v 6 -l M -8 -m 0), one row of 41 squares per number. The token is made up.
internal static class QrTests
{
    static readonly string Link = "https://185.251.89.19:8443/invite/#" + string.Concat(Enumerable.Repeat("0123456789abcdef", 4));
    const string Rows = "1fc38ff477f 1048b952141 1757ac8505d 1757c29fd5d 1759f72025d 10582146541 1fd5555557f 00143597200 17c8cd3bd7c 12b632f4257 " +
        "05c02886580 16a754d473a 0368cf7afac 0f9530a5275 0d53f5c3cba 092df0c254b 1d4ed9088a6 009ef675773 1ec5a44b91c 07218033491 " +
        "1672f6cfe2d 0e2fd3b0adb 04c75093518 161465d4759 1258ad2bea6 1630b2f025b 1ad8741e5b0 0918b6913f9 13694e79f8e 109631a427d " +
        "167d1e52dc6 109cd7862f8 1649cb089fe 001c5ef571b 1fc3a99ab52 10527ff7111 1751708fdfe 175407780ab 175c918e1f4 1041cee0112 1fd82d0ac3c";

    static string Draw(string text)
    {
        var dark = QrCode.Draw(text);
        return string.Join(" ", Enumerable.Range(0, QrCode.Size).Select(row =>
            Enumerable.Range(0, QrCode.Size).Aggregate(0L, (bits, column) => bits << 1 | (dark[row, column] ? 1L : 0L)).ToString("x11")));
    }

    internal static void Run()
    {
        if (Link.Length != 99 || Draw(Link) != Rows) throw new Exception("The QR code of an invitation differs from libqrencode");
        if (Draw(Link[..^1] + "0") == Rows) throw new Exception("The QR code does not follow the link");
        Draw(new string('x', QrCode.Most));
        foreach (var text in new[] { "", new string('x', QrCode.Most + 1), new string('я', QrCode.Most / 2 + 1) })
        {
            try { QrCode.Draw(text); }
            catch (ArgumentException) { continue; }
            throw new Exception("A text that does not fit was drawn as a QR code");
        }
        Console.WriteLine("QR code of an invitation: equal to libqrencode, longer texts refused");
    }
}
