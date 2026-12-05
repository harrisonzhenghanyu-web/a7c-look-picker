/* a7c-look-v3.so - on-camera LOOK picker for ILCE-7C FW 2.00.
 *
 * V3 overlay: a translucent rail on the right 38% of the frame, the live view
 * keeps the left 62% untouched. One switch turns the look off, every look
 * carries its own strength.
 *
 * The look list is not compiled into this module any more: the catalogue is
 * loaded on the camera by zvc_v3_loader from an external package, which also
 * writes a manifest this module reads at attach time.
 *
 * Loaded by the RAM loader into im.elf, attaches on the native UI thread.
 */
#define _GNU_SOURCE
#include "look_menu.h"
#include "manifest_parse.h"
#include "short_names.h"
#include <dlfcn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/syscall.h>
#include <time.h>
#include <unistd.h>

#ifndef LOOK_HOLD_MS
#define LOOK_HOLD_MS 2000
#endif

typedef void (*ctor_fn)(void *);
typedef void (*unary_fn)(void *);
typedef void (*bool_fn)(void *, int);
typedef void (*layer_id_fn)(void *, const uint32_t *);
typedef void (*size_fn)(void *, float, float) __attribute__((pcs("aapcs")));
typedef void (*position_fn)(void *, const float *);
typedef void (*text_fn)(void *, const char *);
typedef void (*color_fn)(void *, const unsigned char *);
typedef uint32_t (*id_fn)(const char *);
typedef void *(*create_layer_fn)(void *, const uint32_t *);
typedef void (*mouse_position_fn)(const void *, unsigned char, short *, short *);
typedef int (*mouse_state_fn)(const void *, unsigned char, unsigned char);
typedef void (*font_fn)(void *, uint32_t);
typedef void *(*key_inst_fn)(void);
typedef int (*event_status_fn)(void *, int, int, void *);

static key_inst_fn get_instance_fn;
static event_status_fn event_status;

#define MENU_EVENT 0x150100f0

/* Touch panel states: 5 = a finger went down, 6 = it came up. */
#define TOUCH_DOWN 5
#define TOUCH_UP   6

/* Text offset inside a row plate: the rows are taller now, so the name is
 * centred in the plate instead of sitting 4 px below its top edge. */
#define ROW_TEXT_DY ((ROW_H - 24) / 2)

static int menu_pressed(void *keys) {
    if (!event_status) return -1;
    return event_status(keys, 2, MENU_EVENT, 0);
}

static uint32_t now_ms(void) {
    struct timespec t;
    if (syscall(SYS_clock_gettime, CLOCK_MONOTONIC, &t)) return 0;
    return (uint32_t)((uint64_t)t.tv_sec * 1000u + (uint64_t)t.tv_nsec / 1000000u);
}

/* Only the strength varies in V3; the other axes stay neutral.
 * contrast 9 | saturation 9<<5 | highlights 9<<10 | shadows 9<<15 |
 * fade 0<<20 | strength10<<24  (the kernel wants 1..10 here). */
static uint32_t pack_adjust(int strength10) {
    if (strength10 < LOOK_STR_MIN) strength10 = LOOK_STR_MIN;
    if (strength10 > LOOK_STR_MAX) strength10 = LOOK_STR_MAX;
    return 9u | (9u << 5) | (9u << 10) | (9u << 15) | (0u << 20)
           | ((uint32_t)strength10 << 24);
}

__attribute__((visibility("default")))
volatile uint32_t a7c_look_dbg_v1[8];

/* FD_APPLY takes the packed adjust word in r1 and the slot in r2: the kernel
 * hook reads the argument registers and never dereferences a buffer. */
static int apply_look(int slot, int strength10) {
    register uint32_t r0 __asm__("r0") = 0x7E5Du;
    register uint32_t r1 __asm__("r1") = pack_adjust(strength10);
    register uint32_t r2 __asm__("r2") = (uint32_t)(slot < 0 ? 0 : slot);
    register uint32_t r7 __asm__("r7") = 4u; /* __NR_write */
    __asm__ volatile("svc #0" : "+r"(r0) : "r"(r1), "r"(r2), "r"(r7) : "memory");
    a7c_look_dbg_v1[4] = r0;
    return (int)r0;
}

