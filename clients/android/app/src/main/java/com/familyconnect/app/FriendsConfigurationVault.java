package com.familyconnect.app;

import android.content.Context;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.AtomicFile;
import java.io.*;
import java.security.KeyStore;
import java.security.MessageDigest;
import java.util.Arrays;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;

/** One app process, no backups or implicit recreation. Separate enrollment state; never replaces the control journal. */
final class FriendsConfigurationVault implements ControlJournal.Storage {
    // Not ControlJournal.OWNER: a connection attempt holds that one while it waits for these settings.
    static final Object LOCK = new Object();
    static final String SERVERS_ALIAS = "family-connect-friends-server-configuration-v1", SERVERS_FILE = "friends-server-configuration.enc";
    /** The settings of up to sixteen servers of the list, each with its catalogue: more than the two journals of before hold. */
    static final int SERVERS_LIMIT = 262144;
    private final String alias;
    private final AtomicFile file;
    private final int limit;
    FriendsConfigurationVault(Context context) {
        this(context,false);
    }
    FriendsConfigurationVault(Context context,boolean selection) {
        this(context, selection ? "family-connect-friends-gateway-configuration-v1" : "family-connect-friends-configuration-v1",
            selection ? "friends-gateway-configuration.enc" : "friends-configuration.enc", ControlEnrollmentEnvelope.LIMIT);
    }
    private FriendsConfigurationVault(Context context, String alias, String name, int limit) {
        this.alias = alias; this.limit = limit;
        file = new AtomicFile(new File(context.getNoBackupFilesDir(), name));
    }
    /** The settings of the servers of the signed list, apart from those of the two built-in servers, which an older version reads. */
    static FriendsConfigurationVault servers(Context context) { return new FriendsConfigurationVault(context, SERVERS_ALIAS, SERVERS_FILE, SERVERS_LIMIT); }
    private static KeyStore keys() throws Exception {
        KeyStore keys = KeyStore.getInstance("AndroidKeyStore"); keys.load(null); return keys;
    }
    private SecretKey key() throws Exception {
        KeyStore keys = keys();
        if (!keys.containsAlias(alias)) throw new IOException("Control journal wrapping key unavailable");
        return (SecretKey) keys.getKey(alias, null);
    }
    public byte[] read() throws Exception {
        synchronized (LOCK) {
            SecretKey key = key();
            try (InputStream input = file.openRead(); ByteArrayOutputStream out = new ByteArrayOutputStream()) {
                byte[] buffer = new byte[4096]; int n;
                while ((n = input.read(buffer)) != -1) {
                    if (out.size() + n > limit + ControlEnrollmentEnvelope.OVERHEAD) throw new IOException("Control journal too large");
                    out.write(buffer, 0, n);
                }
                return ControlEnrollmentEnvelope.open(key, out.toByteArray(), limit);
            }
        }
    }
    public void create(byte[] raw) throws Exception {
        synchronized (LOCK) {
            KeyStore keys = keys();
            if (keys.containsAlias(alias) || file.getBaseFile().exists() || new File(file.getBaseFile()+".bak").exists() || new File(file.getBaseFile()+".new").exists())
                throw new IOException("Control journal already exists");
            if (raw.length == 0 || raw.length > limit) throw new IOException("Invalid control journal size");
            KeyGenerator generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore");
            generator.init(new KeyGenParameterSpec.Builder(alias, KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).setKeySize(256).build());
            persist(generator.generateKey(), raw); // Retain alias on failure: explicit recovery required.
        }
    }
    public void write(byte[] raw) throws Exception {
        synchronized (LOCK) {
            // Refuse missing/corrupt storage rather than silently resetting its replay floor.
            byte[] prior = read(); Arrays.fill(prior, (byte) 0); persist(key(), raw);
        }
    }
    private void persist(SecretKey key, byte[] raw) throws Exception {
        byte[] encrypted = ControlEnrollmentEnvelope.seal(key, raw, limit); FileOutputStream output = null;
        try {
            output = file.startWrite(); output.write(encrypted); file.finishWrite(output); output = null;
            byte[] persisted = read();
            try { if (!MessageDigest.isEqual(persisted, raw)) throw new IOException("Control journal persistence failed"); }
            finally { Arrays.fill(persisted, (byte) 0); }
        } catch (Exception failure) {
            if (output != null) file.failWrite(output); throw failure;
        }
    }
}
