#!/usr/bin/env python3
"""
ani-cast core engine
Provides resume state resolution, season advance detection, HiAnime stream extraction,
and smart season downloader with completed-episode skipping.
"""
import sys
import os
import re
import json
import time
import base64
import threading
import urllib.parse
import urllib.request
import subprocess

import anilist_client
import miruro_client

RESUME_FILE = os.path.expanduser("~/.local/state/omniview/resume_state.json")
LEGACY_RESUME_FILE = os.path.expanduser("~/.local/state/ani-cast/resume_state.json")
SESSION_FILE = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "omniview_current_session.json")
ACTION_FILE = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "omniview_action")

BASE_URL = "https://hianime.fm"
SEARCH_URL = f"{BASE_URL}/search?keyword="
EPISODES_URL = f"{BASE_URL}/api/theme/episode/list/"
SERVERS_URL = f"{BASE_URL}/api/theme/episode/servers?episodeId="
DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "*/*",
}
XOR_KEY = b"otaku-embed-v1"

_STREAM_CACHE = {}
_EPISODE_CACHE = {}
_SEARCH_CACHE = {}
_CACHE_LOCK = threading.Lock()


# Re-export Netflix catalog & watchlist APIs
get_netflix_catalog = anilist_client.get_netflix_catalog
get_anime_details = anilist_client.get_anime_details
load_watchlist = anilist_client.load_watchlist
is_in_watchlist = anilist_client.is_in_watchlist
toggle_watchlist = anilist_client.toggle_watchlist

def format_time(seconds):
    if not seconds or seconds < 0:
        return "00:00"
    s = int(seconds)
    m, s = divmod(s, 60)
    h, m = divmod(m, 60)
    return f"{h:02d}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"

def load_resume_state():
    state = {}
    if os.path.exists(LEGACY_RESUME_FILE):
        try:
            with open(LEGACY_RESUME_FILE, "r", encoding="utf-8") as f:
                state.update(json.load(f))
        except Exception:
            pass
    if os.path.exists(RESUME_FILE):
        try:
            with open(RESUME_FILE, "r", encoding="utf-8") as f:
                state.update(json.load(f))
        except Exception:
            pass
    return state

def parse_anime_title(title):
    """
    Parses 'Blue Lock Season 2 Episode 7' -> ('Blue Lock', 2, 7)
    'Blue Lock Season 2' -> ('Blue Lock', 2, 1)
    'The Irregular at Magic High School Episode 15' -> ('The Irregular at Magic High School', 1, 15)
    """
    m = re.search(r'^(.*?)(?:\s+Season\s+(\d+))?\s+Episode\s+(\d+)', title, re.IGNORECASE)
    if m:
        anime = m.group(1).strip()
        season = int(m.group(2)) if m.group(2) else 1
        ep = int(m.group(3))
        return anime, season, ep
    m2 = re.search(r'^(.*?)\s+Episode\s+(\d+)', title, re.IGNORECASE)
    if m2:
        return m2.group(1).strip(), 1, int(m2.group(2))
    m3 = re.search(r'^(.*?)\s+Season\s+(\d+)', title, re.IGNORECASE)
    if m3:
        return m3.group(1).strip(), int(m3.group(2)), 1
    return title.strip(), 1, 1

def deobfuscate_blob(blob):
    try:
        data = base64.b64decode(blob)
        out = bytearray(len(data))
        for i, b in enumerate(data):
            out[i] = b ^ XOR_KEY[i % len(XOR_KEY)]
        return out.decode("utf-8", errors="ignore")
    except Exception:
        return ""

def http_get(url, headers=None, is_json=False):
    req_headers = dict(DEFAULT_HEADERS)
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, headers=req_headers)
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            data = resp.read()
            if is_json:
                return json.loads(data.decode("utf-8"))
            return data.decode("utf-8", errors="ignore")
    except Exception:
        return None

