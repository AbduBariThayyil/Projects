/* =========================================================================
 * sys-power: Native C11 / GTK3 / Cairo Power Menu Popup
 * Dusk Horizon aesthetic, zero-process /proc/uptime display,
 * 2-step destructive confirmation, single-instance PID toggle,
 * and full keyboard/mouse navigation.
 * ========================================================================= */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <signal.h>
#include <unistd.h>
#include <sys/types.h>
#include <glib.h>
#include <glib/gstdio.h>
#include <glib-unix.h>
#include <gtk/gtk.h>
#include <gdk/gdk.h>
#include <gdk/gdkkeysyms.h>
#include <cairo.h>

#define SYS_POWER_VERSION "1.0.0"
#define WIN_WIDTH 540
#define WIN_HEIGHT 240
#define OPEN_ANIM_US 120000
#define CLOSE_ANIM_US 80000
#define OPEN_INIT_OPACITY 0.35

/* -------------------------------------------------------------------------
 * Action Model
 * ------------------------------------------------------------------------- */
typedef enum {
    ACTION_LOCK = 0,
    ACTION_SUSPEND,
    ACTION_LOGOUT,
    ACTION_REBOOT,
    ACTION_POWEROFF,
    ACTION_COUNT
} PowerActionId;

typedef struct {
    PowerActionId id;
    const char *label;
    const char *icon;
    const char *shortcut;
    const char *style_class;
    gboolean requires_confirm;
    const char *confirm_prompt;
    const char * const *argv;
} PowerActionSpec;

static const char * const ARGV_LOCK[]     = {"/home/vibecoder/.local/bin/sys-control", "--screenlocker", NULL};
static const char * const ARGV_SUSPEND[]  = {"systemctl", "suspend", NULL};
static const char * const ARGV_LOGOUT[]   = {"bspc", "quit", NULL};
static const char * const ARGV_REBOOT[]   = {"systemctl", "reboot", NULL};
static const char * const ARGV_POWEROFF[] = {"systemctl", "poweroff", NULL};

static const PowerActionSpec POWER_ACTIONS[ACTION_COUNT] = {
    {
        .id = ACTION_LOCK,
        .label = "Lock",
        .icon = "󰍁",
        .shortcut = "L",
        .style_class = "tile-lock",
        .requires_confirm = FALSE,
        .confirm_prompt = NULL,
        .argv = ARGV_LOCK
    },
    {
        .id = ACTION_SUSPEND,
        .label = "Suspend",
        .icon = "󰤄",
        .shortcut = "S",
        .style_class = "tile-suspend",
        .requires_confirm = FALSE,
        .confirm_prompt = NULL,
        .argv = ARGV_SUSPEND
    },
    {
        .id = ACTION_LOGOUT,
        .label = "Logout",
        .icon = "󰗽",
        .shortcut = "E",
        .style_class = "tile-logout",
        .requires_confirm = FALSE,
        .confirm_prompt = NULL,
        .argv = ARGV_LOGOUT
    },
    {
        .id = ACTION_REBOOT,
        .label = "Reboot",
        .icon = "󰜉",
        .shortcut = "R",
        .style_class = "tile-reboot",
        .requires_confirm = TRUE,
        .confirm_prompt = "Confirm Reboot?",
        .argv = ARGV_REBOOT
    },
    {
        .id = ACTION_POWEROFF,
        .label = "Poweroff",
        .icon = "󰐥",
        .shortcut = "P",
        .style_class = "tile-poweroff",
        .requires_confirm = TRUE,
        .confirm_prompt = "Confirm Poweroff?",
        .argv = ARGV_POWEROFF
    }
};

typedef void (*ActionSpawnFn)(const PowerActionSpec *spec, gpointer user_data);

/* -------------------------------------------------------------------------
 * Application State
 * ------------------------------------------------------------------------- */
typedef struct {
    GtkWidget *window;
    GtkWidget *main_box;
    GtkWidget *uptime_label;
    GtkWidget *tile_buttons[ACTION_COUNT];
    GtkWidget *bottom_stack;
    GtkWidget *confirm_label;
    GtkWidget *confirm_btn;
    GtkWidget *cancel_btn;

    int selected_index;
    int confirm_action;        /* -1 when not confirming, else ACTION_REBOOT / ACTION_POWEROFF */
    int confirm_focus;         /* 0 = Confirm, 1 = Cancel */
    int pending_exec_action;   /* -1 when none, else PowerActionId to spawn upon close */

    ActionSpawnFn spawn_hook;
    gpointer spawn_hook_data;

    guint grab_retry_count;
    guint grab_timer_id;
    guint anim_timer_id;
    gint64 anim_start_us;
    gboolean anim_closing;
    double anim_ease;
} AppState;

static AppState app_state = {
    .selected_index = 0,
    .confirm_action = -1,
    .confirm_focus = 0,
    .pending_exec_action = -1
};
static gboolean is_quitting = FALSE;
static char *g_pid_file_path = NULL;
static pid_t g_pid_owner = 0;

/* -------------------------------------------------------------------------
 * Forward Declarations
 * ------------------------------------------------------------------------- */
static void safe_quit(void);
static void start_close_animation(void);
static void update_selection_ui(void);

/* -------------------------------------------------------------------------
 * Pure Helpers (Exposed for Unit Testing)
 * ------------------------------------------------------------------------- */
