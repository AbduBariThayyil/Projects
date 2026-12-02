#include "sys-power.c"
#include <assert.h>

typedef struct {
    int count;
    PowerActionId last_id;
    const char *last_argv0;
    const char *last_argv1;
} SpawnRecorder;

static void record_spawn_hook(const PowerActionSpec *spec, gpointer user_data) {
    SpawnRecorder *rec = (SpawnRecorder *)user_data;
    rec->count++;
    rec->last_id = spec->id;
    rec->last_argv0 = spec->argv ? spec->argv[0] : NULL;
    rec->last_argv1 = (spec->argv && spec->argv[0]) ? spec->argv[1] : NULL;
}

static void send_key(guint keyval) {
    GdkEventKey ev;
    memset(&ev, 0, sizeof(ev));
    ev.type = GDK_KEY_PRESS;
    ev.keyval = keyval;
    on_window_key_press(app_state.window, &ev, NULL);
}

static void reset_app_state_for_test(SpawnRecorder *rec) {
    if (app_state.window) {
        gtk_widget_destroy(app_state.window);
    }
    memset(&app_state, 0, sizeof(app_state));
    app_state.selected_index = 0;
    app_state.confirm_action = -1;
    app_state.confirm_focus = 0;
    app_state.pending_exec_action = -1;
    app_state.spawn_hook = record_spawn_hook;
    app_state.spawn_hook_data = rec;
    is_quitting = FALSE;
}

static void test_format_uptime_str(void) {
    printf("[TEST] test_format_uptime_str...\n");

    char buf[64];
    format_uptime_str(0, buf, sizeof(buf));
    assert(strcmp(buf, "Uptime: 0h 0m") == 0);

    format_uptime_str(42, buf, sizeof(buf));
    assert(strcmp(buf, "Uptime: 0h 0m") == 0);

    format_uptime_str(4975, buf, sizeof(buf));
    assert(strcmp(buf, "Uptime: 1h 22m") == 0);

    format_uptime_str(90060, buf, sizeof(buf));
    assert(strcmp(buf, "Uptime: 25h 1m") == 0);

    format_uptime_str(-50, buf, sizeof(buf));
    assert(strcmp(buf, "Uptime: 0h 0m") == 0);

    /* Test reading from a temporary uptime file */
    char tmpl[] = "/tmp/sys_power_uptime_XXXXXX";
    int fd = g_mkstemp(tmpl);
    assert(fd >= 0);
    const char *sample = "12345.67 45678.90\n";
    ssize_t written = write(fd, sample, strlen(sample));
    assert(written == (ssize_t)strlen(sample));
    close(fd);

    long long secs = 0;
    assert(read_uptime_seconds_from_path(tmpl, &secs) == TRUE);
    assert(secs == 12345);
    format_uptime_str(secs, buf, sizeof(buf));
    assert(strcmp(buf, "Uptime: 3h 25m") == 0);
    g_unlink(tmpl);

    /* Test live /proc/uptime & missing path */
    assert(read_uptime_seconds_from_path("/proc/uptime", &secs) == TRUE);
    assert(secs >= 0);
    assert(read_uptime_seconds_from_path("/nonexistent/proc/uptime", &secs) == FALSE);

    printf("[TEST] test_format_uptime_str PASSED.\n");
}

static void test_pid_file_path(void) {
    printf("[TEST] test_pid_file_path...\n");

    const char *orig = g_getenv("XDG_RUNTIME_DIR");
    char *saved = orig ? g_strdup(orig) : NULL;

    g_setenv("XDG_RUNTIME_DIR", "/run/user/1000", TRUE);
    char *p1 = get_pid_file_path();
    assert(p1 != NULL);
    assert(strcmp(p1, "/run/user/1000/sys_power.pid") == 0);
    g_free(p1);

    g_unsetenv("XDG_RUNTIME_DIR");
    char *p2 = get_pid_file_path();
    assert(p2 != NULL);
    assert(strstr(p2, "sys_power-") != NULL);
    assert(strstr(p2, ".pid") != NULL);
    g_free(p2);

    if (saved) {
        g_setenv("XDG_RUNTIME_DIR", saved, TRUE);
        g_free(saved);
    } else {
        g_unsetenv("XDG_RUNTIME_DIR");
    }

    printf("[TEST] test_pid_file_path PASSED.\n");
}

