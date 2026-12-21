/*
 * sys-notif: Ultra-lightweight, modern notification and OSD daemon for Arch Linux / BSPWM.
 *
 * Features:
 *   - Extremely low memory: ~6-10 MB RSS.
 *   - Backward shrinking white progress countdown bar on notification cards.
 *   - Fast non-blocking D-Bus client for CLI --osd calls (<2ms).
 *   - Smooth spam-safe OSD HUD with audio debouncing (no overlapping distortion).
 *   - Full support for volume > 100% (up to 150% amplification) with boost styling.
 *   - App icon support with web service auto-detection (Instagram, WhatsApp, YouTube, etc.).
 *   - Modern floating notification cards with Catppuccin Mocha aesthetic and notification chime.
 *   - 32-bit ARGB TrueColor with Cairo antialiased rounded corners and Pango typography.
 *   - Full Freedesktop org.freedesktop.Notifications D-Bus compliance.
 */

#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <time.h>
#include <math.h>
#include <signal.h>
#include <malloc.h>
#include <sys/stat.h>

#include <X11/Xlib.h>
#include <X11/Xutil.h>
#include <X11/Xatom.h>
#include <X11/extensions/Xrandr.h>
#include <cairo/cairo.h>
#include <cairo/cairo-xlib.h>
#include <pango/pangocairo.h>
#include <gdk-pixbuf/gdk-pixbuf.h>
#include <gio/gio.h>

/* Introspection data for org.freedesktop.Notifications */
static const gchar introspection_xml[] =
  "<node>"
  "  <interface name='org.freedesktop.Notifications'>"
  "    <method name='GetCapabilities'>"
  "      <arg type='as' name='capabilities' direction='out'/>"
  "    </method>"
  "    <method name='Notify'>"
  "      <arg type='s' name='app_name' direction='in'/>"
  "      <arg type='u' name='replaces_id' direction='in'/>"
  "      <arg type='s' name='app_icon' direction='in'/>"
  "      <arg type='s' name='summary' direction='in'/>"
  "      <arg type='s' name='body' direction='in'/>"
  "      <arg type='as' name='actions' direction='in'/>"
  "      <arg type='a{sv}' name='hints' direction='in'/>"
  "      <arg type='i' name='expire_timeout' direction='in'/>"
  "      <arg type='u' name='id' direction='out'/>"
  "    </method>"
  "    <method name='CloseNotification'>"
  "      <arg type='u' name='id' direction='in'/>"
  "    </method>"
  "    <method name='GetServerInformation'>"
  "      <arg type='s' name='name' direction='out'/>"
  "      <arg type='s' name='vendor' direction='out'/>"
  "      <arg type='s' name='version' direction='out'/>"
  "      <arg type='s' name='spec_version' direction='out'/>"
  "    </method>"
  "    <signal name='NotificationClosed'>"
  "      <arg type='u' name='id'/>"
  "      <arg type='u' name='reason'/>"
  "    </signal>"
  "    <signal name='ActionInvoked'>"
  "      <arg type='u' name='id'/>"
  "      <arg type='s' name='action_key'/>"
  "    </signal>"
  "  </interface>"
  "</node>";

/* Dusk Horizon Color Palette (matched to wallpaper2.jpg) */
#define COLOR_BASE_R    (24.0 / 255.0)
#define COLOR_BASE_G    (26.0 / 255.0)
#define COLOR_BASE_B    (44.0 / 255.0)
#define COLOR_BASE_A    0.95

#define COLOR_MANTLE_R  (19.0 / 255.0)
#define COLOR_MANTLE_G  (21.0 / 255.0)
#define COLOR_MANTLE_B  (35.0 / 255.0)
#define COLOR_MANTLE_A  0.94

#define COLOR_SURFACE_R (35.0 / 255.0)
#define COLOR_SURFACE_G (36.0 / 255.0)
#define COLOR_SURFACE_B (59.0 / 255.0)
#define COLOR_SURFACE_A 0.88

#define COLOR_TEXT_R    (243.0 / 255.0)
#define COLOR_TEXT_G    (230.0 / 255.0)
#define COLOR_TEXT_B    (220.0 / 255.0)

#define COLOR_SUBTEXT_R (184.0 / 255.0)
#define COLOR_SUBTEXT_G (173.0 / 255.0)
#define COLOR_SUBTEXT_B (196.0 / 255.0)

#define COLOR_BLUE_R    (123.0 / 255.0)
#define COLOR_BLUE_G    (155.0 / 255.0)
#define COLOR_BLUE_B    (224.0 / 255.0)

#define COLOR_PEACH_R   (247.0 / 255.0)
#define COLOR_PEACH_G   (178.0 / 255.0)
#define COLOR_PEACH_B   (119.0 / 255.0)

#define COLOR_RED_R     (235.0 / 255.0)
#define COLOR_RED_G     (111.0 / 255.0)
#define COLOR_RED_B     (124.0 / 255.0)

#define COLOR_GREEN_R   (141.0 / 255.0)
#define COLOR_GREEN_G   (211.0 / 255.0)
#define COLOR_GREEN_B   (158.0 / 255.0)

/* X11 & App State */
static Display *dpy = NULL;
static int screen = 0;
static Window root = 0;
static Visual *visual = NULL;
static Colormap colormap = 0;
static int depth = 0;
static GDBusConnection *dbus_conn = NULL;
static guint next_id = 1;
static gint64 last_sound_time = 0;
static gboolean has_xrandr = FALSE;
static int rr_event_base = 0;
static int rr_error_base = 0;

static void get_active_monitor_rect(int *out_x, int *out_y, int *out_w, int *out_h) {
    int mx = 0, my = 0;
    int mw = DisplayWidth(dpy, screen);
    int mh = DisplayHeight(dpy, screen);

    XWindowAttributes wa;
    if (dpy && root != None && XGetWindowAttributes(dpy, root, &wa) && wa.width > 0 && wa.height > 0) {
        mw = wa.width;
        mh = wa.height;
    }

    if (has_xrandr && dpy && root != None) {
        int px = 0, py = 0, wx = 0, wy = 0;
        unsigned int mask = 0;
        Window rr = None, cw = None;
        gboolean have_ptr = XQueryPointer(dpy, root, &rr, &cw, &px, &py, &wx, &wy, &mask) != 0;

        int nmon = 0;
        XRRMonitorInfo *mons = XRRGetMonitors(dpy, root, True, &nmon);
        if (mons && nmon > 0) {
            int chosen = -1;
            if (have_ptr) {
                for (int i = 0; i < nmon; i++) {
                    if (mons[i].width > 0 && mons[i].height > 0 &&
                        px >= mons[i].x && px < mons[i].x + mons[i].width &&
                        py >= mons[i].y && py < mons[i].y + mons[i].height) {
                        chosen = i;
                        break;
                    }
                }
            }
            if (chosen < 0) {
                for (int i = 0; i < nmon; i++) {
                    if (mons[i].primary && mons[i].width > 0 && mons[i].height > 0) {
                        chosen = i;
                        break;
                    }
                }
            }
            if (chosen < 0) {
                for (int i = 0; i < nmon; i++) {
                    if (mons[i].width > 0 && mons[i].height > 0) {
                        chosen = i;
                        break;
                    }
                }
            }
            if (chosen >= 0) {
                mx = mons[chosen].x;
                my = mons[chosen].y;
                mw = mons[chosen].width;
                mh = mons[chosen].height;
            }
            XRRFreeMonitors(mons);
        }
    }

    if (mw < 320) mw = 320;
    if (mh < 200) mh = 200;
    *out_x = mx;
    *out_y = my;
    *out_w = mw;
    *out_h = mh;
}

static int clamp_dim(int val, int lo, int hi) {
    if (hi < lo) return hi;
    if (val < lo) return lo;
    if (val > hi) return hi;
    return val;
}

/* OSD State */
typedef struct {
    Window win;
    cairo_surface_t *surface;
    cairo_t *cr;
    int width;
    int height;
    int alloc_width;
    int alloc_height;
    int x;
    int y;
    gboolean visible;
    gint percent;
    gboolean is_muted;
    char type[32];      /* "volume", "brightness", "touchpad", "gaming", "fnlock", "kbdlock" */
    char label[64];
    guint timer_id;
} OSDState;

static OSDState osd = {0};

#define MAX_GROUP_MSGS 5
#define MAX_LOG_HISTORY 500
#define MAX_VISIBLE_NOTIFS 5

/* What kind of card this is (drives layout and grouping) */
typedef enum {
    NOTIF_KIND_NORMAL = 0,
    NOTIF_KIND_DM,
    NOTIF_KIND_GROUP,
    NOTIF_KIND_WIFI,
    NOTIF_KIND_BLUETOOTH
} NotifKind;

/* Notification Item */
typedef struct NotificationItem {
    guint id;
    NotifKind kind;
    char *app_name;
    char *summary;
    char *messages[MAX_GROUP_MSGS];
    char *message_senders[MAX_GROUP_MSGS];   /* Sender name for each group message */
    cairo_surface_t *message_surfs[MAX_GROUP_MSGS]; /* Sender avatar for each group message */
    int msg_count;       /* Active text message lines in card (0 to 5) */
    int total_msgs;      /* Total text messages received in this thread */
    int reel_count;      /* Number of reels received (tracked separately, piled into pill) */
    char *latest_reel_text;
    char *icon_name;
    GdkPixbuf *pixbuf;
    cairo_surface_t *icon_surf;
    gboolean is_avatar;
    guint8 urgency;      /* 0: low, 1: normal, 2: critical */
    gboolean is_transient;
    char *thread_id;
    char *default_action_key;
    Window win;
    cairo_surface_t *surface;
    cairo_t *cr;
    int width;
    int height;
    int x;
    int y;
    guint timer_id;
    gint64 start_time_us;
    gint64 duration_us;
    double progress;
    gboolean is_hovered; /* True when mouse cursor is hovering over the card */
    guint anim_timer_id;
    gboolean is_battery_alert;
    gboolean is_battery_critical; /* <= 10% */
    gboolean is_battery_emergency;/* <= 5% */
    int battery_pct;              /* e.g. 5, 10, or -1 if unknown */
    gboolean enter_done;
    gboolean is_closing;
    gint64 close_start_us;
    int slide_offset_x;
    int slide_offset_y;
    double fade_alpha;
    struct NotificationItem *next;
} NotificationItem;

static NotificationItem *notif_list = NULL;

/* Cached font descriptions to prevent continuous reallocations */
static PangoFontDescription *f_app = NULL;
static PangoFontDescription *f_sum = NULL;
static PangoFontDescription *f_body = NULL;
static PangoFontDescription *f_badge = NULL;
static PangoFontDescription *f_group = NULL;
static PangoFontDescription *f_osd_icon = NULL;
static PangoFontDescription *f_osd_pct = NULL;
static PangoFontDescription *f_bat_icon = NULL;
static PangoFontDescription *f_bat_title = NULL;
static PangoFontDescription *f_bat_pill = NULL;
static PangoFontDescription *f_meta = NULL;

static void init_fonts(void) {
    if (!f_app) f_app = pango_font_description_from_string("JetBrains Mono Bold 8.5");
    if (!f_sum) f_sum = pango_font_description_from_string("JetBrains Mono Bold 11.5");
    if (!f_body) f_body = pango_font_description_from_string("JetBrains Mono 9.5");
    if (!f_badge) f_badge = pango_font_description_from_string("JetBrainsMono Nerd Font 13");
    if (!f_group) f_group = pango_font_description_from_string("JetBrains Mono Bold 8");
    if (!f_osd_icon) f_osd_icon = pango_font_description_from_string("JetBrainsMono Nerd Font 13");
    if (!f_osd_pct) f_osd_pct = pango_font_description_from_string("JetBrains Mono Bold 10");
    if (!f_bat_icon) f_bat_icon = pango_font_description_from_string("JetBrainsMono Nerd Font Bold 22");
    if (!f_bat_title) f_bat_title = pango_font_description_from_string("JetBrains Mono Bold 11.5");
    if (!f_bat_pill) f_bat_pill = pango_font_description_from_string("JetBrains Mono Bold 8.5");
    if (!f_meta) f_meta = pango_font_description_from_string("JetBrains Mono Bold 8");
}

/* Helper: draw rounded rectangle */
static void draw_rounded_rect(cairo_t *cr, double x, double y, double w, double h, double r) {
    if (w <= 0 || h <= 0) return;
    if (r > h / 2.0) r = h / 2.0;
    if (r > w / 2.0) r = w / 2.0;
    cairo_new_sub_path(cr);
    cairo_arc(cr, x + w - r, y + r, r, -M_PI_2, 0);
    cairo_arc(cr, x + w - r, y + h - r, r, 0, M_PI_2);
    cairo_arc(cr, x + r, y + h - r, r, M_PI_2, M_PI);
    cairo_arc(cr, x + r, y + r, r, M_PI, 3 * M_PI_2);
    cairo_close_path(cr);
}

/* Small rounded pill with text, right aligned at right_x. Returns the pill's left edge. */
static double draw_pill_right(cairo_t *cr, PangoFontDescription *font, const char *text,
                              double r, double g, double b, double right_x, double y) {
    if (!text || !*text) return right_x;
    PangoLayout *l = pango_cairo_create_layout(cr);
    pango_layout_set_font_description(l, font ? font : f_meta);
    pango_layout_set_text(l, text, -1);
    int tw = 0, th = 0;
    pango_layout_get_pixel_size(l, &tw, &th);
    double pw = (double)tw + 12.0;
    double ph = 16.0;
    double px = right_x - pw;
    draw_rounded_rect(cr, px, y, pw, ph, 8.0);
    cairo_set_source_rgba(cr, r, g, b, 0.16);
    cairo_fill_preserve(cr);
    cairo_set_source_rgba(cr, r, g, b, 0.55);
    cairo_set_line_width(cr, 1.0);
    cairo_stroke(cr);
    cairo_set_source_rgb(cr, r, g, b);
    cairo_move_to(cr, px + 6.0, y + (ph - (double)th) / 2.0 - 0.5);
    pango_cairo_show_layout(cr, l);
    g_object_unref(l);
    return px;
}

/* Draw a colored monogram tile/circle (used when no icon or avatar is available) */
static void draw_monogram(cairo_t *cr, double x, double y, double size, const char *name, gboolean circle) {
    static const double palette[6][3] = {
        {123.0/255.0, 155.0/255.0, 224.0/255.0},
        {247.0/255.0, 178.0/255.0, 119.0/255.0},
        {141.0/255.0, 211.0/255.0, 158.0/255.0},
        {235.0/255.0, 111.0/255.0, 124.0/255.0},
        {200.0/255.0, 132.0/255.0, 166.0/255.0},
        {142.0/255.0, 202.0/255.0, 230.0/255.0}
    };
    unsigned h = 0;
    const char *p = (name && *name) ? name : "?";
    for (; *p; p++) h = h * 31u + (unsigned char)*p;
    const double *c = palette[h % 6];

    if (circle) {
        cairo_arc(cr, x + size / 2.0, y + size / 2.0, size / 2.0, 0, 2 * M_PI);
    } else {
        draw_rounded_rect(cr, x, y, size, size, size * 0.28);
    }
    cairo_set_source_rgba(cr, c[0], c[1], c[2], 0.95);
    cairo_fill(cr);

    char initial[8] = {0};
    gunichar ch = g_utf8_get_char_validated(name ? name : "", -1);
    while (ch != (gunichar)-1 && ch != (gunichar)-2 && ch != 0 && !g_unichar_isalnum(ch)) {
        name = g_utf8_next_char(name);
        ch = g_utf8_get_char_validated(name, -1);
    }
    if (ch == (gunichar)-1 || ch == (gunichar)-2 || ch == 0) ch = '?';
    ch = g_unichar_toupper(ch);
    g_unichar_to_utf8(ch, initial);

    char font_str[64];
    snprintf(font_str, sizeof(font_str), "JetBrains Mono Bold %.1f", size * 0.44);
    PangoFontDescription *fd = pango_font_description_from_string(font_str);
    PangoLayout *l = pango_cairo_create_layout(cr);
    pango_layout_set_font_description(l, fd);
    pango_layout_set_text(l, initial, -1);
    int tw = 0, th = 0;
    pango_layout_get_pixel_size(l, &tw, &th);
    cairo_set_source_rgba(cr, 24.0/255.0, 26.0/255.0, 44.0/255.0, 0.95);
    cairo_move_to(cr, x + (size - tw) / 2.0, y + (size - th) / 2.0);
    pango_cairo_show_layout(cr, l);
    g_object_unref(l);
    pango_font_description_free(fd);
}

/* Find 32-bit ARGB TrueColor Visual for transparent rounded corners */
static void init_visual() {
    XVisualInfo vinfo;
    if (XMatchVisualInfo(dpy, screen, 32, TrueColor, &vinfo)) {
        visual = vinfo.visual;
        depth = 32;
        colormap = XCreateColormap(dpy, root, visual, AllocNone);
    } else {
        visual = DefaultVisual(dpy, screen);
        depth = DefaultDepth(dpy, screen);
        colormap = DefaultColormap(dpy, screen);
    }
}

/* ==========================================================================
 * Native Battery & Power Monitor State & Audio Dispatch
 * ========================================================================== */
static char g_bat_path[256] = {0};
static char g_bat_last_status[32] = {0};
static gboolean g_bat_alert_20 = FALSE;
static gboolean g_bat_alert_10 = FALSE;
static gboolean g_bat_alert_5 = FALSE;
static gboolean g_bat_alert_full = FALSE;

static void init_battery_monitor(void) {
    if (access("/sys/class/power_supply/BAT1", F_OK) == 0) {
        snprintf(g_bat_path, sizeof(g_bat_path), "/sys/class/power_supply/BAT1");
    } else if (access("/sys/class/power_supply/BAT0", F_OK) == 0) {
        snprintf(g_bat_path, sizeof(g_bat_path), "/sys/class/power_supply/BAT0");
    } else {
        GDir *dir = g_dir_open("/sys/class/power_supply", 0, NULL);
        if (dir) {
            const char *name;
            while ((name = g_dir_read_name(dir)) != NULL) {
                if (g_str_has_prefix(name, "BAT")) {
                    snprintf(g_bat_path, sizeof(g_bat_path), "/sys/class/power_supply/%s", name);
                    break;
                }
            }
            g_dir_close(dir);
        }
    }

    if (g_bat_path[0] != '\0') {
        char path_st[300];
        snprintf(path_st, sizeof(path_st), "%s/status", g_bat_path);
        FILE *f = fopen(path_st, "r");
        if (f) {
            if (fgets(g_bat_last_status, sizeof(g_bat_last_status), f)) {
                g_strstrip(g_bat_last_status);
            }
            fclose(f);
        }
    }
}

static int get_current_battery_capacity(void) {
    if (g_bat_path[0] == '\0') {
        init_battery_monitor();
    }
    if (g_bat_path[0] == '\0') return -1;

    char path_cap[300];
    snprintf(path_cap, sizeof(path_cap), "%s/capacity", g_bat_path);
    FILE *f = fopen(path_cap, "r");
    if (!f) return -1;
    int cap = -1;
    if (fscanf(f, "%d", &cap) != 1) cap = -1;
    fclose(f);
    return cap;
}

/* Detect any battery low/critical warning and extract remaining percentage */
static gboolean detect_battery_alert(const char *app, const char *sum, const char *bod, guint8 urgency, int *out_pct) {
    if (out_pct) *out_pct = -1;
    if (!app && !sum) return FALSE;

    /* Filter out harmless AC and charged notifications */
    if (sum) {
        if (strcasestr(sum, "AC Power") || strcasestr(sum, "Connected") ||
            strcasestr(sum, "Fully Charged") || strcasestr(sum, "Charged") ||
            strcasestr(sum, "Disconnected")) {
            return FALSE;
        }
    }
    if (bod) {
        if (strcasestr(bod, "now charging") || strcasestr(bod, "Fully Charged") ||
            strcasestr(bod, "Charger Disconnected")) {
            return FALSE;
        }
    }

    if (app && (strcasestr(app, "whatsapp") || strcasestr(app, "telegram") ||
                strcasestr(app, "discord") || strcasestr(app, "slack") ||
                strcasestr(app, "instagram"))) {
        return FALSE;
    }

    gboolean is_pm = (app && (strcasestr(app, "Power Manager") || strcasestr(app, "power-manager") ||
                              strcasestr(app, "upower") || strcasestr(app, "battery")));
    gboolean has_bat = ((sum && strcasestr(sum, "battery") != NULL) ||
                        (bod && strcasestr(bod, "battery") != NULL) ||
                        (app && strcasestr(app, "battery") != NULL));
    gboolean has_warn_word = ((sum && (strcasestr(sum, "warn") || strcasestr(sum, "crit") ||
                                       strcasestr(sum, "emerg") || strcasestr(sum, "low") ||
                                       strcasestr(sum, "empty") || strcasestr(sum, "caution"))) ||
                              (bod && (strcasestr(bod, "warn") || strcasestr(bod, "crit") ||
                                       strcasestr(bod, "emerg") || strcasestr(bod, "low") ||
                                       strcasestr(bod, "empty") || strcasestr(bod, "caution"))));
    gboolean has_urg = (urgency == 2);

    if ((is_pm || has_bat) && (has_warn_word || has_urg)) {
        int pct = -1;
        /* Look for digits followed by % in sum */
        if (sum) {
            const char *p = sum;
            while (*p) {
                if (g_ascii_isdigit(*p)) {
                    int val = atoi(p);
                    const char *q = p;
                    while (g_ascii_isdigit(*q)) q++;
                    if (*q == '%' || (val >= 1 && val <= 100)) {
                        pct = val;
                        break;
                    }
                    p = q;
                } else {
                    p++;
                }
            }
        }
        /* Look in bod if not found in sum */
        if (pct < 0 && bod) {
            const char *p = bod;
            while (*p) {
                if (g_ascii_isdigit(*p)) {
                    int val = atoi(p);
                    const char *q = p;
                    while (g_ascii_isdigit(*q)) q++;
                    if (*q == '%' || (val >= 1 && val <= 100)) {
                        pct = val;
                        break;
                    }
                    p = q;
                } else {
                    p++;
                }
            }
        }
        /* Fallback to sysfs capacity if still not found */
        if (pct < 0) {
            pct = get_current_battery_capacity();
        }
        /* Fallback if sysfs has no battery or desktop: infer from urgency / keywords */
        if (pct < 0) {
            if ((sum && strcasestr(sum, "emerg")) || (bod && strcasestr(bod, "emerg"))) pct = 5;
            else if (urgency == 2 || (sum && strcasestr(sum, "crit")) || (bod && strcasestr(bod, "crit"))) pct = 10;
            else pct = 20;
        }

        if (pct > 20 && !has_warn_word && !has_urg) {
            return FALSE;
        }

        if (out_pct) *out_pct = pct;
        return TRUE;
    }
    return FALSE;
}

/* Dedicated Battery Audio Alert Engine (PipeWire / PulseAudio / MPV native audio) */
static void play_battery_alert_audio(int tier) {
    /* Debounce rapid repeat triggers within 1 second */
    static gint64 last_bat_sound_time = 0;
    gint64 now = g_get_monotonic_time();
    if (now - last_bat_sound_time < 1000000) {
        return;
    }
    last_bat_sound_time = now;

    pid_t pid = fork();
    if (pid == 0) {
        setsid();
        close(STDIN_FILENO);
        close(STDOUT_FILENO);
        close(STDERR_FILENO);

        /* 1. Unmute default sink to ensure emergency sounds are audible */
        system("pactl set-sink-mute @DEFAULT_SINK@ 0 2>/dev/null");

        /* 2. Determine sound file and repetition based on urgency tier */
        const char *sound_file;
        int repeat_count = 1;

        if (tier <= 5) {
            /* <= 5%: urgent repeated loud alarm */
            sound_file = "/usr/share/sounds/freedesktop/stereo/alarm-clock-elapsed.oga";
            repeat_count = 2;
        } else if (tier <= 10) {
            /* <= 10%: loud warning alarm sound */
            sound_file = "/usr/share/sounds/freedesktop/stereo/alarm-clock-elapsed.oga";
            repeat_count = 1;
        } else {
            /* <= 20%: audible warning chime */
            sound_file = "/usr/share/sounds/freedesktop/stereo/dialog-warning.oga";
            repeat_count = 1;
        }

        for (int i = 0; i < repeat_count; i++) {
            char cmd[512];
            snprintf(cmd, sizeof(cmd),
                     "pw-play --volume 1.0 '%s' 2>/dev/null || "
                     "paplay --volume 65536 '%s' 2>/dev/null || "
                     "mpv --no-video --volume=100 '%s' 2>/dev/null || "
                     "canberra-gtk-play -f '%s' 2>/dev/null",
                     sound_file, sound_file, sound_file, sound_file);
            system(cmd);
        }
        _exit(0);
    }
}

/* Debounced sound triggers with spam volume lowering and PipeWire fallback */
static void play_sound(const char *sound_id) {
    gint64 now = g_get_monotonic_time();
    gint64 delta_us = now - last_sound_time;
    /* Debounce: only play if at least 350ms has passed since last tick */
    if (delta_us < 350000) {
        return;
    }
    last_sound_time = now;

    /* Lower volume if messages are spamming in rapid succession */
    const char *vol_db = NULL;
    const char *pw_vol = "1.0";
    if (delta_us < 800000) {
        vol_db = "-18.0";
        pw_vol = "0.2";
    } else if (delta_us < 2000000) {
        vol_db = "-10.0";
        pw_vol = "0.5";
    }

    pid_t pid = fork();
    if (pid == 0) {
        setsid();
        close(STDIN_FILENO);
        close(STDOUT_FILENO);
        close(STDERR_FILENO);
        char cmd[512];
        if (vol_db) {
            snprintf(cmd, sizeof(cmd),
                     "canberra-gtk-play -i '%s' -V '%s' 2>/dev/null || "
                     "pw-play --volume %s '/usr/share/sounds/freedesktop/stereo/%s.oga' 2>/dev/null || "
                     "paplay '/usr/share/sounds/freedesktop/stereo/%s.oga' 2>/dev/null",
                     sound_id, vol_db, pw_vol, sound_id, sound_id);
        } else {
            snprintf(cmd, sizeof(cmd),
                     "canberra-gtk-play -i '%s' 2>/dev/null || "
                     "pw-play --volume 1.0 '/usr/share/sounds/freedesktop/stereo/%s.oga' 2>/dev/null || "
                     "paplay '/usr/share/sounds/freedesktop/stereo/%s.oga' 2>/dev/null",
                     sound_id, sound_id, sound_id);
        }
        execlp("sh", "sh", "-c", cmd, (char *)NULL);
        _exit(0);
    }
}

