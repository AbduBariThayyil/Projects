"""
GTK 4 Gtk.GLArea widget powered by libmpv's OpenGL Render API.
Renders hardware- or software-decoded video directly inside GTK4's scene graph
so Gtk.Overlay OSD controls composite cleanly with zero X11 subwindow occlusion.
"""
import os
import json
import locale
import ctypes
import threading
import gi

gi.require_version("Gtk", "4.0")
gi.require_version("GLib", "2.0")

from gi.repository import Gtk, GLib

# Load libmpv and OpenGL proc resolvers
_libmpv = ctypes.CDLL("libmpv.so.2")
try:
    _libegl = ctypes.CDLL("libEGL.so.1")
    _libegl.eglGetProcAddress.argtypes = [ctypes.c_char_p]
    _libegl.eglGetProcAddress.restype = ctypes.c_void_p
except Exception:
    _libegl = None

try:
    _libgl = ctypes.CDLL("libGL.so.1")
    _libgl.glXGetProcAddressARB.argtypes = [ctypes.c_char_p]
    _libgl.glXGetProcAddressARB.restype = ctypes.c_void_p
except Exception:
    _libgl = None

# MPV constants from <mpv/client.h> & <mpv/render.h>
MPV_FORMAT_NONE = 0
MPV_FORMAT_STRING = 1
MPV_FORMAT_FLAG = 3
MPV_FORMAT_INT64 = 4
MPV_FORMAT_DOUBLE = 5

MPV_EVENT_NONE = 0
MPV_EVENT_SHUTDOWN = 1
MPV_EVENT_END_FILE = 7
MPV_EVENT_FILE_LOADED = 8
MPV_EVENT_IDLE = 11

MPV_END_FILE_REASON_EOF = 0
MPV_END_FILE_REASON_ERROR = 4

MPV_RENDER_PARAM_INVALID = 0
MPV_RENDER_PARAM_API_TYPE = 1
MPV_RENDER_PARAM_OPENGL_INIT_PARAMS = 2
MPV_RENDER_PARAM_OPENGL_FBO = 3
MPV_RENDER_PARAM_FLIP_Y = 4

GL_FRAMEBUFFER_BINDING = 0x8CA6

GET_PROC_FN = ctypes.CFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_char_p)
UPDATE_CB_FN = ctypes.CFUNCTYPE(None, ctypes.c_void_p)


class MpvOpenGLInitParams(ctypes.Structure):
    _fields_ = [
        ("get_proc_address", GET_PROC_FN),
        ("get_proc_address_ctx", ctypes.c_void_p),
    ]


class MpvOpenGLFBO(ctypes.Structure):
    _fields_ = [
        ("fbo", ctypes.c_int),
        ("w", ctypes.c_int),
        ("h", ctypes.c_int),
        ("internal_format", ctypes.c_int),
    ]


class MpvRenderParam(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_int),
        ("data", ctypes.c_void_p),
    ]


class MpvEvent(ctypes.Structure):
    _fields_ = [
        ("event_id", ctypes.c_int),
        ("error", ctypes.c_int),
        ("reply_userdata", ctypes.c_uint64),
        ("data", ctypes.c_void_p),
    ]


class MpvEventEndFile(ctypes.Structure):
    _fields_ = [
        ("reason", ctypes.c_int),
        ("error", ctypes.c_int),
        ("playlist_entry_id", ctypes.c_int64),
    ]


# Function prototypes
_libmpv.mpv_create.restype = ctypes.c_void_p
_libmpv.mpv_initialize.argtypes = [ctypes.c_void_p]
_libmpv.mpv_initialize.restype = ctypes.c_int
_libmpv.mpv_terminate_destroy.argtypes = [ctypes.c_void_p]
_libmpv.mpv_free.argtypes = [ctypes.c_void_p]

_libmpv.mpv_set_option_string.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_char_p]
_libmpv.mpv_set_option_string.restype = ctypes.c_int

_libmpv.mpv_set_property.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int, ctypes.c_void_p]
_libmpv.mpv_set_property.restype = ctypes.c_int
_libmpv.mpv_set_property_string.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_char_p]
_libmpv.mpv_set_property_string.restype = ctypes.c_int

_libmpv.mpv_get_property.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int, ctypes.c_void_p]
_libmpv.mpv_get_property.restype = ctypes.c_int
_libmpv.mpv_get_property_string.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
_libmpv.mpv_get_property_string.restype = ctypes.c_void_p

_libmpv.mpv_command_async.argtypes = [ctypes.c_void_p, ctypes.c_uint64, ctypes.POINTER(ctypes.c_char_p)]
_libmpv.mpv_command_async.restype = ctypes.c_int
_libmpv.mpv_command.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_char_p)]
_libmpv.mpv_command.restype = ctypes.c_int

