/*
 * bt_gui.c: Native C11/GTK3/Cairo Dusk Horizon Bluetooth Control Panel
 * Event-driven zero-polling UI synced with BlueZ over GDBus.
 */

#include "sys_bt.h"
#include <glib-unix.h>
#include <gtk/gtk.h>
#include <gdk/gdk.h>
#include <cairo.h>
#include <errno.h>

#define GUI_WIDTH  440
#define GUI_HEIGHT 500
#define GUI_OPEN_ANIM_US  120000  /* ~120ms open pop */
#define GUI_CLOSE_ANIM_US 80000   /* ~80ms close fade */

struct BtGuiApp {
    GDBusConnection *conn;
    GCancellable *cancellable;
    BtSystemState *state;

    GtkWidget *window;
    GtkWidget *main_box;
    GtkWidget *header_icon;
    GtkWidget *header_title;
    GtkWidget *header_status;
    GtkWidget *scan_btn;
    GtkWidget *power_btn;
    GtkWidget *status_banner;
    GtkWidget *device_list;
    GtkWidget *scrolled_win;

    GHashTable *busy_devices; /* char *device_path -> char *busy_label */
    GHashTable *row_by_path;  /* char *device_path -> GtkWidget *row */

    guint sub_props;
    guint sub_added;
    guint sub_removed;

    guint anim_timer_id;
    gint64 anim_start_us;
    gboolean anim_closing;
    double anim_ease;

    guint grab_timer_id;
    guint grab_retry_count;

    guint power_timer_id;
    int power_retry_count;
    gboolean pending_power_on;
    gboolean power_busy;

    guint status_clear_id;

    gboolean is_quitting;
    gboolean destroying;
    gboolean discovery_stopped_on_close;
    gboolean css_loaded;
};

typedef struct {
    BtGuiApp *app;
    char *device_path;
    char *device_name;
} RowActionCtx;

static BtGuiApp *g_active_gui = NULL;
static char *g_pid_file_path = NULL;

/* -------------------------------------------------------------------------
 * Public Testable Helpers
 * ------------------------------------------------------------------------- */
char *bt_gui_get_pid_file_path(void) {
    const char *runtime_dir = g_get_user_runtime_dir();
    if (!runtime_dir || strlen(runtime_dir) == 0) {
        runtime_dir = "/tmp";
    }
    return g_build_filename(runtime_dir, "sys_bt_ui.pid", NULL);
}

const char *bt_gui_device_icon_glyph(const char *bluez_icon) {
    if (!bluez_icon || !*bluez_icon) {
        return "󰂯";
    }
    if (g_strcmp0(bluez_icon, "audio-headset") == 0 ||
        g_strcmp0(bluez_icon, "audio-headphones") == 0) {
        return "󰋋";
    }
    if (g_strcmp0(bluez_icon, "audio-card") == 0 ||
        g_strcmp0(bluez_icon, "multimedia-player") == 0) {
        return "󰓃";
    }
    if (g_strcmp0(bluez_icon, "input-mouse") == 0) {
        return "󰍽";
    }
    if (g_strcmp0(bluez_icon, "input-keyboard") == 0) {
        return "󰌌";
    }
    if (g_strcmp0(bluez_icon, "input-gaming") == 0) {
        return "󰊴";
    }
    if (g_strcmp0(bluez_icon, "phone") == 0) {
        return "󰏲";
    }
    if (g_strcmp0(bluez_icon, "computer") == 0) {
        return "󰌢";
    }
    return "󰂯";
}

static int device_tier(const BtDevice *d) {
    if (d->connected) return 0;
    if (d->paired) return 1;
    return 2;
}

static const char *device_display_name(const BtDevice *d) {
    if (d->alias && *d->alias) return d->alias;
    if (d->name && *d->name) return d->name;
    if (d->address && *d->address) return d->address;
    return "Unknown Device";
}

int bt_gui_compare_devices(const BtDevice *a, const BtDevice *b) {
    if (!a && !b) return 0;
    if (!a) return 1;
    if (!b) return -1;

    int ta = device_tier(a);
    int tb = device_tier(b);
    if (ta != tb) return ta - tb;

    /* Put named devices ahead of raw MAC-only entries in discovered tier */
    gboolean a_named = (a->name && *a->name) || (a->alias && *a->alias && g_strcmp0(a->alias, a->address) != 0);
    gboolean b_named = (b->name && *b->name) || (b->alias && *b->alias && g_strcmp0(b->alias, b->address) != 0);
    if (a_named != b_named) return a_named ? -1 : 1;

    const char *na = device_display_name(a);
    const char *nb = device_display_name(b);
    int cmp = g_ascii_strcasecmp(na, nb);
    if (cmp != 0) return cmp;

    return g_strcmp0(a->address ? a->address : "", b->address ? b->address : "");
}

static gint compare_devices_cb(gconstpointer a, gconstpointer b) {
    return bt_gui_compare_devices((const BtDevice *)a, (const BtDevice *)b);
}

/* -------------------------------------------------------------------------
 * Forward Declarations
 * ------------------------------------------------------------------------- */
static void begin_close(BtGuiApp *app);
static void update_header_ui(BtGuiApp *app);
static void rebuild_device_list(BtGuiApp *app);
static void set_status_banner(BtGuiApp *app, const char *text, const char *style_class, guint auto_clear_ms);
static void trigger_async_power_set(BtGuiApp *app, gboolean powered);

/* -------------------------------------------------------------------------
 * PID Single-Instance Toggle Helpers
 * ------------------------------------------------------------------------- */
static void remove_own_pid_file(void) {
    if (!g_pid_file_path) return;
    char *contents = NULL;
    if (g_file_get_contents(g_pid_file_path, &contents, NULL, NULL)) {
        pid_t file_pid = (pid_t)atoi(contents);
        g_free(contents);
        if (file_pid == getpid()) {
            unlink(g_pid_file_path);
        }
    }
    g_free(g_pid_file_path);
    g_pid_file_path = NULL;
}

static gboolean toggle_existing_instance(const char *pid_path) {
    FILE *pf = fopen(pid_path, "r");
    if (!pf) return FALSE;

    int existing_pid = 0;
    int scanned = fscanf(pf, "%d", &existing_pid);
    fclose(pf);

    if (scanned == 1 && existing_pid > 0 && existing_pid != (int)getpid()) {
        if (kill((pid_t)existing_pid, 0) == 0) {
            kill((pid_t)existing_pid, SIGTERM);
            unlink(pid_path);
            return TRUE;
        }
    }
    return FALSE;
}

/* -------------------------------------------------------------------------
 * Styling (Dusk Horizon Aesthetic)
 * ------------------------------------------------------------------------- */
