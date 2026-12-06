/* Host test for the V3.3 picker state machine.
 *
 * The camera cannot be scripted, so the rules that decide what a touch does
 * are tested here instead: which control a point hits, when a pick is
 * applied, how the LOOK switch behaves and how strength is clamped and
 * remembered per look.
 *
 * Build and run:
 *     gcc -std=c11 -Wall -Wextra -Werror -o test_look_menu \
 *         tests/test_look_menu.c src/look_menu.c
 */
#include <stdio.h>
#include <string.h>

#include "../src/look_menu.h"

static int failures;
static int checks;

#define CHECK(cond, ...) do {                                              \
    checks++;                                                              \
    if (!(cond)) {                                                         \
        failures++;                                                        \
        printf("FAIL line %d: ", __LINE__);                                \
        printf(__VA_ARGS__);                                               \
        printf("\n");                                                      \
    }                                                                      \
} while (0)

/* The UI samples the MENU key every ~15 ms. Simulate that, otherwise the
 * 250 ms "the native screen swallowed a sample" rule never lets the hold
 * accumulate. */
static unsigned hold_for(struct look_v3 *m, unsigned start_ms, unsigned duration_ms) {
    unsigned change = 0;
    unsigned t;
    for (t = start_ms; t <= start_ms + duration_ms; t += 15)
        change |= look_v3_hold(m, t, 1);
    return change;
}

/* A touch sequence: press then release. */
static unsigned tap(struct look_v3 *m, int x, int y) {
    unsigned change = look_v3_touch(m, 1, x, y);
    change |= look_v3_touch(m, 0, x, y);
    return change;
}

/* The middle of the text of a row. */
static int row_y(int row) {
    return LIST_Y0 + row * ROW_STEP + (ROW_H - 24) / 2;
}

/* Two touch areas: inside the panel, and on the live view next to it. */
#define PANEL_X (RAIL_X0 + 20)
#define VIEW_X  (RAIL_X1 + 40)

/* The two segments of the LOOK switch. */
#define SEG_ON_TAP  (SEG_ON_X0 + 10)
#define SEG_OFF_TAP (SEG_OFF_X0 + 10)

/* The pager at the bottom: two bars and the close button. */
#define PREV_TAP (PREV_X0 + 20)
#define NEXT_TAP (NEXT_X0 + 20)
#define CLOSE_TAP (CLOSE_X0 + 20)

