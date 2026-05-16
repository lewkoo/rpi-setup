#!/usr/bin/env python3
"""Export key Home Assistant energy entities to CSV snapshots."""

from __future__ import annotations

import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
import urllib.parse
import urllib.request


HA_BASE_URL = "http://127.0.0.1:8123"
AUTH_PATH = Path("/home/pi/homeassistant/.storage/auth")
OUTPUT_DIR = Path("/home/pi/homeassistant/backups/energy_snapshots")
CLIENT_ID = "https://ha.solonka.org/"
OWNER_USER_ID = "8a1e58494f1f4e7ab50f2b0f8b7e12be"

ENTITIES = [
    "sensor.inverter_total_production",
    "sensor.inverter_total_energy_import",
    "sensor.inverter_total_energy_export",
    "sensor.inverter_total_load_consumption",
    "sensor.ev_charging_energy_total",
    "sensor.analysis_monthly_production",
    "sensor.analysis_monthly_grid_import",
    "sensor.analysis_monthly_grid_export",
    "sensor.analysis_monthly_ev_charge",
    "sensor.analysis_yearly_production",
    "sensor.analysis_yearly_grid_import",
    "sensor.analysis_yearly_grid_export",
    "sensor.analysis_yearly_ev_charge",
]


def load_refresh_token() -> str:
    with AUTH_PATH.open() as fh:
        auth_data = json.load(fh)

    for token in auth_data["data"]["refresh_tokens"]:
        if (
            token.get("user_id") == OWNER_USER_ID
            and token.get("client_id") == CLIENT_ID
        ):
            return token["token"]

    raise RuntimeError("Could not find Home Assistant refresh token")


def exchange_refresh_token(refresh_token: str) -> str:
    payload = urllib.parse.urlencode(
        {
            "grant_type": "refresh_token",
            "refresh_token": refresh_token,
            "client_id": CLIENT_ID,
        }
    ).encode()
    request = urllib.request.Request(
        f"{HA_BASE_URL}/auth/token",
        data=payload,
        method="POST",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)["access_token"]


def fetch_states(access_token: str) -> dict[str, dict]:
    request = urllib.request.Request(
        f"{HA_BASE_URL}/api/states",
        headers={"Authorization": f"Bearer {access_token}"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        states = json.load(response)
    return {state["entity_id"]: state for state in states}


def state_value(states: dict[str, dict], entity_id: str) -> str:
    state = states.get(entity_id)
    if not state:
        return ""
    return state.get("state", "")


def append_snapshot(states: dict[str, dict]) -> Path:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    now = datetime.now(timezone.utc)
    target = OUTPUT_DIR / f"energy_snapshot_{now.strftime('%Y-%m')}.csv"

    headers = ["timestamp_utc"] + ENTITIES
    row = [now.isoformat()] + [state_value(states, entity) for entity in ENTITIES]
    write_header = not target.exists()

    with target.open("a", newline="") as fh:
        writer = csv.writer(fh)
        if write_header:
            writer.writerow(headers)
        writer.writerow(row)

    latest = OUTPUT_DIR / "latest.json"
    latest.write_text(
        json.dumps(
            {
                "timestamp_utc": now.isoformat(),
                "entities": {entity: state_value(states, entity) for entity in ENTITIES},
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n"
    )
    return target


def main() -> int:
    try:
        refresh_token = load_refresh_token()
        access_token = exchange_refresh_token(refresh_token)
        states = fetch_states(access_token)
        target = append_snapshot(states)
        print(target)
        return 0
    except Exception as exc:  # pragma: no cover - operational script
        print(f"energy snapshot export failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
