#!/usr/bin/env python3
"""Run a Restic backup to the configured Jarvis repository."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import os
import subprocess
import sys


ENV_PATH = Path("/home/pi/rpi-setup/roles/common/files/.env")
BACKUP_PATHS = [
    "/home/pi/rpi-setup",
    "/home/pi/homeassistant",
    "/home/pi/grafana",
    "/home/pi/beszel",
    "/home/pi/evcc",
    "/var/lib/docker/volumes/grafana_data/_data",
    "/var/lib/docker/volumes/uptime-kuma-data/_data",
]
EXCLUDES = [
    "/home/pi/homeassistant/home-assistant.log*",
    "/home/pi/loki/data",
]


def parse_env(path: Path) -> dict[str, str]:
    values: dict[str, str] = {}
    for raw_line in path.read_text().splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or ":" not in line:
            continue
        key, value = line.split(":", 1)
        values[key.strip()] = value.strip().strip('"')
    return values


def run(command: list[str], env: dict[str, str]) -> None:
    subprocess.run(command, env=env, check=True)


def main() -> int:
    cfg = parse_env(ENV_PATH)
    repository = cfg.get("RESTIC_REPOSITORY", "")
    password = cfg.get("RESTIC_PASSWORD", "")
    if not repository or not password:
        print("RESTIC_REPOSITORY or RESTIC_PASSWORD is missing", file=sys.stderr)
        return 1

    env = os.environ.copy()
    env["RESTIC_REPOSITORY"] = repository
    env["RESTIC_PASSWORD"] = password

    existing_paths = [path for path in BACKUP_PATHS if Path(path).exists()]
    missing_paths = sorted(set(BACKUP_PATHS) - set(existing_paths))
    for path in missing_paths:
        print(f"SKIP: missing backup path: {path}")

    init = subprocess.run(["restic", "snapshots"], env=env, check=False)
    if init.returncode != 0:
        run(["restic", "init"], env)

    command = ["restic", "backup", *existing_paths]
    for pattern in EXCLUDES:
        command.extend(["--exclude", pattern])
    command.extend(["--tag", "solonka-pi", "--tag", "automated"])
    run(command, env)

    run(
        [
            "restic",
            "forget",
            "--tag",
            "solonka-pi",
            "--keep-daily",
            "14",
            "--keep-weekly",
            "8",
            "--keep-monthly",
            "12",
            "--prune",
        ],
        env,
    )
    print(f"OK: restic backup completed at {datetime.now(timezone.utc).isoformat()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
