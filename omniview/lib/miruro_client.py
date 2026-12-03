#!/usr/bin/env python3
"""
Miruro multi-provider Anime scraper & stream resolver.
Aggregates multiple anime providers (HiAnime/Sun, AnimePahe/Bun/Hop, Bee, Knob)
with AniList/MAL ID correlation, TMDB episode metadata, subtitles, and skipTimes.
Uses a safe pure-Python recursive-descent parser for SvelteKit hydration blocks (zero eval).
"""
import re
import time
import urllib.parse
import requests

MIRURO_BASE = "https://miruro.cx"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)

_session = requests.Session()
_session.headers.update({"User-Agent": USER_AGENT, "Accept": "text/html,application/json,*/*"})

# Simple thread-safe in-memory cache: key -> (expires_at, data)
_MEM_CACHE = {}


def _cache_get(key):
    entry = _MEM_CACHE.get(key)
    if entry and entry[0] > time.time():
        return entry[1]
    return None


def _cache_set(key, data, ttl=300):
    _MEM_CACHE[key] = (time.time() + ttl, data)


def _fetch_html(url, timeout=10):
    try:
        r = _session.get(url, timeout=timeout)
        if r.status_code == 200:
            return r.content.decode("utf-8", errors="replace")
    except Exception:
        pass
    return ""


class _JSParser:
    """Safe recursive-descent parser for SvelteKit devalue/JS literal payloads."""

    def __init__(self, s: str, pos: int = 0, env: dict = None):
        self.s = s
        self.n = len(s)
        self.i = pos
        self.env = env if env is not None else {}

    def skip_ws(self):
        s, n = self.s, self.n
        while self.i < n and s[self.i] in " \t\r\n":
            self.i += 1

    def parse_str(self):
        s, n = self.s, self.n
        quote = s[self.i]
        self.i += 1
        out = []
        while self.i < n:
            ch = s[self.i]
            if ch == "\\":
                self.i += 1
                if self.i >= n:
                    break
                esc = s[self.i]
                if esc == "n":
                    out.append("\n")
                elif esc == "r":
                    out.append("\r")
                elif esc == "t":
                    out.append("\t")
                elif esc == "u" and self.i + 4 < n:
                    try:
                        out.append(chr(int(s[self.i + 1 : self.i + 5], 16)))
                        self.i += 4
                    except Exception:
                        out.append(esc)
                elif esc == "x" and self.i + 2 < n:
                    try:
                        out.append(chr(int(s[self.i + 1 : self.i + 3], 16)))
                        self.i += 2
                    except Exception:
                        out.append(esc)
                else:
                    out.append(esc)
                self.i += 1
            elif ch == quote:
                self.i += 1
                return "".join(out)
            else:
                out.append(ch)
                self.i += 1
        return "".join(out)

    def parse_val(self):
        self.skip_ws()
        if self.i >= self.n:
            return None
        s, n = self.s, self.n
        ch = s[self.i]

        if ch == "{":
            self.i += 1
            obj = {}
            while self.i < n:
                self.skip_ws()
                if self.i < n and s[self.i] == "}":
                    self.i += 1
                    return obj
                if self.i < n and s[self.i] in "\"'":
                    k = self.parse_str()
                else:
                    k_start = self.i
                    while self.i < n and (s[self.i].isalnum() or s[self.i] in "_$"):
                        self.i += 1
                    k = s[k_start : self.i]
                    if not k:
                        # Recover from unexpected char
                        self.i += 1
                        continue
                self.skip_ws()
                if self.i < n and s[self.i] == ":":
                    self.i += 1
                val = self.parse_val()
                obj[k] = val
                self.skip_ws()
                if self.i < n and s[self.i] == ",":
                    self.i += 1
            return obj

        if ch == "[":
            self.i += 1
            arr = []
            while self.i < n:
                self.skip_ws()
                if self.i < n and s[self.i] == "]":
                    self.i += 1
                    return arr
                if self.i < n and s[self.i] == ",":
                    arr.append(None)
                    self.i += 1
                    continue
                arr.append(self.parse_val())
                self.skip_ws()
                if self.i < n and s[self.i] == ",":
                    self.i += 1
            return arr

        if ch in "\"'":
            return self.parse_str()

        if ch in "-0123456789":
            num_start = self.i
            if s[self.i] == "-":
                self.i += 1
            while self.i < n and (s[self.i].isdigit() or s[self.i] in ".eE+-"):
                self.i += 1
            num_s = s[num_start : self.i]
            try:
                return float(num_s) if ("." in num_s or "e" in num_s.lower()) else int(num_s)
            except Exception:
                return num_s

        # Identifier / keyword / hoisted ref (e.g. a, void 0, new Date(...), Array(37), T[0])
        id_start = self.i
        while self.i < n and (s[self.i].isalnum() or s[self.i] in "_$"):
            self.i += 1
        word = s[id_start : self.i]

        if not word:
            # Never stall on unexpected token characters (e.g., stray parentheses/operators)
            self.i += 1
            return None

        if word == "true":
            return True
        if word == "false":
            return False
        if word in ("null", "undefined"):
            return None
        if word == "void":
            self.skip_ws()
            _ = self.parse_val()
            return None
        if word == "Array":
            self.skip_ws()
            if self.i < n and s[self.i] == "(":
                self.i += 1
                sz = self.parse_val()
                self.skip_ws()
                if self.i < n and s[self.i] == ")":
                    self.i += 1
                if isinstance(sz, int) and 0 <= sz <= 10000:
                    return [None] * sz
                return []
            return []
        if word == "new":
            self.skip_ws()
            cls_start = self.i
            while self.i < n and s[self.i] not in " \t\r\n(,;}]":
                self.i += 1
            cls_name = s[cls_start : self.i]
            if self.i < n and s[self.i] == "(":
                self.i += 1
                arg = self.parse_val()
                self.skip_ws()
                if self.i < n and s[self.i] == ")":
                    self.i += 1
                if cls_name == "Array" and isinstance(arg, int) and 0 <= arg <= 10000:
                    return [None] * arg
                return arg
            return None

        # Handle indexed access like T[0]
        if self.i < n and s[self.i] == "[":
            self.i += 1
            idx_val = self.parse_val()
            self.skip_ws()
            if self.i < n and s[self.i] == "]":
                self.i += 1
            container = self.env.get(word)
            if isinstance(container, list) and isinstance(idx_val, int) and 0 <= idx_val < len(container):
                return container[idx_val]
            return None

        if word in self.env:
            return self.env[word]
        return word