static void test_action_command_mapping(void) {
    printf("[TEST] test_action_command_mapping...\n");

    assert(ACTION_COUNT == 5);
    assert(get_action_spec((PowerActionId)-1) == NULL);
    assert(get_action_spec(ACTION_COUNT) == NULL);

    const PowerActionSpec *lock = get_action_spec(ACTION_LOCK);
    assert(strcmp(lock->label, "Lock") == 0);
    assert(strcmp(lock->shortcut, "L") == 0);
    assert(lock->requires_confirm == FALSE);
    assert(strcmp(lock->argv[0], "/home/vibecoder/.local/bin/sys-control") == 0);
    assert(strcmp(lock->argv[1], "--screenlocker") == 0);
    assert(lock->argv[2] == NULL);

    const PowerActionSpec *susp = get_action_spec(ACTION_SUSPEND);
    assert(strcmp(susp->label, "Suspend") == 0);
    assert(strcmp(susp->shortcut, "S") == 0);
    assert(susp->requires_confirm == FALSE);
    assert(strcmp(susp->argv[0], "systemctl") == 0);
    assert(strcmp(susp->argv[1], "suspend") == 0);
    assert(susp->argv[2] == NULL);

    const PowerActionSpec *logout = get_action_spec(ACTION_LOGOUT);
    assert(strcmp(logout->label, "Logout") == 0);
    assert(strcmp(logout->shortcut, "E") == 0);
    assert(logout->requires_confirm == FALSE);
    assert(strcmp(logout->argv[0], "bspc") == 0);
    assert(strcmp(logout->argv[1], "quit") == 0);
    assert(logout->argv[2] == NULL);

    const PowerActionSpec *reboot = get_action_spec(ACTION_REBOOT);
    assert(strcmp(reboot->label, "Reboot") == 0);
    assert(strcmp(reboot->shortcut, "R") == 0);
    assert(reboot->requires_confirm == TRUE);
    assert(strcmp(reboot->confirm_prompt, "Confirm Reboot?") == 0);
    assert(strcmp(reboot->argv[0], "systemctl") == 0);
    assert(strcmp(reboot->argv[1], "reboot") == 0);
    assert(reboot->argv[2] == NULL);

    const PowerActionSpec *poweroff = get_action_spec(ACTION_POWEROFF);
    assert(strcmp(poweroff->label, "Poweroff") == 0);
    assert(strcmp(poweroff->shortcut, "P") == 0);
    assert(poweroff->requires_confirm == TRUE);
    assert(strcmp(poweroff->confirm_prompt, "Confirm Poweroff?") == 0);
    assert(strcmp(poweroff->argv[0], "systemctl") == 0);
    assert(strcmp(poweroff->argv[1], "poweroff") == 0);
    assert(poweroff->argv[2] == NULL);

    assert(action_index_for_keyval(GDK_KEY_l) == ACTION_LOCK);
    assert(action_index_for_keyval(GDK_KEY_L) == ACTION_LOCK);
    assert(action_index_for_keyval(GDK_KEY_s) == ACTION_SUSPEND);
    assert(action_index_for_keyval(GDK_KEY_S) == ACTION_SUSPEND);
    assert(action_index_for_keyval(GDK_KEY_e) == ACTION_LOGOUT);
    assert(action_index_for_keyval(GDK_KEY_E) == ACTION_LOGOUT);
    assert(action_index_for_keyval(GDK_KEY_r) == ACTION_REBOOT);
    assert(action_index_for_keyval(GDK_KEY_R) == ACTION_REBOOT);
    assert(action_index_for_keyval(GDK_KEY_p) == ACTION_POWEROFF);
    assert(action_index_for_keyval(GDK_KEY_P) == ACTION_POWEROFF);
    assert(action_index_for_keyval(GDK_KEY_x) == -1);

    printf("[TEST] test_action_command_mapping PASSED.\n");
}

