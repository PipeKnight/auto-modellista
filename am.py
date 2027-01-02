#!/usr/bin/env python3
"""Build and run Auto Modellista locally on one of the three desktop hosts."""
import argparse
import hashlib
import os
from pathlib import Path
import platform
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile
import zlib

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "scripts"))  # also works with embedded Windows Python
import disc
import modules
import warmup
import ps2nr_sdk

HOST = platform.system().lower()
# The largest compiler process of a setup took 284 MB.
COMPILER_MEMORY = 512 << 20
DOWNLOADS = {"wgpu": (0.11, "Downloading the graphics library"),
             "sdl2": (0.12, "Downloading the library for windows, sound and controllers"),
             "dxc": (0.13, "Downloading the shader compiler for Direct3D 12")}
LOCAL = ROOT / "local" / HOST
MAC_APP = HOST == "darwin" and ROOT.parent.name == "Resources" and ROOT.parent.parent.name == "Contents"
if MAC_APP:
    LOCAL = Path(os.environ["AM_WORK_DIR"]).resolve()
EXE = ".exe" if HOST == "windows" else ""
US = "SLUS_206.42"
PAL = "SLES_511.91"
US_LAYOUT = "62d6380687050d425b0e3d5e58a2c54ec23909ef9ed8be816428edc7d1036c80"
PAL_LAYOUT = "73a89cdd8d555a7fd3a22d3dd86d79783439cd8356b71e87481c3a30a72c1525"
CHECKS = ["ps2padtest", "ps2wheelpagetest", "ps2savetest", "ps2viftest", "ps2spu2core0test",
          "ps2displaylinestest", "ps2discinputtest", "ps2decodecachetest",
          "ps2spustoppedtest", "ps2spu2summarytest", "ps2vuregtest", "ps2vuroundtest",
          "ps2aspecttest", "ps2enhancedsettingstest", "ps2enhancedmenutest", "ps2uploadtest",
          "ps2frameclocktest", "ps2startsdltest", "ps2discbesidetest"]
BUILD_SUFFIX = "-" + ps2nr_sdk.REV[:12]


def source_image(path):
    source = path.resolve(strict=True)
    if source.suffix.lower() != ".zip":
        return source
    try:
        return import_zip(source)
    except (zipfile.BadZipFile, NotImplementedError, EOFError, zlib.error, RuntimeError) as error:
        raise ValueError(f"Cannot read the disc ZIP: {error}") from error


def import_zip(source):
    with zipfile.ZipFile(source) as archive:
        images = [f for f in archive.infolist() if f.filename.lower().endswith(".iso")]
        if len(images) != 1 or not 0 < images[0].file_size <= (9 << 30):
            raise ValueError("Expected one PS2 ISO in the ZIP")
        entry = images[0]
        if entry.flag_bits & 1:
            raise ValueError("Extract the encrypted ISO locally before selecting it")
        cache = (LOCAL if MAC_APP else ROOT / "local") / "images"
        cache.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=cache) as tmp:
            image = Path(tmp) / "disc.iso"
            digest = hashlib.sha256()
            with archive.open(entry) as src, image.open("xb") as dst:
                while chunk := src.read(1 << 20):
                    digest.update(chunk)
                    dst.write(chunk)
            if image.stat().st_size != entry.file_size:
                raise ValueError("Incomplete ISO in ZIP")
            identify(image)
            target = cache / (digest.hexdigest() + ".iso")
            if not target.is_file() or warmup.sha256(target) != digest.hexdigest():
                image.replace(target)
            return target


def validate_program(elf):
    if len(elf) < 52 or elf[:7] != b"\x7fELF\x01\x01\x01" or struct.unpack_from("<HHI", elf, 16) != (2, 8, 1):
        raise ValueError("Not a 32-bit little-endian PS2 executable")
    entry, ph, sh = struct.unpack_from("<III", elf, 24)
    header, stride, count, sh_size, sections = struct.unpack_from("<5H", elf, 40)
    if (header != 52 or stride != 32 or not 1 <= count <= 1024 or ph < 52 or ph + count * stride > len(elf)
            or (sections and (sh_size != 40 or sh < 52 or sh + sh_size * sections > len(elf)))):
        raise ValueError("Invalid ELF header table")
    executable = False
    for pos in range(ph, ph + stride * count, stride):
        kind, offset, addr, _, size, memory, flags, _ = struct.unpack_from("<8I", elf, pos)
        if kind != 1:
            continue
        if size > memory or offset + size > len(elf) or addr + memory > 32 << 20:
            raise ValueError("Invalid ELF load segment")
        if flags & 1 and addr <= entry and entry + 4 <= addr + size:
            executable = True
    if not executable or entry % 4:
        raise ValueError("No executable code at the PS2 entry point")


