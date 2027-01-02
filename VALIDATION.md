# Next version

On the branch `next`, not released. The engine is ps2nr `f3c71fe`; 1.1.0 has `dfd8b2b`.

- The wheel page counts steering from the middle of the axis, so the wheel need not be held straight while it asks for the pedals. An older `wheel.ini` is read as before.
- Windows: an `.iso` of another disc is named as soon as you press Play, before any tool is downloaded. The check is ps2nr's `DiscImage.cs`. `.bin`, `.cue` and `.zip` are checked by the setup, as before.
- **American disc: no more compiling when a mode is opened for the first time.** The game keeps parts of its program outside the boot program, and the setup prepared only the two that the first race needs. Garage Life, the theater and the opening film
  had theirs compiled during play: 49 seconds for Garage Life, 125 for the theater and the film, on a busy server. The setup now translates all of them from the disc ([modules.py](scripts/modules.py)), except the web browser of the former online service. The European disc has no such parts. First trial: the files alone are not enough, because many functions are only reached through pointers. The setup therefore names every function too, and the engine has to keep
  a module's data apart from its code (a small change in ps2nr). With both, 97 to 98 % of each part's code is translated, the rest is padding. Not tried in the game yet.
- `auto` for the resolution takes no notice of pictures while programs are compiled.
- **VSync has a third choice, strict**, for a screen that still tears with VSync on. It costs some more delay, and on a screen slower than the game the game slows down too. F1 offers it only where it differs from on. Not seen with a graphics card yet.
- **The screen may sleep** while the game is minimized, and five minutes after the last input while its menu is open. Before, a forgotten game kept the screen on all night.
- F1 names a smaller resolution once when the graphics card is too slow or the picture has more lines than the window. A new sharpening for enlarged pictures (FSR 1) is off at first.

The program keeps its own start window. ps2nr has one for all games, but it shows no progress of the setup and has no repair, no shortcut and no ZIP files.
The folder is chosen in the installer, as before.

# Desktop validation · 2026-12-22

## Local disc

USA SLUS-20642, `VER = 1.02`, NTSC, PCSX2 ID `6D76177B`. The boot ELF matches
the Ally reference. The translator found 519,615 instructions, 8,259 functions
and 41,741 entries, in 130 units. The same inspector rejected a Sega Rally
2006 image. All generated code, captures, state files, ISO and saves stay local.

Europe SLES-51191, PCSX2 ID `692C87AD`: 453,172 instructions, 7,856
functions, 37,519 entries and 113 units. Both US and PAL use exact
boot SHA-256 for address-specific features. In a negative test, changing
one bit at each of offsets 0x820 and 0x824 in an in-memory copy retained
the PCSX2 ID but selected `generic` for each disc. `--pal-480p` rejected
the US disc before compilation.

### PAL video selection

The private PAL build inserts a call at entry `0x00100328`. It changes
the video library's three arguments before the translated shifts at
`0x00100334`, `0x0010033c`, `0x00100344`. A write to the original EE
instructions after translation would not modify the compiled function.
The option checks the 16-bit selector at `0x011e1f9c` and the requested
video mode. Test the actual choices from the same selector state:

| Selection | `--pal-480p` | Expected `SetGsCrt` |
|---|---|---|
| 50 Hz | off or on | PAL `0x3` |
| 60 Hz | off | NTSC `0x2` |
| 60 Hz | on | non-interlaced `0x50`, field 1 |

Use `PS2_TRACK=11e1f9c,4` to observe the selector or `PS2_TRACK=511304,4`
for the camera. The two `display-*` tests exercise synthetic mode
requests and GS line counts separately from the disc checks.

On Windows Vulkan, press Cross at 160 to choose English and save the
display selector at 305. Run `python tests/pal_video.py WORK --disc ISO
--state SELECTOR` with the PAL build directory. Select 50 Hz with Cross
at 335; for 60 Hz add Down at 310. The selector became 1 at frame 314.
Before the fix, the requested `0/0x50/1` reached the BIOS, but the next
GS write restored SMODE2=1 immediately after SMODE2=2. The real trace
and both synthetic field cases caught the overwrite. When the option is
enabled, keep the low bits at 2 only during the PAL runner's 0x50 mode.

Retest `qa/video-14ij1ifa` on 2026-12-23, same frame-305 state, through 675:

| Selection | Option | Actual interlace/mode/field | EE cycles |
|---|---|---|---:|
| 50 Hz | off | 1/0x3/0 | 3,981,326,955 |
| 50 Hz | on | 1/0x3/0 | 3,981,326,955 |
| 60 Hz | off | 1/0x2/0 | 3,651,017,518 |
| 60 Hz | on | 0/0x50/1 | 3,651,017,518 |

All four 640×448 card prompt captures matched (SHA-256
`2f6576a4f8dc7776770281b1a1e15fe03ea21091a9ebcee4110edc072be5a2be`).
The game uses 448 active lines in the 480p mode. A separate CLI run
confirmed the final SMODE2 remained 2 through frame 2040. With 60 Hz
and the option enabled, decline card creation at 410, then press Start
at 1450, 1600 and 1760. Save at 1800. The main menu shows Arcade at 1920.
Redirected Windows CLI logs now include the runner's output after CTest.

### PAL native memory card

On a **new disposable card** from the same selector state, choose 60 Hz
with progressive scan, then Left at 410 and Cross at 445 to create data.
On the format prompt (state 620) use Left at 640 and Cross at 665. Use
six-frame presses throughout. Captures at 700, 770 and 840 showed format,
game data creation and success. Through frame 1450 the format run logged
3,088 page reads, 1,730 writes and 154 block erases. The 8,650,752-byte
image contains the PS2 superblock, `BESLES-51191SYS` and `icon.sys`.

In another process, boot from disc without loading state, using a copy of
that card. Select English at 160 and stock 50 Hz at 335. At 4:3 the
projection was `3FAAAAAB`; at 360 the game was autoloading, and at 405
it confirmed success. At 780: 487 page reads, no writes or erases. Both
card files have SHA-256 `a5ed93ce39eb8d81674f19355475754335158149de2050b47245a1c2ad02f3ce`.
This is the game's initial system data, separate from a career checkpoint.

### PAL race replay

From the 1800 menu state, press Cross for six frames every 160 frames
from 1940 through 4340. Arcade → Single Race → Suzuka → Mazda RX-7, normal,
blue, automatic. The run reached 4950; save the grid approach at 4350.
Reload it, hold Cross from 4351, save `qa/rolling.state` at 5040. A heavily
loaded diagnostic run timed out at 5094 after writing that state. It is
not a completed 5160-frame run. The state SHA-256 was
`43e818cb3fe5dfaa354590a7b07b2f8a8aeb57ae2e00a629b2190c480d6d757d`.

On Windows Vulkan, `AM_PAL_480P=1`, `PS2_VU_LIVE_JOBS=1`,
`PS2_VU_LIVE_DELAY_MS=600000` for the short replays. Run
`python tests/hud_race.py WORK --disc ISO` and
`python tests/quick_card.py WORK --disc ISO --frame 5040`. All four HUD
processes reached 5071. Checked the 4:3, 16:9 and 32:9 projection at
`0x511304`, shifts of 64 and 184, and the five gear/speed sprites separately
from 100, 64 and 64 dial triangles. Visually inspected the centered and
anchored captures in `hud-aa2aprfc` (129 km/h at 5045, 133 at 5070).

| 16:9 center vs edges | Left | Map and lap | Instruments | Outside all three |
|---|---:|---:|---:|---:|
| 5045 | 14137 | 3908 | 27328 | 0 |
| 5055 | 14208 | 3909 | 27177 | 0 |
| 5070 | 14160 | 3909 | 27192 | 0 |

`quick [QA] uktoqytq`: the four-process test saved at 5045, loaded
that state at 5050, reached 5110 with the newer card, matched the full
synchronous control and recovered the damaged copy.

## Windows x64

### Installed Windows entry point

In a disposable Windows checkout, build with `py -B scripts/windows/package.py
--out local/old --version 0.1.0`, repeat with `local/new` and `0.1.1`, then
`py -B tests/windows_entry.py local/old/AutoModellista.exe --update local/new/AutoModellista.exe`.
The installer and shortcut target are compared to the portable EXE. The
test rejects a different serial, imports a nested ISO, reads the saved path
and invokes Play on the installed form. It checks SDL controller input,
driving keys, mouse movement, fullscreen switching, quick save/load and menu
handling. During the update, only this test's private `am.py` and `env.ps1`
are damaged. Relaunch must restore them without relinking the game or
changing the disc selection, quick state, graphics or mouse configuration.

