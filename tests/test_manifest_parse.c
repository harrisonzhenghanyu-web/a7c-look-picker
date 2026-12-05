/* Host test for the manifest parser.
 *
 * The overlay used to parse the manifest on its own, inside look_ui.c, and
 * it read the format version as the look count: the header
 *
 *     ZV3 1 18 cf68f2d0
 *
 * has four fields (magic, version, count, fingerprint), but the parser
 * stopped after the version and took 1 for the count. The picker then drew
 * a single row and the other 17 looks of the package stayed invisible.
 * No host test caught it: the parser lived inside the overlay, so the test
 * suite (which only reaches look_menu.c) never saw it.
 *
 * This test builds the manifest the way the on-camera loader
 * (src/v3_loader.c) builds it from a real package and parses it with the
 * same header the overlay uses, so the two cannot drift apart again.
 *
 * Build and run:
 *     gcc -std=c11 -Wall -Wextra -Werror -o test_manifest_parse \
 *         tests/test_manifest_parse.c
 *     ./test_manifest_parse packages/default-18.bin
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "../src/manifest_parse.h"
#include "../src/pkg_digest.h"

static int failures;
static int checks;

#define CHECK(cond, ...) do {                                              \
    checks++;                                                              \
    if (!(cond)) {                                                         \
        failures++;                                                        \
        printf("FAIL line %d: ", __LINE__);                                \
        printf(__VA_ARGS__);                                               \
        printf("\n");                                                      \
    }                                                                      \
} while (0)

static uint32_t le32(const uint8_t *p) {
    return (uint32_t)p[0] | ((uint32_t)p[1] << 8) | ((uint32_t)p[2] << 16) |
           ((uint32_t)p[3] << 24);
}

/* Copy a NUL terminated field out of a record, the way the loader's
 * field() does. */
static void field(const uint8_t *rec, uint32_t off, uint32_t len, char *dst,
                  size_t cap) {
    uint32_t i;
    size_t n = 0;
    for (i = 0; i < len && rec[off + i]; i++) {
        if (n < cap - 1) dst[n++] = (char)rec[off + i];
    }
    dst[n] = 0;
}

static void hex8(char *dst, uint32_t v) {
    static const char hex[] = "0123456789abcdef";
    int i;
    for (i = 0; i < 8; i++) dst[i] = hex[(v >> (28 - 4 * i)) & 0xfu];
    dst[8] = 0;
}

