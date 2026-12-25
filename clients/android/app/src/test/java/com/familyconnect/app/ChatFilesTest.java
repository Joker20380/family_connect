package com.familyconnect.app;

import java.io.ByteArrayInputStream;
import java.io.InputStream;
import java.util.Locale;
import org.junit.Test;
import static org.junit.Assert.*;

public class ChatFilesTest {
    /** Gives its bytes a few at a time, as a provider of documents may. */
    private static InputStream slow(int total) {
        return new ByteArrayInputStream(new byte[total]) {
            @Override public synchronized int read(byte[] buffer, int offset, int length) { return super.read(buffer, offset, Math.min(length, 1000)); }
        };
    }
    @Test public void readsAFileWholeUpToTheLimitAndOneByteMoreOfALargerOne() throws Exception {
        assertEquals(0, ChatFiles.read(slow(0)).length);
        assertEquals(1, ChatFiles.read(slow(1)).length);
        assertEquals(ChatFiles.LIMIT, ChatFiles.read(slow(ChatFiles.LIMIT)).length);
        assertEquals(ChatFiles.LIMIT + 1, ChatFiles.read(slow(ChatFiles.LIMIT + 1)).length);
        assertEquals(ChatFiles.LIMIT + 1, ChatFiles.read(slow(5000000)).length);
    }
    @Test public void saysASizeInBytesAndThenInKilobytes() {
        assertEquals("0 B", ChatFiles.size(0, "%1$d B", "%1$s KB", Locale.ROOT));
        assertEquals("1023 B", ChatFiles.size(1023, "%1$d B", "%1$s KB", Locale.ROOT));
        assertEquals("1.0 KB", ChatFiles.size(1024, "%1$d B", "%1$s KB", Locale.ROOT));
        assertEquals("117.2 KB", ChatFiles.size(ChatFiles.LIMIT, "%1$d B", "%1$s KB", Locale.ROOT));
        assertEquals("117,2 КБ", ChatFiles.size(ChatFiles.LIMIT, "%1$d Б", "%1$s КБ", new Locale("ru")));
    }
}
