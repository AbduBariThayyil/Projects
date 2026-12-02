/*
 * test_sys_bt.c: Comprehensive unit and integration tests for sys-bt
 */

#include "sys_bt.h"
#include <gtk/gtk.h>
#include <assert.h>

static int tests_run = 0;
static int tests_passed = 0;

#define TEST_ASSERT(cond, msg) do { \
    tests_run++; \
    if (cond) { \
        printf("  [PASS] %s\n", msg); \
        tests_passed++; \
    } else { \
        printf("  [FAIL] %s (Line %d)\n", msg, __LINE__); \
    } \
} while(0)

static void test_rfkill_detection(void) {
    printf("[*] Running test_rfkill_detection...\n");
    gboolean blocked = bt_is_rfkill_blocked();
    /* Should return a valid boolean without crashing */
    TEST_ASSERT(blocked == TRUE || blocked == FALSE, "RFKill status returns valid boolean");
}

static void test_system_state_lifecycle(void) {
    printf("[*] Running test_system_state_lifecycle...\n");
    BtSystemState *state = bt_system_state_new();
    TEST_ASSERT(state != NULL, "bt_system_state_new allocates valid state");
    TEST_ASSERT(state->timeout_seconds == SYS_BT_DEFAULT_TIMEOUT, "Default timeout is 300s");
    TEST_ASSERT(state->devices == NULL, "Initial device list is NULL");

    bt_system_state_free(state);
    TEST_ASSERT(TRUE, "bt_system_state_free completes without crash");
}

static void test_dbus_bluez_query(void) {
    printf("[*] Running test_dbus_bluez_query...\n");
    GError *error = NULL;
    GDBusConnection *conn = g_bus_get_sync(G_BUS_TYPE_SYSTEM, NULL, &error);
    TEST_ASSERT(conn != NULL, "Connected to system D-Bus");

    if (conn) {
        BtSystemState *state = bt_system_state_new();
        gboolean ok = bt_query_system_state(conn, state);
        TEST_ASSERT(ok == TRUE, "bt_query_system_state successfully queries BlueZ");
        TEST_ASSERT(state->has_adapter == TRUE, "BlueZ adapter detected (hci0)");
        if (state->has_adapter) {
            TEST_ASSERT(state->adapter.path != NULL, "Adapter path is populated");
            printf("      Detected adapter: %s (%s, Address: %s, Powered: %d)\n",
                   state->adapter.name ? state->adapter.name : "N/A",
                   state->adapter.path,
                   state->adapter.address ? state->adapter.address : "N/A",
                   state->adapter.powered);
        }
        printf("      Found %d devices (%d connected)\n",
               g_list_length(state->devices), state->connected_count);

        bt_system_state_free(state);
        g_object_unref(conn);
    }
}

static void test_state_file_io(void) {
    printf("[*] Running test_state_file_io...\n");
    BtSystemState *state = bt_system_state_new();
    state->has_adapter = TRUE;
    state->adapter.powered = TRUE;
    state->rfkill_blocked = FALSE;
    state->connected_count = 0;
    state->timer_armed = TRUE;
    state->timeout_seconds = 180;
    state->deadline_epoch = (gint64)time(NULL) + 180;

    /* Write state file */
    bt_write_state_file(state);
    char *path = bt_get_state_file_path();
    TEST_ASSERT(g_file_test(path, G_FILE_TEST_EXISTS), "State file written to user runtime dir");

    /* Read back state file */
    BtSystemState *read_state = bt_system_state_new();
    gboolean read_ok = bt_read_state_file(read_state);
    TEST_ASSERT(read_ok == TRUE, "State file read successfully");
    TEST_ASSERT(read_state->timer_armed == TRUE, "State file timer_armed preserved");
    TEST_ASSERT(read_state->timeout_seconds == 180, "State file timeout_seconds preserved");
    TEST_ASSERT(read_state->deadline_epoch == state->deadline_epoch, "State file deadline_epoch matches");
    TEST_ASSERT(read_state->daemon_pid == getpid(), "State file daemon PID matches current process");

    /* Verify countdown remaining calculation */
    int remaining = (int)(read_state->deadline_epoch - (gint64)time(NULL));
    TEST_ASSERT(remaining >= 178 && remaining <= 180, "Idle remaining countdown calculated correctly");

    /* Cleanup */
    bt_remove_state_file();
    TEST_ASSERT(!g_file_test(path, G_FILE_TEST_EXISTS), "State file removed cleanly");
    g_free(path);

    bt_system_state_free(state);
    bt_system_state_free(read_state);
}

static void test_polybar_formatting(void) {
    printf("[*] Running test_polybar_formatting...\n");
    /* cmd_polybar outputs to stdout */
    int ret = cmd_polybar();
    TEST_ASSERT(ret == 0, "cmd_polybar executes cleanly and returns 0");
}

