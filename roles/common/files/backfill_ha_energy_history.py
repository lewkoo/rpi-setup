#!/usr/bin/env python3
"""Backfill Home Assistant energy history from recorder statistics.

The source of truth is Home Assistant long-term statistics. This script exports
the existing hourly cumulative statistics and derived week/day/month/year deltas to
CSV, and optionally writes the same points to InfluxDB.
"""

from __future__ import annotations

import argparse
import csv
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sqlite3
import sys
import urllib.parse
import urllib.request
from zoneinfo import ZoneInfo


DEFAULT_DB = Path("/home/pi/homeassistant/home-assistant_v2.db")
DEFAULT_OUTPUT_DIR = Path("/home/pi/homeassistant/backups/energy_snapshots")
DEFAULT_ENV = Path("/home/pi/rpi-setup/roles/common/files/.env")
LOCAL_TZ = ZoneInfo("Europe/Kyiv")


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


def utc_from_ts(ts: float) -> datetime:
    return datetime.fromtimestamp(ts, timezone.utc)


def local_period_start(period: str, ts: float) -> datetime:
    local = utc_from_ts(ts).astimezone(LOCAL_TZ)
    if period == "day":
        return local.replace(hour=0, minute=0, second=0, microsecond=0)
    if period == "week":
        week_start = local - timedelta(days=local.weekday())
        return week_start.replace(hour=0, minute=0, second=0, microsecond=0)
    if period == "month":
        return local.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    if period == "year":
        return local.replace(month=1, day=1, hour=0, minute=0, second=0, microsecond=0)
    raise ValueError(f"unsupported period: {period}")


def period_label(period: str, start: datetime) -> str:
    if period == "day":
        return start.strftime("%Y-%m-%d")
    if period == "week":
        iso = start.isocalendar()
        return f"{iso.year}-W{iso.week:02d}"
    if period == "month":
        return start.strftime("%Y-%m")
    if period == "year":
        return start.strftime("%Y")
    raise ValueError(f"unsupported period: {period}")


def connect_readonly(db_path: Path) -> sqlite3.Connection:
    uri = f"file:{db_path}?mode=ro"
    return sqlite3.connect(uri, uri=True)


def fetch_hourly_rows(conn: sqlite3.Connection) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    for metric in METRICS:
        metadata = conn.execute(
            "SELECT id FROM statistics_meta WHERE statistic_id = ?",
            (metric.statistic_id,),
        ).fetchone()
        if not metadata:
            print(f"missing statistics metadata: {metric.statistic_id}", file=sys.stderr)
            continue
        for start_ts, state, total_sum in conn.execute(
            """
            SELECT start_ts, state, sum
            FROM statistics
            WHERE metadata_id = ?
              AND state IS NOT NULL
              AND sum IS NOT NULL
            ORDER BY start_ts
            """,
            (metadata[0],),
        ):
            rows.append(
                {
                    "timestamp_utc": utc_from_ts(start_ts).isoformat(),
                    "timestamp_ns": int(start_ts * 1_000_000_000),
                    "metric": metric.name,
                    "entity_id": metric.statistic_id,
                    "state_kwh": float(state),
                    "sum_kwh": float(total_sum),
                }
            )
    rows.sort(key=lambda row: (str(row["timestamp_utc"]), str(row["metric"])))
    return rows


def derive_deltas(hourly_rows: list[dict[str, object]], period: str) -> list[dict[str, object]]:
    buckets: dict[tuple[str, str], list[dict[str, object]]] = {}
    starts: dict[tuple[str, str], datetime] = {}
    for row in hourly_rows:
        ts = datetime.fromisoformat(str(row["timestamp_utc"])).timestamp()
        start = local_period_start(period, ts)
        key = (str(row["metric"]), period_label(period, start))
        buckets.setdefault(key, []).append(row)
        starts[key] = start

    deltas: list[dict[str, object]] = []
    for (metric, label), rows in sorted(buckets.items(), key=lambda item: item[0]):
        sums = [float(row["sum_kwh"]) for row in rows]
        if len(sums) < 2:
            continue
        value = max(sums) - min(sums)
        if value < 0:
            continue
        start = starts[(metric, label)]
        deltas.append(
            {
                "period": period,
                "period_start": label,
                "timestamp_utc": start.astimezone(timezone.utc).isoformat(),
                "timestamp_ns": int(start.astimezone(timezone.utc).timestamp() * 1_000_000_000),
                "metric": metric,
                "kwh": round(value, 6),
                "samples": len(sums),
            }
        )
    return deltas


