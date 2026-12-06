/* a7c-look-v3.so - on-camera LOOK picker for ILCE-7C FW 2.00.
 *
 * V3 overlay: a translucent rail on the left 35% of the frame, the live view
 * keeps the right 65% untouched. One switch turns the look off, every look
 * carries its own strength. The strength controls float over the live view
 * at the lower middle of the screen.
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
typedef void (*u32_fn)(void *, uint32_t);
typedef void (*u32_fn)(void *, uint32_t);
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

/* The log keeps every touch of a boot, not only the first 240: a test
 * run has to survive a few hundred presses before the panel is closed. */
#define TRACE_MAX_LINES 4000

#define O_RDONLY 0
#define O_WRONLY_CREAT_TRUNC 0x241   /* O_WRONLY | O_CREAT | O_TRUNC */

static char manifest_ids[LOOK_MAX][32];
static char manifest_names[LOOK_MAX][40];
static int manifest_count;

static struct {
    void *system, *keys, *layer, *ticker, *ticker_layer;
    void *rail, *rail_edge;
    void *row_box[LOOK_ROWS];
    void *row_accent[LOOK_ROWS];
    void *seg_on, *seg_off;
    void *str_box, *tbr_box, *minus_btn, *plus_btn;
    void *segs[TRACK_SEGS];
    void *prev_btn, *next_btn, *close_btn;
    void *labels[LOOK_ROWS + 10];
    uint32_t layer_id, ticker_layer_id, tid, started, last_tick, ticks;
    uint32_t last_menu, last_touch;
    int attached, running;
    int touch_ready;
    int has_edge, has_align;
    int drag_dirty;
    uintptr_t vtable[42];
    struct look_v3 menu;
    char texts[LOOK_ROWS + 10][44];
    ctor_fn widget_ctor, panel_ctor, label_ctor;
    layer_id_fn set_layer;
    position_fn set_position;
    size_fn panel_size, label_size, edge_size;
    text_fn set_text;
    color_fn set_color, edge_color;
    u32_fn set_halign, set_valign;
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
    /* The box around a control and the alignment of a label are optional:
     * the panel still works without them, it only looks plainer. */
    ui.edge_size = (void *)api("_ZN9GEN_Panel11setEdgeSizeEff");
    ui.edge_color = (void *)api("_ZN9GEN_Panel18setEdgeColorDirectERKN6stella6CColorE");
    ui.set_halign = (void *)api("_ZN9GEN_Label18setHorizontalAlignEj");
    ui.set_valign = (void *)api("_ZN9GEN_Label16setVerticalAlignE17WGT_VerticalAlign");
    ui.has_edge = (ui.edge_size && ui.edge_color) ? 1 : 0;
    ui.has_align = (ui.set_halign && ui.set_valign) ? 1 : 0;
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

/* Label alignment ids, the way the camera's own widgets take them. */
#define ALIGN_LEFT   0x02066025u
#define ALIGN_CENTER 0x02066026u
#define ALIGN_RIGHT  0x02066027u

static void *make(int label, unsigned halign) {
    void *p = calloc(1, label ? 0x400u : 0x200u);
    if (!p) return 0;
    (label ? ui.label_ctor : ui.panel_ctor)(p);
    if (label) {
        uint32_t attributes[6] = {0x02076000, 0x0207a00f, 0x0207a000,
                                  halign, 0x02076002, 0xffffffff};
        memcpy((unsigned char *)p + 0x2b4, attributes, sizeof attributes);
        ui.set_font(p, attributes[0]);
        if (!*(void **)((unsigned char *)p + 0x1f4)) return 0;
        if (ui.has_align) {
            ui.set_halign(p, halign);
            ui.set_valign(p, 1u);          /* middle */
        }
    }
    ui.set_layer(p, &ui.layer_id);
    return p;
}

/* Draw a control: its fill and the box around it.
 *
 * The edge is what makes the target visible. The upstream look picker
 * frames every button the same way, and the body proved the point: with
 * no frame the finger lands next to a control far more often than on
 * it. */
static void style(void *w, const unsigned char *fill, const unsigned char *edge) {
    ui.set_color(w, fill);
    if (!ui.has_edge) return;
    ui.edge_size(w, (float)BOX_EDGE, (float)BOX_EDGE);
    ui.edge_color(w, edge);
}

/* Dark glass palette. The rail is translucent so the scene still reads
 * through it, and every control carries a 1 px edge: the frame shows
 * where a button ends, so the finger does not land next to it by
 * accident. The accents stay on Sony orange. */
static const unsigned char C_RAIL[4]         = {12, 14, 19, 214};
static const unsigned char C_RAIL_EDGE[4]     = {120, 138, 166, 92};
static const unsigned char C_BOX[4]           = {24, 30, 42, 200};
static const unsigned char C_BOX_EDGE[4]      = {96, 112, 140, 150};
static const unsigned char C_BOX_DIM[4]       = {18, 22, 30, 140};
static const unsigned char C_BOX_DIM_EDGE[4]  = {70, 82, 102, 90};
static const unsigned char C_BTN_DOWN[4]      = {234, 106, 28, 235};
static const unsigned char C_BTN_DOWN_EDGE[4] = {255, 178, 96, 255};
static const unsigned char C_ROW_IDLE[4]      = {22, 27, 37, 178};
static const unsigned char C_ROW_EDGE[4]      = {72, 86, 110, 130};
static const unsigned char C_ROW_PICK[4]      = {40, 56, 84, 236};
static const unsigned char C_ROW_PICK_EDGE[4] = {234, 106, 28, 255};
static const unsigned char C_ROW_DOWN[4]      = {234, 106, 28, 235};
static const unsigned char C_ROW_DOWN_EDGE[4] = {255, 178, 96, 255};
static const unsigned char C_ACCENT[4]        = {234, 106, 28, 255};
static const unsigned char C_ACCENT_DIM[4]    = {92, 104, 128, 160};
static const unsigned char C_SEG_ON[4]        = {234, 106, 28, 235};
static const unsigned char C_SEG_ON_EDGE[4]   = {255, 178, 96, 255};
static const unsigned char C_SEG_OFF[4]       = {92, 52, 22, 238};
static const unsigned char C_SEG_OFF_EDGE[4]  = {234, 106, 28, 200};
static const unsigned char C_STR[4]           = {22, 27, 37, 190};
/* The strength field in the panel is a readout, not a control: its
 * frame is dimmer than the frame of a button, so that it does not look
 * like a button that answers. */
static const unsigned char C_STR_EDGE[4]      = {70, 82, 102, 100};
/* the toolbar that floats over the live view */
static const unsigned char C_TBR[4]           = {14, 18, 26, 196};
static const unsigned char C_TBR_EDGE[4]      = {104, 120, 148, 140};
static const unsigned char C_TRACK_ON[4]      = {234, 106, 28, 255};
static const unsigned char C_TRACK_ON_EDGE[4] = {255, 178, 96, 255};
static const unsigned char C_TRACK_OFF[4]     = {38, 46, 60, 210};
static const unsigned char C_TRACK_OFF_EDGE[4] = {86, 100, 124, 150};

/* ---------------------------------------------------------------- draw -- */

#define LBL_TITLE   0
#define LBL_COUNTER 1
#define LBL_SEG_ON  2
#define LBL_SEG_OFF 3
#define LBL_ROW0    4
#define LBL_PREV    (LBL_ROW0 + LOOK_ROWS)
#define LBL_NEXT    (LBL_PREV + 1)
#define LBL_CLOSE   (LBL_NEXT + 1)
#define LBL_STR     (LBL_CLOSE + 1)
#define LBL_MINUS   (LBL_STR + 1)
#define LBL_PLUS    (LBL_MINUS + 1)
#define LBL_COUNT   (LBL_PLUS + 1)

/* Where the text of a label sits in its own box.
 *
 * Every label is left aligned: the body has one font id and one colour,
 * and a label that is centred in its box would need the alignment to
 * work on this firmware - which is not something the offline build can
 * prove. Left aligned needs nothing. */
static unsigned label_align(int index) {
    (void)index;
    return ALIGN_LEFT;
}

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
    int current = m->sel > 0 ? m->sel : m->last;
    int multi = look_v3_page_count(m) > 1;