/* Convert GdkPixbuf to Cairo ARGB surface (pure Cairo/Pixbuf, zero GDK display dependencies) */
static cairo_surface_t *pixbuf_to_surface(GdkPixbuf *pb) {
    if (!pb) return NULL;
    int w = gdk_pixbuf_get_width(pb);
    int h = gdk_pixbuf_get_height(pb);
    int n_channels = gdk_pixbuf_get_n_channels(pb);
    int rowstride = gdk_pixbuf_get_rowstride(pb);
    const guchar *pixels = gdk_pixbuf_get_pixels(pb);

    cairo_surface_t *surf = cairo_image_surface_create(CAIRO_FORMAT_ARGB32, w, h);
    cairo_surface_flush(surf);
    unsigned char *surf_data = cairo_image_surface_get_data(surf);
    int surf_stride = cairo_image_surface_get_stride(surf);

    for (int y = 0; y < h; y++) {
        const guchar *p = pixels + y * rowstride;
        guint32 *out = (guint32 *)(surf_data + y * surf_stride);
        for (int x = 0; x < w; x++) {
            guchar r = p[0], g = p[1], b = p[2];
            guchar a = (n_channels >= 4) ? p[3] : 255;
            p += n_channels;
            /* Cairo ARGB32 requires pre-multiplied alpha */
            guint32 pr = (r * a) / 255;
            guint32 pg = (g * a) / 255;
            guint32 pb_val = (b * a) / 255;
            out[x] = (a << 24) | (pr << 16) | (pg << 8) | pb_val;
        }
    }
    cairo_surface_mark_dirty(surf);
    return surf;
}

/* -------------------------------------------------------------
 * App Icon Loader (Freedesktop lookup + Pixbuf)
 * ------------------------------------------------------------- */
static void add_icon_candidate(const char **candidates, int *count, int max_count, const char *cand) {
    if (!cand || cand[0] == '\0' || *count >= max_count) return;
    for (int i = 0; i < *count; i++) {
        if (strcmp(candidates[i], cand) == 0) return;
    }
    candidates[(*count)++] = cand;
}

/* -------------------------------------------------------------
 * Icon Theme + Desktop Entry Lookup
 * Builds a compact list of icon directories once, then probes
 * icon names against it. Results are cached in memory.
 * ------------------------------------------------------------- */
static GPtrArray *g_icon_dirs = NULL;
static GHashTable *g_icon_path_cache = NULL;

static gboolean dir_exists(const char *path) {
    struct stat st;
    return path && stat(path, &st) == 0 && S_ISDIR(st.st_mode);
}

static void add_icon_dir(const char *path) {
    for (guint i = 0; i < g_icon_dirs->len; i++) {
        if (strcmp(g_ptr_array_index(g_icon_dirs, i), path) == 0) return;
    }
    g_ptr_array_add(g_icon_dirs, g_strdup(path));
}

/* Collect size-first (<theme>/<size>/<cat>) and category-first (<theme>/<cat>/<size>) dirs */
static void scan_theme_dir(const char *theme_path) {
    GDir *d = g_dir_open(theme_path, 0, NULL);
    if (!d) return;
    add_icon_dir(theme_path);
    const char *entry;
    while ((entry = g_dir_read_name(d)) != NULL) {
        if (entry[0] == '.') continue;
        char lvl1[512];
        snprintf(lvl1, sizeof(lvl1), "%s/%s", theme_path, entry);
        if (!dir_exists(lvl1)) continue;
        add_icon_dir(lvl1);
        GDir *d2 = g_dir_open(lvl1, 0, NULL);
        if (!d2) continue;
        const char *sub;
        while ((sub = g_dir_read_name(d2)) != NULL) {
            if (sub[0] == '.') continue;
            char lvl2[600];
            snprintf(lvl2, sizeof(lvl2), "%s/%s", lvl1, sub);
            if (dir_exists(lvl2)) add_icon_dir(lvl2);
        }
        g_dir_close(d2);
    }
    g_dir_close(d);
}

static void init_icon_dirs(void) {
    if (g_icon_dirs) return;
    g_icon_dirs = g_ptr_array_new_with_free_func(g_free);
    g_icon_path_cache = g_hash_table_new_full(g_str_hash, g_str_equal, g_free, g_free);

    const char *home = g_getenv("HOME");
    if (!home || !*home) home = "/home/vibecoder";
    char local_icons[512], user_icons[512];
    snprintf(local_icons, sizeof(local_icons), "%s/.local/share/icons", home);
    snprintf(user_icons, sizeof(user_icons), "%s/.icons", home);
    const char *roots[4] = { local_icons, user_icons, "/usr/share/icons", "/usr/local/share/icons" };

    /* Preferred themes first so the look matches the desktop */
    static const char *pref[] = {
        "Catppuccin-Mocha", "Papirus", "Papirus-Dark", "Candy", "Dracula",
        "TokyNight-SE", "TokyoNight-SE", "hicolor", NULL
    };
    for (int r = 0; r < 4; r++) {
        if (!dir_exists(roots[r])) continue;
        for (int t = 0; pref[t]; t++) {
            char theme_path[600];
            snprintf(theme_path, sizeof(theme_path), "%s/%s", roots[r], pref[t]);
            if (dir_exists(theme_path)) scan_theme_dir(theme_path);
        }
    }
    /* Remaining installed themes, so uncommon app icons still resolve */
    for (int r = 0; r < 4; r++) {
        GDir *d = g_dir_open(roots[r], 0, NULL);
        if (!d) continue;
        const char *theme;
        while ((theme = g_dir_read_name(d)) != NULL) {
            if (theme[0] == '.') continue;
            char theme_path[600];
            snprintf(theme_path, sizeof(theme_path), "%s/%s", roots[r], theme);
            if (dir_exists(theme_path)) scan_theme_dir(theme_path);
        }
        g_dir_close(d);
    }
    if (dir_exists("/usr/share/pixmaps")) add_icon_dir("/usr/share/pixmaps");
    if (dir_exists("/usr/local/share/pixmaps")) add_icon_dir("/usr/local/share/pixmaps");
}

/* Resolve an icon name to a file path (cached). Absolute paths work too. */
static const char *find_icon_file(const char *name) {
    if (!name || !*name) return NULL;
    if (strncmp(name, "file://", 7) == 0) name += 7;
    if (name[0] == '/') return access(name, R_OK) == 0 ? name : NULL;

    init_icon_dirs();
    const char *cached = g_hash_table_lookup(g_icon_path_cache, name);
    if (cached) return cached;

    static const char *exts[] = { ".png", ".svg", ".xpm", NULL };
    char path[768];
    for (guint d = 0; d < g_icon_dirs->len; d++) {
        const char *dir = g_ptr_array_index(g_icon_dirs, d);
        for (int e = 0; exts[e]; e++) {
            snprintf(path, sizeof(path), "%s/%s%s", dir, name, exts[e]);
            if (access(path, R_OK) == 0) {
                g_hash_table_insert(g_icon_path_cache, g_strdup(name), g_strdup(path));
                return g_hash_table_lookup(g_icon_path_cache, name);
            }
        }
    }
    g_hash_table_insert(g_icon_path_cache, g_strdup(name), NULL);
    return NULL;
}

/* Map desktop-entry / app name to an icon name from installed .desktop files */
static GHashTable *g_desktop_icons = NULL;

static void add_desktop_icon_entry(GHashTable *map, const char *key, const char *icon) {
    if (!key || !*key || !icon || !*icon) return;
    char *lk = g_ascii_strdown(key, -1);
    if (!g_hash_table_contains(map, lk)) {
        g_hash_table_insert(map, lk, g_strdup(icon));
    } else {
        g_free(lk);
    }
}

static void build_desktop_icon_map(void) {
    if (g_desktop_icons) return;
    g_desktop_icons = g_hash_table_new_full(g_str_hash, g_str_equal, g_free, g_free);

    const char *home = g_getenv("HOME");
    if (!home || !*home) home = "/home/vibecoder";
    char user_apps[512];
    snprintf(user_apps, sizeof(user_apps), "%s/.local/share/applications", home);
    const char *app_dirs[4] = { user_apps, "/usr/local/share/applications", "/usr/share/applications", NULL };

    for (int d = 0; app_dirs[d]; d++) {
        GDir *dir = g_dir_open(app_dirs[d], 0, NULL);
        if (!dir) continue;
        const char *name;
        while ((name = g_dir_read_name(dir)) != NULL) {
            if (!g_str_has_suffix(name, ".desktop")) continue;
            char path[768];
            snprintf(path, sizeof(path), "%s/%s", app_dirs[d], name);
            GKeyFile *kf = g_key_file_new();
            if (g_key_file_load_from_file(kf, path, G_KEY_FILE_NONE, NULL) &&
                g_key_file_has_group(kf, "Desktop Entry")) {
                char *icon = g_key_file_get_string(kf, "Desktop Entry", "Icon", NULL);
                char *disp = g_key_file_get_string(kf, "Desktop Entry", "Name", NULL);
                char *wm = g_key_file_get_string(kf, "Desktop Entry", "StartupWMClass", NULL);
                if (icon && *icon) {
                    size_t stem_len = strlen(name) - strlen(".desktop");
                    char *stem = g_strndup(name, stem_len);
                    add_desktop_icon_entry(g_desktop_icons, stem, icon);
                    if (disp) add_desktop_icon_entry(g_desktop_icons, disp, icon);
                    if (wm) add_desktop_icon_entry(g_desktop_icons, wm, icon);
                    g_free(stem);
                }
                g_free(icon);
                g_free(disp);
                g_free(wm);
            }
            g_key_file_free(kf);
        }
        g_dir_close(dir);
    }
}

static const char *desktop_icon_name(const char *key) {
    if (!key || !*key) return NULL;
    build_desktop_icon_map();
    char *lk = g_ascii_strdown(key, -1);
    const char *found = g_hash_table_lookup(g_desktop_icons, lk);
    if (!found && g_str_has_suffix(lk, ".desktop")) {
        lk[strlen(lk) - strlen(".desktop")] = '\0';
        found = g_hash_table_lookup(g_desktop_icons, lk);
    }
    g_free(lk);
    return found;
}

static GdkPixbuf *load_app_icon(const char *name, const char *app_name, const char *desktop_entry, int target_size) {
    const char *candidates[32] = {0};
    int cand_count = 0;
    char lower_app[64] = {0};
    char slug_app[64] = {0};

    add_icon_candidate(candidates, &cand_count, 30, name);
    add_icon_candidate(candidates, &cand_count, 30, app_name);

    /* Desktop-entry hint is the most reliable source for app icons */
    if (desktop_entry && *desktop_entry) {
        const char *di = desktop_icon_name(desktop_entry);
        if (di) add_icon_candidate(candidates, &cand_count, 30, di);
    }

    if (app_name && app_name[0] != '\0') {
        int i = 0;
        for (; app_name[i] && i < 63; i++) {
            char ch = (char)g_ascii_tolower(app_name[i]);
            lower_app[i] = ch;
            slug_app[i] = (ch == ' ' || ch == '_') ? '-' : ch;
        }
        lower_app[i] = '\0';
        slug_app[i] = '\0';
        add_icon_candidate(candidates, &cand_count, 30, lower_app);
        add_icon_candidate(candidates, &cand_count, 30, slug_app);
        const char *di = desktop_icon_name(app_name);
        if (di) add_icon_candidate(candidates, &cand_count, 30, di);

        if (strstr(lower_app, "whatsapp")) {
            add_icon_candidate(candidates, &cand_count, 30, "whatsapp-desktop");
            add_icon_candidate(candidates, &cand_count, 30, "whatsapp");
            add_icon_candidate(candidates, &cand_count, 30, "whatsapp-for-linux");
            add_icon_candidate(candidates, &cand_count, 30, "com.github.eneshecan.WhatsAppForLinux");
        } else if (strstr(lower_app, "instagram")) {
            add_icon_candidate(candidates, &cand_count, 30, "instagram");
        } else if (strstr(lower_app, "discord") || strstr(lower_app, "vesktop")) {
            add_icon_candidate(candidates, &cand_count, 30, "discord");
            add_icon_candidate(candidates, &cand_count, 30, "com.discordapp.Discord");
        } else if (strstr(lower_app, "telegram")) {
            add_icon_candidate(candidates, &cand_count, 30, "telegram");
            add_icon_candidate(candidates, &cand_count, 30, "telegram-desktop");
            add_icon_candidate(candidates, &cand_count, 30, "org.telegram.desktop");
        } else if (strstr(lower_app, "spotify")) {
            add_icon_candidate(candidates, &cand_count, 30, "spotify");
            add_icon_candidate(candidates, &cand_count, 30, "spotify-client");
            add_icon_candidate(candidates, &cand_count, 30, "com.spotify.Client");
        } else if (strstr(lower_app, "youtube")) {
            add_icon_candidate(candidates, &cand_count, 30, "youtube");
            add_icon_candidate(candidates, &cand_count, 30, "youtube-music");
        } else if (strstr(lower_app, "power") || strstr(lower_app, "battery")) {
            add_icon_candidate(candidates, &cand_count, 30, "battery-charging");
            add_icon_candidate(candidates, &cand_count, 30, "battery-full-charged");
            add_icon_candidate(candidates, &cand_count, 30, "battery-good");
            add_icon_candidate(candidates, &cand_count, 30, "battery");
        } else if (strstr(lower_app, "bluetooth") || strcmp(lower_app, "sys-bt") == 0) {
            add_icon_candidate(candidates, &cand_count, 30, "bluetooth");
            add_icon_candidate(candidates, &cand_count, 30, "bluetooth-active");
            add_icon_candidate(candidates, &cand_count, 30, "blueman");
        } else if (strstr(lower_app, "network") || strstr(lower_app, "wifi") || strstr(lower_app, "wi-fi")) {
            add_icon_candidate(candidates, &cand_count, 30, "network-wireless");
            add_icon_candidate(candidates, &cand_count, 30, "networkmanager");
        } else if (strstr(lower_app, "alarm")) {
            add_icon_candidate(candidates, &cand_count, 30, "alarm-clock");
            add_icon_candidate(candidates, &cand_count, 30, "preferences-system-time");
        }
    }

    for (int c = 0; c < cand_count; c++) {
        const char *cand = candidates[c];
        if (!cand || strlen(cand) == 0) continue;
        const char *path = find_icon_file(cand);
        if (!path) continue;
        GdkPixbuf *pb = gdk_pixbuf_new_from_file_at_scale(path, target_size, target_size, TRUE, NULL);
        if (pb) return pb;
    }
    return NULL;
}

/* -------------------------------------------------------------
 * Profile Picture / Avatar Extractor (D-Bus Hints & File Paths)
 * ------------------------------------------------------------- */
static void free_pixbuf_data(guchar *pixels, gpointer data) {
    (void)data;
    g_free(pixels);
}

/* Helper to unwrap any GVariant containing nested variants */
static GVariant *unwrap_variant(GVariant *v) {
    if (!v) return NULL;
    while (g_variant_is_of_type(v, G_VARIANT_TYPE_VARIANT)) {
        GVariant *tmp = g_variant_get_variant(v);
        g_variant_unref(v);
        v = tmp;
    }
    return v;
}

static gboolean is_generic_app_summary(const char *app_name, const char *summary) {
    if (!summary || summary[0] == '\0') return TRUE;
    if (app_name && app_name[0] != '\0' && g_ascii_strcasecmp(summary, app_name) == 0) return TRUE;
    static const char *generic_names[] = {
        "Instagram", "WhatsApp", "Discord", "Telegram", "Direct", "Direct Message",
        "Notification", "Notifications", "Messages", "Message", "New Message",
        "Chat", "System", NULL
    };
    for (int i = 0; generic_names[i]; i++) {
        if (g_ascii_strcasecmp(summary, generic_names[i]) == 0) return TRUE;
    }
    return FALSE;
}

/* Apps whose notifications are person/group chats */
static gboolean is_chat_app(const char *app) {
    if (!app || !*app) return FALSE;
    return (strcasestr(app, "whatsapp") || strcasestr(app, "instagram") ||
            strcasestr(app, "discord") || strcasestr(app, "vesktop") ||
            strcasestr(app, "telegram") || strcasestr(app, "signal") ||
            strcasestr(app, "messenger") || strcasestr(app, "slack") ||
            strcasestr(app, "element") || strcasestr(app, "sms") ||
            strcasestr(app, "messages"));
}

static gboolean is_non_group_target_phrase(const char *s) {
    if (!s || s[0] == '\0') return TRUE;
    static const char *phrases[] = {
        "your group", "the group", "your message", "a message", "the message",
        "your photo", "your video", "your reel", "your story", "your post",
        "your comment", "your note", "you", NULL
    };
    for (int i = 0; phrases[i]; i++) {
        if (g_ascii_strcasecmp(s, phrases[i]) == 0) return TRUE;
    }
    return FALSE;
}

static void trim_trailing_punct(char *s) {
    if (!s) return;
    int len = (int)strlen(s);
    while (len > 0 && (s[len - 1] == '.' || s[len - 1] == ':' || s[len - 1] == ',')) {
        s[--len] = '\0';
    }
}

static gboolean is_invalid_sender_prefix(const char *s) {
    if (!s || s[0] == '\0') return TRUE;
    if (strstr(s, "://") != NULL) return TRUE;
    if (g_ascii_strcasecmp(s, "http") == 0 || g_ascii_strcasecmp(s, "https") == 0 ||
        g_ascii_strcasecmp(s, "mailto") == 0) {
        return TRUE;
    }
    gboolean all_digits = TRUE;
    for (int i = 0; s[i]; i++) {
        if (!g_ascii_isdigit((unsigned char)s[i])) {
            all_digits = FALSE;
            break;
        }
    }
    return all_digits;
}

static gboolean starts_with_action_word(const char *s) {
    if (!s) return FALSE;
    return (g_ascii_strncasecmp(s, "sent ", 5) == 0 ||
            g_ascii_strncasecmp(s, "shared ", 7) == 0 ||
            g_ascii_strncasecmp(s, "liked ", 6) == 0 ||
            g_ascii_strncasecmp(s, "reacted ", 8) == 0 ||
            g_ascii_strncasecmp(s, "mentioned ", 10) == 0);
}

/* Detect and drop generic Instagram noise: "You have N unread messages", "You have unseen notifications",
 * and anonymous generic "Instagram" + "Sent a reel" / "liked your message" / "reacted ... to your message". */
static gboolean is_instagram_unread_notice(const char *app, const char *sum, const char *bod) {
    gboolean is_insta = FALSE;
    if (app && strcasestr(app, "instagram")) is_insta = TRUE;
    if (sum && strcasestr(sum, "instagram")) is_insta = TRUE;
    if (bod && strcasestr(bod, "instagram")) is_insta = TRUE;
    if (!is_insta) return FALSE;

    #define HAS(txt, str) ((txt) && strcasestr((txt), (str)))
    if (HAS(sum, "unread message") || HAS(bod, "unread message") ||
        HAS(sum, "unread chat") || HAS(bod, "unread chat") ||
        HAS(sum, "unseen notification") || HAS(bod, "unseen notification") ||
        HAS(sum, "unseen message") || HAS(bod, "unseen message") ||
        HAS(sum, "you have unread") || HAS(bod, "you have unread") ||
        HAS(sum, "you have unseen") || HAS(bod, "you have unseen")) {
        return TRUE;
    }

    /* Catch "You have 3 unread...", "You have 2 new messages", "3 unread messages", etc. */
    const char *texts[2] = { sum, bod };
    for (int i = 0; i < 2; i++) {
        const char *t = texts[i];
        if (!t) continue;
        const char *yh = strcasestr(t, "you have ");
        if (yh && (strcasestr(yh, "unread") || strcasestr(yh, "unseen") ||
                   strcasestr(yh, "new message") || strcasestr(yh, "notification"))) {
            return TRUE;
        }
        const char *p = t;
        while (*p) {
            if (g_ascii_isdigit((unsigned char)*p)) {
                while (g_ascii_isdigit((unsigned char)*p)) p++;
                while (*p == ' ') p++;
                if (g_ascii_strncasecmp(p, "unread", 6) == 0 ||
                    g_ascii_strncasecmp(p, "unseen", 6) == 0 ||
                    g_ascii_strncasecmp(p, "new message", 11) == 0) {
                    return TRUE;
                }
            } else {
                p++;
            }
        }
    }

    /* When summary is generic ("Instagram" / "Direct" / empty), drop anonymous reel/reaction/unread noise */
    if (is_generic_app_summary(app, sum)) {
        const char *b = bod ? bod : "";
        while (*b == ' ' || *b == '\t') b++;
        if (HAS(b, "new message") ||
            HAS(b, "check your") ||
            HAS(b, "open instagram") ||
            g_ascii_strncasecmp(b, "sent a reel", 11) == 0 ||
            g_ascii_strncasecmp(b, "sent you a reel", 15) == 0 ||
            g_ascii_strncasecmp(b, "liked your", 10) == 0 ||
            g_ascii_strncasecmp(b, "liked a ", 8) == 0 ||
            g_ascii_strncasecmp(b, "reacted ", 8) == 0) {
            return TRUE;
        }
    }
    #undef HAS
    return FALSE;
}

/* Detect whether a summary or contact name indicates a group chat */
static gboolean is_group_indicator_string(const char *str) {
    if (!str || strlen(str) == 0) return FALSE;
    char *low = g_ascii_strdown(str, -1);
    gboolean is_grp = FALSE;

    if (strstr(low, "group") != NULL ||
        strstr(low, "groupchat") != NULL) {
        is_grp = TRUE;
    } else if (strstr(low, "chat") != NULL) {
        if (g_ascii_strcasecmp(low, "chat") != 0) {
            is_grp = TRUE;
        }
    }

    if (!is_grp && strstr(low, "gc") != NULL) {
        const char *p = low;
        while ((p = strstr(p, "gc")) != NULL) {
            gboolean start_bound = (p == low || !g_ascii_isalpha(*(p - 1)));
            gboolean end_bound = (!g_ascii_isalpha(*(p + 2)));
            if (start_bound && end_bound) {
                is_grp = TRUE;
                break;
            }
            p += 2;
        }
    }
    g_free(low);
    return is_grp;
}

/* Parse trailing "Group (Sender)" without misclassifying "X (Twitter)" or "Chat (3 messages)" */
static gboolean extract_group_paren_sender(const char *sum, const char *app_name,
                                           char **out_group, char **out_sender) {
    if (!sum) return FALSE;
    size_t len = strlen(sum);
    if (len < 6 || sum[len - 1] != ')') return FALSE;
    const char *open = strrchr(sum, '(');
    if (!open || open == sum || *(open - 1) != ' ') return FALSE;

    int grp_len = (int)((open - 1) - sum);
    int snd_len = (int)((sum + len - 1) - (open + 1));
    if (grp_len < 1 || snd_len < 2 || snd_len > 60) return FALSE;

    char *grp = g_strndup(sum, grp_len);
    char *snd = g_strndup(open + 1, snd_len);
    g_strstrip(grp);
    g_strstrip(snd);

    gboolean ignore = (grp[0] == '\0' || snd[0] == '\0' ||
                       is_generic_app_summary(app_name, snd) ||
                       g_ascii_strcasecmp(snd, "Twitter") == 0 ||
                       strcasestr(snd, "message") != NULL ||
                       strcasestr(snd, "unread") != NULL ||
                       strchr(snd, '%') != NULL ||
                       is_invalid_sender_prefix(snd));
    if (ignore) {
        g_free(grp);
        g_free(snd);
        return FALSE;
    }

    *out_group = grp;
    *out_sender = snd;
    return TRUE;
}

/* Helper to extract base group name and individual sender name across messaging apps */
static void parse_chat_conversation(const char *app_name, const char *summary, const char *body,
                                     char **out_group, char **out_sender) {
    const char *sum = summary ? summary : "";
    const char *bod = body ? body : "";

    /* 1. Pattern: "Group • Sender" (e.g. "10th gc • yaarouse") */
    const char *bullet = strstr(sum, " • ");
    if (bullet) {
        int grp_len = (int)(bullet - sum);
        char *grp = g_strndup(sum, grp_len);
        g_strstrip(grp);
        char *snd = strdup(bullet + strlen(" • "));
        g_strstrip(snd);
        if (is_generic_app_summary(app_name, snd)) {
            free(snd);
            snd = strdup("");
        }
        if (is_generic_app_summary(app_name, grp) && snd[0] != '\0') {
            free(grp);
            grp = strdup(snd);
        }
        *out_group = grp;
        *out_sender = snd;
        return;
    }

    /* 2. Pattern: "Group (Sender)" (e.g. "10th gc (yaarouse)") */
    {
        char *grp = NULL, *snd = NULL;
        if (extract_group_paren_sender(sum, app_name, &grp, &snd)) {
            *out_group = grp;
            *out_sender = snd;
            return;
        }
    }

    /* 3. Pattern: "Sender to Group" in summary (e.g. "yaarouse to 10th gc") */
    const char *to_kw = strcasestr(sum, " to ");
    if (to_kw && (to_kw - sum) >= 2 && !starts_with_action_word(sum)) {
        char *snd = g_strndup(sum, (int)(to_kw - sum));
        g_strstrip(snd);
        char *grp = strdup(to_kw + 4);
        g_strstrip(grp);
        trim_trailing_punct(grp);
        if (snd[0] != '\0' && grp[0] != '\0' && !is_non_group_target_phrase(grp)) {
            *out_group = grp;
            *out_sender = snd;
            return;
        }
        free(snd);
        free(grp);
    }

    /* 4. Pattern: Body contains "<Sender> to <Group>: <Message>" or "<Sender> sent/shared ... to <Group>" */
    const char *to_in_body = strcasestr(bod, " to ");
    if (to_in_body && (to_in_body - bod) >= 2 && (to_in_body - bod) <= 48) {
        const char *grp_start = to_in_body + 4;
        while (*grp_start == ' ') grp_start++;
        const char *col = strstr(grp_start, ": ");
        if (col && (col - grp_start) >= 2 && (col - grp_start) <= 48) {
            char *snd_cand = g_strndup(bod, (int)(to_in_body - bod));
            g_strstrip(snd_cand);
            char *grp = g_strndup(grp_start, (int)(col - grp_start));
            g_strstrip(grp);
            trim_trailing_punct(grp);
            if (snd_cand[0] != '\0' && grp[0] != '\0' &&
                !is_invalid_sender_prefix(snd_cand) &&
                !strstr(grp, "://") &&
                !is_non_group_target_phrase(grp)) {
                *out_group = grp;
                *out_sender = snd_cand;
                return;
            }
            free(snd_cand);
            free(grp);
        } else if ((strcasestr(bod, " sent ") && strcasestr(bod, " sent ") < to_in_body) ||
                   (strcasestr(bod, " shared ") && strcasestr(bod, " shared ") < to_in_body)) {
            const char *act = strcasestr(bod, " sent ");
            if (!act || act > to_in_body) act = strcasestr(bod, " shared ");
            char *grp = strdup(grp_start);
            g_strstrip(grp);
            trim_trailing_punct(grp);
            if (grp[0] != '\0' && strlen(grp) <= 48 &&
                !strstr(grp, "://") && !strchr(grp, ':') &&
                !is_non_group_target_phrase(grp)) {
                *out_group = grp;
                if (act && (act - bod) >= 2 && (act - bod) <= 36) {
                    char *snd_cand = g_strndup(bod, (int)(act - bod));
                    g_strstrip(snd_cand);
                    *out_sender = snd_cand;
                } else if (!is_generic_app_summary(app_name, sum) && g_ascii_strcasecmp(sum, grp) != 0) {
                    *out_sender = strdup(sum);
                } else {
                    *out_sender = strdup("");
                }
                return;
            }
            free(grp);
        }
    }

    /* 5. Pattern: Body contains "Sender: Message" */
    const char *colon = strstr(bod, ": ");
    if (colon && (colon - bod) >= 2 && (colon - bod) <= 32) {
        char *snd = g_strndup(bod, (int)(colon - bod));
        g_strstrip(snd);
        if (!is_invalid_sender_prefix(snd) && !is_generic_app_summary(app_name, snd)) {
            if (is_generic_app_summary(app_name, sum)) {
                *out_group = strdup(snd);
                *out_sender = snd;
                return;
            } else if (is_group_indicator_string(sum) && g_ascii_strcasecmp(sum, snd) != 0) {
                *out_group = strdup(sum);
                *out_sender = snd;
                return;
            }
        }
        free(snd);
    }

    /* 6. Group indicator in summary (e.g. "10th gc") */
    if (is_group_indicator_string(sum)) {
        *out_group = strdup(sum);
        *out_sender = strdup("");
        return;
    }

    /* 7. Single chat / direct message fallback */
    if (is_generic_app_summary(app_name, sum)) {
        *out_group = strdup(sum);
        *out_sender = strdup("");
    } else {
        *out_group = strdup(sum);
        *out_sender = strdup(sum);
    }
}

