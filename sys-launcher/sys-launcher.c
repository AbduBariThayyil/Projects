/* =========================================================================
 * sys-launcher: Blazing-Fast Native C/GTK3 Application Launcher & Toggler
 * Unified dual-mode launcher replacing Rofi script sprawl with instant GIO
 * indexing, Catppuccin Mocha/Dracula styling, and sub-millisecond execution.
 * ========================================================================= */

#define _GNU_SOURCE
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <strings.h>
#include <unistd.h>
#include <glib.h>
#include <glib/gstdio.h>
#include <gio/gio.h>
#include <gio/gdesktopappinfo.h>
#include <gio/gunixsocketaddress.h>
#include <gtk/gtk.h>
#include <gdk/gdk.h>

#define VERSION "1.3.0"
#define LAUNCHER_WIDTH 780
#define LAUNCHER_HEIGHT 480
#define LAUNCHER_COLS 3

typedef struct {
    char *id;            /* Desktop ID, e.g. "firefox.desktop" */
    char *name;          /* Human readable name */
    char *comment;       /* Comment / Description */
    char *executable;    /* Exec binary / args */
    char *lower_name;    /* Cached lowercase for instant searching */
    char *lower_comment;
    char *lower_exec;
    char *lower_id;
    char *norm_name;     /* Cached alphanumeric lowercase for multi-token fuzzy search */
    char *norm_id;
    char *norm_exec;
    GIcon *icon;
    guint launch_count;  /* Frecency launch count */
    gboolean is_hidden;
    gboolean is_terminal;
    GAppInfo *info;
    GtkWidget *row_widget;
    GtkWidget *icon_img;
    GtkWidget *badge_label;
    GtkWidget *subtitle_label;
    gboolean icon_loaded;
} AppItem;

typedef struct {
    gboolean is_toggle_mode;
    gboolean is_daemon;
    gboolean apps_dirty;
    GtkWidget *window;
    GtkWidget *main_box;
    GtkWidget *entry;
    GtkWidget *flowbox;
    GtkWidget *scrolled_window;
    GtkWidget *footer_hint;
    GtkWidget *cmd_row;
    GtkWidget *cmd_title_label;
    GtkWidget *cmd_subtitle_label;
    GPtrArray *apps;
    char *current_query;
    guint grab_retry_count;
    guint grab_timer_id;
    guint anim_timer_id;
    guint icon_idle_id;
    guint icon_next_idx;
    gint64 anim_start_us;
    gboolean anim_closing;
    double anim_ease;
    GSocketService *ipc_service;
    GAppInfoMonitor *app_monitor;
} LauncherState;

static LauncherState app_state = {0};
static gboolean is_quitting = FALSE;
static GHashTable *frecency_map = NULL;
static char *frecency_file_path = NULL;

/* -------------------------------------------------------------------------
 * Forward Declarations
 * ------------------------------------------------------------------------- */
static void safe_quit(void);
static void init_frecency(void);
static void save_frecency(void);
static void record_app_launch(const char *desktop_id);
static void free_frecency(void);
static void position_window_on_active_monitor(GtkWindow *window, int width, int height);
static void execute_shell_command(void);
static void populate_apps(void);
static void free_apps(void);
static gint compute_app_score(AppItem *app, const char *query);
static gboolean app_matches_query(AppItem *app, const char *query);
static GPtrArray *get_sorted_visible_apps(void);
static void select_first_visible_row(GtkFlowBox *box);
static void navigate_list(GtkFlowBox *box, int direction);
static gboolean set_desktop_file_visibility(const char *desktop_id, gboolean hide);
static void launch_app(AppItem *app);
static void launch_terminal_app(const char *cmdline, const char *fallback_exec);
static void toggle_app(AppItem *app, GtkFlowBox *box);
static void hide_app_from_launcher(AppItem *app, GtkFlowBox *box);

/* -------------------------------------------------------------------------
 * Seat Grab & Clean Lifecycle Helper
 * ------------------------------------------------------------------------- */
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

static void hide_daemon_window(void) {
    if (app_state.anim_timer_id != 0) {
        g_source_remove(app_state.anim_timer_id);
        app_state.anim_timer_id = 0;
    }
    release_seat_grab();
    app_state.anim_closing = FALSE;
    app_state.anim_ease = 1.0;
    is_quitting = FALSE;
    if (app_state.window) {
        gtk_widget_set_opacity(app_state.window, 1.0);
        if (app_state.main_box) {
            gtk_widget_set_opacity(app_state.main_box, 1.0);
        }
        gtk_widget_hide(app_state.window);
    }
}

static void safe_quit(void) {
    if (app_state.is_daemon) {
        hide_daemon_window();
        return;
    }
    if (is_quitting) return;
    is_quitting = TRUE;
    if (app_state.icon_idle_id != 0) {
        g_source_remove(app_state.icon_idle_id);
        app_state.icon_idle_id = 0;
    }
    if (app_state.anim_timer_id != 0) {
        g_source_remove(app_state.anim_timer_id);
        app_state.anim_timer_id = 0;
    }
    release_seat_grab();
    if (gtk_main_level() > 0) {
        gtk_main_quit();
    }
}

static GdkPixbuf *load_icon_from_theme_dirs(const char *icon_name, int size) {
    if (!icon_name || icon_name[0] == '\0') return NULL;
    if (icon_name[0] == '/' && access(icon_name, R_OK) == 0) {
        return gdk_pixbuf_new_from_file_at_scale(icon_name, size, size, TRUE, NULL);
    }
    static const char *dirs[] = {
        "/home/vibecoder/.local/share/icons",
        "/home/vibecoder/.local/share/icons/hicolor/48x48/apps",
        "/home/vibecoder/.local/share/icons/hicolor/scalable/apps",
        "/usr/share/icons/Catppuccin-Mocha/apps/64",
        "/usr/share/icons/Catppuccin-Mocha/apps/48",
        "/usr/share/icons/Papirus/48x48/apps",
        "/usr/share/icons/Papirus/48x48/categories",
        "/usr/share/icons/TokyoNight-SE/48x48/apps",
        "/usr/share/icons/Candy/apps/scalable",
        "/usr/share/icons/hicolor/48x48/apps",
        "/usr/share/icons/hicolor/scalable/apps",
        "/usr/share/pixmaps",
        NULL
    };
    static const char *exts[] = { ".svg", ".png", "", NULL };
    char path[512];
    for (int d = 0; dirs[d]; d++) {
        for (int e = 0; exts[e]; e++) {
            snprintf(path, sizeof(path), "%s/%s%s", dirs[d], icon_name, exts[e]);
            if (access(path, R_OK) == 0) {
                GdkPixbuf *pb = gdk_pixbuf_new_from_file_at_scale(path, size, size, TRUE, NULL);
                if (pb) return pb;
            }
        }
    }
    return NULL;
}

static void set_app_icon_with_fallback(GtkImage *img, GIcon *gicon) {
    GtkIconTheme *def_theme = gtk_icon_theme_get_default();
    if (gicon && def_theme) {
        GtkIconInfo *info = gtk_icon_theme_lookup_by_gicon(def_theme, gicon, 32, GTK_ICON_LOOKUP_FORCE_SIZE);
        if (info) {
            g_object_unref(info);
            gtk_image_set_from_gicon(img, gicon, GTK_ICON_SIZE_DND);
            return;
        }
        if (G_IS_THEMED_ICON(gicon)) {
            const char * const *names = g_themed_icon_get_names(G_THEMED_ICON(gicon));
            for (int i = 0; names && names[i]; i++) {
                GdkPixbuf *pb = load_icon_from_theme_dirs(names[i], 32);
                if (pb) {
                    gtk_image_set_from_pixbuf(img, pb);
                    g_object_unref(pb);
                    return;
                }
            }
        } else if (G_IS_FILE_ICON(gicon)) {
            GFile *f = g_file_icon_get_file(G_FILE_ICON(gicon));
            char *fpath = f ? g_file_get_path(f) : NULL;
            if (fpath) {
                GdkPixbuf *pb = gdk_pixbuf_new_from_file_at_scale(fpath, 32, 32, TRUE, NULL);
                g_free(fpath);
                if (pb) {
                    gtk_image_set_from_pixbuf(img, pb);
                    g_object_unref(pb);
                    return;
                }
            }
        }
    }
    gtk_image_set_from_icon_name(img, "application-x-executable", GTK_ICON_SIZE_DND);
}

/* Defer SVG icon rasterization until after Frame 1 paints so launcher never maps invisible */
static gboolean lazy_load_icons_cb(gpointer user_data) {
    (void)user_data;
    if (is_quitting || !app_state.apps) {
        app_state.icon_idle_id = 0;
        return G_SOURCE_REMOVE;
    }

    guint loaded = 0;
    while (app_state.icon_next_idx < app_state.apps->len && loaded < 16) {
        AppItem *app = g_ptr_array_index(app_state.apps, app_state.icon_next_idx++);
        if (!app || app->icon_loaded || !app->icon_img) continue;
        app->icon_loaded = TRUE;
        set_app_icon_with_fallback(GTK_IMAGE(app->icon_img), app->icon);
        loaded++;
    }

    if (app_state.icon_next_idx >= app_state.apps->len) {
        app_state.icon_idle_id = 0;
        return G_SOURCE_REMOVE;
    }
    return G_SOURCE_CONTINUE;
}

static gboolean anim_tick_cb(gpointer user_data) {
    (void)user_data;
    if (!app_state.window || !app_state.anim_closing) {
        app_state.anim_timer_id = 0;
        return G_SOURCE_REMOVE;
    }

    gint64 now = g_get_monotonic_time();
    double t = (double)(now - app_state.anim_start_us) / 80000.0;
    if (t < 0.0) t = 0.0;
    if (t > 1.0) t = 1.0;

    double ease = 1.0 - (t * t);
    app_state.anim_ease = ease;
    gtk_widget_set_opacity(app_state.window, ease);
    if (app_state.main_box) {
        gtk_widget_set_opacity(app_state.main_box, ease);
    }
    gtk_widget_queue_draw(app_state.window);
    if (t >= 1.0) {
        app_state.anim_timer_id = 0;
        if (app_state.is_daemon) {
            hide_daemon_window();
        } else if (gtk_main_level() > 0) {
            gtk_main_quit();
        }
        return G_SOURCE_REMOVE;
    }
    return G_SOURCE_CONTINUE;
}

