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

/* The three buttons at the bottom. */
#define PREV_TAP (BTN_PREV_X0 + 20)
#define NEXT_TAP (BTN_NEXT_X0 + 20)
#define CLOSE_TAP (BTN_CLOSE_X0 + 20)

int main(void) {
    struct look_v3 m;

    /* --- geometry ---------------------------------------------------- */
    CHECK(RAIL_X0 == 0, "the panel starts at the left edge of the frame");
    CHECK(RAIL_X1 == 228, "the panel is 228 px wide");
    CHECK(EDGE_X == RAIL_X1 - 1, "the seam sits on the edge that faces the live view");
    CHECK(ROW_STEP == 44, "the row step is the 44 px the finger can hit");
    CHECK(LIST_Y0 + LOOK_ROWS * ROW_STEP <= STR_ROW_Y0,
          "the list must not run into the strength row");
    CHECK(TRACK_Y1 <= BTN_HIT_Y0, "the track must not reach into the buttons");
    CHECK(BTN_Y1 <= 480, "the buttons must stay inside the frame");
    CHECK(BTN_Y1 <= TOUCH_MAX_Y,
          "the buttons must stay above the line where the body stops "
          "reporting touches");
    CHECK(ROW_TEXT_X + ROW_TEXT_W <= ROW_X1,
          "the name of a look has to fit into its row");
    CHECK(STR_LBL_X >= MINUS_HIT_X1, "the minus target must not reach the label");
    CHECK(STR_LBL_X + STR_LBL_W <= PLUS_HIT_X0,
          "the plus target must not reach the label");
    /* the finger lands up to 26 px above the spot it was aimed at when it
     * aims at the bottom of the screen, so the buttons have to reach that
     * far up */
    CHECK(BTN_HIT_Y0 <= BTN_Y0 - 26,
          "the button target has to reach 26 px above the buttons");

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
    change = tap(&m, NEXT_TAP, BTN_Y0 + 4);
    CHECK(m.page == 1, "next page, got %d", m.page);
    /* the strip between the two buttons is dead space */
    change = tap(&m, BTN_PREV_X1 + 2, BTN_Y0 + 4);
    CHECK(m.page == 1, "the gap between the buttons must not page");
    change = tap(&m, BTN_NEXT_X1 + 2, BTN_Y0 + 4);
    CHECK(m.page == 1, "the other end of the gap must not page either");
    CHECK((change & LOOK_APPLIED) == 0, "paging must not change the look");
    change = tap(&m, PREV_TAP, BTN_Y0 + 4);
    CHECK(m.page == 0, "previous page, got %d", m.page);
    tap(&m, PREV_TAP, BTN_Y0 + 4);
    CHECK(m.page == 0, "the first page is the floor");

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
    change = tap(&m, VIEW_X, BTN_Y0 + 4);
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

    /* --- strength ------------------------------------------------------ */
    look_v3_init(&m, 18);
    m.visible = 1;
    look_v3_touch(&m, 0, 0, 0);
    tap(&m, PANEL_X, row_y(0));                       /* slot 1 */
    change = tap(&m, PLUS_X0 + 4, STR_ROW_Y0 + 4);    /* plus button */
    CHECK((change & LOOK_STRENGTH) == 0, "plus at the top is clamped");
    CHECK(look_v3_strength(&m) == LOOK_STR_MAX, "strength stays at 100%%");

    look_v3_init(&m, 18);
    m.visible = 1;
    look_v3_touch(&m, 0, 0, 0);
    tap(&m, PANEL_X, row_y(0));
    change = tap(&m, MINUS_X0 + 4, STR_ROW_Y0 + 4);  /* minus button */
    CHECK((change & LOOK_STRENGTH) != 0, "minus changes the strength");
    CHECK(look_v3_strength(&m) == LOOK_STR_MAX - 1, "strength is 90%%");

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

    /* strength is remembered per look */
    look_v3_init(&m, 18);
    m.visible = 1;
    look_v3_touch(&m, 0, 0, 0);
    tap(&m, PANEL_X, row_y(0));
    tap(&m, MINUS_X0 + 4, STR_ROW_Y0 + 4);          /* slot 1 down to 90% */
    tap(&m, PANEL_X, row_y(1));                       /* slot 2 */
    CHECK(look_v3_strength(&m) == LOOK_STR_MAX, "slot 2 starts at 100%%");
    tap(&m, PANEL_X, row_y(0));                       /* back to slot 1 */
    CHECK(look_v3_strength(&m) == LOOK_STR_MAX - 1,
          "slot 1 keeps its own strength, got %d", look_v3_strength(&m));

    /* --- the close button ---------------------------------------------- */
    look_v3_init(&m, 18);
    m.visible = 1;
    look_v3_arm(&m);
    change = tap(&m, CLOSE_TAP, BTN_Y0 + 4);
    CHECK((change & LOOK_CLOSED) != 0, "a tap on the close button must close it");
    CHECK(m.visible == 0, "the picker is hidden");
    /* both halves of the button have to work */
    look_v3_init(&m, 18);
    m.visible = 1;
    look_v3_arm(&m);
    change = tap(&m, BTN_CLOSE_X0 + 2, BTN_Y0 + 4);
    CHECK((change & LOOK_CLOSED) != 0, "the left half of the close button must work");
    look_v3_init(&m, 18);
    m.visible = 1;
    look_v3_arm(&m);
    change = tap(&m, BTN_CLOSE_X1 - 2, BTN_Y0 + 4);
    CHECK((change & LOOK_CLOSED) != 0, "the right half of the close button must work");

    /* --- the presses the finger really made on the body ---------------- */
    /* The body reports the contact point of the finger, and that point
     * sits away from the spot the finger was aimed at. Two errors were
     * measured: next to a button the contact lands up to 15 px past its
     * edge, and at the bottom edge of the screen it lands up to 26 px
     * above the aim. Every control therefore has to swallow that
     * error. */
    {
        /* aimed at the middle of "下页", the contact landed 26 px high */
        look_v3_init(&m, 18);
        m.visible = 1;
        look_v3_arm(&m);
        look_v3_touch(&m, 1, BTN_NEXT_X0 + 20, BTN_Y0 - 26);
        CHECK(m.zone == LZ_NEXT,
              "a press 26 px above the button must reach it, zone %d", m.zone);
        /* the same for the button next to it */
        look_v3_init(&m, 18);
        m.visible = 1;
        look_v3_arm(&m);
        look_v3_touch(&m, 1, BTN_CLOSE_X0 + 20, BTN_Y0 - 26);
        CHECK(m.zone == LZ_CLOSE,
              "a press 26 px above the close button must reach it, zone %d",
              m.zone);
        /* the contact landed 15 px to the left of the plus button */
        look_v3_init(&m, 18);
        m.visible = 1;
        look_v3_arm(&m);
        look_v3_touch(&m, 1, PLUS_X0 - 15, STR_ROW_Y0 + 4);
        CHECK(m.zone == LZ_PLUS,
              "a press 15 px left of the plus button must reach it, zone %d",
              m.zone);
        /* and 15 px to the right of the minus button */
        look_v3_init(&m, 18);
        m.visible = 1;
        look_v3_arm(&m);
        look_v3_touch(&m, 1, MINUS_X1 + 15, STR_ROW_Y0 + 4);
        CHECK(m.zone == LZ_MINUS,
              "a press 15 px right of the minus button must reach it, zone %d",
              m.zone);
        /* a row press landed anywhere inside the 44 px band */
        look_v3_init(&m, 18);
        m.visible = 1;
        look_v3_arm(&m);
        look_v3_touch(&m, 1, PANEL_X, LIST_Y0 + ROW_STEP - 2);
        CHECK(m.zone == LZ_ROW && m.zone_row == 0,
              "a press at the bottom of the band still hits its row, zone %d row %d",
              m.zone, m.zone_row);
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
    tap(&m, NEXT_TAP, BTN_Y0 + 4);                    /* page 1 */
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
            tap(&m, NEXT_TAP, BTN_Y0 + 4);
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
