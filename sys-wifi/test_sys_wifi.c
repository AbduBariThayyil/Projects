#include "sys-wifi.c"
#include <assert.h>

static void test_split_nmcli_terse_line(void) {
    printf("[TEST] test_split_nmcli_terse_line...\n");

    int count = 0;
    char **f1 = split_nmcli_terse_line("*:My\\:Home\\\\Net:78:WPA2:▂▄▆_\n", &count);
    assert(f1 != NULL);
    assert(count == 5);
    assert(strcmp(f1[0], "*") == 0);
    assert(strcmp(f1[1], "My:Home\\Net") == 0);
    assert(strcmp(f1[2], "78") == 0);
    assert(strcmp(f1[3], "WPA2") == 0);
    assert(strcmp(f1[4], "▂▄▆_") == 0);
    g_strfreev(f1);

    /* Backslash immediately before field separator: "Foo\\:82" -> ["Foo\\", "82"] */
    char **f2 = split_nmcli_terse_line(" :Foo\\\\:82::▂▄▆█\r\n", &count);
    assert(f2 != NULL);
    assert(count == 5);
    assert(strcmp(f2[0], " ") == 0);
    assert(strcmp(f2[1], "Foo\\") == 0);
    assert(strcmp(f2[2], "82") == 0);
    assert(strcmp(f2[3], "") == 0);
    assert(strcmp(f2[4], "▂▄▆█") == 0);
    g_strfreev(f2);

    /* Empty / NULL line */
    assert(split_nmcli_terse_line("", &count) == NULL);
    assert(count == 0);
    assert(split_nmcli_terse_line("\n", &count) == NULL);
    assert(split_nmcli_terse_line(NULL, &count) == NULL);

    printf("[TEST] test_split_nmcli_terse_line PASSED.\n");
}

static void test_parse_saved_connections(void) {
    printf("[TEST] test_parse_saved_connections...\n");

    const char *raw =
        "lo:loopback\n"
        "Wired connection 1:802-3-ethernet\n"
        "Cafe\\:Guest:802-11-wireless\n"
        "Home_5G:802-11-wireless\n"
        "wg0:wireguard\n";

    GHashTable *saved = parse_saved_connections_output(raw);
    assert(saved != NULL);
    assert(g_hash_table_size(saved) == 2);
    assert(g_hash_table_contains(saved, "Cafe:Guest") == TRUE);
    assert(g_hash_table_contains(saved, "Home_5G") == TRUE);
    assert(g_hash_table_contains(saved, "lo") == FALSE);
    assert(g_hash_table_contains(saved, "Wired connection 1") == FALSE);

    g_hash_table_destroy(saved);
    printf("[TEST] test_parse_saved_connections PASSED.\n");
}

static void test_parse_and_dedup_wifi_list(void) {
    printf("[TEST] test_parse_and_dedup_wifi_list...\n");

    GHashTable *saved = parse_saved_connections_output(
        "Office\\:Corp:802-11-wireless\n"
        "Airtel_prad:802-11-wireless\n"
    );

    const char *raw_list =
        " :Airtel_prad:94:WPA2:▂▄▆█\n"
        " ::64:WPA2:▂▄▆_\n"
        "*:Airtel_prad:56:WPA2:▂▄▆_\n"
        " :FreeAirport:45::▂▄__\n"
        " :GuestOpen:30:--:▂___\n"
        " :Office\\:Corp:62:WPA2 WPA3:▂▄▆_\n"
        " :Neighbor:88:WPA2:▂▄▆█\n";

    GPtrArray *nets = parse_wifi_list_output(raw_list, saved);
    assert(nets != NULL);
    /* Hidden SSID "::64:..." skipped, Airtel_prad deduplicated -> 5 entries */
    assert(nets->len == 5);

    /* Expected order:
     * 0: Airtel_prad (in_use=TRUE, is_saved=TRUE, signal=94 from stronger BSSID!)
     * 1: Office:Corp (in_use=FALSE, is_saved=TRUE, signal=62)
     * 2: Neighbor    (in_use=FALSE, is_saved=FALSE, signal=88)
     * 3: FreeAirport (in_use=FALSE, is_saved=FALSE, signal=45, is_open=TRUE)
     * 4: GuestOpen   (in_use=FALSE, is_saved=FALSE, signal=30, is_open=TRUE)
     */
    WifiNetwork *n0 = g_ptr_array_index(nets, 0);
    WifiNetwork *n1 = g_ptr_array_index(nets, 1);
    WifiNetwork *n2 = g_ptr_array_index(nets, 2);
    WifiNetwork *n3 = g_ptr_array_index(nets, 3);
    WifiNetwork *n4 = g_ptr_array_index(nets, 4);

    assert(strcmp(n0->ssid, "Airtel_prad") == 0);
    assert(n0->in_use == TRUE);
    assert(n0->is_saved == TRUE);
    assert(n0->signal == 94);
    assert(strcmp(n0->bars, "▂▄▆█") == 0);

    assert(strcmp(n1->ssid, "Office:Corp") == 0);
    assert(n1->in_use == FALSE);
    assert(n1->is_saved == TRUE);
    assert(n1->is_open == FALSE);
    assert(n1->signal == 62);

    assert(strcmp(n2->ssid, "Neighbor") == 0);
    assert(n2->in_use == FALSE);
    assert(n2->is_saved == FALSE);
    assert(n2->is_open == FALSE);
    assert(n2->signal == 88);

    assert(strcmp(n3->ssid, "FreeAirport") == 0);
    assert(n3->is_open == TRUE);

    assert(strcmp(n4->ssid, "GuestOpen") == 0);
    assert(n4->is_open == TRUE);

    g_ptr_array_free(nets, TRUE);
    g_hash_table_destroy(saved);
    printf("[TEST] test_parse_and_dedup_wifi_list PASSED.\n");
}

