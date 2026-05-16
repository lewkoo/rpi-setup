#!/usr/bin/env python3
"""Send a Telegram alert using credentials from the deployment env file."""

from __future__ import annotations

from pathlib import Path
import argparse
import socket
import sys
import urllib.parse
import urllib.request


ENV_PATH = Path("/home/pi/rpi-setup/roles/common/files/.env")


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


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("message", nargs="+")
    args = parser.parse_args()

    env = parse_env(ENV_PATH)
    token = env.get("TELEGRAM_BOT_TOKEN", "")
    chat_id = env.get("TELEGRAM_CHAT_ID", "")
    if not token or not chat_id:
        print("Telegram token/chat id not configured; alert skipped", file=sys.stderr)
        return 0

    text = " ".join(args.message)
    if "{host}" in text:
        text = text.replace("{host}", socket.gethostname())

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    data = urllib.parse.urlencode(
        {
            "chat_id": chat_id,
            "text": text,
            "disable_web_page_preview": "true",
        }
    ).encode()
    request = urllib.request.Request(url, data=data, method="POST")
    with urllib.request.urlopen(request, timeout=20) as response:
        if response.status != 200:
            raise RuntimeError(f"Telegram send failed: HTTP {response.status}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
