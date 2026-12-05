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

/* vertical layout (640x480 framebuffer) */
#define TITLE_Y0   8
#define TITLE_Y1   34
#define TITLE_W    140
#define CUR_Y0    42
#define CUR_Y1    70
#define DIV1_Y    74
#define LIST_Y0   82
#define ROW_STEP  46
#define ROW_H     42
#define PREV_Y0  360
#define PREV_Y1  384
/* the two pager buttons are separated by an empty strip, the line sits in
 * its middle so neither button looks glued to it */
#define PAGER_DIV_Y 393
#define NEXT_Y0  402
#define NEXT_Y1  426
#define DIV2_Y   430
#define TOGGLE_Y0 434
#define TOGGLE_Y1 472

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

/* The close button. Its hit area has to cover the whole label: with the
 * old numbers the right half of the two characters fell outside, and a tap
 * there did nothing at all. */
#define CLOSE_X0 (INNER_X1 - 64)
#define CLOSE_X1 (INNER_X1)
#define CLOSE_Y0 8
#define CLOSE_Y1 32
#define CLOSE_TEXT_X (CLOSE_X0 + 8)
#define CLOSE_TEXT_W 56
/* the close button reaches to the panel edge and 16 px below the label, but
 * never over the title, which ends at INNER_X0 + TITLE_W */
#define CLOSE_HIT_X0 (CLOSE_X0 - 4)
#define CLOSE_HIT_X1 (CLOSE_X1 + TOUCH_SLOP)
#define CLOSE_HIT_Y0 (CLOSE_Y0)
#define CLOSE_HIT_Y1 (CLOSE_Y1 + TOUCH_SLOP)

/* Strength bar: a floating control over the live view, outside the panel.
 * It is the only control that looks at x.
 *
 * The drawn rectangles sit inside their touch targets: the minus button is
 * 16 px wider on the left, the plus button 16 px wider on the right, and
 * the whole bar accepts a touch over its full height. */
#define STR_BAR_X0 252
#define STR_BAR_X1 556
#define STR_BAR_Y0 424
#define STR_BAR_Y1 468
#define STR_LBL_X  258
#define STR_VAL_X  306
#define MINUS_X0 366
#define MINUS_X1 400
#define TRACK_X0  404
#define TRACK_X1  504
#define PLUS_X0   508
#define PLUS_X1   544
#define TRACK_Y0  430
#define TRACK_Y1  462
#define TRACK_SEGS 10
#define SEG_H     10
/* the touch targets: the minus reaches left of its rectangle, the plus
 * reaches right of its rectangle, the track keeps its own span */
#define MINUS_HIT_X0 (MINUS_X0 - TOUCH_SLOP)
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
