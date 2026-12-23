package android.net;

import java.io.IOException;
import java.net.URL;
import java.net.URLConnection;

/** The synthetic VPN network: connections opened here are marked, so a test can fail each route on its own. */
public final class Network {
    public static final ThreadLocal<Boolean> opening = ThreadLocal.withInitial(() -> false);
    public URLConnection openConnection(URL url) throws IOException {
        opening.set(true);
        try { return url.openConnection(); } finally { opening.set(false); }
    }
}
