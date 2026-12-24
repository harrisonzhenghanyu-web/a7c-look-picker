/* SoftFormat.mod v6 - One-click SD card soft-format for Sony ILCE-7C FW 2.00.
 *
 * Freestanding ARMv7 Thumb-2 SMOD v2 (SUBMENU + AUTO_ON, zero hooks, zero libc).
 *
 * Features:
 *   - ONE-CLICK clean: removes DCIM, PRIVATE, MP_ROOT, AVF_INFO, CROP while
 *     strictly protecting mods, ZVC, SOUNDS, A7C_OFF, A7C_OFF.TXT.
 *   - Auto-closes menu back to live view via verified libObj.so KEY_MENU.
 *   - Shows a high-contrast Sony-orange-bordered toast banner AFTER the menu
 *     finishes closing (delayed in ticker onAnimate, stays on top for 3.5 s):
 *       Line 1: 软格式化完成  已删 X 项
 *       Line 2: 拍摄一张图片后即可完成清理
 */
#include <stdint.h>

#define SF_MAGIC            0x54464653u /* "SFFT" */
#define SF_FSYS_PATH        "/usr/lib/libInfraFsys.so"
#define SF_LIBOBJ_PATH      "/usr/lib/libObj.so"
#define SF_FSYS_FILE_LEN    427984u
#define SF_FSYS_FNV4096     0x01e02c42u

#define SF_OFF_GET_MOUNTS   0x000188a0u
#define SF_OFF_RMDIR_REC    0x0001ab78u

/* Verified Sony ILCE-7C FW 2.00 libObj.so offsets (from LookPicker / FocusBracket) */
#define SF_EV_DIRECT        0x1488ea0u
#define SF_EV_OPNEW         0x001084d1u
#define SF_EV_CTOR          0x00898b11u
#define SF_EV_PUSH          0x0089a0bdu
#define SF_KEY_MENU         0x150100f2u

#define SF_WIDGET_CTOR      0x006192edu
#define SF_PANEL_CTOR       0x00435ff9u
#define SF_LABEL_CTOR       0x003e8aa9u
#define SF_WIDGET_SET_LAYER 0x0061924du
#define SF_WIDGET_SET_POS   0x0061919du
#define SF_WIDGET_SET_COLOR 0x006191d5u
#define SF_WIDGET_SET_SCALE 0x006191f1u
#define SF_PANEL_SET_SIZE   0x0043643bu
#define SF_PANEL_SET_COLOR  0x00435f31u
#define SF_PANEL_SET_ESIZE  0x0043641fu
#define SF_PANEL_SET_ECOLOR 0x00435efbu
#define SF_LABEL_SET_SIZE   0x003e90e9u
#define SF_LABEL_SET_TEXT   0x003e8637u
#define SF_LABEL_SET_HALIGN 0x003e86a5u
#define SF_LABEL_SET_VALIGN 0x003e87f3u
#define SF_LABEL_SET_FONT   0x003e8717u
#define SF_LAYER_SET_ACTIVE 0x0061ae6fu
#define SF_LAYER_SET_CLEAR  0x0061ae99u
#define SF_WGT_SET_ANIMATE  0x00632691u
#define SF_WGT_ON_ANIMATE   0x00632333u
#define SF_LAYER_MOVE_LAST  0x0062d071u
#define SF_ID_GEN           0x0066d49du
#define SF_WS_GET_INSTANCE  0x0061ca71u
#define SF_WS_CREATE_LAYER  0x0061cc89u
#define SF_WS_GET_LAYER     0x0061e791u
#define SF_WS_DESTROY_LAYER 0x0061e7afu

#define SF_FONT_CJK         0x02076000u
#define SF_FONT_ENG         0x02066005u
#define SF_HALIGN_CENTER    0x02066026u
#define SF_PANEL_BYTES      0x200u
#define SF_LABEL_BYTES      0x400u

#define SF_O_RDONLY         0
#define SF_O_WR_CREAT_APP   0x441
#define SF_O_NOFOLLOW       0x8000
#define SF_PROT_RW          0x3
#define SF_MAP_PRIV_ANON    0x22

#define SF_NR_READ          3
#define SF_NR_WRITE         4
#define SF_NR_OPEN          5
#define SF_NR_CLOSE         6
#define SF_NR_MUNMAP        91
#define SF_NR_LLSEEK        140
#define SF_NR_MMAP2         192
#define SF_NR_GETTID        224
#define SF_NR_CLOCK_GET     263
#define SF_CLOCK_MONO       1

#define SF_SUB_ACTION       0u
#define SF_TMP_LOG_PATH     "/tmp_bt/mods/soft_format.log"

