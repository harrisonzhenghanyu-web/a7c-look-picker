/* zvc_v3_loader - on-camera runtime loader for external look packages.
 *
 * V2 shipped the whole 18-look catalogue inside a generated ELF
 * (zvc_all_sel1.elf): changing one look meant rebuilding that ELF, pushing it
 * to the camera and cold booting. V3 keeps the curves out of the program. The
 * loader reads a ZVLOOK01 package from flash, validates it, and pushes the
 * slots into the kernel module with the same FD_LOAD / FD_CATALOG protocol
 * the old ELF used.
 *
 * Freestanding on purpose: no libc, no interpreter, raw syscalls only. The
 * kernel treats write(0x7E5C, ...) as a module command, so the argument
 * registers carry the payload.
 *
 * Protocol (verified against the upstream module source):
 *   FD_CATALOG(0, count)          begin staging that many slots
 *   FD_LOAD(&packet, 2048)        one packet per slot, slot_idx = 0..count-1
 *   FD_CATALOG(digest, 0x100)     commit (digest = content fingerprint,
 *                                     not the file CRC: see pkg_digest.h)
 *   FD_APPLY(packed, sel)         select a slot (sel 0 = look off)
 *
 * Kernel packet layout (2048 B):
 *   [0:4]     slot_idx (0 based)
 *   [4:8]     grid_enabled
 *   [8:26]    matrix int16[9]
 *   [26:42]   coef int16[8]
 *   [42:44]   pad (zero)
 *   [44:428]  gamma96 u32[96]
 *   [428:2048] grid1620 u32[405]
 */
#include <stdint.h>

#include "pkg_digest.h"

#define FD_LOAD    0x7E5Cu
#define FD_APPLY   0x7E5Du
#define FD_CATALOG 0x7E5Eu

#define CAT_COMMIT 0x100u
#define CAT_ABORT  0x101u

#define SYS_EXIT  1
#define SYS_READ  3
#define SYS_WRITE 4
#define SYS_OPEN  5
#define SYS_CLOSE 6

#define REC_SIZE   ZVC_PKG_REC_SIZE
#define HDR_SIZE   ZVC_PKG_HDR_SIZE
#define PKT_SIZE   2048u
#define MAX_SLOTS  ZVC_PKG_MAX_SLOTS
#define MAX_FILE   (HDR_SIZE + MAX_SLOTS * REC_SIZE + 4u)

#define ACTIVE_PATH "/setting/zvc/active"
#define MANIFEST_PATH "/tmp_bt/a7c-v3/manifest.txt"
#define MANIFEST_ALT  "/tmp_bt/manifest-v3.txt"
#define MANIFEST_KEEP "/setting/zvc/look-manifest.txt"
#define LOG_PATH      "/setting/zvc/load.log"

#define O_RDONLY 0
#define O_WRONLY_CREAT_APPEND 0x441

static uint8_t filebuf[MAX_FILE + 8];
static uint8_t packet[PKT_SIZE];
static char manifest[4096];
static char logline[256];

static long sc6(long n, long a, long b, long c, long d, long e, long f) {
    register long r7 __asm__("r7") = n;
    register long r0 __asm__("r0") = a;
    register long r1 __asm__("r1") = b;
    register long r2 __asm__("r2") = c;
    register long r3 __asm__("r3") = d;
    register long r4 __asm__("r4") = e;
    register long r5 __asm__("r5") = f;
    __asm__ volatile("svc #0" : "+r"(r0)
                     : "r"(r7), "r"(r1), "r"(r2), "r"(r3), "r"(r4), "r"(r5)
                     : "memory");
    return r0;
}

void *memset(void *dst, int c, unsigned long n);
void *memcpy(void *dst, const void *src, unsigned long n);

void *memset(void *dst, int c, unsigned long n) {
    unsigned char *d = (unsigned char *)dst;
    while (n--) *d++ = (unsigned char)c;
    return dst;
}

void *memcpy(void *dst, const void *src, unsigned long n) {
    unsigned char *d = (unsigned char *)dst;
    const unsigned char *s = (const unsigned char *)src;
    while (n--) *d++ = *s++;
    return dst;
}

static uint32_t crc32_buf(const uint8_t *p, uint32_t n) {
    return zvc_crc32_buf(p, n);
}

static uint32_t le32(const uint8_t *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) |
           ((uint32_t)p[3] << 24);
}