static void start_close_animation(void) {
    if (is_quitting) return;
    is_quitting = TRUE;
    if (!app_state.is_daemon && app_state.icon_idle_id != 0) {
        g_source_remove(app_state.icon_idle_id);
        app_state.icon_idle_id = 0;
    }
    release_seat_grab();
    if (!app_state.window || !gtk_widget_get_mapped(app_state.window) || gtk_main_level() <= 0) {
        if (app_state.is_daemon) {
            hide_daemon_window();
        } else if (gtk_main_level() > 0) {
            gtk_main_quit();
        }
        return;
    }
    if (app_state.anim_timer_id != 0) {
        g_source_remove(app_state.anim_timer_id);
        app_state.anim_timer_id = 0;
    }
    app_state.anim_closing = TRUE;
    app_state.anim_start_us = g_get_monotonic_time();
    app_state.anim_timer_id = g_timeout_add(16, anim_tick_cb, NULL);
}

/* -------------------------------------------------------------------------
 * Frecency & Usage Tracking (~/.cache/sys-launcher/frecency.txt)
 * ------------------------------------------------------------------------- */
static void init_frecency(void) {
    char *cache_dir = g_build_filename(g_get_user_cache_dir(), "sys-launcher", NULL);
    g_mkdir_with_parents(cache_dir, 0755);
    frecency_file_path = g_build_filename(cache_dir, "frecency.txt", NULL);
    g_free(cache_dir);

    frecency_map = g_hash_table_new_full(g_str_hash, g_str_equal, g_free, NULL);

    char *contents = NULL;
    gsize length = 0;
    if (g_file_get_contents(frecency_file_path, &contents, &length, NULL)) {
        char **lines = g_strsplit(contents, "\n", -1);
        for (int i = 0; lines[i]; i++) {
            char *line = g_strstrip(lines[i]);
            if (!*line || line[0] == '#') continue;
            char *space = strchr(line, ' ');
            if (space) {
                *space = '\0';
                char *id = g_strstrip(line);
                char *cnt_str = g_strstrip(space + 1);
                if (*id && *cnt_str) {
                    guint count = (guint)g_ascii_strtoull(cnt_str, NULL, 10);
                    g_hash_table_insert(frecency_map, g_strdup(id), GUINT_TO_POINTER(count));
                }
            }
        }
        g_strfreev(lines);
        g_free(contents);
    }
}

static void save_frecency(void) {
    if (!frecency_map || !frecency_file_path) return;

    GString *out = g_string_new("");
    GHashTableIter iter;
    gpointer key, value;
    g_hash_table_iter_init(&iter, frecency_map);
    while (g_hash_table_iter_next(&iter, &key, &value)) {
        const char *id = (const char *)key;
        guint count = GPOINTER_TO_UINT(value);
        if (count > 0) {
            g_string_append_printf(out, "%s %u\n", id, count);
        }
    }

    g_file_set_contents(frecency_file_path, out->str, (gssize)out->len, NULL);
    g_string_free(out, TRUE);
}

static void record_app_launch(const char *desktop_id) {
    if (!desktop_id || !*desktop_id) return;
    if (!frecency_map) {
        init_frecency();
    }

    gpointer val = g_hash_table_lookup(frecency_map, desktop_id);
    guint count = val ? GPOINTER_TO_UINT(val) + 1 : 1;
    g_hash_table_insert(frecency_map, g_strdup(desktop_id), GUINT_TO_POINTER(count));

    save_frecency();
}

static void free_frecency(void) {
    if (frecency_map) {
        g_hash_table_destroy(frecency_map);
        frecency_map = NULL;
    }
    g_free(frecency_file_path);
    frecency_file_path = NULL;
}

/* -------------------------------------------------------------------------
 * Active Monitor Centering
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
    if (!mon) {
        mon = gdk_display_get_primary_monitor(display);
    }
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

/* -------------------------------------------------------------------------
 * Dedicated Shell Command Execution (! or > Prefix)
 * ------------------------------------------------------------------------- */
static void execute_shell_command(void) {
    const char *q = app_state.current_query;
    if (!q || (*q != '!' && *q != '>')) return;

    const char *cmd = q + 1;
    while (*cmd == ' ' || *cmd == '\t') cmd++;

    if (*cmd == '\0') {
        return;
    }

    char *argv[] = {
        (char *)"/bin/sh",
        (char *)"-c",
        (char *)cmd,
        NULL
    };

    GError *err = NULL;
    if (!g_spawn_async(NULL, argv, NULL, G_SPAWN_SEARCH_PATH, NULL, NULL, NULL, &err)) {
        if (err) {
            g_warning("Failed to execute shell command '%s': %s", cmd, err->message);
            g_error_free(err);
        }
    }

    safe_quit();
}

/* -------------------------------------------------------------------------
 * String Normalization & Fast Fuzzy / Word Matching
 * ------------------------------------------------------------------------- */
static char *normalize_str(const char *str) {
    if (!str) return NULL;
    GString *res = g_string_new("");
    for (const char *p = str; *p; p++) {
        if (g_ascii_isalnum(*p)) {
            g_string_append_c(res, g_ascii_tolower(*p));
        }
    }
    return g_string_free(res, FALSE);
}

static gboolean contains_token(const char *haystack, const char *token) {
    if (!haystack || !token || !*token) return FALSE;
    return (strstr(haystack, token) != NULL);
}

static gboolean word_has_prefix(const char *haystack, const char *prefix) {
    if (!haystack || !prefix || !*prefix) return FALSE;
    const char *p = haystack;
    gsize plen = strlen(prefix);
    gboolean at_word_start = TRUE;

    while (*p) {
        if (!g_ascii_isalnum(*p)) {
            at_word_start = TRUE;
            p++;
            continue;
        }
        if (at_word_start) {
            if (g_ascii_strncasecmp(p, prefix, plen) == 0) {
                return TRUE;
            }
            at_word_start = FALSE;
        }
        p++;
    }
    return FALSE;
}

static gboolean fuzzy_match_token(const char *haystack, const char *token) {
    if (!token || !*token) return TRUE;
    if (!haystack || !*haystack) return FALSE;
    while (*token && *haystack) {
        if (g_ascii_tolower(*token) == g_ascii_tolower(*haystack)) {
            token++;
        }
        haystack++;
    }
    return (*token == '\0');
}

static gboolean app_matches_query(AppItem *app, const char *query) {
    if (query && (*query == '!' || *query == '>')) {
        return FALSE;
    }
    if (!app_state.is_toggle_mode && app->is_hidden) {
        return FALSE;
    }
    if (!query || !*query) {
        return TRUE;
    }

    /* Fast path: normalized query substring match across name, exec, or id */
    char *norm_q = normalize_str(query);
    if (norm_q && *norm_q) {
        if ((app->norm_name && strstr(app->norm_name, norm_q)) ||
            (app->norm_exec && strstr(app->norm_exec, norm_q)) ||
            (app->norm_id && strstr(app->norm_id, norm_q)) ||
            (app->norm_name && fuzzy_match_token(app->norm_name, norm_q))) {
            g_free(norm_q);
            return TRUE;
        }
    }
    g_free(norm_q);

    char **tokens = g_strsplit_set(query, " \t\r\n", -1);
    gboolean all_matched = TRUE;
    for (int i = 0; tokens[i]; i++) {
        if (tokens[i][0] == '\0') continue;
        char *tok = g_ascii_strdown(tokens[i], -1);
        gboolean tok_match = FALSE;
        if (contains_token(app->lower_name, tok) ||
            contains_token(app->lower_comment, tok) ||
            contains_token(app->lower_exec, tok) ||
            contains_token(app->lower_id, tok) ||
            word_has_prefix(app->lower_name, tok) ||
            fuzzy_match_token(app->lower_name, tok)) {
            tok_match = TRUE;
        }
        g_free(tok);
        if (!tok_match) {
            all_matched = FALSE;
            break;
        }
    }
    g_strfreev(tokens);
    return all_matched;
}

static gint compute_app_score(AppItem *app, const char *query) {
    if (!query || !*query) return 0;
    char *q = g_ascii_strdown(query, -1);
    g_strstrip(q);
    if (!*q) {
        g_free(q);
        return 0;
    }

    gint score = 0;
    char *norm_q = normalize_str(q);

    /* 1. Whole query exact / prefix / substring matches */
    if (g_strcmp0(app->lower_name, q) == 0) {
        score += 30000;
    } else if (app->norm_name && norm_q && *norm_q && g_strcmp0(app->norm_name, norm_q) == 0) {
        /* Normalized exact match across word boundaries (e.g. "fire fox" -> "firefox", "code oss" -> "Code - OSS") */
        score += 25000;
    } else if (g_str_has_prefix(app->lower_name, q)) {
        score += 20000;
    } else if (app->norm_name && norm_q && *norm_q && g_str_has_prefix(app->norm_name, norm_q)) {
        score += 18000;
    } else if (strstr(app->lower_name, q)) {
        score += 15000;
    } else if (app->norm_name && norm_q && *norm_q && strstr(app->norm_name, norm_q)) {
        score += 12000;
    } else if (app->norm_exec && norm_q && *norm_q && g_strcmp0(app->norm_exec, norm_q) == 0) {
        score += 11000;
    } else if (app->norm_id && norm_q && *norm_q && strstr(app->norm_id, norm_q)) {
        score += 10000;
    } else if (app->norm_name && norm_q && *norm_q && fuzzy_match_token(app->norm_name, norm_q)) {
        score += 5000;
    }

    /* 2. Multi-token decomposition scoring */
    char **tokens = g_strsplit_set(q, " \t\r\n", -1);
    int token_count = 0;
    int tokens_in_name = 0;
    int tokens_matched = 0;

    for (int i = 0; tokens[i]; i++) {
        if (tokens[i][0] == '\0') continue;
        token_count++;
        const char *tok = tokens[i];

        if (g_strcmp0(app->lower_name, tok) == 0) {
            score += 6000;
            tokens_in_name++;
            tokens_matched++;
        } else if (word_has_prefix(app->lower_name, tok)) {
            score += 4500;
            tokens_in_name++;
            tokens_matched++;
        } else if (g_str_has_prefix(app->lower_name, tok)) {
            score += 3500;
            tokens_in_name++;
            tokens_matched++;
        } else if (strstr(app->lower_name, tok)) {
            score += 2500;
            tokens_in_name++;
            tokens_matched++;
        } else if (fuzzy_match_token(app->lower_name, tok)) {
            score += 1500;
            tokens_in_name++;
            tokens_matched++;
        } else if (word_has_prefix(app->lower_id, tok) || g_str_has_prefix(app->lower_id, tok)) {
            score += 1500;
            tokens_matched++;
        } else if (strstr(app->lower_id, tok)) {
            score += 1000;
            tokens_matched++;
        } else if (word_has_prefix(app->lower_exec, tok) || g_str_has_prefix(app->lower_exec, tok)) {
            score += 1200;
            tokens_matched++;
        } else if (strstr(app->lower_exec, tok)) {
            score += 800;
            tokens_matched++;
        } else if (strstr(app->lower_comment, tok)) {
            score += 600;
            tokens_matched++;
        } else if (fuzzy_match_token(app->lower_comment, tok)) {
            score += 300;
            tokens_matched++;
        }
    }

    if (token_count > 1) {
        if (tokens_in_name == token_count) {
            score += 12000; /* All tokens matched in app name! */
        } else if (tokens_matched == token_count) {
            score += 6000;  /* All tokens matched across fields! */
        }
    }

    /* 3. Frecency bonus (+ count * 150, capped at 6000) */
    if (score > 0 && app->launch_count > 0) {
        gint bonus = (gint)app->launch_count * 150;
        if (bonus > 6000) bonus = 6000;
        score += bonus;
    }

    g_strfreev(tokens);
    g_free(norm_q);
    g_free(q);

    return score;
}

