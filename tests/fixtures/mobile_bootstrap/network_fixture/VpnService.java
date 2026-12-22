package android.net;
public class VpnService {
    public boolean allowed=true;
    public int protectedCount;
    public boolean protect(int descriptor){protectedCount++;return allowed;}
}
