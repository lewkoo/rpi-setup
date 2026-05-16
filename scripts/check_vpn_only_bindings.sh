#!/usr/bin/env sh
set -eu

echo "Listening TCP sockets:"
ss -ltnp

echo
echo "Public-routing interfaces:"
ip -brief addr

cat <<'EOF'

Review rule:
- Services should be reached through Tailscale/VPN, not public DNS or port forwards.
- Cloudflare Tunnel is intentionally not modified by this script.
- If your router forwards any of these ports from the internet, remove those forwards.
EOF