def _parse_svelte_block(script_body: str):
    """
    Parses a SvelteKit `__sveltekit_*.resolve(..., () => ...)` script block cleanly.
    Handles hoisted IIFE `(function(params){ assignments; return val }(args))` safely.
    """
    env = {}
    ret_idx = script_body.find("return ")
    if ret_idx == -1:
        return None

    # Find initial args passed at end of IIFE: `}(arg1,arg2,...)))`
    call_m = re.search(r"\}\((.*)\)\)\)\s*;?\s*$", script_body, re.DOTALL)
    params_m = re.search(r"\(function\(([^)]*)\)\{", script_body)
    if params_m and call_m:
        param_names = [p.strip() for p in params_m.group(1).split(",") if p.strip()]
        args_parser = _JSParser(f"[{call_m.group(1)}]", 0, env)
        arg_vals = args_parser.parse_val() or []
        for idx, pname in enumerate(param_names):
            env[pname] = arg_vals[idx] if idx < len(arg_vals) else {}

        # Execute simple assignments `var.prop = expr;` or `var[idx] = expr;` before `return `
        stmts_start = params_m.end()
        stmts_str = script_body[stmts_start:ret_idx]
        p = _JSParser(stmts_str, 0, env)
        while p.i < p.n:
            p.skip_ws()
            if p.i >= p.n:
                break
            if stmts_str[p.i] == ";":
                p.i += 1
                continue
            v_start = p.i
            while p.i < p.n and (stmts_str[p.i].isalnum() or stmts_str[p.i] in "_$"):
                p.i += 1
            var_name = stmts_str[v_start : p.i]
            if not var_name:
                p.i += 1
                continue
            p.skip_ws()
            if p.i < p.n and stmts_str[p.i] == ".":
                p.i += 1
                pr_start = p.i
                while p.i < p.n and (stmts_str[p.i].isalnum() or stmts_str[p.i] in "_$"):
                    p.i += 1
                prop_name = stmts_str[pr_start : p.i]
                p.skip_ws()
                if p.i < p.n and stmts_str[p.i] == "=":
                    p.i += 1
                    val = p.parse_val()
                    target = env.setdefault(var_name, {})
                    if isinstance(target, dict):
                        target[prop_name] = val
            elif p.i < p.n and stmts_str[p.i] == "[":
                p.i += 1
                idx_val = p.parse_val()
                p.skip_ws()
                if p.i < p.n and stmts_str[p.i] == "]":
                    p.i += 1
                p.skip_ws()
                if p.i < p.n and stmts_str[p.i] == "=":
                    p.i += 1
                    val = p.parse_val()
                    target = env.get(var_name)
                    if isinstance(target, list) and isinstance(idx_val, int):
                        while len(target) <= idx_val:
                            target.append(None)
                        target[idx_val] = val
            else:
                # Skip unrecognized token chunk until next ';'
                while p.i < p.n and stmts_str[p.i] != ";":
                    if stmts_str[p.i] in "\"'":
                        p.parse_str()
                    else:
                        p.i += 1

    ret_parser = _JSParser(script_body, ret_idx + len("return "), env)
    return ret_parser.parse_val()