static gint compare_app_items(gconstpointer a, gconstpointer b) {
    AppItem *app_a = *(AppItem **)a;
    AppItem *app_b = *(AppItem **)b;
    if (app_state.current_query && *app_state.current_query) {
        gint score_a = compute_app_score(app_a, app_state.current_query);
        gint score_b = compute_app_score(app_b, app_state.current_query);
        if (score_a != score_b) {
            return score_b - score_a; /* Higher score first */
        }
        if (app_a->launch_count != app_b->launch_count) {
            return (gint)app_b->launch_count - (gint)app_a->launch_count;
        }
    } else {
        /* Empty query: strictly alphabetical order */
        const char *na = app_a->lower_name ? app_a->lower_name : (app_a->name ? app_a->name : app_a->id);
        const char *nb = app_b->lower_name ? app_b->lower_name : (app_b->name ? app_b->name : app_b->id);
        gint cmp = g_utf8_collate(na, nb);
        if (cmp != 0) return cmp;
    }
    return g_utf8_collate(app_a->name ? app_a->name : app_a->id,
                          app_b->name ? app_b->name : app_b->id);
}

static GPtrArray *get_sorted_visible_apps(void) {
    GPtrArray *arr = g_ptr_array_new();
    if (!app_state.apps) return arr;

    const char *q = app_state.current_query;
    if (q && (*q == '!' || *q == '>')) {
        return arr;
    }

    for (guint i = 0; i < app_state.apps->len; i++) {
        AppItem *app = g_ptr_array_index(app_state.apps, i);
        if (app_matches_query(app, app_state.current_query)) {
            g_ptr_array_add(arr, app);
        }
    }
    g_ptr_array_sort(arr, compare_app_items);
    return arr;
}

static gint sort_func(GtkFlowBoxChild *child1, GtkFlowBoxChild *child2, gpointer user_data) {
    (void)user_data;
    if (app_state.cmd_row) {
        if (child1 == GTK_FLOW_BOX_CHILD(app_state.cmd_row)) return -1;
        if (child2 == GTK_FLOW_BOX_CHILD(app_state.cmd_row)) return 1;
    }

    AppItem *a = g_object_get_data(G_OBJECT(child1), "app_item");
    AppItem *b = g_object_get_data(G_OBJECT(child2), "app_item");
    if (!a && !b) return 0;
    if (!a) return 1;
    if (!b) return -1;

    if (app_state.current_query && *app_state.current_query) {
        gint score_a = compute_app_score(a, app_state.current_query);
        gint score_b = compute_app_score(b, app_state.current_query);
        if (score_a != score_b) {
            return score_b - score_a; /* Higher score first */
        }
        if (a->launch_count != b->launch_count) {
            return (gint)b->launch_count - (gint)a->launch_count;
        }
    } else {
        /* Empty query: strictly alphabetical order */
        const char *na = a->lower_name ? a->lower_name : (a->name ? a->name : a->id);
        const char *nb = b->lower_name ? b->lower_name : (b->name ? b->name : b->id);
        gint cmp = g_utf8_collate(na, nb);
        if (cmp != 0) return cmp;
    }

    return g_utf8_collate(a->name ? a->name : a->id, b->name ? b->name : b->id);
}

static gboolean filter_func(GtkFlowBoxChild *child, gpointer user_data) {
    (void)user_data;
    const char *q = app_state.current_query;
    gboolean is_cmd = (q && (*q == '!' || *q == '>'));

    if (app_state.cmd_row && child == GTK_FLOW_BOX_CHILD(app_state.cmd_row)) {
        return is_cmd;
    }

    if (is_cmd) {
        return FALSE;
    }

    AppItem *app = g_object_get_data(G_OBJECT(child), "app_item");
    if (!app) return FALSE;
    return app_matches_query(app, q);
}

/* -------------------------------------------------------------------------
 * Grid Navigation & Selection
 * ------------------------------------------------------------------------- */
static AppItem *get_selected_app(GtkFlowBox *box) {
    GList *sel = gtk_flow_box_get_selected_children(box);
    AppItem *app = NULL;
    if (sel && sel->data) {
        app = g_object_get_data(G_OBJECT(sel->data), "app_item");
    }
    g_list_free(sel);
    return app;
}

static void scroll_widget_into_view(GtkWidget *child) {
    if (!app_state.scrolled_window || !child) return;
    GtkAdjustment *vadj = gtk_scrolled_window_get_vadjustment(GTK_SCROLLED_WINDOW(app_state.scrolled_window));
    GtkAllocation alloc;
    gtk_widget_get_allocation(child, &alloc);
    gdouble cur_val = gtk_adjustment_get_value(vadj);
    gdouble page_sz = gtk_adjustment_get_page_size(vadj);

    if (alloc.y < cur_val) {
        gtk_adjustment_set_value(vadj, alloc.y);
    } else if (alloc.y + alloc.height > cur_val + page_sz) {
        gtk_adjustment_set_value(vadj, alloc.y + alloc.height - page_sz);
    }
}

static void select_first_visible_row(GtkFlowBox *box) {
    const char *q = app_state.current_query;
    if (q && (*q == '!' || *q == '>')) {
        if (app_state.cmd_row) {
            gtk_flow_box_select_child(box, GTK_FLOW_BOX_CHILD(app_state.cmd_row));
            if (app_state.scrolled_window) {
                GtkAdjustment *vadj = gtk_scrolled_window_get_vadjustment(GTK_SCROLLED_WINDOW(app_state.scrolled_window));
                gtk_adjustment_set_value(vadj, 0.0);
            }
        }
        return;
    }

    GPtrArray *vis = get_sorted_visible_apps();
    if (vis->len > 0) {
        AppItem *first = g_ptr_array_index(vis, 0);
        gtk_flow_box_select_child(box, GTK_FLOW_BOX_CHILD(first->row_widget));
        if (app_state.scrolled_window) {
            GtkAdjustment *vadj = gtk_scrolled_window_get_vadjustment(GTK_SCROLLED_WINDOW(app_state.scrolled_window));
            gtk_adjustment_set_value(vadj, 0.0);
        }
    } else {
        gtk_flow_box_unselect_all(box);
    }
    g_ptr_array_free(vis, TRUE);
}

static void navigate_list(GtkFlowBox *box, int direction) {
    const char *q = app_state.current_query;
    if (q && (*q == '!' || *q == '>')) {
        if (app_state.cmd_row) {
            gtk_flow_box_select_child(box, GTK_FLOW_BOX_CHILD(app_state.cmd_row));
        }
        return;
    }

    GPtrArray *vis = get_sorted_visible_apps();
    if (vis->len == 0) {
        g_ptr_array_free(vis, TRUE);
        return;
    }

    AppItem *cur_app = get_selected_app(box);
    gint cur_idx = -1;

    if (cur_app) {
        for (guint i = 0; i < vis->len; i++) {
            if (g_ptr_array_index(vis, i) == cur_app) {
                cur_idx = (gint)i;
                break;
            }
        }
    }

    gint target_idx;
    if (cur_idx < 0) {
        target_idx = (direction > 0) ? 0 : (gint)vis->len - 1;
    } else {
        target_idx = cur_idx + direction;
        if (target_idx < 0) {
            target_idx = (gint)vis->len - 1;
        } else if (target_idx >= (gint)vis->len) {
            target_idx = 0;
        }
    }

    AppItem *target_app = g_ptr_array_index(vis, target_idx);
    gtk_flow_box_select_child(box, GTK_FLOW_BOX_CHILD(target_app->row_widget));
    scroll_widget_into_view(target_app->row_widget);

    g_ptr_array_free(vis, TRUE);
}

/* -------------------------------------------------------------------------
 * Desktop File Management (Visibility Toggling)
 * ------------------------------------------------------------------------- */
