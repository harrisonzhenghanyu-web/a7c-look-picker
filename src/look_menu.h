/* a7c-look-v3.so - on-camera LOOK picker for ILCE-7C FW 2.00.
 *
 * V3 overlay: a translucent rail on the left 35% of the frame, the live view
 * keeps the right 65% untouched. One switch turns the look off, every look
 * carries its own strength.
 *
 * The look list is not compiled into this module any more: the catalogue is
 * loaded on the camera by zvc_v3_loader from an external package, which also
 * writes a manifest this module reads at attach time.
 *
 * Loaded by the RAM loader into im.elf, attaches on the native UI thread.
 */
#ifndef A7C_LOOK_MENU_H
#define A7C_LOOK_MENU_H

/* V3.5 picker: state machine + panel geometry.
 *
 * Pure logic, no camera symbols: the same file compiles on the host so the
 * interaction rules can be exercised without a camera.
 *
 * V3.5 changes the bottom of the panel and nothing else.
 *
 * The body told us why the two controls the user could not reach - the
 * previous-page button and the strength minus - were the two controls that
 * sat at the far left of the panel, at x 4..69 and x 4..32:
 *
 *   - the finger lands 10 to 30 px to the right of the spot it was aimed
 *     at (measured on 41 presses of a real session: the contact for the
 *     same button scattered over 40 px), so a control that starts at the
 *     edge of the screen is the hardest one to hit;
 *   - the user aims at the *text* of a button, and the text of a button
 *     that is 4 px from the edge of the screen is 30 px from the middle
 *     of the panel, where the finger lands 30 px further right - on the
 *     button next to it. That is exactly what the log shows: six presses
 *     meant for the previous page all landed on the next page.
 *
 * So V3.5 puts the two page buttons back into the shape the user knew
 * from V3.2 - wide bars, one above the other, both spanning the panel -
 * and gives the strength row three big targets instead of two small ones
 * and a thin slider:
 *
 *   - the previous-page bar spans the whole panel, so no aim can miss it;
 *   - the next-page bar sits under it, the row decides which one is meant;
 *   - the close button keeps its place at the bottom right, where the
 *     user already hits it every time;
 *   - the strength row is 42 px tall: the minus and the plus are 46 px
 *     wide (the size that worked in V3.2, where the user hit the minus
 *     15 times in a row), and the slider in between answers over the whole
 *     box, so a press on the value sets the strength instead of falling
 *     into a dead strip.
 *
 * Every coordinate is derived from RAIL_X0 / RAIL_X1, so putting the panel
 * back on the right is three constants.
 */

#define LOOK_MAX      18
/* Six looks per page: 18 looks then fill exactly three pages, and the
 * bottom row of buttons moves 44 px clear of the bottom edge of the
 * screen. That edge is where the finger reports its contact up to 26 px
 * above the spot it was aimed at, and the buttons were unreachable
 * there. */
#define LOOK_ROWS     6
#define LOOK_STR_MIN  1
#define LOOK_STR_MAX  10

/* The camera reports 32767 on both axes when there is no finger on the
 * screen. A press that carries such a coordinate is not a tap. */
#define LOOK_TOUCH_INVALID 32767

/* The panel: on the left, the way it was up to V3.2.
 *
 * Every coordinate is derived from RAIL_X0 / RAIL_X1, so moving the panel
 * back to the right is three constants. */
#define RAIL_X1 228
#define RAIL_X0 0
#define RAIL_PAD 4
#define INNER_X0 (RAIL_X0 + RAIL_PAD)
#define INNER_X1 (RAIL_X1 - 12)
/* the 1 px seam between the panel and the live view: it always sits on the
 * edge of the panel that faces the live view */
#define EDGE_X   (RAIL_X1 - 1)

/* The edge of every box, in px. */
#define BOX_EDGE 1

/* title row: the name on the left, the position on the right */
#define TITLE_Y0   4
#define TITLE_Y1   32
#define TITLE_W    104
#define COUNTER_W  56
/* the counter sits after the title, not at the far edge: every label on
 * this body is left aligned, so the position of a label is given by the
 * box it is drawn in */
#define COUNTER_X0 (INNER_X0 + TITLE_W)

/* The text inside a box keeps this much distance to the frame. */
#define LABEL_PAD  8

/* the two-way switch under the title: LOOK 开 / LOOK 关 */
#define SEG_Y0    36
#define SEG_Y1    62
#define SEG_GAP   8
#define SEG_W     ((INNER_X1 - INNER_X0 - SEG_GAP) / 2)
#define SEG_ON_X0 (INNER_X0)
#define SEG_ON_X1 (INNER_X0 + SEG_W)
#define SEG_OFF_X0 (SEG_ON_X1 + SEG_GAP)
#define SEG_OFF_X1 (INNER_X1)

