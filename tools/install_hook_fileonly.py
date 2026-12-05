"""Install the boot hook so the picker survives a cold boot on a CLEAN body.

Why: a7c-look-picker only replaces /setting/zvc/zvc-boot.sh. Something has to
call it at boot. That something is this three-piece chain (this script installs it):

    /etc/ld.so.preload          one line: /etc/a6400-autoexec.so
            -> /etc/a6400-autoexec.so   (patched boot hook, 45,428 B)
                    -> exec /etc/autoexec.sh   (repo: boot/autoexec.sh)
                            -> /setting/zvc/zvc-boot.sh at boot

Bodies that never ran A6400 Extra-Menu have no hook. This script writes the
whole chain, using the exact bytes vendored in boot/hook/ + boot/autoexec.sh.

NOTE the hook must be the /etc variant (sha256 160971ca…). The upstream bytes
are kept in boot/hook/upstream/ only for provenance: they hardcode
/tmp/autoexec.sh and on a clean body the hook is never called at all in the
first 500 s of boot -- see A7C-000. `python tools/patch_boot_hook.py`
regenerates the /etc variant idempotently.

Safety, in order:
  1. read the current /etc/ld.so.preload and /etc/a6400-autoexec.so first,
     both saved under backups/hook/ with a timestamp
  2. write the hook .so, then read it back and compare sha256
  3. write the preload line (existing lines preserved), read back and compare
  4. if anything mismatches, stop and tell you the rollback command

Knobs:
    /etc and /tmp share one inode on this body (/dev/nflasha10), so
    /etc/a6400-autoexec.so == /tmp/a6400-autoexec.so. NEVER `rm` the /tmp one:
    it deletes the installed hook. To disable the hook, blank the preload file
    with tools/remove_hook_fileonly.py instead.

    python tools/install_hook_fileonly.py
"""
import os
import hashlib
import sys
import time
from io import BytesIO
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parent.parent
LOG = ROOT / "logs" / "install_hook.log"
BACKUP = ROOT / "backups" / "hook"
for d in (LOG.parent, BACKUP):
    d.mkdir(parents=True, exist_ok=True)
_fh = open(LOG, "w", encoding="utf-8")


def log(*parts):
    text = " ".join(str(p) for p in parts)
    print(text, flush=True)
    _fh.write(text + "\n")
    _fh.flush()


import deploy_tolerant as dt  # noqa: E402

dt.install_tolerant()

HOST = os.path.expanduser(r"~\a7c-work\zv-e10-toolkit-main\linux\host")
if HOST not in sys.path:
    sys.path.insert(0, HOST)

from pmca.commands.usb import senserShellCommand  # noqa: E402

HOOK_LOCAL = ROOT / "boot" / "hook" / "a6400-autoexec.so"
HOOK_REMOTE = "/etc/a6400-autoexec.so"
ENTRY_LOCAL = ROOT / "boot" / "autoexec.sh"
ENTRY_REMOTE = "/etc/autoexec.sh"
PRELOAD_REMOTE = "/etc/ld.so.preload"
PRELOAD_LINE = "/etc/a6400-autoexec.so"
SHA_ETC = "160971cac5b4a12c6c2fae417bfa54a7e394cb87be4e40bf90221f6fcf4f2883"
SHA_TMP = "f2fd27f77916933778f0358233d69abac5bcae696a734b2b242e80c255c00fc7"
STAMP = time.strftime("%Y%m%d-%H%M%S")


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def read(camera, path):
    buf = BytesIO()
    camera.readFile(path, buf)
    return buf.getvalue()


