# Access Policy

Administrative and service access should stay limited to trusted networks:
Tailscale VPN, Cloudflare Tunnel, and the Pi's local LAN.

## Current Enforcement

Cloudflare Tunnel remains enabled. Do not enforce VPN-only access with host
firewall rules on this Pi; Docker-published ports, WAN egress, and local tunnel
origin traffic are sensitive to broad filtering.

Current policy is operational:

- Keep Cloudflare Tunnel enabled.
- Do not expose router port forwards to the Pi.
- Use the `solonka-pi` Tailscale MagicDNS name for direct administration when
  on Tailscale; local LAN clients may also use the Pi LAN address.
- Keep secrets and admin credentials out of public repositories.

## Verify

```bash
systemctl status cloudflared
```

Access direct administration through `solonka-pi`. Cloudflare-hosted routes
remain enabled and should continue to work through `cloudflared`.

## Router Check

Remove any router port forwards to this Pi. With Cloudflare Tunnel enabled, the
router should not publish Pi service ports directly to the internet.