static void test_gui_helpers(void) {
    printf("[*] Running test_gui_helpers...\n");

    TEST_ASSERT(g_strcmp0(bt_gui_device_icon_glyph("audio-headset"), "󰋋") == 0,
                "Headset icon glyph mapped correctly");
    TEST_ASSERT(g_strcmp0(bt_gui_device_icon_glyph("input-mouse"), "󰍽") == 0,
                "Mouse icon glyph mapped correctly");
    TEST_ASSERT(g_strcmp0(bt_gui_device_icon_glyph("input-keyboard"), "󰌌") == 0,
                "Keyboard icon glyph mapped correctly");
    TEST_ASSERT(g_strcmp0(bt_gui_device_icon_glyph("phone"), "󰏲") == 0,
                "Phone icon glyph mapped correctly");
    TEST_ASSERT(g_strcmp0(bt_gui_device_icon_glyph(NULL), "󰂯") == 0,
                "Generic fallback icon glyph mapped correctly");

    BtDevice d_conn = { .alias = "Headset", .address = "11:22:33:44:55:66", .paired = TRUE, .connected = TRUE };
    BtDevice d_pair = { .alias = "Keyboard", .address = "AA:BB:CC:DD:EE:FF", .paired = TRUE, .connected = FALSE };
    BtDevice d_disc = { .alias = "Mouse", .address = "22:33:44:55:66:77", .paired = FALSE, .connected = FALSE };

    TEST_ASSERT(bt_gui_compare_devices(&d_conn, &d_pair) < 0,
                "Connected device sorts before paired device");
    TEST_ASSERT(bt_gui_compare_devices(&d_pair, &d_disc) < 0,
                "Paired device sorts before discovered device");
    TEST_ASSERT(bt_gui_compare_devices(&d_conn, &d_disc) < 0,
                "Connected device sorts before discovered device");

    char *pid_path = bt_gui_get_pid_file_path();
    TEST_ASSERT(pid_path != NULL && g_str_has_suffix(pid_path, "sys_bt_ui.pid"),
                "GUI PID file path resolves to sys_bt_ui.pid");
    g_free(pid_path);
}

static BtDevice *make_mock_device(const char *path, const char *addr, const char *name,
                                  const char *icon, gboolean paired, gboolean connected,
                                  gboolean has_bat, guint8 bat_pct, gboolean has_rssi, gint16 rssi) {
    BtDevice *dev = g_new0(BtDevice, 1);
    dev->path = g_strdup(path);
    dev->address = g_strdup(addr);
    dev->name = g_strdup(name);
    dev->alias = g_strdup(name);
    dev->icon = g_strdup(icon);
    dev->paired = paired;
    dev->connected = connected;
    dev->trusted = paired;
    dev->has_battery = has_bat;
    dev->battery_percentage = bat_pct;
    dev->has_rssi = has_rssi;
    dev->rssi = rssi;
    return dev;
}

static void test_gui_headless_lifecycle(void) {
    printf("[*] Running test_gui_headless_lifecycle...\n");
    gboolean gtk_ok = gtk_init_check(NULL, NULL);
    TEST_ASSERT(gtk_ok == TRUE, "GTK3 initializes headlessly under Xvfb");
    if (!gtk_ok) return;

    BtGuiApp *app = bt_gui_app_new(NULL, TRUE);
    TEST_ASSERT(app != NULL, "bt_gui_app_new creates Dusk Horizon GTK window");

    int w = 0, h = 0;
    bt_gui_app_get_window_size(app, &w, &h);
    TEST_ASSERT(w == 440 && h == 500, "GUI window defaults to 440x500");

    BtSystemState *mock = bt_system_state_new();
    mock->has_adapter = TRUE;
    mock->rfkill_blocked = FALSE;
    mock->adapter.path = g_strdup("/org/bluez/hci0");
    mock->adapter.name = g_strdup("hci0");
    mock->adapter.powered = TRUE;
    mock->connected_count = 1;

    mock->devices = g_list_append(mock->devices,
        make_mock_device("/org/bluez/hci0/dev_3", "33:33:33:33:33:33", "Nearby Mouse",
                         "input-mouse", FALSE, FALSE, FALSE, 0, TRUE, -68));
    mock->devices = g_list_append(mock->devices,
        make_mock_device("/org/bluez/hci0/dev_2", "22:22:22:22:22:22", "Keychron K2",
                         "input-keyboard", TRUE, FALSE, FALSE, 0, FALSE, 0));
    mock->devices = g_list_append(mock->devices,
        make_mock_device("/org/bluez/hci0/dev_1", "11:11:11:11:11:11", "WH-1000XM4",
                         "audio-headset", TRUE, TRUE, TRUE, 85, FALSE, 0));

    bt_gui_app_set_state_for_test(app, mock);
    while (gtk_events_pending()) {
        gtk_main_iteration();
    }
    TEST_ASSERT(bt_gui_app_get_row_count(app) == 3,
                "GUI populates all 3 sorted device cards (Connected/Paired/Discovered)");

    mock->adapter.powered = FALSE;
    bt_gui_app_refresh_ui(app);
    while (gtk_events_pending()) {
        gtk_main_iteration();
    }
    TEST_ASSERT(bt_gui_app_get_row_count(app) == 1,
                "GUI shows empty-state card when Bluetooth is powered off");

    bt_gui_app_destroy(app);
    while (gtk_events_pending()) {
        gtk_main_iteration();
    }
    TEST_ASSERT(TRUE, "bt_gui_app_destroy cleans up GTK widgets and state safely");
}

int main(void) {
    printf("========================================\n");
    printf("  sys-bt Test Suite Execution\n");
    printf("========================================\n");

    test_rfkill_detection();
    test_system_state_lifecycle();
    test_dbus_bluez_query();
    test_state_file_io();
    test_polybar_formatting();
    test_gui_helpers();
    test_gui_headless_lifecycle();

    printf("========================================\n");
    printf("  Results: %d/%d tests passed (%s)\n",
           tests_passed, tests_run, tests_passed == tests_run ? "ALL PASSED" : "FAILURES DETECTED");
    printf("========================================\n");

    return (tests_passed == tests_run) ? 0 : 1;
}
