This version runs on **a new engine** and **prepares the game for every course** during the setup. A setup page for steering wheels is new. If your game runs well, you can stay with 1.0.2.

### What it is

Auto Modellista (Capcom, 2002) for PlayStation 2, compiled on your computer from your own disc. It needs your own disc image as `.iso`: **USA (SLUS-20642)** or **Europe (SLES-51191)**. A `.zip` with one such image works too. No game files or BIOS are included.

### New since 1.0.2

- **A new engine:** the game now runs on [ps2nr](https://github.com/PipeKnight/ps2nr), which all my PlayStation 2 ports will share. Improvements reach this game faster that way. It needs about as much processor time as before.
- **Less stutter on courses you have not driven yet:** the setup now prepares all 341 programs that the game gives to the console's vector unit, not only the 130 of the first race. Before, the others were compiled while you played.
- **A slow or sleeping disk does not stop the game as easily:** the disc image is read beside the game. The first look at a new place can still wait for the disk.
- **The sound is closer to the console.** The echo is about half as loud as in 1.0.2, where it was too loud, and the very highest tones are a little softer. Very loud moments are no longer cut off.
- **A page for your steering wheel:** start with the wheel layout and press F6. The page asks for left, right, accelerator, brake and the buttons one after the other. It shows what arrives, and it goes on even if a pedal trembles or a lever stays in gear.
- **Quick saves keep the end of the echo,** so the sound goes on unchanged after loading.
- **Windows: a save waits up to five seconds** when a virus scanner holds the file. A memory card file that is read-only is reported at once.

The new things in [1.0.2](https://github.com/PipeKnight/auto-modellista/releases/tag/v1.0.2), [1.0.1](https://github.com/PipeKnight/auto-modellista/releases/tag/v1.0.1) and [1.0.0](https://github.com/PipeKnight/auto-modellista/releases/tag/v1.0.0) are part of this version too.

### If you update

- **Install the new version over the old one,** or start it with the same data folder and the same disc image, and choose **Prepare / repair** once. That takes longer than before, because more is prepared.
- **Your memory cards, quick saves, settings and wheel calibration stay,** and older quick saves still load.
- **Before you update, also save in the game itself.** If you go back to an older version, it can read your memory card, but not the quick saves of the new version.

### Start here

- **Windows x64:** [Download the portable EXE](https://github.com/PipeKnight/auto-modellista/releases/download/v1.1.0/AutoModellista.exe) and run it from a folder you can write to, or use the [installer](https://github.com/PipeKnight/auto-modellista/releases/download/v1.1.0/AutoModellista-Setup.exe). Choose the disc and **Prepare / repair**, then **Play**. The [Easy Setup ZIP](https://github.com/PipeKnight/auto-modellista/releases/download/v1.1.0/AutoModellista-v1.1.0-Windows-x64.zip) contains the same EXE and the RecompLauncher profile.
- **Linux x64:** run the [AppImage](https://github.com/PipeKnight/auto-modellista/releases/download/v1.1.0/AutoModellista-v1.1.0-Linux-x64.AppImage), or extract the [tarball](https://github.com/PipeKnight/auto-modellista/releases/download/v1.1.0/AutoModellista-v1.1.0-Linux-x64.tar.gz) and run `AutoModellista/AppRun`.
- **Apple Silicon, macOS 15+:** open the [DMG](https://github.com/PipeKnight/auto-modellista/releases/download/v1.1.0/AutoModellista-v1.1.0-macOS-arm64.dmg) and copy Auto Modellista to Applications. The [ZIP](https://github.com/PipeKnight/auto-modellista/releases/download/v1.1.0/AutoModellista-v1.1.0-macOS-arm64.zip) contains the same app and the RecompLauncher profile. The app is ad-hoc signed.

You need a graphics card with Direct3D 12 or Vulkan, on a Mac with Metal. Windows downloads its build tools on first use. Linux and macOS need [build tools](https://github.com/PipeKnight/auto-modellista/blob/v1.1.0/README.md#desktop-packages) that you install yourself. Setup compiles the game on your computer, plays the start of the first race unseen and prepares everything for the other courses. This can take a while, longer on a slow computer. Keep the disc image available for play.

### Controls

| | Keyboard | Controller |
| --- | --- | --- |
| Accelerate | W | Cross |
| Brake | S | Square |
| Steer | A and D | left stick |
| Handbrake | Space | Circle |
| Change the view | C | R2 |
| Pause | Escape | Start |
| Move through the menus, choose | arrow keys, Enter | D-pad, Cross |
| Quick menu | F1 | Select and Start together |

F5 makes a quick save and F8 loads it. F10 opens the picture menu with resolution, screen format and filters, F11 switches to full screen. For analog triggers, launch with `--controller-layout racing-triggers`: right trigger for the accelerator, left trigger for the brake. For a wheel use `--controller-layout wheel` and press F6 to set it up. Its motor stays off unless you switch it on.

### What I tested

I test with programs that press the buttons, on Linux.

**With the finished files and both discs,** mostly on a server without a graphics card:

- **The update** in the folder of an older installation: the whole setup finished, and all memory cards, quick saves and settings were unchanged.
- **The start** in a window: an old quick save loaded with F8, and the quick menu opened and closed with F1.
- **Two drives** from the start of the game into a race: none of the prepared programs was missing.
- **The setup on Windows,** on a machine at GitHub with a disc without a game: it finished from an empty folder, and after I had closed it at eight different moments. The program came from the same source, in a build of its own.
- **On an NVIDIA card** the American disc played the same race at 1x and 2x, with the right picture.
- **The disc image read beside the game:** the same pictures, the same sound and the same timing as without it.

**With the new engine shortly before, compared with 1.0.2, on Linux with an NVIDIA card:**

- **Pictures** at five places of a race, at 1x, 2x and 4x: no difference that you see. 0.09 to 0.20 % of the points differ clearly, at edges.
- **Sound** at the same five places: nothing missing, and nothing cut off any more.
- **Speed** in a race on two and on eight slow processor cores: level.
- **Prepared programs,** American disc: a race from the start of the game, and a drive of nine minutes from a saved race. None was missing.
- **Going back:** 1.0.2 reads the memory card and the career that the new version saved.

### Known limits

- I have not tested this version by hand. Not tested with a disc: a real Windows PC and a Mac. Not tested: real controllers and wheels, and the force of a wheel's motor.
- **A real Steam Deck, AMD and Intel graphics cards are untested.** If it does not work for you there, please send me the newest log.
- The picture can still stop for a moment, for example when the graphics card sees an effect for the first time.
- If the game stops on Windows with `Parent device is lost`, start it once with [this setting](https://github.com/PipeKnight/auto-modellista/blob/v1.1.0/README.md#run-from-source), which shows the picture in another way.
- Opponents drive slightly different lines than in PCSX2.

If something is wrong, please [open an issue](https://github.com/PipeKnight/auto-modellista/issues) with your system, your graphics card and the newest log. Please do not post disc data.

The icon is the game's official cover art. It belongs to its owners and is not covered by the MIT licence.

I use AI coding tools to help implement and test the port.

[Setup and controls](https://github.com/PipeKnight/auto-modellista/blob/v1.1.0/README.md) · [Tested routes](https://github.com/PipeKnight/auto-modellista/blob/v1.1.0/VALIDATION.md) · [Checks and limitations](https://github.com/PipeKnight/auto-modellista/blob/v1.1.0/ACCEPTANCE.md)