def _extract_watch_data(html: str) -> dict:
    """Extracts episodes and tracks blocks from Miruro watch page HTML."""
    result = {"episodes": [], "tracks": []}
    for m in re.finditer(r"<script[^>]*>(__sveltekit_[^<]+)</script>", html):
        body = m.group(1)
        if "episodes:[" in body:
            parsed = _parse_svelte_block(body)
            if isinstance(parsed, list) and parsed:
                for node in parsed:
                    if isinstance(node, dict) and "episodes" in node:
                        result["episodes"] = node.get("episodes") or []
        elif "tracks:[" in body:
            parsed = _parse_svelte_block(body)
            if isinstance(parsed, list) and parsed:
                for node in parsed:
                    if isinstance(node, dict) and "tracks" in node:
                        result["tracks"] = node.get("tracks") or []
    return result


def search_miruro(query: str) -> list:
    """Searches Miruro and returns normalized anime items with AniList/MAL IDs."""
    if not query or not query.strip():
        return []
    q = query.strip()
    cache_key = f"search:{q.lower()}"
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached

    url = f"{MIRURO_BASE}/search?q={urllib.parse.quote(q)}"
    html = _fetch_html(url, timeout=10)
    if not html:
        return []

    idx = html.find("items:[")
    if idx == -1:
        return []

    parser = _JSParser(html, idx + len("items:"))
    items = parser.parse_val()
    if not isinstance(items, list):
        return []

    results = []
    seen = set()
    for it in items:
        if not isinstance(it, dict):
            continue
        mid = it.get("id")
        if not mid or mid in seen:
            continue
        seen.add(mid)

        title_obj = it.get("title") or {}
        if isinstance(title_obj, dict):
            title = title_obj.get("english") or title_obj.get("romaji") or title_obj.get("userPreferred") or ""
            romaji = title_obj.get("romaji") or title
        else:
            title = str(title_obj)
            romaji = title

        ext = it.get("external_ids") or {}
        anilist_ids = ext.get("anilist") or []
        mal_ids = ext.get("mal") or []
        anilist_id = int(anilist_ids[0]) if anilist_ids and str(anilist_ids[0]).isdigit() else None
        mal_id = int(mal_ids[0]) if mal_ids and str(mal_ids[0]).isdigit() else None

        cov = it.get("cover_image") or it.get("coverImage") or {}
        poster = ""
        if isinstance(cov, dict):
            poster = cov.get("extraLarge") or cov.get("large") or cov.get("medium") or ""
        elif isinstance(cov, str):
            poster = cov

        results.append({
            "miruro_id": mid,
            "slug": mid,
            "id": mid,
            "title": title,
            "romaji": romaji,
            "anilist_id": anilist_id,
            "mal_id": mal_id,
            "poster": poster,
            "banner": it.get("banner_image") or "",
            "format": it.get("format") or "",
            "year": it.get("season_year") or it.get("year"),
            "episodes_count": it.get("episodes"),
            "source": "miruro",
        })

    _cache_set(cache_key, results, ttl=600)
    return results