/* Cache avatar pixbuf to disk for individual contact profile pictures.
 * NEVER cache an individual sender avatar under a group chat name or generic app/action string! */
static char *cache_avatar_pixbuf(GdkPixbuf *pb, const char *app_name, const char *sender_name) {
    if (!pb || !sender_name || strlen(sender_name) == 0) return NULL;
    if (is_group_indicator_string(sender_name) ||
        is_generic_app_summary(app_name, sender_name) ||
        starts_with_action_word(sender_name)) {
        return NULL;
    }

    char *grp = NULL, *snd = NULL;
    parse_chat_conversation(app_name, sender_name, NULL, &grp, &snd);

    const char *target = NULL;
    if (snd && strlen(snd) > 0) {
        target = snd;
    } else if (grp && strlen(grp) > 0) {
        target = grp;
    }

    if (!target || strlen(target) == 0 ||
        is_group_indicator_string(target) ||
        is_generic_app_summary(app_name, target) ||
        starts_with_action_word(target)) {
        free(grp);
        free(snd);
        return NULL;
    }

    const char *cache_dir = "/home/vibecoder/.cache/sys-notif/avatars";
    g_mkdir_with_parents(cache_dir, 0755);

    const char *app = app_name ? app_name : "app";
    char sender_key[128] = {0};
    int pos = 0;
    for (int i = 0; app[i] && pos < 15; i++) {
        if (g_ascii_isalnum(app[i])) sender_key[pos++] = (char)g_ascii_tolower(app[i]);
    }
    sender_key[pos++] = '_';
    for (int i = 0; target[i] && pos < 60; i++) {
        if (g_ascii_isalnum(target[i])) sender_key[pos++] = (char)g_ascii_tolower(target[i]);
        else sender_key[pos++] = '_';
    }
    sender_key[pos] = '\0';

    static char avatar_path[512];
    snprintf(avatar_path, sizeof(avatar_path), "%s/%s.png", cache_dir, sender_key);
    gdk_pixbuf_save(pb, avatar_path, "png", NULL, NULL);

    free(grp);
    free(snd);
    return avatar_path;
}

/* Cache dedicated group avatar pixbuf to disk */
static char *cache_group_avatar_pixbuf(GdkPixbuf *pb, const char *app_name, const char *group_name) {
    if (!pb || !group_name || strlen(group_name) == 0) return NULL;
    const char *cache_dir = "/home/vibecoder/.cache/sys-notif/avatars";
    g_mkdir_with_parents(cache_dir, 0755);

    const char *app = app_name ? app_name : "app";
    char grp_key[128] = {0};
    int gpos = 0;
    for (int i = 0; app[i] && gpos < 15; i++) {
        if (g_ascii_isalnum(app[i])) grp_key[gpos++] = (char)g_ascii_tolower(app[i]);
    }
    grp_key[gpos++] = '_';
    for (int i = 0; group_name[i] && gpos < 60; i++) {
        if (g_ascii_isalnum(group_name[i])) grp_key[gpos++] = (char)g_ascii_tolower(group_name[i]);
        else grp_key[gpos++] = '_';
    }
    grp_key[gpos] = '\0';

    static char avatar_path[512];
    snprintf(avatar_path, sizeof(avatar_path), "%s/%s.png", cache_dir, grp_key);
    gdk_pixbuf_save(pb, avatar_path, "png", NULL, NULL);
    return avatar_path;
}

static gboolean files_are_identical(const char *path1, const char *path2) {
    struct stat st1, st2;
    if (stat(path1, &st1) != 0 || stat(path2, &st2) != 0) return FALSE;
    if (st1.st_size != st2.st_size || st1.st_size == 0) return FALSE;

    FILE *f1 = fopen(path1, "rb");
    FILE *f2 = fopen(path2, "rb");
    if (!f1 || !f2) {
        if (f1) fclose(f1);
        if (f2) fclose(f2);
        return FALSE;
    }

    char b1[4096], b2[4096];
    gboolean identical = TRUE;
    while (!feof(f1) && !feof(f2)) {
        size_t n1 = fread(b1, 1, sizeof(b1), f1);
        size_t n2 = fread(b2, 1, sizeof(b2), f2);
        if (n1 != n2 || memcmp(b1, b2, n1) != 0) {
            identical = FALSE;
            break;
        }
    }
    fclose(f1);
    fclose(f2);
    return identical;
}

static gboolean group_avatar_matches_individual_contact(const char *cache_dir, const char *app, const char *group_avatar_file) {
    GDir *dir = g_dir_open(cache_dir, 0, NULL);
    if (!dir) return FALSE;

    char prefix[32] = {0};
    int pos = 0;
    for (int i = 0; app[i] && pos < 15; i++) {
        if (g_ascii_isalnum(app[i])) prefix[pos++] = (char)g_ascii_tolower(app[i]);
    }
    prefix[pos++] = '_';
    prefix[pos] = '\0';

    char grp_path[512];
    snprintf(grp_path, sizeof(grp_path), "%s/%s", cache_dir, group_avatar_file);

    gboolean matches = FALSE;
    const gchar *entry;
    while ((entry = g_dir_read_name(dir)) != NULL) {
        if (strcmp(entry, group_avatar_file) == 0) continue;
        if (!g_str_has_prefix(entry, prefix) || !g_str_has_suffix(entry, ".png")) continue;

        char contact_path[512];
        snprintf(contact_path, sizeof(contact_path), "%s/%s", cache_dir, entry);
        if (files_are_identical(grp_path, contact_path)) {
            matches = TRUE;
            break;
        }
    }
    g_dir_close(dir);
    return matches;
}

/* Load dedicated group avatar. Strictly ensures no individual sender avatar is returned */
static GdkPixbuf *load_cached_group_avatar(const char *app_name, const char *group_name, char **out_path) {
    if (out_path) *out_path = NULL;
    if (!group_name || strlen(group_name) == 0) return NULL;

    const char *cache_dir = "/home/vibecoder/.cache/sys-notif/avatars";
    const char *app = app_name ? app_name : "app";
    static char avatar_path[512];

    char grp_key[128] = {0};
    int gpos = 0;
    for (int i = 0; app[i] && gpos < 15; i++) {
        if (g_ascii_isalnum(app[i])) grp_key[gpos++] = (char)g_ascii_tolower(app[i]);
    }
    grp_key[gpos++] = '_';
    for (int i = 0; group_name[i] && gpos < 60; i++) {
        if (g_ascii_isalnum(group_name[i])) grp_key[gpos++] = (char)g_ascii_tolower(group_name[i]);
        else grp_key[gpos++] = '_';
    }
    grp_key[gpos] = '\0';

    char filename[160];
    snprintf(filename, sizeof(filename), "%s.png", grp_key);
    snprintf(avatar_path, sizeof(avatar_path), "%s/%s", cache_dir, filename);

    if (access(avatar_path, R_OK) == 0) {
        if (group_avatar_matches_individual_contact(cache_dir, app, filename)) {
            unlink(avatar_path);
            return NULL;
        }
        if (out_path) *out_path = avatar_path;
        return gdk_pixbuf_new_from_file_at_scale(avatar_path, 42, 42, TRUE, NULL);
    }
    return NULL;
}

/* Load 1-on-1 contact avatar for Direct Messages */
static GdkPixbuf *load_cached_contact_avatar(const char *app_name, const char *sender_name, char **out_path) {
    if (out_path) *out_path = NULL;
    if (!sender_name || strlen(sender_name) == 0) return NULL;
    if (is_group_indicator_string(sender_name)) return NULL;

    const char *cache_dir = "/home/vibecoder/.cache/sys-notif/avatars";
    const char *app = app_name ? app_name : "app";
    static char avatar_path[512];

    char snd_key[128] = {0};
    int pos = 0;
    for (int i = 0; app[i] && pos < 15; i++) {
        if (g_ascii_isalnum(app[i])) snd_key[pos++] = (char)g_ascii_tolower(app[i]);
    }
    snd_key[pos++] = '_';
    for (int i = 0; sender_name[i] && pos < 60; i++) {
        if (g_ascii_isalnum(sender_name[i])) snd_key[pos++] = (char)g_ascii_tolower(sender_name[i]);
        else snd_key[pos++] = '_';
    }
    snd_key[pos] = '\0';

    snprintf(avatar_path, sizeof(avatar_path), "%s/%s.png", cache_dir, snd_key);
    if (access(avatar_path, R_OK) == 0) {
        if (out_path) *out_path = avatar_path;
        return gdk_pixbuf_new_from_file_at_scale(avatar_path, 42, 42, TRUE, NULL);
    }
    return NULL;
}

/* Load a small circular avatar surface for a sender (or scale an extracted pixbuf) */
static cairo_surface_t *sender_avatar_surface(const char *app_name, const char *sender, GdkPixbuf *override_pb, int size) {
    GdkPixbuf *src = override_pb ? g_object_ref(override_pb)
                                 : ((sender && *sender) ? load_cached_contact_avatar(app_name, sender, NULL) : NULL);
    if (!src) return NULL;
    GdkPixbuf *scaled = gdk_pixbuf_scale_simple(src, size, size, GDK_INTERP_BILINEAR);
    g_object_unref(src);
    if (!scaled) return NULL;
    cairo_surface_t *surf = pixbuf_to_surface(scaled);
    g_object_unref(scaled);
    return surf;
}

/* Extract explicit group avatar hint if provided */
static GdkPixbuf *extract_group_avatar_from_hints(GVariant *hints) {
    if (!hints) return NULL;
    static const char *grp_keys[] = {
        "group-icon", "group-avatar", "group_icon", "group_avatar", NULL
    };
    for (int k = 0; grp_keys[k]; k++) {
        GVariant *v = g_variant_lookup_value(hints, grp_keys[k], NULL);
        if (!v) continue;
        v = unwrap_variant(v);

        if (g_variant_is_of_type(v, G_VARIANT_TYPE("(iiibiiay)"))) {
            gint width = 0, height = 0, rowstride = 0, bits_per_sample = 0, n_channels = 0;
            gboolean has_alpha = FALSE;
            GVariant *data_v = NULL;

            g_variant_get(v, "(iiibii@ay)",
                          &width, &height, &rowstride,
                          &has_alpha, &bits_per_sample, &n_channels,
                          &data_v);

            if (data_v && width > 0 && height > 0) {
                gsize data_len = 0;
                const guchar *bytes = (const guchar *)g_variant_get_fixed_array(data_v, &data_len, sizeof(guchar));
                if (bytes && data_len > 0) {
                    guchar *pixels_copy = g_memdup2(bytes, data_len);
                    GdkPixbuf *raw_pb = gdk_pixbuf_new_from_data(
                        pixels_copy,
                        GDK_COLORSPACE_RGB,
                        has_alpha,
                        bits_per_sample,
                        width,
                        height,
                        rowstride,
                        free_pixbuf_data,
                        NULL
                    );
                    if (raw_pb) {
                        GdkPixbuf *scaled = gdk_pixbuf_scale_simple(raw_pb, 42, 42, GDK_INTERP_BILINEAR);
                        g_object_unref(raw_pb);
                        g_variant_unref(data_v);
                        g_variant_unref(v);
                        return scaled;
                    }
                }
                g_variant_unref(data_v);
            }
        } else if (g_variant_is_of_type(v, G_VARIANT_TYPE_STRING)) {
            const gchar *img_path = g_variant_get_string(v, NULL);
            if (img_path && strlen(img_path) > 0) {
                const char *real_path = img_path;
                if (strncmp(real_path, "file://", 7) == 0) real_path += 7;
                if (access(real_path, R_OK) == 0) {
                    GdkPixbuf *pb = gdk_pixbuf_new_from_file_at_scale(real_path, 42, 42, TRUE, NULL);
                    g_variant_unref(v);
                    if (pb) return pb;
                }
            }
        }
        g_variant_unref(v);
    }
    return NULL;
}

static GdkPixbuf *extract_pfp_from_hints(GVariant *hints, const char *app_icon, gboolean *is_avatar_out) {
    if (is_avatar_out) *is_avatar_out = FALSE;

    /* 1. Raw byte image data hints from D-Bus */
    if (hints) {
        static const char *data_keys[] = {
            "image-data", "image_data", "icon_data", "image", "icon",
            "avatar", "sender-icon", NULL
        };
        for (int k = 0; data_keys[k]; k++) {
            GVariant *v = g_variant_lookup_value(hints, data_keys[k], NULL);
            if (!v) continue;
            v = unwrap_variant(v);

            if (g_variant_is_of_type(v, G_VARIANT_TYPE("(iiibiiay)"))) {
                gint width = 0, height = 0, rowstride = 0, bits_per_sample = 0, n_channels = 0;
                gboolean has_alpha = FALSE;
                GVariant *data_v = NULL;

                g_variant_get(v, "(iiibii@ay)",
                              &width, &height, &rowstride,
                              &has_alpha, &bits_per_sample, &n_channels,
                              &data_v);

                if (data_v && width > 0 && height > 0) {
                    gsize data_len = 0;
                    const guchar *bytes = (const guchar *)g_variant_get_fixed_array(data_v, &data_len, sizeof(guchar));
                    if (bytes && data_len > 0) {
                        guchar *pixels_copy = g_memdup2(bytes, data_len);
                        GdkPixbuf *raw_pb = gdk_pixbuf_new_from_data(
                            pixels_copy,
                            GDK_COLORSPACE_RGB,
                            has_alpha,
                            bits_per_sample,
                            width,
                            height,
                            rowstride,
                            free_pixbuf_data,
                            NULL
                        );
                        if (raw_pb) {
                            GdkPixbuf *scaled = gdk_pixbuf_scale_simple(raw_pb, 42, 42, GDK_INTERP_BILINEAR);
                            g_object_unref(raw_pb);
                            g_variant_unref(data_v);
                            g_variant_unref(v);
                            if (is_avatar_out) *is_avatar_out = TRUE;
                            return scaled;
                        }
                    }
                    g_variant_unref(data_v);
                }
            }
            g_variant_unref(v);
        }

        /* 2. Image path hints */
        static const char *path_keys[] = {
            "image-path", "image_path", "image-url", "image_url",
            "avatar-path", "avatar_path", "icon-path", "icon_path", NULL
        };
        for (int k = 0; path_keys[k]; k++) {
            GVariant *v = g_variant_lookup_value(hints, path_keys[k], NULL);
            if (!v) continue;
            v = unwrap_variant(v);

            if (g_variant_is_of_type(v, G_VARIANT_TYPE_STRING)) {
                const gchar *img_path = g_variant_get_string(v, NULL);
                if (img_path && strlen(img_path) > 0) {
                    const char *real_path = img_path;
                    if (strncmp(real_path, "file://", 7) == 0) real_path += 7;
                    if (access(real_path, R_OK) == 0) {
                        GdkPixbuf *pb = gdk_pixbuf_new_from_file_at_scale(real_path, 42, 42, TRUE, NULL);
                        g_variant_unref(v);
                        if (pb) {
                            if (is_avatar_out) *is_avatar_out = TRUE;
                            return pb;
                        }
                    }
                }
            }
            g_variant_unref(v);
        }
    }

    /* 3. Check if app_icon is an image file on disk (avatar from file) */
    if (app_icon && strlen(app_icon) > 0) {
        const char *real_path = app_icon;
        if (strncmp(real_path, "file://", 7) == 0) real_path += 7;
        if (real_path[0] == '/' && access(real_path, R_OK) == 0) {
            const char *dot = strrchr(real_path, '.');
            if (dot && (strcasecmp(dot, ".png") == 0 || strcasecmp(dot, ".jpg") == 0 ||
                        strcasecmp(dot, ".jpeg") == 0 || strcasecmp(dot, ".webp") == 0)) {
                GdkPixbuf *pb = gdk_pixbuf_new_from_file_at_scale(real_path, 42, 42, TRUE, NULL);
                if (pb) {
                    if (is_avatar_out) *is_avatar_out = TRUE;
                    return pb;
                }
            }
        }
    }

    return NULL;
}

/* -------------------------------------------------------------
 * OSD HUD Functions (Sound / Brightness)
 * ------------------------------------------------------------- */
static gboolean osd_hide_callback(gpointer data) {
    (void)data;
    if (osd.visible && osd.win) {
        XUnmapWindow(dpy, osd.win);
        XFlush(dpy);
        osd.visible = FALSE;
    }
    osd.timer_id = 0;
    malloc_trim(0);
    return G_SOURCE_REMOVE;
}

static gboolean is_toggle_osd_type(const char *type) {
    if (!type) return FALSE;
    return (strcmp(type, "touchpad") == 0 ||
            strcmp(type, "gaming") == 0 ||
            strcmp(type, "fnlock") == 0 ||
            strcmp(type, "kbdlock") == 0);
}

static void render_toggle_osd(cairo_t *cr, int w, int h) {
    gboolean active = (osd.percent > 0);
    const char *icon_glyph = "󰟀";
    const char *title = "Touchpad";
    double on_r = COLOR_GREEN_R, on_g = COLOR_GREEN_G, on_b = COLOR_GREEN_B;
    double off_r = COLOR_RED_R, off_g = COLOR_RED_G, off_b = COLOR_RED_B;

    if (strcmp(osd.type, "gaming") == 0) {
        icon_glyph = "󰊴";
        title = "Game Mode";
        off_r = COLOR_BLUE_R; off_g = COLOR_BLUE_G; off_b = COLOR_BLUE_B;
    } else if (strcmp(osd.type, "fnlock") == 0) {
        icon_glyph = "󰌌";
        title = "Fn-Lock";
        off_r = COLOR_PEACH_R; off_g = COLOR_PEACH_G; off_b = COLOR_PEACH_B;
    } else if (strcmp(osd.type, "kbdlock") == 0) {
        icon_glyph = "󰌌";
        title = "Kbd-Lock";
        on_r = COLOR_RED_R; on_g = COLOR_RED_G; on_b = COLOR_RED_B;
        off_r = COLOR_GREEN_R; off_g = COLOR_GREEN_G; off_b = COLOR_GREEN_B;
    }

    double acc_r = active ? on_r : off_r;
    double acc_g = active ? on_g : off_g;
    double acc_b = active ? on_b : off_b;

    /* Sleek compact pill body */
    draw_rounded_rect(cr, 1.0, 1.0, w - 2.0, h - 2.0, h / 2.0);
    cairo_set_source_rgba(cr, COLOR_MANTLE_R, COLOR_MANTLE_G, COLOR_MANTLE_B, COLOR_MANTLE_A);
    cairo_fill_preserve(cr);
    cairo_set_source_rgba(cr, acc_r, acc_g, acc_b, 0.55);
    cairo_set_line_width(cr, 1.5);
    cairo_stroke(cr);

    /* Icon */
    PangoLayout *layout_icon = pango_cairo_create_layout(cr);
    pango_layout_set_font_description(layout_icon, f_osd_icon);
    pango_layout_set_text(layout_icon, icon_glyph, -1);
    int iw = 0, ih = 0;
    pango_layout_get_pixel_size(layout_icon, &iw, &ih);
    cairo_set_source_rgb(cr, acc_r, acc_g, acc_b);
    cairo_move_to(cr, 14.0, (h - ih) / 2.0);
    pango_cairo_show_layout(cr, layout_icon);
    g_object_unref(layout_icon);

    /* Mode label */
    PangoLayout *layout_lbl = pango_cairo_create_layout(cr);
    pango_layout_set_font_description(layout_lbl, f_osd_pct);
    pango_layout_set_text(layout_lbl, title, -1);
    int lw = 0, lh = 0;
    pango_layout_get_pixel_size(layout_lbl, &lw, &lh);
    cairo_set_source_rgb(cr, COLOR_TEXT_R, COLOR_TEXT_G, COLOR_TEXT_B);
    cairo_move_to(cr, 40.0, (h - lh) / 2.0);
    pango_cairo_show_layout(cr, layout_lbl);
    g_object_unref(layout_lbl);

    /* Compact ON / OFF highlight chip on the right */
    const char *state_str = active ? "ON" : "OFF";
    int chip_w = active ? 32 : 36;
    int chip_h = 20;
    int chip_x = w - chip_w - 10;
    int chip_y = (h - chip_h) / 2;

    draw_rounded_rect(cr, chip_x, chip_y, chip_w, chip_h, chip_h / 2.0);
    cairo_set_source_rgba(cr, acc_r, acc_g, acc_b, 0.20);
    cairo_fill_preserve(cr);
    cairo_set_source_rgba(cr, acc_r, acc_g, acc_b, 0.55);
    cairo_set_line_width(cr, 1.0);
    cairo_stroke(cr);

    PangoLayout *layout_st = pango_cairo_create_layout(cr);
    pango_layout_set_font_description(layout_st, f_group);
    pango_layout_set_text(layout_st, state_str, -1);
    int sw = 0, sh = 0;
    pango_layout_get_pixel_size(layout_st, &sw, &sh);
    cairo_set_source_rgb(cr, acc_r, acc_g, acc_b);
    cairo_move_to(cr, chip_x + (chip_w - sw) / 2.0, chip_y + (chip_h - sh) / 2.0);
    pango_cairo_show_layout(cr, layout_st);
    g_object_unref(layout_st);
}

