# Home Assistant Energy Data

This setup treats Home Assistant long-term statistics as the local source of
truth, then mirrors that data into append-only files and InfluxDB for analysis.

## Source Counters

The authoritative cumulative kWh counters are:

- `sensor.inverter_total_production`
- `sensor.inverter_total_energy_import`
- `sensor.inverter_total_energy_export`
- `sensor.inverter_total_load_consumption`
- `sensor.ev_charging_energy_total`

Use the Home Assistant dashboard for operational viewing. Use the archive files
and InfluxDB when you need stable analysis across arbitrary time ranges.

## Preserved Outputs

Hourly snapshots are exported by `ha-energy-snapshot-export.timer` into:

- `/home/pi/homeassistant/backups/energy_snapshots/latest.json`
- `/home/pi/homeassistant/backups/energy_snapshots/energy_snapshot_*.csv`

Historical long-term statistics are backfilled by:

```bash
sudo /usr/local/bin/backfill_ha_energy_history.py
```

The backfill writes:

- `energy_statistics_hourly_backfill.csv`
- `energy_daily_backfill.csv`
- `energy_weekly_backfill.csv`
- `energy_monthly_backfill.csv`
- `energy_yearly_backfill.csv`

These files are intentionally plain CSV so they remain usable even if Home
Assistant, InfluxDB, or Grafana are unavailable.

## InfluxDB Model

Bucket: `homeassistant_energy`

Measurements:

- `ha_energy_statistics`: hourly cumulative `state_kwh` and reset-safe `sum_kwh`.
- `ha_energy_delta`: derived `kwh` per `day`, `week`, `month`, and `year`.

Use `sum_kwh` and `ha_energy_delta` for analysis. Raw `state_kwh` can reset when
an integration or device resets its counter.

## Grafana

Grafana is deployed by the `grafana` role and listens on:

```text
http://<pi-ip>:3000
```

Credentials are stored in `roles/common/files/.env` as:

- `GRAFANA_ADMIN_USER`
- `GRAFANA_ADMIN_PASSWORD`

The provisioned dashboard is `Home Assistant Energy Archive`. It uses InfluxDB
directly, so Grafana can show arbitrary time ranges independent of Home
Assistant's energy dashboard period selector.

## Health Checks

The daily health check is installed as:

```bash
systemctl status ha-energy-health-check.timer
sudo /usr/local/bin/check_ha_energy_health.py
```

It validates:

- Required Home Assistant statistics metadata exists.
- Latest long-term statistics rows are fresh.
- Reset-safe statistics sums do not decrease over the last 35 days.
- Snapshot and backfill files exist and have data.
- InfluxDB contains the hourly and weekly archive measurements.

If the health check fails, run the backfill again first. If it still fails,
inspect Home Assistant long-term statistics metadata before changing dashboard
cards.