def find_miruro_match(title: str, anilist_id: int = None, mal_id: int = None) -> dict:
    """Finds the best Miruro entry matching an AniList/MAL ID or title."""
    candidates = search_miruro(title)
    if anilist_id:
        for c in candidates:
            if c.get("anilist_id") == int(anilist_id):
                return c
    if mal_id:
        for c in candidates:
            if c.get("mal_id") == int(mal_id):
                return c
    return candidates[0] if candidates else None


def get_miruro_episodes(miruro_id: str) -> list:
    """Fetches enriched episode list (with titles, stills, descriptions, durations) from Miruro."""
    if not miruro_id:
        return []
    cache_key = f"eps:{miruro_id}"
    cached = _cache_get(cache_key)
    if cached is not None:
        return cached

    url = f"{MIRURO_BASE}/watch/{miruro_id}/x?ep=1"
    html = _fetch_html(url, timeout=10)
    if not html:
        return []

    data = _extract_watch_data(html)
    raw_eps = data.get("episodes") or []
    episodes = []
    seen = set()
    for ep in raw_eps:
        if not isinstance(ep, dict):
            continue
        num = ep.get("number")
        if num is None:
            continue
        num_str = str(int(num) if isinstance(num, (int, float)) and float(num).is_integer() else num)
        if num_str in seen:
            continue
        seen.add(num_str)
        episodes.append({
            "number": num_str,
            "id": f"miruro:{miruro_id}:{num_str}",
            "title": ep.get("title") or f"Episode {num_str}",
            "image": ep.get("image") or "",
            "description": ep.get("description") or "",
            "duration": ep.get("duration") or 0,
            "filler": bool(ep.get("filler", False)),
            "air_date": ep.get("airDate") or "",
        })

    # Sort numerically
    try:
        episodes.sort(key=lambda e: float(e["number"]))
    except Exception:
        pass

    if episodes:
        _cache_set(cache_key, episodes, ttl=600)
    return episodes


def _verify_stream_url(url: str, headers: dict) -> dict:
    """Checks that an HLS/MP4 URL is alive and parses quality variants if master m3u8."""
    hdrs = {"User-Agent": USER_AGENT}
    if headers:
        hdrs.update({k: v for k, v in headers.items() if v})
    try:
        r = _session.get(url, headers=hdrs, timeout=6)
        if r.status_code != 200:
            return None
        txt = r.text
        if "#EXTM3U" not in txt[:80]:
            return {"alive": True, "is_master": False, "qualities": []}
        has_audio = "#EXT-X-MEDIA:TYPE=AUDIO" in txt
        qualities = []
        lines = txt.splitlines()
        for i, line in enumerate(lines):
            if line.startswith("#EXT-X-STREAM-INF"):
                q_label = "Auto"
                if "RESOLUTION=" in line:
                    q_label = line.split("RESOLUTION=")[1].split(",")[0].split("x")[-1] + "p"
                if i + 1 < len(lines):
                    nxt = lines[i + 1].strip()
                    if nxt and not nxt.startswith("#"):
                        qualities.append((q_label, urllib.parse.urljoin(url, nxt)))
        return {"alive": True, "is_master": has_audio, "qualities": qualities}
    except Exception:
        return None


