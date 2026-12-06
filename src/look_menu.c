#include "look_menu.h"

/* V3 interaction rules. Everything the finger can hit is resolved here; the
 * drawing layer only reflects the resulting state. */

#define HOLD_MS 2000u

static int clampi(int v, int lo, int hi) {
    return v < lo ? lo : (v > hi ? hi : v);
}

void look_v3_init(struct look_v3 *m, int count) {
    int i;
    m->visible = 0;
    m->count = clampi(count, 0, LOOK_MAX);
    m->sel = 0;
    m->last = 0;
    m->page = 0;
    for (i = 0; i <= LOOK_MAX; i++) m->strength[i] = LOOK_STR_MAX;
    m->zone = LZ_NONE;
    m->zone_row = -1;
    m->dragging = 0;
    m->touch_ready = 0;
    m->touching = 0;
    m->hold_start = m->last_sample = 0;
    m->have_sample = m->released = m->pending = m->fired = 0;
}

/* The panel takes presses again as soon as the finger has been seen off
 * the screen. The overlay calls this every frame while the finger is up,
 * so the first tap after opening the picker already works.
 *
 * The old code armed the panel only when it saw a release. That made the
 * first tap after opening do nothing at all: the press was dropped, the
 * release armed the panel, and only the second tap reached a control.
 * On the body this is what made the strength buttons and the close
 * button look dead. */
void look_v3_arm(struct look_v3 *m) {
    m->touch_ready = 1;
}

void look_v3_set_count(struct look_v3 *m, int count) {
    m->count = clampi(count, 0, LOOK_MAX);
    if (m->sel > m->count) {
        m->sel = 0;
        m->last = 0;
    }
    if (m->page >= look_v3_page_count(m)) m->page = look_v3_page_count(m) - 1;
    if (m->page < 0) m->page = 0;
}

int look_v3_page_count(const struct look_v3 *m) {
    if (m->count <= 0) return 1;
    return (m->count + LOOK_ROWS - 1) / LOOK_ROWS;
}

int look_v3_page_top(const struct look_v3 *m) {
    int page = clampi(m->page, 0, look_v3_page_count(m) - 1);
    return page * LOOK_ROWS;
}

/* Strength of the look that is currently in effect (or the last one used). */
int look_v3_strength(const struct look_v3 *m) {
    int slot = m->sel ? m->sel : m->last;
    if (slot < 1 || slot > LOOK_MAX) return LOOK_STR_MAX;
    return m->strength[slot];
}

/* Row under the finger, or -1. The rail is the only place that reacts, so
 * every row control spans the full rail width and only y decides. */
int look_v3_row_at(int top, int count, int x, int y) {
    if (x < RAIL_X0 || x >= RAIL_X1) return -1;
    if (y < LIST_Y0 || y >= LIST_Y0 + LOOK_ROWS * ROW_STEP) return -1;
    /* The band of a row is the whole 44 px step, not just the 40 px of
     * the drawn box: the 4 px between two boxes belongs to the list as
     * well. A dead strip there would swallow a press and make the finger
     * land on the row below it the second time round. */
    int row = (y - LIST_Y0) / ROW_STEP;
    int index = top + row;
    if (index < 0 || index >= count) return -1;
    return row;
}

/* Map a track position to a strength step. The track is split into
 * LOOK_STR_MAX equal segments, so the segment the finger is on is exactly
 * the step that lights up. */
int look_v3_strength_from_x(int x) {
    if (x < TRACK_X0) x = TRACK_X0;
    if (x > TRACK_X1) x = TRACK_X1;
    int span = TRACK_X1 - TRACK_X0;
    int v = LOOK_STR_MIN + ((x - TRACK_X0) * LOOK_STR_MAX) / span;
    return clampi(v, LOOK_STR_MIN, LOOK_STR_MAX);
}