static int16_t le16s(const uint8_t *p) {
    return (int16_t)((uint16_t)p[0] | ((uint16_t)p[1] << 8));
}

static void out_s(const char *s) {
    long n = 0;
    while (s[n]) n++;
    sc6(SYS_WRITE, 1, (long)s, n, 0, 0, 0);
}

static void out_hex(uint32_t v) {
    char b[11];
    b[0] = 0x30;
    b[1] = 0x78;
    for (int i = 0; i < 8; i++) {
        uint32_t d = (v >> (28 - i * 4)) & 0xfu;
        b[2 + i] = (char)(d < 10 ? (0x30 + d) : (0x61 + d - 10));
    }
    sc6(SYS_WRITE, 1, (long)b, 10, 0, 0, 0);
}

static int read_file(const char *path, uint8_t *buf, int cap) {
    long fd = sc6(SYS_OPEN, (long)path, O_RDONLY, 0, 0, 0, 0);
    if (fd < 0) return -1;
    int total = 0;
    while (total < cap) {
        long r = sc6(SYS_READ, fd, (long)(buf + total), (long)(cap - total), 0, 0, 0);
        if (r == -4) continue;          /* EINTR */
        if (r <= 0) break;
        total += (int)r;
    }
    sc6(SYS_CLOSE, fd, 0, 0, 0, 0, 0);
    return total;
}

static int write_file(const char *path, const char *data, int len, int append) {
    long flags = append ? (long)O_WRONLY_CREAT_APPEND : 0x241L; /* WRONLY|CREAT|TRUNC */
    long fd = sc6(SYS_OPEN, (long)path, flags, 0644, 0, 0, 0);
    if (fd < 0) return -1;
    long done = 0;
    while (done < len) {
        long r = sc6(SYS_WRITE, fd, (long)(data + done), (long)(len - done), 0, 0, 0);
        if (r <= 0) break;
        done += r;
    }
    sc6(SYS_CLOSE, fd, 0, 0, 0, 0, 0);
    return (int)done;
}

/* --- tiny string helpers ---------------------------------------------- */

static int mlen(const char *s) {
    int n = 0;
    while (s[n]) n++;
    return n;
}

static void mcat(char *dst, int cap, const char *src) {
    int d = mlen(dst);
    while (*src && d < cap - 1) dst[d++] = *src++;
    dst[d] = 0;
}

/* Decimal output without any division: the Cortex-A5 has no divide
 * instruction and this binary links without libgcc, so the compiler helper
 * (__aeabi_uidivmod) would not be available. */
static const unsigned int POW10[10] = {
    1u, 10u, 100u, 1000u, 10000u,
    100000u, 1000000u, 10000000u, 100000000u, 1000000000u
};

static void mcat_uint(char *dst, int cap, unsigned int v) {
    int d = mlen(dst);
    int i = 9;
    int started = 0;
    while (i > 0 && v < POW10[i]) i--;
    for (; i >= 0; i--) {
        unsigned int q = 0;
        while (v >= POW10[i]) {
            v -= POW10[i];
            q++;
        }
        if (q || started || i == 0) {
            if (d < cap - 1) dst[d++] = (char)(0x30 + q);
            started = 1;
        }
    }
    dst[d] = 0;
}

static void mcat_int(char *dst, int cap, long v) {
    int d = mlen(dst);
    int neg = v < 0;
    unsigned int u = neg ? (unsigned int)(-(v + 1)) + 1u : (unsigned int)v;
    if (neg && d < cap - 1) dst[d++] = 0x2d;
    mcat_uint(dst, cap, u);
}

static void mcat_hex8(char *dst, int cap, uint32_t v) {
    static const char hex[] = "0123456789abcdef";
    int d = mlen(dst);
    for (int i = 7; i >= 0 && d < cap - 1; i--) dst[d++] = hex[(v >> (i * 4)) & 0xfu];
    dst[d] = 0;
}

/* Copy a NUL terminated field out of the package record. */
static int field(const uint8_t *rec, uint32_t off, uint32_t len, char *dst, int cap) {
    int n = 0;
    uint32_t i;
    for (i = 0; i < len && rec[off + i]; i++) {
        if (n < cap - 1) dst[n++] = (char)rec[off + i];
    }
    dst[n] = 0;
    return n;
}

/* --- package validation ------------------------------------------------ */