#define MANIFEST_PATH "/tmp_bt/a7c-v3/manifest.txt"
#define MANIFEST_ALT  "/tmp_bt/manifest-v3.txt"
/* Last resort: the loader also keeps a copy on the persistent partition, so the
 * names survive a /tmp_bt that is mounted (or replaced) after the loader ran. */
#define MANIFEST_KEEP "/setting/zvc/look-manifest.txt"
#define STRENGTH_PATH "/setting/zvc/look-strength.txt"
#define TRACE_PATH    "/setting/zvc/v3/touch.log"

#define O_RDONLY 0
#define O_WRONLY_CREAT_TRUNC 0x241   /* O_WRONLY | O_CREAT | O_TRUNC */

static char manifest_ids[LOOK_MAX][32];
static char manifest_names[LOOK_MAX][40];
static int manifest_count;

static struct {
    void *system, *keys, *layer, *ticker, *ticker_layer;
    void *rail, *rail_edge, *div1, *div2, *div_pager, *close_btn, *row_bg,
           *row_accent;
    void *prev_btn, *next_btn, *toggle_btn, *minus_btn, *plus_btn, *str_bar;
    void *segs[TRACK_SEGS];
    void *labels[LOOK_ROWS + 10];
    uint32_t layer_id, ticker_layer_id, tid, started, last_tick, ticks;
    uint32_t last_menu, last_touch;
    int attached, running;
    int touch_ready;
    uintptr_t vtable[42];
    struct look_v3 menu;
    char texts[LOOK_ROWS + 10][44];
    ctor_fn widget_ctor, panel_ctor, label_ctor;
    layer_id_fn set_layer;
    position_fn set_position;
    size_fn panel_size, label_size;
    text_fn set_text;
    color_fn set_color;
    bool_fn layer_active, layer_clear, set_animate;
    unary_fn move_last;
    id_fn make_id;
    create_layer_fn create_layer;
    mouse_position_fn mouse_position;
    mouse_state_fn mouse_state;
    font_fn set_font;
} ui;

static void *api(const char *name) {
    return dlsym(RTLD_DEFAULT, name);
}

static int resolve(void) {
#define API(member, name) do { ui.member = (void *)api(name); if (!ui.member) return -1; } while (0)
    API(widget_ctor, "_ZN2ux6wgtsys6WidgetC1Ev");
    API(panel_ctor, "_ZN9GEN_PanelC1Ev");
    API(label_ctor, "_ZN9GEN_LabelC1Ev");
    API(set_layer, "_ZN2ux6wgtsys6Widget10setLayerIDERKNS_4core2IDE");
    API(set_position, "_ZN2ux6wgtsys6Widget11setLocalPosERKNS_4core7Vector2E");
    API(panel_size, "_ZN9GEN_Panel7setSizeEff");
    API(label_size, "_ZN9GEN_Label7setSizeEff");
    API(set_text, "_ZN9GEN_Label13setTextDirectEPKc");
    API(set_font, "_ZN9GEN_Label7setFontEj");
    API(set_color, "_ZN9GEN_Panel14setColorDirectERKN6stella6CColorE");
    API(layer_active, "_ZN2ux6wgtsys5Layer9setActiveEb");
    API(layer_clear, "_ZN2ux6wgtsys5Layer8setClearEb");
    API(set_animate, "_ZN2ux6wgtsys10WidgetBase10setAnimateEb");
    API(move_last, "_ZN2ux6wgtsys9LayerBase8moveLastEv");
    API(make_id, "_ZN2ux4core2ID5genIDEPKc");
    API(create_layer, "_ZN2ux6wgtsys12WidgetSystem11createLayerERKNS_4core2IDE");
    API(mouse_position, "_ZNK2ux6wgtsys12WidgetSystem24getMousePosInFramebufferEhRsS2_");
    API(mouse_state, "_ZNK2ux6wgtsys12WidgetSystem13getMouseStateEhh");
#undef API
    event_status = (event_status_fn)api("_ZN10InfraInput14GetEventStatusEiiP16_InfraInputEvent");
    if (!event_status) return -1;
    get_instance_fn = (key_inst_fn)api("_ZN10InfraInput11GetInstanceEv");
    if (!get_instance_fn) return -1;
    return 0;
}