static unsigned strength_delta(struct look_v3 *m, int delta) {
    int slot = m->sel ? m->sel : m->last;
    if (slot < 1 || slot > LOOK_MAX) return 0;
    int v = clampi(m->strength[slot] + delta, LOOK_STR_MIN, LOOK_STR_MAX);
    if (v == m->strength[slot]) return 0;
    m->strength[slot] = v;
    return LOOK_STRENGTH | LOOK_REDRAW;
}

unsigned look_v3_close(struct look_v3 *m) {
    if (!m->visible) return 0;
    m->visible = 0;
    m->touch_ready = 0;
    m->touching = 0;
    m->zone = LZ_NONE;
    m->zone_row = -1;
    m->dragging = 0;
    return LOOK_CLOSED | LOOK_REDRAW;
}

unsigned look_v3_hold(struct look_v3 *m, unsigned now_ms, int pressed) {
    if (m->have_sample && now_ms - m->last_sample > 250u)
        m->pending = 0;               /* the native screen swallowed a sample */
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
        m->hold_start = now_ms;
        return 0;
    }
    if (now_ms - m->hold_start < HOLD_MS) return 0;
    m->fired = 1;
    if (m->visible) return look_v3_close(m);
    m->visible = 1;
    m->zone = LZ_NONE;
    m->zone_row = -1;
    m->touch_ready = m->touching = 0;
    m->dragging = 0;
    int index = m->sel > 0 ? m->sel - 1 : (m->last > 0 ? m->last - 1 : 0);
    m->page = index / LOOK_ROWS;
    return LOOK_OPENED | LOOK_REDRAW;
}

