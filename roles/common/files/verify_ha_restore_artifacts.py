#!/usr/bin/env python3
"""Verify Home Assistant restore artifacts without modifying production data."""

from __future__ import annotations

import csv
import json
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import sys
import tempfile


HA_DB = Path("/home/pi/homeassistant/home-assistant_v2.db")
SNAPSHOT_DIR = Path("/home/pi/homeassistant/backups/energy_snapshots")
MANIFEST = SNAPSHOT_DIR / "restore_verification_latest.json"
REQUIRED_EXPORTS = [
    "energy_statistics_hourly_backfill.csv",
    "energy_daily_backfill.csv",
    "energy_weekly_backfill.csv",
    "energy_monthly_backfill.csv",
    "energy_yearly_backfill.csv",
]


def count_csv(path: Path) -> int:
    with path.open(newline="") as fh:
        return sum(1 for _ in csv.DictReader(fh))


def verify_db_copy() -> dict[str, object]:
    if not HA_DB.exists():
        raise FileNotFoundError(HA_DB)

    with tempfile.TemporaryDirectory(prefix="ha-restore-check-") as tmp:
        copy_path = Path(tmp) / "home-assistant_v2.db"
        source = sqlite3.connect(f"file:{HA_DB}?mode=ro", uri=True)
        try:
            target = sqlite3.connect(copy_path)
            try:
                source.backup(target)
            finally:
                target.close()
        finally:
            source.close()

        conn = sqlite3.connect(copy_path)
        try:
            integrity = conn.execute("PRAGMA integrity_check").fetchone()[0]
            statistics_rows = conn.execute("SELECT COUNT(*) FROM statistics").fetchone()[0]
            states_rows = conn.execute("SELECT COUNT(*) FROM states").fetchone()[0]
        finally:
            conn.close()

        if integrity != "ok":
            raise RuntimeError(f"database integrity check failed: {integrity}")

        return {
            "database_size_bytes": HA_DB.stat().st_size,
            "statistics_rows": statistics_rows,
            "states_rows": states_rows,
        }


def verify_exports() -> dict[str, int]:
    rows: dict[str, int] = {}
    for name in REQUIRED_EXPORTS:
        path = SNAPSHOT_DIR / name
        if not path.exists():
            raise FileNotFoundError(path)
        row_count = count_csv(path)
        if row_count == 0:
            raise RuntimeError(f"{path} is empty")
        rows[name] = row_count
    return rows


def main() -> int:
    try:
        db = verify_db_copy()
        exports = verify_exports()
    except Exception as exc:
        print(f"FAIL: restore artifact verification failed: {exc}", file=sys.stderr)
        return 1

    result = {
        "verified_at": datetime.now(timezone.utc).isoformat(),
        "database": db,
        "exports": exports,
    }
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")

    print(f"OK: database copy integrity passed; statistics rows={db['statistics_rows']}")
    for name, rows in exports.items():
        print(f"OK: {name}: {rows} rows")
    print(f"OK: wrote restore verification manifest: {MANIFEST}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
