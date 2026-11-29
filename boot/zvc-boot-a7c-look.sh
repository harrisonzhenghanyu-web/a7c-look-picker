#!/bin/sh
# zvc-boot.sh - load the LUT kernel module and commit the 18-look catalog.
BB=/bin/busybox
D=/setting/zvc
exec >>"$D/zvc-boot.log" 2>&1
echo "=== zvc-boot uptime=$("$BB" cat /proc/uptime)"
test -f "$D/NO-LUT" && { echo "disabled by NO-LUT"; exit 0; }
insmod "$D/zvc_fl4.ko" || echo "insmod rc=$?"
"$D/zvc_all_sel1.elf" || echo "catalog rc=$?"
"$BB" grep zvc /proc/modules
echo "done"
busybox chmod 755 /tmp/zvc_sel0.elf; /tmp/zvc_sel0.elf

# a7c look picker: take over the RAM loader after the a6400 film runtime stage.
(
  test -e /tmp/disable_hook && exit 0
  "$BB" cp -f "$D/a7c-look-ui2.so" /tmp_bt/a7c-look-ui2.so
  "$BB" cp -f "$D/a7c-look-guard.elf" /tmp_bt/a7c-look-guard.elf
  "$BB" chmod 755 /tmp_bt/a7c-look-ui2.so /tmp_bt/a7c-look-guard.elf
  i=0
  while test "$i" -lt 240; do
    "$BB" grep -q 'phase=daemon' /tmp_bt/a6400-film-runtime.lock/manifest 2>/dev/null && break
    test -e /tmp/disable_hook && exit 0
    "$BB" sleep 1
    i=$((i + 1))
  done
  "$BB" sleep 2
  if test -f /tmp_bt/a6400-remove-persist.req; then
    "$BB" cp -f /tmp_bt/a6400-remove-persist.req /tmp_bt/a6400-ui-load.req
    echo "look: removing film loader"
    /tmp_bt/a7c-look-guard.elf
  fi
  "$BB" cp -f "$D/a7c-look-install.req" /tmp_bt/a6400-ui-load.req
  echo "look: installing picker loader"
  /tmp_bt/a7c-look-guard.elf
  echo "look: swap done uptime=$("$BB" cat /proc/uptime)"
) >>"$D/a7c-look-boot.log" 2>&1 &