def write_csv(path: Path, rows: list[dict[str, object]], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def escape_tag(value: object) -> str:
    return str(value).replace("\\", "\\\\").replace(",", "\\,").replace(" ", "\\ ").replace("=", "\\=")


def escape_measurement(value: str) -> str:
    return value.replace("\\", "\\\\").replace(",", "\\,").replace(" ", "\\ ")


def line_protocol_hourly(rows: list[dict[str, object]]) -> str:
    lines = []
    measurement = escape_measurement("ha_energy_statistics")
    for row in rows:
        tags = f"metric={escape_tag(row['metric'])},entity_id={escape_tag(row['entity_id'])}"
        fields = f"state_kwh={float(row['state_kwh'])},sum_kwh={float(row['sum_kwh'])}"
        lines.append(f"{measurement},{tags} {fields} {row['timestamp_ns']}")
    return "\n".join(lines)


def line_protocol_deltas(rows: list[dict[str, object]]) -> str:
    lines = []
    measurement = escape_measurement("ha_energy_delta")
    for row in rows:
        tags = (
            f"period={escape_tag(row['period'])},"
            f"period_start={escape_tag(row['period_start'])},"
            f"metric={escape_tag(row['metric'])}"
        )
        fields = f"kwh={float(row['kwh'])},samples={int(row['samples'])}i"
        lines.append(f"{measurement},{tags} {fields} {row['timestamp_ns']}")
    return "\n".join(lines)


def write_influx(lines: str, org: str, bucket: str, token: str, host: str) -> None:
    if not lines:
        return
    url = (
        f"{host.rstrip('/')}/api/v2/write?"
        + urllib.parse.urlencode({"org": org, "bucket": bucket, "precision": "ns"})
    )
    data = lines.encode()
    # Keep requests comfortably below InfluxDB/default proxy limits.
    chunk_size = 4000
    all_lines = lines.splitlines()
    for index in range(0, len(all_lines), chunk_size):
        chunk = "\n".join(all_lines[index : index + chunk_size]).encode()
        request = urllib.request.Request(
            url,
            data=chunk,
            method="POST",
            headers={
                "Authorization": f"Token {token}",
                "Content-Type": "text/plain; charset=utf-8",
            },
        )
        with urllib.request.urlopen(request, timeout=60) as response:
            if response.status not in (204, 200):
                raise RuntimeError(f"InfluxDB write failed: HTTP {response.status}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--env", type=Path, default=DEFAULT_ENV)
    parser.add_argument("--skip-influx", action="store_true")
    parser.add_argument("--influx-host", default="http://127.0.0.1:8086")
    args = parser.parse_args()

    conn = connect_readonly(args.db)
    hourly = fetch_hourly_rows(conn)
    daily = derive_deltas(hourly, "day")
    weekly = derive_deltas(hourly, "week")
    monthly = derive_deltas(hourly, "month")
    yearly = derive_deltas(hourly, "year")

    write_csv(
        args.output_dir / "energy_statistics_hourly_backfill.csv",
        hourly,
        ["timestamp_utc", "metric", "entity_id", "state_kwh", "sum_kwh"],
    )
    for name, rows in [
        ("daily", daily),
        ("weekly", weekly),
        ("monthly", monthly),
        ("yearly", yearly),
    ]:
        write_csv(
            args.output_dir / f"energy_{name}_backfill.csv",
            rows,
            ["period", "period_start", "timestamp_utc", "metric", "kwh", "samples"],
        )

    if not args.skip_influx:
        env = parse_env(args.env)
        token = env.get("INFLUXDB_ADMIN_TOKEN", "")
        org = env.get("INFLUXDB_ORG", "")
        bucket = env.get("INFLUXDB_BUCKET", "")
        if not token or not org or not bucket:
            raise RuntimeError("Missing InfluxDB credentials in env file")
        write_influx(line_protocol_hourly(hourly), org, bucket, token, args.influx_host)
        write_influx(
            line_protocol_deltas(daily + weekly + monthly + yearly),
            org,
            bucket,
            token,
            args.influx_host,
        )

    print(
        "backfilled "
        f"{len(hourly)} hourly statistic rows, "
        f"{len(daily)} daily deltas, "
        f"{len(weekly)} weekly deltas, "
        f"{len(monthly)} monthly deltas, "
        f"{len(yearly)} yearly deltas"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
