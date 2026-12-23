# Auto Modellista — integration and release checklist

Started 2026-12-22 at `d0e108e`. Work in numerical order, recording evidence
at each step. `[x]` applies only to the named check. Code present, a build,
or a result from another port does not verify gameplay or a shipped release.
See [validation](VALIDATION.md) for the private US disc route and
[upstream revisions](README.md#origins) for the three source projects.

## Baseline

- [x] Enhanced core: all 150 tracked files from host, runtime, recomp and cmake present (140 unchanged ignoring line endings).
- [x] Local disc identification: US 1.02 accepted, unrelated disc rejected, US boot program compared byte for byte before reuse. ZIP importer rejects multiple discs.
- [x] Source builds: Windows x64, Linux x64 and macOS arm64 [CI](https://github.com/PipeKnight/auto-modellista/actions/runs/51147910031), 15/15 checks each. Local US builds on Windows and Linux; matching frame 300. Direct Linux disc boot reaches 310 with EE/VU translation enabled.
- [x] Windows US: Arcade, Suzuka, Viper, metric speed, acceleration and braking. Quick state saved at 4400 and restored. Virtual SDL classic/racing tests include partial/full/released pressure, simultaneous face buttons and R3. See [measurements](VALIDATION.md).
- [x] Ally speed-sensitive steering with measured km/h input and curve test. Preset, metric HUD, ZIP import, 11-block profile hooks and progressive recentering integrated.
- [x] Windows helper downloads pinned tools, selects/remembers an ISO, supports keyboard, mouse profile and fullscreen switches. Verify actual player interactions below.

## Enhanced

- [x] 01. US HUD: matched moving frames at 4:3, 16:9 centered and edge, 32:9 edge. Clock, position, map, lap, gauge, units, safe margins and scene separation checked on Suzuka.
- [x] 02. Memory cards and quick saves: isolated cards, save and reload across processes; background writes, delayed I/O, pending exit, newer writes, backups and recovery. [Windows US results](VALIDATION.md#card-and-quick-state-checks).
- [x] 03. PAL: optional 480p/60 Hz patch with exact revision guards. Selector, 50/60 Hz, camera, [race HUD](VALIDATION.md#pal-race-replay), native card and F5/F8 checked on SLES-51191.
- [ ] 04. Apple Silicon: Finder `.app` with SDL dependencies and user-local preparation. Verify on a Mac with a disc; keep compiled game code private.
  - [x] Ad hoc signed bundle, pinned SDL2, local build, synthetic ISO and ZIP, Launch Services window and signature check on arm64.
  - [ ] Private game ISO on a local Apple Silicon Mac with Metal; [test command](VALIDATION.md#apple-silicon-bundle).
- [x] 05. Graphics: F10 controller navigation, F3, F2, CRT-Lottes Fast/Lottes/Hyllian, CAS, persistence, filter reset. Check 1–4×, aspect switching 4:3/16:9/16:10/21:9/32:9, 1440p/4K, fullscreen/windowed, movies, mirrors, shadows, glass, distant geometry and backend recovery.
  - [x] Virtual controls, persisted settings and fullscreen overrides, eight offscreen shader profiles at both output sizes.
  - [x] US Suzuka chase, bumper and rear views in motion; review shadows, car glass, side mirrors and distant cars.
  - [x] PAL movie framing, matched moving frames and unchanged cycle count.
  - [x] Five-aspect scale replay and US movie framing.
  - [x] Startup fault and swap-chain recovery on Windows.
    - [x] PAL Vulkan: all five processes closed; recovered window pixels and final capture matched the control.
    - [x] US Vulkan: control and four acquisition faults, window hashes, final capture and cleanup markers.
    - [x] US Direct3D 12: control and four acquisition faults.
    - [x] Windows: recover once during automatic adapter probe and shader setup; propagate forced backend and post-boot faults.

## Ally

- [x] 06. Resolve proportional throttle/brake: US Arcade polls `0x73`, 32/128/255 gave the same speed. Preserve classic controls and verify distinct intermediate responses in a race.
  - [x] Guarded US/PAL digital ramp hooks, pressure polling, digital override and release tests.
  - [x] Matched coasting, three throttle and brake levels, stock controls and virtual SDL in both races.
- [x] 07. Career: create profile, change progress, exit, reload matched checkpoint in a new process. Verify changed-card and damaged-file fallback, upgrade and settings retention.
  - [x] Native US card creation, autoload and checkpoint contents checked on a fresh game.
  - [x] Garage name, vehicle, play time and settings retained after a cold start.
  - [x] Native fallback, preservation of rejected files and Ally upgrade.
- [ ] 08. Steam/Bazzite entry point, single-session lock, controller behavior, container build and live compiler. Check actual launch/relaunch, 3× preset, quick menu and save location.
  - [x] Linux host build, launch and remembered disc, preset, quick menu and live translation.
  - [x] Podman synthetic disc build, offline compilation and host loading, second launch lock.
  - [ ] Physical handheld and Steam client launch.

## Windows native and common setup

- [x] 09. Standalone graphical Windows launcher, ISO import, build, launch, fullscreen, mouse, driving keys, F1/F5/F8/F11 and desktop shortcut. Test clean installation, repair and update in a path with spaces and brackets.
  - [x] Clean install, shortcut target, embedded support files, tool setup, rejection and ZIP import.
  - [x] GUI launch, controller and keyboard/mouse checks, saved settings and remembered ISO.
  - [x] Repair, relaunch and update without changing player data.
- [ ] 10. Easy Setup: warm and drain EE/VU work, compatible cache identity, cold/warm runs, file locks, interrupted setup, missing cache entry, safe retry. Never touch the player card in setup.
  - [x] Wait for pending EE and VU compilation, including late arrivals. Cancel cleanly on normal exit.
  - [x] Private setup profile, content and build identity, validated completion record, safe recovery and lock.
  - [x] Cold US and PAL warmup. Linux US recovery with interruption, missing library, marker and damaged batch.
  - [ ] Repeat repair and player-file checks on both real Windows builds.
- [x] 11. Disc coverage: alternate layouts/revisions, custom loader, valid and malformed ZIP, asset source and cache invalidation.
  - [x] Both real discs; alternate revisions without address hooks; loader and ELF validation.
  - [x] ZIP integrity, ambiguous entries, archive tables and truncated payloads.
  - [x] Verify asset bytes at runtime against the selected image, including a change with identical boot code.
  - [x] Detect altered translations, regenerate on changed inputs and preserve unchanged outputs.

## Shared PS2 requirements

- [ ] 12. Remappable gamepad buttons, keyboard fallback, focus loss and reconnection, simultaneous input and updated control guide. Recheck both pad layouts and physical controller.
  - [x] Persist controller remaps and reload them on return to the window. Keep menu access.
  - [x] SIO2 checks for focus, release, simultaneous controls, keyboard fallback and reconnect on both layouts.
  - [x] Verify neutral controls after F8 with recording disabled.
  - [x] Update the in-game control guide and README.
  - [ ] Physical device check (only the synthetic Xbox bus enumerated locally).
- [ ] 13. F6 wheel calibration, split/combined and inverted axes, separate USB pedals, paddles, menus. Virtual matrix, race, reconnect and hardware results.
  - [x] Wire the common wheel input into the launcher, F6 wizard and guest pad protocol.
  - [x] Check the eight virtual layouts, saved calibration and hotplug behavior.
  - [x] Match steering, partial/full pedals, release and reconnect in both races.
  - [ ] Record physical base, pedals and driver separately.
- [ ] 14. Force feedback: trace USB, distinguish startup sweep, default off, mock motor limits/neutral/turn/pause/disconnect/exit. Verify physical output separately.
  - [x] Guest protocol tests and mock motor, including neutral, positive/negative force, pause, disconnect, driver errors, timeout and shutdown.
  - [x] Trace actual USB requests on both discs. Separate initialization from race output.
  - [ ] Physical steering base, force response and safe stop.
- [x] 15. Audit sibling fixes against this backend, including GPU queue, texture cache, reads, sprite batching, vector/field accuracy, audio startup, pause, frame timer, log shutdown and diagnostics. Reproduce relevant defects before porting fixes.
  - [x] Queue allocation failure, wrap and spill; upload cache adjacency, in-flight overlap and wrap.
  - [x] Audio startup, frame gaps, cadence, menu hold and drain.
  - [x] GS reads, sprite batching, readback and presentation; compare race captures and guest state.
  - [x] VU0, VIF, field accuracy and sound mixing; check compatibility with existing states.
  - [x] Frame timer, shutdown, timing counters and diagnostic capture.
- [x] 16. Auto Scale and Low Spec: manual override, transitions, bounds, allocation/shader failure, startup and recovery on relaunch.
  - [x] Launch controls, saved resolution and per-session precedence.
  - [x] Sustained refresh-rate test, pause and loading exclusions, manual selection.
  - [x] Live transition on GPU and SDL paths, including VRAM, CLUT, readback and field history.
  - [x] Allocation and shader fault injection at startup and in play, normal relaunch.
- [ ] 17. Full race to results, save, exit and reload. Record route, timings, visible artifacts, music, engine, speech, effects and movie sync.
  - [ ] Establish a reproducible controller-only run through Suzuka and check the lap counter and results.
  - [ ] Save, exit, reload and verify the result and garage/card behavior in a new process.
  - [ ] Review pictures and sound through the race, result transitions and movie.
- [ ] 18. Performance and sound: compare cold/warm with VSync on/off and original cap; FPS, 1% lows, worst frame, stalls >100 ms, underruns, stretching and dropped samples. Investigate 105 dummy-device underruns. Include UHD 770 1× and real Linux gameplay.
- [ ] 19. Matched PCSX2 comparison: record version, settings, route, advantages and regressions.

## Distribution

- [ ] 20. Versioned Windows portable EXE, installer and Easy Setup ZIP; Linux AppImage and tar.gz; Apple Silicon DMG. Same-commit Actions builds with checksums, attestations and no user/game data. Verify each packaged entry point, CLI, preparation, updates and saves.
- [ ] 21. RecompLauncher profile and package integration tests. Record Developer Hub date, exact published version, score ≥5/6 and missing features. No release or listing at baseline.

## Progress log

- 2026-12-22 — Baseline recorded. Started 01 with the US Suzuka quick state and the same recorded inputs for each layout.
- 2026-12-22 — PAL image received. Verified both copies by size and SHA-256 before removing the download. `am.py inspect` matched SLES-51191, layout `pal`, boot ELF `73a89cdd8d555a7fd3a22d3dd86d79783439cd8356b71e87481c3a30a72c1525`.
- 2026-12-22 — 01 reproduced: only the lap label moved. The pre-fix comparison failed on the missing left group at 4795. Separate US atlas mapping fixed the left group; the next comparison still caught a detached km/h sprite (4/5). Extended the captured lower boundary to y=426.
- 2026-12-22 — 01 passed. All six aspect tests and [US race replay](VALIDATION.md#us-hud-regression) passed. 0 changed pixels outside the three overlay regions in each of three centered/edge comparisons. Reviewed the map, lap, position, times and gauges at frame 4805.
- 2026-12-22 — 02 in progress. Background snapshot writer ported from the sibling backend. Blocked-I/O harness passed 500 emulated frames and retry; 91/91 file checks passed, including a newer guest write during a pending snapshot and failed required backup. In a separate US race process F5 at 4795 failed to rename a 46,240,540-byte temporary file after a Windows sharing violation. Testing a bounded retry for that failure.
- 2026-12-22 — 02 reproduced the F5 failure with a 1.5 s exclusive reader (92/93 file checks before the fix). Windows now retries sharing/lock violations for up to 5 s; F8 refuses to roll back to an older save if a queued write times out.
- 2026-12-22 — 02: repeated the blocked-disk test on the writer extracted from `ea3b119`. It accepted a second change during the stall and processed 500 ticks before the disk was released. Write order, failure retry, exit and callback thread checks passed.
- 2026-12-22 — 02: [CI 51160126339](https://github.com/PipeKnight/auto-modellista/actions/runs/51160126339) passed 16/16 on macOS and Linux, 15/16 on Windows. Local MoveFileExW probe: holding the destination returns 5, holding the temporary file returns 32. Extended the retry and Windows regression to both cases.
- 2026-12-22 — 03 preparation: SLES-51191 boot translated to 113 local units. `AM_VARIANT=pal` and the hook at `0x00100328` verified in the generated input. Neither an altered PAL program with the same PCSX2 ID nor the original US program enabled the PAL hook. Added `--pal-480p` / `-Pal480p`; real video output checks pending.
- 2026-12-22 — 02/03 [CI 51161522764](https://github.com/PipeKnight/auto-modellista/actions/runs/51161522764), `cada73f`: 18/18 on Windows x64, Linux x64 and macOS arm64. Windows passed both 1.5 s rename locks. The native and PAL 480p display tests passed on all three platforms. These are synthetic inputs.
- 2026-12-22 — 02: 95/95 local Windows file checks passed but US F5 still failed while compiling VU code. A child process launched through the original compiler path reproduced inheritance of the open state file (exit 2). Restricted inheritance to the job's streams. The same unrestricted launch is present in the local Sega Rally 2006, TOCA 3, TXR3 and TXRD2 source snapshots; check their pinned versions separately.
- 2026-12-22 — 02: Windows US build `0530cd9` passed 19/19, including the compiler/linker probe and 95/95 save checks. The first disc retest stopped before boot in `nvwgf2umx.dll+0x80EC56` (D3D12, DXC, QA `29wr9p7o`). Carry this startup failure into 05; rerun the state test on Vulkan.
- 2026-12-22 — 02 passed. US Suzuka replay, Vulkan `p7rwgt0d` and D3D12 `b3cgumsd`: F5 at 4795, F8 at 4800 in a new process, newer card retained through 4860, backup and sidecar exact. All 8,650,752 bytes matched the synchronous control. Both restored a truncated card and kept its damaged copy. [CI 51174851972](https://github.com/PipeKnight/auto-modellista/actions/runs/51174851972): Windows 19/19, Linux and macOS 18/18.
- 2026-12-22 — 03: local PAL Windows build passed 19/19. Cold disc boot reached language selection with 640×448 captures at 150 through 450. Saved the language screen at 150.
- 2026-12-23 — 03: the first PAL 60 Hz replay set CRT 0x50 but the following SMODE2 write changed 2 back to 1. Reproduced for both field inputs and fixed on the verified PAL layout. Windows Vulkan passed 19/19 and [four real disc selections](VALIDATION.md#pal-video-selection); the card prompt matched exactly at 675. The 16:9 camera read 3FE38E39 and Arcade was selected in the main menu at 1920.
- 2026-12-23 — 03: [native PAL system data](VALIDATION.md#pal-native-memory-card) created in 60 Hz progressive mode. A separate cold 4:3 / 50 Hz boot confirmed autoload at 405, with 487 reads and the exact same card bytes. [CI 51181840804](https://github.com/PipeKnight/auto-modellista/actions/runs/51181840804) passed the synthetic PAL hook and GS regression on all three platforms. Arcade → Single Race → Suzuka → Mazda RX-7 → automatic confirmed in captures 1920–3480.
- 2026-12-23 — 03 passed. RX-7 on track, 129 km/h in 7th at 5045. Replayed 5040 through 5071 in four layouts, zero pixel changes outside HUD at each comparison; US reference still passed. Four-process PAL card test passed through 5110, including F8, full-image comparison and recovery. No performance claim from the slow traced run.
- 2026-12-23 — 04: [CI 51189822573](https://github.com/PipeKnight/auto-modellista/actions/runs/51189822573) passed all three source builds but rejected the Finder error handler. Changed the file reveal API to NSWorkspace. Added [synthetic and private disc checks](VALIDATION.md#apple-silicon-bundle); the hosted runner only receives the synthetic program.
- 2026-12-23 — 04: [CI 51190916656](https://github.com/PipeKnight/auto-modellista/actions/runs/51190916656) built the app but found no translation units under `Local Data [test]`. Reproduced an empty CMake glob on Windows. The launcher now supplies the validated manifest. Windows CMake found both `table.cpp` and `unit_0000.cpp` in a bracketed path.
- 2026-12-23 — 04: [CI 51193605832](https://github.com/PipeKnight/auto-modellista/actions/runs/51193605832) passed Windows 19/19, Linux 18/18, macOS 18/18 from source and again from the packaged app. Launch Services opened the SDL window; synthetic ISO, ZIP and window all reached three frames in 17,694,726 cycles. No local Mac endpoint is configured for private disc verification.
- 2026-12-23 — 05: reproduced lost fullscreen preference in `fullscreen-before-w5gw0xum` on US Windows. Starting from `fullscreen = on`, a single toggle via Select+L3 → Down → Down → Cross left it on. The explicit `--fullscreen` control correctly changed it to off.
- 2026-12-23 — 05: [CI 51196960400](https://github.com/PipeKnight/auto-modellista/actions/runs/51196960400) on `1cfbbff` passed Windows 20/20, Linux 19/19 and macOS 19/19 from source and again from the app. PAL `window-qa-z2j6zla5` passed saved fullscreen on/off, both temporary overrides and controller toggles. US frame 4805 rendered eight distinct filter combinations at each size; reset changed 0 pixels at 1440p and 2160p.
- 2026-12-23 — 05: US `views-5m7c_d13` reached 4971 / 24,435,429,376 cycles. Reviewed 18 frames in motion. The PAL opening film appeared horizontally stretched at 16:9; checking its framing against the same decoded frames in 4:3.
- 2026-12-23 — 05: PAL `movie-probe-fn81_4g2` reproduced film stretching at 2280 and 2340; both failed the side-bar test. Added the matching-upload rule and a replay test. The first US scale check incorrectly rejected PSMCT16 (32 levels per channel; 510 distinct sampled RGB colors at 4795). Updated the race and surface checks to count RGB triples.
- 2026-12-23 — 05: Windows portable Python passed the synthetic fullscreen replay (`window-qa-p3hh__uc`). Added direct `--windowed` / `-Windowed` overrides. CLI dispatch passed six choices including Ally + windowed and rejected conflicting modes.
- 2026-12-23 — 05: PAL `film-ta8m8m9e` passed the same two failing frames after correction (80/200-pixel bars, maximum mean error 3.409). All six aspect tests passed. US `window-qa-39bj5p74` passed saved fullscreen and temporary overrides. [CI 51200762177](https://github.com/PipeKnight/auto-modellista/actions/runs/51200762177) at `8860416`: Windows 20/20 plus synthetic fullscreen, Linux 19/19, Apple Silicon 19/19 twice including the app.
- 2026-12-23 — 05: startup injection `window-qa-yajk_pzq` recovered once, but the separate frame-5 test hit another real NVIDIA startup fault first. Testing sequential D3D12 raster compilation. US `rf1_i0bl` and PAL `nkyalne_` produced all 13 control presents but exceeded 600 s on process exit. Added ordered swap-chain and SDL teardown to both window paths; retest pending.
- 2026-12-23 — 05: US `scales-4o53rhmu` passed 15 captures across all five projections, 1×–4×. `movie-us-e6cln9n0` reached 2431 frames / 11,950,817,323 cycles. US `film-qc7gepxe` passed the 4:3 vs 16:9 / 32:9 comparisons on 1800 and 1890. [CI 51202775784](https://github.com/PipeKnight/auto-modellista/actions/runs/51202775784) at `863f6d9` passed all desktop tests and the macOS app. The separate NVIDIA startup fault recurred with sequential DXC compilation in `window-qa-h4e3a4ud`; compare FXC.
- 2026-12-23 — 06 investigation: mapped the two human pedal demands at car+0x12a/0x12b, Cross/Square action masks 0x10/0x100, and the 12/8 step digital ramps on both verified layouts. Added 0x73 poll sampling and a private matched-race check for each disc.
- 2026-12-23 — 05: PAL `2tr6p63c` passed five Vulkan runs through frame 5053 including normal process exit. US `hj3ryfdx` passed D3D12 control and timeout, then a driver fault struck before the adapter log on Outdated. Extended automatic recovery to the adapter probe. Both single-process DXC and FXC controls `compiler-mnckl8pp` reached frame 15; compiler choice alone does not establish a fix.
- 2026-12-23 — 06: [CI 51205275949](https://github.com/PipeKnight/auto-modellista/actions/runs/51205275949) `d0d5e97` Windows 20/20, Linux 19/19, Apple Silicon 19/19 from source and again from the app. PAL local 20/20. Missing and duplicate pedal labels rejected in both layouts, split units accepted. PAL `pedals-b0y61lb8` at 5095: coast 118.516, throttle 125.057/134.563/147.067 km/h, digital 147.067.
- 2026-12-23 — 07: US `garage-1rmv4j88` created BASLUS-20642SYS, then restored from disk. Named garage `ad` through the game menu; RAM and checkpoint agree at 4620 with no card writes. `mismatch-before` loaded the replacement card correctly but overwrote the only copy of the rejected checkpoint. Added mandatory preservation before replacement and F8 sidecar matching.
- 2026-12-23 — 06: US local build 20/20. PAL `pedals-b0y61lb8` passed the full replay and virtual pad test. Brake 32/128/255 gave 113.865/100.781/87.508 km/h; both digital traces matched full pressure. Virtual demand changed from (64,0) to (0,32) to (0,0).
- 2026-12-23 — 07: a checkpoint written with Ally `3cc031d` restored the named garage and red Viper but dropped the counter from 8764 to 3036 after reboot. Both native functions use `Garage_Work+0x670`, not `+0x650`. Implemented PROFILE2 and one-way import with original-file backup. Windows profile test passed all 11 blocks, F8 identity guard, backup collision and migration; private cold-boot matrix pending.
- 2026-12-23 — 06 passed: US `pedals-ms9b9vts` and PAL `pedals-b0y61lb8` both passed all ten runs including virtual SDL. [Speeds and reproduction](VALIDATION.md#proportional-pedals). [CI 51207811482](https://github.com/PipeKnight/auto-modellista/actions/runs/51207811482) `6335a8c`: Windows 20/20, Linux 19/19, Apple Silicon 19/19 twice including PROFILE1 migration.
- 2026-12-23 — 05: US Vulkan `surface [QA] ica67g40` passed saved-output validation through frame 4803 (23,609,675,776 cycles). Control 13 presents; Timeout, Outdated, Lost and Error 12 each, skipping only 4798. All five logs include `[window] closed`. FXC `window-qa-s9tzftfp` passed startup fallback, explicit and frame-5 failure propagation on the pre-probe test.
- 2026-12-23 — 07: US Windows build with garage fixes passed 20/20 CTest. 09: first standalone EXE installed and created a shortcut; clean launch reproduced an empty `PSScriptRoot` in Windows PowerShell parameter defaults. Moved path resolution into the script body.
- 2026-12-23 — 08: [CI 51208745306](https://github.com/PipeKnight/auto-modellista/actions/runs/51208745306) `72d9256` passed container setup, exclusive launch, fullscreen 3×, Select + Start, save path, relaunch without relinking, and offline EE/VU compiler probes loaded on Ubuntu. Also passed Windows 20/20, Ubuntu 19/19 and macOS 19/19 in source and bundle.
- 2026-12-23 — 07 passed: `garage [QA] b0c66zbm` on US Vulkan. Eight cold processes; time 8441 → 11063, Ally 8764 → 11386. Frames 2480 and 2620 identical between restart and migration, including `ad`, red Viper and `AAAAA`. Both native fallback identities, settings and four exact backups verified. [Details](VALIDATION.md#us-garage-checkpoints).
- 2026-12-23 — 08: real US WSL Ubuntu 24.04, Clang 18, 19/19 tests. Both `play.sh` runs reached 85 frames / 419,758,116 cycles, racing-triggers 3× fullscreen 16:9, Select + Start menu at 3 and Circle to resume, `player/memorycard.ps2`. First run translated the missing code at frame 60; second reused two libraries without rebuilding. Recorded cancelled EE optimization on exit for 10.
- 2026-12-23 — 09: clean Windows PowerShell failed to autoload Get-FileHash. The .NET SHA-256 check restored the interrupted 282.9 MB tool setup and verified all five programs. MinGit then passed `/c/...` directly to Windows Python during wgpu verification; switched to binary stdin. Offscreen WinForms launch and missing-disc handling checked.
- 2026-12-23 — 05: both US surface suites completed normally (`ica67g40` Vulkan and `kggsc1a6` Direct3D 12 / FXC). Ten successful exits; all readback and final-frame checks passed. DXC `_b9ntdn7` passed automatic probe and pipeline fallback and failure propagation. Rechecking FXC after a separate dummy SDL run ended with an access violation.
- 2026-12-23 — 09: separate Windows installer `f8_p_fvj` installed and reinstalled the same byte-identical portable executable with a local shortcut.
- 2026-12-23 — 05 passed: FXC `7rvah6qw` and DXC `bvbvirmo` passed both automatic recoveries, forced and frame-5 negative controls, and four dummy software window sessions each. The driver fault can still occur; recovery is limited to automatic D3D12 startup.
- 2026-12-23 — 09: MinGit downloaded and checked all dependencies; CMake itself used a glob to identify Clang and generated a broken `CMakeCXXCompilerId.cpp` under `[QA]`. A junction without brackets correctly detected Clang 23.1.1. Added a per-install build alias for bracketed and long paths.
- 2026-12-23 — 09: [CI 0624568](https://github.com/PipeKnight/auto-modellista/actions/runs/51211314154) reproduced the compiler identification failure in the installed copy. Separately, `drive-_gsz6alo` verified W+A, S+D, Space, C, mouse deflection, F11, F5, F8 (returned to 46), F1 at 65 and virtual Y at 76 through the synthetic runner, ending at 100 / 589,824,200 cycles.
- 2026-12-23 — 10: Linux US first pass through the card prompt: 310 frames / 1,525,678,116 cycles. EE upgraded both 10,980- and 10,933-instruction overlays, plus a 195-instruction function. Seven cache files verified. Second preparation reused them. Both runs passed 20/20 tests including the new EE drain check. The card prompt alone did not exercise VU compilation.
- 2026-12-23 — 09 passed: [CI 1a104ac](https://github.com/PipeKnight/auto-modellista/actions/runs/51211675788) passed all three hosts. Windows 20/20, clean setup through the installer, wrong disc, ZIP, Play, shortcut, steering, hotkeys and 0.1.0 → 0.1.1 self-repair; runner reused and player files identical. Linux and Mac 19/19, container and Finder checks passed. These are synthetic release inputs, not public packages.
- 2026-12-23 — 10: 5/5 native Linux EE/VU checks passed, including generated VU code execution, late arrival, cancellation during a ten-minute batching delay (0.01 s exit), and a real compiler failure. US Arcade probe encountered 17 vector programs by 2100 / 10,323,886,223 cycles. Extended warmup to the menus and require actual VU output on both known discs.
- 2026-12-23 — 09: repeated the installed Windows path locally (`op3bckkw`), including setup, wrong disc, ZIP, Play, repair, shortcut and retained state. All three groups passed.
- 2026-12-23 — 10: US Linux Arcade cold/warm `prepare --test` passed 24/24 twice. Cold run verified 12 files (17 vector programs in five batches plus seven EE files), warm run verified the cache without rerunning the game. Verified that changing the LLVM-MinGW compiler DLL changes the identity even with identical `clang++.exe`.
- 2026-12-23 — 10: Windows US, PAL and synthetic runners passed EE drain, classic/racing SIO2 and graphics controls (4/4 each). On the rebuilt synthetic runner, `3yj35l6_` passed lock, interruption, retry, warm reuse, matching stop, invalid completion record and unchanged player profile.
- 2026-12-23 — 11: Windows portable Python, 10/10 disc parser checks, `disc_selection.py` passed with both private ISOs and the translator. Validated 1,094 US and 896 PAL AFS entries. Checked changed ELF, missing and malformed AFS, custom/ambiguous loaders, hook restrictions, CRC errors, truncated ZIP, asset-only changes, import repair, and regenerated a damaged same-size translation.
- 2026-12-23 — 10: [Actions 4b9d540](https://github.com/PipeKnight/auto-modellista/actions/runs/51213543028): Windows 25/25, Linux 24/24 and arm64 24/24 including the Finder bundle. All three synthetic entry points passed first preparation and reuse. Also passed locally through the installed Windows form in `m6_qtgh5`.
- 2026-12-23 — 10: Windows cold preparation passed, US 2100 frames / 17 VU programs, PAL 2250 / 12. Linux US `2heaflmh` passed lock, failed compiler, interruption, cache repair and warm replay with unchanged player files. See [measurements](VALIDATION.md#easy-setup).
- 2026-12-23 — 11: [Actions a3aa287](https://github.com/PipeKnight/auto-modellista/actions/runs/51214796549) passed all three hosts. Linux US `0521od_w` matched 90 distinct first sectors through Arcade.
- 2026-12-23 — 12–13: Windows US passed 71 classic and 87 racing virtual pad checks, 59 graphics controls and 27 wheel checks. Common `wheel-qa/Test-SdlWheel.cpp` passed all 185 checks in eight layouts. Linux initially linked a stale window object lacking wheel support. Rebuild with refreshed inputs required.
- 2026-12-23 — 11: Windows PAL `y9pcd5hd` matched 110 distinct first sectors and sampled all three AFS payloads. Linux `disc-input` passed three A/B/A reads with an identical boot ELF, image name, LBA and size.
- 2026-12-23 — 12–13: Linux rebuilt with refreshed inputs, 6/6 CTest, `ku2jrk8c` passed remapping, keyboard fallback and reconnect. US `wheel-ysrbnw1u` exposed a stale throttle on loading a state with recording disabled. Neutral SDL, but the car still requested 127/127 at +125. Check release separately from the game's 12-unit ramp.
- 2026-12-23 — 12–13: Reproduced on Windows US `wheel-0cqbwjy4` and PAL `wheel-5qqr3bkc`. Linux US `rjlnefdz` and `wheel-1ehn2ebm` passed after reapplying both live ports on state load. Neutral speed fell to 84.450 km/h. Hotplug, saved calibration, steering and pressure responses passed. [Details](VALIDATION.md#live-controls-and-wheel).
- 2026-12-23 — 14: Windows LLVM-MinGW: 42 guest USB checks and 44 mock motor checks passed. Both off and trace opened zero devices. The Windows EXE rejected six invalid gain values, Python rejected invalid modes and incompatible layouts.
- 2026-12-23 — 12: Windows synthetic `window-qa-elat1p7w` and 6/6 CTest passed including focus, reconnection, remapping and keyboard fallback. Old US executable `live-restore-kq6cemzq` reproduced the F8 fault: 127 from +23 through +70.
- 2026-12-23 — 14: Linux US `usb-s12bdkg2`, 7/7 CTest. Blocked the startup sweep; found 60 non-idle signed commands at speed before the scripted turns. Idle +1 reproduced a continuously refreshed effect in mock check 8. After filtering ±1 at the motor, 49/49 passed.
- 2026-12-23 — 15 baseline `0ccf00b`: a failed queue allocation escaped on attempt one and the second adjacent GPU cache entry forced submission. The 5.4 s menu test consumed 254,880 frames of silence in each mode. Shared virtual cadence and stall suites reported 22 and 85 failures respectively.
- 2026-12-23 — 12: Linux US `live-restore-v7ohzoe6` passed on the same recorded state as the failed Windows control. After F8 at +56 restored +22, throttle dropped from 127 at +23 to zero at +34, without another Cross press.
- 2026-12-23 — 12–14: [CI 0ccf00b](https://github.com/PipeKnight/auto-modellista/actions/runs/51218847268) passed 31/31 on Windows, 30/30 on Linux and macOS arm64, including a second run from the app. Hardware force remains unverified.
- 2026-12-23 — 15: Windows queue retry passed three failures, exhausted on the fourth. Corrected cache accepted 16 adjacent entries, protected in-flight data, passed wrap and 50,000 randomized insertions. Linux queue stress passed 5,000,000 messages with zero errors or lost wakeups. Menu hold now produces zero silent frames and underruns. Cadence and stall suites passed on Windows and Linux.
- 2026-12-23 — 15: closing a duplicated log writer timed out at 8 s before the fix. Afterward the complete 262,841 bytes including a partial final line matched stderr. The optional Windows frame timer passed all seven simulated paths; paired timings were mixed, so it remains opt-in.
- 2026-12-23 — 15: repeated GS color reads returned 31/31/31 instead of 31/7d/c3 on Linux. A delayed Windows submit worker raced the display copy in 12/32 cases before the fix, 0/32 afterward. SPU2 master multiplication produced −61,075 rather than +69,997 for a loud input of 70,000. Regression tests and private race comparisons in progress.
- 2026-12-23 — 15: Linux `av-second` passed 14/14 plus VIF, VU, SPU2 and decode-cache checks. Current GS reads returned 31/7d/c3; forcing the former cache reproduced the stale bytes. F8 released throttle at +34. Windows virtual shutdown exposed an abrupt step to zero without stretching. Retaining the last stereo pair fixed the fade in both modes. Initial playback passed 80 queue/mode combinations, with the original stall counter still active during play.
- 2026-12-23 — 12–13: Windows `wheel-v3` 6/6 CTest on both discs. US `wheel-4v6dtds1`, PAL `wheel-g36va0m1`: neutral at +155 was 84.450/94.421 km/h. Straight and turning runs both produced 64, 127, 0, full brake and release following unplug/reconnect. `pedals-hku75jix` and `pedals-4c8g9f0o` passed virtual and digital comparisons.
- 2026-12-23 — 15: Windows `av-win-second` 12/12 after the fade correction. VIF one-row fill matched 60,000 vectors with SSE4.1 and another 60,000 without; 7e cost 27–35 vs 313–454 ns/call. No consistent gain in the other forms, retained their old paths. BAL/JR previously fell back to the interpreter; compiled local return and full rollback passed. Compared 4,000,256 exact products and 302 emitter cases. Reproduced a field-history mismatch at a 6×4 → 4×6 switch (20202020 vs 30303030).
- 2026-12-23 — 12: Windows US `live-restore-z_w5spip` and PAL `live-restore-icarxkgu` both restored +22 via F8 at +56. Demand fell from 127 at +23 to 0 at +34, with no second Cross event.
- 2026-12-23 — 15: [CI bb6ee23](https://github.com/PipeKnight/auto-modellista/actions/runs/51221973916) Windows 47/47, Linux and Apple Silicon 46/46, including the Finder app. Newer Linux `vector-first` passed 15/15, compiled VU0 rollback and software mipmaps. US `wheel-5k1ez58h` matched the earlier three routes, with live voice counters.
- 2026-12-23 — 15: Windows `fifo-new-adx0g3o4` vs `fifo-control-4gktkhpg`: all three color and seven depth read results identical with separate and combined copies on RTX 4070 Vulkan and a submit worker. Intel UHD 770 passed hardware mipmaps. Triangle bounds checked against 21,964,655 covered and 170,210,283 outside samples. Field storage passed 8,192 transitions and 64 queue layouts.
- 2026-12-23 — 14: PAL `usb-69a30bwh` blocked the startup sweep, then sent 9,181 idle commands. The HUD shows motion, but the fixed speed probe reads near zero. Recheck the cold-boot player pointer before accepting these measurements.
- 2026-12-23 — 15: `av-v2` Windows Vulkan passed 24/24 exact race frame comparisons and all tracked words and cycles. US RTX 1× `wf946pnl` and UHD 770 2× `9k59uey_`: 224 → 90 submits, 131 → 120 batches. PAL RTX 1× `yf0x3vu7`: 90 submits and 90 batches in both. No base-mip sprite cuts to optimize. Real RTX asynchronous readback matched all 96 pictures at 1×, 3× and 4×, including 32 compact pictures.
- 2026-12-23 — 15: US `diagnostics-hrbn9b6v` passed F9 screenshot, replay state, card, log and 104 frame timings. All 84,000 stereo frames matched `wheel-v3` at 0 dB. At −6 dB the peaks were −30,667/+29,852 with 17 unchanged voice windows and 144,145 checked channel samples.
- 2026-12-23 — 10: Windows US `ijtvgnnd` passed repair. PAL `bce1ip2j` stopped at the same frame but two cycles later after repair. Fixed the private replay clock and included it in the warmup identity. Rechecking both discs with exact cycle equality.
- 2026-12-23 — 14: PAL `usb-_6xvxf68` and `usb-vpkqu9hm` show `player_work[0]` moving from 00505620 to 005056e0, both linked to pad 004ea320. At +17c both give 132.315, 156.655 and 95.126 km/h on frames 5040/5120/5200. Added indirect tracking for cold starts.
- 2026-12-23 — 15: PAL `diagnostics-y1advsd9` passed F9 and 104 timing rows. Default PCM identical over 84,000 stereo frames; −6 dB peaks −23,228/+23,372, 17 voice windows and 142,474 checked samples.
- 2026-12-23 — 16: `am-auto-scale` passed 50/60 Hz and interruption cases. Vulkan `am-scale-switch` passed 2→1→3→4→2→1 with exact VRAM, CLUT, earlier depth ticket and SDL readback sizes on RTX 4070 and UHD 770. First downshift 12.840/5.627 ms. RTX also passed startup and live allocation/shader fault tests.
- 2026-12-23 — 15: [CI bdd64fb](https://github.com/PipeKnight/auto-modellista/actions/runs/51224062580) passed on Windows, Linux and macOS arm64, including installation, offline compiler and Finder checks.
- 2026-12-23 — 16: Windows PAL `jbmuaokn` WebGPU and `srbbxhvd` SDL preserved 2× and the profile on rejection, applied 3× once on resume, reloaded 3× and launched Low Spec at 1×. Threaded SDL saved frame 5042 at 2×, loaded at 3× and stopped at 5100. Intel UHD 770 `w5oo0vg6` dropped once to 1× in 33.006 ms without changing the saved 4×. Linux US `zgy1d_op` passed SDL on llvmpipe, plus 3/3 controls and the scale-switch test.
- 2026-12-23 — 14: Windows PAL `usb-ukqrp6yk`, US `usb-xmj2czij` passed cold-start wheel checks. Both suppressed 1,251 startup packets. US speed 102.376 → 123.521 → 50.942 km/h, 120 non-idle commands at frames 4712–4838. PAL 132.315 → 156.655 → 95.126, eight +25 packets at 5127–5137. Testing mirrored steering separately.
- 2026-12-23 — 16: 24 scale/preset combinations and six invalid inputs passed. Windows `window-qa-0aevs8bb` 6/6 CTest, D3D12 startup retries, explicit and late failures passed. A real missing shader entry point on Vulkan triggered validation at boot and live; the 1× fallback and retained 2× both passed exact state checks, then a clean launch used 2×. The pinned native library aborts on `Internal`; use its supported Validation and OutOfMemory scopes.
- 2026-12-23 — 14: mirrored US `usb-knaqffvp` vs `usb-xmj2czij` first changed at tick 78284, 196 ticks after steering. 159 differences at 8,756 common ticks, none before steering. PAL `usb-cyk8e9m0` vs `usb-ukqrp6yk` matched all 9,182 ticks. Physical effects remain unverified.
- 2026-12-23 — 16: Linux US `ci8v6c4i` passed the real shader validation failure, simulated allocation failure, relaunch, F10 and threaded cross-scale quick save/load on SDL. [Three-platform CI for 19b088f](https://github.com/PipeKnight/auto-modellista/actions/runs/51226676240) started.
- 2026-12-23 — 17: US `track-smtz5zil` confirmed three laps. Holding Cross alone stopped at the outside wall of turn one. Logged a rival's trajectory for generating controller inputs privately; verify the resulting input recording on a stock runner.
- 2026-12-23 — 16: [19b088f passed all three platforms](https://github.com/PipeKnight/auto-modellista/actions/runs/51226676240). US `scale-window-18tyk_zi` passed WebGPU fallback, rollback, persistence and Low Spec. Threaded 2× → 3× took 242.282 ms, F8 restored frame 4792 and the run reached 4850. Installed EXE `tyihq6vn` rejected 0/5/2x with status 2. Low Spec alone, with Auto and with manual 4× started at 1×/2×/4×, respectively, kept the worker limits and preserved settings and quick states.
- 2026-12-23 — 17: `pilot-g2e1u2c4` covered the first 1,442 m of the 5,870 m reference line using only pad input. F5 at 4840 in `spu-save-15s77ea_` vs `spu-load-c6ysqxny`: matching frame 4920 and 24,184,754,176 cycles, but the first of 64,000 stereo samples changed. The previous reverb sample lived in a function static outside the save.
- 2026-12-23 — 10: fixed-clock PAL `q4imp0e5` matched 2250 frames / 11,392,460,989 cycles including repaired run, four verified cache files.
- 2026-12-23 — 17: [quick audio](VALIDATION.md#race-audio-and-quick-saves) failed at stereo sample 0 on both prior builds. Retained both reverb histories in state v11. Windows US/PAL and Linux US now match every sample, RGB and cycles. Windows raw recordings are identical to the earlier uninterrupted runs. Linux 7/7 audio tests passed.
- 2026-12-23 — 17: grid vs idle, two 920-frame US runs: four countdown clips, six seconds of music, common start effect and five throttle-dependent voices checked against the chip output and disc.
