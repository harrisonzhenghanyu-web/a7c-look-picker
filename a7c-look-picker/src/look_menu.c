#include "look_menu.h"

/* Slot order matches zvc_fl4_a7c.ko: slot N == index N-1. */
static const char *const look_names[LOOK_COUNT] = {
    "冷調標準",        /* 1  zv1m2-st */
    "通透人像",        /* 2  zv1m2-pt */
    "中性負片",        /* 3  zv1m2-nt */
    "膠片暖調",        /* 4  zv1m2-fl */
    "電影清冷",        /* 5  sony-fl2 */
    "電影暖調(預設)",  /* 6  sony-fl3 */
    "zv1m2-in",        /* 7 */
    "zv1m2-sh",        /* 8 */
    "ClassicChrome",   /* 9 */
    "ClassicNeg",      /* 10 */
    "NostalgicNeg",    /* 11 */
    "Astia",           /* 12 */
    "Velvia",          /* 13 */
    "ProNegHi",        /* 14 */
    "ProNegStd",       /* 15 */
    "Provia",          /* 16 */
    "GR_Positive",     /* 17 */
    "GR_Negative"      /* 18 */
};

#define HOLD_MS 2000u

const char *look_name(int index) {
    return index >= 0 && index < LOOK_COUNT ? look_names[index] : (const char *)0;
}

void look_menu_init(struct look_menu *m) {
    m->visible = m->page = m->sel = m->last = 0;
    m->selected = -1;
    m->touch_ready = m->touching = m->touch_row = m->touch_cancelled = 0;
    m->last_sample = m->hold_started = 0;
    m->have_sample = m->released = m->pending = m->fired = 0;
}

unsigned look_menu_close(struct look_menu *m) {
    if (!m->visible) return 0;
    m->visible = m->touch_ready = m->touching = 0;
    m->selected = m->touch_row = -1;
    return LOOK_CLOSED;
}

unsigned look_menu_hold(struct look_menu *m, unsigned now_ms, int pressed) {
    if (m->have_sample && now_ms - m->last_sample > 250u)
        m->pending = 0;               /* native screen gap: restart the hold */
    m->last_sample = now_ms;
    m->have_sample = 1;
    if (!pressed) {
        m->released = 1;
        m->pending = m->fired = 0;
        return 0;
    }
    if (!m->released || m->fired) return 0;
    if (!m->pending) {
        m->pending = 1;
        m->hold_started = now_ms;
        return 0;
    }
    if (now_ms - m->hold_started < HOLD_MS) return 0;
    m->fired = 1;
    if (m->visible) return look_menu_close(m);
    m->visible = 1;
    m->page = 0;
    m->selected = -1;
    m->touch_ready = m->touching = m->touch_cancelled = 0;
    m->touch_row = -1;
    return LOOK_OPENED | LOOK_REDRAW;
}

int look_menu_hit(int page, int x, int y) {
    (void)page;
    if (x >= 76 && x < 564 && y >= 98 && y < 98 + LOOK_ROWS * 54)
        return (y - 98) % 54 < 46 ? (y - 98) / 54 : -1;
    if (y >= 386 && y < 428) {
        if (x >= 76 && x < 226) return 5;              /* look on/off */
        if (x >= 238 && x < 388) return 6;             /* close overlay */
        if (x >= 400 && x < 564) return 7;             /* next page */
    }
    return -1;
}

/* Rows 0..LOOK_ROWS-1 of a page; index 18 is "look off", index 19 blank. */
unsigned look_menu_activate(struct look_menu *m, int row) {
    if (row == 5) {
        if (m->sel) {
            m->last = m->sel;
            m->sel = 0;
        } else {
            m->sel = m->last ? m->last : 1;
        }
        return LOOK_APPLIED | LOOK_REDRAW;
    }
    if (row == 6) return look_menu_close(m);
    if (row == 7) {
        m->page = (m->page + 1) % LOOK_PAGES;
        return LOOK_REDRAW;
    }
    if (row >= 0 && row < LOOK_ROWS) {
        int index = m->page * LOOK_ROWS + row;
        if (index < LOOK_COUNT) {
            m->sel = m->last = index + 1;
            return LOOK_APPLIED | LOOK_REDRAW;
        }
        if (index == LOOK_COUNT) {
            if (m->sel) {
                m->last = m->sel;
                m->sel = 0;
                return LOOK_APPLIED | LOOK_REDRAW;
            }
            return LOOK_REDRAW;
        }
    }
    return LOOK_REDRAW;
}

unsigned look_menu_touch(struct look_menu *m, int down, int x, int y) {
    if (!m->visible) return 0;
    if (!down) {
        m->touch_ready = 1;
        if (!m->touching) return 0;
        int row = m->touch_row, cancelled = m->touch_cancelled;
        m->touching = 0;
        m->selected = m->touch_row = -1;
        return !cancelled && row >= 0 ? look_menu_activate(m, row) : LOOK_REDRAW;
    }
    if (!m->touch_ready) return 0;
    int row = x >= 0 && x < 640 && y >= 0 && y < 480 ? look_menu_hit(m->page, x, y) : -1;
    if (!m->touching) {
        m->touching = 1;
        m->touch_row = row;
        m->touch_cancelled = row < 0;
    } else if (row != m->touch_row) {
        m->touch_cancelled = 1;
    }
    m->selected = m->touch_cancelled ? -1 : row;
    return LOOK_REDRAW;
}