def resolve_miruro_stream(
    miruro_id: str,
    ep_num: str,
    mode: str = "sub",
    preferred_quality: str = "1080p",
    preferred_provider: str = None,
) -> dict:
    """
    Resolves playable HLS/video stream from Miruro across all providers
    (HiAnime/Sun, AnimePahe/Bun/Hop, Bee, Knob).
    When mode='dub', iterates through ALL dub providers so AnimePahe/AnimeKai dubs
    work seamlessly even when HiAnime lacks a dub!
    """
    url = f"{MIRURO_BASE}/watch/{miruro_id}/x?ep={ep_num}"
    cache_key = f"watch_html:{miruro_id}:{ep_num}"
    html = _cache_get(cache_key)
    if not html:
        html = _fetch_html(url, timeout=10)
        if html:
            _cache_set(cache_key, html, ttl=180)
    if not html:
        return None

    data = _extract_watch_data(html)
    tracks = data.get("tracks") or []
    if not tracks:
        return None

    wanted_kinds = ["dub"] if mode == "dub" else ["ssub", "sub"]
    fallback_kinds = [] if mode == "dub" else ["dub"]

    for kinds_group in (wanted_kinds, fallback_kinds):
        for kind in kinds_group:
            track_obj = next((t for t in tracks if isinstance(t, dict) and t.get("track") == kind), None)
            if not track_obj:
                continue
            providers = track_obj.get("providers") or []
            if preferred_provider:
                providers = sorted(
                    providers,
                    key=lambda p: 0 if (isinstance(p, dict) and p.get("provider") == preferred_provider) else 1,
                )

            for prov in providers:
                if not isinstance(prov, dict):
                    continue
                prov_name = prov.get("provider") or "unknown"
                raw_skip = prov.get("skipTimes")
                skip_times = {}
                if isinstance(raw_skip, list):
                    for st_item in raw_skip:
                        if isinstance(st_item, dict) and st_item.get("kind"):
                            skip_times[st_item["kind"]] = {
                                "start": float(st_item.get("start") or 0),
                                "end": float(st_item.get("end") or 0),
                            }
                elif isinstance(raw_skip, dict):
                    skip_times = raw_skip

                # Pick English subtitle from provider or server
                prov_sub = ""
                for s in (prov.get("subtitles") or []):
                    if isinstance(s, dict):
                        lang = (s.get("language") or "").lower()
                        lbl = (s.get("label") or "").lower()
                        if lang.startswith("en") or "english" in lbl:
                            if s.get("default") or not prov_sub:
                                prov_sub = s.get("file") or ""

                servers = prov.get("servers") or []
                for srv in servers:
                    if not isinstance(srv, dict):
                        continue
                    srv_headers = srv.get("headers") if isinstance(srv.get("headers"), dict) else {}
                    referer = srv_headers.get("Referer") or ""
                    origin = srv_headers.get("Origin") or ""

                    srv_sub = prov_sub
                    if not srv_sub:
                        for s in (srv.get("subtitles") or []):
                            if isinstance(s, dict):
                                lang = (s.get("language") or "").lower()
                                lbl = (s.get("label") or "").lower()
                                if lang.startswith("en") or "english" in lbl:
                                    srv_sub = s.get("file") or ""
                                    break

                    streams = srv.get("streams") or []
                    # Sort direct HLS streams first, prefer preferred_quality if explicit
                    hls_streams = [
                        st for st in streams
                        if isinstance(st, dict) and st.get("url") and not st.get("embed")
                    ]
                    if not hls_streams:
                        continue

                    pref = (preferred_quality or "1080p").lower().rstrip("p")
                    hls_streams.sort(
                        key=lambda st: 0 if (st.get("quality") and pref in str(st.get("quality")).lower()) else 1
                    )

                    for st in hls_streams:
                        stream_url = st.get("url")
                        check = _verify_stream_url(stream_url, srv_headers)
                        if not check:
                            continue

                        target_url = stream_url
                        if check["qualities"] and not check["is_master"]:
                            matched = [u for q, u in check["qualities"] if pref in q.lower()]
                            target_url = matched[0] if matched else check["qualities"][0][1]

                        return {
                            "video_url": stream_url if check["is_master"] else target_url,
                            "master_url": stream_url,
                            "sub_url": srv_sub,
                            "referer": referer,
                            "origin": origin,
                            "headers": srv_headers,
                            "skip_times": skip_times,
                            "provider": f"miruro:{prov_name}",
                            "track_kind": kind,
                            "server": srv.get("server") or "",
                        }
    return None