/* ---------------------------------------------------------------- files -- */

static int read_small(const char *path, char *buf, int cap) {
    int fd = (int)syscall(SYS_open, path, O_RDONLY, 0);
    if (fd < 0) return -1;
    int total = 0;
    while (total < cap - 1) {
        long n = syscall(SYS_read, fd, buf + total, (unsigned long)(cap - 1 - total));
        if (n <= 0) break;
        total += (int)n;
    }
    syscall(SYS_close, fd, 0, 0, 0);
    buf[total] = 0;
    return total;
}

/* The manifest parser (utf8 clipping, number parsing, header and row
 * layout) lives in manifest_parse.h. The overlay and the host unit test
 * have to agree on it, and the header has four fields:
 *
 *   ZV3 <version> <count> <digest8>
 *
 * The version has to be consumed before the count. A parser that stops
 * after the version reads 1 as the look count, draws a single row and
 * leaves the rest of the package invisible. */

static void load_manifest(void) {
    static char buf[4096];
    manifest_count = 0;
    memset(manifest_ids, 0, sizeof manifest_ids);
    memset(manifest_names, 0, sizeof manifest_names);
    if (read_small(MANIFEST_PATH, buf, (int)sizeof buf) <= 0 &&
        read_small(MANIFEST_ALT, buf, (int)sizeof buf) <= 0 &&
        read_small(MANIFEST_KEEP, buf, (int)sizeof buf) <= 0)
        return;

    char *line = buf;
    int first = 1;
    while (line && *line) {
        char *end = line;
        while (*end && *end != '\n') end++;
        int last = (*end == 0);
        *end = 0;

        if (first) {
            first = 0;
            unsigned long count = 0, digest = 0;
            if (manifest_parse_header(line, &count, &digest) && count > 0 &&
                count <= LOOK_MAX)
                manifest_count = (int)count;
        } else {
            unsigned long index = 0;
            char id[64], name[128];
            id[0] = name[0] = 0;
            if (manifest_parse_row(line, LOOK_MAX, &index, id, sizeof id,
                                  name, sizeof name)) {
                manifest_utf8_clip(manifest_ids[index],
                                  sizeof manifest_ids[index], id,
                                  sizeof manifest_ids[index] - 1);
                manifest_utf8_clip(manifest_names[index],
                                  sizeof manifest_names[index], name,
                                  sizeof manifest_names[index] - 1);
            }
        }
        if (last) break;
        line = end + 1;
    }
}

static void load_strength(void) {
    static char buf[512];
    int fd = (int)syscall(SYS_open, STRENGTH_PATH, O_RDONLY, 0);
    if (fd < 0) return;
    int total = 0;
    while (total < (int)sizeof buf - 1) {
        long n = syscall(SYS_read, fd, buf + total, (unsigned long)(sizeof buf - 1 - total));
        if (n <= 0) break;
        total += (int)n;
    }
    syscall(SYS_close, fd, 0, 0, 0);
    buf[total] = 0;
    char *line = buf;
    while (line && *line) {
        char *end = line;
        while (*end && *end != '\n') end++;
        int last = (*end == 0);
        *end = 0;
        const char *q = line;
        unsigned long uslot = 0, uvalue = 0;
        if (manifest_parse_dec(&q, &uslot)) {
            while (*q == ' ') q++;
            if (manifest_parse_dec(&q, &uvalue) &&
                uslot >= 1 && uslot <= LOOK_MAX &&
                uvalue >= (unsigned long)LOOK_STR_MIN &&
                uvalue <= (unsigned long)LOOK_STR_MAX)
                ui.menu.strength[(int)uslot] = (int)uvalue;
        }
        if (last) break;
        line = end + 1;
    }
}

/* Rewrite the per-look strength memory. Small file, written on release only,
 * never per frame. */
static void save_strength(void) {
    static char buf[LOOK_MAX * 8 + 8];
    int pos = 0;
    for (int i = 1; i <= LOOK_MAX; i++)
        pos += snprintf(buf + pos, sizeof buf - (size_t)pos, "%d %d\n", i,
                        ui.menu.strength[i]);
    int fd = (int)syscall(SYS_open, STRENGTH_PATH, O_WRONLY_CREAT_TRUNC, 0644);
    if (fd < 0) return;
    syscall(SYS_write, fd, buf, (unsigned long)pos);
    syscall(SYS_close, fd, 0, 0, 0);
}

