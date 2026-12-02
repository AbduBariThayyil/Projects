#define _GNU_SOURCE
#include <gtk/gtk.h>
#include <gdk/gdk.h>
#include <glib.h>
#include <glib-unix.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <sys/types.h>
#include <sys/stat.h>
#include <regex.h>
#include <math.h>
#include <signal.h>
#include <malloc.h>

static char *g_history_file = NULL;
static char *g_avatar_dir = NULL;
static char *g_lock_file = NULL;

static const char *get_history_file(void) {
    if (!g_history_file) {
        g_history_file = g_build_filename(g_get_user_cache_dir(), "sys-notif", "history.txt", NULL);
    }
    return g_history_file;
}

static const char *get_avatar_dir(void) {
    if (!g_avatar_dir) {
        g_avatar_dir = g_build_filename(g_get_user_cache_dir(), "sys-notif", "avatars", NULL);
    }
    return g_avatar_dir;
}

#define HISTORY_FILE (get_history_file())
#define AVATAR_DIR   (get_avatar_dir())

static char *get_pid_file_path(void) {
    const char *runtime_dir = g_getenv("XDG_RUNTIME_DIR");
    if (runtime_dir && runtime_dir[0] != '\0' && access(runtime_dir, W_OK | X_OK) == 0) {
        return g_build_filename(runtime_dir, "sys_notif_center.pid", NULL);
    }
    return g_strdup_printf("/tmp/sys_notif_center-%u.pid", (unsigned int)getuid());
}

static void cleanup_lock_file(void) {
    if (g_lock_file) {
        unlink(g_lock_file);
    }
}

static char *resolve_binary(const char *name) {
    char *path = g_find_program_in_path(name);
    if (path) {
        return path;
    }
    return g_build_filename(g_get_home_dir(), ".local", "bin", name, NULL);
}

typedef struct {
    char *time;
    char *sender;
    char *body;
} MessageItem;

typedef struct {
    char *app;
    char *base_name;
    char *icon_str;
    GList *messages;     /* List of MessageItem* */
    int msg_count;
    GtkWidget *card_widget;
    GtkWidget *revealer;
    GtkWidget *toggle_btn;
    gboolean expanded;
} ConversationGroup;

static GList *group_list = NULL;
static GtkWidget *main_window = NULL;
static GtkWidget *root_box = NULL;
static GtkWidget *cards_box = NULL;
static GtkWidget *unread_badge = NULL;
static guint grab_retry_count = 0;
static guint grab_timer_id = 0;
static guint anim_timer_id = 0;
static gint64 anim_start_us = 0;
static gboolean anim_closing = FALSE;
static double anim_ease = 1.0;
static gboolean is_quitting = FALSE;

static void free_message_item(gpointer data) {
    MessageItem *m = (MessageItem *)data;
    if (!m) return;
    if (m->time) free(m->time);
    if (m->sender) free(m->sender);
    if (m->body) free(m->body);
    g_free(m);
}

static void free_conversation_group(ConversationGroup *cg) {
    if (!cg) return;
    if (cg->app) free(cg->app);
    if (cg->base_name) free(cg->base_name);
    if (cg->icon_str) free(cg->icon_str);
    if (cg->messages) {
        g_list_free_full(cg->messages, free_message_item);
        cg->messages = NULL;
    }
    g_free(cg);
}

static void free_conversation_groups(void) {
    if (group_list) {
        g_list_free_full(group_list, (GDestroyNotify)free_conversation_group);
        group_list = NULL;
    }
}

static void release_seat_grab(void) {
    if (grab_timer_id != 0) {
        g_source_remove(grab_timer_id);
        grab_timer_id = 0;
    }
    GdkDisplay *disp = gdk_display_get_default();
    if (disp) {
        GdkSeat *seat = gdk_display_get_default_seat(disp);
        if (seat) {
            gdk_seat_ungrab(seat);
        }
    }
}

static gboolean anim_tick_cb(gpointer user_data) {
    (void)user_data;
    if (!main_window) {
        anim_timer_id = 0;
        return G_SOURCE_REMOVE;
    }

    gint64 now = g_get_monotonic_time();
    double duration_us = anim_closing ? 85000.0 : 120000.0;
    double t = (double)(now - anim_start_us) / duration_us;
    if (t < 0.0) t = 0.0;
    if (t > 1.0) t = 1.0;

    if (anim_closing) {
        double ease = 1.0 - (t * t);
        anim_ease = ease;
        gtk_widget_set_opacity(main_window, ease);
        if (root_box) {
            gtk_widget_set_opacity(root_box, ease);
        }
        gtk_widget_queue_draw(main_window);
        if (t >= 1.0) {
            anim_timer_id = 0;
            if (gtk_main_level() > 0) {
                gtk_main_quit();
            }
            return G_SOURCE_REMOVE;
        }
    } else {
        double u = 1.0 - t;
        double ease = 1.0 - (u * u * u);
        anim_ease = ease;
        gtk_widget_set_opacity(main_window, 0.35 + 0.65 * ease);
        if (root_box) {
            gtk_widget_set_opacity(root_box, 0.45 + 0.55 * ease);
        }
        gtk_widget_queue_draw(main_window);
        if (t >= 1.0) {
            anim_ease = 1.0;
            gtk_widget_set_opacity(main_window, 1.0);
            if (root_box) {
                gtk_widget_set_opacity(root_box, 1.0);
            }
            anim_timer_id = 0;
            return G_SOURCE_REMOVE;
        }
    }
    return G_SOURCE_CONTINUE;
}

static void start_open_animation(void) {
    if (!main_window) return;
    if (anim_timer_id != 0) {
        g_source_remove(anim_timer_id);
        anim_timer_id = 0;
    }
    anim_closing = FALSE;
    anim_ease = 0.0;
    anim_start_us = g_get_monotonic_time();
    gtk_widget_set_opacity(main_window, 0.35);
    if (root_box) {
        gtk_widget_set_opacity(root_box, 0.45);
    }
    anim_timer_id = g_timeout_add(16, anim_tick_cb, NULL);
}

static void safe_gtk_main_quit(void) {
    if (is_quitting) return;
    is_quitting = TRUE;
    if (anim_timer_id != 0) {
        g_source_remove(anim_timer_id);
        anim_timer_id = 0;
    }
    release_seat_grab();
    cleanup_lock_file();
    if (gtk_main_level() > 0) {
        gtk_main_quit();
    }
}

static void start_close_animation(void) {
    if (is_quitting) return;
    is_quitting = TRUE;
    release_seat_grab();
    cleanup_lock_file();
    if (!main_window || !gtk_widget_get_mapped(main_window) || gtk_main_level() <= 0) {
        if (gtk_main_level() > 0) {
            gtk_main_quit();
        }
        return;
    }
    if (anim_timer_id != 0) {
        g_source_remove(anim_timer_id);
        anim_timer_id = 0;
    }
    anim_closing = TRUE;
    anim_start_us = g_get_monotonic_time();
    anim_timer_id = g_timeout_add(16, anim_tick_cb, NULL);
}

static gboolean on_signal_quit(gpointer user_data) {
    (void)user_data;
    start_close_animation();
    return G_SOURCE_REMOVE;
}

static gboolean try_acquire_seat_grab(void) {
    if (!main_window || is_quitting) return TRUE;
    GdkWindow *gdk_win = gtk_widget_get_window(main_window);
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
    (void)user_data;
    if (is_quitting || try_acquire_seat_grab() || ++grab_retry_count >= 15) {
        grab_timer_id = 0;
        return G_SOURCE_REMOVE;
    }
    return G_SOURCE_CONTINUE;
}

