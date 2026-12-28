**Happy New Year!** 🎄

This is version 1.0.0 of my independent port of Auto Modellista, one of the New Year releases of all my racing ports. Thank you to everyone who played, sent logs and told me what was broken. Many of the fixes in these games started with your reports.

1.0.0 doesn't mean finished. It's a new starting point, and I'll keep improving the games in the new year. Have a great 2027, and drive carefully, at least outside the game!

### What it is

Auto Modellista (Capcom, 2002) for PlayStation 2, compiled on your computer from your own disc. It needs your own disc image as `.iso`: **USA (SLUS-20642)** or **Europe (SLES-51191)**. A `.zip` with one such image works too. No game files or BIOS are included.

### New since 0.1.4

- **Computers without Direct3D 12 and Vulkan:** the game could crash before it began. It now starts and says over the picture what is missing. It is too slow to play there, because the processor has to draw the picture.
- **"F1: menu and quit"** appears for five seconds at the start. In full screen nothing said how to leave the game.
- **RecompLauncher** now opens the game directly.
- **The game has its own icon** on Windows, Linux and macOS.

**Coming from an earlier version?** Install the new version over the old one, or start it with the same data folder and the same disc image, and choose **Prepare / repair** once. Your memory cards, quick saves and settings stay.

### Start here

- **Windows x64:** [Download the portable EXE](https://github.com/PipeKnight/auto-modellista/releases/download/v1.0.0/AutoModellista.exe) and run it from a folder you can write to, or use the [installer](https://github.com/PipeKnight/auto-modellista/releases/download/v1.0.0/AutoModellista-Setup.exe). Choose the disc and **Prepare / repair**, then **Play**. The [Easy Setup ZIP](https://github.com/PipeKnight/auto-modellista/releases/download/v1.0.0/AutoModellista-v1.0.0-Windows-x64.zip) contains the same EXE and the RecompLauncher profile.
- **Linux x64:** run the [AppImage](https://github.com/PipeKnight/auto-modellista/releases/download/v1.0.0/AutoModellista-v1.0.0-Linux-x64.AppImage), or extract the [tarball](https://github.com/PipeKnight/auto-modellista/releases/download/v1.0.0/AutoModellista-v1.0.0-Linux-x64.tar.gz) and run `AutoModellista/AppRun`.
- **Apple Silicon, macOS 15+:** open the [DMG](https://github.com/PipeKnight/auto-modellista/releases/download/v1.0.0/AutoModellista-v1.0.0-macOS-arm64.dmg) and copy Auto Modellista to Applications. The [ZIP](https://github.com/PipeKnight/auto-modellista/releases/download/v1.0.0/AutoModellista-v1.0.0-macOS-arm64.zip) contains the same app and the RecompLauncher profile. The app is ad-hoc signed.

You need a graphics card with Direct3D 12 or Vulkan, on a Mac with Metal. Windows downloads its build tools on first use. Linux and macOS need [build tools](https://github.com/PipeKnight/auto-modellista/blob/v1.0.0/README.md#desktop-packages) that you install yourself. Setup compiles the game on your computer and prepares the first race. On a busy computer that took me about 13 minutes per disc. Keep the disc image available for play.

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

- **Update:** 1.0.0 installed over 0.1.4 on Linux, with the American and the European disc. Memory cards, keys and quick saves were unchanged afterwards, and quick saves made with 0.1.4 load.
- **Settings:** on Linux I started the game once with every choice of every setting that RecompLauncher offers, with both discs.
- **A computer without a graphics card:** simulated on Linux. The game starts, and the note goes away after some seconds.
- **The new hint:** seen with both discs on an NVIDIA card. It covers no text of the first screens.
- **Racing, with earlier versions of this port:** a race over three laps in Suzuka with results and replay, and Garage Life saved and loaded with the American disc. A race start, 50 and 60 Hz and 480p with the European disc.

The packages for all three systems are built and started on GitHub's machines without a disc.

### Known limits

- Not tested with a disc: a Mac. Not tested by hand: real controllers and wheels, and the force of a wheel's motor.
- **A real Steam Deck and AMD cards are untested.** If it does not work for you there, please send me the newest log.
- A course or mode I have not prepared can stutter on first use while something new is compiled.
- If the game stops on Windows with `Parent device is lost`, start it once with [this setting](https://github.com/PipeKnight/auto-modellista/blob/v1.0.0/README.md#run-from-source), which shows the picture in another way.
- Opponents drive slightly different lines than in PCSX2.

If something is wrong, please [open an issue](https://github.com/PipeKnight/auto-modellista/issues) with your system, your graphics card and the newest log. Please do not post disc data.

The icon is the game's official cover art. It belongs to its owners and is not covered by the MIT licence.

I use AI coding tools to help implement and test the port.

[Setup and controls](https://github.com/PipeKnight/auto-modellista/blob/v1.0.0/README.md) · [Tested routes](https://github.com/PipeKnight/auto-modellista/blob/v1.0.0/VALIDATION.md) · [Checks and limitations](https://github.com/PipeKnight/auto-modellista/blob/v1.0.0/ACCEPTANCE.md)