static gboolean set_desktop_file_visibility(const char *desktop_id, gboolean hide) {
    if (!desktop_id || !*desktop_id) return FALSE;

    char *user_dir = g_build_filename(g_get_user_data_dir(), "applications", NULL);
    g_mkdir_with_parents(user_dir, 0755);
    char *user_file = g_build_filename(user_dir, desktop_id, NULL);
    char *sys_file = g_build_filename("/usr/share/applications", desktop_id, NULL);

    gboolean has_user = g_file_test(user_file, G_FILE_TEST_EXISTS);
    gboolean has_sys = g_file_test(sys_file, G_FILE_TEST_EXISTS);

    if (hide) {
        GKeyFile *kf = g_key_file_new();
        gboolean loaded = FALSE;
        if (has_user) {
            loaded = g_key_file_load_from_file(kf, user_file,
                                                G_KEY_FILE_KEEP_COMMENTS | G_KEY_FILE_KEEP_TRANSLATIONS,
                                                NULL);
        } else if (has_sys) {
            loaded = g_key_file_load_from_file(kf, sys_file,
                                                G_KEY_FILE_KEEP_COMMENTS | G_KEY_FILE_KEEP_TRANSLATIONS,
                                                NULL);
        }

        if (!loaded) {
            g_key_file_set_string(kf, "Desktop Entry", "Type", "Application");
            g_key_file_set_string(kf, "Desktop Entry", "Name", desktop_id);
        }

        g_key_file_set_boolean(kf, "Desktop Entry", "NoDisplay", TRUE);
        g_key_file_save_to_file(kf, user_file, NULL);
        g_key_file_free(kf);
    } else {
        /* Unhide / Show */
        if (has_user) {
            gboolean sys_nodisplay = FALSE;
            if (has_sys) {
                GKeyFile *skf = g_key_file_new();
                if (g_key_file_load_from_file(skf, sys_file, G_KEY_FILE_NONE, NULL)) {
                    sys_nodisplay = g_key_file_get_boolean(skf, "Desktop Entry", "NoDisplay", NULL);
                }
                g_key_file_free(skf);
            }

            if (has_sys && !sys_nodisplay) {
                /* System default is visible. Check if user copy has no custom diffs */
                gboolean only_nodisplay_diff = TRUE;
                char *u_content = NULL, *s_content = NULL;
                if (g_file_get_contents(user_file, &u_content, NULL, NULL) &&
                    g_file_get_contents(sys_file, &s_content, NULL, NULL)) {
                    char **u_lines = g_strsplit(u_content, "\n", -1);
                    char **s_lines = g_strsplit(s_content, "\n", -1);
                    GString *u_clean = g_string_new("");
                    GString *s_clean = g_string_new("");

                    for (int i = 0; u_lines[i]; i++) {
                        char *t = g_strstrip(u_lines[i]);
                        if (t[0] && !g_ascii_strncasecmp(t, "nodisplay=", 10)) continue;
                        if (t[0]) g_string_append_printf(u_clean, "%s\n", t);
                    }
                    for (int i = 0; s_lines[i]; i++) {
                        char *t = g_strstrip(s_lines[i]);
                        if (t[0] && !g_ascii_strncasecmp(t, "nodisplay=", 10)) continue;
                        if (t[0]) g_string_append_printf(s_clean, "%s\n", t);
                    }

                    if (g_strcmp0(u_clean->str, s_clean->str) != 0) {
                        only_nodisplay_diff = FALSE;
                    }

                    g_string_free(u_clean, TRUE);
                    g_string_free(s_clean, TRUE);
                    g_strfreev(u_lines);
                    g_strfreev(s_lines);
                    g_free(u_content);
                    g_free(s_content);
                } else {
                    only_nodisplay_diff = FALSE;
                    g_free(u_content);
                    g_free(s_content);
                }

                if (only_nodisplay_diff) {
                    g_unlink(user_file);
                } else {
                    GKeyFile *kf = g_key_file_new();
                    if (g_key_file_load_from_file(kf, user_file,
                                                  G_KEY_FILE_KEEP_COMMENTS | G_KEY_FILE_KEEP_TRANSLATIONS,
                                                  NULL)) {
                        g_key_file_set_boolean(kf, "Desktop Entry", "NoDisplay", FALSE);
                        g_key_file_save_to_file(kf, user_file, NULL);
                    }
                    g_key_file_free(kf);
                }
            } else {
                /* User file is standalone or sys file has NoDisplay=true */
                GKeyFile *kf = g_key_file_new();
                if (g_key_file_load_from_file(kf, user_file,
                                              G_KEY_FILE_KEEP_COMMENTS | G_KEY_FILE_KEEP_TRANSLATIONS,
                                              NULL)) {
                    g_key_file_set_boolean(kf, "Desktop Entry", "NoDisplay", FALSE);
                    g_key_file_save_to_file(kf, user_file, NULL);
                }
                g_key_file_free(kf);
            }
        } else if (has_sys) {
            /* Sys file has NoDisplay=true and user file doesn't exist yet */
            GKeyFile *kf = g_key_file_new();
            if (g_key_file_load_from_file(kf, sys_file,
                                          G_KEY_FILE_KEEP_COMMENTS | G_KEY_FILE_KEEP_TRANSLATIONS,
                                          NULL)) {
                g_key_file_set_boolean(kf, "Desktop Entry", "NoDisplay", FALSE);
                g_key_file_save_to_file(kf, user_file, NULL);
            }
            g_key_file_free(kf);
        }
    }

    g_free(user_dir);
    g_free(user_file);
    g_free(sys_file);
    return TRUE;
}

/* -------------------------------------------------------------------------
 * Application Launch & Action Callbacks
 * ------------------------------------------------------------------------- */
static void launch_terminal_app(const char *cmdline, const char *fallback_exec) {
    gint argc = 0;
    gchar **argv = NULL;
    const char *src = (cmdline && *cmdline) ? cmdline : fallback_exec;
    if (!src || !*src) return;

    if (!g_shell_parse_argv(src, &argc, &argv, NULL)) {
        char *cmd = g_strdup_printf("alacritty -e %s &", src);
        g_spawn_command_line_async(cmd, NULL);
        g_free(cmd);
        return;
    }

    GPtrArray *clean_args = g_ptr_array_new();
    for (int i = 0; i < argc; i++) {
        if (argv[i][0] == '%' && strlen(argv[i]) <= 2) continue;
        g_ptr_array_add(clean_args, argv[i]);
    }
    if (clean_args->len > 0 && strcmp((char *)g_ptr_array_index(clean_args, clean_args->len - 1), "--") == 0) {
        g_ptr_array_remove_index(clean_args, clean_args->len - 1);
    }

    if (clean_args->len == 0) {
        if (fallback_exec && *fallback_exec) {
            g_ptr_array_add(clean_args, (gpointer)fallback_exec);
        } else {
            g_ptr_array_free(clean_args, TRUE);
            g_strfreev(argv);
            return;
        }
    }

    const char *first = (const char *)g_ptr_array_index(clean_args, 0);
    gboolean already_terminal = (strstr(first, "alacritty") != NULL ||
                                 strstr(first, "kitty") != NULL ||
                                 strstr(first, "xterm") != NULL);

    GPtrArray *final_argv = g_ptr_array_new();
    if (!already_terminal) {
        g_ptr_array_add(final_argv, (gpointer)"alacritty");
        g_ptr_array_add(final_argv, (gpointer)"-e");
    }
    for (guint i = 0; i < clean_args->len; i++) {
        g_ptr_array_add(final_argv, g_ptr_array_index(clean_args, i));
    }
    g_ptr_array_add(final_argv, NULL);

    g_spawn_async(NULL, (gchar **)final_argv->pdata, NULL,
                  G_SPAWN_SEARCH_PATH, NULL, NULL, NULL, NULL);

    g_ptr_array_free(final_argv, TRUE);
    g_ptr_array_free(clean_args, TRUE);
    g_strfreev(argv);
}

static void launch_app(AppItem *app) {
    if (!app) return;

    app->launch_count++;
    record_app_launch(app->id);

    if (app->is_terminal) {
        const char *cmdline = app->info ? g_app_info_get_commandline(app->info) : NULL;
        launch_terminal_app(cmdline, app->executable);
        safe_quit();
        return;
    }

    GError *err = NULL;
    GdkDisplay *disp = gdk_display_get_default();
    GdkAppLaunchContext *ctx = gdk_display_get_app_launch_context(disp);

    if (app->info && !g_app_info_launch(app->info, NULL, G_APP_LAUNCH_CONTEXT(ctx), &err)) {
        if (app->executable) {
            const char *cmdline = g_app_info_get_commandline(app->info);
            launch_terminal_app(cmdline, app->executable);
        }
        if (err) g_error_free(err);
    }
    if (ctx) g_object_unref(ctx);
    safe_quit();
}

static void toggle_app(AppItem *app, GtkFlowBox *box) {
    (void)box;
    if (!app) return;
    app->is_hidden = !app->is_hidden;
    set_desktop_file_visibility(app->id, app->is_hidden);

    /* Asynchronously update desktop database */
    g_spawn_command_line_async("update-desktop-database ~/.local/share/applications", NULL);

    /* Update UI badge */
    if (app->badge_label) {
        gtk_label_set_text(GTK_LABEL(app->badge_label), app->is_hidden ? "󰈉" : "󰈈");
        GtkStyleContext *sc = gtk_widget_get_style_context(app->badge_label);
        if (app->is_hidden) {
            gtk_style_context_remove_class(sc, "badge-visible");
            gtk_style_context_add_class(sc, "badge-hidden");
        } else {
            gtk_style_context_remove_class(sc, "badge-hidden");
            gtk_style_context_add_class(sc, "badge-visible");
        }
    }
}

static void hide_app_from_launcher(AppItem *app, GtkFlowBox *box) {
    if (!app) return;
    app->is_hidden = TRUE;
    set_desktop_file_visibility(app->id, TRUE);

    /* Notification feedback */
    char *cmd = g_strdup_printf("sys-notif 'Launcher' 'Hidden %s from launcher' 2>/dev/null || notify-send -a sys-launcher 'Launcher' 'Hidden %s from launcher' 2>/dev/null &",
                                app->name ? app->name : app->id,
                                app->name ? app->name : app->id);
    g_spawn_command_line_async(cmd, NULL);
    g_free(cmd);

    g_spawn_command_line_async("update-desktop-database ~/.local/share/applications", NULL);

    gtk_flow_box_invalidate_filter(box);
    select_first_visible_row(box);
}

static void on_search_changed(GtkSearchEntry *entry, gpointer user_data) {
    (void)user_data;
    g_free(app_state.current_query);
    app_state.current_query = g_strdup(gtk_entry_get_text(GTK_ENTRY(entry)));

    const char *q = app_state.current_query;
    gboolean is_cmd = (q && (*q == '!' || *q == '>'));
    if (is_cmd) {
        const char *cmd = q + 1;
        while (*cmd == ' ' || *cmd == '\t') cmd++;
        char *title = g_strdup_printf("Execute: %s", cmd);
        gtk_label_set_text(GTK_LABEL(app_state.cmd_title_label), title);
        g_free(title);
        gtk_flow_box_set_min_children_per_line(GTK_FLOW_BOX(app_state.flowbox), 1);
        gtk_flow_box_set_max_children_per_line(GTK_FLOW_BOX(app_state.flowbox), 1);
        if (app_state.footer_hint) {
            gtk_label_set_text(GTK_LABEL(app_state.footer_hint), "↵ Execute in shell   •   Esc / Click Outside");
        }
    } else {
        gtk_flow_box_set_min_children_per_line(GTK_FLOW_BOX(app_state.flowbox), LAUNCHER_COLS);
        gtk_flow_box_set_max_children_per_line(GTK_FLOW_BOX(app_state.flowbox), LAUNCHER_COLS);
        if (app_state.footer_hint) {
            gtk_label_set_text(GTK_LABEL(app_state.footer_hint),
                app_state.is_toggle_mode ?
                "↑↓←→ Navigate   •   ↵ / Space Toggle   •   Esc / Click Outside" :
                "↑↓←→ Navigate   •   ↵ Launch   •   Tab Hide   •   Esc / Click Outside");
        }
    }

    gtk_flow_box_invalidate_filter(GTK_FLOW_BOX(app_state.flowbox));
    gtk_flow_box_invalidate_sort(GTK_FLOW_BOX(app_state.flowbox));
    select_first_visible_row(GTK_FLOW_BOX(app_state.flowbox));
}

