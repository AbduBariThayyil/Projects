#!/usr/bin/env python3
"""
OmniView Unified CLI & TUI Runner
- Defaults to instant local MPV playback (zero Chromecast probing latency)
- Casting via --cast or -t/--device <name|ip>
- Launches an interactive Netflix-like terminal catalog (fzf + cached AniList/Watchlist) when run without args
- Unifies omniview and ani-cast under one fast Miruro + AniList + HiAnime engine
"""
import os
import sys
import json
import shutil
import subprocess
from typing import List, Dict, Optional, Any

LIB_DIR = os.path.dirname(os.path.abspath(__file__))
if LIB_DIR not in sys.path:
    sys.path.insert(0, LIB_DIR)

import cli_view as ui
import anicast_engine
import movies_engine

BASE_DIR = os.path.abspath(os.path.join(LIB_DIR, ".."))
RUNTIME_DIR = os.environ.get("XDG_RUNTIME_DIR", "/tmp")
SESSION_FILE = os.path.join(RUNTIME_DIR, "omniview_current_session.json")
ACTION_FILE = os.path.join(RUNTIME_DIR, "omniview_action")


def parse_time_str(t_str: str) -> float:
    """Parses '16:29', '16;29', '1:02:03', or '989' into seconds."""
    if not t_str:
        return 0.0
    s = str(t_str).strip().replace(";", ":")
    if ":" in s:
        parts = s.split(":")
        try:
            if len(parts) == 2:
                return float(parts[0]) * 60.0 + float(parts[1])
            if len(parts) == 3:
                return float(parts[0]) * 3600.0 + float(parts[1]) * 60.0 + float(parts[2])
        except Exception:
            return 0.0
    try:
        return float(s)
    except Exception:
        return 0.0


def format_time(seconds: float) -> str:
    s = max(0, int(seconds or 0))
    m, s = divmod(s, 60)
    h, m = divmod(m, 60)
    return f"{h:02d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def get_resume_position(title: str) -> float:
    data = anicast_engine.load_resume_state()
    for k, v in data.items():
        if k.strip().lower() == title.strip().lower():
            if not v.get("finished", False):
                pos = float(v.get("position", 0.0))
                dur = float(v.get("duration", 0.0))
                if dur <= 0 or pos < (dur - 25.0):
                    return max(0.0, pos - 2.0) if pos > 5.0 else 0.0
    return 0.0


