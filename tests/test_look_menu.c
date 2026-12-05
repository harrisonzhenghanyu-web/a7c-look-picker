/* Host test for the V3 picker state machine.
 *
 * The camera cannot be scripted, so the rules that decide what a touch does
 * are tested here instead: which control a point hits, when a pick is
 * applied, how the single LOOK switch behaves and how strength is clamped
 * and remembered per look.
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

static int row_y(int row) {
    return LIST_Y0 + row * ROW_STEP + (ROW_H - 24) / 2;
}

/* Two touch areas: inside the panel, and on the live view next to it. */
#define PANEL_X (RAIL_X0 + 20)
#define VIEW_X  (RAIL_X1 + 40)

int main(void) {
    struct look_v3 m;

    /* --- geometry ---------------------------------------------------- */
    CHECK(RAIL_X0 == 0, "the panel must start at the frame edge");
    CHECK(RAIL_X1 == 244, "the panel must be 244 px wide");
    CHECK(STR_BAR_X0 >= RAIL_X1, "the strength bar sits outside the panel");
    CHECK(STR_BAR_X1 <= 640 && STR_BAR_Y1 <= 480,
          "the strength bar must stay inside the frame");
    CHECK(LIST_Y0 + LOOK_ROWS * ROW_STEP <= PREV_Y0,
          "the list must not run into the pager");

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
    change = tap(&m, PANEL_X, NEXT_Y0 + 4);
    CHECK(m.page == 1, "next page, got %d", m.page);
    /* the strip between the two pager buttons is dead space */
    change = tap(&m, PANEL_X, PREV_Y1 + 2);
    CHECK(m.page == 1, "the gap between the pager buttons must not page");
    change = tap(&m, PANEL_X, NEXT_Y0 - 2);
    CHECK(m.page == 1, "the other end of the gap must not page either");
    CHECK((change & LOOK_APPLIED) == 0, "paging must not change the look");
    change = tap(&m, PANEL_X, PREV_Y0 + 4);
    CHECK(m.page == 0, "previous page, got %d", m.page);
    tap(&m, PANEL_X, PREV_Y0 + 4);
    CHECK(m.page == 0, "the first page is the floor");

    /* --- there is exactly one way to switch the look off --------------- */
    look_v3_init(&m, 18);
    m.visible = 1;
    look_v3_touch(&m, 0, 0, 0);                 /* arm the panel */
    tap(&m, PANEL_X, row_y(0));
    CHECK(m.sel == 1, "slot 1 selected");
    change = tap(&m, PANEL_X, TOGGLE_Y0 + 4);
    CHECK((change & LOOK_APPLIED) != 0, "the switch reports a change");
    CHECK(m.sel == 0, "the look is off");
    CHECK(m.last == 1, "the pick is kept so it can come back");
    change = tap(&m, PANEL_X, TOGGLE_Y0 + 4);
    CHECK(m.sel == 1, "the switch brings the same look back, got %d", m.sel);

    /* a list row never turns the look off: the list holds exactly the
     * package contents, no "off" entry, so the old triple "关闭 LOOK"
     * cannot come back */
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
     * control of the panel or of the floating strength bar. */
    look_v3_init(&m, 18);
    m.visible = 1;
    look_v3_touch(&m, 0, 0, 0);
    tap(&m, PANEL_X, row_y(0));
    CHECK(m.sel == 1, "slot 1 selected");
    change = tap(&m, VIEW_X, TOGGLE_Y0 + 4);
    CHECK((change & LOOK_APPLIED) == 0,
          "a tap on the live view must not switch the look off");
    CHECK(m.sel == 1, "the look is still on");
    change = tap(&m, VIEW_X, NEXT_Y0 + 4);
    CHECK(m.page == 0, "a tap on the live view must not page the list");
    change = tap(&m, VIEW_X, TRACK_Y0 + 4);
    CHECK((change & LOOK_STRENGTH) == 0,
          "a tap on the live view must not change the strength");
    CHECK(look_v3_strength(&m) == LOOK_STR_MAX, "the strength is untouched");
    change = tap(&m, STR_BAR_X1 + 20, TRACK_Y0 + 4);
    CHECK((change & LOOK_STRENGTH) == 0,
          "a tap right of the strength bar must not change the strength");
    change = tap(&m, STR_BAR_X0 - 20, TRACK_Y0 + 4);
    CHECK((change & LOOK_STRENGTH) == 0,
          "a tap left of the strength bar must not change the strength");

    /* --- strength ------------------------------------------------------ */
    look_v3_init(&m, 18);
    m.visible = 1;
    look_v3_touch(&m, 0, 0, 0);
    tap(&m, PANEL_X, row_y(0));                       /* slot 1 */
    change = tap(&m, PLUS_X0 + 4, TRACK_Y0 + 4);    /* plus button */
    CHECK((change & LOOK_STRENGTH) == 0, "plus at the top is clamped");
    CHECK(look_v3_strength(&m) == LOOK_STR_MAX, "strength stays at 100%%");

    look_v3_init(&m, 18);
    m.visible = 1;
    look_v3_touch(&m, 0, 0, 0);
    tap(&m, PANEL_X, row_y(0));
    change = tap(&m, MINUS_X0 + 4, TRACK_Y0 + 4);  /* minus button */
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
    tap(&m, MINUS_X0 + 4, TRACK_Y0 + 4);          /* slot 1 down to 90% */
    tap(&m, PANEL_X, row_y(1));                       /* slot 2 */
    CHECK(look_v3_strength(&m) == LOOK_STR_MAX, "slot 2 starts at 100%%");
    tap(&m, PANEL_X, row_y(0));                       /* back to slot 1 */
    CHECK(look_v3_strength(&m) == LOOK_STR_MAX - 1,
          "slot 1 keeps its own strength, got %d", look_v3_strength(&m));

    /* --- the close button ---------------------------------------------- */
    /* Its hit area has to cover the whole label, otherwise the right half
     * of the two characters is a dead spot. */
    look_v3_init(&m, 18);
    m.visible = 1;
    look_v3_arm(&m);
    CHECK(CLOSE_TEXT_X >= CLOSE_X0, "the close label starts inside the button");
    CHECK(CLOSE_TEXT_X + CLOSE_TEXT_W <= CLOSE_X1,
          "the close label ends inside the button");
    CHECK(CLOSE_X1 <= RAIL_X1, "the close button stays inside the panel");
    change = tap(&m, CLOSE_TEXT_X + CLOSE_TEXT_W - 2, CLOSE_Y0 + 4);
    CHECK((change & LOOK_CLOSED) != 0, "a tap on the close label must close it");
    CHECK(m.visible == 0, "the picker is hidden");
    /* the left half of the label has to work as well */
    look_v3_init(&m, 18);
    m.visible = 1;
    look_v3_arm(&m);
    change = tap(&m, CLOSE_TEXT_X + 2, CLOSE_Y0 + 4);
    CHECK((change & LOOK_CLOSED) != 0, "the whole close label must be a target");

    /* --- the taps the user really made on the body ---------------------- */
    /* From the touch trace of the first real session (the copy in
     * backup/touch-log-pre-v3.txt): 53 presses, and the close button and
     * every strength control were missed. The user aimed at the plus
     * button and hit 15 px past its edge, and at the close button 7 px
     * below it. These exact coordinates must reach the control now. */
    {
        static const int close_taps[][2] = {
            {165, 35}, {200, 35}, {203, 37}, {205, 35}, {210, 35},
            {213, 35}, {213, 37}, {213, 39}, {215, 35}, {228, 35},
            {243, 35}
        };
        static const int minus_taps[][2] = {{351, 439}, {358, 439}};
        static const int plus_taps[][2] = {
            {526, 435}, {526, 439}, {531, 434}, {531, 441}, {536, 432},
            {539, 430}, {541, 441}, {551, 439}
        };
        static const int track_taps[][2] = {{494, 435}};
        size_t i;

        for (i = 0; i < sizeof close_taps / sizeof close_taps[0]; i++) {
            look_v3_init(&m, 18);
            m.visible = 1;
            look_v3_arm(&m);
            look_v3_touch(&m, 1, close_taps[i][0], close_taps[i][1]);
            CHECK(m.zone == LZ_CLOSE,
                  "tap %d,%d must reach the close button, zone %d",
                  close_taps[i][0], close_taps[i][1], m.zone);
            look_v3_touch(&m, 0, close_taps[i][0], close_taps[i][1]);
            CHECK(m.visible == 0, "tap %d,%d must close the picker",
                  close_taps[i][0], close_taps[i][1]);
        }
        for (i = 0; i < sizeof minus_taps / sizeof minus_taps[0]; i++) {
            look_v3_init(&m, 18);
            m.visible = 1;
            look_v3_arm(&m);
            look_v3_touch(&m, 1, minus_taps[i][0], minus_taps[i][1]);
            CHECK(m.zone == LZ_MINUS,
                  "tap %d,%d must reach the minus button, zone %d",
                  minus_taps[i][0], minus_taps[i][1], m.zone);
        }
        for (i = 0; i < sizeof plus_taps / sizeof plus_taps[0]; i++) {
            look_v3_init(&m, 18);
            m.visible = 1;
            look_v3_arm(&m);
            look_v3_touch(&m, 1, plus_taps[i][0], plus_taps[i][1]);
            CHECK(m.zone == LZ_PLUS,
                  "tap %d,%d must reach the plus button, zone %d",
                  plus_taps[i][0], plus_taps[i][1], m.zone);
        }
        for (i = 0; i < sizeof track_taps / sizeof track_taps[0]; i++) {
            look_v3_init(&m, 18);
            m.visible = 1;
            look_v3_arm(&m);
            look_v3_touch(&m, 1, track_taps[i][0], track_taps[i][1]);
            CHECK(m.zone == LZ_TRACK,
                  "tap %d,%d must reach the track, zone %d",
                  track_taps[i][0], track_taps[i][1], m.zone);
        }
    }

    /* --- a sloppy aim still lands on the small controls ---------------- */
    /* The body reports the contact point of the finger, and that point
     * sits 10-25 px away from the spot the finger was aimed at (the error
     * grows towards the screen edges). Every small control therefore has
     * to swallow that error. */
    {
        static const int close_sloppy[][2] = {
            {200, 8}, {200, 35}, {200, 52}, {160, 20}, {236, 20}
        };
        static const int toggle_sloppy[][2] = {
            {100, 410}, {100, 426}, {100, 451}, {100, 470}
        };
        /* The presses of the second body session that the old target
         * missed: the contact landed 9-26 px above the spot the user aimed
         * at, so the LOOK switch was never reached and the press was taken
         * for the next page button. All of them have to land on the switch
         * now. */
        static const int toggle_missed[][2] = {
            {95, 411}, {70, 413}, {75, 415}, {85, 415}, {87, 415},
            {92, 415}, {75, 417}, {85, 417}, {87, 417}, {65, 418},
            {85, 418}, {82, 420}, {92, 420}, {80, 422}
        };
        static const int minus_sloppy[][2] = {{344, 445}, {373, 432}, {394, 460}};
        static const int plus_sloppy[][2] = {{514, 445}, {545, 432}, {572, 460}};
        size_t i;

        for (i = 0; i < sizeof close_sloppy / sizeof close_sloppy[0]; i++) {
            look_v3_init(&m, 18);
            m.visible = 1;
            look_v3_arm(&m);
            look_v3_touch(&m, 1, close_sloppy[i][0], close_sloppy[i][1]);
            CHECK(m.zone == LZ_CLOSE,
                  "a sloppy tap %d,%d must still reach the close button, zone %d",
                  close_sloppy[i][0], close_sloppy[i][1], m.zone);
        }
        for (i = 0; i < sizeof toggle_sloppy / sizeof toggle_sloppy[0]; i++) {
            look_v3_init(&m, 18);
            m.visible = 1;
            look_v3_arm(&m);
            look_v3_touch(&m, 1, toggle_sloppy[i][0], toggle_sloppy[i][1]);
            CHECK(m.zone == LZ_TOGGLE,
                  "a sloppy tap %d,%d must still reach the LOOK switch, zone %d",
                  toggle_sloppy[i][0], toggle_sloppy[i][1], m.zone);
        }
        for (i = 0; i < sizeof toggle_missed / sizeof toggle_missed[0]; i++) {
            look_v3_init(&m, 18);
            m.visible = 1;
            look_v3_arm(&m);
            look_v3_touch(&m, 1, toggle_missed[i][0], toggle_missed[i][1]);
            CHECK(m.zone == LZ_TOGGLE,
                  "the press %d,%d of the second session must reach the LOOK switch, zone %d",
                  toggle_missed[i][0], toggle_missed[i][1], m.zone);
        }
        for (i = 0; i < sizeof minus_sloppy / sizeof minus_sloppy[0]; i++) {
            look_v3_init(&m, 18);
            m.visible = 1;
            look_v3_arm(&m);
            look_v3_touch(&m, 1, minus_sloppy[i][0], minus_sloppy[i][1]);
            CHECK(m.zone == LZ_MINUS,
                  "a sloppy tap %d,%d must still reach the minus button, zone %d",
                  minus_sloppy[i][0], minus_sloppy[i][1], m.zone);
        }
        for (i = 0; i < sizeof plus_sloppy / sizeof plus_sloppy[0]; i++) {
            look_v3_init(&m, 18);
            m.visible = 1;
            look_v3_arm(&m);
            look_v3_touch(&m, 1, plus_sloppy[i][0], plus_sloppy[i][1]);
            CHECK(m.zone == LZ_PLUS,
                  "a sloppy tap %d,%d must still reach the plus button, zone %d",
                  plus_sloppy[i][0], plus_sloppy[i][1], m.zone);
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
    tap(&m, PANEL_X, NEXT_Y0 + 4);                    /* page 1 */
    tap(&m, PANEL_X, row_y(1));                       /* slot 8 (page 1) */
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
            tap(&m, PANEL_X, NEXT_Y0 + 4);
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
