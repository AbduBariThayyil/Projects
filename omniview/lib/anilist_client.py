#!/usr/bin/env python3
"""
Fast cached AniList GraphQL client + persistent Watchlist ("My List") store.
Provides Netflix-style curated catalog rows (Trending, Airing, Popular, Top Rated,
Action, Fantasy) with instant disk-cached startup and background refresh.
"""
import os
import re
import json
import time
import threading
import requests

ANILIST_GQL = "https://graphql.anilist.co"
CACHE_DIR = os.path.expanduser("~/.cache/omniview/api_cache")
CATALOG_CACHE_FILE = os.path.join(CACHE_DIR, "anilist_catalog.json")
DETAILS_CACHE_FILE = os.path.join(CACHE_DIR, "anilist_details.json")
WATCHLIST_FILE = os.path.expanduser("~/.local/state/omniview/watchlist.json")

_CATALOG_TTL = 1800  # 30 minutes
_DETAILS_TTL = 21600  # 6 hours

_session = requests.Session()
_session.headers.update({"Content-Type": "application/json", "Accept": "application/json"})

_MEM_DETAILS = {}
_CACHE_LOCK = threading.Lock()

_MEDIA_FRAGMENT = """
fragment mediaFields on Media {
  id
  idMal
  title { romaji english native }
  description(asHtml: false)
  coverImage { extraLarge large color }
  bannerImage
  genres
  averageScore
  episodes
  status
  seasonYear
  format
  nextAiringEpisode { episode airingAt timeUntilAiring }
}
"""

_CATALOG_QUERY = _MEDIA_FRAGMENT + """
query {
  trending: Page(page: 1, perPage: 16) {
    media(type: ANIME, sort: TRENDING_DESC, isAdult: false) { ...mediaFields }
  }
  airing: Page(page: 1, perPage: 16) {
    media(type: ANIME, status: RELEASING, sort: POPULARITY_DESC, isAdult: false) { ...mediaFields }
  }
  popular: Page(page: 1, perPage: 16) {
    media(type: ANIME, sort: POPULARITY_DESC, isAdult: false) { ...mediaFields }
  }
  topRated: Page(page: 1, perPage: 16) {
    media(type: ANIME, sort: SCORE_DESC, isAdult: false) { ...mediaFields }
  }
  action: Page(page: 1, perPage: 16) {
    media(type: ANIME, genre: "Action", sort: POPULARITY_DESC, isAdult: false) { ...mediaFields }
  }
  fantasy: Page(page: 1, perPage: 16) {
    media(type: ANIME, genre: "Fantasy", sort: POPULARITY_DESC, isAdult: false) { ...mediaFields }
  }
}
"""

_SEARCH_QUERY = _MEDIA_FRAGMENT + """
query ($search: String) {
  Page(page: 1, perPage: 20) {
    media(type: ANIME, search: $search, sort: [SEARCH_MATCH, POPULARITY_DESC], isAdult: false) {
      ...mediaFields
    }
  }
}
"""

_DETAILS_QUERY = _MEDIA_FRAGMENT + """
query ($id: Int) {
  Media(id: $id, type: ANIME) {
    ...mediaFields
    duration
    studios(isMain: true) { nodes { name } }
    relations {
      edges {
        relationType
        node {
          id
          idMal
          type
          format
          status
          episodes
          seasonYear
          title { romaji english }
          coverImage { large extraLarge }
        }
      }
    }
  }
}
"""


def _clean_desc(text: str) -> str:
    if not text:
        return ""
    cleaned = re.sub(r"<[^>]+>", "", text)
    cleaned = cleaned.replace("&quot;", '"').replace("&#039;", "'").replace("&amp;", "&")
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned).strip()
    return cleaned