/* ------------------------------------------------------------- widgets -- */

static void place(void *w, int label, int x, int y, int width, int height) {
    const float xy[2] = {(float)x, (float)y};
    ui.set_position(w, xy);
    (label ? ui.label_size : ui.panel_size)(w, (float)width, (float)height);
}

static void *make(int label) {
    void *p = calloc(1, label ? 0x400u : 0x200u);
    if (!p) return 0;
    (label ? ui.label_ctor : ui.panel_ctor)(p);
    if (label) {
        static const uint32_t attributes[6] = {0x02076000, 0x0207a00f, 0x0207a000,
                                               0x02066027, 0x02076002, 0xffffffff};
        memcpy((unsigned char *)p + 0x2b4, attributes, sizeof attributes);
        ui.set_font(p, attributes[0]);
        if (!*(void **)((unsigned char *)p + 0x1f4)) return 0;
    }
    ui.set_layer(p, &ui.layer_id);
    return p;
}

/* Dark glass palette. The rail is translucent so the scene still reads
 * through it; the accents stay on Sony orange. */
static const unsigned char C_RAIL[4] = {12, 14, 19, 214};
static const unsigned char C_RAIL_EDGE[4] = {255, 255, 255, 30};
static const unsigned char C_BTN[4] = {255, 255, 255, 20};
static const unsigned char C_BTN_DOWN[4] = {255, 255, 255, 46};
static const unsigned char C_ROW_SEL[4] = {255, 255, 255, 24};
static const unsigned char C_ROW_DOWN[4] = {234, 106, 28, 90};
static const unsigned char C_ACCENT[4] = {234, 106, 28, 255};
static const unsigned char C_DIV[4] = {255, 255, 255, 34};
static const unsigned char C_SEG[4] = {234, 106, 28, 255};
static const unsigned char C_SEG_OFF[4] = {255, 255, 255, 30};
static const unsigned char C_TOGGLE_ON[4] = {234, 106, 28, 120};
static const unsigned char C_TOGGLE_OFF[4] = {255, 255, 255, 18};

/* ---------------------------------------------------------------- draw -- */

#define LBL_TITLE   0
#define LBL_CURRENT 1
#define LBL_ROW0    2
#define LBL_PREV    (LBL_ROW0 + LOOK_ROWS)
#define LBL_NEXT    (LBL_PREV + 1)
#define LBL_CLOSE   (LBL_NEXT + 1)
#define LBL_STR     (LBL_CLOSE + 1)
#define LBL_VALUE   (LBL_STR + 1)
#define LBL_MINUS   (LBL_VALUE + 1)
#define LBL_PLUS    (LBL_MINUS + 1)
#define LBL_TOGGLE  (LBL_PLUS + 1)
#define LBL_COUNT   (LBL_TOGGLE + 1)

static const char *name_of(int index) {
    if (index < 0 || index >= manifest_count) return "";
    return manifest_names[index][0] ? manifest_names[index] : manifest_ids[index];
}

/* The name the list shows: the short name when this build knows the
 * look, the package's own name otherwise. */
static const char *short_name_of(int index) {
    if (index < 0 || index >= manifest_count) return "";
    const char *short_name = short_name_lookup(manifest_ids[index]);
    if (short_name) return short_name;
    return name_of(index);
}