unsigned look_v3_touch(struct look_v3 *m, int down, int x, int y) {
    if (!m->visible) return 0;
    if (!down) {
        int zone = m->zone, row = m->zone_row;
        m->touch_ready = 1;            /* must be unconditional: the touch
                                       * panel swallows the first press */
        m->touching = 0;
        m->zone = LZ_NONE;
        m->zone_row = -1;
        m->dragging = 0;
        switch (zone) {
        case LZ_CLOSE:
            return look_v3_close(m);
        case LZ_TOGGLE:
            /* The switch has two segments, the way the camera's own menu
             * puts its tabs there: 开 turns the look on, 关 turns it off
             * but keeps the pick. */
            if (row == 0) {
                if (!m->last) {
                    /* Nothing has been picked yet. "开" turns the first
                     * look of the page on, so the switch is never a
                     * control that lights up and does nothing. */
                    if (m->count <= 0) return LOOK_REDRAW;
                    m->last = look_v3_page_top(m) + 1;
                }
                m->sel = m->last;      /* bring it back */
            } else {
                m->sel = 0;           /* switch the look off, keep the pick */
            }
            return LOOK_APPLIED | LOOK_REDRAW;
        case LZ_PREV:
            if (m->page > 0) m->page--;
            return LOOK_REDRAW;
        case LZ_NEXT:
            if (m->page + 1 < look_v3_page_count(m)) m->page++;
            return LOOK_REDRAW;
        case LZ_MINUS:
            return strength_delta(m, -1);
        case LZ_PLUS:
            return strength_delta(m, +1);
        case LZ_TRACK:
            return LOOK_REDRAW;        /* the value was applied on press */
        case LZ_ROW: {
            int index = look_v3_page_top(m) + row;
            if (index < 0 || index >= m->count) return LOOK_REDRAW;
            m->sel = m->last = index + 1;
            m->page = index / LOOK_ROWS;
            return LOOK_APPLIED | LOOK_REDRAW;
        }
        default:
            return LOOK_REDRAW;
        }
    }

    /* A press without a position is the panel waking up, not a tap: the
     * camera reports 32767 on both axes when the finger is gone. Arm the
     * panel and ignore the event. */
    if (x >= LOOK_TOUCH_INVALID || y >= LOOK_TOUCH_INVALID) {
        look_v3_arm(m);
        return 0;
    }

    if (!m->touch_ready) return 0;
    m->touching = 1;
    m->zone = LZ_NONE;
    m->zone_row = -1;

    /* The strength toolbar floats over the live view, outside the
     * panel, so it is tested before the panel: a press there is nowhere
     * near the panel.
     *
     * Inside the toolbar the minus is tested first, then the plus, then
     * the slider. The order does not matter for the boxes themselves -
     * the three targets do not overlap - but it is what makes an
     * overshoot land on the minus: the minus target reaches up to the
     * slider, so a press that is 40 px to the right of the glyph still
     * decrements instead of jumping the value to the far end.
     *
     * The panel itself only reacts inside the rail. A tap in the rest of
     * the live view belongs to the camera and must not reach a control:
     * with a y-only test the tap-to-focus gesture used to flip the LOOK
     * switch.
     *
     * The bands are tested from the bottom up, because the bottom of the
     * screen is where the finger lands furthest from the spot it was
     * aimed at: the lower row owns the press first.
     *
     * The pager sits in two rows. The close button takes the whole right
     * column of both rows, the page buttons the rest of the width, so an
     * aim that is 30 px to the right of the text of the upper button
     * still reaches the upper button instead of the lower one. */
    if (y >= TBR_Y0 && y < TBR_Y1 && x >= TBR_HIT_X0 && x < TBR_HIT_X1) {
        if (x >= MINUS_HIT_X0 && x < MINUS_HIT_X1) {
            m->zone = LZ_MINUS;
        } else if (x >= PLUS_HIT_X0 && x < PLUS_HIT_X1) {
            m->zone = LZ_PLUS;
        } else if (x >= TRACK_X0 && x < TRACK_X1) {
            m->zone = LZ_TRACK;
            m->dragging = 1;
            return strength_delta(m, look_v3_strength_from_x(x) - look_v3_strength(m));
        }
        return LOOK_REDRAW;
    }

    if (x < RAIL_X0 || x >= RAIL_X1) return LOOK_REDRAW;

    if (y >= PREV_Y0 && y < NEXT_Y1) {
        if (x >= CLOSE_X0 && x < CLOSE_X1) {
            m->zone = LZ_CLOSE;
            return LOOK_REDRAW;
        }
        if (y >= NEXT_Y0) {
            if (x >= NEXT_X0 && x < NEXT_X1) m->zone = LZ_NEXT;
            return LOOK_REDRAW;
        }
        if (x >= PREV_X0 && x < PREV_X1) m->zone = LZ_PREV;
        return LOOK_REDRAW;
    }
    /* The strength row in the panel is the value now - a readout, not
     * a control. The controls float over the live view, further up. */
    if (y >= STR_ROW_Y0 && y < STR_ROW_Y1) {
        return LOOK_REDRAW;
    }
    if (y >= SEG_Y0 && y < SEG_Y1) {
        m->zone = LZ_TOGGLE;
        m->zone_row = (x >= SEG_OFF_X0) ? 1 : 0;
        return LOOK_REDRAW;
    }
    {
        int row = look_v3_row_at(look_v3_page_top(m), m->count, x, y);
        if (row >= 0) {
            m->zone = LZ_ROW;
            m->zone_row = row;
        }
    }
    return LOOK_REDRAW;
}

/* Called every frame while the finger is on the slider.
 *
 * The body does not always report where the finger is: while a press
 * lasts a frame longer than the event that announced it, the position
 * comes back out of range, and the value used to jump to the far end of
 * the slider - the strength was pinned at the minimum, and the minus
 * button then had nothing left to do. That is what the log of the V3.5
 * retest shows: two presses on the slider ended at 10%.
 *
 * A position that is still close to the slider is taken (and clamped at
 * the ends); a position that is somewhere else entirely is ignored. */
unsigned look_v3_drag(struct look_v3 *m, int x) {
    if (!m->visible || !m->dragging) return 0;
    if (x < TRACK_X0 - TOUCH_SLOP || x > TRACK_X1 + TOUCH_SLOP) return 0;
    return strength_delta(m, look_v3_strength_from_x(x) - look_v3_strength(m));
}
