# Disaster Recovery

This is the rebuild path for a failed SD card or Pi.

## Prerequisites

- Fresh Raspberry Pi OS install.
- Network access.
- Tailscale logged into the same tailnet.
- SSH access to Jarvis as `root` using the Solonka backup key.
- Restic password from the encrypted/offline secret store.

## Restore Procedure

1. Install base packages:

   ```bash
   sudo apt update
   sudo apt install -y git restic ansible python3
   ```

2. Clone the setup repo:

   ```bash
   git clone <repo-url> /home/pi/rpi-setup
   cd /home/pi/rpi-setup
   ```

3. Restore the latest snapshot into a staging directory:

   ```bash
   sudo mkdir -p /tmp/solonka-restore
   sudo RESTIC_REPOSITORY=sftp:jarvis-restic:/srv/backups/solonka-pi/restic \
     RESTIC_PASSWORD='<restic-password>' \
     restic restore latest --target /tmp/solonka-restore
   ```

4. Copy restored application data back into place:

   ```bash
   sudo rsync -a /tmp/solonka-restore/home/pi/homeassistant/ /home/pi/homeassistant/
   sudo rsync -a /tmp/solonka-restore/home/pi/grafana/ /home/pi/grafana/
   sudo rsync -a /tmp/solonka-restore/home/pi/beszel/ /home/pi/beszel/
   sudo rsync -a /tmp/solonka-restore/home/pi/evcc/ /home/pi/evcc/
   ```

5. Run Ansible:

   ```bash
   cd /home/pi/rpi-setup
   ansible-playbook playbook.yml
   ```

6. Verify:

   ```bash
   sudo /usr/local/bin/check_ha_energy_health.py
   sudo /usr/local/bin/check_pi_storage_health.py
   sudo /usr/local/bin/verify_ha_restore_artifacts.py
   sudo RESTIC_REPOSITORY=sftp:jarvis-restic:/srv/backups/solonka-pi/restic \
     RESTIC_PASSWORD='<restic-password>' \
     restic snapshots
   ```

7. If Beszel container memory stats are missing after a firmware update, rerun
   Ansible. The common role patches the active Raspberry Pi DTB to remove the
   firmware-provided `cgroup_disable=memory` bootarg and then requires a reboot.

## Last Restore Drill

The restore drill restored these files from Jarvis into `/tmp/solonka-restore-drill`:

- `/home/pi/rpi-setup/playbook.yml`
- `/home/pi/homeassistant/configuration.yaml`
- `/home/pi/homeassistant/home-assistant_v2.db`
- `/home/pi/homeassistant/backups/energy_snapshots/energy_weekly_backfill.csv`

Verification result:

- Home Assistant database `PRAGMA integrity_check`: `ok`
- Restored `statistics` rows: `897139`
- Restored weekly backfill CSV rows including header: `180`