typedef uint32_t (*sf_get_mounts_fn)(void);
typedef int      (*sf_rmdir_rec_fn)(const char *path);

typedef void     (*sf_ctor_fn)(void *);
typedef void     (*sf_unary_fn)(void *);
typedef void     (*sf_bool_fn)(void *, int);
typedef void     (*sf_layer_id_fn)(void *, const uint32_t *);
typedef void     (*sf_vec2_fn)(void *, const float *);
typedef void     (*sf_size_fn)(void *, float, float);
typedef void     (*sf_text_fn)(void *, const char *);
typedef void     (*sf_u32_fn)(void *, uint32_t);
typedef void     (*sf_color_fn)(void *, const unsigned char *);
typedef uint32_t (*sf_id_fn)(const char *);
typedef void    *(*sf_ws_inst_fn)(void);
typedef void    *(*sf_create_layer_fn)(void *, const uint32_t *);

struct sf_timespec {
    long tv_sec;
    long tv_nsec;
};

struct sf_fsys_api {
    uint32_t         base;
    sf_get_mounts_fn get_mounts;
    sf_rmdir_rec_fn  rmdir_rec;
};

struct sf_toast_ui {
    uint32_t  obj_base;
    uint32_t  tid;
    uint32_t  ready;
    uint32_t  active;
    uint32_t  delay_frames;
    uint32_t  raise_left;
    uint32_t  is_cjk;
    uint32_t  layer_id;
    uint32_t  ticker_layer_id;
    void     *layer;
    void     *ticker_layer;
    uint32_t  start_sec;
    uint32_t  start_nsec;
    char      line1[64];
    char      line2[64];
    uintptr_t vtable[42];
    uint8_t   panel_buf[SF_PANEL_BYTES];
    uint8_t   ticker_buf[SF_PANEL_BYTES];
    uint8_t   label1_buf[SF_LABEL_BYTES];
    uint8_t   label2_buf[SF_LABEL_BYTES];
};

_Static_assert(sizeof(struct sf_toast_ui) <= 4096u, "sf_toast_ui must fit in one 4K page");

struct sf_state {
    uint32_t            magic;
    uint8_t             busy;
    uint8_t             last_action;
    uint8_t             pad[2];
    uint8_t             sub[4];
    uint32_t            last_deleted;
    uint32_t            last_failed;
    struct sf_toast_ui *ui;
    struct sf_fsys_api  fsys;
};

extern uint8_t __smod_bss[] __attribute__((visibility("hidden")));
#define SF ((struct sf_state *)(uintptr_t)__smod_bss)

/* ---- Raw ARM EABI syscalls ---- */
static inline long sf_sc0(long n) {
    register long r0 __asm__("r0");
    register long r7 __asm__("r7") = n;
    __asm__ volatile("svc #0" : "=r"(r0) : "r"(r7) : "memory", "cc");
    return r0;
}

static inline long sf_sc1(long n, long a) {
    register long r0 __asm__("r0") = a;
    register long r7 __asm__("r7") = n;
    __asm__ volatile("svc #0" : "+r"(r0) : "r"(r7) : "memory", "cc");
    return r0;
}

static inline long sf_sc2(long n, long a, long b) {
    register long r0 __asm__("r0") = a;
    register long r1 __asm__("r1") = b;
    register long r7 __asm__("r7") = n;
    __asm__ volatile("svc #0" : "+r"(r0) : "r"(r1), "r"(r7) : "memory", "cc");
    return r0;
}

static inline long sf_sc3(long n, long a, long b, long c) {
    register long r0 __asm__("r0") = a;
    register long r1 __asm__("r1") = b;
    register long r2 __asm__("r2") = c;
    register long r7 __asm__("r7") = n;
    __asm__ volatile("svc #0" : "+r"(r0) : "r"(r1), "r"(r2), "r"(r7) : "memory", "cc");
    return r0;
}

static inline long sf_sc5(long n, long a, long b, long c, long d, long e) {
    register long r0 __asm__("r0") = a;
    register long r1 __asm__("r1") = b;
    register long r2 __asm__("r2") = c;
    register long r3 __asm__("r3") = d;
    register long r4 __asm__("r4") = e;
    register long r7 __asm__("r7") = n;
    __asm__ volatile("svc #0"
                     : "+r"(r0)
                     : "r"(r1), "r"(r2), "r"(r3), "r"(r4), "r"(r7)
                     : "memory", "cc");
    return r0;
}