static void load_css(BtGuiApp *app) {
    if (app->css_loaded) return;
    GdkScreen *screen = gdk_screen_get_default();
    if (!screen) return;

    static const char *const css_chunks[] = {
        "window {\n"
        "  background-color: transparent;\n"
        "}\n"
        "#main-box {\n"
        "  padding: 16px;\n"
        "}\n"
        ".header-bar {\n"
        "  padding-bottom: 10px;\n"
        "  margin-bottom: 8px;\n"
        "  border-bottom: 1px solid rgba(52, 50, 82, 0.8);\n"
        "}\n"
        ".header-icon {\n"
        "  font-family: 'JetBrainsMono Nerd Font', monospace;\n"
        "  font-size: 18pt;\n"
        "  color: #f7b277;\n"
        "  margin-right: 6px;\n"
        "}\n"
        ".header-icon-connected {\n"
        "  color: #8dd39e;\n"
        "}\n"
        ".header-icon-off {\n"
        "  color: #7c6d8a;\n"
        "}\n"
        ".header-title {\n"
        "  font-family: 'JetBrainsMono Nerd Font', monospace;\n"
        "  font-size: 13pt;\n"
        "  font-weight: bold;\n"
        "  color: #f3e6dc;\n"
        "}\n"
        ".header-status {\n"
        "  font-family: 'JetBrainsMono Nerd Font', monospace;\n"
        "  font-size: 8.5pt;\n"
        "  color: #b8adc4;\n"
        "}\n",
        ".hdr-btn {\n"
        "  background-color: #23243b;\n"
        "  color: #f3e6dc;\n"
        "  border: 1px solid rgba(52, 50, 82, 0.9);\n"
        "  border-radius: 8px;\n"
        "  padding: 5px 10px;\n"
        "  font-family: 'JetBrainsMono Nerd Font', monospace;\n"
        "  font-size: 9pt;\n"
        "  font-weight: bold;\n"
        "}\n"
        ".hdr-btn:hover {\n"
        "  border-color: #f7b277;\n"
        "  background-color: rgba(247, 178, 119, 0.16);\n"
        "}\n"
        ".hdr-btn:disabled {\n"
        "  opacity: 0.45;\n"
        "}\n"
        ".btn-scan-active {\n"
        "  background-color: rgba(247, 178, 119, 0.22);\n"
        "  border-color: #f7b277;\n"
        "  color: #f7b277;\n"
        "}\n"
        ".btn-power-on {\n"
        "  background-color: rgba(141, 211, 158, 0.18);\n"
        "  border-color: rgba(141, 211, 158, 0.55);\n"
        "  color: #8dd39e;\n"
        "}\n"
        ".btn-power-off {\n"
        "  background-color: rgba(235, 111, 124, 0.16);\n"
        "  border-color: rgba(235, 111, 124, 0.45);\n"
        "  color: #eb6f7c;\n"
        "}\n",
        ".status-banner {\n"
        "  font-family: 'JetBrainsMono Nerd Font', monospace;\n"
        "  font-size: 8.5pt;\n"
        "  padding: 6px 10px;\n"
        "  border-radius: 8px;\n"
        "  margin-bottom: 6px;\n"
        "  background-color: rgba(35, 36, 59, 0.88);\n"
        "  border: 1px solid rgba(247, 178, 119, 0.45);\n"
        "  color: #f7b277;\n"
        "}\n"
        ".status-ok {\n"
        "  border-color: rgba(141, 211, 158, 0.55);\n"
        "  color: #8dd39e;\n"
        "}\n"
        ".status-err {\n"
        "  border-color: rgba(235, 111, 124, 0.65);\n"
        "  color: #eb6f7c;\n"
        "  background-color: rgba(235, 111, 124, 0.14);\n"
        "}\n"
        "scrolledwindow, list {\n"
        "  background-color: transparent;\n"
        "  border: none;\n"
        "}\n"
        "list row {\n"
        "  background-color: transparent;\n"
        "  padding: 0px;\n"
        "  margin: 0px;\n"
        "}\n",
        ".device-card {\n"
        "  background-color: #23243b;\n"
        "  border: 1px solid rgba(52, 50, 82, 0.85);\n"
        "  border-radius: 10px;\n"
        "  padding: 10px 12px;\n"
        "  margin-bottom: 6px;\n"
        "}\n"
        ".device-card:hover {\n"
        "  border-color: rgba(247, 178, 119, 0.55);\n"
        "}\n"
        ".device-card-connected {\n"
        "  border-color: rgba(141, 211, 158, 0.60);\n"
        "  background-color: rgba(35, 36, 59, 0.96);\n"
        "}\n"
        ".dev-icon {\n"
        "  font-family: 'JetBrainsMono Nerd Font', monospace;\n"
        "  font-size: 16pt;\n"
        "  color: #f7b277;\n"
        "  min-width: 26px;\n"
        "}\n"
        ".dev-icon-connected {\n"
        "  color: #8dd39e;\n"
        "}\n"
        ".dev-icon-discovered {\n"
        "  color: #7c6d8a;\n"
        "}\n"
        ".dev-name {\n"
        "  font-family: 'JetBrainsMono Nerd Font', monospace;\n"
        "  font-size: 10pt;\n"
        "  font-weight: bold;\n"
        "  color: #f3e6dc;\n"
        "}\n"
        ".dev-name-connected {\n"
        "  color: #8dd39e;\n"
        "}\n"
        ".dev-sub {\n"
        "  font-family: 'JetBrainsMono Nerd Font', monospace;\n"
        "  font-size: 8pt;\n"
        "  color: #b8adc4;\n"
        "}\n",
        ".act-btn {\n"
        "  background-color: rgba(24, 26, 44, 0.85);\n"
        "  color: #f3e6dc;\n"
        "  border: 1px solid rgba(52, 50, 82, 0.9);\n"
        "  border-radius: 7px;\n"
        "  padding: 4px 9px;\n"
        "  font-family: 'JetBrainsMono Nerd Font', monospace;\n"
        "  font-size: 8.5pt;\n"
        "  font-weight: bold;\n"
        "}\n"
        ".act-btn:hover {\n"
        "  border-color: #f7b277;\n"
        "  color: #f7b277;\n"
        "}\n"
        ".act-btn-connect {\n"
        "  border-color: rgba(141, 211, 158, 0.45);\n"
        "  color: #8dd39e;\n"
        "}\n"
        ".act-btn-connect:hover {\n"
        "  background-color: rgba(141, 211, 158, 0.2);\n"
        "  border-color: #8dd39e;\n"
        "}\n"
        ".act-btn-disconnect {\n"
        "  border-color: rgba(247, 178, 119, 0.45);\n"
        "  color: #f7b277;\n"
        "}\n"
        ".act-btn-disconnect:hover {\n"
        "  background-color: rgba(235, 111, 124, 0.22);\n"
        "  border-color: #eb6f7c;\n"
        "  color: #eb6f7c;\n"
        "}\n"
        ".act-btn-forget {\n"
        "  color: #7c6d8a;\n"
        "  padding: 4px 7px;\n"
        "}\n"
        ".act-btn-forget:hover {\n"
        "  background-color: rgba(235, 111, 124, 0.22);\n"
        "  border-color: #eb6f7c;\n"
        "  color: #eb6f7c;\n"
        "}\n",
        ".empty-box {\n"
        "  padding: 36px 16px;\n"
        "}\n"
        ".empty-icon {\n"
        "  font-family: 'JetBrainsMono Nerd Font', monospace;\n"
        "  font-size: 32pt;\n"
        "  color: #7c6d8a;\n"
        "}\n"
        ".empty-title {\n"
        "  font-family: 'JetBrainsMono Nerd Font', monospace;\n"
        "  font-size: 10.5pt;\n"
        "  font-weight: bold;\n"
        "  color: #f3e6dc;\n"
        "}\n"
        ".empty-hint {\n"
        "  font-family: 'JetBrainsMono Nerd Font', monospace;\n"
        "  font-size: 8.5pt;\n"
        "  color: #7c6d8a;\n"
        "}\n"
        ".footer-bar {\n"
        "  border-top: 1px solid rgba(52, 50, 82, 0.75);\n"
        "  padding-top: 8px;\n"
        "  margin-top: 6px;\n"
        "}\n"
        ".footer-hint {\n"
        "  font-family: 'JetBrainsMono Nerd Font', monospace;\n"
        "  font-size: 8pt;\n"
        "  color: #7c6d8a;\n"
        "}\n"
        "scrollbar slider {\n"
        "  background-color: #343252;\n"
        "  border-radius: 4px;\n"
        "  min-width: 5px;\n"
        "}\n"
        "scrollbar slider:hover {\n"
        "  background-color: #f7b277;\n"
        "}\n"
        "scrollbar trough {\n"
        "  background-color: transparent;\n"
        "}\n",
        NULL
    };

    gchar *full_css = g_strjoinv("", (gchar **)css_chunks);
    GtkCssProvider *provider = gtk_css_provider_new();
    gtk_css_provider_load_from_data(provider, full_css, -1, NULL);
    gtk_style_context_add_provider_for_screen(
        screen,
        GTK_STYLE_PROVIDER(provider),
        GTK_STYLE_PROVIDER_PRIORITY_APPLICATION
    );
    g_object_unref(provider);
    g_free(full_css);
    app->css_loaded = TRUE;
}

/* -------------------------------------------------------------------------
 * Window Positioning, Grab, Cairo Rounded Card & Animations
 * ------------------------------------------------------------------------- */
static void position_window_on_active_monitor(GtkWindow *window, int width, int height) {
    GdkDisplay *display = gdk_display_get_default();
    if (!display) return;

    gint px = 0, py = 0;
    GdkSeat *seat = gdk_display_get_default_seat(display);
    if (seat) {
        GdkDevice *pointer = gdk_seat_get_pointer(seat);
        if (pointer) {
            gdk_device_get_position(pointer, NULL, &px, &py);
        }
    }

    GdkMonitor *mon = gdk_display_get_monitor_at_point(display, px, py);
    if (!mon) mon = gdk_display_get_primary_monitor(display);
    if (!mon && gdk_display_get_n_monitors(display) > 0) {
        mon = gdk_display_get_monitor(display, 0);
    }

    GdkRectangle geo = {0, 0, 1920, 1080};
    if (mon) {
        gdk_monitor_get_geometry(mon, &geo);
    }

    gint win_x = geo.x + (geo.width - width) / 2;
    gint win_y = geo.y + (geo.height - height) / 2;
    gtk_window_move(window, win_x, win_y);
}

static void release_seat_grab(BtGuiApp *app) {
    if (app && app->grab_timer_id != 0) {
        g_source_remove(app->grab_timer_id);
        app->grab_timer_id = 0;
    }
    GdkDisplay *disp = gdk_display_get_default();
    if (disp) {
        GdkSeat *seat = gdk_display_get_default_seat(disp);
        if (seat) {
            gdk_seat_ungrab(seat);
        }
    }
}

static gboolean try_acquire_seat_grab(BtGuiApp *app) {
    if (!app || !app->window || app->is_quitting) return TRUE;
    GdkWindow *gdk_win = gtk_widget_get_window(app->window);
    if (!gdk_win) return FALSE;
    GdkDisplay *disp = gdk_display_get_default();
    if (!disp) return FALSE;
    GdkSeat *seat = gdk_display_get_default_seat(disp);
    if (!seat) return FALSE;

    GdkGrabStatus st = gdk_seat_grab(
        seat, gdk_win,
        GDK_SEAT_CAPABILITY_ALL,
        TRUE, NULL, NULL, NULL, NULL
    );
    return (st == GDK_GRAB_SUCCESS);
}

static gboolean retry_seat_grab_cb(gpointer user_data) {
    BtGuiApp *app = (BtGuiApp *)user_data;
    if (!app || app->is_quitting || try_acquire_seat_grab(app) || ++app->grab_retry_count >= 15) {
        if (app) app->grab_timer_id = 0;
        return G_SOURCE_REMOVE;
    }
    return G_SOURCE_CONTINUE;
}

static gboolean on_window_draw(GtkWidget *widget, cairo_t *cr, gpointer user_data) {
    BtGuiApp *app = (BtGuiApp *)user_data;
    int width = gtk_widget_get_allocated_width(widget);
    int height = gtk_widget_get_allocated_height(widget);

    cairo_set_operator(cr, CAIRO_OPERATOR_CLEAR);
    cairo_paint(cr);
    cairo_set_operator(cr, CAIRO_OPERATOR_OVER);

    double ease = app ? app->anim_ease : 1.0;
    if (ease <= 0.0 && (!app || app->anim_timer_id == 0)) ease = 1.0;

    double min_scale = (app && app->anim_closing) ? 0.92 : 0.90;
    double s = min_scale + (1.0 - min_scale) * ease;
    double cw = width * s;
    double ch = height * s;
    double x0 = (width - cw) / 2.0 + 0.75;
    double y0 = (height - ch) / 2.0 + 0.75;
    double x1 = x0 + cw - 1.5;
    double y1 = y0 + ch - 1.5;

    double radius = 12.0 * s;
    double degrees = G_PI / 180.0;

    cairo_new_sub_path(cr);
    cairo_arc(cr, x1 - radius, y0 + radius, radius, -90.0 * degrees, 0.0 * degrees);
    cairo_arc(cr, x1 - radius, y1 - radius, radius, 0.0 * degrees, 90.0 * degrees);
    cairo_arc(cr, x0 + radius, y1 - radius, radius, 90.0 * degrees, 180.0 * degrees);
    cairo_arc(cr, x0 + radius, y0 + radius, radius, 180.0 * degrees, 270.0 * degrees);
    cairo_close_path(cr);

    cairo_set_source_rgba(cr, 24.0 / 255.0, 26.0 / 255.0, 44.0 / 255.0, 0.95);
    cairo_fill_preserve(cr);

    cairo_set_source_rgba(cr, 247.0 / 255.0, 178.0 / 255.0, 119.0 / 255.0, 0.90);
    cairo_set_line_width(cr, 1.5);
    cairo_stroke(cr);

    return FALSE;
}

static gboolean on_anim_tick(gpointer user_data) {
    BtGuiApp *app = (BtGuiApp *)user_data;
    if (!app || app->destroying || !app->window) {
        if (app) app->anim_timer_id = 0;
        return G_SOURCE_REMOVE;
    }

    gint64 elapsed = g_get_monotonic_time() - app->anim_start_us;
    gint64 dur = app->anim_closing ? GUI_CLOSE_ANIM_US : GUI_OPEN_ANIM_US;
    double t = (dur > 0) ? ((double)elapsed / (double)dur) : 1.0;
    if (t > 1.0) t = 1.0;
    if (t < 0.0) t = 0.0;

    if (!app->anim_closing) {
        /* Ease-out cubic */
        double inv = 1.0 - t;
        app->anim_ease = 1.0 - (inv * inv * inv);
        gtk_widget_set_opacity(app->window, app->anim_ease);
    } else {
        /* Ease-in quadratic fade out */
        double rem = 1.0 - t;
        app->anim_ease = rem * rem;
        gtk_widget_set_opacity(app->window, app->anim_ease);
    }
    gtk_widget_queue_draw(app->window);

    if (t >= 1.0) {
        app->anim_timer_id = 0;
        if (app->anim_closing) {
            if (gtk_main_level() > 0) {
                gtk_main_quit();
            }
        }
        return G_SOURCE_REMOVE;
    }
    return G_SOURCE_CONTINUE;
}