def search_hianime(query):
    if not query or not query.strip():
        return []
    url = SEARCH_URL + urllib.parse.quote(query.strip())
    html = http_get(url)
    if not html:
        return []
    if 'id="main-sidebar"' in html:
        html = html.split('id="main-sidebar"')[0]

    poster_pattern = re.compile(
        r'<div class="film-poster">.*?<img\s+[^>]*src="([^"]+)"[^>]*class="film-poster-img".*?<h3 class="film-name">\s*<a href="[^"]*/([^"/]*)"[^>]*title="([^"]*)"',
        re.DOTALL
    )
    matches = poster_pattern.findall(html)
    results = []
    seen = set()
    if matches:
        for poster, slug, title in matches:
            clean_title = (
                title.replace("&#039;", "'")
                .replace("&quot;", '"')
                .replace("&amp;", "&")
                .strip()
            )
            anime_id = slug.split("-")[-1] if "-" in slug else slug
            if slug not in seen:
                seen.add(slug)
                results.append({
                    "title": clean_title,
                    "slug": slug,
                    "id": anime_id,
                    "poster": poster,
                    "source": "hianime",
                })
        return results

    pattern = re.compile(
        r'<h3 class="film-name">\s*<a href="[^"]*/([^"/]*)"[^>]*title="([^"]*)"',
        re.DOTALL
    )
    for slug, title in pattern.findall(html):
        clean_title = (
            title.replace("&#039;", "'")
            .replace("&quot;", '"')
            .replace("&amp;", "&")
            .strip()
        )
        anime_id = slug.split("-")[-1] if "-" in slug else slug
        if slug not in seen:
            seen.add(slug)
            results.append({
                "title": clean_title,
                "slug": slug,
                "id": anime_id,
                "poster": None,
                "source": "hianime",
            })
    return results


def search_anime(query):
    """
    Unified fast anime search:
    Queries Miruro (multi-provider with AniList IDs) first, falling back to HiAnime.
    Results are cached in memory for 10 minutes.
    """
    if not query or not query.strip():
        return []
    q_key = query.strip().lower()
    now = time.time()
    with _CACHE_LOCK:
        cached = _SEARCH_CACHE.get(q_key)
        if cached and cached[0] > now:
            return cached[1]

    results = miruro_client.search_miruro(query)
    if not results:
        results = search_hianime(query)

    if results:
        with _CACHE_LOCK:
            _SEARCH_CACHE[q_key] = (now + 600, results)
    return results


def ensure_playable_anime(anime: dict) -> dict:
    """
    Resolves an AniList catalog card into a playable Miruro or HiAnime record
    carrying `miruro_id` / `slug` while preserving rich AniList metadata.
    """
    if not anime:
        return {}
    if anime.get("miruro_id") or anime.get("source") == "hianime":
        return anime

    title = anime.get("english") or anime.get("title") or anime.get("romaji") or ""
    romaji = anime.get("romaji") or ""
    aid = anime.get("anilist_id")
    mal_id = anime.get("mal_id")

    match = None
    if title:
        match = miruro_client.find_miruro_match(title, anilist_id=aid, mal_id=mal_id)
    if not match and romaji and romaji.lower() != title.lower():
        match = miruro_client.find_miruro_match(romaji, anilist_id=aid, mal_id=mal_id)

    merged = dict(anime)
    if match:
        merged["miruro_id"] = match["miruro_id"]
        merged["slug"] = match["miruro_id"]
        merged["id"] = match["miruro_id"]
        if not merged.get("poster"):
            merged["poster"] = match.get("poster")
        return merged

    # Fallback to HiAnime search
    hi = search_hianime(title or romaji)
    if hi:
        merged["slug"] = hi[0]["slug"]
        merged["id"] = hi[0]["id"]
        merged["source"] = "hianime"
    return merged


def get_episodes_hianime(anime_slug_or_id):
    anime_id = anime_slug_or_id.split("-")[-1] if "-" in str(anime_slug_or_id) else str(anime_slug_or_id)
    url = f"{EPISODES_URL}{anime_id}"
    data = http_get(url, headers={"X-Requested-With": "XMLHttpRequest"}, is_json=True)
    if not data or "html" not in data:
        return []
    html = data["html"]
    pattern = re.compile(r'data-number="([^"]*)".*?data-id="([0-9]+)"', re.DOTALL)
    episodes = []
    seen = set()
    for ep_num, ep_id in pattern.findall(html):
        if ep_num not in seen:
            seen.add(ep_num)
            episodes.append({
                "number": ep_num,
                "id": ep_id,
                "title": f"Episode {ep_num}"
            })
    return episodes