static int validate(const uint8_t *buf, int size, uint32_t *count_out,
                    uint32_t *file_crc_out, uint32_t *fingerprint_out) {
    if (size < (int)(HDR_SIZE + REC_SIZE + 4)) return 1;
    if (buf[0] != 0x5a || buf[1] != 0x56 || buf[2] != 0x4c || buf[3] != 0x4f ||
        buf[4] != 0x4f || buf[5] != 0x4b || buf[6] != 0x30 || buf[7] != 0x31) return 2;
    uint32_t version = le32(buf + 8);
    uint32_t count = le32(buf + 12);
    uint32_t stride = le32(buf + 16);
    if (version != 1) return 3;
    if (count < 1 || count > MAX_SLOTS) return 4;
    /* coef24 bundles (stride 2204) are not accepted by the v1 kernel */
    if (stride != REC_SIZE) return 5;
    if ((uint32_t)size != HDR_SIZE + count * stride + 4u) return 6;
    uint32_t stored = le32(buf + size - 4);
    uint32_t calc = crc32_buf(buf, (uint32_t)size - 4);
    if (stored != calc) return 7;

    for (uint32_t i = 0; i < count; i++) {
        const uint8_t *rec = buf + HDR_SIZE + i * stride;
        uint32_t rec_stored = le32(rec + REC_SIZE - 4);
        if (crc32_buf(rec, REC_SIZE - 4) != rec_stored) return 8;
        uint32_t flags = le32(rec + 100);
        if (flags > 3u || rec[130] || rec[131]) return 9;
        if (!rec[0]) return 10;                       /* empty look id */
        for (int j = 0; j < 9; j++) {
            int16_t m = le16s(rec + 112 + 2 * j);
            if (m < -4096 || m > 4096) return 11;
        }
        for (int j = 0; j < 8; j++) {
            int16_t c = le16s(rec + 132 + 2 * j);
            int lo = (j < 4) ? -256 : 0;
            if (c < lo || c > 255) return 12;
        }
        uint32_t prev = 0;
        for (int j = 0; j < 96; j++) {
            uint32_t g = le32(rec + 148 + 4 * j);
            if (g > 1023 || (j && g < prev)) return 13;
            prev = g;
        }
        for (int j = 0; j < 405; j++) {
            if (le32(rec + 532 + 4 * j) & ~0x007f7f7fu) return 14;
        }
    }
    *count_out = count;
    *file_crc_out = calc;
    *fingerprint_out = zvc_pkg_fingerprint(buf, count);
    return 0;
}

/* Build the 2048-byte kernel packet for one slot. */
static void build_packet(const uint8_t *rec, uint32_t slot) {
    uint32_t flags = le32(rec + 100);
    memset(packet, 0, PKT_SIZE);
    packet[0] = (uint8_t)slot;
    packet[1] = (uint8_t)(slot >> 8);
    packet[2] = (uint8_t)(slot >> 16);
    packet[3] = (uint8_t)(slot >> 24);
    packet[4] = (uint8_t)(flags & 1u);
    memcpy(packet + 8, rec + 112, 18);              /* matrix */
    memcpy(packet + 26, rec + 132, 16);             /* coef */
    memcpy(packet + 44, rec + 148, 384);            /* gamma96 */
    memcpy(packet + 428, rec + 532, 1620);          /* grid1620 */
}

static void write_manifest(uint32_t count, uint32_t digest, const uint8_t *buf) {
    manifest[0] = 0;
    mcat(manifest, (int)sizeof manifest, "ZV3 1 ");
    mcat_int(manifest, (int)sizeof manifest, (long)count);
    mcat(manifest, (int)sizeof manifest, " ");
    mcat_hex8(manifest, (int)sizeof manifest, digest);
    mcat(manifest, (int)sizeof manifest, "\n");
    for (uint32_t i = 0; i < count; i++) {
        const uint8_t *rec = buf + HDR_SIZE + i * REC_SIZE;
        char id[40], name[72];
        field(rec, 0, 32, id, (int)sizeof id);
        field(rec, 32, 64, name, (int)sizeof name);
        mcat_int(manifest, (int)sizeof manifest, (long)i);
        mcat(manifest, (int)sizeof manifest, " ");
        mcat(manifest, (int)sizeof manifest, id);
        mcat(manifest, (int)sizeof manifest, " ");
        mcat(manifest, (int)sizeof manifest, name);
        mcat(manifest, (int)sizeof manifest, "\n");
    }
    write_file(MANIFEST_PATH, manifest, mlen(manifest), 0);
    write_file(MANIFEST_ALT, manifest, mlen(manifest), 0);
    write_file(MANIFEST_KEEP, manifest, mlen(manifest), 0);
}

