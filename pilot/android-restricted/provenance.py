"""Reject cached normal JNI artifacts before physical acceptance starts."""
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[2]


def verify_normal(apk, root=ROOT):
    with zipfile.ZipFile(apk) as bundle:
        manifest = json.loads(bundle.read('assets/awg-build.json'))
        for field, filename in (
            ('tcp_source_sha256', 'pilot/android-tcp/tcp-android.go'),
            ('tcp_jni_sha256', 'pilot/android-tcp/tcp-jni.c'),
            ('tcp_diagnostics_patch_sha256', 'pilot/android-tcp/xray-connection-diagnostics.patch'),
            ('tcp_tunnel_patch_sha256', 'pilot/android-tcp/xray-tunnel.patch'),
            ('builder_sha256', 'pilot/android-awg/build.py'),
            ('health_tun_sha256', 'pilot/android-awg/health-tun.go'),
            ('health_android_sha256', 'pilot/android-awg/health-android.go'),
            ('protect_bind_sha256', 'pilot/android-awg/protect-bind.go'),
            ('protect_android_sha256', 'pilot/android-awg/protect-android.go'),
            ('refuse_tun_sha256', 'pilot/android-awg/refuse-tun.go'),
            ('go_boottime_patch_sha256', 'pilot/android-awg/go-boottime.patch'),
        ):
            expected = hashlib.sha256((root / filename).read_bytes()).hexdigest()
            if manifest.get(field) != expected:
                raise RuntimeError('normal native source mismatch: ' + field)
        revision = manifest.get('source_revision', '')
        if len(revision) != 40 or any(char not in '0123456789abcdef' for char in revision):
            raise RuntimeError('normal native source revision missing')
        digest = hashlib.sha256(bundle.read('lib/arm64-v8a/libfc-awg.so')).hexdigest()
        if manifest['abis'].get('arm64-v8a') != digest:
            raise RuntimeError('normal native packaged binary mismatch')
        return {'source_revision': revision, 'native_sha256': digest,
                'apk_sha256': hashlib.sha256(Path(apk).read_bytes()).hexdigest(),
                'tcp_source_sha256': manifest['tcp_source_sha256'],
                'builder_sha256': manifest['builder_sha256']}