def get_episodes(anime_slug_or_id):
    """Fetches episodes from Miruro (rich titles + TMDB stills) or HiAnime, with caching."""
    if not anime_slug_or_id:
        return []
    key = str(anime_slug_or_id)
    now = time.time()
    with _CACHE_LOCK:
        cached = _EPISODE_CACHE.get(key)
        if cached and cached[0] > now:
            return cached[1]

    # Miruro IDs are alphanumeric hashes (~32 chars, no hyphen-digits suffix) vs HiAnime slugs (`title-12345`)
    is_hianime = ("-" in key and key.split("-")[-1].isdigit()) or key.isdigit()
    if is_hianime:
        eps = get_episodes_hianime(key)
    else:
        eps = miruro_client.get_miruro_episodes(key)
        if not eps:
            eps = get_episodes_hianime(key)

    if eps:
        with _CACHE_LOCK:
            _EPISODE_CACHE[key] = (now + 600, eps)
    return eps


def get_related_seasons(anime_slug, anilist_id=None):
    """Discovers related seasons via AniList relations (preferred) or HiAnime watch page."""
    seasons = []
    if anilist_id:
        details = anilist_client.get_anime_details(anilist_id)
        if details:
            seasons.append({
                "title": details.get("title"),
                "anilist_id": details.get("anilist_id"),
                "slug": str(details.get("anilist_id")),
                "season": 1,
                "year": details.get("year"),
                "poster": details.get("poster"),
            })
            seq_idx = 2
            for rel in (details.get("relations") or []):
                if rel.get("relation") in ("SEQUEL", "PREQUEL") and rel.get("format") in ("TV", "ONA", "TV_SHORT", "MOVIE", ""):
                    seasons.append({
                        "title": rel.get("title"),
                        "anilist_id": rel.get("anilist_id"),
                        "slug": str(rel.get("anilist_id")),
                        "season": 0 if rel.get("relation") == "PREQUEL" else seq_idx,
                        "year": rel.get("year"),
                        "poster": rel.get("poster"),
                    })
                    if rel.get("relation") == "SEQUEL":
                        seq_idx += 1
            if len(seasons) > 1:
                seasons.sort(key=lambda x: (x.get("year") or 9999, x.get("season", 1)))
                for idx, s in enumerate(seasons, 1):
                    s["season"] = idx
                return seasons

    if not anime_slug or ("-" not in str(anime_slug)):
        return []

    url = f"{BASE_URL}/watch/{anime_slug}"
    html = http_get(url)
    if not html:
        return []
    matches = re.findall(
        r'<a[^>]*href="(?:https?://[^/]+)?/watch/([^"]+)"[^>]*class="[^"]*os-item[^"]*"[^>]*title="([^"]+)"',
        html,
    )
    seasons = []
    seen = set()
    for s_slug, s_title in matches:
        if s_slug not in seen:
            seen.add(s_slug)
            clean_title = s_title.replace("&#039;", "'").replace("&quot;", '"').replace("&amp;", "&").strip()
            _, s_num, _ = parse_anime_title(clean_title)
            seasons.append({"title": clean_title, "slug": s_slug, "season": s_num})
    seasons.sort(key=lambda x: x["season"])
    return seasons