static void draw(void) {
    const struct look_v3 *m = &ui.menu;
    int top = look_v3_page_top(m);
    int strength = look_v3_strength(m);

    /* rail */
    place(ui.rail, 0, RAIL_X0, 0, RAIL_X1 - RAIL_X0, 480);
    ui.set_color(ui.rail, C_RAIL);
    place(ui.rail_edge, 0, EDGE_X, 0, 1, 480);
    ui.set_color(ui.rail_edge, C_RAIL_EDGE);
    place(ui.div1, 0, INNER_X0, DIV1_Y, INNER_X1 - INNER_X0, 1);
    ui.set_color(ui.div1, C_DIV);
    place(ui.div2, 0, INNER_X0, DIV2_Y, INNER_X1 - INNER_X0, 1);
    ui.set_color(ui.div2, C_DIV);

    /* header */
    snprintf(ui.texts[LBL_TITLE], sizeof ui.texts[LBL_TITLE], "LOOK 滤镜");
    place(ui.labels[LBL_TITLE], 1, INNER_X0, TITLE_Y0, TITLE_W, 26);
    ui.set_text(ui.labels[LBL_TITLE], ui.texts[LBL_TITLE]);

    place(ui.close_btn, 0, CLOSE_X0, CLOSE_Y0, CLOSE_X1 - CLOSE_X0, CLOSE_Y1 - CLOSE_Y0);
    ui.set_color(ui.close_btn, m->zone == LZ_CLOSE ? C_BTN_DOWN : C_BTN);
    place(ui.labels[LBL_CLOSE], 1, CLOSE_TEXT_X, CLOSE_Y0 + 2, CLOSE_TEXT_W, 24);
    ui.set_text(ui.labels[LBL_CLOSE], "收起");

    /* current selection */
    if (manifest_count <= 0) {
        snprintf(ui.texts[LBL_CURRENT], sizeof ui.texts[LBL_CURRENT], "无滤镜包");
    } else if (m->sel > 0) {
        snprintf(ui.texts[LBL_CURRENT], sizeof ui.texts[LBL_CURRENT], "%02d · %s",
                 m->sel, short_name_of(m->sel - 1));
    } else if (m->last > 0) {
        snprintf(ui.texts[LBL_CURRENT], sizeof ui.texts[LBL_CURRENT], "%02d · %s",
                 m->last, short_name_of(m->last - 1));
    } else {
        snprintf(ui.texts[LBL_CURRENT], sizeof ui.texts[LBL_CURRENT], "LOOK 已关闭");
    }
    place(ui.labels[LBL_CURRENT], 1, INNER_X0, CUR_Y0, INNER_X1 - INNER_X0, 26);
    ui.set_text(ui.labels[LBL_CURRENT], ui.texts[LBL_CURRENT]);

    /* list: one background and one accent follow the selection */
    int selected_index = (m->sel > 0 ? m->sel : m->last);
    int sel_row = -1;
    if (selected_index > 0) {
        int index = selected_index - 1;
        if (index >= top && index < top + LOOK_ROWS) sel_row = index - top;
    }
    for (int row = 0; row < LOOK_ROWS; row++) {
        int index = top + row;
        if (index >= manifest_count) {
            ui.texts[LBL_ROW0 + row][0] = 0;
            place(ui.labels[LBL_ROW0 + row], 1, ROW_TEXT_X,
                  LIST_Y0 + row * ROW_STEP + ROW_TEXT_DY, 210, 24);
            ui.set_text(ui.labels[LBL_ROW0 + row], ui.texts[LBL_ROW0 + row]);
            continue;
        }
        manifest_utf8_clip(ui.texts[LBL_ROW0 + row],
                           sizeof ui.texts[LBL_ROW0 + row],
                           short_name_of(index), 36);
        place(ui.labels[LBL_ROW0 + row], 1, ROW_TEXT_X,
                LIST_Y0 + row * ROW_STEP + ROW_TEXT_DY, 210, 24);
        ui.set_text(ui.labels[LBL_ROW0 + row], ui.texts[LBL_ROW0 + row]);
    }
    if (sel_row >= 0) {
        int y = LIST_Y0 + sel_row * ROW_STEP;
        int down = (m->zone == LZ_ROW && m->zone_row == sel_row);
        place(ui.row_bg, 0, ROW_X0, y, ROW_X1 - ROW_X0, ROW_H);
        ui.set_color(ui.row_bg, down ? C_ROW_DOWN : C_ROW_SEL);
        place(ui.row_accent, 0, ROW_X0, y, ACCENT_W, ROW_H);
        ui.set_color(ui.row_accent, C_ACCENT);
    } else {
        place(ui.row_bg, 0, 0, 0, 0, 0);
        place(ui.row_accent, 0, 0, 0, 0, 0);
    }

    /* paging: a package that fits on one page has no pager at all, so the
     * buttons cannot look live while doing nothing. */
    if (look_v3_page_count(m) <= 1) {
        place(ui.prev_btn, 0, 0, 0, 0, 0);
        place(ui.next_btn, 0, 0, 0, 0, 0);
        place(ui.div_pager, 0, 0, 0, 0, 0);
        ui.set_text(ui.labels[LBL_PREV], "");
        ui.set_text(ui.labels[LBL_NEXT], "");
    } else {
        place(ui.prev_btn, 0, RAIL_X0, PREV_Y0, RAIL_X1 - RAIL_X0, PREV_Y1 - PREV_Y0);
        ui.set_color(ui.prev_btn, m->zone == LZ_PREV ? C_BTN_DOWN : C_BTN);
        place(ui.labels[LBL_PREV], 1, INNER_X0, PREV_Y0 + 2, 120, 24);
        ui.set_text(ui.labels[LBL_PREV], "上一页");
        place(ui.next_btn, 0, RAIL_X0, NEXT_Y0, RAIL_X1 - RAIL_X0, NEXT_Y1 - NEXT_Y0);
        ui.set_color(ui.next_btn, m->zone == LZ_NEXT ? C_BTN_DOWN : C_BTN);
        place(ui.div_pager, 0, INNER_X0, PAGER_DIV_Y, INNER_X1 - INNER_X0, 1);
        ui.set_color(ui.div_pager, C_DIV);
        place(ui.labels[LBL_NEXT], 1, INNER_X0, NEXT_Y0 + 2, 120, 24);
        ui.set_text(ui.labels[LBL_NEXT], "下一页");
    }

    /* Strength: a floating bar over the live view, outside the panel, so
     * the rows can grow and the finger always lands on a big target. */
    place(ui.str_bar, 0, STR_BAR_X0, STR_BAR_Y0, STR_BAR_X1 - STR_BAR_X0,
          STR_BAR_Y1 - STR_BAR_Y0);
    ui.set_color(ui.str_bar, C_RAIL);

    place(ui.labels[LBL_STR], 1, STR_LBL_X, STR_BAR_Y0 + 14, 40, 24);
    ui.set_text(ui.labels[LBL_STR], "强度");
    snprintf(ui.texts[LBL_VALUE], sizeof ui.texts[LBL_VALUE], "%d%%", strength * 10);
    place(ui.labels[LBL_VALUE], 1, STR_VAL_X, STR_BAR_Y0 + 14, 40, 24);
    ui.set_text(ui.labels[LBL_VALUE], ui.texts[LBL_VALUE]);

    place(ui.minus_btn, 0, MINUS_X0, TRACK_Y0, MINUS_X1 - MINUS_X0,
          TRACK_Y1 - TRACK_Y0);
    ui.set_color(ui.minus_btn, m->zone == LZ_MINUS ? C_BTN_DOWN : C_BTN);
    place(ui.labels[LBL_MINUS], 1, MINUS_X0 + 4, TRACK_Y0 + 4, 20, 24);
    ui.set_text(ui.labels[LBL_MINUS], "-");
    place(ui.plus_btn, 0, PLUS_X0, TRACK_Y0, PLUS_X1 - PLUS_X0, TRACK_Y1 - TRACK_Y0);
    ui.set_color(ui.plus_btn, m->zone == LZ_PLUS ? C_BTN_DOWN : C_BTN);
    place(ui.labels[LBL_PLUS], 1, PLUS_X0 + 4, TRACK_Y0 + 4, 20, 24);
    ui.set_text(ui.labels[LBL_PLUS], "+");

    int seg_w = (TRACK_X1 - TRACK_X0) / TRACK_SEGS;
    for (int i = 0; i < TRACK_SEGS; i++) {
        int x = TRACK_X0 + i * seg_w;
        place(ui.segs[i], 0, x, TRACK_Y0 + (TRACK_Y1 - TRACK_Y0 - SEG_H) / 2,
              seg_w - 2, SEG_H);
        ui.set_color(ui.segs[i], (i + 1) <= strength ? C_SEG : C_SEG_OFF);
    }

    /* the single LOOK switch: off keeps the current pick so it can come back */
    place(ui.toggle_btn, 0, TOGGLE_X0, TOGGLE_Y0, TOGGLE_X1 - TOGGLE_X0,
          TOGGLE_Y1 - TOGGLE_Y0);
    ui.set_color(ui.toggle_btn, m->sel > 0 ? C_TOGGLE_ON :
                                    (m->zone == LZ_TOGGLE ? C_BTN_DOWN : C_TOGGLE_OFF));
    place(ui.labels[LBL_TOGGLE], 1, TOGGLE_X0 + 12, TOGGLE_Y0 + 20, 200, 24);
    ui.set_text(ui.labels[LBL_TOGGLE], m->sel > 0 ? "LOOK 开" : "LOOK 关");

}