static void on_child_activated(GtkFlowBox *box, GtkFlowBoxChild *child, gpointer user_data) {
    (void)user_data;
    if (app_state.cmd_row && child == GTK_FLOW_BOX_CHILD(app_state.cmd_row)) {
        execute_shell_command();
        return;
    }
    AppItem *app = g_object_get_data(G_OBJECT(child), "app_item");
    if (!app) return;
    if (app_state.is_toggle_mode) {
        toggle_app(app, box);
    } else {
        launch_app(app);
    }
}

static void on_entry_activate(GtkEntry *entry, gpointer user_data) {
    (void)entry;
    (void)user_data;
    const char *q = app_state.current_query;
    if (q && (*q == '!' || *q == '>')) {
        execute_shell_command();
        return;
    }
    AppItem *app = get_selected_app(GTK_FLOW_BOX(app_state.flowbox));
    if (!app || !app_matches_query(app, app_state.current_query)) {
        select_first_visible_row(GTK_FLOW_BOX(app_state.flowbox));
        app = get_selected_app(GTK_FLOW_BOX(app_state.flowbox));
    }
    if (app) {
        if (app_state.is_toggle_mode) {
            toggle_app(app, GTK_FLOW_BOX(app_state.flowbox));
        } else {
            launch_app(app);
        }
    }
}