static void start_open_animation(BtGuiApp *app) {
    if (!app || !app->window) return;
    if (app->anim_timer_id != 0) {
        g_source_remove(app->anim_timer_id);
        app->anim_timer_id = 0;
    }
    app->anim_closing = FALSE;
    app->anim_ease = 0.0;
    app->anim_start_us = g_get_monotonic_time();
    gtk_widget_set_opacity(app->window, 0.0);
    app->anim_timer_id = g_timeout_add(16, on_anim_tick, app);
}

static void stop_discovery_if_active(BtGuiApp *app) {
    if (!app || app->discovery_stopped_on_close) return;
    app->discovery_stopped_on_close = TRUE;

    if (app->conn && app->state && app->state->has_adapter && app->state->adapter.discovering) {
        bt_adapter_stop_discovery(app->conn, app->state->adapter.path);
        app->state->adapter.discovering = FALSE;
    }
}

static void begin_close(BtGuiApp *app) {
    if (!app || app->is_quitting) return;
    app->is_quitting = TRUE;

    stop_discovery_if_active(app);
    release_seat_grab(app);
    remove_own_pid_file();

    if (!app->window || gtk_main_level() == 0) {
        return;
    }

    if (app->anim_timer_id != 0) {
        g_source_remove(app->anim_timer_id);
        app->anim_timer_id = 0;
    }
    app->anim_closing = TRUE;
    app->anim_ease = 1.0;
    app->anim_start_us = g_get_monotonic_time();
    app->anim_timer_id = g_timeout_add(16, on_anim_tick, app);
}

static gboolean on_window_map(GtkWidget *widget, GdkEvent *event, gpointer user_data) {
    (void)widget;
    (void)event;
    BtGuiApp *app = (BtGuiApp *)user_data;
    start_open_animation(app);
    if (!try_acquire_seat_grab(app) && app->grab_timer_id == 0) {
        app->grab_retry_count = 0;
        app->grab_timer_id = g_timeout_add(15, retry_seat_grab_cb, app);
    }
    return GDK_EVENT_PROPAGATE;
}

static gboolean on_window_key_press(GtkWidget *widget, GdkEventKey *event, gpointer user_data) {
    (void)widget;
    BtGuiApp *app = (BtGuiApp *)user_data;
    if (event->keyval == GDK_KEY_Escape) {
        begin_close(app);
        return GDK_EVENT_STOP;
    }
    return GDK_EVENT_PROPAGATE;
}

static gboolean on_window_button_press(GtkWidget *widget, GdkEventButton *event, gpointer user_data) {
    BtGuiApp *app = (BtGuiApp *)user_data;
    if (event->type == GDK_BUTTON_PRESS) {
        GdkWindow *gdk_win = gtk_widget_get_window(widget);
        if (gdk_win) {
            int wx = 0, wy = 0;
            GtkAllocation alloc;
            gdk_window_get_origin(gdk_win, &wx, &wy);
            gtk_widget_get_allocation(widget, &alloc);
            if (event->x_root < wx || event->x_root >= wx + alloc.width ||
                event->y_root < wy || event->y_root >= wy + alloc.height) {
                begin_close(app);
                return GDK_EVENT_STOP;
            }
        }
    }
    return GDK_EVENT_PROPAGATE;
}

static void on_window_destroy(GtkWidget *widget, gpointer user_data) {
    (void)widget;
    BtGuiApp *app = (BtGuiApp *)user_data;
    if (!app || app->destroying) return;
    app->window = NULL;
    stop_discovery_if_active(app);
    release_seat_grab(app);
    remove_own_pid_file();
    if (gtk_main_level() > 0) {
        gtk_main_quit();
    }
}

/* -------------------------------------------------------------------------
 * Status Banner Helpers
 * ------------------------------------------------------------------------- */
static gboolean on_clear_status_timeout(gpointer user_data) {
    BtGuiApp *app = (BtGuiApp *)user_data;
    app->status_clear_id = 0;
    if (app->status_banner) {
        gtk_widget_hide(app->status_banner);
    }
    return G_SOURCE_REMOVE;
}

static void set_status_banner(BtGuiApp *app, const char *text, const char *style_class, guint auto_clear_ms) {
    if (!app || !app->status_banner) return;

    if (app->status_clear_id != 0) {
        g_source_remove(app->status_clear_id);
        app->status_clear_id = 0;
    }

    GtkStyleContext *ctx = gtk_widget_get_style_context(app->status_banner);
    gtk_style_context_remove_class(ctx, "status-ok");
    gtk_style_context_remove_class(ctx, "status-err");
    if (style_class) {
        gtk_style_context_add_class(ctx, style_class);
    }

    gtk_label_set_text(GTK_LABEL(app->status_banner), text);
    gtk_widget_show(app->status_banner);

    if (auto_clear_ms > 0) {
        app->status_clear_id = g_timeout_add(auto_clear_ms, on_clear_status_timeout, app);
    }
}

/* -------------------------------------------------------------------------
 * Async D-Bus Operations (Zero UI Freeze)
 * ------------------------------------------------------------------------- */
static RowActionCtx *row_action_ctx_new(BtGuiApp *app, const BtDevice *dev) {
    RowActionCtx *ctx = g_new0(RowActionCtx, 1);
    ctx->app = app;
    ctx->device_path = g_strdup(dev->path);
    ctx->device_name = g_strdup(device_display_name(dev));
    return ctx;
}

static void row_action_ctx_free(RowActionCtx *ctx) {
    if (!ctx) return;
    g_free(ctx->device_path);
    g_free(ctx->device_name);
    g_free(ctx);
}

static char *clean_dbus_error_msg(GError *error) {
    if (!error || !error->message) return g_strdup("unknown error");
    char *copy = g_strdup(error->message);
    if (g_dbus_error_is_remote_error(error)) {
        g_dbus_error_strip_remote_error(error);
        g_free(copy);
        copy = g_strdup(error->message);
    }
    return copy;
}

static void on_device_connect_done(GObject *source, GAsyncResult *res, gpointer user_data) {
    RowActionCtx *ctx = (RowActionCtx *)user_data;
    GError *error = NULL;
    GVariant *ret = g_dbus_connection_call_finish(G_DBUS_CONNECTION(source), res, &error);

    if (g_error_matches(error, G_IO_ERROR, G_IO_ERROR_CANCELLED)) {
        g_clear_error(&error);
        row_action_ctx_free(ctx);
        return;
    }

    BtGuiApp *app = ctx->app;
    g_hash_table_remove(app->busy_devices, ctx->device_path);

    if (ret) {
        g_variant_unref(ret);
        char *msg = g_strdup_printf("Connected to %s", ctx->device_name);
        set_status_banner(app, msg, "status-ok", 3000);
        bt_notify("Bluetooth Connected", msg, "bluetooth");
        g_free(msg);
    } else {
        char *err_txt = clean_dbus_error_msg(error);
        char *msg = g_strdup_printf("Connect failed (%s): %s", ctx->device_name, err_txt);
        set_status_banner(app, msg, "status-err", 5000);
        g_free(msg);
        g_free(err_txt);
    }
    g_clear_error(&error);
    rebuild_device_list(app);
    row_action_ctx_free(ctx);
}

static void on_device_disconnect_done(GObject *source, GAsyncResult *res, gpointer user_data) {
    RowActionCtx *ctx = (RowActionCtx *)user_data;
    GError *error = NULL;
    GVariant *ret = g_dbus_connection_call_finish(G_DBUS_CONNECTION(source), res, &error);

    if (g_error_matches(error, G_IO_ERROR, G_IO_ERROR_CANCELLED)) {
        g_clear_error(&error);
        row_action_ctx_free(ctx);
        return;
    }

    BtGuiApp *app = ctx->app;
    g_hash_table_remove(app->busy_devices, ctx->device_path);

    if (ret) {
        g_variant_unref(ret);
        char *msg = g_strdup_printf("Disconnected from %s", ctx->device_name);
        set_status_banner(app, msg, "status-ok", 2500);
        g_free(msg);
    } else {
        char *err_txt = clean_dbus_error_msg(error);
        char *msg = g_strdup_printf("Disconnect failed: %s", err_txt);
        set_status_banner(app, msg, "status-err", 4000);
        g_free(msg);
        g_free(err_txt);
    }
    g_clear_error(&error);
    rebuild_device_list(app);
    row_action_ctx_free(ctx);
}

static void on_set_trusted_done(GObject *source, GAsyncResult *res, gpointer user_data) {
    RowActionCtx *ctx = (RowActionCtx *)user_data;
    GError *error = NULL;
    GVariant *ret = g_dbus_connection_call_finish(G_DBUS_CONNECTION(source), res, &error);

    if (g_error_matches(error, G_IO_ERROR, G_IO_ERROR_CANCELLED)) {
        g_clear_error(&error);
        row_action_ctx_free(ctx);
        return;
    }

    BtGuiApp *app = ctx->app;
    g_hash_table_remove(app->busy_devices, ctx->device_path);

    if (ret) {
        g_variant_unref(ret);
        char *msg = g_strdup_printf("Paired & trusted %s", ctx->device_name);
        set_status_banner(app, msg, "status-ok", 3000);
        bt_notify("Bluetooth Paired", msg, "bluetooth");
        g_free(msg);
    } else {
        char *err_txt = clean_dbus_error_msg(error);
        char *msg = g_strdup_printf("Paired, but failed to trust %s: %s", ctx->device_name, err_txt);
        set_status_banner(app, msg, "status-err", 4500);
        g_free(msg);
        g_free(err_txt);
    }
    g_clear_error(&error);
    rebuild_device_list(app);
    row_action_ctx_free(ctx);
}

