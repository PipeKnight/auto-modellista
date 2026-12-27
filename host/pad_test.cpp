// Tests the game controller path without a controller: SDL virtual controllers go through host/window.cpp (the code a window
// run uses) into the console's controller ports (runtime/src/iop/sio2.cpp), and the test reads back the bytes a game's pad
// driver gets, the way the IOP asks for them. No game is needed.
//
//   ninja -C build/native-<game> ps2padtest && build/native-<game>/ps2padtest
//
// It prints every check and ends with "pad test: N checks, M failed"; the exit code is 1 when one failed.

#define SDL_MAIN_HANDLED
#include "iop/sio2.hpp"
#include "ps2/am_pedals.hpp"
#include "ps2/mix_headroom.hpp"
#include "ps2/system.hpp"
#include "window.hpp"
#include "keymap.hpp"
#include "wheel.hpp"
#include "start_hint.hpp"
#include "enhanced_settings.hpp"

#include <SDL.h>

#include <algorithm>
#include <cmath>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <string>
#include <tuple>
#include <utility>
#include <vector>

namespace {

int g_checks = 0, g_failed = 0;

// One pass of the window's input code, then the frame boundary the emulation would reach: the host's pad state only goes on to the
// console's ports when the emulation takes it over once per frame (latch_pads in runtime/src/system.cpp, since 2026-10-25).
void pump() {
    poll_input();
    ps2::latch_pads_now();
}

void check(bool ok, const char *format, ...) {
    ++g_checks;
    if (!ok) ++g_failed;
    std::printf("  [%s] ", ok ? "ok" : "FAIL");
    va_list args;
    va_start(args, format);
    std::vprintf(format, args);
    va_end(args);
    std::printf("\n");
}

// One exchange with the controller in `port` (0 or 1) as the IOP's pad driver makes it: the command bytes go into the SIO2
// FIFO and the same number of bytes comes back.
std::vector<std::uint8_t> exchange(int port, std::vector<std::uint8_t> command) {
    namespace sio2 = ps2::iop::sio2;
    sio2::write(0x1F808268u, 0xCu);
    const auto n = static_cast<std::uint32_t>(command.size());
    sio2::write(0x1F808200u, static_cast<std::uint32_t>(port) | (n << 8) | (n << 18));
    for (std::uint8_t b : command) sio2::write(0x1F808260u, b);
    std::vector<std::uint8_t> answer;
    for (std::uint32_t i = 0; i < n; ++i) answer.push_back(static_cast<std::uint8_t>(sio2::read(0x1F808264u)));
    return answer;
}

// the PS2 pad's state request (0x42) in pressure mode: 21 bytes back, buttons active low in 3 and 4, then the sticks (right
// x, right y, left x, left y) and twelve pressures (right left up down triangle circle cross square L1 R1 L2 R2)
std::vector<std::uint8_t> poll_state(int port, std::uint8_t small = 0, std::uint8_t large = 0) {
    std::vector<std::uint8_t> command(21, 0);
    command[0] = 0x01;
    command[1] = 0x42;
    command[3] = small;
    command[4] = large;
    return exchange(port, command);
}

std::uint16_t buttons(const std::vector<std::uint8_t> &a) { return static_cast<std::uint16_t>(~(a[3] | (a[4] << 8))); }

// what a game's pad library does at start: config mode, analog and locked, all pressures on, motors 0 and 1, config off
void set_up_pad(int port, bool pressure = true) {
    exchange(port, {0x01, 0x43, 0x00, 0x01, 0x00, 0x00, 0x00, 0x00, 0x00});
    exchange(port, {0x01, 0x44, 0x00, 0x01, 0x03, 0x00, 0x00, 0x00, 0x00});
    if (pressure) exchange(port, {0x01, 0x4F, 0x00, 0xFF, 0xFF, 0x03, 0x00, 0x00, 0x00});
    exchange(port, {0x01, 0x4D, 0x00, 0x00, 0x01, 0xFF, 0xFF, 0xFF, 0xFF});
    exchange(port, {0x01, 0x43, 0x00, 0x00, 0x5A, 0x5A, 0x5A, 0x5A, 0x5A});
}

struct Virtual {
    SDL_Joystick *joystick = nullptr;
    Uint16 low = 0, high = 0;
    int rumbles = 0;
};
Virtual g_virtual[2];

int SDLCALL on_rumble(void *user, Uint16 low, Uint16 high) {
    Virtual &v = *static_cast<Virtual *>(user);
    v.low = low;
    v.high = high;
    ++v.rumbles;
    return virtual_rumble_success();
}

void plug(int n) {
    g_virtual[n] = Virtual{};
    SDL_VirtualJoystickDesc desc;
    SDL_zero(desc);
    desc.version = SDL_VIRTUAL_JOYSTICK_DESC_VERSION;
    desc.type = SDL_JOYSTICK_TYPE_GAMECONTROLLER;
    desc.naxes = SDL_CONTROLLER_AXIS_MAX;
    desc.nbuttons = SDL_CONTROLLER_BUTTON_DPAD_RIGHT + 1;
    desc.name = n ? "pad test controller B" : "pad test controller A";
    desc.userdata = &g_virtual[n];
    desc.Rumble = on_rumble;
    const int device = SDL_JoystickAttachVirtualEx(&desc);
    g_virtual[n].joystick = device >= 0 ? SDL_JoystickOpen(device) : nullptr;
    if (!g_virtual[n].joystick) {
        std::printf("cannot attach a virtual controller: %s\n", SDL_GetError());
        return;
    }
    SDL_JoystickSetVirtualAxis(g_virtual[n].joystick, SDL_CONTROLLER_AXIS_TRIGGERLEFT, SDL_JOYSTICK_AXIS_MIN);
    SDL_JoystickSetVirtualAxis(g_virtual[n].joystick, SDL_CONTROLLER_AXIS_TRIGGERRIGHT, SDL_JOYSTICK_AXIS_MIN);
}

void unplug(int n) {
    const SDL_JoystickID id = SDL_JoystickInstanceID(g_virtual[n].joystick);
    SDL_JoystickClose(g_virtual[n].joystick);
    g_virtual[n].joystick = nullptr;
    for (int i = 0; i < SDL_NumJoysticks(); ++i)
        if (SDL_JoystickGetDeviceInstanceID(i) == id) {
            SDL_JoystickDetachVirtual(i);
            break;
        }
}

void button(int n, SDL_GameControllerButton b, bool down) {
    SDL_JoystickSetVirtualButton(g_virtual[n].joystick, b, down ? SDL_PRESSED : SDL_RELEASED);
    pump();
}

void axis(int n, SDL_GameControllerAxis a, int value) {
    SDL_JoystickSetVirtualAxis(g_virtual[n].joystick, a, static_cast<Sint16>(value));
    pump();
}

// a trigger value as the game controller layer gives it (0..32767) set on the virtual joystick's whole range
void trigger(int n, SDL_GameControllerAxis a, int value) { axis(n, a, std::min(value * 2 - 32768, 32767)); }

void remap_controls(bool racing) {
    const auto file = std::filesystem::current_path() / ("pad-test-" + std::to_string(SDL_GetPerformanceCounter()) + ".ini");
    load_input_file(ps2::os::utf8(file));
    const auto tap = [](SDL_GameControllerButton control) {
        button(0, control, true);
        button(0, control, false);
    };
    const auto focus = [](bool on) {
        SDL_Event e{};
        e.type = SDL_WINDOWEVENT;
        e.window.event = on ? SDL_WINDOWEVENT_FOCUS_GAINED : SDL_WINDOWEVENT_FOCUS_LOST;
        SDL_PushEvent(&e);
        pump();
    };
    tap(SDL_CONTROLLER_BUTTON_GUIDE);
    tap(SDL_CONTROLLER_BUTTON_DPAD_UP);
    tap(SDL_CONTROLLER_BUTTON_DPAD_UP);
    tap(SDL_CONTROLLER_BUTTON_A);  // Change keys
    for (int i = 0; i < keymap::Cross; ++i) tap(SDL_CONTROLLER_BUTTON_DPAD_DOWN);
    tap(SDL_CONTROLLER_BUTTON_A);
    tap(SDL_CONTROLLER_BUTTON_X);
    tap(SDL_CONTROLLER_BUTTON_B);  // main page
    tap(SDL_CONTROLLER_BUTTON_START);
    button(0, SDL_CONTROLLER_BUTTON_X, true);
    check(buttons(poll_state(0)) == 0x4000 && poll_state(0)[15] == 255, "F1 gamepad capture: X now accelerates");
    button(0, SDL_CONTROLLER_BUTTON_A, true);
    check(buttons(poll_state(0)) == 0xc000 && poll_state(0)[16] == 255, "A swaps to brake; both buttons held");
    trigger(0, SDL_CONTROLLER_AXIS_TRIGGERRIGHT, 8192);
    axis(0, SDL_CONTROLLER_AXIS_LEFTX, -32768);
    focus(false);
    const auto lost = poll_state(0);
    check(!buttons(lost) && !lost[15] && !lost[16] && !lost[20] && lost[7] == 128, "focus loss releases buttons, pressures and steering");
    tap(SDL_CONTROLLER_BUTTON_GUIDE);
    focus(true);
    check(!buttons(poll_state(0)), "controls held on return stay blocked");
    trigger(0, SDL_CONTROLLER_AXIS_TRIGGERRIGHT, 0);
    button(0, SDL_CONTROLLER_BUTTON_A, false);
    button(0, SDL_CONTROLLER_BUTTON_X, false);
    pump();
    check(poll_state(0)[7] == 128, "held steering stays neutral after releasing the buttons");
    axis(0, SDL_CONTROLLER_AXIS_LEFTX, 0);
    axis(0, SDL_CONTROLLER_AXIS_LEFTX, -32768);
    check(poll_state(0)[7] == 0, "steering resumes after centering");
    axis(0, SDL_CONTROLLER_AXIS_LEFTX, 0);
    trigger(0, SDL_CONTROLLER_AXIS_TRIGGERRIGHT, 8192);
    check(std::abs(poll_state(0)[racing ? 15 : 20] - 64) <= 1, "analog trigger pressure survives remap and refocus");
    button(0, SDL_CONTROLLER_BUTTON_X, true);
    check(poll_state(0)[15] == 255, "remapped digital override with partial trigger");
    unplug(0);
    pump();
    check(!buttons(poll_state(0)), "disconnect clears held remapped controls");
    plug(0);
    pump();
    button(0, SDL_CONTROLLER_BUTTON_A, true);
    check(buttons(poll_state(0)) == 0x8000, "button swap survives reconnect");
    button(0, SDL_CONTROLLER_BUTTON_A, false);
    button(0, SDL_CONTROLLER_BUTTON_BACK, true);
    tap(SDL_CONTROLLER_BUTTON_START);
    button(0, SDL_CONTROLLER_BUTTON_BACK, false);
    tap(SDL_CONTROLLER_BUTTON_A);
    check(!buttons(poll_state(0)), "physical menu chord and resume do not leak a remapped button");
    button(0, SDL_CONTROLLER_BUTTON_BACK, true);
    unplug(0);
    plug(0);
    pump();
    check(!buttons(poll_state(0)), "replacing a controller in one poll cancels pending Select");
    focus(false);
    const auto stamp = std::filesystem::last_write_time(file);
    std::ofstream(file) << "pad_cross = y\npad_triangle = none\n";
    std::filesystem::last_write_time(file, stamp + std::chrono::seconds(2));
    focus(true);
    button(0, SDL_CONTROLLER_BUTTON_Y, true);
    check(buttons(poll_state(0)) == 0x4000, "focus return reloads edited bindings and none from disk");
    button(0, SDL_CONTROLLER_BUTTON_Y, false);
    std::filesystem::remove(file);
}

void wheel_controls() {
    const auto file = std::filesystem::current_path() / ("wheel-test-" + std::to_string(SDL_GetPerformanceCounter()) + ".ini");
    wheel::load(file);
    const int base = SDL_JoystickAttachVirtual(SDL_JOYSTICK_TYPE_WHEEL, 3, 5, 0);
    int pedals = SDL_JoystickAttachVirtual(SDL_JOYSTICK_TYPE_THROTTLE, 2, 0, 0);
    auto *w = SDL_JoystickOpen(base), *p = SDL_JoystickOpen(pedals);
    check(w && p, "virtual wheel and separate pedals");
    if (!w || !p) return;
    pump();
    set_up_pad(0);
    const auto key = [](SDL_Scancode code = SDL_SCANCODE_F6) {
        SDL_Event e{};
        e.type = SDL_KEYDOWN;
        e.key.keysym.scancode = code;
        SDL_PushEvent(&e);
        pump();
    };
    const auto move = [](SDL_Joystick *device, int index, int value) {
        SDL_JoystickSetVirtualAxis(device, index, static_cast<Sint16>(value));
        pump();
    };
    const auto steer = [&] {
        key();
        key();
        move(w, 2, 32767); key();
        move(w, 2, -32768); key();
        move(w, 2, 0);
    };
    const auto press = [&](int index, bool down) {
        SDL_JoystickSetVirtualButton(w, index, down);
        pump();
    };
    move(p, 0, 32767);
    move(p, 1, -32768);
    steer();
    move(p, 0, -32768); key();
    move(p, 0, 32767);
    move(p, 1, 32767); key();
    for (int i = 0; i < 5; ++i) {
        press(i, true);
        press(i, false);
        if (i == 0) {
            press(i, true);
            press(i, false);
            check(wheel::step == 6, "duplicate paddle rejected");
        }
    }
    check(wheel::ready && !wheel::armed && !buttons(poll_state(0)), "wizard completion waits for released pedals");
    move(p, 1, -32768);
    wheel::load(file);
    pump();
    check(wheel::armed && poll_state(0)[7] == 128, "saved settings restored and centered");
    for (const auto &[raw, expected] : {std::pair{600,128}, {32767,0}, {-32768,255}, {0,128}}) {
        move(w, 2, raw);
        check(poll_state(0)[7] == expected, "inverted steering %d -> %d", raw, expected);
    }
    move(p, 0, 0);
    move(p, 1, 0);
    auto state = poll_state(0);
    check(state[1] == 0x79 && buttons(state) == 0xc000 && state[15] == 124 && state[16] == 124 &&
          !state[19] && !state[20], "simultaneous independent pedals with no shoulder pressure");
    press(3, true);
    check(poll_state(0)[15] == 255 && poll_state(0)[16] == 124, "digital Cross overrides gas only");
    press(3, false);
    check(poll_state(0)[15] == 124, "partial pressure restored");
    set_up_pad(0, false);
    auto analog = [] { return exchange(0, {1, 0x42, 0, 0, 0, 0, 0, 0, 0}); };
    using ps2::iop::sio2::polled_pedal;
    check(analog()[1] == 0x73 && polled_pedal(0, false) == 124 && polled_pedal(0, true) == 124, "mode 73 partial gas and brake");
    move(p, 0, -32768);
    move(p, 1, 32767);
    check(buttons(analog()) == 0xc000 && polled_pedal(0, false) == 255 && polled_pedal(0, true) == 255, "mode 73 full gas and brake");
    move(p, 0, 32767);
    move(p, 1, -32768);
    check(!buttons(analog()) && !polled_pedal(0, false) && !polled_pedal(0, true), "mode 73 release");
    set_up_pad(0);
    for (int i = 0; i < 5; ++i) {
        constexpr int bits[] = {10,11,13,14,3};
        press(i, true);
        check(buttons(poll_state(0)) == (1 << bits[i]), "paddle/menu button %d", i);
        press(i, false);
    }
    key(); key(); key();
    check(wheel::step == 1, "stationary axis rejected");
    key(SDL_SCANCODE_ESCAPE);
    check(wheel::ready && wheel::step < 0, "cancel keeps calibration");
    move(p, 0, -32768);
    SDL_JoystickClose(p);
    SDL_JoystickDetachVirtual(pedals);
    pump();
    check(!buttons(poll_state(0)) && !wheel::armed, "disconnect releases throttle");
    pedals = SDL_JoystickAttachVirtual(SDL_JOYSTICK_TYPE_THROTTLE, 2, 0, 0);
    p = SDL_JoystickOpen(pedals);
    pump();
    check(!wheel::armed && !buttons(poll_state(0)), "reconnected pedals require idle first");
    move(p, 0, 32767);
    move(p, 1, -32768);
    move(p, 1, 32767);
    check(wheel::armed && poll_state(0)[16] == 255, "brake restored on reconnect");
    SDL_JoystickClose(p);
    SDL_JoystickDetachVirtual(pedals);
    pump();
    steer();
    move(w, 1, 32767); key();
    move(w, 1, -32768); key();
    for (int i = 0; i < 5; ++i) key();
    move(w, 1, 0);
    move(w, 1, 32767);
    check(buttons(poll_state(0)) == 0x4000 && poll_state(0)[15] == 255, "combined throttle");
    move(w, 1, -32768);
    check(buttons(poll_state(0)) == 0x8000 && poll_state(0)[16] == 255, "combined brake");
    SDL_JoystickClose(w);
    SDL_JoystickDetachVirtual(base);
    pump();
    check(!buttons(poll_state(0)) && poll_state(0)[7] == 128, "wheel unplug returns neutral");
    wheel::close();
    std::filesystem::remove(file);
}

void graphics_controls() {
    const auto file = std::filesystem::current_path() / ("av-test-" + std::to_string(SDL_GetPerformanceCounter()) + ".ini");
    load_input_file(ps2::os::utf8(file));
    const auto key = [](SDL_Scancode code) {
        SDL_Event e{};
        e.type = SDL_KEYDOWN;
        e.key.state = SDL_PRESSED;
        e.key.keysym.scancode = code;
        SDL_PushEvent(&e);
        pump();
        e.type = SDL_KEYUP;
        e.key.state = SDL_RELEASED;
        SDL_PushEvent(&e);
        pump();
    };
    const auto tap = [](SDL_GameControllerButton control) {
        button(0, control, true);
        check(buttons(poll_state(0)) == 0, "menu control %s stays out of the game", SDL_GameControllerGetStringForButton(control));
        button(0, control, false);
    };
    auto &s = enhanced::settings();
    const auto right = SDL_CONTROLLER_BUTTON_DPAD_RIGHT, down = SDL_CONTROLLER_BUTTON_DPAD_DOWN;
    ps2::set_aspect("4:3");
    key(SDL_SCANCODE_F2);
    key(SDL_SCANCODE_F3);
    check(s.look == 0 && s.performance_overlay, "F2 wraps the picture style and F3 activates the overlay");
    key(SDL_SCANCODE_F10);
    for (const char *ratio : {"16:9", "16:10", "21:9", "32:9", "auto", "4:3"}) {
        tap(right);
        check(s.aspect == ratio, "F10 selects %s", ratio);
    }
    for (int scale : {2, 3, 4, 1}) {
        tap(down);
        const int before = s.scale;
        tap(right);
        check(s.scale == before, "scale %d is staged until resume", scale);
        key(SDL_SCANCODE_F10);
        check(s.scale == scale && enhanced::load() && s.scale == scale, "resume persists scale %d", scale);
        key(SDL_SCANCODE_F10);
    }
    tap(SDL_CONTROLLER_BUTTON_RIGHTSHOULDER);
    tap(down);
    tap(down);
    tap(right);
    tap(down);
    tap(right);
    check(s.image_filter == 1 && std::abs(s.sharpening - 0.40f) < 0.001f, "CAS live adjustment");
    tap(down);
    tap(down);
    for (int crt : {1, 2, 3}) {
        tap(right);
        check(s.crt_profile == crt, "CRT profile %d", crt);
    }
    tap(SDL_CONTROLLER_BUTTON_B);
    enhanced::restore_defaults();
    check(enhanced::load() && s.look == 0 && s.performance_overlay && s.image_filter == 1 &&
          std::abs(s.sharpening - 0.40f) < 0.001f && s.crt_profile == 3, "filter and hotkey settings survive disk reload");
    button(0, SDL_CONTROLLER_BUTTON_BACK, true);
    tap(SDL_CONTROLLER_BUTTON_LEFTSTICK);
    button(0, SDL_CONTROLLER_BUTTON_BACK, false);
    tap(SDL_CONTROLLER_BUTTON_RIGHTSHOULDER);
    for (int i = 0; i < 4; ++i) tap(down);
    tap(SDL_CONTROLLER_BUTTON_A);
    check(s.image_filter == 0 && s.sharpening == enhanced::defaults().sharpening && s.crt_profile == 3,
          "Select + L3 opens settings; image reset leaves CRT alone");
    for (int i = 0; i < 7; ++i) tap(down);
    tap(SDL_CONTROLLER_BUTTON_A);
    key(SDL_SCANCODE_F10);
    key(SDL_SCANCODE_F3);
    check(enhanced::load() && !s.performance_overlay && s.crt_profile == 0 && s.image_filter == 0 && s.look == 0,
          "CRT reset, image reset and overlay off persisted independently");
    key(SDL_SCANCODE_F10);
    tap(SDL_CONTROLLER_BUTTON_LEFTSHOULDER);
    tap(down);
    for (int db : {3, 6, 9, 12, 0}) {
        tap(right);
        check(ps2::mix::headroom_db.load() == db, "live audio headroom %d dB", db);
    }
    tap(SDL_CONTROLLER_BUTTON_DPAD_LEFT);
    key(SDL_SCANCODE_F10);
    ps2::mix::headroom_db.store(0);
    load_input_file(ps2::os::utf8(file));
    check(ps2::mix::headroom_db.load() == 12, "headroom wraps backwards and survives reload");
    std::filesystem::remove(file);
}

struct Expect {
    SDL_GameControllerButton sdl;
    const char *name;
    int bit;
    int pressure;  // index in the pressure bytes, -1 for buttons without one
};

constexpr Expect kButtons[] = {
    {SDL_CONTROLLER_BUTTON_A, "A -> cross", 14, 6},
    {SDL_CONTROLLER_BUTTON_B, "B -> circle", 13, 5},
    {SDL_CONTROLLER_BUTTON_X, "X -> square", 15, 7},
    {SDL_CONTROLLER_BUTTON_Y, "Y -> triangle", 12, 4},
    {SDL_CONTROLLER_BUTTON_LEFTSHOULDER, "LB -> L1", 10, 8},
    {SDL_CONTROLLER_BUTTON_RIGHTSHOULDER, "RB -> R1", 11, 9},
    {SDL_CONTROLLER_BUTTON_LEFTSTICK, "left stick press -> L3", 1, -1},
    {SDL_CONTROLLER_BUTTON_RIGHTSTICK, "right stick press -> R3", 2, -1},
    {SDL_CONTROLLER_BUTTON_BACK, "Back/View -> select", 0, -1},
    {SDL_CONTROLLER_BUTTON_START, "Start/Menu -> start", 3, -1},
    {SDL_CONTROLLER_BUTTON_DPAD_UP, "d-pad up -> up", 4, 2},
    {SDL_CONTROLLER_BUTTON_DPAD_DOWN, "d-pad down -> down", 6, 3},
    {SDL_CONTROLLER_BUTTON_DPAD_LEFT, "d-pad left -> left", 7, 1},
    {SDL_CONTROLLER_BUTTON_DPAD_RIGHT, "d-pad right -> right", 5, 0},
};

}