def normalize_media(raw: dict) -> dict:
    if not isinstance(raw, dict):
        return {}
    t_obj = raw.get("title") or {}
    eng = t_obj.get("english") or ""
    rom = t_obj.get("romaji") or ""
    title = eng or rom or t_obj.get("native") or "Unknown"
    cov = raw.get("coverImage") or {}
    poster = cov.get("extraLarge") or cov.get("large") or ""
    studios = []
    if isinstance(raw.get("studios"), dict):
        studios = [n.get("name") for n in (raw["studios"].get("nodes") or []) if n.get("name")]

    relations = []
    if isinstance(raw.get("relations"), dict):
        for edge in (raw["relations"].get("edges") or []):
            rel_type = edge.get("relationType")
            node = edge.get("node") or {}
            if node.get("type") == "ANIME" and rel_type in ("PREQUEL", "SEQUEL", "SIDE_STORY", "ALTERNATIVE"):
                nt = node.get("title") or {}
                nc = node.get("coverImage") or {}
                relations.append({
                    "relation": rel_type,
                    "anilist_id": node.get("id"),
                    "mal_id": node.get("idMal"),
                    "title": nt.get("english") or nt.get("romaji") or "",
                    "romaji": nt.get("romaji") or "",
                    "format": node.get("format") or "",
                    "year": node.get("seasonYear"),
                    "episodes_count": node.get("episodes"),
                    "poster": nc.get("extraLarge") or nc.get("large") or "",
                })

    return {
        "anilist_id": raw.get("id"),
        "mal_id": raw.get("idMal"),
        "title": title,
        "romaji": rom or title,
        "english": eng or title,
        "description": _clean_desc(raw.get("description") or ""),
        "poster": poster,
        "banner": raw.get("bannerImage") or poster,
        "accent_color": cov.get("color") or "#cba6f7",
        "genres": raw.get("genres") or [],
        "score": raw.get("averageScore"),
        "episodes_count": raw.get("episodes"),
        "status": raw.get("status") or "",
        "year": raw.get("seasonYear"),
        "format": raw.get("format") or "TV",
        "duration_min": raw.get("duration") or 24,
        "studios": studios,
        "next_airing": raw.get("nextAiringEpisode"),
        "relations": relations,
        "source": "anilist",
    }


def _post_gql(query: str, variables: dict = None, timeout: int = 8):
    try:
        payload = {"query": query}
        if variables:
            payload["variables"] = variables
        r = _session.post(ANILIST_GQL, json=payload, timeout=timeout)
        if r.status_code == 200:
            return r.json().get("data")
    except Exception:
        pass
    return None


def _read_json(path: str):
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return None


def _write_json(path: str, obj):
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = f"{path}.tmp.{os.getpid()}"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(obj, f)
        os.replace(tmp, path)
    except Exception:
        pass


def fetch_and_cache_catalog():
    data = _post_gql(_CATALOG_QUERY, timeout=10)
    if not data:
        return None

    sections = [
        ("trending", "Trending Now"),
        ("airing", "Top Airing This Season"),
        ("popular", "Most Popular"),
        ("topRated", "Critically Acclaimed"),
        ("action", "High-Octane Action"),
        ("fantasy", "Fantasy & Isekai"),
    ]
    rows = []
    spotlight = None
    for key, label in sections:
        items = [normalize_media(m) for m in ((data.get(key) or {}).get("media") or [])]
        items = [x for x in items if x.get("title")]
        if items:
            rows.append({"id": key, "title": label, "items": items})
            if not spotlight:
                with_banner = [x for x in items if x.get("banner") and x.get("banner") != x.get("poster")]
                spotlight = with_banner[0] if with_banner else items[0]

    catalog = {
        "updated_at": int(time.time()),
        "spotlight": spotlight,
        "rows": rows,
    }
    _write_json(CATALOG_CACHE_FILE, catalog)
    return catalog


def get_netflix_catalog(force_refresh: bool = False, on_refresh=None) -> dict:
    """
    Returns cached AniList catalog immediately if available on disk.
    If stale (>30m), returns stale data immediately and refreshes asynchronously via `on_refresh`.
    """
    if not force_refresh:
        cached = _read_json(CATALOG_CACHE_FILE)
        if cached and cached.get("rows"):
            age = time.time() - cached.get("updated_at", 0)
            if age > _CATALOG_TTL and on_refresh:
                def _bg():
                    fresh = fetch_and_cache_catalog()
                    if fresh:
                        on_refresh(fresh)
                threading.Thread(target=_bg, daemon=True).start()
            return cached

    return fetch_and_cache_catalog() or {"spotlight": None, "rows": []}