static void test_sort_wifi_networks_tiebreak(void) {
    printf("[TEST] test_sort_wifi_networks_tiebreak...\n");

    GPtrArray *nets = g_ptr_array_new_with_free_func(wifi_network_free);
    g_ptr_array_add(nets, wifi_network_new("Zeta", 70, "WPA2", "▂▄▆_", FALSE, FALSE));
    g_ptr_array_add(nets, wifi_network_new("Alpha", 70, "WPA2", "▂▄▆_", FALSE, FALSE));
    g_ptr_array_add(nets, wifi_network_new("SavedLow", 25, "WPA2", "▂___", FALSE, TRUE));
    g_ptr_array_add(nets, wifi_network_new("ActiveLow", 15, "WPA2", "▂___", TRUE, TRUE));

    sort_wifi_networks(nets);

    assert(strcmp(((WifiNetwork *)g_ptr_array_index(nets, 0))->ssid, "ActiveLow") == 0);
    assert(strcmp(((WifiNetwork *)g_ptr_array_index(nets, 1))->ssid, "SavedLow") == 0);
    assert(strcmp(((WifiNetwork *)g_ptr_array_index(nets, 2))->ssid, "Alpha") == 0);
    assert(strcmp(((WifiNetwork *)g_ptr_array_index(nets, 3))->ssid, "Zeta") == 0);

    g_ptr_array_free(nets, TRUE);
    printf("[TEST] test_sort_wifi_networks_tiebreak PASSED.\n");
}

static void test_parse_dev_show_and_radio(void) {
    printf("[TEST] test_parse_dev_show_and_radio...\n");

    const char *dev_raw =
        "GENERAL.DEVICE:lo\n"
        "GENERAL.TYPE:loopback\n"
        "GENERAL.STATE:100 (connected (externally))\n"
        "GENERAL.CONNECTION:lo\n"
        "IP4.ADDRESS[1]:127.0.0.1/8\n"
        "GENERAL.DEVICE:wlp2s0\n"
        "GENERAL.TYPE:wifi\n"
        "GENERAL.STATE:100 (connected)\n"
        "GENERAL.CONNECTION:My\\:WiFi\n"
        "IP4.ADDRESS[1]:192.168.1.42/24\n"
        "GENERAL.DEVICE:enp0s25\n"
        "GENERAL.TYPE:ethernet\n"
        "GENERAL.STATE:20 (unavailable)\n"
        "GENERAL.CONNECTION:\n";

    NmcliDeviceInfo info = {0};
    parse_dev_show_output(dev_raw, &info);
    assert(info.connected == TRUE);
    assert(g_strcmp0(info.device, "wlp2s0") == 0);
    assert(g_strcmp0(info.connection, "My:WiFi") == 0);
    assert(g_strcmp0(info.ipv4, "192.168.1.42") == 0);
    nmcli_device_info_clear(&info);

    assert(parse_radio_wifi_output("enabled\n") == TRUE);
    assert(parse_radio_wifi_output("disabled\n") == FALSE);
    assert(parse_radio_wifi_output(NULL) == FALSE);

    printf("[TEST] test_parse_dev_show_and_radio PASSED.\n");
}

static void test_pid_file_path(void) {
    printf("[TEST] test_pid_file_path...\n");
    char *path = get_pid_file_path();
    assert(path != NULL);
    assert(strstr(path, "sys_wifi.pid") != NULL);
    g_free(path);
    printf("[TEST] test_pid_file_path PASSED.\n");
}

