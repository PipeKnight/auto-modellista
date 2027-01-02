# Auto Modellista — PS2 desktop recompilation

## ps2nr SDK build

Keep a local checkout of `PipeKnight/ps2nr` beside this repository or set
`PIPEKNIGHT_PS2_SOURCE` to its path. Git and Python 3.10+ are required to export the SDK.
Run `python scripts/ps2nr_sdk.py local/backend.zip` to create and check the archive for this game.
The helper pins `f3c71fee04cec056a397b66e9861102f364cd228` and verifies SHA-256. The SDK includes the game profile;
skip the historical patch series. Original PS2 runtime by exoteric33 and contributors,
adapted for this game by PipeKnight. Earlier release and gameplay notes refer to their
respective builds.


Use F1 to select the aspect ratio, HUD position, edge margin and VSync.
F11 saves the fullscreen preference. `--aspect` overrides the saved ratio
for one launch. Choices are `auto`, `4:3`, `16:9`, `16:10`, `21:9` and
experimental `32:9`. The US and PAL profiles adjust the camera, HUD and
movie framing. F10 opens the Enhanced menu. Switch sections with Q/E or
L1/R1. CRT and CAS filters require WebGPU presentation. F3 toggles the
performance overlay. Visual checks in a race are pending.

One source tree for Windows x64, Linux x64 and Apple Silicon macOS. Bring an
Auto Modellista PS2 ISO. The launcher translates the EE executable on your
machine and uses the selected ISO for assets. No game files are included.

## Desktop packages