def search_anilist(query: str) -> list:
    if not query or not query.strip():
        return []
    data = _post_gql(_SEARCH_QUERY, {"search": query.strip()}, timeout=8)
    if not data:
        return []
    media = ((data.get("Page") or {}).get("media") or [])
    return [normalize_media(m) for m in media]


def get_anime_details(anilist_id: int) -> dict:
    if not anilist_id:
        return None
    aid = int(anilist_id)
    now = time.time()
    with _CACHE_LOCK:
        if aid in _MEM_DETAILS and _MEM_DETAILS[aid][0] > now:
            return _MEM_DETAILS[aid][1]
        disk = _read_json(DETAILS_CACHE_FILE) or {}
        if str(aid) in disk:
            entry = disk[str(aid)]
            if entry.get("expires_at", 0) > now:
                _MEM_DETAILS[aid] = (entry["expires_at"], entry["data"])
                return entry["data"]

    data = _post_gql(_DETAILS_QUERY, {"id": aid}, timeout=8)
    if not data or not data.get("Media"):
        return None
    norm = normalize_media(data["Media"])
    expires = now + _DETAILS_TTL
    with _CACHE_LOCK:
        _MEM_DETAILS[aid] = (expires, norm)
        disk = _read_json(DETAILS_CACHE_FILE) or {}
        # Bound disk cache size
        if len(disk) > 200:
            oldest = sorted(disk.keys(), key=lambda k: disk[k].get("expires_at", 0))[:60]
            for k in oldest:
                disk.pop(k, None)
        disk[str(aid)] = {"expires_at": expires, "data": norm}
        _write_json(DETAILS_CACHE_FILE, disk)
    return norm


# =============================================================================
# Persistent Watchlist ("My List")
# =============================================================================
def _item_key(item: dict) -> str:
    if item.get("anilist_id"):
        return f"al:{item['anilist_id']}"
    if item.get("miruro_id"):
        return f"mr:{item['miruro_id']}"
    return f"t:{(item.get('title') or '').strip().lower()}"


def load_watchlist() -> list:
    data = _read_json(WATCHLIST_FILE)
    if isinstance(data, list):
        return data
    return []


def is_in_watchlist(item: dict) -> bool:
    if not item:
        return False
    k = _item_key(item)
    t = (item.get("title") or "").strip().lower()
    for w in load_watchlist():
        if _item_key(w) == k or (t and (w.get("title") or "").strip().lower() == t):
            return True
    return False


def toggle_watchlist(item: dict) -> bool:
    """Adds or removes item from Watchlist. Returns True if now in watchlist, False if removed."""
    if not item:
        return False
    wl = load_watchlist()
    k = _item_key(item)
    t = (item.get("title") or "").strip().lower()
    filtered = [w for w in wl if _item_key(w) != k and not (t and (w.get("title") or "").strip().lower() == t)]
    if len(filtered) < len(wl):
        _write_json(WATCHLIST_FILE, filtered)
        return False

    saved = {
        "anilist_id": item.get("anilist_id"),
        "mal_id": item.get("mal_id"),
        "miruro_id": item.get("miruro_id"),
        "slug": item.get("slug"),
        "title": item.get("title"),
        "romaji": item.get("romaji"),
        "poster": item.get("poster"),
        "banner": item.get("banner"),
        "score": item.get("score"),
        "year": item.get("year"),
        "episodes_count": item.get("episodes_count"),
        "genres": item.get("genres") or [],
        "description": item.get("description") or "",
        "added_at": int(time.time()),
    }
    filtered.insert(0, saved)
    _write_json(WATCHLIST_FILE, filtered)
    return True