static void on_device_pair_done(GObject *source, GAsyncResult *res, gpointer user_data) {
    RowActionCtx *ctx = (RowActionCtx *)user_data;
    GError *error = NULL;
    GVariant *ret = g_dbus_connection_call_finish(G_DBUS_CONNECTION(source), res, &error);

    if (g_error_matches(error, G_IO_ERROR, G_IO_ERROR_CANCELLED)) {
        g_clear_error(&error);
        row_action_ctx_free(ctx);
        return;
    }

    BtGuiApp *app = ctx->app;
    if (ret) {
        g_variant_unref(ret);
        g_hash_table_insert(app->busy_devices, g_strdup(ctx->device_path), g_strdup("Trusting..."));
        g_dbus_connection_call(
            app->conn,
            BLUEZ_BUS_NAME,
            ctx->device_path,
            BLUEZ_IFACE_PROPERTIES,
            "Set",
            g_variant_new("(ssv)", BLUEZ_IFACE_DEVICE, "Trusted", g_variant_new_boolean(TRUE)),
            NULL,
            G_DBUS_CALL_FLAGS_NONE,
            5000,
            app->cancellable,
            on_set_trusted_done,
            ctx
        );
        return;
    }

    g_hash_table_remove(app->busy_devices, ctx->device_path);
    char *err_txt = clean_dbus_error_msg(error);
    char *msg = g_strdup_printf("Pairing failed (%s): %s", ctx->device_name, err_txt);
    set_status_banner(app, msg, "status-err", 5000);
    g_free(msg);
    g_free(err_txt);
    g_clear_error(&error);
    rebuild_device_list(app);
    row_action_ctx_free(ctx);
}

static void on_device_remove_done(GObject *source, GAsyncResult *res, gpointer user_data) {
    RowActionCtx *ctx = (RowActionCtx *)user_data;
    GError *error = NULL;
    GVariant *ret = g_dbus_connection_call_finish(G_DBUS_CONNECTION(source), res, &error);

    if (g_error_matches(error, G_IO_ERROR, G_IO_ERROR_CANCELLED)) {
        g_clear_error(&error);
        row_action_ctx_free(ctx);
        return;
    }

    BtGuiApp *app = ctx->app;
    g_hash_table_remove(app->busy_devices, ctx->device_path);

    if (ret) {
        g_variant_unref(ret);
        char *msg = g_strdup_printf("Forgot %s", ctx->device_name);
        set_status_banner(app, msg, "status-ok", 2500);
        g_free(msg);
    } else {
        char *err_txt = clean_dbus_error_msg(error);
        char *msg = g_strdup_printf("Remove failed: %s", err_txt);
        set_status_banner(app, msg, "status-err", 4000);
        g_free(msg);
        g_free(err_txt);
    }
    g_clear_error(&error);
    rebuild_device_list(app);
    row_action_ctx_free(ctx);
}

static BtDevice *find_device_by_path(BtGuiApp *app, const char *path) {
    if (!app || !app->state || !path) return NULL;
    for (GList *l = app->state->devices; l != NULL; l = l->next) {
        BtDevice *dev = (BtDevice *)l->data;
        if (g_strcmp0(dev->path, path) == 0) {
            return dev;
        }
    }
    return NULL;
}

static void on_btn_connect_clicked(GtkButton *btn, gpointer user_data) {
    BtGuiApp *app = (BtGuiApp *)user_data;
    const char *path = (const char *)g_object_get_data(G_OBJECT(btn), "device_path");
    BtDevice *dev = find_device_by_path(app, path);
    if (!app->conn || !dev) return;

    RowActionCtx *ctx = row_action_ctx_new(app, dev);
    g_hash_table_insert(app->busy_devices, g_strdup(dev->path), g_strdup("Connecting..."));
    char *msg = g_strdup_printf("Connecting to %s...", ctx->device_name);
    set_status_banner(app, msg, NULL, 0);
    g_free(msg);
    rebuild_device_list(app);

    g_dbus_connection_call(
        app->conn,
        BLUEZ_BUS_NAME,
        dev->path,
        BLUEZ_IFACE_DEVICE,
        "Connect",
        NULL,
        NULL,
        G_DBUS_CALL_FLAGS_NONE,
        20000,
        app->cancellable,
        on_device_connect_done,
        ctx
    );
}

static void on_btn_disconnect_clicked(GtkButton *btn, gpointer user_data) {
    BtGuiApp *app = (BtGuiApp *)user_data;
    const char *path = (const char *)g_object_get_data(G_OBJECT(btn), "device_path");
    BtDevice *dev = find_device_by_path(app, path);
    if (!app->conn || !dev) return;

    RowActionCtx *ctx = row_action_ctx_new(app, dev);
    g_hash_table_insert(app->busy_devices, g_strdup(dev->path), g_strdup("Disconnecting..."));
    char *msg = g_strdup_printf("Disconnecting %s...", ctx->device_name);
    set_status_banner(app, msg, NULL, 0);
    g_free(msg);
    rebuild_device_list(app);

    g_dbus_connection_call(
        app->conn,
        BLUEZ_BUS_NAME,
        dev->path,
        BLUEZ_IFACE_DEVICE,
        "Disconnect",
        NULL,
        NULL,
        G_DBUS_CALL_FLAGS_NONE,
        10000,
        app->cancellable,
        on_device_disconnect_done,
        ctx
    );
}

static void on_btn_pair_clicked(GtkButton *btn, gpointer user_data) {
    BtGuiApp *app = (BtGuiApp *)user_data;
    const char *path = (const char *)g_object_get_data(G_OBJECT(btn), "device_path");
    BtDevice *dev = find_device_by_path(app, path);
    if (!app->conn || !dev) return;

    RowActionCtx *ctx = row_action_ctx_new(app, dev);
    g_hash_table_insert(app->busy_devices, g_strdup(dev->path), g_strdup("Pairing..."));
    char *msg = g_strdup_printf("Pairing with %s...", ctx->device_name);
    set_status_banner(app, msg, NULL, 0);
    g_free(msg);
    rebuild_device_list(app);

    g_dbus_connection_call(
        app->conn,
        BLUEZ_BUS_NAME,
        dev->path,
        BLUEZ_IFACE_DEVICE,
        "Pair",
        NULL,
        NULL,
        G_DBUS_CALL_FLAGS_NONE,
        30000,
        app->cancellable,
        on_device_pair_done,
        ctx
    );
}

static void on_btn_forget_clicked(GtkButton *btn, gpointer user_data) {
    BtGuiApp *app = (BtGuiApp *)user_data;
    const char *path = (const char *)g_object_get_data(G_OBJECT(btn), "device_path");
    BtDevice *dev = find_device_by_path(app, path);
    if (!app->conn || !dev || !app->state->has_adapter) return;

    RowActionCtx *ctx = row_action_ctx_new(app, dev);
    g_hash_table_insert(app->busy_devices, g_strdup(dev->path), g_strdup("Removing..."));
    char *msg = g_strdup_printf("Removing %s...", ctx->device_name);
    set_status_banner(app, msg, NULL, 0);
    g_free(msg);
    rebuild_device_list(app);

    g_dbus_connection_call(
        app->conn,
        BLUEZ_BUS_NAME,
        app->state->adapter.path,
        BLUEZ_IFACE_ADAPTER,
        "RemoveDevice",
        g_variant_new("(o)", dev->path),
        NULL,
        G_DBUS_CALL_FLAGS_NONE,
        5000,
        app->cancellable,
        on_device_remove_done,
        ctx
    );
}

/* -------------------------------------------------------------------------
 * Adapter Power & Discovery Controls (Non-Blocking)
 * ------------------------------------------------------------------------- */
typedef struct {
    BtGuiApp *app;
    gboolean target_powered;
} PowerSetCtx;

static gboolean on_power_retry_timeout(gpointer user_data) {
    BtGuiApp *app = (BtGuiApp *)user_data;
    app->power_timer_id = 0;

    if (app->is_quitting || app->destroying) return G_SOURCE_REMOVE;

    if (!app->state->has_adapter) {
        bt_query_system_state(app->conn, app->state);
    }

    if (app->state->has_adapter) {
        trigger_async_power_set(app, TRUE);
    } else if (++app->power_retry_count < 12) {
        app->power_timer_id = g_timeout_add(150, on_power_retry_timeout, app);
    } else {
        app->power_busy = FALSE;
        app->pending_power_on = FALSE;
        set_status_banner(app, "RFKill unblocked, but no Bluetooth adapter appeared", "status-err", 4500);
        update_header_ui(app);
    }
    return G_SOURCE_REMOVE;
}

static void on_power_set_done(GObject *source, GAsyncResult *res, gpointer user_data) {
    PowerSetCtx *ctx = (PowerSetCtx *)user_data;
    GError *error = NULL;
    GVariant *ret = g_dbus_connection_call_finish(G_DBUS_CONNECTION(source), res, &error);

    if (g_error_matches(error, G_IO_ERROR, G_IO_ERROR_CANCELLED)) {
        g_clear_error(&error);
        g_free(ctx);
        return;
    }

    BtGuiApp *app = ctx->app;
    gboolean target = ctx->target_powered;
    g_free(ctx);

    if (ret) {
        g_variant_unref(ret);
        app->power_busy = FALSE;
        app->pending_power_on = FALSE;

        if (target) {
            app->state->adapter.powered = TRUE;
            app->state->rfkill_blocked = FALSE;
            set_status_banner(app, "Bluetooth enabled", "status-ok", 2500);
            bt_notify("Bluetooth Enabled", "Radio hardware powered on", "bluetooth");
        } else {
            app->state->adapter.powered = FALSE;
            app->state->adapter.discovering = FALSE;
            bt_rfkill_set_blocked(TRUE);
            app->state->rfkill_blocked = TRUE;
            set_status_banner(app, "Bluetooth powered off", NULL, 2500);
            bt_notify("Bluetooth Disabled", "Radio hardware powered off to conserve battery", "bluetooth-disabled");
        }
        g_clear_error(&error);
        update_header_ui(app);
        rebuild_device_list(app);
        return;
    }

    if (target && error && strstr(error->message, "Error.Busy") && app->power_retry_count < 8) {
        g_clear_error(&error);
        app->power_retry_count++;
        if (app->power_timer_id != 0) g_source_remove(app->power_timer_id);
        app->power_timer_id = g_timeout_add(250, on_power_retry_timeout, app);
        return;
    }

    app->power_busy = FALSE;
    app->pending_power_on = FALSE;

    if (!target) {
        /* Still ensure rfkill is blocked if user requested power off */
        bt_rfkill_set_blocked(TRUE);
        app->state->rfkill_blocked = TRUE;
        app->state->adapter.powered = FALSE;
        set_status_banner(app, "Bluetooth radio blocked", NULL, 2500);
    } else {
        char *err_txt = clean_dbus_error_msg(error);
        char *msg = g_strdup_printf("Power on failed: %s", err_txt);
        set_status_banner(app, msg, "status-err", 4500);
        g_free(msg);
        g_free(err_txt);
    }
    g_clear_error(&error);
    update_header_ui(app);
    rebuild_device_list(app);
}