/* --------------------------------------------------------------- trace -- */

static int trace_fd = -2;
static unsigned trace_lines;

static int trace_open(void) {
    if (trace_fd == -2) {
        trace_fd = (int)syscall(SYS_open, TRACE_PATH, 0x441, 0644);
        trace_lines = 0;
    }
    return trace_fd;
}

/* One line per touch event.
 *
 * z0 is the zone the event was handled in: on a release that is the zone
 * the control acted on. z is the zone the press landed in. n is the number
 * of looks the manifest gave us, so the host can see that the catalogue
 * was read and not only drawn. */
static void trace_event(int state, int x, int y, int zone) {
    if (trace_lines >= 240) return;
    if (trace_open() < 0) return;
    char buf[96];
    int n = snprintf(buf, sizeof buf,
                     "s=%d x=%d y=%d z0=%d z=%d sel=%d str=%d n=%d\n",
                     state, (int)x, (int)y, zone, ui.menu.zone, ui.menu.sel,
                     look_v3_strength(&ui.menu), manifest_count);
    if (n > 0) syscall(SYS_write, trace_fd, buf, (unsigned long)n);
    trace_lines++;
}

/* The overlay announces itself, so the host can tell "alive but no touch"
 * apart from "not running at all". */
static void trace_attach(void) {
    if (trace_open() < 0) return;
    char buf[64];
    int n = snprintf(buf, sizeof buf, "attach looks=%d\n", manifest_count);
    if (n > 0) syscall(SYS_write, trace_fd, buf, (unsigned long)n);
}