static gboolean read_uptime_seconds_from_path(const char *path, long long *out_seconds) {
    if (!path || !out_seconds) return FALSE;
    *out_seconds = 0;

    FILE *fp = fopen(path, "r");
    if (!fp) return FALSE;

    char buf[128];
    gboolean ok = FALSE;
    if (fgets(buf, sizeof(buf), fp) != NULL) {
        char *endptr = NULL;
        double val = g_ascii_strtod(buf, &endptr);
        if (endptr != buf && val >= 0.0) {
            *out_seconds = (long long)val;
            ok = TRUE;
        }
    }
    fclose(fp);
    return ok;
}

static void format_uptime_str(long long total_seconds, char *buf, size_t buf_size) {
    if (!buf || buf_size == 0) return;
    if (total_seconds < 0) total_seconds = 0;
    long long hours = total_seconds / 3600;
    long long mins = (total_seconds % 3600) / 60;
    snprintf(buf, buf_size, "Uptime: %lldh %lldm", hours, mins);
}

static const PowerActionSpec *get_action_spec(PowerActionId id) {
    if ((int)id < 0 || id >= ACTION_COUNT) return NULL;
    return &POWER_ACTIONS[id];
}

static int action_index_for_keyval(guint keyval) {
    switch (keyval) {
        case GDK_KEY_l:
        case GDK_KEY_L:
            return ACTION_LOCK;
        case GDK_KEY_s:
        case GDK_KEY_S:
            return ACTION_SUSPEND;
        case GDK_KEY_e:
        case GDK_KEY_E:
            return ACTION_LOGOUT;
        case GDK_KEY_r:
        case GDK_KEY_R:
            return ACTION_REBOOT;
        case GDK_KEY_p:
        case GDK_KEY_P:
            return ACTION_POWEROFF;
        default:
            return -1;
    }
}

/* -------------------------------------------------------------------------
 * PID File Single-Instance Management ($XDG_RUNTIME_DIR/sys_power.pid)
 * ------------------------------------------------------------------------- */
static char *get_pid_file_path(void) {
    const char *runtime_dir = g_getenv("XDG_RUNTIME_DIR");
    if (runtime_dir && *runtime_dir) {
        return g_build_filename(runtime_dir, "sys_power.pid", NULL);
    }
    return g_strdup_printf("/tmp/sys_power-%u.pid", (unsigned int)getuid());
}

static void cleanup_pid_file(void) {
    if (g_pid_file_path && g_pid_owner == getpid()) {
        g_unlink(g_pid_file_path);
    }
    g_free(g_pid_file_path);
    g_pid_file_path = NULL;
    g_pid_owner = 0;
}

/* Returns TRUE if an existing instance was signaled and this process should exit */
static gboolean handle_single_instance_pid(void) {
    g_pid_file_path = get_pid_file_path();
    FILE *pf = fopen(g_pid_file_path, "r");
    if (pf) {
        long existing = 0;
        if (fscanf(pf, "%ld", &existing) == 1 && existing > 0) {
            pid_t existing_pid = (pid_t)existing;
            if (existing_pid != getpid() && kill(existing_pid, 0) == 0) {
                kill(existing_pid, SIGUSR1);
                fclose(pf);
                g_free(g_pid_file_path);
                g_pid_file_path = NULL;
                return TRUE;
            }
        }
        fclose(pf);
    }

    pf = fopen(g_pid_file_path, "w");
    if (pf) {
        g_pid_owner = getpid();
        fprintf(pf, "%ld\n", (long)g_pid_owner);
        fclose(pf);
    }
    atexit(cleanup_pid_file);
    return FALSE;
}

/* -------------------------------------------------------------------------
 * Action Spawning & 2-Step Confirmation State Transitions
 * ------------------------------------------------------------------------- */
static void spawn_action_default(const PowerActionSpec *spec) {
    if (!spec || !spec->argv) return;
    GError *err = NULL;
    gboolean ok = g_spawn_async(
        NULL,
        (char **)spec->argv,
        NULL,
        G_SPAWN_SEARCH_PATH | G_SPAWN_STDOUT_TO_DEV_NULL | G_SPAWN_STDERR_TO_DEV_NULL,
        NULL, NULL, NULL, &err
    );
    if (!ok && err) {
        g_warning("sys-power: failed to execute %s: %s", spec->label, err->message);
        g_error_free(err);
    }
}

static void dispatch_pending_action(void) {
    if (app_state.pending_exec_action < 0 || app_state.pending_exec_action >= ACTION_COUNT) {
        return;
    }
    const PowerActionSpec *spec = &POWER_ACTIONS[app_state.pending_exec_action];
    app_state.pending_exec_action = -1;

    if (app_state.spawn_hook) {
        app_state.spawn_hook(spec, app_state.spawn_hook_data);
    } else {
        spawn_action_default(spec);
    }
}

static void execute_action_now(PowerActionId id) {
    if ((int)id < 0 || id >= ACTION_COUNT || app_state.anim_closing || is_quitting) {
        return;
    }
    app_state.selected_index = (int)id;
    app_state.confirm_action = -1;
    app_state.pending_exec_action = (int)id;
    update_selection_ui();
    start_close_animation();
}

static void enter_confirmation(PowerActionId id) {
    const PowerActionSpec *spec = get_action_spec(id);
    if (!spec || !spec->requires_confirm) return;
    app_state.selected_index = (int)id;
    app_state.confirm_action = (int)id;
    app_state.confirm_focus = 0;
    update_selection_ui();
}

static void cancel_confirmation(void) {
    if (app_state.confirm_action < 0) return;
    app_state.confirm_action = -1;
    app_state.confirm_focus = 0;
    update_selection_ui();
}

