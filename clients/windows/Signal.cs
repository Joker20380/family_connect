using System.Net.NetworkInformation;
using System.Runtime.InteropServices;
namespace FamilyConnect;

/// <summary>What the computer itself knows about its network: the kind of connection, the signal of Wi-Fi, the traffic and the battery. Nothing is asked over the network.</summary>
internal sealed class Signal
{
    internal const int Past=48;
    /// <summary>What connects the computer; None when nothing does.</summary>
    internal enum Net{Unknown,None,Wifi,Cable,Mobile}
    internal Net Kind{get;private set;}
    /// <summary>The strength of Wi-Fi in dBm; unknown for a cable and when Windows does not tell it.</summary>
    internal int? Strength{get;private set;}
    /// <summary>Received and sent, kilobytes a second, through the VPN while it works; unknown for the first second.</summary>
    internal float? Down{get;private set;}
    internal float Up{get;private set;}
    internal bool Tunnel{get;private set;}
    /// <summary>The charge in percent; unknown for a computer without a battery.</summary>
    internal int? Battery{get;private set;}
    internal readonly Queue<float> History=new();
    string? adapter;long time,received,sent;
    internal bool Offline=>Kind==Net.None;

    // Adapters of this application's own tunnels: AWG, TCP REALITY and HTTP (fctcp), MESH.
    static bool Own(NetworkInterface one)=>one.Name.StartsWith("fcawg",StringComparison.Ordinal)||one.Name.StartsWith("fctcp",StringComparison.Ordinal)||one.Name.StartsWith("fcmesh",StringComparison.Ordinal);
    static bool Leads(NetworkInterface one){
        try{return one.GetIPProperties().GatewayAddresses.Count>0;}catch(NetworkInformationException){return false;}
    }
    internal void Take(){
        try{
            var power=SystemInformation.PowerStatus;
            Battery=(power.BatteryChargeStatus&BatteryChargeStatus.NoSystemBattery)!=0||power.BatteryLifePercent is <0 or >1?null:(int)Math.Round(power.BatteryLifePercent*100);
            var all=NetworkInterface.GetAllNetworkInterfaces().Where(one=>one.OperationalStatus==OperationalStatus.Up&&one.NetworkInterfaceType!=NetworkInterfaceType.Loopback).ToArray();
            var tunnel=all.FirstOrDefault(Own);
            // The faster connection is the one that Windows itself prefers.
            var way=all.Where(one=>!Own(one)&&Leads(one)).OrderByDescending(one=>one.Speed).ThenBy(one=>one.NetworkInterfaceType==NetworkInterfaceType.Wireless80211?1:0).FirstOrDefault();
            Kind=way is null?Net.None:way.NetworkInterfaceType switch{NetworkInterfaceType.Wireless80211=>Net.Wifi,NetworkInterfaceType.Wwanpp or NetworkInterfaceType.Wwanpp2=>Net.Mobile,_=>Net.Cable};
            Strength=Kind==Net.Wifi?Wifi.Strength(way!.Id):null;Tunnel=tunnel is not null;Count(tunnel??way);
        }catch(Exception e) when(e is NetworkInformationException or System.ComponentModel.Win32Exception or PlatformNotSupportedException){Kind=Net.Unknown;Strength=null;Count(null);}
    }
    void Count(NetworkInterface? one){
        if(one is null){adapter=null;time=0;Forget();return;}
        var counters=one.GetIPStatistics();long now=Environment.TickCount64;
        if(adapter==one.Id&&time>0&&now>time&&counters.BytesReceived>=received&&counters.BytesSent>=sent){
            float part=1000f/(now-time)/1024;Down=(counters.BytesReceived-received)*part;Up=(counters.BytesSent-sent)*part;
            History.Enqueue(Down.Value+Up);while(History.Count>Past)History.Dequeue();
        }else Forget();
        adapter=one.Id;time=now;received=counters.BytesReceived;sent=counters.BytesSent;
    }
    void Forget(){Down=null;Up=0;History.Clear();}
    /// <summary>Values for the check of the window, without a network.</summary>
    internal void Pretend(Net kind,int? strength,float down,float up,int? battery){
        Kind=kind;Strength=strength;Down=down;Up=up;Battery=battery;Tunnel=down>0;History.Clear();
        for(int i=0;i<Past;i++)History.Enqueue(down<=0?0:(down+up)*(.25f+.75f*Math.Abs(MathF.Sin(i*.47f)*.62f+.38f*MathF.Sin(i*1.7f))));
    }

    static class Wifi
    {
        [DllImport("wlanapi.dll")]static extern uint WlanOpenHandle(uint version,IntPtr reserved,out uint agreed,out IntPtr handle);
        [DllImport("wlanapi.dll")]static extern uint WlanQueryInterface(IntPtr handle,in Guid adapter,int what,IntPtr reserved,out uint size,out IntPtr data,IntPtr kind);
        [DllImport("wlanapi.dll")]static extern void WlanFreeMemory(IntPtr memory);
        // The strength alone. Names and addresses of networks would need the permission for the place of the computer; they are not asked for.
        const int Rssi=0x10000102;
        static IntPtr handle;static bool missing;
        internal static int? Strength(string adapter){
            if(missing||!Guid.TryParse(adapter,out var id))return null;
            try{
                if(handle==IntPtr.Zero&&WlanOpenHandle(2,IntPtr.Zero,out _,out handle)!=0){handle=IntPtr.Zero;return null;}
                if(WlanQueryInterface(handle,id,Rssi,IntPtr.Zero,out uint size,out var data,IntPtr.Zero)!=0)return null;
                int value=size>=4?Marshal.ReadInt32(data):0;WlanFreeMemory(data);return value is <0 and >-120?value:null;
            }catch(Exception e) when(e is DllNotFoundException or EntryPointNotFoundException){missing=true;return null;}
        }
    }
}
