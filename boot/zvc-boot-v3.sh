#!/bin/sh
# zvc-boot.sh - V3: load the LUT kernel module and the external look package.
#
# Differences from V2: the 18 looks are no longer baked into a generated ELF.
# zvc_v3_loader reads the package named by /setting/zvc/active (default
# /setting/zvc/look-package.bin), validates it and pushes it into the module.
# Replacing the look means replacing one .bin file, not rebuilding an ELF.
BB=/bin/busybox
D=/setting/zvc
exec >>"$D/zvc-boot.log" 2>&1
echo "=== zvc-boot uptime=$("$BB" cat /proc/uptime)"
# card probe: is the SD card visible when the boot chain runs?
echo "--- card probe: mounts"; cat /proc/mounts 2>&1
echo "--- card probe: /media"; "$BB" timeout 5 ls -l /media 2>&1
echo "--- card probe: /media/sdcard"; "$BB" timeout 5 ls -l /media/sdcard 2>&1
echo "--- card probe: block devices"; "$BB" timeout 5 ls -l /dev/mmcblk* 2>&1
test -f "$D/NO-LUT" && { echo "disabled by NO-LUT"; exit 0; }
insmod "$D/zvc_fl4.ko" || echo "insmod rc=$?"
"$BB" chmod 755 "$D/zvc_v3_loader" 2>/dev/null
# The loader writes the look names into /tmp_bt/a7c-v3/; if the directory is
# missing that write is lost, so create it before the loader runs.
"$BB" mkdir -p /tmp_bt/a7c-v3 2>/dev/null
"$D/zvc_v3_loader" || echo "v3 loader rc=$?"
"$BB" grep zvc /proc/modules
echo "done"

# a7c look picker: take over the RAM loader after the a6400 film runtime stage.
(
  test -e /tmp/disable_hook && exit 0
  # /tmp_bt is created by the a6400 film runtime; on a clean body it does not
  # exist, so the copy below would fail silently and the guard would install a
  # loader pointing at nothing. Create it and check every step.
  "$BB" mkdir -p /tmp_bt || { echo "look: mkdir /tmp_bt failed"; exit 1; }
  for f in a7c-look-v3.so a7c-look-guard.elf; do
    "$BB" cp -f "$D/$f" "/tmp_bt/$f" || { echo "look: stage $f failed"; exit 1; }
  done
  "$BB" chmod 755 /tmp_bt/a7c-look-v3.so /tmp_bt/a7c-look-guard.elf || {
    echo "look: chmod staged files failed"; exit 1; }
  # One install per boot cycle: the hook fires on every exec (about 12 times
  # during a cold boot) and reinstalling would freeze im.elf over and over.
  MARK="$D/.look-install-uptime"
  NOW=$("$BB" cat /proc/uptime | "$BB" cut -d. -f1)
  LAST=$("$BB" cat "$MARK" 2>/dev/null)
  if test -n "$LAST" && test "$NOW" -gt "$LAST" 2>/dev/null; then
    echo "look: already installed at uptime=$LAST, skip (now $NOW)"
    exit 0
  fi
  # Wait for the a6400 film runtime daemon stage: it installs its own loader
  # first and we have to take over after it. On a clean body there is no film
  # runtime at all, so the old 240 s wait was dead time (A7C-000).
  i=0
  while test "$i" -lt 240; do
    "$BB" grep -q 'phase=daemon' /tmp_bt/a6400-film-runtime.lock/manifest 2>/dev/null && break
    test -e /tmp/disable_hook && exit 0
    if test "$i" -ge 20 && test ! -d /tmp_bt/a6400-film-runtime.lock; then
      echo "look: no film-runtime marker after ${i}s, take over directly"
      break
    fi
    "$BB" sleep 1
    i=$((i + 1))
  done
  "$BB" sleep 2
  if test -f /tmp_bt/a6400-remove-persist.req; then
    "$BB" cp -f /tmp_bt/a6400-remove-persist.req /tmp_bt/a6400-ui-load.req
    echo "look: removing film loader"
    /tmp_bt/a7c-look-guard.elf || echo "look: remove rc=$?"
  fi
  "$BB" cp -f "$D/a7c-look-install.req" /tmp_bt/a6400-ui-load.req || {
    echo "look: stage install.req failed"; exit 1; }
  echo "look: installing picker loader"
  /tmp_bt/a7c-look-guard.elf || echo "look: install rc=$?"
  "$BB" test -f /tmp_bt/a7c-look-v3.so && "$BB" ls -l /tmp_bt/a7c-look-v3.so \
    || echo "look: WARNING staged module missing"
  echo "$NOW" >"$MARK"
  echo "look: swap done uptime=$("$BB" cat /proc/uptime)"
) >>"$D/a7c-look-boot.log" 2>&1 &