static gboolean headless_ui_verify_tick(gpointer user_data) {
    (void)user_data;
    printf("  [HEADLESS] Verifying rendered GTK3 UI & interactions...\n");

    assert(app_state.window != NULL);
    assert(gtk_widget_get_mapped(app_state.window) == TRUE);
    assert(gtk_widget_get_opacity(app_state.window) >= OPEN_INIT_OPACITY);

    /* Verify window dimensions & centering */
    int w = 0, h = 0;
    gtk_window_get_size(GTK_WINDOW(app_state.window), &w, &h);
    assert(w == WIN_WIDTH && h == WIN_HEIGHT);

    /* Populate deterministic mock networks */
    app_state.radio_enabled = TRUE;
    nmcli_device_info_clear(&app_state.dev_info);
    app_state.dev_info.device = g_strdup("wlp2s0");
    app_state.dev_info.connection = g_strdup("HomeNet");
    app_state.dev_info.ipv4 = g_strdup("10.0.0.5");
    app_state.dev_info.connected = TRUE;

    if (app_state.networks) g_ptr_array_free(app_state.networks, TRUE);
    app_state.networks = g_ptr_array_new_with_free_func(wifi_network_free);
    g_ptr_array_add(app_state.networks, wifi_network_new("HomeNet", 90, "WPA2", "▂▄▆█", TRUE, TRUE));
    g_ptr_array_add(app_state.networks, wifi_network_new("Office:5G", 72, "WPA2", "▂▄▆_", FALSE, TRUE));
    g_ptr_array_add(app_state.networks, wifi_network_new("LockedGuest", 65, "WPA2", "▂▄▆_", FALSE, FALSE));
    g_ptr_array_add(app_state.networks, wifi_network_new("OpenCafe", 40, "--", "▂▄__", FALSE, FALSE));

    update_header_ui();
    rebuild_network_list();

    assert(app_state.row_ctxs != NULL && app_state.row_ctxs->len == 4);
    assert(strstr(gtk_label_get_text(GTK_LABEL(app_state.status_subtitle)), "HomeNet") != NULL);
    assert(strstr(gtk_label_get_text(GTK_LABEL(app_state.status_subtitle)), "10.0.0.5") != NULL);

    /* Activate Connected row -> reveals Disconnect/Forget drawer */
    NetworkRowCtx *rc_conn = g_ptr_array_index(app_state.row_ctxs, 0);
    assert(gtk_revealer_get_reveal_child(GTK_REVEALER(rc_conn->revealer)) == FALSE);
    activate_network_row_ctx(rc_conn);
    assert(gtk_revealer_get_reveal_child(GTK_REVEALER(rc_conn->revealer)) == TRUE);

    /* Activate Unsaved Secured row -> collapses Connected drawer & reveals password entry */
    NetworkRowCtx *rc_sec = g_ptr_array_index(app_state.row_ctxs, 2);
    activate_network_row_ctx(rc_sec);
    assert(gtk_revealer_get_reveal_child(GTK_REVEALER(rc_conn->revealer)) == FALSE);
    assert(gtk_revealer_get_reveal_child(GTK_REVEALER(rc_sec->revealer)) == TRUE);
    assert(gtk_entry_get_visibility(GTK_ENTRY(rc_sec->pw_entry)) == FALSE);

    /* Toggle password visibility */
    gtk_button_clicked(GTK_BUTTON(rc_sec->pw_toggle_btn));
    assert(gtk_entry_get_visibility(GTK_ENTRY(rc_sec->pw_entry)) == TRUE);

    /* Keyboard navigation Down/Up */
    gtk_list_box_select_row(GTK_LIST_BOX(app_state.listbox), GTK_LIST_BOX_ROW(rc_conn->row));
    move_listbox_selection(1);
    GtkListBoxRow *sel = gtk_list_box_get_selected_row(GTK_LIST_BOX(app_state.listbox));
    assert(gtk_list_box_row_get_index(sel) == 1);

    /* Click inside does NOT close; click outside starts close fade */
    int wx = 0, wy = 0;
    gdk_window_get_origin(gtk_widget_get_window(app_state.window), &wx, &wy);
    GdkEventButton inside_ev = {0};
    inside_ev.type = GDK_BUTTON_PRESS;
    inside_ev.x_root = wx + 20;
    inside_ev.y_root = wy + 20;
    assert(on_window_button_press(app_state.window, &inside_ev, NULL) == GDK_EVENT_PROPAGATE);
    assert(app_state.anim_closing == FALSE);

    GdkEventButton outside_ev = {0};
    outside_ev.type = GDK_BUTTON_PRESS;
    outside_ev.x_root = wx - 25;
    outside_ev.y_root = wy - 25;
    assert(on_window_button_press(app_state.window, &outside_ev, NULL) == GDK_EVENT_STOP);
    assert(app_state.anim_closing == TRUE);

    printf("  [HEADLESS] UI assertions passed; waiting for 80ms close fade...\n");
    return G_SOURCE_REMOVE;
}