def validate_archives(image, files):
    # The regional AFS01 name varies. Validate the actual index, including
    # unused slots, without reading hundreds of MB of payloads at startup.
    archives = {name: f for name, f in files.items() if re.fullmatch(r"AFS\d\d[^/]*\.AFS", name)}
    if not {"AFS00", "AFS01", "AFS02"} <= {name[:5] for name in archives}:
        raise ValueError("Missing Auto Modellista AFS archives")
    for name, (_, _, lba, size) in archives.items():
        if size < 16:
            raise ValueError(f"Truncated {name}")
        magic, count = struct.unpack("<4sI", disc.read_at(image, lba, 0, 8))
        end = 8 + count * 8
        if magic != b"AFS\0" or not 1 <= count <= 65536 or end > size:
            raise ValueError(f"Invalid AFS index: {name}")
        entries = disc.read_at(image, lba, 8, count * 8)
        populated = False
        for offset, length in struct.iter_unpack("<II", entries):
            if length:
                if offset < end or offset + length > size:
                    raise ValueError(f"Invalid AFS extent: {name}")
                populated = True
        if not populated:
            raise ValueError(f"Empty AFS archive: {name}")


def identify(iso):
    try:
        image = disc.Image(str(iso))
    except SystemExit as error:
        raise ValueError(str(error)) from error
    try:
        if image.size % disc.SECTOR or not 17 <= image.layers[0].sectors <= image.size // disc.SECTOR:
            raise ValueError("Truncated or invalid ISO volume")
        files = {}
        for entry in image.files():
            name = entry[0].upper()
            if name in files:
                raise ValueError(f"Duplicate disc path: {name}")
            if entry[2] * disc.SECTOR + entry[3] > image.size:
                raise ValueError(f"Truncated disc file: {name}")
            files[name] = entry

        def read(name, limit):
            entry = files.get(name)
            if not entry or not 0 < entry[3] <= limit:
                raise ValueError(f"Missing, invalid or truncated {name}")
            return disc.read_at(image, entry[2], 0, entry[3])

        cnf = read("SYSTEM.CNF", 65536).decode("utf-8-sig", "replace")
        boots = [line.strip() for line in cnf.splitlines() if re.match(r"(?i)^\s*BOOT2?\b", line)]
        boot = re.fullmatch(r"(?i)BOOT2\s*=\s*cdrom0:[\\/]*([^;\s]+)(?:;1)?", boots[0]) if len(boots) == 1 else None
        if not boot or boot[1].upper() not in (US, PAL):
            raise ValueError("Expected Auto Modellista USA or Europe; unrecognized boot file or custom loader")
        serial = boot[1].upper()
        elf = read(serial, 32 << 20)
        validate_program(elf)
        validate_archives(image, files)
        return serial, elf
    except (SystemExit, struct.error) as error:
        raise ValueError(f"Damaged ISO: {error}") from error
    finally:
        image.file.close()


def program_modules(iso):
    image = disc.Image(str(iso))
    try:
        return modules.find(image, {entry[0].upper(): entry for entry in image.files()})
    finally:
        image.file.close()


def layout(serial, elf):
    # Unknown revisions can still build, without writes at known-revision addresses.
    if serial == US and hashlib.sha256(elf).hexdigest() == US_LAYOUT:
        return "us"
    if serial == PAL and hashlib.sha256(elf).hexdigest() == PAL_LAYOUT:
        return "pal"
    return "generic"


def run(*cmd, **kwargs):
    # A launcher without a console can leave an unusable number as our standard input. Windows then refuses every
    # start that redirects its output (WinError 50 or 6), so nothing here may inherit it.
    subprocess.run([str(x) for x in cmd], cwd=ROOT, check=True, stdin=subprocess.DEVNULL, **kwargs)


def available_memory():
    """Bytes a new program can use now, or None where the system does not say."""
    try:
        if HOST == "windows":
            import ctypes
            status = (ctypes.c_ulonglong * 8)()  # MEMORYSTATUSEX: length and load in the first, free physical memory in the third
            status[0] = ctypes.sizeof(status)
            return status[2] if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)) else None
        if HOST == "linux":
            text = Path("/proc/meminfo").read_text(encoding="ascii")
            return int(re.search(r"^MemAvailable:\s*(\d+) kB", text, re.M)[1]) << 10
        return os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") // 2
    except (OSError, TypeError, ValueError, AttributeError):
        return None