    /* the panel */
    place(ui.rail, 0, RAIL_X0, 0, RAIL_X1 - RAIL_X0, 480);
    ui.set_color(ui.rail, C_RAIL);
    place(ui.rail_edge, 0, EDGE_X, 0, 1, 480);
    ui.set_color(ui.rail_edge, C_RAIL_EDGE);

    /* title row: the name on the left, the position on the right, the
     * way the camera's own menu shows it */
    snprintf(ui.texts[LBL_TITLE], sizeof ui.texts[LBL_TITLE], "LOOK 滤镜");
    place(ui.labels[LBL_TITLE], 1, INNER_X0, TITLE_Y0, TITLE_W, 26);
    ui.set_text(ui.labels[LBL_TITLE], ui.texts[LBL_TITLE]);

    if (current > 0)
        snprintf(ui.texts[LBL_COUNTER], sizeof ui.texts[LBL_COUNTER], "%d/%d",
                 current, manifest_count);
    else
        snprintf(ui.texts[LBL_COUNTER], sizeof ui.texts[LBL_COUNTER], "--/%d",
                 manifest_count);
    place(ui.labels[LBL_COUNTER], 1, COUNTER_X0, TITLE_Y0, COUNTER_W, 26);
    ui.set_text(ui.labels[LBL_COUNTER], ui.texts[LBL_COUNTER]);