static void render_osd() {
    if (!osd.win || !osd.cr) return;

    cairo_t *cr = osd.cr;
    int w = osd.width;
    int h = osd.height;

    /* Double-buffering: draw to offscreen group to eliminate flickering */
    cairo_push_group(cr);

    /* Clear surface (transparent background) */
    cairo_set_operator(cr, CAIRO_OPERATOR_CLEAR);
    cairo_paint(cr);
    cairo_set_operator(cr, CAIRO_OPERATOR_OVER);

    if (is_toggle_osd_type(osd.type)) {
        render_toggle_osd(cr, w, h);
        cairo_pop_group_to_source(cr);
        cairo_set_operator(cr, CAIRO_OPERATOR_SOURCE);
        cairo_paint(cr);
        cairo_set_operator(cr, CAIRO_OPERATOR_OVER);
        cairo_surface_flush(osd.surface);
        XFlush(dpy);
        return;
    }

    /* Draw pill body */
    draw_rounded_rect(cr, 1.0, 1.0, w - 2.0, h - 2.0, h / 2.0);
    cairo_set_source_rgba(cr, COLOR_MANTLE_R, COLOR_MANTLE_G, COLOR_MANTLE_B, COLOR_MANTLE_A);
    cairo_fill_preserve(cr);

    /* Border (accent or boost color) */
    if (strcmp(osd.type, "touchpad") == 0) {
        if (osd.percent > 0) {
            cairo_set_source_rgba(cr, COLOR_GREEN_R, COLOR_GREEN_G, COLOR_GREEN_B, 0.50);
        } else {
            cairo_set_source_rgba(cr, COLOR_RED_R, COLOR_RED_G, COLOR_RED_B, 0.50);
        }
    } else if (osd.percent > 100) {
        cairo_set_source_rgba(cr, COLOR_PEACH_R, COLOR_PEACH_G, COLOR_PEACH_B, 0.70);
    } else {
        cairo_set_source_rgba(cr, COLOR_BLUE_R, COLOR_BLUE_G, COLOR_BLUE_B, 0.50);
    }
    cairo_set_line_width(cr, 1.5);
    cairo_stroke(cr);

    /* Icon / Glyph: Dynamic adaptive icons for brightness, volume, and touchpad */
    const char *icon_glyph = "󰕾";
    if (strcmp(osd.type, "touchpad") == 0) {
        icon_glyph = "󰟀";
    } else if (strcmp(osd.type, "brightness") == 0) {
        if (osd.percent <= 33) {
            icon_glyph = "󰃞"; /* Low brightness */
        } else if (osd.percent <= 66) {
            icon_glyph = "󰃟"; /* Medium brightness */
        } else {
            icon_glyph = "󰃠"; /* High brightness */
        }
    } else {
        if (osd.is_muted || osd.percent == 0) {
            icon_glyph = "󰝟"; /* Muted */
        } else if (osd.percent <= 30) {
            icon_glyph = "󰕿"; /* Low volume */
        } else if (osd.percent <= 70) {
            icon_glyph = "󰖀"; /* Medium volume */
        } else {
            icon_glyph = "󰕾"; /* High volume */
        }
    }

    PangoLayout *layout_icon = pango_cairo_create_layout(cr);
    pango_layout_set_font_description(layout_icon, f_osd_icon);
    pango_layout_set_text(layout_icon, icon_glyph, -1);
    int icon_w = 0, icon_h = 0;
    pango_layout_get_pixel_size(layout_icon, &icon_w, &icon_h);

    if (strcmp(osd.type, "touchpad") == 0) {
        if (osd.percent > 0) {
            cairo_set_source_rgb(cr, COLOR_GREEN_R, COLOR_GREEN_G, COLOR_GREEN_B);
        } else {
            cairo_set_source_rgb(cr, COLOR_RED_R, COLOR_RED_G, COLOR_RED_B);
        }
    } else if (osd.is_muted) {
        cairo_set_source_rgb(cr, COLOR_RED_R, COLOR_RED_G, COLOR_RED_B);
    } else if (osd.percent > 100) {
        cairo_set_source_rgb(cr, COLOR_PEACH_R, COLOR_PEACH_G, COLOR_PEACH_B);
    } else {
        cairo_set_source_rgb(cr, COLOR_BLUE_R, COLOR_BLUE_G, COLOR_BLUE_B);
    }
    cairo_move_to(cr, 16, (h - icon_h) / 2.0);
    pango_cairo_show_layout(cr, layout_icon);
    g_object_unref(layout_icon);

    /* Format percentage text */
    char pct_str[24];
    if (strcmp(osd.type, "touchpad") == 0) {
        snprintf(pct_str, sizeof(pct_str), "%s", (osd.percent > 0) ? "ON" : "OFF");
    } else if (osd.is_muted) {
        snprintf(pct_str, sizeof(pct_str), "MUTE");
    } else {
        snprintf(pct_str, sizeof(pct_str), "%d%%", osd.percent);
    }

    PangoLayout *layout_pct = pango_cairo_create_layout(cr);
    pango_layout_set_font_description(layout_pct, f_osd_pct);
    pango_layout_set_text(layout_pct, pct_str, -1);

    int pct_w = 0, pct_h = 0;
    pango_layout_get_pixel_size(layout_pct, &pct_w, &pct_h);

    /* Right-align percentage text so 150% never clips */
    int text_x = w - pct_w - 18;
    int text_y = (h - pct_h) / 2;

    if (strcmp(osd.type, "touchpad") == 0) {
        if (osd.percent > 0) {
            cairo_set_source_rgb(cr, COLOR_GREEN_R, COLOR_GREEN_G, COLOR_GREEN_B);
        } else {
            cairo_set_source_rgb(cr, COLOR_RED_R, COLOR_RED_G, COLOR_RED_B);
        }
    } else if (osd.is_muted) {
        cairo_set_source_rgb(cr, COLOR_RED_R, COLOR_RED_G, COLOR_RED_B);
    } else if (osd.percent > 100) {
        cairo_set_source_rgb(cr, COLOR_PEACH_R, COLOR_PEACH_G, COLOR_PEACH_B);
    } else {
        cairo_set_source_rgb(cr, COLOR_TEXT_R, COLOR_TEXT_G, COLOR_TEXT_B);
    }
    cairo_move_to(cr, text_x, text_y);
    pango_cairo_show_layout(cr, layout_pct);
    g_object_unref(layout_pct);

    /* Progress bar track */
    double track_x = 44.0;
    double track_y = (h - 8.0) / 2.0;
    double track_w = text_x - 12.0 - track_x;
    double track_h = 8.0;

    if (track_w < 30.0) track_w = 30.0;

    /* Draw track background */
    draw_rounded_rect(cr, track_x, track_y, track_w, track_h, 4.0);
    cairo_set_source_rgba(cr, COLOR_SURFACE_R, COLOR_SURFACE_G, COLOR_SURFACE_B, 0.9);
    cairo_fill(cr);

    if (strcmp(osd.type, "touchpad") == 0) {
        if (osd.percent > 0) {
            /* Pill track filled with green when enabled */
            draw_rounded_rect(cr, track_x, track_y, track_w, track_h, 4.0);
            cairo_set_source_rgb(cr, COLOR_GREEN_R, COLOR_GREEN_G, COLOR_GREEN_B);
            cairo_fill(cr);
        } else {
            /* Empty / red track outline when disabled */
            draw_rounded_rect(cr, track_x, track_y, track_w, track_h, 4.0);
            cairo_set_source_rgba(cr, COLOR_RED_R, COLOR_RED_G, COLOR_RED_B, 0.50);
            cairo_set_line_width(cr, 1.2);
            cairo_stroke(cr);
        }
    } else {
        /* Handle volume max: up to 150% boost */
        double max_scale = (strcmp(osd.type, "volume") == 0) ? 150.0 : 100.0;
        double pct_100_ratio = 100.0 / max_scale; /* ~0.667 for 150% max */
        double x_100 = track_x + (track_w * pct_100_ratio);

        /* Subtle tick at 100% boundary if scale is 150% */
        if (max_scale > 100.0) {
            cairo_set_source_rgba(cr, COLOR_SUBTEXT_R, COLOR_SUBTEXT_G, COLOR_SUBTEXT_B, 0.4);
            cairo_set_line_width(cr, 1.0);
            cairo_move_to(cr, x_100, track_y - 2.0);
            cairo_line_to(cr, x_100, track_y + track_h + 2.0);
            cairo_stroke(cr);
        }

        if (!osd.is_muted && osd.percent > 0) {
            double current_val = (double)osd.percent;
            if (current_val > max_scale) current_val = max_scale;

            if (current_val <= 100.0) {
                /* Base blue fill */
                double fill_ratio = current_val / max_scale;
                double fill_w = track_w * fill_ratio;
                if (fill_w < 6.0) fill_w = 6.0;

                draw_rounded_rect(cr, track_x, track_y, fill_w, track_h, 4.0);
                cairo_set_source_rgb(cr, COLOR_BLUE_R, COLOR_BLUE_G, COLOR_BLUE_B);
                cairo_fill(cr);
            } else {
                /* 0% to 100% filled with Blue */
                double base_w = track_w * pct_100_ratio;
                draw_rounded_rect(cr, track_x, track_y, base_w, track_h, 4.0);
                cairo_set_source_rgb(cr, COLOR_BLUE_R, COLOR_BLUE_G, COLOR_BLUE_B);
                cairo_fill(cr);

                /* >100% portion filled with Peach/Boost color */
                double boost_ratio = (current_val - 100.0) / max_scale;
                double boost_w = track_w * boost_ratio;
                if (boost_w < 4.0) boost_w = 4.0;

                draw_rounded_rect(cr, x_100, track_y, boost_w, track_h, 4.0);
                cairo_set_source_rgb(cr, COLOR_PEACH_R, COLOR_PEACH_G, COLOR_PEACH_B);
                cairo_fill(cr);
            }
        }
    }

    /* Pop group and atomically paint to window */
    cairo_pop_group_to_source(cr);
    cairo_set_operator(cr, CAIRO_OPERATOR_SOURCE);
    cairo_paint(cr);
    cairo_set_operator(cr, CAIRO_OPERATOR_OVER);

    cairo_surface_flush(osd.surface);
    XFlush(dpy);
}

static void compute_osd_geometry(gboolean is_toggle, int *out_x, int *out_y, int *out_w, int *out_h) {
    int mx = 0, my = 0, mw = 0, mh = 0;
    get_active_monitor_rect(&mx, &my, &mw, &mh);

    int w = is_toggle
        ? clamp_dim((int)(mw * 0.20), 166, 186)
        : clamp_dim((int)(mw * 0.26), 210, 300);
    if (w > mw - 20) w = mw - 20;

    int h = is_toggle
        ? ((mh < 540) ? 34 : 38)
        : ((mh < 540) ? 40 : 46);

    int mb = clamp_dim((int)(mh * (is_toggle ? 0.13 : 0.14)), 34, is_toggle ? 102 : 110);
    *out_w = w;
    *out_h = h;
    *out_x = mx + (mw - w) / 2;
    *out_y = my + mh - h - mb;
}

static void show_osd(const char *type, int percent, gboolean is_muted, const char *label) {
    strncpy(osd.type, type ? type : "volume", sizeof(osd.type) - 1);
    osd.type[sizeof(osd.type) - 1] = '\0';

    gboolean is_toggle = is_toggle_osd_type(osd.type);
    compute_osd_geometry(is_toggle, &osd.x, &osd.y, &osd.width, &osd.height);
    osd.percent = percent;
    osd.is_muted = is_muted;
    if (label) {
        strncpy(osd.label, label, sizeof(osd.label) - 1);
        osd.label[sizeof(osd.label) - 1] = '\0';
    }

    if (!osd.win) {
        XSetWindowAttributes attrs;
        attrs.override_redirect = True;
        attrs.colormap = colormap;
        attrs.border_pixel = 0;
        attrs.background_pixmap = None;
        attrs.event_mask = ExposureMask;

        osd.win = XCreateWindow(
            dpy, root, osd.x, osd.y, osd.width, osd.height, 0,
            depth, InputOutput, visual,
            CWOverrideRedirect | CWColormap | CWBorderPixel | CWBackPixmap | CWEventMask,
            &attrs
        );

        Atom net_wm_type = XInternAtom(dpy, "_NET_WM_WINDOW_TYPE", False);
        Atom net_wm_type_notif = XInternAtom(dpy, "_NET_WM_WINDOW_TYPE_NOTIFICATION", False);
        XChangeProperty(dpy, osd.win, net_wm_type, XA_ATOM, 32, PropModeReplace,
                        (unsigned char *)&net_wm_type_notif, 1);

        XClassHint class_hint = { "sys-osd", "sys-osd" };
        XSetClassHint(dpy, osd.win, &class_hint);

        osd.surface = cairo_xlib_surface_create(dpy, osd.win, visual, osd.width, osd.height);
        osd.cr = cairo_create(osd.surface);
        osd.alloc_width = osd.width;
        osd.alloc_height = osd.height;
    } else {
        if (osd.alloc_width != osd.width || osd.alloc_height != osd.height) {
            XMoveResizeWindow(dpy, osd.win, osd.x, osd.y, osd.width, osd.height);
            cairo_xlib_surface_set_size(osd.surface, osd.width, osd.height);
            osd.alloc_width = osd.width;
            osd.alloc_height = osd.height;
        } else {
            XMoveWindow(dpy, osd.win, osd.x, osd.y);
        }
    }

    render_osd();
    cairo_surface_flush(osd.surface);
    XFlush(dpy);

    if (!osd.visible) {
        XMapRaised(dpy, osd.win);
        XFlush(dpy);
        osd.visible = TRUE;
    }

    /* Reset / start auto-hide timer */
    if (osd.timer_id > 0) {
        g_source_remove(osd.timer_id);
    }
    osd.timer_id = g_timeout_add(is_toggle ? 950 : 1200, osd_hide_callback, NULL);
}

static void reposition_osd_if_visible(void) {
    if (!osd.visible || !osd.win) return;
    gboolean is_toggle = is_toggle_osd_type(osd.type);
    compute_osd_geometry(is_toggle, &osd.x, &osd.y, &osd.width, &osd.height);
    if (osd.alloc_width != osd.width || osd.alloc_height != osd.height) {
        XMoveResizeWindow(dpy, osd.win, osd.x, osd.y, osd.width, osd.height);
        cairo_xlib_surface_set_size(osd.surface, osd.width, osd.height);
        osd.alloc_width = osd.width;
        osd.alloc_height = osd.height;
    } else {
        XMoveWindow(dpy, osd.win, osd.x, osd.y);
    }
    render_osd();
}

/* -------------------------------------------------------------
 * Notification Window Functions (App / System Alerts)
 * ------------------------------------------------------------- */
static void reposition_notifications() {
    int mx = 0, my = 0, mw = 0, mh = 0;
    get_active_monitor_rect(&mx, &my, &mw, &mh);
    int top_pad = (mh < 540) ? 44 : 45;
    int edge_pad = clamp_dim((int)(mw * 0.015), 10, 16);
    int normal_y = my + top_pad;
    int battery_y = my + top_pad;
    NotificationItem *cur = notif_list;

    while (cur) {
        if (cur->is_battery_alert) {
            cur->x = mx + (mw - cur->width) / 2;
            cur->y = battery_y;
            battery_y += cur->height + 8;
        } else {
            cur->x = mx + mw - cur->width - edge_pad;
            if (cur->x < mx + 8) cur->x = mx + 8;
            if (normal_y + cur->height > my + mh - 8 && normal_y > my + top_pad) {
                normal_y = my + mh - cur->height - 8;
                if (normal_y < my + top_pad) normal_y = my + top_pad;
            }
            cur->y = normal_y;
            normal_y += cur->height + 8;
        }
        XMoveWindow(dpy, cur->win, cur->x + cur->slide_offset_x, cur->y + cur->slide_offset_y);
        cur = cur->next;
    }
    XFlush(dpy);
}

static void render_notification(NotificationItem *item);
static gboolean notif_timeout_callback(gpointer data);

/* Dismiss all active notification cards */
static void dismiss_all_notifications(void) {
    while (notif_list) {
        notif_timeout_callback(notif_list);
    }
}

/* Notify Polybar notif badge instantly via IPC (0 polling) */
static void update_polybar_notif_badge(void) {
    if (fork() == 0) {
        setsid();
        execlp("polybar-msg", "polybar-msg", "action", "#notif.hook.0", NULL);
        _exit(0);
    }
}

/* Check if Do Not Disturb is enabled */
static gboolean is_dnd_active(void) {
    return (access("/home/vibecoder/.cache/sys-notif/dnd", F_OK) == 0);
}

static void toggle_dnd(void) {
    const char *dnd_file = "/home/vibecoder/.cache/sys-notif/dnd";
    if (is_dnd_active()) {
        unlink(dnd_file);
        if (fork() == 0) {
            setsid();
            execlp("notify-send", "notify-send", "-a", "Do Not Disturb", "-i", "dialog-information",
                   "Disabled", "Notifications will now pop up normally.", NULL);
            _exit(0);
        }
    } else {
        g_mkdir_with_parents("/home/vibecoder/.cache/sys-notif", 0755);
        FILE *f = fopen(dnd_file, "w");
        if (f) {
            fputs("1", f);
            fclose(f);
        }
        dismiss_all_notifications();
        if (fork() == 0) {
            setsid();
            execlp("notify-send", "notify-send", "-a", "Do Not Disturb", "-i", "dialog-information",
                   "Enabled", "Notifications are silenced and saved to history.", NULL);
            _exit(0);
        }
    }
    update_polybar_notif_badge();
}

/* Calculate dynamic card height to fit stacked messages (up to 5) and overflow badge comfortably */
static int calculate_notification_height(NotifKind kind, const char *summary, char *messages[], char *senders[],
                                         int msg_count, int total_msgs, const char *reel_text, int width) {
    init_fonts();

    int content_x = 68;
    int text_available_w = width - content_x - 16;
    if (text_available_w < 100) text_available_w = 100;

    cairo_surface_t *dummy_surf = cairo_image_surface_create(CAIRO_FORMAT_ARGB32, 1, 1);
    cairo_t *dummy_cr = cairo_create(dummy_surf);
    PangoLayout *layout = pango_cairo_create_layout(dummy_cr);

    /* Measure title */
    pango_layout_set_font_description(layout, f_sum);
    pango_layout_set_width(layout, text_available_w * PANGO_SCALE);
    pango_layout_set_wrap(layout, PANGO_WRAP_WORD_CHAR);
    pango_layout_set_text(layout, summary ? summary : "", -1);
    int sum_w = 0, sum_h = 0;
    pango_layout_get_pixel_size(layout, &sum_w, &sum_h);

    /* Measure stacked messages */
    int total_msg_h = 0;
    pango_layout_set_font_description(layout, f_body);
    pango_layout_set_wrap(layout, PANGO_WRAP_WORD_CHAR);

    if (msg_count > 0) {
        gboolean show_sender = (kind == NOTIF_KIND_GROUP);
        for (int m = 0; m < msg_count; m++) {
            const char *msg = messages[m] ? messages[m] : "";
            int line_w = show_sender ? text_available_w - 24 : text_available_w;
            if (line_w < 80) line_w = 80;
            pango_layout_set_width(layout, line_w * PANGO_SCALE);

            char *safe_msg = g_markup_escape_text(msg, -1);
            char *markup;
            if (show_sender && senders && senders[m] && *senders[m]) {
                char *safe_snd = g_markup_escape_text(senders[m], -1);
                markup = g_strdup_printf("<span foreground=\"#f7b277\" weight=\"bold\">%s</span>  <span foreground=\"#e6dcdc\">%s</span>", safe_snd, safe_msg);
                g_free(safe_snd);
            } else {
                markup = g_strdup_printf("<span foreground=\"#e6dcdc\">%s</span>", safe_msg);
            }
            g_free(safe_msg);
            pango_layout_set_markup(layout, markup, -1);
            g_free(markup);
            int mw = 0, mh = 0;
            pango_layout_get_pixel_size(layout, &mw, &mh);
            if (show_sender && mh < 18) mh = 18;
            total_msg_h += mh + 5;
        }
    } else if (reel_text && strlen(reel_text) > 0) {
        pango_layout_set_width(layout, text_available_w * PANGO_SCALE);
        pango_layout_set_text(layout, reel_text, -1);
        int mw = 0, mh = 0;
        pango_layout_get_pixel_size(layout, &mw, &mh);
        total_msg_h += mh;
    }

    int overflow_h = 0;
    if (total_msgs > msg_count && msg_count > 0) overflow_h = 16;

    g_object_unref(layout);
    cairo_destroy(dummy_cr);
    cairo_surface_destroy(dummy_surf);

    /* Header: y=13, title: y=29, body starts at 29+sum_h+5, bottom pad 14 */
    int needed_h = 29 + sum_h + 5 + total_msg_h + overflow_h + 14;
    if (needed_h < 80) needed_h = 80;
    if (needed_h > 440) needed_h = 440;

    return needed_h;
}

/* Helper: check if two notification summaries belong to the same conversation / group */
static gboolean summaries_match(const char *s1, const char *s2) {
    if (!s1 || !s2) return FALSE;
    if (g_ascii_strcasecmp(s1, s2) == 0) return TRUE;

    char *grp1 = NULL, *snd1 = NULL;
    char *grp2 = NULL, *snd2 = NULL;
    parse_chat_conversation(NULL, s1, NULL, &grp1, &snd1);
    parse_chat_conversation(NULL, s2, NULL, &grp2, &snd2);

    gboolean match = FALSE;
    if (grp1 && grp2 && strlen(grp1) > 0 && g_ascii_strcasecmp(grp1, grp2) == 0) {
        match = TRUE;
    }

    free(grp1); free(snd1);
    free(grp2); free(snd2);
    return match;
}

/* Helper: detect if a notification represents an Instagram / social media reel or video */
static gboolean is_reel_notification(const char *app_name, const char *summary, const char *body) {
    (void)app_name;
    if (!body && !summary) return FALSE;

    /* Reactions to a reel are reaction notices, not new reel shares */
    if (body && (strcasestr(body, "reacted ") || strcasestr(body, "liked your"))) {
        return FALSE;
    }

    #define CONTAINS_WORD(text, word) ((text) && strcasestr((text), (word)))
    if (CONTAINS_WORD(body, "sent a reel") ||
        CONTAINS_WORD(body, "sent you a reel") ||
        CONTAINS_WORD(body, "sent a video") ||
        CONTAINS_WORD(body, "shared a reel") ||
        CONTAINS_WORD(body, "shared a video") ||
        CONTAINS_WORD(body, "sent a reel to") ||
        CONTAINS_WORD(body, "shared a reel to") ||
        CONTAINS_WORD(summary, "sent a reel") ||
        CONTAINS_WORD(body, "instagram.com/reel") ||
        CONTAINS_WORD(body, "/reel/") ||
        CONTAINS_WORD(body, "/reels/")) {
        return TRUE;
    }
    #undef CONTAINS_WORD
    return FALSE;
}

/* Clear all entries for a specific conversation from history when user actively dismisses/actions it */
static void clear_conversation_from_history(const char *app_name, const char *summary) {
    const char *path = "/home/vibecoder/.cache/sys-notif/history.txt";
    FILE *f = fopen(path, "r");
    if (!f) return;

    char **lines = calloc(MAX_LOG_HISTORY, sizeof(char *));
    int count = 0;
    char buf[1024];
    while (lines && fgets(buf, sizeof(buf), f) && count < MAX_LOG_HISTORY) {
        lines[count++] = strdup(buf);
    }
    fclose(f);
    if (!lines) return;

    f = fopen(path, "w");
    if (!f) {
        for (int i = 0; i < count; i++) free(lines[i]);
        free(lines);
        return;
    }

    for (int i = 0; i < count; i++) {
        char copy[1024];
        snprintf(copy, sizeof(copy), "%s", lines[i]);
        char *time_p = strtok(copy, "|\n");
        char *app_p = strtok(NULL, "|\n");
        char *sum_p = strtok(NULL, "|\n");
        (void)time_p;

        if (app_p && sum_p) {
            if (g_ascii_strcasecmp(app_p, app_name ? app_name : "System") == 0 &&
                summaries_match(sum_p, summary)) {
                /* User explicitly cleared this conversation: omit from remaining unread history */
                continue;
            }
        }
        fputs(lines[i], f);
    }
    fclose(f);

    for (int i = 0; i < count; i++) free(lines[i]);
    free(lines);
    update_polybar_notif_badge();
}


/* Find active notification in same conversation / thread (stays single card, rolling last 5 messages) */
static NotificationItem *find_group_match(const char *app_name, const char *summary, const char *thread_id, guint replaces_id) {
    NotificationItem *cur = notif_list;
    while (cur) {
        if (cur->kind == NOTIF_KIND_WIFI || cur->kind == NOTIF_KIND_BLUETOOTH) {
            cur = cur->next;
            continue;
        }
        if (replaces_id > 0 && cur->id == replaces_id) {
            return cur;
        }
        if (thread_id && cur->thread_id && strcmp(thread_id, cur->thread_id) == 0) {
            return cur;
        }
        if (app_name && cur->app_name && g_ascii_strcasecmp(app_name, cur->app_name) == 0) {
            if (summaries_match(summary, cur->summary)) {
                return cur;
            }
            if ((strcasestr(app_name, "Power") || strcasestr(app_name, "Battery")) &&
                (cur->is_battery_alert || (cur->summary && strcasestr(cur->summary, "Battery"))) &&
                (summary && (strcasestr(summary, "Battery") || strcasestr(summary, "Alert") || strcasestr(summary, "EMERGENCY")))) {
                return cur;
            }
        }
        cur = cur->next;
    }
    return NULL;
}

/* Activate application or open URL when notification is clicked */
static void activate_app(const char *app_name, const char *summary, const char *body) {
    if (!app_name) return;

    /* Check for URLs in body or summary (ignore root domains like web.whatsapp.com) */
    char url[512] = {0};
    const char *p = (body && strstr(body, "http")) ? strstr(body, "http") :
                    (summary && strstr(summary, "http")) ? strstr(summary, "http") : NULL;
    if (p) {
        if (!strstr(p, "web.whatsapp.com") && !strstr(p, "instagram.com")) {
            int i = 0;
            while (p[i] && p[i] != ' ' && p[i] != '\n' && p[i] != '\t' && p[i] != '"' && p[i] != '\'' && i < 510) {
                url[i] = p[i];
                i++;
            }
            url[i] = '\0';
            if (strlen(url) > 0) {
                if (fork() == 0) {
                    setsid();
                    execlp("xdg-open", "xdg-open", url, NULL);
                    _exit(0);
                }
                return;
            }
        }
    }

    if (fork() == 0) {
        setsid();
        execlp("/home/vibecoder/.local/bin/sys-control", "sys-control", "--activate", app_name, summary ? summary : "", NULL);
        _exit(0);
    }
}

static gboolean notif_timeout_callback(gpointer data) {
    NotificationItem *target = (NotificationItem *)data;
    if (!target) return G_SOURCE_REMOVE;

    if (target->anim_timer_id > 0) {
        g_source_remove(target->anim_timer_id);
        target->anim_timer_id = 0;
    }
    if (target->timer_id > 0) {
        g_source_remove(target->timer_id);
        target->timer_id = 0;
    }

    /* Remove from list */
    NotificationItem **curr = &notif_list;
    while (*curr) {
        if (*curr == target) {
            *curr = target->next;
            break;
        }
        curr = &((*curr)->next);
    }

    /* Send NotificationClosed signal */
    if (dbus_conn) {
        g_dbus_connection_emit_signal(
            dbus_conn, NULL, "/org/freedesktop/Notifications",
            "org.freedesktop.Notifications", "NotificationClosed",
            g_variant_new("(uu)", target->id, 2), NULL
        );
    }

    if (target->pixbuf) g_object_unref(target->pixbuf);
    if (target->icon_surf) cairo_surface_destroy(target->icon_surf);
    if (target->cr) cairo_destroy(target->cr);
    if (target->surface) cairo_surface_destroy(target->surface);
    if (target->win) {
        XDestroyWindow(dpy, target->win);
        target->win = 0;
        XFlush(dpy);
    }
    for (int m = 0; m < target->msg_count; m++) {
        if (target->messages[m]) free(target->messages[m]);
        if (target->message_senders[m]) free(target->message_senders[m]);
        if (target->message_surfs[m]) cairo_surface_destroy(target->message_surfs[m]);
    }
    if (target->latest_reel_text) free(target->latest_reel_text);
    if (target->thread_id) free(target->thread_id);
    if (target->default_action_key) free(target->default_action_key);
    free(target->app_name);
    free(target->summary);
    free(target->icon_name);
    free(target);

    reposition_notifications();

    /* Release freed heap memory back to the kernel immediately */
    malloc_trim(0);

    return G_SOURCE_REMOVE;
}

static int count_visible_notifs(void) {
    int count = 0;
    NotificationItem *cur = notif_list;
    while (cur) {
        count++;
        cur = cur->next;
    }
    return count;
}

static void prune_oldest_notif_if_needed(void) {
    while (count_visible_notifs() >= MAX_VISIBLE_NOTIFS) {
        /* Find oldest non-critical card (furthest down notif_list with urgency < 2) */
        NotificationItem *oldest_non_crit = NULL;
        NotificationItem *cur = notif_list;
        while (cur) {
            if (cur->urgency < 2 && !cur->is_battery_alert) {
                oldest_non_crit = cur;
            }
            cur = cur->next;
        }
        if (oldest_non_crit) {
            notif_timeout_callback(oldest_non_crit);
        } else {
            break;
        }
    }
}

