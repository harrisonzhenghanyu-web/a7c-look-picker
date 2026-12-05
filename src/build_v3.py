#!/usr/bin/env python3
"""Build every V3 artifact from source.

Outputs (build/ then copied to dist/):
    a7c-look-v3.so      the overlay: rail UI, look list, strength control
    payload.bin         416 B RAM loader stub that dlopens the overlay
    req-*.req           check / install / remove requests for the guard
    a7c-look-guard.elf  the injector that patches im.elf
    zvc_v3_loader       the on-camera runtime loader for external packages

Environment:
    A6400_REPO   clone of https://github.com/PCIEARIA/A6400-Extra-Menu
                 (needs camera/: native_ui_load_payload.c, native_ui_load_guard.c,
                  native_start.S, native_ui_trampoline.S, native_ui_payload.ld)
    A7C_ROOT     directory holding arm-toolchain/ and a7c-live-libs/
                 (libc-2.11.2.so, libdl-2.11.2.so taken from the firmware)
"""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent
ROOT = SRC_DIR.parent

A6400 = Path(os.environ.get(
    "A6400_REPO",
    r"C:\Users\z\Documents\ChatGPT\A7C刷机\source-archive\A6400-Extra-Menu-main"))
CAM = Path(os.environ.get(
    "A7C_ROOT", r"C:\Users\z\Documents\ChatGPT\A7C刷机"))
REPO = A6400 / "camera"
LIBS = CAM / "a7c-live-libs"
OUT = ROOT / "build"
DIST = ROOT / "dist"

MODULE = "/tmp_bt/a7c-look-v3.so"
ENTRY = "a7c_look_attach_v1"

CC = next((CAM / "arm-toolchain").rglob("arm-none-linux-gnueabihf-gcc.exe"), None)
LIBGCC = next((CAM / "arm-toolchain").rglob("libgcc.a"), None)

# Cortex-A5, VFPv3-D16, hard float, no NEON. -Os because /tmp_bt is only 4 MB
# and the payload has to fit a 2296-byte code cave.
COMMON = ["-mcpu=cortex-a5", "-mfpu=vfpv3-d16", "-mfloat-abi=hard", "-Os",
          "-Wall", "-Wextra", "-Werror", "-fno-stack-protector",
          "-fno-unwind-tables", "-fno-asynchronous-unwind-tables",
          "-ffunction-sections", "-fdata-sections",
          "-U_FORTIFY_SOURCE", "-D_FORTIFY_SOURCE=0"]


def run(args):
    cmd = [str(a) for a in args]
    print("+", " ".join(Path(cmd[0]).name if i == 0 else c for i, c in enumerate(cmd)))
    subprocess.run(cmd, cwd=SRC_DIR, check=True)


def out(name: str) -> Path:
    OUT.mkdir(exist_ok=True)
    return OUT / name


