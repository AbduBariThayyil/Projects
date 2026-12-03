"""
Netflix-style embedded video player view for OmniView.
Composites translucent top/bottom OSD controls, Skip Intro/Outro pills,
live Audio/Subtitle/Speed popovers, Up Next auto-advance overlay,
and 1-click Cast-to-TV handoff cleanly over Gtk.GLArea + libmpv.
"""
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("Gdk", "4.0")
gi.require_version("GLib", "2.0")
gi.require_version("Pango", "1.0")

from gi.repository import Gtk, Adw, Gdk, GLib, Pango
from libmpv_widget import EmbeddedMpvCanvas


def format_seconds(seconds: float) -> str:
    if seconds is None or seconds < 0:
        return "00:00"
    s = int(seconds)
    hours = s // 3600
    minutes = (s % 3600) // 60
    secs = s % 60
    if hours > 0:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


class NetflixPlayerView(Gtk.Box):
    """Full-window embedded player with Netflix-style auto-hiding OSD & Cast handoff."""

    def __init__(
        self,
        on_back=None,
        on_cast_handoff=None,
        on_next_ep=None,
        on_prev_ep=None,
        on_fullscreen_toggle=None,
        on_position_save=None,
        on_eof_reached=None,
        on_mode_change=None,
        on_cast_cmd=None,
        on_cast_status=None,
    ):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.add_css_class("player-root")
        self.set_hexpand(True)
        self.set_vexpand(True)

        self.on_back = on_back
        self.on_cast_handoff = on_cast_handoff
        self.on_next_ep = on_next_ep
        self.on_prev_ep = on_prev_ep
        self.on_fullscreen_toggle = on_fullscreen_toggle
        self.on_position_save = on_position_save
        self.on_eof_reached = on_eof_reached
        self.on_mode_change = on_mode_change
        self.on_cast_cmd = on_cast_cmd
        self.on_cast_status = on_cast_status

        self._title = ""
        self._subtitle_text = ""
        self._duration = 0.0
        self._position = 0.0
        self._paused = False
        self._is_seeking = False
        self._is_fullscreen = False
        self._skip_times = {}
        self._has_next_ep = False
        self._next_ep_title = ""
        self._next_dismissed = False
        self._next_countdown = 0
        self._next_timer_id = 0
        self._hide_timer_id = 0
        self._cast_poll_id = 0
        self._cast_seeking = False
        self._cast_vol_updating = False
        self._cast_pos = 0.0
        self._cast_dur = 0.0
        self._last_save_pos = -10.0
        self._popover_open = False
        self._cast_mode = False
        self._cast_device_name = ""

        # Stack switches between embedded libmpv video overlay & Chromecast remote mode
        self.mode_stack = Gtk.Stack()
        self.mode_stack.set_hexpand(True)
        self.mode_stack.set_vexpand(True)
        self.append(self.mode_stack)

        # ------------------------------------------------------------------
        # Page 1: Local libmpv Video + Translucent Netflix OSD Overlay
        # ------------------------------------------------------------------
        self.overlay = Gtk.Overlay()
        self.overlay.set_hexpand(True)
        self.overlay.set_vexpand(True)

        self.canvas = EmbeddedMpvCanvas(
            on_progress=self._on_mpv_progress,
            on_file_loaded=self._on_mpv_loaded,
            on_eof=self._on_mpv_eof,
            on_error=self._on_mpv_error,
        )
        self.overlay.set_child(self.canvas)

        # Click / double-click gesture on video surface
        click_ctrl = Gtk.GestureClick.new()
        click_ctrl.connect("released", self._on_canvas_clicked)
        self.canvas.add_controller(click_ctrl)

        # Motion controller to wake auto-hidden OSD
        motion_ctrl = Gtk.EventControllerMotion.new()
        motion_ctrl.connect("motion", self._on_mouse_motion)
        self.overlay.add_controller(motion_ctrl)

        # Keyboard shortcuts on root box
        self.set_focusable(True)
        key_ctrl = Gtk.EventControllerKey.new()
        key_ctrl.connect("key-pressed", self._on_key_pressed)
        self.add_controller(key_ctrl)

        # Top Bar OSD
        self.top_bar = self._build_top_bar()
        self.overlay.add_overlay(self.top_bar)

        # Center Buffering / Status Pill
        self.center_status = self._build_center_status()
        self.overlay.add_overlay(self.center_status)

        # Floating Skip Intro / Skip Outro Pill
        self.skip_btn = Gtk.Button(label="Skip Intro  ▶▶")
        self.skip_btn.add_css_class("skip-intro-btn")
        self.skip_btn.set_halign(Gtk.Align.END)
        self.skip_btn.set_valign(Gtk.Align.END)
        self.skip_btn.set_margin_end(28)
        self.skip_btn.set_margin_bottom(116)
        self.skip_btn.set_visible(False)
        self.skip_btn.connect("clicked", self._on_skip_clicked)
        self.overlay.add_overlay(self.skip_btn)

        # Floating "Up Next" Card
        self.next_card = self._build_up_next_card()
        self.overlay.add_overlay(self.next_card)

        # Bottom Control Bar OSD
        self.bottom_bar = self._build_bottom_bar()
        self.overlay.add_overlay(self.bottom_bar)

        self.mode_stack.add_named(self.overlay, "local")

        # ------------------------------------------------------------------
        # Page 2: Chromecast TV Remote View (when casting)
        # ------------------------------------------------------------------
        self.cast_page = self._build_cast_remote_page()
        self.mode_stack.add_named(self.cast_page, "cast")
        self.mode_stack.set_visible_child_name("local")

    # =========================================================================
    # UI Builders
    # =========================================================================
    def _build_top_bar(self):
        bar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        bar.add_css_class("player-top-osd")
        bar.set_valign(Gtk.Align.START)
        bar.set_hexpand(True)

        back_btn = Gtk.Button()
        back_btn.add_css_class("osd-circle-btn")
        b_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        b_box.append(Gtk.Image.new_from_icon_name("go-previous-symbolic"))
        b_box.append(Gtk.Label(label="Back"))
        back_btn.set_child(b_box)
        back_btn.connect("clicked", self._handle_back)
        bar.append(back_btn)

        title_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        title_box.set_hexpand(True)
        title_box.set_valign(Gtk.Align.CENTER)

        self.title_lbl = Gtk.Label(label="Playing")
        self.title_lbl.add_css_class("player-title")
        self.title_lbl.set_halign(Gtk.Align.START)
        self.title_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        title_box.append(self.title_lbl)

        self.meta_lbl = Gtk.Label(label="")
        self.meta_lbl.add_css_class("player-subtitle")
        self.meta_lbl.set_halign(Gtk.Align.START)
        self.meta_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        title_box.append(self.meta_lbl)

        bar.append(title_box)

        # Cast to TV button right inside the player bar
        self.cast_handoff_btn = Gtk.Button()
        self.cast_handoff_btn.add_css_class("osd-pill-btn")
        self.cast_handoff_btn.set_tooltip_text("Cast current playback to Chromecast TV")
        ch_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        ch_box.append(Gtk.Image.new_from_icon_name("tv-symbolic"))
        ch_box.append(Gtk.Label(label="Cast to TV"))
        self.cast_handoff_btn.set_child(ch_box)
        self.cast_handoff_btn.connect("clicked", self._handle_cast_handoff)
        bar.append(self.cast_handoff_btn)

        # Fullscreen toggle button
        self.fs_btn = Gtk.Button(icon_name="view-fullscreen-symbolic")
        self.fs_btn.add_css_class("osd-circle-btn")
        self.fs_btn.set_tooltip_text("Toggle Fullscreen (F)")
        self.fs_btn.connect("clicked", lambda b: self._toggle_fullscreen())
        bar.append(self.fs_btn)

        return bar

    def _build_center_status(self):
        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        box.add_css_class("player-status-pill")
        box.set_halign(Gtk.Align.CENTER)
        box.set_valign(Gtk.Align.CENTER)
        box.set_can_target(False)

        self.spinner = Gtk.Spinner()
        self.spinner.set_spinning(True)
        self.spinner.set_size_request(22, 22)
        box.append(self.spinner)

        self.status_lbl = Gtk.Label(label="Connecting to stream...")
        self.status_lbl.add_css_class("heading")
        box.append(self.status_lbl)

        box.set_visible(False)
        return box

    def _build_up_next_card(self):
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        card.add_css_class("up-next-card")
        card.set_halign(Gtk.Align.END)
        card.set_valign(Gtk.Align.END)
        card.set_margin_end(28)
        card.set_margin_bottom(116)

        hdr = Gtk.Label(label="UP NEXT")
        hdr.add_css_class("badge-progress")
        hdr.set_halign(Gtk.Align.START)
        card.append(hdr)

        self.next_ep_lbl = Gtk.Label(label="Episode Next")
        self.next_ep_lbl.add_css_class("heading")
        self.next_ep_lbl.set_halign(Gtk.Align.START)
        self.next_ep_lbl.set_max_width_chars(30)
        self.next_ep_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        card.append(self.next_ep_lbl)

        btns = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.next_play_btn = Gtk.Button(label="Play Next Now")
        self.next_play_btn.add_css_class("suggested-action")
        self.next_play_btn.add_css_class("pill")
        self.next_play_btn.connect("clicked", self._on_play_next_clicked)
        btns.append(self.next_play_btn)

        dismiss_btn = Gtk.Button(label="Dismiss")
        dismiss_btn.add_css_class("flat")
        dismiss_btn.connect("clicked", self._dismiss_next_card)
        btns.append(dismiss_btn)
        card.append(btns)

        card.set_visible(False)
        return card

    def _build_bottom_bar(self):
        bar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        bar.add_css_class("player-bottom-osd")
        bar.set_valign(Gtk.Align.END)
        bar.set_hexpand(True)

        # Scrub slider row
        scrub_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.pos_lbl = Gtk.Label(label="00:00")
        self.pos_lbl.add_css_class("player-time-lbl")
        scrub_row.append(self.pos_lbl)

        self.seek_adj = Gtk.Adjustment(value=0, lower=0, upper=100, step_increment=5, page_increment=30)
        self.seek_scale = Gtk.Scale(orientation=Gtk.Orientation.HORIZONTAL, adjustment=self.seek_adj)
        self.seek_scale.set_hexpand(True)
        self.seek_scale.set_draw_value(False)
        self.seek_scale.add_css_class("netflix-slider")
        self.seek_scale.connect("change-value", self._on_seek_changed)
        scrub_row.append(self.seek_scale)

        self.dur_lbl = Gtk.Label(label="00:00")
        self.dur_lbl.add_css_class("player-time-lbl")
        scrub_row.append(self.dur_lbl)
        bar.append(scrub_row)

        # Controls row
        ctrl_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)

        self.prev_ep_btn = Gtk.Button(icon_name="media-skip-backward-symbolic")
        self.prev_ep_btn.add_css_class("osd-circle-btn")
        self.prev_ep_btn.set_tooltip_text("Previous Episode")
        self.prev_ep_btn.connect("clicked", lambda b: self.on_prev_ep and self.on_prev_ep())
        ctrl_row.append(self.prev_ep_btn)

        rew_btn = Gtk.Button(icon_name="media-seek-backward-symbolic")
        rew_btn.add_css_class("osd-circle-btn")
        rew_btn.set_tooltip_text("Back 10s (Left)")
        rew_btn.connect("clicked", lambda b: self.canvas.seek(-10, relative=True))
        ctrl_row.append(rew_btn)

        self.play_btn = Gtk.Button(icon_name="media-playback-pause-symbolic")
        self.play_btn.add_css_class("osd-play-btn")
        self.play_btn.set_tooltip_text("Play / Pause (Space)")
        self.play_btn.connect("clicked", lambda b: self.canvas.toggle_pause())
        ctrl_row.append(self.play_btn)

        fwd_btn = Gtk.Button(icon_name="media-seek-forward-symbolic")
        fwd_btn.add_css_class("osd-circle-btn")
        fwd_btn.set_tooltip_text("Forward 10s (Right)")
        fwd_btn.connect("clicked", lambda b: self.canvas.seek(10, relative=True))
        ctrl_row.append(fwd_btn)

        self.next_ep_btn = Gtk.Button(icon_name="media-skip-forward-symbolic")
        self.next_ep_btn.add_css_class("osd-circle-btn")
        self.next_ep_btn.set_tooltip_text("Next Episode (N)")
        self.next_ep_btn.connect("clicked", lambda b: self.on_next_ep and self.on_next_ep())
        ctrl_row.append(self.next_ep_btn)

        # Volume
        self.mute_btn = Gtk.Button(icon_name="audio-volume-high-symbolic")
        self.mute_btn.add_css_class("osd-circle-btn")
        self.mute_btn.set_margin_start(8)
        self.mute_btn.connect("clicked", self._on_mute_clicked)
        ctrl_row.append(self.mute_btn)

        self.vol_adj = Gtk.Adjustment(value=100, lower=0, upper=130, step_increment=5, page_increment=10)
        self.vol_scale = Gtk.Scale(orientation=Gtk.Orientation.HORIZONTAL, adjustment=self.vol_adj)
        self.vol_scale.set_size_request(95, -1)
        self.vol_scale.set_draw_value(False)
        self.vol_scale.add_css_class("netflix-vol-slider")
        self.vol_scale.connect("value-changed", self._on_volume_changed)
        ctrl_row.append(self.vol_scale)

        spacer = Gtk.Box()
        spacer.set_hexpand(True)
        ctrl_row.append(spacer)

        # Audio / Subtitles / Speed Popover Button
        self.tracks_btn = Gtk.MenuButton()
        self.tracks_btn.add_css_class("osd-pill-btn")
        tb_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        tb_box.append(Gtk.Image.new_from_icon_name("media-view-subtitles-symbolic"))
        tb_box.append(Gtk.Label(label="Audio & Subs"))
        self.tracks_btn.set_child(tb_box)

        self.tracks_popover = Gtk.Popover()
        self.tracks_popover.connect("show", lambda p: self._set_popover_open(True))
        self.tracks_popover.connect("closed", lambda p: self._set_popover_open(False))
        self.tracks_pop_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.tracks_pop_box.set_margin_top(10)
        self.tracks_pop_box.set_margin_bottom(10)
        self.tracks_pop_box.set_margin_start(12)
        self.tracks_pop_box.set_margin_end(12)
        self.tracks_pop_box.set_size_request(250, -1)
        self.tracks_popover.set_child(self.tracks_pop_box)
        self.tracks_btn.set_popover(self.tracks_popover)
        ctrl_row.append(self.tracks_btn)

        bar.append(ctrl_row)
        return bar

    def _build_cast_remote_page(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        box.set_halign(Gtk.Align.CENTER)
        box.set_valign(Gtk.Align.CENTER)

        card = Adw.Bin()
        card.add_css_class("card")
        card.add_css_class("hero-card")
        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        inner.set_margin_top(26)
        inner.set_margin_bottom(26)
        inner.set_margin_start(32)
        inner.set_margin_end(32)
        inner.set_size_request(540, -1)

        hdr_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        tv_icon = Gtk.Image.new_from_icon_name("tv-symbolic")
        tv_icon.set_pixel_size(40)
        tv_icon.add_css_class("accent")
        hdr_row.append(tv_icon)

        hdr_text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        hdr_text.set_hexpand(True)
        self.cast_header_lbl = Gtk.Label(label="Casting to TV")
        self.cast_header_lbl.add_css_class("title-3")
        self.cast_header_lbl.set_halign(Gtk.Align.START)
        hdr_text.append(self.cast_header_lbl)

        self.cast_title_lbl = Gtk.Label(label="")
        self.cast_title_lbl.add_css_class("heading")
        self.cast_title_lbl.set_halign(Gtk.Align.START)
        self.cast_title_lbl.set_wrap(True)
        hdr_text.append(self.cast_title_lbl)
        hdr_row.append(hdr_text)

        self.cast_status_lbl = Gtk.Label(label="Connecting...")
        self.cast_status_lbl.add_css_class("badge-progress")
        self.cast_status_lbl.set_valign(Gtk.Align.START)
        hdr_row.append(self.cast_status_lbl)
        inner.append(hdr_row)

        # TV Scrub timeline
        scrub = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.cast_pos_lbl = Gtk.Label(label="00:00")
        self.cast_pos_lbl.add_css_class("player-time-lbl")
        scrub.append(self.cast_pos_lbl)

        self.cast_seek_adj = Gtk.Adjustment(value=0, lower=0, upper=100, step_increment=10, page_increment=30)
        self.cast_seek_scale = Gtk.Scale(orientation=Gtk.Orientation.HORIZONTAL, adjustment=self.cast_seek_adj)
        self.cast_seek_scale.set_hexpand(True)
        self.cast_seek_scale.set_draw_value(False)
        self.cast_seek_scale.add_css_class("netflix-slider")
        self.cast_seek_scale.connect("change-value", self._on_cast_seek_changed)
        scrub.append(self.cast_seek_scale)

        self.cast_dur_lbl = Gtk.Label(label="00:00")
        self.cast_dur_lbl.add_css_class("player-time-lbl")
        scrub.append(self.cast_dur_lbl)
        inner.append(scrub)

        # TV Transport buttons
        ctrl = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        ctrl.set_halign(Gtk.Align.CENTER)

        prev_btn = Gtk.Button(icon_name="media-skip-backward-symbolic")
        prev_btn.add_css_class("osd-circle-btn")
        prev_btn.set_tooltip_text("Previous Episode")
        prev_btn.connect("clicked", lambda b: self.on_prev_ep and self.on_prev_ep())
        ctrl.append(prev_btn)

        b30_btn = Gtk.Button(label="-30s")
        b30_btn.add_css_class("osd-pill-btn")
        b30_btn.connect("clicked", lambda b: self._send_cast("seek_back_30"))
        ctrl.append(b30_btn)

        b10_btn = Gtk.Button(icon_name="media-seek-backward-symbolic")
        b10_btn.add_css_class("osd-circle-btn")
        b10_btn.set_tooltip_text("Back 10s")
        b10_btn.connect("clicked", lambda b: self._send_cast("seek_back"))
        ctrl.append(b10_btn)

        self.cast_play_btn = Gtk.Button(icon_name="media-playback-pause-symbolic")
        self.cast_play_btn.add_css_class("osd-play-btn")
        self.cast_play_btn.set_tooltip_text("Play / Pause on TV (Space)")
        self.cast_play_btn.connect("clicked", lambda b: self._send_cast("pause"))
        ctrl.append(self.cast_play_btn)

        f10_btn = Gtk.Button(icon_name="media-seek-forward-symbolic")
        f10_btn.add_css_class("osd-circle-btn")
        f10_btn.set_tooltip_text("Forward 10s")
        f10_btn.connect("clicked", lambda b: self._send_cast("seek_fwd"))
        ctrl.append(f10_btn)

        f30_btn = Gtk.Button(label="+30s")
        f30_btn.add_css_class("osd-pill-btn")
        f30_btn.connect("clicked", lambda b: self._send_cast("seek_fwd_30"))
        ctrl.append(f30_btn)

        nxt_btn = Gtk.Button(icon_name="media-skip-forward-symbolic")
        nxt_btn.add_css_class("osd-circle-btn")
        nxt_btn.set_tooltip_text("Next Episode")
        nxt_btn.connect("clicked", lambda b: self.on_next_ep and self.on_next_ep())
        ctrl.append(nxt_btn)
        inner.append(ctrl)

        # TV Volume controls
        vol_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        vol_row.set_halign(Gtk.Align.CENTER)

        self.cast_mute_btn = Gtk.Button(icon_name="audio-volume-high-symbolic")
        self.cast_mute_btn.add_css_class("osd-circle-btn")
        self.cast_mute_btn.set_tooltip_text("Mute / Unmute TV (M)")
        self.cast_mute_btn.connect("clicked", lambda b: self._send_cast("mute"))
        vol_row.append(self.cast_mute_btn)

        vdn_btn = Gtk.Button(label="-")
        vdn_btn.add_css_class("osd-circle-btn")
        vdn_btn.connect("clicked", lambda b: self._send_cast("vol_down"))
        vol_row.append(vdn_btn)

        self.cast_vol_adj = Gtk.Adjustment(value=50, lower=0, upper=100, step_increment=5, page_increment=10)
        self.cast_vol_scale = Gtk.Scale(orientation=Gtk.Orientation.HORIZONTAL, adjustment=self.cast_vol_adj)
        self.cast_vol_scale.set_size_request(180, -1)
        self.cast_vol_scale.set_draw_value(False)
        self.cast_vol_scale.add_css_class("netflix-slider")
        self.cast_vol_scale.connect("change-value", self._on_cast_vol_changed)
        vol_row.append(self.cast_vol_scale)

        vup_btn = Gtk.Button(label="+")
        vup_btn.add_css_class("osd-circle-btn")
        vup_btn.connect("clicked", lambda b: self._send_cast("vol_up"))
        vol_row.append(vup_btn)
        inner.append(vol_row)

        # Action footer
        btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        btn_row.set_halign(Gtk.Align.CENTER)
        btn_row.set_margin_top(6)

        watch_local_btn = Gtk.Button(label="Switch to Laptop Screen")
        watch_local_btn.add_css_class("suggested-action")
        watch_local_btn.add_css_class("pill")
        watch_local_btn.connect("clicked", self._on_switch_to_local_clicked)
        btn_row.append(watch_local_btn)

        stop_cast_btn = Gtk.Button(label="Stop Casting & Back")
        stop_cast_btn.add_css_class("destructive-action")
        stop_cast_btn.add_css_class("pill")
        stop_cast_btn.connect("clicked", self._handle_back)
        btn_row.append(stop_cast_btn)

        inner.append(btn_row)
        card.set_child(inner)
        box.append(card)
        return box

    # =========================================================================
    # Public Control API
    # =========================================================================
    def show_loading(self, title: str, message: str = "Resolving stream..."):
        self._cast_mode = False
        self.mode_stack.set_visible_child_name("local")
        self._title = title
        self.title_lbl.set_label(title)
        self.meta_lbl.set_label(message)
        self.status_lbl.set_label(message)
        self.spinner.set_spinning(True)
        self.center_status.set_visible(True)
        self.skip_btn.set_visible(False)
        self.next_card.set_visible(False)
        self._show_osd()

    def play_stream(
        self,
        title: str,
        subtitle_meta: str,
        video_url: str,
        referer: str = "",
        origin: str = "",
        sub_url: str = "",
        mode: str = "sub",
        start_time: float = 0.0,
        skip_times: dict = None,
        has_next_ep: bool = False,
        next_ep_title: str = "",
    ):
        self._cast_mode = False
        self.mode_stack.set_visible_child_name("local")
        self._title = title
        self._subtitle_text = subtitle_meta
        self._skip_times = skip_times or {}
        self._has_next_ep = has_next_ep
        self._next_ep_title = next_ep_title
        self._next_dismissed = False
        self._last_save_pos = -10.0

        self.title_lbl.set_label(title)
        self.meta_lbl.set_label(subtitle_meta)
        self.next_ep_lbl.set_label(next_ep_title or "Next Episode")
        self.next_ep_btn.set_sensitive(has_next_ep)
        self.next_card.set_visible(False)
        self.skip_btn.set_visible(False)

        self.status_lbl.set_label("Buffering stream...")
        self.spinner.set_spinning(True)
        self.center_status.set_visible(True)

        alang = "eng,en,English" if mode == "dub" else "jpn,ja,Japanese"
        self.canvas.load(
            url=video_url,
            referer=referer,
            origin=origin,
            sub_url=sub_url,
            alang=alang,
            start_time=start_time,
        )
        self._show_osd()
        self.grab_focus()

    def show_cast_remote(self, title: str, device_name: str):
        self._cast_mode = True
        self._cast_device_name = device_name
        self._cast_pos = 0.0
        self._cast_dur = 0.0
        self.canvas.stop()
        self.cast_header_lbl.set_label(f"Casting to {device_name}")
        self.cast_title_lbl.set_label(title)
        self.cast_status_lbl.set_label("Connecting...")
        self.cast_pos_lbl.set_label("00:00")
        self.cast_dur_lbl.set_label("00:00")
        self.cast_seek_adj.set_value(0)
        self.mode_stack.set_visible_child_name("cast")
        self._start_cast_poller()
        self.grab_focus()

    def get_cast_position(self) -> float:
        return self._cast_pos

    def _send_cast(self, cmd: str, val=None):
        if self.on_cast_cmd:
            self.on_cast_cmd(cmd, val)

    def _on_cast_seek_changed(self, _scale, _scroll_type, val):
        self._cast_seeking = True
        self.cast_pos_lbl.set_label(format_seconds(val))
        self._send_cast("seek_to", round(float(val), 1))
        GLib.timeout_add(500, self._clear_cast_seeking)
        return False

    def _clear_cast_seeking(self):
        self._cast_seeking = False
        return False

    def _on_cast_vol_changed(self, _scale, _scroll_type, val):
        v = max(0, min(100, int(round(val))))
        self._send_cast("set_vol", v)
        return False

    def _start_cast_poller(self):
        if self._cast_poll_id:
            GLib.source_remove(self._cast_poll_id)
            self._cast_poll_id = 0

        def _tick():
            if not self._cast_mode:
                self._cast_poll_id = 0
                return False
            if self.on_cast_status:
                self.on_cast_status(self._on_cast_status_update)
            return True

        self._cast_poll_id = GLib.timeout_add(800, _tick)

    def _on_cast_status_update(self, st: dict):
        if not (self._cast_mode and isinstance(st, dict)):
            return
        pos = float(st.get("pos") or 0.0)
        dur = float(st.get("dur") or 0.0)
        paused = bool(st.get("paused", False))
        vol = float(st.get("volume") or 0.5)
        muted = bool(st.get("muted", False))
        ready = bool(st.get("ready", False))

        self._cast_pos = pos
        self._cast_dur = dur

        self.cast_status_lbl.set_label("Paused" if paused else ("Playing" if ready else "Connecting..."))
        self.cast_play_btn.set_icon_name(
            "media-playback-start-symbolic" if paused else "media-playback-pause-symbolic"
        )
        self.cast_mute_btn.set_icon_name(
            "audio-volume-muted-symbolic" if muted else "audio-volume-high-symbolic"
        )
        if dur > 0:
            self.cast_seek_adj.set_upper(dur)
            self.cast_dur_lbl.set_label(format_seconds(dur))
        if not self._cast_seeking:
            self.cast_seek_adj.set_value(pos)
            self.cast_pos_lbl.set_label(format_seconds(pos))
        self.cast_vol_adj.set_value(max(0.0, min(100.0, vol * 100.0)))

    def stop_local(self):
        self._cancel_timers()
        self.canvas.stop()

    def shutdown(self):
        self._cancel_timers()
        self.canvas.shutdown()

    def get_current_position(self) -> float:
        return self._position

    # =========================================================================
    # libmpv Event Callbacks
    # =========================================================================
    def _on_mpv_loaded(self, duration: float, tracks: dict):
        self._duration = duration
        self.center_status.set_visible(False)
        self.spinner.set_spinning(False)
        if duration > 0:
            self.seek_adj.set_upper(duration)
            self.dur_lbl.set_label(format_seconds(duration))
        self._populate_tracks_popover(tracks)
        self._schedule_osd_hide()

    def _on_mpv_progress(self, pos: float, dur: float, paused: bool, buffering: bool):
        if self._cast_mode:
            return
        self._position = pos
        if dur > 0:
            self._duration = dur
            self.seek_adj.set_upper(dur)
            self.dur_lbl.set_label(format_seconds(dur))

        if not self._is_seeking:
            self.seek_adj.set_value(pos)
        self.pos_lbl.set_label(format_seconds(pos))

        if paused != self._paused:
            self._paused = paused
            self.play_btn.set_icon_name(
                "media-playback-start-symbolic" if paused else "media-playback-pause-symbolic"
            )
            if paused:
                self._show_osd(auto_hide=False)
            else:
                self._schedule_osd_hide()

        if buffering and not paused:
            self.status_lbl.set_label("Buffering...")
            self.spinner.set_spinning(True)
            self.center_status.set_visible(True)
        elif self.center_status.get_visible() and pos > 0.2:
            self.center_status.set_visible(False)
            self.spinner.set_spinning(False)

        # Skip Intro / Outro visibility
        intro = self._skip_times.get("intro")
        outro = self._skip_times.get("outro")
        if intro and intro.get("start", 0) <= pos <= (intro.get("end", 0) - 2):
            self.skip_btn.set_label("Skip Intro  ▶▶")
            self.skip_btn._target = intro["end"]
            self.skip_btn.set_visible(True)
        elif outro and outro.get("start", 0) <= pos <= (outro.get("end", 0) - 2):
            self.skip_btn.set_label("Skip Outro  ▶▶")
            self.skip_btn._target = outro["end"]
            self.skip_btn.set_visible(True)
        else:
            self.skip_btn.set_visible(False)

        # Periodic resume save every ~4s
        if dur > 15 and abs(pos - self._last_save_pos) >= 4.0 and pos > 2.0:
            self._last_save_pos = pos
            if self.on_position_save:
                finished = pos >= (dur - 25.0) or pos >= (dur * 0.92)
                self.on_position_save(self._title, pos, dur, finished)

        # Up Next card in last 25 seconds
        if self._has_next_ep and dur > 60 and not self._next_dismissed and pos >= (dur - 25.0):
            if not self.next_card.get_visible():
                self.next_card.set_visible(True)

    def _on_mpv_eof(self):
        if self._cast_mode:
            return
        if self.on_position_save and self._duration > 0:
            self.on_position_save(self._title, 0.0, self._duration, True)
        if self._has_next_ep and self.on_next_ep and not self._next_dismissed:
            self._start_next_countdown()
        elif self.on_eof_reached:
            self.on_eof_reached()

    def _on_mpv_error(self, msg: str):
        self.spinner.set_spinning(False)
        self.status_lbl.set_label(msg)
        self.center_status.set_visible(True)
        self._show_osd(auto_hide=False)

    # =========================================================================
    # Track Popover & UI Event Handlers
    # =========================================================================
    def _populate_tracks_popover(self, tracks: dict):
        child = self.tracks_pop_box.get_first_child()
        while child:
            nxt = child.get_next_sibling()
            self.tracks_pop_box.remove(child)
            child = nxt

        # Audio Tracks
        aud_hdr = Gtk.Label(label="Audio Track")
        aud_hdr.add_css_class("heading")
        aud_hdr.set_halign(Gtk.Align.START)
        self.tracks_pop_box.append(aud_hdr)

        for a in tracks.get("audio", []):
            btn = Gtk.Button(label=f"{'✓ ' if a['selected'] else '   '}{a['title']}")
            btn.add_css_class("flat")
            btn.set_halign(Gtk.Align.FILL)
            btn.connect("clicked", lambda b, aid=a["id"]: self._select_audio(aid))
            self.tracks_pop_box.append(btn)

        # Fallback Sub/Dub mode switch button (re-resolves stream if separate sources)
        switch_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        b_sub = Gtk.Button(label="Load SUB Source")
        b_sub.add_css_class("flat")
        b_sub.connect("clicked", lambda b: self._request_mode("sub"))
        b_dub = Gtk.Button(label="Load DUB Source")
        b_dub.add_css_class("flat")
        b_dub.connect("clicked", lambda b: self._request_mode("dub"))
        switch_row.append(b_sub)
        switch_row.append(b_dub)
        self.tracks_pop_box.append(switch_row)

        # Subtitles
        sub_hdr = Gtk.Label(label="Subtitles")
        sub_hdr.add_css_class("heading")
        sub_hdr.set_halign(Gtk.Align.START)
        sub_hdr.set_margin_top(6)
        self.tracks_pop_box.append(sub_hdr)

        off_btn = Gtk.Button(label="Off / Disabled")
        off_btn.add_css_class("flat")
        off_btn.connect("clicked", lambda b: self._select_sub("no"))
        self.tracks_pop_box.append(off_btn)

        for s in tracks.get("sub", [])[:8]:
            btn = Gtk.Button(label=f"{'✓ ' if s['selected'] else '   '}{s['title']}")
            btn.add_css_class("flat")
            btn.connect("clicked", lambda b, sid=s["id"]: self._select_sub(sid))
            self.tracks_pop_box.append(btn)

        # Speed
        spd_hdr = Gtk.Label(label="Playback Speed")
        spd_hdr.add_css_class("heading")
        spd_hdr.set_halign(Gtk.Align.START)
        spd_hdr.set_margin_top(6)
        self.tracks_pop_box.append(spd_hdr)

        spd_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        for sp in (0.75, 1.0, 1.25, 1.5, 2.0):
            sb = Gtk.Button(label=f"{sp}x")
            sb.add_css_class("flat")
            sb.connect("clicked", lambda b, val=sp: self.canvas.set_speed(val))
            spd_row.append(sb)
        self.tracks_pop_box.append(spd_row)

    def _select_audio(self, aid):
        self.canvas.set_audio_track(aid)
        self.tracks_popover.popdown()
        tracks = self.canvas.get_tracks()
        self._populate_tracks_popover(tracks)

    def _select_sub(self, sid):
        self.canvas.set_sub_track(sid)
        self.tracks_popover.popdown()

    def _request_mode(self, mode):
        self.tracks_popover.popdown()
        if self.on_mode_change:
            self.on_mode_change(mode, self._position)

    def _on_seek_changed(self, _scale, _scroll_type, val):
        self._is_seeking = True
        self.canvas.seek(val, relative=False)
        self.pos_lbl.set_label(format_seconds(val))
        GLib.timeout_add(250, self._clear_seeking)
        self._schedule_osd_hide()
        return False

    def _clear_seeking(self):
        self._is_seeking = False
        return False

    def _on_volume_changed(self, scale):
        self.canvas.set_volume(scale.get_value())

    def _on_mute_clicked(self, btn):
        muted = not self.canvas.get_mute()
        self.canvas.set_mute(muted)
        btn.set_icon_name("audio-volume-muted-symbolic" if muted else "audio-volume-high-symbolic")

    def _on_skip_clicked(self, btn):
        target = getattr(btn, "_target", None)
        if target:
            self.canvas.seek(target, relative=False)
            btn.set_visible(False)

    def _on_play_next_clicked(self, _btn):
        self._cancel_timers()
        self.next_card.set_visible(False)
        if self.on_next_ep:
            self.on_next_ep()

    def _dismiss_next_card(self, _btn=None):
        self._cancel_timers()
        self._next_dismissed = True
        self.next_card.set_visible(False)

    def _start_next_countdown(self):
        if self._next_timer_id:
            return
        self._next_countdown = 5
        self.next_card.set_visible(True)
        self.next_play_btn.set_label(f"Play Next ({self._next_countdown}s)")

        def _tick():
            self._next_countdown -= 1
            if self._next_countdown <= 0:
                self._next_timer_id = 0
                self.next_card.set_visible(False)
                if self.on_next_ep:
                    self.on_next_ep()
                return False
            self.next_play_btn.set_label(f"Play Next ({self._next_countdown}s)")
            return True

        self._next_timer_id = GLib.timeout_add(1000, _tick)

    def _handle_back(self, _btn=None):
        pos = self._position
        dur = self._duration
        if not self._cast_mode and pos > 2.0 and dur > 15.0 and self.on_position_save:
            self.on_position_save(self._title, pos, dur, pos >= (dur - 25.0))
        self.stop_local()
        if self.on_back:
            self.on_back()

    def _handle_cast_handoff(self, _btn=None):
        pos = self._position
        if self.on_cast_handoff:
            self.on_cast_handoff(pos)

    def _on_switch_to_local_clicked(self, _btn=None):
        if self.on_cast_handoff:
            # Reuse callback or dedicated local handoff
            self.on_cast_handoff(-1.0)

    def _toggle_fullscreen(self):
        self._is_fullscreen = not self._is_fullscreen
        self.fs_btn.set_icon_name(
            "view-restore-symbolic" if self._is_fullscreen else "view-fullscreen-symbolic"
        )
        if self.on_fullscreen_toggle:
            self.on_fullscreen_toggle(self._is_fullscreen)

    def _on_canvas_clicked(self, _gesture, n_press, _x, _y):
        self.grab_focus()
        if n_press == 2:
            self._toggle_fullscreen()
        elif n_press == 1:
            self.canvas.toggle_pause()
            self._show_osd()

    def _on_mouse_motion(self, _ctrl, _x, _y):
        self._show_osd()

    def _set_popover_open(self, open_flag: bool):
        self._popover_open = open_flag
        if open_flag:
            self._show_osd(auto_hide=False)
        else:
            self._schedule_osd_hide()

    def _show_osd(self, auto_hide: bool = True):
        self.top_bar.set_visible(True)
        self.bottom_bar.set_visible(True)
        if auto_hide and not self._paused and not self._popover_open:
            self._schedule_osd_hide()

    def _schedule_osd_hide(self):
        if self._hide_timer_id:
            GLib.source_remove(self._hide_timer_id)
            self._hide_timer_id = 0

        def _hide():
            self._hide_timer_id = 0
            if not self._paused and not self._popover_open and not self._cast_mode:
                self.top_bar.set_visible(False)
                self.bottom_bar.set_visible(False)
            return False

        self._hide_timer_id = GLib.timeout_add(3000, _hide)

    def _cancel_timers(self):
        if self._hide_timer_id:
            GLib.source_remove(self._hide_timer_id)
            self._hide_timer_id = 0
        if self._next_timer_id:
            GLib.source_remove(self._next_timer_id)
            self._next_timer_id = 0
        if self._cast_poll_id:
            GLib.source_remove(self._cast_poll_id)
            self._cast_poll_id = 0

    def _on_key_pressed(self, _ctrl, keyval, _keycode, _state):
        if self._cast_mode:
            if keyval in (Gdk.KEY_space, Gdk.KEY_k, Gdk.KEY_K):
                self._send_cast("pause")
                return True
            if keyval in (Gdk.KEY_Left, Gdk.KEY_j, Gdk.KEY_J):
                self._send_cast("seek_back")
                return True
            if keyval in (Gdk.KEY_Right, Gdk.KEY_l, Gdk.KEY_L):
                self._send_cast("seek_fwd")
                return True
            if keyval == Gdk.KEY_Up:
                self._send_cast("vol_up")
                return True
            if keyval == Gdk.KEY_Down:
                self._send_cast("vol_down")
                return True
            if keyval in (Gdk.KEY_m, Gdk.KEY_M):
                self._send_cast("mute")
                return True
            if keyval == Gdk.KEY_Escape:
                self._handle_back()
                return True
            return False

        self._show_osd()
        if keyval in (Gdk.KEY_space, Gdk.KEY_k, Gdk.KEY_K):
            self.canvas.toggle_pause()
            return True
        if keyval in (Gdk.KEY_Left, Gdk.KEY_j, Gdk.KEY_J):
            self.canvas.seek(-10, relative=True)
            return True
        if keyval in (Gdk.KEY_Right, Gdk.KEY_l, Gdk.KEY_L):
            self.canvas.seek(10, relative=True)
            return True
        if keyval == Gdk.KEY_Up:
            v = min(130, self.vol_adj.get_value() + 5)
            self.vol_adj.set_value(v)
            return True
        if keyval == Gdk.KEY_Down:
            v = max(0, self.vol_adj.get_value() - 5)
            self.vol_adj.set_value(v)
            return True
        if keyval in (Gdk.KEY_f, Gdk.KEY_F):
            self._toggle_fullscreen()
            return True
        if keyval in (Gdk.KEY_m, Gdk.KEY_M):
            self._on_mute_clicked(self.mute_btn)
            return True
        if keyval in (Gdk.KEY_s, Gdk.KEY_S) and self.skip_btn.get_visible():
            self._on_skip_clicked(self.skip_btn)
            return True
        if keyval in (Gdk.KEY_n, Gdk.KEY_N) and self._has_next_ep:
            self._on_play_next_clicked(None)
            return True
        if keyval == Gdk.KEY_Escape:
            if self._is_fullscreen:
                self._toggle_fullscreen()
            else:
                self._handle_back()
            return True
        return False