static gboolean notif_progress_tick(gpointer data) {
    NotificationItem *target = (NotificationItem *)data;
    if (!target) return G_SOURCE_REMOVE;

    gint64 now = g_get_monotonic_time();

    /* Fade-out & slide-out closing phase (120ms) */
    if (target->is_closing) {
        gint64 close_elapsed = now - target->close_start_us;
        double t = (double)close_elapsed / 120000.0;
        if (t >= 1.0) {
            target->anim_timer_id = 0;
            notif_timeout_callback(target);
            return G_SOURCE_REMOVE;
        }
        if (t < 0.0) t = 0.0;
        double ease_in = t * t;
        target->fade_alpha = 1.0 - ease_in;
        target->slide_offset_x = target->is_battery_alert ? 0 : (int)(22.0 * ease_in);
        target->slide_offset_y = target->is_battery_alert ? (int)(-10.0 * ease_in) : 0;
        if (target->win) {
            XMoveWindow(dpy, target->win, target->x + target->slide_offset_x, target->y + target->slide_offset_y);
        }
        render_notification(target);
        return G_SOURCE_CONTINUE;
    }

    if (target->is_hovered) {
        /* Finish slide-in cleanly if hovered during entry, and pause countdown */
        if (!target->enter_done) {
            target->enter_done = TRUE;
            target->fade_alpha = 1.0;
            target->slide_offset_x = 0;
            target->slide_offset_y = 0;
            if (target->win) {
                XMoveWindow(dpy, target->win, target->x, target->y);
            }
            render_notification(target);
        }
        target->start_time_us = now - (gint64)((1.0 - target->progress) * target->duration_us);
        return G_SOURCE_CONTINUE;
    }

    gint64 elapsed = now - target->start_time_us;

    /* Slide-in & fade-in entry phase (140ms, cubic ease-out) */
    if (!target->enter_done) {
        if (elapsed < 140000) {
            double t = (double)elapsed / 140000.0;
            if (t < 0.0) t = 0.0;
            double u = 1.0 - t;
            double ease = 1.0 - (u * u * u);
            target->fade_alpha = 0.35 + 0.65 * ease;
            target->slide_offset_x = target->is_battery_alert ? 0 : (int)((1.0 - ease) * 28.0);
            target->slide_offset_y = target->is_battery_alert ? (int)((1.0 - ease) * -14.0) : 0;
            if (target->win) {
                XMoveWindow(dpy, target->win, target->x + target->slide_offset_x, target->y + target->slide_offset_y);
            }
        } else {
            target->enter_done = TRUE;
            target->fade_alpha = 1.0;
            target->slide_offset_x = 0;
            target->slide_offset_y = 0;
            if (target->win) {
                XMoveWindow(dpy, target->win, target->x, target->y);
            }
            target->progress = 1.0 - ((double)elapsed / (double)target->duration_us);
            render_notification(target);
            /* Step down from 16ms entry animation to 33ms progress bar cadence */
            target->anim_timer_id = g_timeout_add(33, notif_progress_tick, target);
            return G_SOURCE_REMOVE;
        }
    }

    if (elapsed >= target->duration_us) {
        target->is_closing = TRUE;
        target->close_start_us = now;
        target->progress = 0.0;
        target->anim_timer_id = g_timeout_add(16, notif_progress_tick, target);
        return G_SOURCE_REMOVE;
    }

    /* Progress shrinks backwards from 1.0 down to 0.0 */
    target->progress = 1.0 - ((double)elapsed / (double)target->duration_us);
    if (target->kind != NOTIF_KIND_WIFI && target->kind != NOTIF_KIND_BLUETOOTH) {
        render_notification(target);
    }
    return G_SOURCE_CONTINUE;
}

/* Compact popup for Wi-Fi / Bluetooth connect events */
static void render_connect_popup(cairo_t *cr, NotificationItem *item, int w, int h) {
    gboolean wifi = (item->kind == NOTIF_KIND_WIFI);
    double cr_r = wifi ? 142.0/255.0 : 155.0/255.0;
    double cr_g = wifi ? 202.0/255.0 : 160.0/255.0;
    double cr_b = wifi ? 230.0/255.0 : 245.0/255.0;

    draw_rounded_rect(cr, 1.0, 1.0, w - 2.0, h - 2.0, 16.0);
    cairo_set_source_rgba(cr, 21.0/255.0, 23.0/255.0, 39.0/255.0, 0.97);
    cairo_fill_preserve(cr);
    cairo_set_source_rgba(cr, cr_r, cr_g, cr_b, 0.50);
    cairo_set_line_width(cr, 1.2);
    cairo_stroke(cr);

    /* Round icon badge */
    double tile = 34.0, ix = 11.0, iy = (h - tile) / 2.0;
    cairo_arc(cr, ix + tile / 2.0, iy + tile / 2.0, tile / 2.0, 0, 2 * M_PI);
    cairo_set_source_rgba(cr, cr_r, cr_g, cr_b, 0.18);
    cairo_fill(cr);

    if (item->icon_surf) {
        int sw = cairo_image_surface_get_width(item->icon_surf);
        int sh = cairo_image_surface_get_height(item->icon_surf);
        if (sw > 0 && sh > 0) {
            double scale = fmin((tile * 0.60) / (double)sw, (tile * 0.60) / (double)sh);
            cairo_save(cr);
            cairo_translate(cr, ix + (tile - sw * scale) / 2.0, iy + (tile - sh * scale) / 2.0);
            cairo_scale(cr, scale, scale);
            cairo_set_source_surface(cr, item->icon_surf, 0, 0);
            cairo_paint(cr);
            cairo_restore(cr);
        }
    } else {
        PangoLayout *li = pango_cairo_create_layout(cr);
        pango_layout_set_font_description(li, f_osd_icon);
        pango_layout_set_text(li, wifi ? "󰖩" : "󰂯", -1);
        int iw = 0, ih = 0;
        pango_layout_get_pixel_size(li, &iw, &ih);
        cairo_set_source_rgb(cr, cr_r, cr_g, cr_b);
        cairo_move_to(cr, ix + (tile - iw) / 2.0, iy + (tile - ih) / 2.0);
        pango_cairo_show_layout(cr, li);
        g_object_unref(li);
    }

    int text_x = 56;
    int text_w = w - text_x - 14;
    if (text_w < 60) text_w = 60;
    const char *detail = (item->msg_count > 0 && item->messages[0]) ? item->messages[0] : "";

    PangoLayout *l = pango_cairo_create_layout(cr);
    pango_layout_set_font_description(l, f_sum);
    pango_layout_set_width(l, text_w * PANGO_SCALE);
    pango_layout_set_ellipsize(l, PANGO_ELLIPSIZE_END);
    pango_layout_set_text(l, item->summary ? item->summary : "Connected", -1);
    int tw = 0, th = 0;
    pango_layout_get_pixel_size(l, &tw, &th);
    double title_y = (detail && *detail) ? 10.0 : (h - th) / 2.0;
    cairo_set_source_rgb(cr, COLOR_TEXT_R, COLOR_TEXT_G, COLOR_TEXT_B);
    cairo_move_to(cr, text_x, title_y);
    pango_cairo_show_layout(cr, l);

    if (detail && *detail) {
        pango_layout_set_font_description(l, f_meta);
        pango_layout_set_text(l, detail, -1);
        pango_layout_get_pixel_size(l, &tw, &th);
        cairo_set_source_rgba(cr, COLOR_SUBTEXT_R, COLOR_SUBTEXT_G, COLOR_SUBTEXT_B, 0.95);
        cairo_move_to(cr, text_x, 31.0);
        pango_cairo_show_layout(cr, l);
    }
    g_object_unref(l);
}

static void render_notification(NotificationItem *item) {
    if (!item->win || !item->cr) return;
    cairo_t *cr = item->cr;
    int w = item->width;
    int h = item->height;

    /* Double-buffering: redirect drawing to offscreen group to completely eliminate tearing & flickering */
    cairo_push_group(cr);

    /* Clear */
    cairo_set_operator(cr, CAIRO_OPERATOR_CLEAR);
    cairo_paint(cr);
    cairo_set_operator(cr, CAIRO_OPERATOR_OVER);

    if (item->kind == NOTIF_KIND_WIFI || item->kind == NOTIF_KIND_BLUETOOTH) {
        render_connect_popup(cr, item, w, h);
        goto blit_frame;
    }

    gboolean critical = item->is_battery_critical || item->urgency == 2;
    double acc_r = COLOR_BLUE_R, acc_g = COLOR_BLUE_G, acc_b = COLOR_BLUE_B;
    if (item->is_battery_critical) { acc_r = 1.0; acc_g = 0.333; acc_b = 0.333; }
    else if (item->urgency == 2) { acc_r = COLOR_RED_R; acc_g = COLOR_RED_G; acc_b = COLOR_RED_B; }
    else if (item->is_battery_alert) { acc_r = COLOR_PEACH_R; acc_g = COLOR_PEACH_G; acc_b = COLOR_PEACH_B; }

    /* Card background */
    draw_rounded_rect(cr, 1.0, 1.0, w - 2.0, h - 2.0, 16.0);
    if (item->is_battery_critical) {
        cairo_set_source_rgba(cr, 43.0 / 255.0, 20.0 / 255.0, 29.0 / 255.0, 0.98);
    } else {
        cairo_set_source_rgba(cr, 21.0 / 255.0, 23.0 / 255.0, 39.0 / 255.0, 0.97);
    }
    cairo_fill_preserve(cr);
    if (critical) {
        cairo_set_source_rgba(cr, acc_r, acc_g, acc_b, item->is_battery_critical ? 0.90 : 0.55);
        cairo_set_line_width(cr, item->is_battery_critical ? 1.6 : 1.2);
    } else {
        cairo_set_source_rgba(cr, 1.0, 1.0, 1.0, 0.08);
        cairo_set_line_width(cr, 1.0);
    }
    cairo_stroke(cr);

    /* Icon / avatar / monogram tile */
    int content_x = 68;
    int icon_size = 42;
    int icon_x = 14;
    int icon_y = 14;

    if (item->is_battery_alert) {
        draw_rounded_rect(cr, icon_x, icon_y, icon_size, icon_size, 11.0);
        cairo_set_source_rgba(cr, acc_r, acc_g, acc_b, 0.18);
        cairo_fill_preserve(cr);
        cairo_set_source_rgba(cr, acc_r, acc_g, acc_b, 0.75);
        cairo_set_line_width(cr, 1.2);
        cairo_stroke(cr);

        PangoLayout *layout_bat = pango_cairo_create_layout(cr);
        pango_layout_set_font_description(layout_bat, f_bat_icon);
        pango_layout_set_text(layout_bat, (item->is_battery_emergency || item->is_battery_critical) ? "󰁺" : "󰂃", -1);
        int bw = 0, bh = 0;
        pango_layout_get_pixel_size(layout_bat, &bw, &bh);
        cairo_set_source_rgb(cr, acc_r, acc_g, acc_b);
        cairo_move_to(cr, icon_x + (icon_size - bw) / 2.0, icon_y + (icon_size - bh) / 2.0);
        pango_cairo_show_layout(cr, layout_bat);
        g_object_unref(layout_bat);
    } else if (item->icon_surf && (item->is_avatar || item->kind == NOTIF_KIND_NORMAL)) {
        cairo_surface_t *surf = item->icon_surf;
        if (item->is_avatar) {
            double r = icon_size / 2.0;
            double cx = icon_x + r;
            double cy = icon_y + r;
            cairo_save(cr);
            cairo_arc(cr, cx, cy, r, 0, 2 * M_PI);
            cairo_clip(cr);
            cairo_set_source_surface(cr, surf, icon_x, icon_y);
            cairo_paint(cr);
            cairo_restore(cr);

            cairo_arc(cr, cx, cy, r, 0, 2 * M_PI);
            cairo_set_source_rgba(cr, 1.0, 1.0, 1.0, 0.16);
            cairo_set_line_width(cr, 1.2);
            cairo_stroke(cr);

            if (item->kind == NOTIF_KIND_DM && item->app_name) {
                double bx = cx + r * 0.62;
                double by = cy + r * 0.62;
                double br = 5.5;
                cairo_arc(cr, bx, by, br, 0, 2 * M_PI);
                cairo_set_source_rgb(cr, 21.0 / 255.0, 23.0 / 255.0, 39.0 / 255.0);
                cairo_fill(cr);
                cairo_arc(cr, bx, by, br - 1.4, 0, 2 * M_PI);
                if (strcasestr(item->app_name, "whatsapp")) cairo_set_source_rgb(cr, COLOR_GREEN_R, COLOR_GREEN_G, COLOR_GREEN_B);
                else if (strcasestr(item->app_name, "instagram")) cairo_set_source_rgb(cr, COLOR_PEACH_R, COLOR_PEACH_G, COLOR_PEACH_B);
                else if (strcasestr(item->app_name, "discord")) cairo_set_source_rgb(cr, COLOR_BLUE_R, COLOR_BLUE_G, COLOR_BLUE_B);
                else cairo_set_source_rgb(cr, COLOR_PEACH_R, COLOR_PEACH_G, COLOR_PEACH_B);
                cairo_fill(cr);
            }
        } else {
            cairo_save(cr);
            draw_rounded_rect(cr, icon_x, icon_y, icon_size, icon_size, 11.0);
            cairo_clip(cr);
            cairo_set_source_surface(cr, surf, icon_x, icon_y);
            cairo_paint(cr);
            cairo_restore(cr);
            draw_rounded_rect(cr, icon_x + 0.5, icon_y + 0.5, icon_size - 1.0, icon_size - 1.0, 10.5);
            cairo_set_source_rgba(cr, 1.0, 1.0, 1.0, 0.10);
            cairo_set_line_width(cr, 1.0);
            cairo_stroke(cr);
        }
    } else if (item->kind == NOTIF_KIND_DM || item->kind == NOTIF_KIND_GROUP) {
        draw_monogram(cr, icon_x, icon_y, icon_size, item->summary, TRUE);
    } else {
        draw_monogram(cr, icon_x, icon_y, icon_size, item->app_name, FALSE);
    }

    int text_available_w = w - content_x - 16;

    PangoLayout *layout = pango_cairo_create_layout(cr);

    /* Close hint (subtle) */
    pango_layout_set_font_description(layout, f_body);
    pango_layout_set_text(layout, "✕", -1);
    cairo_set_source_rgba(cr, COLOR_SUBTEXT_R, COLOR_SUBTEXT_G, COLOR_SUBTEXT_B, 0.55);
    cairo_move_to(cr, w - 25, 11);
    pango_cairo_show_layout(cr, layout);

    /* Header: app name */
    pango_layout_set_font_description(layout, f_app);
    pango_layout_set_text(layout, item->app_name ? item->app_name : "Notification", -1);
    cairo_set_source_rgba(cr, COLOR_SUBTEXT_R, COLOR_SUBTEXT_G, COLOR_SUBTEXT_B, 0.95);
    cairo_move_to(cr, content_x, 13);
    pango_cairo_show_layout(cr, layout);

    /* Small chips on the right: count, group/DM badge */
    double chip_right = (double)w - 38.0;
    int display_msgs = (item->total_msgs > item->msg_count) ? item->total_msgs : item->msg_count;
    if (item->reel_count > 0) {
        char reel_txt[32];
        snprintf(reel_txt, sizeof(reel_txt), "%d reel%s", item->reel_count, item->reel_count == 1 ? "" : "s");
        chip_right = draw_pill_right(cr, f_meta, reel_txt, COLOR_PEACH_R, COLOR_PEACH_G, COLOR_PEACH_B, chip_right, 11.0) - 5.0;
    } else if (display_msgs > 1) {
        char cnt_txt[32];
        snprintf(cnt_txt, sizeof(cnt_txt), "%d msgs", display_msgs);
        chip_right = draw_pill_right(cr, f_meta, cnt_txt, COLOR_PEACH_R, COLOR_PEACH_G, COLOR_PEACH_B, chip_right, 11.0) - 5.0;
    }
    if (item->kind == NOTIF_KIND_GROUP) {
        chip_right = draw_pill_right(cr, f_meta, "GROUP", COLOR_PEACH_R, COLOR_PEACH_G, COLOR_PEACH_B, chip_right, 11.0) - 5.0;
    } else if (item->kind == NOTIF_KIND_DM) {
        chip_right = draw_pill_right(cr, f_meta, "DM", COLOR_BLUE_R, COLOR_BLUE_G, COLOR_BLUE_B, chip_right, 11.0) - 5.0;
    } else if (item->is_battery_alert && item->battery_pct >= 0) {
        char bat_txt[32];
        if (item->is_battery_emergency) snprintf(bat_txt, sizeof(bat_txt), "%d%% IMMINENT", item->battery_pct);
        else if (item->is_battery_critical) snprintf(bat_txt, sizeof(bat_txt), "%d%% CRITICAL", item->battery_pct);
        else snprintf(bat_txt, sizeof(bat_txt), "%d%% LOW", item->battery_pct);
        chip_right = draw_pill_right(cr, f_meta, bat_txt, acc_r, acc_g, acc_b, chip_right, 11.0) - 5.0;
    }
    (void)chip_right;

    /* Title / summary */
    pango_layout_set_font_description(layout, (item->is_battery_critical && f_bat_title) ? f_bat_title : f_sum);
    pango_layout_set_width(layout, text_available_w * PANGO_SCALE);
    pango_layout_set_wrap(layout, PANGO_WRAP_WORD_CHAR);
    pango_layout_set_ellipsize(layout, PANGO_ELLIPSIZE_END);
    const char *display_title = item->summary ? item->summary : "";
    if (item->app_name && g_ascii_strcasecmp(display_title, item->app_name) == 0) {
        display_title = (item->kind == NOTIF_KIND_GROUP) ? "Group chat" : ((item->kind == NOTIF_KIND_DM) ? "Direct message" : "Notification");
    }
    pango_layout_set_text(layout, display_title, -1);
    int sum_w = 0, sum_h = 0;
    pango_layout_get_pixel_size(layout, &sum_w, &sum_h);

    if (item->is_battery_critical) {
        cairo_set_source_rgb(cr, 1.0, 0.333, 0.333);
    } else {
        cairo_set_source_rgb(cr, COLOR_TEXT_R, COLOR_TEXT_G, COLOR_TEXT_B);
    }
    cairo_move_to(cr, content_x, 29);
    pango_cairo_show_layout(cr, layout);

    int body_y = 29 + sum_h + 5;

    /* Message body */
    if (item->msg_count > 0) {
        pango_layout_set_font_description(layout, f_body);
        pango_layout_set_wrap(layout, PANGO_WRAP_WORD_CHAR);
        pango_layout_set_ellipsize(layout, PANGO_ELLIPSIZE_NONE);
        gboolean show_sender = (item->kind == NOTIF_KIND_GROUP);
        for (int m = 0; m < item->msg_count; m++) {
            const char *msg = item->messages[m] ? item->messages[m] : "";
            const char *sender = show_sender && item->message_senders[m] ? item->message_senders[m] : NULL;
            double x_text = content_x;
            if (show_sender) {
                cairo_surface_t *surf = item->message_surfs[m];
                double av = 18.0;
                if (surf) {
                    cairo_save(cr);
                    cairo_arc(cr, content_x + av / 2.0, (double)body_y + av / 2.0, av / 2.0, 0, 2 * M_PI);
                    cairo_clip(cr);
                    cairo_set_source_surface(cr, surf, content_x, body_y);
                    cairo_paint(cr);
                    cairo_restore(cr);
                } else {
                    draw_monogram(cr, content_x, body_y, av, sender ? sender : "?", TRUE);
                }
                x_text = content_x + av + 6.0;
            }
            int line_w = w - (int)x_text - 16;
            if (line_w < 80) line_w = 80;
            pango_layout_set_width(layout, line_w * PANGO_SCALE);

            char *safe_msg = g_markup_escape_text(msg, -1);
            char *markup;
            if (sender && *sender) {
                char *safe_snd = g_markup_escape_text(sender, -1);
                markup = g_strdup_printf("<span foreground=\"#f7b277\" weight=\"bold\">%s</span>  <span foreground=\"#e6dcdc\">%s</span>", safe_snd, safe_msg);
                g_free(safe_snd);
            } else {
                markup = g_strdup_printf("<span foreground=\"#e6dcdc\">%s</span>", safe_msg);
            }
            g_free(safe_msg);
            pango_layout_set_markup(layout, markup, -1);
            g_free(markup);

            cairo_set_source_rgb(cr, COLOR_TEXT_R, COLOR_TEXT_G, COLOR_TEXT_B);
            cairo_move_to(cr, x_text, body_y);
            pango_cairo_show_layout(cr, layout);
            int lw = 0, lh = 0;
            pango_layout_get_pixel_size(layout, &lw, &lh);
            int row_h = (show_sender && lh < 18) ? 18 : lh;
            body_y += row_h + 5;
        }

        if (item->total_msgs > item->msg_count) {
            int older_count = item->total_msgs - item->msg_count;
            char overflow_txt[64];
            snprintf(overflow_txt, sizeof(overflow_txt), "+ %d older in Notification Center", older_count);

            PangoLayout *layout_over = pango_cairo_create_layout(cr);
            pango_layout_set_font_description(layout_over, f_meta);
            pango_layout_set_text(layout_over, overflow_txt, -1);

            cairo_set_source_rgb(cr, COLOR_PEACH_R, COLOR_PEACH_G, COLOR_PEACH_B);
            cairo_move_to(cr, content_x, body_y + 1);
            pango_cairo_show_layout(cr, layout_over);
            g_object_unref(layout_over);
        }
    } else if (item->reel_count > 0) {
        pango_layout_set_font_description(layout, f_body);
        pango_layout_set_width(layout, text_available_w * PANGO_SCALE);
        char reel_body[128];
        if (item->reel_count == 1) snprintf(reel_body, sizeof(reel_body), "Sent a reel");
        else snprintf(reel_body, sizeof(reel_body), "Sent %d reels", item->reel_count);
        pango_layout_set_text(layout, reel_body, -1);
        cairo_set_source_rgb(cr, COLOR_TEXT_R, COLOR_TEXT_G, COLOR_TEXT_B);
        cairo_move_to(cr, content_x, body_y);
        pango_cairo_show_layout(cr, layout);
    }

    g_object_unref(layout);

    /* Backward-Shrinking White Progress Bar (Timeout Indicator) */
    double p = item->progress;
    if (p < 0.0) p = 0.0;
    if (p > 1.0) p = 1.0;

    double bar_margin = 14.0;
    double bar_w_total = (double)w - (2.0 * bar_margin);
    double bar_h = 2.5;
    double bar_y = (double)h - 6.0;

    /* Subtle dark track */
    draw_rounded_rect(cr, bar_margin, bar_y, bar_w_total, bar_h, 1.25);
    cairo_set_source_rgba(cr, COLOR_SURFACE_R, COLOR_SURFACE_G, COLOR_SURFACE_B, 0.45);
    cairo_fill(cr);

    /* Active progress bar shrinking backwards (Red glowing for Battery Critical, Red for Critical Urgency, White for Normal) */
    double cur_w = bar_w_total * p;
    if (cur_w > 1.0) {
        if (item->is_battery_critical) {
            /* Urgent backward-shrinking progress countdown bar (red glowing) */
            draw_rounded_rect(cr, bar_margin - 0.5, bar_y - 0.5, cur_w + 1.0, bar_h + 1.0, 1.5);
            cairo_set_source_rgba(cr, 1.0, 0.333, 0.333, 0.35); /* Outer glow */
            cairo_fill(cr);

            draw_rounded_rect(cr, bar_margin, bar_y, cur_w, bar_h, 1.25);
            cairo_set_source_rgba(cr, 1.0, 0.333, 0.333, 1.0); /* Glowing red #ff5555 */
            cairo_fill(cr);
        } else if (item->urgency == 2) {
            draw_rounded_rect(cr, bar_margin, bar_y, cur_w, bar_h, 1.25);
            cairo_set_source_rgba(cr, COLOR_RED_R, COLOR_RED_G, COLOR_RED_B, 0.95); /* Vivid Red */
            cairo_fill(cr);
        } else {
            draw_rounded_rect(cr, bar_margin, bar_y, cur_w, bar_h, 1.25);
            cairo_set_source_rgba(cr, 1.0, 1.0, 1.0, 0.85); /* Clean white */
            cairo_fill(cr);
        }
    }

blit_frame:
    /* Atomically blit the complete rendered frame to the window in a single operation */
    cairo_pop_group_to_source(cr);
    cairo_set_operator(cr, CAIRO_OPERATOR_SOURCE);
    double alpha = item->fade_alpha;
    if (alpha < 0.0) alpha = 0.0;
    if (alpha > 1.0) alpha = 1.0;
    if (alpha < 0.999) {
        cairo_paint_with_alpha(cr, alpha);
    } else {
        cairo_paint(cr);
    }
    cairo_set_operator(cr, CAIRO_OPERATOR_OVER);

    cairo_surface_flush(item->surface);
    XFlush(dpy);
}

/* Detect web service from browser notifications (e.g. Instagram, WhatsApp, YouTube on Firefox/Chrome) */
static void detect_web_service(const char **app_name, const char **app_icon,
                               const char *summary, const char *body, GVariant *hints) {
    if (!app_name) return;
    const char *orig_app = *app_name;

    /* Check if browser or generic sender */
    gboolean is_browser_or_generic = FALSE;
    if (!orig_app || strlen(orig_app) == 0) {
        is_browser_or_generic = TRUE;
    } else if (strcasestr(orig_app, "firefox") ||
               strcasestr(orig_app, "chrom") ||
               strcasestr(orig_app, "brave") ||
               strcasestr(orig_app, "browser") ||
               strcasestr(orig_app, "notify-send") ||
               strcasestr(orig_app, "web")) {
        is_browser_or_generic = TRUE;
    }

    if (!is_browser_or_generic) return;

    const char *icon_str = (app_icon && *app_icon) ? *app_icon : "";

    /* Also check hints string values (origin, desktop-entry, image-path, tag) */
    char hint_context[512] = {0};
    if (hints) {
        static const char *hint_keys[] = { "desktop-entry", "origin", "image-path", "avatar-path", "tag", NULL };
        for (int h = 0; hint_keys[h]; h++) {
            GVariant *hv = g_variant_lookup_value(hints, hint_keys[h], G_VARIANT_TYPE_STRING);
            if (hv) {
                const char *hs = g_variant_get_string(hv, NULL);
                if (hs) {
                    strncat(hint_context, " ", sizeof(hint_context) - strlen(hint_context) - 1);
                    strncat(hint_context, hs, sizeof(hint_context) - strlen(hint_context) - 1);
                }
                g_variant_unref(hv);
            }
        }
    }

    #define MATCHES(needle) \
        ((summary && strcasestr(summary, needle)) || \
         (body && strcasestr(body, needle)) || \
         strcasestr(icon_str, needle) || \
         strcasestr(hint_context, needle))

    #define SET_APP(name, icon_name) do { \
        *app_name = name; \
        if (!(*app_icon) || ((*app_icon)[0] != '/' && strncmp(*app_icon, "file://", 7) != 0)) { \
            *app_icon = icon_name; \
        } \
    } while (0)

    if (MATCHES("instagram") || MATCHES("instagr.am") || MATCHES("ig.me") || MATCHES("cdninstagram") || MATCHES("fbcdn")) {
        SET_APP("Instagram", "instagram");
    } else if (MATCHES("whatsapp") || MATCHES("web.whatsapp.com") || MATCHES("whatsapp.net")) {
        SET_APP("WhatsApp", "whatsapp");
    } else if (MATCHES("youtube") || MATCHES("youtu.be")) {
        SET_APP("YouTube", "youtube");
    } else if (MATCHES("discord") || MATCHES("discordapp")) {
        SET_APP("Discord", "discord");
    } else if (MATCHES("twitter") || MATCHES("x.com") || MATCHES("t.co")) {
        SET_APP("X (Twitter)", "twitter");
    } else if (MATCHES("reddit") || MATCHES("reddit.com")) {
        SET_APP("Reddit", "reddit");
    } else if (MATCHES("github") || MATCHES("github.com")) {
        SET_APP("GitHub", "github");
    } else if (MATCHES("gmail") || MATCHES("google mail") || MATCHES("mail.google.com")) {
        SET_APP("Gmail", "gmail");
    } else if (MATCHES("twitch") || MATCHES("twitch.tv")) {
        SET_APP("Twitch", "twitch");
    } else if (MATCHES("spotify") || MATCHES("spotify.com")) {
        SET_APP("Spotify", "spotify");
    } else if (MATCHES("telegram") || MATCHES("web.telegram.org") || MATCHES("t.me")) {
        SET_APP("Telegram", "telegram");
    } else if (MATCHES("slack") || MATCHES("slack.com")) {
        SET_APP("Slack", "slack");
    }
    #undef SET_APP
    #undef MATCHES
}