static gboolean on_window_map(GtkWidget *widget, GdkEvent *event, gpointer user_data) {
    (void)widget;
    (void)event;
    (void)user_data;
    start_open_animation();
    if (!try_acquire_seat_grab() && grab_timer_id == 0) {
        grab_retry_count = 0;
        grab_timer_id = g_timeout_add(15, retry_seat_grab_cb, NULL);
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

static gboolean on_window_draw(GtkWidget *widget, cairo_t *cr, gpointer user_data) {
    (void)user_data;
    int width = gtk_widget_get_allocated_width(widget);
    int height = gtk_widget_get_allocated_height(widget);

    cairo_set_operator(cr, CAIRO_OPERATOR_CLEAR);
    cairo_paint(cr);
    cairo_set_operator(cr, CAIRO_OPERATOR_OVER);

    double min_scale = anim_closing ? 0.90 : 0.88;
    double ease = anim_ease;
    if (ease <= 0.0 && anim_timer_id == 0) ease = 1.0;
    double s = min_scale + (1.0 - min_scale) * ease;
    double cw = width * s;
    double ch = height * s;
    double x0 = (width - cw) / 2.0;
    double y0 = (height - ch) / 2.0;
    double x1 = x0 + cw;
    double y1 = y0 + ch;

    double radius = 16.0 * s;
    double degrees = G_PI / 180.0;

    cairo_new_sub_path(cr);
    cairo_arc(cr, x1 - radius, y0 + radius, radius, -90 * degrees, 0 * degrees);
    cairo_arc(cr, x1 - radius, y1 - radius, radius, 0 * degrees, 90 * degrees);
    cairo_arc(cr, x0 + radius, y1 - radius, radius, 90 * degrees, 180 * degrees);
    cairo_arc(cr, x0 + radius, y0 + radius, radius, 180 * degrees, 270 * degrees);
    cairo_close_path(cr);

    /* Dusk Horizon base (#181a2c at 0.95 opacity) */
    cairo_set_source_rgba(cr, 24.0 / 255.0, 26.0 / 255.0, 44.0 / 255.0, 0.95);
    cairo_fill_preserve(cr);

    /* Sunset horizon border (#f7b277) */
    cairo_set_source_rgba(cr, 247.0 / 255.0, 178.0 / 255.0, 119.0 / 255.0, 0.65);
    cairo_set_line_width(cr, 1.5);
    cairo_stroke(cr);

    return FALSE;
}

/* --------------------------------------------------------------------------
 * CSS Styling (Dusk Horizon — matched to wallpaper2.jpg)
 * -------------------------------------------------------------------------- */
static const char *STYLE_CSS =
"window.center-modal {\n"
"    background-color: transparent;\n"
"    border: none;\n"
"}\n"
"\n"
".header-bar {\n"
"    padding: 14px 18px 10px 18px;\n"
"    border-bottom: 1px solid rgba(52, 50, 82, 0.75);\n"
"}\n"
"\n"
".header-title {\n"
"    font-family: 'JetBrainsMono Nerd Font';\n"
"    font-size: 13pt;\n"
"    font-weight: bold;\n"
"    color: #f3e6dc;\n"
"}\n"
"\n"
".header-badge {\n"
"    background-color: rgba(247, 178, 119, 0.22);\n"
"    color: #f7b277;\n"
"    font-family: 'JetBrains Mono';\n"
"    font-size: 8.5pt;\n"
"    font-weight: bold;\n"
"    padding: 2px 8px;\n"
"    border-radius: 10px;\n"
"}\n"
"\n"
".btn-clear {\n"
"    background-color: rgba(235, 111, 124, 0.18);\n"
"    color: #eb6f7c;\n"
"    font-family: 'JetBrainsMono Nerd Font';\n"
"    font-size: 9pt;\n"
"    font-weight: bold;\n"
"    padding: 4px 12px;\n"
"    border-radius: 8px;\n"
"    border: 1px solid rgba(235, 111, 124, 0.4);\n"
"}\n"
".btn-clear:hover {\n"
"    background-color: rgba(235, 111, 124, 0.35);\n"
"    color: #fcf4eb;\n"
"}\n"
"\n"
".btn-close {\n"
"    background-color: transparent;\n"
"    color: #b8adc4;\n"
"    font-size: 11pt;\n"
"    font-weight: bold;\n"
"    padding: 4px 8px;\n"
"    border-radius: 6px;\n"
"    border: none;\n"
"}\n"
".btn-close:hover {\n"
"    background-color: rgba(235, 111, 124, 0.25);\n"
"    color: #eb6f7c;\n"
"}\n"
"\n"
".cards-container {\n"
"    padding: 12px 16px;\n"
"}\n"
"\n"
".notif-card {\n"
"    background-color: rgba(19, 21, 35, 0.78);\n"
"    border: 1px solid rgba(52, 50, 82, 0.7);\n"
"    border-radius: 10px;\n"
"    padding: 10px 14px;\n"
"    margin-bottom: 8px;\n"
"    transition: all 120ms ease;\n"
"}\n"
".notif-card:hover {\n"
"    background-color: rgba(35, 36, 59, 0.68);\n"
"    border-color: rgba(247, 178, 119, 0.55);\n"
"}\n"
"\n"
".card-header {\n"
"    margin-bottom: 6px;\n"
"}\n"
"\n"
".tag-pill {\n"
"    font-family: 'JetBrains Mono';\n"
"    font-size: 8pt;\n"
"    font-weight: bold;\n"
"    padding: 1px 6px;\n"
"    border-radius: 6px;\n"
"    margin-right: 6px;\n"
"}\n"
".tag-whatsapp  { background-color: rgba(141, 211, 158, 0.2); color: #8dd39e; }\n"
".tag-instagram { background-color: rgba(200, 132, 166, 0.22); color: #dba0bd; }\n"
".tag-discord   { background-color: rgba(123, 155, 224, 0.22); color: #9bb5eb; }\n"
".tag-power     { background-color: rgba(247, 178, 119, 0.22); color: #f7b277; }\n"
".tag-default   { background-color: rgba(142, 202, 230, 0.2); color: #8ecae6; }\n"
"\n"
".card-title {\n"
"    font-family: 'JetBrains Mono';\n"
"    font-size: 10pt;\n"
"    font-weight: bold;\n"
"    color: #f3e6dc;\n"
"}\n"
"\n"
".card-time {\n"
"    font-family: 'JetBrains Mono';\n"
"    font-size: 8pt;\n"
"    color: #7c6d8a;\n"
"}\n"
"\n"
".msg-line {\n"
"    font-family: 'JetBrains Mono';\n"
"    font-size: 9pt;\n"
"    color: #f3e6dc;\n"
"    margin-top: 3px;\n"
"}\n"
"\n"
".msg-sender {\n"
"    color: #f7b277;\n"
"    font-weight: bold;\n"
"}\n"
"\n"
".msg-subtext {\n"
"    color: #b8adc4;\n"
"}\n"
"\n"
".btn-dismiss-card {\n"
"    background-color: transparent;\n"
"    color: #7c6d8a;\n"
"    font-size: 9pt;\n"
"    padding: 2px 6px;\n"
"    border-radius: 4px;\n"
"    border: none;\n"
"}\n"
".btn-dismiss-card:hover {\n"
"    color: #eb6f7c;\n"
"    background-color: rgba(235, 111, 124, 0.2);\n"
"}\n"
"\n"
".btn-expand {\n"
"    background-color: rgba(35, 36, 59, 0.55);\n"
"    color: #f7b277;\n"
"    font-family: 'JetBrains Mono';\n"
"    font-size: 8.5pt;\n"
"    font-weight: bold;\n"
"    padding: 3px 8px;\n"
"    border-radius: 6px;\n"
"    border: none;\n"
"    margin: 4px 0px;\n"
"}\n"
".btn-expand:hover {\n"
"    background-color: rgba(247, 178, 119, 0.22);\n"
"}\n"
"\n"
".empty-state {\n"
"    padding: 40px 20px;\n"
"}\n"
".empty-icon {\n"
"    font-family: 'JetBrainsMono Nerd Font';\n"
"    font-size: 36pt;\n"
"    color: #7c6d8a;\n"
"}\n"
".empty-label {\n"
"    font-family: 'JetBrains Mono';\n"
"    font-size: 11pt;\n"
"    font-weight: bold;\n"
"    color: #f3e6dc;\n"
"    margin-top: 8px;\n"
"}\n"
".empty-sub {\n"
"    font-family: 'JetBrains Mono';\n"
"    font-size: 9pt;\n"
"    color: #7c6d8a;\n"
"}\n";

/* --------------------------------------------------------------------------
 * Normalization & Conversation Group Parsing
 * -------------------------------------------------------------------------- */
static char *normalize_app_name(const char *app_str) {
    if (!app_str) return strdup("System");
    char *low = g_ascii_strdown(app_str, -1);
    char *res = NULL;
    if (strstr(low, "whatsapp")) res = strdup("WhatsApp");
    else if (strstr(low, "instagram")) res = strdup("Instagram");
    else if (strstr(low, "discord") || strstr(low, "vesktop")) res = strdup("Discord");
    else if (strstr(low, "telegram")) res = strdup("Telegram");
    else if (strstr(low, "power") || strstr(low, "battery")) res = strdup("Power Manager");
    else res = strdup(app_str);
    g_free(low);
    return res;
}

static void extract_conversation_key(const char *norm_app, const char *sum_str, const char *bod_str,
                                     char **out_group, char **out_sender, char **out_body) {
    if (g_ascii_strcasecmp(norm_app, "Power Manager") == 0) {
        *out_group = strdup("Battery & Power Alerts");
        *out_sender = strdup("");
        *out_body = (bod_str && strlen(bod_str) > 0) ? g_strdup_printf("%s: %s", sum_str, bod_str) : strdup(sum_str);
        return;
    }

    const char *sum = sum_str ? sum_str : "";
    const char *bod = bod_str ? bod_str : "";

    /* Pattern: "Group • Sender" */
    const char *bullet = strstr(sum, " • ");
    if (bullet) {
        int grp_len = (int)(bullet - sum);
        char *grp = g_strndup(sum, grp_len);
        g_strstrip(grp);
        char *snd = strdup(bullet + strlen(" • "));
        g_strstrip(snd);

        /* Auto-heal corrupted legacy history entry where group had ": <Message>" and sender was generic app */
        if (g_ascii_strcasecmp(snd, norm_app) == 0 && strchr(grp, ':')) {
            const char *col = strchr(grp, ':');
            if (col && (col - grp) >= 2) {
                char *actual_grp = g_strndup(grp, (int)(col - grp));
                g_strstrip(actual_grp);
                char *actual_msg = strdup(col + 1);
                g_strstrip(actual_msg);

                *out_group = actual_grp;
                *out_sender = strdup(bod); /* bod contained the sender */
                *out_body = actual_msg;    /* actual message was inside group */
                free(grp);
                free(snd);
                return;
            }
        }

        *out_group = grp;
        *out_sender = snd;
        /* Strip sender prefix if body already has "Sender: " */
        char pfx[128];
        snprintf(pfx, sizeof(pfx), "%s: ", snd);
        if (g_str_has_prefix(bod, pfx)) {
            *out_body = strdup(bod + strlen(pfx));
        } else {
            *out_body = strdup(bod);
        }
        return;
    }

    /* Pattern: "Group (Sender)" in summary */
    size_t slen = strlen(sum);
    if (slen >= 6 && sum[slen - 1] == ')') {
        const char *open = strrchr(sum, '(');
        if (open && open > sum && *(open - 1) == ' ') {
            int gl = (int)((open - 1) - sum);
            int sl = (int)((sum + slen - 1) - (open + 1));
            if (gl >= 1 && sl >= 2 && sl <= 60) {
                char *grp = g_strndup(sum, gl);
                char *snd = g_strndup(open + 1, sl);
                g_strstrip(grp);
                g_strstrip(snd);
                if (grp[0] != '\0' && snd[0] != '\0' &&
                    g_ascii_strcasecmp(snd, norm_app) != 0 &&
                    g_ascii_strcasecmp(snd, "Twitter") != 0 &&
                    !strcasestr(snd, "message") && !strcasestr(snd, "unread") &&
                    !strchr(snd, '%')) {
                    *out_group = grp;
                    *out_sender = snd;
                    char pfx[128];
                    snprintf(pfx, sizeof(pfx), "%s: ", snd);
                    if (g_str_has_prefix(bod, pfx)) {
                        *out_body = strdup(bod + strlen(pfx));
                    } else {
                        *out_body = strdup(bod);
                    }
                    return;
                }
                g_free(grp);
                g_free(snd);
            }
        }
    }

    /* Pattern: "<Sender> to <Group>: <Message>" in bod */
    const char *to_in_bod = strcasestr(bod, " to ");
    if (to_in_bod && (to_in_bod - bod) >= 2 && (to_in_bod - bod) <= 48) {
        const char *grp_start = to_in_bod + 4;
        while (*grp_start == ' ') grp_start++;
        const char *col = strstr(grp_start, ": ");
        if (col && (col - grp_start) >= 2 && (col - grp_start) <= 48) {
            char *snd = g_strndup(bod, (int)(to_in_bod - bod));
            g_strstrip(snd);
            char *grp = g_strndup(grp_start, (int)(col - grp_start));
            g_strstrip(grp);
            int glen = (int)strlen(grp);
            while (glen > 0 && (grp[glen-1] == '.' || grp[glen-1] == ':' || grp[glen-1] == ',')) {
                grp[--glen] = '\0';
            }
            if (!strstr(grp, "://") &&
                strcasecmp(grp, "your group") != 0 &&
                strcasecmp(grp, "the group") != 0 &&
                strcasecmp(grp, "your message") != 0) {
                const char *msg = col + 2;
                while (*msg == ' ') msg++;
                *out_group = grp;
                *out_sender = snd;
                *out_body = strdup(msg);
                return;
            }
            g_free(snd);
            g_free(grp);
        }
    }

    /* Pattern: "Sender to Group" in summary */
    const char *to_kw = strcasestr(sum, " to ");
    if (to_kw && (to_kw - sum) >= 2) {
        char *snd = g_strndup(sum, (int)(to_kw - sum));
        g_strstrip(snd);
        char *grp = strdup(to_kw + 4);
        g_strstrip(grp);
        int glen = (int)strlen(grp);
        while (glen > 0 && (grp[glen-1] == '.' || grp[glen-1] == ':' || grp[glen-1] == ',')) {
            grp[--glen] = '\0';
        }
        *out_group = grp;
        *out_sender = snd;
        *out_body = strdup(bod);
        return;
    }

    /* Pattern: "Sent a ... to Group" in body */
    if (to_in_bod && (to_in_bod - bod) >= 3) {
        const char *grp_start = to_in_bod + 4;
        while (*grp_start == ' ') grp_start++;
        if (strlen(grp_start) > 0 && strcasecmp(grp_start, "your group") != 0 && strcasecmp(grp_start, "the group") != 0) {
            char *grp = strdup(grp_start);
            int glen = (int)strlen(grp);
            while (glen > 0 && (grp[glen-1] == '.' || grp[glen-1] == ':' || grp[glen-1] == ',')) {
                grp[--glen] = '\0';
            }
            *out_group = grp;
            *out_sender = strdup(sum);
            *out_body = g_strndup(bod, (int)(to_in_bod - bod));
            g_strstrip(*out_body);
            return;
        }
    }

    /* Pattern: "From •User•" or "From User" (e.g. Instagram DMs) */
    if ((g_str_has_prefix(bod, "From ") || g_str_has_prefix(bod, "from ")) &&
        (strlen(sum) == 0 || g_ascii_strcasecmp(sum, norm_app) == 0)) {
        const char *p = bod + 5;
        while (*p == ' ' || *p == '\t') p++;
        const char *b_start = strstr(p, "•");
        char sender[64] = {0};
        if (b_start) {
            const char *u = b_start + strlen("•");
            while (*u == ' ') u++;
            const char *b_end = strstr(u, "•");
            if (b_end && (b_end - u) > 0 && (b_end - u) < 60) {
                snprintf(sender, sizeof(sender), "%.*s", (int)(b_end - u), u);
                g_strstrip(sender);
            }
        }
        if (strlen(sender) == 0) {
            const char *col = strchr(p, ':');
            if (col && (col - p) < 60) {
                snprintf(sender, sizeof(sender), "%.*s", (int)(col - p), p);
            } else {
                snprintf(sender, sizeof(sender), "%s", p);
            }
            g_strstrip(sender);
        }
        if (strlen(sender) > 0) {
            *out_group = strdup(sender);
            *out_sender = strdup(sender);
            const char *col = strchr(bod, ':');
            if (col) {
                *out_body = strdup(col + 1);
                g_strstrip(*out_body);
            } else {
                *out_body = strdup("Sent a message");
            }
            return;
        }
    }

    /* Fallback: single chat */
    *out_group = strdup(sum);
    *out_sender = strdup("");
    *out_body = strdup(bod);

    /* If sender is empty, check if body begins with "Sender: Message" */
    const char *colon = strstr(bod, ": ");
    if (colon && (colon - bod) >= 2 && (colon - bod) < 40) {
        char *snd = g_strndup(bod, (int)(colon - bod));
        g_strstrip(snd);
        if (g_ascii_strcasecmp(snd, norm_app) != 0 && g_ascii_strcasecmp(snd, *out_group) != 0) {
            free(*out_sender);
            *out_sender = snd;
            free(*out_body);
            *out_body = strdup(colon + 2);
        } else {
            free(snd);
        }
    }
}

static const char *clean_message_body_sender_prefix(const char *body, const char *sender) {
    if (!body) return "";
    if (!sender || strlen(sender) == 0) return body;
    int s_len = (int)strlen(sender);
    if (g_ascii_strncasecmp(body, sender, s_len) == 0) {
        const char *p = body + s_len;
        if (*p == ':' || *p == ' ') {
            if (*p == ':') p++;
            while (*p == ' ') p++;
            return p;
        }
    }
    return body;
}

/* --------------------------------------------------------------------------
 * Avatar / Icon Loader with Circular Cropping
 * -------------------------------------------------------------------------- */
static GdkPixbuf *pixbuf_round_crop(GdkPixbuf *src, int size) {
    if (!src) return NULL;
    cairo_surface_t *surf = cairo_image_surface_create(CAIRO_FORMAT_ARGB32, size, size);
    cairo_t *cr = cairo_create(surf);

    double r = size / 2.0;
    cairo_arc(cr, r, r, r - 0.5, 0, 2 * M_PI);
    cairo_clip(cr);

    GdkPixbuf *scaled = gdk_pixbuf_scale_simple(src, size, size, GDK_INTERP_BILINEAR);
    gdk_cairo_set_source_pixbuf(cr, scaled, 0, 0);
    cairo_paint(cr);
    g_object_unref(scaled);

    /* Antialiased border ring */
    cairo_reset_clip(cr);
    cairo_arc(cr, r, r, r - 0.75, 0, 2 * M_PI);
    cairo_set_source_rgba(cr, 247.0/255.0, 178.0/255.0, 119.0/255.0, 0.50);
    cairo_set_line_width(cr, 1.2);
    cairo_stroke(cr);

    GdkPixbuf *res = gdk_pixbuf_get_from_surface(surf, 0, 0, size, size);
    cairo_destroy(cr);
    cairo_surface_destroy(surf);
    return res;
}

static GdkPixbuf *create_fallback_badge(const char *app, const char *title, int size) {
    cairo_surface_t *surf = cairo_image_surface_create(CAIRO_FORMAT_ARGB32, size, size);
    cairo_t *cr = cairo_create(surf);

    double r = size / 2.0;
    cairo_arc(cr, r, r, r, 0, 2 * M_PI);

    char *low = g_ascii_strdown(app ? app : "", -1);
    if (strstr(low, "whatsapp")) {
        cairo_set_source_rgb(cr, 141.0/255.0, 211.0/255.0, 158.0/255.0);
    } else if (strstr(low, "instagram")) {
        cairo_set_source_rgb(cr, 200.0/255.0, 132.0/255.0, 166.0/255.0);
    } else if (strstr(low, "discord")) {
        cairo_set_source_rgb(cr, 123.0/255.0, 155.0/255.0, 224.0/255.0);
    } else if (strstr(low, "power")) {
        cairo_set_source_rgb(cr, 247.0/255.0, 178.0/255.0, 119.0/255.0);
    } else {
        cairo_set_source_rgb(cr, 142.0/255.0, 202.0/255.0, 230.0/255.0);
    }
    g_free(low);

    cairo_fill_preserve(cr);
    cairo_set_source_rgba(cr, 19.0/255.0, 21.0/255.0, 35.0/255.0, 0.4);
    cairo_set_line_width(cr, 1.5);
    cairo_stroke(cr);

    /* Draw initial letter */
    char letter[2] = {0};
    if (title && strlen(title) > 0) letter[0] = (char)g_ascii_toupper(title[0]);
    else letter[0] = (char)g_ascii_toupper(app ? app[0] : 'N');

    cairo_select_font_face(cr, "JetBrains Mono", CAIRO_FONT_SLANT_NORMAL, CAIRO_FONT_WEIGHT_BOLD);
    cairo_set_font_size(cr, size * 0.48);
    cairo_set_source_rgb(cr, 19.0/255.0, 21.0/255.0, 35.0/255.0);

    cairo_text_extents_t ext;
    cairo_text_extents(cr, letter, &ext);
    cairo_move_to(cr, r - ext.width/2.0 - ext.x_bearing, r - ext.height/2.0 - ext.y_bearing);
    cairo_show_text(cr, letter);

    GdkPixbuf *res = gdk_pixbuf_get_from_surface(surf, 0, 0, size, size);
    cairo_destroy(cr);
    cairo_surface_destroy(surf);
    return res;
}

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

static GdkPixbuf *load_themed_icon_with_fallbacks(const char *app, int size) {
    const char *candidates[6] = {0};
    int ccount = 0;

    char *low = g_ascii_strdown(app ? app : "", -1);
    if (strstr(low, "whatsapp")) {
        candidates[ccount++] = "whatsapp-desktop";
        candidates[ccount++] = "whatsapp";
        candidates[ccount++] = "whatsapp-for-linux";
    } else if (strstr(low, "instagram")) {
        candidates[ccount++] = "instagram";
    } else if (strstr(low, "discord") || strstr(low, "vesktop")) {
        candidates[ccount++] = "discord";
        candidates[ccount++] = "com.discordapp.Discord";
    } else if (strstr(low, "telegram")) {
        candidates[ccount++] = "telegram";
        candidates[ccount++] = "telegram-desktop";
    } else if (strstr(low, "spotify")) {
        candidates[ccount++] = "spotify";
        candidates[ccount++] = "spotify-client";
    } else if (strstr(low, "youtube")) {
        candidates[ccount++] = "youtube";
    } else if (strstr(low, "power") || strstr(low, "battery")) {
        candidates[ccount++] = "battery-charging";
        candidates[ccount++] = "battery-good";
    } else if (strstr(low, "alarm")) {
        candidates[ccount++] = "alarm-clock";
    }
    candidates[ccount++] = "preferences-desktop-notification-bell";
    g_free(low);

    GtkIconTheme *def_theme = gtk_icon_theme_get_default();
    if (def_theme) {
        for (int c = 0; c < ccount; c++) {
            if (gtk_icon_theme_has_icon(def_theme, candidates[c])) {
                GdkPixbuf *raw = gtk_icon_theme_load_icon(def_theme, candidates[c], size, GTK_ICON_LOOKUP_FORCE_SIZE, NULL);
                if (raw) {
                    GdkPixbuf *res = pixbuf_round_crop(raw, size);
                    g_object_unref(raw);
                    return res;
                }
            }
        }
    }

    static const char *dirs[] = {
        "/usr/share/icons/Catppuccin-Mocha/apps/64",
        "/usr/share/icons/Catppuccin-Mocha/apps/48",
        "/usr/share/icons/Catppuccin-Mocha/status/48",
        "/usr/share/icons/Papirus/48x48/apps",
        "/usr/share/icons/Papirus/48x48/status",
        "/usr/share/icons/TokyoNight-SE/48x48/apps",
        "/usr/share/icons/Candy/apps/scalable",
        "/usr/share/icons/hicolor/48x48/apps",
        "/usr/share/icons/hicolor/scalable/apps",
        NULL
    };
    static const char *exts[] = { ".svg", ".png", NULL };
    char path[512];
    for (int c = 0; c < ccount; c++) {
        for (int d = 0; dirs[d]; d++) {
            for (int e = 0; exts[e]; e++) {
                snprintf(path, sizeof(path), "%s/%s%s", dirs[d], candidates[c], exts[e]);
                if (access(path, R_OK) == 0) {
                    GdkPixbuf *raw = gdk_pixbuf_new_from_file_at_scale(path, size, size, TRUE, NULL);
                    if (raw) {
                        GdkPixbuf *res = pixbuf_round_crop(raw, size);
                        g_object_unref(raw);
                        return res;
                    }
                }
            }
        }
    }
    return NULL;
}

static GdkPixbuf *load_avatar_or_icon(const char *app, const char *group, const char *sender, const char *icon_hint, int size) {
    const char *a = app ? app : "app";
    char avatar_path[512];
    gboolean is_group = ((group && sender && strlen(group) > 0 && strlen(sender) > 0 &&
                          g_ascii_strcasecmp(group, sender) != 0) ||
                         (group && is_group_indicator_string(group)));

    /* 1. For a Group Chat, prioritize dedicated Group Icon */
    if (is_group) {
        char grp_name[128] = {0};
        int pos = 0;
        for (int i = 0; a[i] && pos < 15; i++) {
            if (g_ascii_isalnum(a[i])) grp_name[pos++] = (char)g_ascii_tolower(a[i]);
        }
        grp_name[pos++] = '_';
        for (int i = 0; group[i] && pos < 60; i++) {
            if (g_ascii_isalnum(group[i])) grp_name[pos++] = (char)g_ascii_tolower(group[i]);
            else grp_name[pos++] = '_';
        }
        grp_name[pos] = '\0';

        char filename[160];
        snprintf(filename, sizeof(filename), "%s.png", grp_name);
        snprintf(avatar_path, sizeof(avatar_path), "%s/%s", AVATAR_DIR, filename);

        if (access(avatar_path, R_OK) == 0) {
            if (group_avatar_matches_individual_contact(AVATAR_DIR, a, filename)) {
                unlink(avatar_path);
            } else {
                GdkPixbuf *raw = gdk_pixbuf_new_from_file(avatar_path, NULL);
                if (raw) {
                    GdkPixbuf *res = pixbuf_round_crop(raw, size);
                    g_object_unref(raw);
                    return res;
                }
            }
        }

        /* Group icon not found: fallback cleanly to app icon or initial badge, never sender's photo */
        GdkPixbuf *themed = load_themed_icon_with_fallbacks(app, size);
        if (themed) return themed;
        return create_fallback_badge(app, group, size);
    }

    /* 2. For Direct Messages / 1-on-1 contact, check contact avatar */
    const char *target = (sender && strlen(sender) > 0) ? sender : group;
    if (target && strlen(target) > 0 && !is_group_indicator_string(target) &&
        g_ascii_strcasecmp(target, a) != 0 && g_ascii_strcasecmp(target, "Direct Message") != 0) {
        char clean_name[128] = {0};
        int pos = 0;
        for (int i = 0; a[i] && pos < 15; i++) {
            if (g_ascii_isalnum(a[i])) clean_name[pos++] = (char)g_ascii_tolower(a[i]);
        }
        clean_name[pos++] = '_';
        for (int i = 0; target[i] && pos < 60; i++) {
            if (g_ascii_isalnum(target[i])) clean_name[pos++] = (char)g_ascii_tolower(target[i]);
            else clean_name[pos++] = '_';
        }
        clean_name[pos] = '\0';

        snprintf(avatar_path, sizeof(avatar_path), "%s/%s.png", AVATAR_DIR, clean_name);
        if (access(avatar_path, R_OK) == 0) {
            GdkPixbuf *raw = gdk_pixbuf_new_from_file(avatar_path, NULL);
            if (raw) {
                GdkPixbuf *res = pixbuf_round_crop(raw, size);
                g_object_unref(raw);
                return res;
            }
        }
    }

    /* Check icon hint if it is a real file path */
    if (icon_hint && icon_hint[0] == '/' && access(icon_hint, R_OK) == 0) {
        GdkPixbuf *raw = gdk_pixbuf_new_from_file(icon_hint, NULL);
        if (raw) {
            GdkPixbuf *res = pixbuf_round_crop(raw, size);
            g_object_unref(raw);
            return res;
        }
    }

    /* Fallback: load standard system icon across themes */
    GdkPixbuf *themed = load_themed_icon_with_fallbacks(app, size);
    if (themed) return themed;

    /* Last resort fallback: elegant circular badge with initial */
    return create_fallback_badge(app, group, size);
}

static void update_polybar_notif_badge(void) {
    if (fork() == 0) {
        setsid();
        execlp("polybar-msg", "polybar-msg", "action", "#notif.hook.0", NULL);
        _exit(0);
    }
}

/* --------------------------------------------------------------------------
 * History File Management
 * -------------------------------------------------------------------------- */
static void remove_group_from_history(const char *target_app, const char *target_group, gboolean last_for_app) {
    if (access(HISTORY_FILE, F_OK) != 0) return;

    FILE *f = fopen(HISTORY_FILE, "r");
    if (!f) return;

    char *lines[1024];
    int count = 0;
    char buf[1024];

    while (fgets(buf, sizeof(buf), f) && count < 1024) {
        char *line = strdup(buf);
        char *p = strdup(buf);
        char *p_app = NULL, *p_sum = NULL, *p_bod = NULL;

        char *token = strtok(p, "|");
        int idx = 0;
        while (token) {
            if (idx == 1) p_app = token;
            else if (idx == 2) p_sum = token;
            else if (idx == 3) p_bod = token;
            token = strtok(NULL, "|");
            idx++;
        }

        if (p_app && p_sum) {
            char *norm_app = normalize_app_name(p_app);
            char *grp = NULL, *snd = NULL, *bod = NULL;
            extract_conversation_key(norm_app, p_sum, p_bod, &grp, &snd, &bod);

            gboolean is_dm_fallback = (g_ascii_strcasecmp(grp, norm_app) == 0);
            gboolean match_app = (g_ascii_strcasecmp(norm_app, target_app) == 0);
            gboolean match_grp = (g_ascii_strcasecmp(grp, target_group) == 0) ||
                                 (is_dm_fallback && g_ascii_strcasecmp(target_group, "Direct Message") == 0) ||
                                 (is_dm_fallback && last_for_app);

            if (match_app && match_grp) {
                free(line);
                free(p);
                free(norm_app);
                free(grp); free(snd); free(bod);
                continue;
            }
            free(norm_app);
            free(grp); free(snd); free(bod);
        }

        lines[count++] = line;
        free(p);
    }
    fclose(f);

    if (count == 0) {
        unlink(HISTORY_FILE);
    } else {
        f = fopen(HISTORY_FILE, "w");
        if (f) {
            for (int i = 0; i < count; i++) {
                fputs(lines[i], f);
                free(lines[i]);
            }
            fclose(f);
        }
    }

    update_polybar_notif_badge();
}

static gboolean is_last_group_for_app(const char *app, const ConversationGroup *exclude_cg, const GList *exclude_msgs) {
    for (GList *l = group_list; l != NULL; l = l->next) {
        ConversationGroup *other = (ConversationGroup *)l->data;
        if (!other) continue;
        if (exclude_cg && other == exclude_cg) continue;
        if (exclude_msgs && other->messages == exclude_msgs) continue;
        if (g_ascii_strcasecmp(other->app, app) == 0) {
            return FALSE;
        }
    }
    return TRUE;
}

static void activate_conversation(const char *app, const char *group, GList *messages) {
    /* Copy messages to clipboard */
    GString *text = g_string_new("");
    for (GList *l = messages; l != NULL; l = l->next) {
        MessageItem *m = (MessageItem *)l->data;
        if (m->sender && strlen(m->sender) > 0) {
            g_string_append_printf(text, "%s: %s\n", m->sender, m->body);
        } else {
            g_string_append_printf(text, "%s\n", m->body);
        }
    }

    GtkClipboard *cb = gtk_clipboard_get(GDK_SELECTION_CLIPBOARD);
    gtk_clipboard_set_text(cb, text->str, -1);
    g_string_free(text, TRUE);

    release_seat_grab();

    /* Open links if found in latest message */
    if (messages) {
        MessageItem *last = (MessageItem *)g_list_last(messages)->data;
        if (last && last->body && strstr(last->body, "http")) {
            const char *p = strstr(last->body, "http");
            if (!strstr(p, "web.whatsapp.com") && !strstr(p, "instagram.com")) {
                char url[512] = {0};
                int i = 0;
                while (p[i] && p[i] != ' ' && p[i] != '\n' && p[i] != '\t' && p[i] != '"' && p[i] != '\'' && i < 510) {
                    url[i] = p[i];
                    i++;
                }
                url[i] = '\0';
                if (fork() == 0) {
                    setsid();
                    execlp("xdg-open", "xdg-open", url, NULL);
                    _exit(0);
                }
            }
        }
    }

    /* Focus app window via sys-control */
    if (fork() == 0) {
        setsid();
        char *sys_ctrl = resolve_binary("sys-control");
        execlp(sys_ctrl, "sys-control", "--activate", app, group, NULL);
        g_free(sys_ctrl);
        _exit(1);
    }

    remove_group_from_history(app, group, is_last_group_for_app(app, NULL, messages));
    safe_gtk_main_quit();
}

/* --------------------------------------------------------------------------
 * Card Dismiss Callback
 * -------------------------------------------------------------------------- */
static void dismiss_card(ConversationGroup *cg) {
    remove_group_from_history(cg->app, cg->base_name, is_last_group_for_app(cg->app, cg, NULL));
    group_list = g_list_remove(group_list, cg);

    if (cg->card_widget) {
        gtk_widget_destroy(cg->card_widget);
        cg->card_widget = NULL;
    }

    free_conversation_group(cg);
    malloc_trim(0);

    /* Update unread badge */
    int total_unread = g_list_length(group_list);
    if (total_unread > 0) {
        char buf[32];
        snprintf(buf, sizeof(buf), "%d unread", total_unread);
        gtk_label_set_text(GTK_LABEL(unread_badge), buf);
    } else {
        gtk_widget_hide(unread_badge);

        /* Show empty state */
        GtkWidget *empty_box = gtk_box_new(GTK_ORIENTATION_VERTICAL, 4);
        gtk_style_context_add_class(gtk_widget_get_style_context(empty_box), "empty-state");
        gtk_widget_set_halign(empty_box, GTK_ALIGN_CENTER);
        gtk_widget_set_valign(empty_box, GTK_ALIGN_CENTER);

        GtkWidget *lbl_icon = gtk_label_new("󰂛");
        gtk_style_context_add_class(gtk_widget_get_style_context(lbl_icon), "empty-icon");
        gtk_box_pack_start(GTK_BOX(empty_box), lbl_icon, FALSE, FALSE, 0);

        GtkWidget *lbl_txt = gtk_label_new("No missed notifications");
        gtk_style_context_add_class(gtk_widget_get_style_context(lbl_txt), "empty-label");
        gtk_box_pack_start(GTK_BOX(empty_box), lbl_txt, FALSE, FALSE, 0);

        GtkWidget *lbl_sub = gtk_label_new("You're all caught up!");
        gtk_style_context_add_class(gtk_widget_get_style_context(lbl_sub), "empty-sub");
        gtk_box_pack_start(GTK_BOX(empty_box), lbl_sub, FALSE, FALSE, 0);

        gtk_box_pack_start(GTK_BOX(cards_box), empty_box, TRUE, TRUE, 20);
        gtk_widget_show_all(empty_box);
    }
}

/* --------------------------------------------------------------------------
 * Toggle Expand / Collapse (>5 messages)
 * -------------------------------------------------------------------------- */
static void toggle_expand(GtkButton *btn, ConversationGroup *cg) {
    (void)btn;
    cg->expanded = !cg->expanded;
    gtk_revealer_set_reveal_child(GTK_REVEALER(cg->revealer), cg->expanded);

    if (cg->expanded) {
        gtk_button_set_label(GTK_BUTTON(cg->toggle_btn), "▲ Hide earlier messages");
    } else {
        char buf[64];
        snprintf(buf, sizeof(buf), "▼ Show %d earlier messages", cg->msg_count - 5);
        gtk_button_set_label(GTK_BUTTON(cg->toggle_btn), buf);
    }
}

/* --------------------------------------------------------------------------
 * Card Mouse Event Handler
 * -------------------------------------------------------------------------- */
static gboolean on_card_button_press(GtkWidget *widget, GdkEventButton *event, ConversationGroup *cg) {
    (void)widget;
    if (event->type == GDK_BUTTON_PRESS) {
        if (event->button == GDK_BUTTON_PRIMARY || event->button == GDK_BUTTON_MIDDLE) {
            /* Left Click or Middle Click: Dismiss card silently */
            dismiss_card(cg);
            return TRUE;
        } else if (event->button == GDK_BUTTON_SECONDARY) {
            /* Right Click: Focus app & activate conversation */
            activate_conversation(cg->app, cg->base_name, cg->messages);
            return TRUE;
        }
    }
    return FALSE;
}

static void on_dismiss_btn_clicked(GtkButton *btn, ConversationGroup *cg) {
    (void)btn;
    dismiss_card(cg);
}

static void on_clear_all_clicked(GtkButton *btn, gpointer data) {
    (void)btn; (void)data;
    if (fork() == 0) {
        setsid();
        char *sys_ntf = resolve_binary("sys-notif");
        execlp(sys_ntf, "sys-notif", "--clear", NULL);
        g_free(sys_ntf);
        _exit(1);
    }
    start_close_animation();
}

static gboolean on_key_press(GtkWidget *widget, GdkEventKey *event, gpointer user_data) {
    (void)widget; (void)user_data;
    if (event->keyval == GDK_KEY_Escape) {
        start_close_animation();
        return TRUE;
    }
    return FALSE;
}

static char *safe_markup_escape(const char *str) {
    if (!str) return g_strdup("");
    char *valid = g_utf8_make_valid(str, -1);
    char *escaped = g_markup_escape_text(valid, -1);
    g_free(valid);
    return escaped;
}

/* --------------------------------------------------------------------------
 * Parse History & Build Groups
 * -------------------------------------------------------------------------- */
static void load_history_groups(void) {
    if (access(HISTORY_FILE, F_OK) != 0) return;

    FILE *f = fopen(HISTORY_FILE, "r");
    if (!f) return;

    char buf[1024];
    while (fgets(buf, sizeof(buf), f)) {
        char *line = g_strdup(buf);
        g_strstrip(line);
        if (strlen(line) == 0) { g_free(line); continue; }

        char *parts[5] = {0};
        char *token = strtok(line, "|");
        int idx = 0;
        while (token && idx < 5) {
            parts[idx++] = token;
            token = strtok(NULL, "|");
        }

        if (idx < 3) { g_free(line); continue; }

        const char *time_str = parts[0];
        const char *app_str  = parts[1];
        const char *sum_str  = parts[2];
        const char *bod_str  = (idx > 3) ? parts[3] : "";
        const char *icon_str = (idx > 4) ? parts[4] : "";

        /* Drop internal confirmation and transient system status daemon spam */
        char *low_app = g_ascii_strdown(app_str, -1);
        char *low_sum = g_ascii_strdown(sum_str, -1);
        char *low_bod = g_ascii_strdown(bod_str, -1);
        gboolean drop_entry = FALSE;
        if (strstr(low_app, "sys-alarm")) {
            if (!strstr(low_sum, "alarm ringing") && !strstr(low_sum, "wake")) {
                drop_entry = TRUE;
            }
        } else if (g_str_has_prefix(low_app, "sys-") ||
                   strstr(low_app, "power") || strstr(low_app, "battery") ||
                   strstr(low_app, "bluetooth") || strstr(low_app, "network") ||
                   strstr(low_app, "compositor") || strstr(low_app, "picom") ||
                   strstr(low_app, "sxhkd")) {
            drop_entry = TRUE;
        }
        if (strstr(low_sum, "history cleared") || strstr(low_sum, "notification dismissed") ||
            strstr(low_sum, "no missed notifications") || strstr(low_sum, "screenshot captured") ||
            strstr(low_sum, "touchpad") || strstr(low_sum, "task complete") ||
            strstr(low_sum, "r700 optimized") || strstr(low_sum, "script fixed")) {
            drop_entry = TRUE;
        }

        /* Drop Instagram unread/unseen notifications and anonymous generic reel/reaction spam */
        if (strstr(low_sum, "unread message") || strstr(low_bod, "unread message") ||
            strstr(low_sum, "unseen notification") || strstr(low_bod, "unseen notification") ||
            (g_ascii_strcasecmp(app_str, sum_str) == 0 &&
             (g_str_has_prefix(low_bod, "sent a reel") || g_str_has_prefix(low_bod, "sent you a reel") ||
              g_str_has_prefix(low_bod, "liked your") || g_str_has_prefix(low_bod, "reacted ")))) {
            drop_entry = TRUE;
        }
        g_free(low_app); g_free(low_sum); g_free(low_bod);
        if (drop_entry) {
            g_free(line);
            continue;
        }

        char *norm_app = normalize_app_name(app_str);
        char *grp = NULL, *snd = NULL, *bod = NULL;
        extract_conversation_key(norm_app, sum_str, bod_str, &grp, &snd, &bod);

        /* Find existing conversation group */
        ConversationGroup *target_cg = NULL;
        for (GList *l = group_list; l != NULL; l = l->next) {
            ConversationGroup *cg = (ConversationGroup *)l->data;
            if (g_ascii_strcasecmp(cg->app, norm_app) == 0 &&
                g_ascii_strcasecmp(cg->base_name, grp) == 0) {
                target_cg = cg;
                break;
            }
        }

        if (!target_cg && g_ascii_strcasecmp(grp, norm_app) == 0) {
            for (GList *l = g_list_last(group_list); l != NULL; l = l->prev) {
                ConversationGroup *cg = (ConversationGroup *)l->data;
                if (g_ascii_strcasecmp(cg->app, norm_app) == 0) {
                    target_cg = cg;
                    break;
                }
            }
        }

        if (!target_cg) {
            target_cg = g_new0(ConversationGroup, 1);
            target_cg->app = strdup(norm_app);
            target_cg->base_name = (g_ascii_strcasecmp(grp, norm_app) == 0) ? strdup("Direct Message") : strdup(grp);
            target_cg->icon_str = (icon_str && strlen(icon_str) > 0) ? strdup(icon_str) : NULL;
            target_cg->messages = NULL;
            target_cg->msg_count = 0;
            target_cg->expanded = FALSE;
            group_list = g_list_append(group_list, target_cg);
        }

        MessageItem *m = g_new0(MessageItem, 1);
        m->time = strdup(time_str);
        m->sender = strdup(snd);
        m->body = strdup(bod);
        target_cg->messages = g_list_append(target_cg->messages, m);
        target_cg->msg_count++;

        if (icon_str && strlen(icon_str) > 0 && (!target_cg->icon_str || access(target_cg->icon_str, R_OK) != 0)) {
            if (target_cg->icon_str) free(target_cg->icon_str);
            target_cg->icon_str = strdup(icon_str);
        }

        free(norm_app);
        free(grp); free(snd); free(bod);
        g_free(line);
    }
    fclose(f);
}

/* --------------------------------------------------------------------------
 * Create Single Unified Block Widget for a Conversation
 * -------------------------------------------------------------------------- */
static GtkWidget *create_conversation_card(ConversationGroup *cg) {
    GtkWidget *event_box = gtk_event_box_new();
    gtk_event_box_set_above_child(GTK_EVENT_BOX(event_box), FALSE);

    GtkWidget *card = gtk_box_new(GTK_ORIENTATION_VERTICAL, 4);
    gtk_style_context_add_class(gtk_widget_get_style_context(card), "notif-card");
    gtk_container_add(GTK_CONTAINER(event_box), card);

    /* 1. Card Header */
    GtkWidget *header = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 10);
    gtk_style_context_add_class(gtk_widget_get_style_context(header), "card-header");

    /* PFP or App Icon */
    MessageItem *latest_m = (MessageItem *)g_list_last(cg->messages)->data;
    GdkPixbuf *pb = load_avatar_or_icon(cg->app, cg->base_name, latest_m ? latest_m->sender : NULL, cg->icon_str, 34);
    if (pb) {
        GtkWidget *img = gtk_image_new_from_pixbuf(pb);
        gtk_box_pack_start(GTK_BOX(header), img, FALSE, FALSE, 0);
        g_object_unref(pb);
    }

    /* Titles & Info */
    GtkWidget *title_box = gtk_box_new(GTK_ORIENTATION_VERTICAL, 2);

    GtkWidget *top_row = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 6);

    /* App Tag Pill */
    GtkWidget *pill = gtk_label_new(cg->app);
    GtkStyleContext *p_ctx = gtk_widget_get_style_context(pill);
    gtk_style_context_add_class(p_ctx, "tag-pill");
    char *low_app = g_ascii_strdown(cg->app, -1);
    if (strstr(low_app, "whatsapp")) gtk_style_context_add_class(p_ctx, "tag-whatsapp");
    else if (strstr(low_app, "instagram")) gtk_style_context_add_class(p_ctx, "tag-instagram");
    else if (strstr(low_app, "discord")) gtk_style_context_add_class(p_ctx, "tag-discord");
    else if (strstr(low_app, "power")) gtk_style_context_add_class(p_ctx, "tag-power");
    else gtk_style_context_add_class(p_ctx, "tag-default");
    g_free(low_app);
    gtk_box_pack_start(GTK_BOX(top_row), pill, FALSE, FALSE, 0);

    /* Conversation Title */
    GtkWidget *lbl_title = gtk_label_new(cg->base_name);
    gtk_style_context_add_class(gtk_widget_get_style_context(lbl_title), "card-title");
    gtk_label_set_xalign(GTK_LABEL(lbl_title), 0.0);
    gtk_box_pack_start(GTK_BOX(top_row), lbl_title, FALSE, FALSE, 0);

    /* Message Count Badge if > 1 */
    if (cg->msg_count > 1) {
        char count_buf[32];
        snprintf(count_buf, sizeof(count_buf), "(%d msgs)", cg->msg_count);
        GtkWidget *lbl_count = gtk_label_new(count_buf);
        gtk_style_context_add_class(gtk_widget_get_style_context(lbl_count), "header-badge");
        gtk_box_pack_start(GTK_BOX(top_row), lbl_count, FALSE, FALSE, 0);
    }

    /* Timestamp */
    if (latest_m && latest_m->time) {
        GtkWidget *lbl_time = gtk_label_new(latest_m->time);
        gtk_style_context_add_class(gtk_widget_get_style_context(lbl_time), "card-time");
        gtk_box_pack_start(GTK_BOX(top_row), lbl_time, FALSE, FALSE, 0);
    }

    gtk_box_pack_start(GTK_BOX(title_box), top_row, FALSE, FALSE, 0);
    gtk_box_pack_start(GTK_BOX(header), title_box, TRUE, TRUE, 0);

    /* Dismiss Button ✕ */
    GtkWidget *btn_dismiss = gtk_button_new_with_label("✕");
    gtk_style_context_add_class(gtk_widget_get_style_context(btn_dismiss), "btn-dismiss-card");
    g_signal_connect(btn_dismiss, "clicked", G_CALLBACK(on_dismiss_btn_clicked), cg);
    gtk_box_pack_end(GTK_BOX(header), btn_dismiss, FALSE, FALSE, 0);

    gtk_box_pack_start(GTK_BOX(card), header, FALSE, FALSE, 0);

    /* 2. Messages Layout */
    int total = cg->msg_count;

    if (total > 5) {
        /* Earlier messages inside Revealer */
        cg->revealer = gtk_revealer_new();
        gtk_revealer_set_transition_type(GTK_REVEALER(cg->revealer), GTK_REVEALER_TRANSITION_TYPE_SLIDE_DOWN);
        gtk_revealer_set_transition_duration(GTK_REVEALER(cg->revealer), 150);

        GtkWidget *rev_box = gtk_box_new(GTK_ORIENTATION_VERTICAL, 3);
        int earlier_count = total - 5;
        int idx = 0;
        for (GList *l = cg->messages; l != NULL && idx < earlier_count; l = l->next, idx++) {
            MessageItem *m = (MessageItem *)l->data;
            const char *clean_b = clean_message_body_sender_prefix(m->body, m->sender);
            char *esc_sender = safe_markup_escape(m->sender);
            char *esc_body = safe_markup_escape(clean_b);
            char *line_str = NULL;
            if (m->sender && strlen(m->sender) > 0 && g_ascii_strcasecmp(m->sender, cg->app) != 0) {
                line_str = g_strdup_printf("• <span foreground='#f7b277'><b>%s:</b></span> <span foreground='#b8adc4'>%s</span>",
                                           esc_sender, esc_body);
            } else {
                line_str = g_strdup_printf("• <span foreground='#b8adc4'>%s</span>", esc_body);
            }
            g_free(esc_sender);
            g_free(esc_body);

            GtkWidget *lbl = gtk_label_new(NULL);
            gtk_label_set_markup(GTK_LABEL(lbl), line_str);
            gtk_label_set_line_wrap(GTK_LABEL(lbl), TRUE);
            gtk_label_set_line_wrap_mode(GTK_LABEL(lbl), PANGO_WRAP_WORD_CHAR);
            gtk_label_set_xalign(GTK_LABEL(lbl), 0.0);
            gtk_box_pack_start(GTK_BOX(rev_box), lbl, FALSE, FALSE, 0);
            g_free(line_str);
        }
        gtk_container_add(GTK_CONTAINER(cg->revealer), rev_box);
        gtk_box_pack_start(GTK_BOX(card), cg->revealer, FALSE, FALSE, 0);

        /* Expand/Collapse Toggle Button */
        char toggle_lbl[64];
        snprintf(toggle_lbl, sizeof(toggle_lbl), "▼ Show %d earlier messages", earlier_count);
        cg->toggle_btn = gtk_button_new_with_label(toggle_lbl);
        gtk_style_context_add_class(gtk_widget_get_style_context(cg->toggle_btn), "btn-expand");
        g_signal_connect(cg->toggle_btn, "clicked", G_CALLBACK(toggle_expand), cg);
        gtk_box_pack_start(GTK_BOX(card), cg->toggle_btn, FALSE, FALSE, 0);

        /* Latest 5 messages */
        GList *latest_start = g_list_nth(cg->messages, earlier_count);
        for (GList *l = latest_start; l != NULL; l = l->next) {
            MessageItem *m = (MessageItem *)l->data;
            const char *clean_b = clean_message_body_sender_prefix(m->body, m->sender);
            char *esc_sender = safe_markup_escape(m->sender);
            char *esc_body = safe_markup_escape(clean_b);
            char *line_str = NULL;
            if (m->sender && strlen(m->sender) > 0 && g_ascii_strcasecmp(m->sender, cg->app) != 0) {
                line_str = g_strdup_printf("• <span foreground='#f7b277'><b>%s:</b></span> %s",
                                           esc_sender, esc_body);
            } else {
                line_str = g_strdup_printf("• %s", esc_body);
            }
            g_free(esc_sender);
            g_free(esc_body);

            GtkWidget *lbl = gtk_label_new(NULL);
            gtk_label_set_markup(GTK_LABEL(lbl), line_str);
            gtk_label_set_line_wrap(GTK_LABEL(lbl), TRUE);
            gtk_label_set_line_wrap_mode(GTK_LABEL(lbl), PANGO_WRAP_WORD_CHAR);
            gtk_label_set_xalign(GTK_LABEL(lbl), 0.0);
            gtk_box_pack_start(GTK_BOX(card), lbl, FALSE, FALSE, 0);
            g_free(line_str);
        }
    } else {
        /* All messages shown directly inside this single block without truncation */
        for (GList *l = cg->messages; l != NULL; l = l->next) {
            MessageItem *m = (MessageItem *)l->data;
            const char *clean_b = clean_message_body_sender_prefix(m->body, m->sender);
            char *esc_sender = safe_markup_escape(m->sender);
            char *esc_body = safe_markup_escape(clean_b);
            char *line_str = NULL;
            if (m->sender && strlen(m->sender) > 0 && g_ascii_strcasecmp(m->sender, cg->app) != 0) {
                line_str = g_strdup_printf("• <span foreground='#f7b277'><b>%s:</b></span> %s",
                                           esc_sender, esc_body);
            } else {
                line_str = g_strdup_printf("• %s", esc_body);
            }
            g_free(esc_sender);
            g_free(esc_body);

            GtkWidget *lbl = gtk_label_new(NULL);
            gtk_label_set_markup(GTK_LABEL(lbl), line_str);
            gtk_label_set_line_wrap(GTK_LABEL(lbl), TRUE);
            gtk_label_set_line_wrap_mode(GTK_LABEL(lbl), PANGO_WRAP_WORD_CHAR);
            gtk_label_set_xalign(GTK_LABEL(lbl), 0.0);
            gtk_box_pack_start(GTK_BOX(card), lbl, FALSE, FALSE, 0);
            g_free(line_str);
        }
    }

    g_signal_connect(event_box, "button-press-event", G_CALLBACK(on_card_button_press), cg);
    cg->card_widget = event_box;

    return event_box;
}

