# Monitoring Layer

This setup adds service monitoring, lightweight host/container metrics, and
local storage health checks.

## Uptime Kuma

URL:

```text
http://solonka-pi:3001
```

Credentials are stored in `roles/common/files/.env`:

- `UPTIME_KUMA_ADMIN_USER`
- `UPTIME_KUMA_ADMIN_PASSWORD`

Configured monitors:

- Home Assistant: `http://solonka-pi:8123`
- Grafana: `http://solonka-pi:3000/api/health`
- InfluxDB: `http://solonka-pi:8086/health`
- Portainer: `http://solonka-pi:9000`
- Beszel: `http://solonka-pi:8090`
- Nginx Proxy Manager: `http://solonka-pi:7818`
- Energy health check: systemd service `ha-energy-health-check.service`
- Storage health check: systemd service `pi-storage-health-check.service`

Kuma is configured with Telegram notifications. Systemd service failures are
also covered directly by `telegram-alert@.service`.

## Beszel

URL:

```text
http://solonka-pi:8090
```

The playbook deploys the Beszel hub automatically. The local agent is deployed
after these values are set in `roles/common/files/.env`:

- `BESZEL_AGENT_KEY`
- `BESZEL_AGENT_TOKEN`

Credentials are stored in the same file:

- `BESZEL_ADMIN_EMAIL`
- `BESZEL_ADMIN_PASSWORD`

The local Pi is registered as `raspberrypi` and the agent connects back to the
hub over WebSocket on port `45876`.

On this Raspberry Pi image, the active firmware DTB can inject
`cgroup_disable=memory` before `/boot/firmware/cmdline.txt` is appended. The
common role removes that embedded DTB bootarg and adds the normal memory cgroup
parameters to `cmdline.txt`. A reboot is required after the DTB patch.

## Loki Logs

Grafana Loki stores recent Docker container logs. Grafana Alloy reads from the
local Docker socket and sends logs to Loki.

Local endpoints:

```text
Loki:  http://solonka-pi:3100
Alloy: http://solonka-pi:12345
```

Grafana datasource:

```text
Docker Logs Loki
```

In Grafana Explore, use labels such as:

```logql
{job="docker"}
{container="homeassistant"}
```

Retention is configured for 7 days to keep disk usage bounded on the Pi.

## Storage Health

The local health check runs daily:

```bash
systemctl status pi-storage-health-check.timer
sudo /usr/local/bin/check_pi_storage_health.py
```

It checks:

- Root filesystem usage.
- Home Assistant energy snapshot freshness.
- Home Assistant database existence and size.
- SMART health when `smartctl` is available.
- Docker disk usage summary.

## Docker Maintenance

Docker maintenance runs weekly:

```bash
systemctl status docker-maintenance.timer
sudo systemctl start docker-maintenance.service
```

It prunes unused images older than 14 days, build cache older than 7 days, and
stopped containers older than 7 days. Running containers and named volumes are
not removed.

## Restore Verification

The restore-artifact verifier runs weekly:

```bash
systemctl status ha-restore-artifact-verify.timer
sudo /usr/local/bin/verify_ha_restore_artifacts.py
```

It creates a temporary copy of the Home Assistant SQLite database, runs
`PRAGMA integrity_check`, validates the energy backfill CSVs, and writes:

```text
/home/pi/homeassistant/backups/energy_snapshots/restore_verification_latest.json
```

This is not a full disaster-recovery exercise, but it catches the common failure
mode where files exist but are not restorable.

## evcc

URL:

```text
http://solonka-pi:7070
```

evcc is deployed without a file-based charger/vehicle config. Use the evcc web
UI to add the site, grid meter, PV meter, charger, vehicle, and charging rules.
This avoids committing vehicle or charger credentials into the Ansible repo.

Recommended first devices:

- Grid meter from Home Assistant or the inverter integration.
- PV production meter from the inverter.
- Charger/wallbox integration if available.
- Vehicle integration only if you need state-of-charge based charging.

## ha-mcp

The third-party Home Assistant MCP server is documented in `HA_MCP.md`. It is
deployed only when `HA_MCP_ENABLED=true` and a Home Assistant long-lived token
is configured. The HTTP server binds to the Pi Tailscale IP on port `8099` and
is not added to Cloudflare Tunnel.

## Recommended Alert Routing

Start with Telegram for systemd failures and Uptime Kuma notifications. Systemd
failure alerts are sent by `telegram-alert@.service` when these services fail:

- `ha-energy-health-check.service`
- `pi-storage-health-check.service`
- `ha-restore-artifact-verify.service`
- `restic-backup-jarvis.service`

Uptime Kuma should still be used for HTTP/container availability checks.

## Access

Cloudflare Tunnel remains enabled. Direct administration should use the
`solonka-pi` MagicDNS name on Tailscale or the Pi LAN address locally. Service
ports are bound without hardcoded Tailscale IPs. Do not add host firewall rules
for VPN-only access while Cloudflare Tunnel is in use; remove any router port
forwards to the Pi.