static gboolean on_child_enter_notify(GtkWidget *widget, GdkEventCrossing *event, gpointer user_data) {
    (void)event;
    GtkFlowBox *box = GTK_FLOW_BOX(user_data);
    gtk_flow_box_select_child(box, GTK_FLOW_BOX_CHILD(widget));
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

static gboolean on_window_key_press(GtkWidget *widget, GdkEventKey *event, gpointer user_data) {
    (void)widget;
    (void)user_data;
    guint keyval = event->keyval;
    guint state = event->state & (GDK_CONTROL_MASK | GDK_SHIFT_MASK | GDK_MOD1_MASK);

    if (keyval == GDK_KEY_Escape) {
        start_close_animation();
        return GDK_EVENT_STOP;
    }

    /* Down (row down) / Ctrl+N (next item) */
    if (keyval == GDK_KEY_Down) {
        navigate_list(GTK_FLOW_BOX(app_state.flowbox), LAUNCHER_COLS);
        return GDK_EVENT_STOP;
    }
    if (keyval == GDK_KEY_n && (state & GDK_CONTROL_MASK)) {
        navigate_list(GTK_FLOW_BOX(app_state.flowbox), 1);
        return GDK_EVENT_STOP;
    }

    /* Up (row up) / Ctrl+P (prev item) */
    if (keyval == GDK_KEY_Up) {
        navigate_list(GTK_FLOW_BOX(app_state.flowbox), -LAUNCHER_COLS);
        return GDK_EVENT_STOP;
    }
    if (keyval == GDK_KEY_p && (state & GDK_CONTROL_MASK)) {
        navigate_list(GTK_FLOW_BOX(app_state.flowbox), -1);
        return GDK_EVENT_STOP;
    }

    /* Page Up / Page Down */
    if (keyval == GDK_KEY_Page_Down) {
        navigate_list(GTK_FLOW_BOX(app_state.flowbox), LAUNCHER_COLS * 3);
        return GDK_EVENT_STOP;
    }
    if (keyval == GDK_KEY_Page_Up) {
        navigate_list(GTK_FLOW_BOX(app_state.flowbox), -(LAUNCHER_COLS * 3));
        return GDK_EVENT_STOP;
    }

    /* Left / Right grid column navigation (when entry empty or cursor at edge) */
    if (keyval == GDK_KEY_Right) {
        const char *txt = gtk_entry_get_text(GTK_ENTRY(app_state.entry));
        int pos = gtk_editable_get_position(GTK_EDITABLE(app_state.entry));
        int len = txt ? (int)g_utf8_strlen(txt, -1) : 0;
        if (len == 0 || pos >= len) {
            navigate_list(GTK_FLOW_BOX(app_state.flowbox), 1);
            return GDK_EVENT_STOP;
        }
    }
    if (keyval == GDK_KEY_Left) {
        const char *txt = gtk_entry_get_text(GTK_ENTRY(app_state.entry));
        int pos = gtk_editable_get_position(GTK_EDITABLE(app_state.entry));
        int len = txt ? (int)g_utf8_strlen(txt, -1) : 0;
        if (len == 0 || pos <= 0) {
            navigate_list(GTK_FLOW_BOX(app_state.flowbox), -1);
            return GDK_EVENT_STOP;
        }
    }

    /* Enter / KP_Enter */
    if (keyval == GDK_KEY_Return || keyval == GDK_KEY_KP_Enter) {
        const char *q = app_state.current_query;
        if (q && (*q == '!' || *q == '>')) {
            execute_shell_command();
            return GDK_EVENT_STOP;
        }
        AppItem *app = get_selected_app(GTK_FLOW_BOX(app_state.flowbox));
        if (!app || !app_matches_query(app, app_state.current_query)) {
            select_first_visible_row(GTK_FLOW_BOX(app_state.flowbox));
            app = get_selected_app(GTK_FLOW_BOX(app_state.flowbox));
        }
        if (app) {
            if (app_state.is_toggle_mode) {
                toggle_app(app, GTK_FLOW_BOX(app_state.flowbox));
            } else {
                launch_app(app);
            }
        }
        return GDK_EVENT_STOP;
    }

    /* Space in toggle mode */
    if (app_state.is_toggle_mode && (keyval == GDK_KEY_space || keyval == GDK_KEY_KP_Space)) {
        const char *q = app_state.current_query;
        if (q && (*q == '!' || *q == '>')) {
            return GDK_EVENT_PROPAGATE;
        }
        const char *text = gtk_entry_get_text(GTK_ENTRY(app_state.entry));
        gboolean entry_focused = gtk_widget_has_focus(GTK_WIDGET(app_state.entry));
        if (!entry_focused || !text || text[0] == '\0' || (state & GDK_CONTROL_MASK)) {
            AppItem *app = get_selected_app(GTK_FLOW_BOX(app_state.flowbox));
            if (!app || !app_matches_query(app, app_state.current_query)) {
                select_first_visible_row(GTK_FLOW_BOX(app_state.flowbox));
                app = get_selected_app(GTK_FLOW_BOX(app_state.flowbox));
            }
            if (app) {
                toggle_app(app, GTK_FLOW_BOX(app_state.flowbox));
            }
            return GDK_EVENT_STOP;
        }
    }

    /* Tab in launcher mode */
    if (!app_state.is_toggle_mode && keyval == GDK_KEY_Tab) {
        const char *q = app_state.current_query;
        if (q && (*q == '!' || *q == '>')) {
            return GDK_EVENT_STOP;
        }
        AppItem *app = get_selected_app(GTK_FLOW_BOX(app_state.flowbox));
        if (!app || !app_matches_query(app, app_state.current_query)) {
            select_first_visible_row(GTK_FLOW_BOX(app_state.flowbox));
            app = get_selected_app(GTK_FLOW_BOX(app_state.flowbox));
        }
        if (app) {
            hide_app_from_launcher(app, GTK_FLOW_BOX(app_state.flowbox));
        }
        return GDK_EVENT_STOP;
    }

    return GDK_EVENT_PROPAGATE;
}

/* -------------------------------------------------------------------------
 * Embedded CSS Styling (Catppuccin Mocha / Dracula Palette)
 * ------------------------------------------------------------------------- */
static void load_css(void) {
    GtkCssProvider *provider = gtk_css_provider_new();
    const char *css =
        "window {\n"
        "  background-color: transparent;\n"
        "}\n"
        "#main-box {\n"
        "  padding: 12px;\n"
        "}\n"
        "entry {\n"
        "  background-color: rgba(19, 21, 35, 0.95);\n"
        "  border: 1px solid rgba(52, 50, 82, 0.85);\n"
        "  border-radius: 8px;\n"
        "  color: #f3e6dc;\n"
        "  font-family: 'JetBrainsMono Nerd Font', monospace;\n"
        "  font-size: 12pt;\n"
        "  padding: 8px 12px;\n"
        "  margin-bottom: 8px;\n"
        "}\n"
        "entry:focus {\n"
        "  border-color: #f7b277;\n"
        "}\n"
        "scrolledwindow {\n"
        "  background-color: transparent;\n"
        "  border: none;\n"
        "}\n"
        "flowbox {\n"
        "  background-color: transparent;\n"
        "}\n"
        "flowboxchild {\n"
        "  border-radius: 8px;\n"
        "  padding: 8px 10px;\n"
        "  margin: 0px;\n"
        "  background-color: rgba(19, 21, 35, 0.58);\n"
        "  border: 1px solid rgba(52, 50, 82, 0.45);\n"
        "  color: #f3e6dc;\n"
        "}\n"
        "flowboxchild:hover {\n"
        "  background-color: rgba(35, 36, 59, 0.85);\n"
        "  border-color: rgba(247, 178, 119, 0.45);\n"
        "}\n"
        "flowboxchild:selected, flowboxchild:selected:focus {\n"
        "  background-color: #f7b277;\n"
        "  border-color: #f7b277;\n"
        "  color: #131523;\n"
        "}\n"
        ".app-title {\n"
        "  font-weight: bold;\n"
        "  font-size: 10pt;\n"
        "  color: #f3e6dc;\n"
        "}\n"
        "flowboxchild:selected .app-title {\n"
        "  color: #131523;\n"
        "}\n"
        ".app-subtitle {\n"
        "  font-size: 8pt;\n"
        "  color: #7c6d8a;\n"
        "}\n"
        "flowboxchild:selected .app-subtitle {\n"
        "  color: #2f2e4a;\n"
        "}\n"
        ".badge-visible {\n"
        "  font-size: 9.5pt;\n"
        "  color: #8dd39e;\n"
        "  font-weight: bold;\n"
        "  padding: 2px 4px;\n"
        "}\n"
        "flowboxchild:selected .badge-visible {\n"
        "  color: #131523;\n"
        "}\n"
        ".badge-hidden {\n"
        "  font-size: 9.5pt;\n"
        "  color: #eb6f7c;\n"
        "  font-weight: bold;\n"
        "  padding: 2px 4px;\n"
        "}\n"
        "flowboxchild:selected .badge-hidden {\n"
        "  color: #2f2e4a;\n"
        "}\n"
        ".footer-bar {\n"
        "  border-top: 1px solid #23243b;\n"
        "  padding-top: 6px;\n"
        "  margin-top: 6px;\n"
        "}\n"
        ".footer-hint {\n"
        "  font-size: 8.5pt;\n"
        "  color: #7c6d8a;\n"
        "  font-family: 'JetBrainsMono Nerd Font', monospace;\n"
        "}\n"
        "scrollbar slider {\n"
        "  background-color: #343252;\n"
        "  border-radius: 4px;\n"
        "  min-width: 5px;\n"
        "  min-height: 5px;\n"
        "}\n"
        "scrollbar slider:hover {\n"
        "  background-color: #f7b277;\n"
        "}\n"
        "scrollbar trough {\n"
        "  background-color: transparent;\n"
        "}\n";

    gtk_css_provider_load_from_data(provider, css, -1, NULL);
    GdkScreen *screen = gdk_screen_get_default();
    gtk_style_context_add_provider_for_screen(screen,
                                              GTK_STYLE_PROVIDER(provider),
                                              GTK_STYLE_PROVIDER_PRIORITY_APPLICATION);
    g_object_unref(provider);
}

/* -------------------------------------------------------------------------
 * Memory Cleanup
 * ------------------------------------------------------------------------- */
static void free_app_item(AppItem *app) {
    if (!app) return;
    g_free(app->id);
    g_free(app->name);
    g_free(app->comment);
    g_free(app->executable);
    g_free(app->lower_name);
    g_free(app->lower_comment);
    g_free(app->lower_exec);
    g_free(app->lower_id);
    g_free(app->norm_name);
    g_free(app->norm_id);
    g_free(app->norm_exec);
    if (app->icon) {
        g_object_unref(app->icon);
        app->icon = NULL;
    }
    if (app->info) {
        g_object_unref(app->info);
        app->info = NULL;
    }
    g_free(app);
}

static void free_apps(void) {
    if (app_state.apps) {
        for (guint i = 0; i < app_state.apps->len; i++) {
            AppItem *app = g_ptr_array_index(app_state.apps, i);
            free_app_item(app);
        }
        g_ptr_array_free(app_state.apps, TRUE);
        app_state.apps = NULL;
    }
    g_free(app_state.current_query);
    app_state.current_query = NULL;
}

/* -------------------------------------------------------------------------
 * Application Model Population
 * ------------------------------------------------------------------------- */
static void populate_apps(void) {
    app_state.apps = g_ptr_array_new();
    GList *all = g_app_info_get_all();

    for (GList *l = all; l != NULL; l = l->next) {
        GAppInfo *info = G_APP_INFO(l->data);
        if (!info) continue;

        const char *id = g_app_info_get_id(info);
        if (!id || !*id) continue;

        const char *name = g_app_info_get_name(info);
        if (!name || !*name) name = id;

        const char *desc = g_app_info_get_description(info);
        const char *exec = g_app_info_get_executable(info);
        GIcon *icon = g_app_info_get_icon(info);
        gboolean should_show = g_app_info_should_show(info);
        gboolean is_nodisplay = FALSE;
        gboolean is_hidden_field = FALSE;
        gboolean is_terminal = FALSE;

        if (G_IS_DESKTOP_APP_INFO(info)) {
            GDesktopAppInfo *dinfo = G_DESKTOP_APP_INFO(info);
            is_nodisplay = g_desktop_app_info_get_nodisplay(dinfo);
            is_hidden_field = g_desktop_app_info_get_is_hidden(dinfo);
            is_terminal = g_desktop_app_info_get_boolean(dinfo, "Terminal");
            if (!is_terminal) {
                char *term_val = g_desktop_app_info_get_string(dinfo, "Terminal");
                if (term_val) {
                    if (g_ascii_strcasecmp(term_val, "true") == 0 || g_ascii_strcasecmp(term_val, "1") == 0) {
                        is_terminal = TRUE;
                    }
                    g_free(term_val);
                }
            }
        }

        gboolean is_hidden = (!should_show || is_nodisplay || is_hidden_field);

        /* In launcher mode, omit hidden applications */
        if (!app_state.is_toggle_mode && is_hidden) {
            continue;
        }

        AppItem *app = g_new0(AppItem, 1);
        app->id = g_strdup(id);
        gpointer f_val = frecency_map ? g_hash_table_lookup(frecency_map, id) : NULL;
        app->launch_count = f_val ? GPOINTER_TO_UINT(f_val) : 0;
        app->name = g_strdup(name);
        app->comment = g_strdup(desc ? desc : "");
        app->executable = g_strdup(exec ? exec : "");
        app->lower_name = g_ascii_strdown(app->name, -1);
        app->lower_comment = g_ascii_strdown(app->comment, -1);
        app->lower_exec = g_ascii_strdown(app->executable, -1);
        app->lower_id = g_ascii_strdown(app->id, -1);
        app->norm_name = normalize_str(app->lower_name);
        app->norm_exec = normalize_str(app->lower_exec);
        app->norm_id = normalize_str(app->lower_id);
        app->is_hidden = is_hidden;
        app->is_terminal = is_terminal;
        app->info = g_object_ref(info);
        if (icon) app->icon = g_object_ref(icon);

        /* Create UI Grid Tile */
        GtkWidget *tile = gtk_flow_box_child_new();
        GtkWidget *hbox = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 10);

        /* Icon (32x32 placeholder on frame 1; real icon rasterized lazily in idle) */
        GtkWidget *icon_img = gtk_image_new();
        gtk_widget_set_size_request(icon_img, 32, 32);
        gtk_image_set_pixel_size(GTK_IMAGE(icon_img), 32);
        app->icon_img = icon_img;
        app->icon_loaded = FALSE;
        gtk_box_pack_start(GTK_BOX(hbox), icon_img, FALSE, FALSE, 0);

        /* Text Box */
        GtkWidget *vbox = gtk_box_new(GTK_ORIENTATION_VERTICAL, 1);
        gtk_widget_set_valign(vbox, GTK_ALIGN_CENTER);
        GtkWidget *title_lbl = gtk_label_new(app->name);
        gtk_label_set_xalign(GTK_LABEL(title_lbl), 0.0);
        gtk_label_set_ellipsize(GTK_LABEL(title_lbl), PANGO_ELLIPSIZE_END);
        gtk_label_set_max_width_chars(GTK_LABEL(title_lbl), 18);
        gtk_style_context_add_class(gtk_widget_get_style_context(title_lbl), "app-title");
        gtk_box_pack_start(GTK_BOX(vbox), title_lbl, FALSE, FALSE, 0);

        const char *sub = (app->comment && *app->comment) ? app->comment :
                          ((app->executable && *app->executable) ? app->executable : app->id);
        GtkWidget *sub_lbl = gtk_label_new(sub);
        gtk_label_set_xalign(GTK_LABEL(sub_lbl), 0.0);
        gtk_label_set_ellipsize(GTK_LABEL(sub_lbl), PANGO_ELLIPSIZE_END);
        gtk_label_set_max_width_chars(GTK_LABEL(sub_lbl), 22);
        gtk_style_context_add_class(gtk_widget_get_style_context(sub_lbl), "app-subtitle");
        gtk_box_pack_start(GTK_BOX(vbox), sub_lbl, FALSE, FALSE, 0);
        app->subtitle_label = sub_lbl;

        gtk_box_pack_start(GTK_BOX(hbox), vbox, TRUE, TRUE, 0);

        /* Compact Badge for Toggle Mode */
        if (app_state.is_toggle_mode) {
            GtkWidget *badge = gtk_label_new(app->is_hidden ? "󰈉" : "󰈈");
            gtk_style_context_add_class(gtk_widget_get_style_context(badge),
                                        app->is_hidden ? "badge-hidden" : "badge-visible");
            gtk_box_pack_end(GTK_BOX(hbox), badge, FALSE, FALSE, 2);
            app->badge_label = badge;
        }

        gtk_container_add(GTK_CONTAINER(tile), hbox);
        app->row_widget = tile;
        g_object_set_data(G_OBJECT(tile), "app_item", app);

        /* Hover selection */
        gtk_widget_add_events(tile, GDK_ENTER_NOTIFY_MASK);
        g_signal_connect(tile, "enter-notify-event", G_CALLBACK(on_child_enter_notify), app_state.flowbox);

        gtk_flow_box_insert(GTK_FLOW_BOX(app_state.flowbox), tile, -1);
        g_ptr_array_add(app_state.apps, app);
    }

    g_list_free_full(all, g_object_unref);
}

