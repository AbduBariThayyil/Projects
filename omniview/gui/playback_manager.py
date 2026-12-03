"""
Playback coordinator for AniCast.
Handles streaming to TV (via hls_streamer.py) and local screen (via MPV with IPC socket),
saving resume state, and auto-advancing across episodes and seasons.
"""
import os
import sys
import time
import socket
import json
import signal
import subprocess
import threading
import gi

gi.require_version("GLib", "2.0")
from gi.repository import GLib

# Add parent lib to sys.path for anicast_engine
LIB_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "lib"))
if LIB_DIR not in sys.path:
    sys.path.insert(0, LIB_DIR)

import anicast_engine
import movies_engine

RESUME_FILE = os.path.expanduser("~/.local/state/omniview/resume_state.json")
LEGACY_RESUME_FILE = os.path.expanduser("~/.local/state/ani-cast/resume_state.json")
CAST_CTL_FILE = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "omniview_cast_ctl.json")
LOCAL_HLS = os.path.abspath(os.path.join(LIB_DIR, "hls_streamer.py"))
HLS_STREAMER_PY = LOCAL_HLS if os.path.exists(LOCAL_HLS) else os.path.expanduser("~/Videos/Anime/hls_streamer.py")


def save_resume_state(title: str, position: float, duration: float = 0.0, finished: bool = False):
    if not title:
        return
    try:
        os.makedirs(os.path.dirname(RESUME_FILE), exist_ok=True)
        data = anicast_engine.load_resume_state()
        data[title.strip()] = {
            "title": title.strip(),
            "position": round(max(0.0, position), 1),
            "duration": round(duration, 1) if duration else 0.0,
            "finished": bool(finished),
            "updated_at": int(time.time()),
        }
        temp_file = f"{RESUME_FILE}.tmp.{os.getpid()}"
        with open(temp_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
        os.replace(temp_file, RESUME_FILE)
    except Exception:
        pass


def get_resume_position(title: str) -> float:
    data = anicast_engine.load_resume_state()
    for k, v in data.items():
        if k.strip().lower() == title.strip().lower():
            if not v.get("finished", False):
                pos = float(v.get("position", 0.0))
                dur = float(v.get("duration", 0.0))
                if dur > 0 and (pos >= (dur - 25.0) or pos >= (dur * 0.92)):
                    return 0.0
                return pos
            return 0.0
    return 0.0


class PlaybackManager:
    def __init__(self, on_status_change=None, on_auto_advance=None):
        self.on_status_change = on_status_change
        self.on_auto_advance = on_auto_advance
        self.player_view = None

        self.current_process = None
        self.current_proc_type = None  # "embedded", "mpv", or "cast"
        self.current_title = None
        self.current_anime = None
        self.current_season = 1
        self.current_ep = 1
        self.current_ep_id = None
        self.current_episodes_list = []
        self.current_device = None
        self.current_mode = "sub"
        self.current_quality = "1080p"
        self.current_stream_info = None
        self.current_play_kind = None  # "anime", "movie", "tv", "local"
        self.current_imdb_id = None
        self.current_file_path = None

        self._stop_requested = False
        self._ipc_thread = None

    def set_player_view(self, player_view):
        self.player_view = player_view

    def is_playing(self) -> bool:
        if self.current_proc_type == "embedded":
            return True
        return self.current_process is not None and self.current_process.poll() is None

    def get_cast_control_port(self):
        if os.path.exists(CAST_CTL_FILE):
            try:
                with open(CAST_CTL_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                return int(data.get("port", 0))
            except Exception:
                pass
        return 0

    def send_cast_command(self, cmd: str, val=None):
        port = self.get_cast_control_port()
        if not port:
            return
        def _send():
            try:
                import urllib.request, urllib.parse
                url = f"http://127.0.0.1:{port}/control?cmd={urllib.parse.quote(cmd)}"
                if val is not None:
                    url += f"&val={urllib.parse.quote(str(val))}"
                urllib.request.urlopen(url, timeout=1.5).read()
            except Exception:
                pass
        threading.Thread(target=_send, daemon=True).start()

    def get_cast_status(self, callback):
        port = self.get_cast_control_port()
        if not port:
            return
        def _poll():
            try:
                import urllib.request
                data = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{port}/status", timeout=1.0).read().decode("utf-8"))
                GLib.idle_add(callback, data)
            except Exception:
                pass
        threading.Thread(target=_poll, daemon=True).start()

    def stop_playback(self):
        self._stop_requested = True
        if self.current_proc_type == "embedded" and self.player_view:
            GLib.idle_add(self.player_view.stop_local)
        if self.current_process and self.current_process.poll() is None:
            try:
                self.current_process.terminate()
                self.current_process.wait(timeout=1.8)
            except Exception:
                try:
                    self.current_process.kill()
                except Exception:
                    pass
        try:
            if os.path.exists(CAST_CTL_FILE):
                os.remove(CAST_CTL_FILE)
        except Exception:
            pass
        self.current_process = None
        self.current_proc_type = None
        if self.on_status_change:
            GLib.idle_add(self.on_status_change, "stopped", None)

    def play_episode(
        self,
        anime_title: str,
        season_num: int,
        episode_num: int,
        ep_id: str,
        episodes_list: list,
        target_device: dict = None,
        mode: str = "sub",
        quality: str = "1080p",
        explicit_start_time: float = None,
    ):
        """
        Resolves stream and starts playback on target_device (defaults to local screen).
        Runs in background thread so UI doesn't hitch.
        """
        self.stop_playback()
        self._stop_requested = False

        if not target_device:
            target_device = {
                "name": "This Device (Local Screen / MPV)",
                "id": "local",
                "ip": "127.0.0.1",
                "model": "Local Screen",
                "is_local": True,
            }

        base_anime, _, _ = anicast_engine.parse_anime_title(anime_title)
        self.current_play_kind = "anime"
        self.current_anime = base_anime
        self.current_season = season_num
        self.current_ep = episode_num
        self.current_ep_id = ep_id
        self.current_episodes_list = episodes_list
        self.current_device = target_device
        self.current_mode = mode
        self.current_quality = quality

        full_title = (
            f"{base_anime} Season {season_num} Episode {episode_num}"
            if season_num > 1
            else f"{base_anime} Episode {episode_num}"
        )
        self.current_title = full_title

        ep_meta = None
        for ep in (episodes_list or []):
            try:
                if int(float(ep.get("number", -1))) == int(episode_num):
                    ep_meta = ep
                    break
            except Exception:
                pass
        ep_sub_title = (ep_meta or {}).get("title") or f"Episode {episode_num}"
        subtitle_meta = f"Season {season_num} • {ep_sub_title} ({quality} • {mode.upper()})"

        has_next, next_title = self._peek_next_episode()

        if self.on_status_change:
            GLib.idle_add(self.on_status_change, "loading", full_title)

        def _worker():
            try:
                season_title = f"{base_anime} Season {season_num}" if season_num > 1 else base_anime
                # 1. Resolve stream across Miruro/AnimePahe + HiAnime (preserving season title)
                stream_info = anicast_engine.resolve_stream(
                    ep_id, mode=mode, preferred_quality=quality, anime_title=season_title
                )
                if not stream_info:
                    if self.on_status_change:
                        GLib.idle_add(self.on_status_change, "error", f"Could not resolve stream for {full_title}")
                    return

                if self._stop_requested:
                    return

                self.current_stream_info = stream_info
                vid_url = stream_info["video_url"]
                master_url = stream_info.get("master_url") or vid_url
                referer = stream_info.get("referer", "")
                origin = stream_info.get("origin", "")
                sub_url = stream_info.get("sub_url", "")
                skip_times = stream_info.get("skip_times") or {}
                prov = stream_info.get("provider") or ""
                meta_full = f"{subtitle_meta} • {prov}" if prov else subtitle_meta

                # Pre-fetch next episode in background while user watches current episode
                nxt_ep_obj = self._find_next_ep_obj()
                if nxt_ep_obj:
                    anicast_engine.prefetch_stream_async(
                        nxt_ep_obj["id"], mode=mode, preferred_quality=quality, anime_title=season_title
                    )

                # 2. Determine start time
                start_time = explicit_start_time
                if start_time is None:
                    start_time = get_resume_position(full_title)
                    if start_time > 5.0:
                        start_time = max(0.0, start_time - 2.0)
                    else:
                        start_time = 0.0

                is_local = target_device.get("is_local", True)

                if is_local:
                    self._play_local_embedded_or_mpv(
                        vid_url,
                        referer,
                        origin,
                        sub_url,
                        full_title,
                        meta_full,
                        start_time,
                        skip_times=skip_times,
                        has_next_ep=has_next,
                        next_ep_title=next_title,
                    )
                else:
                    self._play_chromecast(
                        master_url, referer, sub_url, full_title, start_time, target_device, origin=origin
                    )

            except Exception as e:
                if self.on_status_change:
                    GLib.idle_add(self.on_status_change, "error", str(e))

        thread = threading.Thread(target=_worker, daemon=True)
        thread.start()

    def _find_next_ep_obj(self):
        next_ep_num = self.current_ep + 1
        for ep in (self.current_episodes_list or []):
            try:
                if int(float(ep["number"])) == next_ep_num:
                    return ep
            except Exception:
                pass
        return None

    def _peek_next_episode(self):
        ep = self._find_next_ep_obj()
        if ep:
            t = ep.get("title") or f"Episode {ep['number']}"
            return True, f"Episode {ep['number']}: {t}"
        return False, ""

    def step_episode(self, delta: int):
        target_num = self.current_ep + delta
        for ep in (self.current_episodes_list or []):
            try:
                if int(float(ep["number"])) == target_num:
                    self.play_episode(
                        self.current_anime,
                        self.current_season,
                        target_num,
                        ep["id"],
                        self.current_episodes_list,
                        self.current_device,
                        mode=self.current_mode,
                        quality=self.current_quality,
                        explicit_start_time=0.0,
                    )
                    return True
            except Exception:
                pass
        return False

    def handoff_playback_target(self, target_device: dict, resume_pos: float = 0.0):
        """Hot-swaps active playback between embedded laptop player and Chromecast TV."""
        if not self.current_stream_info and self.current_play_kind != "local":
            return
        self.stop_playback()
        self._stop_requested = False
        self.current_device = target_device
        is_local = target_device.get("is_local", True)
        pos = max(0.0, float(resume_pos or 0.0))

        if self.current_play_kind == "local" and self.current_file_path:
            if is_local:
                self._play_local_embedded_or_mpv(
                    self.current_file_path, "", "", "", self.current_title, "Local File", pos
                )
            else:
                self._play_chromecast(self.current_file_path, "", "", self.current_title, pos, target_device)
            return

        info = self.current_stream_info or {}
        vid_url = info.get("video_url") or ""
        master_url = info.get("master_url") or vid_url
        referer = info.get("referer", "")
        origin = info.get("origin", "")
        sub_url = info.get("sub_url", "")
        has_next, next_title = self._peek_next_episode()

        if is_local:
            self._play_local_embedded_or_mpv(
                vid_url,
                referer,
                origin,
                sub_url,
                self.current_title,
                f"{self.current_quality} • {self.current_mode.upper()}",
                pos,
                skip_times=info.get("skip_times") or {},
                has_next_ep=has_next,
                next_ep_title=next_title,
            )
        else:
            self._play_chromecast(master_url, referer, sub_url, self.current_title, pos, target_device, origin=origin)

    def play_movie(self, imdb_id: str, title: str, target_device: dict = None):
        """Streams a mainstream movie locally or to Chromecast."""
        self.stop_playback()
        self._stop_requested = False
        if not target_device:
            target_device = {
                "name": "This Device (Local Screen / MPV)",
                "id": "local",
                "ip": "127.0.0.1",
                "is_local": True,
            }
        self.current_play_kind = "movie"
        self.current_imdb_id = imdb_id
        self.current_title = title
        self.current_device = target_device
        if self.on_status_change:
            GLib.idle_add(self.on_status_change, "loading", title)

        def _worker():
            try:
                stream_info = movies_engine.resolve_movie_stream(imdb_id, title)
                self.current_stream_info = stream_info
                start_time = get_resume_position(title)
                is_local = target_device.get("is_local", True)
                if is_local:
                    self._play_local_embedded_or_mpv(
                        stream_info["video_url"],
                        stream_info.get("referer", ""),
                        stream_info.get("origin", ""),
                        stream_info.get("sub_url", ""),
                        title,
                        "Movie",
                        start_time,
                    )
                else:
                    self._play_chromecast(
                        stream_info.get("master_url") or stream_info["video_url"],
                        stream_info.get("referer", ""),
                        stream_info.get("sub_url", ""),
                        title,
                        start_time,
                        target_device,
                        origin=stream_info.get("origin", ""),
                    )
            except Exception as e:
                if self.on_status_change:
                    GLib.idle_add(self.on_status_change, "error", str(e))

        threading.Thread(target=_worker, daemon=True).start()

    def play_tv_show(self, imdb_id: str, season_num: int, episode_num: int, title: str, target_device: dict = None):
        """Streams a TV series episode locally or to Chromecast."""
        self.stop_playback()
        self._stop_requested = False
        if not target_device:
            target_device = {
                "name": "This Device (Local Screen / MPV)",
                "id": "local",
                "ip": "127.0.0.1",
                "is_local": True,
            }
        full_title = f"{title} S{season_num:02d}E{episode_num:02d}"
        self.current_play_kind = "tv"
        self.current_imdb_id = imdb_id
        self.current_title = full_title
        self.current_device = target_device
        if self.on_status_change:
            GLib.idle_add(self.on_status_change, "loading", full_title)

        def _worker():
            try:
                stream_info = movies_engine.resolve_tv_stream(imdb_id, season_num, episode_num, title)
                self.current_stream_info = stream_info
                start_time = get_resume_position(full_title)
                is_local = target_device.get("is_local", True)
                if is_local:
                    self._play_local_embedded_or_mpv(
                        stream_info["video_url"],
                        stream_info.get("referer", ""),
                        stream_info.get("origin", ""),
                        stream_info.get("sub_url", ""),
                        full_title,
                        f"TV Show • S{season_num:02d}E{episode_num:02d}",
                        start_time,
                    )
                else:
                    self._play_chromecast(
                        stream_info.get("master_url") or stream_info["video_url"],
                        stream_info.get("referer", ""),
                        stream_info.get("sub_url", ""),
                        full_title,
                        start_time,
                        target_device,
                        origin=stream_info.get("origin", ""),
                    )
            except Exception as e:
                if self.on_status_change:
                    GLib.idle_add(self.on_status_change, "error", str(e))

        threading.Thread(target=_worker, daemon=True).start()

    def play_local_file(self, file_path: str, title: str = None, target_device: dict = None):
        """Plays a local media file in MPV or casts to TV."""
        self.stop_playback()
        self._stop_requested = False
        if not target_device:
            target_device = {
                "name": "This Device (Local Screen / MPV)",
                "id": "local",
                "ip": "127.0.0.1",
                "is_local": True,
            }
        clean_title = title or os.path.basename(file_path).rsplit(".", 1)[0]
        self.current_play_kind = "local"
        self.current_file_path = file_path
        self.current_title = clean_title
        self.current_device = target_device
        if self.on_status_change:
            GLib.idle_add(self.on_status_change, "loading", clean_title)

        def _worker():
            try:
                start_time = get_resume_position(clean_title)
                is_local = target_device.get("is_local", True)
                if is_local:
                    self._play_local_embedded_or_mpv(file_path, "", "", "", clean_title, "Local Library", start_time)
                else:
                    self._play_chromecast(file_path, "", "", clean_title, start_time, target_device)
            except Exception as e:
                if self.on_status_change:
                    GLib.idle_add(self.on_status_change, "error", str(e))

        threading.Thread(target=_worker, daemon=True).start()

    def _play_local_embedded_or_mpv(
        self,
        video_url,
        referer,
        origin,
        sub_url,
        title,
        subtitle_meta,
        start_time,
        skip_times=None,
        has_next_ep=False,
        next_ep_title="",
    ):
        if self.player_view is not None:
            self.current_proc_type = "embedded"

            def _launch_ui():
                if self._stop_requested:
                    return False
                self.player_view.play_stream(
                    title=title,
                    subtitle_meta=subtitle_meta,
                    video_url=video_url,
                    referer=referer,
                    origin=origin,
                    sub_url=sub_url,
                    mode=self.current_mode,
                    start_time=start_time,
                    skip_times=skip_times,
                    has_next_ep=has_next_ep,
                    next_ep_title=next_ep_title,
                )
                if self.on_status_change:
                    self.on_status_change("playing", title)
                return False

            GLib.idle_add(_launch_ui)
            return

        self._play_local_mpv(video_url, referer, sub_url, title, start_time, origin=origin)

    def _play_local_mpv(self, video_url, referer, sub_url, title, start_time, origin=""):
        runtime_dir = os.environ.get("XDG_RUNTIME_DIR", "/tmp")
        sock_path = os.path.join(runtime_dir, f"anicast_mpv_{os.getpid()}_{int(time.time())}.sock")
        if os.path.exists(sock_path):
            try:
                os.remove(sock_path)
            except Exception:
                pass

        alang = "eng,en,English" if self.current_mode == "dub" else "jpn,ja,Japanese"
        cmd = [
            "mpv",
            f"--input-ipc-server={sock_path}",
            f"--force-media-title={title}",
            f"--referrer={referer}",
            "--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
            "--demuxer-lavf-o=allowed_segment_extensions=ALL",
            f"--alang={alang}",
            "--keep-open=no",
        ]
        if origin:
            cmd.append(f"--http-header-fields=Origin: {origin}")
        if sub_url:
            cmd.append(f"--sub-file={sub_url}")
        if start_time and start_time > 0:
            cmd.append(f"--start={start_time}")
        cmd.append(video_url)

        proc = subprocess.Popen(cmd)
        self.current_process = proc
        self.current_proc_type = "mpv"

        if self.on_status_change:
            GLib.idle_add(self.on_status_change, "playing", title)

        # Monitor MPV playback via IPC socket in background
        def _monitor_ipc():
            last_pos = start_time or 0.0
            last_dur = 0.0
            last_saved_pos = last_pos
            last_save_time = time.time()
            eof_reached = False
            client = None
            sock_file = None

            # Connect to socket
            for _ in range(25):
                if os.path.exists(sock_path):
                    try:
                        client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
                        client.connect(sock_path)
                        client.settimeout(1.0)
                        sock_file = client.makefile("r", encoding="utf-8")
                        break
                    except Exception:
                        if client:
                            try:
                                client.close()
                            except Exception:
                                pass
                        client = None
                        sock_file = None
                time.sleep(0.15)

            while proc.poll() is None and not self._stop_requested:
                if client and sock_file:
                    try:
                        client.sendall(json.dumps({"command": ["get_property", "time-pos"], "request_id": 1}).encode("utf-8") + b"\n")
                        client.sendall(json.dumps({"command": ["get_property", "duration"], "request_id": 2}).encode("utf-8") + b"\n")

                        for _ in range(10):
                            try:
                                line = sock_file.readline()
                            except (socket.timeout, TimeoutError):
                                break
                            if not line:
                                break
                            try:
                                msg = json.loads(line)
                            except Exception:
                                continue

                            if msg.get("event") == "end-file":
                                if msg.get("reason") == "eof":
                                    eof_reached = True

                            req_id = msg.get("request_id")
                            if req_id == 1 and msg.get("data") is not None:
                                try:
                                    last_pos = float(msg["data"])
                                except (ValueError, TypeError):
                                    pass
                            elif req_id == 2:
                                if msg.get("data") is not None:
                                    try:
                                        last_dur = float(msg["data"])
                                    except (ValueError, TypeError):
                                        pass
                                break
                    except Exception:
                        pass

                    now = time.time()
                    if last_pos > 0 and (abs(last_pos - last_saved_pos) >= 3.0 or (now - last_save_time) >= 5.0):
                        save_resume_state(title, last_pos, last_dur, finished=False)
                        last_saved_pos = last_pos
                        last_save_time = now

                time.sleep(1.5)

            # Drain any final events from MPV
            if client and sock_file:
                try:
                    client.settimeout(0.3)
                    for _ in range(10):
                        line = sock_file.readline()
                        if not line:
                            break
                        msg = json.loads(line)
                        if msg.get("event") == "end-file" and msg.get("reason") == "eof":
                            eof_reached = True
                except Exception:
                    pass

            if sock_file:
                try:
                    sock_file.close()
                except Exception:
                    pass
            if client:
                try:
                    client.close()
                except Exception:
                    pass
            if os.path.exists(sock_path):
                try:
                    os.remove(sock_path)
                except Exception:
                    pass

            finished = False
            if eof_reached:
                finished = True
            elif last_dur > 0 and (last_pos >= (last_dur - 25.0) or last_pos >= (last_dur * 0.92)):
                finished = True

            if finished:
                save_resume_state(title, 0.0, last_dur, finished=True)
            elif last_pos > 0:
                save_resume_state(title, last_pos, last_dur, finished=False)

            if self.on_status_change:
                GLib.idle_add(self.on_status_change, "stopped", None)

            if finished and not self._stop_requested:
                self._handle_episode_finished()

        self._ipc_thread = threading.Thread(target=_monitor_ipc, daemon=True)
        self._ipc_thread.start()

    def _play_chromecast(self, master_url, referer, sub_url, title, start_time, target_device, origin=""):
        env = os.environ.copy()
        dev_name = target_device.get("name", "TV")
        env["OMNIVIEW_GUI"] = "1"
        env["ANI_CAST_DEVICE"] = dev_name
        env["ANI_CAST_QUALITY"] = self.current_quality
        env["OMNIVIEW_QUALITY"] = self.current_quality
        if self.current_mode == "dub":
            env["ANI_CAST_DUB"] = "1"
            env["OMNIVIEW_DUB"] = "1"
        else:
            env.pop("ANI_CAST_DUB", None)
            env.pop("OMNIVIEW_DUB", None)
        if origin:
            env["ANI_CAST_ORIGIN"] = origin
            env["OMNIVIEW_ORIGIN"] = origin
        if start_time and start_time > 0:
            env["ANI_CAST_START_TIME"] = str(round(start_time, 1))

        # Download subtitles file locally if present
        cache_dir = os.path.expanduser("~/.cache/omniview")
        os.makedirs(cache_dir, exist_ok=True)
        sub_file = os.path.join(cache_dir, "subtitles.vtt")
        if sub_url:
            try:
                import urllib.request
                req = urllib.request.Request(sub_url, headers={"Referer": referer, "User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=5) as r, open(sub_file, "wb") as f:
                    f.write(r.read())
            except Exception:
                sub_file = ""
        else:
            sub_file = ""

        cmd = [
            sys.executable,
            HLS_STREAMER_PY,
            referer,
            master_url,
            sub_file,
            title,
            str(round(start_time, 1)) if start_time else "0",
        ]

        proc = subprocess.Popen(cmd, env=env)
        self.current_process = proc
        self.current_proc_type = "cast"

        if self.player_view is not None:
            GLib.idle_add(self.player_view.show_cast_remote, title, dev_name)
        if self.on_status_change:
            GLib.idle_add(self.on_status_change, "playing", title)

        def _monitor_cast():
            ret = proc.wait()
            if self.on_status_change:
                GLib.idle_add(self.on_status_change, "stopped", None)

            # hls_streamer exits with 0 on normal finish
            if ret == 0 and not self._stop_requested:
                self._handle_episode_finished()

        threading.Thread(target=_monitor_cast, daemon=True).start()

    def _handle_episode_finished(self):
        """
        Auto-advance across episodes and seasons!
        1. If episode N+1 exists in current season: advance to N+1!
        2. If season finale: discover Season S+1 and advance to Season S+1 Episode 1!
        """
        if self._stop_requested:
            return

        next_ep_num = self.current_ep + 1
        found_next_in_season = None

        if self.current_episodes_list:
            for ep in self.current_episodes_list:
                try:
                    if int(float(ep["number"])) == next_ep_num:
                        found_next_in_season = ep
                        break
                except Exception:
                    pass

        if found_next_in_season:
            # Advance to next episode in current season
            if self.on_auto_advance:
                GLib.idle_add(
                    self.on_auto_advance,
                    self.current_anime,
                    self.current_season,
                    next_ep_num,
                    found_next_in_season["id"],
                )
            self.play_episode(
                self.current_anime,
                self.current_season,
                next_ep_num,
                found_next_in_season["id"],
                self.current_episodes_list,
                self.current_device,
                mode=self.current_mode,
                quality=self.current_quality,
                explicit_start_time=0.0,
            )
            return

        # Current season completed! Check for Season + 1
        def _check_next_season():
            nxt = anicast_engine.find_next_season(self.current_anime, self.current_season)
            if nxt and not self._stop_requested:
                nxt_slug = nxt["slug"]
                nxt_season_num = nxt["season"]
                nxt_episodes = anicast_engine.get_episodes(nxt_slug)
                if nxt_episodes:
                    first_ep = nxt_episodes[0]
                    first_ep_num = 1
                    try:
                        first_ep_num = int(float(first_ep["number"]))
                    except Exception:
                        pass

                    if self.on_auto_advance:
                        GLib.idle_add(
                            self.on_auto_advance,
                            self.current_anime,
                            nxt_season_num,
                            first_ep_num,
                            first_ep["id"],
                        )
                    self.play_episode(
                        self.current_anime,
                        nxt_season_num,
                        first_ep_num,
                        first_ep["id"],
                        nxt_episodes,
                        self.current_device,
                        mode=self.current_mode,
                        quality=self.current_quality,
                        explicit_start_time=0.0,
                    )

        threading.Thread(target=_check_next_season, daemon=True).start()
