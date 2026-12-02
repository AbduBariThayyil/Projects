# Context: sys-wifi (Native C99 / GTK3 Wi-Fi Manager)

## Overview
**sys-wifi** is a lightweight, non-blocking native C99/GTK3/Cairo Wi-Fi popup manager styled in the **Dusk Horizon** palette (`#181a2c` 0.95 alpha, `#23243b` surfaces, `#f7b277` amber accent, `#f3e6dc` foreground, `#8dd39e` green, `#eb6f7c` red) with JetBrainsMono Nerd Font glyphs.

## Architecture & Technology
- **Language & Build**: Strict C99 (`-std=c99 -D_POSIX_C_SOURCE=200809L -O2 -Wall -Wextra -Wpedantic`), GTK3, GLib/GIO (`GSubprocess`), Cairo.
- **Zero UI Blocking**: All `nmcli` queries and network actions (`radio`, `dev show`, `connection show`, `dev wifi list`, `con up`, `dev wifi connect`, `dev disconnect`, `con delete`) run asynchronously via `g_subprocess_newv` + `g_subprocess_communicate_utf8_async` with generation-guarded batching and `GCancellable` cleanup.
- **Single-Instance Toggle**: Uses `$XDG_RUNTIME_DIR/sys_wifi.pid` (fallback `/tmp/sys_wifi-<uid>.pid`). Re-invoking `sys-wifi` while open sends `SIGUSR1` to fade out and close cleanly.
- **Animations & Dismiss**:
  - 120ms Cairo scale + opacity open pop (initial opacity `0.35`, never invisible) and 80ms close fade.
  - Centered on the active monitor under the pointer; `Esc` or clicking outside (via `gdk_seat_grab` with `owner_events=TRUE`) auto-dismisses cleanly.
- **Terse `nmcli` Parser**: Properly unescapes `\:` and `\\` in `nmcli -t` output, deduplicates multi-BSSID SSIDs keeping strongest signal while preserving `in_use`, skips hidden/empty SSIDs, marks saved profiles, and sorts `Connected -> Saved -> Signal DESC -> SSID`.

## Features
- Header showing Wi-Fi radio toggle (`GtkSwitch`), active SSID + IPv4 address, and Rescan button (`R`).
- Clicking a **Connected** network reveals inline `Disconnect` and `Forget` actions.
- Clicking a **Saved** or **Open** network connects immediately.
- Clicking an **Unsaved Secured** network reveals an inline password entry with show/hide toggle and non-blocking status feedback.
- Full keyboard navigation (`Up`/`Down` or `Ctrl+P`/`Ctrl+N`, `Enter`, `R`, `Esc`).

## Compilation & Verification
```bash
cd /home/vibecoder/Projects/sys-wifi
make clean all test install
```
- Installs binary to `/home/vibecoder/.local/bin/sys-wifi`.
- Headless test suite (`test_sys_wifi.c`) runs under `xvfb-run`.
