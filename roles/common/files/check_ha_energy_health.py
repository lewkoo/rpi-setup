#!/usr/bin/env python3
"""Validate Home Assistant energy history and archive sinks."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sqlite3
import subprocess
import sys


DB_PATH = Path("/home/pi/homeassistant/home-assistant_v2.db")
SNAPSHOT_DIR = Path("/home/pi/homeassistant/backups/energy_snapshots")
ENV_PATH = Path("/home/pi/rpi-setup/roles/common/files/.env")
MAX_STATISTICS_AGE = timedelta(hours=4)
MAX_SNAPSHOT_AGE = timedelta(hours=26)


@dataclass(frozen=True)
class Metric:
    name: str
    statistic_id: str


METRICS = [
    Metric("production", "sensor.inverter_total_production"),
    Metric("grid_import", "sensor.inverter_total_energy_import"),
    Metric("grid_export", "sensor.inverter_total_energy_export"),
    Metric("load_consumption", "sensor.inverter_total_load_consumption"),
    Metric("ev_charge", "sensor.ev_charging_energy_total"),
]


def parse_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    if not path.exists():
        return values
    for raw_line in path.read_text().splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        key, value = line.split(":", 1)
        values[key.strip()] = value.strip().strip('"')
    return values


def connect_readonly(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True)


def count_csv_rows(path: Path) -> int:
    with path.open(newline="") as fh:
        return sum(1 for _ in csv.DictReader(fh))


def check_statistics(conn: sqlite3.Connection, failures: list[str], notes: list[str]) -> None:
    now = datetime.now(timezone.utc)
    since_ts = (now - timedelta(days=35)).timestamp()
    for metric in METRICS:
        row = conn.execute(
            "SELECT id FROM statistics_meta WHERE statistic_id = ?",
            (metric.statistic_id,),
        ).fetchone()
        if not row:
            failures.append(f"missing statistics metadata for {metric.statistic_id}")
            continue

        metadata_id = row[0]
        latest = conn.execute(
            """
            SELECT start_ts, state, sum
            FROM statistics
            WHERE metadata_id = ?
              AND state IS NOT NULL
              AND sum IS NOT NULL
            ORDER BY start_ts DESC
            LIMIT 1
            """,
            (metadata_id,),
        ).fetchone()
        if not latest:
            failures.append(f"no long-term statistics rows for {metric.statistic_id}")
            continue

        latest_dt = datetime.fromtimestamp(float(latest[0]), timezone.utc)
        age = now - latest_dt
        if age > MAX_STATISTICS_AGE:
            failures.append(
                f"{metric.statistic_id} latest statistics row is stale: {latest_dt.isoformat()}"
            )

        rows = conn.execute(
            """
            SELECT start_ts, sum
            FROM statistics
            WHERE metadata_id = ?
              AND start_ts >= ?
              AND sum IS NOT NULL
            ORDER BY start_ts
            """,
            (metadata_id, since_ts),
        ).fetchall()
        previous_sum: float | None = None
        for start_ts, total_sum in rows:
            current_sum = float(total_sum)
            if previous_sum is not None and current_sum < previous_sum - 0.001:
                failures.append(
                    f"{metric.statistic_id} statistics sum decreased near "
                    f"{datetime.fromtimestamp(float(start_ts), timezone.utc).isoformat()}"
                )
                break
            previous_sum = current_sum
        notes.append(f"{metric.name}: latest {latest_dt.isoformat()}, {len(rows)} rows checked")


def check_snapshot_files(failures: list[str], notes: list[str]) -> None:
    latest = SNAPSHOT_DIR / "latest.json"
    if not latest.exists():
        failures.append(f"missing snapshot marker: {latest}")
        return
    age = datetime.now(timezone.utc) - datetime.fromtimestamp(latest.stat().st_mtime, timezone.utc)
    if age > MAX_SNAPSHOT_AGE:
        failures.append(f"snapshot marker is stale: {latest} age={age}")
    notes.append(f"snapshot marker age: {age}")

    expected = {
        "energy_statistics_hourly_backfill.csv": 100,
        "energy_daily_backfill.csv": 10,
        "energy_weekly_backfill.csv": 2,
        "energy_monthly_backfill.csv": 1,
        "energy_yearly_backfill.csv": 1,
    }
    for name, minimum_rows in expected.items():
        path = SNAPSHOT_DIR / name
        if not path.exists():
            failures.append(f"missing backfill export: {path}")
            continue
        rows = count_csv_rows(path)
        if rows < minimum_rows:
            failures.append(f"{path} has too few rows: {rows} < {minimum_rows}")
        notes.append(f"{name}: {rows} rows")


def run_influx_query(env: dict[str, str], query: str) -> str:
    token = env.get("INFLUXDB_ADMIN_TOKEN", "")
    org = env.get("INFLUXDB_ORG", "")
    if not token or not org:
        raise RuntimeError("missing InfluxDB token/org in env file")
    result = subprocess.run(
        [
            "docker",
            "exec",
            "-e",
            f"INFLUX_TOKEN={token}",
            "influxdb",
            "influx",
            "query",
            query,
            "--org",
            org,
            "--host",
            "http://127.0.0.1:8086",
        ],
        check=False,
        capture_output=True,
        text=True,
        timeout=60,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip())
    return result.stdout


def check_influx(failures: list[str], notes: list[str]) -> None:
    env = parse_env(ENV_PATH)
    bucket = env.get("INFLUXDB_BUCKET", "")
    if not bucket:
        failures.append("missing InfluxDB bucket in env file")
        return

    queries = {
        "backfilled hourly statistics": f'''
from(bucket: "{bucket}")
  |> range(start: 2025-01-01T00:00:00Z)
  |> filter(fn: (r) => r._measurement == "ha_energy_statistics")
  |> count()
  |> limit(n: 1)
''',
        "weekly deltas": f'''
from(bucket: "{bucket}")
  |> range(start: 2025-01-01T00:00:00Z)
  |> filter(fn: (r) => r._measurement == "ha_energy_delta" and r.period == "week")
  |> count()
  |> limit(n: 1)
''',
    }

    for label, query in queries.items():
        try:
            output = run_influx_query(env, query)
        except Exception as exc:
            failures.append(f"InfluxDB query failed for {label}: {exc}")
            continue
        if "_value" not in output or "no results" in output.lower():
            failures.append(f"InfluxDB has no rows for {label}")
            continue
        notes.append(f"InfluxDB {label}: present")


def main() -> int:
    failures: list[str] = []
    notes: list[str] = []

    if not DB_PATH.exists():
        failures.append(f"missing Home Assistant database: {DB_PATH}")
    else:
        with connect_readonly(DB_PATH) as conn:
            check_statistics(conn, failures, notes)

    check_snapshot_files(failures, notes)
    check_influx(failures, notes)

    for note in notes:
        print(f"OK: {note}")
    if failures:
        for failure in failures:
            print(f"FAIL: {failure}", file=sys.stderr)
        return 1
    print("OK: Home Assistant energy archive health checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
