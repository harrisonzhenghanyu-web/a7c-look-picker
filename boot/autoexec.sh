#!/bin/sh
# /etc/autoexec.sh —— 开机钩子 exec 的入口。
#
# 钩子 /etc/a6400-autoexec.so 的构造器由 ld.so 在开机早期拉起，然后 exec
# 这个文件。它只做一件事：把活交给闪存上的 /setting/zvc/zvc-boot.sh。
#
# 为什么必须有它：
#   v2.0 早期发布的钩子里路径写死 /tmp/autoexec.sh。干净机身上所有会 exec
#   的进程（蓝牙子进程、im.elf）都跑在 /tmp 挂载之前，钩子 access 失败就
#   静默 return，此后整轮开机再没有新进程 exec，永远等不到第二次机会——
#   插 USB 才"撞"出来就是这么来的（A7C-000）。
#   /etc 与 /tmp 在 α7C 上共用 /dev/nflasha10 同一个 inode，但 /etc 先挂载。
#   所以钩子改成 /etc/autoexec.sh，入口脚本放这里。
#
# 注意：只有 a6400-autoexec.so 是 /etc↔/tmp 同 inode；本脚本不是。
#       删 /etc/autoexec.sh = 钩子 exec 不到东西 = 开机不再自启。

ZVC=/setting/zvc/zvc-boot.sh

# /setting 可能晚于 /etc 挂载，最多等 30 秒拿到 zvc-boot.sh
i=0
while test ! -x "$ZVC"; do
  i=$((i + 1))
  test "$i" -ge 30 && exit 0
  sleep 1
done

# zvc-boot.sh 自己把输出重定向到 /setting/zvc/zvc-boot.log，这里直接后台接力
"$ZVC" &
exit 0