static void confirm_pending_action(void) {
    if (app_state.confirm_action < 0 || app_state.confirm_action >= ACTION_COUNT) return;
    execute_action_now((PowerActionId)app_state.confirm_action);
}

static void trigger_action(PowerActionId id) {
    const PowerActionSpec *spec = get_action_spec(id);
    if (!spec || app_state.anim_closing || is_quitting) return;

    if (!spec->requires_confirm) {
        execute_action_now(id);
        return;
    }

    /* Second trigger on the same destructive action confirms immediately */
    if (app_state.confirm_action == (int)id) {
        confirm_pending_action();
    } else {
        enter_confirmation(id);
    }
}

static void cycle_selection(int delta) {
    if (app_state.confirm_action >= 0) {
        app_state.confirm_focus = (app_state.confirm_focus == 0) ? 1 : 0;
        update_selection_ui();
        return;
    }
    int next = (app_state.selected_index + delta) % ACTION_COUNT;
    if (next < 0) next += ACTION_COUNT;
    app_state.selected_index = next;
    update_selection_ui();
}

/* -------------------------------------------------------------------------
 * Window Positioning, Seat Grab & Animations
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

static void release_seat_grab(void) {
    if (app_state.grab_timer_id != 0) {
        g_source_remove(app_state.grab_timer_id);
        app_state.grab_timer_id = 0;
    }
    GdkDisplay *disp = gdk_display_get_default();
    if (disp) {
        GdkSeat *seat = gdk_display_get_default_seat(disp);
        if (seat) {
            gdk_seat_ungrab(seat);
        }
    }
}

static gboolean try_acquire_seat_grab(void) {
    if (!app_state.window || is_quitting) return TRUE;
    GdkWindow *gdk_win = gtk_widget_get_window(app_state.window);
    if (!gdk_win) return FALSE;
    GdkDisplay *disp = gdk_display_get_default();
    if (!disp) return FALSE;
    GdkSeat *seat = gdk_display_get_default_seat(disp);
    if (!seat) return FALSE;

    GdkGrabStatus st = gdk_seat_grab(
        seat, gdk_win, GDK_SEAT_CAPABILITY_ALL,
        TRUE, NULL, NULL, NULL, NULL
    );
    return (st == GDK_GRAB_SUCCESS);
}

static gboolean retry_seat_grab_cb(gpointer user_data) {
    (void)user_data;
    if (is_quitting || try_acquire_seat_grab() || ++app_state.grab_retry_count >= 15) {
        app_state.grab_timer_id = 0;
        return G_SOURCE_REMOVE;
    }
    return G_SOURCE_CONTINUE;
}

static void safe_quit(void) {
    if (is_quitting) return;
    is_quitting = TRUE;
    if (app_state.anim_timer_id != 0) {
        g_source_remove(app_state.anim_timer_id);
        app_state.anim_timer_id = 0;
    }
    release_seat_grab();
    if (app_state.window && gtk_widget_get_visible(app_state.window)) {
        gtk_widget_hide(app_state.window);
    }
    dispatch_pending_action();
    if (gtk_main_level() > 0) {
        gtk_main_quit();
    }
}

static gboolean anim_tick_cb(gpointer user_data) {
    (void)user_data;
    if (is_quitting || !app_state.window) {
        app_state.anim_timer_id = 0;
        return G_SOURCE_REMOVE;
    }

    gint64 elapsed = g_get_monotonic_time() - app_state.anim_start_us;
    gint64 dur = app_state.anim_closing ? CLOSE_ANIM_US : OPEN_ANIM_US;
    double t = (double)elapsed / (double)dur;
    if (t < 0.0) t = 0.0;
    if (t > 1.0) t = 1.0;

    if (!app_state.anim_closing) {
        double inv = 1.0 - t;
        double ease = 1.0 - (inv * inv * inv);
        app_state.anim_ease = ease;
        double op = OPEN_INIT_OPACITY + (1.0 - OPEN_INIT_OPACITY) * ease;
        gtk_widget_set_opacity(app_state.window, op);
        gtk_widget_queue_draw(app_state.window);
        if (t >= 1.0) {
            app_state.anim_ease = 1.0;
            gtk_widget_set_opacity(app_state.window, 1.0);
            app_state.anim_timer_id = 0;
            return G_SOURCE_REMOVE;
        }
    } else {
        double ease = 1.0 - (t * t);
        app_state.anim_ease = ease;
        gtk_widget_set_opacity(app_state.window, ease);
        gtk_widget_queue_draw(app_state.window);
        if (t >= 1.0) {
            app_state.anim_timer_id = 0;
            safe_quit();
            return G_SOURCE_REMOVE;
        }
    }
    return G_SOURCE_CONTINUE;
}

static void start_open_animation(void) {
    if (!app_state.window || is_quitting) return;
    if (app_state.anim_timer_id != 0) {
        g_source_remove(app_state.anim_timer_id);
        app_state.anim_timer_id = 0;
    }
    app_state.anim_closing = FALSE;
    app_state.anim_ease = 0.0;
    app_state.anim_start_us = g_get_monotonic_time();
    gtk_widget_set_opacity(app_state.window, OPEN_INIT_OPACITY);
    app_state.anim_timer_id = g_timeout_add(16, anim_tick_cb, NULL);
}

static void start_close_animation(void) {
    if (is_quitting || app_state.anim_closing) return;
    release_seat_grab();
    if (!app_state.window || !gtk_widget_get_mapped(app_state.window)) {
        safe_quit();
        return;
    }
    if (app_state.anim_timer_id != 0) {
        g_source_remove(app_state.anim_timer_id);
        app_state.anim_timer_id = 0;
    }
    app_state.anim_closing = TRUE;
    app_state.anim_ease = 1.0;
    app_state.anim_start_us = g_get_monotonic_time();
    app_state.anim_timer_id = g_timeout_add(16, anim_tick_cb, NULL);
}

static gboolean on_window_draw(GtkWidget *widget, cairo_t *cr, gpointer user_data) {
    (void)user_data;
    int width = gtk_widget_get_allocated_width(widget);
    int height = gtk_widget_get_allocated_height(widget);

    cairo_set_operator(cr, CAIRO_OPERATOR_CLEAR);
    cairo_paint(cr);
    cairo_set_operator(cr, CAIRO_OPERATOR_OVER);

    double min_scale = app_state.anim_closing ? 0.90 : 0.88;
    double ease = app_state.anim_ease;
    if (ease <= 0.0 && app_state.anim_timer_id == 0 && !app_state.anim_closing) {
        ease = 1.0;
    }
    double s = min_scale + (1.0 - min_scale) * ease;
    double cw = width * s;
    double ch = height * s;
    double x0 = (width - cw) / 2.0;
    double y0 = (height - ch) / 2.0;
    double x1 = x0 + cw;
    double y1 = y0 + ch;

    double radius = 12.0 * s;
    double deg = G_PI / 180.0;

    cairo_new_sub_path(cr);
    cairo_arc(cr, x1 - radius, y0 + radius, radius, -90.0 * deg, 0.0 * deg);
    cairo_arc(cr, x1 - radius, y1 - radius, radius, 0.0 * deg, 90.0 * deg);
    cairo_arc(cr, x0 + radius, y1 - radius, radius, 90.0 * deg, 180.0 * deg);
    cairo_arc(cr, x0 + radius, y0 + radius, radius, 180.0 * deg, 270.0 * deg);
    cairo_close_path(cr);

    /* Dusk Horizon base (#181a2c at 0.95 alpha) */
    cairo_set_source_rgba(cr, 24.0 / 255.0, 26.0 / 255.0, 44.0 / 255.0, 0.95);
    cairo_fill_preserve(cr);

    /* Dusk Horizon amber border (#f7b277) */
    cairo_set_source_rgba(cr, 247.0 / 255.0, 178.0 / 255.0, 119.0 / 255.0, 0.85);
    cairo_set_line_width(cr, 1.5);
    cairo_stroke(cr);

    return FALSE;
}

