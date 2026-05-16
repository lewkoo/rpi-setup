#!/usr/bin/env python3
"""Check storage and local backup health for the Pi."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
import shutil
import subprocess
import sys


MAX_ROOT_USED_PERCENT = 85
MAX_SNAPSHOT_AGE = timedelta(hours=26)
MIN_HA_DB_SIZE = 10 * 1024 * 1024
SNAPSHOT_DIR = Path("/home/pi/homeassistant/backups/energy_snapshots")
HA_DB = Path("/home/pi/homeassistant/home-assistant_v2.db")


def run(command: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, check=False, capture_output=True, text=True, timeout=30)


def check_disk_usage(path: str, failures: list[str], notes: list[str]) -> None:
    usage = shutil.disk_usage(path)
    used_percent = round((usage.used / usage.total) * 100, 1)
    notes.append(f"{path} disk usage: {used_percent}%")
    if used_percent >= MAX_ROOT_USED_PERCENT:
        failures.append(f"{path} disk usage is high: {used_percent}% >= {MAX_ROOT_USED_PERCENT}%")


def check_snapshot_age(failures: list[str], notes: list[str]) -> None:
    latest = SNAPSHOT_DIR / "latest.json"
    if not latest.exists():
        failures.append(f"missing energy snapshot marker: {latest}")
        return
    age = datetime.now(timezone.utc) - datetime.fromtimestamp(latest.stat().st_mtime, timezone.utc)
    notes.append(f"energy snapshot marker age: {age}")
    if age > MAX_SNAPSHOT_AGE:
        failures.append(f"energy snapshot marker is stale: {age}")


def check_home_assistant_db(failures: list[str], notes: list[str]) -> None:
    if not HA_DB.exists():
        failures.append(f"missing Home Assistant database: {HA_DB}")
        return
    size = HA_DB.stat().st_size
    notes.append(f"Home Assistant database size: {round(size / 1024 / 1024, 1)} MiB")
    if size < MIN_HA_DB_SIZE:
        failures.append(f"Home Assistant database is unexpectedly small: {size} bytes")


def check_smart_health(notes: list[str]) -> None:
    if not shutil.which("smartctl"):
        notes.append("smartctl not installed; SMART health skipped")
        return
    lsblk = run(["lsblk", "-ndo", "NAME,TYPE"])
    if lsblk.returncode != 0:
        notes.append(f"lsblk failed; SMART health skipped: {lsblk.stderr.strip()}")
        return
    disks = [line.split()[0] for line in lsblk.stdout.splitlines() if line.split()[1:] == ["disk"]]
    for disk in disks:
        device = f"/dev/{disk}"
        result = run(["smartctl", "-H", device])
        if result.returncode == 0:
            notes.append(f"SMART health {device}: passed")
        else:
            notes.append(f"SMART health {device}: unavailable or unsupported")


def check_docker_space(notes: list[str]) -> None:
    if not shutil.which("docker"):
        notes.append("docker not installed; Docker disk usage skipped")
        return
    result = run(["docker", "system", "df"])
    if result.returncode == 0:
        summary = "; ".join(line.strip() for line in result.stdout.splitlines()[1:] if line.strip())
        notes.append(f"Docker disk usage: {summary}")
    else:
        notes.append(f"Docker disk usage unavailable: {result.stderr.strip()}")


def main() -> int:
    failures: list[str] = []
    notes: list[str] = []

    check_disk_usage("/", failures, notes)
    check_snapshot_age(failures, notes)
    check_home_assistant_db(failures, notes)
    check_smart_health(notes)
    check_docker_space(notes)

    for note in notes:
        print(f"OK: {note}")
    if failures:
        for failure in failures:
            print(f"FAIL: {failure}", file=sys.stderr)
        return 1
    print("OK: Pi storage health checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