static gboolean headless_phase1_tick(gpointer user_data) {
    SpawnRecorder *rec = (SpawnRecorder *)user_data;
    printf("  [HEADLESS] Phase 1: layout, cycling, confirm/cancel, and Lock trigger...\n");

    assert(app_state.window != NULL);
    assert(gtk_widget_get_mapped(app_state.window) == TRUE);
    assert(gtk_widget_get_opacity(app_state.window) >= OPEN_INIT_OPACITY);
    assert(strcmp(gtk_window_get_title(GTK_WINDOW(app_state.window)), "sys-power") == 0);

    int w = 0, h = 0;
    gtk_window_get_size(GTK_WINDOW(app_state.window), &w, &h);
    assert(w == WIN_WIDTH && h == WIN_HEIGHT);

    const char *uptime_txt = gtk_label_get_text(GTK_LABEL(app_state.uptime_label));
    assert(uptime_txt != NULL && g_str_has_prefix(uptime_txt, "Uptime: "));

    /* Initial selection at 0 (Lock) with .tile-selected */
    assert(app_state.selected_index == ACTION_LOCK);
    assert(gtk_style_context_has_class(
        gtk_widget_get_style_context(app_state.tile_buttons[ACTION_LOCK]), "tile-selected"));

    /* Keyboard cycling across all 5 cards (Right/Tab/Left/Home/End) */
    send_key(GDK_KEY_Right);
    assert(app_state.selected_index == ACTION_SUSPEND);
    send_key(GDK_KEY_Tab);
    assert(app_state.selected_index == ACTION_LOGOUT);
    send_key(GDK_KEY_Right);
    assert(app_state.selected_index == ACTION_REBOOT);
    send_key(GDK_KEY_Right);
    assert(app_state.selected_index == ACTION_POWEROFF);
    send_key(GDK_KEY_Right);
    assert(app_state.selected_index == ACTION_LOCK);
    send_key(GDK_KEY_Left);
    assert(app_state.selected_index == ACTION_POWEROFF);
    send_key(GDK_KEY_Home);
    assert(app_state.selected_index == ACTION_LOCK);
    send_key(GDK_KEY_End);
    assert(app_state.selected_index == ACTION_POWEROFF);

    /* 2-step confirmation transitions via keyboard & buttons */
    send_key(GDK_KEY_r);
    assert(app_state.confirm_action == ACTION_REBOOT);
    assert(strcmp(gtk_stack_get_visible_child_name(GTK_STACK(app_state.bottom_stack)), "confirm") == 0);
    assert(strcmp(gtk_label_get_text(GTK_LABEL(app_state.confirm_label)), "Confirm Reboot?") == 0);
    assert(gtk_style_context_has_class(
        gtk_widget_get_style_context(app_state.tile_buttons[ACTION_REBOOT]), "tile-confirm-pending"));
    assert(rec->count == 0);

    /* Pressing P while confirming Reboot switches to Confirm Poweroff (safety!) */
    send_key(GDK_KEY_p);
    assert(app_state.confirm_action == ACTION_POWEROFF);
    assert(strcmp(gtk_label_get_text(GTK_LABEL(app_state.confirm_label)), "Confirm Poweroff?") == 0);
    assert(rec->count == 0);

    /* Tab moves confirm focus to Cancel, Enter cancels */
    assert(app_state.confirm_focus == 0);
    send_key(GDK_KEY_Tab);
    assert(app_state.confirm_focus == 1);
    send_key(GDK_KEY_Return);
    assert(app_state.confirm_action == -1);
    assert(strcmp(gtk_stack_get_visible_child_name(GTK_STACK(app_state.bottom_stack)), "hint") == 0);
    assert(rec->count == 0);

    /* Clicking Reboot enters confirmation, Esc cancels */
    gtk_button_clicked(GTK_BUTTON(app_state.tile_buttons[ACTION_REBOOT]));
    assert(app_state.confirm_action == ACTION_REBOOT);
    send_key(GDK_KEY_Escape);
    assert(app_state.confirm_action == -1);
    assert(strcmp(gtk_stack_get_visible_child_name(GTK_STACK(app_state.bottom_stack)), "hint") == 0);

    /* Inside click does NOT close */
    int wx = 0, wy = 0;
    gdk_window_get_origin(gtk_widget_get_window(app_state.window), &wx, &wy);
    GdkEventButton inside_ev;
    memset(&inside_ev, 0, sizeof(inside_ev));
    inside_ev.type = GDK_BUTTON_PRESS;
    inside_ev.x_root = wx + 20;
    inside_ev.y_root = wy + 20;
    assert(on_window_button_press(app_state.window, &inside_ev, NULL) == GDK_EVENT_PROPAGATE);
    assert(app_state.anim_closing == FALSE);

    /* Trigger Lock via 'l' hotkey -> 80ms close fade -> spawns sys-control --screenlocker */
    send_key(GDK_KEY_l);
    assert(app_state.anim_closing == TRUE);
    return G_SOURCE_REMOVE;
}

