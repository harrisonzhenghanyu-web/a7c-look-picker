/* Short names for the look list.
 *
 * The package carries the formal film stock names (Classic Chrome, Kodak
 * Portra 400) and those are the ones nobody remembers. The list shows the
 * name people recognise instead.
 *
 * The table is keyed by the look id, not by the slot, so every pack that
 * carries the same looks gets the same short names, and a pack with looks
 * this build does not know keeps its own names.
 *
 * It lives in a header so the host test can check it against the real
 * package: the manifest parser once lived inside look_ui.c, where no host
 * test could reach it, and the overlay then read the version as the count
 * and drew a single row. A table that only the camera can run is a table
 * that nobody has verified.
 */
#ifndef A7C_SHORT_NAMES_H
#define A7C_SHORT_NAMES_H

#include <string.h>

/* The short name for a look id, or 0 when this build does not know it. */
static inline const char *short_name_lookup(const char *id)
{
    static const struct { const char *id; const char *name; } table[] = {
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
    int i;
    if (!id || !id[0]) return 0;
    for (i = 0; i < (int)(sizeof table / sizeof table[0]); i++) {
        if (strcmp(id, table[i].id) == 0) return table[i].name;
    }
    return 0;
}

#endif /* A7C_SHORT_NAMES_H */