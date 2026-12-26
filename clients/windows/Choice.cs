namespace FamilyConnect;

/// <summary>A list with one chosen entry: the servers or the protocols. The window shows it as a row, as a sheet or as a field with a list over it.</summary>
internal sealed class Choice
{
    int index=-1;
    internal readonly List<object> Items=new();
    /// <summary>Whether another entry can be chosen now.</summary>
    internal bool Enabled=true;
    /// <summary>What stands in place of the choice when it does not apply.</summary>
    internal string? Fixed;
    internal event EventHandler? SelectedIndexChanged;
    internal int SelectedIndex{get=>index;set{if(index==value)return;index=value;SelectedIndexChanged?.Invoke(this,EventArgs.Empty);}}
}
