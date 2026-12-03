package com.familyconnect.app;

import org.junit.Test;
import static org.junit.Assert.*;

public class ControlEndpointTest {
    @Test public void issuanceAndLoadUseTheSameFixedOwner() {
        for (String path : new String[]{"/friends/challenge", "/friends/activate",
                "/friends/restricted-readiness", "/friends/restricted-readiness/ack",
                "/friends/device/subscription", "/status/server-load.json"}) {
            assertEquals("https://185.10.158.212:8443" + path, ControlEndpoint.url(path));
        }
    }

    @Test public void noCallerSelectedOriginOrRedirectPath() {
        for (String path : new String[]{null, "", "https://185.251.89.19:8443/friends/challenge",
                "//185.251.89.19/friends/challenge", "/friends/../challenge",
                "/friends//challenge", "/friends/challenge?next=ru", "/friends/challenge#ru",
                "/friends/challenge\r\nHost: elsewhere", "/friends/challenge/", "/admin"}) {
            try {
                ControlEndpoint.url(path);
                fail("Untrusted path accepted");
            } catch (IllegalArgumentException expected) { }
        }
    }
}