static void trigger_async_power_set(BtGuiApp *app, gboolean powered) {
    if (!app->conn || !app->state->has_adapter) return;

    PowerSetCtx *ctx = g_new0(PowerSetCtx, 1);
    ctx->app = app;
    ctx->target_powered = powered;

    g_dbus_connection_call(
        app->conn,
        BLUEZ_BUS_NAME,
        app->state->adapter.path,
        BLUEZ_IFACE_PROPERTIES,
        "Set",
        g_variant_new("(ssv)", BLUEZ_IFACE_ADAPTER, "Powered", g_variant_new_boolean(powered)),
        NULL,
        G_DBUS_CALL_FLAGS_NONE,
        4000,
        app->cancellable,
        on_power_set_done,
        ctx
    );
}

static void on_power_btn_clicked(GtkButton *btn, gpointer user_data) {
    (void)btn;
    BtGuiApp *app = (BtGuiApp *)user_data;
    if (!app->conn || app->power_busy) return;

    gboolean is_on = (app->state->has_adapter && app->state->adapter.powered && !app->state->rfkill_blocked);
    app->power_busy = TRUE;
    app->power_retry_count = 0;
    update_header_ui(app);

    if (is_on) {
        app->pending_power_on = FALSE;
        set_status_banner(app, "Powering off Bluetooth...", NULL, 0);
        if (app->state->has_adapter && app->state->adapter.discovering) {
            bt_adapter_stop_discovery(app->conn, app->state->adapter.path);
            app->state->adapter.discovering = FALSE;
        }
        trigger_async_power_set(app, FALSE);
    } else {
        app->pending_power_on = TRUE;
        set_status_banner(app, "Enabling Bluetooth radio...", NULL, 0);
        if (bt_is_rfkill_blocked()) {
            bt_rfkill_set_blocked(FALSE);
            app->state->rfkill_blocked = FALSE;
            if (app->power_timer_id != 0) g_source_remove(app->power_timer_id);
            /* Allow ACPI / BlueZ 600ms to bring up hci0 cleanly, or InterfacesAdded triggers earlier */
            app->power_timer_id = g_timeout_add(600, on_power_retry_timeout, app);
        } else if (app->state->has_adapter) {
            trigger_async_power_set(app, TRUE);
        } else {
            if (app->power_timer_id != 0) g_source_remove(app->power_timer_id);
            app->power_timer_id = g_timeout_add(200, on_power_retry_timeout, app);
        }
    }
}

static void on_discovery_call_done(GObject *source, GAsyncResult *res, gpointer user_data) {
    BtGuiApp *app = (BtGuiApp *)user_data;
    GError *error = NULL;
    GVariant *ret = g_dbus_connection_call_finish(G_DBUS_CONNECTION(source), res, &error);

    if (g_error_matches(error, G_IO_ERROR, G_IO_ERROR_CANCELLED)) {
        g_clear_error(&error);
        return;
    }

    if (ret) {
        g_variant_unref(ret);
    } else {
        char *err_txt = clean_dbus_error_msg(error);
        char *msg = g_strdup_printf("Discovery error: %s", err_txt);
        set_status_banner(app, msg, "status-err", 4000);
        g_free(msg);
        g_free(err_txt);
    }
    g_clear_error(&error);
    update_header_ui(app);
}

static void on_scan_btn_clicked(GtkButton *btn, gpointer user_data) {
    (void)btn;
    BtGuiApp *app = (BtGuiApp *)user_data;
    if (!app->conn || !app->state->has_adapter || !app->state->adapter.powered) return;

    gboolean discovering = app->state->adapter.discovering;
    const char *method = discovering ? "StopDiscovery" : "StartDiscovery";

    if (!discovering) {
        set_status_banner(app, "Scanning for nearby Bluetooth devices...", NULL, 3000);
    } else {
        set_status_banner(app, "Stopped device discovery", NULL, 2000);
    }

    g_dbus_connection_call(
        app->conn,
        BLUEZ_BUS_NAME,
        app->state->adapter.path,
        BLUEZ_IFACE_ADAPTER,
        method,
        NULL,
        NULL,
        G_DBUS_CALL_FLAGS_NONE,
        4000,
        app->cancellable,
        on_discovery_call_done,
        app
    );
}

/* -------------------------------------------------------------------------
 * UI Rendering & Updates
 * ------------------------------------------------------------------------- */
static void update_header_ui(BtGuiApp *app) {
    if (!app || !app->window) return;

    gboolean powered = (app->state->has_adapter && app->state->adapter.powered && !app->state->rfkill_blocked);
    gboolean discovering = (powered && app->state->adapter.discovering);

    GtkStyleContext *icon_ctx = gtk_widget_get_style_context(app->header_icon);
    gtk_style_context_remove_class(icon_ctx, "header-icon-connected");
    gtk_style_context_remove_class(icon_ctx, "header-icon-off");

    if (!powered) {
        gtk_label_set_text(GTK_LABEL(app->header_icon), "󰂲");
        gtk_style_context_add_class(icon_ctx, "header-icon-off");
        if (app->state->rfkill_blocked) {
            gtk_label_set_text(GTK_LABEL(app->header_status), "Radio Off (RFKill blocked)");
        } else if (!app->state->has_adapter) {
            gtk_label_set_text(GTK_LABEL(app->header_status), "No adapter detected");
        } else {
            gtk_label_set_text(GTK_LABEL(app->header_status), "Powered Off");
        }
    } else {
        gtk_label_set_text(GTK_LABEL(app->header_icon), "󰂯");
        if (app->state->connected_count > 0) {
            gtk_style_context_add_class(icon_ctx, "header-icon-connected");
            char *st = g_strdup_printf("%s · %d connected",
                                       discovering ? "Scanning" : "On",
                                       app->state->connected_count);
            gtk_label_set_text(GTK_LABEL(app->header_status), st);
            g_free(st);
        } else {
            gtk_label_set_text(GTK_LABEL(app->header_status),
                               discovering ? "On · Scanning..." : "On · Idle");
        }
    }

    /* Power button */
    GtkStyleContext *pwr_ctx = gtk_widget_get_style_context(app->power_btn);
    gtk_style_context_remove_class(pwr_ctx, "btn-power-on");
    gtk_style_context_remove_class(pwr_ctx, "btn-power-off");
    gtk_style_context_add_class(pwr_ctx, powered ? "btn-power-on" : "btn-power-off");
    gtk_button_set_label(GTK_BUTTON(app->power_btn), powered ? "⏻ ON" : "⏻ OFF");
    gtk_widget_set_sensitive(app->power_btn, !app->power_busy);

    /* Scan button */
    GtkStyleContext *scan_ctx = gtk_widget_get_style_context(app->scan_btn);
    gtk_style_context_remove_class(scan_ctx, "btn-scan-active");
    if (discovering) {
        gtk_style_context_add_class(scan_ctx, "btn-scan-active");
        gtk_button_set_label(GTK_BUTTON(app->scan_btn), "󰑐 Stop");
    } else {
        gtk_button_set_label(GTK_BUTTON(app->scan_btn), "󰍉 Scan");
    }
    gtk_widget_set_sensitive(app->scan_btn, powered && !app->power_busy);
}

static char *format_device_subtitle(const BtDevice *dev, const char *busy_label) {
    GString *sub = g_string_new("");

    if (busy_label) {
        g_string_append_printf(sub, "%s", busy_label);
    } else if (dev->connected) {
        g_string_append(sub, "Connected");
        if (dev->has_battery) {
            g_string_append_printf(sub, " · 󰁹 %u%%", (unsigned int)dev->battery_percentage);
        }
    } else if (dev->paired) {
        g_string_append(sub, "Paired");
    } else {
        g_string_append(sub, "Available");
    }

    if (dev->address && *dev->address) {
        g_string_append_printf(sub, " · %s", dev->address);
    }
    if (!dev->connected && dev->has_rssi) {
        g_string_append_printf(sub, " · %d dBm", (int)dev->rssi);
    }

    return g_string_free(sub, FALSE);
}

static void update_existing_row_subtitle(BtGuiApp *app, const BtDevice *dev) {
    if (!app || !app->row_by_path || !dev || !dev->path) return;
    GtkWidget *row = g_hash_table_lookup(app->row_by_path, dev->path);
    if (!row) return;

    GtkWidget *sub_lbl = g_object_get_data(G_OBJECT(row), "subtitle_label");
    if (!sub_lbl) return;

    const char *busy_label = g_hash_table_lookup(app->busy_devices, dev->path);
    char *sub_text = format_device_subtitle(dev, busy_label);
    gtk_label_set_text(GTK_LABEL(sub_lbl), sub_text);
    g_free(sub_text);
}

static void clear_listbox_child(GtkWidget *child, gpointer user_data) {
    GtkContainer *container = GTK_CONTAINER(user_data);
    gtk_container_remove(container, child);
}

static void add_empty_state_row(BtGuiApp *app, const char *icon, const char *title, const char *hint) {
    GtkWidget *row = gtk_list_box_row_new();
    gtk_list_box_row_set_selectable(GTK_LIST_BOX_ROW(row), FALSE);
    gtk_list_box_row_set_activatable(GTK_LIST_BOX_ROW(row), FALSE);

    GtkWidget *vbox = gtk_box_new(GTK_ORIENTATION_VERTICAL, 6);
    gtk_widget_set_halign(vbox, GTK_ALIGN_CENTER);
    gtk_style_context_add_class(gtk_widget_get_style_context(vbox), "empty-box");

    GtkWidget *ic_lbl = gtk_label_new(icon);
    gtk_style_context_add_class(gtk_widget_get_style_context(ic_lbl), "empty-icon");
    gtk_box_pack_start(GTK_BOX(vbox), ic_lbl, FALSE, FALSE, 0);

    GtkWidget *t_lbl = gtk_label_new(title);
    gtk_style_context_add_class(gtk_widget_get_style_context(t_lbl), "empty-title");
    gtk_box_pack_start(GTK_BOX(vbox), t_lbl, FALSE, FALSE, 0);

    GtkWidget *h_lbl = gtk_label_new(hint);
    gtk_style_context_add_class(gtk_widget_get_style_context(h_lbl), "empty-hint");
    gtk_box_pack_start(GTK_BOX(vbox), h_lbl, FALSE, FALSE, 0);

    gtk_container_add(GTK_CONTAINER(row), vbox);
    gtk_list_box_insert(GTK_LIST_BOX(app->device_list), row, -1);
}

