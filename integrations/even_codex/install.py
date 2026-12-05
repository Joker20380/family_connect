#!/usr/bin/env python3
"""Install the personal adapter without changing global Codex configuration."""

import argparse
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys

from bridge import ACTIVE, CONFIG, HOME, STATE, VERSION, atomic_json


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", required=True, type=Path)
    parser.add_argument("--lan", required=True)
    parser.add_argument("--model", default="gpt-6-astra")
    parser.add_argument("--model-catalog", type=Path)
    args = parser.parse_args()
    import ipaddress
    address = ipaddress.ip_address(args.lan)
    if not address.is_private or address.is_loopback or address.version != 4:
        raise SystemExit("Use the current private LAN IPv4 address")
    project = args.project.resolve(strict=True)
    if not (project / "AGENTS.md").is_file() or not (project / ".git").exists():
        raise SystemExit("Expected the existing Family Connect repository")
    os.umask(0o077)
    destination = HOME / ".local/share/even-codex"
    units = HOME / ".config/systemd/user"
    for directory in (destination, CONFIG.parent, STATE, units, HOME / ".local/bin"):
        directory.mkdir(parents=True, exist_ok=True)
    os.chmod(STATE, 0o700)
    os.chmod(CONFIG.parent, 0o700)
    configuration = {"project": str(project), "codex": str(HOME / ".local/bin/codex"),
                     "model": args.model, "listen": ["127.0.0.1", str(address)],
                     "port": 18790, "state_dir": str(STATE), "version": VERSION}
    if CONFIG.exists():
        previous = json.loads(CONFIG.read_text())
        if previous["project"] != str(project):
            raise SystemExit("Refusing to rebind an existing installation")
        if previous.get("model_catalog_json"):
            configuration["model_catalog_json"] = previous["model_catalog_json"]
    if args.model_catalog:
        catalog = args.model_catalog.expanduser().resolve(strict=True)
        entries = json.loads(catalog.read_text())["models"]
        if not any(model.get("slug") == args.model for model in entries):
            raise SystemExit("Selected model is missing from the scoped catalog")
        configuration["model_catalog_json"] = str(catalog)
    state_file = STATE / "state.json"
    if state_file.exists():
        jobs = json.loads(state_file.read_text())["jobs"]
        if jobs and jobs[-1]["status"] in ACTIVE:
            raise SystemExit("A task is active. Explicitly stop/reconcile it before updating the adapter.")
    subprocess.run(["systemctl", "--user", "stop", "even-codex.service"], check=False,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for filename in ("bridge.py", "README.md", "tailscale-setup.sh"):
        shutil.copyfile(Path(__file__).parent / filename, destination / filename)
    atomic_json(CONFIG, configuration)
    token_file = STATE / "connection-token"
    if not token_file.exists():
        with token_file.open("x") as handle:
            handle.write(secrets.token_urlsafe(32) + "\n")
    os.chmod(token_file, 0o600)
    unit = f"""[Unit]
Description=Even G2 Custom Agent - private Codex adapter
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
WorkingDirectory={destination}
ExecStart={sys.executable} {destination}/bridge.py serve
Environment=PATH={HOME}/.local/bin:/usr/local/bin:/usr/bin:/bin
UMask=0077
Restart=on-failure
RestartSec=10
KillMode=control-group
TimeoutStopSec=30
StandardOutput=null
StandardError=journal

[Install]
WantedBy=default.target
"""
    (units / "even-codex.service").write_text(unit)
    launcher = HOME / ".local/bin/even-agent"
    launcher.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{destination}/bridge.py" "$@"\n')
    launcher.chmod(0o700)
    subprocess.run(["systemctl", "--user", "daemon-reload"], check=True)
    subprocess.run(["systemctl", "--user", "enable", "--now", "even-codex.service"], check=True)
    print(f"Installed {VERSION}; LAN http://{address}:18790/v1/chat/completions")
    print("Token: run even-agent token in a local terminal. No token printed by installer.")


if __name__ == "__main__":
    main()
