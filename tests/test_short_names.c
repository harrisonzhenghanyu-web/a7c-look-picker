/* tests/test_short_names.c - host test for the short name table.
 *
 * The camera list shows a short name for every look (富士 CC instead of
 * Classic Chrome). The table lives in src/short_names.h so this test can
 * check it against the real package: every look of the shipped package must
 * have a short name, the name must be the one that was asked for, and it
 * must fit in a row.
 *
 * Build: gcc -std=c11 -Wall -Wextra -Werror -o test_short_names \
 *              tests/test_short_names.c
 * Run:   ./test_short_names [package.bin]
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "../src/short_names.h"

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

/* The names the user asked for, in package order. */
static const struct { const char *id; const char *name; } EXPECTED[] = {
    {"zv1m2-fl",          "FL"},
    {"sony-fl2",          "FL2"},
    {"sony-fl3",          "FL3"},
    {"zv1m2-in",          "IN"},
    {"zv1m2-pt",          "PT"},
    {"fuji-provia",       "富士 Pro（标准）"},
    {"fuji-cc",           "富士 CC"},
    {"fuji-nc",           "富士 NC"},
    {"fuji-reala",        "富士 RA"},
    {"fuji-nn",           "富士 NN"},
    {"fuji-acros",        "富士 AC（黑白）"},
    {"ricoh-gr-pos",      "GR 正片"},
    {"ricoh-gr-neg",      "GR 负片"},
    {"leica-m9-standard", "徕卡 M9"},
    {"kodak-portra-400",  "柯达 Portra400"},
    {"kodak-gold-200",    "柯达 Gold200"},
    {"kodak-2383",        "柯达 2383"},
    {"cinestill-800t",    "CineStill 800T"},
};

#define EXPECTED_COUNT ((int)(sizeof EXPECTED / sizeof EXPECTED[0]))

/* A row is 210 px wide and the font is 24 px tall: a CJK character is one
 * em wide, a latin one about half. This is an estimate, but it catches a
 * name that cannot possibly fit. */
static int row_width_px(const char *s)
{
    int w = 0;
    while (*s) {
        unsigned char c = (unsigned char)*s;
        int n = 1;
        if (c >= 0xf0) n = 4;
        else if (c >= 0xe0) n = 3;
        else if (c >= 0xc0) n = 2;
        w += (n >= 3) ? 24 : 12;
        s += n;
    }
    return w;
}

int main(int argc, char **argv)
{
    int i;

    /* the table itself */
    for (i = 0; i < EXPECTED_COUNT; i++) {
        const char *got = short_name_lookup(EXPECTED[i].id);
        CHECK(got != 0, EXPECTED[i].id);
        if (got) {
            CHECK(strcmp(got, EXPECTED[i].name) == 0, EXPECTED[i].id);
            CHECK(row_width_px(got) <= 210, EXPECTED[i].id);
            CHECK(strlen(got) <= 36, EXPECTED[i].id);
        }
    }
    CHECK(short_name_lookup("not-a-look") == 0, "an unknown id has no short name");
    CHECK(short_name_lookup("") == 0, "an empty id has no short name");
    CHECK(short_name_lookup(0) == 0, "a missing id has no short name");

    /* the shipped package: every look must have a short name, and the
     * formal name must stay in the package */
    if (argc > 1) {
        FILE *f = fopen(argv[1], "rb");
        CHECK(f != NULL, "package file opens");
        if (f) {
            unsigned char head[20];
            size_t got = fread(head, 1, sizeof head, f);
            CHECK(got == sizeof head, "package header reads");
            if (got == sizeof head) {
                unsigned count = (unsigned)head[12] | ((unsigned)head[13] << 8) |
                                 ((unsigned)head[14] << 16) | ((unsigned)head[15] << 24);
                unsigned rec = (unsigned)head[16] | ((unsigned)head[17] << 8);
                unsigned k;
                CHECK(count == EXPECTED_COUNT, "the package holds the expected looks");
                for (k = 0; k < count; k++) {
                    unsigned char buf[2156];
                    char id[33], formal[65];
                    const char *short_name;
                    got = fread(buf, 1, rec, f);
                    if (got != rec) break;
                    memcpy(id, buf, 32); id[32] = 0;
                    memcpy(formal, buf + 32, 64); formal[64] = 0;
                    short_name = short_name_lookup(id);
                    CHECK(short_name != 0, id);
                    CHECK(formal[0] != 0, id);
                    if (short_name) {
                        CHECK(row_width_px(short_name) <= 210, id);
                        printf("  %-18s %-22s -> %s\n", id, formal, short_name);
                    }
                }
            }
            fclose(f);
        }
    }

    printf("%d checks, %d failures\n", checks, failures);
    return failures ? 1 : 0;
}