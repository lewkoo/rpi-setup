#!/bin/sh
set -eu

repo_dir="/home/pi/rpi-setup"
template="${1:-$repo_dir/roles/common/files/.env.1password.tpl}"
output="${2:-$repo_dir/roles/common/files/.env}"
tmp="$(mktemp "${output}.tmp.XXXXXX")"

cleanup() {
  rm -f "$tmp"
}
trap cleanup EXIT

if ! command -v op >/dev/null 2>&1; then
  echo "ERROR: 1Password CLI (op) is not installed." >&2
  exit 1
fi

if [ ! -f "$template" ]; then
  echo "ERROR: template not found: $template" >&2
  exit 1
fi

op inject --in-file "$template" --out-file "$tmp" --force
if grep -q "op://" "$tmp"; then
  echo "ERROR: rendered file still contains unresolved 1Password references." >&2
  exit 1
fi
chmod 0600 "$tmp"
mv "$tmp" "$output"
trap - EXIT

echo "Rendered $output from $template"