_libmpv.mpv_wait_event.argtypes = [ctypes.c_void_p, ctypes.c_double]
_libmpv.mpv_wait_event.restype = ctypes.POINTER(MpvEvent)

_libmpv.mpv_render_context_create.argtypes = [
    ctypes.POINTER(ctypes.c_void_p),
    ctypes.c_void_p,
    ctypes.POINTER(MpvRenderParam),
]
_libmpv.mpv_render_context_create.restype = ctypes.c_int
_libmpv.mpv_render_context_set_update_callback.argtypes = [ctypes.c_void_p, UPDATE_CB_FN, ctypes.c_void_p]
_libmpv.mpv_render_context_render.argtypes = [ctypes.c_void_p, ctypes.POINTER(MpvRenderParam)]
_libmpv.mpv_render_context_render.restype = ctypes.c_int
_libmpv.mpv_render_context_free.argtypes = [ctypes.c_void_p]


def _resolve_gl_proc(_ctx, name: bytes):
    if _libegl:
        ptr = _libegl.eglGetProcAddress(name)
        if ptr:
            return ptr
    if _libgl:
        ptr = _libgl.glXGetProcAddressARB(name)
        if ptr:
            return ptr
    return 0


_GL_PROC_CB = GET_PROC_FN(_resolve_gl_proc)