/* --------------------------------------------------------------------------
 * Main Window Creation
 * -------------------------------------------------------------------------- */
int main(int argc, char *argv[]) {
    g_lock_file = get_pid_file_path();

    /* Fast toggle check: if an instance is already running, toggle close */
    FILE *pf = fopen(g_lock_file, "r");
    if (pf) {
        pid_t existing_pid = 0;
        if (fscanf(pf, "%d", &existing_pid) == 1 && existing_pid > 0) {
            if (kill(existing_pid, 0) == 0 && existing_pid != getpid()) {
                kill(existing_pid, SIGTERM);
                fclose(pf);
                cleanup_lock_file();
                g_free(g_lock_file);
                g_lock_file = NULL;
                return 0;
            }
        }
        fclose(pf);
    }

    pf = fopen(g_lock_file, "w");
    if (pf) {
        fprintf(pf, "%d\n", getpid());
        fclose(pf);
    }
    atexit(cleanup_lock_file);

    gtk_init(&argc, &argv);

    /* Ensure GtkRevealer slide/crossfade transitions are enabled */
    GtkSettings *gtk_settings = gtk_settings_get_default();
    if (gtk_settings) {
        g_object_set(gtk_settings, "gtk-enable-animations", TRUE, NULL);
    }

    /* Signal handlers for clean termination */
    g_unix_signal_add(SIGINT, on_signal_quit, NULL);
    g_unix_signal_add(SIGTERM, on_signal_quit, NULL);

    /* Load CSS */
    GtkCssProvider *provider = gtk_css_provider_new();
    gtk_css_provider_load_from_data(provider, STYLE_CSS, -1, NULL);
    gtk_style_context_add_provider_for_screen(
        gdk_screen_get_default(),
        GTK_STYLE_PROVIDER(provider),
        GTK_STYLE_PROVIDER_PRIORITY_APPLICATION
    );
    g_object_unref(provider);

    /* Create Centered Modal Window with RGBA visual for crisp rounded Dusk Horizon corners */
    main_window = gtk_window_new(GTK_WINDOW_TOPLEVEL);
    gtk_window_set_title(GTK_WINDOW(main_window), "Notification Center");
    g_set_prgname("sys-notif-center");
    gtk_window_set_role(GTK_WINDOW(main_window), "sys-notif-center");
    gtk_window_set_type_hint(GTK_WINDOW(main_window), GDK_WINDOW_TYPE_HINT_DIALOG);
    gtk_window_set_default_size(GTK_WINDOW(main_window), 680, 520);
    gtk_window_set_position(GTK_WINDOW(main_window), GTK_WIN_POS_CENTER_ALWAYS);
    gtk_window_set_decorated(GTK_WINDOW(main_window), FALSE);
    gtk_window_set_skip_taskbar_hint(GTK_WINDOW(main_window), TRUE);
    gtk_window_set_skip_pager_hint(GTK_WINDOW(main_window), TRUE);
    gtk_window_set_keep_above(GTK_WINDOW(main_window), TRUE);

    GdkScreen *screen = gtk_widget_get_screen(main_window);
    GdkVisual *visual = gdk_screen_get_rgba_visual(screen);
    if (visual && gdk_screen_is_composited(screen)) {
        gtk_widget_set_visual(main_window, visual);
    }
    gtk_widget_set_app_paintable(main_window, TRUE);

    /* Click-outside auto-dismiss (hover-safe with focus_follows_pointer) */
    gtk_widget_add_events(main_window, GDK_BUTTON_PRESS_MASK);
    g_signal_connect(main_window, "draw", G_CALLBACK(on_window_draw), NULL);
    g_signal_connect(main_window, "button-press-event", G_CALLBACK(on_window_button_press), NULL);
    g_signal_connect(main_window, "map-event", G_CALLBACK(on_window_map), NULL);

    GtkStyleContext *win_ctx = gtk_widget_get_style_context(main_window);
    gtk_style_context_add_class(win_ctx, "center-modal");

    root_box = gtk_box_new(GTK_ORIENTATION_VERTICAL, 0);
    gtk_container_add(GTK_CONTAINER(main_window), root_box);

    /* 1. Header Bar */
    GtkWidget *header_bar = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 12);
    gtk_style_context_add_class(gtk_widget_get_style_context(header_bar), "header-bar");

    GtkWidget *lbl_header = gtk_label_new("󰂚 Notifications");
    gtk_style_context_add_class(gtk_widget_get_style_context(lbl_header), "header-title");
    gtk_box_pack_start(GTK_BOX(header_bar), lbl_header, FALSE, FALSE, 0);

    unread_badge = gtk_label_new("");
    gtk_style_context_add_class(gtk_widget_get_style_context(unread_badge), "header-badge");
    gtk_box_pack_start(GTK_BOX(header_bar), unread_badge, FALSE, FALSE, 0);

    /* Clear All button */
    GtkWidget *btn_clear = gtk_button_new_with_label("󰎟 Clear All");
    gtk_style_context_add_class(gtk_widget_get_style_context(btn_clear), "btn-clear");
    g_signal_connect(btn_clear, "clicked", G_CALLBACK(on_clear_all_clicked), NULL);
    gtk_box_pack_end(GTK_BOX(header_bar), btn_clear, FALSE, FALSE, 0);

    /* Close button ✕ */
    GtkWidget *btn_close = gtk_button_new_with_label("✕");
    gtk_style_context_add_class(gtk_widget_get_style_context(btn_close), "btn-close");
    g_signal_connect_swapped(btn_close, "clicked", G_CALLBACK(start_close_animation), NULL);
    gtk_box_pack_end(GTK_BOX(header_bar), btn_close, FALSE, FALSE, 4);

    gtk_box_pack_start(GTK_BOX(root_box), header_bar, FALSE, FALSE, 0);

    /* 2. Scrollable Body */
    GtkWidget *scrolled = gtk_scrolled_window_new(NULL, NULL);
    gtk_scrolled_window_set_policy(GTK_SCROLLED_WINDOW(scrolled), GTK_POLICY_NEVER, GTK_POLICY_AUTOMATIC);
    gtk_widget_set_vexpand(scrolled, TRUE);

    cards_box = gtk_box_new(GTK_ORIENTATION_VERTICAL, 0);
    gtk_style_context_add_class(gtk_widget_get_style_context(cards_box), "cards-container");
    gtk_container_add(GTK_CONTAINER(scrolled), cards_box);
    gtk_box_pack_start(GTK_BOX(root_box), scrolled, TRUE, TRUE, 0);

    /* Load history */
    load_history_groups();

    /* Reverse to show newest conversation on top */
    group_list = g_list_reverse(group_list);

    int total_unread = g_list_length(group_list);
    if (total_unread > 0) {
        char badge_buf[32];
        snprintf(badge_buf, sizeof(badge_buf), "%d unread", total_unread);
        gtk_label_set_text(GTK_LABEL(unread_badge), badge_buf);
        gtk_widget_show(unread_badge);

        for (GList *l = group_list; l != NULL; l = l->next) {
            ConversationGroup *cg = (ConversationGroup *)l->data;
            GtkWidget *card = create_conversation_card(cg);
            gtk_box_pack_start(GTK_BOX(cards_box), card, FALSE, FALSE, 0);
        }
    } else {
        gtk_widget_hide(unread_badge);

        /* Empty state */
        GtkWidget *empty_box = gtk_box_new(GTK_ORIENTATION_VERTICAL, 4);
        gtk_style_context_add_class(gtk_widget_get_style_context(empty_box), "empty-state");
        gtk_widget_set_halign(empty_box, GTK_ALIGN_CENTER);
        gtk_widget_set_valign(empty_box, GTK_ALIGN_CENTER);

        GtkWidget *lbl_icon = gtk_label_new("󰂛");
        gtk_style_context_add_class(gtk_widget_get_style_context(lbl_icon), "empty-icon");
        gtk_box_pack_start(GTK_BOX(empty_box), lbl_icon, FALSE, FALSE, 0);

        GtkWidget *lbl_txt = gtk_label_new("No missed notifications");
        gtk_style_context_add_class(gtk_widget_get_style_context(lbl_txt), "empty-label");
        gtk_box_pack_start(GTK_BOX(empty_box), lbl_txt, FALSE, FALSE, 0);

        GtkWidget *lbl_sub = gtk_label_new("You're all caught up!");
        gtk_style_context_add_class(gtk_widget_get_style_context(lbl_sub), "empty-sub");
        gtk_box_pack_start(GTK_BOX(empty_box), lbl_sub, FALSE, FALSE, 0);

        gtk_box_pack_start(GTK_BOX(cards_box), empty_box, TRUE, TRUE, 20);
    }

    g_signal_connect(main_window, "key-press-event", G_CALLBACK(on_key_press), NULL);
    g_signal_connect(main_window, "destroy", G_CALLBACK(safe_gtk_main_quit), NULL);

    gtk_widget_show_all(main_window);
    malloc_trim(0);
    gtk_main();

    if (main_window && GTK_IS_WIDGET(main_window)) {
        gtk_widget_destroy(main_window);
        main_window = NULL;
    }

    free_conversation_groups();

    cleanup_lock_file();
    if (g_lock_file) {
        g_free(g_lock_file);
        g_lock_file = NULL;
    }
    if (g_history_file) {
        g_free(g_history_file);
        g_history_file = NULL;
    }
    if (g_avatar_dir) {
        g_free(g_avatar_dir);
        g_avatar_dir = NULL;
    }

    return 0;
}