def compile_jobs():
    """One compiler per processor thread, as far as the free memory allows. AM_JOBS overrides it."""
    if os.getenv("AM_JOBS"):
        return os.environ["AM_JOBS"]
    threads = len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else os.cpu_count() or 1
    free = available_memory()
    return str(max(1, min(threads, free // COMPILER_MEMORY if free else 6)))


def run_steps(cmd, first, last, text):
    """Run Ninja and pass its step numbers on as progress between FIRST and LAST."""
    if not warmup.reporting():
        return run(*cmd)
    cmd = [str(x) for x in cmd]
    shown = None
    with subprocess.Popen(cmd, cwd=ROOT, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as proc:
        for raw in proc.stdout:
            line = raw.decode("utf-8", "replace").rstrip()
            sys.stdout.buffer.write(raw)  # may hold a path the console cannot spell
            sys.stdout.flush()
            step = re.match(r"\[(\d+)/(\d+)\] ", line)
            if step and (at := int(step[1]) * 100 // int(step[2])) != shown:
                shown = at
                warmup.progress(first + (last - first) * at / 100, f"{text}, step {step[1]} of {step[2]}")
        code = proc.wait()
    if code:
        raise subprocess.CalledProcessError(code, cmd)


def fetch(cmd, env, folder, at, text):
    """Run a download script and say how much has arrived."""
    if not warmup.reporting():
        return run(*cmd, env=env)
    cmd = [str(x) for x in cmd]
    warmup.progress(at, text)
    shown = 0
    with subprocess.Popen(cmd, cwd=ROOT, env=env, stdin=subprocess.DEVNULL) as proc:
        while True:
            try:
                code = proc.wait(timeout=1)
                break
            except subprocess.TimeoutExpired:
                pass
            sizes = []
            for path in folder.glob(".*-new-*/*.zip"):
                try:
                    sizes.append(path.stat().st_size >> 20)
                except OSError:
                    pass  # just unpacked and deleted
            if sizes and max(sizes) != shown:
                shown = max(sizes)
                warmup.progress(at, f"{text}, {shown} MB")
    if code:
        raise subprocess.CalledProcessError(code, cmd)


def run_player(*cmd, env, **streams):
    # A driver access violation kills the whole process. Only retry during
    # automatic D3D12 startup, never after the player has entered the game.
    if HOST != "windows" or env.get("PS2_GPU_BACKEND"):
        return run(*cmd, env=env, **streams)
    with tempfile.TemporaryDirectory(dir=LOCAL) as startup:
        try:
            return run(*cmd, env=dict(env, AM_GPU_STARTUP=startup), **streams)
        except subprocess.CalledProcessError as error:
            if error.returncode & 0xffffffff != 0xc0000005 or not (Path(startup) / "dx12").is_dir():
                raise
    print("Direct3D 12 failed during graphics startup; retrying once with Vulkan.", file=sys.stderr, flush=True)
    run(*cmd, env=dict(env, PS2_GPU_BACKEND="vulkan"), **streams)


def dependencies():
    if MAC_APP:
        gpu = ROOT.parent / "wgpu-native"
        if not (gpu / "lib/libwgpu_native.a").is_file():
            raise ValueError("Missing bundled wgpu library. Reinstall the application.")
        return gpu
    deps = LOCAL / "third_party"
    files = {"wgpu": "wgpu-native/lib/libwgpu_native.a"}
    if HOST == "windows":
        files.update(sdl2="sdl2/include/SDL2/SDL.h", dxc="dxc/dxcompiler.dll")
    for lib, marker in files.items():
        # The scripts delete the archive last. Where it is still there, a setup
        # of 1.0.0 or older was closed while unpacking; the library may be cut off.
        archive = deps / Path(marker).parts[0] / f"{lib}.zip"
        if archive.is_file():
            print(f"Replacing {archive.parent.name}, which an earlier setup did not finish", flush=True)
            shutil.rmtree(archive.parent)
        if not (deps / marker).is_file():
            env = dict(os.environ, AM_DEPS=deps.relative_to(ROOT).as_posix())
            # CreateProcess searches System32 before PATH; bare bash can start WSL.
            shell = shutil.which("bash")
            if not shell or (HOST == "windows" and Path(shell).parent.name.lower() == "system32"):
                raise ValueError("Install Git Bash or use Start.ps1 with the portable tools")
            fetch([shell, f"scripts/fetch_{lib}.sh"], env, deps, *DOWNLOADS[lib])
    return deps / "wgpu-native"


def build_root():
    # CMake itself globs Compiler/*-DetermineCompiler.cmake below its
    # executable path. Brackets in a portable install break compiler ID.
    # Give CMake a stable, short spelling; the player paths stay physical.
    if HOST != "windows" or ("[" not in str(ROOT) and len(str(ROOT)) < 80):
        return ROOT
    import _winapi
    key = hashlib.sha256(os.fsencode(str(ROOT).casefold())).hexdigest()[:16]
    link = Path(os.environ["LOCALAPPDATA"]) / "AutoModellista" / "paths" / key
    link.parent.mkdir(parents=True, exist_ok=True)
    if not os.path.lexists(link):
        _winapi.CreateJunction(str(ROOT), str(link))
    if not link.samefile(ROOT) or "[" in str(link):
        raise ValueError(f"Cannot use build path {link}; choose a shorter folder without brackets")
    return link


def configure(root, build, cxx, *args):
    # CMake's implicit compiler-change reset drops the game-specific -D flags.
    # Start with a fresh cache instead when switching portable toolchains.
    cache = build / "CMakeCache.txt"
    fresh = []
    if cache.is_file():
        settings = cache.read_text(encoding="utf-8")
        old = re.search(r"^CMAKE_CXX_COMPILER:\w+=(.+)$", settings, re.M)
        source = re.search(r"^CMAKE_HOME_DIRECTORY:INTERNAL=(.+)$", settings, re.M)
        if (old and Path(old[1]) != Path(cxx)) or (source and Path(source[1]) != root):
            fresh = ["--fresh"]
    if MAC_APP:
        framework = ROOT.parent.parent / "Frameworks/SDL2.framework"
        if not (framework / "Headers/SDL.h").is_file():
            raise ValueError("Missing bundled SDL2 framework. Reinstall the application.")
        args = (*args, f"-DCMAKE_FRAMEWORK_PATH={framework.parent}", "-DCMAKE_OSX_ARCHITECTURES=arm64")
    run("cmake", *fresh, "-S", root, "-B", build, "-G", "Ninja", "-DCMAKE_BUILD_TYPE=Release",
        f"-DCMAKE_CXX_COMPILER={cxx}", "-DCMAKE_CXX_FLAGS=-ffp-contract=off",
        "-DPS2_WIN_STATIC=ON", *args)


def compile_targets(build, *targets, steps=(0.17, 0.50, "Compiling the game")):
    run_steps(["cmake", "--build", build, "--parallel", compile_jobs(), "--target", *targets], *steps)


def profile_hooks(generated):
    hooks = {"L_00269640:": "before_load", "L_00269764:": "after_load", "L_00269630:": "after_pack"}
    for unit in generated.glob("unit_*.cpp"):
        text = unit.read_text(encoding="utf-8")
        if "L_00269640:" not in text:
            continue
        for label, fn in hooks.items():
            if text.count(label) != 1:
                raise ValueError(f"Missing or ambiguous profile hook {fn}")
            text = text.replace(label, f"{label}\n    ally_game::{fn}();")
        unit.write_text('#include "ally_game.hpp"\n' + text, encoding="utf-8")
        return
    raise ValueError("Missing US profile unit")


def pal_video_hook(generated):
    # Hook the video library before it calculates both SMODE2 and SetGsCrt.
    # Writing new MIPS instructions to already translated memory is too late.
    label = "L_00100328:"
    unit = generated / "unit_0000.cpp"
    text = unit.read_text(encoding="utf-8")
    if text.count(label) != 1:
        raise ValueError("Missing or ambiguous PAL video entry")
    text = text.replace(label, label + "\n    am_video::configure(c);")
    unit.write_text('#include "ps2/am_video.hpp"\n' + text, encoding="utf-8")


def pedal_hooks(generated, variant):
    # Digital pad ramp joins in accel_function and brake_func. Both
    # sites must exist exactly once even if the translator splits units.
    gas, brake = {"us": (0x249D20, 0x24BF2C), "pal": (0x2913D4, 0x293460)}[variant]
    hooks = {f"L_{gas:08X}:": (16, "false"), f"L_{brake:08X}:": (17, "true")}
    found = set()
    for unit in generated.glob("unit_*.cpp"):
        text = unit.read_text(encoding="utf-8")
        for label, (register, is_brake) in hooks.items():
            if label not in text:
                continue
            if label in found or text.count(label) != 1:
                raise ValueError(f"Ambiguous {variant} pedal hook {label}")
            found.add(label)
            text = text.replace(label, f"{label}\n    am_pedals::limit(c.r[{register}].w[0], {is_brake});")
        if "am_pedals::limit(" in text:
            unit.write_text('#include "ps2/am_pedals.hpp"\n' + text, encoding="utf-8")
    if found != hooks.keys():
        raise ValueError(f"Missing {variant} pedal hook: {sorted(hooks.keys() - found)}")


def generate(tool, boot, generated, variant, parts=()):
    hooks = {"pal": b"am-pal-video-v1", "us": b"am-profile-hooks-v1", "generic": b"generic"}[variant]
    pedals = variant != "generic" and boot.name in (US, PAL)
    if pedals:
        hooks += b"-pedals-v1"
    parts = modules.files(parts) if parts else {}
    for name, data in parts.items():
        hooks += name.encode() + hashlib.sha256(data).digest()
    stamp = hashlib.sha256(tool.read_bytes() + hooks + boot.read_bytes()).hexdigest()
    marker = generated / "complete"

    def manifest(folder):
        return [stamp] + sorted(f"{p.name}:{p.stat().st_size}:{warmup.sha256(p)}"
                                for p in folder.iterdir() if p.name != "complete" and p.is_file())

    if marker.is_file():
        lines = marker.read_text(encoding="ascii", errors="replace").splitlines()
        if (lines and lines[0] == stamp and (generated / "table.cpp").is_file()
                and any(generated.glob("unit_*.cpp")) and lines == manifest(generated)):
            return
    with tempfile.TemporaryDirectory(dir=boot.parent) as temp:
        stage = Path(temp) / "gen"
        folder = Path(temp) / "modules"
        folder.mkdir()
        for name, data in parts.items():
            (folder / name).write_bytes(data)
        run(tool, boot, *(("--overlays", folder, "--entries", folder / "entries.txt") if parts else ()), "--out", stage)
        if variant == "us":
            profile_hooks(stage)
        elif variant == "pal":
            pal_video_hook(stage)
        if pedals:
            pedal_hooks(stage, variant)
        if not (stage / "table.cpp").exists() or not list(stage.glob("unit_*.cpp")):
            raise ValueError("Incomplete translation")
        (stage / "complete").write_text("\n".join(manifest(stage)), encoding="ascii")
        if generated.exists():
            # Keep Ninja's timestamps for identical units after a tool update.
            for new in stage.iterdir():
                old = generated / new.name
                if old.is_file() and old.read_bytes() == new.read_bytes():
                    shutil.copystat(old, new)
            saved = Path(temp) / "old"
            generated.rename(saved)
            try:
                stage.rename(generated)
            except BaseException:
                saved.rename(generated)
                raise
        else:
            stage.rename(generated)


def fixture():
    # A MIPS return and delay slot at the video entry. Exercise the hook
    # generator and the PAL-only GS path in CI without any disc content.
    entry = 0x100328
    elf = bytearray(0x108)
    elf[:7] = b"\x7fELF\x01\x01\x01"
    struct.pack_into("<HHIIIIIHHHHHH", elf, 16, 2, 8, 1, entry, 52, 0, 0, 52, 32, 1, 40, 0, 0)
    struct.pack_into("<8I", elf, 52, 1, 0x100, entry, 0, 8, 8, 5, 4)
    struct.pack_into("<I", elf, 0x100, 0x03e00008)
    return "fixture", bytes(elf)


def container_build(iso, testing, work):
    if not shutil.which("podman"):
        raise ValueError("Install Podman for --container, or choose --native with a host Clang toolchain")
    scripts = ROOT / "scripts/linux"
    recipe = scripts / "Containerfile"
    # Resolve the recipe through Podman's build cache, even when its tag
    # already exists. Never start a container selected by a mutable tag.
    tag = "localhost/auto-modellista-builder:" + hashlib.sha256(recipe.read_bytes()).hexdigest()[:16]
    LOCAL.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=LOCAL) as stage:
        iid = Path(stage) / "builder.id"
        run("podman", "build", "--layers", "--iidfile", iid, "-t", tag, "-f", recipe, scripts)
        image = iid.read_text(encoding="ascii").strip().removeprefix("sha256:")
    if not re.fullmatch("[0-9a-f]{64}", image):
        raise ValueError("Podman did not return a valid builder image ID")
    actual = subprocess.check_output(["podman", "image", "inspect", "--format", "{{.Id}}", image], stdin=subprocess.DEVNULL, text=True)
    if actual.strip().removeprefix("sha256:") != image:
        raise ValueError("The installed Podman builder image does not match the build result")
    run("podman", "run", "--rm", "--pull=never", "--userns=keep-id", "--security-opt", "label=disable",
        "-v", f"{ROOT}:{ROOT}:ro", "-v", f"{LOCAL}:{LOCAL}:rw", "-v", f"{iso}:/input.iso:ro",
        "-w", ROOT, "-e", "AM_CONTAINER_BUILD=1", "-e", f"AM_JOBS={compile_jobs()}",
        "-e", f"AM_PROGRESS={int(warmup.reporting())}",
        image, "python3", "-B", "am.py", "build", "/input.iso", *(["--test"] if testing else []))
    compiler = scripts / "live-compiler.sh"
    if not os.access(compiler, os.X_OK):
        raise ValueError(f"Missing executable live compiler: {compiler}")
    for subdir in ("ee", "vu"):
        (work / subdir).mkdir(exist_ok=True)
    return str(compiler), {"AM_BUILDER_IMAGE": image, "AM_LIVE_CACHE": str(work)}


def render_options(scale, low_spec, ally):
    # Explicit resolution wins over either preset. Low Spec also reduces
    # the number of workers, independent of the selected resolution.
    selected = scale or ("1" if low_spec else "3" if ally else None)
    env = {}
    if selected:
        env["PS2_AUTO_SCALE"] = "1" if selected == "auto" else "0"
        env["PS2_SCALE"] = "2" if selected == "auto" else str(selected)
    if low_spec:
        env.update(PS2_NO_VU_THREAD="1", PS2_VU_LIVE_JOBS="1", PS2_EE_LIVE_JOBS="1",
                   PS2_TILE_THREAD="0", PS2_GPU_SUBMIT_THREAD="0")
    return env


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["inspect", "build", "prepare", "play", "check"])
    parser.add_argument("iso", type=Path, nargs="?")
    parser.add_argument("--aspect", choices=["auto", "4:3", "16:9", "16:10", "21:9", "32:9"])
    parser.add_argument("--scale", choices=("auto", "1", "2", "3", "4"))
    parser.add_argument("--low-spec", action="store_true", help="native resolution and fewer worker threads")
    display = parser.add_mutually_exclusive_group()
    display.add_argument("--fullscreen", action="store_true")
    display.add_argument("--windowed", action="store_true", help="ignore saved fullscreen for this session")
    display.add_argument("--headless", action="store_true")
    controls = parser.add_mutually_exclusive_group()
    controls.add_argument("--racing", action="store_true", help="analog LT/RT brake and throttle")
    controls.add_argument("--wheel", action="store_true", help="SDL wheel and pedals; calibrate with F6")
    parser.add_argument("--wheel-ffb", metavar="MODE", help="trace or 1–20 percent; requires --wheel, F7 to arm")
    parser.add_argument("--wheel-invert", action="store_true", help="reverse the configured wheel force")
    parser.add_argument("--progressive", action="store_true", help="Ally steering curve")
    parser.add_argument("--pal-480p", action="store_true", help="480p when selecting 60 Hz on SLES-51191")
    parser.add_argument("--metric", action="store_true")
    parser.add_argument("--autosave", action="store_true", help="US garage checkpoints")
    parser.add_argument("--ally", action="store_true", help="Ally US preset (3x, wide, racing, metric, garage checkpoints)")
    parser.add_argument("--mouse", action="store_true", help="separate mouse steering key file")
    parser.add_argument("--test", action="store_true", help="run tests against this build")
    parser.add_argument("--remember", action="store_true", help="remember the verified image for the desktop launcher")
    parser.add_argument("--steam", action="store_true", help="remember the Linux disc and use the Ally preset on supported US discs")
    parser.add_argument("--classic", action="store_true", help="skip the Steam Ally preset")
    builder = parser.add_mutually_exclusive_group()
    builder.add_argument("--container", action="store_true", help="build using Podman on Linux")
    builder.add_argument("--native", action="store_true", help="use the host compiler on Linux")
    argv = sys.argv[1:]
    split = argv.index("--") if "--" in argv else len(argv)
    args = parser.parse_intermixed_args(argv[:split])
    extra = argv[split+1:]
    if "--disc" in extra:
        parser.error("Choose the asset disc with the ISO argument, not a second --disc")
    if args.wheel_ffb is not None and (not args.wheel or args.wheel_ffb not in ("trace", *map(str, range(1, 21)))):
        parser.error("--wheel-ffb requires --wheel and either trace or an integer from 1 to 20")
    if args.wheel_invert and args.wheel_ffb in (None, "trace"):
        parser.error("--wheel-invert requires a numeric --wheel-ffb level")
    if (args.container or args.native or args.steam) and HOST != "linux":
        parser.error("--steam, --container and --native require Linux")
    if args.steam and args.action != "play":
        parser.error("--steam requires play")
    if args.classic and (not args.steam or args.ally or args.racing or args.wheel):
        parser.error("--classic requires Steam mode without --ally, --racing or --wheel")
    nested = HOST == "linux" and os.getenv("AM_CONTAINER_BUILD") == "1" and args.action == "build"
    if args.container and (nested or args.action not in ("build", "prepare", "play")):
        parser.error("--container requires build, prepare or play with an ISO")
    if (args.action != "inspect" or args.remember) and not nested:
        session = warmup.session_lock(LOCAL)
        if args.steam:
            remembered = LOCAL / "steam.txt"
            if remembered.is_file():
                mode, path = remembered.read_text(encoding="utf-8").split("\n", 1)
                if not args.iso:
                    args.iso = Path(path)
                if not args.native and not args.container:
                    args.container = mode == "container"
    launcher = os.getenv("AM_LAUNCHER_DATA")
    receipt = None
    os.environ.setdefault("AM_PROGRESS", "1" if launcher and args.action == "prepare" else "0")
    if launcher and args.action == "prepare":
        receipt = Path(launcher).resolve() / "setup/auto-modellista.json"
        receipt.unlink(missing_ok=True)
        warmup.progress(0.10, "Checking the PS2 disc")
    if args.action == "check":
        serial, elf = fixture()
        variant = "pal"
    else:
        if not args.iso:
            parser.error("Pass your PS2 ISO")
        try:
            iso = source_image(args.iso)
            serial, elf = identify(iso)
        except ValueError:
            if receipt:
                print("wrong-input game Choose a complete US or European Auto Modellista PS2 ISO.", flush=True)
            raise
        variant = layout(serial, elf)
    digest = hashlib.sha256(elf).hexdigest()
    print(f"{serial}: layout={variant}, ELF SHA256={digest}", flush=True)
    if args.pal_480p and variant != "pal":
        parser.error("--pal-480p requires the supported PAL layout (SLES-51191)")
    if variant != "us" and (args.ally or args.metric or args.autosave):
        parser.error("The garage and speedometer hooks require the supported US layout")
    if args.remember and args.action != "check":
        LOCAL.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=LOCAL) as tmp:
            path = Path(tmp) / "disc.txt"
            path.write_text(str(iso), encoding="utf-8")
            path.replace(LOCAL / "disc.txt")
    if args.action == "inspect":
        return
    if args.steam and variant == "us" and not args.classic:
        args.ally = True
    if args.ally:
        args.metric = args.autosave = args.progressive = args.racing = True
        args.fullscreen = not (args.windowed or args.headless)
        args.aspect = args.aspect or "16:9"
    work = LOCAL / f"{serial}-{digest[:16]}"
    work.mkdir(parents=True, exist_ok=True)
    boot = work / serial
    if boot.exists() and boot.read_bytes() != elf:
        raise ValueError("Cached boot code differs; move the affected local folder aside")
    if not boot.exists():
        # A half-written program would stop every later start at the check above.
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            part = Path(tmp) / serial
            part.write_bytes(elf)
            part.replace(boot)
    # Stage before entering the container: the ps2nr checkout stays on the host.
    sdk = ps2nr_sdk.prepare(LOCAL / "sdk")
    suffix = ("-container" if nested or args.container else "") + BUILD_SUFFIX
    build = work / ("build" + suffix)
    cache = work / ("live" + suffix)
    cache.mkdir(exist_ok=True)
    testing = args.test or args.action == "check"
    compiler_env = {}
    if args.container:
        cxx, compiler_env = container_build(iso, testing, cache)
    else:
        root = build_root()
        local = LOCAL
        if root != ROOT:
            os.environ["PATH"] = os.pathsep.join(str(root / Path(p).relative_to(ROOT))
                if Path(p).is_relative_to(ROOT) else p for p in os.environ["PATH"].split(os.pathsep))
            local = root / LOCAL.relative_to(ROOT)
            build = local / work.name / build.name
        cxx = shutil.which(os.getenv("CXX", "clang++"))
        if not cxx:
            parser.error("Set CXX to Clang (LLVM-MinGW on Windows)")
        if HOST == "windows" and root == ROOT:
            # A shared portable toolchain can be mounted through a junction.
            cxx = str(Path(cxx).resolve())
        tools = local / ("tools" + suffix)
        gpu = dependencies()
        if root != ROOT:
            sdk = root / sdk.relative_to(ROOT)
        configure(sdk, tools, cxx)
        compile_targets(tools, "eerecomp", steps=(0.14, 0.16, "Compiling the translator"))
        warmup.progress(0.16, "Translating the program of the disc")
        generated = build.parent / ("generated" + suffix)
        if root != ROOT:
            gpu = root / gpu.relative_to(ROOT)
        generate(tools / ("eerecomp" + EXE), boot, generated, variant, program_modules(iso))
        configure(sdk, build, cxx, f"-DPS2_GENERATED={generated}", f"-DPS2_WGPU_DIR={gpu}",
                  f"-DCMAKE_PREFIX_PATH={gpu.parent / 'sdl2'}", "-DPS2_REQUIRE_SDL2=ON", f"-DAM_VARIANT={variant}")
        compile_targets(build, "ps2run", *(CHECKS if testing else []))
        if HOST == "windows":
            for dll in (gpu.parent / "dxc").glob("*.dll"):
                shutil.copyfile(dll, build / dll.name)
        if testing:
            test_env = dict(os.environ, PS2_PAD_NO_HARDWARE="1", SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
            if HOST == "windows":
                test_env["PATH"] = str(gpu.parent / "sdl2/bin") + os.pathsep + test_env["PATH"]
            for target in CHECKS:
                if target == "ps2aspecttest":
                    for case in ("classification", "shadow", "hud", "scissor", "transitions", "switching"):
                        subprocess.run([build / (target + EXE), case], cwd=build, check=True, env=test_env)
                    continue
                if target == "ps2discbesidetest":  # once more as on a busy computer
                    subprocess.run([build / (target + EXE), "late"], cwd=build, check=True, env=test_env)
                for profile in (("classic", "racing-triggers", "wheel") if target == "ps2padtest" else ("classic",)):
                    subprocess.run([build / (target + EXE)], cwd=build, check=True,
                                   env=dict(test_env, PS2_PAD_PROFILE=profile))
    if args.action == "prepare":
        warmup.progress(0.50, "Checking the disc and race cache")
        warmup.prepare(cache, build / ("ps2run" + EXE), boot, iso, variant, cxx, compiler_env)
        if receipt:
            # Only publish the verified inventory. The per-disc manifest is
            # still authoritative on every repair, even if the receipt exists.
            receipt.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.TemporaryDirectory(dir=receipt.parent) as tmp:
                pending = Path(tmp) / receipt.name
                shutil.copyfile(cache / "easy-setup.json", pending)
                pending.replace(receipt)
            warmup.progress(1, "Auto Modellista is ready")
    if args.action != "play":
        return
    quick = work / ("qa" if args.headless else "player")
    quick.mkdir(exist_ok=True)
    data = quick
    if launcher and not args.headless:
        # A launcher backup must never include RAM snapshots or generated code.
        data = Path(launcher).resolve() / "saves" / work.name
        data.mkdir(parents=True, exist_ok=True)
    if args.steam:
        temp = remembered.with_suffix(".tmp")
        temp.write_text(("container" if args.container else "native") + "\n" + str(iso), encoding="utf-8")
        temp.replace(remembered)
    env = dict(os.environ, PS2_VU_CXX=cxx, PS2_EE_CXX=cxx, PS2_VU_LIVE=str(cache / "vu"),
               PS2_EE_LIVE=str(cache / "ee"), PS2_WINDOW_TITLE="Auto Modellista",
               PS2_ENHANCED_SETTINGS=str(data / "graphics.ini"),
               AM_WINDOWED="1" if args.windowed else "0",
               PS2_PAD_PROFILE="wheel" if args.wheel else "racing-triggers" if args.racing else "classic",
               PS2_WHEEL_FFB=args.wheel_ffb or "0", PS2_WHEEL_FFB_INVERT="1" if args.wheel_invert else "0",
               AM_STEERING="progressive" if args.progressive else "direct",
               AM_METRIC="1" if args.metric else "0",
               AM_PAL_480P="1" if args.pal_480p else "0",
               AM_PROFILE_PATH=str(data / "garage-progress.bin") if args.autosave else "")
    env.update(compiler_env)
    env.update(render_options(args.scale, args.low_spec, args.ally))
    if data != quick:
        env["PS2_KEYS"] = str(data / "keys.ini")
    if args.ally:
        env.update(PS2_LOOK="4", PS2_SHARP_2D="2", PS2_NO_BEEP="1")
    if args.mouse:
        keys = data / "keys-mouse.ini"
        if not keys.exists():
            keys.write_text("mouse_stick = left\n")
        env["PS2_KEYS"] = str(keys)
    flags = []
    if not args.headless:
        flags.append("--fullscreen" if args.fullscreen else "--window")
    if args.aspect == "16:9":
        flags.append("--widescreen")
    elif args.aspect:
        flags.extend(["--aspect", args.aspect])
    if MAC_APP and os.environ.get("AM_FINDER_READY"):
        # Tell the Finder launcher preparation finished before the game starts.
        (LOCAL / Path(os.environ["AM_FINDER_READY"]).name).touch(exist_ok=False)
    # Windows GUI executables need explicit handles to preserve a redirected
    # CLI log. Without these, only the CMake and test output reaches the file.
    streams = dict(stdout=sys.stdout, stderr=sys.stderr) if HOST == "windows" else {}
    # The ps2nr runner keeps its log rotation beside quick states. Expose
    # the latest session to the launcher without sharing states across discs.
    logs = quick / "logs"
    previous = set(logs.glob("ps2run_*.log")) if data != quick else set()
    try:
        run_player(build / ("ps2run" + EXE), boot, "--disc", iso, "--game-dir", data,
                   "--memcard", data / "memorycard.ps2", "--quick-dir", quick, *flags, *extra, env=env, **streams)
    finally:
        if data != quick:
            try:
                created = [p for p in logs.glob("ps2run_*.log") if p not in previous and not p.is_symlink()]
                if created:
                    folder = data.parents[1] / "logs"
                    folder.mkdir(parents=True, exist_ok=True)
                    with tempfile.TemporaryDirectory(dir=folder) as temp:
                        copy = Path(temp) / "latest.log"
                        shutil.copyfile(max(created, key=lambda p: p.stat().st_mtime_ns), copy)
                        copy.replace(folder / (work.name + ".log"))
            except OSError as error:
                print(f"Could not copy session log: {error}", file=sys.stderr)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