def complete(camera):
    hook_new = HOOK_LOCAL.read_bytes()
    hsha = sha(hook_new)
    if hsha == SHA_TMP:
        log("✗ 仓库里这份钩子还是写死 /tmp 的原版，干净机身必然扑空（A7C-000）")
        log("  先跑：python tools/patch_boot_hook.py")
        return
    if hsha != SHA_ETC:
        log(f"✗ 钩子 sha256 {hsha[:16]}… 不是预期的 /etc 版，拒绝写入")
        return
    entry_new = ENTRY_LOCAL.read_bytes()
    log(f"hook to install: {len(hook_new)} B sha256 {hsha[:16]}… (entry=/etc/autoexec.sh)")
    log(f"entry to install: {ENTRY_REMOTE} {len(entry_new)} B sha256 {sha(entry_new)[:16]}…")

    log("step 1: read what is on the body now")
    try:
        old_hook = read(camera, HOOK_REMOTE)
    except Exception as exc:  # noqa: BLE001
        old_hook = b""
        log(f"  {HOOK_REMOTE}: 不存在（{type(exc).__name__}）→ 这是一台干净机身")
    else:
        p = BACKUP / f"a6400-autoexec.so.before-{STAMP}"
        p.write_bytes(old_hook)
        log(f"  {HOOK_REMOTE}: {len(old_hook)} B sha256 {sha(old_hook)[:16]}… → {p}")

    try:
        old_preload = read(camera, PRELOAD_REMOTE)
    except Exception as exc:  # noqa: BLE001
        old_preload = b""
        log(f"  {PRELOAD_REMOTE}: 不存在（{type(exc).__name__}）")
    else:
        p = BACKUP / f"ld.so.preload.before-{STAMP}"
        p.write_bytes(old_preload)
        log(f"  {PRELOAD_REMOTE}: {len(old_preload)} B → {p}")
        for line in old_preload.decode("utf-8", "replace").splitlines():
            log(f"      | {line}")

    if old_hook and sha(old_hook) == sha(hook_new):
        log("  hook 已在机身里且字节一致；仍然重写一遍，用来验证 /etc 可写、路径通")
    log("step 2: write the hook")
    camera.writeFile(HOOK_REMOTE, hook_new)
    back = read(camera, HOOK_REMOTE)
    if sha(back) != sha(hook_new):
        log("  ✗ 读回不一致！立刻停止，别冷启动。")
        log(f"     回滚：python tools/remove_hook_fileonly.py")
        return
    log(f"  ✓ 读回 {len(back)} B，sha256 一致")

    log("step 2b: write /etc/autoexec.sh")
    camera.writeFile(ENTRY_REMOTE, entry_new)
    back = read(camera, ENTRY_REMOTE)
    if sha(back) != sha(entry_new):
        log("  ✗ /etc/autoexec.sh 读回不一致！停。")
        return
    log(f"  ✓ 读回 {len(back)} B，sha256 一致")

    text = old_preload.decode("utf-8", "replace")
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if PRELOAD_LINE in lines:
        log("step 3: preload 已有这一行；仍然重写一遍校验，确认 /etc/ld.so.preload 可写")
    else:
        lines.append(PRELOAD_LINE)
    new_preload = ("\n".join(lines) + "\n").encode("utf-8")
    log(f"step 3: write preload  ({len(lines)} 行)")
    camera.writeFile(PRELOAD_REMOTE, new_preload)
    back = read(camera, PRELOAD_REMOTE).decode("utf-8", "replace")
    if PRELOAD_LINE not in back:
        log("  ✗ preload 读回不含目标行！")
        log("     回滚：python tools/remove_hook_fileonly.py")
        return
    log("  ✓ preload 读回一致")

    log("")
    log("装好了。下一步：")
    log("  1) 拔 USB（插着时取景被挂起，看不到效果）")
    log("  2) 拔电池 10 秒 → 装回开机（真正断电才会重新跑钩子）")
    log("  3) 等 30 秒–1 分钟（别按 MENU、别戳屏幕）")
    log("  4) 半按快门 → 轻触屏幕一次 → 长按 MENU 2 秒")
    log("")
    log("验证是否真的自启：python tools/check_hook.py")


try:
    log("opening service session (no terminal enable)")
    senserShellCommand(driverName="libusb", complete=complete)
except Exception as exc:  # noqa: BLE001
    log("EXCEPTION:", type(exc).__name__, exc)
finally:
    log("done")
    _fh.close()
