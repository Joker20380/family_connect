#!/bin/sh
set -eu
umask 077
base="$HOME/.local/share/even-codex/tailscale"
state="$HOME/.local/state/even-codex/tailscale"
socket="$XDG_RUNTIME_DIR/even-codex-tailscale.sock"
case "${1:-status}" in
  download)
    mkdir -p "$base"
    archive="$base/tailscale_1.106.4_amd64.tgz"
    curl --fail --location --proto '=https' --tlsv1.2 --output "$archive" \
      https://pkgs.tailscale.com/stable/tailscale_1.106.4_amd64.tgz
    printf '%s  %s\n' b2ed0c7b6109669d690ceef57e9112a0fc24f45c5cafacdc2ae999a91d1050f1 "$archive" | sha256sum --check
    tar -xzf "$archive" -C "$base" --strip-components=1 \
      tailscale_1.106.4_amd64/tailscale tailscale_1.106.4_amd64/tailscaled
    ;;
  login) exec "$base/tailscale" --socket="$socket" up --accept-dns=false --accept-routes=false ;;
  status) exec "$base/tailscale" --socket="$socket" status ;;
  expose)
    "$base/tailscale" --socket="$socket" serve --bg --tcp 18790 tcp://127.0.0.1:18790
    "$base/tailscale" --socket="$socket" ip -4
    ;;
  install)
    test -x "$base/tailscaled"
    mkdir -p "$state" "$HOME/.config/systemd/user"
    chmod 700 "$state"
    cat > "$HOME/.config/systemd/user/even-codex-tailscale.service" <<EOF
[Unit]
Description=Private Tailscale userspace transport for Even Codex
After=network-online.target
[Service]
ExecStart=$base/tailscaled --tun=userspace-networking --socket=$socket --state=$state/tailscaled.state
UMask=0077
Restart=on-failure
RestartSec=10
StandardOutput=null
StandardError=null
[Install]
WantedBy=default.target
EOF
    systemctl --user daemon-reload
    systemctl --user enable --now even-codex-tailscale.service
    ;;
  *) echo 'Usage: tailscale-setup.sh download|install|login|status|expose' >&2; exit 2 ;;
esac