static gboolean on_window_draw(GtkWidget *widget, cairo_t *cr, gpointer user_data) {
    (void)user_data;
    int width = gtk_widget_get_allocated_width(widget);
    int height = gtk_widget_get_allocated_height(widget);

    /* Clear to transparent alpha first */
    cairo_set_operator(cr, CAIRO_OPERATOR_CLEAR);
    cairo_paint(cr);
    cairo_set_operator(cr, CAIRO_OPERATOR_OVER);

    /* Center-origin scale transform (instant 1.0 on open, 1.0 -> 0.88 on close) */
    double min_scale = app_state.anim_closing ? 0.88 : 1.0;
    double ease = app_state.anim_closing ? app_state.anim_ease : 1.0;
    double s = min_scale + (1.0 - min_scale) * ease;
    double cw = width * s;
    double ch = height * s;
    double x0 = (width - cw) / 2.0;
    double y0 = (height - ch) / 2.0;
    double x1 = x0 + cw;
    double y1 = y0 + ch;

    /* Draw rounded rectangle with Dusk Horizon base */
    double radius = 12.0 * s;
    double degrees = G_PI / 180.0;

    cairo_new_sub_path(cr);
    cairo_arc(cr, x1 - radius, y0 + radius, radius, -90 * degrees, 0 * degrees);
    cairo_arc(cr, x1 - radius, y1 - radius, radius, 0 * degrees, 90 * degrees);
    cairo_arc(cr, x0 + radius, y1 - radius, radius, 90 * degrees, 180 * degrees);
    cairo_arc(cr, x0 + radius, y0 + radius, radius, 180 * degrees, 270 * degrees);
    cairo_close_path(cr);

    double alpha_mod = app_state.anim_closing ? ease : 1.0;
    /* Fill with Dusk Horizon base (#181a2c at 0.95 opacity) */
    cairo_set_source_rgba(cr, 24.0/255.0, 26.0/255.0, 44.0/255.0, 0.95 * alpha_mod);
    cairo_fill_preserve(cr);

    /* Stroke sunset horizon border (#f7b277) */
    cairo_set_source_rgba(cr, 247.0/255.0, 178.0/255.0, 119.0/255.0, 0.85 * alpha_mod);
    cairo_set_line_width(cr, 1.5);
    cairo_stroke(cr);

    return FALSE;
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
        seat, gdk_win,
        GDK_SEAT_CAPABILITY_ALL,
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

static gboolean on_window_map(GtkWidget *widget, GdkEvent *event, gpointer user_data) {
    (void)widget;
    (void)event;
    (void)user_data;
    app_state.anim_closing = FALSE;
    app_state.anim_ease = 1.0;
    if (!try_acquire_seat_grab() && app_state.grab_timer_id == 0) {
        app_state.grab_retry_count = 0;
        app_state.grab_timer_id = g_timeout_add(15, retry_seat_grab_cb, NULL);
    }
    return GDK_EVENT_PROPAGATE;
}

/* -------------------------------------------------------------------------
 * UI Initialization
 * ------------------------------------------------------------------------- */
static void build_ui(void) {
    load_css();

    app_state.window = gtk_window_new(GTK_WINDOW_TOPLEVEL);
    gtk_window_set_title(GTK_WINDOW(app_state.window),
                         app_state.is_toggle_mode ? "sys-launcher --toggle" : "sys-launcher");
    gtk_window_set_decorated(GTK_WINDOW(app_state.window), FALSE);
    gtk_window_set_position(GTK_WINDOW(app_state.window), GTK_WIN_POS_NONE);
    gtk_window_set_default_size(GTK_WINDOW(app_state.window), LAUNCHER_WIDTH, LAUNCHER_HEIGHT);
    gtk_widget_set_size_request(app_state.window, LAUNCHER_WIDTH, LAUNCHER_HEIGHT);
    gtk_window_set_skip_taskbar_hint(GTK_WINDOW(app_state.window), TRUE);
    gtk_window_set_skip_pager_hint(GTK_WINDOW(app_state.window), TRUE);
    gtk_window_set_type_hint(GTK_WINDOW(app_state.window), GDK_WINDOW_TYPE_HINT_DIALOG);

    GdkScreen *screen = gtk_widget_get_screen(app_state.window);
    GdkVisual *visual = gdk_screen_get_rgba_visual(screen);
    if (visual && gdk_screen_is_composited(screen)) {
        gtk_widget_set_visual(app_state.window, visual);
    }
    gtk_widget_set_app_paintable(app_state.window, TRUE);

    GtkWidget *main_box = gtk_box_new(GTK_ORIENTATION_VERTICAL, 6);
    gtk_widget_set_name(main_box, "main-box");
    app_state.main_box = main_box;
    gtk_container_add(GTK_CONTAINER(app_state.window), main_box);

    /* Search entry */
    app_state.entry = gtk_search_entry_new();
    gtk_entry_set_placeholder_text(GTK_ENTRY(app_state.entry),
        app_state.is_toggle_mode ? "Search apps to toggle (Enter/Space toggles)..." : "Search applications or !/> for shell...");
    gtk_box_pack_start(GTK_BOX(main_box), app_state.entry, FALSE, FALSE, 0);

    /* Scrolled Window & Multi-Column FlowBox */
    app_state.scrolled_window = gtk_scrolled_window_new(NULL, NULL);
    gtk_scrolled_window_set_policy(GTK_SCROLLED_WINDOW(app_state.scrolled_window),
                                   GTK_POLICY_NEVER, GTK_POLICY_AUTOMATIC);
    gtk_widget_set_vexpand(app_state.scrolled_window, TRUE);
    gtk_box_pack_start(GTK_BOX(main_box), app_state.scrolled_window, TRUE, TRUE, 0);

    app_state.flowbox = gtk_flow_box_new();
    gtk_widget_set_valign(app_state.flowbox, GTK_ALIGN_START);
    gtk_flow_box_set_homogeneous(GTK_FLOW_BOX(app_state.flowbox), TRUE);
    gtk_flow_box_set_min_children_per_line(GTK_FLOW_BOX(app_state.flowbox), LAUNCHER_COLS);
    gtk_flow_box_set_max_children_per_line(GTK_FLOW_BOX(app_state.flowbox), LAUNCHER_COLS);
    gtk_flow_box_set_row_spacing(GTK_FLOW_BOX(app_state.flowbox), 6);
    gtk_flow_box_set_column_spacing(GTK_FLOW_BOX(app_state.flowbox), 8);
    gtk_flow_box_set_selection_mode(GTK_FLOW_BOX(app_state.flowbox), GTK_SELECTION_SINGLE);
    gtk_flow_box_set_activate_on_single_click(GTK_FLOW_BOX(app_state.flowbox), TRUE);
    gtk_container_add(GTK_CONTAINER(app_state.scrolled_window), app_state.flowbox);

    /* Dedicated dynamic custom tile for shell commands (! or >) */
    GtkWidget *cmd_row = gtk_flow_box_child_new();
    GtkWidget *cmd_hbox = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 12);

    GtkWidget *cmd_icon_img = gtk_image_new_from_icon_name("utilities-terminal", GTK_ICON_SIZE_DND);
    gtk_image_set_pixel_size(GTK_IMAGE(cmd_icon_img), 32);
    gtk_box_pack_start(GTK_BOX(cmd_hbox), cmd_icon_img, FALSE, FALSE, 0);

    GtkWidget *cmd_vbox = gtk_box_new(GTK_ORIENTATION_VERTICAL, 2);
    app_state.cmd_title_label = gtk_label_new("Execute: ");
    gtk_label_set_xalign(GTK_LABEL(app_state.cmd_title_label), 0.0);
    gtk_label_set_ellipsize(GTK_LABEL(app_state.cmd_title_label), PANGO_ELLIPSIZE_END);
    gtk_style_context_add_class(gtk_widget_get_style_context(app_state.cmd_title_label), "app-title");
    gtk_box_pack_start(GTK_BOX(cmd_vbox), app_state.cmd_title_label, FALSE, FALSE, 0);

    app_state.cmd_subtitle_label = gtk_label_new("Run in system shell");
    gtk_label_set_xalign(GTK_LABEL(app_state.cmd_subtitle_label), 0.0);
    gtk_label_set_ellipsize(GTK_LABEL(app_state.cmd_subtitle_label), PANGO_ELLIPSIZE_END);
    gtk_style_context_add_class(gtk_widget_get_style_context(app_state.cmd_subtitle_label), "app-subtitle");
    gtk_box_pack_start(GTK_BOX(cmd_vbox), app_state.cmd_subtitle_label, FALSE, FALSE, 0);

    gtk_box_pack_start(GTK_BOX(cmd_hbox), cmd_vbox, TRUE, TRUE, 0);
    gtk_container_add(GTK_CONTAINER(cmd_row), cmd_hbox);

    app_state.cmd_row = cmd_row;
    gtk_widget_add_events(cmd_row, GDK_ENTER_NOTIFY_MASK);
    g_signal_connect(cmd_row, "enter-notify-event", G_CALLBACK(on_child_enter_notify), app_state.flowbox);

    gtk_flow_box_insert(GTK_FLOW_BOX(app_state.flowbox), cmd_row, -1);

    /* Footer hints */
    GtkWidget *footer = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 0);
    gtk_style_context_add_class(gtk_widget_get_style_context(footer), "footer-bar");
    app_state.footer_hint = gtk_label_new(
        app_state.is_toggle_mode ?
        "↑↓←→ Navigate   •   ↵ / Space Toggle   •   Esc / Click Outside" :
        "↑↓←→ Navigate   •   ↵ Launch   •   Tab Hide   •   Esc / Click Outside"
    );
    gtk_style_context_add_class(gtk_widget_get_style_context(app_state.footer_hint), "footer-hint");
    gtk_box_pack_start(GTK_BOX(footer), app_state.footer_hint, TRUE, TRUE, 0);
    gtk_box_pack_end(GTK_BOX(main_box), footer, FALSE, FALSE, 0);

    /* Populate grid before attaching filter/sort to avoid O(N log N) re-sorting per insert */
    populate_apps();
    gtk_flow_box_set_filter_func(GTK_FLOW_BOX(app_state.flowbox), filter_func, NULL, NULL);
    gtk_flow_box_set_sort_func(GTK_FLOW_BOX(app_state.flowbox), sort_func, NULL, NULL);
    gtk_flow_box_invalidate_filter(GTK_FLOW_BOX(app_state.flowbox));
    gtk_flow_box_invalidate_sort(GTK_FLOW_BOX(app_state.flowbox));

    /* Signal handlers */
    g_signal_connect(app_state.entry, "search-changed", G_CALLBACK(on_search_changed), NULL);
    g_signal_connect(app_state.entry, "activate", G_CALLBACK(on_entry_activate), NULL);
    g_signal_connect(app_state.window, "draw", G_CALLBACK(on_window_draw), NULL);
    g_signal_connect(app_state.window, "key-press-event", G_CALLBACK(on_window_key_press), NULL);
    g_signal_connect(app_state.flowbox, "child-activated", G_CALLBACK(on_child_activated), NULL);
    g_signal_connect(app_state.window, "map-event", G_CALLBACK(on_window_map), NULL);
    g_signal_connect(app_state.window, "destroy", G_CALLBACK(safe_quit), NULL);

    /* Click-outside auto-dismiss (without focus-out so focus_follows_pointer hover never closes it) */
    gtk_widget_add_events(app_state.window, GDK_BUTTON_PRESS_MASK);
    g_signal_connect(app_state.window, "button-press-event", G_CALLBACK(on_window_button_press), NULL);

    gtk_widget_realize(app_state.window);
    position_window_on_active_monitor(GTK_WINDOW(app_state.window), LAUNCHER_WIDTH, LAUNCHER_HEIGHT);
    app_state.anim_ease = 1.0;

    if (app_state.is_daemon) {
        g_signal_connect(app_state.window, "delete-event", G_CALLBACK(gtk_widget_hide_on_delete), NULL);
    } else {
        gtk_widget_show_all(app_state.window);
        gtk_widget_grab_focus(app_state.entry);
        select_first_visible_row(GTK_FLOW_BOX(app_state.flowbox));
    }

    app_state.icon_next_idx = 0;
    if (app_state.icon_idle_id == 0 && app_state.apps && app_state.apps->len > 0) {
        app_state.icon_idle_id = g_idle_add_full(G_PRIORITY_DEFAULT_IDLE, lazy_load_icons_cb, NULL, NULL);
    }
}

