/* =========================================================================
 * sys-wifi: Native C99 / GTK3 / Cairo Wi-Fi Manager
 * Dusk Horizon aesthetic, non-blocking GSubprocess nmcli integration,
 * single-instance PID toggle, and responsive keyboard/mouse UX.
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
#include <gio/gio.h>
#include <gtk/gtk.h>
#include <gdk/gdk.h>
#include <gdk/gdkkeysyms.h>
#include <cairo.h>

#define SYS_WIFI_VERSION "1.0.0"
#define WIN_WIDTH 440
#define WIN_HEIGHT 500
#define OPEN_ANIM_US 120000
#define CLOSE_ANIM_US 80000
#define OPEN_INIT_OPACITY 0.35

/* -------------------------------------------------------------------------
 * Data Models
 * ------------------------------------------------------------------------- */
typedef struct {
    char *conn_id;
    char *uuid;
    char *ssid;
    gboolean is_open;
} WifiProfile;

typedef struct {
    char *ssid;
    int signal;
    char *security;
    char *bars;
    gboolean in_use;
    gboolean is_saved;
    gboolean is_open;
    gboolean has_incompatible_saved;
    char *matched_uuid;
    char *matched_conn_id;
} WifiNetwork;

typedef struct {
    char *device;
    char *state;
    char *connection;
    char *ipv4;
    gboolean connected;
} NmcliDeviceInfo;

typedef struct {
    GtkWidget *row;
    GtkWidget *revealer;
    GtkWidget *pw_entry;
    GtkWidget *pw_toggle_btn;
    WifiNetwork *net;
} NetworkRowCtx;

typedef struct {
    GtkWidget *window;
    GtkWidget *main_box;
    GtkWidget *header_icon;
    GtkWidget *status_subtitle;
    GtkWidget *rescan_btn;
    GtkWidget *power_switch;
    GtkWidget *feedback_box;
    GtkWidget *feedback_label;
    GtkWidget *scrolled_window;
    GtkWidget *listbox;
    GtkWidget *placeholder_label;

    GPtrArray *networks;
    GPtrArray *row_ctxs;
    NmcliDeviceInfo dev_info;
    gboolean radio_enabled;
    gboolean ignore_switch_signal;
    gboolean is_busy;
    gboolean action_in_flight;
    char *connecting_ssid;

    char *expanded_ssid;
    char *pending_pw_ssid;

    GCancellable *cancellable;
    GCancellable *action_cancellable;
    guint refresh_generation;
    guint radio_generation;
    guint action_generation;
    guint radio_rescan_timer_id;
    gint64 feedback_sticky_until_us;

    guint grab_retry_count;
    guint grab_timer_id;
    guint anim_timer_id;
    gint64 anim_start_us;
    gboolean anim_closing;
    double anim_ease;
} AppState;

static AppState app_state = {0};
static gboolean is_quitting = FALSE;
static char *g_pid_file_path = NULL;
static pid_t g_pid_owner = 0;

/* -------------------------------------------------------------------------
 * Forward Declarations
 * ------------------------------------------------------------------------- */
static void safe_quit(void);
static void start_close_animation(void);
static void refresh_wifi_state(gboolean rescan);
static void rebuild_network_list(void);
static void update_header_ui(void);
static void set_feedback(const char *msg, const char *style_class);
static void clear_feedback(void);

/* -------------------------------------------------------------------------
 * Pure Model Helpers & nmcli Parsers (Exposed for Unit Testing)
 * ------------------------------------------------------------------------- */
static gboolean security_is_open(const char *security) {
    if (!security || *security == '\0') return TRUE;
    if (strcmp(security, "--") == 0) return TRUE;
    return FALSE;
}

static void wifi_profile_free(gpointer data) {
    WifiProfile *p = (WifiProfile *)data;
    if (!p) return;
    g_free(p->conn_id);
    g_free(p->uuid);
    g_free(p->ssid);
    g_free(p);
}

static WifiNetwork *wifi_network_new(const char *ssid, int signal, const char *security,
                                     const char *bars, gboolean in_use, gboolean is_saved) {
    WifiNetwork *net = g_new0(WifiNetwork, 1);
    net->ssid = g_strdup(ssid ? ssid : "");
    net->signal = CLAMP(signal, 0, 100);
    net->security = g_strdup((security && *security) ? security : "--");
    net->bars = g_strdup((bars && *bars) ? bars : "____");
    net->in_use = in_use;
    net->is_saved = is_saved;
    net->is_open = security_is_open(security);
    return net;
}

static void wifi_network_free(gpointer data) {
    WifiNetwork *net = (WifiNetwork *)data;
    if (!net) return;
    g_free(net->ssid);
    g_free(net->security);
    g_free(net->bars);
    g_free(net->matched_uuid);
    g_free(net->matched_conn_id);
    g_free(net);
}

static void nmcli_device_info_clear(NmcliDeviceInfo *info) {
    if (!info) return;
    g_free(info->device);
    g_free(info->state);
    g_free(info->connection);
    g_free(info->ipv4);
    memset(info, 0, sizeof(*info));
}

static char **split_nmcli_terse_line(const char *line, int *out_count) {
    if (out_count) *out_count = 0;
    if (!line) return NULL;

    size_t len = strlen(line);
    while (len > 0 && (line[len - 1] == '\n' || line[len - 1] == '\r')) {
        len--;
    }
    if (len == 0) return NULL;

    GPtrArray *fields = g_ptr_array_new();
    GString *cur = g_string_new("");

    for (size_t i = 0; i < len; ) {
        if (line[i] == '\\' && (i + 1) < len) {
            g_string_append_c(cur, line[i + 1]);
            i += 2;
        } else if (line[i] == ':') {
            g_ptr_array_add(fields, g_string_free(cur, FALSE));
            cur = g_string_new("");
            i += 1;
        } else {
            g_string_append_c(cur, line[i]);
            i += 1;
        }
    }
    g_ptr_array_add(fields, g_string_free(cur, FALSE));

    if (out_count) *out_count = (int)fields->len;
    g_ptr_array_add(fields, NULL);
    return (char **)g_ptr_array_free(fields, FALSE);
}

static gint compare_wifi_networks_ptr(gconstpointer a, gconstpointer b) {
    const WifiNetwork *na = *(const WifiNetwork * const *)a;
    const WifiNetwork *nb = *(const WifiNetwork * const *)b;

    if (na->in_use != nb->in_use) {
        return na->in_use ? -1 : 1;
    }
    if (na->is_saved != nb->is_saved) {
        return na->is_saved ? -1 : 1;
    }
    if (na->signal != nb->signal) {
        return nb->signal - na->signal;
    }
    return g_ascii_strcasecmp(na->ssid, nb->ssid);
}

static void sort_wifi_networks(GPtrArray *networks) {
    if (!networks || networks->len <= 1) return;
    g_ptr_array_sort(networks, compare_wifi_networks_ptr);
}

static GHashTable *parse_saved_connections_output(const char *output) {
    GHashTable *saved = g_hash_table_new_full(g_str_hash, g_str_equal, g_free, NULL);
    if (!output || !*output) return saved;

    char **lines = g_strsplit(output, "\n", -1);
    for (int i = 0; lines[i]; i++) {
        int count = 0;
        char **fields = split_nmcli_terse_line(lines[i], &count);
        if (!fields) continue;
        if (count >= 2 && fields[0][0] != '\0' &&
            strcmp(fields[1], "802-11-wireless") == 0) {
            g_hash_table_add(saved, g_strdup(fields[0]));
        }
        g_strfreev(fields);
    }
    g_strfreev(lines);
    return saved;
}

static GPtrArray *parse_saved_wifi_uuids(const char *output) {
    GPtrArray *uuids = g_ptr_array_new_with_free_func(g_free);
    if (!output || !*output) return uuids;

    char **lines = g_strsplit(output, "\n", -1);
    for (int i = 0; lines[i]; i++) {
        int count = 0;
        char **fields = split_nmcli_terse_line(lines[i], &count);
        if (!fields) continue;
        if (count >= 3 && strcmp(fields[1], "802-11-wireless") == 0 && fields[2][0] != '\0') {
            g_ptr_array_add(uuids, g_strdup(fields[2]));
        }
        g_strfreev(fields);
    }
    g_strfreev(lines);
    return uuids;
}

static GPtrArray *parse_wifi_profiles_detail(const char *output) {
    GPtrArray *profiles = g_ptr_array_new_with_free_func(wifi_profile_free);
    if (!output || !*output) return profiles;

    WifiProfile *cur = NULL;
    char **lines = g_strsplit(output, "\n", -1);
    for (int i = 0; ; i++) {
        const char *line = lines[i];
        int count = 0;
        char **fields = line ? split_nmcli_terse_line(line, &count) : NULL;
        gboolean is_sep = (!line || !fields || (count >= 2 && strcmp(fields[0], "connection.id") == 0));

        if (is_sep && cur) {
            if (cur->uuid && *cur->uuid && (cur->ssid || cur->conn_id)) {
                if (!cur->ssid || !*cur->ssid) {
                    g_free(cur->ssid);
                    cur->ssid = g_strdup(cur->conn_id);
                }
                g_ptr_array_add(profiles, cur);
            } else {
                wifi_profile_free(cur);
            }
            cur = NULL;
        }

        if (!line) {
            if (fields) g_strfreev(fields);
            break;
        }

        if (fields && count >= 2) {
            const char *k = fields[0];
            const char *v = fields[1];
            if (strcmp(k, "connection.id") == 0) {
                cur = g_new0(WifiProfile, 1);
                cur->is_open = TRUE;
                cur->conn_id = g_strdup(v);
            } else if (cur) {
                if (strcmp(k, "connection.uuid") == 0) {
                    g_free(cur->uuid);
                    cur->uuid = g_strdup(v);
                } else if (strcmp(k, "802-11-wireless.ssid") == 0) {
                    g_free(cur->ssid);
                    cur->ssid = g_strdup(v);
                } else if (strcmp(k, "802-11-wireless-security.key-mgmt") == 0) {
                    cur->is_open = (*v == '\0' || strcmp(v, "none") == 0);
                }
            }
        }
        if (fields) g_strfreev(fields);
    }
    g_strfreev(lines);
    return profiles;
}