static void *sf_mmap_anon(uint32_t bytes) {
    uint32_t len = (bytes + 4095u) & ~4095u;
    register long r0 __asm__("r0") = 0;
    register long r1 __asm__("r1") = (long)len;
    register long r2 __asm__("r2") = SF_PROT_RW;
    register long r3 __asm__("r3") = SF_MAP_PRIV_ANON;
    register long r4 __asm__("r4") = -1;
    register long r5 __asm__("r5") = 0;
    register long r7 __asm__("r7") = SF_NR_MMAP2;
    __asm__ volatile("svc #0"
                     : "+r"(r0)
                     : "r"(r1), "r"(r2), "r"(r3), "r"(r4), "r"(r5), "r"(r7)
                     : "memory", "cc");
    if ((uint32_t)r0 >= 0xfffff000u) return (void *)0;
    return (void *)(uintptr_t)r0;
}

static void sf_munmap_anon(void *ptr, uint32_t bytes) {
    if (!ptr) return;
    uint32_t len = (bytes + 4095u) & ~4095u;
    register long r0 __asm__("r0") = (long)(uintptr_t)ptr;
    register long r1 __asm__("r1") = (long)len;
    register long r7 __asm__("r7") = SF_NR_MUNMAP;
    __asm__ volatile("svc #0" : "+r"(r0) : "r"(r1), "r"(r7) : "memory", "cc");
}

static void sf_get_mono(uint32_t *sec, uint32_t *nsec) {
    struct sf_timespec ts;
    ts.tv_sec = 0;
    ts.tv_nsec = 0;
    (void)sf_sc2(SF_NR_CLOCK_GET, SF_CLOCK_MONO, (long)(uintptr_t)&ts);
    *sec = (uint32_t)ts.tv_sec;
    *nsec = (uint32_t)ts.tv_nsec;
}

static int sf_elapsed_ge_3500ms(uint32_t s0, uint32_t ns0) {
    uint32_t s1, ns1;
    sf_get_mono(&s1, &ns1);
    if (s1 < s0) return 1;
    uint32_t ds = s1 - s0;
    if (ds >= 4u) return 1;
    if (ds == 3u) {
        if (ns1 >= ns0) return (ns1 - ns0) >= 500000000u;
        return 0;
    }
    return 0;
}

/* ---- Minimal helpers ---- */
static void sf_zero(void *dst, uint32_t n) {
    uint8_t *p = (uint8_t *)dst;
    for (uint32_t i = 0u; i < n; i++) p[i] = 0u;
}

static void sf_copy(void *dst, const void *src, uint32_t n) {
    uint8_t *d = (uint8_t *)dst;
    const uint8_t *s = (const uint8_t *)src;
    for (uint32_t i = 0u; i < n; i++) d[i] = s[i];
}

static void sf_str_copy(char *dst, int cap, const char *src) {
    int i = 0;
    if (cap <= 0) return;
    while (src[i] && i < cap - 1) { dst[i] = src[i]; i++; }
    dst[i] = '\0';
}

static int sf_eq_bytes(const char *a, const char *b, uint32_t n) {
    for (uint32_t i = 0u; i < n; i++) {
        if (a[i] != b[i]) return 0;
    }
    return 1;
}

static char sf_lower(char c) {
    return (c >= 'A' && c <= 'Z') ? (char)(c + ('a' - 'A')) : c;
}

static int sf_streq_ci(const char *a, const char *b) {
    while (*a && *b) {
        if (sf_lower(*a) != sf_lower(*b)) return 0;
        a++;
        b++;
    }
    return (*a == '\0' && *b == '\0');
}

static uint32_t sf_fnv1a(const uint8_t *p, uint32_t n) {
    uint32_t h = 2166136261u;
    for (uint32_t i = 0u; i < n; i++) {
        h ^= (uint32_t)p[i];
        h *= 16777619u;
    }
    return h;
}

static int sf_read_exact(int fd, uint8_t *buf, uint32_t n) {
    uint32_t got = 0u;
    while (got < n) {
        long r = sf_sc3(SF_NR_READ, fd, (long)(uintptr_t)(buf + got), (long)(n - got));
        if (r <= 0) return -1;
        got += (uint32_t)r;
    }
    return 0;
}

static void sf_buf_append(char *log, int *pos, int cap, const char *s) {
    while (*s && *pos < cap - 1) {
        log[(*pos)++] = *s++;
    }
    log[*pos] = '\0';
}

static void sf_buf_uint(char *log, int *pos, int cap, uint32_t v) {
    char tmp[12];
    int n = 0;
    if (v == 0u) {
        sf_buf_append(log, pos, cap, "0");
        return;
    }
    while (v > 0u && n < 10) {
        uint32_t q = 0u;
        while (v >= 10u) { v -= 10u; q++; }
        tmp[n++] = (char)('0' + v);
        v = q;
    }
    while (n > 0 && *pos < cap - 1) {
        log[(*pos)++] = tmp[--n];
    }
    log[*pos] = '\0';
}