static gboolean on_window_map(GtkWidget *widget, GdkEvent *event, gpointer user_data) {
    (void)widget;
    (void)event;
    (void)user_data;
    start_open_animation();
    if (!try_acquire_seat_grab() && app_state.grab_timer_id == 0) {
        app_state.grab_retry_count = 0;
        app_state.grab_timer_id = g_timeout_add(15, retry_seat_grab_cb, NULL);
    }
    return GDK_EVENT_PROPAGATE;
}

static gboolean on_window_button_press(GtkWidget *widget, GdkEventButton *event, gpointer user_data) {
    (void)user_data;
    if (event->type == GDK_BUTTON_PRESS) {
        GdkWindow *gdk_win = gtk_widget_get_window(widget);
        if (gdk_win) {
            int wx = 0, wy = 0;
            GtkAllocation alloc;
            gdk_window_get_origin(gdk_win, &wx, &wy);
            gtk_widget_get_allocation(widget, &alloc);
            if (event->x_root < wx || event->x_root >= wx + alloc.width ||
                event->y_root < wy || event->y_root >= wy + alloc.height) {
                start_close_animation();
                return GDK_EVENT_STOP;
            }
        }
    }
    return GDK_EVENT_PROPAGATE;
}

/* -------------------------------------------------------------------------
 * UI State Synchronization & Callbacks
 * ------------------------------------------------------------------------- */
static void update_selection_ui(void) {
    for (int i = 0; i < ACTION_COUNT; i++) {
        GtkWidget *btn = app_state.tile_buttons[i];
        if (!btn) continue;
        GtkStyleContext *ctx = gtk_widget_get_style_context(btn);
        gtk_style_context_remove_class(ctx, "tile-selected");
        gtk_style_context_remove_class(ctx, "tile-confirm-pending");

        if (app_state.confirm_action == i) {
            gtk_style_context_add_class(ctx, "tile-confirm-pending");
        } else if (app_state.selected_index == i) {
            gtk_style_context_add_class(ctx, "tile-selected");
        }
    }

    if (app_state.bottom_stack) {
        if (app_state.confirm_action >= 0 && app_state.confirm_action < ACTION_COUNT) {
            const PowerActionSpec *spec = &POWER_ACTIONS[app_state.confirm_action];
            if (app_state.confirm_label) {
                gtk_label_set_text(GTK_LABEL(app_state.confirm_label), spec->confirm_prompt);
            }
            gtk_stack_set_visible_child_name(GTK_STACK(app_state.bottom_stack), "confirm");
        } else {
            gtk_stack_set_visible_child_name(GTK_STACK(app_state.bottom_stack), "hint");
        }
    }

    if (app_state.confirm_btn && app_state.cancel_btn) {
        GtkStyleContext *c_ctx = gtk_widget_get_style_context(app_state.confirm_btn);
        GtkStyleContext *x_ctx = gtk_widget_get_style_context(app_state.cancel_btn);
        gtk_style_context_remove_class(c_ctx, "btn-focus-ring");
        gtk_style_context_remove_class(x_ctx, "btn-focus-ring");
        if (app_state.confirm_action >= 0) {
            if (app_state.confirm_focus == 0) {
                gtk_style_context_add_class(c_ctx, "btn-focus-ring");
            } else {
                gtk_style_context_add_class(x_ctx, "btn-focus-ring");
            }
        }
    }
}

