#!/usr/bin/env sh
set -eu

ROOT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
TEMPLATE="${ROOT_DIR}/roles/common/files/.env.1password.tpl"
OUTPUT="${ROOT_DIR}/roles/common/files/.env"
TMP="${OUTPUT}.tmp"

if ! command -v op >/dev/null 2>&1; then
  echo "ERROR: 1Password CLI 'op' is not installed." >&2
  echo "Install it, sign in, then rerun this script." >&2
  exit 1
fi

umask 077
op inject --in-file "$TEMPLATE" --out-file "$TMP"

if grep -q 'op://' "$TMP"; then
  rm -f "$TMP"
  echo "ERROR: rendered env still contains unresolved 1Password references." >&2
  exit 1
fi

chmod 0600 "$TMP"
mv "$TMP" "$OUTPUT"
echo "Rendered $OUTPUT from 1Password."