def main() -> int:
    if not CC:
        print("toolchain missing under", CAM / "arm-toolchain")
        return 1
    for need in ("native_ui_load_payload.c", "native_ui_load_guard.c",
                 "native_start.S", "native_ui_trampoline.S", "native_ui_payload.ld"):
        if not (REPO / need).exists():
            print("missing %s (set A6400_REPO)" % need)
            return 1
    BIN = CC.parent

    compat = out("camera_headers.h")
    compat.write_text("#define _DEFAULT_SOURCE 1\n#include <features.h>\n", encoding="ascii")

    print("[1/5] overlay shared object")
    objs = []
    for name in ("look_menu", "look_ui"):
        obj = out(name + ".o")
        run([CC, *COMMON, "-std=c11", "-include", compat, "-mthumb", "-fPIC",
             "-I", SRC_DIR, "-c", SRC_DIR / (name + ".c"), "-o", obj])
        objs.append(obj)
    so = out("a7c-look-v3.so")
    run([CC, "-mfloat-abi=hard", "-nostdlib", "-shared",
         "-Wl,--no-undefined,--gc-sections", *objs, "-Wl,--no-as-needed",
         LIBS / "libdl-2.11.2.so", LIBS / "libc-2.11.2.so", LIBGCC, "-o", so])

    # The camera runs libc 2.11.2. Anything newer links and reports success,
    # then dies at load time with "symbol not found".
    readelf = BIN / "arm-none-linux-gnueabihf-readelf.exe"
    ver = subprocess.run([str(readelf), "-lWdV", str(so)],
                         check=True, stdout=subprocess.PIPE).stdout.decode()
    versions = re.findall(r"Name: GLIBC_([0-9.]+)", ver)
    bad = [v for v in versions if tuple(map(int, v.split("."))) > (2, 11, 2)]
    if bad:
        raise SystemExit("unsupported glibc deps %s" % bad)

    strip = BIN / "arm-none-linux-gnueabihf-strip.exe"
    shutil.copyfile(so, out("a7c-look-v3.unstripped.so"))
    run([strip, "--strip-unneeded", so])

    print("[2/5] loader payload")
    payload_src = out("native_ui_load_payload_v3.c")
    text = (REPO / "native_ui_load_payload.c").read_text()
    text = text.replace('"a6400_ui_attach_v1"', '"%s"' % ENTRY)
    payload_src.write_text(text)
    payload_obj = out("payload_c.o")
    run([CC, *COMMON, "-mthumb", "-fPIC", "-nostdlib", "-ffreestanding",
         "-fno-builtin", "-fomit-frame-pointer",
         '-DA6400_UI_MODULE_PATH="%s"' % MODULE, "-c", payload_src, "-o", payload_obj])
    payload_elf = out("payload.elf")
    run([CC, *COMMON, "-mthumb", "-nostdlib", "-static", "-no-pie", "-fno-pie",
         "-Wl,-T,%s" % (REPO / "native_ui_payload.ld"), "-e", "a6400_entry",
         "-Wl,--build-id=none", payload_obj, REPO / "native_ui_trampoline.S",
         "-o", payload_elf])
    payload_bin = out("payload.bin")
    run([BIN / "arm-none-linux-gnueabihf-objcopy.exe", "-O", "binary", "-j", ".text",
         payload_elf, payload_bin])
    if payload_bin.stat().st_size > 2296:
        raise SystemExit("payload too large")

    print("[3/5] request files")
    run([sys.executable, ROOT / "tools" / "make_request.py", payload_bin, out("req")])

    print("[4/5] guard injector")
    guard_obj = out("guard.o")
    run([CC, *COMMON, "-marm", "-fPIE", "-c", REPO / "native_ui_load_guard.c",
         "-o", guard_obj])
    start_obj = out("start.o")
    run([CC, *COMMON, "-marm", "-c", REPO / "native_start.S", "-o", start_obj])
    guard = out("a7c-look-guard.elf")
    run([CC, "-mfloat-abi=hard", "-nostdlib", "-pie",
         "-Wl,--gc-sections,-s,-e,_start,-z,now,--dynamic-linker=/lib/ld-linux.so.3,--allow-shlib-undefined",
         start_obj, guard_obj, "-Wl,--no-as-needed", LIBS / "libc-2.11.2.so",
         LIBGCC, "-o", guard])

    print("[5/5] on-camera runtime loader")
    loader = out("zvc_v3_loader.elf")
    # No libc and no libgcc: the loader avoids integer division so it
    # never needs the Cortex-A5 software divide helpers.
    run([CC, "-mcpu=cortex-a5", "-mfpu=vfpv3-d16", "-mfloat-abi=hard", "-Os",
         "-Wall", "-Wextra", "-ffreestanding", "-fno-builtin",
         "-fno-stack-protector", "-fno-unwind-tables",
         "-fno-asynchronous-unwind-tables", "-marm", "-nostdlib", "-static",
         "-Wl,-e,_start,--build-id=none", SRC_DIR / "v3_loader.c", "-o", loader])

    print("\nSUMMARY")
    DIST.mkdir(exist_ok=True)
    for path in (so, payload_bin, guard, loader, out("req-check.req"),
                 out("req-install.req"), out("req-remove.req")):
        data = path.read_bytes()
        target = DIST / path.name
        shutil.copyfile(path, target)
        print("%-22s %7d  %s" % (path.name, len(data),
                                 hashlib.sha256(data).hexdigest()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