static void on_tile_clicked(GtkButton *btn, gpointer user_data) {
    (void)btn;
    PowerActionId id = (PowerActionId)GPOINTER_TO_INT(user_data);
    trigger_action(id);
}

static void on_confirm_clicked(GtkButton *btn, gpointer user_data) {
    (void)btn;
    (void)user_data;
    confirm_pending_action();
}

static void on_cancel_clicked(GtkButton *btn, gpointer user_data) {
    (void)btn;
    (void)user_data;
    cancel_confirmation();
}

static gboolean on_window_key_press(GtkWidget *widget, GdkEventKey *event, gpointer user_data) {
    (void)widget;
    (void)user_data;

    if (app_state.anim_closing || is_quitting) {
        return GDK_EVENT_STOP;
    }

    guint keyval = event->keyval;

    /* Escape cancels active confirmation first, otherwise dismisses popup */
    if (keyval == GDK_KEY_Escape) {
        if (app_state.confirm_action >= 0) {
            cancel_confirmation();
        } else {
            start_close_animation();
        }
        return GDK_EVENT_STOP;
    }

    /* Confirmation-mode keyboard controls */
    if (app_state.confirm_action >= 0) {
        if (keyval == GDK_KEY_y || keyval == GDK_KEY_Y) {
            confirm_pending_action();
            return GDK_EVENT_STOP;
        }
        if (keyval == GDK_KEY_n || keyval == GDK_KEY_N) {
            cancel_confirmation();
            return GDK_EVENT_STOP;
        }
        if (keyval == GDK_KEY_Left || keyval == GDK_KEY_Right ||
            keyval == GDK_KEY_Tab || keyval == GDK_KEY_ISO_Left_Tab) {
            cycle_selection(1);
            return GDK_EVENT_STOP;
        }
        if (keyval == GDK_KEY_Return || keyval == GDK_KEY_KP_Enter || keyval == GDK_KEY_space) {
            if (app_state.confirm_focus == 1) {
                cancel_confirmation();
            } else {
                confirm_pending_action();
            }
            return GDK_EVENT_STOP;
        }
        int hk = action_index_for_keyval(keyval);
        if (hk == app_state.confirm_action) {
            confirm_pending_action();
            return GDK_EVENT_STOP;
        }
        if (hk >= 0 && POWER_ACTIONS[hk].requires_confirm) {
            enter_confirmation((PowerActionId)hk);
            return GDK_EVENT_STOP;
        }
        return GDK_EVENT_STOP;
    }

    /* Normal-mode navigation & direct hotkeys */
    if (keyval == GDK_KEY_Left || keyval == GDK_KEY_ISO_Left_Tab) {
        cycle_selection(-1);
        return GDK_EVENT_STOP;
    }
    if (keyval == GDK_KEY_Right || keyval == GDK_KEY_Tab) {
        cycle_selection(1);
        return GDK_EVENT_STOP;
    }
    if (keyval == GDK_KEY_Home) {
        app_state.selected_index = 0;
        update_selection_ui();
        return GDK_EVENT_STOP;
    }
    if (keyval == GDK_KEY_End) {
        app_state.selected_index = ACTION_COUNT - 1;
        update_selection_ui();
        return GDK_EVENT_STOP;
    }
    if (keyval == GDK_KEY_Return || keyval == GDK_KEY_KP_Enter || keyval == GDK_KEY_space) {
        trigger_action((PowerActionId)app_state.selected_index);
        return GDK_EVENT_STOP;
    }

    int hk = action_index_for_keyval(keyval);
    if (hk >= 0) {
        trigger_action((PowerActionId)hk);
        return GDK_EVENT_STOP;
    }

    return GDK_EVENT_PROPAGATE;
}

/* -------------------------------------------------------------------------
 * Dusk Horizon CSS Styling (Split to keep every literal well under 4095B)
 * ------------------------------------------------------------------------- */
