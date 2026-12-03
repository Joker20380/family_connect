package com.familyconnect.app;

final class ControlEndpoint {
    static final String ORIGIN = "https://185.10.158.212:8443";

    static String url(String path) {
        if (path == null || !path.matches("/(?:friends/[a-z0-9/-]+|status/server-load\\.json)")
                || path.contains("//") || path.endsWith("/")) {
            throw new IllegalArgumentException("Invalid control path");
        }
        return ORIGIN + path;
    }
}