static void sf_log_tmp(const char *tag, uint32_t val) {
    int fd = (int)sf_sc3(SF_NR_OPEN, (long)(uintptr_t)SF_TMP_LOG_PATH, SF_O_WR_CREAT_APP, 0644);
    if (fd < 0) return;
    char buf[80];
    int pos = 0;
    sf_buf_append(buf, &pos, (int)sizeof(buf), tag);
    sf_buf_append(buf, &pos, (int)sizeof(buf), " 0x");
    for (int s = 28; s >= 0; s -= 4) {
        uint32_t d = (val >> s) & 0xfu;
        buf[pos++] = (char)(d < 10u ? ('0' + d) : ('a' + d - 10u));
    }
    buf[pos++] = '\n';
    (void)sf_sc3(SF_NR_WRITE, fd, (long)(uintptr_t)buf, pos);
    (void)sf_sc1(SF_NR_CLOSE, fd);
}

/* ---- Whitelist protection (case-insensitive) ---- */
static int sf_is_protected(const char *name) {
    if (!name || !name[0]) return 1;
    if (name[0] == '.' && (name[1] == '\0' || (name[1] == '.' && name[2] == '\0'))) return 1;
    if (sf_streq_ci(name, "mods")) return 1;
    if (sf_streq_ci(name, "ZVC")) return 1;
    if (sf_streq_ci(name, "SOUNDS")) return 1;
    if (sf_streq_ci(name, "A7C_OFF")) return 1;
    if (sf_streq_ci(name, "A7C_OFF.TXT")) return 1;
    return 0;
}

static void sf_build_path(char *dst, int cap, char drv, const char *name) {
    int p = 0;
    if (cap < 4) return;
    dst[p++] = drv;
    dst[p++] = ':';
    dst[p++] = '/';
    while (*name && p < cap - 1) dst[p++] = *name++;
    dst[p] = '\0';
}

/* ---- Strict /proc/self/maps parser (matches verified zvc_sd.h) ---- */
static int sf_same_bytes(uint32_t addr, const uint8_t *sig, uint32_t n) {
    const volatile uint8_t *p = (const volatile uint8_t *)(uintptr_t)(addr & ~1u);
    for (uint32_t i = 0u; i < n; i++) {
        if (p[i] != sig[i]) return 0;
    }
    return 1;
}

static uint32_t sf_parse_maps_line(const char *line, const char *suffix) {
    uint32_t start = 0u;
    int i = 0;
    while (i < 8) {
        char c = line[i++];
        uint32_t d;
        if (c >= '0' && c <= '9') d = (uint32_t)(c - '0');
        else if (c >= 'a' && c <= 'f') d = (uint32_t)(c - 'a' + 10);
        else if (c >= 'A' && c <= 'F') d = (uint32_t)(c - 'A' + 10);
        else return 0u;
        start = (start << 4) | d;
    }
    if (line[i++] != '-') return 0u;
    while (line[i] && line[i] != ' ') i++;
    if (line[i] != ' ') return 0u;
    i++;
    if (line[i] != 'r' || line[i + 2] != 'x') return 0u;
    while (line[i] && line[i] != ' ') i++;
    if (line[i] != ' ') return 0u;
    i++;
    if (!sf_eq_bytes(line + i, "00000000 ", 9u)) return 0u;

    int llen = 0;
    while (line[llen]) llen++;
    int slen = 0;
    while (suffix[slen]) slen++;
    if (llen <= slen) return 0u;
    if (line[llen - slen - 1] != ' ' && line[llen - slen - 1] != '\t') return 0u;
    return sf_eq_bytes(line + llen - slen, suffix, (uint32_t)slen) ? start : 0u;
}

static uint32_t sf_find_lib_base(const char *suffix, uint8_t *page_buf) {
    int fd = (int)sf_sc3(SF_NR_OPEN, (long)(uintptr_t)"/proc/self/maps",
                         SF_O_RDONLY | SF_O_NOFOLLOW, 0);
    if (fd < 0) return 0u;
    char *line = (char *)(page_buf + 512u);
    int lp = 0;
    uint32_t found = 0u;
    while (!found) {
        long n = sf_sc3(SF_NR_READ, fd, (long)(uintptr_t)page_buf, 512);
        if (n == -4 || n == -11) continue;
        if (n <= 0) break;
        for (long i = 0; i < n && !found; i++) {
            char ch = (char)page_buf[i];
            if (ch == '\n') {
                line[lp] = '\0';
                found = sf_parse_maps_line(line, suffix);
                lp = 0;
            } else if (lp < 254) {
                line[lp++] = ch;
            }
        }
    }
    (void)sf_sc1(SF_NR_CLOSE, fd);
    return found;
}