#ifndef SYS_LAUNCHER_TEST
/* -------------------------------------------------------------------------
 * Resident Daemon Mode & Instant Unix Socket IPC
 * ------------------------------------------------------------------------- */
static char *get_socket_path(void) {
    const char *runtime_dir = g_get_user_runtime_dir();
    return g_build_filename(runtime_dir, "sys-launcher.sock", NULL);
}

static gboolean try_send_to_daemon(const char *cmd) {
    char *sock_path = get_socket_path();
    GSocketClient *client = g_socket_client_new();
    GSocketAddress *addr = g_unix_socket_address_new(sock_path);
    GSocketConnection *conn = g_socket_client_connect(client, G_SOCKET_CONNECTABLE(addr), NULL, NULL);
    gboolean sent = FALSE;

    if (conn) {
        GOutputStream *out = g_io_stream_get_output_stream(G_IO_STREAM(conn));
        if (out && cmd) {
            gsize len = strlen(cmd);
            if (g_output_stream_write_all(out, cmd, len, NULL, NULL, NULL)) {
                g_output_stream_flush(out, NULL, NULL);
                sent = TRUE;
            }
        }
        g_io_stream_close(G_IO_STREAM(conn), NULL, NULL);
        g_object_unref(conn);
    }

    g_object_unref(addr);
    g_object_unref(client);
    g_free(sock_path);
    return sent;
}

static void reload_apps_if_dirty(void) {
    if (!app_state.apps_dirty) return;
    app_state.apps_dirty = FALSE;

    if (app_state.icon_idle_id != 0) {
        g_source_remove(app_state.icon_idle_id);
        app_state.icon_idle_id = 0;
    }

    gtk_flow_box_set_filter_func(GTK_FLOW_BOX(app_state.flowbox), NULL, NULL, NULL);
    gtk_flow_box_set_sort_func(GTK_FLOW_BOX(app_state.flowbox), NULL, NULL, NULL);

    if (app_state.apps) {
        for (guint i = 0; i < app_state.apps->len; i++) {
            AppItem *app = g_ptr_array_index(app_state.apps, i);
            if (app && app->row_widget) {
                gtk_container_remove(GTK_CONTAINER(app_state.flowbox), app->row_widget);
            }
        }
    }
    free_apps();
    populate_apps();

    gtk_flow_box_set_filter_func(GTK_FLOW_BOX(app_state.flowbox), filter_func, NULL, NULL);
    gtk_flow_box_set_sort_func(GTK_FLOW_BOX(app_state.flowbox), sort_func, NULL, NULL);

    app_state.icon_next_idx = 0;
    if (app_state.apps && app_state.apps->len > 0) {
        app_state.icon_idle_id = g_idle_add_full(G_PRIORITY_DEFAULT_IDLE, lazy_load_icons_cb, NULL, NULL);
    }
}

static void show_daemon_window(void) {
    if (!app_state.window) return;

    if (gtk_widget_get_visible(app_state.window)) {
        hide_daemon_window();
        return;
    }

    reload_apps_if_dirty();

    if (app_state.anim_timer_id != 0) {
        g_source_remove(app_state.anim_timer_id);
        app_state.anim_timer_id = 0;
    }
    is_quitting = FALSE;
    app_state.anim_closing = FALSE;
    app_state.anim_ease = 1.0;

    if (gtk_entry_get_text_length(GTK_ENTRY(app_state.entry)) > 0) {
        gtk_entry_set_text(GTK_ENTRY(app_state.entry), "");
    }
    gtk_flow_box_invalidate_sort(GTK_FLOW_BOX(app_state.flowbox));
    gtk_flow_box_invalidate_filter(GTK_FLOW_BOX(app_state.flowbox));

    position_window_on_active_monitor(GTK_WINDOW(app_state.window), LAUNCHER_WIDTH, LAUNCHER_HEIGHT);
    gtk_widget_set_opacity(app_state.window, 1.0);
    if (app_state.main_box) {
        gtk_widget_set_opacity(app_state.main_box, 1.0);
    }

    gtk_widget_show_all(app_state.window);
    gtk_window_present(GTK_WINDOW(app_state.window));
    gtk_widget_grab_focus(app_state.entry);
    select_first_visible_row(GTK_FLOW_BOX(app_state.flowbox));
}

static gboolean on_ipc_incoming(GSocketService *service, GSocketConnection *conn,
                                GObject *source_object, gpointer user_data) {
    (void)service;
    (void)source_object;
    (void)user_data;

    char buf[64] = {0};
    GInputStream *in = g_io_stream_get_input_stream(G_IO_STREAM(conn));
    if (in) {
        gssize n = g_input_stream_read(in, buf, sizeof(buf) - 1, NULL, NULL);
        if (n > 0) {
            buf[n] = '\0';
        }
    }

    if (strncmp(buf, "quit", 4) == 0) {
        if (gtk_main_level() > 0) {
            gtk_main_quit();
        }
    } else {
        show_daemon_window();
    }

    return FALSE;
}

static void on_app_info_changed(GAppInfoMonitor *monitor, gpointer user_data) {
    (void)monitor;
    (void)user_data;
    app_state.apps_dirty = TRUE;
}

static gboolean start_daemon_ipc(void) {
    char *sock_path = get_socket_path();
    g_unlink(sock_path);

    GSocketService *service = g_socket_service_new();
    GSocketAddress *addr = g_unix_socket_address_new(sock_path);
    GError *err = NULL;

    if (!g_socket_listener_add_address(G_SOCKET_LISTENER(service), addr,
                                       G_SOCKET_TYPE_STREAM, G_SOCKET_PROTOCOL_DEFAULT,
                                       NULL, NULL, &err)) {
        g_warning("Failed to bind daemon socket %s: %s", sock_path, err ? err->message : "unknown");
        if (err) g_error_free(err);
        g_object_unref(addr);
        g_object_unref(service);
        g_free(sock_path);
        return FALSE;
    }

    g_object_unref(addr);
    g_free(sock_path);

    g_signal_connect(service, "incoming", G_CALLBACK(on_ipc_incoming), NULL);
    g_socket_service_start(service);
    app_state.ipc_service = service;

    app_state.app_monitor = g_app_info_monitor_get();
    if (app_state.app_monitor) {
        g_signal_connect(app_state.app_monitor, "changed", G_CALLBACK(on_app_info_changed), NULL);
    }

    return TRUE;
}

static void cleanup_daemon_ipc(void) {
    if (app_state.app_monitor) {
        g_object_unref(app_state.app_monitor);
        app_state.app_monitor = NULL;
    }
    if (app_state.ipc_service) {
        g_socket_service_stop(app_state.ipc_service);
        g_object_unref(app_state.ipc_service);
        app_state.ipc_service = NULL;
    }
    char *sock_path = get_socket_path();
    g_unlink(sock_path);
    g_free(sock_path);
}
#endif

/* -------------------------------------------------------------------------
 * Usage and Entry Point
 * ------------------------------------------------------------------------- */
static void print_usage(void) {
    printf("sys-launcher %s - High-Performance Native C/GTK3 Application Launcher\n\n", VERSION);
    printf("Usage:\n");
    printf("  sys-launcher [OPTIONS]\n\n");
    printf("Options:\n");
    printf("  -d, --daemon    Run as a pre-warmed resident daemon for instant popup\n");
    printf("  -t, --toggle    Launch in App Toggle Manager mode (list all apps & toggle NoDisplay)\n");
    printf("  -h, --help      Display this help message and exit\n");
    printf("  -v, --version   Display version information and exit\n\n");
    printf("Keybindings:\n");
    printf("  <Up> / <Down>   Navigate results (also <Ctrl+P> / <Ctrl+N>)\n");
    printf("  <Enter>         Launch selected app (or execute shell command with ! or >)\n");
    printf("  <Space>         Toggle visibility in --toggle mode\n");
    printf("  <Tab>           Hide application from launcher (in default launcher mode)\n");
    printf("  <Escape>        Close launcher immediately\n\n");
    printf("Shell Command Execution:\n");
    printf("  !<command>      Execute shell command (e.g. !reboot, !alacritty)\n");
    printf("  ><command>      Execute shell command (e.g. >pkill firefox)\n");
}

#ifndef SYS_LAUNCHER_TEST
int main(int argc, char **argv) {
    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "--help") == 0 || strcmp(argv[i], "-h") == 0) {
            print_usage();
            return 0;
        }
        if (strcmp(argv[i], "--version") == 0 || strcmp(argv[i], "-v") == 0) {
            printf("sys-launcher %s\n", VERSION);
            return 0;
        }
        if (strcmp(argv[i], "--toggle") == 0 || strcmp(argv[i], "-t") == 0) {
            app_state.is_toggle_mode = TRUE;
        }
        if (strcmp(argv[i], "--daemon") == 0 || strcmp(argv[i], "-d") == 0) {
            app_state.is_daemon = TRUE;
        }
    }

    if (!app_state.is_daemon && !app_state.is_toggle_mode) {
        if (try_send_to_daemon("show\n")) {
            return 0;
        }
    }

    gtk_init(&argc, &argv);
    init_frecency();
    build_ui();

    if (app_state.is_daemon) {
        if (!start_daemon_ipc()) {
            free_apps();
            free_frecency();
            return 1;
        }
    }

    gtk_main();

    if (app_state.is_daemon) {
        cleanup_daemon_ipc();
    }
    free_apps();
    free_frecency();

    return 0;
}
#endif
