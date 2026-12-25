package com.familyconnect.app;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.util.Locale;

/** Small files of the messenger: how much is read and how a size is said. Nothing of Android here. */
final class ChatFiles {
    /** The most bytes of a file that the messenger core takes. */
    static final int LIMIT = 120000;

    private ChatFiles() {}

    /** At most one byte over the limit: a larger file is recognised without being read whole. */
    static byte[] read(InputStream input) throws IOException {
        ByteArrayOutputStream output = new ByteArrayOutputStream();
        byte[] buffer = new byte[8192];
        while (output.size() <= LIMIT) {
            int count = input.read(buffer, 0, Math.min(buffer.length, LIMIT + 1 - output.size()));
            if (count < 0) break;
            output.write(buffer, 0, count);
        }
        return output.toByteArray();
    }

    /** Bytes below one kilobyte, then kilobytes with one decimal place, in the words of the given formats. */
    static String size(long bytes, String bytesFormat, String kilobytesFormat, Locale locale) {
        if (bytes < 1024) return String.format(locale, bytesFormat, bytes);
        return String.format(locale, kilobytesFormat, String.format(locale, "%.1f", bytes / 1024.0));
    }
}