/* the list.
 *
 * The step is 44 px and it cannot be shorter: 119 row presses of a real
 * session landed 0..42 px inside the band, so a shorter step would make
 * the list pick the wrong look.
 *
 * The drawn box is 40 px, the band is the full 44 px: the 4 px between
 * two boxes belongs to the list as well, so there is no dead strip that
 * swallows a press. */
#define LIST_Y0   66
#define ROW_STEP  44
#define ROW_H     40
#define ROW_X0    (RAIL_X0 + 4)
#define ROW_X1    (RAIL_X1 - 12)
#define ACCENT_W  4
/* the number comes first, then the name */
#define ROW_TEXT_X (ROW_X0 + 20)
#define ROW_TEXT_W (ROW_X1 - ROW_TEXT_X - 4)

/* Strength: one row of 42 px - "-" / the value on a slider / "+".
 *
 * The minus and the plus are 46 px wide: that is the width the user hit
 * 15 times in a row in V3.2, where the bar floated over the live view.
 * In V3.4 they were 28 px wide and the user never reached the minus.
 *
 * The slider answers over the whole box, the value included: a press on
 * the value sets the strength from the x it landed on. A press that falls
 * into the space between the two buttons would be a press that does
 * nothing at all, and that is what the user complained about. */
#define STR_ROW_Y0 332
#define STR_ROW_Y1 374
#define MINUS_X0 (INNER_X0)
#define MINUS_X1 (INNER_X0 + 46)
#define STR_LBL_X (MINUS_X1 + 8)
#define STR_LBL_W 104
#define PLUS_X0  (INNER_X1 - 46)
#define PLUS_X1  (INNER_X1)

/* the slider bar under the value: ten little cells, so the steps of the
 * finger are visible */
#define TRACK_X0 (STR_LBL_X)
#define TRACK_X1 (STR_LBL_X + STR_LBL_W)
#define TRACK_Y0 362
#define TRACK_Y1 372
#define TRACK_SEGS 10
#define SEG_H     10
/* the slider answers over the whole box, not only over the bar */
#define TRACK_HIT_Y0 (STR_ROW_Y0)
#define TRACK_HIT_Y1 (STR_ROW_Y1)

/* The pager at the bottom: 上页 / 下页 / 收起.
 *
 * The two page buttons are bars, one above the other, and both span the
 * panel. Side by side they were 65 px wide, and the finger that misses
 * one of them lands on the other - that is what the log of the last
 * session shows. Stacked, the aim does not have to be right in x: the
 * row alone decides which one is meant.
 *
 * The close button keeps the bottom right corner, the place where the
 * user already hits it. */
#define PREV_Y0 376
#define PREV_Y1 402
#define PREV_X0 (INNER_X0)
#define PREV_X1 (INNER_X1 - 60)
#define NEXT_Y0 404
#define NEXT_Y1 430
#define NEXT_X0 (INNER_X0)
#define NEXT_X1 (INNER_X1 - 60)
#define CLOSE_X0 (INNER_X1 - 56)
#define CLOSE_X1 (INNER_X1)
#define CLOSE_Y0 (PREV_Y0)
#define CLOSE_Y1 (NEXT_Y1)

/* The lowest y the body ever reports a touch at.
 *
 * 370 presses of four real sessions, the highest y the body ever reported
 * is 441 - and it is hit again and again (25 presses between 439 and
 * 441). The bottom 39 px of the 640x480 screen are therefore NOT touch
 * sensitive: the panel simply does not report a finger there. A control
 * drawn below this line can never be pressed, whatever its hit zone
 * says. The V3.3 buttons sat at y 444..478 - dead strip - and could not
 * be hit at all.
 *
 * Nothing may be drawn below this line. */
#define TOUCH_MAX_Y 441

/* Touch slack on the x based controls.
 *
 * The body reports where the finger touches the glass, and a finger is much
 * wider than a button. The first real session on the body proved it: the
 * user aimed at the plus button and hit 15 px past its edge, so the
 * control was never reached. */
#define TOUCH_SLOP 16

/* The minus and the plus take the space between them and the slider. */
#define MINUS_HIT_X0 (INNER_X0)
#define MINUS_HIT_X1 (STR_LBL_X)
#define PLUS_HIT_X0  (STR_LBL_X + STR_LBL_W)
#define PLUS_HIT_X1  (INNER_X1)

enum look_zone {
    LZ_NONE = 0,
    LZ_ROW,
    LZ_PREV,
    LZ_NEXT,
    LZ_TRACK,
    LZ_MINUS,
    LZ_PLUS,
    LZ_TOGGLE,      /* the two-way switch; zone_row tells 开 from 关 */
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
    int zone_row;                    /* the row, or the switch segment */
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