static int sf_resolve_fsys(struct sf_fsys_api *api) {
    if (api->base && api->get_mounts && api->rmdir_rec) return 0;
    sf_zero(api, (uint32_t)sizeof(*api));

    uint8_t *page = (uint8_t *)sf_mmap_anon(4096u);
    if (!page) return -5;

    int fd = (int)sf_sc3(SF_NR_OPEN, (long)(uintptr_t)SF_FSYS_PATH,
                         SF_O_RDONLY | SF_O_NOFOLLOW, 0);
    if (fd < 0) {
        sf_munmap_anon(page, 4096u);
        return -1;
    }
    uint64_t fsz = 0u;
    if (sf_sc5(SF_NR_LLSEEK, fd, 0, 0, (long)(uintptr_t)&fsz, 2) < 0 ||
        fsz != (uint64_t)SF_FSYS_FILE_LEN ||
        sf_sc5(SF_NR_LLSEEK, fd, 0, 0, (long)(uintptr_t)&fsz, 0) < 0) {
        (void)sf_sc1(SF_NR_CLOSE, fd);
        sf_munmap_anon(page, 4096u);
        return -1;
    }
    int rrc = sf_read_exact(fd, page, 4096u);
    (void)sf_sc1(SF_NR_CLOSE, fd);
    if (rrc != 0 || sf_fnv1a(page, 4096u) != SF_FSYS_FNV4096) {
        sf_munmap_anon(page, 4096u);
        return -2;
    }

    uint32_t base = sf_find_lib_base(SF_FSYS_PATH, page);
    sf_munmap_anon(page, 4096u);
    if (!base) return -3;

    static const uint8_t SIG_GET_MOUNTS[8] = {0x26u, 0x49u, 0x01u, 0x20u, 0xf8u, 0xb5u, 0x79u, 0x44u};
    static const uint8_t SIG_RMDIR_REC[8]  = {0xf0u, 0xb5u, 0xadu, 0xf5u, 0x8au, 0x6du, 0x75u, 0x49u};

    if (!sf_same_bytes(base + SF_OFF_GET_MOUNTS, SIG_GET_MOUNTS, 8u) ||
        !sf_same_bytes(base + SF_OFF_RMDIR_REC,  SIG_RMDIR_REC,  8u)) {
        return -4;
    }

    api->base       = base;
    api->get_mounts = (sf_get_mounts_fn)(uintptr_t)((base + SF_OFF_GET_MOUNTS) | 1u);
    api->rmdir_rec  = (sf_rmdir_rec_fn) (uintptr_t)((base + SF_OFF_RMDIR_REC)  | 1u);
    return 0;
}

/* ---- Native ux::wgtsys Toast UI (delayed display after menu closes) ---- */
static void sf_tick(void *self) {
    struct sf_toast_ui *ui = SF->ui;
    if (!ui || !ui->ready || !ui->active) return;
    if (self != (void *)ui->ticker_buf) return;
    if ((uint32_t)sf_sc0(SF_NR_GETTID) != ui->tid) return;

    uint32_t b = ui->obj_base;

    /* Wait until KEY_MENU finishes closing the menu before showing the banner */
    if (ui->delay_frames > 0u) {
        ui->delay_frames--;
        if (ui->delay_frames == 0u) {
            ((sf_text_fn)(uintptr_t)(b + SF_LABEL_SET_TEXT))(ui->label1_buf, ui->line1);
            ((sf_text_fn)(uintptr_t)(b + SF_LABEL_SET_TEXT))(ui->label2_buf, ui->line2);
            sf_get_mono(&ui->start_sec, &ui->start_nsec);
            ((sf_unary_fn)(uintptr_t)(b + SF_LAYER_MOVE_LAST))(ui->layer);
            ((sf_bool_fn)(uintptr_t)(b + SF_LAYER_SET_ACTIVE))(ui->layer, 1);
            ui->raise_left = 15u;
        }
        return;
    }

    if (ui->raise_left > 0u) {
        ui->raise_left--;
        ((sf_unary_fn)(uintptr_t)(b + SF_LAYER_MOVE_LAST))(ui->layer);
        ((sf_bool_fn)(uintptr_t)(b + SF_LAYER_SET_ACTIVE))(ui->layer, 1);
    }

    if (sf_elapsed_ge_3500ms(ui->start_sec, ui->start_nsec)) {
        ui->active = 0u;
        ((sf_bool_fn)(uintptr_t)(b + SF_LAYER_SET_ACTIVE))(ui->layer, 0);
        ((sf_bool_fn)(uintptr_t)(b + SF_WGT_SET_ANIMATE))(ui->ticker_buf, 0);
    }
}

