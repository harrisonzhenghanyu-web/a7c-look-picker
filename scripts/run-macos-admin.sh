#!/bin/sh
# run-macos-admin.sh — macOS 上一条命令跑 V3 装机（含 --status / --dry-run 等参数）。
#
# 为什么需要它：macOS 上 AppleUSBMassStorageClass 内核驱动占着相机的 MSC 接口，
# libusb 只有以 root 运行才能把它抢过来（zv-e10-toolkit 文档把它叫 raw USB access，
# 同款做法见其 scripts/lib.sh）。本脚本在非 root 时弹一次管理员密码窗，经
# launchctl asuser 以 root 重跑自身，保持用户会话上下文。
#
# 提权块取自 dino2048/zv-e10-toolkit（MIT），改写内容：目标改为本仓库的
# tools/deploy_v3_full.py，并把脚本路径先解析成绝对路径 —— do shell script
# 是以 root 在另一个 cwd 下执行的，相对路径会找不到脚本。
#
# 前置：
#   1. brew install libusb
#   2. git clone https://github.com/dino2048/zv-e10-toolkit <toolkit>
#   3. sh <toolkit>/linux/scripts/setup.sh        # 建 .venv、装依赖、拉 Sony-PMCA-RE
#   4. export A7C_TOOLKIT_HOST=<toolkit>/linux/host
#      （不设的话默认取本仓库旁边的 ../zv-e10-toolkit/linux/host）
#
# 用法：
#   scripts/run-macos-admin.sh --status
#   scripts/run-macos-admin.sh                  # 完整装机
#
# 已知节奏（详见 docs/03-install.md 与 docs/06-troubleshooting.md）：
#   - 每场会话结束相机都会掉线重枚举，等 ~20 s 再跑下一场；
#   - 干净机身没有 /setting/zvc，装机工具会在第一次写入被拒后用终端通道
#     补建目录并重试；
#   - guard 的 install 只在冷启动后的时间窗内能装上；装不动就拔电池冷启动，
#     开机脚本会自动收口（见 docs/01-architecture.md 第六节）。
set -eu

if [ "$(id -u)" != 0 ]; then
    # $0 may be relative: `do shell script ... with administrator privileges`
    # runs as root in a different cwd, so resolve it to an absolute path
    # first (same trick as zv-e10-toolkit's SCRIPT_DIR).
    SELF=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)/${0##*/}
    exec /usr/bin/osascript - "$(id -u)" "$SELF" "$@" <<'APPLESCRIPT'
on run argv
    set uidText to item 1 of argv
    set commandText to quoted form of (item 2 of argv)
    if (count of argv) > 2 then
        repeat with i from 3 to (count of argv)
            set commandText to commandText & " " & quoted form of (item i of argv)
        end repeat
    end if
    with timeout of 900 seconds
        do shell script ("/bin/launchctl asuser " & quoted form of uidText & " " & commandText & " 2>&1") with administrator privileges
    end timeout
end run
APPLESCRIPT
fi

REPO_DIR=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
cd "$REPO_DIR"

HOST=${A7C_TOOLKIT_HOST:-$REPO_DIR/../zv-e10-toolkit/linux/host}
if [ ! -f "$HOST/zve10_senser.py" ]; then
    echo "✗ 找不到 toolkit host（$HOST）。" >&2
    echo "  export A7C_TOOLKIT_HOST=/path/to/zv-e10-toolkit/linux/host 后重试，" >&2
    echo "  仓库地址：https://github.com/dino2048/zv-e10-toolkit" >&2
    exit 2
fi
export A7C_TOOLKIT_HOST="$HOST"

PY=$(dirname "$HOST")/.venv/bin/python     # linux/.venv，由 setup.sh 创建
[ -x "$PY" ] || PY=$(command -v python3 || true)
[ -n "$PY" ] || { echo "✗ python3 不可用；先跑 toolkit 的 scripts/setup.sh" >&2; exit 2; }

exec "$PY" tools/deploy_v3_full.py "$@"
