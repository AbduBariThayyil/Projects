"""
Bounded async image caching and loading for GTK 4 textures.
Uses a fixed-size ThreadPoolExecutor so rendering 60+ Netflix poster rails
never spawns unbounded OS threads.
"""
import os
import hashlib
import urllib.request
from concurrent.futures import ThreadPoolExecutor
import gi

gi.require_version("Gtk", "4.0")
from gi.repository import Gdk, Gio, GLib

CACHE_DIR = os.path.expanduser("~/.cache/omniview/posters")
LEGACY_CACHE_DIR = os.path.expanduser("~/.cache/ani-cast/posters")
os.makedirs(CACHE_DIR, exist_ok=True)

_memory_cache = {}
_executor = ThreadPoolExecutor(max_workers=8, thread_name_prefix="poster-dl")


def _url_to_path(url: str) -> str:
    h = hashlib.md5(url.encode("utf-8")).hexdigest()
    legacy_file = os.path.join(LEGACY_CACHE_DIR, f"{h}.jpg")
    if os.path.exists(legacy_file):
        return legacy_file
    return os.path.join(CACHE_DIR, f"{h}.jpg")


def load_texture_async(url: str, callback, target_width=None, target_height=None):
    """
    Downloads and decodes image asynchronously using bounded worker pool.
    Calls `callback(texture)` on the main GLib thread via GLib.idle_add.
    """
    if not url:
        GLib.idle_add(callback, None)
        return

    if url in _memory_cache:
        GLib.idle_add(callback, _memory_cache[url])
        return

    file_path = _url_to_path(url)

    def _worker():
        try:
            if not os.path.exists(file_path) or os.path.getsize(file_path) < 100:
                req = urllib.request.Request(
                    url,
                    headers={
                        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
                        "Referer": "https://anilist.co/",
                    },
                )
                with urllib.request.urlopen(req, timeout=8) as resp:
                    data = resp.read()
                    if len(data) > 100:
                        temp_path = f"{file_path}.tmp.{os.getpid()}"
                        with open(temp_path, "wb") as f:
                            f.write(data)
                        os.replace(temp_path, file_path)

            if os.path.exists(file_path) and os.path.getsize(file_path) >= 100:
                gfile = Gio.File.new_for_path(file_path)
                texture = Gdk.Texture.new_from_file(gfile)
                if len(_memory_cache) > 250:
                    # Keep memory bounded
                    for k in list(_memory_cache.keys())[:80]:
                        _memory_cache.pop(k, None)
                _memory_cache[url] = texture
                GLib.idle_add(callback, texture)
                return
            GLib.idle_add(callback, None)
        except Exception:
            GLib.idle_add(callback, None)

    _executor.submit(_worker)