static void rebuild_device_list(BtGuiApp *app) {
    if (!app || !app->device_list || app->destroying) return;

    g_hash_table_remove_all(app->row_by_path);
    gtk_container_foreach(GTK_CONTAINER(app->device_list), clear_listbox_child, app->device_list);

    gboolean powered = (app->state->has_adapter && app->state->adapter.powered && !app->state->rfkill_blocked);
    if (!powered) {
        add_empty_state_row(app, "󰂲", "Bluetooth is Off", "Click Power ON to enable the radio");
        gtk_widget_show_all(app->device_list);
        return;
    }

    if (!app->state->devices) {
        add_empty_state_row(app, "󰂯", "No Devices Found", "Click Scan to discover nearby devices");
        gtk_widget_show_all(app->device_list);
        return;
    }

    GList *sorted = g_list_copy(app->state->devices);
    sorted = g_list_sort(sorted, compare_devices_cb);

    for (GList *l = sorted; l != NULL; l = l->next) {
        BtDevice *dev = (BtDevice *)l->data;
        const char *busy_label = g_hash_table_lookup(app->busy_devices, dev->path);
        gboolean is_busy = (busy_label != NULL);

        GtkWidget *row = gtk_list_box_row_new();
        gtk_list_box_row_set_selectable(GTK_LIST_BOX_ROW(row), FALSE);
        gtk_list_box_row_set_activatable(GTK_LIST_BOX_ROW(row), FALSE);

        GtkWidget *card = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 10);
        gtk_style_context_add_class(gtk_widget_get_style_context(card), "device-card");
        if (dev->connected) {
            gtk_style_context_add_class(gtk_widget_get_style_context(card), "device-card-connected");
        }

        /* Left type glyph */
        GtkWidget *icon_lbl = gtk_label_new(bt_gui_device_icon_glyph(dev->icon));
        gtk_style_context_add_class(gtk_widget_get_style_context(icon_lbl), "dev-icon");
        if (dev->connected) {
            gtk_style_context_add_class(gtk_widget_get_style_context(icon_lbl), "dev-icon-connected");
        } else if (!dev->paired) {
            gtk_style_context_add_class(gtk_widget_get_style_context(icon_lbl), "dev-icon-discovered");
        }
        gtk_box_pack_start(GTK_BOX(card), icon_lbl, FALSE, FALSE, 0);

        /* Middle info */
        GtkWidget *info_box = gtk_box_new(GTK_ORIENTATION_VERTICAL, 2);
        gtk_widget_set_valign(info_box, GTK_ALIGN_CENTER);

        GtkWidget *name_lbl = gtk_label_new(device_display_name(dev));
        gtk_label_set_xalign(GTK_LABEL(name_lbl), 0.0);
        gtk_label_set_ellipsize(GTK_LABEL(name_lbl), PANGO_ELLIPSIZE_END);
        gtk_style_context_add_class(gtk_widget_get_style_context(name_lbl), "dev-name");
        if (dev->connected) {
            gtk_style_context_add_class(gtk_widget_get_style_context(name_lbl), "dev-name-connected");
        }
        gtk_box_pack_start(GTK_BOX(info_box), name_lbl, FALSE, FALSE, 0);

        char *sub_text = format_device_subtitle(dev, busy_label);
        GtkWidget *sub_lbl = gtk_label_new(sub_text);
        g_free(sub_text);
        gtk_label_set_xalign(GTK_LABEL(sub_lbl), 0.0);
        gtk_label_set_ellipsize(GTK_LABEL(sub_lbl), PANGO_ELLIPSIZE_END);
        gtk_style_context_add_class(gtk_widget_get_style_context(sub_lbl), "dev-sub");
        gtk_box_pack_start(GTK_BOX(info_box), sub_lbl, FALSE, FALSE, 0);

        gtk_box_pack_start(GTK_BOX(card), info_box, TRUE, TRUE, 0);

        /* Right action buttons */
        GtkWidget *act_box = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 5);
        gtk_widget_set_valign(act_box, GTK_ALIGN_CENTER);

        if (dev->connected) {
            GtkWidget *disc_btn = gtk_button_new_with_label("Disconnect");
            gtk_style_context_add_class(gtk_widget_get_style_context(disc_btn), "act-btn");
            gtk_style_context_add_class(gtk_widget_get_style_context(disc_btn), "act-btn-disconnect");
            g_object_set_data_full(G_OBJECT(disc_btn), "device_path", g_strdup(dev->path), g_free);
            g_signal_connect(disc_btn, "clicked", G_CALLBACK(on_btn_disconnect_clicked), app);
            gtk_widget_set_sensitive(disc_btn, !is_busy);
            gtk_box_pack_start(GTK_BOX(act_box), disc_btn, FALSE, FALSE, 0);
        } else if (dev->paired) {
            GtkWidget *conn_btn = gtk_button_new_with_label("Connect");
            gtk_style_context_add_class(gtk_widget_get_style_context(conn_btn), "act-btn");
            gtk_style_context_add_class(gtk_widget_get_style_context(conn_btn), "act-btn-connect");
            g_object_set_data_full(G_OBJECT(conn_btn), "device_path", g_strdup(dev->path), g_free);
            g_signal_connect(conn_btn, "clicked", G_CALLBACK(on_btn_connect_clicked), app);
            gtk_widget_set_sensitive(conn_btn, !is_busy);
            gtk_box_pack_start(GTK_BOX(act_box), conn_btn, FALSE, FALSE, 0);
        } else {
            GtkWidget *pair_btn = gtk_button_new_with_label("Pair");
            gtk_style_context_add_class(gtk_widget_get_style_context(pair_btn), "act-btn");
            gtk_style_context_add_class(gtk_widget_get_style_context(pair_btn), "act-btn-connect");
            g_object_set_data_full(G_OBJECT(pair_btn), "device_path", g_strdup(dev->path), g_free);
            g_signal_connect(pair_btn, "clicked", G_CALLBACK(on_btn_pair_clicked), app);
            gtk_widget_set_sensitive(pair_btn, !is_busy);
            gtk_box_pack_start(GTK_BOX(act_box), pair_btn, FALSE, FALSE, 0);
        }

        if (dev->paired || dev->connected) {
            GtkWidget *fgt_btn = gtk_button_new_with_label("󰆴");
            gtk_widget_set_tooltip_text(fgt_btn, "Forget device");
            gtk_style_context_add_class(gtk_widget_get_style_context(fgt_btn), "act-btn");
            gtk_style_context_add_class(gtk_widget_get_style_context(fgt_btn), "act-btn-forget");
            g_object_set_data_full(G_OBJECT(fgt_btn), "device_path", g_strdup(dev->path), g_free);
            g_signal_connect(fgt_btn, "clicked", G_CALLBACK(on_btn_forget_clicked), app);
            gtk_widget_set_sensitive(fgt_btn, !is_busy);
            gtk_box_pack_start(GTK_BOX(act_box), fgt_btn, FALSE, FALSE, 0);
        }

        gtk_box_pack_end(GTK_BOX(card), act_box, FALSE, FALSE, 0);
        gtk_container_add(GTK_CONTAINER(row), card);

        g_object_set_data(G_OBJECT(row), "subtitle_label", sub_lbl);
        g_object_set_data(G_OBJECT(row), "bt_device", dev);
        g_hash_table_insert(app->row_by_path, g_strdup(dev->path), row);

        gtk_list_box_insert(GTK_LIST_BOX(app->device_list), row, -1);
    }

    g_list_free(sorted);
    gtk_widget_show_all(app->device_list);
}

/* -------------------------------------------------------------------------
 * Zero-Polling D-Bus Signal Handlers
 * ------------------------------------------------------------------------- */
static void recalc_connected_count(BtSystemState *state) {
    int cnt = 0;
    for (GList *l = state->devices; l != NULL; l = l->next) {
        BtDevice *dev = (BtDevice *)l->data;
        if (dev->connected) cnt++;
    }
    state->connected_count = cnt;
}

static void apply_device_props(BtDevice *dev, GVariant *props_dict, gboolean *structural_change, gboolean *minor_change) {
    GVariantIter iter;
    g_variant_iter_init(&iter, props_dict);
    const gchar *key;
    GVariant *val;

    while (g_variant_iter_next(&iter, "{&sv}", &key, &val)) {
        if (g_strcmp0(key, "Address") == 0) {
            g_free(dev->address);
            dev->address = g_strdup(g_variant_get_string(val, NULL));
            *structural_change = TRUE;
        } else if (g_strcmp0(key, "Name") == 0) {
            g_free(dev->name);
            dev->name = g_strdup(g_variant_get_string(val, NULL));
            *structural_change = TRUE;
        } else if (g_strcmp0(key, "Alias") == 0) {
            g_free(dev->alias);
            dev->alias = g_strdup(g_variant_get_string(val, NULL));
            *structural_change = TRUE;
        } else if (g_strcmp0(key, "Icon") == 0) {
            g_free(dev->icon);
            dev->icon = g_strdup(g_variant_get_string(val, NULL));
            *structural_change = TRUE;
        } else if (g_strcmp0(key, "Paired") == 0) {
            dev->paired = g_variant_get_boolean(val);
            *structural_change = TRUE;
        } else if (g_strcmp0(key, "Connected") == 0) {
            dev->connected = g_variant_get_boolean(val);
            *structural_change = TRUE;
        } else if (g_strcmp0(key, "Trusted") == 0) {
            dev->trusted = g_variant_get_boolean(val);
        } else if (g_strcmp0(key, "RSSI") == 0) {
            dev->has_rssi = TRUE;
            dev->rssi = g_variant_get_int16(val);
            *minor_change = TRUE;
        }
        g_variant_unref(val);
    }
}

static void on_dbus_properties_changed(GDBusConnection *conn,
                                       const gchar *sender_name,
                                       const gchar *object_path,
                                       const gchar *interface_name,
                                       const gchar *signal_name,
                                       GVariant *parameters,
                                       gpointer user_data) {
    (void)conn;
    (void)sender_name;
    (void)interface_name;
    (void)signal_name;
    BtGuiApp *app = (BtGuiApp *)user_data;
    if (!app || app->destroying || app->is_quitting) return;

    const gchar *iface = NULL;
    GVariant *changed_props = NULL;
    GVariant *invalidated_props = NULL;
    g_variant_get(parameters, "(&s@a{sv}@as)", &iface, &changed_props, &invalidated_props);

    if (g_strcmp0(iface, BLUEZ_IFACE_ADAPTER) == 0) {
        if (app->state->has_adapter && g_strcmp0(object_path, app->state->adapter.path) == 0) {
            gboolean power_changed = FALSE;
            GVariantIter iter;
            g_variant_iter_init(&iter, changed_props);
            const gchar *key;
            GVariant *val;
            while (g_variant_iter_next(&iter, "{&sv}", &key, &val)) {
                if (g_strcmp0(key, "Powered") == 0) {
                    app->state->adapter.powered = g_variant_get_boolean(val);
                    app->state->rfkill_blocked = bt_is_rfkill_blocked();
                    power_changed = TRUE;
                } else if (g_strcmp0(key, "Discovering") == 0) {
                    app->state->adapter.discovering = g_variant_get_boolean(val);
                } else if (g_strcmp0(key, "Name") == 0) {
                    g_free(app->state->adapter.name);
                    app->state->adapter.name = g_strdup(g_variant_get_string(val, NULL));
                } else if (g_strcmp0(key, "Alias") == 0) {
                    g_free(app->state->adapter.alias);
                    app->state->adapter.alias = g_strdup(g_variant_get_string(val, NULL));
                }
                g_variant_unref(val);
            }
            update_header_ui(app);
            if (power_changed) {
                rebuild_device_list(app);
            }
        }
    } else if (g_strcmp0(iface, BLUEZ_IFACE_DEVICE) == 0) {
        BtDevice *dev = find_device_by_path(app, object_path);
        if (dev) {
            gboolean structural = FALSE;
            gboolean minor = FALSE;
            apply_device_props(dev, changed_props, &structural, &minor);
            if (structural) {
                recalc_connected_count(app->state);
                update_header_ui(app);
                rebuild_device_list(app);
            } else if (minor) {
                update_existing_row_subtitle(app, dev);
            }
        }
    } else if (g_strcmp0(iface, BLUEZ_IFACE_BATTERY) == 0) {
        BtDevice *dev = find_device_by_path(app, object_path);
        if (dev) {
            GVariantIter iter;
            g_variant_iter_init(&iter, changed_props);
            const gchar *key;
            GVariant *val;
            while (g_variant_iter_next(&iter, "{&sv}", &key, &val)) {
                if (g_strcmp0(key, "Percentage") == 0) {
                    dev->has_battery = TRUE;
                    dev->battery_percentage = g_variant_get_byte(val);
                    update_existing_row_subtitle(app, dev);
                }
                g_variant_unref(val);
            }
        }
    }

    g_variant_unref(changed_props);
    g_variant_unref(invalidated_props);
}

