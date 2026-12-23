# Android bridge host acceptance

With Go1.26.1 on PATH, run `python3 pilot/android-tcp/host-check/build.py --core /path/to/pinned/xray-source --output /new/private/build-directory`.
It verifies the clean source revision, copies the real bridge and host stubs, then
runs `go test` and `go build`.
Then run `python3 -m scripts.check_xhttp --xray /path/to/pinned/xray --client-binary /path/to/driver`.

The driver uses the actual Android bridge's protected dialer and session cleanup,
with a host stub for `VpnService.protect`; its only permitted destination is the
lab origin on loopback. No Android device, VPN permission, JNI or real TUN is exercised:
`start_test.go` gives the bridge one end of a socket pair instead of the phone's interface.
The stub is never copied into `pilot/android-awg/build.py` or shipped in an APK.

The builder copies the exact clean pinned checkout and applies the same two bounded patches
as Android, one for diagnostics and one for the TUN inbound. It runs
`go test -race -count=1 -timeout=90s ./...`; `--tests-only` omits the
host executable. Tests cover real loopback refusal/reset/timeout and untrusted TLS rejection,
first-cause retention, session cancellation and exact-handle lookup. Questions that the phone
asked before the bridge started have to reach the server, and a UDP flow that ends while its
application still sends must not crash the process. No production endpoint,
Android protection/TUN or physical-network acceptance is implied. The Android native builder
runs this gate automatically and packages the MPL patches with their verified hashes.