The [Windows clean installation test](https://github.com/PipeKnight/auto-modellista/actions/runs/51211675788)
passed at `1a104ac` after the CMake path fix. The direct runner check
`drive-_gsz6alo` also showed a virtual controller's Y as `1000 triangle`
at 76, following the menu pause and return to 46 via F8.

### Disc input and sourced assets

Run `python tests/disc_py_input.py` and `python tests/disc_selection.py --tool
local/windows/tools/eerecomp.exe` (use the host's tool path on Unix). Append the
US and PAL ISO paths for an in-memory revision check; the test alters two words
in a private copy and requires generic mode. The synthetic ISO contains three
valid one-entry AFS archives. Changing only a payload must preserve the ELF,
create a different cached image and leave the first one intact. The generator
must detect even a one-byte edit with no size change. `disc-input` exercises
the native parser and static translator as part of `--test`.

For private disc runs, use `python tests/disc_assets.py WORK --disc ISO` with
the matching build and Clang on PATH. The test puts a conflicting loose
`AFS00.AFS` in a disposable profile. `PS2_TRACE_DISC=assets` records a checksum
of the first sector of each completed game read. The test compares each checksum
to the ISO and requires a nonzero interior AFS00 sector. This samples reads,
not the contents of every file on disc.

On 2026-12-23 Linux US `0521od_w` matched 90 distinct first sectors
through frame 2100, including payloads from AFS00 and AFS01_PU. Windows
PAL `y9pcd5hd` matched 110 through frame 2250, including AFS00, AFS01_PP
and AFS02. `disc-input` also switches A → B → A with identical name,
length, boot ELF and asset locations, verifying the changed byte through
the IOP file API on each switch. The
[three-platform run](https://github.com/PipeKnight/auto-modellista/actions/runs/51214796549)
passed the ISO, ZIP and translation identity checks (Windows 26 native
tests, Linux and Apple Silicon 25 each).

### Easy Setup

Use `python am.py prepare ISO` twice. The second pass should report
`Verified warm cache`. Run `python tests/easy_setup.py WORK --disc ISO`
with the same compiler in PATH. It works in a new private directory
and checks an interrupted process, a competing lock, damaged output,
obsolete batches and a second execution without translation, including
the exact stop frame and cycle. It also checks the bytes and timestamps
of a test card, garage profile, graphics settings and quick state.

Identity v4 continues past the old Arcade menu route on both verified
discs. It selects the default car and automatic transmission and accelerates
to frame 5010 (US) or 5260 (PAL). On US, Square replaces Cross for 13
frames from 4750. The button sequence is part of the cache identity.
A successful setup requires
at least 60 speed changes in the 30–400 km/h range in the last 240
intervals, using the relocated player object, plus completed EE and VU
translation. Unknown revisions still run 15 frames without scripted input.
An interrupted run must leave no valid completion record. The launcher
reports each compiled batch and the final compiler drain; only the private
log contains the tracked speed words.

The initial US racing setup (`2u93y962`, runner `558ec56b416213b7`)
took 591.58 s using software GS. It produced eight EE libraries,
three corresponding whole-window markers and 116 VU programs in
34 libraries. A second software run matched all 395 track lines and
24,627,122,176 cycles, but built **five additional VU programs**.
The host interpreter had followed register jumps without ever reporting
the targets to the compiler. A compiled caller then dispatched the
same targets individually. `vu-indirect` reproduces this with a small
JALR/JR pair, checking both delay-slot writes and the interpreter
counter on the second invocation. During setup, `run_fast` now queues
the actual targets while interpreting, without writing microcode dumps.

Isolated US reproduction: start with a fresh VU directory, prebuilt EE
libraries, `qa/race.state` at 4400 and a scratch card. Use headless Vulkan
1×, `--press 4401:cross:609 --rtc 1797984000 --frames 5010`, capture
5000 and track `@53f170+17c,4`. Set `AM_DRAIN_LIVE=1`,
`PS2_VU_LIVE_DELAY_MS=600000` and `PS2_VU_LIVE_JOBS=2` so the first
run interprets the entire sequence before compiling at shutdown. Repeat
with the resulting cache and a fresh card. The old runner `9fp0jkur`
compiled 34 programs and then four more. The corrected `4a94v9yp` built
114 then **zero**. Its cold key set covered all 38 old keys and the five
additional keys observed on the full software route, all present in the
long driving cache. All four processes matched 391 track records, frame
5000 (`d1c886ee8a7f1b60`) and 24,627,122,176 cycles.

The corrected Windows routes used software GS for preparation, then a
fresh process, scratch card and Vulkan 1× for verification. Both returned
`Verified warm cache` on the second preparation and drained both queues
without translating again on playback. The speed records matched exactly
between backends. No unlisted cache files appeared.

| Disc / run | Setup s | Stop frame / cycles | VU loaded | Verified files | Speed records | Peak in last 240 intervals |
|---|---:|---|---:|---:|---:|---:|
| US `b4sqdn0o` | 602.39 | 5010 / 24,627,122,176 | 129 | 25 | 392 | 165.090 km/h |
| PAL `2ikwy53i` | 494.79 | 5260 / 26,187,215,585 | 124 | 13 | 466 | 181.711 km/h |

Windows cold runs, 2026-12-23, software renderer and scratch cards:

| Disc | Frames | EE cycles | New VU programs | Cache files |
|---|---:|---:|---:|---:|
| US | 2100 | 10,323,886,223 | 17 | 12 |
| PAL | 2250 | 11,392,460,987 | 12 | 4 |
| Synthetic | 15 | 88,473,630 | 0 | 0 |

These are the initial cold runs. With a host-clock reading, PAL repair
`bce1ip2j` stopped two cycles later than the initial pass. The current
test and isolated setup use `--rtc 1797984000`, also included in the
cache identity. PAL `q4imp0e5` matched **11,392,460,989** cycles on all
four runs (cold, warm, rebuild and repaired); both replay runs loaded all
12 vector programs with no new translation. The normal game uses its
own clock settings.

Windows US `kjziqnb9` also matched 10,323,886,223 cycles through
interruption, repair and relaunch. A failed compiler was rejected,
the orphan marker did not prevent full translation, and the missing
library was rebuilt. The number of files may vary with worker batching
(12 cold, 11 after the final repair). Both regional tests preserved the
bytes and timestamps of the four player files.

US on Linux `2heaflmh` passed the recovery test. A failed compiler
stopped at the first missing translation without publishing success.
After deleting the library named by a whole-window marker, the runner
rebuilt all 10,980 instructions. Repeating preparation restored the
library. A damaged batch and obsolete `setup9999` were also repaired.
The [synthetic workflow](https://github.com/PipeKnight/auto-modellista/actions/runs/51213543028)
exercised preparation and reuse through the platform launchers.

### Game checks

LLVM-MinGW Clang 23.1.1, SDL 2.32.10, wgpu-native v29.0.1.1, GeForce RTX
4070, Direct3D 12 (DXC). Tests use offscreen output and separate QA data.

* At frame 300, `PS2_TRACK=5403a4,4` reported `3FAAAAAB` at 4:3 and
  `3FE38E39` at 16:9. The initial memory-card dialog occupied 516×324 and
  387×324 pixels respectively on the 640×448 surface. After 16:9 presentation
  this preserves its proportions. This checks the US writable projection
  and one UI scene, not every HUD element or camera.
* With a fresh QA card and `--headless --aspect 16:9 --metric --racing
  --progressive --autosave`, scripted input reached Arcade → Single Race →
  Suzuka → Dodge Viper GTS → automatic transmission. Captures show the menu
  at 1800, course at 2100, car at 2550, track at 3900 and starting grid at 4500.
  The run reached frame 4800. It declined card creation, so the garage path
  was not tested by that run.
* Reproduce by passing `--frames 4800 --frame-every 150 --frames-dir DIR
  --save-state 4400:FILE` after `--` with a pre-created capture directory.
  Append `--press 150:cross:6`, then six-frame Start presses at 1280, 1450,
  1640, then six-frame Cross presses at 1800 through 4360 every 160 frames.
  Keep the resulting state private. Reuse it for comparisons with
  `--load-state FILE` and the same disc and build.
* From frame 4400, replay port 1 with neutral sticks and Cross from 4401
  until 4870. Track `*(uint32_t*)0x53f170 + 0x17c` (here `PS2_TRACK=53428c,4`)
  as a float in km/h. The car stayed still without input. Both 128 and 255
  Cross pressure reached 128.11 km/h at 4870 with identical speed traces.
  With the throttle released, the speed was 118.79 at frame 4985. With
  Square pressed at 4870 it was 68.50 at 4930 and zero at 4985. These are
  game measurements, separate from SDL → SIO2 pressure-byte tests. The
  matching traces do not establish proportional throttle in Arcade.
* The SDL window loop with dummy video/audio drivers and a virtual gamepad
  reproduced this result. Set `PS2_PAD_LOG=1`, `PS2_PAD_PROFILE=racing-triggers`
  and `PS2_PAD_SCRIPT` to a file containing these lines, then load the grid
  state with `--window --frames 5010`:

  ```text
  0 plug 0
  4460 axis 0 righttrigger 4096 410
  4870 axis 0 lefttrigger 32767 140
  ```

  The game polled mode `0x73` (analog sticks, digital buttons), not `0x79`
  (pressure). RT mapped to Cross at 32/255 and gave 128.11 km/h at 4870;
  LT mapped to Square at 255/255 and stopped the car at 4985. Both released
  at 5010. The virtual audio queue ran dry during this loaded run; it does
  not verify real-time playback.
* On the coast run at frame 5010 the HUD read 115 km/h while the memory
  value was 115.75. The speed-dependent steering curve now takes this value
  directly. The profile test checks the captured sample and a missing car.

### US HUD regression

Use the frame-4400 state above and the same US runner. With a separate
test card, run `--load-state PATH/race.state --press 4401:cross:600
--save-state 4790:PATH/rolling.state --frames 4792 --aspect 16:9`.
Keep `rolling.state` under the build's `qa/` folder. With the compiler
on PATH, run `python tests/hud_race.py WORK --disc ISO`, where `WORK` is
the private `local/<host>/SLUS_206.42-...` directory. Generated captures
stay under `WORK/qa`. Recheck a capture using `--existing DIRECTORY`.

On the original layout, edge anchoring moved only the orange lap label
(difference bounds x=472..560, y=19..47), leaving the count, map, times
and instruments behind. The race uses GS atlas pages 2D00 through 3000
instead of the PAL pages 2B00 through 2E00. Keep the two layouts separate.
Compare frames 4795, 4805 and 4820. Only race overlay pixels may differ
when the anchor changes. The test also checks the position of shifted
draws against the 16-pixel margin at 16:9 and 32:9. The initial mapping
alone moved four of the five digital instrument sprites: the `km/h` label
ended at y=426 rather than 425 and was left behind. The regression test
counts the five sprites separately from the animated dial triangles (43,
43 and 41), plus the map, lap label, markers and time/position sprites.

Windows US replay `qa/hud-lqh7s_0v` passed. The position and time panel
moved left by 64 pixels at 16:9 and 184 at 32:9; map, lap and instruments
moved right by the same amounts. The 4:3 run kept its native coordinates.
Inspected the rescaled frame 4805 with the corrected km/h label.

| 16:9 center vs edges | Left | Map and lap | Instruments | Outside all three |
|---|---:|---:|---:|---:|
| 4795 | 14681 | 4075 | 26805 | 0 |
| 4805 | 14730 | 4077 | 26830 | 0 |
| 4820 | 14192 | 4079 | 26873 | 0 |

### Card and quick-state checks

`save-files` runs via `--test` or `am.py check`. It uses generated cards
in a private temporary directory, including SIO2 writes to pages 5000 and
5001 on opposite sides of the 50-frame flush. At exit the two callbacks
must see the first and then the second image; the backup must be the
original. An uncorrectable page with an unavailable backup directory
must leave a healthy card untouched. The shared `ps2-qa/check_card_writer.py`
harness passed first on the sibling patch and then with `Card` and the
writer extracted directly from `ea3b119` (`local/windows/card-harness`).
With the first disk write held, 500 ticks ran after a second change.
Ordered writes, failed I/O, retry, exit and callback thread affinity passed.

Use `python tests/quick_card.py WORK --disc ISO` with the same US rolling
state as the HUD test (pass `--frame N` for another rolling state). Each run creates a new QA directory containing
spaces and brackets. `PS2_TEST_KEYS` invokes the runtime F5/F8 handlers
and `PS2_TEST_CARD_DIRTY` marks page 4000 with a frame number and ECC.
The first process changes the card at 4792 and saves at 4795. The second
changes it at 4793 and requests a load at 4800. Verify the backup and
quick-state sidecar byte for byte and check the current card separately.
A third process starts with the same earlier card and changes the same
page at 4793 but exits at 4798, forcing a synchronous write for comparison
against all 8,650,752 bytes of the periodic save.
A fourth process receives a copy with the last 528-byte page cut off
and a copy of the actual backup. It must keep the damaged image unchanged
beside the restored file and recover the original bytes with no guest writes.
This tests state/card isolation, not native career progress.

`python -B tests/quick_audio.py WORK --disc ISO --runner RUNNER --recovery`
also tests F8 with an empty file, a missing final byte and a damaged
SIF reply queue that still has the end marker. The third case must
restore the machine after a late failure. All three must keep the file
and reproduce the no-load control's RGB, PCM and cycles.

In the original Windows `corrupt-iyaxp6sz` trial, losing one byte just
before the end marker made the decoder preallocate a reply queue from a
bad count. Private memory reached 84,898,922,496 bytes. The regression
tests use a small count instead. All five short-input checks failed with
the `b68eb83` header and passed with the bounded reader (`bounds-ab-vmujo2o6`).
The reader checks the remaining bytes before resizing fixed-width
containers and decodes variable-width records individually. The on-disk
format stays at v11. The same preallocation pattern was present in the
local `desktop22` QA snapshots for Sega Rally 2006, ToCA Race Driver 3,
Tokyo Xtreme Racer 3 and Tokyo Xtreme Racer Drift 2; those ports were
not runtime-tested here.

`corrupt-h1z5b7ed` reran the original US tests under a 2 GiB Windows
per-process job limit. Empty and truncated states were rejected. A late
failure restored the running race in 46 ms. Two more F8 presses at 4851
and 4852 loaded 4850 twice before the 50 ms audio buffer had filled.
All five runs reached 4970 / 24,430,514,176 cycles with identical final
RGB, exact expected SPU2 audio including any repeated samples, no drops
and no underruns. `save-files` passed 101/101 on both Windows discs.
US WASAPI `a6zcyf54` matched all 164,864 device frames after F8. Linux
`audio-e4zLlZsL` passed four save and audio tests and `cc043szm` verified
the US card through recovery.

On `3beb200`, `am.py check` passed 50/50 on Windows and 49/49 on Linux.
The US `--recovery` controls `bmxcecue` (RTX 4070) and `yrd4arng`
(llvmpipe) each matched their respective failed-load runs exactly.
Cross-host comparisons also matched 24,184,754,176 cycles and the full
SPU2 WAV. At frame 4920 the two Vulkan devices differed at 321 of 286,720
pixels (mean absolute channel difference 0.1172). The same differences
were present without F8.

#### Headless exit during a live VU build

The original Windows PAL `--recovery` run `f7bj_lsr` finished all
eight replay checkpoints but hung on exit. The `ps2 live-vu` stack
showed DLL initialization waiting in UCRT `_register_onexit_function`.
The single-threaded host used to join its workers only from `atexit`.
It now joins EE and VU before returning from `main`, after any requested
setup drain, including when setup failed.

Private A/B `exit-race-wvstljxw`: replay 5040–5170 with F5 at 5090,
RTC 1797984000 and separate copies of the initial 26 VU libraries
(114 programs). In both builds, use a test barrier immediately before
`load_library(final_path, loaded)` in `vu_live.cpp`: signal that the
library is ready and wait on the worker condition for `g->stopping`.
After `emulate()` wait for the ready signal before leaving `main`.
This forces the same DLL initialization to coincide with worker shutdown.
With `3beb200` the process hit the 22 s timeout. The corrected host
exited with status 0 in 2.173 s. Both matched all eight checkpoints,
25,744,847,480 cycles, final RGB and the original SPU2 WAV.

Without instrumentation, PAL `bmr9puyb` and Linux US `bum_nznx` passed
`--recovery`, including the 64,000 stereo frames after restart and all
three invalid states. PAL also matched the original run's RGB and WAV.
Windows `exit-early-4usjme1m` returned 1 for a missing state and 5 for
a missing replay, or 6 for either during setup. Neither failure reported
a completed drain. `am.py check` passed 50/50 on Windows and 49/49 on
Linux after the shutdown change.

On Windows the US replay still lost F5 at 4795 while a slow VU compile
outlasted the five-second rename retry. All 95 `save-files` checks had
passed. To reproduce independently of disk speed, run `compiler-handles`
through CTest. The live compiler launches a probe with an inheritable CRT
handle open for `quick.state.tmp`. Against the pre-fix library, the child
identified the same file with `GetFinalPathNameByHandleW` and exited 2.
The compiler and linker now use an explicit handle list containing only
their NUL input and shared output log. The probe checks both children and
verifies delivery of both stdout and stderr from each.
The same probe passed on the updated US Windows runner's runtime library;
`save-files` passed 95/95 in that build.

Windows US `0530cd9`, four separate game processes per backend: Vulkan
`qa/quick [QA] p7rwgt0d` and Direct3D 12 `qa/quick [QA] b3cgumsd` passed.
F8 returned to frame 4795, warned about the newer card, and reached 4860.
The periodic writes finished before the final frame limit message,
whereas the synchronous controls wrote after it. Both final cards had
SHA-256 `ce0df05d72eaf4cc9d4195036a4126761e01a23119e800d2ff3b96cb389999bb`.
Both recovered the original backup and retained the 8,650,224-byte damaged
copy. An earlier D3D12 launch (`29wr9p7o`) crashed in the NVIDIA driver
before boot; this is tracked under graphics recovery.

## Linux x64 and cross-platform checks

Ubuntu 24.04 under WSL2, Clang 18, Vulkan via Mesa llvmpipe. Sources,
generated units, dependencies, ISO and build tree were on the native Linux
filesystem. The real US build passed 15/15 tests. `am.py play` with
`--headless --aspect 16:9 -- --frames 310 --frames-dir DIR --frame-at 300`
reached 310 frames and 1,525,678,116 cycles, matching Windows. Frame 300
was byte-identical on both hosts (PPM SHA-256
`782c79defb849d2b574aa3d96bed702cf46b748584c67c7ba8d4214e9a6dff82`).
This checks one boot screen, not Linux race performance.

`play.sh` on native WSL2 ext4, Ubuntu 24.04 with Clang 18, real US
disc, 19/19 CTest: `./play.sh game.iso -- --no-record --frames 85`
then `./play.sh -- --no-record --frames 85`. SDL dummy video/audio with
software rendering and virtual controller: Back at 2, Start at 3,
Circle at script tick 30. Both sessions opened the quick menu on frame
3, resumed, and ended at 85 / 419,758,116 cycles. Verified 16:9,
fullscreen, 3×, racing-triggers and player card path. At frame 60 the
first start translated 10,980 instructions plus 195 in the called main
function. The next launch loaded both libraries without a stop. A
background optimization was interrupted when the first session exited
(`compiler stopped with code -1`); this was not a completed warmup.

On Ubuntu, `python3 -B tests/linux_entry.py --container` in a clean checkout
builds the image and a synthetic disc. [Run 51208745306](https://github.com/PipeKnight/auto-modellista/actions/runs/51208745306)
blocked a concurrent launch, opened the menu at frame 3 and closed normally
at frame 15 / 88,473,630 cycles, twice. The second launch reused the
disc, toolchain and executable. Both offline compiler probes returned 73
when loaded by the host. This exercises the shortcut script with SDL dummy
devices on Ubuntu, not the Steam client or Bazzite hardware.

### Handheld launch and relaunch

On the handheld, prepare the US disc as in the [Steam instructions](README.md#run-from-source).
For this check set the shortcut's launch options to `PS2_PAD_LOG=1 %command%`.
Launch it in Gaming Mode, open the quick menu with Select + Start, close
with Circle, then save and load with F5 and F8 (bind two rear buttons to
these keys or use a keyboard). Quit normally and repeat from Steam without
selecting the image again. From the checkout, pass the two matching
`local/linux/SLUS_206.42-62d6380687050d42/player/logs/ps2run_*.log` files to:

```sh
python3 tests/handheld_session.py FIRST.log RELAUNCH.log
```

The check requires fullscreen 16:9 at 3×, racing triggers, Vulkan,
the controller menu, two different quick saves restored in the same
profile and no reported swap-chain drops. `--scripted` is for the QA
controller script. Record the device, OS, Steam Input layout and observed
return to Gaming Mode separately; the game log cannot identify the client.

US `handheld-TZZwsh1W` on Ubuntu 24.04, SDL2, llvmpipe and Xvfb:
`xwininfo` showed a 1280×720 window at +0+40 without a window manager,
even though SDL reported fullscreen and WebGPU used 1280×800. Vulkan
returned `Outdated` repeatedly. Bare `handheld-sUy45o4N` recorded only
39 presents in each fullscreen run. The same test with Openbox 3.6.1
showed 1280×800 at +0+0 and no dropped pictures. Use a managed display
or `--windowed` for this X11 setup.

With Openbox, `play.sh --native ISO`, `play.sh` and `play.sh --classic
--windowed --scale 1 --aspect 4:3` loaded frame 4790, opened the menu
at 4794, resumed and reached 4850 / 23,840,690,176 cycles. All three
logged 77 presents, including redraws and replay after F8. Each readback
matched the reference shader. The first occurrence of each of the 60
guest frames matched across the two 3× runs (1920×1344 to 1280×800).
Menu time advances the pad script while guest time is paused: F5 saved
4805 and 4798 respectively, so the two states are not directly comparable.
F8 restored the corresponding state in each run, including 4819 on the
classic path (640×448 to 960×720). All card sidecars were 8,650,752 bytes.
Both relaunches reused the runner and remembered ISO. This exercises the
Linux shortcut and virtual controller, not a physical handheld.

### Desktop CI history

[CI run 51147910031](https://github.com/PipeKnight/auto-modellista/actions/runs/51147910031)
linked the synthetic runner and passed all 15 tests on each of Windows x64,
Linux x64 and macOS arm64. macOS has not been tested with the disc.

[CI run 51161522764](https://github.com/PipeKnight/auto-modellista/actions/runs/51161522764)
at `cada73f` passed all 18 tests on each of the same three hosts. This
includes the display tests and `save-files`. On Windows, holding the
destination of `MoveFileExW` returned error 5 and holding its source
returned error 32. The 1.5 s destination hold failed at `ea3b119`; both
holds passed after applying the bounded retry to both errors. No files
from either disc were used in CI.

[CI run 51174851972](https://github.com/PipeKnight/auto-modellista/actions/runs/51174851972)
at `0530cd9` passed 19/19 on Windows (including `compiler-handles`) and
18/18 on Linux and macOS. Both video field inputs are covered.

[CI run 51181840804](https://github.com/PipeKnight/auto-modellista/actions/runs/51181840804)
at `005e846` passed 19/19 on Windows and 18/18 on Linux and macOS.
The synthetic program now places its return instruction at the video
entry so all three builds compile the PAL hook and test the final GS write.

### Apple Silicon bundle

On arm64 macOS 15 or newer, use `bash scripts/mac/package.sh` from a
clean checkout and `bash scripts/mac/check.sh "local/mac/Auto Modellista.app"
"$(mktemp -d)"`. The bundle uses a pinned SDL2 framework and static wgpu.
The original two-instruction loop in `tests/synthetic_disc.py` is a
65,536-byte synthetic ISO fixture. Its boot file shares a disc name with
the PAL edition but must select `generic`. Test the CLI, invalid media,
local compilation, framework resolution, the exit frame and unchanged
runner identity on ZIP reuse. Verify the app signature before and after.

[CI 51193605832](https://github.com/PipeKnight/auto-modellista/actions/runs/51193605832)
at `3c95e0c`: 18/18 tests ran against the arm64 bundle and passed.
Launch Services (`open -n -W`) started a Cocoa window with software SDL
presentation. ISO, ZIP and window runs each reached 3 frames in 17,694,726
cycles. The ZIP reused the same runner, extraction matched the ISO and the
bundle signature remained valid. Windows CLI ISO and ZIP boots reached
the same cycle count. This does not exercise Metal or the disc picker.

[CI 51251336173](https://github.com/PipeKnight/auto-modellista/actions/runs/51251336173/job/158311211449)
at `23f101e` exposed one Metal device (`Apple Paravirtual device`). The
separate Launch Services run with `PS2_GS=gpu` presented through WebGPU,
reached the same frame and cycle count, and closed normally. The two
49-test runs passed. To check a specific release without rebuilding its
DMG, dispatch `check-dmg.yml` with the successful package run ID while
its artifact is available. That check requires a Metal device.

[Run 51252622499](https://github.com/PipeKnight/auto-modellista/actions/runs/51252622499)
verified the `a475df0` DMG from run 51248091399 and tested it read-only.
The synthetic program ran on Metal. All 32 pictures at each of 1×, 3×
and 4× matched synchronous readback (0, 16 and 16 packed). The regular
scale transition and four allocation/shader failure cases below passed
with exact VRAM, CLUT and depth on the paravirtual adapter.

On the **private Mac with the game**, run:

```sh
python3 tests/desktop_boot.py "/path/to/Auto Modellista.iso" --app "/Applications/Auto Modellista.app"
```

This uses a fresh work directory under `local/boot-*` for the packaged
app and a disposable card. Check the real Metal device and WebGPU window,
guest cycles, final frame, exact PPM digest and unchanged app signature.
The US reference is frame 300 through 310. The PAL route selects English
and 60 Hz with progressive output, stopping at the card prompt at 675.
Keep this run and its outputs on the local machine. The same script
without `--app` checks a source build headlessly.

Windows Vulkan replay of `tests/desktop_boot.py` passed on both local
images. `boot-1f993i6m` reached 310 frames / 1,525,678,116 cycles and
`boot-nxw8g_3i` reached 675 / 3,651,017,518. Both matched the references
above byte for byte, including the cold PAL run without a selector state.

### Graphics regression commands

- `ctest --test-dir BUILD -R graphics-controls --output-on-failure` sends
  SDL key events and virtual controller presses through the window input
  loop, reads the pad protocol and reloads a test settings file.
- `python tests/window_startup.py WORK --disc ISO` uses a disposable
  profile, SDL dummy display and virtual Select+L3 input. Use `--dx12`
  on Windows with both APIs available. Automatic D3D12 adapter probe and
  pipeline startup faults should each retry once on Vulkan. Forced D3D12
  and a fault in the game at frame 5 should propagate. Select the compiler
  with `--compiler dxc` or `--compiler fxc`.
- `python tests/hud_race.py WORK --disc ISO --scales` checks projection,
  internal pixel dimensions and live HUD coordinates at five fixed aspects.
  `BUILD/ps2blitshadertest FRAME.ppm` takes a private 640×448 capture,
  renders the presentation shader into 1440p and 2160p textures, checks
  alpha coverage, eight different outputs and exact restoration after reset.
  This tests offscreen presentation, not monitor refresh or throughput.
- `python tests/surface_recovery.py WORK --disc ISO --backend vulkan`
  (or `dx12`): a hidden native window, one simulated acquisition error
  every eight presents, GPU timestamps and an unmodified control. Check
  the next frames are presented and final source pixels match.
- `python tests/movie_aspect.py WORK --disc ISO --state MOVIE.state`
  compares the same two moving frames at 4:3, 16:9 and 32:9. Use the
  PAL progressive card-creation route, let the opening play without
  pressing Start, and save at 2260. For a different mid-movie state,
  specify two or more later nonblank frames with `--frames`.

### Windows graphics observations

On the US Viper capture at 4805, CAS alone changed 2,090,254 pixels at
2560×1440 and 4,693,154 at 3840×2160. All six CRT combinations changed
3,652,166–3,654,038 and 8,218,431–8,221,124 respectively. Original after
reset matched the first render exactly at both sizes. Output sizes here
refer to presentation textures, not guest render targets.

US `views-5m7c_d13`, Vulkan, 16:9, 1×: load 4790, hold Cross from 4791,
press R2 for six frames at 4805, 4880 and 4920 and hold L2 at 4845 for
22 frames and 4950 for 18. Inspect every tenth frame through 4970.
The red Viper and the passing silver car have attached shadows, side
mirrors and highlights in the glass. The gantry passes overhead, the
pit wall and cars recede in rear view (4850, 4860), and the track
remains visible to the horizon in bumper view (4890–4920). Chase and
rear views return by 4930 and 4960. This checks visible mirror geometry
and rear-view switching, not a separate live reflection texture.

PAL `movie-probe-fn81_4g2`: the 16:9 captures at 2280 and 2340 matched
the entire native 4:3 buffer byte for byte before correction. Stretching
that buffer to the window turned the circle in the title into an ellipse.
The draw trace at 2278 and 2280 has two untextured clears, a 256×256
transfer to alternating pages 2A60/2660 and a full-screen blended sprite
sampling that page at depth FFFF28. The movie rule checks the matching
upload rather than assuming fixed addresses or a frame number.

PAL Vulkan `film-ta8m8m9e` at 2280 and 2340: 80 black pixels on each
side at 16:9 (mean absolute channel errors 0.500 and 1.210), 200 at
32:9 (1.420 and 3.409). Both runs reached the same cycle count as 4:3.
In the original trace the rule matched all 87 movie draws and none of
the 174 clears or 214 earlier full-surface draws.

US `movie-us-e6cln9n0`: decline card creation at 150 and save at 1780.
Decoding starts at 1736. The US version uploads 16×16 blocks and draws
from x=-1 to 639, already handled by the interface rule. `film-qc7gepxe`
with `--frames 1800 1890` confirmed black side bars of 80 px at 16:9
(mean errors 0.499 and 1.384) and 200 px at 32:9 (1.403 and 3.586).
The matched 4:3 reference had the same cycle count. Reviewed the cold
boot through 2431, including title cards and the moving opening sequence.

US Vulkan `scales-4o53rhmu`: three different visible frames at each
setting (4795, 4805, 4820), including matching draw counts and 16 px
safe margin on the four widened layouts:

| Aspect | Scale | PPM | Projection at 0x5403a4 | HUD shift |
|---|---:|---|---|---:|
| 4:3 | 1 | 640×448 | 3FAAAAAB | native |
| 16:9 | 2 | 1280×896 | 3FE38E39 | ±64 |
| 16:10 | 3 | 1920×1344 | 3FCCCCCD | ±37 |
| 21:9 | 4 | 2560×1792 | 40155555 | ±121 |
| 32:9 | 4 | 2560×1792 | 40638E39 | ±184 |

In the Windows startup test `window-qa-yajk_pzq`, the injected fault
restarted on Vulkan and opened the card once. The second test also hit
`nvwgf2umx.dll+0x80EC56` before boot, recovered, then propagated the
requested access violation at frame 5. This did not pass the requirement
for an uninterrupted D3D12 start in the second test.

PAL Vulkan `2tr6p63c` after ordered window shutdown: five normal exits at
5053 / 25,169,769,080 cycles. The control presented 5041–5053; Timeout,
Outdated, Lost and Error each omitted 5048 only. All other window hashes
matched, with zero differing pixels against the reference shader in each
1280×720 readback. The last three cases reconfigured the swap chain. All
five final source captures were identical. `--existing DIR` can recheck
these files without relaunching the runner; it cannot establish exit status.

US `hj3ryfdx` reached 4803 on D3D12 with and without a single timeout.
The third process faulted in `nvwgf2umx.dll+0x80EC56` before reporting
the adapter, before the simulated Outdated event could fire. Automatic
recovery must cover adapter selection too. DXC and FXC separately reached
15 frames / 88,473,630 cycles on the synthetic disc `compiler-mnckl8pp`.

US Vulkan `ica67g40` and D3D12/FXC `kggsc1a6`: five normal exits
per backend, 13/12/12/12/12 presents through 4803 and
23,609,675,776 cycles. Only 4798 was skipped with each injection.
FXC `s9tzftfp` passed the pre-probe recovery tests, but a separate
software GS run in the same suite reported `nvwgf2umx.dll+0x80EC56`
at frame 3. DXC `_b9ntdn7` passed probe, startup, forced and frame-5
checks. The next software run `hozmei2y` ended with `0xc0000005` despite
the `[window] closed` line; there is no faulting module in its log.
Dummy SDL windows now skip the accelerated renderer probe, and the
test checks the software renderer and rejects crash reports too.

Windows validation after that change passed with both FXC `7rvah6qw`
and DXC `bvbvirmo`. The four software launches per suite logged
`SDL renderer software on dummy`, one card open and one clean window
close each. Probe and startup access violations each ran two processes,
opened the card only on Vulkan, and reached 15 frames. An explicit DX12
failure ran once without opening the card. The frame-5 failure ran once
with the requested compiler and one card open. This confirms the recovery
policy; it does not prove that the NVIDIA fault itself is gone.

### Vulkan device loss

The earlier `inspect` package hit `Parent device is lost` in
`wgpuSurfaceGetCurrentTexture` at US frame 93 (RTX 4070, 621.47). Three
unmodified restarts passed. A private Vulkan layer reproduced the same
stack, frame and EE PC `0x1010` on the `a475df0` ZIP runner by returning
`VK_ERROR_DEVICE_LOST` on acquire after 91 presents. Returning that error
instead on present 91 caused the subsequent `wgpuTextureRelease` to abort.
Both returned `0xc0000409`. This injected a return value for a single
process, not a graphics adapter reset. The original cause remains unknown.

The earlier runner failed at the same two APIs with a one-frame later
injection. Relinking it with a diagnostic `AllowSpontaneous` device-lost
callback confirmed registration but neither path called it before the
native library aborted. The recoverable *surface* tests above don't cover
this. A retry after entering the game would lose unsaved progress.

Private `vkloss-dlb7cduy`: the control, relaunch after both failures,
and `PS2_SDL_RENDERER=1` with both faults enabled all reached 310 frames /
1,525,678,148 cycles with a populated Garage Life card. The SDL path kept
Vulkan for GS work and used SDL Direct3D for output, with zero Vulkan
swapchains and zero injected calls. All five runs preserved the 8,650,752
card bytes. This checks an existing card with no pending writes, not a
crash during a save. The workaround does not fix a lost device.

### Proportional pedals

`python tests/race_pedals.py WORK --disc ISO --virtual` on Windows Vulkan.
Load the private rolling start and replay coasting, pressure 32, 128 and
255 and a matched classic control. Both races polled mode 0x73. Measured
at +55 frames, in km/h:

| Disc and test | Coast | Gas 32 / 128 / 255 | Brake 32 / 128 / 255 |
|---|---:|---|---|
| US `pedals-ms9b9vts` | 100.987 | 105.085 / 111.251 / 119.463 | 93.095 / 71.764 / 48.006 |
| PAL `pedals-b0y61lb8` | 118.516 | 125.057 / 134.563 / 147.067 | 113.865 / 100.781 / 87.508 |

Demand stayed at 16/64/127 for frames +31 to +55 and returned to zero
by +75. Both 75-frame full-pressure traces matched their digital controls
exactly, including speed. A virtual SDL controller changed from RT 128 to
LT 64 and released, giving (64,0), (0,32), (0,0) at +25/+55/+75 on both
discs. Physical controllers and alternate in-game bindings are separate checks.

### US garage checkpoints

Private QA `garage-1rmv4j88`: use a fresh card at 4:3 and enable
`--autosave`. Press Left at 150, Cross at 185, Left at 370 and Cross at
405 for six frames each. Formatting and creation completed by 545.
At 1050 the 8,650,752-byte card (SHA-256
`084d751bb9c8103dc94cb9c46edb5aeb98963b280dd8b594a77ae8218e644a9d`)
contained `BASLUS-20642SYS`. The 142,504-byte PROFILE1 checkpoint matched
the native payload at 900 except the advancing play counter. The native
payload ID was `5c48514c4bde5e7d`. A second boot restored the profile
and showed completed autoload at 120; 483 reads and zero card writes.

Delaying those presses to 230/260/460/490 produced a different native
payload (`eae7764987aadd1a`). Pairing it with the original checkpoint
fell back to that second card but lost the rejected file by 250 before
the preservation fix. Do not compare the live save buffer after leaving
the loader: at 4620 it had been reused and differed at 48,038 bytes.

The original Ally `3cc031d` writer produced a PROFILE1 file from the
native card payload at 900 and the live garage blocks at 8500. SHA-256:
`65bce195492347bd5b96bbe41e40741869e8442035a2939d10b1a0d6536a5219`.
Before migration, cold boot `legacy-cold` showed garage `ad` with its red
Viper and plate at 2410–2690. At 2650 the game had 2936 ticks in Sys+0x58
and 8764 at Garage_Work+0x650. The old writer recorded 3036 at exit at
2750. The game stores and loads the live time at 0x4dd7e0, i.e. +0x670.
PROFILE2 writes there; importing PROFILE1 restores the displaced word from
the matching card and migrates the greater of the two counters.

`python tests/garage_profile.py WORK --disc ISO [--legacy PAIR]` drives
the US game through separate cold boots. PAIR is a private directory with
`memorycard.ps2` and Ally's `garage-progress.bin` for this same scripted
route. The test names the garage `ad`, selects Type 1 and Dodge Viper GTS,
names the car `a` and confirms the default plate. It checks the checksum,
unchanged native image, advancing time, all other profile bytes, settings
and preserved files after a changed card, a bit flip and a truncated file.

Windows US Vulkan `garage [QA] b0c66zbm`: eight successful cold processes.
The native card was created at 1050; the 7600-frame career run changed
the counter from 991 to 8441. On restart it reached 11063. Importing the
original Ally pair gave 8764 → 11386, the same 2622-tick increase. All
other payload bytes matched after repairing the old displaced word. The
captured garage `ad`, Viper GTS `a` and plate `AAAAA` matched visually
and byte for byte between both reloads at 2480 and 2620 (PPM SHA-256
`027537da4e49c6e9b1c5136d4a82d4dadb4e9b05a25bd70cf1b8f6fc997b3bb6`
and `69f15df0ce456a02b212b18a0f12099628385e4513c9059e28ab10acfcb814c3`).
The other card, checksum failure and truncation all used native data;
the rejected files and the Ally original survived as exact `.previous`
copies. Every supplied card stayed byte-identical with zero page writes
and block erases; the graphics file was unchanged throughout.

### Live controls and wheel

Run `ctest --test-dir WORK/build -R 'pad|keymap|graphics-controls|wheel'`
and `python tests/window_startup.py WORK --disc ISO`. The latter runs
the quick menu, saves the X/A swap, then checks simultaneous input
and keyboard fallback with a controller removed in a second process.
The native pad tests also edit the key file with the window unfocused,
replace a controller while Select is pending, and require neutral sticks
until the held input is released. Linux US `window-qa-rjlnefdz` passed.

Run `python tests/wheel_race.py WORK --disc ISO` with the matching private
`qa/rolling.state`. This uses a virtual joystick, F6 and raw stick axes for
pedals. It reloads calibration in two more processes. With `--no-record`,
the saved Cross button originally stayed held even when the host was idle:
US `wheel-ysrbnw1u` and `wheel-0cqbwjy4` reached 143.238 km/h at +125,
PAL `wheel-5qqr3bkc` reached 173.691 at +155. Recording had masked the
problem by applying both ports on its first frame. State restoration now
requests the current inputs at the next frame boundary in windowed play,
independently of recording. Headless replay still owns its own inputs.

Linux US `wheel-1ehn2ebm`, 2026-12-23. Speeds are km/h. The game ramps
down throttle by 12 per tick, so read neutral after the ramp has finished.

| Frames after load | Input | Straight | With steering | No input |
|---:|---|---:|---:|---:|
| 52 | 64/127 gas | 106.374 | 103.500 | 101.028 |
| 74 | Full gas | 111.969 | 111.343 | 97.968 |
| 90 | Unplugged | 112.559 | 110.554 | 95.294 |
| 137 | Full brake after reconnect | 72.567 | 69.399 | 87.449 |
| 155 | Released | 66.238 | 43.681 | 84.450 |

`python tests/live_restore.py WORK --disc ISO` saves under power with
F5, releases the controller and presses F8 without recording. The input
must remain released and the restored car must return to zero demand.

For a private controller check, set `PS2_PAD_LOG=1`, select the layout
and enter a race. Use direct steering (disable progressive steering);
for wheel mode calibrate with F6 first. Turn fully both ways. Squeeze
each trigger or pedal separately through half to full in one stroke,
release both, center the steering and exit. Run
`python tests/input_session.py PROFILE LOG` with `classic`,
`racing-triggers` or `wheel`. The check requires a guest analog poll,
the expected button masks and a return to neutral after both releases.
`--scripted` is for the built-in virtual controller. An unscripted log
alone does not identify hardware; record the device, driver, actual
steering, braking and acceleration separately.

Linux `game-nCx0NVf7`: used the runner and 130 VU programs from the
`a475df0` AppImage preparation with an isolated X11 window and Linux
`uinput` devices. No `PS2_PAD_SCRIPT`; evdev supplied axes to SDL 2.30.
Each US replay ran 4790 → 5000 / 24,577,970,176 cycles on llvmpipe with
10 logged port changes. Classic sent R2/L2 and kept pedal demand zero.
Racing triggers and the F6-calibrated wheel both sent Cross/Square at
128, 255 and release. Guest demands reached 64, 127 and 0 for each pedal.
Both had speeds 96.705 and 103.850 km/h at +88/+108. The subsequent
braking overlapped a speed drop on the classic route too; use the matched
straight-line controls above to quantify braking. Revalidated all three
logs after a separate shell wrapper error following the last process exit.

Linux `game-P8V2jJ0X` repeated the wheel run with one `uinput` device
for steering and another for pedals. F6 recorded two distinct SDL GUIDs.
Removing the pedal device under full throttle cleared Cross on frame
4892. Guest throttle fell 127 → 115 → … → 7 → 0 by frame 4904. The
replacement device reported both pedals down on reconnect. Releasing
only the throttle did not arm it; both guest demands stayed zero through
4918. After both releases the next brake stroke reached 64, 127 and 0.
`wheel.ini` stayed byte-identical across the reconnect. This tests the
Linux driver path with simulated devices, not a particular USB pedal set.

### USB feedback

`wheel-feedback` exercises the OHCI endpoint and effect mixer with mock
IOP RAM. `wheel-motor` replaces all SDL haptic calls. Windows standalone
results: 42 and 44 checks passed. The simulated 5% output reached ±1638,
with an 80 ms driver effect and a stale-command limit of 200 ms. The
`wheel-off` and `wheel-trace` tests observe zero opens even if the guest
has already supplied a nonzero command. No hardware was driven.

Linux `test-c93A8vo8` used the real host wheel code, SDL 2.30 haptics
and a kernel `uinput` device advertising `FF_CONSTANT` under Xvfb. The
test supplied synthetic commands at the mixer output and read the kernel
upload, play, stop and erase requests. At 5%, the five played levels were
+1638, −1638, +1638, −1638, +1638. Inversion reversed all five signs.
All uploads specified 80 ms. Each pass observed stops after neutral,
staleness, F7 and suspension, and two erasures. This verifies driver
requests, not mechanical force or its direction on a particular wheel.

Use `python tests/wheel_trace.py WORK --disc ISO` for a cold, trace-only
run. A loaded state from an input-only run has no attached USB device.
Check the IN reports, guest speed and the time of each output separately;
blocked calibration commands do not demonstrate racing force feedback.

Linux US `usb-s12bdkg2` (2026-12-23): the game loaded LGDEV 1.08 and
issued 10,008 commands. The ±118 startup motion was blocked (USB ticks
812–4044, first unblocked command 10788). Of the 8,757 remaining packets,
8,697 were idle `11 08 81 80 00 00 00`. The other 60 alternated +74
and −71 between frames 4768 and 4797 while accelerating. The first scripted
steering input arrived at 4800. The left, right and braking intervals
each returned only +1; this demonstrates a race effect, not steering torque.
Speed at 4790, 4870 and 4950 was 99.485, 122.075 and 50.021 km/h.
Idle packets originally kept the mock effect running. With the ±1 output
deadband, 49 motor checks passed, including idle after a strong effect.

Cold-boot speed sampling must follow `PS2_TRACK=@5105c0+17c,4` on PAL or
`@53f170+17c,4` on US. With the same controls two PAL runs placed the
car at 00505620 and 005056e0. Both state snapshots point to pad 004ea320
and report 132.315 → 156.655 → 95.126 km/h. A fixed address is appropriate
only for the particular saved state from which it was obtained.

On Windows Vulkan, use `--mirror` for the second run to swap the two
six-frame steering pulses, keeping the clock and pedals identical.
Both discs loaded LGDEV 1.08. Each blocked 1,251 startup packets.

| Disc | First turn (USB tick) | Matched unblocked ticks | Different before turn | Different after |
|---|---:|---:|---:|---:|
| US | 78088 | 8,756 | 0 | 159 |
| PAL | 82280 | 9,182 | 0 | 0 |

US `usb-xmj2czij` vs `usb-knaqffvp`: the first difference was at 78284,
+74 vs +1. The final braking speed also changed (50.942 vs 17.711 km/h).
This establishes sensitivity to the driving sequence, not a pure
self-aligning torque: contact, slip and speed also vary. PAL `usb-ukqrp6yk`
vs `usb-cyk8e9m0` gave eight +25 packets at frames 5127–5137 in each run
and otherwise idle levels. The PAL startup sweep ended at tick 4756 and
the first unblocked command was at 11540. No physical motor was used.

Linux `game-ufaKtGvO` used the prepared `a475df0` runner, a single
`uinput` wheel and the same 25 button inputs as `usb-xmj2czij`. Started
from the US disc, not a state. F7 at 100, 4200 and 4900 armed the device
just once. The initial checker expected the arm **after** the frame 4200
log. `system.cpp` calls `on_vblank` before logging, and the arm appeared
immediately **before** that line. Rechecked the complete archived trace:
all 355 track records matched Windows, including 102.376 → 123.521 →
50.942 km/h, and both ended at 4970 / 24,430,513,572 cycles.

At 5% the non-idle guest levels +25, +74 and −71 predicted SDL levels
+322, +954 and −915. The kernel recorded precisely those levels on 35,
52 and 51 play requests, respectively. All 32 uploads specified 80 ms;
there were 12 stops and one erase. Driver refreshes do not correspond
one-to-one to USB commands. No idle or startup-sweep level was played.

### Driving Force options

On both verified discs, cold boot with `PS2_PAD_PROFILE=wheel` and
`PS2_WHEEL_FFB=trace`. Use the warmup route through the third Start,
then select **Options → Controller → Driving Force → Force feedback**.
The game's help calls this Driving Force (GT Force) steering reaction.
Six-frame presses, timed in guest frames:

| Disc | Down to Options; Cross | Down, Cross to Controller | Down, Cross to Driving Force | Down, Left, Right | Captures: on / off / on |
|---|---|---|---|---|---|
| US | 1810, 1850, 1890; 2000 | 2290, 2360 | 2540, 2600 | 2750, 2810, 2890 | 2790, 2850, 2960 |
| PAL | 1950, 1990; 2140 | 2410, 2470 | 2680, 2740 | 2930, 2990, 3070 | 2970, 3030, 3140 |

These are menu observations from private checkpoints with USB connected.
The in-game default **on** does not arm a motor on the PC. The host
defaults to **off** and a trace never opens an effect on a physical device.

Cold-boot on/off comparison (`pair-on` and `pair-off`, Windows Vulkan):
use the sequence above, but use Right at 3070 only in the on run. Check
the differing menu text at 3140. Press Circle at 3200, 3360, 3520, Up at
3690 and 3730 (plus 3770 on US). Select Arcade with Cross every 160
frames from 3900 through 6460 US / 6300 PAL. Hold Cross from 6501 US /
6311 PAL until `T+80`, steer left at `T+10`, right at `T+32`, then hold
Square for 65 frames from `T+95`. Stop at `T+180`.

| Disc | T | Matched unblocked FX | Non-idle levels (count) | Speed samples / peak km/h |
|---|---:|---:|---|---:|
| US | 6890 | 13,078 | +74 (47), −71 (43), +25 (16) | 349 / 124.355 |
| PAL | 7000 | 13,139 | +25 (8) | 381 / 158.210 |

Within each pair, the entire `[wheel-usb]` trace, sampled speeds and
three race images at `T`, `T+80` and `T+180` matched exactly. The switch
had no measurable effect on **these** packets. This does not establish
which other effects the game disables. Use the independent host control
to stop force output.

## Shared desktop regressions

Use the CMake tests `queue-memory`, `queue-exhausted`, `upload-ring`,
`gs-color-read`, `vector-fields`, `audio-headroom`, `menu_audio_test`,
`test_audio_stall` and `test_audio_cadence`. `python tests/vu0_return.py`
also builds and executes a generated microprogram with Clang. A local
BAL may return natively; a bad destination must roll back every register
and all 4096 bytes of VU0 memory before restarting. The existing exclusions
for Q pipeline timing and nested delay-slot branches still apply.

On a real adapter set `PS2_GS=gpu`, `PS2_GPU_SUBMIT_THREAD=1` and check
the selected adapter in stderr. Run `am-gs-read color` and `am-gs-read depth`
at 1× with `PS2_DEPTH_TRIP=0` and `PS2_FAST_FIFO=0` then `1`. Compare
the three bytes and the seven rows of buffer, memory and read hashes.
`ps2mipmaptest` must report both the software reference and chip. Use
`PS2_GPU_LOW_POWER=1` to request integrated graphics on Windows.
`am-display-readback` compares the actual asynchronous display chain
with a synchronous capture; set `PS2_SCALE` separately for each run.

With the same adapter and the matching `qa/rolling.state`, run
`python tests/graphics_replay.py WORK --disc ISO --control OLD --runner NEW`.
The guest trace, cycle count and eight frames are exact checks; submit
and batch counts are measurements. The original 90-frame US and PAL
captures had zero texel breaks. There was no base-only mip sprite
boundary to eliminate, so the conservative mip hazard check stays in place.
The experimental Windows timer remains opt-in (`PS2_FRAME_TIMER=1`);
all seven simulated timer paths passed but the paired benchmark was mixed.

For sound and F9 use `python tests/race_diagnostics.py WORK --disc ISO
--control OLD --runner NEW`. This captures a private state and image;
keep the whole output directory local. Compare the sound chip before
host pacing, not the length of the dummy-device stream. In the 105-frame
US test, `wheel-v3` and `av-v2` matched for all 84,000 stereo frames.
Both clipped at the default volume. At 6 dB headroom the range was
−30,667 to +29,852, and all 17 dry-bus windows were unchanged.
PAL matched over the same sample count with 17 unchanged windows;
at 6 dB headroom the range was −23,228 to +23,372.

## Resolution switching

Use CTest `auto-scale` and `graphics-controls` for the decision windows
and the menu. Build `am-scale-switch` separately and run with `PS2_GS=gpu`,
`PS2_SCALE=2`, `PS2_AUTO_SCALE=1` and `PS2_GPU_SUBMIT_THREAD=1`. Repeat
with `PS2_TEST_SCALE_FAIL` set to `boot:allocation`, `boot:shader`,
`live:allocation` and `live:shader`. The allocation case stops after the
first new buffer; the shader case requests a missing compute entry point.
Compare every word of the old VRAM on failure, every expanded sample
on success, all 512 CLUT entries, the earlier depth ticket and the SDL
readback ring. A return code of 77 means no GPU test ran.

Use `python tests/scale_window.py WORK --disc ISO --runner EXE` with a
private rolling state. Repeat with `--sdl`. Check the captured dimensions,
motion, persisted settings, Low Spec and a threaded F5 at 2× and F8 at
3×. For sustained slow rendering use `--auto` on a constrained adapter;
the test requires exactly one downshift and an unchanged graphics file.

## Race audio and quick saves

Run `python tests/quick_audio.py WORK --disc ISO --runner EXE` with
`PS2_GPU_BACKEND=vulkan` and the private v10 rolling state. Record
32 frames of Cross and release, replay with F5 at +50, exit, reload
in a new process and compare the final 80 vblanks at +130.

| Disc | Previous first L/R → after load | Corrected run | End cycles | Replay checkpoints |
|---|---|---|---:|---:|
| US | −24833/−8112 → −18940/−5610 | `9jnhjn2e` | 24,184,754,176 | 9 |
| PAL 60 Hz | 3323/17643 → 2252/15247 | `zye1t5n2` | 25,744,847,480 | 8 |

The previous builds (`p8zu2eg1`, `o03f_j_r`) lost precisely one
stereo pair. States now store the preceding half-rate reverb sample on
each core (v11, +16 bytes). Loading v4–10 starts this history at zero,
as in a fresh process. Both Windows recordings matched the previous
104,000 stereo frames byte for byte without a load. With a load, the
entire 64,000-frame tail, final RGB and cycle count matched. Linux US
`pztn2nh_` also matched, including sample 0, with 7/7 audio CTests.

For the in-process device test add `--device` on a real-time host with a
warm cache. It uses a window with the confirmation beep disabled. Compare
F5 at +60 with F5 and F8 at +90, stopping at +180 in both cases. Drive the
requests at the emulation safe point: a window key event arrived one frame
late in `7nkyh9xr`, producing a correct but longer 31-frame replay. Require
the chip output to match the control plus the exact repeated 30 frames,
equal final cycles, no drops or underruns and matching device and speaker
samples until the separately logged shutdown fade.

The original callback discarded **all** queued audio after the window
noticed the load, including new samples. The producer now buffers the
first 2,400 restored frames before replacing the queue under the SDL
device lock. Skip at most two pacing waits, blend over 96 samples and
keep the stretch search on the new timeline. This alone still left a
42.7 ms gap on a 364 ms load. Reading the state and card in blocks instead
of growing a byte vector one byte at a time shortened the pause.

From the launcher state at 4920, old `64dd3ucj` paused for 333 ms on F8
and lost 3,072 device frames to silence. With both fixes `7w0mvtj4`
(WASAPI, 72 ms) and `edhl4cgb` (dummy, 126 ms) had no gaps or drops,
identical 168,000-frame SPU2 PCM and 25,069,489,747 final cycles. The
dummy device also recorded one 1,024-frame shutdown block after playback.
An overloaded trial `d29uxsat` starved at 4940 **before** F5, with
212 and 127 ms producer gaps at 4939. This change cannot bridge arbitrary
stalls. From the usual rolling states, `--device` passed US dummy and
WASAPI (`3gk8rl1_`, `3_pfde5s`, 24,430,514,176 cycles) and PAL 60 Hz
dummy (`sbh0ccwr`, 25,990,607,480 cycles).

Cross-process checks passed again on Windows US `5eg0ztzo`, PAL
`0s1q6x62` and Linux US `swlb1bnn`. US card recovery passed Windows
`4fe19ykl` and Linux `n6ke25kg`. On Linux llvmpipe both live F5-only
controls failed before testing F8: 3 s of audio in 18.95/19.65 s,
past the 5× stretch limit. `menu_audio_test` checks the waveform join
with stretching on and off and still detects a real stall. The standalone
`stretch_test` passed 232/232 after correcting the EOF duration check:
both the old and new builds produced the same nine mismatches against a
full search window. The actual search narrows near EOF. The test now
requires the exact last reachable hop instead of a length tolerance.

Linux `sound-sdl-l9tqpuz6` repeated the US device test under Xvfb with
llvmpipe Vulkan, Immediate, `LP_NUM_THREADS=8` and SDL dummy. These settings
let the control stay within the default 5× stretch limit. No rendering
passes were skipped. With the same F5 at 4850 and F8 at 4880, the old
runner paused 318 ms and ran dry for 3,584 stereo frames (74.7 ms).
The updated runner paused 182 ms, with zero missing device frames, zero
drops and no underruns. Both reached 4970 / 24,430,514,176 cycles with
identical 168,000-frame SPU2 output matching the no-load control plus
30 repeated frames. Playback was stretched: 3.50 s of sound in 10.31 s.
The software GS on SDL dummy also matched that PCM but exceeded the cap
even in the control (`sound-sdl-vkoe4xfs`).

For private US audio checks, use the same headless command as the race,
`--rtc 1797984000 --no-record`, `PS2_VOICE_TRACE=1` and
`PS2_DUMP_AUDIO=chip.wav` in each output directory. Start from the
frame-4400 grid state and stop at 5320, with `--press 4401:cross:919`
and again without input. `python tests/disc_sound.py --disc ISO
--grid GRID --idle IDLE` uses NumPy, Pillow and PyAV for offline
analysis only. It decodes ADX blocks directly from the selected ISO.

`sound-grid-ipxzdm80` and `sound-idle-0jsrbhzz`: four mono countdown
clips (AFS00 70/69/68/53) matched the mixed waveforms at offsets
47.60/107.76/167.92/227.44 vblanks on both runs. Stereo track 8
matched at exactly +230 vblanks over six successive one-second windows
in each run. Both had the starting effect at 0F0B0 (peak 14,106).
At rest, all five checked driving voices were absent or silent. Cross
produced the variable-pitch pair at 63068/331B0 even before launch,
then increasing pitch and gain at E0000/E5C70 and a transient at F4988.
This tests the chip mix; device output and pacing are separate checks.
Loud passages can clip at 0 dB. The US rolling-state diagnostic had
2,711 left and 582 right samples at the signed 16-bit limits in 84,000
stereo frames. The matching 6 dB headroom capture had zero on both sides.

For the US opening use the same dump options and a cold boot with
`--press 150:cross:6 --frames 4810 --frames-dir DIR --frame-every 30`.
Use `tests/disc_sound.py --disc ISO --film DIR`. In `sound-film-c27z6d0g`,
102 pictures at 1770–4800 matched MPEG entry 241 (minimum normalized
luma correlation 0.9913). For 93 distinctive pictures, independent global
search found `frame = 1738 + 2 * picture`. Stereo ADX entry 240 matched
the chip output with correlations 0.9995–0.9999 at 1, 6, 12, 25, 40 and
47 s. Accounting for the 3,846,944-sample dump ending at 4810, all six
audio matches place the start at 1738.48, 8 ms after video. This is
emulated time, separate from speaker and monitor latency.

## Full Suzuka run

Use the frame-4400 US grid state described under Game checks. The QA
recording started with an unformatted scratch card, Dodge Viper GTS,
automatic transmission and the normal controller layout. Use a matching
recording with the accompanying `.inputs.ps2` card snapshot:

```text
python tests/full_race.py WORK --disc ISO --runner EXE --inputs DRIVE.inputs --save 37200
```

For a new recording, use the same fixed RTC with `--record DRIVE.inputs`
and note the results-screen frame to pass to `--save`. Release controls
before saving. Include at least 60 frames after the save. The verifier
uses the game runner and pad inputs only. It checks every 15-frame
checkpoint, visits to the east turn, hairpin, west turn and grid in order
three times, and the final elapsed cycles, audio, card and pictures after
restarting. Inspect the standings separately; the first page shows only
five positions. Use the separate Garage Life cold boots above for native
career persistence. Arcade Single Race with card creation declined does
not test a career unlock.

Private input preparation `pilot-_k2mk52b` followed a 5,870 m reference
line sampled from a rival using read-only position and heading telemetry.
The only outputs to the game were Cross, Square and the left stick.
The grid state SHA-256 starts `b4116e85b5b81cd9`; the input log starts
`7a7cf91c3401f566`. Both are local only. There were 22,037 changes on
port 1 through the release at 36,787. Stock validation uses neither the
reference line nor the telemetry controller. The first lap showed a pass
from eighth to seventh, a return to eighth before the hairpin, smoke under
braking, the overpass, the track map and lap 2/3 after the pit straight.
On the next two laps the HUD advanced to 3/3, the arrows and brake
lights changed with the corners, and the car, shadow, smoke, kerbs,
grandstand and Ferris wheel were visible in the reviewed chase views.
The best-lap display changed from 3:00.790 to 2:56.432. The test
executable for the stock pass had SHA-256 prefix `558ec56b416213b7`;
it contained neither the private route loader nor its telemetry marker.

Windows RTX 4070 Vulkan 1× `finish-zklg5w7t`: all 2,513 chained
checkpoints matched. Read-only player position gates were crossed in order:

| Lap | East | Hairpin | West | Grid approach |
|---|---:|---:|---:|---:|
| 1 | 5411 | 9827 | 11693 | 15395 |
| 2 | 15991 | 20416 | 22281 | 25981 |
| 3 | 26577 | 30995 | 32862 | 36580 |

Frame 36780 showed **finish! 8th**, 8:53.875 (last lap 2:56.653).
Frame 37095 showed the highlighted eighth-place Viper GTS with the same
time. Upper rows briefly extend past the title as the table slides;
at 37200 the first five rows were stationary and legible. The Viper
on that page is a different car. The camera switched to the automatic
replay by 37635. No silent 100 ms channel windows throughout the three
driving sections. There were 37 silent vblanks at the fade into results
(36956–36992), then sound resumed.

The original run wrote 30,160,000 stereo frames. F5 at 37200 followed by
a new process yielded the same last 3,920,000 stereo frames, RGB at
37205/37230/37260/42100, 8,650,752-byte scratch card and final
206,931,890,176 cycles. PPM SHA-256 prefixes at 37200 and 42100:
`1f38533253d941e7` and `1b17d3bd3658b5fc`, identical to the input
preparation run. The separate eight-process Garage Life fixture also
passed revalidation including the legacy upgrade.

## Race timing procedure

Use the US `qa/race.state` and the stock runner with the matching
translated EE libraries and a populated race VU cache. Set `PS2_VU_CXX`
and `PS2_EE_CXX` to the same Clang executable used for that runner.

```text
python tests/race_timing.py WORK --disc ISO --runner EXE --modes sdl
python tests/race_timing.py WORK --disc ISO --runner EXE --inputs DRIVE.inputs
python tests/race_timing.py WORK --disc ISO --runner EXE --inputs DRIVE.inputs --cache setup --setup PREPARED_WORK
python tests/race_timing.py WORK --disc ISO --runner EXE --inputs DRIVE.inputs --cache warm --modes immediate --uncapped
```

The first command recreates the virtual throttle and brake sequence with
the current proportional input fix. The historical Windows `virtual` run
used DX12 and the SDL dummy display and audio drivers. It loaded 81 VU
programs, then compiled 30 in nine batches totaling 79.0 s of concurrent
work. The device consumed 10.17 s of new chip output over 81.10 s. Even
at the 5× stretch limit for 33.24 s, the queue ran dry 105 times with
32.36 s of silence and zero dropped samples. `--frames-dir` forced that
test onto the one-thread window path. This is a stress case; do not use
its 610/610 **guest** pictures as a measure of real-time performance.
Add `--backend dx12` for the same graphics API and place DXC beside
the runner. The historical dry count reached 84 by frame 4687 and
101 by 4823. The last compile finished after the EE frame limit.

The second command uses the recorded race on a hidden WebGPU window
with asynchronous presentation, original 60 Hz cap and SDL dummy audio.
It checks the selected FIFO or Immediate swap chain and all 41 replay
checkpoints through 5010. Add `--integrated` for the low-power adapter or
`--device` for default audio. Cold means empty **VU** cache, warm means
a fresh copy of the populated VU cache. Each process gets a private copy
of the same EE cache. GPU driver caches are not purged. Startup and exit
are included in `elapsed` only. FPS uses all 609 consecutive vblank
intervals; 1% low is 1000 divided by the mean of the slowest seven in
milliseconds. Stalls count intervals strictly over 100 ms. The uncapped
run measures throughput; audio is intentionally allowed to fall behind.
The `setup` case instead copies **only** the manifest-listed EE and VU
files after rechecking the disc, runner and every listed file. No later
gameplay translations are included.
The benchmark checks the chip output on every frame: 25 consecutive
32-frame batches per NTSC interval, timestamps in order, and exactly
one pacing marker per capped vblank (none uncapped). `--device` requires
SDL to identify a playback backend and logs its rate and channel count.

### December 23 measurements

Windows x64, i7-12700, RTX 4070 (621.47), Vulkan, 1×, one live compiler
worker per processor type. These are elapsed emulation intervals, not a
monitor scan-out trace. A separate Rust build was active during these
diagnostic runs. The old DX12 run, virtual-trigger runs and recorded drive are
three separate comparisons. The trigger test uses the corrected partial
throttle and reaches 19.17 km/h at 4870 instead of the old digital 128.11.
Both new trigger runs matched the complete speed trace (`35e61b4ae8d69695`).

| Device / presentation | Cache | FPS | 1% low | Worst ms @ frame | >100 ms | Dry / silent s | Stretched / at cap s | Dropped |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| RTX SDL dummy | cold | 14.29 | 2.83 | 401.09 @ 4540 | 116 | 17 / 7.01 | 34.10 / 13.71 | 0 |
| RTX SDL dummy | warm | 39.50 | 13.78 | 81.13 @ 4694 | 0 | 0 / 0 | 14.23 / 0.11 | 0 |
| RTX FIFO | cold | 21.74 | 4.83 | 256.99 @ 4564 | 64 | 11 / 3.13 | 21.96 / 13.24 | 0 |
| RTX FIFO | warm | 58.10 | 29.86 | 39.37 @ 4661 | 0 | 0 / 0 | 1.41 / 0 | 0 |
| RTX Immediate | cold | 19.13 | 4.34 | 292.40 @ 4482 | 69 | 13 / 3.18 | 26.43 / 18.09 | 0 |
| RTX Immediate | warm | 58.79 | 31.25 | 40.25 @ 4906 | 0 | 0 / 0 | 0.64 / 0 | 0 |
| RTX Immediate, uncapped | warm | 64.12 | 4.78 | 393.52 @ 4841 | 4 | 3 / 0.27 | 1.03 / 0.43 | 140160 |
| UHD 770 FIFO | cold | 19.73 | 6.96 | 169.06 @ 4425 | 94 | 12 / 2.73 | 27.05 / 15.87 | 0 |
| UHD 770 FIFO | warm | 58.03 | 17.51 | 228.01 @ 4403 | 1 | 0 / 0 | 0 / 0 | 0 |
| UHD 770 Immediate | cold | 18.06 | 3.06 | 469.05 @ 4586 | 136 | 21 / 7.41 | 23.90 / 16.07 | 0 |
| UHD 770 Immediate | warm | 57.65 | 26.91 | 59.07 @ 4958 | 0 | 0 / 0 | 1.22 / 0.06 | 0 |
| RTX FIFO | setup, 116 programs | 59.50 | 51.01 | 26.82 @ 4603 | 0 | 0 / 0 | 0 / 0 | 0 |
| RTX Immediate | setup, 116 programs | 59.37 | 39.45 | 28.25 @ 4638 | 0 | 0 / 0 | 0.13 / 0 | 0 |

`52s4pcmn`: 109 of 116 SDL stalls occurred in the first 200 intervals.
The first 24 VU programs took 22.4 s to compile. Total interpreted calls
fell from 298,056 to zero with 134 programs preloaded. The historical
run averaged 7.52 FPS, below the sustained 12 FPS needed to feed the
device even at 5× stretch. The underrun mechanism reproduced; the count
depends on work scheduling, input and backend.

`mdd038cx`: 367,095 and 393,750 interpreted calls with empty caches.
All 133 cold stalls spent over half their interval in `post_present`,
which also waits for the VU queue. No corresponding long GPU handover
was logged. The two longest audio production gaps were 245.53 and
271.51 ms; warmed they fell to 23.78 and 20.07 ms with no interpretation.
Each run delivered 15,250 batches of 32 stereo frames. The warmed
uncapped `z6m7u74y` instead stalled at 4841–42 and 4861–62, with
249.8 ms in present and 150.2 ms in SDL display event polling. Its
488,000 generated frames include 140,160 dropped before playback.
The capped runs had no dropped samples. Shutdown silence is reported
separately by the callback and excluded from underruns.

`t04y2e3q`: Intel UHD 770 (101.7092) exposed FIFO and Immediate.
The same input digest `89dfbdde7e8eb18d`, all 41 checkpoints,
24,627,122,176 final cycles and 488,000 stereo frames matched the RTX.
All 230 cold stalls overlapped interpreted VU work, but not all delay
was CPU interpretation. The worst also had a 245.7 ms GPU submit.
The single FIFO warm stall followed a 231.3 ms first submit. The audio
start gate kept the device paused through that delay, with 50 ms queued
and no underrun.

To isolate the timing from the soundtrack, build `tests/stretch_test.cpp`
with `host/stretch.cpp` (C++20, `-O2`) and run `stretch_test replay
PATH/TO/pushes.txt`. The same 15,250 timestamps now feed a synthesized
tone to a virtual 48 kHz device with 1,024-frame blocks. The simulation
does not recreate device wake-up jitter or the six-picture startup gate.
Cold FIFO/Immediate reproduced 12/13 starvation events on the RTX traces
and 13/22 on the UHD traces; all four warm traces had zero. Thus the
producer timing alone suffices to reproduce the symptom.

`3bk1d204` copied the initial `2u93y962` inventory only. Both capped
replays matched all 41 checkpoints. Neither completed another compilation
before the window closed, but both still interpreted 208 VU calls.
The longer headless replay above caught the missing targets after drain.

### First drive and Linux

The recording turns and brakes from 4750. `bi_f3vjx` copied the 25 US
setup files from `b4sqdn0o`. It needed 56 interpreter calls over 17
frames (4752–4768), versus 208 over 161 frames with the earlier setup.
The straight-line preparation replay itself had no additional compilation.

To isolate the difference, `brake-qjd0webp` began with the 129-program
cache and the same state. `--press 4401:cross:349 --press 4750:square:13
--press 4763:cross:247` without steering reduced speed from 83.411 at
4752 to 78.284 km/h at 4763, then reached 158.397 at 5010. Draining
added one program, also found in the complete driving cache. Replaying
the original steering and braking recording then needed zero additional
translations. The updated US route invalidates the straight-only
manifest by its button sequence; the PAL manifest remains valid.

Cold US setup `57c3mjhy` from the ISO reproduced the brake-only
control's speeds at 4750, 4752, 4763, 4770 and 5010. Its 26 verified
files contained all 129 previously prepared VU entries plus exactly
the additional target seen in `brake-qjd0webp`. It stopped at the
same 24,627,122,176 cycles.

| Device / presentation | Cache | FPS | 1% low | Worst ms @ frame | >100 ms | Dry / silent s | Stretched / at cap s | Dropped |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| RTX FIFO | setup, 129 | 57.02 | 27.07 | 44.21 @ 4647 | 0 | 0 / 0 | 1.75 / 0 | 0 |
| RTX Immediate | setup, 129 | 59.30 | 41.67 | 28.02 @ 4713 | 0 | 0 / 0 | 0 / 0 | 0 |
| llvmpipe FIFO | partial, 105 | 16.29 | 1.72 | 3525.64 @ 4403 | 2 | 0 / 0 | 33.37 / 0.53 | 0 |
| llvmpipe FIFO | cold | 18.29 | 12.99 | 124.65 @ 4403 | 1 | 0 / 0 | 32.51 / 0.06 | 0 |
| llvmpipe Immediate | partial, 105 | 18.51 | 13.38 | 85.06 @ 4403 | 0 | 0 / 0 | 32.43 / 0.06 | 0 |
| llvmpipe Immediate | cold | 17.91 | 12.30 | 123.94 @ 4403 | 1 | 0 / 0 | 33.32 / 0.06 | 0 |

Linux `nhak5eek`: native Ubuntu 24.04 under WSL2, Xvfb 1280×960,
Mesa 25.2.8 llvmpipe Vulkan, LLVM 20.1.2, `LP_NUM_THREADS=4`. The first
FIFO handover spent 3538.5 ms in present, then a later submit took
115.4 ms. Neither stall overlapped interpreter work. A cache built
on the straight rather than the recording loaded 105 programs and
built eight more. Both modes spent about 50 ms per interval waiting
for the window even with that cache. The device played 10.17 s of
chip output over 32.68–33.72 s. Sustained time stretching kept the
callback supplied despite the low frame rate.
All six runs above matched 41 checkpoints, 24,627,122,176 cycles and
488,000 stereo frames. This CPU renderer does not measure a Linux GPU.

Linux `0u5dc3k0` used the exact 41-checkpoint input to prime the cache
and drained the compiler before starting a fresh process. This run
overlapped other host work, including Windows preparation. Compare
coverage and the cause of the stalls, not absolute speed across sessions.

| llvmpipe | Cache | FPS | 1% low | Worst ms @ frame | >100 ms | Dry / silent s | Stretched / at cap s | Dropped |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| FIFO | cold | 11.01 | 6.70 | 265.15 @ 4403 | 73 | 18 / 3.75 | 50.30 / 47.13 | 0 |
| FIFO | warm, 115 | 12.17 | 8.07 | 175.44 @ 4403 | 47 | 7 / 1.49 | 47.45 / 23.94 | 0 |
| Immediate | cold | 12.57 | 7.86 | 196.69 @ 4403 | 18 | 1 / 0.21 | 46.85 / 12.61 | 0 |
| Immediate | warm, 115 | 13.94 | 10.17 | 105.14 @ 4403 | 2 | 0 / 0 | 42.67 / 2.30 | 0 |

Both warmed runs had zero interpreted calls and zero new compilations.
Every stall spent over half its interval waiting in `post_present`.
Warm FIFO at 4403 waited 167.7 ms while the emulation thread used
4.1 ms of CPU; the first handover spent 183.6 ms in present. The median
window wait across 47 FIFO stalls was 97.65 ms. Even with the VU cache
complete, CPU rendering near the 12 FPS stretch threshold can starve
audio. Cold FIFO reported 0.043 s of callbacks after the final drain,
separate from its 3.75 s of mid-run silence. All four traces passed
the per-vblank chip and pacing checks, replay checkpoints and stop cycle.

### Windows follow-up, US 1×

The final US software preparation `57c3mjhy` took 660.29 s. Rechecking
the manifest needed no rebuild. A separate Vulkan boot loaded 130
programs, produced all 395 identical track lines and compiled no EE or
VU code. The recorded turn, unlike the preparation, also steers. Both
`r8rspbbb` runs used only the 26 listed files and reached **zero**
interpreter calls and new compilations. The one stall at 4693 spent
less than 0.1 ms waiting for presentation, with 63 ms of sound queued;
it was not a VU cache miss.

| Device / presentation | Cache | FPS | 1% low | Worst ms @ frame | >100 ms | Dry / silent s | Stretched / at cap s | Dropped |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| RTX FIFO | setup, 130 | 55.93 | 14.37 | 111.81 @ 4693 | 1 | 0 / 0 | 2.15 / 0 | 0 |
| RTX Immediate | setup, 130 | 53.86 | 18.23 | 69.56 @ 4760 | 0 | 0 / 0 | 3.80 / 0.02 | 0 |
| RTX FIFO | cold | 23.16 | 5.69 | 223.17 @ 4586 | 31 | 5 / 1.26 | 23.08 / 8.38 | 0 |
| RTX FIFO | warm | 59.43 | 50.15 | 21.49 @ 4415 | 0 | 0 / 0 | 0 / 0 | 0 |
| RTX Immediate | cold | 21.77 | 5.20 | 232.76 @ 4443 | 30 | 5 / 1.34 | 24.15 / 11.88 | 0 |
| RTX Immediate | warm | 58.87 | 35.55 | 45.44 @ 4866 | 0 | 0 / 0 | 0.21 / 0.02 | 0 |

`0pg32as2` started after the competing build exited. The only other
process recorded above 0.25 CPU cores over that series was Task Manager.
All 61 cold stalls coincided with interpretation and time in
`post_present`, without a corresponding >100 ms GPU handover. Maximum
audio push gaps fell from 217.48/223.51 to 16.32/19.13 ms with the
134-program cache. The six runs matched all 41 checkpoints and audio
batches, with no dropped samples. Offline tone replay under those
same push timings yielded 6/5 dry events cold, 0/0 warm and 0/0 with
only the preparation cache.

The next Intel series `t959ugh2` overlapped another build. Cold FIFO
stalled 4454.14 ms at 4612 (4331.92 ms in `post_present`); 24 VU
programs switched in immediately afterwards. Warm FIFO fell to 15.24
FPS despite zero interpretation. In 83 of 88 stalls the entire runner
used less than half a core; only five spent a majority of their time
in `post_present`. The worst warm interval, 625.15 ms at 4620, used
31.25 ms of process CPU time. These observations cannot isolate a
driver or scheduler cause. Excluded from the reference comparison.

| Follow-up / presentation | Cache | FPS | 1% low | Worst ms @ frame | >100 ms | Dry / silent s | Stretched / at cap s | Dropped |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| RTX FIFO WASAPI | warm | 59.97 | 59.73 | 16.76 @ 4852 | 0 | 0 / 0 | 0 / 0 | 0 |
| RTX Immediate WASAPI | warm | 54.33 | 22.02 | 55.84 @ 4820 | 0 | 0 / 0 | 4.12 / 0 | 0 |
| RTX Immediate uncapped | warm | 76.79 | 16.84 | 87.54 @ 4528 | 0 | 0 / 0 | 0 / 0 | 91232 |
| RTX SDL D3D12 | cold | 16.60 | 4.79 | 305.87 @ 4706 | 91 | 11 / 2.75 | 32.66 / 13.97 | 0 |
| RTX SDL D3D12 | warm | 27.18 | 6.05 | 220.50 @ 4801 | 13 | 0 / 0 | 21.78 / 1.77 | 0 |
| UHD FIFO | cold | 24.43 | 5.45 | 429.95 @ 4403 | 39 | 5 / 1.07 | 20.84 / 12.91 | 0 |
| UHD FIFO | warm | 59.53 | 48.20 | 27.52 @ 4591 | 0 | 0 / 0 | 0 / 0 | 0 |
| UHD FIFO | setup | 59.14 | 35.43 | 57.12 @ 4862 | 0 | 0 / 0 | 0 / 0 | 0 |
| UHD Immediate | cold | 22.84 | 3.63 | 478.77 @ 4565 | 39 | 6 / 2.23 | 22.82 / 10.70 | 0 |
| UHD Immediate | warm | 58.27 | 29.80 | 40.14 @ 4817 | 0 | 0 / 0 | 0.98 / 0 | 0 |
| UHD Immediate | setup | 59.34 | 44.15 | 30.76 @ 5000 | 0 | 0 / 0 | 0.04 / 0 | 0 |
| RTX FIFO | setup | 59.47 | 41.59 | 25.69 @ 4722 | 0 | 0 / 0 | 0 / 0 | 0 |
| RTX Immediate | setup | 59.51 | 53.02 | 20.47 @ 4873 | 0 | 0 / 0 | 0 / 0 | 0 |

`97yvx_50` used the default WASAPI endpoint at 48 kHz stereo. Other
processes were using CPU during the pair; this verifies callback behavior
but does not rank the two present modes. `2w1sd50l` intentionally disabled
pacing. The chip still produced all 488,000 stereo frames. `1amx2xsi`
used the original DXC and DXIL binaries and virtual trigger script.
Cold and warm matched both screenshots (4860 and 5000) and the speed
trace. All 91 cold stalls overlapped VU interpretation; none of 13 warm
stalls did. The single-thread capture path remained slow even with
the cache, but stopped running dry.

`cu5ec6vy` (UHD) and `4ju29cmo` (RTX) repeated the 1× Vulkan test.
All 78 cold Intel stalls included interpreter work; the longest logged
submits were 161.2 and 317.8 ms. Both GPUs with only the Easy Setup
inventory had **zero** stalls, dry callbacks, drops, interpreted calls
and new translations in both modes. The machines were not reserved;
the CPU load snapshots do not rule out short interruptions. These
results cover the recorded 610 vblanks, not an entire season.

## PCSX2 comparison

Windows x64, PCSX2 Qt 2.8.2.0, portable archive SHA-256
`7dfc829ca1994cc1045ac49f05e39b6cf968b72e6a374c40e05c2a2b4ac200b4`.
The isolated installation used the local SCPH-70012 USA 2.00 BIOS,
a new 8 MB card, fast boot, EE/IOP and VU recompilers, MTVU, stock game
fixes, 100% speed (NTSC 59.94 Hz), Cubeb stereo 48 kHz, time stretching,
default deinterlacing and no cheats or widescreen patches. The only
bundled patch for this CRC was the disabled 16:9 option. The boot log
identified the same US ISO (`SLUS-20642`, `6D76177B`, entry `00100008`).
Both applications used windowed 4:3 at 960×720, internal 1×, RTX 4070
driver 621.47, Vulkan and Immediate presentation, with game speed capped.

Decline card creation, then Arcade → Single Race → Suzuka → BGM 04
(*Take it!*) → Dodge Viper GTS, normal red, AT, default tuning, three
laps, boost on, CPU normal. Leave the default chase camera selected.
Save separately in each application before the countdown. For this
comparison hold Cross through the start and down the straight without
steering or braking. This differs from the turning replay in point 18.
The positions (three float words at `car+0x60`) and driver/AI bytes
at `car+0x6f0` matched in all eight grid slots, starting at `0x534110`
with stride `0xb60`. Identical grid coordinates do not guarantee
identical AI trajectories.

The original native `race.state` had metric units. Instead, boot with
the US setup menu presses up to 4360, no metric override, and
`--save-state 4400:grid.state`. The resulting private grid SHA-256
starts `aa8d9efaef2e0847`. Both states then had US units (`0x53f3ef = 1`).
The PCSX2 state screenshot matched the view at 4303 most closely among
native frames 4290–4320. PCSX2 resumed with Cross down from that earlier
grid, native with `--press 4401:cross:640` through 5040. Both held it
through the full measured interval, well before the car could move.

PresentMon lacked ETW access. Instead, a local explicit Vulkan timing
layer recorded `QueryPerformanceCounter` before and after each
`vkQueuePresentKHR` and the successful swapchain creations, only in
the test processes. Each used a single 960×720 swapchain, mode 0
(`VK_PRESENT_MODE_IMMEDIATE_KHR`), no present errors. Measure the
intervals between calls, **not** screen scan-out or guest vblank logs.
No screenshots during timing. Run order PCSX2, native, native, PCSX2;
separate visible windows, normal audio and warmed driver caches. Both
native runs used only the 130-program Easy Setup inventory.

The native race counter `0x53f1bc` increments from 1 at 4622. Both
reference runs presented 745 frames after resume and paused at counter
427, also confirmed at `0x53f274` and by 7128 ms at `0x534884` in all
three end states (native diagnostic save at 5048). Thus active PCSX2
frames map to 4304–5048. Native presented 640 frames, 4401–5040.
Trim both to 4401–5010, 609 intervals; compute lows as in point 18.

| Run | FPS | 1% low | Worst ms @ frame | >100 ms | Moving FPS, 4622–5010 |
|---|---:|---:|---:|---:|---:|
| PCSX2 `refA` | 59.943 | 56.44 | 18.95 @ 4441 | 0 | 59.941 |
| Native `runA` | 59.996 | 53.90 | 19.55 @ 4923 | 0 | 59.945 |
| Native `runB` | 60.065 | 49.34 | 31.35 @ 4471 | 0 | 59.993 |
| PCSX2 `refB` | 59.941 | 54.84 | 18.79 @ 4441 | 0 | 59.940 |

Both held the cap; the small average difference reflects pacing and
does not establish higher throughput. PCSX2 had better 1% lows in
both pairs. Neither native run reported dry audio, stretching or drops.
No equivalent PCSX2 audio counter was collected.

In separate visual runs, align on the lap clock and resize to 640×480
with bilinear filtering. The first four PCSX2 pictures are 960×720
F8 captures; the last is a 640×480 state thumbnail. Native captures
are 640×448 before aspect correction. Absolute RGB error is the mean
over all channels on the 0–255 scale, not a correctness threshold.

| Native frame | Both lap clocks | Place | Gear | Both mph | Mean absolute RGB error |
|---:|---:|---:|---:|---:|---:|
| 4704 | 1.363 | 8 | 1 | 36 | 5.60 |
| 4801 | 2.969 | 8 | 2 | 66 | 6.64 |
| 4910 | 4.798 | 7 | 3 | 87 | 5.53 |
| 4987 | 6.079 | 6 | 4 | 98 | 6.19 |
| 5006 | 6.392 | 6 | 4 | 101 | 4.96 |

The Viper, opponents, road markings, mini-map and proximity indicators
were present in the same views. The native images showed sharper
outlines but more pronounced stair-stepping on thin trackside detail;
the capture pipelines also scale differently. At counter 427 the two
PCSX2 runs had identical eight-car data. Between PCSX2 and native the
player's position differed by 0.0057 world units and speed was 174.3526
vs 174.3268 km/h. The largest opponent position difference was 0.4739
units. This is close on the opening straight, not lockstep simulation.
The native launcher can prepare the disc without a separate BIOS and
offers the optional metric HUD and trigger layout. Its local code
generation and preparation add first-run cost compared with PCSX2.

## Desktop release checks

The `Release packages` workflow builds the Windows portable and installer
EXEs, Windows Easy Setup ZIP, Linux x64 AppImage and tarball, and macOS
arm64 DMG and launcher ZIP from the selected commit. `scripts/release.py` rejects unexpected
files and mismatched versions, revisions or hashes before combining the
three build-host receipts. The output of `sha256sum --strict -c SHA256SUMS`
must list exactly seven successful checks. Check provenance separately with
`gh attestation verify FILE --bundle provenance.jsonl --repo PipeKnight/auto-modellista --signer-workflow
PipeKnight/auto-modellista/.github/workflows/release-packages.yml --source-digest COMMIT`.
Public builds publish a GitHub attestation and include the verification
bundle with the downloads. Earlier private builds used a detached bundle
because the hosted attestations API excludes personal private repositories.

`tests/package_entry.py` reads the profile from each package. It runs the
declared commands with a private test data folder and a synthetic PS2 disc:
invalid disc, cold preparation, warm reuse, fullscreen 3×, racing triggers,
F11, F5/F8, file log discovery and restoring a backup before a second launch.
The test loop never writes a card, so the restore test uses its own F5 card
sidecar. This tests the profile commands independently of the launcher UI.
`tests/windows_entry.py` also exercises installation, WinForms, shortcuts,
updates and repair. `scripts/mac/check.sh` exercises Launch Services and
verifies the signature before and after the run on the mounted disk image.

The macOS ZIP must have exactly two top-level entries: `Auto Modellista.app`
and `recomplauncher.json`. Package the app before adding the DMG's
`Applications` shortcut. Extract the ZIP with `ditto -x -k`, compare it
to the staging directory and verify the signature before and after the
packaged CLI test. The separate Metal job verifies both attestations
and compares the downloaded ZIP's extracted app against the mounted DMG.
It then runs `tests/mac_launcher.py` on a disposable Apple Silicon runner.
The test prepares a synthetic disc with the app, checks warm reuse and
starts the extracted ZIP via a separate RecompLauncher beta.70 library
using `--play` and `--handoff`. Require Metal, the selected settings,
trigger events, F5/F8, 60 frames / 353,894,520 cycles, separate logs
and saves, and an unchanged app signature. This checks launching an
installed package, not the catalog download or a player's disc.

Local archive check `zip-GswULbpA` used the hash-verified `b68eb83`
DMG as a fixture. Linux Info-ZIP preserved all 329 files and four
framework symlinks. The validator rejected mismatched outer and inner
profiles, lost executable permission, a flattened framework link,
duplicate names, an extra root entry and a wrong app version. The
five existing Windows and Linux receipt entries still verified. This
checks the packaging format only. See the [public candidate](#public-candidate-57d3e5a)
for the subsequent native macOS ZIP and DMG checks.

### Alpha 0.1.3 package evidence

#### Public candidate `57d3e5a`

[Native workflow](https://github.com/PipeKnight/auto-modellista/actions/runs/51278870907)
and [package workflow](https://github.com/PipeKnight/auto-modellista/actions/runs/51278870176)
use the same revision. Windows job `158401349088` exercised installation,
update, repair and the ZIP. Linux job `158401349025` exercised the AppImage
and tarball. All three packaged CLI sessions passed input rejection, cold
setup, warm reuse, settings, log discovery, F5/F8 and backup restoration.

Downloaded the two platform archives (`17639796333`, `17639497385`),
checked their GitHub digests before extraction, and verified the version,
commit and all five SHA-256 values against the platform receipts. The
standalone EXE was byte-identical to the ZIP and installer payloads.
All 252 Windows and 250 Linux source files matched Git after normalizing
line endings. All 256 regular Linux files also matched the local `5f7b53d`
tarball in content and executable bits; other mode bits differed.
The AppImage runtime prefix matched the pinned type2 SHA-256 in
`scripts/linux/package.sh`.

Linux `upgrade-A04sCWDx` used the downloaded AppImage and tarball with
the US disc. Both reached 310 frames / 1,525,678,116 cycles via WebGPU
on Vulkan llvmpipe. Preparation reused all 26 cache files and loaded
130 VU programs from 15 libraries. The runner, setup manifest and
`keys.ini` remained byte-identical across the upgrade and both launches.

Windows `installed-TgCdV3` used the Windows ZIP from Actions artifact
`17639796333`. The executable installed in the isolated library matched
the ZIP byte for byte. The launcher accepted both disc revisions and
reused the US cache. Its UI exited before the automated post-Play check,
so the game log and audio files were collected directly after exit.
The US race on Vulkan RTX 4070 reached 5010 / 24,627,121,548 cycles
and 105.611 km/h. F5/F8 took 83/327 ms. Both pedals registered
64 → 127 → 0. The repeated 30 frames matched both checkpoints, all
120 telemetry updates and 24,000 stereo frames. The 4,412,416 device
frames matched the recorded output with zero underruns and drops.
All 38 existing saves and state files matched the pre-upgrade snapshot.
Compared with `installed-42aOYy`, the clock differed and two releases
shifted by one frame (1287 → 1288 and 4841 → 4840); the exact F8
comparison is within the new run.

Linux `test-XSvEzBko` and `race-azj0T7VZ` used the extracted AppImage
from the same GitHub artifact, with the local US disc in the isolated
RecompLauncher beta.70 library. The short run matched 310 / 1,525,678,116.
Suzuka reached 5010 / 24,627,121,560 cycles and 110.807 km/h. F5/F8
took 180/227 ms. Both checkpoints, 120 telemetry updates and 24,000
stereo frames repeated exactly. All 7,317,504 device frames matched
the recorded output. No underruns, dropped samples or dropped pictures.
Vulkan llvmpipe took 159.13 seconds for 83.98 seconds of game sound.
The runner, settings, receipt and all 26 cache digests matched, and
the original test library configuration was restored byte for byte.

Mac job `158410352263` passed 49/49 tests, synthetic Metal launch and
all five scale/rollback tests. Both the extracted ZIP and mounted DMG
passed packaged setup, reuse, F5/F8 and backup restore. Downloaded Mac
artifact `17641373150` matched its GitHub digest. Independent extraction
in `public-9UFoqn34` confirmed the same 329 files and four framework
links in both packages, excluding the DMG's Applications shortcut.

The combined Actions artifact `17641302186` was 35,404,309 bytes,
SHA-256 `54020713126910b37e5cc35717acd3d9168d4ef10d4cd73de59fd15919e3f7fa`.
All nine extracted files matched the local download. GitHub's SLSA v1
attestation for attempt 2 covers all seven packages. Each passed local
`gh attestation verify` against the pinned workflow and commit
`57d3e5a6d573c2e604b6e1ab102267a38238acdb`. All seven were byte-identical
to the platform artifacts tested above. The macOS ZIP also contained
exactly the expected 247 tracked files in `Contents/Resources/source`.

[Retest 51284037287](https://github.com/PipeKnight/auto-modellista/actions/runs/51284037287)
verified the downloaded Mac bundles. On attempt 2 the signed app passed
49/49 checks, Metal, all five scale/rollback cases, and a RecompLauncher
beta.70 launch from the extracted ZIP with 60 synthetic frames / 353,894,520
cycles. The app signature passed again after exit.

Published [v0.1.3](https://github.com/PipeKnight/auto-modellista/releases/tag/v0.1.3)
as a GitHub prerelease at 2026-12-23 08:40:31 UTC. Verified the public tag
and re-downloaded all nine assets anonymously from GitHub. All sizes and
SHA-256 values matched. The two additional files were `SHA256SUMS`
(`36d24659ab3f90f512a14c7b70307a92f95ef17a454ab639e4162323d966d771`)
and `provenance.jsonl`
(`c05cfbae75a31cd5926d0cffe10d53d7017e98dffe713281c3e781f78f2f34cb`).

| Platform receipt file | Bytes | SHA-256 |
|---|---:|---|
| AutoModellista-Setup.exe | 1,218,048 | `c5088cacccc83f159270e753b3e21fb718d01abd5306e0928162106d22247b70` |
| AutoModellista-v0.1.3-Linux-x64.AppImage | 2,025,976 | `fda4624cc296d04c0676c79313be89dde5b1bcc4b2aa60bff83e0050d4ea7fe1` |
| AutoModellista-v0.1.3-Linux-x64.tar.gz | 1,082,341 | `69bd27c0f2757631d1daaa552f90c0a5d41f82cbeb003f81bb77accfa75cbdf9` |
| AutoModellista-v0.1.3-Windows-x64.zip | 1,180,491 | `7987d36ae15bf237c958c1736d1831b1a933621076d1f6b1d55d7043641ca712` |
| AutoModellista-v0.1.3-macOS-arm64.dmg | 16,620,086 | `43588e2597743c392e177e3a4f6933165fd670e087b46ca761ed5120893370fc` |
| AutoModellista-v0.1.3-macOS-arm64.zip | 14,052,542 | `1ccc138c2907922ceb1e7e736f40686deb2c84c0d42ac684bd652e0a8c0d7e11` |
| AutoModellista.exe | 1,209,344 | `c6d3d390f87fa81a444ec0080eef050bc1d9e2ca4ed848da44472256927dafc3` |

#### Earlier private draft `a475df0`

[Run 51248091399](https://github.com/PipeKnight/auto-modellista/actions/runs/51248091399)
and [native CI](https://github.com/PipeKnight/auto-modellista/actions/runs/51248071989)
both passed on `a475df08d8ecd6d3b288b9945bc3951eb7073c95`. The following
files passed signed workflow and commit verification again after download.

| Package | Bytes | SHA-256 |
|---|---:|---|
| Windows portable | 1,207,808 | `64a0c1c14a100d7967cdc3dabdf2aba4fa38d4d20df754d5e37e8d436cdbefb6` |
| Windows setup | 1,216,512 | `fe5a0c782f455d878c83a5c7c9bdb8a72afa6da5b2cfb0839e82e0df4320268c` |
| Windows ZIP | 1,178,848 | `3116eb9b3da9ff9e9645efe9bb718191ff2d035e1e01af10d71fd926b4553e8a` |
| Linux AppImage | 2,025,976 | `581a31c96b5f0c12f5803535625e4bb2c0983351b3be09428cd486ebdb99ad1e` |
| Linux tar.gz | 1,077,019 | `fa14fe0fbf0dfc32bd99cba6aa6bf2c7e012355ada0c0a498d82ec374953ed74` |
| Apple Silicon DMG | 16,619,905 | `d795cf202aab1800d7af792458bf90729b65c0965cde81e0c686f26b667e3619` |

The Windows ZIP and setup EXE contain the identical portable EXE. The
Linux tarball and extracted AppImage match recursively, including the
profile. With the US disc, all three Linux launch paths (AppImage, tarball,
extracted AppRun with `APPDIR` and no `APPIMAGE`) produced 310 frames and
1,525,678,116 cycles on WebGPU/Vulkan llvmpipe. No compilation on repeat;
runner SHA-256, inode and modification time and `keys.ini` hash unchanged.
The ARM64 DMG tests used a synthetic disc on macOS 15.

### F8 audio candidate — platform checks

[Native CI](https://github.com/PipeKnight/auto-modellista/actions/runs/51258281801)
passed all three hosts for `b68eb83fca1f988410578925cd2606e618bf5a19`.
The [package run](https://github.com/PipeKnight/auto-modellista/actions/runs/51258294106)
passed the Windows, Linux and macOS jobs. GitHub blocked `verify` before
its first step on both attempts (account billing or spending limit).
This is an intermediate build. It has no detached attestation and did
not replace the private draft.

Downloaded the three platform archives and compared their lengths and
SHA-256 against the Actions artifact metadata before extracting. Ran
`python -B scripts/release.py combine 0.1.3 DIR` on the same checkout.
The commit, version, six hashes and profile matched all three receipts;
the profile also validated against the live schema. Compared all 252
Windows support files and 250 Linux source files to the commit allowing
line endings only. Both Windows binaries report 0.1.3, the portable EXE
matches the installer payload and ZIP, and both Linux formats passed
packaged CLI, setup, settings, log and save checks.

| Platform download | Bytes | SHA-256 |
|---|---:|---|
| Windows portable | 1,208,320 | `1b2e32756b620f462b0bacaabac74c5bf9ee1969e015904c2ed29054f0b78e3c` |
| Windows setup | 1,217,024 | `400d78bcae9e95ae9ec44151ef2240b825c29d80c317c47a71faac91235996c4` |
| Windows ZIP | 1,179,623 | `fcd5774ac6ee4401fed444c844210cff5b470574bb9eb9ba51ac80065db58079` |
| Linux AppImage | 2,025,976 | `79628a822973cc8ccbc215f0347c33643fab99bf90752a999c74870c29e89bba` |
| Linux tar.gz | 1,077,954 | `a41da52d130ac781b9fc78d714982e6928b29219206f554663447c3e8f1f67b9` |
| Apple Silicon DMG | 16,619,212 | `7d102ffc5453967b09a160a13bf2951ae87692cc16cde3d9d6a3f62209e42d3c` |

Job `158334013547` verified and mounted this DMG read-only, passed
49/49 tests, verified the app signature and booted a synthetic ISO via
Launch Services on Apple Paravirtual Metal (3 frames, 17,694,726 cycles).
96/96 asynchronous pictures at 1×, 3× and 4× passed, including 32 packed.
All five scale and rollback cases passed, including allocation and shader
faults at boot and in play. This was the build-host check; the follow-up
workflow requires a signed download.

### Headless shutdown fix — local packages

The local candidate is `5f7b53d9d86b569e6d1cadf05c3c9c4038b1c5f4`.
All three [native](https://github.com/PipeKnight/auto-modellista/actions/runs/51263715088)
and [release](https://github.com/PipeKnight/auto-modellista/actions/runs/51263768993)
jobs reported zero executed steps and a billing error; `verify` was skipped.
The eight asset digests on the private `a475df0` draft still match the
previous signed set.

Windows `xn0p9wdo`: both EXEs reported 0.1.3. Verified the installer
payload, Easy Setup ZIP and 252 embedded files against the Git archive.
Both F8 fixes and the headless shutdown change were present. The packaged
CLI passed input rejection, cold preparation with both workers drained,
warm reuse, profile, settings, log, F5/F8, backup and restore checks.

Linux `pack-bounds-XmSsqX7w`: AppImage `kpgmdr_3` and tarball `zn4rzvk2`
passed the same packaged CLI checks on a synthetic disc. The two
platform receipts and all five local checksums matched after transfer.
Verified the exact 252 Windows and 250 Linux source files against Git.

| Local package | Bytes | SHA-256 |
|---|---:|---|
| Windows portable | 1,214,464 | `2875af448c988a678337e613c5646d0976def0de6fa4cfd13b8dcf7fe9aeffa8` |
| Windows setup | 1,223,168 | `8412bef29ca3a9afe425cd13c177761800fe851aa54fda062a232f702f9b0911` |
| Windows ZIP | 1,185,385 | `dfdbaf6deb1b4e88ec28d420c39df3daac0eef7f26a2db06b6a10becf4e41401` |
| Linux AppImage | 2,025,976 | `0492c674e23a2c7f25d4eea18d3a9838c60f4413005e719e62240e4beea577f7` |
| Linux tar.gz | 1,079,800 | `c418eab9b903f1d7625e1eab0a0acc4680f9e6b6b2b928a5fc2df938ddc63488` |

### Bounded state reader — local packages

GitHub Actions blocked all [native jobs](https://github.com/PipeKnight/auto-modellista/actions/runs/51261586579)
and [package jobs](https://github.com/PipeKnight/auto-modellista/actions/runs/51261600164)
for `3beb200f0b60f5036a4b6e2974bf4d92f26be9e2` before their first steps.
The following checks are local only. Do not mix these files with the
earlier DMG or provenance.

Windows `rk59pbmh`: built 0.1.3 from a clean Git archive. Verified the
installer payload, all 252 support files, ZIP and platform receipt. The
packaged commands passed input rejection, cold and warm preparation,
settings, F5/F8, logs, backup, restore and reuse with the synthetic disc.
`--inspect-disc` also recognized the real US and PAL ISO files by their
full expected ELF hashes.

Linux `pack-bounds-rGaOsyAk`: rebuilt on the native WSL filesystem.
AppImage `7sxhaycw` and tarball `uqxhjnf9` each passed the same packaged
CLI tests, including F5/F8, setup reuse and restored files. Compared the
extracted AppImage to the tar tree and all 250 embedded sources to the
Git archive. Rechecked the platform receipts and `SHA256SUMS.local`
after transfer. Local 0.1.3 builds:

| Package | Bytes | SHA-256 |
|---|---:|---|
| Windows portable | 1,213,952 | `b34a4a09200601ba4a9b38426244102ebfbace4172465d5a03f5efa7f6c2b2b3` |
| Windows setup | 1,222,656 | `4cec1df342c6034e7b86e4db97aba598d36cd1c5f4bf3b122724cebe01334691` |
| Windows ZIP | 1,185,173 | `064c18c29de39f6c1ab1b6f440fc81bbc93feb12ea011eeea62183db0c645c70` |
| Linux AppImage | 2,025,976 | `f4b68b68f2261de1185815be8dcf74ccc1fc1cf3a46add5f28b82f9dce3f0235` |
| Linux tar.gz | 1,079,588 | `104450fa49a46ea31a7e93a99bbdffc9bd9a65d6e6a3ca1764d16027ef234096` |

### RecompLauncher integration

The local `5f7b53d` US packages also ran from disc boot to Suzuka in
RecompLauncher beta.70 with the same scripted steering and pedal layout.
Both launchers used Vulkan at 1×, 16:9 and SDL dummy audio. The pace on
llvmpipe is not representative of a hardware GPU.

| Host / trial | RTC | Final cycles at 5010 | Peak km/h | F5 / F8 ms | Matching device / heard frames | Wall seconds for 83.98 s |
|---|---:|---:|---:|---:|---:|---:|
| Windows RTX 4070 `installed-voovmK` | 1798007119 | 24,627,122,150 | 110.807 | 34 / 89 | 4,030,464 | 85.52 |
| Linux llvmpipe `race-JL9QMkFw` | 1798007052 | 24,627,122,792 | 110.549 | 97 / 116 | 5,576,704 | 120.54 |

Each run produced 4,030,944 SPU2 stereo frames, no dropped pictures,
no underruns and no dropped samples. After F8 at 4950 restored 4920,
all 120 telemetry updates and 24,000 stereo frames repeated exactly
within each run. Both pedals registered 64 → 127 → 0. Both hosts kept
their settings and verified 26 cached files against the setup receipt.
Windows also preserved all 31 existing save and state files, reused its
warm cache and returned a clean `dev_check` after Play.

The two live recordings used the same initial card. Of 52 input records,
four menu button releases occurred one frame later on Linux (1968, 2128,
2448 and 4048). The RTC values also differed. These live launches test
each host's restore consistency; compare systems with a single recording.

**Windows → Linux, same recording.** In `cross-rClE0oD5`, the Linux
`5f7b53d` package runner replayed the actual `installed-voovmK` inputs
with software GS, `--rtc 1798007119`, the original card copied into
scratch storage, and the same trigger layout and aspect. Replay the
power-on `.inputs` first. Then start two separate processes with
`--load-state` pointing to the Windows frame-4920 v11 state and
`--replay` pointing to its `.prev.inputs` and `.inputs` respectively.
Use `PS2_TRACK=@53f170+128,58` and separate `PS2_DUMP_AUDIO` WAVs.

| Segment | Checkpoints matched | Telemetry changes | SPU2 stereo frames |
|---|---:|---:|---:|
| Power-on to F5, 0–4920 | 328 | 1,765 | 3,934,944 |
| Before F8, 4920–4950 | 2 | 120 | 24,000 |
| After F8, 4920–5010 | 6 | 361 | 72,000 |

Each restarted tracker initially printed the pointer and all 22 words.
Compared with frame 4920, 19 entries were unchanged and four changed.
After accounting for these two initial snapshots, all 2,246 updates
matched the Windows log. All 336 checkpoints passed, the card stayed
identical and the last process reached 24,627,122,150 cycles. Joining
the three PCM streams in order reproduced all 4,030,944 Windows stereo
frames byte for byte (raw PCM SHA-256
`44de9499cb3e5a5c245111d4308b10a87335be03c5a2f4e6283b2f78de16827a`).

Local `5f7b53d` Linux `upgrade-rwm8v53D` and `test-CZSTcnY4`:
preparation of the US disc finished at 5010 / 24,627,122,176 cycles,
drained EE and VU and verified 26 cache files. The AppImage, tarball
and extracted AppImage via RecompLauncher beta.70 each reached 310 /
1,525,678,116 cycles on Vulkan llvmpipe with 130 VU programs loaded.
The launcher run restored frame 12, exercised partial and full triggers
and unplug, and closed with zero underruns and drops. The 5.34 s of
audio took 12.39 s on this software GPU. After closing, the original
`keys.ini`, updated runner (`e08b1c54…`), preparation record and launcher
receipt still matched.

Local `3beb200` Windows ZIP, `installed-mgBeLM` (beta.70): US setup
completed through `setup_copy`, then verified its warm cache. Play
reached Suzuka at 110.549 km/h and stopped at 5010 / 24,627,121,590
cycles (RTC 1798006171). Both triggers gave 64 → 127 → 0. F5 at 4920
took 17 ms and F8 at 4950 took 58 ms. All 120 repeated telemetry
updates and 24,000 repeated stereo frames matched. Device and heard
matched for 4,019,200 frames, with zero drops or underruns. Verified
the runner, 26 cache digests, receipt and 24 pre-existing files under
saves and states. `recent_log` worked and `dev_check` returned no
warnings after Play.

Local `3beb200` Linux `upgrade-lEbBPHx8` and `test-iKlP0qfi`: the US
AppImage and tarball retained settings and shared one verified runner
and 26 cache files. Both, and a third launch of the extracted AppImage
from RecompLauncher beta.70, reached 310 / 1,525,678,116 cycles with
130 VU programs, WebGPU and Vulkan llvmpipe. F5/F8, controls, saves and
logs passed in the isolated launcher library.

For `b68eb83`, Windows `upgrade-b68eb83-8qv_kk28` warmed the US ISO
using an archive of the exact source commit. All 252 embedded files
matched the Actions portable payload byte for byte. Preparation reached
5,010 frames / 24,627,122,176 cycles, drained both workers and verified
26 cache hashes. The 17 existing save and settings files stayed intact.
`installed-wWncdJ` used the downloaded ZIP via RecompLauncher beta.70.
It reused the prepared runner and reached Suzuka at 105.611 km/h. Gas
and brake both produced 64 → 127 → 0. F5 at 4920 took 16 ms; F8 at 4950
took 54 ms. The two 30-frame spans matched all 120 telemetry updates
and 24,000 SPU2 stereo frames. The device and heard taps matched for
4,018,176 frames, with no gaps or drops. An initial assertion comparing
the final cycles to another live launch failed (24,627,121,548 versus
24,627,121,747). The pad recordings had the same inputs but started
with different RTC values.

Windows `rtc-race-xh66km0u` isolated the clock difference on `3beb200`.
Using the same 52 input records, original card and F5/F8 requests,
`--rtc 1798003387` reproduced the original 2,146 telemetry updates and
24,627,121,747 cycles. `--rtc 1798005389` reproduced the second run's
2,150 updates and 24,627,121,548 cycles. Both matched all 328 recorded
checkpoints through F5 and neither dropped samples or ran dry. The
second run also matched all 4,030,944 SPU2 stereo frames from the
downloaded launcher run byte for byte.

Linux `upgrade-x5Zvvurg` recovered from an interrupted setup. The
`b68eb83` AppImage and tarball matched after extraction, reused the
same runner and US preparation, and retained `keys.ini`. Both reached
310 frames / 1,525,678,116 cycles via Vulkan llvmpipe and WebGPU.
`test-FWzT3R5g` launched the extracted AppImage through RecompLauncher
beta.70 with the same result, 130 VU programs, analog triggers, virtual
unplug, F5/F8 and separate settings and logs. The runner, preparation
record and all 26 cache files verified.

The declared profile commands from the Windows ZIP ran against the
real US disc in `windows-a475df0`. Cold preparation took 1,428.9 s
including the runner build (tools already available). It stopped at
5010 / 24,627,122,176 cycles with both compilers drained. A second call
verified the cache in 5.2 s. Play loaded 130 vector programs from 15
files and reached 310 / 1,525,678,116 in a window on RTX 4070 Vulkan.
No rebuilds during reuse or Play. Checked logs, keys, identical receipt,
26 SHA-256 digests and runner `75ec60f63102a5ac…` after play.

Windows `installed-Crk9b3` used an isolated portable 0.90.0-beta.70
library with the extracted Actions ZIP, a Developer build and a separate
installed test entry. The picker rejected SLPM-66212 and accepted US
and PAL. An invalid synthetic disc failed at `setup_copy` with
`wrong-input game`. A valid synthetic disc completed setup; the installed
entry had no Developer warnings after Play. `recent_log` found all five
60-frame / 353,894,520-cycle runs: fullscreen racing triggers 3× 16:9
with F5/F8, classic 1× 4:3, F6 wheel Low Spec 16:10, mouse Auto 21:9,
then mouse again after restore. Both gamepad layouts and the wheel
reported 128 and 255 on both triggers or pedals.

`backup_now` archived just `graphics.ini`, `keys.ini` and the test card
seeded from the F5 sidecar (11,408-byte ZIP), then also `keys-mouse.ini`
and `wheel.ini` (11,890-byte ZIP). Checked every path, CRC and byte.
No ISO, compiled code or quick state. Replaced the files in the isolated
profile with test text; `restore_backup` restored all three, then all
five byte-for-byte, including the 8,650,752-byte card. The next Play
still used mouse steering and the same card.

Windows `installed-0AquPr` used the US disc in the isolated RecompLauncher
library. Mapping `recompdata` to the earlier CLI data directory through a
junction changed `CMAKE_COMMAND` from `data/…` to `recompdata/…`. Ninja
rebuilt 29 targets including the embedded headers and relinked the runner.
Its digest changed to `00933b74bc30bdb2…`. This correctly triggered a new
preparation instead of the expected warm hit. The launcher reported 21
monotonic progress events in `extras`, including 130 compiled programs,
final drain and completion. Verified 5010 / 24,627,122,176 and all 26
new cache digests. The same runner reproduced the three original 3×
store captures and their 1920×1080 RGB pixels (`art-check-2rttg7jh`).

On the next launch using the same path (`installed-x9yEm9`), `setup_copy`
verified the cache and wrote an identical receipt. Neither setup nor
Play rebuilt anything. The launcher selected 16:9, 1×, racing triggers
and windowed mode. The game used RTX 4070 Vulkan, WebGPU and 130 VU
programs. F5 at 160 and F8 at 205 restored frame 160. The process
closed normally at 310 / 1,525,678,116. `recent_log` returned the
launcher log and `dev_check` had no warnings for the installed entry.
This is a local integration result, not a Developer Hub feature score.

`installed-42aOYy` then launched US through the same Windows launcher from
boot to Suzuka with a scripted pad. Both triggers gave 128 → 255 → 0 and
the game requested 64 → 127 → 0 for each pedal. Top speed was 105.513 km/h.
F5 saved frame 4920; F8 at 4950 repeated 30 frames with all 22 tracked
words matching per frame. The run ended at 5010 / 24,627,121,747 cycles
with the receipt, runner and 26 cache digests intact. The audio device
ran dry once after F8. In `sound-cut-64dd3ucj`, replaying from 4920 with
F5 at 4980 and optional F8 at 5010 reproduced 3,072 missing device frames
(64 ms) only with F8. The 168,000 SPU2 stereo frames were identical to the
144,000-frame control with the 30-frame span repeated.

Linux `test-pbhytMVr`: the extracted `a475df0` AppImage prepared US on
the native Linux filesystem. Preparation ended at 5010 / 24,627,122,176
cycles with EE and VU drained. The receipt matched `easy-setup.json`
byte-for-byte; all 26 cache hashes and the runner hash verified after
play. A warm check reused the cache. With an isolated installed record,
RecompLauncher 0.90.0-beta.70 `--play auto-modellista-qa --handoff`
started `AppRun` with 130 compiled VU programs, WebGPU/Vulkan llvmpipe,
windowed 1× 16:9 and racing triggers. F5/F8, logs and separate saves
passed, ending at 310 / 1,525,678,116. The Linux 0.95.0-beta.2 test
used a synthetic disc and checked virtual triggers through disconnect.

## Version 1.0.0

**A computer without a usable graphics card.** The change comes from my Enthusia and Wangan Midnight ports. The runner
passes over a graphics card that only exists in software (Microsoft Basic Render Driver, lavapipe), draws with the
processor and says so over the picture for 12 seconds. A player of another of my ports had such a computer, and the runner
crashed inside that driver. `PS2_GPU_SOFTWARE_ADAPTER=1` allows such a driver for tests;
`tests/window_startup.py --dx12` sets it.

**The hint "F1: menu and quit"** (`host/start_hint.hpp`) comes from my WRC: Rally Evolved port. It stands over the picture
for five seconds, once per start, and waits while another note is up. `PS2_START_HINT=0` leaves it out. `ps2padtest`
checks when it appears.

**Checks of 1.0.0, 27 December 2026, Linux x64.** The packages are built from a commit that differs from the release in
texts only.

| Check | Result |
| --- | --- |
| Package tests (`tests/package_entry.py`) of the AppImage and of `AppRun` | passed |
| 1.0.0 set up over the published 0.1.4, US and Europe | setup finished after 794 s and 741 s; cards, `keys.ini` and quick saves unchanged by checksum |
| F8 on a quick save made with 0.1.4, NVIDIA Vulkan | loads (US frame 373, Europe frame 371) |
| Pictures of the first 50 seconds, NVIDIA Vulkan | the hint is visible for five seconds and covers no text on the memory card question (US) and the language menu (Europe) |
| The same without a usable card (US) | the note appears over the picture, the hint follows it |
| A file that is no disc image | refused with a reason |
| Every choice of every setting in `recomplauncher.json`, 150 frames each, processor drawing, both discs | all starts finished |

## Version 1.0.1

**A setup that is closed while it unpacks.** 1.0.0 and older unpacked the downloaded libraries into their final folder, and later
starts only asked whether one file of each was there. A setup closed at that moment left half a library, and every later start
failed while linking, on Windows and on Linux. The scripts now unpack beside the final folder and move the finished one into place.
They delete the archive last, so an archive that is still there marks a half folder of an older version, which `am.py` replaces.
The program from the disc is written the same way. The Mac app brings its library along.

| Check | Result |
| --- | --- |
| Published 1.0.0 on Linux with the American disc, all processes ended while `libwgpu_native.a` was at 1.2 of 52 MB | the next two starts fail while linking |
| This version over the same folder, and once more | setup finished, then reused without a new build |
| `tests/setup_downloads.py`: the scripts ended at up to twelve places each | every next start has complete libraries; with the scripts of 1.0.0 the test fails |
| `tests/Test-WindowsSetup.ps1` on Windows Server 2025 at GitHub, published 1.0.0, disc without a game | exit code 1 at the next two starts after half a wgpu-native; SDL2 and the Direct3D 12 compiler can stay half copied |
| This version installed over each of these three | all libraries complete, setup finished |
| This version closed at eight moments of loading, unpacking and copying | every next start finishes with complete libraries |

The way to end a whole process tree on Windows comes from my Tokyo Xtreme Racer Drift 2 port, as does the repair of the scripts.

**An input the launcher left behind** (WinError 50 or 6). A launcher without a console can hand over a number that is no usable standard input.
Windows then refuses every start that redirects its output, unless it names its input. 1.0.0 starts
the first race of the setup and the game that way. On Windows 11 with such an input I ran the start functions from just before the fix:
compiling, the first race and the game failed with WinError 50. Now all start (`tests/stale_input.py`, part of the Windows package run).
I have not reproduced it with this game through RecompLauncher itself.

**No usable sound driver** (`host/start_sdl.hpp`, `host/frame_clock.hpp`, from my Battle Gear 3 port). With `SDL_AUDIODRIVER` set to a name SDL does
not know, the window did not open. Now both discs start without sound. The clock that sets the pace then no longer skips a wait
(`ps2startsdltest`, `ps2frameclocktest`). With a sound driver the race runs as fast as in 1.0.0: 88.0 and 89.6 s, then 68.9 and 69.5 s for 3,000 pictures,
both versions side by side.

**The finished files** (3355d07, 29 December 2026, a shared and busy server). Both Linux files hold the same as my own build of the commit and pass
`tests/package_entry.py`. Set up over a restored 1.0.0 with both discs: 33 and 32 player files unchanged. Over a stuck 1.0.0 with the European disc: 1.0.0 ends with 1,
this version with 0. `tests/full_race.py` beside 1.0.0: all 2,513 checkpoints, 119 pictures and 30,160,000 stereo frames the same, 1,572 and 1,548 s; the results
screen loads in a new process. `tests/garage_profile.py` passes. 21 starts with the launcher's settings with each disc. `tests/easy_setup.py` passed with the
American disc and the setup code from just before the two start fixes, in four parts because of its time limit.

**Progress and compile jobs.** With `AM_LAUNCHER_DATA` the setup reports the megabytes of the downloads, the steps of Ninja and the
pictures of the first race. On Windows these were 114 lines from 0 to 1 without a step back. The build starts one compiler per
processor thread instead of six, and no more than the free memory allows at 512 MB each. The largest compiler process of a setup took 284 MB.

**Starts that stay at a few pictures a second** (`runtime/src/gs/gpu/slow_uploads.hpp`, from my Battle Gear 3 port).
Seen in my Battle Gear 3 and Tourist Trophy ports on Linux with an NVIDIA card that other programs use as well: the card's memory that the processor writes to
directly can become very slow for one whole run. The program now times its uploads and changes over to ordinary memory when they lose
too much time. It acts on Linux with Vulkan only. Compared from power-on into the American race, a picture every 100 frames:

| Compared | Result |
|---|---|
| The published 1.0.0 and the fix, 1x | 50 of 50 pictures the same |
| The published 1.0.0 and the fix, 2x | 22 of 22 the same; 1.0.0 did not get further in the time allowed |
| Slow uploads imitated (`PS2_TEST_SLOW_UPLOADS=200`), 1x and 2x | changes over; 50 of 50 the same as without |
| Slow textures imitated (`PS2_TEST_SLOW_TEXTURES=1`), 1x and 2x | 50 of 50 the same; at 1x they stay just below the limit, at 2x it changes over |

1.0.0 crawled at 6 to 10 pictures a second in two runs that evening. Half an hour later two copies of it and two with the fix ran side by
side at the same normal speed. That fits the fault, but I did not catch its cause in those two runs. `ps2uploadtest` checks the rule for
the change without the game. All 50 tests pass.

**Full screen on X11 without a window manager** (`host/full_screen.hpp`, from my Enthusia port). On a bare X server
SDL reports the size of the display while the window keeps its own: on a 1600x1200 screen the published 1.0.0 stayed at 960x720 and most
of the picture was cut off. With the change the window is 1600x1200 and the picture is whole. Under openbox both fill the screen.
Restoring the saved settings uses the same path. `ps2fullscreentest` checks it without the game. Simulated screens only.

## Version 1.0.2

**Published on 31 December 2026** as [v1.0.2](https://github.com/PipeKnight/auto-modellista/releases/tag/v1.0.2), built from `a0005a5`. The checksums of the published files are those of the
tested ones.

**A start program that a browser saved.** Windows marks such files, and .NET refuses to load a marked file by its path. Since 0.1.4 the setup takes its check of the
build tools out of the EXE, so with a marked EXE it ended with "An attempt was made to load an assembly from a network location". `scripts/VerifiedTools.ps1` now reads
the EXE as bytes. It also moves unpacked tools into place with up to ten seconds of patience for a virus scanner. Both come from my WRC: Rally Evolved port.
A fresh installation with `AutoModellista-Setup.exe` leaves a copy without the mark. Installed over a marked EXE, the new one keeps the mark.

**The parts of the setup and the game end with the EXE.** `scripts/windows/Launcher.cs` puts Windows PowerShell and all it starts into a job that only the EXE holds,
as in my ports of the first WRC and R: Racing Evolution. When the game ends by itself the job is let go, so an editor opened with `keys.ini` stays open.

`tests/windows_start.py` compiles the real start program with made-up tools and tries all this on Windows 11 and in the package run: the mark, the EXE ended by force during
setup and game, the editor, a second start, a held folder. `tests/windows_entry.py` marks the finished EXE before its first setup, which loads the real build tools and prepares a disc
without a game. On Linux and macOS a game whose start program was ended by force goes on, as before. The code of the game has not changed since 1.0.1.

**Results of the finished files** (built from `a0005a5`, checked on 30 December 2026). All checksums are right. AppImage and tarball hold the same files; against 1.0.1 only `VERSION`
differs there, and in the EXE's support files only `VerifiedTools.ps1`. A whole setup in an empty folder with the American disc took 734 s and showed 139 progress lines. The updates over
1.0.1 with both discs were first cut off by a time limit of the test and then finished (1155 and 1012 s beside each other); all 33 and 32 player files kept their checksums. After each
setup the game ran 900 frames without a window or a graphics card. In Wine the EXE unpacked its tools and the installer replaced the older program.
Left out, because the game code and the launcher profile are those of 1.0.1: the race compared picture by picture, and a start with every launcher setting.

## Version 1.1.0

Released as [v1.1.0](https://github.com/PipeKnight/auto-modellista/releases/tag/v1.1.0), built from `2ef9a50`. **The engine is now [ps2nr](https://github.com/PipeKnight/ps2nr)**, pinned in [ps2nr_sdk.py](scripts/ps2nr_sdk.py); the game's own changes are in ps2nr's profile for it.

**Compared with 1.0.2** on Linux with an NVIDIA card, from the same saved moments:

| | Result |
|---|---|
| Emulation thread, vector thread, no graphics | 8.47 to 8.42 ms and 7.00 to 6.70 ms a picture |
| Picture at 1x, 2x and 4x, five places | 0.09 to 0.20 % of the pixels off by more than 16 of 255, at edges |
| Sound, five places of ten seconds | nothing missing; clipped values 85 to 12,808 before, none now; quieter echo, a little less above 16 kHz |
| A whole recorded race | drives apart after a few pictures, for two known reasons: 59.94 fields a second as on the console instead of 60, and at some moments the stick's value of one field later. With both evened out the game's memory stays equal |
| Memory card, career | 1.0.2 reads what the new version saved. It refuses the new quick saves |

**All vector programs in the setup.** The first race starts 130 programs. ps2nr finds 211 more in the game's boot program (`PS2_VU_PREPARE=boot`), and [warmup.py](scripts/warmup.py) now has them compiled
beside that race. With `PS2_VU_STRICT=1`, American disc, software renderer: 0 of 130 missing from power-on over 12,000 pictures, 0 of 115 at the place where two were missing before, 0 of 115 over 32,800 pictures
from a saved race. Those inputs come from 1.0.2, so the car soon leaves the recorded line: a long drive, not a proven race.

**The whole setup cannot run under Wine 9:** the bash of MinGit hangs there when it starts a second process. On Windows Server 2025 at GitHub, [windows-setup.yml](.github/workflows/windows-setup.yml) ran it with an EXE
built from `2ef9a50` and a made-up disc without a game ([run 53146926684](https://github.com/PipeKnight/auto-modellista/actions/runs/53146926684)): from an empty folder in 79 s with 127 progress lines, none going back. Closed at eight
moments of loading, unpacking and copying, every next start finished with complete libraries. Installed over the half libraries that 1.0.0 left behind, it repaired all three. That disc has no vector programs, so the new long
part of the setup has not run on Windows.

**Results of the finished files** (built from `2ef9a50`, checked on 1 January 2027 on Linux without a graphics card, unless noted). All checksums are right.

| | American disc | European disc |
|---|---|---|
| Linux package over a player's folder of an older version, whole setup with two compilers | passed, 1,923 s | passed, 1,659 s |
| Files of the player before and after | 31, unchanged, with 15 memory cards and a quick save | 31, unchanged, with 14 memory cards and a quick save |
| Start in a window, F8 loads the old quick save, F1 opens and closes | passed | passed |
| Vector programs prepared | 341 | 341 |
| From power-on through the setup's race, `PS2_VU_STRICT=1` | 0 of 130 missing | 0 of 124 missing |
| The same and on to 12,000 pictures | 0 of 130 missing | 0 of 124 missing |
| The same race with `PS2_DISC_BESIDE=0` and `1` | pictures, sound and cycle count the same | the same |
| The game that this setup built, on an NVIDIA card (Vulkan), the same race at 1x and 2x | 0 of 130 missing, the same cycle count as without a card, pictures looked at | not tried |

A first run of the drives counted for nothing: without a memory card the game had stayed at its question about it, and no program had been started. The check now asks for the car's speed and the number of programs started.

Not done: the finished EXE under Wine, and any start on Windows or a Mac with a real disc.

## Open checks

Test HUD on other courses and live mirror reflections, physical controller behavior
and long-run performance. A compiled synthetic runner is a build check,
not evidence of a particular disc working.
