#ifndef A7C_LOOK_MENU_H
#define A7C_LOOK_MENU_H

/* V3.3 picker: state machine + panel geometry.
 *
 * Pure logic, no camera symbols: the same file compiles on the host so the
 * interaction rules can be exercised without a camera.
 *
 * V3.3 follows the camera's own 滤镜效果 page (创意滤镜 / 微调 / 导入):
 *
 *   - the panel sits on the right, the way the camera's own menu does, so
 *     the live view keeps the left 64% of the frame and nothing floats on
 *     top of it any more;
 *   - the title row carries the position ("18/18"), the way the native
 *     menu does;
 *   - the row under the title is a two-way switch (LOOK 开 / LOOK 关),
 *     the way the native menu puts its tabs there;
 *   - the list is numbered, 44 px apart - the step the native menu uses
 *     and the step the finger can actually hit (see below);
 *   - the strength rides a full width track under its own label row, so
 *     one step is 21 px instead of 11;
 *   - three buttons at the bottom close the panel.
 *
 * Every control is drawn inside a box with a 1 px edge, the way the
 * upstream look picker frames its buttons: a frame shows where a control
 * ends, so the finger does not land next to it by accident.
 *
 * Every coordinate is derived from RAIL_X0 / RAIL_X1, so putting the panel
 * back on the left is three constants.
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
/* the 1 px seam between the panel and the live view: it always sits on
 * the edge of the panel that faces the live view */
#define EDGE_X   (RAIL_X1 - 1)

/* The edge of every box, in px. */
#define BOX_EDGE 1

/* title row: the name on the left, the position on the right */
#define TITLE_Y0   4
#define TITLE_Y1   32
#define TITLE_W    116
#define COUNTER_W  62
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

/* Strength: "-" / "强度 N%" / "+" on one row, the track right under it.
 * The track is the full width of the panel, so one step is 21 px - the
 * finger lands up to 15 px off and used to be one and a half steps off. */
#define STR_ROW_Y0 330
#define STR_ROW_Y1 354
#define MINUS_X0 (INNER_X0)
#define MINUS_X1 (INNER_X0 + 28)
#define STR_LBL_X (MINUS_X1 + 20)
#define STR_LBL_W 120
#define PLUS_X0  (INNER_X1 - 28)
#define PLUS_X1  (INNER_X1)
#define TRACK_Y0 356
#define TRACK_Y1 370
#define TRACK_X0 (INNER_X0)
#define TRACK_X1 (INNER_X1)
#define TRACK_SEGS 10
#define SEG_H     10

/* The three buttons at the bottom: 上页 / 下页 / 收起.
 *
 * At the bottom edge of the screen the finger reports the contact up to
 * 26 px above the spot it was aimed at, so the touch target of this row
 * reaches that far up. The buttons therefore do not sit at the bottom
 * edge: they are 40 px above it, and the target reaches up to the track
 * above them - one pixel more would steal the track. */
#define BTN_Y0     396
#define BTN_Y1     440
#define BTN_GAP    8
#define BTN_W      ((INNER_X1 - INNER_X0 - 2 * BTN_GAP) / 3)
#define BTN_PREV_X0 (INNER_X0)
#define BTN_PREV_X1 (INNER_X0 + BTN_W)
#define BTN_NEXT_X0 (BTN_PREV_X1 + BTN_GAP)
#define BTN_NEXT_X1 (BTN_NEXT_X0 + BTN_W)
#define BTN_CLOSE_X0 (BTN_NEXT_X1 + BTN_GAP)
#define BTN_CLOSE_X1 (INNER_X1)
#define BTN_HIT_Y0 370
#define BTN_HIT_Y1 444
#define BTN_TEXT_W 60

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

#define MINUS_HIT_X0 (INNER_X0)
#define MINUS_HIT_X1 (MINUS_X1 + TOUCH_SLOP)
#define PLUS_HIT_X0  (PLUS_X0 - TOUCH_SLOP)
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