static void sf_destroy_layer_if_present(uint32_t obj_base, void *sys, uint32_t id) {
    void *old = ((void *(*)(void *, const uint32_t *))(uintptr_t)(obj_base + SF_WS_GET_LAYER))(sys, &id);
    if (old) {
        ((void (*)(void *, const uint32_t *))(uintptr_t)(obj_base + SF_WS_DESTROY_LAYER))(sys, &id);
    }
}

static int sf_init_label(uint32_t obj_base, uint8_t *buf, uint32_t layer_id,
                         float x, float y, float w, float h,
                         float scale, float inv_scale, uint32_t *out_cjk) {
    sf_zero(buf, SF_LABEL_BYTES);
    ((sf_ctor_fn)(uintptr_t)(obj_base + SF_LABEL_CTOR))(buf);
    uint32_t attrs[6] = {
        SF_FONT_CJK, 0x0207a00fu, 0x0207a000u, SF_HALIGN_CENTER, 0x02076002u, 0xffffffffu
    };
    sf_copy(buf + 0x2b4u, attrs, (uint32_t)sizeof(attrs));
    ((sf_u32_fn)(uintptr_t)(obj_base + SF_LABEL_SET_FONT))(buf, SF_FONT_CJK);
    uint32_t cjk = 1u;
    if (!*(void *const *)(buf + 0x1f4u)) {
        cjk = 0u;
        attrs[0] = SF_FONT_ENG;
        sf_copy(buf + 0x2b4u, attrs, (uint32_t)sizeof(attrs));
        ((sf_u32_fn)(uintptr_t)(obj_base + SF_LABEL_SET_FONT))(buf, SF_FONT_ENG);
    }
    ((sf_u32_fn)(uintptr_t)(obj_base + SF_LABEL_SET_HALIGN))(buf, SF_HALIGN_CENTER);
    ((sf_u32_fn)(uintptr_t)(obj_base + SF_LABEL_SET_VALIGN))(buf, 1u);
    if (!*(void *const *)(buf + 0x1f4u)) return -1;
    if (out_cjk) *out_cjk = cjk;
    ((sf_layer_id_fn)(uintptr_t)(obj_base + SF_WIDGET_SET_LAYER))(buf, &layer_id);

    const float xy[2] = {x, y};
    const float sc[2] = {scale, scale};
    const unsigned char tint[4] = {255u, 255u, 255u, 255u};
    ((sf_vec2_fn)(uintptr_t)(obj_base + SF_WIDGET_SET_POS))(buf, xy);
    ((sf_size_fn)(uintptr_t)(obj_base + SF_LABEL_SET_SIZE))(buf, w * inv_scale, h * inv_scale);
    ((sf_vec2_fn)(uintptr_t)(obj_base + SF_WIDGET_SET_SCALE))(buf, sc);
    ((sf_color_fn)(uintptr_t)(obj_base + SF_WIDGET_SET_COLOR))(buf, tint);
    return 0;
}

