# Context: sys-power (Native C11 / GTK3 Power Menu)

## Overview
**sys-power** is a compact, single-instance native C11/GTK3/Cairo power menu popup styled in the **Dusk Horizon** palette (`#181a2c` at `0.95` alpha, `#23243b` surfaces, `#f7b277` amber accent/border, `#f3e6dc` foreground, `#8dd39e` green, `#eb6f7c` red) with JetBrainsMono Nerd Font icons.

## Architecture & Technology
- **Language & Build**: Strict C11 (`-std=c11 -D_POSIX_C_SOURCE=200809L -O2 -Wall -Wextra -Wpedantic`), GTK3, GLib/GIO, Cairo.
- **Zero External Process Overhead for Status**: Reads system uptime directly from `/proc/uptime` using `g_ascii_strtod` and formats `"Uptime: Xh Ym"` in the header.
- **Single-Instance Toggle**: Uses `$XDG_RUNTIME_DIR/sys_power.pid` (fallback `/tmp/sys_power-<uid>.pid`). Re-invoking `sys-power` while open sends `SIGUSR1` to fade out and exit cleanly.
- **Animations & Dismiss**:
  - 120ms Cairo scale + opacity open pop (`0.35 -> 1.0`, `12px` rounded card) and 80ms close fade.
  - Centered on the active monitor under the pointer; `Esc` or clicking outside (`gdk_seat_grab` with `owner_events=TRUE`) auto-dismisses cleanly.

## Actions & 2-Step Safety Confirmation
1. **Lock (`󰍁`, `L`)**: Spawns `/home/vibecoder/.local/bin/sys-control --screenlocker` asynchronously after close fade.
2. **Suspend (`󰤄`, `S`)**: Spawns `systemctl suspend`.
3. **Logout (`󰗽`, `E`)**: Spawns `bspc quit`.
4. **Reboot (`󰜉`, `R`)**: Requires inline 2-step confirmation (`"Confirm Reboot?"`) before spawning `systemctl reboot`.
5. **Poweroff (`󰐥`, `P`)**: Requires inline 2-step confirmation (`"Confirm Poweroff?"`) before spawning `systemctl poweroff`.

## Compilation & Verification
```bash
cd /home/vibecoder/Projects/sys-power
make clean all test install
```
- Installs binary to `/home/vibecoder/.local/bin/sys-power`.
- Headless test suite (`test_sys_power.c`) runs under `xvfb-run`.
