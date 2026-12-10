#!/usr/bin/env bash
set -euo pipefail
test "${GITHUB_ACTIONS:-}" = true
test -x /usr/sbin/sshd
test -x "$FC_TEST_SUPPORT_PYTHON"
root=$(mktemp -d /tmp/fc-lssh.XXXXXX)
authorization=$(mktemp -d "$HOME/.fc-legacy-ssh.XXXXXX")
server=
cleanup() {
  if [ -n "$server" ]; then kill "$server" 2>/dev/null || true; wait "$server" 2>/dev/null || true; fi
  rm -f "$authorization/authorized_keys"
  rmdir "$authorization"
}
trap cleanup EXIT
"$FC_TEST_SUPPORT_PYTHON" - "$root" <<'PY'
import json,os,sys
from pathlib import Path
volume=os.statvfs(sys.argv[1])
available=volume.f_bavail*volume.f_frsize
memory=dict(line.split(':',1) for line in Path('/proc/meminfo').read_text().splitlines())
assert available >= 512*1024**2 and int(memory['MemAvailable'].split()[0])*1024 >= 1024**3
Path(os.environ['RUNNER_TEMP'],'legacy-capacity.json').write_text(json.dumps(dict(disk_available=available,disk_budget=512*1024**2,memory_budget=1024**3,kind='native-loopback-ssh-not-vm')))
PY
ssh-keygen -q -t ed25519 -N '' -f "$root/host"
ssh-keygen -q -t ed25519 -N '' -f "$root/client"
cp "$root/client.pub" "$authorization/authorized_keys"
chmod 600 "$authorization/authorized_keys"
awk '{print "[127.0.0.1]:43123 "$1" "$2}' "$root/host.pub" > "$root/known_hosts"
cat > "$root/sshd_config" <<EOF
Port 43123
ListenAddress 127.0.0.1
HostKey $root/host
PidFile $root/sshd.pid
AuthorizedKeysFile $authorization/authorized_keys
UsePAM no
PasswordAuthentication no
KbdInteractiveAuthentication no
PermitRootLogin no
AllowUsers $(id -un)
DisableForwarding yes
PermitTTY no
StrictModes yes
ForceCommand $FC_TEST_SUPPORT_PYTHON -I -B $PWD/tests/fixtures/legacy_ssh_endpoint.py --root $root
EOF
/usr/sbin/sshd -D -e -f "$root/sshd_config" > "$root/server.log" 2>&1 &
server=$!
export FC_TEST_LEGACY_SSH="$root"
"$FC_TEST_SUPPORT_PYTHON" -m pytest -q --tb=short --durations=20 -o faulthandler_timeout=90 tests/test_application_legacy.py tests/test_application_legacy_notifications.py tests/test_legacy_mailbox_endpoint.py tests/test_application_legacy_ssh.py --basetemp="$root/run" --junitxml="$RUNNER_TEMP/legacy-application.xml" 2>&1 | tee "$RUNNER_TEMP/legacy-application.log"
"$FC_TEST_SUPPORT_PYTHON" - "$RUNNER_TEMP/legacy-application.xml" <<'PY'
import sys,xml.etree.ElementTree as ET
cases=list(ET.parse(sys.argv[1]).iter('testcase'))
assert cases and all(not any(case.find(name) is not None for name in ('failure','error','skipped')) for case in cases)
PY