class EmbeddedMpvCanvas(Gtk.GLArea):
    """
    Gtk.GLArea rendering libmpv video frames seamlessly inside GTK4.
    Emits callbacks cleanly on the GLib main loop.
    """

    def __init__(self, on_progress=None, on_file_loaded=None, on_eof=None, on_error=None):
        super().__init__()
        self.set_hexpand(True)
        self.set_vexpand(True)
        self.set_auto_render(False)

        self.on_progress = on_progress
        self.on_file_loaded = on_file_loaded
        self.on_eof = on_eof
        self.on_error = on_error

        self._mpv = None
        self._render_ctx = ctypes.c_void_p()
        self._gl_get_int = None
        self._lock = threading.Lock()
        self._alive = True
        self._redraw_queued = False
        self._pending_load = None
        self._pending_subs = []
        self._eof_fired_for_current = False

        # Keep C callback reference pinned for GC lifetime
        self._update_cb_ref = UPDATE_CB_FN(self._on_mpv_update_from_thread)

        self._init_mpv_handle()

        self.connect("realize", self._on_realize)
        self.connect("unrealize", self._on_unrealize)
        self.connect("render", self._on_render)

        self._poll_id = GLib.timeout_add(200, self._poll_mpv_state)

    def _init_mpv_handle(self):
        try:
            locale.setlocale(locale.LC_NUMERIC, "C")
        except Exception:
            pass
        self._mpv = _libmpv.mpv_create()
        if not self._mpv:
            return

        opts = {
            b"vo": b"libmpv",
            b"hwdec": b"auto-safe",
            b"keep-open": b"yes",
            b"idle": b"yes",
            b"demuxer-lavf-o": b"allowed_segment_extensions=ALL",
            b"sub-auto": b"fuzzy",
            b"cache": b"yes",
            b"demuxer-max-bytes": b"150MiB",
            b"demuxer-readahead-secs": b"60",
            b"user-agent": b"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        }
        for k, v in opts.items():
            _libmpv.mpv_set_option_string(self._mpv, k, v)

        rc = _libmpv.mpv_initialize(self._mpv)
        if rc < 0:
            _libmpv.mpv_terminate_destroy(self._mpv)
            self._mpv = None

    def _on_realize(self, area):
        if not self._mpv:
            return
        area.make_current()
        if area.get_error():
            return

        glget_ptr = _resolve_gl_proc(None, b"glGetIntegerv")
        if glget_ptr:
            self._gl_get_int = ctypes.cast(
                glget_ptr, ctypes.CFUNCTYPE(None, ctypes.c_uint, ctypes.POINTER(ctypes.c_int))
            )

        init_params = MpvOpenGLInitParams(_GL_PROC_CB, None)
        api_type = ctypes.create_string_buffer(b"opengl")
        params = (MpvRenderParam * 3)(
            MpvRenderParam(MPV_RENDER_PARAM_API_TYPE, ctypes.cast(api_type, ctypes.c_void_p)),
            MpvRenderParam(MPV_RENDER_PARAM_OPENGL_INIT_PARAMS, ctypes.cast(ctypes.pointer(init_params), ctypes.c_void_p)),
            MpvRenderParam(MPV_RENDER_PARAM_INVALID, None),
        )
        rc = _libmpv.mpv_render_context_create(ctypes.byref(self._render_ctx), self._mpv, params)
        if rc == 0 and self._render_ctx.value:
            _libmpv.mpv_render_context_set_update_callback(self._render_ctx, self._update_cb_ref, None)

        if self._pending_load:
            args = self._pending_load
            self._pending_load = None
            self.load(**args)

    def _on_unrealize(self, area):
        if self._render_ctx.value:
            try:
                area.make_current()
                _libmpv.mpv_render_context_set_update_callback(
                    self._render_ctx, ctypes.cast(None, UPDATE_CB_FN), None
                )
                _libmpv.mpv_render_context_free(self._render_ctx)
            except Exception:
                pass
            self._render_ctx = ctypes.c_void_p()

    def _on_mpv_update_from_thread(self, _ctx):
        if not self._alive or self._redraw_queued:
            return
        self._redraw_queued = True
        GLib.idle_add(self._trigger_redraw)

    def _trigger_redraw(self):
        self._redraw_queued = False
        if self._alive and self.get_realized():
            self.queue_draw()
        return False

    def _on_render(self, area, _gl_context):
        if not (self._render_ctx.value and self._alive):
            return True

        fbo_id = ctypes.c_int(0)
        if self._gl_get_int:
            self._gl_get_int(GL_FRAMEBUFFER_BINDING, ctypes.byref(fbo_id))

        scale = max(1, area.get_scale_factor())
        w = max(1, area.get_width() * scale)
        h = max(1, area.get_height() * scale)

        fbo = MpvOpenGLFBO(fbo_id.value, w, h, 0)
        flip = ctypes.c_int(1)
        params = (MpvRenderParam * 3)(
            MpvRenderParam(MPV_RENDER_PARAM_OPENGL_FBO, ctypes.cast(ctypes.pointer(fbo), ctypes.c_void_p)),
            MpvRenderParam(MPV_RENDER_PARAM_FLIP_Y, ctypes.cast(ctypes.pointer(flip), ctypes.c_void_p)),
            MpvRenderParam(MPV_RENDER_PARAM_INVALID, None),
        )
        _libmpv.mpv_render_context_render(self._render_ctx, params)
        return True

    def _command(self, *args: str):
        if not self._mpv:
            return -1
        c_args = (ctypes.c_char_p * (len(args) + 1))()
        for idx, a in enumerate(args):
            c_args[idx] = a.encode("utf-8")
        c_args[len(args)] = None
        return _libmpv.mpv_command_async(self._mpv, 0, c_args)

    def _set_str(self, prop: str, val: str):
        if self._mpv:
            _libmpv.mpv_set_property_string(self._mpv, prop.encode("utf-8"), val.encode("utf-8"))

    def _get_double(self, prop: str, default: float = 0.0) -> float:
        if not self._mpv:
            return default
        val = ctypes.c_double(default)
        rc = _libmpv.mpv_get_property(self._mpv, prop.encode("utf-8"), MPV_FORMAT_DOUBLE, ctypes.byref(val))
        return float(val.value) if rc == 0 else default

    def _get_flag(self, prop: str, default: bool = False) -> bool:
        if not self._mpv:
            return default
        val = ctypes.c_int(1 if default else 0)
        rc = _libmpv.mpv_get_property(self._mpv, prop.encode("utf-8"), MPV_FORMAT_FLAG, ctypes.byref(val))
        return bool(val.value) if rc == 0 else default

    def _get_str(self, prop: str, default: str = "") -> str:
        if not self._mpv:
            return default
        ptr = _libmpv.mpv_get_property_string(self._mpv, prop.encode("utf-8"))
        if not ptr:
            return default
        try:
            return ctypes.string_at(ptr).decode("utf-8", errors="replace")
        finally:
            _libmpv.mpv_free(ptr)

    def load(
        self,
        url: str,
        referer: str = "",
        origin: str = "",
        sub_url: str = "",
        alang: str = "jpn,ja,Japanese",
        start_time: float = 0.0,
    ):
        if not self._mpv:
            return
        if not self.get_realized():
            self._pending_load = {
                "url": url,
                "referer": referer,
                "origin": origin,
                "sub_url": sub_url,
                "alang": alang,
                "start_time": start_time,
            }
            return

        self._eof_fired_for_current = False
        self._pending_subs = [sub_url] if sub_url else []

        if referer:
            self._set_str("referrer", referer)
        if origin:
            self._set_str("http-header-fields", f"Origin: {origin}")
        else:
            self._set_str("http-header-fields", "")

        self._set_str("alang", alang or "jpn,ja,Japanese")
        self._set_str("slang", "eng,en,English")
        self._set_str("start", f"+{max(0.0, float(start_time)):.1f}" if start_time and start_time > 1.0 else "none")
        self._set_str("pause", "no")

        self._command("loadfile", url, "replace")

    def toggle_pause(self) -> bool:
        paused = self._get_flag("pause", False)
        new_state = not paused
        self._set_str("pause", "yes" if new_state else "no")
        return new_state

    def set_pause(self, paused: bool):
        self._set_str("pause", "yes" if paused else "no")

    def seek(self, seconds: float, relative: bool = False):
        mode = "relative" if relative else "absolute"
        self._command("seek", f"{seconds:.2f}", mode)

    def set_volume(self, vol: float):
        self._set_str("volume", str(max(0, min(130, int(vol)))))

    def set_mute(self, muted: bool):
        self._set_str("mute", "yes" if muted else "no")

    def get_mute(self) -> bool:
        return self._get_flag("mute", False)

    def set_speed(self, speed: float):
        self._set_str("speed", f"{float(speed):.2f}")

    def set_audio_track(self, aid):
        self._set_str("aid", str(aid))

    def set_sub_track(self, sid):
        self._set_str("sid", str(sid))

    def get_tracks(self) -> dict:
        raw = self._get_str("track-list", "[]")
        audio, subs = [], []
        try:
            tracks = json.loads(raw)
            for t in tracks:
                ttype = t.get("type")
                entry = {
                    "id": t.get("id"),
                    "lang": t.get("lang") or "",
                    "title": t.get("title") or t.get("lang") or f"Track {t.get('id')}",
                    "selected": bool(t.get("selected", False)),
                }
                if ttype == "audio":
                    audio.append(entry)
                elif ttype == "sub":
                    subs.append(entry)
        except Exception:
            pass
        return {"audio": audio, "sub": subs}

    def get_position(self) -> float:
        return self._get_double("time-pos", 0.0)

    def get_duration(self) -> float:
        return self._get_double("duration", 0.0)

    def stop(self):
        if self._mpv:
            self._pending_subs = []
            self._command("stop")

    def shutdown(self):
        self._alive = False
        if self._poll_id:
            GLib.source_remove(self._poll_id)
            self._poll_id = 0
        if self._render_ctx.value:
            try:
                if self.get_realized():
                    self.make_current()
                _libmpv.mpv_render_context_set_update_callback(
                    self._render_ctx, ctypes.cast(None, UPDATE_CB_FN), None
                )
                _libmpv.mpv_render_context_free(self._render_ctx)
            except Exception:
                pass
            self._render_ctx = ctypes.c_void_p()
        if self._mpv:
            try:
                _libmpv.mpv_terminate_destroy(self._mpv)
            except Exception:
                pass
            self._mpv = None

    def _poll_mpv_state(self):
        if not (self._alive and self._mpv):
            return False

        # Drain mpv event queue cleanly
        while True:
            ev_ptr = _libmpv.mpv_wait_event(self._mpv, 0.0)
            if not ev_ptr:
                break
            ev = ev_ptr.contents
            if ev.event_id == MPV_EVENT_NONE:
                break
            if ev.event_id == MPV_EVENT_FILE_LOADED:
                self._eof_fired_for_current = False
                for sub in self._pending_subs:
                    if sub:
                        self._command("sub-add", sub, "select")
                self._pending_subs = []
                if self.on_file_loaded:
                    self.on_file_loaded(self.get_duration(), self.get_tracks())
            elif ev.event_id == MPV_EVENT_END_FILE and ev.data:
                ef = ctypes.cast(ev.data, ctypes.POINTER(MpvEventEndFile)).contents
                if ef.reason == MPV_END_FILE_REASON_ERROR and self.on_error:
                    self.on_error(f"Stream error (code {ef.error})")
                elif ef.reason == MPV_END_FILE_REASON_EOF and not self._eof_fired_for_current:
                    self._eof_fired_for_current = True
                    if self.on_eof:
                        self.on_eof()

        pos = self._get_double("time-pos", 0.0)
        dur = self._get_double("duration", 0.0)
        paused = self._get_flag("pause", True)
        eof_reached = self._get_flag("eof-reached", False)
        buffering = self._get_flag("paused-for-cache", False)

        if eof_reached and dur > 10 and not self._eof_fired_for_current:
            self._eof_fired_for_current = True
            if self.on_eof:
                self.on_eof()

        if self.on_progress:
            self.on_progress(pos, dur, paused, buffering)
        return True