static const WifiProfile *match_wifi_profile_for_network(const GPtrArray *profiles,
                                                         const char *ssid,
                                                         gboolean is_open,
                                                         const char *active_conn_id,
                                                         gboolean *out_has_incompatible) {
    if (out_has_incompatible) *out_has_incompatible = FALSE;
    if (!profiles || !ssid || !*ssid) return NULL;

    const WifiProfile *compatible = NULL;
    gboolean found_incompatible = FALSE;

    for (guint i = 0; i < profiles->len; i++) {
        const WifiProfile *p = g_ptr_array_index(profiles, i);
        gboolean ssid_match = (p->ssid && strcmp(p->ssid, ssid) == 0);
        gboolean id_match = (p->conn_id && strcmp(p->conn_id, ssid) == 0);
        if (!ssid_match && !id_match) continue;

        if (p->is_open == is_open) {
            if (active_conn_id && p->conn_id && strcmp(p->conn_id, active_conn_id) == 0) {
                return p;
            }
            if (!compatible || ssid_match) {
                compatible = p;
            }
        } else {
            found_incompatible = TRUE;
        }
    }

    if (out_has_incompatible) {
        *out_has_incompatible = (!compatible && found_incompatible);
    }
    return compatible;
}

static GPtrArray *parse_wifi_list_output_with_profiles(const char *output,
                                                        GHashTable *saved_ssids,
                                                        const GPtrArray *profiles,
                                                        const char *active_conn_id) {
    GPtrArray *list = g_ptr_array_new_with_free_func(wifi_network_free);
    if (!output || !*output) return list;

    GHashTable *seen = g_hash_table_new(g_str_hash, g_str_equal);
    char **lines = g_strsplit(output, "\n", -1);

    for (int i = 0; lines[i]; i++) {
        int count = 0;
        char **fields = split_nmcli_terse_line(lines[i], &count);
        if (!fields) continue;

        if (count >= 3 && fields[1][0] != '\0') {
            const char *in_use_str = fields[0];
            const char *ssid = fields[1];
            int signal = (int)g_ascii_strtoll(fields[2], NULL, 10);
            const char *security = (count >= 4) ? fields[3] : "";
            const char *bars = (count >= 5) ? fields[4] : "";

            signal = CLAMP(signal, 0, 100);
            gboolean in_use = (strchr(in_use_str, '*') != NULL);
            gboolean is_open = security_is_open(security);
            gboolean is_saved = (saved_ssids && g_hash_table_contains(saved_ssids, ssid));

            WifiNetwork *existing = g_hash_table_lookup(seen, ssid);
            if (existing) {
                if (in_use) existing->in_use = TRUE;
                if (is_saved) existing->is_saved = TRUE;
                if (signal > existing->signal) {
                    existing->signal = signal;
                    if (bars && *bars) {
                        g_free(existing->bars);
                        existing->bars = g_strdup(bars);
                    }
                    if (security && *security) {
                        g_free(existing->security);
                        existing->security = g_strdup(security);
                        existing->is_open = is_open;
                    }
                }
            } else {
                WifiNetwork *net = wifi_network_new(ssid, signal, security, bars, in_use, is_saved);
                g_ptr_array_add(list, net);
                g_hash_table_insert(seen, net->ssid, net);
            }
        }
        g_strfreev(fields);
    }

    if (profiles) {
        for (guint i = 0; i < list->len; i++) {
            WifiNetwork *net = g_ptr_array_index(list, i);
            gboolean has_incomp = FALSE;
            const WifiProfile *p = match_wifi_profile_for_network(
                profiles, net->ssid, net->is_open,
                net->in_use ? active_conn_id : NULL, &has_incomp
            );
            net->has_incompatible_saved = has_incomp;
            if (p) {
                net->is_saved = TRUE;
                g_free(net->matched_uuid);
                net->matched_uuid = g_strdup(p->uuid);
                g_free(net->matched_conn_id);
                net->matched_conn_id = g_strdup(p->conn_id);
            } else if (has_incomp) {
                /* Stale saved profile has mismatched security (e.g. saved WPA2 vs open AP) */
                net->is_saved = FALSE;
            }
        }
    }

    g_strfreev(lines);
    g_hash_table_destroy(seen);
    sort_wifi_networks(list);
    return list;
}

#ifdef SYS_WIFI_TEST
static GPtrArray *parse_wifi_list_output(const char *output, GHashTable *saved_ssids) {
    return parse_wifi_list_output_with_profiles(output, saved_ssids, NULL, NULL);
}
#endif

static void parse_dev_show_output(const char *output, NmcliDeviceInfo *out) {
    nmcli_device_info_clear(out);
    if (!output || !*output) return;

    char *cur_dev = NULL;
    char *cur_type = NULL;
    char *cur_state = NULL;
    char *cur_conn = NULL;
    char *cur_ip4 = NULL;

    char **lines = g_strsplit(output, "\n", -1);
    for (int i = 0; ; i++) {
        const char *line = lines[i];
        int count = 0;
        char **fields = line ? split_nmcli_terse_line(line, &count) : NULL;

        gboolean is_new_block = (!line || (fields && count >= 2 && strcmp(fields[0], "GENERAL.DEVICE") == 0));
        if (is_new_block && cur_dev && cur_type && strcmp(cur_type, "wifi") == 0) {
            out->device = cur_dev;
            out->state = cur_state;
            out->connection = cur_conn;
            out->ipv4 = cur_ip4;
            out->connected = (out->state && g_str_has_prefix(out->state, "100"));
            g_free(cur_type);
            if (fields) g_strfreev(fields);
            g_strfreev(lines);
            return;
        }

        if (is_new_block) {
            g_free(cur_dev); cur_dev = NULL;
            g_free(cur_type); cur_type = NULL;
            g_free(cur_state); cur_state = NULL;
            g_free(cur_conn); cur_conn = NULL;
            g_free(cur_ip4); cur_ip4 = NULL;
        }

        if (!line) {
            if (fields) g_strfreev(fields);
            break;
        }

        if (fields && count >= 2) {
            const char *key = fields[0];
            const char *val = fields[1];
            if (strcmp(key, "GENERAL.DEVICE") == 0) {
                g_free(cur_dev);
                cur_dev = g_strdup(val);
            } else if (strcmp(key, "GENERAL.TYPE") == 0) {
                g_free(cur_type);
                cur_type = g_strdup(val);
            } else if (strcmp(key, "GENERAL.STATE") == 0) {
                g_free(cur_state);
                cur_state = g_strdup(val);
            } else if (strcmp(key, "GENERAL.CONNECTION") == 0) {
                g_free(cur_conn);
                cur_conn = g_strdup(val);
            } else if (strcmp(key, "IP4.ADDRESS[1]") == 0) {
                g_free(cur_ip4);
                const char *slash = strchr(val, '/');
                cur_ip4 = slash ? g_strndup(val, (gsize)(slash - val)) : g_strdup(val);
            }
        }
        if (fields) g_strfreev(fields);
    }

    g_free(cur_dev);
    g_free(cur_type);
    g_free(cur_state);
    g_free(cur_conn);
    g_free(cur_ip4);
    g_strfreev(lines);
}

static gboolean parse_radio_wifi_output(const char *output) {
    if (!output) return FALSE;
    char *copy = g_strdup(output);
    char *trimmed = g_strstrip(copy);
    gboolean enabled = (g_ascii_strcasecmp(trimmed, "enabled") == 0);
    g_free(copy);
    return enabled;
}

static const char *signal_icon_for_strength(int signal) {
    if (signal >= 75) return "󰤨";
    if (signal >= 50) return "󰤥";
    if (signal >= 25) return "󰤢";
    if (signal > 0)   return "󰤟";
    return "󰤯";
}

/* -------------------------------------------------------------------------
 * PID File Single-Instance Management ($XDG_RUNTIME_DIR/sys_wifi.pid)
 * ------------------------------------------------------------------------- */