static int sf_toast_ensure(uint32_t obj_base) {
    if (SF->ui && SF->ui->ready) return 0;

    if (!SF->ui) {
        struct sf_toast_ui *mem = (struct sf_toast_ui *)sf_mmap_anon(4096u);
        if (!mem) return -1;
        sf_zero(mem, (uint32_t)sizeof(*mem));
        SF->ui = mem;
    }

    struct sf_toast_ui *ui = SF->ui;
    ui->obj_base = obj_base;
    ui->tid = (uint32_t)sf_sc0(SF_NR_GETTID);

    void *sys = ((sf_ws_inst_fn)(uintptr_t)(obj_base + SF_WS_GET_INSTANCE))();
    if (!sys) return -2;

    sf_zero(ui->ticker_buf, SF_PANEL_BYTES);
    ((sf_ctor_fn)(uintptr_t)(obj_base + SF_WIDGET_CTOR))(ui->ticker_buf);
    uintptr_t *orig_vt = *(uintptr_t *const *)ui->ticker_buf;
    if (!orig_vt || orig_vt[32] != (uintptr_t)(obj_base + SF_WGT_ON_ANIMATE)) return -3;

    sf_copy(ui->vtable, orig_vt - 2, (uint32_t)sizeof(ui->vtable));
    ui->vtable[34] = ((uintptr_t)sf_tick) | 1u;
    *(uintptr_t **)ui->ticker_buf = (uintptr_t *)ui->vtable + 2;

    ui->layer_id = ((sf_id_fn)(uintptr_t)(obj_base + SF_ID_GEN))("A7C_SF_TOAST_V6");
    sf_destroy_layer_if_present(obj_base, sys, ui->layer_id);
    ui->layer = ((sf_create_layer_fn)(uintptr_t)(obj_base + SF_WS_CREATE_LAYER))(sys, &ui->layer_id);
    if (!ui->layer) return -4;
    ((sf_bool_fn)(uintptr_t)(obj_base + SF_LAYER_SET_ACTIVE))(ui->layer, 0);
    ((sf_bool_fn)(uintptr_t)(obj_base + SF_LAYER_SET_CLEAR))(ui->layer, 1);

    /* High-contrast centered panel: x=110, y=42, w=420, h=70, Sony orange 2px border */
    sf_zero(ui->panel_buf, SF_PANEL_BYTES);
    ((sf_ctor_fn)(uintptr_t)(obj_base + SF_PANEL_CTOR))(ui->panel_buf);
    ((sf_layer_id_fn)(uintptr_t)(obj_base + SF_WIDGET_SET_LAYER))(ui->panel_buf, &ui->layer_id);
    {
        const float xy[2] = {110.0f, 42.0f};
        const unsigned char fill[4] = {12u, 16u, 24u, 240u};
        const unsigned char edge[4] = {234u, 114u, 36u, 255u};
        ((sf_vec2_fn)(uintptr_t)(obj_base + SF_WIDGET_SET_POS))(ui->panel_buf, xy);
        ((sf_size_fn)(uintptr_t)(obj_base + SF_PANEL_SET_SIZE))(ui->panel_buf, 420.0f, 70.0f);
        ((sf_color_fn)(uintptr_t)(obj_base + SF_PANEL_SET_COLOR))(ui->panel_buf, fill);
        ((sf_size_fn)(uintptr_t)(obj_base + SF_PANEL_SET_ESIZE))(ui->panel_buf, 2.0f, 2.0f);
        ((sf_color_fn)(uintptr_t)(obj_base + SF_PANEL_SET_ECOLOR))(ui->panel_buf, edge);
    }

    uint32_t cjk1 = 1u, cjk2 = 1u;
    if (sf_init_label(obj_base, ui->label1_buf, ui->layer_id,
                      120.0f, 48.0f, 400.0f, 28.0f, 0.72f, 1.3888889f, &cjk1) != 0) {
        return -5;
    }
    if (sf_init_label(obj_base, ui->label2_buf, ui->layer_id,
                      120.0f, 78.0f, 400.0f, 26.0f, 0.60f, 1.6666667f, &cjk2) != 0) {
        return -6;
    }
    ui->is_cjk = (cjk1 && cjk2) ? 1u : 0u;

    ui->ticker_layer_id = ((sf_id_fn)(uintptr_t)(obj_base + SF_ID_GEN))("A7C_SF_TICK_V6");
    sf_destroy_layer_if_present(obj_base, sys, ui->ticker_layer_id);
    ui->ticker_layer = ((sf_create_layer_fn)(uintptr_t)(obj_base + SF_WS_CREATE_LAYER))(sys, &ui->ticker_layer_id);
    if (!ui->ticker_layer) return -7;
    ((sf_bool_fn)(uintptr_t)(obj_base + SF_LAYER_SET_CLEAR))(ui->ticker_layer, 0);
    ((sf_layer_id_fn)(uintptr_t)(obj_base + SF_WIDGET_SET_LAYER))(ui->ticker_buf, &ui->ticker_layer_id);
    ((sf_bool_fn)(uintptr_t)(obj_base + SF_LAYER_SET_ACTIVE))(ui->ticker_layer, 1);

    ui->ready = 1u;
    return 0;
}