static gboolean is_single_system_alert(const char *app_name, const char *summary) {
    if (app_name && app_name[0] != '\0') {
        char lower[128];
        g_strlcpy(lower, app_name, sizeof(lower));
        for (int i = 0; lower[i]; i++) lower[i] = (char)g_ascii_tolower(lower[i]);

        if (g_str_has_prefix(lower, "sys-") ||
            strstr(lower, "power") || strstr(lower, "battery") ||
            strstr(lower, "bluetooth") || strstr(lower, "blueman") ||
            strstr(lower, "network") || strstr(lower, "nm-applet") ||
            strstr(lower, "wifi") || strstr(lower, "wi-fi") ||
            strstr(lower, "compositor") || strstr(lower, "picom") ||
            strstr(lower, "sxhkd") || strstr(lower, "bspwm") ||
            strstr(lower, "polybar") ||
            strstr(lower, "volume") || strstr(lower, "brightness") ||
            strstr(lower, "backlight") || strstr(lower, "osd") ||
            strstr(lower, "screenshot") || strstr(lower, "touchpad") ||
            strstr(lower, "terminal") || strstr(lower, "system") ||
            strcmp(lower, "notification center") == 0 ||
            strcmp(lower, "do not disturb") == 0 ||
            strcmp(lower, "notify-send") == 0 ||
            strstr(lower, "kitty") || strstr(lower, "alacritty") ||
            strstr(lower, "wezterm") || strstr(lower, "xterm") ||
            strstr(lower, "foot") || strstr(lower, "ghostty") ||
            strstr(lower, "urxvt") || strstr(lower, "bash") ||
            strstr(lower, "zsh") || strstr(lower, "fish")) {
            return TRUE;
        }
    }
    if (summary && summary[0] != '\0') {
        if (strcasestr(summary, "battery") || strcasestr(summary, "charging") ||
            strcasestr(summary, "charger") || strcasestr(summary, "ac power") ||
            strcasestr(summary, "volume") || strcasestr(summary, "brightness") ||
            strcasestr(summary, "screenshot") || strcasestr(summary, "touchpad") ||
            strcasestr(summary, "bluetooth") || strcasestr(summary, "network") ||
            strcasestr(summary, "wi-fi") || strcasestr(summary, "wifi") ||
            strcasestr(summary, "compositor") || strcasestr(summary, "picom") ||
            strcasestr(summary, "sxhkd") || strcasestr(summary, "history cleared") ||
            strcasestr(summary, "notification dismissed") ||
            strcasestr(summary, "no missed notifications") ||
            strcasestr(summary, "task complete") ||
            strcasestr(summary, "r700 optimized") ||
            strcasestr(summary, "script fixed") ||
            g_ascii_strcasecmp(summary, "Ready") == 0 ||
            strcasestr(summary, "is ready") ||
            strcasestr(summary, "daemon ready")) {
            return TRUE;
        }
    }
    return FALSE;
}

static gboolean should_skip_history(const char *app, const char *summary, const char *body) {
    if (is_instagram_unread_notice(app, summary, body)) {
        return TRUE;
    }

    /* Keep genuine sys-alarm fired alarms (Alarm Ringing / Wake), block generic sync messages */
    if (app && strcasestr(app, "sys-alarm") != NULL) {
        if (summary && (strcasestr(summary, "Alarm Ringing") || strcasestr(summary, "Wake"))) {
            return FALSE;
        }
        return TRUE;
    }

    if (is_single_system_alert(app, summary)) {
        return TRUE;
    }

    if (summary && strcasestr(summary, "Ready") != NULL) {
        const char *a = app ? app : "";
        if (!strcasestr(a, "instagram") && !strcasestr(a, "whatsapp") &&
            !strcasestr(a, "discord") && !strcasestr(a, "telegram")) {
            return TRUE;
        }
    }

    if (is_generic_app_summary(app, summary) && body) {
        const char *b = body;
        while (*b == ' ' || *b == '\t') b++;
        if (g_ascii_strncasecmp(b, "sent a reel", 11) == 0 ||
            g_ascii_strncasecmp(b, "sent you a reel", 15) == 0 ||
            g_ascii_strncasecmp(b, "liked your", 10) == 0 ||
            g_ascii_strncasecmp(b, "reacted ", 8) == 0) {
            return TRUE;
        }
    }

    return FALSE;
}

static void append_history(const char *app, const char *summary, const char *body, const char *icon_path) {
    if (!app) app = "System";

    if (should_skip_history(app, summary, body)) {
        return;
    }

    const char *cache_dir = "/home/vibecoder/.cache/sys-notif";
    g_mkdir_with_parents(cache_dir, 0755);
    char path[512];
    snprintf(path, sizeof(path), "%s/history.txt", cache_dir);

    FILE *f = fopen(path, "r");
    char *lines[MAX_LOG_HISTORY];
    int count = 0;
    if (f) {
        char buf[1024];
        while (fgets(buf, sizeof(buf), f)) {
            if (count < MAX_LOG_HISTORY) {
                lines[count++] = strdup(buf);
            } else {
                free(lines[0]);
                memmove(&lines[0], &lines[1], sizeof(char *) * (MAX_LOG_HISTORY - 1));
                lines[MAX_LOG_HISTORY - 1] = strdup(buf);
            }
        }
        fclose(f);
    }

    time_t now = time(NULL);
    struct tm *tm_info = localtime(&now);
    char time_str[32];
    strftime(time_str, sizeof(time_str), "%I:%M %p", tm_info);

    char clean_sum[128] = {0};
    char clean_bod[256] = {0};
    if (summary) {
        for (int i = 0; summary[i] && i < 127; i++) {
            clean_sum[i] = (summary[i] == '\n' || summary[i] == '\r' || summary[i] == '|') ? ' ' : summary[i];
        }
        g_strstrip(clean_sum);
    }
    if (body) {
        for (int i = 0; body[i] && i < 255; i++) {
            clean_bod[i] = (body[i] == '\n' || body[i] == '\r' || body[i] == '|') ? ' ' : body[i];
        }
        g_strstrip(clean_bod);
    }

    const char *icon_to_log = icon_path;
    if (!icon_to_log || strlen(icon_to_log) == 0) {
        if (app && strcasestr(app, "whatsapp")) icon_to_log = "whatsapp-desktop";
        else if (app && strcasestr(app, "instagram")) icon_to_log = "instagram";
        else if (app && strcasestr(app, "discord")) icon_to_log = "discord";
        else if (app && strcasestr(app, "youtube")) icon_to_log = "youtube";
        else if (app && strcasestr(app, "spotify")) icon_to_log = "spotify";
        else if (app && strcasestr(app, "telegram")) icon_to_log = "telegram";
        else if (app && strcasestr(app, "power")) icon_to_log = "battery-charging";
        else icon_to_log = "preferences-desktop-notification-bell";
    }

    f = fopen(path, "w");
    if (f) {
        int start = (count >= MAX_LOG_HISTORY) ? (count - (MAX_LOG_HISTORY - 1)) : 0;
        for (int i = start; i < count; i++) {
            fputs(lines[i], f);
        }
        fprintf(f, "%s|%s|%s|%s|%s\n", time_str, app ? app : "System", clean_sum, clean_bod, icon_to_log);
        fclose(f);
    }

    for (int i = 0; i < count; i++) free(lines[i]);
    update_polybar_notif_badge();
}

static void decode_basic_entities(char *s, size_t s_sz) {
    if (!s || s_sz == 0 || !strchr(s, '&')) return;
    char *out = malloc(s_sz);
    if (!out) return;
    size_t oi = 0;
    for (size_t i = 0; s[i] && oi < s_sz - 1; ) {
        if (strncmp(&s[i], "&amp;", 5) == 0) {
            out[oi++] = '&';
            i += 5;
        } else if (strncmp(&s[i], "&#39;", 5) == 0 || strncmp(&s[i], "&apos;", 6) == 0) {
            out[oi++] = '\'';
            i += (s[i + 1] == '#') ? 5 : 6;
        } else if (strncmp(&s[i], "&quot;", 6) == 0) {
            out[oi++] = '"';
            i += 6;
        } else if (strncmp(&s[i], "&lt;", 4) == 0) {
            out[oi++] = '<';
            i += 4;
        } else if (strncmp(&s[i], "&gt;", 4) == 0) {
            out[oi++] = '>';
            i += 4;
        } else if (strncmp(&s[i], "&nbsp;", 6) == 0) {
            out[oi++] = ' ';
            i += 6;
        } else {
            out[oi++] = s[i++];
        }
    }
    out[oi] = '\0';
    memcpy(s, out, oi + 1);
    free(out);
}

/* -------------------------------------------------------------
 * Intelligent Title & Body Normalizer (Username & Group Parser)
 * ------------------------------------------------------------- */
static void normalize_notification_content(const char *app_name,
                                           const char *raw_summary,
                                           const char *raw_body,
                                           char *out_summary, size_t sum_sz,
                                           char *out_body, size_t body_sz) {
    char sum[256] = {0};
    char bod[512] = {0};

    if (raw_summary) snprintf(sum, sizeof(sum), "%s", raw_summary);
    if (raw_body) snprintf(bod, sizeof(bod), "%s", raw_body);

    /* 1. Strip whitespace from edges and decode HTML entities in summary */
    g_strstrip(sum);
    g_strstrip(bod);
    decode_basic_entities(sum, sizeof(sum));

    /* 0. Protect single system alerts (Battery, Power, Volume, Brightness, Screenshot, Terminal, sys-*) */
    if (is_single_system_alert(app_name, sum)) {
        snprintf(out_summary, sum_sz, "%s", sum);
        snprintf(out_body, body_sz, "%s", bod);
        return;
    }

    /* 2. Strip generic domain names if summary is a URL */
    if (g_str_has_prefix(sum, "https://") || g_str_has_prefix(sum, "http://")) {
        char *slash = strchr(sum + 8, '/');
        if (slash) *slash = '\0';
        if (strcasestr(sum, "whatsapp") || strcasestr(sum, "instagram") || strcasestr(sum, "discord")) {
            sum[0] = '\0';
        }
    }
    if (strcasecmp(sum, "web.whatsapp.com") == 0 ||
        strcasecmp(sum, "www.instagram.com") == 0 ||
        strcasecmp(sum, "discord.com") == 0) {
        sum[0] = '\0';
    }

    /* 3. Strip app name prefix (e.g. "Instagram • ", "WhatsApp: ", "Discord - ") */
    if (app_name && strlen(app_name) > 0 && strlen(sum) > 0) {
        static const char *delims[] = { " • ", ": ", " - ", " | ", NULL };
        for (int d = 0; delims[d]; d++) {
            char pfx[64];
            snprintf(pfx, sizeof(pfx), "%s%s", app_name, delims[d]);
            if (g_ascii_strncasecmp(sum, pfx, strlen(pfx)) == 0) {
                memmove(sum, sum + strlen(pfx), strlen(sum) - strlen(pfx) + 1);
                g_strstrip(sum);
                break;
            }
        }

        /* 4. Strip app name suffix (e.g. " • Instagram", " - WhatsApp", " (Instagram)", " on Discord") */
        for (int d = 0; delims[d]; d++) {
            char sfx[64];
            snprintf(sfx, sizeof(sfx), "%s%s", delims[d], app_name);
            int sfx_len = (int)strlen(sfx);
            int sum_len = (int)strlen(sum);
            if (sum_len > sfx_len && g_ascii_strcasecmp(sum + sum_len - sfx_len, sfx) == 0) {
                sum[sum_len - sfx_len] = '\0';
                g_strstrip(sum);
                break;
            }
        }
        char sfx_paren[64], sfx_on[64];
        snprintf(sfx_paren, sizeof(sfx_paren), " (%s)", app_name);
        snprintf(sfx_on, sizeof(sfx_on), " on %s", app_name);
        if (g_str_has_suffix(sum, sfx_paren)) {
            sum[strlen(sum) - strlen(sfx_paren)] = '\0';
            g_strstrip(sum);
        } else if (g_str_has_suffix(sum, sfx_on)) {
            sum[strlen(sum) - strlen(sfx_on)] = '\0';
            g_strstrip(sum);
        }
    }

    /* 5. Normalize "Group (Sender)" summary to "Group • Sender" */
    if (strstr(sum, " • ") == NULL) {
        char *p_grp = NULL, *p_snd = NULL;
        if (extract_group_paren_sender(sum, app_name, &p_grp, &p_snd)) {
            snprintf(sum, sizeof(sum), "%s • %s", p_grp, p_snd);
            g_free(p_grp);
            g_free(p_snd);
        }
    }

    /* 6. Check if summary is still just the app name itself (or empty, or generic placeholder) */
    gboolean is_generic_sum = is_generic_app_summary(app_name, sum);

    /* 7. Extract sender or group from body / summary */
    if (strlen(bod) > 0) {
        /* Pattern 0: "From •User•" or "From User:" (Instagram Direct Web notifications) */
        if (is_generic_sum && (g_str_has_prefix(bod, "From ") || g_str_has_prefix(bod, "from "))) {
            const char *p = bod + 5;
            while (*p == ' ' || *p == '\t') p++;
            const char *bullet_start = strstr(p, "•");
            char sender[64] = {0};
            if (bullet_start) {
                const char *u_start = bullet_start + strlen("•");
                while (*u_start == ' ') u_start++;
                const char *bullet_end = strstr(u_start, "•");
                if (bullet_end && (bullet_end - u_start) > 0 && (bullet_end - u_start) < 60) {
                    snprintf(sender, sizeof(sender), "%.*s", (int)(bullet_end - u_start), u_start);
                    g_strstrip(sender);
                }
            }
            if (strlen(sender) == 0) {
                const char *colon = strchr(p, ':');
                if (colon && (colon - p) < 60) {
                    snprintf(sender, sizeof(sender), "%.*s", (int)(colon - p), p);
                } else {
                    g_strlcpy(sender, p, sizeof(sender));
                }
                g_strstrip(sender);
            }

            if (strlen(sender) > 0 && !is_generic_app_summary(app_name, sender)) {
                snprintf(sum, sizeof(sum), "%s", sender);
                const char *colon = strchr(bod, ':');
                if (colon) {
                    const char *msg = colon + 1;
                    while (*msg == ' ') msg++;
                    snprintf(bod, sizeof(bod), "%s", msg);
                } else {
                    snprintf(bod, sizeof(bod), "Sent a message");
                }
                is_generic_sum = FALSE;
            }
        }

        /* Pattern 1: "<Sender> to <Group>: <Message>" (e.g. "aydin_shadu to 10th gc: Speak english") */
        const char *to_kw = strcasestr(bod, " to ");
        if (to_kw && (to_kw - bod) >= 2 && (to_kw - bod) <= 32) {
            const char *grp_start = to_kw + 4;
            while (*grp_start == ' ') grp_start++;
            const char *col = strstr(grp_start, ": ");
            if (col && (col - grp_start) >= 2 && (col - grp_start) <= 48) {
                char sender[64] = {0};
                char group[128] = {0};
                int s_len = (int)(to_kw - bod);
                snprintf(sender, sizeof(sender), "%.*s", s_len, bod);
                g_strstrip(sender);

                int g_len = (int)(col - grp_start);
                snprintf(group, sizeof(group), "%.*s", g_len, grp_start);
                g_strstrip(group);
                trim_trailing_punct(group);

                const char *msg = col + 2;
                while (*msg == ' ') msg++;

                if (strlen(sender) > 0 && strlen(group) > 0 &&
                    !is_invalid_sender_prefix(sender) &&
                    !strstr(group, "://") &&
                    !is_non_group_target_phrase(group)) {
                    snprintf(sum, sizeof(sum), "%s • %s", group, sender);
                    snprintf(bod, sizeof(bod), "%s", msg);
                    is_generic_sum = FALSE;
                }
            }
        }

        /* Pattern A: "Sender: Message" (only when summary is generic, group, or matches sender) */
        if (strstr(sum, " • ") == NULL) {
            const char *colon = strstr(bod, ": ");
            if (colon && (colon - bod) >= 2 && (colon - bod) <= 32) {
                char sender[64] = {0};
                int s_len = (int)(colon - bod);
                snprintf(sender, sizeof(sender), "%.*s", s_len, bod);
                g_strstrip(sender);

                if (!is_invalid_sender_prefix(sender) && !is_generic_app_summary(app_name, sender)) {
                    const char *msg = colon + 2;
                    while (*msg == ' ') msg++;

                    if (is_generic_sum) {
                        snprintf(sum, sizeof(sum), "%s", sender);
                        snprintf(bod, sizeof(bod), "%s", msg);
                        is_generic_sum = FALSE;
                    } else if (g_ascii_strcasecmp(sender, sum) == 0) {
                        /* DM where sender repeated in body: strip duplicate prefix without creating "A • A" */
                        snprintf(bod, sizeof(bod), "%s", msg);
                    } else if (is_group_indicator_string(sum)) {
                        char group[128] = {0};
                        snprintf(group, sizeof(group), "%s", sum);
                        g_strstrip(group);
                        snprintf(sum, sizeof(sum), "%s • %s", group, sender);
                        snprintf(bod, sizeof(bod), "%s", msg);
                    }
                }
            }
        }

        /* Pattern B: Social media actions like "Alex sent a photo to Group", "Alex reacted ❤️ to your message" */
        if (is_generic_sum || strstr(sum, " • ") == NULL) {
            static const char *action_verbs[] = {
                " sent you a sticker", " sent a sticker",
                " sent you a gif", " sent a gif",
                " sent a reel to your group", " sent a reel to the group",
                " sent you a reel", " sent a reel",
                " sent you a message", " sent a message",
                " sent you a photo", " sent a photo",
                " sent you a video", " sent a video",
                " sent you a voice", " sent a voice",
                " sent an attachment", " liked your ",
                " reacted to ", " reacted ", " mentioned you",
                " started following", " requested to", NULL
            };

            for (int v = 0; action_verbs[v]; v++) {
                const char *pos = strcasestr(bod, action_verbs[v]);
                if (pos && (pos - bod) >= 2 && (pos - bod) <= 36) {
                    char sender[64] = {0};
                    int s_len = (int)(pos - bod);
                    snprintf(sender, sizeof(sender), "%.*s", s_len, bod);
                    g_strstrip(sender);
                    if (is_invalid_sender_prefix(sender) || is_generic_app_summary(app_name, sender)) {
                        continue;
                    }

                    /* Action description in body */
                    const char *action_start = pos + 1;
                    char clean_action[256];
                    snprintf(clean_action, sizeof(clean_action), "%s", action_start);
                    if (clean_action[0] >= 'a' && clean_action[0] <= 'z') {
                        clean_action[0] = (char)(clean_action[0] - 32);
                    }

                    /* Check if the action has "... to <Group>" (excluding "to your message", etc.) */
                    const char *act_to = strcasestr(clean_action, " to ");
                    if (act_to && (act_to - clean_action) >= 3) {
                        const char *grp_start = act_to + 4;
                        while (*grp_start == ' ') grp_start++;
                        char grp[128] = {0};
                        snprintf(grp, sizeof(grp), "%s", grp_start);
                        g_strstrip(grp);
                        trim_trailing_punct(grp);

                        if (strlen(grp) > 0 && strlen(grp) <= 48 &&
                            !strstr(grp, "://") && !strchr(grp, ':') &&
                            !is_non_group_target_phrase(grp)) {
                            snprintf(sum, sizeof(sum), "%s • %s", grp, sender);

                            char act_only[256] = {0};
                            snprintf(act_only, sizeof(act_only), "%.*s", (int)(act_to - clean_action), clean_action);
                            g_strstrip(act_only);
                            snprintf(bod, sizeof(bod), "%s", act_only);
                            is_generic_sum = FALSE;
                            break;
                        }
                    }

                    if (is_generic_sum) {
                        snprintf(sum, sizeof(sum), "%s", sender);
                        snprintf(bod, sizeof(bod), "%s", clean_action);
                        is_generic_sum = FALSE;
                    } else if (is_group_indicator_string(sum) && strstr(sum, " • ") == NULL &&
                               g_ascii_strcasecmp(sum, sender) != 0) {
                        char grp[128] = {0};
                        snprintf(grp, sizeof(grp), "%s", sum);
                        g_strstrip(grp);
                        snprintf(sum, sizeof(sum), "%s • %s", grp, sender);
                        snprintf(bod, sizeof(bod), "%s", clean_action);
                        is_generic_sum = FALSE;
                    }
                    break;
                }
            }
        }

        /* Pattern C: "Sender to Group" in summary (e.g. "yaarouse_capitan to 10th gc") */
        const char *to_in_sum = strcasestr(sum, " to ");
        if (strstr(sum, " • ") == NULL && to_in_sum && (to_in_sum - sum) >= 2 &&
            !starts_with_action_word(sum)) {
            char sender[64] = {0};
            char group[128] = {0};
            int s_len = (int)(to_in_sum - sum);
            if (s_len < (int)sizeof(sender)) {
                snprintf(sender, sizeof(sender), "%.*s", s_len, sum);
                g_strstrip(sender);
            }

            const char *grp_start = to_in_sum + 4;
            while (*grp_start == ' ') grp_start++;
            snprintf(group, sizeof(group), "%s", grp_start);
            g_strstrip(group);
            trim_trailing_punct(group);

            if (strlen(group) > 0 && strlen(sender) > 0 && !is_non_group_target_phrase(group)) {
                snprintf(sum, sizeof(sum), "%s • %s", group, sender);
                is_generic_sum = FALSE;
            }
        }

        /* Pattern D: "Sender in Group" or "Sender @ Group" in summary */
        if (strstr(sum, " • ") == NULL) {
            const char *sep = strcasestr(sum, " in ");
            int sep_len = 4;
            if (!sep) {
                sep = strstr(sum, " @ ");
                sep_len = 3;
            }
            if (sep && (sep - sum) >= 2) {
                char sender[64] = {0};
                char group[128] = {0};
                int s_len = (int)(sep - sum);
                if (s_len < (int)sizeof(sender)) {
                    snprintf(sender, sizeof(sender), "%.*s", s_len, sum);
                    g_strstrip(sender);
                }

                const char *grp_start = sep + sep_len;
                while (*grp_start == ' ') grp_start++;
                snprintf(group, sizeof(group), "%s", grp_start);
                g_strstrip(group);
                trim_trailing_punct(group);

                if (strlen(group) > 0 && strlen(sender) > 0 && !is_non_group_target_phrase(group)) {
                    snprintf(sum, sizeof(sum), "%s • %s", group, sender);
                    is_generic_sum = FALSE;
                }
            }
        }

        /* Pattern E: Body has "<Action> to <Group>" when summary is already a single sender name */
        if (!is_generic_sum && strstr(sum, " • ") == NULL && strlen(bod) > 0 &&
            starts_with_action_word(bod)) {
            const char *to_in_body = strcasestr(bod, " to ");
            if (to_in_body && (to_in_body - bod) >= 3) {
                const char *grp_start = to_in_body + 4;
                while (*grp_start == ' ') grp_start++;
                if (strchr(grp_start, ':') == NULL && strlen(grp_start) > 0 && strlen(grp_start) <= 48 &&
                    !strstr(grp_start, "://") && !is_non_group_target_phrase(grp_start)) {
                    char sender[64] = {0};
                    snprintf(sender, sizeof(sender), "%s", sum);
                    g_strstrip(sender);

                    char group[128] = {0};
                    snprintf(group, sizeof(group), "%s", grp_start);
                    g_strstrip(group);
                    trim_trailing_punct(group);

                    if (strlen(group) > 0 && g_ascii_strcasecmp(group, sender) != 0) {
                        snprintf(sum, sizeof(sum), "%s • %s", group, sender);

                        char clean_b[512] = {0};
                        snprintf(clean_b, sizeof(clean_b), "%.*s", (int)(to_in_body - bod), bod);
                        g_strstrip(clean_b);
                        if (strlen(clean_b) > 0) {
                            snprintf(bod, sizeof(bod), "%s", clean_b);
                        }
                    }
                }
            }
        }
    }

    /* If summary is STILL generic app name, only match an active card if body isn't generic noise */
    if (is_generic_sum && app_name && strlen(app_name) > 0 && !starts_with_action_word(bod)) {
        NotificationItem *cur = notif_list;
        while (cur) {
            if (cur->app_name && g_ascii_strcasecmp(cur->app_name, app_name) == 0 &&
                cur->summary && !is_generic_app_summary(app_name, cur->summary) &&
                strlen(cur->summary) > 0) {
                snprintf(sum, sizeof(sum), "%s", cur->summary);
                is_generic_sum = FALSE;
                break;
            }
            cur = cur->next;
        }
    }

    /* Fallback if summary was completely blank */
    if (strlen(sum) == 0) {
        snprintf(sum, sizeof(sum), "%s", app_name ? app_name : "Notification");
    }

    snprintf(out_summary, sum_sz, "%s", sum);
    snprintf(out_body, body_sz, "%s", bod);
}


/* Detect Wi-Fi / Bluetooth connect events so they get their own small popup */
static NotifKind detect_connect_kind(const char *app, const char *summary, const char *body) {
    const char *a = app ? app : "";
    const char *s = summary ? summary : "";
    const char *b = body ? body : "";
    gboolean is_wifi = (g_ascii_strcasecmp(a, "sys-wifi") == 0 || strcasestr(a, "wifi") || strcasestr(a, "wi-fi") ||
                        strcasestr(s, "wi-fi") || strcasestr(s, "wifi"));
    gboolean is_bt = (g_ascii_strcasecmp(a, "sys-bt") == 0 || strcasestr(a, "bluetooth") || strcasestr(s, "bluetooth"));
    if (!is_wifi && !is_bt) return NOTIF_KIND_NORMAL;
    if (strcasestr(s, "error") || strcasestr(s, "fail") || strcasestr(b, "error") ||
        strcasestr(b, "failed") || strcasestr(s, "disconnect") || strcasestr(b, "disconnect")) {
        return NOTIF_KIND_NORMAL;
    }
    gboolean connected = (strcasestr(s, "connected") || strcasestr(s, "paired") ||
                          strcasestr(b, "connected:") || strcasestr(b, "connected to") ||
                          strcasestr(b, "pairing complete") || strcasestr(b, "linked"));
    if (!connected) return NOTIF_KIND_NORMAL;
    return is_wifi ? NOTIF_KIND_WIFI : NOTIF_KIND_BLUETOOTH;
}