static char *get_pid_file_path(void) {
    const char *runtime_dir = g_getenv("XDG_RUNTIME_DIR");
    if (runtime_dir && *runtime_dir) {
        return g_build_filename(runtime_dir, "sys_wifi.pid", NULL);
    }
    return g_strdup_printf("/tmp/sys_wifi-%u.pid", (unsigned int)getuid());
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
 * Notifications (Only for explicit action feedback/errors)
 * ------------------------------------------------------------------------- */
static void send_desktop_notif(const char *summary, const char *body, const char *urgency) {
    const char *argv[] = {
        "notify-send",
        "-a", "sys-wifi",
        "-u", urgency ? urgency : "normal",
        "-i", "network-wireless",
        summary ? summary : "Wi-Fi",
        body ? body : "",
        NULL
    };
    g_spawn_async(NULL, (char **)argv, NULL,
                  G_SPAWN_SEARCH_PATH | G_SPAWN_STDOUT_TO_DEV_NULL | G_SPAWN_STDERR_TO_DEV_NULL,
                  NULL, NULL, NULL, NULL);
}

/* -------------------------------------------------------------------------
 * Async Subprocess Runner (Zero UI Blocking)
 * ------------------------------------------------------------------------- */
typedef void (*NmcliDoneCb)(gboolean success, const char *stdout_str,
                            const char *stderr_str, gpointer user_data);

typedef struct {
    NmcliDoneCb cb;
    gpointer user_data;
} NmcliAsyncCall;

static void on_nmcli_communicate_done(GObject *source, GAsyncResult *res, gpointer user_data) {
    GSubprocess *proc = G_SUBPROCESS(source);
    NmcliAsyncCall *call = (NmcliAsyncCall *)user_data;
    char *stdout_buf = NULL;
    char *stderr_buf = NULL;
    GError *err = NULL;

    gboolean ok = g_subprocess_communicate_utf8_finish(proc, res, &stdout_buf, &stderr_buf, &err);
    gboolean success = FALSE;

    if (ok) {
        success = g_subprocess_get_successful(proc);
    } else if (err && !g_error_matches(err, G_IO_ERROR, G_IO_ERROR_CANCELLED)) {
        if (!stderr_buf || !*stderr_buf) {
            g_free(stderr_buf);
            stderr_buf = g_strdup(err->message);
        }
    }

    if (call->cb) {
        call->cb(success, stdout_buf ? stdout_buf : "", stderr_buf ? stderr_buf : "", call->user_data);
    }

    if (err) g_error_free(err);
    g_free(stdout_buf);
    g_free(stderr_buf);
    g_free(call);
}

static void run_nmcli_async_with_cancel(const char * const *argv, GCancellable *cancellable,
                                        NmcliDoneCb cb, gpointer user_data) {
    GError *err = NULL;
    GSubprocess *proc = g_subprocess_newv(
        argv,
        G_SUBPROCESS_FLAGS_STDOUT_PIPE | G_SUBPROCESS_FLAGS_STDERR_PIPE,
        &err
    );
    if (!proc) {
        if (cb) {
            cb(FALSE, "", err ? err->message : "Failed to launch nmcli", user_data);
        }
        if (err) g_error_free(err);
        return;
    }

    NmcliAsyncCall *call = g_new0(NmcliAsyncCall, 1);
    call->cb = cb;
    call->user_data = user_data;
    g_subprocess_communicate_utf8_async(
        proc, NULL, cancellable ? cancellable : app_state.cancellable,
        on_nmcli_communicate_done, call
    );
    g_object_unref(proc);
}

static void run_nmcli_async(const char * const *argv, NmcliDoneCb cb, gpointer user_data) {
    run_nmcli_async_with_cancel(argv, app_state.cancellable, cb, user_data);
}

/* -------------------------------------------------------------------------
 * Refresh Pipeline (Parallel Async Queries with Generation Guard)
 * ------------------------------------------------------------------------- */
typedef struct {
    guint gen;
    int pending;
    gboolean radio_enabled;
    NmcliDeviceInfo dev_info;
    GHashTable *saved_ssids;
    GPtrArray *saved_profiles;
    char *wifi_list_raw;
} RefreshBatch;

static gboolean radio_post_enable_rescan_cb(gpointer user_data) {
    (void)user_data;
    app_state.radio_rescan_timer_id = 0;
    if (!is_quitting && app_state.radio_enabled && !app_state.action_in_flight &&
        (!app_state.networks || app_state.networks->len == 0)) {
        refresh_wifi_state(TRUE);
    }
    return G_SOURCE_REMOVE;
}

static void refresh_batch_maybe_finish(RefreshBatch *batch) {
    if (batch->pending > 0) return;

    if (!is_quitting && batch->gen == app_state.refresh_generation) {
        app_state.radio_enabled = batch->radio_enabled;
        nmcli_device_info_clear(&app_state.dev_info);
        app_state.dev_info = batch->dev_info;
        memset(&batch->dev_info, 0, sizeof(batch->dev_info));

        if (app_state.networks) {
            g_ptr_array_free(app_state.networks, TRUE);
        }
        if (batch->radio_enabled) {
            app_state.networks = parse_wifi_list_output_with_profiles(
                batch->wifi_list_raw,
                batch->saved_ssids,
                batch->saved_profiles,
                app_state.dev_info.connection
            );
        } else {
            app_state.networks = g_ptr_array_new_with_free_func(wifi_network_free);
        }

        app_state.is_busy = FALSE;
        update_header_ui();
        rebuild_network_list();

        gint64 now_us = g_get_monotonic_time();
        if (!app_state.action_in_flight &&
            !app_state.pending_pw_ssid &&
            now_us >= app_state.feedback_sticky_until_us) {
            clear_feedback();
        }

        if (batch->radio_enabled && app_state.networks->len == 0 &&
            app_state.radio_rescan_timer_id == 0) {
            app_state.radio_rescan_timer_id = g_timeout_add(800, radio_post_enable_rescan_cb, NULL);
        }
    } else {
        nmcli_device_info_clear(&batch->dev_info);
    }

    if (batch->saved_ssids) g_hash_table_destroy(batch->saved_ssids);
    if (batch->saved_profiles) g_ptr_array_free(batch->saved_profiles, TRUE);
    g_free(batch->wifi_list_raw);
    g_free(batch);
}

static void on_radio_query_done(gboolean success, const char *stdout_str,
                                const char *stderr_str, gpointer user_data) {
    (void)stderr_str;
    RefreshBatch *batch = (RefreshBatch *)user_data;
    batch->radio_enabled = success ? parse_radio_wifi_output(stdout_str) : FALSE;
    batch->pending--;
    refresh_batch_maybe_finish(batch);
}

static void on_dev_query_done(gboolean success, const char *stdout_str,
                              const char *stderr_str, gpointer user_data) {
    (void)stderr_str;
    RefreshBatch *batch = (RefreshBatch *)user_data;
    if (success) {
        parse_dev_show_output(stdout_str, &batch->dev_info);
    }
    batch->pending--;
    refresh_batch_maybe_finish(batch);
}

static void on_profiles_detail_done(gboolean success, const char *stdout_str,
                                    const char *stderr_str, gpointer user_data) {
    (void)stderr_str;
    RefreshBatch *batch = (RefreshBatch *)user_data;
    if (success && stdout_str && *stdout_str) {
        batch->saved_profiles = parse_wifi_profiles_detail(stdout_str);
    }
    batch->pending--;
    refresh_batch_maybe_finish(batch);
}

static void on_saved_query_done(gboolean success, const char *stdout_str,
                                const char *stderr_str, gpointer user_data) {
    (void)stderr_str;
    RefreshBatch *batch = (RefreshBatch *)user_data;
    const char *raw = success ? stdout_str : "";
    batch->saved_ssids = parse_saved_connections_output(raw);

    GPtrArray *uuids = parse_saved_wifi_uuids(raw);
    if (uuids && uuids->len > 0 && !is_quitting) {
        const char **argv = g_new0(const char *, 6 + uuids->len + 1);
        argv[0] = "nmcli";
        argv[1] = "-t";
        argv[2] = "-f";
        argv[3] = "connection.id,connection.uuid,802-11-wireless.ssid,802-11-wireless-security.key-mgmt";
        argv[4] = "connection";
        argv[5] = "show";
        for (guint i = 0; i < uuids->len; i++) {
            argv[6 + i] = g_ptr_array_index(uuids, i);
        }
        argv[6 + uuids->len] = NULL;
        run_nmcli_async(argv, on_profiles_detail_done, batch);
        g_free(argv);
        g_ptr_array_free(uuids, TRUE);
        return;
    }

    if (uuids) g_ptr_array_free(uuids, TRUE);
    batch->pending--;
    refresh_batch_maybe_finish(batch);
}

static void on_wifi_list_query_done(gboolean success, const char *stdout_str,
                                    const char *stderr_str, gpointer user_data) {
    (void)stderr_str;
    RefreshBatch *batch = (RefreshBatch *)user_data;
    batch->wifi_list_raw = g_strdup(success ? stdout_str : "");
    batch->pending--;
    refresh_batch_maybe_finish(batch);
}

static void refresh_wifi_state(gboolean rescan) {
    if (is_quitting) return;

    app_state.refresh_generation++;
    app_state.is_busy = TRUE;
    if (app_state.rescan_btn) {
        gtk_widget_set_sensitive(app_state.rescan_btn, FALSE);
    }
    if (rescan && !app_state.action_in_flight) {
        set_feedback("Scanning Wi-Fi networks...", "feedback-busy");
    }

    RefreshBatch *batch = g_new0(RefreshBatch, 1);
    batch->gen = app_state.refresh_generation;
    batch->pending = 4;

    const char *argv_radio[] = {"nmcli", "radio", "wifi", NULL};
    const char *argv_dev[] = {
        "nmcli", "-t", "-f",
        "GENERAL.DEVICE,GENERAL.TYPE,GENERAL.STATE,GENERAL.CONNECTION,IP4.ADDRESS",
        "dev", "show", NULL
    };
    const char *argv_saved[] = {
        "nmcli", "-t", "-f", "NAME,TYPE,UUID", "connection", "show", NULL
    };
    const char *argv_list[] = {
        "nmcli", "-t", "-f", "IN-USE,SSID,SIGNAL,SECURITY,BARS",
        "dev", "wifi", "list", "--rescan", rescan ? "yes" : "auto", NULL
    };

    run_nmcli_async(argv_radio, on_radio_query_done, batch);
    run_nmcli_async(argv_dev, on_dev_query_done, batch);
    run_nmcli_async(argv_saved, on_saved_query_done, batch);
    run_nmcli_async(argv_list, on_wifi_list_query_done, batch);
}

/* -------------------------------------------------------------------------
 * Wi-Fi Actions (Async Connect, Disconnect, Forget, Radio Toggle)
 * ------------------------------------------------------------------------- */
typedef struct {
    char *ssid;
    char *success_verb;
    char *fail_verb;
    char *target_uuid;
    gboolean was_password_attempt;
    gboolean is_connect_action;
    gboolean target_is_open;
    guint radio_gen;
    guint action_gen;
} ActionCtx;

static void reset_action_cancellable(void) {
    if (app_state.action_cancellable) {
        g_cancellable_cancel(app_state.action_cancellable);
        g_object_unref(app_state.action_cancellable);
    }
    app_state.action_cancellable = g_cancellable_new();
}

static char *format_nmcli_error_summary(const char *raw_err) {
    if (!raw_err || *raw_err == '\0') {
        return g_strdup("Operation failed");
    }

    char *copy = g_strdup(raw_err);
    char *hint = strstr(copy, "\nHint:");
    if (!hint) hint = strstr(copy, "Hint: use 'journalctl");
    if (hint) *hint = '\0';

    g_strstrip(copy);
    char *msg_ptr = copy;
    if (g_str_has_prefix(msg_ptr, "Error: ")) {
        msg_ptr += strlen("Error: ");
    }
    char *res = g_strdup((*msg_ptr != '\0') ? msg_ptr : "Operation failed");
    g_free(copy);
    return res;
}

static gboolean is_aborted_by_radio_off(const ActionCtx *ctx, const char *raw_err) {
    if (!ctx) return FALSE;
    if (ctx->radio_gen != app_state.radio_generation || !app_state.radio_enabled) {
        return TRUE;
    }
    if (ctx->action_gen != app_state.action_generation) {
        return TRUE;
    }
    if (raw_err && strstr(raw_err, "base network connection was interrupted") != NULL &&
        !app_state.radio_enabled) {
        return TRUE;
    }
    return FALSE;
}

static gboolean is_auth_failure_error(const char *err) {
    if (!err) return FALSE;
    return (strstr(err, "Secrets were required") != NULL ||
            strstr(err, "No secrets") != NULL ||
            strstr(err, "802-11-wireless-security") != NULL ||
            strstr(err, "wrong password") != NULL ||
            strstr(err, "Wrong password") != NULL ||
            strstr(err, "password") != NULL);
}

static void action_ctx_free(ActionCtx *ctx) {
    if (!ctx) return;
    g_free(ctx->ssid);
    g_free(ctx->success_verb);
    g_free(ctx->fail_verb);
    g_free(ctx->target_uuid);
    g_free(ctx);
}

static void on_wifi_action_done(gboolean success, const char *stdout_str,
                                const char *stderr_str, gpointer user_data) {
    ActionCtx *ctx = (ActionCtx *)user_data;
    gboolean superseded = (ctx->action_gen != app_state.action_generation);

    if (!is_quitting && !superseded) {
        app_state.action_in_flight = FALSE;
        g_free(app_state.connecting_ssid);
        app_state.connecting_ssid = NULL;

        if (success) {
            g_free(app_state.pending_pw_ssid);
            app_state.pending_pw_ssid = NULL;
            g_free(app_state.expanded_ssid);
            app_state.expanded_ssid = NULL;

            char *msg = g_strdup_printf("%s: %s", ctx->success_verb, ctx->ssid);
            app_state.feedback_sticky_until_us = g_get_monotonic_time() + 3500000;
            set_feedback(msg, "feedback-ok");
            send_desktop_notif("Wi-Fi", msg, "normal");
            g_free(msg);
            refresh_wifi_state(FALSE);
        } else {
            const char *detail = (stderr_str && *stderr_str) ? stderr_str : stdout_str;
            if (is_aborted_by_radio_off(ctx, detail)) {
                app_state.feedback_sticky_until_us = g_get_monotonic_time() + 2500000;
                set_feedback(app_state.radio_enabled ? "Switching network..." : "Wi-Fi disabled", "feedback-busy");
                refresh_wifi_state(FALSE);
            } else {
                char *clean_err = format_nmcli_error_summary(detail);
                char *msg = g_strdup_printf("%s failed: %s", ctx->fail_verb, clean_err);
                app_state.feedback_sticky_until_us = g_get_monotonic_time() + 5000000;
                set_feedback(msg, "feedback-err");
                send_desktop_notif("Wi-Fi Error", msg, "critical");

                if (ctx->was_password_attempt ||
                    (ctx->is_connect_action && !ctx->target_is_open && is_auth_failure_error(clean_err))) {
                    g_free(app_state.pending_pw_ssid);
                    app_state.pending_pw_ssid = g_strdup(ctx->ssid);
                }
                g_free(clean_err);
                g_free(msg);
                refresh_wifi_state(FALSE);
            }
        }
    }
    action_ctx_free(ctx);
}

static ActionCtx *action_ctx_new(const char *ssid, const char *success_verb,
                                 const char *fail_verb, const char *target_uuid,
                                 gboolean pw_attempt, gboolean is_connect,
                                 gboolean is_open) {
    ActionCtx *ctx = g_new0(ActionCtx, 1);
    ctx->ssid = g_strdup(ssid ? ssid : "");
    ctx->success_verb = g_strdup(success_verb ? success_verb : "Done");
    ctx->fail_verb = g_strdup(fail_verb ? fail_verb : "Action");
    ctx->target_uuid = target_uuid ? g_strdup(target_uuid) : NULL;
    ctx->was_password_attempt = pw_attempt;
    ctx->is_connect_action = is_connect;
    ctx->target_is_open = is_open;
    ctx->radio_gen = app_state.radio_generation;
    ctx->action_gen = app_state.action_generation;
    return ctx;
}

static gboolean begin_wifi_action(const char *ssid, const char *banner_msg) {
    if (app_state.action_in_flight && ssid && app_state.connecting_ssid &&
        strcmp(app_state.connecting_ssid, ssid) == 0) {
        return FALSE;
    }
    reset_action_cancellable();
    app_state.action_generation++;
    app_state.action_in_flight = TRUE;
    g_free(app_state.connecting_ssid);
    app_state.connecting_ssid = g_strdup(ssid ? ssid : "");
    app_state.feedback_sticky_until_us = g_get_monotonic_time() + 20000000;
    set_feedback(banner_msg, "feedback-busy");
    return TRUE;
}

static void action_connect_saved(const WifiNetwork *net) {
    if (!net || !net->ssid) return;
    char *msg = g_strdup_printf("Connecting to %s...", net->ssid);
    if (!begin_wifi_action(net->ssid, msg)) {
        g_free(msg);
        return;
    }
    g_free(msg);

    ActionCtx *ctx = action_ctx_new(
        net->ssid, "Connected", "Connect", net->matched_uuid,
        FALSE, TRUE, net->is_open
    );
    if (net->matched_uuid && *net->matched_uuid) {
        const char *argv[] = {"nmcli", "--wait", "20", "con", "up", "uuid", net->matched_uuid, NULL};
        run_nmcli_async_with_cancel(argv, app_state.action_cancellable, on_wifi_action_done, ctx);
    } else {
        const char *argv[] = {"nmcli", "--wait", "20", "con", "up", "id", net->ssid, NULL};
        run_nmcli_async_with_cancel(argv, app_state.action_cancellable, on_wifi_action_done, ctx);
    }
}

static void action_connect_open(const WifiNetwork *net) {
    if (!net || !net->ssid) return;
    char *msg = g_strdup_printf("Connecting to %s...", net->ssid);
    if (!begin_wifi_action(net->ssid, msg)) {
        g_free(msg);
        return;
    }
    g_free(msg);

    ActionCtx *ctx = action_ctx_new(
        net->ssid, "Connected", "Connect", net->matched_uuid,
        FALSE, TRUE, TRUE
    );
    const char *argv[] = {"nmcli", "--wait", "20", "dev", "wifi", "connect", net->ssid, NULL};
    run_nmcli_async_with_cancel(argv, app_state.action_cancellable, on_wifi_action_done, ctx);
}

static void on_pw_modify_done(gboolean success, const char *stdout_str,
                              const char *stderr_str, gpointer user_data) {
    ActionCtx *ctx = (ActionCtx *)user_data;
    if (is_quitting || ctx->action_gen != app_state.action_generation) {
        action_ctx_free(ctx);
        return;
    }
    if (!success) {
        on_wifi_action_done(FALSE, stdout_str, stderr_str, ctx);
        return;
    }
    const char *argv[] = {"nmcli", "--wait", "20", "con", "up", "uuid", ctx->target_uuid, NULL};
    run_nmcli_async_with_cancel(argv, app_state.action_cancellable, on_wifi_action_done, ctx);
}

static void action_connect_with_password(const WifiNetwork *net, const char *password) {
    if (!net || !net->ssid) return;
    if (!password || *password == '\0') {
        app_state.feedback_sticky_until_us = g_get_monotonic_time() + 3000000;
        set_feedback("Enter a Wi-Fi password first.", "feedback-err");
        return;
    }
    char *msg = g_strdup_printf("Connecting to %s...", net->ssid);
    if (!begin_wifi_action(net->ssid, msg)) {
        g_free(msg);
        return;
    }
    g_free(msg);

    if (net->matched_uuid && *net->matched_uuid && !net->has_incompatible_saved) {
        ActionCtx *ctx = action_ctx_new(
            net->ssid, "Connected", "Connect", net->matched_uuid,
            TRUE, TRUE, FALSE
        );
        const char *argv[] = {
            "nmcli", "con", "modify", "uuid", net->matched_uuid,
            "802-11-wireless-security.key-mgmt", "wpa-psk",
            "802-11-wireless-security.psk", password, NULL
        };
        run_nmcli_async_with_cancel(argv, app_state.action_cancellable, on_pw_modify_done, ctx);
    } else {
        ActionCtx *ctx = action_ctx_new(
            net->ssid, "Connected", "Connect", NULL,
            TRUE, TRUE, FALSE
        );
        const char *argv[] = {
            "nmcli", "--wait", "20", "dev", "wifi", "connect", net->ssid,
            "password", password, NULL
        };
        run_nmcli_async_with_cancel(argv, app_state.action_cancellable, on_wifi_action_done, ctx);
    }
}

static void action_disconnect(const char *ssid) {
    const char *dev = (app_state.dev_info.device && *app_state.dev_info.device)
                      ? app_state.dev_info.device : "wlp2s0";
    char *msg = g_strdup_printf("Disconnecting %s...", ssid);
    begin_wifi_action(NULL, msg);
    g_free(msg);
    const char *argv[] = {"nmcli", "dev", "disconnect", dev, NULL};
    run_nmcli_async_with_cancel(
        argv, app_state.action_cancellable, on_wifi_action_done,
        action_ctx_new(ssid, "Disconnected", "Disconnect", NULL, FALSE, FALSE, FALSE)
    );
}

static void action_forget(const WifiNetwork *net) {
    if (!net || !net->ssid) return;
    char *msg = g_strdup_printf("Forgetting %s...", net->ssid);
    begin_wifi_action(NULL, msg);
    g_free(msg);

    const char *del_key = NULL;
    const char *del_val = NULL;
    if (net->matched_uuid && *net->matched_uuid) {
        del_key = "uuid";
        del_val = net->matched_uuid;
    } else if (net->in_use && app_state.dev_info.connection && *app_state.dev_info.connection) {
        del_key = "id";
        del_val = app_state.dev_info.connection;
    } else {
        del_key = "id";
        del_val = net->ssid;
    }
    const char *argv[] = {"nmcli", "con", "delete", del_key, del_val, NULL};
    run_nmcli_async_with_cancel(
        argv, app_state.action_cancellable, on_wifi_action_done,
        action_ctx_new(net->ssid, "Forgot", "Forget", net->matched_uuid, FALSE, FALSE, net->is_open)
    );
}

static void on_radio_toggle_done(gboolean success, const char *stdout_str,
                                 const char *stderr_str, gpointer user_data) {
    (void)stdout_str;
    gboolean target_on = GPOINTER_TO_INT(user_data) != 0;
    if (is_quitting) return;

    if (!success) {
        char *err_txt = format_nmcli_error_summary(
            (stderr_str && *stderr_str) ? stderr_str : "Failed to toggle Wi-Fi radio");
        app_state.feedback_sticky_until_us = g_get_monotonic_time() + 4000000;
        set_feedback(err_txt, "feedback-err");
        send_desktop_notif("Wi-Fi Error", err_txt, "critical");
        g_free(err_txt);
    } else {
        app_state.radio_enabled = target_on;
        app_state.feedback_sticky_until_us = g_get_monotonic_time() + 2500000;
        set_feedback(target_on ? "Wi-Fi enabled" : "Wi-Fi disabled",
                     target_on ? "feedback-ok" : "feedback-busy");
    }
    refresh_wifi_state(target_on);
}

static gboolean on_power_switch_state_set(GtkSwitch *sw, gboolean state, gpointer user_data) {
    (void)sw;
    (void)user_data;
    if (app_state.ignore_switch_signal) return FALSE;

    if (app_state.radio_rescan_timer_id != 0) {
        g_source_remove(app_state.radio_rescan_timer_id);
        app_state.radio_rescan_timer_id = 0;
    }
    reset_action_cancellable();
    app_state.action_generation++;
    app_state.action_in_flight = FALSE;
    g_free(app_state.connecting_ssid);
    app_state.connecting_ssid = NULL;
    app_state.radio_generation++;
    app_state.radio_enabled = state;
    app_state.feedback_sticky_until_us = g_get_monotonic_time() + 4000000;
    set_feedback(state ? "Enabling Wi-Fi..." : "Disabling Wi-Fi...", "feedback-busy");
    const char *argv[] = {"nmcli", "radio", "wifi", state ? "on" : "off", NULL};
    run_nmcli_async(argv, on_radio_toggle_done, GINT_TO_POINTER(state ? 1 : 0));
    return FALSE;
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
    if (app_state.radio_rescan_timer_id != 0) {
        g_source_remove(app_state.radio_rescan_timer_id);
        app_state.radio_rescan_timer_id = 0;
    }
    if (app_state.cancellable) {
        g_cancellable_cancel(app_state.cancellable);
    }
    if (app_state.action_cancellable) {
        g_cancellable_cancel(app_state.action_cancellable);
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
    if (app_state.radio_rescan_timer_id != 0) {
        g_source_remove(app_state.radio_rescan_timer_id);
        app_state.radio_rescan_timer_id = 0;
    }
    if (app_state.cancellable) {
        g_cancellable_cancel(app_state.cancellable);
    }
    if (app_state.action_cancellable) {
        g_cancellable_cancel(app_state.action_cancellable);
    }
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
        GtkWidget *ev_widget = gtk_get_event_widget((GdkEvent *)event);
        if (ev_widget && gtk_widget_get_toplevel(ev_widget) != widget) {
            return GDK_EVENT_PROPAGATE;
        }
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
 * UI Rendering & Row Interactions
 * ------------------------------------------------------------------------- */
static void set_feedback(const char *msg, const char *style_class) {
    if (!app_state.feedback_box || !app_state.feedback_label) return;
    GtkStyleContext *ctx = gtk_widget_get_style_context(app_state.feedback_label);
    gtk_style_context_remove_class(ctx, "feedback-busy");
    gtk_style_context_remove_class(ctx, "feedback-ok");
    gtk_style_context_remove_class(ctx, "feedback-err");
    if (style_class) {
        gtk_style_context_add_class(ctx, style_class);
    }
    gtk_label_set_text(GTK_LABEL(app_state.feedback_label), msg ? msg : "");
    gtk_widget_show(app_state.feedback_box);
}

static void clear_feedback(void) {
    if (!app_state.feedback_box) return;
    gtk_widget_hide(app_state.feedback_box);
}

static void update_header_ui(void) {
    if (!app_state.header_icon || !app_state.status_subtitle || !app_state.power_switch) return;

    app_state.ignore_switch_signal = TRUE;
    gtk_switch_set_active(GTK_SWITCH(app_state.power_switch), app_state.radio_enabled);
    gtk_switch_set_state(GTK_SWITCH(app_state.power_switch), app_state.radio_enabled);
    app_state.ignore_switch_signal = FALSE;

    if (app_state.rescan_btn) {
        gtk_widget_set_sensitive(app_state.rescan_btn, app_state.radio_enabled && !app_state.is_busy);
    }

    GtkStyleContext *sub_ctx = gtk_widget_get_style_context(app_state.status_subtitle);
    gtk_style_context_remove_class(sub_ctx, "status-connected");
    gtk_style_context_remove_class(sub_ctx, "status-off");
    gtk_style_context_remove_class(sub_ctx, "status-idle");

    if (!app_state.radio_enabled) {
        gtk_label_set_text(GTK_LABEL(app_state.header_icon), "󰖪");
        gtk_label_set_text(GTK_LABEL(app_state.status_subtitle), "Wi-Fi Disabled");
        gtk_style_context_add_class(sub_ctx, "status-off");
    } else if (app_state.dev_info.connected &&
               app_state.dev_info.connection && *app_state.dev_info.connection) {
        gtk_label_set_text(GTK_LABEL(app_state.header_icon), "󰖨");
        char *sub = (app_state.dev_info.ipv4 && *app_state.dev_info.ipv4)
                    ? g_strdup_printf("● %s  •  %s", app_state.dev_info.connection, app_state.dev_info.ipv4)
                    : g_strdup_printf("● %s", app_state.dev_info.connection);
        gtk_label_set_text(GTK_LABEL(app_state.status_subtitle), sub);
        gtk_style_context_add_class(sub_ctx, "status-connected");
        g_free(sub);
    } else {
        gtk_label_set_text(GTK_LABEL(app_state.header_icon), "󰖨");
        gtk_label_set_text(GTK_LABEL(app_state.status_subtitle), "Disconnected");
        gtk_style_context_add_class(sub_ctx, "status-idle");
    }
}

static void collapse_other_drawers(NetworkRowCtx *keep) {
    if (!app_state.row_ctxs) return;
    for (guint i = 0; i < app_state.row_ctxs->len; i++) {
        NetworkRowCtx *rc = g_ptr_array_index(app_state.row_ctxs, i);
        if (rc != keep && rc->revealer) {
            gtk_revealer_set_reveal_child(GTK_REVEALER(rc->revealer), FALSE);
        }
    }
}

static void on_pw_toggle_clicked(GtkButton *btn, gpointer user_data) {
    NetworkRowCtx *rc = (NetworkRowCtx *)user_data;
    if (!rc || !rc->pw_entry) return;
    gboolean vis = gtk_entry_get_visibility(GTK_ENTRY(rc->pw_entry));
    gtk_entry_set_visibility(GTK_ENTRY(rc->pw_entry), !vis);
    gtk_button_set_label(btn, vis ? "󰈈" : "󰈉");
}

static gboolean focus_entry_idle_cb(gpointer user_data) {
    GtkWidget *entry = GTK_WIDGET(user_data);
    if (GTK_IS_WIDGET(entry) && gtk_widget_get_visible(entry) && gtk_widget_is_sensitive(entry)) {
        gtk_widget_grab_focus(entry);
    }
    g_object_unref(entry);
    return G_SOURCE_REMOVE;
}

static void focus_pw_entry_safe(GtkWidget *pw_entry) {
    if (!pw_entry) return;
    gtk_widget_grab_focus(pw_entry);
    g_idle_add(focus_entry_idle_cb, g_object_ref(pw_entry));
}

static void on_pw_connect_triggered(GtkWidget *widget, gpointer user_data) {
    (void)widget;
    NetworkRowCtx *rc = (NetworkRowCtx *)user_data;
    if (!rc || !rc->net || !rc->pw_entry) return;
    const char *pw = gtk_entry_get_text(GTK_ENTRY(rc->pw_entry));
    action_connect_with_password(rc->net, pw);
}

static void on_pw_cancel_clicked(GtkButton *btn, gpointer user_data) {
    (void)btn;
    NetworkRowCtx *rc = (NetworkRowCtx *)user_data;
    if (!rc) return;
    if (rc->revealer) {
        gtk_revealer_set_reveal_child(GTK_REVEALER(rc->revealer), FALSE);
    }
    g_free(app_state.expanded_ssid);
    app_state.expanded_ssid = NULL;
    g_free(app_state.pending_pw_ssid);
    app_state.pending_pw_ssid = NULL;
    app_state.feedback_sticky_until_us = 0;
    clear_feedback();
    if (rc->row) {
        gtk_widget_grab_focus(rc->row);
    }
}

static void on_disconnect_clicked(GtkButton *btn, gpointer user_data) {
    (void)btn;
    NetworkRowCtx *rc = (NetworkRowCtx *)user_data;
    if (!rc || !rc->net) return;
    action_disconnect(rc->net->ssid);
}

static void on_forget_clicked(GtkButton *btn, gpointer user_data) {
    (void)btn;
    NetworkRowCtx *rc = (NetworkRowCtx *)user_data;
    if (!rc || !rc->net) return;
    action_forget(rc->net);
}

static void activate_network_row_ctx(NetworkRowCtx *rc) {
    if (!rc || !rc->net) return;
    WifiNetwork *net = rc->net;

    if (net->in_use) {
        gboolean shown = rc->revealer ? gtk_revealer_get_reveal_child(GTK_REVEALER(rc->revealer)) : FALSE;
        collapse_other_drawers(rc);
        if (rc->revealer) {
            gtk_revealer_set_reveal_child(GTK_REVEALER(rc->revealer), !shown);
        }
        g_free(app_state.expanded_ssid);
        app_state.expanded_ssid = !shown ? g_strdup(net->ssid) : NULL;
    } else if (net->is_saved) {
        if (app_state.pending_pw_ssid && strcmp(app_state.pending_pw_ssid, net->ssid) == 0 && rc->revealer) {
            collapse_other_drawers(rc);
            gtk_revealer_set_reveal_child(GTK_REVEALER(rc->revealer), TRUE);
            focus_pw_entry_safe(rc->pw_entry);
        } else {
            collapse_other_drawers(NULL);
            action_connect_saved(net);
        }
    } else if (net->is_open) {
        collapse_other_drawers(NULL);
        action_connect_open(net);
    } else {
        gboolean shown = rc->revealer ? gtk_revealer_get_reveal_child(GTK_REVEALER(rc->revealer)) : FALSE;
        collapse_other_drawers(rc);
        if (!shown && rc->revealer) {
            gtk_revealer_set_reveal_child(GTK_REVEALER(rc->revealer), TRUE);
            g_free(app_state.expanded_ssid);
            app_state.expanded_ssid = g_strdup(net->ssid);
        }
        focus_pw_entry_safe(rc->pw_entry);
    }
}

static void on_listbox_row_activated(GtkListBox *box, GtkListBoxRow *row, gpointer user_data) {
    (void)box;
    (void)user_data;
    if (!row) return;
    NetworkRowCtx *rc = (NetworkRowCtx *)g_object_get_data(G_OBJECT(row), "row-ctx");
    activate_network_row_ctx(rc);
}

static GtkWidget *build_network_row(WifiNetwork *net) {
    GtkWidget *row = gtk_list_box_row_new();
    gtk_style_context_add_class(gtk_widget_get_style_context(row), "wifi-row");
    if (net->in_use) {
        gtk_style_context_add_class(gtk_widget_get_style_context(row), "wifi-row-connected");
    }

    NetworkRowCtx *rc = g_new0(NetworkRowCtx, 1);
    rc->row = row;
    rc->net = net;
    g_ptr_array_add(app_state.row_ctxs, rc);
    g_object_set_data(G_OBJECT(row), "row-ctx", rc);

    GtkWidget *vbox = gtk_box_new(GTK_ORIENTATION_VERTICAL, 6);
    gtk_container_add(GTK_CONTAINER(row), vbox);

    /* Top summary line */
    GtkWidget *top = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 10);
    gtk_box_pack_start(GTK_BOX(vbox), top, FALSE, FALSE, 0);

    GtkWidget *sig_icon = gtk_label_new(signal_icon_for_strength(net->signal));
    gtk_style_context_add_class(gtk_widget_get_style_context(sig_icon),
                                net->in_use ? "sig-icon-connected" : "sig-icon");
    gtk_box_pack_start(GTK_BOX(top), sig_icon, FALSE, FALSE, 0);

    GtkWidget *ssid_lbl = gtk_label_new(net->ssid);
    gtk_label_set_xalign(GTK_LABEL(ssid_lbl), 0.0);
    gtk_label_set_ellipsize(GTK_LABEL(ssid_lbl), PANGO_ELLIPSIZE_END);
    gtk_style_context_add_class(gtk_widget_get_style_context(ssid_lbl), "ssid-label");
    gtk_box_pack_start(GTK_BOX(top), ssid_lbl, TRUE, TRUE, 0);

    if (net->in_use) {
        GtkWidget *badge = gtk_label_new("Connected");
        gtk_style_context_add_class(gtk_widget_get_style_context(badge), "badge-connected");
        gtk_box_pack_end(GTK_BOX(top), badge, FALSE, FALSE, 0);
    } else if (net->is_saved) {
        GtkWidget *forget_saved = gtk_button_new_with_label("󰆴");
        gtk_widget_set_tooltip_text(forget_saved, "Forget saved network");
        gtk_style_context_add_class(gtk_widget_get_style_context(forget_saved), "btn-row-forget");
        g_signal_connect(forget_saved, "clicked", G_CALLBACK(on_forget_clicked), rc);
        gtk_box_pack_end(GTK_BOX(top), forget_saved, FALSE, FALSE, 0);

        GtkWidget *badge = gtk_label_new("Saved");
        gtk_style_context_add_class(gtk_widget_get_style_context(badge), "badge-saved");
        gtk_box_pack_end(GTK_BOX(top), badge, FALSE, FALSE, 0);
    }

    char *meta_txt = net->is_open
                     ? g_strdup_printf("Open  %d%%", net->signal)
                     : g_strdup_printf("󰌾  %d%%", net->signal);
    GtkWidget *meta_lbl = gtk_label_new(meta_txt);
    gtk_style_context_add_class(gtk_widget_get_style_context(meta_lbl), "meta-label");
    gtk_box_pack_end(GTK_BOX(top), meta_lbl, FALSE, FALSE, 0);
    g_free(meta_txt);

    /* Expandable inline action / password drawer */
    gboolean want_pw_retry = (app_state.pending_pw_ssid && strcmp(app_state.pending_pw_ssid, net->ssid) == 0);
    if (net->in_use || (!net->is_saved && !net->is_open) || (want_pw_retry && !net->is_open)) {
        GtkWidget *revealer = gtk_revealer_new();
        gtk_revealer_set_transition_type(GTK_REVEALER(revealer), GTK_REVEALER_TRANSITION_TYPE_SLIDE_DOWN);
        gtk_revealer_set_transition_duration(GTK_REVEALER(revealer), 120);
        rc->revealer = revealer;
        gtk_box_pack_start(GTK_BOX(vbox), revealer, FALSE, FALSE, 0);

        GtkWidget *drawer = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 6);
        gtk_style_context_add_class(gtk_widget_get_style_context(drawer), "drawer-box");
        gtk_container_add(GTK_CONTAINER(revealer), drawer);

        if (net->in_use) {
            GtkWidget *disc_btn = gtk_button_new_with_label("Disconnect");
            gtk_style_context_add_class(gtk_widget_get_style_context(disc_btn), "btn-action");
            g_signal_connect(disc_btn, "clicked", G_CALLBACK(on_disconnect_clicked), rc);
            gtk_box_pack_start(GTK_BOX(drawer), disc_btn, TRUE, TRUE, 0);

            GtkWidget *forget_btn = gtk_button_new_with_label("Forget");
            gtk_style_context_add_class(gtk_widget_get_style_context(forget_btn), "btn-danger");
            g_signal_connect(forget_btn, "clicked", G_CALLBACK(on_forget_clicked), rc);
            gtk_box_pack_start(GTK_BOX(drawer), forget_btn, TRUE, TRUE, 0);
        } else if (!net->is_open) {
            GtkWidget *pw_entry = gtk_entry_new();
            gtk_entry_set_visibility(GTK_ENTRY(pw_entry), FALSE);
            gtk_entry_set_placeholder_text(GTK_ENTRY(pw_entry), "Wi-Fi password...");
            gtk_style_context_add_class(gtk_widget_get_style_context(pw_entry), "pw-entry");
            g_signal_connect(pw_entry, "activate", G_CALLBACK(on_pw_connect_triggered), rc);
            rc->pw_entry = pw_entry;
            gtk_box_pack_start(GTK_BOX(drawer), pw_entry, TRUE, TRUE, 0);

            GtkWidget *eye_btn = gtk_button_new_with_label("󰈈");
            gtk_widget_set_tooltip_text(eye_btn, "Show/Hide password");
            gtk_style_context_add_class(gtk_widget_get_style_context(eye_btn), "btn-eye");
            g_signal_connect(eye_btn, "clicked", G_CALLBACK(on_pw_toggle_clicked), rc);
            rc->pw_toggle_btn = eye_btn;
            gtk_box_pack_start(GTK_BOX(drawer), eye_btn, FALSE, FALSE, 0);

            GtkWidget *conn_btn = gtk_button_new_with_label("Connect");
            gtk_style_context_add_class(gtk_widget_get_style_context(conn_btn), "btn-connect");
            g_signal_connect(conn_btn, "clicked", G_CALLBACK(on_pw_connect_triggered), rc);
            gtk_box_pack_start(GTK_BOX(drawer), conn_btn, FALSE, FALSE, 0);

            GtkWidget *cancel_btn = gtk_button_new_with_label("󰅖");
            gtk_widget_set_tooltip_text(cancel_btn, "Cancel");
            gtk_style_context_add_class(gtk_widget_get_style_context(cancel_btn), "btn-icon");
            g_signal_connect(cancel_btn, "clicked", G_CALLBACK(on_pw_cancel_clicked), rc);
            gtk_box_pack_start(GTK_BOX(drawer), cancel_btn, FALSE, FALSE, 0);
        }

        const char *reopen_ssid = app_state.pending_pw_ssid ? app_state.pending_pw_ssid : app_state.expanded_ssid;
        if (reopen_ssid && strcmp(reopen_ssid, net->ssid) == 0) {
            gtk_revealer_set_reveal_child(GTK_REVEALER(revealer), TRUE);
        }
    }

    return row;
}

static void clear_listbox(void) {
    if (!app_state.listbox) return;
    GList *children = gtk_container_get_children(GTK_CONTAINER(app_state.listbox));
    for (GList *l = children; l != NULL; l = l->next) {
        gtk_container_remove(GTK_CONTAINER(app_state.listbox), GTK_WIDGET(l->data));
    }
    g_list_free(children);
    if (app_state.row_ctxs) {
        g_ptr_array_free(app_state.row_ctxs, TRUE);
    }
    app_state.row_ctxs = g_ptr_array_new_with_free_func(g_free);
}

static void rebuild_network_list(void) {
    if (!app_state.listbox || !app_state.placeholder_label) return;
    clear_listbox();

    if (!app_state.radio_enabled) {
        gtk_label_set_text(GTK_LABEL(app_state.placeholder_label),
                           "Wi-Fi radio is off.\nToggle the switch above to scan.");
        gtk_widget_show(app_state.placeholder_label);
        gtk_widget_hide(app_state.scrolled_window);
        return;
    }

    if (!app_state.networks || app_state.networks->len == 0) {
        gtk_label_set_text(GTK_LABEL(app_state.placeholder_label),
                           app_state.is_busy ? "Scanning for networks..." : "No Wi-Fi networks found.");
        gtk_widget_show(app_state.placeholder_label);
        gtk_widget_hide(app_state.scrolled_window);
        return;
    }

    gtk_widget_hide(app_state.placeholder_label);
    gtk_widget_show(app_state.scrolled_window);

    GtkListBoxRow *row_to_select = NULL;
    for (guint i = 0; i < app_state.networks->len; i++) {
        WifiNetwork *net = g_ptr_array_index(app_state.networks, i);
        GtkWidget *row = build_network_row(net);
        gtk_list_box_insert(GTK_LIST_BOX(app_state.listbox), row, -1);
        if (i == 0) row_to_select = GTK_LIST_BOX_ROW(row);
        if (app_state.pending_pw_ssid && strcmp(app_state.pending_pw_ssid, net->ssid) == 0) {
            row_to_select = GTK_LIST_BOX_ROW(row);
        }
    }

    gtk_widget_show_all(app_state.listbox);
    if (row_to_select) {
        gtk_list_box_select_row(GTK_LIST_BOX(app_state.listbox), row_to_select);
    }

    if (app_state.pending_pw_ssid) {
        for (guint i = 0; i < app_state.row_ctxs->len; i++) {
            NetworkRowCtx *rc = g_ptr_array_index(app_state.row_ctxs, i);
            if (rc->net && strcmp(rc->net->ssid, app_state.pending_pw_ssid) == 0 && rc->pw_entry) {
                focus_pw_entry_safe(rc->pw_entry);
                break;
            }
        }
        g_free(app_state.pending_pw_ssid);
        app_state.pending_pw_ssid = NULL;
    }
}

/* -------------------------------------------------------------------------
 * Keyboard Navigation & Rescan
 * ------------------------------------------------------------------------- */
static void on_rescan_clicked(GtkButton *btn, gpointer user_data) {
    (void)btn;
    (void)user_data;
    refresh_wifi_state(TRUE);
}

static void move_listbox_selection(int delta) {
    if (!app_state.listbox || !app_state.networks || app_state.networks->len == 0) return;
    GtkListBoxRow *cur = gtk_list_box_get_selected_row(GTK_LIST_BOX(app_state.listbox));
    int idx = cur ? gtk_list_box_row_get_index(cur) : -1;
    int next = idx + delta;
    if (next < 0) next = 0;
    if (next >= (int)app_state.networks->len) next = (int)app_state.networks->len - 1;
    GtkListBoxRow *target = gtk_list_box_get_row_at_index(GTK_LIST_BOX(app_state.listbox), next);
    if (target) {
        gtk_list_box_select_row(GTK_LIST_BOX(app_state.listbox), target);
        gtk_widget_grab_focus(GTK_WIDGET(target));
    }
}

static gboolean on_window_key_press(GtkWidget *widget, GdkEventKey *event, gpointer user_data) {
    (void)widget;
    (void)user_data;

    if (event->keyval == GDK_KEY_Escape) {
        start_close_animation();
        return GDK_EVENT_STOP;
    }

    GtkWidget *focus = gtk_window_get_focus(GTK_WINDOW(app_state.window));
    gboolean in_entry = (focus && (GTK_IS_ENTRY(focus) || GTK_IS_EDITABLE(focus)));

    if (!in_entry) {
        if (event->keyval == GDK_KEY_Up ||
            ((event->state & GDK_CONTROL_MASK) && (event->keyval == GDK_KEY_p || event->keyval == GDK_KEY_P))) {
            move_listbox_selection(-1);
            return GDK_EVENT_STOP;
        }
        if (event->keyval == GDK_KEY_Down ||
            ((event->state & GDK_CONTROL_MASK) && (event->keyval == GDK_KEY_n || event->keyval == GDK_KEY_N))) {
            move_listbox_selection(1);
            return GDK_EVENT_STOP;
        }
        if (event->keyval == GDK_KEY_r || event->keyval == GDK_KEY_R) {
            if (app_state.radio_enabled && !app_state.is_busy) {
                refresh_wifi_state(TRUE);
            }
            return GDK_EVENT_STOP;
        }
        if (event->keyval == GDK_KEY_Return || event->keyval == GDK_KEY_KP_Enter) {
            if (focus && (GTK_IS_BUTTON(focus) || GTK_IS_SWITCH(focus))) {
                return GDK_EVENT_PROPAGATE;
            }
            GtkListBoxRow *sel = gtk_list_box_get_selected_row(GTK_LIST_BOX(app_state.listbox));
            if (sel) {
                NetworkRowCtx *rc = (NetworkRowCtx *)g_object_get_data(G_OBJECT(sel), "row-ctx");
                activate_network_row_ctx(rc);
                return GDK_EVENT_STOP;
            }
        }
    }

    return GDK_EVENT_PROPAGATE;
}

/* -------------------------------------------------------------------------
 * Dusk Horizon CSS Styling (Split to keep every literal well under 4095B)
 * ------------------------------------------------------------------------- */
static void load_css(void) {
    static const char *css_base =
        "window { background-color: transparent; }\n"
        "#main-box { padding: 14px 16px; }\n"
        ".header-bar { padding-bottom: 10px; border-bottom: 1px solid #23243b; }\n"
        ".header-icon { font-family: 'JetBrainsMono Nerd Font', monospace; font-size: 16pt; color: #f7b277; }\n"
        ".header-title { font-family: 'JetBrainsMono Nerd Font', monospace; font-size: 12.5pt; font-weight: bold; color: #f3e6dc; }\n"
        ".status-connected { font-family: 'JetBrainsMono Nerd Font', monospace; font-size: 8.5pt; color: #8dd39e; }\n"
        ".status-off { font-family: 'JetBrainsMono Nerd Font', monospace; font-size: 8.5pt; color: #eb6f7c; }\n"
        ".status-idle { font-family: 'JetBrainsMono Nerd Font', monospace; font-size: 8.5pt; color: #b8adc4; }\n"
        ".feedback-box { background-color: rgba(35, 36, 59, 0.85); border-radius: 8px; padding: 6px 10px; }\n"
        ".feedback-busy { font-family: 'JetBrainsMono Nerd Font', monospace; font-size: 8.5pt; color: #f7b277; }\n"
        ".feedback-ok { font-family: 'JetBrainsMono Nerd Font', monospace; font-size: 8.5pt; color: #8dd39e; }\n"
        ".feedback-err { font-family: 'JetBrainsMono Nerd Font', monospace; font-size: 8.5pt; color: #eb6f7c; }\n";

    static const char *css_controls =
        ".btn-rescan { background-color: #23243b; color: #f3e6dc; border: 1px solid #343252; border-radius: 8px; padding: 4px 10px; font-family: 'JetBrainsMono Nerd Font', monospace; font-size: 9.5pt; }\n"
        ".btn-rescan:hover { background-color: rgba(247, 178, 119, 0.18); border-color: #f7b277; color: #f7b277; }\n"
        ".btn-rescan:disabled { opacity: 0.45; }\n"
        "switch { background-color: #23243b; border: 1px solid #343252; border-radius: 12px; min-width: 44px; min-height: 22px; }\n"
        "switch:checked { background-color: rgba(141, 211, 158, 0.35); border-color: #8dd39e; }\n"
        "switch slider { background-color: #b8adc4; border-radius: 10px; min-width: 18px; min-height: 18px; margin: 2px; }\n"
        "switch:checked slider { background-color: #8dd39e; }\n"
        "scrolledwindow, list { background-color: transparent; border: none; }\n"
        "scrollbar slider { background-color: #343252; border-radius: 4px; min-width: 5px; }\n"
        "scrollbar slider:hover { background-color: #f7b277; }\n"
        "scrollbar trough { background-color: transparent; }\n";

    static const char *css_rows =
        ".wifi-row { background-color: rgba(35, 36, 59, 0.72); border: 1px solid rgba(52, 50, 82, 0.75); border-radius: 8px; padding: 8px 12px; margin-bottom: 6px; }\n"
        ".wifi-row:hover { background-color: rgba(35, 36, 59, 0.96); border-color: rgba(247, 178, 119, 0.55); }\n"
        ".wifi-row:selected, .wifi-row:selected:focus { background-color: rgba(35, 36, 59, 0.98); border-color: #f7b277; }\n"
        ".wifi-row-connected { border-color: rgba(141, 211, 158, 0.65); }\n"
        ".sig-icon { font-family: 'JetBrainsMono Nerd Font', monospace; font-size: 12pt; color: #f7b277; }\n"
        ".sig-icon-connected { font-family: 'JetBrainsMono Nerd Font', monospace; font-size: 12pt; color: #8dd39e; }\n"
        ".ssid-label { font-family: 'JetBrainsMono Nerd Font', monospace; font-size: 10pt; font-weight: bold; color: #f3e6dc; }\n"
        ".meta-label { font-family: 'JetBrainsMono Nerd Font', monospace; font-size: 8.5pt; color: #b8adc4; }\n"
        ".badge-connected { background-color: rgba(141, 211, 158, 0.2); color: #8dd39e; font-family: 'JetBrainsMono Nerd Font', monospace; font-size: 8pt; font-weight: bold; padding: 2px 7px; border-radius: 6px; }\n"
        ".badge-saved { background-color: rgba(247, 178, 119, 0.18); color: #f7b277; font-family: 'JetBrainsMono Nerd Font', monospace; font-size: 8pt; font-weight: bold; padding: 2px 7px; border-radius: 6px; }\n";

    static const char *css_drawer =
        ".drawer-box { padding-top: 6px; border-top: 1px solid rgba(52, 50, 82, 0.6); }\n"
        ".pw-entry { background-color: rgba(19, 21, 35, 0.95); border: 1px solid #343252; border-radius: 6px; color: #f3e6dc; font-family: 'JetBrainsMono Nerd Font', monospace; font-size: 9pt; padding: 4px 8px; }\n"
        ".pw-entry:focus { border-color: #f7b277; }\n"
        ".btn-connect { background-color: #f7b277; color: #181a2c; font-family: 'JetBrainsMono Nerd Font', monospace; font-size: 8.5pt; font-weight: bold; border-radius: 6px; padding: 4px 10px; border: none; }\n"
        ".btn-connect:hover { background-color: #f9c496; }\n"
        ".btn-action { background-color: rgba(247, 178, 119, 0.16); color: #f7b277; border: 1px solid rgba(247, 178, 119, 0.45); font-family: 'JetBrainsMono Nerd Font', monospace; font-size: 8.5pt; font-weight: bold; border-radius: 6px; padding: 4px 10px; }\n"
        ".btn-danger { background-color: rgba(235, 111, 124, 0.16); color: #eb6f7c; border: 1px solid rgba(235, 111, 124, 0.45); font-family: 'JetBrainsMono Nerd Font', monospace; font-size: 8.5pt; font-weight: bold; border-radius: 6px; padding: 4px 10px; }\n"
        ".btn-eye, .btn-icon { background-color: rgba(19, 21, 35, 0.85); color: #b8adc4; border: 1px solid #343252; font-family: 'JetBrainsMono Nerd Font', monospace; font-size: 9.5pt; border-radius: 6px; padding: 4px 8px; }\n"
        ".btn-eye:hover, .btn-icon:hover { color: #f7b277; border-color: #f7b277; }\n"
        ".btn-row-forget { background-color: transparent; color: #7c6d8a; border: 1px solid transparent; font-family: 'JetBrainsMono Nerd Font', monospace; font-size: 9.5pt; border-radius: 6px; padding: 1px 6px; }\n"
        ".btn-row-forget:hover { color: #eb6f7c; background-color: rgba(235, 111, 124, 0.14); border-color: rgba(235, 111, 124, 0.45); }\n"
        ".placeholder-label { font-family: 'JetBrainsMono Nerd Font', monospace; font-size: 10pt; color: #7c6d8a; }\n"
        ".footer-bar { border-top: 1px solid #23243b; padding-top: 6px; }\n"
        ".footer-hint { font-family: 'JetBrainsMono Nerd Font', monospace; font-size: 8pt; color: #7c6d8a; }\n";

    GString *full_css = g_string_new(css_base);
    g_string_append(full_css, css_controls);
    g_string_append(full_css, css_rows);
    g_string_append(full_css, css_drawer);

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
static void build_ui(gboolean start_refresh) {
    load_css();

    if (!app_state.cancellable) {
        app_state.cancellable = g_cancellable_new();
    }
    if (!app_state.row_ctxs) {
        app_state.row_ctxs = g_ptr_array_new_with_free_func(g_free);
    }

    app_state.window = gtk_window_new(GTK_WINDOW_TOPLEVEL);
    gtk_window_set_title(GTK_WINDOW(app_state.window), "sys-wifi");
    g_set_prgname("sys-wifi");
    gtk_window_set_role(GTK_WINDOW(app_state.window), "sys-wifi");
    gtk_window_set_decorated(GTK_WINDOW(app_state.window), FALSE);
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

    GtkWidget *main_box = gtk_box_new(GTK_ORIENTATION_VERTICAL, 8);
    gtk_widget_set_name(main_box, "main-box");
    app_state.main_box = main_box;
    gtk_container_add(GTK_CONTAINER(app_state.window), main_box);

    /* Header */
    GtkWidget *header = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 10);
    gtk_style_context_add_class(gtk_widget_get_style_context(header), "header-bar");
    gtk_box_pack_start(GTK_BOX(main_box), header, FALSE, FALSE, 0);

    app_state.header_icon = gtk_label_new("󰖨");
    gtk_style_context_add_class(gtk_widget_get_style_context(app_state.header_icon), "header-icon");
    gtk_box_pack_start(GTK_BOX(header), app_state.header_icon, FALSE, FALSE, 0);

    GtkWidget *title_vbox = gtk_box_new(GTK_ORIENTATION_VERTICAL, 1);
    gtk_box_pack_start(GTK_BOX(header), title_vbox, TRUE, TRUE, 0);

    GtkWidget *title_lbl = gtk_label_new("Wi-Fi");
    gtk_label_set_xalign(GTK_LABEL(title_lbl), 0.0);
    gtk_style_context_add_class(gtk_widget_get_style_context(title_lbl), "header-title");
    gtk_box_pack_start(GTK_BOX(title_vbox), title_lbl, FALSE, FALSE, 0);

    app_state.status_subtitle = gtk_label_new("Checking status...");
    gtk_label_set_xalign(GTK_LABEL(app_state.status_subtitle), 0.0);
    gtk_label_set_ellipsize(GTK_LABEL(app_state.status_subtitle), PANGO_ELLIPSIZE_END);
    gtk_style_context_add_class(gtk_widget_get_style_context(app_state.status_subtitle), "status-idle");
    gtk_box_pack_start(GTK_BOX(title_vbox), app_state.status_subtitle, FALSE, FALSE, 0);

    app_state.rescan_btn = gtk_button_new_with_label("󰑐");
    gtk_widget_set_tooltip_text(app_state.rescan_btn, "Rescan networks (R)");
    gtk_widget_set_valign(app_state.rescan_btn, GTK_ALIGN_CENTER);
    gtk_style_context_add_class(gtk_widget_get_style_context(app_state.rescan_btn), "btn-rescan");
    g_signal_connect(app_state.rescan_btn, "clicked", G_CALLBACK(on_rescan_clicked), NULL);
    gtk_box_pack_start(GTK_BOX(header), app_state.rescan_btn, FALSE, FALSE, 0);

    app_state.power_switch = gtk_switch_new();
    gtk_widget_set_valign(app_state.power_switch, GTK_ALIGN_CENTER);
    gtk_widget_set_tooltip_text(app_state.power_switch, "Toggle Wi-Fi Radio");
    g_signal_connect(app_state.power_switch, "state-set", G_CALLBACK(on_power_switch_state_set), NULL);
    gtk_box_pack_start(GTK_BOX(header), app_state.power_switch, FALSE, FALSE, 0);

    /* Inline non-blocking status feedback banner */
    app_state.feedback_box = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 6);
    gtk_style_context_add_class(gtk_widget_get_style_context(app_state.feedback_box), "feedback-box");
    gtk_widget_set_no_show_all(app_state.feedback_box, TRUE);
    app_state.feedback_label = gtk_label_new("");
    gtk_label_set_xalign(GTK_LABEL(app_state.feedback_label), 0.0);
    gtk_label_set_ellipsize(GTK_LABEL(app_state.feedback_label), PANGO_ELLIPSIZE_END);
    gtk_box_pack_start(GTK_BOX(app_state.feedback_box), app_state.feedback_label, TRUE, TRUE, 0);
    gtk_widget_show(app_state.feedback_label);
    gtk_box_pack_start(GTK_BOX(main_box), app_state.feedback_box, FALSE, FALSE, 0);

    /* Placeholder for disabled/empty state */
    app_state.placeholder_label = gtk_label_new("Scanning for networks...");
    gtk_label_set_justify(GTK_LABEL(app_state.placeholder_label), GTK_JUSTIFY_CENTER);
    gtk_widget_set_vexpand(app_state.placeholder_label, TRUE);
    gtk_style_context_add_class(gtk_widget_get_style_context(app_state.placeholder_label), "placeholder-label");
    gtk_widget_set_no_show_all(app_state.placeholder_label, TRUE);
    gtk_box_pack_start(GTK_BOX(main_box), app_state.placeholder_label, TRUE, TRUE, 0);

    /* Scrolled network list */
    app_state.scrolled_window = gtk_scrolled_window_new(NULL, NULL);
    gtk_scrolled_window_set_policy(GTK_SCROLLED_WINDOW(app_state.scrolled_window),
                                   GTK_POLICY_NEVER, GTK_POLICY_AUTOMATIC);
    gtk_widget_set_vexpand(app_state.scrolled_window, TRUE);
    gtk_box_pack_start(GTK_BOX(main_box), app_state.scrolled_window, TRUE, TRUE, 0);

    app_state.listbox = gtk_list_box_new();
    gtk_list_box_set_selection_mode(GTK_LIST_BOX(app_state.listbox), GTK_SELECTION_SINGLE);
    gtk_list_box_set_activate_on_single_click(GTK_LIST_BOX(app_state.listbox), TRUE);
    g_signal_connect(app_state.listbox, "row-activated", G_CALLBACK(on_listbox_row_activated), NULL);
    gtk_container_add(GTK_CONTAINER(app_state.scrolled_window), app_state.listbox);

    /* Footer */
    GtkWidget *footer = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 0);
    gtk_style_context_add_class(gtk_widget_get_style_context(footer), "footer-bar");
    GtkWidget *hint = gtk_label_new("↑↓ Navigate   •   ↵ Select   •   R Rescan   •   Esc Close");
    gtk_style_context_add_class(gtk_widget_get_style_context(hint), "footer-hint");
    gtk_box_pack_start(GTK_BOX(footer), hint, TRUE, TRUE, 0);
    gtk_box_pack_end(GTK_BOX(main_box), footer, FALSE, FALSE, 0);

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

    if (start_refresh) {
        refresh_wifi_state(FALSE);
    }
}