static void sf_show_toast_and_close(const char *cjk1, const char *cjk2,
                                    const char *eng1, const char *eng2) {
    uint8_t *page = (uint8_t *)sf_mmap_anon(4096u);
    if (!page) return;
    uint32_t obj_base = sf_find_lib_base(SF_LIBOBJ_PATH, page);
    sf_munmap_anon(page, 4096u);
    if (!obj_base) return;

    int trc = sf_toast_ensure(obj_base);
    sf_log_tmp("toast_rc", (uint32_t)trc);
    if (trc == 0 && SF->ui && SF->ui->ready) {
        struct sf_toast_ui *ui = SF->ui;
        sf_str_copy(ui->line1, (int)sizeof(ui->line1), ui->is_cjk ? cjk1 : eng1);
        sf_str_copy(ui->line2, (int)sizeof(ui->line2), ui->is_cjk ? cjk2 : eng2);
        ui->active = 1u;
        ui->delay_frames = 6u; /* wait for menu close animation to settle */
        ui->raise_left = 0u;
        ((sf_bool_fn)(uintptr_t)(obj_base + SF_WGT_SET_ANIMATE))(ui->ticker_buf, 1);
    }

    /* Close menu back to live view */
    uint32_t mgr = *(volatile uint32_t *)(uintptr_t)(obj_base + SF_EV_DIRECT);
    if (mgr) {
        void *ev = ((void *(*)(uint32_t))(uintptr_t)(obj_base + SF_EV_OPNEW))(16u);
        if (ev) {
            ((void (*)(void *, uint32_t, uint8_t, uint8_t))(uintptr_t)(obj_base + SF_EV_CTOR))(
                ev, SF_KEY_MENU, 4u, 1u);
            ((void (*)(uint32_t, void *, uint32_t))(uintptr_t)(obj_base + SF_EV_PUSH))(
                mgr, ev, 1u);
        }
    }
}

/* ---- Core one-click soft-format execution ---- */
static void sf_remove_dir_checked(char drv, const char *name,
                                  uint32_t *deleted, uint32_t *failed) {
    char path[96];
    if (sf_is_protected(name)) return;
    sf_build_path(path, (int)sizeof(path), drv, name);
    int rc = SF->fsys.rmdir_rec(path);
    if (rc == 0) (*deleted)++;
    else (*failed)++;
}

static void sf_execute(void) {
    if (SF->busy) return;
    SF->busy = 1u;
    SF->last_deleted = 0u;
    SF->last_failed = 0u;

    int res = sf_resolve_fsys(&SF->fsys);
    if (res != 0) {
        sf_log_tmp("fsys_err", (uint32_t)(-res));
        sf_show_toast_and_close("软格式化失败", "请重试", "SoftFormat Failed", "Please retry");
        SF->busy = 0u;
        return;
    }

    uint32_t mask = SF->fsys.get_mounts();
    if ((mask & 0x0fu) == 0u) {
        sf_show_toast_and_close("未检测到 SD 卡", "请插卡后重试", "No SD Card", "Insert card & retry");
        SF->busy = 0u;
        return;
    }

    uint32_t deleted = 0u;
    uint32_t failed = 0u;

    for (int di = 0; di < 4; di++) {
        if (!(mask & (1u << di))) continue;
        char drv = (char)('A' + di);
        sf_remove_dir_checked(drv, "DCIM", &deleted, &failed);
        sf_remove_dir_checked(drv, "PRIVATE", &deleted, &failed);
        sf_remove_dir_checked(drv, "MP_ROOT", &deleted, &failed);
        sf_remove_dir_checked(drv, "AVF_INFO", &deleted, &failed);
        sf_remove_dir_checked(drv, "CROP", &deleted, &failed);
    }

    SF->last_deleted = deleted;
    SF->last_failed = failed;

    char cjk1[64], eng1[64];
    int p1 = 0, pe = 0;
    cjk1[0] = '\0'; eng1[0] = '\0';
    sf_buf_append(cjk1, &p1, (int)sizeof(cjk1), "软格式化完成  已删 ");
    sf_buf_uint(cjk1, &p1, (int)sizeof(cjk1), deleted);
    sf_buf_append(cjk1, &p1, (int)sizeof(cjk1), " 项");

    sf_buf_append(eng1, &pe, (int)sizeof(eng1), "SoftFormat Done (");
    sf_buf_uint(eng1, &pe, (int)sizeof(eng1), deleted);
    sf_buf_append(eng1, &pe, (int)sizeof(eng1), ")");

    sf_show_toast_and_close(cjk1, "拍摄一张图片后即可完成清理",
                            eng1, "Take 1 photo to finish");
    SF->busy = 0u;
}

__attribute__((visibility("default")))
int sf_life(int reason) {
    (void)reason;
    if (SF->magic != SF_MAGIC) {
        sf_zero(SF, (uint32_t)sizeof(*SF));
        SF->magic = SF_MAGIC;
    }
    return 0;
}

__attribute__((visibility("default")))
int sf_cfg(int reason) {
    if (reason != 2) return 0;
    uint8_t act = SF->sub[SF_SUB_ACTION];
    if (act == SF->last_action) return 0;
    SF->last_action = act;
    if (act == 1u) {
        sf_execute();
    }
    return 0;
}