static gboolean headless_phase2_tick(gpointer user_data) {
    (void)user_data;
    printf("  [HEADLESS] Phase 2: 2nd-click confirmation on Poweroff...\n");
    assert(gtk_widget_get_mapped(app_state.window) == TRUE);

    /* First click on Poweroff enters confirmation */
    gtk_button_clicked(GTK_BUTTON(app_state.tile_buttons[ACTION_POWEROFF]));
    assert(app_state.confirm_action == ACTION_POWEROFF);
    assert(app_state.anim_closing == FALSE);

    /* Second click on Poweroff confirms and starts close fade */
    gtk_button_clicked(GTK_BUTTON(app_state.tile_buttons[ACTION_POWEROFF]));
    assert(app_state.anim_closing == TRUE);
    return G_SOURCE_REMOVE;
}

static gboolean headless_phase3_tick(gpointer user_data) {
    (void)user_data;
    printf("  [HEADLESS] Phase 3: click-outside auto-dismiss...\n");
    assert(gtk_widget_get_mapped(app_state.window) == TRUE);

    int wx = 0, wy = 0;
    gdk_window_get_origin(gtk_widget_get_window(app_state.window), &wx, &wy);
    GdkEventButton outside_ev;
    memset(&outside_ev, 0, sizeof(outside_ev));
    outside_ev.type = GDK_BUTTON_PRESS;
    outside_ev.x_root = wx - 25;
    outside_ev.y_root = wy - 25;
    assert(on_window_button_press(app_state.window, &outside_ev, NULL) == GDK_EVENT_STOP);
    assert(app_state.anim_closing == TRUE);
    return G_SOURCE_REMOVE;
}

static void test_headless_gtk_ui(void) {
    printf("[TEST] test_headless_gtk_ui...\n");
    SpawnRecorder rec = {0};

    /* Phase 1: cycling, confirm/cancel, inside click, Lock spawn */
    reset_app_state_for_test(&rec);
    build_ui();
    g_timeout_add(160, headless_phase1_tick, &rec);
    gtk_main();
    assert(is_quitting == TRUE);
    assert(rec.count == 1);
    assert(rec.last_id == ACTION_LOCK);
    assert(g_strcmp0(rec.last_argv0, "/home/vibecoder/.local/bin/sys-control") == 0);
    assert(g_strcmp0(rec.last_argv1, "--screenlocker") == 0);

    /* Phase 2: destructive 2nd-click confirmation -> Poweroff spawn */
    reset_app_state_for_test(&rec);
    build_ui();
    g_timeout_add(160, headless_phase2_tick, &rec);
    gtk_main();
    assert(is_quitting == TRUE);
    assert(rec.count == 2);
    assert(rec.last_id == ACTION_POWEROFF);
    assert(g_strcmp0(rec.last_argv0, "systemctl") == 0);
    assert(g_strcmp0(rec.last_argv1, "poweroff") == 0);

    /* Phase 3: click-outside dismiss spawns nothing */
    reset_app_state_for_test(&rec);
    build_ui();
    g_timeout_add(160, headless_phase3_tick, &rec);
    gtk_main();
    assert(is_quitting == TRUE);
    assert(rec.count == 2);

    if (app_state.window) {
        gtk_widget_destroy(app_state.window);
        app_state.window = NULL;
    }
    printf("[TEST] test_headless_gtk_ui PASSED.\n");
}

int main(int argc, char **argv) {
    (void)print_usage;
    (void)handle_single_instance_pid;
    (void)on_unix_signal_close;

    printf("=========================================\n");
    printf(" Running sys-power Test Suite\n");
    printf("=========================================\n");

    g_set_prgname("sys-power");
    gtk_init(&argc, &argv);
    gdk_set_program_class("sys-power");

    test_format_uptime_str();
    test_pid_file_path();
    test_action_command_mapping();
    test_headless_gtk_ui();

    printf("=========================================\n");
    printf(" ALL TESTS PASSED SUCCESSFULLY! (4/4)\n");
    printf("=========================================\n");
    return 0;
}
