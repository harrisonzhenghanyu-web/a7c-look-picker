/* tests/test_pkg_digest.c - host test for the ZVLOOK01 package digest.
 *
 * Two things are pinned here:
 *   1. the file CRC32 of a package is a layout seal (it only depends on the
 *      header), so it cannot be used as a package identity;
 *   2. the content fingerprint that the loader hands to the kernel does
 *      depend on the curves, and the camera side and the host side compute
 *      it from the same source (src/pkg_digest.h).
 *
 * Build: gcc -std=c11 -Wall -Wextra -Werror -o test_pkg_digest \
 *              tests/test_pkg_digest.c
 * Run:   ./test_pkg_digest [package.bin]
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "../src/pkg_digest.h"

static int checks;
static int failures;

#define CHECK(cond, what)                                                     \
    do {                                                                      \
        checks++;                                                             \
        if (!(cond)) {                                                        \
            failures++;                                                       \
            printf("FAIL  %s\n", (what));                                    \
        }                                                                     \
    } while (0)

/* Build a valid v1 package with the given record count.  Every record gets
 * its own CRC field, exactly like the upstream packer writes them. */
static unsigned char *make_pkg(unsigned count, unsigned char fill)
{
    unsigned size = ZVC_PKG_HDR_SIZE + count * ZVC_PKG_REC_SIZE + 4u;
    unsigned char *buf = (unsigned char *)calloc(1, size);
    unsigned i;
    if (!buf) {
        fprintf(stderr, "out of memory\n");
        exit(2);
    }
    memcpy(buf, "ZVLOOK01", 8);
    buf[8] = 1; buf[9] = 0; buf[10] = 0; buf[11] = 0;   /* version 1 */
    buf[12] = (unsigned char)count;                     /* count */
    buf[16] = (unsigned char)(ZVC_PKG_REC_SIZE & 0xff);  /* record size */
    buf[17] = (unsigned char)(ZVC_PKG_REC_SIZE >> 8);
    for (i = 0; i < count; i++) {
        unsigned char *rec = buf + ZVC_PKG_HDR_SIZE + i * ZVC_PKG_REC_SIZE;
        uint32_t crc;
        memcpy(rec, "look-test", 9);
        memset(rec + 132, (int)fill + (int)i, 16);      /* the payload */
        crc = zvc_crc32_buf(rec, ZVC_PKG_REC_SIZE - 4u);
        rec[ZVC_PKG_REC_SIZE - 4] = (unsigned char)(crc & 0xffu);
        rec[ZVC_PKG_REC_SIZE - 3] = (unsigned char)((crc >> 8) & 0xffu);
        rec[ZVC_PKG_REC_SIZE - 2] = (unsigned char)((crc >> 16) & 0xffu);
        rec[ZVC_PKG_REC_SIZE - 1] = (unsigned char)((crc >> 24) & 0xffu);
    }
    {
        uint32_t crc = zvc_crc32_buf(buf, size - 4u);
        buf[size - 4] = (unsigned char)(crc & 0xffu);
        buf[size - 3] = (unsigned char)((crc >> 8) & 0xffu);
        buf[size - 2] = (unsigned char)((crc >> 16) & 0xffu);
        buf[size - 1] = (unsigned char)((crc >> 24) & 0xffu);
    }
    return buf;
}

int main(int argc, char **argv)
{
    unsigned char *a, *b;
    uint32_t crc_a, crc_b, fp_a, fp_b;
    FILE *f;
    long size;

    /* 1. the standard CRC-32 check vector */
    CHECK(zvc_crc32_buf((const unsigned char *)"123456789", 9) == 0xcbf43926u,
          "CRC-32 check vector 0xcbf43926");

    /* 2. the file CRC is a layout seal: two packages with the same header
     *    but different payloads carry the same file CRC ... */
    a = make_pkg(12, 0x10);
    b = make_pkg(12, 0x40);
    crc_a = zvc_crc32_buf(a, ZVC_PKG_HDR_SIZE + 12u * ZVC_PKG_REC_SIZE);
    crc_b = zvc_crc32_buf(b, ZVC_PKG_HDR_SIZE + 12u * ZVC_PKG_REC_SIZE);
    CHECK(crc_a == crc_b, "same header -> same file CRC");
    CHECK(crc_a == 0xf53dfec8u, "12-look v1 file CRC is the layout constant");
    /* ... while the fingerprint does separate them */
    fp_a = zvc_pkg_fingerprint(a, 12);
    fp_b = zvc_pkg_fingerprint(b, 12);
    CHECK(fp_a != fp_b, "different payloads -> different fingerprint");

    /* 3. a different record count gives a different layout constant */
    {
        unsigned char *c = make_pkg(18, 0x10);
        uint32_t crc_c = zvc_crc32_buf(c, ZVC_PKG_HDR_SIZE + 18u * ZVC_PKG_REC_SIZE);
        CHECK(crc_c == 0x5c6715ffu, "18-look v1 file CRC is the layout constant");
        free(c);
    }

    /* 4. the shipped package: file CRC is the known layout constant and the
     *    fingerprint is the reviewed value */
    if (argc > 1) {
        f = fopen(argv[1], "rb");
        CHECK(f != NULL, "package file opens");
        if (f) {
            unsigned char *p;
            fseek(f, 0, SEEK_END);
            size = ftell(f);
            fseek(f, 0, SEEK_SET);
            p = (unsigned char *)malloc((size_t)size);
            CHECK(p != NULL, "package file allocates");
            if (p && size > 0) {
                uint32_t count, file_crc, fp;
                size_t got = fread(p, 1, (size_t)size, f);
                CHECK(got == (size_t)size, "package file reads fully");
                count = (uint32_t)p[12] | ((uint32_t)p[13] << 8) |
                        ((uint32_t)p[14] << 16) | ((uint32_t)p[15] << 24);
                file_crc = zvc_crc32_buf(p, (uint32_t)size - 4u);
                fp = zvc_pkg_fingerprint(p, count);
                printf("package %s: count=%u file_crc=0x%08x fingerprint=0x%08x\n",
                       argv[1], count, file_crc, fp);
                CHECK(file_crc == 0x5c6715ffu || file_crc == 0xf53dfec8u ||
                      file_crc == 0x92196c02u || file_crc == 0xf8632846u ||
                      file_crc == 0x6ac5fd22u,
                      "file CRC is one of the known layout constants");
                if (argc > 2) {
                    unsigned want = 0;
                    sscanf(argv[2], "%x", &want);
                    CHECK(fp == want, "fingerprint matches the expected value");
                }
                free(p);
            }
            fclose(f);
        }
    }

    printf("%d checks, %d failures\n", checks, failures);
    return failures ? 1 : 0;
}
