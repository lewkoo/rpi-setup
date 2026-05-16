#!/usr/bin/env python3
"""Bound Docker disk usage without disrupting running containers."""

from __future__ import annotations

from datetime import datetime, timezone
import subprocess


def run(command: list[str]) -> None:
    subprocess.run(command, check=True)


def main() -> int:
    run(["docker", "image", "prune", "--all", "--force", "--filter", "until=336h"])
    run(["docker", "builder", "prune", "--force", "--filter", "until=168h"])
    run(["docker", "container", "prune", "--force", "--filter", "until=168h"])
    print(f"OK: Docker maintenance completed at {datetime.now(timezone.utc).isoformat()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