static void load_css(void) {
    static const char *css_base =
        "window { background-color: transparent; }\n"
        "#main-box { padding: 14px 18px 12px 18px; }\n"
        ".header-bar { padding-bottom: 10px; border-bottom: 1px solid #23243b; }\n"
        ".header-icon { font-family: 'JetBrainsMono Nerd Font', monospace; font-size: 15pt; color: #f7b277; }\n"
        ".header-title { font-family: 'JetBrainsMono Nerd Font', monospace; font-size: 12pt; font-weight: bold; color: #f3e6dc; }\n"
        ".uptime-label { font-family: 'JetBrainsMono Nerd Font', monospace; font-size: 8.5pt; color: #b8adc4; }\n"
        ".esc-pill { background-color: rgba(35, 36, 59, 0.85); color: #7c6d8a; border: 1px solid #343252; border-radius: 5px; padding: 1px 6px; font-family: 'JetBrainsMono Nerd Font', monospace; font-size: 7.5pt; font-weight: bold; }\n";

    static const char *css_tiles =
        ".action-tile { background-color: rgba(35, 36, 59, 0.82); border: 1.5px solid rgba(52, 50, 82, 0.85); border-radius: 10px; padding: 10px 4px; box-shadow: none; background-image: none; }\n"
        ".action-tile:hover { background-color: rgba(35, 36, 59, 0.98); border-color: rgba(247, 178, 119, 0.7); }\n"
        ".action-tile.tile-selected { background-color: rgba(35, 36, 59, 0.98); border-color: #f7b277; box-shadow: inset 0 0 0 1px rgba(247, 178, 119, 0.35); }\n"
        ".action-tile.tile-confirm-pending { background-color: rgba(235, 111, 124, 0.16); border-color: #eb6f7c; box-shadow: inset 0 0 0 1px rgba(235, 111, 124, 0.45); }\n"
        ".tile-icon { font-family: 'JetBrainsMono Nerd Font', monospace; font-size: 22pt; color: #f7b277; }\n"
        ".tile-lock .tile-icon { color: #8dd39e; }\n"
        ".tile-suspend .tile-icon { color: #f7b277; }\n"
        ".tile-logout .tile-icon { color: #f3e6dc; }\n"
        ".tile-reboot .tile-icon { color: #f7b277; }\n"
        ".tile-poweroff .tile-icon { color: #eb6f7c; }\n"
        ".tile-label { font-family: 'JetBrainsMono Nerd Font', monospace; font-size: 9pt; font-weight: bold; color: #f3e6dc; }\n"
        ".tile-key { background-color: rgba(24, 26, 44, 0.88); color: #b8adc4; border: 1px solid #343252; border-radius: 5px; padding: 1px 7px; font-family: 'JetBrainsMono Nerd Font', monospace; font-size: 7.5pt; font-weight: bold; }\n"
        ".tile-selected .tile-key { color: #f7b277; border-color: rgba(247, 178, 119, 0.65); }\n"
        ".tile-confirm-pending .tile-key { color: #eb6f7c; border-color: rgba(235, 111, 124, 0.75); }\n";

    static const char *css_footer =
        ".footer-bar { border-top: 1px solid #23243b; padding-top: 8px; }\n"
        ".footer-hint { font-family: 'JetBrainsMono Nerd Font', monospace; font-size: 8pt; color: #7c6d8a; }\n"
        ".confirm-bar { background-color: rgba(235, 111, 124, 0.14); border: 1px solid rgba(235, 111, 124, 0.6); border-radius: 8px; padding: 5px 10px; }\n"
        ".confirm-icon { font-family: 'JetBrainsMono Nerd Font', monospace; font-size: 12pt; color: #eb6f7c; }\n"
        ".confirm-label { font-family: 'JetBrainsMono Nerd Font', monospace; font-size: 9pt; font-weight: bold; color: #f3e6dc; }\n"
        ".btn-confirm { background-color: #eb6f7c; color: #181a2c; border: 1.5px solid #eb6f7c; border-radius: 6px; padding: 3px 10px; font-family: 'JetBrainsMono Nerd Font', monospace; font-size: 8pt; font-weight: bold; box-shadow: none; background-image: none; }\n"
        ".btn-confirm:hover { background-color: #f28b96; }\n"
        ".btn-cancel { background-color: #23243b; color: #b8adc4; border: 1.5px solid #343252; border-radius: 6px; padding: 3px 10px; font-family: 'JetBrainsMono Nerd Font', monospace; font-size: 8pt; font-weight: bold; box-shadow: none; background-image: none; }\n"
        ".btn-cancel:hover { color: #f3e6dc; border-color: #f7b277; }\n"
        ".btn-focus-ring { border-color: #f7b277; box-shadow: 0 0 0 1px #f7b277; }\n";

    GString *full_css = g_string_new(css_base);
    g_string_append(full_css, css_tiles);
    g_string_append(full_css, css_footer);

    GtkCssProvider *provider = gtk_css_provider_new();
    gtk_css_provider_load_from_data(provider, full_css->str, (gssize)full_css->len, NULL);
    GdkScreen *screen = gdk_screen_get_default();
    if (screen) {
        gtk_style_context_add_provider_for_screen(
            screen, GTK_STYLE_PROVIDER(provider), GTK_STYLE_PROVIDER_PRIORITY_APPLICATION
        );
    }
    g_object_unref(provider);
    g_string_free(full_css, TRUE);
}

/* -------------------------------------------------------------------------
 * UI Construction & Cleanup
 * ------------------------------------------------------------------------- */
static GtkWidget *build_action_tile(const PowerActionSpec *spec) {
    GtkWidget *btn = gtk_button_new();
    gtk_widget_set_can_focus(btn, FALSE);
    gtk_widget_set_hexpand(btn, TRUE);
    gtk_widget_set_vexpand(btn, TRUE);

    GtkStyleContext *btn_ctx = gtk_widget_get_style_context(btn);
    gtk_style_context_add_class(btn_ctx, "action-tile");
    gtk_style_context_add_class(btn_ctx, spec->style_class);

    GtkWidget *vbox = gtk_box_new(GTK_ORIENTATION_VERTICAL, 5);
    gtk_widget_set_valign(vbox, GTK_ALIGN_CENTER);
    gtk_widget_set_halign(vbox, GTK_ALIGN_CENTER);
    gtk_container_add(GTK_CONTAINER(btn), vbox);

    GtkWidget *icon_lbl = gtk_label_new(spec->icon);
    gtk_style_context_add_class(gtk_widget_get_style_context(icon_lbl), "tile-icon");
    gtk_box_pack_start(GTK_BOX(vbox), icon_lbl, FALSE, FALSE, 0);

    GtkWidget *name_lbl = gtk_label_new(spec->label);
    gtk_style_context_add_class(gtk_widget_get_style_context(name_lbl), "tile-label");
    gtk_box_pack_start(GTK_BOX(vbox), name_lbl, FALSE, FALSE, 0);

    GtkWidget *key_lbl = gtk_label_new(spec->shortcut);
    gtk_widget_set_halign(key_lbl, GTK_ALIGN_CENTER);
    gtk_style_context_add_class(gtk_widget_get_style_context(key_lbl), "tile-key");
    gtk_box_pack_start(GTK_BOX(vbox), key_lbl, FALSE, FALSE, 0);

    g_signal_connect(btn, "clicked", G_CALLBACK(on_tile_clicked), GINT_TO_POINTER((int)spec->id));
    return btn;
}

