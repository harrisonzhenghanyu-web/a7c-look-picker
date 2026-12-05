#ifndef A7C_LOOK_MENU_H
#define A7C_LOOK_MENU_H

/* V3.1 picker: state machine + panel geometry.
 *
 * Pure logic, no camera symbols: the same file compiles on the host so the
 * interaction rules can be exercised without a camera.
 *
 * V3 differs from V2 in three ways that matter here:
 *   - the panel lives on the left, so the live view keeps the right 62%
 *     of the frame untouched;
 *   - "LOOK off" is a single switch at the bottom, not a list entry (V2
 *     drew "关闭 Look" on every row past the last real look, which is
 *     where the three "关闭 LOOK" buttons came from);
 *   - every look carries its own strength (10%..100%), and the strength
 *     bar floats over the live view instead of living inside the panel.
 *
 * Flipping the panel back to the right is RAIL_X0 = 396, RAIL_X1 = 640 and
 * EDGE_X = RAIL_X0; every other coordinate is derived from those three.
 */

#define LOOK_MAX      18
#define LOOK_ROWS     6
#define LOOK_STR_MIN  1
#define LOOK_STR_MAX  10

/* The camera reports 32767 on both axes when there is no finger on the
 * screen. A press that carries such a coordinate is not a tap. */
#define LOOK_TOUCH_INVALID 32767

/* left panel */
#define RAIL_X0 0
#define RAIL_X1 244
#define RAIL_PAD 16
#define INNER_X0 (RAIL_X0 + RAIL_PAD)
#define INNER_X1 (RAIL_X1 - RAIL_PAD)
/* the 1 px seam between the panel and the live view */
#define EDGE_X   (RAIL_X1 - 1)

/* vertical layout (640x480 framebuffer)
 *
 * V3.2 moves everything around after the second body session: the finger
 * reports the contact point, not the spot it was aimed at, and the error
 * grows towards the screen edges (at the top the contact lands below the
 * aim, at the bottom above it). The trace of that session shows the LOOK
 * switch was hit 10 times at y 424..441, and 13 presses aimed at the same
 * switch landed at y 411..424 - just above the old target band - and were
 * taken for "next page".
 *
 * So the panel now gives the two controls that live near an edge a target
 * that can absorb the whole error: the header strip is one big close
 * target, and the LOOK switch sits at the very bottom with a band that
 * reaches far enough up to catch a contact that lands 30 px high. */
#define TITLE_Y0   6
#define TITLE_Y1   32
#define TITLE_W    116
#define DIV1_Y    48
#define CUR_Y0    56
#define CUR_Y1    84
#define LIST_Y0   86
#define ROW_STEP  44
#define ROW_H     40
#define PREV_Y0  354
#define PREV_Y1  378
/* the two pager buttons are separated by an empty strip, the line sits in
 * its middle so neither button looks glued to it */
#define PAGER_DIV_Y 382
#define NEXT_Y0  386
#define NEXT_Y1  410
/* the pager gives its last pixel to the LOOK switch below it */
#define NEXT_HIT_Y1 410
#define DIV2_Y   414
/* The LOOK switch is a pill of its own, 62 px tall. At the bottom of the
 * screen the finger reports a contact up to 30 px above the spot it was
 * aimed at, so the touch target reaches 8 px above the drawn pill and the
 * text sits where the old one was, 436..460. */
#define TOGGLE_Y0 418
#define TOGGLE_Y1 478
#define TOGGLE_X0 (INNER_X0)
#define TOGGLE_X1 (INNER_X1)
#define TOGGLE_HIT_Y0 410
#define TOGGLE_HIT_Y1 478

#define ROW_X0   (RAIL_X0 + 8)
#define ROW_X1   (RAIL_X1 - 8)
#define ACCENT_W 4
#define ROW_TEXT_X (ROW_X0 + ACCENT_W + 10)

/* Touch slack.
 *
 * The body reports where the finger touches the glass, and a finger is much
 * wider than a button. The first real session on the body proved it: the
 * user aimed at the plus button and hit 15 px past its edge, and at the
 * close button 7 px below it, so neither control was ever reached (the
 * trace shows LZ_CLOSE = LZ_MINUS = LZ_PLUS = LZ_TRACK = 0 hits). Every
 * control therefore gets a touch target that is bigger than the drawn
 * rectangle. */