int main(void) {
    struct look_v3 m;

    /* --- geometry ---------------------------------------------------- */
    CHECK(RAIL_X0 == 0, "the panel starts at the left edge of the frame");
    CHECK(RAIL_X1 == 228, "the panel is 228 px wide");
    CHECK(EDGE_X == RAIL_X1 - 1, "the seam sits on the edge that faces the live view");
    CHECK(ROW_STEP == 44, "the row step is the 44 px the finger can hit");
    CHECK(LIST_Y0 + LOOK_ROWS * ROW_STEP <= STR_ROW_Y0,
          "the list must not run into the strength row");
    CHECK(NEXT_Y1 <= 480, "the pager must stay inside the frame");
    CHECK(NEXT_Y1 <= TOUCH_MAX_Y,
          "the pager must stay above the line where the body stops "
          "reporting touches");
    CHECK(ROW_TEXT_X + ROW_TEXT_W <= ROW_X1,
          "the name of a look has to fit into its row");
    CHECK(STR_LBL_X + STR_LBL_W <= RAIL_X1,
          "the strength readout has to stay inside the panel");
    CHECK(TRACK_X0 >= RAIL_X1, "the slider must stay outside the panel");
    /* The finger lands up to 12 px above the spot it was aimed at in the
     * bottom row of the panel (measured on 41 presses of a real session).
     * A pager band therefore has to be that tall: the error is absorbed
     * inside the band instead of reaching into the band above it, where
     * it would page the wrong way. */
    CHECK(PREV_Y1 - PREV_Y0 >= 24, "the previous-page band is too thin");
    CHECK(NEXT_Y1 - NEXT_Y0 >= 24, "the next-page band is too thin");
    CHECK(PREV_Y1 <= NEXT_Y0, "the two page bands must not overlap");
    /* The page buttons are wide enough to take the aim even when the
     * finger lands 30 px to the right of the text. */
    CHECK(PREV_X1 - PREV_X0 >= 120, "the previous-page bar is too narrow");
    CHECK(NEXT_X1 - NEXT_X0 >= 120, "the next-page bar is too narrow");

    /* --- the strength toolbar (V3.6) --------------------------------- */
    /* The toolbar floats over the live view, at the lower middle of the
     * screen: the minus, the slider and the plus. It is the only part of
     * the interface that does not follow the panel. */
    CHECK(TBR_HIT_X0 >= RAIL_X1, "the toolbar must stay clear of the panel");
    CHECK(TBR_X1 <= 640, "the toolbar must stay inside the frame");
    CHECK(TBR_Y1 <= TOUCH_MAX_Y,
          "the toolbar must stay above the line where the body stops "
          "reporting touches");
    /* The body reports up to 26 px above the aim near the bottom of the
     * screen, so the band around the glyph has to be at least that big
     * on both sides. */
    CHECK(TBR_Y1 - TBR_Y0 >= 52, "the toolbar band is too thin for the "
          "26 px the finger loses at the bottom of the screen");
    /* The minus and the plus are 46 px wide: the width that worked in
     * V3.2, where the user hit the minus 15 times in a row. */
    CHECK(TBR_MINUS_X1 - TBR_MINUS_X0 >= 46, "the minus button is too narrow");
    CHECK(TBR_PLUS_X1 - TBR_PLUS_X0 >= 46, "the plus button is too narrow");
    /* The minus target reaches up to the slider: a contact that lands to
     * the right of the button has to decrement, not jump the value to
     * the far end of the slider. */
    CHECK(MINUS_HIT_X1 == TRACK_X0,
          "the minus target has to reach the slider");
    CHECK(PLUS_HIT_X0 == TRACK_X1,
          "there must be no dead strip between the slider and the plus");
    CHECK(MINUS_HIT_X0 <= TBR_MINUS_X0 - 16,
          "the minus target has to reach 16 px left of the button");
    /* The glyph sits in the middle of its box: that is the point the
     * finger is aimed at. */
    CHECK(TBR_MINUS_X0 + TBR_GLYPH_PAD + 4 == (TBR_MINUS_X0 + TBR_MINUS_X1) / 2,
          "the glyph of the minus has to sit in the middle of its box");

    /* --- init --------------------------------------------------------- */
    look_v3_init(&m, 18);
    CHECK(m.count == 18, "count");
    CHECK(m.sel == 0, "nothing selected at boot");
    CHECK(look_v3_strength(&m) == LOOK_STR_MAX, "strength defaults to 100%%");
    CHECK(look_v3_page_count(&m) == 3, "18 looks fit on 3 pages of 6");

    /* --- row hit testing ---------------------------------------------- */
    CHECK(look_v3_row_at(0, 18, PANEL_X, row_y(0)) == 0, "row 0");
    CHECK(look_v3_row_at(0, 18, PANEL_X, row_y(5)) == 5, "row 5");
    CHECK(look_v3_row_at(0, 18, PANEL_X, row_y(6)) == -1,
          "row 6 is past the visible list");
    CHECK(look_v3_row_at(0, 18, VIEW_X, row_y(0)) == -1,
          "the viewfinder side never hits a row");
    CHECK(look_v3_row_at(0, 3, PANEL_X, row_y(3)) == -1,
          "rows past the package size are not selectable");
    CHECK(look_v3_row_at(6, 18, PANEL_X, row_y(0)) == 0,
          "the second page starts at index 6");

    /* The band of a row is the whole 44 px step, so the 4 px between two
     * boxes belongs to the row above it and there is no dead strip. */
    for (int offset = 0; offset < ROW_STEP; offset++) {
        CHECK(look_v3_row_at(0, 18, PANEL_X, LIST_Y0 + offset) == 0,
              "offset %d inside the first band must hit row 0", offset);
    }

    /* --- the panel takes presses only when it is armed ------------------ */
    look_v3_init(&m, 18);
    m.visible = 1;
    unsigned change = look_v3_touch(&m, 1, PANEL_X, row_y(1));
    CHECK((change & LOOK_APPLIED) == 0, "an unarmed panel must not select");
    CHECK(m.sel == 0, "still nothing selected");
    look_v3_arm(&m);
    change = look_v3_touch(&m, 1, PANEL_X, row_y(1));
    CHECK((change & LOOK_APPLIED) == 0, "the press alone does not select");
    look_v3_touch(&m, 0, PANEL_X, row_y(1));        /* the release selects */
    CHECK(m.sel == 2, "an armed panel selects on the release, got %d", m.sel);

    /* A press without a position is the panel waking up: it must not
     * select anything, but it must leave the panel awake. */
    look_v3_init(&m, 18);
    m.visible = 1;
    change = look_v3_touch(&m, 1, LOOK_TOUCH_INVALID, LOOK_TOUCH_INVALID);
    CHECK((change & LOOK_APPLIED) == 0, "a press without a position must not select");
    CHECK(m.sel == 0, "still nothing selected");
    tap(&m, PANEL_X, row_y(0));
    CHECK(m.sel == 1, "the panel is awake after the wake-up press, got %d", m.sel);

    /* --- picking a look ------------------------------------------------ */
    change = tap(&m, PANEL_X, row_y(2));
    CHECK((change & LOOK_APPLIED) != 0, "the pick must be reported");
    CHECK(m.sel == 3, "row 2 is slot 3, got %d", m.sel);
    CHECK(m.last == 3, "the last pick is remembered");
    CHECK(m.page == 0, "the page follows the selection");

    /* --- paging -------------------------------------------------------- */
    change = tap(&m, NEXT_TAP, NEXT_Y0 + 4);
    CHECK(m.page == 1, "next page, got %d", m.page);
    /* the strip between the page bars and the close button is dead space */
    change = tap(&m, PREV_X1 + 2, NEXT_Y0 + 4);
    CHECK(m.page == 1, "the gap before the close button must not page");
    change = tap(&m, PREV_X1 + 2, PREV_Y0 + 4);
    CHECK(m.page == 1, "the gap before the close button must not page either");
    CHECK((change & LOOK_APPLIED) == 0, "paging must not change the look");
    change = tap(&m, PREV_TAP, PREV_Y0 + 4);
    CHECK(m.page == 0, "previous page, got %d", m.page);
    tap(&m, PREV_TAP, PREV_Y0 + 4);
    CHECK(m.page == 0, "the first page is the floor");

    /* The presses the user really made. The contact for the next-page
     * button landed between x 80 and x 117 - 30 px to the right of the
     * text it was aimed at. Side by side, that contact landed on the
     * button next to it: the log of the last session shows six presses
     * meant for the previous page, every single one of them on the next
     * page. Stacked, both bars take that aim, and the row decides. */
    for (int x = 80; x <= 120; x += 4) {
        look_v3_init(&m, 18);
        m.visible = 1;
        look_v3_arm(&m);
        look_v3_touch(&m, 1, x, NEXT_Y0 + 13);
        CHECK(m.zone == LZ_NEXT,
              "the next-page bar takes the aim at x=%d, zone %d", x, m.zone);
        look_v3_init(&m, 18);
        m.visible = 1;
        look_v3_arm(&m);
        look_v3_touch(&m, 1, x, PREV_Y0 + 13);
        CHECK(m.zone == LZ_PREV,
              "the previous-page bar takes the aim at x=%d, zone %d", x, m.zone);
    }

    /* --- there are two ways to switch the look off --------------------- */
    look_v3_init(&m, 18);
    m.visible = 1;
    look_v3_touch(&m, 0, 0, 0);                 /* arm the panel */
    tap(&m, PANEL_X, row_y(0));
    CHECK(m.sel == 1, "slot 1 selected");
    change = tap(&m, SEG_OFF_TAP, SEG_Y0 + 4);
    CHECK((change & LOOK_APPLIED) != 0, "the switch reports a change");
    CHECK(m.sel == 0, "the look is off");
    CHECK(m.last == 1, "the pick is kept so it can come back");
    change = tap(&m, SEG_ON_TAP, SEG_Y0 + 4);
    CHECK(m.sel == 1, "the switch brings the same look back, got %d", m.sel);

    /* A switch that lights up and does nothing is the worst kind of
     * control: with nothing picked yet, "开" turns the first look of the
     * page on. */
    look_v3_init(&m, 18);
    m.visible = 1;
    look_v3_arm(&m);
    change = tap(&m, SEG_ON_TAP, SEG_Y0 + 4);
    CHECK((change & LOOK_APPLIED) != 0, "the switch reports a change");
    CHECK(m.sel == 1, "the first look is on, got %d", m.sel);
    CHECK(m.last == 1, "the pick is remembered");

    /* the two segments are told apart by the row of the switch */
    look_v3_init(&m, 18);
    m.visible = 1;
    look_v3_arm(&m);
    look_v3_touch(&m, 1, SEG_ON_TAP, SEG_Y0 + 4);
    CHECK(m.zone == LZ_TOGGLE, "the switch is one control");
    CHECK(m.zone_row == 0, "the left segment is 开");
    look_v3_touch(&m, 0, SEG_ON_TAP, SEG_Y0 + 4);
    look_v3_arm(&m);
    look_v3_touch(&m, 1, SEG_OFF_TAP, SEG_Y0 + 4);
    CHECK(m.zone == LZ_TOGGLE, "the switch is one control");
    CHECK(m.zone_row == 1, "the right segment is 关");

    /* a list row never turns the look off: the list holds exactly the
     * package contents, no "off" entry */
    look_v3_init(&m, 18);
    m.visible = 1;
    look_v3_touch(&m, 0, 0, 0);
    for (int row = 0; row < LOOK_ROWS; row++) {
        tap(&m, PANEL_X, row_y(row));
        CHECK(m.sel == row + 1, "row %d selects slot %d, got %d", row,
              row + 1, m.sel);
    }

    /* --- the live view belongs to the camera --------------------------- */
    /* Tapping the live view (to focus, for instance) must not reach any
     * control of the panel. */
    look_v3_init(&m, 18);
    m.visible = 1;
    look_v3_touch(&m, 0, 0, 0);
    tap(&m, PANEL_X, row_y(0));
    CHECK(m.sel == 1, "slot 1 selected");
    change = tap(&m, VIEW_X, SEG_Y0 + 4);
    CHECK((change & LOOK_APPLIED) == 0,
          "a tap on the live view must not switch the look off");
    CHECK(m.sel == 1, "the look is still on");
    change = tap(&m, VIEW_X, NEXT_Y0 + 4);
    CHECK(m.page == 0, "a tap on the live view must not page the list");
    change = tap(&m, VIEW_X, TRACK_Y0 + 4);
    CHECK((change & LOOK_STRENGTH) == 0,
          "a tap on the live view must not change the strength");
    CHECK(look_v3_strength(&m) == LOOK_STR_MAX, "the strength is untouched");
    change = tap(&m, VIEW_X, STR_ROW_Y0 + 4);
    CHECK((change & LOOK_STRENGTH) == 0,
          "a tap on the live view must not change the strength");
    change = tap(&m, RAIL_X1 + 20, TRACK_Y0 + 4);
    CHECK((change & LOOK_STRENGTH) == 0,
          "a tap right of the panel must not change the strength");
    change = tap(&m, RAIL_X1 + 2, TRACK_Y0 + 4);
    CHECK((change & LOOK_STRENGTH) == 0,
          "a tap just past the panel must not change the strength");
    /* The toolbar belongs to the panel: when the picker is closed the
     * live view belongs to the camera again. */
    look_v3_init(&m, 18);
    m.visible = 0;
    change = tap(&m, TBR_MINUS_X0 + 4, TBR_BTN_Y0 + 4);
    CHECK((change & LOOK_STRENGTH) == 0,
          "the toolbar must not answer while the picker is closed");

    /* --- strength ------------------------------------------------------ */
    look_v3_init(&m, 18);
    m.visible = 1;
    look_v3_touch(&m, 0, 0, 0);
    tap(&m, PANEL_X, row_y(0));                       /* slot 1 */
    change = tap(&m, TBR_PLUS_X0 + 4, TBR_BTN_Y0 + 4); /* plus button */
    CHECK((change & LOOK_STRENGTH) == 0, "plus at the top is clamped");
    CHECK(look_v3_strength(&m) == LOOK_STR_MAX, "strength stays at 100%%");

    look_v3_init(&m, 18);
    m.visible = 1;
    look_v3_touch(&m, 0, 0, 0);
    tap(&m, PANEL_X, row_y(0));
    change = tap(&m, TBR_MINUS_X0 + 4, TBR_BTN_Y0 + 4); /* minus button */
    CHECK((change & LOOK_STRENGTH) != 0, "minus changes the strength");
    CHECK(look_v3_strength(&m) == LOOK_STR_MAX - 1, "strength is 90%%");

    /* The value in the panel is a readout now, not a control: a press on
     * it must not change anything. */
    look_v3_init(&m, 18);
    m.visible = 1;
    look_v3_touch(&m, 0, 0, 0);
    tap(&m, PANEL_X, row_y(0));
    change = tap(&m, STR_LBL_X + 30, STR_ROW_Y0 + 4);
    CHECK((change & LOOK_STRENGTH) == 0,
          "a press on the value must not change the strength");
    CHECK(look_v3_strength(&m) == LOOK_STR_MAX, "the strength is untouched");

    /* the slider maps x to a step */
    CHECK(look_v3_strength_from_x(TRACK_X0) == LOOK_STR_MIN, "left end is 10%%");
    CHECK(look_v3_strength_from_x(TRACK_X1) == LOOK_STR_MAX, "right end is 100%%");
    CHECK(look_v3_strength_from_x(TRACK_X0 - 100) == LOOK_STR_MIN, "clamped left");
    CHECK(look_v3_strength_from_x(TRACK_X1 + 100) == LOOK_STR_MAX, "clamped right");
    int mid = look_v3_strength_from_x((TRACK_X0 + TRACK_X1) / 2);
    CHECK(mid >= 5 && mid <= 6, "the middle of the track is about half, got %d", mid);

    /* dragging updates the value */
    look_v3_init(&m, 18);
    m.visible = 1;
    look_v3_touch(&m, 0, 0, 0);
    tap(&m, PANEL_X, row_y(0));
    look_v3_touch(&m, 1, TRACK_X0 + 20, TRACK_Y0 + 4);
    CHECK(m.dragging == 1, "the track starts a drag");
    change = look_v3_drag(&m, TRACK_X1 - 10);
    CHECK((change & LOOK_STRENGTH) != 0, "the drag changes the strength");
    CHECK(look_v3_strength(&m) == LOOK_STR_MAX, "dragged to 100%%, got %d",
          look_v3_strength(&m));
    look_v3_touch(&m, 0, TRACK_X1 - 10, TRACK_Y0 + 4);

    /* The bug of the V3.5 retest: while a press on the slider lasted
     * more than one frame, the body reported a mouse position outside
     * the slider, and the drag clamped it to the far end. The strength
     * was pinned at 10% and the minus button had nothing left to do. A
     * position that is not near the slider has to be ignored. */
    look_v3_init(&m, 18);
    m.visible = 1;
    look_v3_touch(&m, 0, 0, 0);
    tap(&m, PANEL_X, row_y(0));
    look_v3_touch(&m, 1, TRACK_X0 + 20, TRACK_Y0 + 4);
    int before = look_v3_strength(&m);
    change = look_v3_drag(&m, 37);
    CHECK((change & LOOK_STRENGTH) == 0,
          "a position far away from the slider must be ignored");
    CHECK(look_v3_strength(&m) == before,
          "the strength must not jump to the far end, got %d",
          look_v3_strength(&m));
    /* a position that is still close to the slider is taken and clamped */
    change = look_v3_drag(&m, TRACK_X0 - TOUCH_SLOP);
    CHECK((change & LOOK_STRENGTH) != 0,
          "a position just left of the slider is clamped to its left end");
    CHECK(look_v3_strength(&m) == LOOK_STR_MIN, "clamped to 10%%, got %d",
          look_v3_strength(&m));
    look_v3_touch(&m, 0, TRACK_X0 - TOUCH_SLOP, TRACK_Y0 + 4);

    /* strength is remembered per look */
    look_v3_init(&m, 18);
    m.visible = 1;
    look_v3_touch(&m, 0, 0, 0);
    tap(&m, PANEL_X, row_y(0));
    tap(&m, TBR_MINUS_X0 + 4, TBR_BTN_Y0 + 4);      /* slot 1 down to 90% */
    tap(&m, PANEL_X, row_y(1));                       /* slot 2 */
    CHECK(look_v3_strength(&m) == LOOK_STR_MAX, "slot 2 starts at 100%%");
    tap(&m, PANEL_X, row_y(0));                       /* back to slot 1 */
    CHECK(look_v3_strength(&m) == LOOK_STR_MAX - 1,
          "slot 1 keeps its own strength, got %d", look_v3_strength(&m));

    /* --- the close button ---------------------------------------------- */
    look_v3_init(&m, 18);
    m.visible = 1;
    look_v3_arm(&m);
    change = tap(&m, CLOSE_TAP, CLOSE_Y0 + 4);
    CHECK((change & LOOK_CLOSED) != 0, "a tap on the close button must close it");
    CHECK(m.visible == 0, "the picker is hidden");
    /* both halves of the button have to work */
    look_v3_init(&m, 18);
    m.visible = 1;
    look_v3_arm(&m);
    change = tap(&m, CLOSE_X0 + 2, CLOSE_Y0 + 4);
    CHECK((change & LOOK_CLOSED) != 0, "the left half of the close button must work");
    look_v3_init(&m, 18);
    m.visible = 1;
    look_v3_arm(&m);
    change = tap(&m, CLOSE_X1 - 2, CLOSE_Y0 + 4);
    CHECK((change & LOOK_CLOSED) != 0, "the right half of the close button must work");

    /* --- the presses the finger really made on the body ---------------- */
    /* The body reports the contact point of the finger, and that point
     * sits away from the spot the finger was aimed at. Two errors were
     * measured: next to a button the contact lands up to 15 px past its
     * edge, and at the bottom edge of the screen it lands up to 26 px
     * above the aim. Every control therefore has to swallow that
     * error. */
    {
        /* aimed at the middle of "下页", the contact landed 12 px high */
        look_v3_init(&m, 18);
        m.visible = 1;
        look_v3_arm(&m);
        look_v3_touch(&m, 1, NEXT_X0 + 20, NEXT_Y0 + 13 - 12);
        CHECK(m.zone == LZ_NEXT,
              "a press 12 px above the aim must reach the band, zone %d", m.zone);
        /* the same for the close button, which spans both pager rows */
        look_v3_init(&m, 18);
        m.visible = 1;
        look_v3_arm(&m);
        look_v3_touch(&m, 1, CLOSE_X0 + 20, CLOSE_Y0 + 27 - 12);
        CHECK(m.zone == LZ_CLOSE,
              "a press 12 px above the aim must reach the close button, zone %d",
              m.zone);
        /* the contact landed at the left edge of the plus target */
        look_v3_init(&m, 18);
        m.visible = 1;
        look_v3_arm(&m);
        look_v3_touch(&m, 1, PLUS_HIT_X0, TBR_BTN_Y0 + 4);
        CHECK(m.zone == LZ_PLUS,
              "a press at the left edge of the plus target must reach it, zone %d",
              m.zone);
        /* and at the right edge of the minus target */
        look_v3_init(&m, 18);
        m.visible = 1;
        look_v3_arm(&m);
        look_v3_touch(&m, 1, MINUS_HIT_X1 - 1, TBR_BTN_Y0 + 4);
        CHECK(m.zone == LZ_MINUS,
              "a press at the right edge of the minus target must reach it, zone %d",
              m.zone);
        /* The minus and the plus are 46 px wide - the width that worked
         * in V3.2, where the user hit the minus 15 times in a row. */
        CHECK(TBR_MINUS_X1 - TBR_MINUS_X0 >= 46, "the minus button is too narrow");
        CHECK(TBR_PLUS_X1 - TBR_PLUS_X0 >= 46, "the plus button is too narrow");
        CHECK(STR_ROW_Y1 - STR_ROW_Y0 >= 40, "the strength row is too thin");
        /* The value in the panel is a readout: it must not answer. */
        look_v3_init(&m, 18);
        m.visible = 1;
        look_v3_arm(&m);
        look_v3_touch(&m, 1, STR_LBL_X + 30, STR_ROW_Y0 + 4);
        CHECK(m.zone == LZ_NONE,
              "a press on the value reaches no control, zone %d", m.zone);
        /* a row press landed anywhere inside the 44 px band */
        look_v3_init(&m, 18);
        m.visible = 1;
        look_v3_arm(&m);
        look_v3_touch(&m, 1, PANEL_X, LIST_Y0 + ROW_STEP - 2);
        CHECK(m.zone == LZ_ROW && m.zone_row == 0,
              "a press at the bottom of the band still hits its row, zone %d row %d",
              m.zone, m.zone_row);
    }

    /* --- the toolbar takes the aim the finger really has --------------- */
    /* The contact of one button scatters over 40 px, and near the
     * bottom of the screen it comes back up to 26 px above the aim.
     * The minus has to take that whole envelope: it is the control the
     * user could not reach, and the toolbar is the one place on the
     * screen where the finger is least likely to drift - in the middle
     * of the frame, far away from the edge.
     *
     * The glyph of the minus sits in the middle of its box, so that is
     * the point the finger is aimed at. */
    {
        int gx = TBR_MINUS_X0 + TBR_GLYPH_PAD + 4;   /* the glyph */
        int gy = (TBR_BTN_Y0 + TBR_BTN_Y1) / 2;
        for (int dx = -40; dx <= 40; dx += 4) {
            look_v3_init(&m, 18);
            m.visible = 1;
            look_v3_arm(&m);
            look_v3_touch(&m, 1, gx + dx, gy);
            CHECK(m.zone == LZ_MINUS,
                  "the minus has to take the aim at x=%d, zone %d",
                  gx + dx, m.zone);
        }
        for (int dy = -26; dy <= 26; dy += 2) {
            look_v3_init(&m, 18);
            m.visible = 1;
            look_v3_arm(&m);
            look_v3_touch(&m, 1, gx, gy + dy);
            CHECK(m.zone == LZ_MINUS,
                  "the minus has to take the aim at y=%d, zone %d",
                  gy + dy, m.zone);
        }
    }

    /* --- MENU long press ----------------------------------------------- */
    look_v3_init(&m, 18);
    look_v3_hold(&m, 100, 0);                       /* the key is up */
    unsigned hold_change = hold_for(&m, 200, 1500);
    CHECK((hold_change & LOOK_OPENED) == 0, "a short press does nothing");
    hold_change = hold_for(&m, 5000, 2100);
    CHECK((hold_change & LOOK_OPENED) != 0, "a 2 s hold opens the picker");
    CHECK(m.visible == 1, "the picker is visible");
    hold_change = look_v3_hold(&m, 7200, 0);
    CHECK((hold_change & LOOK_OPENED) == 0, "a released button does not reopen");
    hold_change = hold_for(&m, 7300, 2100);
    CHECK((hold_change & LOOK_CLOSED) != 0, "a 2 s hold closes it again");
    CHECK(m.visible == 0, "the picker is hidden");

    /* The first tap after opening must reach a control: the overlay arms
     * the panel while the finger is up, so no press is swallowed. */
    look_v3_init(&m, 18);
    look_v3_hold(&m, 100, 0);                     /* the key is up */
    hold_for(&m, 200, 2100);                      /* a 2 s hold opens it */
    CHECK(m.visible == 1, "the picker is open");
    look_v3_arm(&m);                              /* finger up: awake */
    change = tap(&m, PANEL_X, row_y(0));
    CHECK(m.sel == 1, "the first tap after opening selects, got %d", m.sel);

    /* opening lands on the page that holds the current look */
    look_v3_init(&m, 18);
    m.visible = 1;
    look_v3_touch(&m, 0, 0, 0);
    tap(&m, PANEL_X, row_y(0));
    tap(&m, NEXT_TAP, NEXT_Y0 + 4);                    /* page 1 */
    tap(&m, PANEL_X, row_y(1));                       /* slot 9 (page 1) */
    look_v3_close(&m);
    m.visible = 1;
    look_v3_hold(&m, 100, 0);
    hold_for(&m, 200, 2100);
    CHECK(m.page == 1, "the picker opens on the page of the current look, got %d",
          m.page);

    /* --- a package with fewer looks ------------------------------------ */
    look_v3_init(&m, 3);
    m.visible = 1;
    look_v3_touch(&m, 0, 0, 0);
    CHECK(look_v3_page_count(&m) == 1, "3 looks fit on one page");
    tap(&m, PANEL_X, row_y(2));
    CHECK(m.sel == 3, "slot 3 of a 3-look package");
    CHECK(look_v3_row_at(0, 3, PANEL_X, row_y(3)) == -1, "no fourth row");

    /* --- the upstream pack sizes --------------------------------------- */
    {
        static const int sizes[] = {6, 10, 12, 14, 18};
        unsigned i;
        for (i = 0; i < sizeof sizes / sizeof sizes[0]; i++) {
            int n = sizes[i];
            int pages = (n + LOOK_ROWS - 1) / LOOK_ROWS;
            int last_page = (n - 1) / LOOK_ROWS;
            int last_row = (n - 1) % LOOK_ROWS;
            look_v3_init(&m, n);
            m.visible = 1;
            look_v3_touch(&m, 0, 0, 0);
            CHECK(look_v3_page_count(&m) == pages, "%d looks need %d pages", n, pages);
            m.page = last_page;
            tap(&m, PANEL_X, row_y(last_row));
            CHECK(m.sel == n, "%d looks: the last slot can be picked, got %d", n, m.sel);
            tap(&m, NEXT_TAP, NEXT_Y0 + 4);
            CHECK(m.page == last_page, "%d looks: no page past the last one", n);
            if (n % LOOK_ROWS) {
                CHECK(look_v3_row_at(look_v3_page_top(&m), n, PANEL_X,
                                     row_y(n % LOOK_ROWS)) == -1,
                      "%d looks: no row past the last look", n);
            }
        }
    }

    printf("%d checks, %d failures\n", checks, failures);
    return failures ? 1 : 0;
}
