using System.Runtime.InteropServices;
namespace FamilyConnect;

/// <summary>
/// The approximate place of this computer, only for the maps of the window. Windows is asked after a press and decides itself whether to answer.
/// The place lives in the memory of the window; it is never saved, sent or logged.
/// </summary>
internal static class Place
{
    internal enum Answer{Found,Denied,Unknown}
    static readonly Guid Locator=new("a9c3bf62-4524-4989-8aa9-de019d2e551f"),Pending=new("00000036-0000-0000-c000-000000000046");
    const int Refused=unchecked((int)0x80070005);const long Second=10_000_000;

    [DllImport("combase.dll")]static extern int RoInitialize(int kind);
    [DllImport("combase.dll",CharSet=CharSet.Unicode)]static extern int WindowsCreateString(string text,int length,out IntPtr name);
    [DllImport("combase.dll")]static extern int WindowsDeleteString(IntPtr name);
    [DllImport("combase.dll")]static extern int RoActivateInstance(IntPtr name,out IntPtr made);
    delegate int Give(IntPtr self,out IntPtr value);
    delegate int GiveNumber(IntPtr self,out int value);
    delegate int GiveDegrees(IntPtr self,out double value);
    delegate int Ask(IntPtr self,long oldest,long longest,out IntPtr answer);
    // The place service of Windows has no library in .NET without a large package, so its methods are called by their number. The first six of every
    // interface are common to all of them.
    static T Method<T>(IntPtr self,int number)where T:Delegate=>Marshal.GetDelegateForFunctionPointer<T>(Marshal.ReadIntPtr(Marshal.ReadIntPtr(self),(6+number)*IntPtr.Size));

    /// <summary>Asks Windows once. A refusal and every failure are answers too, never exceptions.</summary>
    internal static Task<(Answer answer,double lon,double lat)> Find()=>Task.Run(()=>{
        try{return Now();}
        catch(COMException e){return (e.HResult==Refused?Answer.Denied:Answer.Unknown,0,0);}
        catch(UnauthorizedAccessException){return (Answer.Denied,0,0);}
        catch(Exception){return (Answer.Unknown,0d,0d);}
    });
    static (Answer,double,double) Now(){
        RoInitialize(1);const string type="Windows.Devices.Geolocation.Geolocator";
        Check(WindowsCreateString(type,type.Length,out var name));IntPtr made;
        try{Check(RoActivateInstance(name,out made));}finally{WindowsDeleteString(name);}
        var held=new List<IntPtr>{made};
        try{
            IntPtr As(IntPtr self,Guid id){Check(Marshal.QueryInterface(self,in id,out var other));held.Add(other);return other;}
            // IGeolocator.GetGeopositionAsync(oldest, longest): a place up to an hour old is good enough for a map of the world.
            Check(Method<Ask>(As(made,Locator),8)(held[^1],3600*Second,20*Second,out var asked));held.Add(asked);
            var state=As(asked,Pending);
            for(var until=Environment.TickCount64+25_000;;Thread.Sleep(100)){
                Check(Method<GiveNumber>(state,1)(state,out int now));
                if(now==1)break;
                if(now==3){Check(Method<GiveNumber>(state,2)(state,out int error));Check(error<0?error:unchecked((int)0x80004005));}
                if(now==2||Environment.TickCount64>until)return (Answer.Unknown,0,0);
            }
            // IAsyncOperation.GetResults, IGeoposition.Coordinate, IGeocoordinate.Latitude and Longitude.
            Check(Method<Give>(asked,2)(asked,out var position));held.Add(position);Check(Method<Give>(position,0)(position,out var spot));held.Add(spot);
            Check(Method<GiveDegrees>(spot,0)(spot,out double lat));Check(Method<GiveDegrees>(spot,1)(spot,out double lon));
            if(!double.IsFinite(lat)||!double.IsFinite(lon)||Math.Abs(lat)>90||Math.Abs(lon)>180)return (Answer.Unknown,0,0);
            // About ten kilometres: enough for a dot on the map.
            return (Answer.Found,Math.Round(lon,1),Math.Round(lat,1));
        }finally{foreach(var one in held)if(one!=IntPtr.Zero)Marshal.Release(one);}
    }
    static void Check(int result){if(result<0)Marshal.ThrowExceptionForHR(result);}
}
