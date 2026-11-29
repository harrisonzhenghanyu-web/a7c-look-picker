/* a7c-look-ui.so - on-camera LOOK picker overlay for ILCE-7C FW 2.00.
 * Loaded by the RAM loader into im.elf, attaches on the native UI thread.
 * Draws with owned Sony widgets; reads MENU/touch read-only; applies a slot
 * through zvc_fl4_a7c.ko with write(0x7E5D, {0x7E5D, NEUTRAL, slot}, 12).
 */
#define _GNU_SOURCE
#include "look_menu.h"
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

static int menu_pressed(void *keys) {
    if (!event_status) return -1;
    return event_status(keys, 2, MENU_EVENT, 0);
}

static uint32_t now_ms(void) {
    struct timespec t;
    if (syscall(SYS_clock_gettime, CLOCK_MONOTONIC, &t)) return 0;
    return (uint32_t)((uint64_t)t.tv_sec * 1000u + (unsigned)t.tv_nsec / 1000000u);
}

#define NEUTRAL_WORD (9u | (9u << 5) | (9u << 10) | (9u << 15) | (0u << 20) | (10u << 24))

__attribute__((visibility("default")))
volatile uint32_t a7c_look_dbg_v1[8];

/* FD_APPLY takes the packed adjust word in r1 and the slot in r2: the kernel
 * hook reads the argument registers and never dereferences a buffer. */
static int lay_slot(int slot) {
    register uint32_t r0 __asm__("r0") = 0x7E5Du;
    register uint32_t r1 __asm__("r1") = (uint32_t)NEUTRAL_WORD;
    register uint32_t r2 __asm__("r2") = (uint32_t)(slot < 0 ? 0 : slot);
    register uint32_t r7 __asm__("r7") = 4u; /* __NR_write */
    __asm__ volatile("svc #0" : "+r"(r0) : "r"(r1), "r"(r2), "r"(r7) : "memory");
    a7c_look_dbg_v1[4] = r0;
    return (int)r0;
}

static struct {
    void *system, *keys, *layer, *ticker, *ticker_layer;
    void *background, *card_border, *card_panel, *header_accent, *header_divider;
    void *panels[6], *accents[6], *labels[10], *page_btn, *close_btn, *toggle_btn;
    uint32_t layer_id, ticker_layer_id, tid, started, last_tick, ticks, last_menu, last_touch;
    int attached, running;
    int touch_tracking;      /* 1 = tracking a press */
    int touch_row;
    uintptr_t vtable[42];
    struct look_menu menu;
    char texts[10][80];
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
    void *p = dlsym(RTLD_DEFAULT, name);
    return p;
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

static const unsigned char C_BG[4] = {8, 10, 14, 148};
static const unsigned char C_BORDER[4] = {84, 92, 106, 224};
static const unsigned char C_CARD[4] = {18, 22, 29, 230};
static const unsigned char C_ACCENT[4] = {234, 106, 28, 255};
static const unsigned char C_DIV[4] = {58, 66, 78, 200};
static const unsigned char C_ROW[4] = {30, 36, 46, 226};
static const unsigned char C_ROW_ACTIVE[4] = {58, 44, 24, 236};
static const unsigned char C_ROW_PRESSED[4] = {234, 114, 36, 245};
static const unsigned char C_PILL[4] = {42, 49, 62, 232};
static const unsigned char C_PILL_PRESSED[4] = {92, 104, 122, 248};
static const unsigned char C_ORANGE[4] = {234, 140, 42, 255};
static const unsigned char C_MUTED[4] = {68, 76, 90, 200};

static void draw(void) {
    const struct look_menu *m = &ui.menu;
    place(ui.background, 0, 0, 0, 640, 480);
    ui.set_color(ui.background, C_BG);
    place(ui.card_border, 0, 54, 34, 532, 412);
    ui.set_color(ui.card_border, C_BORDER);
    place(ui.card_panel, 0, 56, 36, 528, 408);
    ui.set_color(ui.card_panel, C_CARD);
    place(ui.header_accent, 0, 56, 36, 528, 4);
    ui.set_color(ui.header_accent, C_ACCENT);
    place(ui.header_divider, 0, 76, 86, 488, 1);
    ui.set_color(ui.header_divider, C_DIV);

    const char *current = m->sel > 0 ? look_name(m->sel - 1) : "關閉";
    snprintf(ui.texts[0], sizeof ui.texts[0], "LOOK %d/%d | %s | 槽 %d",
             m->page + 1, LOOK_PAGES, current, m->sel);
    place(ui.labels[0], 1, 76, 48, 488, 34);
    ui.set_text(ui.labels[0], ui.texts[0]);

    for (int row = 0; row < LOOK_ROWS; row++) {
        int index = m->page * LOOK_ROWS + row;
        int y = 98 + row * 54, w = 488, h = 46;
        int active = index < LOOK_COUNT && m->sel == index + 1;
        const unsigned char *color = C_ROW;
        if (m->selected == row) color = C_ROW_PRESSED;
        else if (active) color = C_ROW_ACTIVE;
        place(ui.panels[row], 0, 76, y, w, h);
        ui.set_color(ui.panels[row], color);
        place(ui.accents[row], 0, 76, y, 5, h);
        ui.set_color(ui.accents[row], active ? C_ORANGE : C_MUTED);
        if (index < LOOK_COUNT)
            snprintf(ui.texts[row + 1], sizeof ui.texts[0], "%02d  %s",
                     index + 1, look_name(index));
        else if (index == LOOK_COUNT)
            snprintf(ui.texts[row + 1], sizeof ui.texts[0], "關閉 Look（回原廠）");
        else
            ui.texts[row + 1][0] = 0;
        place(ui.labels[row + 1], 1, 76 + 22, y + 8, w - 38, h - 14);
        ui.set_text(ui.labels[row + 1], ui.texts[row + 1]);
    }

    place(ui.toggle_btn, 0, 76, 386, 150, 42);
    ui.set_color(ui.toggle_btn, m->selected == 5 ? C_PILL_PRESSED : C_PILL);
    place(ui.labels[6], 1, 92, 392, 120, 30);
    ui.set_text(ui.labels[6], m->sel ? "Look 開" : "Look 關");

    place(ui.close_btn, 0, 238, 386, 150, 42);
    ui.set_color(ui.close_btn, m->selected == 6 ? C_PILL_PRESSED : C_PILL);
    place(ui.labels[7], 1, 254, 392, 120, 30);
    ui.set_text(ui.labels[7], "關閉");

    place(ui.page_btn, 0, 400, 386, 164, 42);
    ui.set_color(ui.page_btn, m->selected == 7 ? C_PILL_PRESSED : C_PILL);
    snprintf(ui.texts[8], sizeof ui.texts[8], "下頁 %d/%d",
             ((m->page + 1) % LOOK_PAGES) + 1, LOOK_PAGES);
    place(ui.labels[8], 1, 414, 392, 136, 30);
    ui.set_text(ui.labels[8], ui.texts[8]);
}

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
    look_menu_init(&ui.menu);