static void build_ui(void) {
    load_css();

    app_state.selected_index = 0;
    app_state.confirm_action = -1;
    app_state.confirm_focus = 0;
    app_state.pending_exec_action = -1;

    app_state.window = gtk_window_new(GTK_WINDOW_TOPLEVEL);
    gtk_window_set_title(GTK_WINDOW(app_state.window), "sys-power");
    g_set_prgname("sys-power");
    gdk_set_program_class("sys-power");
    gtk_window_set_role(GTK_WINDOW(app_state.window), "sys-power");
    G_GNUC_BEGIN_IGNORE_DEPRECATIONS
    gtk_window_set_wmclass(GTK_WINDOW(app_state.window), "sys-power", "sys-power");
    G_GNUC_END_IGNORE_DEPRECATIONS
    gtk_window_set_decorated(GTK_WINDOW(app_state.window), FALSE);
    gtk_window_set_resizable(GTK_WINDOW(app_state.window), FALSE);
    gtk_window_set_position(GTK_WINDOW(app_state.window), GTK_WIN_POS_NONE);
    gtk_window_set_default_size(GTK_WINDOW(app_state.window), WIN_WIDTH, WIN_HEIGHT);
    gtk_widget_set_size_request(app_state.window, WIN_WIDTH, WIN_HEIGHT);
    gtk_window_set_skip_taskbar_hint(GTK_WINDOW(app_state.window), TRUE);
    gtk_window_set_skip_pager_hint(GTK_WINDOW(app_state.window), TRUE);
    gtk_window_set_type_hint(GTK_WINDOW(app_state.window), GDK_WINDOW_TYPE_HINT_DIALOG);
    gtk_window_set_keep_above(GTK_WINDOW(app_state.window), TRUE);

    GdkScreen *screen = gtk_widget_get_screen(app_state.window);
    GdkVisual *visual = gdk_screen_get_rgba_visual(screen);
    if (visual && gdk_screen_is_composited(screen)) {
        gtk_widget_set_visual(app_state.window, visual);
    }
    gtk_widget_set_app_paintable(app_state.window, TRUE);

    GtkWidget *main_box = gtk_box_new(GTK_ORIENTATION_VERTICAL, 10);
    gtk_widget_set_name(main_box, "main-box");
    app_state.main_box = main_box;
    gtk_container_add(GTK_CONTAINER(app_state.window), main_box);

    /* Header */
    GtkWidget *header = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 10);
    gtk_style_context_add_class(gtk_widget_get_style_context(header), "header-bar");
    gtk_box_pack_start(GTK_BOX(main_box), header, FALSE, FALSE, 0);

    GtkWidget *hdr_icon = gtk_label_new("󰐥");
    gtk_style_context_add_class(gtk_widget_get_style_context(hdr_icon), "header-icon");
    gtk_box_pack_start(GTK_BOX(header), hdr_icon, FALSE, FALSE, 0);

    GtkWidget *hdr_title = gtk_label_new("Power Menu");
    gtk_label_set_xalign(GTK_LABEL(hdr_title), 0.0);
    gtk_style_context_add_class(gtk_widget_get_style_context(hdr_title), "header-title");
    gtk_box_pack_start(GTK_BOX(header), hdr_title, TRUE, TRUE, 0);

    long long uptime_secs = 0;
    char uptime_buf[64];
    read_uptime_seconds_from_path("/proc/uptime", &uptime_secs);
    format_uptime_str(uptime_secs, uptime_buf, sizeof(uptime_buf));

    app_state.uptime_label = gtk_label_new(uptime_buf);
    gtk_widget_set_valign(app_state.uptime_label, GTK_ALIGN_CENTER);
    gtk_style_context_add_class(gtk_widget_get_style_context(app_state.uptime_label), "uptime-label");
    gtk_box_pack_start(GTK_BOX(header), app_state.uptime_label, FALSE, FALSE, 0);

    GtkWidget *esc_pill = gtk_label_new("Esc");
    gtk_widget_set_valign(esc_pill, GTK_ALIGN_CENTER);
    gtk_style_context_add_class(gtk_widget_get_style_context(esc_pill), "esc-pill");
    gtk_box_pack_start(GTK_BOX(header), esc_pill, FALSE, FALSE, 0);

    /* 5-Column Horizontal Action Tiles */
    GtkWidget *grid = gtk_grid_new();
    gtk_grid_set_column_spacing(GTK_GRID(grid), 10);
    gtk_grid_set_column_homogeneous(GTK_GRID(grid), TRUE);
    gtk_widget_set_vexpand(grid, TRUE);
    gtk_box_pack_start(GTK_BOX(main_box), grid, TRUE, TRUE, 0);

    for (int i = 0; i < ACTION_COUNT; i++) {
        GtkWidget *tile = build_action_tile(&POWER_ACTIONS[i]);
        app_state.tile_buttons[i] = tile;
        gtk_grid_attach(GTK_GRID(grid), tile, i, 0, 1, 1);
    }

    /* Bottom Stack: Hint Bar <-> Inline Destructive Confirmation Bar */
    app_state.bottom_stack = gtk_stack_new();
    gtk_stack_set_transition_type(GTK_STACK(app_state.bottom_stack), GTK_STACK_TRANSITION_TYPE_CROSSFADE);
    gtk_stack_set_transition_duration(GTK_STACK(app_state.bottom_stack), 100);
    gtk_box_pack_end(GTK_BOX(main_box), app_state.bottom_stack, FALSE, FALSE, 0);

    GtkWidget *footer = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 0);
    gtk_widget_set_valign(footer, GTK_ALIGN_CENTER);
    gtk_style_context_add_class(gtk_widget_get_style_context(footer), "footer-bar");
    GtkWidget *hint = gtk_label_new("←→ Cycle   •   ↵ Activate   •   L/S/E/R/P Hotkeys   •   Esc Close");
    gtk_style_context_add_class(gtk_widget_get_style_context(hint), "footer-hint");
    gtk_box_pack_start(GTK_BOX(footer), hint, TRUE, TRUE, 0);
    gtk_stack_add_named(GTK_STACK(app_state.bottom_stack), footer, "hint");

    GtkWidget *confirm_bar = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 8);
    gtk_style_context_add_class(gtk_widget_get_style_context(confirm_bar), "confirm-bar");

    GtkWidget *warn_icon = gtk_label_new("󰀪");
    gtk_style_context_add_class(gtk_widget_get_style_context(warn_icon), "confirm-icon");
    gtk_box_pack_start(GTK_BOX(confirm_bar), warn_icon, FALSE, FALSE, 0);

    app_state.confirm_label = gtk_label_new("Confirm Action?");
    gtk_label_set_xalign(GTK_LABEL(app_state.confirm_label), 0.0);
    gtk_style_context_add_class(gtk_widget_get_style_context(app_state.confirm_label), "confirm-label");
    gtk_box_pack_start(GTK_BOX(confirm_bar), app_state.confirm_label, TRUE, TRUE, 0);

    app_state.confirm_btn = gtk_button_new_with_label("Confirm (Y)");
    gtk_widget_set_can_focus(app_state.confirm_btn, FALSE);
    gtk_style_context_add_class(gtk_widget_get_style_context(app_state.confirm_btn), "btn-confirm");
    g_signal_connect(app_state.confirm_btn, "clicked", G_CALLBACK(on_confirm_clicked), NULL);
    gtk_box_pack_start(GTK_BOX(confirm_bar), app_state.confirm_btn, FALSE, FALSE, 0);

    app_state.cancel_btn = gtk_button_new_with_label("Cancel (N)");
    gtk_widget_set_can_focus(app_state.cancel_btn, FALSE);
    gtk_style_context_add_class(gtk_widget_get_style_context(app_state.cancel_btn), "btn-cancel");
    g_signal_connect(app_state.cancel_btn, "clicked", G_CALLBACK(on_cancel_clicked), NULL);
    gtk_box_pack_start(GTK_BOX(confirm_bar), app_state.cancel_btn, FALSE, FALSE, 0);

    gtk_stack_add_named(GTK_STACK(app_state.bottom_stack), confirm_bar, "confirm");

    /* Signals */
    g_signal_connect(app_state.window, "draw", G_CALLBACK(on_window_draw), NULL);
    g_signal_connect(app_state.window, "key-press-event", G_CALLBACK(on_window_key_press), NULL);
    g_signal_connect(app_state.window, "map-event", G_CALLBACK(on_window_map), NULL);
    g_signal_connect(app_state.window, "destroy", G_CALLBACK(safe_quit), NULL);
    gtk_widget_add_events(app_state.window, GDK_BUTTON_PRESS_MASK);
    g_signal_connect(app_state.window, "button-press-event", G_CALLBACK(on_window_button_press), NULL);

    gtk_widget_realize(app_state.window);
    position_window_on_active_monitor(GTK_WINDOW(app_state.window), WIN_WIDTH, WIN_HEIGHT);
    gtk_widget_set_opacity(app_state.window, OPEN_INIT_OPACITY);
    gtk_widget_show_all(app_state.window);

    update_selection_ui();
}