static void on_dbus_interfaces_added(GDBusConnection *conn,
                                     const gchar *sender_name,
                                     const gchar *object_path,
                                     const gchar *interface_name,
                                     const gchar *signal_name,
                                     GVariant *parameters,
                                     gpointer user_data) {
    (void)conn;
    (void)sender_name;
    (void)object_path;
    (void)interface_name;
    (void)signal_name;
    BtGuiApp *app = (BtGuiApp *)user_data;
    if (!app || app->destroying || app->is_quitting) return;

    const gchar *added_path = NULL;
    GVariant *ifaces_dict = NULL;
    g_variant_get(parameters, "(&o@a{sa{sv}})", &added_path, &ifaces_dict);

    GVariantIter ifaces_iter;
    g_variant_iter_init(&ifaces_iter, ifaces_dict);
    const gchar *iface;
    GVariant *props_dict;

    gboolean need_rebuild = FALSE;
    gboolean need_header = FALSE;
    BtDevice *added_or_existing = find_device_by_path(app, added_path);
    gboolean has_battery = FALSE;
    guint8 battery_pct = 0;

    while (g_variant_iter_next(&ifaces_iter, "{&s@a{sv}}", &iface, &props_dict)) {
        if (g_strcmp0(iface, BLUEZ_IFACE_ADAPTER) == 0 && !app->state->has_adapter) {
            app->state->has_adapter = TRUE;
            app->state->adapter.path = g_strdup(added_path);
            app->state->rfkill_blocked = bt_is_rfkill_blocked();

            GVariantIter piter;
            g_variant_iter_init(&piter, props_dict);
            const gchar *key;
            GVariant *val;
            while (g_variant_iter_next(&piter, "{&sv}", &key, &val)) {
                if (g_strcmp0(key, "Powered") == 0) {
                    app->state->adapter.powered = g_variant_get_boolean(val);
                } else if (g_strcmp0(key, "Discovering") == 0) {
                    app->state->adapter.discovering = g_variant_get_boolean(val);
                } else if (g_strcmp0(key, "Name") == 0) {
                    app->state->adapter.name = g_strdup(g_variant_get_string(val, NULL));
                } else if (g_strcmp0(key, "Alias") == 0) {
                    app->state->adapter.alias = g_strdup(g_variant_get_string(val, NULL));
                } else if (g_strcmp0(key, "Address") == 0) {
                    app->state->adapter.address = g_strdup(g_variant_get_string(val, NULL));
                }
                g_variant_unref(val);
            }
            need_header = TRUE;
            need_rebuild = TRUE;
        } else if (g_strcmp0(iface, BLUEZ_IFACE_DEVICE) == 0) {
            if (!added_or_existing) {
                added_or_existing = g_new0(BtDevice, 1);
                added_or_existing->path = g_strdup(added_path);
                app->state->devices = g_list_append(app->state->devices, added_or_existing);
            }
            gboolean structural = FALSE;
            gboolean minor = FALSE;
            apply_device_props(added_or_existing, props_dict, &structural, &minor);
            need_rebuild = TRUE;
            need_header = TRUE;
        } else if (g_strcmp0(iface, BLUEZ_IFACE_BATTERY) == 0) {
            GVariantIter piter;
            g_variant_iter_init(&piter, props_dict);
            const gchar *key;
            GVariant *val;
            while (g_variant_iter_next(&piter, "{&sv}", &key, &val)) {
                if (g_strcmp0(key, "Percentage") == 0) {
                    has_battery = TRUE;
                    battery_pct = g_variant_get_byte(val);
                }
                g_variant_unref(val);
            }
        }
        g_variant_unref(props_dict);
    }

    if (added_or_existing && has_battery) {
        added_or_existing->has_battery = TRUE;
        added_or_existing->battery_percentage = battery_pct;
        if (!need_rebuild) {
            update_existing_row_subtitle(app, added_or_existing);
        }
    }

    g_variant_unref(ifaces_dict);

    if (need_header) {
        recalc_connected_count(app->state);
        update_header_ui(app);
    }
    if (need_rebuild) {
        rebuild_device_list(app);
    }
}

static void free_single_device(BtDevice *dev) {
    if (!dev) return;
    g_free(dev->path);
    g_free(dev->address);
    g_free(dev->name);
    g_free(dev->alias);
    g_free(dev->icon);
    g_free(dev);
}

static void on_dbus_interfaces_removed(GDBusConnection *conn,
                                       const gchar *sender_name,
                                       const gchar *object_path,
                                       const gchar *interface_name,
                                       const gchar *signal_name,
                                       GVariant *parameters,
                                       gpointer user_data) {
    (void)conn;
    (void)sender_name;
    (void)object_path;
    (void)interface_name;
    (void)signal_name;
    BtGuiApp *app = (BtGuiApp *)user_data;
    if (!app || app->destroying || app->is_quitting) return;

    const gchar *removed_path = NULL;
    GVariant *ifaces_array = NULL;
    g_variant_get(parameters, "(&o@as)", &removed_path, &ifaces_array);

    GVariantIter iter;
    g_variant_iter_init(&iter, ifaces_array);
    const gchar *iface;
    gboolean need_rebuild = FALSE;
    gboolean need_header = FALSE;

    while (g_variant_iter_next(&iter, "&s", &iface)) {
        if (g_strcmp0(iface, BLUEZ_IFACE_ADAPTER) == 0) {
            if (app->state->has_adapter && g_strcmp0(removed_path, app->state->adapter.path) == 0) {
                g_free(app->state->adapter.path);
                g_free(app->state->adapter.name);
                g_free(app->state->adapter.alias);
                g_free(app->state->adapter.address);
                memset(&app->state->adapter, 0, sizeof(BtAdapter));
                app->state->has_adapter = FALSE;
                app->state->rfkill_blocked = bt_is_rfkill_blocked();
                need_header = TRUE;
                need_rebuild = TRUE;
            }
        } else if (g_strcmp0(iface, BLUEZ_IFACE_DEVICE) == 0) {
            BtDevice *dev = find_device_by_path(app, removed_path);
            if (dev) {
                app->state->devices = g_list_remove(app->state->devices, dev);
                free_single_device(dev);
                need_header = TRUE;
                need_rebuild = TRUE;
            }
        } else if (g_strcmp0(iface, BLUEZ_IFACE_BATTERY) == 0) {
            BtDevice *dev = find_device_by_path(app, removed_path);
            if (dev) {
                dev->has_battery = FALSE;
                dev->battery_percentage = 0;
                update_existing_row_subtitle(app, dev);
            }
        }
    }

    g_variant_unref(ifaces_array);

    if (need_header) {
        recalc_connected_count(app->state);
        update_header_ui(app);
    }
    if (need_rebuild) {
        rebuild_device_list(app);
    }
}

/* -------------------------------------------------------------------------
 * GUI Lifecycle (Public for both cmd_gui and Headless Unit Tests)
 * ------------------------------------------------------------------------- */