    /* the two-way switch under the title, where the native menu has its
     * tabs: 开 turns the look on, 关 turns it off and keeps the pick */
    int press_on  = (m->zone == LZ_TOGGLE && m->zone_row == 0);
    int press_off = (m->zone == LZ_TOGGLE && m->zone_row == 1);
    int on_active  = (m->sel > 0) || press_on;
    int off_active = (m->sel == 0) || press_off;
    place(ui.seg_on, 0, SEG_ON_X0, SEG_Y0, SEG_ON_X1 - SEG_ON_X0, SEG_Y1 - SEG_Y0);
    style(ui.seg_on, on_active ? C_SEG_ON : C_BOX,
          on_active ? C_SEG_ON_EDGE : C_BOX_EDGE);
    place(ui.seg_off, 0, SEG_OFF_X0, SEG_Y0, SEG_OFF_X1 - SEG_OFF_X0, SEG_Y1 - SEG_Y0);
    style(ui.seg_off, off_active ? C_SEG_OFF : C_BOX,
          off_active ? C_SEG_OFF_EDGE : C_BOX_EDGE);
    place(ui.labels[LBL_SEG_ON], 1, SEG_ON_X0 + LABEL_PAD, SEG_Y0,
          SEG_W - LABEL_PAD, SEG_Y1 - SEG_Y0);
    ui.set_text(ui.labels[LBL_SEG_ON], "LOOK 开");
    place(ui.labels[LBL_SEG_OFF], 1, SEG_OFF_X0 + LABEL_PAD, SEG_Y0,
          SEG_W - LABEL_PAD, SEG_Y1 - SEG_Y0);
    ui.set_text(ui.labels[LBL_SEG_OFF], "LOOK 关");

    /* the list: numbered, like the camera's own menu, every row in its
     * own box so the finger sees where one look ends and the next
     * begins */
    for (int row = 0; row < LOOK_ROWS; row++) {
        int index = top + row;
        int y = LIST_Y0 + row * ROW_STEP;
        int picked = (current > 0 && current - 1 == index);
        int down = (m->zone == LZ_ROW && m->zone_row == row);
        if (index >= manifest_count) {
            /* No look in this row: no box either. An empty frame looks
             * like a button that does nothing. */
            place(ui.row_box[row], 0, 0, 0, 0, 0);
            place(ui.row_accent[row], 0, 0, 0, 0, 0);
            ui.texts[LBL_ROW0 + row][0] = 0;
            place(ui.labels[LBL_ROW0 + row], 1, ROW_TEXT_X, y + ROW_TEXT_DY,
                  ROW_TEXT_W, 24);
            ui.set_text(ui.labels[LBL_ROW0 + row], ui.texts[LBL_ROW0 + row]);
            continue;
        }
        place(ui.row_box[row], 0, ROW_X0, y, ROW_X1 - ROW_X0, ROW_H);
        style(ui.row_box[row],
              down ? C_ROW_DOWN : (picked ? C_ROW_PICK : C_ROW_IDLE),
              down ? C_ROW_DOWN_EDGE : (picked ? C_ROW_PICK_EDGE : C_ROW_EDGE));
        place(ui.row_accent[row], 0, ROW_X0 + 1, y + 1, ACCENT_W, ROW_H - 2);
        ui.set_color(ui.row_accent[row], (picked || down) ? C_ACCENT : C_ACCENT_DIM);

        char line[48];
        snprintf(line, sizeof line, "%d %s", index + 1, short_name_of(index));
        manifest_utf8_clip(ui.texts[LBL_ROW0 + row],
                           sizeof ui.texts[LBL_ROW0 + row], line, 36);
        place(ui.labels[LBL_ROW0 + row], 1, ROW_TEXT_X, y + ROW_TEXT_DY,
              ROW_TEXT_W, 24);
        ui.set_text(ui.labels[LBL_ROW0 + row], ui.texts[LBL_ROW0 + row]);
    }