/* ---------------------------------------------------------------- tick -- */

static void show(int active) {
    if (active) {
        ui.move_last(ui.layer);
        ui.layer_active(ui.layer, 1);
    } else {
        ui.layer_active(ui.layer, 0);
    }
}

static void tick(void *self);

int a7c_look_attach_v1(void *system, unsigned tid);

__attribute__((visibility("default")))
int a7c_look_attach_v1(void *system, unsigned tid) {
    if (ui.attached || !system || (uintptr_t)system < 0x10000u ||
        tid != (uint32_t)syscall(SYS_gettid)) return -1;
    if (resolve()) return -2;
    ui.system = system;
    ui.tid = tid;
    ui.keys = get_instance_fn();
    if (!ui.keys || (uintptr_t)ui.keys < 0x10000u || menu_pressed(ui.keys) < 0) return -3;

    load_manifest();
    look_v3_init(&ui.menu, manifest_count);
    load_strength();

    ui.layer_id = ui.make_id("A7C_LOOK_V3");
    ui.layer = ui.create_layer(system, &ui.layer_id);
    if (!ui.layer) return -4;
    ui.layer_active(ui.layer, 0);
    ui.layer_clear(ui.layer, 1);

    ui.rail = make(0);
    ui.rail_edge = make(0);
    ui.div1 = make(0);
    ui.div2 = make(0);
    ui.close_btn = make(0);
    ui.row_bg = make(0);
    ui.row_accent = make(0);
    ui.prev_btn = make(0);
    ui.next_btn = make(0);
    /* after the two pager buttons: the separator has to sit on top of them */
    ui.div_pager = make(0);
    ui.toggle_btn = make(0);
    ui.minus_btn = make(0);
    ui.plus_btn = make(0);
    ui.str_bar = make(0);
    if (!ui.rail || !ui.rail_edge || !ui.div1 || !ui.div2 || !ui.div_pager ||
        !ui.close_btn ||
        !ui.row_bg || !ui.row_accent || !ui.prev_btn || !ui.next_btn ||
        !ui.toggle_btn || !ui.minus_btn || !ui.plus_btn || !ui.str_bar) return -5;
    for (int i = 0; i < TRACK_SEGS; i++) {
        ui.segs[i] = make(0);
        if (!ui.segs[i]) return -5;
    }
    for (int i = 0; i < LBL_COUNT; i++) {
        ui.labels[i] = make(1);
        if (!ui.labels[i]) return -5;
    }

    ui.ticker = calloc(1, 0x200u);
    if (!ui.ticker) return -5;
    ui.widget_ctor(ui.ticker);
    uintptr_t *original = *(uintptr_t **)ui.ticker;
    uintptr_t expected = (uintptr_t)api("_ZN2ux6wgtsys10WidgetBase9onAnimateEv");
    if (!original || !expected || original[32] != expected) return -6;
    memcpy(ui.vtable, original - 2, sizeof ui.vtable);
    ui.vtable[34] = (uintptr_t)tick;
    *(uintptr_t **)ui.ticker = ui.vtable + 2;

    ui.ticker_layer_id = ui.make_id("A7C_LOOK_V3_TICK");
    ui.ticker_layer = ui.create_layer(system, &ui.ticker_layer_id);
    if (!ui.ticker_layer) return -4;
    ui.layer_clear(ui.ticker_layer, 0);
    ui.set_layer(ui.ticker, &ui.ticker_layer_id);
    ui.layer_active(ui.ticker_layer, 1);

    ui.attached = ui.running = 1;
    ui.set_animate(ui.ticker, 1);
    trace_attach();
    return 0;
}