    ui.layer_id = ui.make_id("A7C_LOOK_PICK_V2");
    ui.layer = ui.create_layer(system, &ui.layer_id);
    if (!ui.layer) return -4;
    ui.layer_active(ui.layer, 0);
    ui.layer_clear(ui.layer, 1);

    ui.background = make(0);
    ui.card_border = make(0);
    ui.card_panel = make(0);
    ui.header_accent = make(0);
    ui.header_divider = make(0);
    ui.page_btn = make(0);
    ui.close_btn = make(0);
    ui.toggle_btn = make(0);
    if (!ui.background || !ui.card_border || !ui.card_panel || !ui.header_accent ||
        !ui.header_divider || !ui.page_btn || !ui.close_btn || !ui.toggle_btn) return -5;
    for (int i = 0; i < 6; i++) {
        ui.panels[i] = make(0);
        ui.accents[i] = make(0);
        if (!ui.panels[i] || !ui.accents[i]) return -5;
    }
    for (int i = 0; i < 10; i++) {
        ui.labels[i] = make(1);
        if (!ui.labels[i]) return -5;
    }

    ui.ticker = calloc(1, 0x200u);
    if (!ui.ticker) return -5;
    if (!ui.widget_ctor) return -5;
    ui.widget_ctor(ui.ticker);
    uintptr_t *original = *(uintptr_t **)ui.ticker;
    uintptr_t expected = (uintptr_t)api("_ZN2ux6wgtsys10WidgetBase9onAnimateEv");
    if (!original || !expected || original[32] != expected) return -6;
    memcpy(ui.vtable, original - 2, sizeof ui.vtable);
    ui.vtable[34] = (uintptr_t)tick;
    *(uintptr_t **)ui.ticker = ui.vtable + 2;

    ui.ticker_layer_id = ui.make_id("A7C_LOOK_PICK_TICK_V2");
    ui.ticker_layer = ui.create_layer(system, &ui.ticker_layer_id);
    if (!ui.ticker_layer) return -4;
    ui.layer_clear(ui.ticker_layer, 0);
    ui.set_layer(ui.ticker, &ui.ticker_layer_id);
    ui.layer_active(ui.ticker_layer, 1);

    ui.attached = ui.running = 1;
    ui.set_animate(ui.ticker, 1);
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
        unsigned change = look_menu_hold(&ui.menu, now, pressed == 1 ? 1 : 0);
        if (change & (LOOK_OPENED | LOOK_REDRAW)) draw();
        if (change & LOOK_OPENED) show(1);
        if (change & LOOK_CLOSED) show(0);
    }

    short x = 32767, y = 32767;
    ui.mouse_position(ui.system, 0, &x, &y);
    int state = ui.mouse_state(ui.system, 0, 0);
    if ((uint32_t)state != ui.last_touch) {
        ui.last_touch = (uint32_t)state;
        if (ui.menu.visible && (state == 5 || state == 6)) {
            a7c_look_dbg_v1[1]++;
            a7c_look_dbg_v1[2] = (uint32_t)(ui.menu.selected + 1);
            unsigned change = look_menu_touch(&ui.menu, state == 5 ? 1 : 0, x, y);
            if (change & LOOK_APPLIED) {
                a7c_look_dbg_v1[3] = (uint32_t)ui.menu.sel;
                int rc = lay_slot(ui.menu.sel);
                a7c_look_dbg_v1[rc ? 7 : 6]++;
            }
            if (change & LOOK_REDRAW) draw();
            if (change & LOOK_CLOSED) show(0);
        }
    }
}