#define TOUCH_SLOP 16

/* The close button.
 *
 * The first real session showed how far a finger lands from the spot it
 * was aimed at: 10-25 px, and the error grows towards the screen edges
 * (at the top the contact lands below the aim, at the bottom above it).
 * The second session still could not reach it, so the button is drawn
 * large (92x44) and its touch target is now the whole header strip of the
 * panel: anything that lands near the top of the panel closes the picker.
 * The title is not a control, so it may sit inside that strip; the current
 * selection line below it stays outside. */
#define CLOSE_X0 136
#define CLOSE_X1 (INNER_X1)
#define CLOSE_Y0 0
#define CLOSE_Y1 44
#define CLOSE_TEXT_X (CLOSE_X0 + 8)
#define CLOSE_TEXT_W 76
/* the target is the whole header strip, but it stops above the current
 * selection line, which has to stay readable */
#define CLOSE_HIT_X0 (RAIL_X0)
#define CLOSE_HIT_X1 (RAIL_X1)
#define CLOSE_HIT_Y0 0
#define CLOSE_HIT_Y1 54

/* Strength bar: a floating control over the live view, outside the panel.
 * It is the only control that looks at x.
 *
 * Everything here grew: the bar is 52 px tall, the minus and the plus are
 * 46x42, and the track is 110 px wide (11 px per step). The bar accepts a
 * touch over its whole height, so a vertical aiming error of 25 px still
 * lands on the control the finger meant. */
#define STR_BAR_X0 252
#define STR_BAR_X1 566
#define STR_BAR_Y0 420
#define STR_BAR_Y1 472
#define STR_LBL_X  258
#define STR_VAL_X  302
#define MINUS_X0 350
#define MINUS_X1 396
#define TRACK_X0  400
#define TRACK_X1  510
#define PLUS_X0   514
#define PLUS_X1   560
#define TRACK_Y0  426
#define TRACK_Y1  466
#define TRACK_SEGS 10
#define SEG_H     12
/* the touch targets: the minus reaches left of its rectangle, the plus
 * reaches right of its rectangle, the track keeps its own span */
#define MINUS_HIT_X0 (MINUS_X0 - 8)
#define MINUS_HIT_X1 (TRACK_X0)
#define TRACK_HIT_X0 (TRACK_X0)
#define TRACK_HIT_X1 (TRACK_X1)
#define PLUS_HIT_X0  (TRACK_X1)
#define PLUS_HIT_X1  (PLUS_X1 + TOUCH_SLOP)

enum look_zone {
    LZ_NONE = 0,
    LZ_ROW,
    LZ_PREV,
    LZ_NEXT,
    LZ_TRACK,
    LZ_MINUS,
    LZ_PLUS,
    LZ_TOGGLE,
    LZ_CLOSE
};

enum look_change {
    LOOK_REDRAW   = 1,
    LOOK_OPENED   = 2,
    LOOK_CLOSED   = 4,
    LOOK_APPLIED  = 8,   /* the selected slot changed */
    LOOK_STRENGTH = 16   /* the strength changed */
};

struct look_v3 {
    int visible;
    int count;                       /* looks in the active package */
    int sel;                         /* 0 = look off, 1..count */
    int last;                        /* last non-zero selection */
    int page;
    int strength[LOOK_MAX + 1];      /* per look, LOOK_STR_MIN..LOOK_STR_MAX */
    int zone;                        /* control under the finger */
    int zone_row;
    int dragging;
    int touch_ready, touching;
    unsigned hold_start, last_sample;
    int have_sample, released, pending, fired;
};

void look_v3_init(struct look_v3 *m, int count);
/* The panel accepts presses once the finger has been seen off the screen. */
void look_v3_arm(struct look_v3 *m);
void look_v3_set_count(struct look_v3 *m, int count);
int  look_v3_page_count(const struct look_v3 *m);
int  look_v3_page_top(const struct look_v3 *m);
int  look_v3_strength(const struct look_v3 *m);
int  look_v3_row_at(int top, int count, int x, int y);
int  look_v3_strength_from_x(int x);
unsigned look_v3_hold(struct look_v3 *m, unsigned now_ms, int pressed);
unsigned look_v3_touch(struct look_v3 *m, int down, int x, int y);
unsigned look_v3_drag(struct look_v3 *m, int x);
unsigned look_v3_close(struct look_v3 *m);

#endif
