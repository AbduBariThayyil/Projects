"""
Netflix-style Anime Browser, Catalog Rails, Watchlist, and Episode Detail View
for OmniView GTK 4 / Libadwaita.
"""
import threading
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("Adw", "1")
gi.require_version("GLib", "2.0")
gi.require_version("Pango", "1.0")

from gi.repository import Gtk, Adw, GLib, Pango
import anicast_engine
from image_cache import load_texture_async


def _clear_box(container):
    child = container.get_first_child()
    while child:
        nxt = child.get_next_sibling()
        container.remove(child)
        child = nxt


class AnimeNetflixView(Gtk.Stack):
    """Substack for Anime Home (Billboard + Rails), Search Grid, and Series Detail."""

    def __init__(self, win):
        super().__init__()
        self.win = win
        self.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self.set_transition_duration(160)

        self.current_anime = None
        self.current_seasons = []
        self.current_season_num = 1
        self.current_episodes = []
        self._catalog_data = None
        self._active_genre = "All"

        self.home_page = self._build_home_page()
        self.add_named(self.home_page, "anime_home")

        self.search_page = self._build_search_page()
        self.add_named(self.search_page, "anime_search")

        self.episodes_page = self._build_details_page()
        self.add_named(self.episodes_page, "anime_episodes")

        self.set_visible_child_name("anime_home")

        # Populate immediately from cache (or fetch async)
        self.load_home_async()

    # =========================================================================
    # HOME PAGE (Billboard, Continue Watching, My List, Netflix Rails)
    # =========================================================================
    def _build_home_page(self):
        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)

        clamp = Adw.Clamp()
        clamp.set_maximum_size(1240)
        clamp.set_tightening_threshold(900)

        self.home_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        self.home_box.set_margin_top(12)
        self.home_box.set_margin_bottom(28)
        self.home_box.set_margin_start(18)
        self.home_box.set_margin_end(18)

        # Top Search + Quick Genre Filter Bar
        top_controls = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        self.search_entry = Gtk.SearchEntry()
        self.search_entry.set_placeholder_text("Search any anime (sub or dub)...")
        self.search_entry.set_hexpand(True)
        self.search_entry.connect("activate", self._on_search_activated)
        top_controls.append(self.search_entry)

        refresh_btn = Gtk.Button(icon_name="view-refresh-symbolic")
        refresh_btn.set_tooltip_text("Refresh Catalog")
        refresh_btn.connect("clicked", lambda b: self.load_home_async(force=True))
        top_controls.append(refresh_btn)
        self.home_box.append(top_controls)

        # Genre chips bar
        chip_scroll = Gtk.ScrolledWindow()
        chip_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.NEVER)
        self.genre_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        for g in ("All", "Action", "Fantasy", "Adventure", "Comedy", "Drama", "Sci-Fi", "My List"):
            btn = Gtk.ToggleButton(label=g)
            btn.add_css_class("pill")
            if g == "All":
                btn.set_active(True)
                btn.add_css_class("suggested-action")
            btn.connect("clicked", self._on_genre_chip_clicked, g)
            self.genre_box.append(btn)
        chip_scroll.set_child(self.genre_box)
        self.home_box.append(chip_scroll)

        # Spotlight Billboard Container
        self.billboard_container = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.home_box.append(self.billboard_container)

        # Continue Watching Container
        self.continue_container = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.home_box.append(self.continue_container)

        # Dynamic Catalog Rails Container
        self.rails_container = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=20)
        self.home_box.append(self.rails_container)

        clamp.set_child(self.home_box)
        scrolled.set_child(clamp)
        return scrolled

    def _on_genre_chip_clicked(self, clicked_btn, genre: str):
        self._active_genre = genre
        child = self.genre_box.get_first_child()
        while child:
            if isinstance(child, Gtk.ToggleButton):
                is_me = (child is clicked_btn)
                child.handler_block_by_func(self._on_genre_chip_clicked)
                child.set_active(is_me)
                if is_me:
                    child.add_css_class("suggested-action")
                else:
                    child.remove_css_class("suggested-action")
                child.handler_unblock_by_func(self._on_genre_chip_clicked)
            child = child.get_next_sibling()

        if genre == "My List":
            wl = anicast_engine.load_watchlist()
            self._render_search_grid("My List (Watchlist)", wl)
            return
        if genre == "All":
            self.set_visible_child_name("anime_home")
            self.win.back_btn.set_visible(False)
            if self._catalog_data:
                self._render_rails(self._catalog_data)
            return

        # Filter catalog items by genre or search AniList
        items = []
        seen = set()
        if self._catalog_data:
            for row in self._catalog_data.get("rows", []):
                for it in row.get("items", []):
                    if genre in (it.get("genres") or []):
                        k = it.get("anilist_id") or it.get("title")
                        if k not in seen:
                            seen.add(k)
                            items.append(it)
        if items:
            self._render_search_grid(f"{genre} Anime", items)
        else:
            self._run_search(genre)

    def load_home_async(self, force: bool = False):
        self.refresh_continue_watching()

        if not force:
            cached = anicast_engine.anilist_client._read_json(
                anicast_engine.anilist_client.CATALOG_CACHE_FILE
            )
            if cached and cached.get("rows"):
                self._apply_catalog(cached)

        def _worker():
            cat = anicast_engine.get_netflix_catalog(
                force_refresh=force,
                on_refresh=lambda fresh: GLib.idle_add(self._apply_catalog, fresh),
            )
            GLib.idle_add(self._apply_catalog, cat)

        threading.Thread(target=_worker, daemon=True).start()

    def _apply_catalog(self, catalog: dict):
        if not catalog:
            return
        self._catalog_data = catalog
        self._render_spotlight(catalog.get("spotlight"))
        self._render_rails(catalog)

    def _render_spotlight(self, item: dict):
        _clear_box(self.billboard_container)
        if not item:
            return

        card = Gtk.Overlay()
        card.add_css_class("netflix-billboard")
        card.set_overflow(Gtk.Overflow.HIDDEN)
        card.set_size_request(-1, 250)

        bg_pic = Gtk.Picture()
        bg_pic.set_content_fit(Gtk.ContentFit.COVER)
        bg_pic.set_size_request(-1, 250)
        bg_pic.set_can_shrink(True)
        card.set_child(bg_pic)

        banner_url = item.get("banner") or item.get("poster")
        if banner_url:
            load_texture_async(banner_url, lambda tex: bg_pic.set_paintable(tex))

        scrim = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        scrim.add_css_class("billboard-scrim")
        scrim.set_vexpand(True)

        badges = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        b1 = Gtk.Label(label="FEATURED")
        b1.add_css_class("badge-anime")
        badges.append(b1)
        if item.get("score"):
            b2 = Gtk.Label(label=f"★ {item['score']}%")
            b2.add_css_class("badge-watched")
            badges.append(b2)
        if item.get("year"):
            b3 = Gtk.Label(label=str(item["year"]))
            b3.add_css_class("hero-time")
            badges.append(b3)
        if item.get("episodes_count"):
            b4 = Gtk.Label(label=f"{item['episodes_count']} eps")
            b4.add_css_class("hero-time")
            badges.append(b4)
        scrim.append(badges)

        t_lbl = Gtk.Label(label=item.get("title", ""))
        t_lbl.add_css_class("billboard-title")
        t_lbl.set_halign(Gtk.Align.START)
        t_lbl.set_wrap(True)
        t_lbl.set_lines(2)
        t_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        scrim.append(t_lbl)

        genres_str = " • ".join((item.get("genres") or [])[:4])
        if genres_str:
            g_lbl = Gtk.Label(label=genres_str)
            g_lbl.add_css_class("hero-subtitle")
            g_lbl.set_halign(Gtk.Align.START)
            scrim.append(g_lbl)

        desc = item.get("description") or ""
        if desc:
            d_lbl = Gtk.Label(label=desc)
            d_lbl.add_css_class("billboard-desc")
            d_lbl.set_halign(Gtk.Align.START)
            d_lbl.set_max_width_chars(70)
            d_lbl.set_wrap(True)
            d_lbl.set_lines(3)
            d_lbl.set_ellipsize(Pango.EllipsizeMode.END)
            scrim.append(d_lbl)

        btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        btn_row.set_margin_top(6)

        play_btn = Gtk.Button()
        play_btn.add_css_class("btn-netflix-play")
        p_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        p_box.append(Gtk.Image.new_from_icon_name("media-playback-start-symbolic"))
        p_box.append(Gtk.Label(label="Play"))
        play_btn.set_child(p_box)
        play_btn.connect("clicked", lambda b, it=item: self._quick_play_anime(it, force_local=True))
        btn_row.append(play_btn)

        info_btn = Gtk.Button(label="Episodes & Info")
        info_btn.add_css_class("pill")
        info_btn.connect("clicked", lambda b, it=item: self.open_anime_details(it))
        btn_row.append(info_btn)

        in_wl = anicast_engine.is_in_watchlist(item)
        wl_btn = Gtk.Button(label="✓ In My List" if in_wl else "+ My List")
        wl_btn.add_css_class("pill")
        wl_btn.connect("clicked", lambda b, it=item, wb=wl_btn: self._on_toggle_watchlist(it, wb))
        btn_row.append(wl_btn)

        scrim.append(btn_row)
        card.add_overlay(scrim)
        self.billboard_container.append(card)

    def refresh_continue_watching(self):
        _clear_box(self.continue_container)
        data = anicast_engine.load_resume_state()
        if not data:
            self.continue_container.set_visible(False)
            return

        items = sorted(data.values(), key=lambda x: x.get("updated_at", 0), reverse=True)
        # Filter out completed movies or duplicate entries, keep recent 8 anime
        if not items:
            self.continue_container.set_visible(False)
            return

        self.continue_container.set_visible(True)
        hdr = Gtk.Label(label="Continue Watching")
        hdr.add_css_class("rail-title")
        hdr.set_halign(Gtk.Align.START)
        self.continue_container.append(hdr)

        h_scroll = Gtk.ScrolledWindow()
        h_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.NEVER)
        row_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)

        for entry in items[:8]:
            title = entry.get("title", "")
            pos = float(entry.get("position", 0.0))
            dur = float(entry.get("duration", 0.0))
            fin = bool(entry.get("finished", False))
            base, season, ep = anicast_engine.parse_anime_title(title)

            c = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
            c.add_css_class("netflix-card")
            c.set_size_request(230, -1)

            inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
            inner.set_margin_top(10)
            inner.set_margin_bottom(10)
            inner.set_margin_start(12)
            inner.set_margin_end(12)

            t_lbl = Gtk.Label(label=base)
            t_lbl.add_css_class("heading")
            t_lbl.set_halign(Gtk.Align.START)
            t_lbl.set_ellipsize(Pango.EllipsizeMode.END)
            inner.append(t_lbl)

            next_num = ep + 1 if fin else ep
            sub_txt = f"S{season} E{next_num} • Next Episode" if fin else f"S{season} E{ep} • {anicast_engine.format_time(pos)}"
            s_lbl = Gtk.Label(label=sub_txt)
            s_lbl.add_css_class("hero-time")
            s_lbl.set_halign(Gtk.Align.START)
            inner.append(s_lbl)

            if dur > 0:
                pb = Gtk.ProgressBar()
                pb.set_fraction(1.0 if fin else min(1.0, max(0.02, pos / dur)))
                inner.append(pb)

            act = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
            act.set_margin_top(4)
            p_btn = Gtk.Button(label="▶ Resume" if not fin else "▶ Next Ep")
            p_btn.add_css_class("btn-play")
            p_btn.set_hexpand(True)
            p_btn.connect("clicked", lambda b, en=entry: self._resume_history_entry(en, force_local=True))
            act.append(p_btn)

            c_btn = Gtk.Button(icon_name="tv-symbolic")
            c_btn.add_css_class("btn-cast")
            c_btn.set_tooltip_text("Cast to TV")
            c_btn.connect("clicked", lambda b, en=entry: self._resume_history_entry(en, force_local=False))
            act.append(c_btn)
            inner.append(act)

            c.append(inner)
            row_box.append(c)

        h_scroll.set_child(row_box)
        self.continue_container.append(h_scroll)

    def _render_rails(self, catalog: dict):
        _clear_box(self.rails_container)

        # Watchlist rail first if non-empty
        wl = anicast_engine.load_watchlist()
        if wl:
            self.rails_container.append(self._build_rail("My List", wl))

        for section in catalog.get("rows", []):
            items = section.get("items", [])
            if items:
                self.rails_container.append(self._build_rail(section["title"], items))

    def _build_rail(self, title: str, items: list):
        sec = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        hdr = Gtk.Label(label=title)
        hdr.add_css_class("rail-title")
        hdr.set_halign(Gtk.Align.START)
        sec.append(hdr)

        h_scroll = Gtk.ScrolledWindow()
        h_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.NEVER)
        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=12)
        row.set_margin_bottom(6)

        for item in items:
            row.append(self._create_poster_card(item))

        h_scroll.set_child(row)
        sec.append(h_scroll)
        return sec

    def _create_poster_card(self, anime: dict):
        card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        card.add_css_class("netflix-card")
        card.set_overflow(Gtk.Overflow.HIDDEN)
        card.set_size_request(152, 265)

        ov = Gtk.Overlay()
        pic = Gtk.Picture()
        pic.set_size_request(150, 210)
        pic.set_content_fit(Gtk.ContentFit.COVER)
        pic.add_css_class("poster-img")
        ov.set_child(pic)

        if anime.get("poster"):
            load_texture_async(anime["poster"], lambda tex: pic.set_paintable(tex))

        if anime.get("score"):
            badge = Gtk.Label(label=f"★ {anime['score']}%")
            badge.add_css_class("score-pill")
            badge.set_halign(Gtk.Align.END)
            badge.set_valign(Gtk.Align.START)
            ov.add_overlay(badge)

        card.append(ov)

        t_lbl = Gtk.Label(label=anime.get("title", "Anime"))
        t_lbl.add_css_class("netflix-card-title")
        t_lbl.set_halign(Gtk.Align.START)
        t_lbl.set_max_width_chars(18)
        t_lbl.set_lines(1)
        t_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        card.append(t_lbl)

        meta_parts = []
        if anime.get("year"):
            meta_parts.append(str(anime["year"]))
        if anime.get("episodes_count"):
            meta_parts.append(f"{anime['episodes_count']} ep")
        m_lbl = Gtk.Label(label=" • ".join(meta_parts) or "Anime")
        m_lbl.add_css_class("netflix-card-meta")
        m_lbl.set_halign(Gtk.Align.START)
        card.append(m_lbl)

        gesture = Gtk.GestureClick.new()
        gesture.connect("released", lambda g, n, x, y, a=anime: self.open_anime_details(a))
        card.add_controller(gesture)
        return card

    # =========================================================================
    # SEARCH PAGE
    # =========================================================================
    def _build_search_page(self):
        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)

        clamp = Adw.Clamp()
        clamp.set_maximum_size(1180)
        clamp.set_tightening_threshold(800)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        box.set_margin_top(14)
        box.set_margin_bottom(24)
        box.set_margin_start(18)
        box.set_margin_end(18)

        self.search_header_lbl = Gtk.Label(label="Search Results")
        self.search_header_lbl.add_css_class("title-2")
        self.search_header_lbl.set_halign(Gtk.Align.START)
        box.append(self.search_header_lbl)

        self.search_flowbox = Gtk.FlowBox()
        self.search_flowbox.set_valign(Gtk.Align.START)
        self.search_flowbox.set_max_children_per_line(7)
        self.search_flowbox.set_min_children_per_line(2)
        self.search_flowbox.set_selection_mode(Gtk.SelectionMode.NONE)
        self.search_flowbox.set_column_spacing(12)
        self.search_flowbox.set_row_spacing(14)
        box.append(self.search_flowbox)

        clamp.set_child(box)
        scrolled.set_child(clamp)
        return scrolled

    def _on_search_activated(self, entry):
        q = entry.get_text().strip()
        if q:
            self._run_search(q)

    def _run_search(self, q: str):
        self.search_header_lbl.set_label(f"Searching for '{q}'...")
        self.set_visible_child_name("anime_search")
        self.win.back_btn.set_visible(True)

        _clear_box(self.search_flowbox)
        sp = Gtk.Spinner()
        sp.set_size_request(44, 44)
        sp.start()
        self.search_flowbox.append(sp)

        def _worker():
            # Query Miruro (fast multi-provider) and merge AniList fallback if needed
            res = anicast_engine.search_anime(q)
            if not res:
                res = anicast_engine.anilist_client.search_anilist(q)
            GLib.idle_add(self._render_search_grid, f"Results for '{q}'", res)

        threading.Thread(target=_worker, daemon=True).start()

    def _render_search_grid(self, heading: str, results: list):
        self.set_visible_child_name("anime_search")
        self.win.back_btn.set_visible(True)
        _clear_box(self.search_flowbox)
        self.search_header_lbl.set_label(f"{heading} ({len(results)})")

        if not results:
            lbl = Gtk.Label(label="No matching anime found.")
            lbl.set_margin_top(40)
            self.search_flowbox.append(lbl)
            return

        for item in results:
            self.search_flowbox.append(self._create_poster_card(item))

    # =========================================================================
    # SERIES DETAIL & EPISODES PAGE
    # =========================================================================
    def _build_details_page(self):
        scrolled = Gtk.ScrolledWindow()
        scrolled.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)

        clamp = Adw.Clamp()
        clamp.set_maximum_size(1040)
        clamp.set_tightening_threshold(780)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        box.set_margin_top(14)
        box.set_margin_bottom(28)
        box.set_margin_start(18)
        box.set_margin_end(18)

        self.detail_header_bin = Adw.Bin()
        box.append(self.detail_header_bin)

        # Seasons bar
        self.season_scroll = Gtk.ScrolledWindow()
        self.season_scroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.NEVER)
        self.season_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.season_scroll.set_child(self.season_box)
        box.append(self.season_scroll)

        # Download banner
        self.dl_banner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.dl_banner.add_css_class("download-banner")
        self.dl_banner.set_visible(False)

        dl_top = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        self.dl_status_lbl = Gtk.Label(label="Downloading Season...")
        self.dl_status_lbl.set_halign(Gtk.Align.START)
        self.dl_status_lbl.set_hexpand(True)
        dl_top.append(self.dl_status_lbl)

        cancel_btn = Gtk.Button(label="Cancel")
        cancel_btn.add_css_class("destructive-action")
        cancel_btn.connect("clicked", lambda b: self.win.download_mgr.cancel())
        dl_top.append(cancel_btn)
        self.dl_banner.append(dl_top)

        self.dl_progress = Gtk.ProgressBar()
        self.dl_progress.set_show_text(True)
        self.dl_banner.append(self.dl_progress)
        box.append(self.dl_banner)

        # Episode list header & container
        self.ep_section_lbl = Gtk.Label(label="Episodes")
        self.ep_section_lbl.add_css_class("rail-title")
        self.ep_section_lbl.set_halign(Gtk.Align.START)
        box.append(self.ep_section_lbl)

        self.episodes_list_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        box.append(self.episodes_list_box)

        clamp.set_child(box)
        scrolled.set_child(clamp)
        return scrolled

    def open_anime_details(self, anime: dict):
        self.current_anime = dict(anime)
        self.set_visible_child_name("anime_episodes")
        self.win.back_btn.set_visible(True)
        self._render_detail_header(self.current_anime)

        _clear_box(self.episodes_list_box)
        _clear_box(self.season_box)
        sp = Gtk.Spinner()
        sp.set_size_request(36, 36)
        sp.start()
        self.episodes_list_box.append(sp)

        def _fetch():
            # Enrich from AniList if ID present, and resolve Miruro/HiAnime playable slug
            aid = anime.get("anilist_id")
            enriched = dict(anime)
            if aid:
                det = anicast_engine.get_anime_details(aid)
                if det:
                    for k, v in det.items():
                        if v and not enriched.get(k):
                            enriched[k] = v
                    enriched["relations"] = det.get("relations") or []
                    enriched["description"] = det.get("description") or enriched.get("description") or ""
                    enriched["studios"] = det.get("studios") or []

            playable = anicast_engine.ensure_playable_anime(enriched)
            slug = playable.get("miruro_id") or playable.get("slug") or playable.get("id")
            eps = anicast_engine.get_episodes(slug) if slug else []
            seasons = anicast_engine.get_related_seasons(slug, anilist_id=aid)
            _, s_num, _ = anicast_engine.parse_anime_title(playable.get("title", ""))
            if seasons and aid:
                matched_s = next((s for s in seasons if s.get("anilist_id") == aid), None)
                if matched_s:
                    s_num = matched_s.get("season", s_num)

            def _ui():
                self.current_anime = playable
                self._render_detail_header(playable)
                self._display_episodes(eps, seasons, s_num)
                return False

            GLib.idle_add(_ui)

        threading.Thread(target=_fetch, daemon=True).start()

    def _render_detail_header(self, anime: dict):
        card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=18)
        card.add_css_class("hero-card")

        poster = Gtk.Picture()
        poster.set_size_request(130, 185)
        poster.set_content_fit(Gtk.ContentFit.COVER)
        poster.add_css_class("poster-img")
        card.append(poster)
        if anime.get("poster"):
            load_texture_async(anime["poster"], lambda tex: poster.set_paintable(tex))

        info = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        info.set_hexpand(True)

        t_lbl = Gtk.Label(label=anime.get("title", "Anime"))
        t_lbl.add_css_class("title-2")
        t_lbl.set_halign(Gtk.Align.START)
        t_lbl.set_wrap(True)
        info.append(t_lbl)

        meta = []
        if anime.get("score"):
            meta.append(f"★ {anime['score']}%")
        if anime.get("year"):
            meta.append(str(anime["year"]))
        if anime.get("studios"):
            meta.append(anime["studios"][0])
        if anime.get("genres"):
            meta.append(" • ".join(anime["genres"][:3]))
        if meta:
            m_lbl = Gtk.Label(label="  •  ".join(meta))
            m_lbl.add_css_class("hero-subtitle")
            m_lbl.set_halign(Gtk.Align.START)
            m_lbl.set_wrap(True)
            info.append(m_lbl)

        desc = anime.get("description") or ""
        if desc:
            d_lbl = Gtk.Label(label=desc)
            d_lbl.add_css_class("billboard-desc")
            d_lbl.set_halign(Gtk.Align.START)
            d_lbl.set_wrap(True)
            d_lbl.set_lines(4)
            d_lbl.set_ellipsize(Pango.EllipsizeMode.END)
            info.append(d_lbl)

        acts = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=10)
        acts.set_margin_top(6)

        play_btn = Gtk.Button()
        play_btn.add_css_class("btn-netflix-play")
        pb = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        pb.append(Gtk.Image.new_from_icon_name("media-playback-start-symbolic"))
        pb.append(Gtk.Label(label="Play"))
        play_btn.set_child(pb)
        play_btn.connect("clicked", lambda b: self._play_first_or_resumed(force_local=True))
        acts.append(play_btn)

        cast_btn = Gtk.Button()
        cast_btn.add_css_class("pill")
        cb = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        cb.append(Gtk.Image.new_from_icon_name("tv-symbolic"))
        cb.append(Gtk.Label(label="Cast to TV"))
        cast_btn.set_child(cb)
        cast_btn.connect("clicked", lambda b: self._play_first_or_resumed(force_local=False))
        acts.append(cast_btn)

        in_wl = anicast_engine.is_in_watchlist(anime)
        wl_btn = Gtk.Button(label="✓ In My List" if in_wl else "+ My List")
        wl_btn.add_css_class("pill")
        wl_btn.connect("clicked", lambda b, it=anime, wb=wl_btn: self._on_toggle_watchlist(it, wb))
        acts.append(wl_btn)

        dl_btn = Gtk.Button(icon_name="folder-download-symbolic")
        dl_btn.add_css_class("pill")
        dl_btn.set_tooltip_text("Download Season")
        dl_btn.connect("clicked", self._on_download_season)
        acts.append(dl_btn)

        info.append(acts)
        card.append(info)
        self.detail_header_bin.set_child(card)

    def _display_episodes(self, episodes, seasons, current_season_num):
        self.current_episodes = episodes
        self.current_seasons = seasons
        self.current_season_num = current_season_num

        _clear_box(self.season_box)
        if seasons and len(seasons) > 1:
            lbl = Gtk.Label(label="Related / Seasons:")
            lbl.add_css_class("heading")
            self.season_box.append(lbl)
            for s in seasons:
                s_title = s.get("title") or f"Season {s['season']}"
                if len(s_title) > 26:
                    s_title = s_title[:24] + "…"
                s_btn = Gtk.Button(label=s_title)
                s_btn.add_css_class("pill")
                is_cur = (
                    (s.get("anilist_id") and s["anilist_id"] == self.current_anime.get("anilist_id"))
                    or (s.get("season") == current_season_num and not s.get("anilist_id"))
                )
                if is_cur:
                    s_btn.add_css_class("suggested-action")
                s_btn.connect("clicked", lambda b, s_info=s: self._on_season_clicked(s_info))
                self.season_box.append(s_btn)

        _clear_box(self.episodes_list_box)
        self.ep_section_lbl.set_label(f"Episodes ({len(episodes)})")

        if not episodes:
            empty = Gtk.Label(label="No playable episodes found for this entry yet.")
            empty.set_margin_top(20)
            self.episodes_list_box.append(empty)
            return

        resume_data = anicast_engine.load_resume_state()
        base_anime, _, _ = anicast_engine.parse_anime_title(self.current_anime.get("title", ""))

        for ep in episodes:
            ep_num = ep["number"]
            full_title = (
                f"{base_anime} Season {current_season_num} Episode {ep_num}"
                if current_season_num > 1
                else f"{base_anime} Episode {ep_num}"
            )
            res_item = next(
                (v for k, v in resume_data.items() if k.strip().lower() == full_title.strip().lower()), None
            )
            self.episodes_list_box.append(self._build_episode_card(ep, res_item))

    def _build_episode_card(self, ep: dict, resume_item: dict):
        card = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        card.add_css_class("ep-grid-card")

        thumb_url = ep.get("image") or self.current_anime.get("banner") or self.current_anime.get("poster")
        thumb = Gtk.Picture()
        thumb.set_size_request(156, 88)
        thumb.set_content_fit(Gtk.ContentFit.COVER)
        thumb.add_css_class("poster-img")
        if thumb_url:
            load_texture_async(thumb_url, lambda tex: thumb.set_paintable(tex))

        ov = Gtk.Overlay()
        ov.set_child(thumb)
        play_ico = Gtk.Image.new_from_icon_name("media-playback-start-symbolic")
        play_ico.add_css_class("score-pill")
        play_ico.set_halign(Gtk.Align.START)
        play_ico.set_valign(Gtk.Align.END)
        ov.add_overlay(play_ico)
        card.append(ov)

        mid = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        mid.set_hexpand(True)
        mid.set_valign(Gtk.Align.CENTER)

        top_line = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        title_txt = ep.get("title") or f"Episode {ep['number']}"
        ep_lbl = Gtk.Label(label=f"E{ep['number']}  •  {title_txt}")
        ep_lbl.add_css_class("heading")
        ep_lbl.set_halign(Gtk.Align.START)
        ep_lbl.set_ellipsize(Pango.EllipsizeMode.END)
        top_line.append(ep_lbl)

        if ep.get("filler"):
            fb = Gtk.Label(label="Filler")
            fb.add_css_class("badge-movie")
            top_line.append(fb)

        if resume_item:
            if resume_item.get("finished"):
                wb = Gtk.Label(label="Watched ✓")
                wb.add_css_class("badge-watched")
                top_line.append(wb)
            elif float(resume_item.get("position", 0.0)) > 5.0:
                pb = Gtk.Label(label=f"Paused {anicast_engine.format_time(float(resume_item['position']))}")
                pb.add_css_class("badge-progress")
                top_line.append(pb)

        mid.append(top_line)

        if ep.get("description"):
            d_lbl = Gtk.Label(label=ep["description"])
            d_lbl.add_css_class("hero-time")
            d_lbl.set_halign(Gtk.Align.START)
            d_lbl.set_wrap(True)
            d_lbl.set_lines(2)
            d_lbl.set_ellipsize(Pango.EllipsizeMode.END)
            mid.append(d_lbl)

        if resume_item and not resume_item.get("finished") and float(resume_item.get("duration", 0.0)) > 0:
            prog = Gtk.ProgressBar()
            frac = min(1.0, max(0.03, float(resume_item["position"]) / float(resume_item["duration"])))
            prog.set_fraction(frac)
            mid.append(prog)

        card.append(mid)

        # Action buttons
        btns = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        btns.set_valign(Gtk.Align.CENTER)

        p_btn = Gtk.Button(icon_name="media-playback-start-symbolic")
        p_btn.add_css_class("btn-play")
        p_btn.set_tooltip_text("Play in App")
        p_btn.connect("clicked", lambda b, e=ep: self.play_ep(e, force_local=True))
        btns.append(p_btn)

        c_btn = Gtk.Button(icon_name="tv-symbolic")
        c_btn.add_css_class("btn-cast")
        c_btn.set_tooltip_text("Cast to TV")
        c_btn.connect("clicked", lambda b, e=ep: self.play_ep(e, force_local=False))
        btns.append(c_btn)
        card.append(btns)

        gesture = Gtk.GestureClick.new()
        gesture.connect("released", lambda g, n, x, y, e=ep: self.play_ep(e, force_local=True))
        mid.add_controller(gesture)
        return card

    # =========================================================================
    # Actions & Helpers
    # =========================================================================
    def _on_toggle_watchlist(self, item: dict, btn: Gtk.Button):
        added = anicast_engine.toggle_watchlist(item)
        btn.set_label("✓ In My List" if added else "+ My List")
        self.win.show_toast("Added to My List" if added else "Removed from My List")
        if self._catalog_data:
            self._render_rails(self._catalog_data)

    def _on_season_clicked(self, season_info: dict):
        if season_info.get("anilist_id"):
            self.open_anime_details({
                "anilist_id": season_info["anilist_id"],
                "mal_id": season_info.get("mal_id"),
                "title": season_info["title"],
                "poster": season_info.get("poster") or self.current_anime.get("poster"),
            })
        else:
            self.open_anime_details({
                "title": season_info["title"],
                "slug": season_info["slug"],
                "source": "hianime",
                "poster": self.current_anime.get("poster"),
            })

    def _quick_play_anime(self, anime: dict, force_local: bool = True):
        self.win.show_toast(f"Preparing {anime.get('title')}...")

        def _worker():
            playable = anicast_engine.ensure_playable_anime(anime)
            slug = playable.get("miruro_id") or playable.get("slug") or playable.get("id")
            eps = anicast_engine.get_episodes(slug) if slug else []
            if not eps:
                GLib.idle_add(self.win.show_toast, f"No episodes found for {anime.get('title')}")
                return
            self.current_anime = playable
            self.current_episodes = eps
            _, s_num, _ = anicast_engine.parse_anime_title(playable.get("title", ""))
            self.current_season_num = s_num

            # Resume latest watched episode for this anime if one exists
            target_ep = eps[0]
            cont = anicast_engine.resolve_continue_target(playable.get("title"))
            if cont and cont.get("season") == s_num:
                matched_ep = next(
                    (e for e in eps if int(float(e["number"])) == int(cont["episode"])),
                    None,
                )
                if matched_ep:
                    target_ep = matched_ep
            GLib.idle_add(self.play_ep, target_ep, force_local)

        threading.Thread(target=_worker, daemon=True).start()

    def _play_first_or_resumed(self, force_local: bool = True):
        if not self.current_episodes:
            return
        target_ep = self.current_episodes[0]
        base_title, _, _ = anicast_engine.parse_anime_title(self.current_anime.get("title", ""))
        cont = anicast_engine.resolve_continue_target(base_title)
        if cont and cont.get("season") == self.current_season_num:
            matched_ep = next(
                (e for e in self.current_episodes if int(float(e["number"])) == int(cont["episode"])),
                None,
            )
            if matched_ep:
                target_ep = matched_ep
        self.play_ep(target_ep, force_local=force_local)

    def play_ep(self, ep_obj: dict, force_local: bool = True):
        if force_local:
            dev = {"name": "This Device", "id": "local", "ip": "127.0.0.1", "is_local": True}
        else:
            dev = self.win.ensure_cast_device_or_prompt()
            if not dev:
                return

        try:
            ep_int = int(float(ep_obj["number"]))
        except Exception:
            ep_int = 1

        base_title, _, _ = anicast_engine.parse_anime_title(self.current_anime.get("title", ""))
        self.win.playback_mgr.play_episode(
            base_title,
            self.current_season_num,
            ep_int,
            ep_obj["id"],
            self.current_episodes,
            dev,
            mode=self.win.mode,
            quality=self.win.quality,
        )

    def _resume_history_entry(self, item: dict, force_local: bool = True):
        raw_title = item.get("title", "")
        pos = float(item.get("position", 0.0))
        dur = float(item.get("duration", 0.0))
        fin = bool(item.get("finished", False)) or (dur > 0 and pos >= (dur - 25.0))
        anime_base, season, ep = anicast_engine.parse_anime_title(raw_title)
        target_ep = (ep + 1) if fin else ep
        start_ts = 0.0 if fin else (max(0.0, pos - 2.0) if pos > 5.0 else 0.0)
        search_q = f"{anime_base} Season {season}" if season > 1 else anime_base

        if force_local:
            dev = {"name": "This Device", "id": "local", "ip": "127.0.0.1", "is_local": True}
        else:
            dev = self.win.ensure_cast_device_or_prompt()
            if not dev:
                return

        self.win.show_toast(f"Resuming {anime_base} E{target_ep}...")

        def _worker():
            res = anicast_engine.search_anime(search_q)
            match = anicast_engine._pick_matching_season_result(res, search_q)
            if not match and season == 1:
                res = anicast_engine.search_anime(anime_base)
                match = anicast_engine._pick_matching_season_result(res, anime_base)
            if not match:
                GLib.idle_add(self.win.show_toast, f"Could not find {search_q}")
                return
            slug = match.get("miruro_id") or match.get("slug")
            eps = anicast_engine.get_episodes(slug)
            if not eps:
                GLib.idle_add(self.win.show_toast, f"Could not load episodes for {search_q}")
                return
            target_obj = next((e for e in eps if int(float(e["number"])) == target_ep), None)
            if not target_obj:
                GLib.idle_add(self.win.show_toast, f"{search_q} Episode {target_ep} is not released yet.")
                return
            self.current_anime = match
            self.current_episodes = eps
            self.current_season_num = season
            GLib.idle_add(
                self.win.playback_mgr.play_episode,
                anime_base,
                season,
                int(float(target_obj["number"])),
                target_obj["id"],
                eps,
                dev,
                self.win.mode,
                self.win.quality,
                start_ts,
            )

        threading.Thread(target=_worker, daemon=True).start()

    def _on_download_season(self, _btn):
        if self.win.download_mgr.is_downloading:
            self.win.show_toast("A download is already running!")
            return
        self.dl_banner.set_visible(True)
        self.dl_progress.set_fraction(0.0)
        self.dl_status_lbl.set_label("Preparing download...")

        def _prog(info):
            self.dl_banner.set_visible(True)
            self.dl_status_lbl.set_label(info.get("message", ""))
            self.dl_progress.set_fraction(info.get("percent", 0.0))

        def _fin(summary):
            self.dl_banner.set_visible(False)
            self.win.show_toast(summary.get("message", "Download finished."))

        ok = self.win.download_mgr.start_season_download(
            self.current_anime.get("title", "Anime"),
            self.current_season_num,
            self.current_episodes,
            quality=self.win.quality,
            mode=self.win.mode,
            on_progress=_prog,
            on_finished=_fin,
        )
        if not ok:
            self.dl_banner.set_visible(False)
            self.win.show_toast("Failed to start season download.")
