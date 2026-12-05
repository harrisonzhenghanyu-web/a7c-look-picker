#!/usr/bin/env python3
"""把开机钩子里的 autoexec 路径从 /tmp 改成 /etc（16 字节等长替换）。

背景（A7C-000）：干净机身上会 exec 的进程（蓝牙子进程、im.elf）都跑在
/etc 挂载之前，钩子构造器 access("/tmp/autoexec.sh") 失败就静默 return，
一整轮开机没有人再 exec，于是永远等不到第二次机会。插 USB 会新起进程，
才会把它"撞"出来——这就是"插线才自启"的全部原因。

/etc 与 /tmp 在 α7C 上共用 /dev/nflasha10 同一个 inode，但挂载顺序不同：
/etc 先挂、/tmp 后挂。所以把路径改成 /etc/autoexec.sh 即可，代码零改动。

用法：
    python tools/patch_boot_hook.py            # 从 upstream 原样字节重新生成
    python tools/patch_boot_hook.py --check    # 只校验当前产物，不写

不变量（脚本自己会断言）：
    * 输入必须是 45,428 B 的原版（sha256 f2fd27f7…）
    * 输出必须仍是 45,428 B（等长替换，不动任何偏移）
    * 输出 sha256 必须等于 160971cac5b4a12c6c2fae417bfa54a7e394cb87be4e40bf90221f6fcf4f2883
      （与社区独立做出的补丁版逐字节相同，这是一次交叉验证）
"""
from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UPSTREAM = ROOT / "boot" / "hook" / "upstream" / "a6400-autoexec.so"
TARGET = ROOT / "boot" / "hook" / "a6400-autoexec.so"

OLD = b"/tmp/autoexec.sh"
NEW = b"/etc/autoexec.sh"
SIZE = 45428
SHA_UPSTREAM = "f2fd27f77916933778f0358233d69abac5bcae696a734b2b242e80c255c00fc7"
SHA_PATCHED = "160971cac5b4a12c6c2fae417bfa54a7e394cb87be4e40bf90221f6fcf4f2883"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="只校验，不写文件")
    a = ap.parse_args()

    if not UPSTREAM.exists():
        print(f"✗ 缺原版字节：{UPSTREAM}", flush=True)
        return 2
    src = UPSTREAM.read_bytes()
    if len(src) != SIZE:
        print(f"✗ 原版大小 {len(src)} B ≠ {SIZE} B", flush=True)
        return 2
    if sha(src) != SHA_UPSTREAM:
        print(f"✗ 原版 sha256 {sha(src)[:16]}… ≠ 期望 {SHA_UPSTREAM[:16]}…", flush=True)
        return 2

    idx = src.find(OLD)
    if idx < 0:
        print("✗ 原版里找不到 /tmp/autoexec.sh（可能已经打过补丁？）", flush=True)
        return 2
    if src.count(OLD) != 1:
        print(f"✗ /tmp/autoexec.sh 出现 {src.count(OLD)} 次，不是唯一命中，拒绝盲改", flush=True)
        return 2
    if src.find(NEW) >= 0:
        print("✗ 原版里已经存在 /etc/autoexec.sh，状态异常", flush=True)
        return 2

    dst = src[:idx] + NEW + src[idx + len(OLD):]
    assert len(dst) == SIZE, "等长替换被破坏"
    got = sha(dst)

    print(f"原版    {len(src):>6} B  sha256 {sha(src)}", flush=True)
    print(f"命中    offset={idx}  {OLD!r} → {NEW!r}（各 {len(OLD)}=16 字节）", flush=True)
    print(f"产物    {len(dst):>6} B  sha256 {got}", flush=True)

    if got != SHA_PATCHED:
        print(f"✗ 产物 sha256 与社区交叉验证值不符（期望 {SHA_PATCHED[:16]}…）", flush=True)
        return 3
    if a.check:
        print("✓ --check 通过，未写入", flush=True)
        return 0

    TARGET.write_bytes(dst)
    print(f"✓ 已写入 {TARGET.relative_to(ROOT)}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