[Download version 1.1.0 for Windows, Linux or Apple Silicon](https://github.com/PipeKnight/auto-modellista/releases/tag/v1.1.0). See [what is new](docs/RELEASE-1.1.0.md).

On Windows the program checks the installed build tools before use. If it finds damage, run setup again to restore them from verified archives. On Linux the optional Podman builder checks the image ID before using it for compilation.

Use your own US (`SLUS-20642`) or European (`SLES-51191`) PS2 ISO.
Keep the ISO available during play. The first preparation needs network
access for build dependencies and can take several minutes.

| Platform | Package and first run |
|---|---|
| Windows x64 | Run `AutoModellista.exe` in a writable folder, or install it with `AutoModellista-Setup.exe`. Choose the disc and **Prepare / repair**, then **Play**. The Windows ZIP contains the portable executable and Easy Setup profile. |
| Linux x64 | Install the dependencies below. Make the AppImage executable or extract the tarball and run `AutoModellista/AppRun`. Pass `--disc "/path/to/game.iso"` or select a disc with Zenity or KDialog. |
| macOS 15+ arm64 | Install Xcode Command Line Tools, CMake and Ninja. Open the DMG, drag **Auto Modellista** to Applications and open it. For RecompLauncher use the macOS ZIP containing the same ad hoc signed app and its setup profile. |

For automated setup use `--prepare --disc PATH` and for play use
`--direct --disc PATH`. The optional `--data-dir PATH` selects a writable
workspace. The Linux default is `$XDG_DATA_HOME/auto-modellista` or
`~/.local/share/auto-modellista`; replace the package in place to update it.
Linux users with Podman instead of native build tools can pass `--container`
to both commands. Standalone player data is in the disc's `player/` folder.
With the included RecompLauncher profile, cards and settings instead go
under `{data}/saves/<serial>-<id>/` and game logs go to `{data}/logs/`.
Quick states, recordings and compiled code stay outside the backup folder.

Build candidates in **Actions → Release packages** using a three-part
version. The workflow tests all seven packages on their target hosts, checks
the recorded commit and file hashes, then collects them with `SHA256SUMS`.
See the [acceptance checklist](ACCEPTANCE.md) for publication and testing status.

## Run from source

**Windows:** open `Start.cmd` or drop an ISO on it. The first run downloads
checksum-pinned tools into `local/portable`. The script remembers the last
valid ISO. `.\Start.ps1 -Iso 'D:\Games\Auto Modellista.iso' -Racing -Fullscreen`
selects a different image, trigger controls and progressive steering. Use
PowerShell 7 if your Windows PowerShell installation disables scripts.

To build the graphical launcher from a Windows checkout, run
`py -B scripts/windows/package.py`. In `local/windows-package`, run
`AutoModellista.exe` from a writable folder or use `AutoModellista-Setup.exe`
to install it and optionally create a desktop shortcut. Browse for an ISO,
drop it or a single-disc ZIP onto the window, then select **Play**.
The launcher keeps its tools, imported discs, logs, settings and saves in
`AutoModellistaData` beside the executable. Install updates in the same
folder. **Prepare / repair** checks the bundled files and builds the game.
For automated launches use `--direct --disc "D:\Games\Auto Modellista.iso"`
and optionally `--data-dir PATH`, `--controller-layout racing-triggers`,
`--mouse`, `--fullscreen`, `--aspect 16:9` or `--render-scale 3`.
Use `--inspect-disc` to check a disc or `--prepare` to build without playing.

**Linux:** install Clang 18 or newer, CMake, Ninja, Python 3, SDL2 development
headers, curl, unzip and Vulkan drivers. Use a native Linux filesystem for the
checkout. Set `CXX=clang++-18` if Clang has a version suffix.

**Steam / Bazzite:** run `./play.sh --container "/path/to/game.iso"` once
from the checkout. This uses Podman to build the tools and game locally.
Keep the builder image for offline translation during gameplay. With Clang
and the build dependencies already installed, use `--native` instead.
Add `play.sh` as a non-Steam game and leave Steam Play compatibility
disabled. The next launch remembers the ISO and builder in
`local/linux/steam.txt`. The supported US disc gets the Ally preset;
pass `--classic` to skip it. The PAL and generic layouts use normal defaults.
Use Select + Start for the quick menu. Saves are in
`local/linux/<serial>-<id>/player/` with either builder. A second launcher
is blocked from preparing or using the same checkout during play.

**macOS (Apple Silicon):** install Xcode Command Line Tools and
`brew install cmake ninja`. On macOS 15 or newer, run
`bash scripts/mac/package.sh` from an arm64 checkout to build
`local/mac/Auto Modellista.app` from the current commit. Move the app to
Applications, open it in Finder and select your ISO or single-ISO ZIP.
The first build runs locally. The app includes SDL2 and wgpu; the last
disc path, `launcher.log`, builds and saves live under
`~/Library/Application Support/Auto Modellista/`. Keep this folder across updates.
The local signature is ad hoc. For source-only commands below, also run
`brew install sdl2` and `export CMAKE_PREFIX_PATH="$(brew --prefix sdl2)"`.

```sh
python3 am.py inspect "/path/to/Auto Modellista.iso"
python3 am.py build "/path/to/Auto Modellista.iso" --test
python3 am.py prepare "/path/to/Auto Modellista.iso"
python3 am.py play "/path/to/Auto Modellista.iso" --aspect 16:9 --scale 2 --fullscreen
```

`play` also builds as needed. The CLI accepts a ZIP containing one ISO;
use the extracted ISO directly for faster repeat launches. The build runs one
compiler per processor thread, fewer when memory is short; `AM_JOBS` sets another number.
`python3 am.py check` or `.\Start.ps1 -Check` builds the complete windowed
runner with a tiny synthetic program and runs the CPU-only tests, including
virtual SDL controllers through the PS2 SIO2 protocol. CI uses this mode.

**Easy Setup** (`prepare`, `.\Start.ps1 -Prepare`, or **Prepare / repair**)
also runs a headless session with a disposable memory card. For the verified
US and European discs it drives onto Suzuka to compile the racing code
before the first race. This can take several minutes. It waits
for background translations and records the disc, runner, compiler and cache
checksums in `easy-setup.json`. Run preparation again to verify or repair the
cache. If it stops early, see `easy-setup.log` in the same disc folder.
Only code encountered on this route is warmed; new scenes can still compile
while you play.

If a Windows Vulkan launch stops with `Parent device is lost` in
`wgpuSurfaceGetCurrentTexture` or `wgpuTextureRelease`, try opening
PowerShell in the game folder and running:

```powershell
$env:PS2_SDL_RENDERER = '1'
.\AutoModellista.exe
```

This sends the picture to the window through SDL. Open the EXE normally
to use the default path again. The workaround avoids the Vulkan display
surface; it cannot recover a failed GPU or resume an interrupted session.

## Controls and settings

- Default: classic controller, 4:3, 1×. `--racing` maps RT to pressure-sensitive
  Cross and LT to Square. Face buttons still work; hold R3 to access R2/L2.
  On both verified discs Arcade uses mode `0x73` (sticks and digital buttons).
  Racing mode samples trigger pressure at the same poll and limits the
  player's throttle and brake ramps. [Suzuka tests](VALIDATION.md#proportional-pedals)
  use the game's default button bindings.
  `--progressive` smooths steering; the US player-one curve also uses road speed.
- W/S accelerate and brake, A/D steer, Space handbrake, C camera, arrows
  navigate, Enter confirms and Esc pauses. `--mouse` uses a separate key file.
- Press **F1 → Change keys**, highlight a PS2 button, move right to the
  controller column, press Enter or the
  lower face button, then press the desired gamepad button. The two gamepad
  assignments swap; keyboard and mouse controls stay available. Esc or Guide
  cancels capture. **Put back the default keys** restores both sets. Menu
  controls always use the physical buttons: Back + Start opens the menu,
  A accepts and B goes back.
- The game saves bindings to `keys.ini` (`keys-mouse.ini` with `--mouse`).
  To edit by hand, use SDL button names, e.g. `pad_cross = x` and
  `pad_square = a`. Use `none` to remove a digital binding. Return to the
  window to reload. Analog triggers still follow the selected layout.
- F10 → General → Audio headroom reduces loud peaks before clipping.
  Start at 3 dB if loud sounds distort. The default is 0 dB. The setting
  takes effect immediately and is saved as `mix_headroom_db` in `keys.ini`.
- "F1: menu and quit" appears for five seconds at each start.
- Without Direct3D 12, Vulkan or Metal the processor draws the picture and
  a note says so for 12 seconds. This is usually too slow to play. The
  program no longer uses a graphics card that only exists in software, such
  as the Microsoft Basic Render Driver.
- F1 quick menu, F3 performance, F5/F8 quick save/load, F10 graphics, F11
  fullscreen. Ctrl+F10 opens RetroAchievements and Shift+F10 signs out.
  F2 cycles picture styles. On a controller hold Select and press
  L3 to open graphics; use the shoulder buttons for tabs and the D-pad to
  move and edit. F11 persists across launches. Use `--fullscreen` or
  `--windowed` (`-Fullscreen` or `-Windowed` in PowerShell) for a one-session
  override. F1 and F10 save the aspect ratio in `graphics.ini`. An explicit
  launcher choice takes priority for that session.
- F5 saves the current race or menu in `player/states/`. F8 resumes it
  without rolling back newer memory-card saves. The `.state.ps2` file is
  a snapshot of the card at F5. Keep using the game's own save option for
  career progress. This build writes version 14 states, which include
  the reverb filter history. Keep a backup before trying an older save.
  If F8 reports an unusable quick save, close the game and move the newest
  `.state` and its matching sidecar files out of `player/states/`. F8 will
  then try the next most recent save.
- `--scale auto` (Windows EXE `--render-scale auto`, PowerShell `-Scale auto`)
  starts at 2× and drops to 1× once if two consecutive one-second windows
  run more than 3% over the frame budget. Repeated long frames can trigger
  an earlier drop. The automatic change lasts for this run.
  Choose 1–4× in F1 to take control. The final selection applies on resume
  and is saved if successful. First use can pause while shaders compile.
- `--low-spec` (`-LowSpec`) starts at 1× with fewer workers. An explicit
  scale overrides Low Spec and the Ally preset. With no override or preset,
  the game uses `PS2_SCALE` if set, then your saved resolution.
- `--pal-480p` (`-Pal480p` in PowerShell) enables the optional progressive
  video mode on the supported European disc. Select 60 Hz in the game.
  `--progressive` is a steering option, independent of video mode.
- On the known US layout, `--metric` requests km/h. `--autosave` enables
  supplementary garage checkpoints after a native profile is loaded or packed.
  Back up `memorycard.ps2` and `garage-progress.bin` together.
  To import an Ally save, copy that pair to an empty US `player/` folder
  and start with `--autosave`. A matching PROFILE1 checkpoint is upgraded
  to PROFILE2. The original is kept as `garage-progress.bin.previous`
  (numbered if needed). A damaged or mismatched checkpoint falls back to
  the card. After loading a quick state without a matching card copy,
  use the game's own save or load to resume automatic checkpoints.
- `--ally` (`-Ally` in PowerShell) selects the US companion's full-screen
  16:9, 3×, sharp HUD, progressive steering, racing triggers, metric HUD
  and garage checkpoints together. `--scale` and `--aspect` override the preset.
- Builds, caches and player data are private under `local/<host>/<serial>-<id>/`.
  Keep `player/` when cleaning a build. `--headless` uses a separate `qa/`
  card. Pass runner options after `--`, e.g. `--headless -- --frames 300`.

### Wheel and pedals

Select **Wheel (F6)** in Windows, or pass `--controller-layout wheel`
to the EXE, `-Wheel` to `Start.ps1` or `--wheel` to `am.py play` or
`play.sh`. This replaces the gamepad layout, including the Ally preset's
triggers. Use the keyboard for the menus and keep the default in-game
Cross and Square assignments.

1. Connect the wheel and any separate pedals. Move each pedal once and
   release it.
2. Press F6. The page "Steering wheel" opens and the game waits. It has
   a line for steering left and right, the accelerator, the brake and
   each button of the PS2 controller. Press Enter on "Ask for all, one
   after the other".
3. Keep your feet off the pedals until the page asks. Then turn fully left, fully right, press the accelerator and the
   brake. Hold each for about a second and let go; the page goes on by
   itself. Straight ahead is the middle of the wheel's axis, so it doesn't
   matter how you hold the wheel meanwhile. It detects inverted travel and separate or combined axes. A
   single combined axis can't report simultaneous pedal pressures.
4. Press a button, paddle or pedal for each of the other lines. Space
   skips a line, Esc ends the questions and keeps what you have set.
5. F6 closes the page. Each answer is saved at once in `wheel.ini` next to
   the key file.

To change one line later, choose it and press Enter. Delete empties it.
A calibration from version 1.0.2 or older still counts, and those versions
can read the new file.

Release both pedals after reconnecting. To adjust the dead zone or the
steering range, close the game and edit the two percentages on the line
`wheel-v2 3 100`: dead zone 0–20, steering range 25–100. An older file has
only the line `wheel-v1 3 100`; change it there.

Force feedback is **off by default**. `--wheel --wheel-ffb trace` logs
guest USB commands without opening a motor. The experimental numeric
mode accepts 1–20 percent, e.g. `--wheel --wheel-ffb 5` or, on the
Windows EXE, `--direct --controller-layout wheel --wheel-ffb 5`.
`--wheel-invert` reverses direction. F7 arms the motor only after
initialization with steering centered and pedals released; press F7
again to stop. Pause, focus loss and disconnect also disarm it.
On the US and European discs the game's own switch is under **Options →
Controller → Driving Force → Force feedback**. It starts on and is
independent of the host switch. F6 calibrates the PC controls.
Physical output has not been verified. See the [test scope](VALIDATION.md#usb-feedback).

## Local builds and disc revisions

Use `am.py play` for headless tests. It enables live translation of code
loaded from the disc during play. When invoking `ps2run` directly without
a window, set `PS2_EE_LIVE=1` and `PS2_VU_LIVE=1`, and point `PS2_EE_CXX`
and `PS2_VU_CXX` at Clang. Without live EE translation the US boot stops at
frame 60. Check the final frame count in the log.

Local development discs: USA (SLUS-20642, 1.02) and Europe (SLES-51191,
692C87AD). Address-specific features require an exact boot ELF match. Other boot
revisions of these serials can build with fixed-address hooks disabled.
The launcher checks the boot entry, executable segments and AFS indexes.
Discs booting through custom loaders are unsupported. ZIP import accepts one
ISO, stores it by content checksum and never extracts other entries. Images
with identical boot programs reuse the translation; assets come from the
selected image. Rerun **Prepare / repair** after changing discs or tools.
Building the runner alone does not establish gameplay, audio, HUD or save
compatibility. Track open work in the [acceptance checklist](ACCEPTANCE.md).
See [validation notes](VALIDATION.md) for the actual disc
checks.

## Origins

| Project | Revision | Integration |
|---|---|---|
| [Auto Modellista Enhanced](https://github.com/pharmerdan/auto-modellista-enhanced) | `ba7dc0cb6ce9d21982b2049fb6dd9813745047a4` | Source base, graphics, HUD, menu, settings, Metal and recompiler |
| [Auto Modellista Ally](https://github.com/Cyberbonzo/auto-modellista-ally) | `3cc031d35821cab71db39c08e11c13099311262a` | Steering, US garage hooks, speed and metric HUD; see [Ally license](ally/LICENSE) |
| [Automobilista-native](https://github.com/muhammadraihansbq-sty/Automobilista-native) | `b1ae5c4c053ea50649c31ae39b502e45869ea45a` | Windows launcher behavior, mouse profile, fullscreen and driving-key conventions reimplemented in the shared launcher |

Based on ps2-native-recomp by exoteric33 and ps2-web-recomp by Samir Nuri. Widescreen locations from
nemesis2000's PCSX2 patches; continuous US projection adapted from the PAL
approach. PAL progressive video is adapted from PeterDelta's conditional
480p patch. Pressure, input recording, background card writes and SDL wheel
calibration (patch `9cb8f04`) adapted from PipeKnight's Sega Rally 2006 backend.
The same backend supplied USB feedback, queue recovery, readback ordering,
sound pacing, mixer headroom, frame timer and log shutdown fixes. Their
regressions include fixtures from PipeKnight's shared PS2 QA suite.
The SPU2 timing tests adapt the [Tourist Trophy field checks](https://github.com/PipeKnight/tourist-trophy/blob/6a4bb0a6bff0e9a361a848073d7fadb2035ab854/tools/field_audio.py)
by PipeKnight, Samir Nuri and exoteric33 (MIT) for Suzuka, uncapped playback and F5/F8.
See [MIT license](LICENSE) and [IPU notice](runtime/src/ipu/NOTICE).
Third-party libraries retain their own licenses. Unofficial project, unaffiliated
with Capcom or Sony.