def resolve_stream_hianime(episode_id, mode="sub", preferred_quality="1080p", strict_mode=False):
    url = f"{SERVERS_URL}{episode_id}"
    data = http_get(url, headers={"X-Requested-With": "XMLHttpRequest"}, is_json=True)
    if not data or "html" not in data:
        return None
    html = data["html"]

    # Match requested mode and preferred server (ZokoAnime or first available)
    pattern = re.compile(r'data-type="' + mode + r'"[^>]*data-server-name="ZokoAnime"[^>]*data-hash="([^"]*)"')
    m = pattern.search(html)
    if not m:
        m = re.search(r'data-type="' + mode + r'"[^>]*data-hash="([^"]*)"', html)
    if not m and not strict_mode:
        m = re.search(r'data-hash="([^"]*)"', html)
    if not m:
        return None

    try:
        hash_val = m.group(1)
        embed_url = base64.b64decode(hash_val).decode("utf-8")
        referer = urllib.parse.urljoin(embed_url, "/")

        embed_html = http_get(embed_url)
        if not embed_html:
            return None
        pm = re.search(r'window\.__P="([^"]*)"', embed_html)
        if not pm:
            return None

        stream_json = deobfuscate_blob(pm.group(1))
        stream_data = json.loads(stream_json)
        master_m3u8 = stream_data.get("src")
        if not master_m3u8:
            return None

        sub_url = ""
        for s in stream_data.get("subtitles", []):
            if s.get("default") or s.get("lang") == "English":
                sub_url = s.get("src", "")
                break
        if not sub_url and stream_data.get("subtitles"):
            sub_url = stream_data["subtitles"][0].get("src", "")

        has_audio_track = False
        target_url = master_m3u8
        try:
            m3u8_text = http_get(master_m3u8, headers={"Referer": referer})
            if m3u8_text:
                if "#EXT-X-MEDIA:TYPE=AUDIO" in m3u8_text:
                    has_audio_track = True
                lines = m3u8_text.splitlines()
                qualities = []
                for i, line in enumerate(lines):
                    if line.startswith("#EXT-X-STREAM-INF"):
                        q_label = "Auto"
                        if "RESOLUTION=" in line:
                            q_label = line.split("RESOLUTION=")[1].split(",")[0].split("x")[-1] + "p"
                        if i + 1 < len(lines):
                            var_url = urllib.parse.urljoin(master_m3u8, lines[i + 1].strip())
                            qualities.append((q_label, var_url))
                if qualities:
                    pref = preferred_quality.lower().rstrip("p")
                    matched = [u for q, u in qualities if pref in q.lower()]
                    target_url = matched[0] if matched else qualities[0][1]
        except Exception:
            pass

        return {
            "video_url": master_m3u8 if has_audio_track else target_url,
            "master_url": master_m3u8,
            "sub_url": sub_url,
            "referer": referer,
            "origin": referer.rstrip("/"),
            "skip_times": {},
            "provider": "hianime:zoko",
        }
    except Exception:
        return None