static void test_error_formatting_and_radio_abort(void) {
    printf("[TEST] test_error_formatting_and_radio_abort...\n");
    const char *raw = "Error: Connection activation failed: The base network connection was interrupted\n"
                      "Hint: use 'journalctl -xe NM_CONNECTION=abc + NM_DEVICE=wlp2s0' to get more details.\n";
    char *summary = format_nmcli_error_summary(raw);
    assert(strcmp(summary, "Connection activation failed: The base network connection was interrupted") == 0);
    g_free(summary);

    app_state.radio_generation = 2;
    app_state.action_generation = 4;
    app_state.radio_enabled = TRUE;
    ActionCtx *ctx = action_ctx_new("MyNet", "Connected", "Connect", "uuid-1", FALSE, TRUE, FALSE);
    assert(is_aborted_by_radio_off(ctx, raw) == FALSE);

    /* Superseded by clicking another Wi-Fi */
    app_state.action_generation = 5;
    assert(is_aborted_by_radio_off(ctx, raw) == TRUE);

    /* Simulating radio toggled OFF while activation was in flight */
    app_state.action_generation = 4;
    app_state.radio_generation = 3;
    app_state.radio_enabled = FALSE;
    assert(is_aborted_by_radio_off(ctx, raw) == TRUE);
    action_ctx_free(ctx);

    /* Stale WPA profile vs Open AP profile matching (e.g. realme C11 2021 vs realme C11 2021 1) */
    const char *profiles_raw =
        "connection.id:realme C11 2021 1\n"
        "connection.uuid:uuid-open\n"
        "802-11-wireless.ssid:realme C11 2021\n"
        "\n"
        "connection.id:realme C11 2021\n"
        "connection.uuid:uuid-wpa\n"
        "802-11-wireless.ssid:realme C11 2021\n"
        "802-11-wireless-security.key-mgmt:wpa-psk\n";
    GPtrArray *profiles = parse_wifi_profiles_detail(profiles_raw);
    assert(profiles && profiles->len == 2);

    GHashTable *saved = parse_saved_connections_output(
        "realme C11 2021:802-11-wireless\n"
        "realme C11 2021 1:802-11-wireless\n"
    );
    GPtrArray *nets = parse_wifi_list_output_with_profiles(
        "*:realme C11 2021:79::▂▄▆_\n", saved, profiles, "realme C11 2021 1"
    );
    assert(nets && nets->len == 1);
    WifiNetwork *n = g_ptr_array_index(nets, 0);
    assert(n->is_open == TRUE);
    assert(n->is_saved == TRUE);
    assert(g_strcmp0(n->matched_uuid, "uuid-open") == 0);
    assert(g_strcmp0(n->matched_conn_id, "realme C11 2021 1") == 0);

    g_ptr_array_free(nets, TRUE);
    g_hash_table_destroy(saved);
    g_ptr_array_free(profiles, TRUE);
    printf("[TEST] test_error_formatting_and_radio_abort PASSED.\n");
}

static void test_headless_gtk_ui(void) {
    printf("[TEST] test_headless_gtk_ui...\n");
    build_ui(FALSE);
    g_timeout_add(180, headless_ui_verify_tick, NULL);
    gtk_main();
    assert(is_quitting == TRUE);
    gtk_widget_destroy(app_state.window);
    app_state.window = NULL;
    free_app_state();
    printf("[TEST] test_headless_gtk_ui PASSED.\n");
}

int main(int argc, char **argv) {
    (void)print_usage;
    (void)handle_single_instance_pid;
    (void)on_unix_signal_close;

    printf("=========================================\n");
    printf(" Running sys-wifi Test Suite\n");
    printf("=========================================\n");

    gtk_init(&argc, &argv);

    test_split_nmcli_terse_line();
    test_parse_saved_connections();
    test_parse_and_dedup_wifi_list();
    test_sort_wifi_networks_tiebreak();
    test_parse_dev_show_and_radio();
    test_pid_file_path();
    test_error_formatting_and_radio_abort();
    test_headless_gtk_ui();

    printf("=========================================\n");
    printf(" ALL TESTS PASSED SUCCESSFULLY! (8/8)\n");
    printf("=========================================\n");
    return 0;
}
