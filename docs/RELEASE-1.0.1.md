**If the setup or the start of Auto Modellista fails every time for you, try this version.** If your game already runs, you can stay with 1.0.0, unless the slow starts on Linux below sound familiar.

### What it is

Auto Modellista (Capcom, 2002) for PlayStation 2, compiled on your computer from your own disc. It needs your own disc image as `.iso`: **USA (SLUS-20642)** or **Europe (SLES-51191)**. A `.zip` with one such image works too. No game files or BIOS are included.

### New since 1.0.0

- **A setup that was closed too early no longer blocks the game.** If you closed the setup, or the computer went off, while a downloaded library was being unpacked, every later start failed, on Windows and on Linux. The setup now notices a half unpacked library and fetches it again. Your disc, saves and settings stay.
- **"[WinError 50] The request is not supported" on Windows.** The setup or the game could stop with this message (or with WinError 6) when the program that starts it leaves an unusable input behind. A player reported it for two of my other ports. I found the same weak spot here before anybody ran into it.
- **The game starts without a usable sound driver.** Without one it closed at once. Now it runs without sound.
- **You can see that the setup is working.** In RecompLauncher the bar stood at 10 percent for a long time. It now counts the megabytes of the downloads, the steps of the compilation and the pictures of the first race.
- **Setup on small computers:** it started six compilers at once on every computer. Now it is one for each processor thread, and fewer when memory is short.
- **Slow starts on Linux:** with an NVIDIA card that other programs used too, a start could stay very slow until the game was started again. The game now notices this and sends its data to the card another way.
- **Full screen on Linux without a window manager:** the window kept its small size, and most of the picture was cut off. It now fills the display.

Nothing else has changed. The new things in [1.0.0](https://github.com/PipeKnight/auto-modellista/releases/tag/v1.0.0) are part of this version too.

**Coming from an earlier version?** Install the new version over the old one, or start it with the same data folder and the same disc image, and choose **Prepare / repair** once. Your memory cards, quick saves and settings stay.

### Start here

- **Windows x64:** [Download the portable EXE](https://github.com/PipeKnight/auto-modellista/releases/download/v1.0.1/AutoModellista.exe) and run it from a folder you can write to, or use the [installer](https://github.com/PipeKnight/auto-modellista/releases/download/v1.0.1/AutoModellista-Setup.exe). Choose the disc and **Prepare / repair**, then **Play**. The [Easy Setup ZIP](https://github.com/PipeKnight/auto-modellista/releases/download/v1.0.1/AutoModellista-v1.0.1-Windows-x64.zip) contains the same EXE and the RecompLauncher profile.
- **Linux x64:** run the [AppImage](https://github.com/PipeKnight/auto-modellista/releases/download/v1.0.1/AutoModellista-v1.0.1-Linux-x64.AppImage), or extract the [tarball](https://github.com/PipeKnight/auto-modellista/releases/download/v1.0.1/AutoModellista-v1.0.1-Linux-x64.tar.gz) and run `AutoModellista/AppRun`.
- **Apple Silicon, macOS 15+:** open the [DMG](https://github.com/PipeKnight/auto-modellista/releases/download/v1.0.1/AutoModellista-v1.0.1-macOS-arm64.dmg) and copy Auto Modellista to Applications. The [ZIP](https://github.com/PipeKnight/auto-modellista/releases/download/v1.0.1/AutoModellista-v1.0.1-macOS-arm64.zip) contains the same app and the RecompLauncher profile. The app is ad-hoc signed.

You need a graphics card with Direct3D 12 or Vulkan, on a Mac with Metal. Windows downloads its build tools on first use. Linux and macOS need [build tools](https://github.com/PipeKnight/auto-modellista/blob/v1.0.1/README.md#desktop-packages) that you install yourself. Setup compiles the game on your computer and prepares the first race. On a busy computer that took me about 13 minutes per disc. Keep the disc image available for play.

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

**With the finished files of this version**, by programs that press the buttons, on Linux with one NVIDIA card unless I say otherwise:

- **The interrupted setup:** I closed the setup of the published 1.0.0 while it unpacked the graphics library, and the next start failed. With this version over it, the setup finished. The same on a Windows machine at GitHub with a disc without a game; that was a build shortly before the last two fixes.
- **Update over 1.0.0** with the American and the European disc: memory card, keys, quick saves and settings were unchanged afterwards.
- **A race over three laps in Suzuka** with the American disc, up to the results and the replay, at the same time as 1.0.0: every picture I took and the whole sound are the same, and so is the speed. It starts from a quick save of an earlier version.
- **Save and load:** a quick save on the results screen, loaded after a restart. Garage Life on a new memory card: a car bought, saved, and still there after a restart.
- **Settings:** one start with every choice of every setting that RecompLauncher offers, with both discs.
- **No usable sound driver:** both discs start and show their first screens. I could not see at full speed how the game runs without sound, because my test screen is too slow for that.
- **The Windows program** under Wine: it accepts both discs, refuses wrong files and begins the setup. The start with an unusable input was tried on real Windows, in parts and without RecompLauncher.

**Shortly before, with the same change:**

- **Slow starts:** the first pictures of the game are the same with and without the change, at 1x and at 2x, and also when I slow the transfers down on purpose. The game then notices it and changes over.
- **Full screen without a window manager:** seen on a simulated screen.

**With earlier versions:** a computer without a graphics card (simulated), and a race start, 50 and 60 Hz and 480p with the European disc.

The packages for all three systems are built and started on GitHub's machines without a disc.

### Known limits

- Not tested with a disc: a real Windows PC with this version, and a Mac. Not tested by hand: real controllers and wheels, and the force of a wheel's motor.
- **A real Steam Deck and AMD cards are untested.** If it does not work for you there, please send me the newest log.
- A course or mode I have not prepared can stutter on first use while something new is compiled.
- If the game stops on Windows with `Parent device is lost`, start it once with [this setting](https://github.com/PipeKnight/auto-modellista/blob/v1.0.1/README.md#run-from-source), which shows the picture in another way.
- Opponents drive slightly different lines than in PCSX2.

If something is wrong, please [open an issue](https://github.com/PipeKnight/auto-modellista/issues) with your system, your graphics card and the newest log. Please do not post disc data.

The icon is the game's official cover art. It belongs to its owners and is not covered by the MIT licence.

I use AI coding tools to help implement and test the port.

[Setup and controls](https://github.com/PipeKnight/auto-modellista/blob/v1.0.1/README.md) · [Tested routes](https://github.com/PipeKnight/auto-modellista/blob/v1.0.1/VALIDATION.md) · [Checks and limitations](https://github.com/PipeKnight/auto-modellista/blob/v1.0.1/ACCEPTANCE.md)
