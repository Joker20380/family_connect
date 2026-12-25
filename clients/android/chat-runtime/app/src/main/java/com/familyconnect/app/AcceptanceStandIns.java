package com.familyconnect.app;

/**
 * Acceptance only, never in the application. The store owner and the network class are taken from the
 * application as they are, and they name two classes of its network stack that this isolated app does
 * not carry. No test here opens a channel of the native carrier or traces a readiness fetch, so the
 * stand-ins hold only what those sources name.
 */
final class AcceptanceStandIns {
    private AcceptanceStandIns() {}
}

final class ChatCarrier {
    private ChatCarrier() {}
}

final class ReadinessFetchTrace {
    private ReadinessFetchTrace() {}

    void network(String type, long generation) {}
}