    /* The strength value stays in the panel: it is the state, not a
     * control, and the eye is already trained to look for it here. */
    snprintf(ui.texts[LBL_STR], sizeof ui.texts[LBL_STR], "强度 %d%%",
             strength * 10);
    place(ui.str_box, 0, STR_LBL_X, STR_ROW_Y0, STR_LBL_W, STR_ROW_Y1 - STR_ROW_Y0);
    style(ui.str_box, C_STR, C_STR_EDGE);
    place(ui.labels[LBL_STR], 1, STR_LBL_X + LABEL_PAD, STR_ROW_Y0,
          STR_LBL_W - LABEL_PAD, STR_ROW_Y1 - STR_ROW_Y0);
    ui.set_text(ui.labels[LBL_STR], ui.texts[LBL_STR]);

    /* The strength toolbar, floating over the live view at the lower
     * middle of the screen: the minus, the slider and the plus.
     *
     * This is where the same controls lived in V3.2, and the user hit
     * the minus 15 times in a row there. */
    place(ui.tbr_box, 0, TBR_X0, TBR_Y0, TBR_X1 - TBR_X0, TBR_Y1 - TBR_Y0);
    style(ui.tbr_box, C_TBR, C_TBR_EDGE);

    place(ui.minus_btn, 0, TBR_MINUS_X0, TBR_BTN_Y0,
          TBR_MINUS_X1 - TBR_MINUS_X0, TBR_BTN_Y1 - TBR_BTN_Y0);
    style(ui.minus_btn, m->zone == LZ_MINUS ? C_BTN_DOWN : C_BOX,
          m->zone == LZ_MINUS ? C_BTN_DOWN_EDGE : C_BOX_EDGE);
    place(ui.labels[LBL_MINUS], 1, TBR_MINUS_X0 + TBR_GLYPH_PAD, TBR_BTN_Y0,
          TBR_MINUS_X1 - TBR_MINUS_X0 - TBR_GLYPH_PAD,
          TBR_BTN_Y1 - TBR_BTN_Y0);
    ui.set_text(ui.labels[LBL_MINUS], "-");

    place(ui.plus_btn, 0, TBR_PLUS_X0, TBR_BTN_Y0,
          TBR_PLUS_X1 - TBR_PLUS_X0, TBR_BTN_Y1 - TBR_BTN_Y0);
    style(ui.plus_btn, m->zone == LZ_PLUS ? C_BTN_DOWN : C_BOX,
          m->zone == LZ_PLUS ? C_BTN_DOWN_EDGE : C_BOX_EDGE);
    place(ui.labels[LBL_PLUS], 1, TBR_PLUS_X0 + TBR_GLYPH_PAD, TBR_BTN_Y0,
          TBR_PLUS_X1 - TBR_PLUS_X0 - TBR_GLYPH_PAD,
          TBR_BTN_Y1 - TBR_BTN_Y0);
    ui.set_text(ui.labels[LBL_PLUS], "+");

    /* the track: ten little boxes, so the steps of the finger are visible */
    int span = TRACK_X1 - TRACK_X0;
    for (int i = 0; i < TRACK_SEGS; i++) {
        int x0 = TRACK_X0 + (i * span) / TRACK_SEGS;
        int x1 = TRACK_X0 + ((i + 1) * span) / TRACK_SEGS;
        int lit = (i + 1) <= strength;
        place(ui.segs[i], 0, x0 + 1, TRACK_Y0, x1 - x0 - 2, TRACK_Y1 - TRACK_Y0);
        style(ui.segs[i], lit ? C_TRACK_ON : C_TRACK_OFF,
              lit ? C_TRACK_ON_EDGE : C_TRACK_OFF_EDGE);
    }

    /* The pager at the bottom: the page buttons are two bars, one
     * above the other, and the close button the column on the right. An
     * aim that is 30 px to the right of the text of the upper button
     * still reaches the upper button: the row decides, not the column. */
    place(ui.prev_btn, 0, PREV_X0, PREV_Y0, PREV_X1 - PREV_X0,
          PREV_Y1 - PREV_Y0);
    style(ui.prev_btn,
          !multi ? C_BOX_DIM : (m->zone == LZ_PREV ? C_BTN_DOWN : C_BOX),
          !multi ? C_BOX_DIM_EDGE :
                  (m->zone == LZ_PREV ? C_BTN_DOWN_EDGE : C_BOX_EDGE));
    place(ui.labels[LBL_PREV], 1, PREV_X0 + LABEL_PAD, PREV_Y0,
          PREV_X1 - PREV_X0 - LABEL_PAD, PREV_Y1 - PREV_Y0);
    ui.set_text(ui.labels[LBL_PREV], "上页");