static void free_app_state(void) {
    if (app_state.radio_rescan_timer_id != 0) {
        g_source_remove(app_state.radio_rescan_timer_id);
        app_state.radio_rescan_timer_id = 0;
    }
    if (app_state.cancellable) {
        g_cancellable_cancel(app_state.cancellable);
        g_object_unref(app_state.cancellable);
        app_state.cancellable = NULL;
    }
    if (app_state.action_cancellable) {
        g_cancellable_cancel(app_state.action_cancellable);
        g_object_unref(app_state.action_cancellable);
        app_state.action_cancellable = NULL;
    }
    g_free(app_state.connecting_ssid);
    app_state.connecting_ssid = NULL;
    if (app_state.networks) {
        g_ptr_array_free(app_state.networks, TRUE);
        app_state.networks = NULL;
    }
    if (app_state.row_ctxs) {
        g_ptr_array_free(app_state.row_ctxs, TRUE);
        app_state.row_ctxs = NULL;
    }
    nmcli_device_info_clear(&app_state.dev_info);
    g_free(app_state.expanded_ssid);
    app_state.expanded_ssid = NULL;
    g_free(app_state.pending_pw_ssid);
    app_state.pending_pw_ssid = NULL;
}

static gboolean on_unix_signal_close(gpointer user_data) {
    (void)user_data;
    start_close_animation();
    return G_SOURCE_REMOVE;
}

