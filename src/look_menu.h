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

/* V3.6 picker: state machine + panel geometry.
 *
 * Pure logic, no camera symbols: the same file compiles on the host so the
 * interaction rules can be exercised without a camera.
 *
 * V3.6 moves the strength controls out of the panel and onto the live view.
 *
 * The minus button was the last control the user could not reach, and the
 * touch log says why:
 *
 *   - it sat at x 4..32, the far left of the screen, and the finger lands
 *     10 to 30 px to the right of the spot it was aimed at (the contact of
 *     one button scatters over 40 px);
 *   - the value next to it showed "100%", so a press that overshot the
 *     button looked like a press on the number - and the number did
 *     nothing.
 *
 * On V3.2 the same button floated over the live view at x 350..396 - the
 * middle of the frame - and the user hit it 15 times in a row. So the
 * controls go back there: a toolbar at the lower middle of the screen
 * with the minus, the slider and the plus. The panel keeps the value.
 *
 * V3.5 had already fixed the pager the same way, and the body confirms it:
 * the previous-page button went from 0 hits to 2 hits, the next-page from
 * 6 to 6, the close button from 3 to 1.
 *
 * The retest of V3.5 also found a second cause, a bug and not a geometry:
 * while a press on the slider lasted more than one frame, the body
 * reported a mouse position outside the slider, and the drag branch
 * clamped it to the far left - the strength was pinned at 10% and the
 * minus button had nothing left to do. A drag therefore only counts
 * while the finger is near the slider (look_v3_drag).
 *
 * Every coordinate of the PANEL is derived from RAIL_X0 / RAIL_X1, so
 * putting the panel back on the right is three constants. The toolbar is
 * the one exception: it floats over the live view and does not move.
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

/* The strength value stays in the panel: it is the state, not a control,
 * and the eye is already trained to look for it here. */
#define STR_ROW_Y0 332
#define STR_ROW_Y1 374
#define STR_LBL_X (INNER_X0)
#define STR_LBL_W (INNER_X1 - INNER_X0)

/* The strength toolbar: the minus, the slider and the plus, floating over
 * the live view at the lower middle of the screen.
 *
 * This is where the same controls lived in V3.2, and the user hit the
 * minus 15 times in a row there - at x 350..396, the middle of the
 * frame (its centre at 373), far away from the edge where the contact
 * of a button scatters over 40 px. The minus keeps that position in
 * V3.6.
 *
 * The bar sits higher than in V3.2 (y 368..430 instead of 420..472),
 * because the body does not report touches below y 441: in V3.2 only
 * the upper third of the bar was reachable and the rest was a picture.
 *
 * The toolbar is not derived from RAIL_X0 / RAIL_X1: it floats over the
 * live view, and it stays where it is when the panel moves to the
 * right. */
#define TBR_X0 342
#define TBR_X1 590
#define TBR_Y0 368
#define TBR_Y1 430
/* the minus and the plus are boxes inside the bar */
#define TBR_BTN_Y0 378
#define TBR_BTN_Y1 420
#define TBR_MINUS_X0 350
#define TBR_MINUS_X1 396
#define TBR_PLUS_X0 534
#define TBR_PLUS_X1 580
/* the glyph of the two buttons sits in the middle of its box: a single
 * character in a 46 px box would hang at the left edge otherwise */
#define TBR_GLYPH_PAD 19

/* the slider between them: ten little cells, so the steps of the finger
 * are visible */
#define TRACK_X0 420
#define TRACK_X1 520
#define TRACK_Y0 384
#define TRACK_Y1 414
#define TRACK_SEGS 10
#define SEG_H     10

/* The pager at the bottom: 上页 / 下页 / 收起.
 *
 * The two page buttons are bars, one above the other, and both span the
 * panel. Side by side they were 65 px wide, and the finger that misses
 * one of them lands on the other - that is what the log of V3.4 shows.
 * Stacked, the aim does not have to be right in x: the row decides which
 * one is meant.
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

/* The touch targets of the toolbar.
 *
 * The contact of one button scatters over 40 px, so the minus takes a
 * target that is much wider than its box: 24 px to the left, and up to
 * the slider on the right. A press that overshoots the button therefore
 * still lands on the minus instead of on the slider - which would jump
 * the value to the far end.
 *
 * The slider takes exactly what it shows and the plus takes the rest:
 * there is no dead strip between the three controls. */
#define MINUS_HIT_X0 (TBR_MINUS_X0 - 24)
#define MINUS_HIT_X1 (TRACK_X0)
#define PLUS_HIT_X0  (TRACK_X1)
#define PLUS_HIT_X1  (TBR_PLUS_X1 + TOUCH_SLOP)
/* the whole toolbar, so a press next to a control still reaches the
 * toolbar and not the live view */
#define TBR_HIT_X0 (MINUS_HIT_X0)
#define TBR_HIT_X1 (PLUS_HIT_X1)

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