    place(ui.next_btn, 0, NEXT_X0, NEXT_Y0, NEXT_X1 - NEXT_X0,
          NEXT_Y1 - NEXT_Y0);
    style(ui.next_btn,
          !multi ? C_BOX_DIM : (m->zone == LZ_NEXT ? C_BTN_DOWN : C_BOX),
          !multi ? C_BOX_DIM_EDGE :
                  (m->zone == LZ_NEXT ? C_BTN_DOWN_EDGE : C_BOX_EDGE));
    place(ui.labels[LBL_NEXT], 1, NEXT_X0 + LABEL_PAD, NEXT_Y0,
          NEXT_X1 - NEXT_X0 - LABEL_PAD, NEXT_Y1 - NEXT_Y0);
    ui.set_text(ui.labels[LBL_NEXT], "下页");

    place(ui.close_btn, 0, CLOSE_X0, CLOSE_Y0, CLOSE_X1 - CLOSE_X0,
          CLOSE_Y1 - CLOSE_Y0);
    style(ui.close_btn, m->zone == LZ_CLOSE ? C_BTN_DOWN : C_BOX,
          m->zone == LZ_CLOSE ? C_BTN_DOWN_EDGE : C_BOX_EDGE);
    place(ui.labels[LBL_CLOSE], 1, CLOSE_X0 + LABEL_PAD, CLOSE_Y0,
          CLOSE_X1 - CLOSE_X0 - LABEL_PAD, CLOSE_Y1 - CLOSE_Y0);
    ui.set_text(ui.labels[LBL_CLOSE], "收起");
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
    if (trace_lines >= TRACE_MAX_LINES) return;
    if (trace_open() < 0) return;
    char buf[112];
    int n = snprintf(buf, sizeof buf,
                     "s=%d x=%d y=%d z0=%d z=%d sel=%d str=%d n=%d vis=%d\n",
                     state, (int)x, (int)y, zone, ui.menu.zone, ui.menu.sel,
                     look_v3_strength(&ui.menu), manifest_count,
                     ui.menu.visible);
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

    /* The order of the creations is the order of the layers: the rail
     * first, then the boxes, then the accents on top of their row, then
     * the labels on top of everything. */
    ui.rail = make(0, 0);
    ui.rail_edge = make(0, 0);
    for (int i = 0; i < LOOK_ROWS; i++) {
        ui.row_box[i] = make(0, 0);
        ui.row_accent[i] = make(0, 0);
    }
    ui.seg_on = make(0, 0);
    ui.seg_off = make(0, 0);
    ui.str_box = make(0, 0);
    ui.tbr_box = make(0, 0);
    ui.minus_btn = make(0, 0);
    ui.plus_btn = make(0, 0);
    for (int i = 0; i < TRACK_SEGS; i++) ui.segs[i] = make(0, 0);
    ui.prev_btn = make(0, 0);
    ui.next_btn = make(0, 0);
    ui.close_btn = make(0, 0);
    if (!ui.rail || !ui.rail_edge || !ui.seg_on || !ui.seg_off ||
        !ui.str_box || !ui.tbr_box || !ui.minus_btn || !ui.plus_btn ||
        !ui.prev_btn || !ui.next_btn || !ui.close_btn) return -5;
    for (int i = 0; i < LOOK_ROWS; i++)
        if (!ui.row_box[i] || !ui.row_accent[i]) return -5;
    for (int i = 0; i < TRACK_SEGS; i++)
        if (!ui.segs[i]) return -5;
    for (int i = 0; i < LBL_COUNT; i++) {
        ui.labels[i] = make(1, label_align(i));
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
        /* Every touch is traced, also the ones that arrive while the
         * panel is closed: a press that never reaches a control is
         * exactly what the log has to show, and a press that is only
         * traced while the panel is open cannot be told apart from a
         * press that never happened. */
        if (state == TOUCH_DOWN || state == TOUCH_UP) {
            int zone = ui.menu.zone;
            unsigned change = 0;
            if (ui.menu.visible)
                change = look_v3_touch(&ui.menu,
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
            /* A drag does not change the value on the release, so the
             * file is written when the finger leaves the track. */
            if (state == TOUCH_UP && zone == LZ_TRACK && ui.drag_dirty) {
                save_strength();
                ui.drag_dirty = 0;
            }
            if (change & LOOK_REDRAW) draw();
            if (change & LOOK_CLOSED) show(0);
        }
    } else if (ui.menu.dragging) {
        unsigned change = look_v3_drag(&ui.menu, (int)x);
        if (change & LOOK_STRENGTH) {
            apply_look(ui.menu.sel, look_v3_strength(&ui.menu));
            ui.drag_dirty = 1;
            draw();
        }
    }
}