BtGuiApp *bt_gui_app_new(GDBusConnection *conn, gboolean show_window) {
    BtGuiApp *app = g_new0(BtGuiApp, 1);
    app->conn = conn ? g_object_ref(conn) : NULL;
    app->cancellable = g_cancellable_new();
    app->state = bt_system_state_new();
    app->busy_devices = g_hash_table_new_full(g_str_hash, g_str_equal, g_free, g_free);
    app->row_by_path = g_hash_table_new_full(g_str_hash, g_str_equal, g_free, NULL);
    app->anim_ease = 1.0;

    if (app->conn) {
        app->sub_props = g_dbus_connection_signal_subscribe(
            app->conn,
            BLUEZ_BUS_NAME,
            BLUEZ_IFACE_PROPERTIES,
            "PropertiesChanged",
            NULL,
            NULL,
            G_DBUS_SIGNAL_FLAGS_NONE,
            on_dbus_properties_changed,
            app,
            NULL
        );
        app->sub_added = g_dbus_connection_signal_subscribe(
            app->conn,
            BLUEZ_BUS_NAME,
            BLUEZ_IFACE_OBJ_MANAGER,
            "InterfacesAdded",
            NULL,
            NULL,
            G_DBUS_SIGNAL_FLAGS_NONE,
            on_dbus_interfaces_added,
            app,
            NULL
        );
        app->sub_removed = g_dbus_connection_signal_subscribe(
            app->conn,
            BLUEZ_BUS_NAME,
            BLUEZ_IFACE_OBJ_MANAGER,
            "InterfacesRemoved",
            NULL,
            NULL,
            G_DBUS_SIGNAL_FLAGS_NONE,
            on_dbus_interfaces_removed,
            app,
            NULL
        );
        bt_query_system_state(app->conn, app->state);
    } else {
        app->state->rfkill_blocked = bt_is_rfkill_blocked();
    }

    load_css(app);

    app->window = gtk_window_new(GTK_WINDOW_TOPLEVEL);
    gtk_window_set_title(GTK_WINDOW(app->window), "sys-bt");
    g_set_prgname("sys-bt-ui");
    gtk_window_set_role(GTK_WINDOW(app->window), "sys-bt-ui");
    gtk_window_set_decorated(GTK_WINDOW(app->window), FALSE);
    gtk_window_set_position(GTK_WINDOW(app->window), GTK_WIN_POS_NONE);
    gtk_window_set_default_size(GTK_WINDOW(app->window), GUI_WIDTH, GUI_HEIGHT);
    gtk_widget_set_size_request(app->window, GUI_WIDTH, GUI_HEIGHT);
    gtk_window_set_skip_taskbar_hint(GTK_WINDOW(app->window), TRUE);
    gtk_window_set_skip_pager_hint(GTK_WINDOW(app->window), TRUE);
    gtk_window_set_type_hint(GTK_WINDOW(app->window), GDK_WINDOW_TYPE_HINT_DIALOG);
    gtk_window_set_keep_above(GTK_WINDOW(app->window), TRUE);

    GdkScreen *screen = gtk_widget_get_screen(app->window);
    if (screen) {
        GdkVisual *visual = gdk_screen_get_rgba_visual(screen);
        if (visual && gdk_screen_is_composited(screen)) {
            gtk_widget_set_visual(app->window, visual);
        }
    }
    gtk_widget_set_app_paintable(app->window, TRUE);

    app->main_box = gtk_box_new(GTK_ORIENTATION_VERTICAL, 0);
    gtk_widget_set_name(app->main_box, "main-box");
    gtk_container_add(GTK_CONTAINER(app->window), app->main_box);

    /* Header Bar */
    GtkWidget *header = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 8);
    gtk_style_context_add_class(gtk_widget_get_style_context(header), "header-bar");

    app->header_icon = gtk_label_new("󰂯");
    gtk_style_context_add_class(gtk_widget_get_style_context(app->header_icon), "header-icon");
    gtk_box_pack_start(GTK_BOX(header), app->header_icon, FALSE, FALSE, 0);

    GtkWidget *title_box = gtk_box_new(GTK_ORIENTATION_VERTICAL, 1);
    gtk_widget_set_valign(title_box, GTK_ALIGN_CENTER);

    app->header_title = gtk_label_new("Bluetooth");
    gtk_label_set_xalign(GTK_LABEL(app->header_title), 0.0);
    gtk_style_context_add_class(gtk_widget_get_style_context(app->header_title), "header-title");
    gtk_box_pack_start(GTK_BOX(title_box), app->header_title, FALSE, FALSE, 0);

    app->header_status = gtk_label_new("Initializing...");
    gtk_label_set_xalign(GTK_LABEL(app->header_status), 0.0);
    gtk_label_set_ellipsize(GTK_LABEL(app->header_status), PANGO_ELLIPSIZE_END);
    gtk_style_context_add_class(gtk_widget_get_style_context(app->header_status), "header-status");
    gtk_box_pack_start(GTK_BOX(title_box), app->header_status, FALSE, FALSE, 0);

    gtk_box_pack_start(GTK_BOX(header), title_box, TRUE, TRUE, 0);

    app->scan_btn = gtk_button_new_with_label("󰍉 Scan");
    gtk_style_context_add_class(gtk_widget_get_style_context(app->scan_btn), "hdr-btn");
    g_signal_connect(app->scan_btn, "clicked", G_CALLBACK(on_scan_btn_clicked), app);
    gtk_box_pack_start(GTK_BOX(header), app->scan_btn, FALSE, FALSE, 0);

    app->power_btn = gtk_button_new_with_label("⏻ OFF");
    gtk_style_context_add_class(gtk_widget_get_style_context(app->power_btn), "hdr-btn");
    g_signal_connect(app->power_btn, "clicked", G_CALLBACK(on_power_btn_clicked), app);
    gtk_box_pack_start(GTK_BOX(header), app->power_btn, FALSE, FALSE, 0);

    gtk_box_pack_start(GTK_BOX(app->main_box), header, FALSE, FALSE, 0);

    /* Non-blocking Status Banner (hidden initially) */
    app->status_banner = gtk_label_new("");
    gtk_label_set_xalign(GTK_LABEL(app->status_banner), 0.0);
    gtk_label_set_ellipsize(GTK_LABEL(app->status_banner), PANGO_ELLIPSIZE_END);
    gtk_style_context_add_class(gtk_widget_get_style_context(app->status_banner), "status-banner");
    gtk_widget_set_no_show_all(app->status_banner, TRUE);
    gtk_box_pack_start(GTK_BOX(app->main_box), app->status_banner, FALSE, FALSE, 0);

    /* Scrolled Device List */
    app->scrolled_win = gtk_scrolled_window_new(NULL, NULL);
    gtk_scrolled_window_set_policy(GTK_SCROLLED_WINDOW(app->scrolled_win),
                                   GTK_POLICY_NEVER, GTK_POLICY_AUTOMATIC);
    gtk_widget_set_vexpand(app->scrolled_win, TRUE);

    app->device_list = gtk_list_box_new();
    gtk_list_box_set_selection_mode(GTK_LIST_BOX(app->device_list), GTK_SELECTION_NONE);
    gtk_container_add(GTK_CONTAINER(app->scrolled_win), app->device_list);
    gtk_box_pack_start(GTK_BOX(app->main_box), app->scrolled_win, TRUE, TRUE, 0);

    /* Footer Hint Bar */
    GtkWidget *footer = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 0);
    gtk_style_context_add_class(gtk_widget_get_style_context(footer), "footer-bar");
    GtkWidget *hint = gtk_label_new("Esc / Click outside to close   •   󰂯 sys-bt");
    gtk_style_context_add_class(gtk_widget_get_style_context(hint), "footer-hint");
    gtk_box_pack_start(GTK_BOX(footer), hint, TRUE, TRUE, 0);
    gtk_box_pack_end(GTK_BOX(app->main_box), footer, FALSE, FALSE, 0);

    /* Window signals */
    g_signal_connect(app->window, "draw", G_CALLBACK(on_window_draw), app);
    g_signal_connect(app->window, "key-press-event", G_CALLBACK(on_window_key_press), app);
    gtk_widget_add_events(app->window, GDK_BUTTON_PRESS_MASK);
    g_signal_connect(app->window, "button-press-event", G_CALLBACK(on_window_button_press), app);
    g_signal_connect(app->window, "map-event", G_CALLBACK(on_window_map), app);
    g_signal_connect(app->window, "destroy", G_CALLBACK(on_window_destroy), app);

    bt_gui_app_refresh_ui(app);

    if (show_window) {
        gtk_widget_realize(app->window);
        position_window_on_active_monitor(GTK_WINDOW(app->window), GUI_WIDTH, GUI_HEIGHT);
        gtk_widget_show_all(app->window);
    }

    return app;
}

void bt_gui_app_set_state_for_test(BtGuiApp *app, BtSystemState *state) {
    if (!app) return;
    if (app->state && app->state != state) {
        bt_system_state_free(app->state);
    }
    app->state = state;
    bt_gui_app_refresh_ui(app);
}

void bt_gui_app_refresh_ui(BtGuiApp *app) {
    if (!app) return;
    update_header_ui(app);
    rebuild_device_list(app);
}

int bt_gui_app_get_row_count(BtGuiApp *app) {
    if (!app || !app->device_list) return 0;
    GList *children = gtk_container_get_children(GTK_CONTAINER(app->device_list));
    int count = (int)g_list_length(children);
    g_list_free(children);
    return count;
}

void bt_gui_app_get_window_size(BtGuiApp *app, int *width, int *height) {
    if (!app || !app->window) {
        if (width) *width = 0;
        if (height) *height = 0;
        return;
    }
    gtk_window_get_size(GTK_WINDOW(app->window), width, height);
}

void bt_gui_app_destroy(BtGuiApp *app) {
    if (!app) return;
    app->destroying = TRUE;
    app->is_quitting = TRUE;

    stop_discovery_if_active(app);
    release_seat_grab(app);

    if (app->anim_timer_id != 0) {
        g_source_remove(app->anim_timer_id);
        app->anim_timer_id = 0;
    }
    if (app->power_timer_id != 0) {
        g_source_remove(app->power_timer_id);
        app->power_timer_id = 0;
    }
    if (app->status_clear_id != 0) {
        g_source_remove(app->status_clear_id);
        app->status_clear_id = 0;
    }

    if (app->cancellable) {
        g_cancellable_cancel(app->cancellable);
        g_object_unref(app->cancellable);
        app->cancellable = NULL;
    }

    if (app->conn) {
        if (app->sub_props) g_dbus_connection_signal_unsubscribe(app->conn, app->sub_props);
        if (app->sub_added) g_dbus_connection_signal_unsubscribe(app->conn, app->sub_added);
        if (app->sub_removed) g_dbus_connection_signal_unsubscribe(app->conn, app->sub_removed);
        g_object_unref(app->conn);
        app->conn = NULL;
    }

    if (app->window) {
        gtk_widget_destroy(app->window);
        app->window = NULL;
    }

    if (app->row_by_path) {
        g_hash_table_destroy(app->row_by_path);
        app->row_by_path = NULL;
    }
    if (app->busy_devices) {
        g_hash_table_destroy(app->busy_devices);
        app->busy_devices = NULL;
    }
    if (app->state) {
        bt_system_state_free(app->state);
        app->state = NULL;
    }

    g_free(app);
}

static gboolean on_unix_signal_close(gpointer user_data) {
    (void)user_data;
    if (g_active_gui) {
        begin_close(g_active_gui);
    }
    return G_SOURCE_REMOVE;
}

int cmd_gui(int argc, char *argv[]) {
    g_pid_file_path = bt_gui_get_pid_file_path();

    if (toggle_existing_instance(g_pid_file_path)) {
        g_free(g_pid_file_path);
        g_pid_file_path = NULL;
        return 0;
    }

    FILE *pf = fopen(g_pid_file_path, "w");
    if (pf) {
        fprintf(pf, "%d\n", (int)getpid());
        fclose(pf);
    }
    atexit(remove_own_pid_file);

    if (!gtk_init_check(&argc, &argv)) {
        g_printerr("[sys-bt gui] Failed to initialize GTK display\n");
        remove_own_pid_file();
        return 1;
    }

    GError *error = NULL;
    GDBusConnection *conn = g_bus_get_sync(G_BUS_TYPE_SYSTEM, NULL, &error);
    if (!conn) {
        g_printerr("[sys-bt gui] Failed to connect to system D-Bus: %s\n",
                   error ? error->message : "unknown");
        if (error) g_error_free(error);
        remove_own_pid_file();
        return 1;
    }

    BtGuiApp *app = bt_gui_app_new(conn, TRUE);
    g_object_unref(conn);
    g_active_gui = app;

    guint sig_int = g_unix_signal_add(SIGINT, on_unix_signal_close, NULL);
    guint sig_term = g_unix_signal_add(SIGTERM, on_unix_signal_close, NULL);

    gtk_main();

    if (g_main_context_find_source_by_id(NULL, sig_int) != NULL) {
        g_source_remove(sig_int);
    }
    if (g_main_context_find_source_by_id(NULL, sig_term) != NULL) {
        g_source_remove(sig_term);
    }
    g_active_gui = NULL;
    bt_gui_app_destroy(app);
    remove_own_pid_file();

    return 0;
}
