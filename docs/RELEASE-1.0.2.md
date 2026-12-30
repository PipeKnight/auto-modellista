**If the first setup on Windows stops at the build tools, try this version.** If your game already runs, you can stay with 1.0.1.

### What it is

Auto Modellista (Capcom, 2002) for PlayStation 2, compiled on your computer from your own disc. It needs your own disc image as `.iso`: **USA (SLUS-20642)** or **Europe (SLES-51191)**. A `.zip` with one such image works too. No game files or BIOS are included.

### New since 1.0.1

- **Windows: the first setup works with the EXE from your browser.** Windows marks files that a browser saved. With such an EXE, versions 0.1.4 to 1.0.1 could stop at the build tools with a message about a "network location" in `launcher.log`. You do not need to unblock the file. A game that is already set up was not affected.
- **A virus scanner no longer ends the setup** when it holds the new build tools for a moment. The setup waits up to ten seconds for it.
- **Windows: nothing goes on unseen.** If only the program itself is ended, for example in the Task Manager, the setup or the game behind it now ends too. A save that the game is writing at that moment can be lost.
- **Windows: a second start tells you why it ends:** the game or its setup is already running. Before, it only said that a file was in use.

The game itself has not changed. The new things in [1.0.1](https://github.com/PipeKnight/auto-modellista/releases/tag/v1.0.1) and [1.0.0](https://github.com/PipeKnight/auto-modellista/releases/tag/v1.0.0) are part of this version too.

**Coming from an earlier version?** Install the new version over the old one, or start it with the same data folder and the same disc image, and choose **Prepare / repair** once. Your memory cards, quick saves and settings stay.

### Start here

- **Windows x64:** [Download the portable EXE](https://github.com/PipeKnight/auto-modellista/releases/download/v1.0.2/AutoModellista.exe) and run it from a folder you can write to, or use the [installer](https://github.com/PipeKnight/auto-modellista/releases/download/v1.0.2/AutoModellista-Setup.exe). Choose the disc and **Prepare / repair**, then **Play**. The [Easy Setup ZIP](https://github.com/PipeKnight/auto-modellista/releases/download/v1.0.2/AutoModellista-v1.0.2-Windows-x64.zip) contains the same EXE and the RecompLauncher profile.
- **Linux x64:** run the [AppImage](https://github.com/PipeKnight/auto-modellista/releases/download/v1.0.2/AutoModellista-v1.0.2-Linux-x64.AppImage), or extract the [tarball](https://github.com/PipeKnight/auto-modellista/releases/download/v1.0.2/AutoModellista-v1.0.2-Linux-x64.tar.gz) and run `AutoModellista/AppRun`.
- **Apple Silicon, macOS 15+:** open the [DMG](https://github.com/PipeKnight/auto-modellista/releases/download/v1.0.2/AutoModellista-v1.0.2-macOS-arm64.dmg) and copy Auto Modellista to Applications. The [ZIP](https://github.com/PipeKnight/auto-modellista/releases/download/v1.0.2/AutoModellista-v1.0.2-macOS-arm64.zip) contains the same app and the RecompLauncher profile. The app is ad-hoc signed.

You need a graphics card with Direct3D 12 or Vulkan, on a Mac with Metal. Windows downloads its build tools on first use. Linux and macOS need [build tools](https://github.com/PipeKnight/auto-modellista/blob/v1.0.2/README.md#desktop-packages) that you install yourself. Setup compiles the game on your computer and prepares the first race. On a busy computer that took me about 13 minutes per disc. Keep the disc image available for play.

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

F5 makes a quick save and F8 loads it. F10 opens the picture menu with resolution, screen format and filters, F11 switches to full screen. For analog triggers, launch with `--controller-layout racing-triggers`: right trigger for the accelerator, left trigger for the brake. For a wheel use `--controller-layout wheel` and press F6 to calibrate it. Its motor stays off unless you switch it on.

### What I tested

**With the start program of this version, on Windows 11,** and with made-up tools instead of the downloads: an EXE with the mark of a browser, the EXE ended by force during the setup and during the game, an editor that stays open after the game, a second start, and a held folder of tools.

**With the finished files of this version, on Linux:**

- **A first setup** in an empty folder with the American disc, and a start of the game after it.
- **An update from 1.0.1** with both discs. My first try was cut off in the middle, the second one finished. The memory cards, quick saves and settings were unchanged, and the game started.
- **The Windows EXE** in Wine: it unpacks its tools, and the installer puts the new version over the old one.

**With 1.0.1, whose game is the same,** by programs that press the buttons, on Linux with one NVIDIA card:

- **A race over three laps in Suzuka** with the American disc, up to the results and the replay: every picture I took and the whole sound are the same as in 1.0.0.
- **Save and load:** a quick save on the results screen, loaded after a restart. Garage Life on a new memory card: a car bought, saved, and still there after a restart.
- **Settings:** one start with every choice of every setting that RecompLauncher offers, with both discs.
- **A setup that was closed too early** goes on at the next start, also on a Windows machine at GitHub with a disc without a game.

**With earlier versions:** a computer without a graphics card (simulated), and a race start, 50 and 60 Hz and 480p with the European disc.

### Known limits

- Not tested with a disc: a real Windows PC with this version, and a Mac. Not tested by hand: real controllers and wheels, and the force of a wheel's motor.
- **A real Steam Deck and AMD cards are untested.** If it does not work for you there, please send me the newest log.
- A course or mode I have not prepared can stutter on first use while something new is compiled.
- If the game stops on Windows with `Parent device is lost`, start it once with [this setting](https://github.com/PipeKnight/auto-modellista/blob/v1.0.2/README.md#run-from-source), which shows the picture in another way.
- Opponents drive slightly different lines than in PCSX2.

If something is wrong, please [open an issue](https://github.com/PipeKnight/auto-modellista/issues) with your system, your graphics card and the newest log. Please do not post disc data.

The icon is the game's official cover art. It belongs to its owners and is not covered by the MIT licence.

I use AI coding tools to help implement and test the port.

[Setup and controls](https://github.com/PipeKnight/auto-modellista/blob/v1.0.2/README.md) · [Tested routes](https://github.com/PipeKnight/auto-modellista/blob/v1.0.2/VALIDATION.md) · [Checks and limitations](https://github.com/PipeKnight/auto-modellista/blob/v1.0.2/ACCEPTANCE.md)