static void strip_prefix_ci(const char *src, const char *prefix, char *out, size_t out_sz) {
    const char *s = src ? src : "";
    while (*s == ' ') s++;
    size_t plen = prefix ? strlen(prefix) : 0;
    if (plen > 0 && g_ascii_strncasecmp(s, prefix, plen) == 0) s += plen;
    while (*s == ' ' || *s == ':' || *s == '-' || *s == '>') s++;
    size_t len = strlen(s);
    while (len > 0 && (s[len - 1] == ' ' || s[len - 1] == '.')) len--;
    if (len >= 2 && (s[0] == '"' || s[0] == '\'') && s[len - 1] == s[0]) { s++; len -= 2; }
    if (len >= out_sz) len = out_sz - 1;
    memcpy(out, s, len);
    out[len] = '\0';
}

static void prepare_connect_popup(NotifKind kind, const char *raw_summary, const char *raw_body,
                                  char *title, size_t title_sz, char *detail, size_t detail_sz) {
    char tmp[256] = {0};
    if (kind == NOTIF_KIND_WIFI) {
        snprintf(title, title_sz, "Wi-Fi connected");
        if (raw_body && *raw_body) {
            strip_prefix_ci(raw_body, "connected to", tmp, sizeof(tmp));
            if (!*tmp) strip_prefix_ci(raw_body, "connected", tmp, sizeof(tmp));
        }
        if (!*tmp && raw_summary && g_ascii_strcasecmp(raw_summary, "wi-fi") != 0 &&
            g_ascii_strcasecmp(raw_summary, "wifi") != 0) {
            strip_prefix_ci(raw_summary, "wi-fi", tmp, sizeof(tmp));
        }
        if (!*tmp) snprintf(tmp, sizeof(tmp), "Network is ready");
        snprintf(detail, detail_sz, "%s", tmp);
    } else {
        snprintf(title, title_sz, "%s", (raw_summary && strcasestr(raw_summary, "paired")) ? "Bluetooth paired" : "Bluetooth connected");
        if (raw_body && *raw_body) {
            strip_prefix_ci(raw_body, "connected to", tmp, sizeof(tmp));
            if (!*tmp) strip_prefix_ci(raw_body, "connected", tmp, sizeof(tmp));
        }
        if (!*tmp && raw_summary && strcasestr(raw_summary, "bluetooth") == NULL) {
            g_strlcpy(tmp, raw_summary, sizeof(tmp));
        }
        if (!*tmp) snprintf(tmp, sizeof(tmp), "Device is ready");
        snprintf(detail, detail_sz, "%s", tmp);
    }
}

static guint show_notification(const char *app_name, const char *summary, const char *body,
                              const char *icon_name, GVariant *hints, GVariant *actions, int timeout_ms, guint replaces_id) {
    /* Drop Instagram "You have unread messages" / "unseen notifications" spam immediately */
    if (is_instagram_unread_notice(app_name, summary, body)) {
        return next_id++;
    }

    /* Intelligently normalize usernames, group names, and message body */
    char clean_summary[256];
    char clean_body[512];
    normalize_notification_content(app_name, summary, body,
                                   clean_summary, sizeof(clean_summary),
                                   clean_body, sizeof(clean_body));

    /* Check again after normalization in case Instagram placed it in summary or body */
    if (is_instagram_unread_notice(app_name, clean_summary, clean_body)) {
        return next_id++;
    }

    /* Wi-Fi / Bluetooth connect events get their own compact popup */
    NotifKind connect_kind = detect_connect_kind(app_name, clean_summary, clean_body);
    char popup_title[128] = {0}, popup_detail[256] = {0};
    if (connect_kind != NOTIF_KIND_NORMAL) {
        prepare_connect_popup(connect_kind, clean_summary, clean_body,
                              popup_title, sizeof(popup_title), popup_detail, sizeof(popup_detail));
        snprintf(clean_summary, sizeof(clean_summary), "%s", popup_title);
        snprintf(clean_body, sizeof(clean_body), "%s", popup_detail);
    }

    /* Extract urgency, transient, and thread-id from hints */
    guint8 urgency = 1; /* Default: Normal (1) */
    gboolean is_transient = FALSE;
    const char *thread_id = NULL;

    if (hints) {
        GVariant *urg_v = g_variant_lookup_value(hints, "urgency", NULL);
        if (urg_v) {
            if (g_variant_is_of_type(urg_v, G_VARIANT_TYPE_BYTE)) {
                urgency = g_variant_get_byte(urg_v);
            } else if (g_variant_is_of_type(urg_v, G_VARIANT_TYPE_INT32)) {
                urgency = (guint8)g_variant_get_int32(urg_v);
            } else if (g_variant_is_of_type(urg_v, G_VARIANT_TYPE_UINT32)) {
                urgency = (guint8)g_variant_get_uint32(urg_v);
            } else if (g_variant_is_of_type(urg_v, G_VARIANT_TYPE_INT16)) {
                urgency = (guint8)g_variant_get_int16(urg_v);
            }
            g_variant_unref(urg_v);
        }
        if (urgency > 2) urgency = 2;

        GVariant *trans_v = g_variant_lookup_value(hints, "transient", G_VARIANT_TYPE_BOOLEAN);
        if (trans_v) {
            is_transient = g_variant_get_boolean(trans_v);
            g_variant_unref(trans_v);
        }

        GVariant *th_v = g_variant_lookup_value(hints, "thread-id", G_VARIANT_TYPE_STRING);
        if (!th_v) th_v = g_variant_lookup_value(hints, "x-dunst-stack-tag", G_VARIANT_TYPE_STRING);
        if (th_v) {
            thread_id = g_variant_get_string(th_v, NULL);
            g_variant_unref(th_v);
        }
    }

    /* Battery Alert Detection & Classification */
    int bat_pct = -1;
    gboolean is_bat = detect_battery_alert(app_name, clean_summary, clean_body, urgency, &bat_pct);
    if (is_bat && (bat_pct <= 10 || urgency == 2)) {
        urgency = 2; /* Force critical urgency so emergency battery alerts bypass DND */
    }

    /* Do Not Disturb mode: Critical urgency (2) bypasses DND so emergency alerts are never missed */
    if (is_dnd_active() && urgency < 2) {
        if (!is_transient && !should_skip_history(app_name, clean_summary, clean_body)) {
            append_history(app_name ? app_name : "System", clean_summary, clean_body, icon_name ? icon_name : app_name);
        }
        return next_id++;
    }

    guint id = next_id++;

    /* Extract action key if provided */
    const char *default_action_key = NULL;
    if (actions && g_variant_is_of_type(actions, G_VARIANT_TYPE_STRING_ARRAY)) {
        gsize n_actions = g_variant_n_children(actions);
        for (gsize i = 0; i < n_actions; i += 2) {
            GVariant *k = g_variant_get_child_value(actions, i);
            const char *ks = g_variant_get_string(k, NULL);
            if (strcmp(ks, "default") == 0 || !default_action_key) {
                default_action_key = ks;
            }
            g_variant_unref(k);
        }
    }

    /* Parse chat conversation attributes (group name vs individual sender) */
    char *chat_grp = NULL, *chat_snd = NULL;
    parse_chat_conversation(app_name, clean_summary, clean_body, &chat_grp, &chat_snd);

    /* desktop-entry hint gives the real app icon name */
    char desktop_entry[128] = {0};
    if (hints) {
        GVariant *de_v = g_variant_lookup_value(hints, "desktop-entry", G_VARIANT_TYPE_STRING);
        if (de_v) {
            g_strlcpy(desktop_entry, g_variant_get_string(de_v, NULL), sizeof(desktop_entry));
            g_variant_unref(de_v);
        }
    }

    gboolean is_chat = (connect_kind == NOTIF_KIND_NORMAL) && is_chat_app(app_name);
    gboolean is_group_chat = is_chat &&
        ((chat_grp && chat_snd && strlen(chat_grp) > 0 && strlen(chat_snd) > 0 &&
          g_ascii_strcasecmp(chat_grp, chat_snd) != 0) ||
         (chat_grp && is_group_indicator_string(chat_grp)) ||
         (strlen(clean_summary) > 0 && is_group_indicator_string(clean_summary)));

    NotifKind kind = NOTIF_KIND_NORMAL;
    if (connect_kind != NOTIF_KIND_NORMAL) kind = connect_kind;
    else if (is_chat) kind = is_group_chat ? NOTIF_KIND_GROUP : NOTIF_KIND_DM;

    /* Extract avatar / PFP or icon (with group & contact avatar cache support) */
    gboolean is_avatar = FALSE;
    char *cached_avatar_path = NULL;
    GdkPixbuf *pb = NULL;
    GdkPixbuf *sender_pb_for_msg = NULL;

    if (connect_kind != NOTIF_KIND_NORMAL) {
        const char *icon_key = (kind == NOTIF_KIND_WIFI) ? "network-wireless" : "bluetooth";
        const char *fake_app = (kind == NOTIF_KIND_WIFI) ? "sys-wifi" : "sys-bt";
        pb = load_app_icon(icon_key, fake_app, NULL, 28);
    } else if (is_group_chat) {
        /* In a group chat, the card avatar MUST be the group icon */
        const char *target_group = (chat_grp && strlen(chat_grp) > 0) ? chat_grp : clean_summary;
        GdkPixbuf *grp_hint_pb = extract_group_avatar_from_hints(hints);
        if (grp_hint_pb) {
            cached_avatar_path = cache_group_avatar_pixbuf(grp_hint_pb, app_name, target_group);
            pb = grp_hint_pb;
            is_avatar = TRUE;
        } else {
            pb = load_cached_group_avatar(app_name, target_group, &cached_avatar_path);
            if (pb) is_avatar = TRUE;
            /* No group avatar: draw a group monogram, never a sender's face */
        }

        /* If hints contained the individual sender's profile picture, cache it under sender's name */
        gboolean snd_is_avatar = FALSE;
        GdkPixbuf *snd_pb = extract_pfp_from_hints(hints, icon_name, &snd_is_avatar);
        if (snd_pb) {
            if (snd_is_avatar && chat_snd && strlen(chat_snd) > 0 && !is_group_indicator_string(chat_snd)) {
                cache_avatar_pixbuf(snd_pb, app_name, chat_snd);
                sender_pb_for_msg = snd_pb;
            } else {
                g_object_unref(snd_pb);
            }
        }
    } else if (kind == NOTIF_KIND_DM) {
        /* Direct message: the person's photo is the card avatar */
        pb = extract_pfp_from_hints(hints, icon_name, &is_avatar);
        if (pb && is_avatar) {
            if (!is_group_indicator_string(clean_summary) &&
                !is_generic_app_summary(app_name, clean_summary)) {
                cached_avatar_path = cache_avatar_pixbuf(pb, app_name, clean_summary);
            }
        } else {
            if (pb) { g_object_unref(pb); pb = NULL; }
            pb = load_cached_contact_avatar(app_name, clean_summary, &cached_avatar_path);
            if (pb) is_avatar = TRUE;
            /* No cached photo: render a monogram circle with the person's initial */
        }
    } else {
        /* App or system notification: real app icon */
        pb = load_app_icon(icon_name, app_name, desktop_entry, 42);
        if (!pb) {
            gboolean unused_av = FALSE;
            pb = extract_pfp_from_hints(hints, icon_name, &unused_av);
        }
        is_avatar = FALSE;
        cached_avatar_path = NULL;
    }

    gboolean is_reel = is_reel_notification(app_name, clean_summary, clean_body);

    /* Check for existing notification in the same group/conversation (holds up to 5, rolls FIFO).
     * Wi-Fi / Bluetooth connect popups are always separate cards. */
    gboolean is_connect = (kind == NOTIF_KIND_WIFI || kind == NOTIF_KIND_BLUETOOTH);
    NotificationItem *existing = is_connect ? NULL : find_group_match(app_name, clean_summary, thread_id, replaces_id);
    if (existing) {
        if (is_reel) {
            existing->reel_count++;
            if (existing->latest_reel_text) free(existing->latest_reel_text);
            existing->latest_reel_text = strdup(clean_body);
        } else {
            if (!is_single_system_alert(app_name, clean_summary)) {
                existing->total_msgs++;

                char *sender_name = (existing->kind == NOTIF_KIND_GROUP && chat_snd && *chat_snd) ? strdup(chat_snd) : NULL;
                cairo_surface_t *sender_surf = NULL;
                if (existing->kind == NOTIF_KIND_GROUP) {
                    sender_surf = sender_avatar_surface(app_name, chat_snd, sender_pb_for_msg, 18);
                }

                if (existing->msg_count < MAX_GROUP_MSGS) {
                    int slot = existing->msg_count++;
                    existing->messages[slot] = strdup(clean_body);
                    existing->message_senders[slot] = sender_name;
                    existing->message_surfs[slot] = sender_surf;
                } else {
                    /* Rolling window of 5: discard oldest, shift down, add newest */
                    free(existing->messages[0]);
                    if (existing->message_senders[0]) free(existing->message_senders[0]);
                    if (existing->message_surfs[0]) cairo_surface_destroy(existing->message_surfs[0]);
                    for (int m = 1; m < MAX_GROUP_MSGS; m++) {
                        existing->messages[m - 1] = existing->messages[m];
                        existing->message_senders[m - 1] = existing->message_senders[m];
                        existing->message_surfs[m - 1] = existing->message_surfs[m];
                    }
                    existing->messages[MAX_GROUP_MSGS - 1] = strdup(clean_body);
                    existing->message_senders[MAX_GROUP_MSGS - 1] = sender_name;
                    existing->message_surfs[MAX_GROUP_MSGS - 1] = sender_surf;
                }
            } else {
                /* Non-chat apps update in place */
                existing->total_msgs = 1;
                for (int m = 0; m < existing->msg_count; m++) {
                    if (existing->messages[m]) free(existing->messages[m]);
                    if (existing->message_senders[m]) free(existing->message_senders[m]);
                    if (existing->message_surfs[m]) cairo_surface_destroy(existing->message_surfs[m]);
                    existing->messages[m] = NULL;
                    existing->message_senders[m] = NULL;
                    existing->message_surfs[m] = NULL;
                }
                existing->messages[0] = strdup(clean_body);
                existing->msg_count = 1;
            }
        }

        /* Update summary to base group or latest summary (never downgrade to generic app name) */
        if (chat_grp && strlen(chat_grp) > 0 && g_ascii_strcasecmp(chat_grp, app_name) != 0) {
            free(existing->summary);
            existing->summary = strdup(chat_grp);
        } else if (strlen(clean_summary) > 0 && g_ascii_strcasecmp(clean_summary, app_name) != 0) {
            free(existing->summary);
            existing->summary = strdup(clean_summary);
        }
        if (default_action_key) {
            free(existing->default_action_key);
            existing->default_action_key = strdup(default_action_key);
        }

        if (is_group_chat) {
            /* Group cards keep their group icon; do not replace with sender's photo */
            if (pb) {
                g_object_unref(pb);
                pb = NULL;
            }
        } else if (pb && is_avatar) {
            if (existing->pixbuf) g_object_unref(existing->pixbuf);
            existing->pixbuf = pb;
            existing->is_avatar = TRUE;
            if (existing->icon_surf) {
                cairo_surface_destroy(existing->icon_surf);
                existing->icon_surf = NULL;
            }
            existing->icon_surf = pixbuf_to_surface(existing->pixbuf);
            pb = NULL;
        } else if (pb) {
            g_object_unref(pb);
            pb = NULL;
        }

        if (is_bat) {
            existing->is_battery_alert = TRUE;
            existing->battery_pct = bat_pct;
            existing->is_battery_critical = (bat_pct <= 10 || urgency == 2);
            existing->is_battery_emergency = (bat_pct <= 5);
            if (existing->is_battery_critical) {
                existing->urgency = 2;
            }
        }

        /* Dynamic card height to fit stacked messages */
        int needed_h = calculate_notification_height(existing->kind, existing->summary, existing->messages, existing->message_senders, existing->msg_count, existing->total_msgs, existing->latest_reel_text, existing->width);
        if (existing->height != needed_h) {
            existing->height = needed_h;
            XResizeWindow(dpy, existing->win, existing->width, existing->height);
            if (existing->cr) cairo_destroy(existing->cr);
            if (existing->surface) cairo_surface_destroy(existing->surface);
            existing->surface = cairo_xlib_surface_create(dpy, existing->win, visual, existing->width, existing->height);
            existing->cr = cairo_create(existing->surface);
            reposition_notifications();
        } else if (is_bat) {
            reposition_notifications();
        }

        if (urgency > existing->urgency) {
            existing->urgency = urgency;
        }

        int to = timeout_ms > 0 ? timeout_ms : 5000;
        if (existing->is_battery_emergency && to < 20000) {
            to = 20000;
        } else if (existing->is_battery_critical && to < 15000) {
            to = 15000;
        } else if (existing->is_battery_alert && to < 8000) {
            to = 8000;
        } else if (existing->urgency == 2 && to < 20000) {
            to = 20000;
        }
        existing->start_time_us = g_get_monotonic_time();
        existing->duration_us = (gint64)to * 1000;
        existing->progress = 1.0;
        existing->is_closing = FALSE;
        existing->enter_done = TRUE;
        existing->fade_alpha = 1.0;
        existing->slide_offset_x = 0;
        existing->slide_offset_y = 0;
        if (existing->anim_timer_id > 0) {
            g_source_remove(existing->anim_timer_id);
        }
        existing->anim_timer_id = g_timeout_add(33, notif_progress_tick, existing);

        render_notification(existing);
        cairo_surface_flush(existing->surface);
        XFlush(dpy);

        if (is_bat) {
            play_battery_alert_audio(bat_pct);
        } else if (existing->kind == NOTIF_KIND_WIFI || existing->kind == NOTIF_KIND_BLUETOOTH) {
            /* Connect popups are quiet */
        } else if (existing->urgency == 2) {
            play_sound("dialog-warning");
        } else {
            play_sound("message");
        }

        if (!is_transient && existing->kind != NOTIF_KIND_WIFI && existing->kind != NOTIF_KIND_BLUETOOTH &&
            !should_skip_history(existing->app_name, existing->summary, clean_body)) {
            const char *log_icon = cached_avatar_path ? cached_avatar_path : (existing->icon_name ? existing->icon_name : existing->app_name);
            char log_sum[512];
            if (chat_snd && strlen(chat_snd) > 0 && chat_grp && g_ascii_strcasecmp(chat_snd, chat_grp) != 0) {
                snprintf(log_sum, sizeof(log_sum), "%s • %s", chat_grp, chat_snd);
            } else {
                snprintf(log_sum, sizeof(log_sum), "%s", existing->summary);
            }
            append_history(existing->app_name, log_sum, clean_body, log_icon);
        }

        if (sender_pb_for_msg) g_object_unref(sender_pb_for_msg);
        free(chat_grp); free(chat_snd);
        return existing->id;
    }

    /* New notification: initialize first message */
    int init_msgs = 0;
    int init_total = 1;
    char *init_messages[MAX_GROUP_MSGS] = {0};
    char *init_senders[MAX_GROUP_MSGS] = {0};
    cairo_surface_t *init_surfs[MAX_GROUP_MSGS] = {0};
    char *init_reel_text = NULL;
    int init_reels = 0;

    if (is_reel) {
        init_reels = 1;
        init_reel_text = strdup(clean_body);
    } else {
        init_msgs = 1;
        init_messages[0] = strdup(clean_body);
        if (kind == NOTIF_KIND_GROUP && chat_snd && *chat_snd) init_senders[0] = strdup(chat_snd);
        if (kind == NOTIF_KIND_GROUP) init_surfs[0] = sender_avatar_surface(app_name, chat_snd, sender_pb_for_msg, 18);
    }

    const char *display_title = is_connect ? popup_title :
                                ((chat_grp && strlen(chat_grp) > 0) ? chat_grp : clean_summary);
    int mx = 0, my = 0, mw = 0, mh = 0;
    get_active_monitor_rect(&mx, &my, &mw, &mh);
    int edge_pad = clamp_dim((int)(mw * 0.015), 10, 16);
    int w, h, x, y;
    if (is_connect) {
        w = clamp_dim((int)(mw * 0.23), 230, 310);
        if (w > mw - 20) w = mw - 20;
        h = 56;
        x = mx + mw - w - edge_pad;
        y = my + ((mh < 540) ? 44 : 45);
    } else {
        w = clamp_dim((int)(mw * 0.29), 260, 380);
        if (w > mw - 20) w = mw - 20;
        h = calculate_notification_height(kind, display_title, init_messages, init_senders, init_msgs, init_total, init_reel_text, w);
        if (h > mh - 64) h = mh - 64;
        if (h < 80) h = 80;
        x = is_bat ? (mx + (mw - w) / 2) : (mx + mw - w - edge_pad);
        y = my + ((mh < 540) ? 44 : 45);
    }

    /* Burst queue throttling: ensure at most MAX_VISIBLE_NOTIFS cards exist simultaneously */
    prune_oldest_notif_if_needed();

    XSetWindowAttributes attrs;
    attrs.override_redirect = True;
    attrs.colormap = colormap;
    attrs.border_pixel = 0;
    attrs.background_pixmap = None;
    attrs.event_mask = ButtonPressMask | ExposureMask | EnterWindowMask | LeaveWindowMask;

    Window win = XCreateWindow(
        dpy, root, x, y, w, h, 0,
        depth, InputOutput, visual,
        CWOverrideRedirect | CWColormap | CWBorderPixel | CWBackPixmap | CWEventMask,
        &attrs
    );

    Atom net_wm_type = XInternAtom(dpy, "_NET_WM_WINDOW_TYPE", False);
    Atom net_wm_type_notif = XInternAtom(dpy, "_NET_WM_WINDOW_TYPE_NOTIFICATION", False);
    XChangeProperty(dpy, win, net_wm_type, XA_ATOM, 32, PropModeReplace,
                    (unsigned char *)&net_wm_type_notif, 1);

    XClassHint class_hint = { "sys-notif", "sys-notif" };
    XSetClassHint(dpy, win, &class_hint);

    Atom net_wm_state = XInternAtom(dpy, "_NET_WM_STATE", False);
    Atom net_wm_state_above = XInternAtom(dpy, "_NET_WM_STATE_ABOVE", False);
    Atom net_wm_state_stays_on_top = XInternAtom(dpy, "_NET_WM_STATE_STAYS_ON_TOP", False);
    Atom state_atoms[2] = { net_wm_state_above, net_wm_state_stays_on_top };
    XChangeProperty(dpy, win, net_wm_state, XA_ATOM, 32, PropModeReplace,
                    (unsigned char *)state_atoms, 2);

    NotificationItem *item = calloc(1, sizeof(NotificationItem));
    item->id = id;
    item->kind = kind;
    item->app_name = strdup((kind == NOTIF_KIND_WIFI) ? "Wi-Fi" : ((kind == NOTIF_KIND_BLUETOOTH) ? "Bluetooth" : (app_name ? app_name : "System")));
    item->summary = strdup(display_title);
    for (int m = 0; m < init_msgs; m++) {
        item->messages[m] = init_messages[m];
        item->message_senders[m] = init_senders[m];
        item->message_surfs[m] = init_surfs[m];
    }
    item->msg_count = init_msgs;
    item->total_msgs = init_total;
    item->reel_count = init_reels;
    item->latest_reel_text = init_reel_text;
    item->icon_name = icon_name ? strdup(icon_name) : NULL;
    item->pixbuf = pb;
    item->icon_surf = pb ? pixbuf_to_surface(pb) : NULL;
    item->is_avatar = is_avatar;
    item->urgency = urgency;
    item->is_transient = is_transient;
    item->thread_id = thread_id ? strdup(thread_id) : NULL;
    item->default_action_key = default_action_key ? strdup(default_action_key) : NULL;
    item->win = win;
    item->width = w;
    item->height = h;
    item->x = x;
    item->y = y;
    item->is_battery_alert = is_bat;
    item->battery_pct = bat_pct;
    if (is_bat) {
        item->is_battery_critical = (bat_pct <= 10 || urgency == 2);
        item->is_battery_emergency = (bat_pct <= 5);
        if (item->is_battery_critical) {
            item->urgency = 2;
        }
    }
    item->surface = cairo_xlib_surface_create(dpy, win, visual, w, h);
    item->cr = cairo_create(item->surface);
    item->enter_done = FALSE;
    item->is_closing = FALSE;
    item->fade_alpha = 0.35;
    item->slide_offset_x = is_bat ? 0 : 28;
    item->slide_offset_y = is_bat ? -14 : 0;

    item->next = notif_list;
    notif_list = item;

    reposition_notifications();
    render_notification(item);
    cairo_surface_flush(item->surface);
    XFlush(dpy);

    XMapRaised(dpy, win);
    XFlush(dpy);

    /* Play audio: dedicated PipeWire audio engine for battery alerts, or chime */
    if (is_bat) {
        play_battery_alert_audio(bat_pct);
    } else if (is_connect) {
        /* Connect popups are quiet */
    } else if (item->urgency == 2) {
        play_sound("dialog-warning");
    } else {
        play_sound("message");
    }

    /* Log to persistent history if not marked transient or system status daemon */
    if (!is_transient && !is_connect && !should_skip_history(item->app_name, item->summary, clean_body)) {
        const char *log_icon = cached_avatar_path ? cached_avatar_path : (item->icon_name ? item->icon_name : item->app_name);
        char log_sum[512];
        if (chat_snd && strlen(chat_snd) > 0 && chat_grp && g_ascii_strcasecmp(chat_snd, chat_grp) != 0) {
            snprintf(log_sum, sizeof(log_sum), "%s • %s", chat_grp, chat_snd);
        } else {
            snprintf(log_sum, sizeof(log_sum), "%s", item->summary);
        }
        append_history(item->app_name, log_sum, clean_body, log_icon);
    }

    if (sender_pb_for_msg) g_object_unref(sender_pb_for_msg);
    free(chat_grp);
    free(chat_snd);

    int to = timeout_ms > 0 ? timeout_ms : 5000;
    if (is_connect) {
        to = 3200;
    } else if (item->is_battery_emergency && to < 20000) {
        to = 20000;
    } else if (item->is_battery_critical && to < 15000) {
        to = 15000;
    } else if (item->is_battery_alert && to < 8000) {
        to = 8000;
    } else if (item->urgency == 2 && to < 20000) {
        to = 20000;
    }
    item->start_time_us = g_get_monotonic_time();
    item->duration_us = (gint64)to * 1000;
    item->progress = 1.0;
    item->anim_timer_id = g_timeout_add(16, notif_progress_tick, item);

    return id;
}

/* ==========================================================================
 * Native Low-Overhead Battery & Power Monitor
 * Replaces external Bash daemon (0 extra RAM, microsecond direct sysfs read)
 * ========================================================================== */

