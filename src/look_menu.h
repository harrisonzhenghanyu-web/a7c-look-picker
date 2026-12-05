#ifndef A7C_LOOK_MENU_H
#define A7C_LOOK_MENU_H

/* V3 picker: state machine + rail geometry.
 *
 * Pure logic, no camera symbols: the same file compiles on the host so the
 * interaction rules can be exercised without a camera.
 *
 * V3 differs from V2 in three ways that matter here:
 *   - the panel lives on the right (rail), so the live view keeps 62% of the
 *     frame untouched;
 *   - "LOOK off" is a single switch at the bottom, not a list entry (V2 drew
 *     "关闭 Look" on every row past the last real look, which is where the
 *     three "关闭 LOOK" buttons came from);
 *   - every look carries its own strength (10%..100%).
 */

#define LOOK_MAX      18
#define LOOK_ROWS     6
#define LOOK_STR_MIN  1
#define LOOK_STR_MAX  10

/* right rail */
#define RAIL_X0 396
#define RAIL_X1 640
#define RAIL_PAD 16
#define INNER_X0 (RAIL_X0 + RAIL_PAD)
#define INNER_X1 (RAIL_X1 - RAIL_PAD)

/* vertical layout (640x480 framebuffer) */
#define TITLE_Y0   8
#define TITLE_Y1   34
#define CUR_Y0    42
#define CUR_Y1    70
#define DIV1_Y    74
#define LIST_Y0   82
#define ROW_STEP  36
#define ROW_H     32
#define PREV_Y0  298
#define PREV_Y1  326
#define NEXT_Y0  326
#define NEXT_Y1  354
#define DIV2_Y   354
#define STR_LBL_Y0 358
#define STR_LBL_Y1 382
#define TRACK_Y0 382
#define TRACK_Y1 408
#define DIV3_Y   408
#define TOGGLE_Y0 412
#define TOGGLE_Y1 446
#define HINT_Y0  450
#define HINT_Y1  474

#define ROW_X0   404
#define ROW_X1   616
#define ACCENT_W 4
#define ROW_TEXT_X 418

#define CLOSE_X0 552
#define CLOSE_X1 624
#define CLOSE_Y0 8
#define CLOSE_Y1 32

#define MINUS_X0 396
#define MINUS_X1 436
#define PLUS_X0  584
#define PLUS_X1  624
#define TRACK_X0 440
#define TRACK_X1 580
#define TRACK_SEGS 10
#define SEG_H     10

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
