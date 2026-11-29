#ifndef A7C_LOOK_MENU_H
#define A7C_LOOK_MENU_H

/* Pure control/state logic for the on-camera look picker. No camera symbols. */

#define LOOK_COUNT 18
#define LOOK_PAGES 4
#define LOOK_ROWS 5

struct look_menu {
    int visible, page;
    int sel;                      /* 0 = look off, 1..18 = kernel slot */
    int last;                     /* last non-zero sel, for the toggle */
    int selected;                 /* row highlighted by touch, -1 none */
    int touch_ready, touching, touch_row, touch_cancelled;
    unsigned last_sample, hold_started;
    int have_sample, released, pending, fired;
};

enum look_change {
    LOOK_REDRAW = 1,
    LOOK_OPENED = 2,
    LOOK_CLOSED = 4,
    LOOK_APPLIED = 8
};

void look_menu_init(struct look_menu *m);
const char *look_name(int index);      /* index 0..17 -> display name */
unsigned look_menu_hold(struct look_menu *m, unsigned now_ms, int pressed);
int look_menu_hit(int page, int x, int y);
unsigned look_menu_activate(struct look_menu *m, int row);
unsigned look_menu_touch(struct look_menu *m, int down, int x, int y);
unsigned look_menu_close(struct look_menu *m);

#endif
