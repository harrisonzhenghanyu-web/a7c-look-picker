/* Parsing of the manifest the on-camera loader writes.
 *
 * The loader (src/v3_loader.c) and the host tool (tools/v3_package.py
 * manifest) both emit the same text:
 *
 *   ZV3 1 18 cf68f2d0
 *   0 zv1m2-st ST 标准
 *   1 zv1m2-pt PT 人像
 *   ...
 *
 * The first line is: magic, format version, look count, content fingerprint.
 * All four fields are present, in that order.
 *
 * This lives in a header so the camera overlay and the host unit test parse
 * the manifest with exactly the same code. The parser used to live inside
 * look_ui.c, where no host test could reach it: the overlay read the
 * version as the count, drew a single row, and the 87 menu tests did not
 * notice because they never touched the manifest.
 *
 * Freestanding: stddef + string.h only, no libc calls beyond memcpy.
 */
#ifndef A7C_MANIFEST_PARSE_H
#define A7C_MANIFEST_PARSE_H

#include <stddef.h>
#include <string.h>

/* Truncate to at most max bytes without splitting a UTF-8 sequence.
 *
 * The old version looked at the byte *after* the cut, so it dropped a
 * continuation byte but kept the lead byte of a character that was cut in
 * half: the panel then showed a broken character. Walk back over the
 * continuation bytes of the cut character and drop its lead byte as well. */
static inline void manifest_utf8_clip(char *dst, size_t cap, const char *src,
                                       size_t max)
{
    size_t len = 0, n;
    while (src[len]) len++;
    n = (max < len) ? max : len;
    if (n < len) {
        while (n > 0 && ((unsigned char)src[n - 1] & 0xc0) == 0x80) n--;
        if (n > 0 && ((unsigned char)src[n - 1] & 0xc0) == 0xc0) n--;
    }
    if (n >= cap) n = cap - 1;
    memcpy(dst, src, n);
    dst[n] = 0;
}

/* Hand written number parsers. sscanf() would drag in
 * __isoc99_sscanf@GLIBC_2.7 and the camera's libc only needs GLIBC_2.4. */
static inline int manifest_parse_dec(const char **p, unsigned long *out)
{
    unsigned long v = 0;
    int any = 0;
    while (**p >= '0' && **p <= '9') {
        v = v * 10u + (unsigned long)(**p - '0');
        (*p)++;
        any = 1;
    }
    *out = v;
    return any;
}

static inline int manifest_parse_hex(const char **p, unsigned long *out)
{
    unsigned long v = 0;
    int any = 0;
    for (;;) {
        char c = **p;
        int d;
        if (c >= '0' && c <= '9') d = c - '0';
        else if (c >= 'a' && c <= 'f') d = c - 'a' + 10;
        else if (c >= 'A' && c <= 'F') d = c - 'A' + 10;
        else break;
        v = v * 16u + (unsigned long)d;
        (*p)++;
        any = 1;
    }
    *out = v;
    return any;
}

/* First line: "ZV3 <version> <count> <digest8>".
 *
 * Returns 1 and fills count/digest when the line is well formed. The version
 * field is consumed and discarded: the count is the *third* field, so a
 * parser that stops after the version reads 1 as the count. */
static inline int manifest_parse_header(const char *line, unsigned long *count,
                                        unsigned long *digest)
{
    const char *q = line;
    unsigned long version = 0;
    if (q[0] != 'Z' || q[1] != 'V' || q[2] != '3') return 0;
    q += 3;
    while (*q == ' ') q++;
    if (!manifest_parse_dec(&q, &version)) return 0;
    while (*q == ' ') q++;
    if (!manifest_parse_dec(&q, count)) return 0;
    while (*q == ' ') q++;
    manifest_parse_hex(&q, digest);
    return 1;
}

/* One look line: "<index> <id> <display name>".
 *
 * The display name runs to the end of the line and may contain spaces
 * ("ST 标准"); the id stops at the first space. The name falls back to the
 * id when the package carries no display name. */
static inline int manifest_parse_row(const char *line, unsigned long max_index,
                                     unsigned long *index, char *id, size_t id_cap,
                                     char *name, size_t name_cap)
{
    const char *q = line;
    unsigned long idx = 0;
    char idbuf[64], namebuf[128];
    size_t i = 0, j = 0;
    idbuf[0] = namebuf[0] = 0;
    if (!manifest_parse_dec(&q, &idx)) return 0;
    if (idx >= max_index) return 0;
    while (*q == ' ') q++;
    while (*q && *q != ' ' && *q != '\n' && i < sizeof idbuf - 1) idbuf[i++] = *q++;
    idbuf[i] = 0;
    while (*q == ' ') q++;
    while (*q && *q != '\n' && j < sizeof namebuf - 1) namebuf[j++] = *q++;
    namebuf[j] = 0;
    if (i == 0) return 0;
    *index = idx;
    manifest_utf8_clip(id, id_cap, idbuf, id_cap - 1);
    manifest_utf8_clip(name, name_cap, j > 0 ? namebuf : idbuf, name_cap - 1);
    return 1;
}

#endif /* A7C_MANIFEST_PARSE_H */
