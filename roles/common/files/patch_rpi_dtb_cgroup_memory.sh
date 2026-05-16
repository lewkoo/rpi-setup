#!/bin/sh
set -eu

model="$(tr -d '\0' < /proc/device-tree/model 2>/dev/null || true)"
case "$model" in
  "Raspberry Pi 4"*)
    dtb="/boot/firmware/bcm2711-rpi-4-b.dtb"
    ;;
  "Raspberry Pi 5"*)
    dtb="/boot/firmware/bcm2712-rpi-5-b.dtb"
    ;;
  *)
    echo "SKIP: unsupported Raspberry Pi model for DTB patch: $model"
    exit 0
    ;;
esac

if ! grep -a -q "cgroup_disable=memory" "$dtb"; then
  echo "OK: $dtb does not disable memory cgroup"
  exit 0
fi

backup="${dtb}.pre-cgroup-memory-fix"
if [ ! -e "$backup" ]; then
  cp "$dtb" "$backup"
fi

tmpdir="$(mktemp -d)"
trap 'rm -rf "$tmpdir"' EXIT

dtc -I dtb -O dts "$dtb" > "$tmpdir/device.dts" 2>"$tmpdir/dtc-decompile.log"
sed -i \
  -e 's/ cgroup_disable=memory//g' \
  -e 's/cgroup_disable=memory //g' \
  -e 's/cgroup_disable=memory//g' \
  "$tmpdir/device.dts"
dtc -I dts -O dtb -o "$tmpdir/device.dtb" "$tmpdir/device.dts" 2>"$tmpdir/dtc-compile.log"
install -o root -g root -m 0755 "$tmpdir/device.dtb" "$dtb"

echo "OK: removed cgroup_disable=memory from $dtb"
