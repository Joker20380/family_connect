package android.net;
public class NetworkCapabilities {
    public static final int NET_CAPABILITY_NOT_VPN=15,NET_CAPABILITY_INTERNET=12,NET_CAPABILITY_VALIDATED=16,TRANSPORT_VPN=4,TRANSPORT_WIFI=1,TRANSPORT_CELLULAR=0,TRANSPORT_ETHERNET=3;
    public boolean hasCapability(int value){return true;}
    public boolean hasTransport(int value){return false;}
}