static void tick(void *self) {
    if (!ui.running) return;
    if (self != ui.ticker || (uint32_t)syscall(SYS_gettid) != ui.tid) {
        ui.running = 0;
        return;
    }
    uint32_t now = now_ms();
    if (!ui.started) ui.started = now;
    a7c_look_dbg_v1[5] = ++ui.ticks;
    if (now - ui.last_tick < 15u) return;
    ui.last_tick = now;

    int pressed = menu_pressed(ui.keys);
    if (pressed >= 0) {
        unsigned change = look_v3_hold(&ui.menu, now, pressed == 1 ? 1 : 0);
        if (change & LOOK_OPENED) {
            load_manifest();                    /* a package may have changed */
            look_v3_set_count(&ui.menu, manifest_count);
        }
        if (change & (LOOK_OPENED | LOOK_REDRAW)) draw();
        if (change & LOOK_OPENED) show(1);
        if (change & LOOK_CLOSED) show(0);
    }

    short x = 32767, y = 32767;
    ui.mouse_position(ui.system, 0, &x, &y);
    int state = ui.mouse_state(ui.system, 0, 0);
    /* The finger is off the screen, so the panel may take the next press.
     * Arming it here instead of waiting for a release is what makes the
     * first tap after opening the picker reach a control: the old code
     * dropped that press, and on the body the strength buttons and the
     * close button looked dead because of it. */
    if (ui.menu.visible && (state != TOUCH_DOWN || x >= LOOK_TOUCH_INVALID))
        look_v3_arm(&ui.menu);
    if ((uint32_t)state != ui.last_touch) {
        ui.last_touch = (uint32_t)state;
        if (ui.menu.visible && (state == TOUCH_DOWN || state == TOUCH_UP)) {
            int zone = ui.menu.zone;
            unsigned change = look_v3_touch(&ui.menu,
                                         state == TOUCH_DOWN ? 1 : 0, x, y);
            trace_event(state, x, y, zone);
            a7c_look_dbg_v1[1]++;
            a7c_look_dbg_v1[2] = (uint32_t)(ui.menu.sel);
            if (change & (LOOK_APPLIED | LOOK_STRENGTH)) {
                a7c_look_dbg_v1[3] = (uint32_t)ui.menu.sel;
                int rc = apply_look(ui.menu.sel, look_v3_strength(&ui.menu));
                a7c_look_dbg_v1[rc ? 7 : 6]++;
            }
            if (change & LOOK_STRENGTH) save_strength();
            if (change & LOOK_REDRAW) draw();
            if (change & LOOK_CLOSED) show(0);
        }
    } else if (ui.menu.dragging) {
        unsigned change = look_v3_drag(&ui.menu, (int)x);
        if (change & LOOK_STRENGTH) {
            apply_look(ui.menu.sel, look_v3_strength(&ui.menu));
            draw();
        }
    }
}
