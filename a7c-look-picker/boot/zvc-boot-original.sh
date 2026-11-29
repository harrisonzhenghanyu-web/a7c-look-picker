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
