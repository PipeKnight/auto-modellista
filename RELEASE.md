# Auto Modellista 0.1.3 — desktop alpha

Bring a PS2 ISO of Auto Modellista (US SLUS-20642 or European SLES-51191).
Keep it available while playing. No BIOS, game assets or translated game
code are included. The first run builds locally; **Prepare / repair**
also warms the racing code. Allow time for compilation and an internet
connection for dependencies.

## Choose a download

- **Windows x64:** run `AutoModellista.exe` from a writable folder, or
  use `AutoModellista-Setup.exe` to install or update it. The Windows ZIP
  includes the same portable EXE and `recomplauncher.json`.
- **Linux x64:** make the AppImage executable or extract the tarball and
  run `AutoModellista/AppRun`. Pass `--disc "/path/to/game.iso"`. Install
  Python 3, Clang 18+, CMake, Ninja, SDL2 development headers, curl, unzip
  and Vulkan drivers. Use `--container` for a Podman build instead of
  installing the compiler and build tools on the host.
- **Apple Silicon, macOS 15+:** install Xcode Command Line Tools, CMake
  and Ninja. Drag the app from the DMG to Applications. The app is ad hoc
  signed, not notarized. RecompLauncher uses the macOS arm64 ZIP, which
  contains the same app alongside `recomplauncher.json`.

Use the included `SHA256SUMS` to check your download. When updating,
keep your data folder, including native memory cards and settings.

## Playing

Classic controls and 4:3 are the defaults. F1 opens the quick menu,
F10 the graphics menu, F11 toggles fullscreen, F5 saves a quick state
and F8 restores it. Use the game's own memory-card saves for progress.
Choose racing triggers for proportional throttle and brake or the wheel
layout for F6 calibration. Force feedback is experimental and off by default.

If Windows Vulkan stops with `Parent device is lost` while displaying
a frame, try setting `$env:PS2_SDL_RENDERER = '1'` in PowerShell, then
launch `.\AutoModellista.exe` from that window to use SDL for display.

Quick loads now buffer restored audio before replacing the playback queue.
The loader checks record counts before allocating memory for saved data.

## Test scope

US testing includes a three-lap Suzuka race, results, replay and a
separate Garage Life save/reload. European testing includes the 50/60 Hz
selection, a race start and optional 480p. The two versions have separate
builds and save folders. Other revisions of the same serials run without
revision-specific hooks.

New scenes can still pause while code compiles. The PCSX2 comparison
found lower 1% lows on the native build and small differences in opponent
positions. Physical wheel feedback, a handheld Steam session and real-disc
play on Apple Silicon still need verification. See [validation](VALIDATION.md)
and the [acceptance checklist](ACCEPTANCE.md).