static void print_usage(void) {
    printf("sys-wifi %s - Native C99 / GTK3 Dusk Horizon Wi-Fi Manager\n\n", SYS_WIFI_VERSION);
    printf("Usage:\n  sys-wifi [OPTIONS]\n\n");
    printf("Options:\n");
    printf("  -h, --help      Display this help message and exit\n");
    printf("  -v, --version   Display version information and exit\n");
}

#ifndef SYS_WIFI_TEST
int main(int argc, char **argv) {
    if (argc >= 2) {
        if (strcmp(argv[1], "--help") == 0 || strcmp(argv[1], "-h") == 0) {
            print_usage();
            return 0;
        }
        if (strcmp(argv[1], "--version") == 0 || strcmp(argv[1], "-v") == 0) {
            printf("sys-wifi %s\n", SYS_WIFI_VERSION);
            return 0;
        }
    }

    if (handle_single_instance_pid()) {
        return 0;
    }

    gtk_init(&argc, &argv);
    g_unix_signal_add(SIGUSR1, on_unix_signal_close, NULL);
    g_unix_signal_add(SIGTERM, on_unix_signal_close, NULL);
    g_unix_signal_add(SIGINT, on_unix_signal_close, NULL);

    build_ui(TRUE);
    gtk_main();
    free_app_state();
    return 0;
}
#endif