// the note at the start that says how to leave the game
void test_start_hint() {
    const auto shown = [](int pictures, bool wanted, int menu_at, int other_until) {
        start_hint::Hint hint;
        int times = 0, first = 0;
        for (int i = 1; i <= pictures; ++i)
            if (hint.due(wanted, i == menu_at, i < other_until) && ++times == 1) first = i;
        return std::pair<int, int>{times, first};
    };
    const int n = start_hint::kPictures;
    check(shown(1000, true, 0, 0) == std::pair<int, int>{1, n}, "the start hint comes once, after the first second of pictures");
    check(shown(1000, true, 0, 700) == std::pair<int, int>{1, 700}, "it waits for another note to go");
    check(shown(1000, true, 10, 0).first == 0, "not after the player has opened the menu");
    check(shown(1000, false, 0, 0).first == 0, "PS2_START_HINT=0 leaves it out");
}

int main(int argc, char **argv) {
    std::setvbuf(stdout, nullptr, _IONBF, 0);
    SDL_SetMainReady();
    if (SDL_Init(SDL_INIT_GAMECONTROLLER) != 0) {
        std::printf("SDL: %s\n", SDL_GetError());
        return 1;
    }
    SDL_version v;
    SDL_GetVersion(&v);
    std::printf("SDL %d.%d.%d\n", v.major, v.minor, v.patch);
    for (int i = 0; i < SDL_NumJoysticks(); ++i)
        std::printf("note: a real controller is connected (%s); the checks below assume it is idle\n", SDL_JoystickNameForIndex(i));
    ps2::iop::sio2::reset();
    if (wheel::enabled()) {
        wheel_controls();
        SDL_Quit();
        std::printf("wheel test: %d checks, %d failed\n", g_checks, g_failed);
        return g_failed ? 1 : 0;
    }
    pump();

    std::printf("port 1 with no controller (the keyboard drives it)\n");
    {
        const auto a = exchange(0, {0x01, 0x42, 0x00, 0x00, 0x00});
        check(a[1] == 0x41 && a[2] == 0x5A, "port 1 answers as a digital pad: %02X %02X", a[1], a[2]);
        check(buttons(a) == 0, "no button pressed: %04X", buttons(a));
    }

    std::printf("controller A plugged in\n");
    plug(0);
    pump();
    check(SDL_NumJoysticks() >= 1 && SDL_IsGameController(SDL_NumJoysticks() - 1), "SDL sees it as a game controller");
    set_up_pad(0);
    if (argc == 2 && std::string(argv[1]) == "--graphics") {
        if (!SDL_getenv("PS2_ENHANCED_SETTINGS") || !g_virtual[0].joystick) return 1;
        graphics_controls();
        unplug(0);
        pump();
        SDL_Quit();
        std::printf("graphics controls: %d checks, %d failed\n", g_checks, g_failed);
        return g_failed ? 1 : 0;
    }
    {
        const auto a = poll_state(0);
        check(a[1] == 0x79, "the pad driver switched port 1 to analog with pressure: mode %02X", a[1]);
        check(buttons(a) == 0 && a[5] == 0x80 && a[6] == 0x80 && a[7] == 0x80 && a[8] == 0x80, "at rest: buttons %04X, sticks %02X %02X %02X %02X",
              buttons(a), a[5], a[6], a[7], a[8]);
    }

    std::printf("each button\n");
    for (const Expect &e : kButtons) {
        button(0, e.sdl, true);
        // the window holds Select back for 300 ms (the quick menu is Select, then Start), then gives it to the game
        if (e.sdl == SDL_CONTROLLER_BUTTON_BACK) {
            SDL_Delay(320);
            pump();
        }
        const auto a = poll_state(0);
        const bool pressure_ok = e.pressure < 0 || a[9 + e.pressure] == 0xFF;
        int others = 0;
        for (int i = 0; i < 12; ++i)
            if (i != e.pressure && a[9 + i]) ++others;
        check(buttons(a) == (1u << e.bit) && pressure_ok && !others, "%-24s buttons %04X%s", e.name, buttons(a),
              e.pressure < 0 ? "" : (std::string(", pressure ") + std::to_string(a[9 + e.pressure])).c_str());
        button(0, e.sdl, false);
        // a Select that was let go is still given to the game for 80 ms
        if (e.sdl == SDL_CONTROLLER_BUTTON_BACK) {
            SDL_Delay(120);
            pump();
        }
        check(buttons(poll_state(0)) == 0, "%-24s released", e.name);
    }
    button(0, SDL_CONTROLLER_BUTTON_GUIDE, true);
    // the Guide / Xbox / PS button has no PS2 button; it opens the quick menu (since 2026-10-26), which keeps every button from the game
    // until it is closed, and pressing Guide again closes it
    check(buttons(poll_state(0)) == 0, "Guide/Xbox/PS button: no PS2 button (it has none; it opens the quick menu)");
    button(0, SDL_CONTROLLER_BUTTON_GUIDE, false);
    button(0, SDL_CONTROLLER_BUTTON_A, true);
    check(buttons(poll_state(0)) == 0, "quick menu open: the game gets no button");
    button(0, SDL_CONTROLLER_BUTTON_A, false);
    button(0, SDL_CONTROLLER_BUTTON_GUIDE, true);
    button(0, SDL_CONTROLLER_BUTTON_GUIDE, false);

    const char *profile = SDL_getenv("PS2_PAD_PROFILE");
    const bool racing = profile && std::string(profile) == "racing-triggers";
    std::printf("triggers with pressure (%s layout)\n", racing ? "racing" : "classic");
    for (const auto &[sdl, name, bit, index] : {
             std::tuple{SDL_CONTROLLER_AXIS_TRIGGERLEFT, racing ? "LT -> square" : "LT -> L2", racing ? 15 : 8, racing ? 16 : 19},
             std::tuple{SDL_CONTROLLER_AXIS_TRIGGERRIGHT, racing ? "RT -> cross" : "RT -> R2", racing ? 14 : 9, racing ? 15 : 20}}) {
        for (const int value : {1000, 8192, 16384, 32767}) {
            trigger(0, sdl, value);
            const auto a = poll_state(0);
            const bool down = value > 2000;
            const int want = down ? std::max(1, value * 255 / 32767) : 0;
            const int got = a[index];
            check(buttons(a) == (down ? (1u << bit) : 0u) && (value == 32767 ? got == 255 : std::abs(got - want) <= 2), "%s at %5d: %s, pressure %3d (expected about %d)", name, value,
                  (buttons(a) >> bit) & 1u ? "pressed" : "not pressed", got, want);
        }
        trigger(0, sdl, 0);
        const auto released = poll_state(0);
        check(buttons(released) == 0 && released[index] == 0, "%s released", name);
    }

    if (racing) {
        using ps2::iop::sio2::polled_pedal;
        set_up_pad(0, false);
        const auto analog = [] { return exchange(0, {1, 0x42, 0, 0, 0, 0, 0, 0, 0}); };
        trigger(0, SDL_CONTROLLER_AXIS_TRIGGERRIGHT, 16384);
        trigger(0, SDL_CONTROLLER_AXIS_TRIGGERLEFT, 8192);
        const auto a = analog();
        check(a[1] == 0x73 && buttons(a) == 0xc000 && std::abs(polled_pedal(0, false) - 128) <= 1 &&
              std::abs(polled_pedal(0, true) - 64) <= 1 && !polled_pedal(1, false), "mode 73: both analog demands, port 1 only");
#if defined(AM_US) || defined(AM_PAL)
        // A synthetic car with the stock Cross/Square bindings. Exercise
        // the same entry points that are inserted into the local translation.
        constexpr unsigned car = 0x600000, pad = 0x601000;
#ifdef AM_US
        constexpr unsigned players = 0x53f170, driver = 0x6f0;
#else
        constexpr unsigned players = 0x5105c0, driver = 0x6e0;
#endif
        ps2::st32(players, car);
        ps2::st32(car + driver - 28, pad);
        ps2::st32(pad + 8, 0x110);
        ps2::st8(car + 298, 12);
        ps2::st8(car + 299, 127);
        am_pedals::limit(car, false);
        am_pedals::limit(car, true);
        check(ps2::ld8(car + 298) == 12 && ps2::ld8(car + 299) == 32, "retain throttle rise and cap brake independently");
        ps2::st8(car + 298, 127);
        ps2::st8(car + driver + 1, 1);
        am_pedals::limit(car, false);
        check(ps2::ld8(car + 298) == 127, "automatic driver ignores partial pedal");
        ps2::st8(car + driver + 1, 0);
        ps2::st32(pad + 8, 0x100);
        am_pedals::limit(car, false);
        check(ps2::ld8(car + 298) == 127, "inactive accelerator action left alone");
        ps2::st32(pad + 8, 0x110);
        am_pedals::limit(car, false);
        check(std::abs(ps2::ld8(car + 298) - 64) <= 1, "human player: cap held throttle at half travel");
#endif
        button(0, SDL_CONTROLLER_BUTTON_A, true);
        check(polled_pedal(0, false) < 255, "pressure changes only at the guest poll");
        analog();
        check(polled_pedal(0, false) == 255, "mode 73: digital Cross takes precedence");
        button(0, SDL_CONTROLLER_BUTTON_A, false);
        trigger(0, SDL_CONTROLLER_AXIS_TRIGGERLEFT, 0);
        trigger(0, SDL_CONTROLLER_AXIS_TRIGGERRIGHT, 0);
        check(!buttons(analog()) && !polled_pedal(0, false) && !polled_pedal(0, true), "mode 73: both released");
        set_up_pad(0);
        trigger(0, SDL_CONTROLLER_AXIS_TRIGGERRIGHT, 16384);
        button(0, SDL_CONTROLLER_BUTTON_A, true);
        const auto combined = poll_state(0);
        check(buttons(combined) == (1u << 14) && combined[15] == 255, "face button takes precedence over partial trigger");
        button(0, SDL_CONTROLLER_BUTTON_A, false);
        const auto trigger_only = poll_state(0);
        check(buttons(trigger_only) == (1u << 14) && std::abs(trigger_only[15] - 127) <= 2, "releasing face button restores trigger pressure");
        check(!polled_pedal(0, false), "mode 79 uses its own pressure bytes");
        trigger(0, SDL_CONTROLLER_AXIS_TRIGGERRIGHT, 0);
        trigger(0, SDL_CONTROLLER_AXIS_TRIGGERLEFT, 8192);
        button(0, SDL_CONTROLLER_BUTTON_X, true);
        check(poll_state(0)[16] == 255, "Square overrides partial braking");
        trigger(0, SDL_CONTROLLER_AXIS_TRIGGERLEFT, 0);
        check(poll_state(0)[16] == 255, "releasing brake keeps Square");
        button(0, SDL_CONTROLLER_BUTTON_X, false);
        button(0, SDL_CONTROLLER_BUTTON_RIGHTSTICK, true);
        trigger(0, SDL_CONTROLLER_AXIS_TRIGGERLEFT, 32767);
        trigger(0, SDL_CONTROLLER_AXIS_TRIGGERRIGHT, 16384);
        const auto original = poll_state(0);
        check(original[19] == 255 && std::abs(original[20] - 127) <= 2 && !original[15] && !original[16], "R3 selects L2/R2");
        trigger(0, SDL_CONTROLLER_AXIS_TRIGGERLEFT, 0);
        button(0, SDL_CONTROLLER_BUTTON_RIGHTSTICK, false);
        check(buttons(poll_state(0)) == (1u << 9), "releasing R3 first keeps R2 without accelerating");
        trigger(0, SDL_CONTROLLER_AXIS_TRIGGERRIGHT, 0);
        check(!buttons(poll_state(0)), "both release orders return to neutral");
    }

    std::printf("sticks\n");
    struct StickCase {
        SDL_GameControllerAxis sdl;
        const char *name;
        int byte;
    };
    for (const StickCase &s : {StickCase{SDL_CONTROLLER_AXIS_LEFTX, "left stick x", 7}, StickCase{SDL_CONTROLLER_AXIS_LEFTY, "left stick y", 8},
                               StickCase{SDL_CONTROLLER_AXIS_RIGHTX, "right stick x", 5}, StickCase{SDL_CONTROLLER_AXIS_RIGHTY, "right stick y", 6}}) {
        std::string seen;
        bool ok = true;
        for (const auto &[value, want] : {std::pair{-32768, 0x00}, std::pair{-16384, 0x40}, std::pair{0, 0x80}, std::pair{16384, 0xC0}, std::pair{32767, 0xFF}}) {
            axis(0, s.sdl, value);
            const auto a = poll_state(0);
            ok = ok && a[s.byte] == want && buttons(a) == 0;
            for (int b = 5; b <= 8; ++b)
                if (b != s.byte && a[b] != 0x80) ok = false;
            char text[16];
            std::snprintf(text, sizeof text, " %02X", a[s.byte]);
            seen += text;
        }
        axis(0, s.sdl, 0);
        check(ok, "%-14s from full left/up to full right/down:%s (expected 00 40 80 C0 FF, the others stay 80)", s.name, seen.c_str());
    }

    std::printf("rumble\n");
    {
        poll_state(0, 1, 0xC0);
        pump();
        check(g_virtual[0].rumbles > 0 && g_virtual[0].high == 0xFFFF && std::abs(g_virtual[0].low - static_cast<int>(std::sqrt(0xC0 / 255.0) * 65535.0)) < 64,
              "game asks for small motor on, large motor 0xC0: the controller gets low %u high %u", g_virtual[0].low, g_virtual[0].high);
        poll_state(0, 0, 0);
        pump();
        check(g_virtual[0].low == 0 && g_virtual[0].high == 0, "game stops the motors: low %u high %u", g_virtual[0].low, g_virtual[0].high);
        poll_state(0, 1, 0xFF);
        pump();
        unplug(0);
        pump();
        const int before = g_virtual[0].rumbles;
        poll_state(0, 1, 0xFF);
        pump();
        check(g_virtual[0].rumbles == before, "rumble request after the controller was pulled out: nothing sent, no crash");
        poll_state(0, 0, 0);
    }

    std::printf("hot-plug\n");
    {
        plug(0);
        pump();
        button(0, SDL_CONTROLLER_BUTTON_A, true);
        check(buttons(poll_state(0)) == (1u << 14), "plugged in again while running: A -> cross works");
        unplug(0);
        pump();
        const auto a = poll_state(0);
        check(buttons(a) == 0 && a[7] == 0x80, "pulled out while A was held: no button stays stuck (%04X)", buttons(a));
        plug(0);
        pump();
        axis(0, SDL_CONTROLLER_AXIS_LEFTX, -32768);
        check(poll_state(0)[7] == 0x00, "plugged in a third time: the left stick works");
        axis(0, SDL_CONTROLLER_AXIS_LEFTX, 0);
    }

    std::printf("second controller\n");
    {
        const auto before = exchange(1, {0x01, 0x42, 0x00, 0x00, 0x00});
        check(before[1] == 0xFF, "port 2 is empty before: %02X", before[1]);
        plug(1);
        pump();
        const auto digital = exchange(1, {0x01, 0x42, 0x00, 0x00, 0x00});
        check(digital[1] == 0x41, "controller B plugged in: port 2 answers (%02X)", digital[1]);
        set_up_pad(1);
        button(1, SDL_CONTROLLER_BUTTON_B, true);
        const auto a = poll_state(1), b = poll_state(0);
        check(buttons(a) == (1u << 13) && buttons(b) == 0, "B on controller B: port 2 circle (%04X), port 1 nothing (%04X)", buttons(a), buttons(b));
        button(1, SDL_CONTROLLER_BUTTON_B, false);
        button(0, SDL_CONTROLLER_BUTTON_Y, true);
        check(buttons(poll_state(0)) == (1u << 12) && buttons(poll_state(1)) == 0, "Y on controller A: port 1 triangle, port 2 nothing");
        button(0, SDL_CONTROLLER_BUTTON_Y, false);
        poll_state(1, 1, 0x80);
        pump();
        check(g_virtual[1].rumbles > 0 && g_virtual[0].low == 0, "rumble for port 2 goes to controller B only: B low %u high %u, A low %u", g_virtual[1].low,
              g_virtual[1].high, g_virtual[0].low);
        poll_state(1, 0, 0);
        unplug(1);
        pump();
        check(exchange(1, {0x01, 0x42, 0x00, 0x00, 0x00})[1] == 0xFF, "controller B pulled out: port 2 is empty again");
        check(buttons(poll_state(0)) == 0 && poll_state(0)[1] == 0x79, "port 1 is not disturbed");
    }

    remap_controls(racing);
    unplug(0);
    pump();
    test_start_hint();
    std::printf("pad test: %d checks, %d failed\n", g_checks, g_failed);
    SDL_Quit();
    return g_failed ? 1 : 0;
}