def play_local_mpv(
    stream_url: str,
    title: str,
    referer: str = "",
    origin: str = "",
    sub_url: str = "",
    start_time: float = 0.0,
    mode: str = "sub",
    no_sub: bool = False,
) -> int:
    """Launches MPV locally with full HLS extension/header/track support & Lua resume sync."""
    ui.print_status_box("PLAYING", f"{title} (Local MPV)", ui.GREEN)

    alang = "eng,en,English" if mode == "dub" else "jpn,ja,Japanese"
    cmd = [
        "mpv",
        f"--force-media-title={title}",
        f"--script={BASE_DIR}/lib/ani_cast_mpv_resume.lua",
        "--demuxer-lavf-o=allowed_segment_extensions=ALL",
        f"--alang={alang}",
        "--slang=eng,en,English",
        "--keep-open=no",
        "--msg-level=all=error",
        "--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    ]
    if referer:
        cmd.append(f"--referrer={referer}")
    if origin:
        cmd.append(f"--http-header-fields=Origin: {origin}")
    if no_sub:
        cmd.append("--no-sub")
    elif sub_url:
        cmd.append(f"--sub-file={sub_url}")
    if start_time and start_time > 0:
        cmd.append(f"--start={start_time:.1f}")

    cmd.append(stream_url)
    try:
        return subprocess.run(cmd).returncode
    except KeyboardInterrupt:
        return 130


def play_chromecast(
    stream_url: str,
    title: str,
    device_name: str = "",
    referer: str = "",
    origin: str = "",
    sub_url: str = "",
    start_time: float = 0.0,
    mode: str = "sub",
    quality: str = "1080p",
    no_sub: bool = False,
) -> int:
    """Streams media to Chromecast via hls_streamer.py."""
    ui.print_status_box("CASTING", f"{title} -> {device_name or 'Chromecast'}", ui.SAPPHIRE)

    env = os.environ.copy()
    if device_name and device_name.lower() not in ("auto", "tv", "cast"):
        env["OMNIVIEW_DEVICE"] = device_name
        env["ANI_CAST_DEVICE"] = device_name
    env["ANI_CAST_QUALITY"] = quality
    env["OMNIVIEW_QUALITY"] = quality
    if mode == "dub":
        env["ANI_CAST_DUB"] = "1"
        env["OMNIVIEW_DUB"] = "1"
    if origin:
        env["ANI_CAST_ORIGIN"] = origin
        env["OMNIVIEW_ORIGIN"] = origin
    if no_sub:
        env["ANI_CAST_NO_SUB"] = "1"
        env["OMNIVIEW_NO_SUB"] = "1"
    if start_time and start_time > 0:
        env["OMNIVIEW_START_TIME"] = str(round(start_time, 1))
        env["ANI_CAST_START_TIME"] = str(round(start_time, 1))

    # Download VTT locally if remote URL
    sub_file = ""
    if sub_url and not no_sub:
        if os.path.exists(sub_url):
            sub_file = sub_url
        else:
            cache_dir = os.path.expanduser("~/.cache/omniview")
            os.makedirs(cache_dir, exist_ok=True)
            sub_file = os.path.join(cache_dir, "subtitles.vtt")
            try:
                import urllib.request
                req = urllib.request.Request(sub_url, headers={"Referer": referer, "User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=5) as r, open(sub_file, "wb") as f:
                    f.write(r.read())
            except Exception:
                sub_file = ""

    hls_script = os.path.join(LIB_DIR, "hls_streamer.py")
    cmd = [
        sys.executable,
        hls_script,
        referer or "https://ultracloud.cc/",
        stream_url,
        sub_file,
        title,
        str(round(start_time, 1)) if start_time else "0",
    ]
    try:
        return subprocess.run(cmd, env=env).returncode
    except KeyboardInterrupt:
        return 130


def _fzf_pick(entries: List[str], prompt: str = "OmniView ❯ ") -> Optional[int]:
    """Runs fzf cleanly returning 0-based selected index, or None if cancelled/missing."""
    if not entries or not shutil.which("fzf") or not sys.stdin.isatty():
        return None
    numbered = "\n".join(f"{i}\t{txt}" for i, txt in enumerate(entries))
    cmd = [
        "fzf",
        "--with-nth=2..",
        "--delimiter=\t",
        "--reverse",
        "--height=70%",
        "--border=rounded",
        "--ansi",
        f"--prompt={prompt}",
        "--header=Enter: Select  •  Esc: Quit",
    ]
    proc = subprocess.run(cmd, input=numbered, text=True, stdout=subprocess.PIPE)
    if proc.returncode != 0 or not proc.stdout.strip():
        return None
    try:
        return int(proc.stdout.strip().split("\t", 1)[0])
    except Exception:
        return None


def _pick_episode(episodes: List[Dict], prompt_title: str = "Episodes") -> Optional[Dict]:
    if not episodes:
        return None
    if len(episodes) == 1:
        return episodes[0]

    lines = []
    for ep in episodes:
        num = ep["number"]
        t = ep.get("title") or f"Episode {num}"
        filler = " [Filler]" if ep.get("filler") else ""
        lines.append(f"E{num:>3} │ {t}{filler}")

    idx = _fzf_pick(lines, prompt=f"{prompt_title} ❯ ")
    if idx is not None:
        return episodes[idx]

    # Fallback numbered prompt
    ep_headers = [("EP", 5, "center"), ("EPISODE TITLE", 46, "left")]
    ep_rows = [[(str(e["number"]), ui.BOLD + ui.TEXT), (e.get("title") or f"Episode {e['number']}", ui.TEXT)] for e in episodes[:24]]
    ui.render_table(ep_headers, ep_rows)
    try:
        ep_in = input(f" {ui.BOLD}Select Episode [1-{len(episodes)}] (default 1):{ui.RESET} ").strip()
    except (KeyboardInterrupt, EOFError):
        return None
    if not ep_in:
        return episodes[0]
    for e in episodes:
        if str(e["number"]) == ep_in:
            return e
    if ep_in.isdigit() and 1 <= int(ep_in) <= len(episodes):
        return episodes[int(ep_in) - 1]
    return episodes[0]


def run_tui_catalog(
    target_mode: str = "local",
    device_name: str = "",
    force_type: Optional[str] = None,
    quality: str = "1080p",
    mode: str = "sub",
    no_sub: bool = False,
):
    """Netflix-style instant terminal catalog browser powered by cached AniList + Watchlist + Continue Watching."""
    ui.print_banner("Fast Anime & Media Streaming CLI (Local Default • --cast for TV)")

    cat = anicast_engine.get_netflix_catalog()
    cont = anicast_engine.resolve_continue_target()
    wl = anicast_engine.load_watchlist()

    entries = []
    actions = []

    if cont:
        ts_label = "Next Episode" if cont.get("was_completed") else f"at {cont.get('time_str', '00:00')}"
        entries.append(f"\033[1;32m[▶ Continue]\033[0m {cont['anime_base']}  (S{cont['season']} E{cont['episode']} • {ts_label})")
        actions.append(("continue", cont))

    entries.append("\033[1;36m[🔍 Search]\033[0m   Type anime, movie, or TV show name...")
    actions.append(("search", None))

    for it in wl[:8]:
        entries.append(f"\033[1;35m[★ My List]\033[0m  {it.get('title', '')}")
        actions.append(("anime", it))

    seen_titles = { (it.get("title") or "").lower() for it in wl[:8] }
    for sec in cat.get("rows", []):
        sec_tag = sec["title"].split()[0]
        for it in sec.get("items", [])[:8]:
            t = it.get("title", "")
            if t.lower() in seen_titles:
                continue
            seen_titles.add(t.lower())
            sc = f"★ {it['score']}%" if it.get("score") else ""
            yr = str(it.get("year") or "")
            entries.append(f"\033[1;34m[{sec_tag:<8}]\033[0m {t}  \033[2m{yr} {sc}\033[0m")
            actions.append(("anime", it))

    idx = _fzf_pick(entries, prompt="Browse ❯ ")
    if idx is None:
        if not shutil.which("fzf"):
            try:
                q = input(f" {ui.BOLD}{ui.SAPPHIRE}Search OmniView:{ui.RESET} ").strip()
            except (KeyboardInterrupt, EOFError):
                return
            if q:
                run_interactive_selection(
                    q, target_mode=target_mode, device_name=device_name,
                    force_type=force_type, quality=quality, mode=mode, no_sub=no_sub,
                )
        return

    kind, payload = actions[idx]
    if kind == "continue":
        handle_continue(payload["anime_base"], target_mode=target_mode, device_name=device_name, quality=quality, mode=mode, no_sub=no_sub)
        return
    if kind == "search":
        try:
            q = input(f" {ui.BOLD}{ui.SAPPHIRE}Search OmniView:{ui.RESET} ").strip()
        except (KeyboardInterrupt, EOFError):
            return
        if q:
            run_interactive_selection(
                q, target_mode=target_mode, device_name=device_name,
                force_type=force_type, quality=quality, mode=mode, no_sub=no_sub,
            )
        return

    # Selected an anime card from catalog / My List
    ui.print_status_box("LOADING", f"Opening {payload.get('title')}...", ui.MAUVE)
    playable = anicast_engine.ensure_playable_anime(payload)
    slug = playable.get("miruro_id") or playable.get("slug") or playable.get("id")
    episodes = anicast_engine.get_episodes(slug)
    if not episodes:
        print(f" {ui.RED}[!] No playable episodes found.{ui.RESET}")
        return
    ep_obj = _pick_episode(episodes, prompt_title=playable.get("title", "Episode"))
    if not ep_obj:
        return
    _stream_anime_episode(
        playable.get("title", "Anime"),
        ep_obj,
        target_mode=target_mode,
        device_name=device_name,
        quality=quality,
        mode=mode,
        start_time=0.0,
        no_sub=no_sub,
    )


def _stream_anime_episode(
    anime_title: str,
    ep_obj: Dict,
    target_mode: str = "local",
    device_name: str = "",
    quality: str = "1080p",
    mode: str = "sub",
    start_time: float = 0.0,
    no_sub: bool = False,
):
    ep_num = ep_obj["number"]
    full_ep_title = f"{anime_title} Episode {ep_num}"
    ui.print_status_box("RESOLVING", f"{full_ep_title} ({mode.upper()}, {quality})...", ui.MAUVE)

    stream_info = anicast_engine.resolve_stream(
        ep_obj["id"], mode=mode, preferred_quality=quality, anime_title=anime_title
    )
    if not stream_info:
        print(f" {ui.RED}[!] Could not resolve playable stream.{ui.RESET}")
        sys.exit(1)

    if stream_info.get("provider"):
        ui.print_status_box("SOURCE", f"{stream_info['provider']}", ui.BLUE)

    start_ts = start_time if (start_time and start_time > 0) else get_resume_position(full_ep_title)
    if start_ts > 5.0:
        ui.print_status_box("RESUME", f"Starting at {format_time(start_ts)}", ui.YELLOW)

    if target_mode == "cast":
        play_chromecast(
            stream_info.get("master_url") or stream_info["video_url"],
            full_ep_title,
            device_name=device_name,
            referer=stream_info.get("referer", ""),
            origin=stream_info.get("origin", ""),
            sub_url=stream_info.get("sub_url", ""),
            start_time=start_ts,
            mode=mode,
            quality=quality,
            no_sub=no_sub,
        )
    else:
        play_local_mpv(
            stream_info["video_url"],
            full_ep_title,
            referer=stream_info.get("referer", ""),
            origin=stream_info.get("origin", ""),
            sub_url=stream_info.get("sub_url", ""),
            start_time=start_ts,
            mode=mode,
            no_sub=no_sub,
        )


def run_interactive_selection(
    query: str,
    target_mode: str = "local",
    device_name: str = "",
    force_type: Optional[str] = None,
    quality: str = "1080p",
    mode: str = "sub",
    season_opt: Optional[int] = None,
    episode_opt: Optional[int] = None,
    start_time: float = 0.0,
    select_nth: Optional[int] = None,
    no_sub: bool = False,
):
    if not query:
        return run_tui_catalog(
            target_mode=target_mode,
            device_name=device_name,
            force_type=force_type,
            quality=quality,
            mode=mode,
            no_sub=no_sub,
        )

    ui.print_banner()
    anime_search_query = query
    if season_opt and season_opt > 1 and "season" not in query.lower():
        anime_search_query = f"{query} Season {season_opt}"

    ui.print_status_box("SEARCH", f"Searching for '{query}'...", ui.MAUVE)

    items: List[Dict[str, Any]] = []
    if force_type in (None, "anime"):
        try:
            anime_res = anicast_engine.search_anime(anime_search_query)
            if not anime_res and anime_search_query != query:
                anime_res = anicast_engine.search_anime(query)
            for a in anime_res[:8]:
                items.append({
                    "title": a["title"],
                    "slug": a.get("miruro_id") or a["slug"],
                    "id": a["id"],
                    "type": "anime",
                    "year": a.get("year") or "",
                    "poster": a.get("poster"),
                })
        except Exception:
            pass

    if force_type in (None, "movie", "tv", "show"):
        try:
            m_res = movies_engine.search_movies_and_shows(query)
            for m in m_res[:6]:
                items.append({
                    "title": m["title"],
                    "id": m["id"],
                    "type": m["type"],
                    "year": m.get("year", "N/A"),
                    "poster": m.get("poster"),
                    "cast": m.get("cast", ""),
                })
        except Exception:
            pass

    if not items:
        print(f"\n {ui.RED}[!] No media found matching '{query}'.{ui.RESET}\n")
        sys.exit(1)

    selected_idx = 1
    skip_prompt = False

    if select_nth and 1 <= select_nth <= len(items):
        selected_idx = select_nth
        skip_prompt = True
    elif season_opt and episode_opt is not None:
        # Season + episode explicitly requested -> pick best match directly without prompting
        for idx, item in enumerate(items, 1):
            t_low = item["title"].lower()
            if (f"season {season_opt}" in t_low) or (season_opt == 1 and "season" not in t_low):
                selected_idx = idx
                skip_prompt = True
                break
        if not skip_prompt:
            selected_idx = 1
            skip_prompt = True
    elif len(items) == 1:
        skip_prompt = True

    if not skip_prompt:
        print()
        ui.render_search_results(items)
        target_label = f"Chromecast ({device_name or 'Auto'})" if target_mode == "cast" else "Local Screen (MPV)"
        ui.render_action_bar(len(items), target_label)

        while True:
            try:
                choice = input(f" {ui.BOLD}{ui.MAUVE}OmniView ❯{ui.RESET} ").strip()
            except (KeyboardInterrupt, EOFError):
                print()
                sys.exit(0)

            if choice.lower() in ("q", "quit", "exit"):
                sys.exit(0)
            elif choice.lower() in ("l", "local"):
                target_mode = "local"
                ui.print_status_box("MODE", "Switched playback target to Local MPV", ui.GREEN)
            elif choice.lower() in ("c", "cast"):
                target_mode = "cast"
                ui.print_status_box("MODE", f"Switched playback target to Cast ({device_name or 'TV'})", ui.SAPPHIRE)
            elif choice.isdigit() and 1 <= int(choice) <= len(items):
                selected_idx = int(choice)
                break
            elif choice == "":
                break
            else:
                print(f" {ui.RED}[!] Enter [1-{len(items)}], [l], [c], or [q]{ui.RESET}")

    selected_item = items[selected_idx - 1]
    media_type = selected_item["type"]
    title = selected_item["title"]
    ui.print_status_box("SELECTED", f"{title} ({media_type.upper()})", ui.GREEN)

    if media_type == "movie":
        stream_info = movies_engine.resolve_movie_stream(selected_item["id"], title)
        start_ts = start_time if start_time > 0 else get_resume_position(title)
        if target_mode == "cast":
            play_chromecast(
                stream_info["master_url"], title, device_name=device_name,
                referer=stream_info["referer"], sub_url=stream_info.get("sub_url", ""),
                start_time=start_ts, quality=quality, no_sub=no_sub,
            )
        else:
            play_local_mpv(
                stream_info["video_url"], title, referer=stream_info["referer"],
                sub_url=stream_info.get("sub_url", ""), start_time=start_ts, no_sub=no_sub,
            )
    elif media_type == "tv":
        seasons_dict = movies_engine.get_tv_seasons_and_episodes(selected_item["id"], title)
        available = sorted(seasons_dict.keys())
        target_s = season_opt if (season_opt and season_opt in seasons_dict) else available[0]
        episodes = seasons_dict[target_s]
        ep_num = episode_opt
        if not ep_num or ep_num > len(episodes):
            picked = _pick_episode([{"number": str(e["number"]), "title": e["title"]} for e in episodes], title)
            if not picked:
                return
            ep_num = int(picked["number"])
        full_ep_title = f"{title} S{target_s:02d}E{ep_num:02d}"
        stream_info = movies_engine.resolve_tv_stream(selected_item["id"], target_s, ep_num, title)
        start_ts = start_time if start_time > 0 else get_resume_position(full_ep_title)
        if target_mode == "cast":
            play_chromecast(
                stream_info["master_url"], full_ep_title, device_name=device_name,
                referer=stream_info["referer"], sub_url=stream_info.get("sub_url", ""),
                start_time=start_ts, quality=quality, no_sub=no_sub,
            )
        else:
            play_local_mpv(
                stream_info["video_url"], full_ep_title, referer=stream_info["referer"],
                sub_url=stream_info.get("sub_url", ""), start_time=start_ts, no_sub=no_sub,
            )
    else:
        episodes = anicast_engine.get_episodes(selected_item["slug"])
        if not episodes:
            print(f" {ui.RED}[!] Could not retrieve anime episodes.{ui.RESET}")
            sys.exit(1)
        if episode_opt is not None:
            ep_obj = next((e for e in episodes if int(float(e["number"])) == episode_opt), episodes[-1])
        else:
            ep_obj = _pick_episode(episodes, prompt_title=title)
            if not ep_obj:
                return
        _stream_anime_episode(
            title,
            ep_obj,
            target_mode=target_mode,
            device_name=device_name,
            quality=quality,
            mode=mode,
            start_time=start_time,
            no_sub=no_sub,
        )


def handle_continue(
    query: Optional[str] = None,
    target_mode: str = "local",
    device_name: str = "",
    quality: str = "1080p",
    mode: str = "sub",
    no_sub: bool = False,
):
    ui.print_banner()
    target = anicast_engine.resolve_continue_target(query)
    if not target:
        print(f" {ui.RED}[!] No matching watch history found to continue.{ui.RESET}")
        sys.exit(1)

    title = target["anime_base"]
    search_title = target.get("search_title") or title
    e = target["episode"]
    ts = float(target.get("timestamp", 0.0))

    if target.get("was_completed"):
        ui.print_status_box("CONTINUE", f"Next Episode: {search_title} Episode {e}", ui.GREEN)
    else:
        ui.print_status_box("CONTINUE", f"Resuming {search_title} Episode {e} from {target.get('time_str', '00:00')}", ui.YELLOW)

    anime_results = anicast_engine.search_anime(search_title) or anicast_engine.search_anime(title)
    if not anime_results:
        print(f" {ui.RED}[!] Could not find anime '{search_title}'.{ui.RESET}")
        sys.exit(1)

    selected = anime_results[0]
    episodes = anicast_engine.get_episodes(selected.get("miruro_id") or selected["slug"])
    if not episodes:
        print(f" {ui.RED}[!] Could not retrieve episodes for '{selected['title']}'.{ui.RESET}")
        sys.exit(1)

    ep_obj = next((ep for ep in episodes if int(float(ep["number"])) == e), episodes[0])
    _stream_anime_episode(
        selected["title"],
        ep_obj,
        target_mode=target_mode,
        device_name=device_name,
        quality=quality,
        mode=mode,
        start_time=ts,
        no_sub=no_sub,
    )


if __name__ == "__main__":
    query_args = " ".join(sys.argv[1:]) if len(sys.argv) > 1 else ""
    run_interactive_selection(query_args)