def _pick_matching_season_result(results: list, season_title: str):
    """Picks a search result matching both the base anime name and the requested season number."""
    if not results:
        return None
    base, req_season, _ = parse_anime_title(season_title or "")
    base_words = [w for w in re.findall(r"[a-z0-9]+", base.lower()) if len(w) >= 3]

    def _title_matches_base(cand_title: str) -> bool:
        if not base_words:
            return True
        c_low = (cand_title or "").lower()
        hits = sum(1 for w in base_words if w in c_low)
        return hits >= max(1, (len(base_words) + 1) // 2)

    matching_base = [r for r in results if _title_matches_base(r.get("title"))]
    if not matching_base:
        return None

    if req_season <= 1:
        for r in matching_base:
            t_low = (r.get("title") or "").lower()
            if not re.search(r"(season\s+[2-9]|2nd\s+season|3rd\s+season|\bs[2-9]\b)", t_low):
                return r
        return matching_base[0]

    # Season > 1 requested: require explicit matching season indicator
    pat = re.compile(rf"(season\s+{req_season}\b|\bs{req_season}\b|{req_season}(?:nd|rd|th)\s+season\b)", re.IGNORECASE)
    for r in matching_base:
        if pat.search(r.get("title") or ""):
            return r
    return None


def resolve_stream(episode_id, mode="sub", preferred_quality="1080p", anime_title=None):
    """
    Resolves stream across Miruro (all sub/dub providers including AnimePahe/Bun/Sun/Hop)
    and HiAnime fallback. Strictly respects season boundaries when falling back.
    """
    ep_id_str = str(episode_id)
    cache_key = f"{ep_id_str}:{mode}:{preferred_quality}:{anime_title or ''}"
    now = time.time()
    with _CACHE_LOCK:
        cached = _STREAM_CACHE.get(cache_key)
        if cached and cached[0] > now:
            return cached[1]

    result = None
    if ep_id_str.startswith("miruro:"):
        parts = ep_id_str.split(":", 2)
        if len(parts) == 3:
            _, mid, ep_num = parts
            result = miruro_client.resolve_miruro_stream(
                mid, ep_num, mode=mode, preferred_quality=preferred_quality
            )
            # If requested dub isn't on Miruro or Miruro failed, fallback to HiAnime ONLY if matching season has ep_num
            if (not result or (mode == "dub" and result.get("track_kind") != "dub")) and anime_title:
                hi_res = search_hianime(anime_title)
                hi_match = _pick_matching_season_result(hi_res, anime_title)
                if hi_match:
                    hi_eps = get_episodes_hianime(hi_match["slug"])
                    hi_ep = next((e for e in hi_eps if str(e["number"]) == str(ep_num)), None)
                    if hi_ep:
                        hi_stream = resolve_stream_hianime(
                            hi_ep["id"], mode=mode, preferred_quality=preferred_quality, strict_mode=(mode == "dub")
                        )
                        if hi_stream:
                            result = hi_stream
    else:
        # HiAnime episode id: strictly check requested mode first
        result = resolve_stream_hianime(
            ep_id_str, mode=mode, preferred_quality=preferred_quality, strict_mode=(mode == "dub")
        )
        # If dub requested and missing on HiAnime, try Miruro multi-provider dub (AnimePahe/Bun/Hop)
        if not result and mode == "dub" and anime_title:
            m_res = miruro_client.find_miruro_match(anime_title)
            if m_res:
                result = miruro_client.resolve_miruro_stream(
                    m_res["miruro_id"], "1", mode="dub", preferred_quality=preferred_quality
                )
        if not result:
            result = resolve_stream_hianime(
                ep_id_str, mode=mode, preferred_quality=preferred_quality, strict_mode=False
            )

    if result:
        with _CACHE_LOCK:
            _STREAM_CACHE[cache_key] = (now + 120, result)
    return result


def prefetch_stream_async(episode_id, mode="sub", preferred_quality="1080p", anime_title=None):
    """Non-blocking background pre-resolver (e.g. for next episode)."""
    if not episode_id:
        return
    threading.Thread(
        target=lambda: resolve_stream(episode_id, mode=mode, preferred_quality=preferred_quality, anime_title=anime_title),
        daemon=True,
    ).start()

def resolve_continue_target(query=None):
    """
    Finds the latest watched anime, season, episode, and timestamp.
    If the episode was completed (finished: true or watched > 90%), advances to the next episode.
    If the last episode was the season finale, advances to Season N+1 Episode 1.
    """
    data = load_resume_state()
    if not data:
        return None

    items = list(data.values())
    if query:
        q = query.lower().strip()
        items = [x for x in items if q in x.get("title", "").lower()]

    if not items:
        return None

    # Pick entry with latest updated_at
    latest = max(items, key=lambda x: x.get("updated_at", 0))
    raw_title = latest.get("title", "")
    anime_base, season, ep = parse_anime_title(raw_title)
    pos = float(latest.get("position", 0.0))
    dur = float(latest.get("duration", 0.0))
    finished = bool(latest.get("finished", False))

    is_completed = finished or (dur > 0 and pos >= (dur - 25.0))

    target_ep = ep
    target_season = season
    target_pos = 0.0

    if is_completed:
        # Move to next episode
        target_ep = ep + 1
        target_pos = 0.0

        # Check total episodes in this season to detect season completion
        search_q = f"{anime_base} Season {season}" if season > 1 else anime_base
        results = search_anime(search_q)
        if results:
            ep_list = get_episodes(results[0]["slug"])
            if ep_list:
                max_ep = len(ep_list)
                if target_ep > max_ep:
                    # Season completed! Advance to Season + 1
                    target_season = season + 1
                    target_ep = 1
    else:
        target_ep = ep
        target_season = season
        target_pos = max(0.0, pos - 2.0) if pos > 5.0 else 0.0

    search_title = f"{anime_base} Season {target_season}" if target_season > 1 else anime_base

    return {
        "search_title": search_title,
        "anime_base": anime_base,
        "season": target_season,
        "episode": target_ep,
        "timestamp": round(target_pos, 1),
        "time_str": format_time(target_pos),
        "original_title": raw_title,
        "was_completed": is_completed,
    }

def find_next_season(current_title, current_season):
    """
    Finds the next season (current_season + 1) for the given anime.
    """
    anime_base, _, _ = parse_anime_title(current_title)
    next_s_num = current_season + 1
    next_q = f"{anime_base} Season {next_s_num}"
    results = search_anime(next_q)
    if not results:
        # Search base anime to find sequels/movies
        results = search_anime(anime_base)

    if results:
        # Look for Season next_s_num
        for r in results:
            t = r["title"].lower()
            if f"season {next_s_num}" in t or f"s{next_s_num}" in t:
                eps = get_episodes(r["slug"])
                if eps:
                    return {
                        "search_title": r["title"],
                        "slug": r["slug"],
                        "season": next_s_num,
                        "episode": 1
                    }
        # Fallback to next result if current is Season 1
        if len(results) > 1 and current_season == 1:
            r = results[1]
            eps = get_episodes(r["slug"])
            if eps:
                return {
                    "search_title": r["title"],
                    "slug": r["slug"],
                    "season": 2,
                    "episode": 1
                }
    return None

def download_season(query, season_num=None, quality="1080p", out_dir=None):
    """
    Downloads an entire season of an anime.
    Smart enough to check resume_state.json and skip episodes you've completed!
    Also skips files already downloaded on disk.
    """
    search_q = query
    if season_num and int(season_num) > 1 and f"season {season_num}" not in query.lower():
        search_q = f"{query} Season {season_num}"

    print(f"\033[1;36m==>\033[0m Searching HiAnime for: \033[1;33m{search_q}\033[0m...", flush=True)
    results = search_anime(search_q)
    if not results:
        print(f"\033[1;31m[!] No anime found matching '{search_q}'.\033[0m", flush=True)
        return False

    target = results[0]
    anime_title = target["title"]
    print(f"\033[1;32m==>\033[0m Found: \033[1;37m{anime_title}\033[0m", flush=True)

    episodes = get_episodes(target["slug"])
    if not episodes:
        print("\033[1;31m[!] No episodes available to download.\033[0m", flush=True)
        return False

    total_eps = len(episodes)
    print(f"\033[1;32m==>\033[0m Season contains \033[1;36m{total_eps} episodes\033[0m.", flush=True)

    # Base download folder: ~/Videos/Anime/<Anime Title>/
    base_dir = out_dir or os.path.expanduser(f"~/Videos/Anime/{re.sub(r'[/\\?%*:|\"<>]', '_', anime_title)}")
    os.makedirs(base_dir, exist_ok=True)
    print(f"\033[1;34m==>\033[0m Destination: \033[1;35m{base_dir}\033[0m\n", flush=True)

    resume_data = load_resume_state()

    downloaded_count = 0
    skipped_count = 0

    for idx, ep in enumerate(episodes, 1):
        ep_num = ep["number"]
        ep_id = ep["id"]
        full_ep_title = f"{anime_title} Episode {ep_num}"
        out_filename = f"{anime_title} - Episode {ep_num:0>2}.mp4"
        out_path = os.path.join(base_dir, out_filename)

        # Check 1: Completed in resume_state.json
        is_completed = False
        for k, v in resume_data.items():
            if k.strip().lower() == full_ep_title.strip().lower():
                dur = float(v.get("duration", 0.0))
                pos = float(v.get("position", 0.0))
                if v.get("finished") or (dur > 0 and pos >= (dur - 25.0)):
                    is_completed = True
                    break

        if is_completed:
            print(f"\033[1;32m[✓]\033[0m Ep {ep_num}/{total_eps}: \033[2mAlready watched & completed in history. Skipping.\033[0m", flush=True)
            skipped_count += 1
            continue

        # Check 2: Already downloaded on disk (> 5MB)
        if os.path.exists(out_path) and os.path.getsize(out_path) > 5 * 1024 * 1024:
            print(f"\033[1;32m[✓]\033[0m Ep {ep_num}/{total_eps}: \033[2mFile already downloaded on disk. Skipping.\033[0m", flush=True)
            skipped_count += 1
            continue

        # Download needed
        print(f"\033[1;36m[↓]\033[0m Ep {ep_num}/{total_eps}: Resolving stream...", flush=True)
        stream_info = resolve_stream(ep_id, mode="sub", preferred_quality=quality)
        if not stream_info:
            print(f"\033[1;31m[!] Failed to resolve stream for Episode {ep_num}. Skipping.\033[0m", flush=True)
            continue

        vid_url = stream_info["video_url"]
        refr = stream_info["referer"]
        sub_url = stream_info.get("sub_url")

        # Download subtitles if present
        if sub_url:
            sub_path = out_path.rsplit(".", 1)[0] + ".vtt"
            try:
                sub_req = urllib.request.Request(sub_url, headers={"Referer": refr, "User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(sub_req, timeout=8) as sresp:
                    with open(sub_path, "wb") as sf:
                        sf.write(sresp.read())
            except Exception:
                pass

        print(f"\033[1;33m[↓]\033[0m Ep {ep_num}/{total_eps}: Downloading ({quality}, 16 parallel threads)...", flush=True)
        cmd = [
            "yt-dlp",
            "--referer", refr,
            "--no-skip-unavailable-fragments",
            "--fragment-retries", "infinite",
            "-N", "16",
            "-o", out_path,
            vid_url,
        ]
        ret = subprocess.run(cmd)
        if ret.returncode == 0:
            print(f"\033[1;32m[+] Successfully downloaded Episode {ep_num}!\033[0m\n", flush=True)
            downloaded_count += 1
        else:
            print(f"\033[1;31m[!] Error downloading Episode {ep_num}.\033[0m\n", flush=True)

    print(f"\n\033[1;32m==> Season download finished!\033[0m Downloaded: \033[1;36m{downloaded_count}\033[0m, Skipped: \033[1;33m{skipped_count}\033[0m (Total: {total_eps})", flush=True)
    return True

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: anicast_engine.py [continue|next-season|download|check-last-ep] [args...]")
        sys.exit(1)

    cmd = sys.argv[1]

    if cmd == "continue":
        q = " ".join(sys.argv[2:]) if len(sys.argv) > 2 else None
        target = resolve_continue_target(q)
        if target:
            print(json.dumps(target))
            sys.exit(0)
        else:
            sys.exit(1)

    elif cmd == "next-season":
        title = sys.argv[2] if len(sys.argv) > 2 else ""
        season = int(sys.argv[3]) if len(sys.argv) > 3 and sys.argv[3].isdigit() else 1
        nxt = find_next_season(title, season)
        if nxt:
            print(json.dumps(nxt))
            sys.exit(0)
        else:
            sys.exit(1)

    elif cmd == "download":
        q = sys.argv[2] if len(sys.argv) > 2 else ""
        s = sys.argv[3] if len(sys.argv) > 3 else None
        quality = os.environ.get("ANI_CAST_QUALITY", "1080p")
        ok = download_season(q, season_num=s, quality=quality)
        sys.exit(0 if ok else 1)

    elif cmd == "check-last-ep":
        # Checks if title is the final episode of its season
        title = sys.argv[2] if len(sys.argv) > 2 else ""
        anime_base, season, ep = parse_anime_title(title)
        search_q = f"{anime_base} Season {season}" if season > 1 else anime_base
        results = search_anime(search_q)
        if results:
            eps = get_episodes(results[0]["slug"])
            if eps and ep >= len(eps):
                print(json.dumps({"is_last": True, "anime_base": anime_base, "season": season, "total": len(eps)}))
                sys.exit(0)
        print(json.dumps({"is_last": False}))
        sys.exit(0)

    elif cmd == "play":
        query = sys.argv[2] if len(sys.argv) > 2 else ""
        ep_no = int(sys.argv[3]) if len(sys.argv) > 3 and sys.argv[3].isdigit() else 1
        quality = sys.argv[4] if len(sys.argv) > 4 else "1080p"
        is_dub = (sys.argv[5] == "1") if len(sys.argv) > 5 else False
        mode = "dub" if is_dub else "sub"
        if is_dub:
            os.environ["ANI_CAST_DUB"] = "1"

        print(f"\033[1;36m==>\033[0m Resolving '{query}' Episode {ep_no} via AniCast Engine...")
        results = search_anime(query)
        if not results:
            print(f"\033[1;31m[!] No anime found matching '{query}'.\033[0m")
            sys.exit(1)

        slug = results[0]["slug"]
        eps = get_episodes(slug)
        if not eps:
            print(f"\033[1;31m[!] Could not retrieve episodes for '{results[0]['title']}'.\033[0m")
            sys.exit(1)

        target_ep = next((e for e in eps if int(float(e["number"])) == ep_no), eps[0])
        stream_info = resolve_stream(target_ep["id"], mode=mode, preferred_quality=quality, anime_title=results[0]["title"])
        if not stream_info:
            print(f"\033[1;31m[!] Failed to resolve stream for Episode {ep_no}.\033[0m")
            sys.exit(1)

        title = f"{results[0]['title']} Episode {ep_no}"
        video_url = stream_info.get("video_url") or stream_info.get("master_url")
        sub_url = stream_info.get("sub_url", "")
        referer = stream_info.get("referer", "")
        origin = stream_info.get("origin", "")
        if origin:
            os.environ["ANI_CAST_ORIGIN"] = origin
            os.environ["OMNIVIEW_ORIGIN"] = origin

        mpv_chromecast = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "bin", "mpv-chromecast")
        args = [
            mpv_chromecast,
            f"--force-media-title={title}",
            video_url,
        ]
        if referer:
            args.insert(1, f"--referrer={referer}")
        if sub_url:
            args.insert(1, f"--sub-file={sub_url}")

        os.execv(mpv_chromecast, args)
