package android.net;
public class LinkProperties {
    public String resolver="192.0.2.53";
    public java.util.List<java.net.InetAddress> getDnsServers(){try{return resolver==null?java.util.List.of():java.util.List.of(java.net.InetAddress.getByName(resolver));}catch(Exception failure){throw new AssertionError(failure);}}
}