int main(int argc, char **argv) {
    unsigned long count = 0, digest = 0;
    unsigned long index = 0;
    char id[64], name[128];

    /* --- the header --------------------------------------------------- */
    /* The regression: the version must not be taken for the count. */
    CHECK(manifest_parse_header("ZV3 1 18 cf68f2d0", &count, &digest),
          "the real header must parse");
    CHECK(count == 18, "the count is the third field, got %lu", count);
    CHECK(digest == 0xcf68f2d0UL, "the fingerprint is the fourth field, got 0x%lx",
          digest);

    CHECK(manifest_parse_header("ZV3 2 6 0123abcd", &count, &digest),
          "another version must parse");
    CHECK(count == 6, "the count does not depend on the version, got %lu", count);
    CHECK(digest == 0x0123abcdUL, "fingerprint 0x%lx", digest);

    CHECK(!manifest_parse_header("ZV3 18", &count, &digest),
          "a header without a count must be rejected");
    CHECK(!manifest_parse_header("XX3 1 18 cf68f2d0", &count, &digest),
          "a foreign magic must be rejected");
    CHECK(!manifest_parse_header("", &count, &digest),
          "an empty line must be rejected");

    /* --- one row ------------------------------------------------------ */
    CHECK(manifest_parse_row("0 zv1m2-st ST \xe6\xa0\x87\xe5\x87\x86",
                             ZVC_PKG_MAX_SLOTS, &index, id, sizeof id,
                             name, sizeof name),
          "a row must parse");
    CHECK(index == 0, "the index is the first field, got %lu", index);
    CHECK(strcmp(id, "zv1m2-st") == 0, "the id is the second field, got '%s'", id);
    CHECK(strcmp(name, "ST \xe6\xa0\x87\xe5\x87\x86") == 0,
          "the display name keeps its spaces, got '%s'", name);

    CHECK(manifest_parse_row("17 GR_Negative GR \xe8\xb4\x9f\xe7\x89\x87",
                             ZVC_PKG_MAX_SLOTS, &index, id, sizeof id,
                             name, sizeof name),
          "the last row must parse");
    CHECK(index == 17, "index %lu", index);
    CHECK(strcmp(id, "GR_Negative") == 0, "id '%s'", id);

    /* A row without a display name falls back to the id. */
    CHECK(manifest_parse_row("3 only-an-id", ZVC_PKG_MAX_SLOTS, &index, id,
                             sizeof id, name, sizeof name),
          "a row without a name must parse");
    CHECK(strcmp(id, "only-an-id") == 0, "id '%s'", id);
    CHECK(strcmp(name, "only-an-id") == 0, "the name falls back to the id, got '%s'",
          name);

    /* An index past the package is refused. */
    CHECK(!manifest_parse_row("18 zv1m2-xx X", ZVC_PKG_MAX_SLOTS, &index, id,
                              sizeof id, name, sizeof name),
          "index 18 is out of range for 18 slots");
    CHECK(!manifest_parse_row("not-a-number id name", ZVC_PKG_MAX_SLOTS, &index,
                              id, sizeof id, name, sizeof name),
          "a row without an index must be refused");

    /* --- utf8 clipping ------------------------------------------------ */
    {
        char small[8];
        /* "ST \xe6\xa0\x87" is 5 bytes; clipping to 4 must drop the whole
         * three byte character instead of leaving half of it behind. */
        /* "ST \xe6\xa0\x87" is six bytes: S, T, space and a three byte
         * character. Cutting at 4 or at 5 must drop that character whole,"
         * never leave half of it behind. */
        manifest_utf8_clip(small, sizeof small, "ST \xe6\xa0\x87", 4);
        CHECK(strcmp(small, "ST ") == 0, "a clipped character must be dropped, got '%s'",
              small);
        manifest_utf8_clip(small, sizeof small, "ST \xe6\xa0\x87", 5);
        CHECK(strcmp(small, "ST ") == 0, "a half character must be dropped, got '%s'",
              small);
        manifest_utf8_clip(small, sizeof small, "ST \xe6\xa0\x87", 6);
        CHECK(strcmp(small, "ST \xe6\xa0\x87") == 0, "a whole character fits, got '%s'",
              small);
        manifest_utf8_clip(small, sizeof small, "ST \xe6\xa0\x87", 99);
        CHECK(strcmp(small, "ST \xe6\xa0\x87") == 0, "a short string fits, got '%s'",
              small);
    }
    /* --- the package and the manifest must agree ----------------------- */
    if (argc < 2) {
        printf("usage: %s <package.bin>\n", argv[0]);
        return 2;
    }
    {
        FILE *f = fopen(argv[1], "rb");
        uint8_t *buf;
        long size;
        uint32_t pkg_count, stride, i, rows = 0;
        char *text, *line, *next;
        size_t pos = 0;

        if (!f) {
            printf("cannot open %s\n", argv[1]);
            return 2;
        }
        fseek(f, 0, SEEK_END);
        size = ftell(f);
        fseek(f, 0, SEEK_SET);
        buf = malloc((size_t)size);
        if (!buf || fread(buf, 1, (size_t)size, f) != (size_t)size) {
            printf("cannot read %s\n", argv[1]);
            fclose(f);
            return 2;
        }
        fclose(f);

        CHECK(size > (long)(ZVC_PKG_HDR_SIZE + ZVC_PKG_REC_SIZE), "the package is too small");
        CHECK(memcmp(buf, "ZVLOOK01", 8) == 0, "the package magic");
        pkg_count = le32(buf + 12);
        stride = le32(buf + 16);
        CHECK(stride == ZVC_PKG_REC_SIZE, "the record size, got %u", stride);
        CHECK(pkg_count >= 1 && pkg_count <= ZVC_PKG_MAX_SLOTS,
              "the look count %u", pkg_count);

        /* build the manifest the way the loader builds it */
        text = malloc((size_t)pkg_count * 160u + 64u);
        if (!text) return 2;
        pos += (size_t)snprintf(text + pos, 64, "ZV3 1 %u ", pkg_count);
        {
            char hex[9];
            hex8(hex, zvc_pkg_fingerprint(buf, pkg_count));
            pos += (size_t)snprintf(text + pos, 32, "%s\n", hex);
        }
        for (i = 0; i < pkg_count; i++) {
            const uint8_t *rec = buf + ZVC_PKG_HDR_SIZE + i * stride;
            char rid[40], rname[72];
            field(rec, 0, 32, rid, sizeof rid);
            field(rec, 32, 64, rname, sizeof rname);
            pos += (size_t)snprintf(text + pos, 160, "%u %s %s\n", i, rid, rname);
        }

        /* and parse it back with the overlay's parser */
        line = text;
        CHECK(manifest_parse_header(line, &count, &digest),
              "the built header must parse");
        CHECK(count == pkg_count, "the built header counts %lu, the package has %u",
              count, pkg_count);
        CHECK(digest == zvc_pkg_fingerprint(buf, pkg_count),
              "the fingerprint in the header");

        next = strchr(line, '\n');
        CHECK(next != 0, "the header line must end");
        if (!next) {
            printf("%d checks, %d failures\n", checks, failures);
            return failures ? 1 : 0;
        }
        line = next + 1;
        for (i = 0; i < pkg_count; i++) {
            const uint8_t *rec = buf + ZVC_PKG_HDR_SIZE + i * stride;
            char rid[40], rname[72];
            field(rec, 0, 32, rid, sizeof rid);
            field(rec, 32, 64, rname, sizeof rname);
            next = strchr(line, '\n');
            if (next) *next = 0;
            CHECK(manifest_parse_row(line, ZVC_PKG_MAX_SLOTS, &index, id,
                                    sizeof id, name, sizeof name),
                  "row %u must parse", i);
            CHECK(index == i, "row %u has the index %lu", i, index);
            CHECK(strcmp(id, rid) == 0, "row %u id '%s' != '%s'", i, id, rid);
            CHECK(strcmp(name, rname[0] ? rname : rid) == 0,
                  "row %u name '%s' != '%s'", i, name, rname);
            rows++;
            if (!next) break;
            line = next + 1;
        }
        CHECK(rows == pkg_count, "parsed %u rows, the package has %u", rows,
              pkg_count);
        free(text);
        free(buf);
    }

    printf("%d checks, %d failures\n", checks, failures);
    return failures ? 1 : 0;
}