static gboolean on_unix_signal_close(gpointer user_data) {
    (void)user_data;
    start_close_animation();
    return G_SOURCE_REMOVE;
}

static void print_usage(void) {
    printf("sys-power %s - Native C11 / GTK3 Dusk Horizon Power Menu\n\n", SYS_POWER_VERSION);
    printf("Usage:\n  sys-power [OPTIONS]\n\n");
    printf("Options:\n");
    printf("  -h, --help      Display this help message and exit\n");
    printf("  -v, --version   Display version information and exit\n");
}

#ifndef SYS_POWER_TEST
int main(int argc, char **argv) {
    if (argc >= 2) {
        if (strcmp(argv[1], "--help") == 0 || strcmp(argv[1], "-h") == 0) {
            print_usage();
            return 0;
        }
        if (strcmp(argv[1], "--version") == 0 || strcmp(argv[1], "-v") == 0) {
            printf("sys-power %s\n", SYS_POWER_VERSION);
            return 0;
        }
    }

    if (handle_single_instance_pid()) {
        return 0;
    }

    g_set_prgname("sys-power");
    gtk_init(&argc, &argv);
    gdk_set_program_class("sys-power");

    g_unix_signal_add(SIGUSR1, on_unix_signal_close, NULL);
    g_unix_signal_add(SIGTERM, on_unix_signal_close, NULL);
    g_unix_signal_add(SIGINT, on_unix_signal_close, NULL);

    build_ui();
    gtk_main();
    return 0;
}
#endif
