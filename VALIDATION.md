# Desktop validation · 2026-12-22

## Local disc

USA SLUS-20642, `VER = 1.02`, NTSC, PCSX2 ID `6D76177B`. The boot ELF matches
the Ally reference. The translator found 519,615 instructions, 8,259 functions
and 41,741 entries, in 130 units. The same inspector rejected a Sega Rally
2006 image. All generated code, captures, state files, ISO and saves stay local.

## Windows x64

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

## Open checks

Test a PAL disc, full race completion, audio timing, persistent career saves
and reload, HUD edges and mirrors in motion, physical controller behavior
and long-run performance. A compiled synthetic runner is a build check,
not evidence of a particular disc working. No release packages or launcher
listing have been submitted; RecompLauncher acceptance is pending.
