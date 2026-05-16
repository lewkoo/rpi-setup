# Backups

Restic backs up this Pi to Jarvis over Tailscale using SFTP.

Repository:

```text
sftp:jarvis-restic:/srv/backups/solonka-pi/restic
```

Timer:

```bash
systemctl status restic-backup-jarvis.timer
sudo systemctl start restic-backup-jarvis.service
```

The backup includes:

- `/home/pi/rpi-setup`
- `/home/pi/homeassistant`
- `/home/pi/grafana`
- `/home/pi/beszel`
- `/home/pi/evcc`
- Grafana and Uptime Kuma Docker volumes

The backup excludes transient Home Assistant logs and Loki log data.

## Jarvis SSH Access

The Pi uses this dedicated key:

```text
/home/pi/.ssh/id_ed25519_restic_jarvis
```

Jarvis must authorize the public key in root's `authorized_keys`. The backup
cannot initialize until this SSH login works:

```bash
ssh jarvis-restic 'echo ok'
```

Until that succeeds, `RESTIC_BACKUP_ENABLED` remains `false` in
`roles/common/files/.env` and the backup timer is disabled. After authorizing the
key, set it to `true` and rerun:

```bash
ansible-playbook playbook.yml
sudo systemctl start restic-backup-jarvis.service
```

Retention policy:

- Keep 14 daily snapshots.
- Keep 8 weekly snapshots.
- Keep 12 monthly snapshots.

## Restore Smoke Test

After the first successful backup:

```bash
sudo RESTIC_REPOSITORY=sftp:jarvis-restic:/srv/backups/solonka-pi/restic \
  RESTIC_PASSWORD="$(grep '^RESTIC_PASSWORD:' /home/pi/rpi-setup/roles/common/files/.env | cut -d: -f2- | tr -d ' \"')" \
  restic snapshots
```

Latest restore drill result is documented in
[DISASTER_RECOVERY.md](/home/pi/rpi-setup/DISASTER_RECOVERY.md).
