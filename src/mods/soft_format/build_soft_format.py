#!/usr/bin/env python3
"""Build SoftFormat.mod (SMOD v2 + AUTO_ON + SUBMENU) on Windows."""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent
OUT_DIR = SRC_DIR.parent.parent / "build" / "soft_format"
LAB_ROOT = Path(r"d:\A7C项目开发\a7c-emulator-lab")
LD_SCRIPT = LAB_ROOT / "src" / "mlv2" / "mod_v2.ld"
PACK_SMOD = LAB_ROOT / "src" / "mlv2" / "pack_smod.py"
TC_BIN = Path(
    r"C:\Users\z\Documents\ChatGPT\A7C刷机\arm-toolchain"
    r"\arm-gnu-toolchain-13.3.rel1-mingw-w64-i686-arm-none-linux-gnueabihf\bin"
)

CC = TC_BIN / "arm-none-linux-gnueabihf-gcc.exe"
LD = TC_BIN / "arm-none-linux-gnueabihf-ld.exe"
READELF = TC_BIN / "arm-none-linux-gnueabihf-readelf.exe"
OBJDUMP = TC_BIN / "arm-none-linux-gnueabihf-objdump.exe"
PY = LAB_ROOT / ".venv" / "Scripts" / "python.exe"


def run(cmd: list[str], capture: bool = False) -> str:
    print("+", " ".join(Path(c).name if i == 0 else c for i, c in enumerate(cmd)))
    res = subprocess.run(cmd, check=True, text=True, capture_output=capture, encoding="utf-8", errors="replace")
    return res.stdout if capture else ""


def main() -> int:
    if OUT_DIR.exists():
        shutil.rmtree(OUT_DIR)
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    obj = OUT_DIR / "soft_format.o"
    elf = OUT_DIR / "soft_format.elf"
    mod = OUT_DIR / "SoftFormat.mod"

    cflags = [
        "-mthumb",
        "-mcpu=cortex-a5",
        "-mfpu=vfpv3-d16",
        "-mfloat-abi=softfp",
        "-Os",
        "-ffreestanding",
        "-fno-builtin",
        "-nostdlib",
        "-nostartfiles",
        "-fno-stack-protector",
        "-fomit-frame-pointer",
        "-fno-unwind-tables",
        "-fno-asynchronous-unwind-tables",
        "-Wall",
        "-Wextra",
        "-Werror",
        "-fpie",
        "-fvisibility=hidden",
    ]
    run([str(CC), *cflags, "-c", str(SRC_DIR / "soft_format.c"), "-o", str(obj)])

    # Check PIC cleanliness
    relocs = run([str(READELF), "-rW", str(obj)], capture=True)
    for bad in ("R_ARM_ABS32", "R_ARM_GOT", "R_ARM_TARGET1", "R_ARM_PLT32", "R_ARM_JUMP_SLOT", "R_ARM_GLOB_DAT"):
        if bad in relocs:
            print(f"ERROR: Forbidden relocation {bad} found in {obj}:\n{relocs}", file=sys.stderr)
            return 1

    run([str(LD), "--build-id=none", "-T", str(LD_SCRIPT), str(obj), "-o", str(elf)])

    dis = run([str(OBJDUMP), "-d", str(elf)], capture=True)
    (OUT_DIR / "soft_format.dis").write_text(dis, encoding="utf-8")
    for bad in ("<memcpy>", "<memset>", "<__aeabi_"):
        if bad in dis:
            print(f"ERROR: Unexpected runtime helper {bad} in {elf}", file=sys.stderr)
            return 1

    pack_out = run(
        [
            str(PY),
            str(PACK_SMOD),
            "--elf", str(elf),
            "--name", "软格式化",
            "--on", "sf_life",
            "--off", "sf_life",
            "--bss", "64",
            "--auto-on",
            "--submenu-item", "执行:0:待机|开始清理",
            "--submenu-bss-off", "8",
            "--submenu-cfg", "sf_cfg",
            "--out", str(mod),
        ],
        capture=True,
    )
    print(pack_out)
    (OUT_DIR / "pack.json").write_text(pack_out, encoding="utf-8")
    print(f"SUCCESS: {mod} ({mod.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
