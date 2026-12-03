"""
Main Application Window for OmniView GTK 4 / Libadwaita Media Suite.
Multi-tab layout supporting:
  - 🌸 Anime (Netflix-style catalog, watchlist, details, TMDB stills, skip intro)
  - 🎬 Movies & TV Shows
  - 💾 Downloads / Library
Embedded libmpv video player with translucent Netflix OSD & optional Chromecast casting.
"""
import os
import sys
import threading
import subprocess
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("GLib", "2.0")
gi.require_version("Pango", "1.0")

from gi.repository import Gtk, Adw, GLib, Pango

LIB_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "lib"))
if LIB_DIR not in sys.path:
    sys.path.insert(0, LIB_DIR)

import anicast_engine
import movies_engine
from image_cache import load_texture_async
from device_manager import DeviceManager
from playback_manager import PlaybackManager, save_resume_state
from download_manager import DownloadManager, scan_local_library, BASE_ANIME_DIR
from player_view import NetflixPlayerView
from anime_view import AnimeNetflixView


def clear_container(container):
    child = container.get_first_child()
    while child:
        nxt = child.get_next_sibling()
        container.remove(child)
        child = nxt


class OmniViewWindow(Adw.ApplicationWindow):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.set_title("OmniView")
        self.set_default_size(1160, 740)
        self.set_size_request(680, 500)

        # Managers (lazy Cast discovery so startup is instantaneous)
        self.device_mgr = DeviceManager(on_update_callback=self._on_devices_updated)
        self.playback_mgr = PlaybackManager(
            on_status_change=self._on_playback_status_change,
            on_auto_advance=self._on_auto_advance,
        )
        self.download_mgr = DownloadManager()

        # State - Movies & Shows / Library
        self.current_movie_item = None
        self.movie_seasons_dict = {}
        self.current_movie_season_num = 1
        self.tv_episode_rows = []
        self.library_rows = []

        # Stream preferences
        self.quality = "1080p"
        self.mode = "sub"

        # Root overlay & browse/player switcher stack
        self.toast_overlay = Adw.ToastOverlay()
        self.set_content(self.toast_overlay)

        self.root_stack = Gtk.Stack()
        self.root_stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.root_stack.set_transition_duration(180)
        self.toast_overlay.set_child(self.root_stack)

        # 1. Browse Shell
        self.toolbar_view = Adw.ToolbarView()
        self._build_main_view_stack()
        self._build_header_bar()
        self.root_stack.add_named(self.toolbar_view, "browse")

        # 2. Embedded Netflix Player View
        self.player_view = NetflixPlayerView(
            on_back=self._on_player_back,
            on_cast_handoff=self._on_player_cast_handoff,
            on_next_ep=lambda: self.playback_mgr.step_episode(1),
            on_prev_ep=lambda: self.playback_mgr.step_episode(-1),
            on_fullscreen_toggle=self._on_fullscreen_toggle,
            on_position_save=save_resume_state,
            on_eof_reached=self._on_player_eof,
            on_mode_change=self._on_player_mode_change,
            on_cast_cmd=self.playback_mgr.send_cast_command,
            on_cast_status=self.playback_mgr.get_cast_status,
        )
        self.playback_mgr.set_player_view(self.player_view)
        self.root_stack.add_named(self.player_view, "player")
        self.root_stack.set_visible_child_name("browse")

        self.refresh_local_library()
        self.connect("close-request", self._on_close_request)

    def _on_close_request(self, _win):
        self.playback_mgr.stop_playback()
        self.player_view.shutdown()
        return False

    # =========================================================================
    # HeaderBar & Device Selector (Lazy mDNS Scan)
    # =========================================================================
    def _build_header_bar(self):
        self.header = Adw.HeaderBar()
        self.toolbar_view.add_top_bar(self.header)

        self.back_btn = Gtk.Button(icon_name="go-previous-symbolic")
        self.back_btn.set_tooltip_text("Back")
        self.back_btn.set_visible(False)
        self.back_btn.connect("clicked", self._on_back_clicked)
        self.header.pack_start(self.back_btn)

        self.brand_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.brand_box.add_css_class("omniview-brand")
        self.brand_box.set_valign(Gtk.Align.CENTER)
        self.brand_icon = Gtk.Image.new_from_icon_name("video-display-symbolic")
        self.brand_icon.add_css_class("omniview-brand-icon")
        self.brand_label = Gtk.Label(label="OmniView")
        self.brand_label.add_css_class("heading")
        self.brand_label.add_css_class("omniview-brand-label")
        self.brand_box.append(self.brand_icon)
        self.brand_box.append(self.brand_label)
        self.header.pack_start(self.brand_box)

        self.view_switcher = Adw.ViewSwitcher()
        self.view_switcher.set_stack(self.main_view_stack)
        self.view_switcher.set_policy(Adw.ViewSwitcherPolicy.WIDE)
        self.header.set_title_widget(self.view_switcher)

        # Device Selector
        self.device_btn = Gtk.MenuButton()
        self.device_btn.set_tooltip_text("Playback Target (Laptop or Chromecast TV)")
        self.device_btn_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        self.device_icon = Gtk.Image.new_from_icon_name("computer-symbolic")
        self.device_label = Gtk.Label(label="This Device")
        self.device_label.set_ellipsize(Pango.EllipsizeMode.END)
        self.device_label.set_max_width_chars(15)
        self.device_btn_box.append(self.device_icon)
        self.device_btn_box.append(self.device_label)
        self.device_btn.set_child(self.device_btn_box)
        self._build_device_popover()
        self.header.pack_end(self.device_btn)

        # Quality Dropdown
        self.quality_model = Gtk.StringList.new(["1080p", "720p", "360p", "best"])
        self.quality_dropdown = Gtk.DropDown.new(self.quality_model, None)
        self.quality_dropdown.set_selected(0)
        self.quality_dropdown.set_tooltip_text("Stream Quality")
        self.quality_dropdown.connect("notify::selected-item", self._on_quality_changed)
        self.header.pack_end(self.quality_dropdown)

        # Sub / Dub Toggle
        self.mode_btn = Gtk.Button(label="SUB")
        self.mode_btn.add_css_class("flat")
        self.mode_btn.set_tooltip_text("Toggle Subtitles (SUB) / English Dub (DUB)")
        self.mode_btn.connect("clicked", self._on_mode_toggle)
        self.header.pack_end(self.mode_btn)

        # Stop Active Playback
        self.stop_btn = Gtk.Button(icon_name="media-playback-stop-symbolic")
        self.stop_btn.add_css_class("destructive-action")
        self.stop_btn.set_tooltip_text("Stop Active Playback")
        self.stop_btn.set_visible(False)
        self.stop_btn.connect("clicked", lambda b: self._on_player_back())
        self.header.pack_end(self.stop_btn)

    def _build_device_popover(self):
        self.device_popover = Gtk.Popover()
        self.device_popover.connect("show", self._on_device_popover_shown)

        pop_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        pop_box.set_margin_top(8)
        pop_box.set_margin_bottom(8)
        pop_box.set_margin_start(8)
        pop_box.set_margin_end(8)
        pop_box.set_size_request(270, -1)

        header_lbl = Gtk.Label(label="Select Playback Target")
        header_lbl.add_css_class("heading")
        header_lbl.set_halign(Gtk.Align.START)
        pop_box.append(header_lbl)

        scrolled = Gtk.ScrolledWindow()
        scrolled.set_max_content_height(240)
        scrolled.set_propagate_natural_height(True)
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)

        self.device_list_box = Gtk.ListBox()
        self.device_list_box.add_css_class("boxed-list")
        self.device_list_box.set_selection_mode(Gtk.SelectionMode.NONE)
        scrolled.set_child(self.device_list_box)
        pop_box.append(scrolled)

        scan_btn = Gtk.Button(label="Scan Network Chromecasts")
        scan_btn.set_icon_name("view-refresh-symbolic")
        scan_btn.connect("clicked", self._on_scan_devices_clicked)
        pop_box.append(scan_btn)

        self.device_popover.set_child(pop_box)
        self.device_btn.set_popover(self.device_popover)
        self._populate_device_list()

    def _on_device_popover_shown(self, _popover):
        # Scan lazily on first open if only Local Device is listed
        if len(self.device_mgr.devices) <= 1:
            self.device_mgr.start_discovery(timeout=2.5)

    def _populate_device_list(self):
        clear_container(self.device_list_box)
        selected_dev = self.device_mgr.get_selected_device()
        self._update_header_device_label(selected_dev)

        for dev in self.device_mgr.devices:
            row = Adw.ActionRow()
            is_active = dev["id"] == selected_dev["id"] or dev["name"] == selected_dev["name"]
            is_local = dev.get("is_local", False)

            row.add_prefix(Gtk.Image.new_from_icon_name("computer-symbolic" if is_local else "tv-symbolic"))
            row.set_title("This Device (Embedded Player)" if is_local else dev["name"])
            subtitle = "Instant Local Playback" if is_local else (dev.get("ip", "") or "Google Cast")
            if subtitle:
                row.set_subtitle(subtitle)

            if is_active:
                check = Gtk.Image.new_from_icon_name("emblem-ok-symbolic")
                check.add_css_class("accent")
                row.add_suffix(check)

            btn = Gtk.Button(icon_name="media-playback-start-symbolic" if is_active else "pan-end-symbolic")
            btn.add_css_class("flat")
            btn.connect("clicked", lambda b, d=dev: self._on_device_selected(d))
            row.add_suffix(btn)
            row.set_activatable(True)
            gesture = Gtk.GestureClick.new()
            gesture.connect("released", lambda g, n, x, y, d=dev: self._on_device_selected(d))
            row.add_controller(gesture)
            self.device_list_box.append(row)

    def _on_device_selected(self, dev):
        self.device_mgr.set_selected_device(dev["id"])
        self._populate_device_list()
        self.device_popover.popdown()
        self._update_header_device_label(dev)
        self.show_toast(f"Target device: {dev['name']}")

    def _update_header_device_label(self, dev):
        is_local = dev.get("is_local", False)
        self.device_icon.set_from_icon_name("computer-symbolic" if is_local else "tv-symbolic")
        short_name = "This Device" if is_local else (dev.get("name", "TV")[:14] + "..." if len(dev.get("name", "")) > 16 else dev.get("name", "TV"))
        self.device_label.set_label(short_name)

    def _on_scan_devices_clicked(self, btn):
        btn.set_sensitive(False)
        self.show_toast("Scanning LAN for Chromecast devices...")
        self.device_mgr.start_discovery(timeout=3.0)
        GLib.timeout_add(3200, lambda: btn.set_sensitive(True))

    def _on_devices_updated(self, _devices):
        self._populate_device_list()

    def ensure_cast_device_or_prompt(self):
        """Returns first non-local Cast device, or triggers background scan with user toast."""
        sel = self.device_mgr.get_selected_device()
        if sel and not sel.get("is_local", True):
            return sel
        cast_devs = [d for d in self.device_mgr.devices if not d.get("is_local", True)]
        if cast_devs:
            return cast_devs[0]
        self.show_toast("Searching LAN for TV... click Device selector to choose TV")
        self.device_mgr.start_discovery(timeout=3.0)
        self.device_popover.popup()
        return None

    def _on_quality_changed(self, dropdown, _pspec):
        item = dropdown.get_selected_item()
        if item:
            self.quality = item.get_string()

    def _on_mode_toggle(self, _btn):
        if self.mode == "sub":
            self.mode = "dub"
            self.mode_btn.set_label("DUB")
            self.show_toast("Audio mode: English Dub")
        else:
            self.mode = "sub"
            self.mode_btn.set_label("SUB")
            self.show_toast("Audio mode: Japanese Subtitles")

    # =========================================================================
    # Multi-Tab Main ViewStack
    # =========================================================================
    def _build_main_view_stack(self):
        self.main_view_stack = Adw.ViewStack()
        self.toolbar_view.set_content(self.main_view_stack)

        # Tab 1: 🌸 Anime (Netflix-Style Catalog)
        self.anime_view = AnimeNetflixView(self)
        p1 = self.main_view_stack.add_titled(self.anime_view, "anime", "🌸 Anime")
        p1.set_icon_name("media-playback-start-symbolic")

        # Tab 2: 🎬 Movies & TV Shows
        self.movies_tab = self._create_movies_tab()
        p2 = self.main_view_stack.add_titled(self.movies_tab, "movies", "🎬 Movies & Shows")
        p2.set_icon_name("video-x-generic-symbolic")

        # Tab 3: 💾 Downloads / Library
        self.library_tab = self._create_library_tab()
        p3 = self.main_view_stack.add_titled(self.library_tab, "library", "💾 Downloads / Library")
        p3.set_icon_name("folder-download-symbolic")

        self.main_view_stack.connect("notify::visible-child-name", self._on_tab_switched)

    def _on_tab_switched(self, stack, _pspec):
        tab_name = stack.get_visible_child_name()
        if tab_name == "library":
            self.refresh_local_library()
        elif tab_name == "anime":
            self.anime_view.refresh_continue_watching()
        self.back_btn.set_visible(False)

    # =========================================================================
    # Player View Navigation & Cast Handoff
    # =========================================================================
    def _on_player_back(self):
        if self.is_fullscreen():
            self.unfullscreen()
        self.playback_mgr.stop_playback()
        self.root_stack.set_visible_child_name("browse")
        self.anime_view.refresh_continue_watching()
        self.refresh_local_library()

    def _on_player_cast_handoff(self, resume_pos: float):
        # resume_pos < 0 signals "switch back from Cast to local laptop player"
        if resume_pos < 0:
            local_dev = {"name": "This Device", "id": "local", "ip": "127.0.0.1", "is_local": True}
            cast_pos = self.player_view.get_cast_position()
            self.playback_mgr.handoff_playback_target(local_dev, cast_pos)
            return

        cast_dev = self.ensure_cast_device_or_prompt()
        if cast_dev:
            self.show_toast(f"Handing off playback to {cast_dev['name']}...")
            self.playback_mgr.handoff_playback_target(cast_dev, resume_pos)

    def _on_fullscreen_toggle(self, enter_fs: bool):
        if enter_fs:
            self.fullscreen()
        else:
            self.unfullscreen()

    def _on_player_eof(self):
        self.playback_mgr._handle_episode_finished()

    def _on_player_mode_change(self, new_mode: str, current_pos: float):
        self.mode = new_mode
        self.mode_btn.set_label(new_mode.upper())
        if self.playback_mgr.current_play_kind == "anime" and self.playback_mgr.current_ep_id:
            self.playback_mgr.play_episode(
                self.playback_mgr.current_anime,
                self.playback_mgr.current_season,
                self.playback_mgr.current_ep,
                self.playback_mgr.current_ep_id,
                self.playback_mgr.current_episodes_list,
                self.playback_mgr.current_device,
                mode=new_mode,
                quality=self.quality,
                explicit_start_time=current_pos,
            )

    def _on_playback_status_change(self, status, detail):
        if status == "loading":
            self.root_stack.set_visible_child_name("player")
            self.player_view.show_loading(detail or "Loading...", "Resolving stream...")
        elif status == "playing":
            self.root_stack.set_visible_child_name("player")
            self.stop_btn.set_visible(True)
        elif status == "stopped":
            self.stop_btn.set_visible(False)
            self.anime_view.refresh_continue_watching()
            self.refresh_local_library()
        elif status == "error":
            self.stop_btn.set_visible(False)
            self.show_toast(f"Playback error: {detail}")
            if self.root_stack.get_visible_child_name() == "player":
                self.player_view._on_mpv_error(str(detail))

    def _on_auto_advance(self, anime_title, season_num, episode_num, _ep_id):
        self.show_toast(f"Up Next: {anime_title} S{season_num} E{episode_num}")
        self.anime_view.refresh_continue_watching()

    # =========================================================================
    # TAB 2: 🎬 MOVIES & TV SHOWS
    # =========================================================================
    def _create_movies_tab(self):
        self.movies_substack = Gtk.Stack()
        self.movies_substack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.movies_substack.set_transition_duration(180)

        self.movies_home_page = self._create_movies_home_page()
        self.movies_substack.add_named(self.movies_home_page, "movies_home")

        self.movies_search_page = self._create_movies_search_page()
        self.movies_substack.add_named(self.movies_search_page, "movies_search")

        self.movies_details_page = self._create_movies_details_page()
        self.movies_substack.add_named(self.movies_details_page, "movies_details")

        self.movies_substack.set_visible_child_name("movies_home")
        return self.movies_substack

    def _create_movies_home_page(self):
        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)

        clamp = Adw.Clamp()
        clamp.set_maximum_size(860)
        clamp.set_tightening_threshold(620)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        box.set_margin_top(14)
        box.set_margin_bottom(20)
        box.set_margin_start(16)
        box.set_margin_end(16)

        self.movies_search_entry = Gtk.SearchEntry()
        self.movies_search_entry.set_placeholder_text("Search movies & TV shows (e.g. Inception, Breaking Bad, Interstellar)...")
        self.movies_search_entry.set_hexpand(True)
        self.movies_search_entry.connect("activate", self._on_movies_search_activated)
        box.append(self.movies_search_entry)

        banner = Adw.Bin()
        banner.add_css_class("card")
        banner.add_css_class("hero-card")
        b_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        b_box.set_margin_top(16)
        b_box.set_margin_bottom(16)
        b_box.set_margin_start(18)
        b_box.set_margin_end(18)

        lbl = Gtk.Label(label="🎬 Universal Movies & TV Shows Streaming")
        lbl.add_css_class("hero-title")
        b_box.append(lbl)
        sub = Gtk.Label(label="Search any mainstream movie or TV series. Watch right inside OmniView or cast to TV.")
        sub.set_wrap(True)
        b_box.append(sub)
        banner.set_child(b_box)
        box.append(banner)

        picks_group = Adw.PreferencesGroup()
        picks_group.set_title("Popular Recommendations")
        box.append(picks_group)

        featured = [
            {"id": "tt1375666", "title": "Inception", "year": "2010", "type": "movie"},
            {"id": "tt0816692", "title": "Interstellar", "year": "2014", "type": "movie"},
            {"id": "tt0903747", "title": "Breaking Bad", "year": "2008", "type": "tv"},
            {"id": "tt0133093", "title": "The Matrix", "year": "1999", "type": "movie"},
        ]
        for f in featured:
            row = Adw.ActionRow()
            row.set_title(f["title"])
            row.set_subtitle(f"{f['year']} • {'Movie' if f['type'] == 'movie' else 'TV Series'}")

            badge = Gtk.Label(label="🎬 Movie" if f["type"] == "movie" else "📺 TV Show")
            badge.add_css_class("badge-movie" if f["type"] == "movie" else "badge-tv")
            row.add_suffix(badge)

            p_btn = Gtk.Button(icon_name="media-playback-start-symbolic")
            p_btn.add_css_class("flat")
            p_btn.connect("clicked", lambda b, it=f: self._on_quick_pick_clicked(it, force_local=True))
            row.add_suffix(p_btn)

            c_btn = Gtk.Button(icon_name="tv-symbolic")
            c_btn.add_css_class("flat")
            c_btn.connect("clicked", lambda b, it=f: self._on_quick_pick_clicked(it, force_local=False))
            row.add_suffix(c_btn)

            row.set_activatable(True)
            gesture = Gtk.GestureClick.new()
            gesture.connect("released", lambda g, n, x, y, it=f: self._on_load_movie_details(it))
            row.add_controller(gesture)
            picks_group.add(row)

        clamp.set_child(box)
        scrolled.set_child(clamp)
        return scrolled

    def _on_quick_pick_clicked(self, item, force_local=True):
        if force_local:
            dev = {"name": "This Device", "id": "local", "ip": "127.0.0.1", "is_local": True}
        else:
            dev = self.ensure_cast_device_or_prompt()
            if not dev:
                return
        if item["type"] == "movie":
            self.playback_mgr.play_movie(item["id"], item["title"], target_device=dev)
        else:
            self.playback_mgr.play_tv_show(item["id"], 1, 1, item["title"], target_device=dev)

    def _create_movies_search_page(self):
        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)

        clamp = Adw.Clamp()
        clamp.set_maximum_size(980)
        clamp.set_tightening_threshold(700)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.set_margin_top(14)
        box.set_margin_bottom(20)
        box.set_margin_start(16)
        box.set_margin_end(16)

        self.movies_search_header = Gtk.Label(label="Movies & TV Results")
        self.movies_search_header.add_css_class("title-3")
        self.movies_search_header.set_halign(Gtk.Align.START)
        box.append(self.movies_search_header)

        self.movies_results_flowbox = Gtk.FlowBox()
        self.movies_results_flowbox.set_valign(Gtk.Align.START)
        self.movies_results_flowbox.set_max_children_per_line(5)
        self.movies_results_flowbox.set_min_children_per_line(2)
        self.movies_results_flowbox.set_selection_mode(Gtk.SelectionMode.NONE)
        self.movies_results_flowbox.set_column_spacing(12)
        self.movies_results_flowbox.set_row_spacing(12)
        self.movies_results_flowbox.set_homogeneous(True)
        box.append(self.movies_results_flowbox)

        clamp.set_child(box)
        scrolled.set_child(clamp)
        return scrolled

    def _on_movies_search_activated(self, entry):
        q = entry.get_text().strip()
        if not q:
            return
        self.movies_search_header.set_label(f"Searching movies & TV: '{q}'...")
        self.movies_substack.set_visible_child_name("movies_search")
        self.back_btn.set_visible(True)

        clear_container(self.movies_results_flowbox)
        spinner = Gtk.Spinner()
        spinner.set_size_request(48, 48)
        spinner.start()
        self.movies_results_flowbox.append(spinner)

        def _worker():
            results = movies_engine.search_movies_and_shows(q)
            GLib.idle_add(self._display_movies_results, q, results)

        threading.Thread(target=_worker, daemon=True).start()

    def _display_movies_results(self, query, results):
        clear_container(self.movies_results_flowbox)
        self.movies_search_header.set_label(f"Results for '{query}' ({len(results)} found)")
        if not results:
            no_lbl = Gtk.Label(label="No movies or TV shows found matching your query.")
            no_lbl.set_margin_top(40)
            self.movies_results_flowbox.append(no_lbl)
            return
        for item in results:
            self.movies_results_flowbox.append(self._create_movie_card(item))

    def _create_movie_card(self, item):
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
        card.set_size_request(165, 290)
        card.add_css_class("card")
        card.add_css_class("media-card")

        pic = Gtk.Picture()
        pic.set_size_request(150, 195)
        pic.set_content_fit(Gtk.ContentFit.COVER)
        pic.add_css_class("poster-img")
        card.append(pic)
        if item.get("poster"):
            load_texture_async(item["poster"], lambda tex: pic.set_paintable(tex))

        b_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        badge = Gtk.Label(label="🎬 Movie" if item["type"] == "movie" else "📺 TV Show")
        badge.add_css_class("badge-movie" if item["type"] == "movie" else "badge-tv")
        b_row.append(badge)
        y_lbl = Gtk.Label(label=str(item.get("year", "")))
        y_lbl.add_css_class("hero-time")
        b_row.append(y_lbl)
        card.append(b_row)

        title_lbl = Gtk.Label(label=item["title"])
        title_lbl.set_halign(Gtk.Align.START)
        title_lbl.set_wrap(True)
        title_lbl.set_lines(2)
        title_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        title_lbl.add_css_class("media-card-title")
        card.append(title_lbl)

        action_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        play_btn = Gtk.Button(label="Play")
        play_btn.add_css_class("btn-play")
        play_btn.connect("clicked", lambda b, it=item: self._on_quick_pick_clicked(it, force_local=True))
        action_row.append(play_btn)

        cast_btn = Gtk.Button(label="Cast")
        cast_btn.add_css_class("btn-cast")
        cast_btn.connect("clicked", lambda b, it=item: self._on_quick_pick_clicked(it, force_local=False))
        action_row.append(cast_btn)
        card.append(action_row)

        gesture = Gtk.GestureClick.new()
        gesture.connect("released", lambda g, n, x, y, it=item: self._on_load_movie_details(it))
        card.add_controller(gesture)
        return card

    def _create_movies_details_page(self):
        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)

        clamp = Adw.Clamp()
        clamp.set_maximum_size(880)
        clamp.set_tightening_threshold(660)

        self.movies_details_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        self.movies_details_box.set_margin_top(14)
        self.movies_details_box.set_margin_bottom(20)
        self.movies_details_box.set_margin_start(16)
        self.movies_details_box.set_margin_end(16)

        self.movies_detail_header = Adw.Bin()
        self.movies_detail_header.add_css_class("card")
        self.movies_details_box.append(self.movies_detail_header)

        self.tv_season_scroll = Gtk.ScrolledWindow()
        self.tv_season_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.NEVER)
        self.tv_season_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.tv_season_scroll.set_child(self.tv_season_box)
        self.movies_details_box.append(self.tv_season_scroll)

        self.tv_episodes_group = Adw.PreferencesGroup()
        self.tv_episodes_group.set_title("Episodes")
        self.movies_details_box.append(self.tv_episodes_group)

        clamp.set_child(self.movies_details_box)
        scrolled.set_child(clamp)
        return scrolled

    def _on_load_movie_details(self, item):
        self.current_movie_item = item
        self.back_btn.set_visible(True)
        self.movies_substack.set_visible_child_name("movies_details")

        h_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        h_box.set_margin_top(12)
        h_box.set_margin_bottom(12)
        h_box.set_margin_start(14)
        h_box.set_margin_end(14)

        ep_poster = Gtk.Picture()
        ep_poster.set_size_request(85, 120)
        ep_poster.set_content_fit(Gtk.ContentFit.COVER)
        ep_poster.add_css_class("poster-img")
        h_box.append(ep_poster)
        if item.get("poster"):
            load_texture_async(item["poster"], lambda tex: ep_poster.set_paintable(tex))

        right_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        right_box.set_hexpand(True)

        m_title = Gtk.Label(label=item["title"])
        m_title.add_css_class("title-3")
        m_title.set_halign(Gtk.Align.START)
        m_title.set_wrap(True)
        right_box.append(m_title)

        info_lbl = Gtk.Label(label=f"{item.get('year', '')} • {'Movie' if item['type'] == 'movie' else 'TV Series'}")
        info_lbl.add_css_class("hero-subtitle")
        info_lbl.set_halign(Gtk.Align.START)
        right_box.append(info_lbl)

        actions_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        play_btn = Gtk.Button(label="▶ Play")
        play_btn.add_css_class("suggested-action")
        play_btn.add_css_class("pill")
        play_btn.connect("clicked", lambda b, it=item: self._on_quick_pick_clicked(it, force_local=True))
        actions_row.append(play_btn)

        cast_btn = Gtk.Button(label="📺 Cast to TV")
        cast_btn.add_css_class("pill")
        cast_btn.connect("clicked", lambda b, it=item: self._on_quick_pick_clicked(it, force_local=False))
        actions_row.append(cast_btn)
        right_box.append(actions_row)

        h_box.append(right_box)
        self.movies_detail_header.set_child(h_box)

        if item["type"] == "tv":
            self.tv_season_scroll.set_visible(True)
            self.tv_episodes_group.set_visible(True)

            def _fetch():
                seasons = movies_engine.get_tv_seasons_and_episodes(item["id"], item["title"])
                GLib.idle_add(self._display_tv_seasons_and_episodes, seasons)

            threading.Thread(target=_fetch, daemon=True).start()
        else:
            self.tv_season_scroll.set_visible(False)
            self.tv_episodes_group.set_visible(False)

    def _display_tv_seasons_and_episodes(self, seasons_dict):
        self.movie_seasons_dict = seasons_dict
        clear_container(self.tv_season_box)
        available = sorted(seasons_dict.keys())
        if not available:
            return
        for s_num in available:
            s_btn = Gtk.Button(label=f"Season {s_num}")
            if s_num == self.current_movie_season_num:
                s_btn.add_css_class("suggested-action")
            s_btn.connect("clicked", lambda b, sn=s_num: self._on_tv_season_btn_clicked(sn))
            self.tv_season_box.append(s_btn)
        self._populate_tv_episodes(self.current_movie_season_num)

    def _on_tv_season_btn_clicked(self, s_num):
        self.current_movie_season_num = s_num
        self._display_tv_seasons_and_episodes(self.movie_seasons_dict)

    def _populate_tv_episodes(self, s_num):
        for r in self.tv_episode_rows:
            try:
                self.tv_episodes_group.remove(r)
            except Exception:
                pass
        self.tv_episode_rows.clear()

        episodes = self.movie_seasons_dict.get(s_num, [])
        self.tv_episodes_group.set_title(f"Season {s_num} Episodes ({len(episodes)} total)")
        for ep in episodes:
            row = Adw.ActionRow()
            row.set_title(f"Episode {ep['number']}: {ep['title']}")
            if ep.get("airdate"):
                row.set_subtitle(f"Aired: {ep['airdate']}")

            p_btn = Gtk.Button(icon_name="media-playback-start-symbolic")
            p_btn.add_css_class("flat")
            p_btn.connect("clicked", lambda b, e=ep: self._on_play_tv_episode(s_num, e["number"], force_local=True))
            row.add_suffix(p_btn)

            c_btn = Gtk.Button(icon_name="tv-symbolic")
            c_btn.add_css_class("flat")
            c_btn.connect("clicked", lambda b, e=ep: self._on_play_tv_episode(s_num, e["number"], force_local=False))
            row.add_suffix(c_btn)

            row.set_activatable(True)
            gesture = Gtk.GestureClick.new()
            gesture.connect("released", lambda g, n, x, y, e=ep: self._on_play_tv_episode(s_num, e["number"], force_local=True))
            row.add_controller(gesture)
            self.tv_episode_rows.append(row)
            self.tv_episodes_group.add(row)

    def _on_play_tv_episode(self, season_num, episode_num, force_local=True):
        if force_local:
            dev = {"name": "This Device", "id": "local", "ip": "127.0.0.1", "is_local": True}
        else:
            dev = self.ensure_cast_device_or_prompt()
            if not dev:
                return
        self.playback_mgr.play_tv_show(
            self.current_movie_item["id"], season_num, episode_num, self.current_movie_item["title"], target_device=dev
        )

    # =========================================================================
    # TAB 3: 💾 DOWNLOADS / LOCAL LIBRARY
    # =========================================================================
    def _create_library_tab(self):
        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)

        clamp = Adw.Clamp()
        clamp.set_maximum_size(880)
        clamp.set_tightening_threshold(660)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        box.set_margin_top(14)
        box.set_margin_bottom(20)
        box.set_margin_start(16)
        box.set_margin_end(16)

        top_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        lib_title = Gtk.Label(label="💾 Local Downloads & Library")
        lib_title.add_css_class("title-3")
        lib_title.set_halign(Gtk.Align.START)
        lib_title.set_hexpand(True)
        top_row.append(lib_title)

        refresh_btn = Gtk.Button(label="Refresh")
        refresh_btn.set_icon_name("view-refresh-symbolic")
        refresh_btn.connect("clicked", lambda b: self.refresh_local_library())
        top_row.append(refresh_btn)

        folder_btn = Gtk.Button(label="Open Folder")
        folder_btn.set_icon_name("folder-symbolic")
        folder_btn.connect("clicked", self._on_open_videos_folder)
        top_row.append(folder_btn)
        box.append(top_row)

        self.library_group = Adw.PreferencesGroup()
        self.library_group.set_title("Downloaded Media Files")
        box.append(self.library_group)

        self.library_empty_lbl = Gtk.Label(label="No downloaded media files found in ~/Videos/Anime or ~/Videos/Movies.")
        self.library_empty_lbl.set_margin_top(20)
        self.library_empty_lbl.set_visible(False)
        box.append(self.library_empty_lbl)

        clamp.set_child(box)
        scrolled.set_child(clamp)
        return scrolled

    def refresh_local_library(self):
        for r in self.library_rows:
            try:
                self.library_group.remove(r)
            except Exception:
                pass
        self.library_rows.clear()

        files = scan_local_library()
        if not files:
            self.library_empty_lbl.set_visible(True)
            return

        self.library_empty_lbl.set_visible(False)
        for item in files:
            row = Adw.ActionRow()
            row.set_title(item["title"])
            row.set_subtitle(f"{item['size_str']} • {item['filename']}")

            p_btn = Gtk.Button(icon_name="media-playback-start-symbolic")
            p_btn.add_css_class("flat")
            p_btn.connect("clicked", lambda b, it=item: self._on_play_local_file(it["path"], it["title"], force_local=True))
            row.add_suffix(p_btn)

            c_btn = Gtk.Button(icon_name="tv-symbolic")
            c_btn.add_css_class("flat")
            c_btn.connect("clicked", lambda b, it=item: self._on_play_local_file(it["path"], it["title"], force_local=False))
            row.add_suffix(c_btn)

            row.set_activatable(True)
            gesture = Gtk.GestureClick.new()
            gesture.connect("released", lambda g, n, x, y, it=item: self._on_play_local_file(it["path"], it["title"], force_local=True))
            row.add_controller(gesture)

            self.library_rows.append(row)
            self.library_group.add(row)

    def _on_play_local_file(self, file_path, title, force_local=True):
        if force_local:
            dev = {"name": "This Device", "id": "local", "ip": "127.0.0.1", "is_local": True}
        else:
            dev = self.ensure_cast_device_or_prompt()
            if not dev:
                return
        self.playback_mgr.play_local_file(file_path, title=title, target_device=dev)

    def _on_open_videos_folder(self, _btn):
        target_dir = BASE_ANIME_DIR if os.path.exists(BASE_ANIME_DIR) else os.path.expanduser("~/Videos")
        subprocess.Popen(["xdg-open", target_dir])

    # =========================================================================
    # Navigation Back Handler & Toast
    # =========================================================================
    def _on_back_clicked(self, _btn):
        current_tab = self.main_view_stack.get_visible_child_name()
        if current_tab == "anime":
            sub_page = self.anime_view.get_visible_child_name()
            if sub_page == "anime_episodes":
                has_q = bool(self.anime_view.search_entry.get_text().strip())
                self.anime_view.set_visible_child_name("anime_search" if has_q else "anime_home")
                if not has_q:
                    self.back_btn.set_visible(False)
                    self.anime_view.refresh_continue_watching()
            elif sub_page == "anime_search":
                self.anime_view.set_visible_child_name("anime_home")
                self.back_btn.set_visible(False)
                self.anime_view.refresh_continue_watching()
        elif current_tab == "movies":
            sub_page = self.movies_substack.get_visible_child_name()
            if sub_page == "movies_details":
                has_q = bool(self.movies_search_entry.get_text().strip())
                self.movies_substack.set_visible_child_name("movies_search" if has_q else "movies_home")
                if not has_q:
                    self.back_btn.set_visible(False)
            elif sub_page == "movies_search":
                self.movies_substack.set_visible_child_name("movies_home")
                self.back_btn.set_visible(False)

    def show_toast(self, text):
        toast = Adw.Toast.new(text)
        toast.set_timeout(3)
        self.toast_overlay.add_toast(toast)


AniCastWindow = OmniViewWindow