static gboolean battery_monitor_tick(gpointer user_data) {
    (void)user_data;
    if (g_bat_path[0] == '\0') return TRUE;

    char path_cap[300], path_st[300];
    snprintf(path_cap, sizeof(path_cap), "%s/capacity", g_bat_path);
    snprintf(path_st, sizeof(path_st), "%s/status", g_bat_path);

    FILE *f_cap = fopen(path_cap, "r");
    FILE *f_st = fopen(path_st, "r");
    if (!f_cap || !f_st) {
        if (f_cap) fclose(f_cap);
        if (f_st) fclose(f_st);
        return TRUE;
    }

    int capacity = 0;
    if (fscanf(f_cap, "%d", &capacity) != 1) {
        fclose(f_cap); fclose(f_st);
        return TRUE;
    }
    fclose(f_cap);

    char status[32] = {0};
    if (fgets(status, sizeof(status), f_st)) {
        g_strstrip(status);
    }
    fclose(f_st);

    gboolean is_discharging = (g_ascii_strcasecmp(status, "Discharging") == 0);

    /* 1. Charger connected transition */
    if (!is_discharging) {
        if (strlen(g_bat_last_status) > 0 && g_ascii_strcasecmp(g_bat_last_status, "Discharging") == 0) {
            /* Dismiss any open battery alert cards when charger is connected */
            NotificationItem *cur = notif_list;
            while (cur) {
                NotificationItem *next = cur->next;
                if (cur->is_battery_alert) {
                    notif_timeout_callback(cur);
                }
                cur = next;
            }

            char body[128];
            snprintf(body, sizeof(body), "Battery is now charging (%d%%).", capacity);
            show_notification("Power Manager", "AC Power Connected", body, "battery-charging", NULL, NULL, 5000, 0);
            play_sound("power-plug");
        }
        g_bat_alert_20 = FALSE;
        g_bat_alert_10 = FALSE;
        g_bat_alert_5 = FALSE;

        /* Full charge alert */
        if (capacity >= 100) {
            if (!g_bat_alert_full) {
                show_notification("Power Manager", "Battery Fully Charged",
                                  "Battery is at 100%. You can disconnect your charger.",
                                  "battery-full-charged", NULL, NULL, 6000, 0);
                play_sound("complete");
                g_bat_alert_full = TRUE;
            }
        } else {
            g_bat_alert_full = FALSE;
        }

        snprintf(g_bat_last_status, sizeof(g_bat_last_status), "%s", status);
        return TRUE;
    }

    /* 2. Charger disconnected transition */
    if (strlen(g_bat_last_status) > 0 && g_ascii_strcasecmp(g_bat_last_status, "Discharging") != 0) {
        char body[128];
        snprintf(body, sizeof(body), "Running on battery power (%d%%).", capacity);
        show_notification("Power Manager", "Charger Disconnected", body, "battery-discharging", NULL, NULL, 5000, 0);
        play_sound("power-unplug");
    }

    snprintf(g_bat_last_status, sizeof(g_bat_last_status), "Discharging");
    g_bat_alert_full = FALSE;

    /* 3. Low Battery Threshold Alerts */
    if (capacity <= 5) {
        if (!g_bat_alert_5) {
            GVariantBuilder b;
            g_variant_builder_init(&b, G_VARIANT_TYPE("a{sv}"));
            g_variant_builder_add(&b, "{sv}", "urgency", g_variant_new_byte(2));
            GVariant *hints = g_variant_builder_end(&b);

            char sum[64], bod[128];
            snprintf(sum, sizeof(sum), "EMERGENCY: Battery at %d%%", capacity);
            snprintf(bod, sizeof(bod), "System will shut down imminently! Plug in your charger immediately.");
            show_notification("Power Manager", sum, bod, "battery-empty", hints, NULL, 20000, 0);
            g_bat_alert_5 = TRUE;
        }
    } else if (capacity <= 10) {
        if (!g_bat_alert_10) {
            GVariantBuilder b;
            g_variant_builder_init(&b, G_VARIANT_TYPE("a{sv}"));
            g_variant_builder_add(&b, "{sv}", "urgency", g_variant_new_byte(2));
            GVariant *hints = g_variant_builder_end(&b);

            char sum[64], bod[128];
            snprintf(sum, sizeof(sum), "Critical Battery Alert (%d%%)", capacity);
            snprintf(bod, sizeof(bod), "Battery level is critical! Please connect your charger to avoid data loss.");
            show_notification("Power Manager", sum, bod, "battery-empty", hints, NULL, 15000, 0);
            g_bat_alert_10 = TRUE;
        }
    } else if (capacity <= 20) {
        if (!g_bat_alert_20) {
            char sum[64], bod[128];
            snprintf(sum, sizeof(sum), "Low Battery Warning (%d%%)", capacity);
            snprintf(bod, sizeof(bod), "Battery is running low. Please connect your charger.");
            show_notification("Power Manager", sum, bod, "battery-caution", NULL, NULL, 8000, 0);
            g_bat_alert_20 = TRUE;
        }
    }

    return TRUE;
}

static void on_upower_changed(GDBusConnection *conn, const gchar *sender_name,
                             const gchar *object_path, const gchar *interface_name,
                             const gchar *signal_name, GVariant *parameters,
                             gpointer user_data) {
    (void)conn; (void)sender_name; (void)object_path; (void)interface_name;
    (void)signal_name; (void)parameters; (void)user_data;
    battery_monitor_tick(NULL);
}

/* -------------------------------------------------------------
 * D-Bus Handler
 * ------------------------------------------------------------- */
static void handle_method_call(GDBusConnection *conn,
                               const gchar *sender,
                               const gchar *object_path,
                               const gchar *interface_name,
                               const gchar *method_name,
                               GVariant *parameters,
                               GDBusMethodInvocation *invocation,
                               gpointer user_data) {
    (void)conn; (void)sender; (void)object_path; (void)interface_name; (void)user_data;

    if (g_strcmp0(method_name, "GetCapabilities") == 0) {
        const gchar *caps[] = {"body", "body-markup", "actions", "icon-static", "sound", NULL};
        g_dbus_method_invocation_return_value(invocation, g_variant_new("(^as)", caps));
    }
    else if (g_strcmp0(method_name, "GetServerInformation") == 0) {
        g_dbus_method_invocation_return_value(invocation,
            g_variant_new("(ssss)", "sys-notif", "System", "1.0", "1.2"));
    }
    else if (g_strcmp0(method_name, "CloseNotification") == 0) {
        guint32 id;
        g_variant_get(parameters, "(u)", &id);
        NotificationItem *cur = notif_list;
        while (cur) {
            if (cur->id == id) {
                notif_timeout_callback(cur);
                break;
            }
            cur = cur->next;
        }
        g_dbus_method_invocation_return_value(invocation, NULL);
    }
    else if (g_strcmp0(method_name, "Notify") == 0) {
        const gchar *app_name = NULL, *app_icon = NULL, *summary = NULL, *body = NULL;
        guint32 replaces_id = 0;
        gint32 expire_timeout = -1;
        GVariant *actions = NULL, *hints = NULL;

        g_variant_get(parameters, "(&su&s&s&s@as@a{sv}i)",
                      &app_name, &replaces_id, &app_icon, &summary, &body,
                      &actions, &hints, &expire_timeout);

        /* Detect if this is an OSD notification (Sound / Volume / Brightness) */
        gboolean is_osd = FALSE;
        gint osd_val = -1;
        const char *osd_type = "volume";
        gboolean is_muted = FALSE;

        if (hints) {
            GVariant *val_v = g_variant_lookup_value(hints, "value", G_VARIANT_TYPE_INT32);
            if (!val_v) val_v = g_variant_lookup_value(hints, "value", G_VARIANT_TYPE_BYTE);
            if (!val_v) val_v = g_variant_lookup_value(hints, "value", G_VARIANT_TYPE_DOUBLE);
            if (val_v) {
                if (g_variant_is_of_type(val_v, G_VARIANT_TYPE_INT32)) osd_val = g_variant_get_int32(val_v);
                else if (g_variant_is_of_type(val_v, G_VARIANT_TYPE_BYTE)) osd_val = g_variant_get_byte(val_v);
                else if (g_variant_is_of_type(val_v, G_VARIANT_TYPE_DOUBLE)) osd_val = (gint)g_variant_get_double(val_v);
                g_variant_unref(val_v);
            }

            GVariant *tag_v = g_variant_lookup_value(hints, "x-dunst-stack-tag", G_VARIANT_TYPE_STRING);
            if (tag_v) {
                const gchar *tag = g_variant_get_string(tag_v, NULL);
                if (g_str_has_prefix(tag, "cvolum") || g_str_has_prefix(tag, "volume")) {
                    is_osd = TRUE;
                    osd_type = "volume";
                } else if (g_str_has_prefix(tag, "cbright") || g_str_has_prefix(tag, "brightness")) {
                    is_osd = TRUE;
                    osd_type = "brightness";
                } else if (g_str_has_prefix(tag, "ctouch") || g_str_has_prefix(tag, "touchpad")) {
                    is_osd = TRUE;
                    osd_type = "touchpad";
                } else if (g_str_has_prefix(tag, "cgaming") || g_str_has_prefix(tag, "gaming")) {
                    is_osd = TRUE;
                    osd_type = "gaming";
                } else if (g_str_has_prefix(tag, "cfnlock") || g_str_has_prefix(tag, "fnlock")) {
                    is_osd = TRUE;
                    osd_type = "fnlock";
                } else if (g_str_has_prefix(tag, "ckbd") || g_str_has_prefix(tag, "kbdlock")) {
                    is_osd = TRUE;
                    osd_type = "kbdlock";
                }
                g_variant_unref(tag_v);
            }
        }

        /* Check summary or app_name prefixes */
        if (!is_osd) {
            if ((app_name && g_ascii_strcasecmp(app_name, "volume") == 0) ||
                g_ascii_strncasecmp(summary, "volume", 6) == 0 ||
                g_ascii_strncasecmp(summary, "volumen", 7) == 0 ||
                g_ascii_strncasecmp(summary, "muted", 5) == 0 ||
                g_ascii_strncasecmp(summary, "unmuted", 7) == 0) {
                is_osd = TRUE;
                osd_type = "volume";
            } else if ((app_name && g_ascii_strcasecmp(app_name, "brightness") == 0) ||
                       g_ascii_strncasecmp(summary, "brightness", 10) == 0) {
                is_osd = TRUE;
                osd_type = "brightness";
            } else if ((app_name && g_ascii_strcasecmp(app_name, "touchpad") == 0) ||
                       g_ascii_strncasecmp(summary, "touchpad", 8) == 0) {
                is_osd = TRUE;
                osd_type = "touchpad";
            } else if ((app_name && g_ascii_strcasecmp(app_name, "gaming") == 0) ||
                       g_ascii_strncasecmp(summary, "gaming", 6) == 0) {
                is_osd = TRUE;
                osd_type = "gaming";
            } else if ((app_name && g_ascii_strcasecmp(app_name, "fnlock") == 0) ||
                       g_ascii_strncasecmp(summary, "fnlock", 6) == 0) {
                is_osd = TRUE;
                osd_type = "fnlock";
            } else if ((app_name && g_ascii_strcasecmp(app_name, "kbdlock") == 0) ||
                       g_ascii_strncasecmp(summary, "kbdlock", 7) == 0) {
                is_osd = TRUE;
                osd_type = "kbdlock";
            }
        }

        if (is_osd) {
            /* Parse percent from summary if not in hints */
            if (osd_val < 0) {
                const char *p = strchr(summary, ':');
                if (p) {
                    p++;
                    while (*p == ' ') p++;
                    if (strncasecmp(p, "muted", 5) == 0) {
                        is_muted = TRUE;
                        osd_val = 0;
                    } else if (strncasecmp(p, "off", 3) == 0 || strncasecmp(p, "disabled", 8) == 0) {
                        osd_val = 0;
                    } else if (strncasecmp(p, "on", 2) == 0 || strncasecmp(p, "enabled", 7) == 0) {
                        osd_val = 100;
                    } else {
                        osd_val = atoi(p);
                    }
                } else if (strstr(summary, "Muted")) {
                    is_muted = TRUE;
                    osd_val = 0;
                } else if (strcasestr(summary, "disabled") || strcasestr(summary, "off")) {
                    osd_val = 0;
                } else if (strcasestr(summary, "enabled") || strcasestr(summary, "on")) {
                    osd_val = 100;
                } else if (sscanf(summary, "%*[^0-9]%d", &osd_val) <= 0) {
                    osd_val = 50;
                }
            }
            if (strstr(summary, "Muted") || strstr(body, "Muted")) {
                is_muted = TRUE;
            }
            if (is_toggle_osd_type(osd_type)) {
                if (strcasestr(summary, "disabled") || strcasestr(summary, "off") ||
                    strcasestr(body, "disabled") || strcasestr(body, "off")) {
                    osd_val = 0;
                } else if (strcasestr(summary, "enabled") || strcasestr(summary, "on") ||
                           strcasestr(body, "enabled") || strcasestr(body, "on")) {
                    if (osd_val <= 0) osd_val = 100;
                }
            }

            show_osd(osd_type, osd_val, is_muted, summary);
            g_dbus_method_invocation_return_value(invocation, g_variant_new("(u)", 999999));
        } else {
            /* Standard Notification Card: group seamlessly by conversation or replaces_id */
            detect_web_service((const char **)&app_name, (const char **)&app_icon, summary, body, hints);
            guint id = show_notification(app_name, summary, body, app_icon, hints, actions, expire_timeout, replaces_id);
            g_dbus_method_invocation_return_value(invocation, g_variant_new("(u)", id));
        }

        if (actions) g_variant_unref(actions);
        if (hints) g_variant_unref(hints);
    }
}

static const GDBusInterfaceVTable vtable = {
    handle_method_call, NULL, NULL, {0}
};

/* Handle X11 events via GLib event loop */
static gboolean x11_event_handler(GIOChannel *source, GIOCondition condition, gpointer data) {
    (void)source; (void)condition; (void)data;
    while (XPending(dpy)) {
        XEvent ev;
        XNextEvent(dpy, &ev);

        if (ev.type == EnterNotify) {
            NotificationItem *cur = notif_list;
            while (cur) {
                if (cur->win == ev.xcrossing.window) {
                    cur->is_hovered = TRUE;
                    break;
                }
                cur = cur->next;
            }
        } else if (ev.type == LeaveNotify) {
            NotificationItem *cur = notif_list;
            while (cur) {
                if (cur->win == ev.xcrossing.window) {
                    cur->is_hovered = FALSE;
                    cur->start_time_us = g_get_monotonic_time() - (gint64)((1.0 - cur->progress) * cur->duration_us);
                    break;
                }
                cur = cur->next;
            }
        } else if (ev.type == ButtonPress) {
            NotificationItem *cur = notif_list;
            while (cur) {
                if (cur->win == ev.xbutton.window) {
                    if (ev.xbutton.button == Button1 || ev.xbutton.button == Button2) {
                        /* Left Click or Middle Click: Dismiss silently */
                        if (ev.xbutton.state & ShiftMask) {
                            NotificationItem *it = notif_list;
                            while (it) {
                                clear_conversation_from_history(it->app_name, it->summary);
                                it = it->next;
                            }
                            dismiss_all_notifications();
                        } else {
                            clear_conversation_from_history(cur->app_name, cur->summary);
                            notif_timeout_callback(cur);
                        }
                    } else if (ev.xbutton.button == Button3) {
                        /* Right Click: Focus app/chat, clear conversation from history, and dismiss popup */
                        if (ev.xbutton.state & ShiftMask) {
                            NotificationItem *it = notif_list;
                            while (it) {
                                clear_conversation_from_history(it->app_name, it->summary);
                                it = it->next;
                            }
                            dismiss_all_notifications();
                        } else {
                            if (dbus_conn && cur->id > 0) {
                                const char *act = cur->default_action_key ? cur->default_action_key : "default";
                                g_dbus_connection_emit_signal(
                                    dbus_conn, NULL, "/org/freedesktop/Notifications",
                                    "org.freedesktop.Notifications", "ActionInvoked",
                                    g_variant_new("(us)", cur->id, act), NULL
                                );
                            }
                            const char *last_msg = (cur->msg_count > 0 && cur->messages[cur->msg_count - 1]) ?
                                                   cur->messages[cur->msg_count - 1] : "";
                            activate_app(cur->app_name, cur->summary, last_msg);
                            clear_conversation_from_history(cur->app_name, cur->summary);
                            notif_timeout_callback(cur);
                        }
                    }
                    break;
                }
                cur = cur->next;
            }
        } else if (has_xrandr && ev.type == rr_event_base + RRScreenChangeNotify) {
            XRRUpdateConfiguration(&ev);
            reposition_osd_if_visible();
            reposition_notifications();
        } else if (ev.type == Expose) {
            /* Only redraw on the final expose event in a batch to eliminate redundant draws */
            if (ev.xexpose.count == 0) {
                if (osd.visible && ev.xexpose.window == osd.win) {
                    render_osd();
                } else {
                    NotificationItem *cur = notif_list;
                    while (cur) {
                        if (cur->win == ev.xexpose.window) {
                            render_notification(cur);
                            break;
                        }
                        cur = cur->next;
                    }
                }
            }
        }
    }
    return TRUE;
}

static void on_bus_acquired(GDBusConnection *conn, const gchar *name, gpointer user_data) {
    (void)name; (void)user_data;
    dbus_conn = conn;

    GError *error = NULL;
    GDBusNodeInfo *node_info = g_dbus_node_info_new_for_xml(introspection_xml, &error);
    if (!node_info) {
        fprintf(stderr, "Failed to parse D-Bus XML: %s\n", error ? error->message : "unknown");
        return;
    }

    g_dbus_connection_register_object(
        conn,
        "/org/freedesktop/Notifications",
        node_info->interfaces[0],
        &vtable,
        NULL, NULL, &error
    );

    if (error) {
        fprintf(stderr, "Failed to register D-Bus object: %s\n", error->message);
        g_error_free(error);
    }
    g_dbus_node_info_unref(node_info);
}

static gboolean on_standalone_timeout(gpointer data) {
    g_main_loop_quit((GMainLoop *)data);
    return G_SOURCE_REMOVE;
}

int main(int argc, char *argv[]) {
    setlinebuf(stdout);
    setlinebuf(stderr);
    /* Automatically reap child processes so canberra-gtk-play leaves zero zombies */
    signal(SIGCHLD, SIG_IGN);

    /* Fast CLI: Polybar Badge / Unread Counter */
    if (argc >= 2 && strcmp(argv[1], "--badge") == 0) {
        gboolean dnd = (access("/home/vibecoder/.cache/sys-notif/dnd", F_OK) == 0);
        const char *path = "/home/vibecoder/.cache/sys-notif/history.txt";
        FILE *f = fopen(path, "r");
        int count = 0;
        if (f) {
            char buf[2048];
            while (fgets(buf, sizeof(buf), f)) {
                size_t len = strlen(buf);
                if (len > 0 && buf[len - 1] != '\n') {
                    int ch;
                    while ((ch = fgetc(f)) != '\n' && ch != EOF) {}
                }
                if (buf[0] != '\n' && buf[0] != '\0') count++;
            }
            fclose(f);
        }
        if (dnd) {
            if (count == 0) {
                printf("%%{F#f7b277}󰂛%%{F-}\n");
            } else {
                printf("%%{F#f7b277}󰂛%%{F-} %%{F#f3e6dc}%d%%{F-}\n", count);
            }
        } else {
            if (count == 0) {
                printf("%%{F#7c6d8a}󰂚%%{F-}\n");
            } else {
                printf("%%{F#f7b277}󱅫%%{F-} %%{F#f3e6dc}%d%%{F-}\n", count);
            }
        }
        return 0;
    }

    /* Fast CLI: Toggle DND */
    if (argc >= 2 && strcmp(argv[1], "--dnd-toggle") == 0) {
        toggle_dnd();
        return 0;
    }

    /* Fast CLI: Clear History */
    if (argc >= 2 && strcmp(argv[1], "--clear") == 0) {
        unlink("/home/vibecoder/.cache/sys-notif/history.txt");
        update_polybar_notif_badge();
        printf("Notification history cleared.\n");
        return 0;
    }

    /* Fast CLI: Open History Menu */
    if (argc >= 2 && strcmp(argv[1], "--history") == 0) {
        execl("/home/vibecoder/.local/bin/sys-notif-menu", "sys-notif-menu", NULL);
        return 0;
    }

    /* Fast CLI Client: Send D-Bus message to the running daemon and exit in 2ms */
    if (argc >= 4 && strcmp(argv[1], "--osd") == 0) {
        const char *type = argv[2];
        int val = atoi(argv[3]);
        const char *extra = (argc >= 5) ? argv[4] : "";

        GError *err = NULL;
        GDBusConnection *conn = g_bus_get_sync(G_BUS_TYPE_SESSION, NULL, &err);
        if (conn) {
            GVariantBuilder hints_builder;
            g_variant_builder_init(&hints_builder, G_VARIANT_TYPE("a{sv}"));
            g_variant_builder_add(&hints_builder, "{sv}", "value", g_variant_new_int32(val));
            const char *stack_tag = "cvolum";
            if (strcmp(type, "brightness") == 0) stack_tag = "cbright";
            else if (strcmp(type, "touchpad") == 0) stack_tag = "ctouch";
            else if (strcmp(type, "gaming") == 0) stack_tag = "cgaming";
            else if (strcmp(type, "fnlock") == 0) stack_tag = "cfnlock";
            else if (strcmp(type, "kbdlock") == 0) stack_tag = "ckbd";
            g_variant_builder_add(&hints_builder, "{sv}", "x-dunst-stack-tag", g_variant_new_string(stack_tag));

            char cap_type[32];
            snprintf(cap_type, sizeof(cap_type), "%s", type);
            if (cap_type[0] >= 'a' && cap_type[0] <= 'z') cap_type[0] -= 32;

            char summary[64];
            if (is_toggle_osd_type(type)) {
                snprintf(summary, sizeof(summary), "%s: %s", cap_type, (val > 0) ? "ON" : "OFF");
            } else if (strcmp(extra, "muted") == 0) {
                snprintf(summary, sizeof(summary), "%s: Muted", cap_type);
            } else {
                snprintf(summary, sizeof(summary), "%s: %d%%", cap_type, val);
            }

            g_dbus_connection_call_sync(
                conn,
                "org.freedesktop.Notifications",
                "/org/freedesktop/Notifications",
                "org.freedesktop.Notifications",
                "Notify",
                g_variant_new("(susssasa{sv}i)",
                              type, 999999, "", summary, "",
                              NULL, &hints_builder, 1200),
                NULL,
                G_DBUS_CALL_FLAGS_NONE,
                200, /* 200ms timeout */
                NULL,
                NULL
            );
            g_object_unref(conn);
            return 0;
        }
    }

    dpy = XOpenDisplay(NULL);
    if (!dpy) {
        fprintf(stderr, "Cannot open X display\n");
        return 1;
    }
    screen = DefaultScreen(dpy);
    root = RootWindow(dpy, screen);
    has_xrandr = XRRQueryExtension(dpy, &rr_event_base, &rr_error_base);
    if (has_xrandr) {
        XRRSelectInput(dpy, root, RRScreenChangeNotifyMask);
    }

    init_visual();
    init_fonts();

    /* Standalone fallback if daemon was not active */
    if (argc >= 4 && strcmp(argv[1], "--osd") == 0) {
        const char *type = argv[2];
        int val = atoi(argv[3]);
        gboolean muted = (argc >= 5 && strcmp(argv[4], "muted") == 0);
        show_osd(type, val, muted, NULL);

        GMainLoop *loop = g_main_loop_new(NULL, FALSE);
        g_timeout_add(1300, on_standalone_timeout, loop);
        g_main_loop_run(loop);
        XCloseDisplay(dpy);
        return 0;
    }

    /* Fast single-instance check for daemon mode (display-scoped to permit isolated headless testing) */
    char lock_file[128];
    const char *disp_str = getenv("DISPLAY");
    char safe_disp[64] = "0";
    if (disp_str) {
        snprintf(safe_disp, sizeof(safe_disp), "%s", disp_str);
        for (int i = 0; safe_disp[i]; i++) {
            if (safe_disp[i] == ':' || safe_disp[i] == '.') safe_disp[i] = '_';
        }
    }
    snprintf(lock_file, sizeof(lock_file), "/tmp/.sys_notif_daemon_%s.pid", safe_disp);

    FILE *lf = fopen(lock_file, "r");
    if (lf) {
        pid_t existing_pid = 0;
        if (fscanf(lf, "%d", &existing_pid) == 1 && existing_pid > 0) {
            if (kill(existing_pid, 0) == 0 && existing_pid != getpid()) {
                fprintf(stderr, "sys-notif: another daemon instance is already running (PID %d). Exiting.\n", existing_pid);
                fclose(lf);
                XCloseDisplay(dpy);
                return 0;
            }
        }
        fclose(lf);
    }
    lf = fopen(lock_file, "w");
    if (lf) {
        fprintf(lf, "%d\n", getpid());
        fclose(lf);
    }

    GMainLoop *loop = g_main_loop_new(NULL, FALSE);

    /* Hook X11 file descriptor into GLib main loop */
    int x11_fd = ConnectionNumber(dpy);
    GIOChannel *x11_chan = g_io_channel_unix_new(x11_fd);
    g_io_add_watch(x11_chan, G_IO_IN | G_IO_HUP | G_IO_ERR, x11_event_handler, NULL);

    /* Initialize native battery & power monitor */
    init_battery_monitor();
    g_timeout_add_seconds(15, battery_monitor_tick, NULL);

    /* Hook into UPower system D-Bus signals for instant 0ms charger plug/unplug events */
    GError *s_err = NULL;
    GDBusConnection *sys_bus = g_bus_get_sync(G_BUS_TYPE_SYSTEM, NULL, &s_err);
    if (sys_bus) {
        g_dbus_connection_signal_subscribe(
            sys_bus,
            "org.freedesktop.UPower",
            "org.freedesktop.DBus.Properties",
            "PropertiesChanged",
            NULL,
            NULL,
            G_DBUS_SIGNAL_FLAGS_NONE,
            on_upower_changed,
            NULL,
            NULL
        );
    } else if (s_err) {
        g_error_free(s_err);
    }

    /* Acquire org.freedesktop.Notifications name on D-Bus session bus */
    g_bus_own_name(
        G_BUS_TYPE_SESSION,
        "org.freedesktop.Notifications",
        G_BUS_NAME_OWNER_FLAGS_REPLACE,
        on_bus_acquired,
        NULL,
        NULL,
        G_DBUS_SIGNAL_FLAGS_NONE,
        NULL
    );

    printf("sys-notif v1.0 daemon running (X11, D-Bus & Power Monitor connected)\n");
    g_main_loop_run(loop);

    XCloseDisplay(dpy);
    unlink(lock_file);
    return 0;
}