static void log_result(const char *path, uint32_t count, uint32_t digest,
                     uint32_t file_crc, int rc) {
    logline[0] = 0;
    mcat(logline, (int)sizeof logline, "v3 pkg=");
    mcat(logline, (int)sizeof logline, path);
    mcat(logline, (int)sizeof logline, " count=");
    mcat_int(logline, (int)sizeof logline, (long)count);
    mcat(logline, (int)sizeof logline, " digest=");
    mcat_hex8(logline, (int)sizeof logline, digest);
    mcat(logline, (int)sizeof logline, " fcrc=");
    mcat_hex8(logline, (int)sizeof logline, file_crc);
    mcat(logline, (int)sizeof logline, " rc=");
    mcat_int(logline, (int)sizeof logline, (long)rc);
    mcat(logline, (int)sizeof logline, "\n");
    write_file(LOG_PATH, logline, mlen(logline), 1);
}

int v3_main(unsigned long *sp);

int v3_main(unsigned long *sp) {
    int argc = (int)sp[0];
    char **argv = (char **)(sp + 1);
    char path[256];
    int size, rc, i;
    uint32_t count = 0, digest = 0, file_crc = 0;

    if (argc > 1) {
        i = 0;
        while (argv[1][i] && i < (int)sizeof path - 1) {
            path[i] = argv[1][i];
            i++;
        }
        path[i] = 0;
    } else {
        int n = read_file(ACTIVE_PATH, (uint8_t *)path, (int)sizeof path - 1);
        if (n <= 0) {
            out_s("v3: no package path given and no active package\n");
            return 2;
        }
        path[n] = 0;
        while (n > 0 && (path[n - 1] == 10 || path[n - 1] == 13)) path[--n] = 0;
    }

    size = read_file(path, filebuf, (int)sizeof filebuf);
    if (size <= 0) {
        out_s("v3: cannot read package\n");
        log_result(path, 0, 0, 0, 1);
        return 3;
    }

    rc = validate(filebuf, size, &count, &file_crc, &digest);
    if (rc) {
        out_s("v3: invalid package (code ");
        out_hex((uint32_t)rc);
        out_s(")\n");
        log_result(path, 0, 0, 0, (int)rc);
        return 4;
    }

    /* begin staging */
    if (sc6(SYS_WRITE, FD_CATALOG, 0, (long)count, 0, 0, 0)) {
        out_s("v3: catalog is sealed or busy; cold boot required\n");
        log_result(path, count, digest, file_crc, 5);
        return 5;
    }
    for (uint32_t s = 0; s < count; s++) {
        build_packet(filebuf + HDR_SIZE + s * REC_SIZE, s);
        if (sc6(SYS_WRITE, FD_LOAD, (long)packet, (long)PKT_SIZE, 0, 0, 0)) {
            out_s("v3: slot load failed\n");
            sc6(SYS_WRITE, FD_CATALOG, 0, (long)CAT_ABORT, 0, 0, 0);
            log_result(path, count, digest, file_crc, 6);
            return 6;
        }
    }
    if (sc6(SYS_WRITE, FD_CATALOG, (long)digest, (long)CAT_COMMIT, 0, 0, 0)) {
        out_s("v3: commit failed\n");
        log_result(path, count, digest, file_crc, 7);
        return 7;
    }

    /* leave the look switched off, like zvc_sel0.elf used to */
    sc6(SYS_WRITE, FD_APPLY,
        (long)(9u | (9u << 5) | (9u << 10) | (9u << 15) | (0u << 20) | (10u << 24)),
        0, 0, 0, 0);

    write_manifest(count, digest, filebuf);
    log_result(path, count, digest, file_crc, 0);
    out_s("v3: loaded ");
    out_hex(count);
    out_s(" looks\n");
    return 0;
}

/* The camera shell waits for the loader to terminate. Spinning here would
 * wedge every caller: the boot script never reaches its next step and an
 * interactive shell blocks forever. Leave through the kernel instead so the
 * caller gets the real return code. */
__attribute__((naked, noreturn)) void _start(void) {
    __asm__ volatile(
        "mov r0, sp\n"
        "bl  v3_main\n"
        "mov r7, #1\n"          /* SYS_exit */
        "svc #0\n"
        "b   .\n");
}
