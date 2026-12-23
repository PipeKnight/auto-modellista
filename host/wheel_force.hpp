#pragma once
#include "ps2/wheel_feedback.hpp"
#include <SDL.h>
#include <cstdio>

namespace wheel_force {
namespace usb = ps2::wheel_usb;
struct Motor {
    SDL_Haptic *device = nullptr;
    int effect = -1;
    unsigned session = 0;
    std::uint64_t started = 0, refreshed = 0;
    int last = 0;
    bool invert = false;

    void close() {
        if (device) {
            if (effect >= 0) {
                SDL_HapticStopEffect(device, effect);
                SDL_HapticDestroyEffect(device, effect);
            }
            SDL_HapticClose(device);
            SDL_QuitSubSystem(SDL_INIT_HAPTIC);
        }
        *this = {};
    }
    void fail() {
        std::fprintf(stderr, "[wheel] Force feedback unavailable: %s\n", SDL_GetError());
        close();
    }
    static SDL_HapticEffect constant(int level) {
        SDL_HapticEffect fx{};
        fx.type = SDL_HAPTIC_CONSTANT;
        fx.constant.direction.type = SDL_HAPTIC_CARTESIAN;
        fx.constant.direction.dir[0] = 1;
        fx.constant.level = static_cast<Sint16>(level);
        fx.constant.length = 80; // Driver-side timeout even when the game stalls.
        return fx;
    }
    void arm(SDL_Joystick *steering) {
        if (usb::gain() <= 0 || !usb::ready || device || !steering)
            return;
        session = usb::generation;
        if (SDL_InitSubSystem(SDL_INIT_HAPTIC) != 0)
            return fail();
        device = SDL_HapticOpenFromJoystick(steering);
        if (!device) {
            fail();
            SDL_QuitSubSystem(SDL_INIT_HAPTIC);
            return;
        }
        auto fx = constant(0);
        if (!(SDL_HapticQuery(device) & SDL_HAPTIC_CONSTANT)) {
            SDL_SetError("The steering device has no constant force support");
            return fail();
        }
        effect = SDL_HapticNewEffect(device, &fx);
        if (effect < 0)
            return fail();
        invert = ps2::os::env("PS2_WHEEL_FFB_INVERT") == "1";
        started = usb::millis();
        std::fprintf(stderr, "[wheel] F7 armed at %d%%, inverted=%d\n", usb::gain(), int(invert));
    }
    void drive(std::uint64_t now) {
        if (!device)
            return;
        auto event = usb::output.load();
        if (session != usb::generation || !usb::ready)
            return close();
        int value = (event >> 8) > started ? usb::demand(event, now, usb::gain(), invert) : 0;
        if (!value) {
            if (last && SDL_HapticStopEffect(device, effect) < 0)
                return fail();
        } else if (value != last || now - refreshed >= 35) {
            auto fx = constant(value);
            if ((value != last && SDL_HapticUpdateEffect(device, effect, &fx) < 0) ||
                SDL_HapticRunEffect(device, effect, 1) < 0)
                return fail();
            refreshed = now;
        }
        last = value;
    }
};
inline Motor motor;
inline bool focused(SDL_Window *w) {
    return w && SDL_GetKeyboardFocus() == w && wheel::armed && wheel::step < 0 && wheel::connected();
}
inline void stop() {
    usb::input = usb::axes(511, 0, 0);
    motor.close();
}
inline bool event(const SDL_Event &e, SDL_Window *w, bool menu) {
    if (!usb::enabled())
        return false;
    if (e.type == SDL_QUIT || e.type == SDL_JOYDEVICEADDED || e.type == SDL_JOYDEVICEREMOVED ||
        (e.type == SDL_WINDOWEVENT &&
         (e.window.event == SDL_WINDOWEVENT_FOCUS_LOST || e.window.event == SDL_WINDOWEVENT_MINIMIZED ||
          e.window.event == SDL_WINDOWEVENT_CLOSE)))
        stop();
    if (e.type != SDL_KEYDOWN || e.key.repeat)
        return false;
    auto key = e.key.keysym.scancode;
    if (key == SDL_SCANCODE_F6 || key == SDL_SCANCODE_F8 || key == SDL_SCANCODE_F1 || key == SDL_SCANCODE_F10 ||
        key == SDL_SCANCODE_ESCAPE)
        stop();
    if (key != SDL_SCANCODE_F7)
        return false;
    if (motor.device)
        stop();
    else if (!menu && focused(w)) {
        auto axes = usb::input.load();
        auto *d = wheel::find(wheel::active.map[0]);
        if (d && !(axes >> 16) && std::abs(int(axes & 1023) - 511) < 35)
            motor.arm(d->handle);
    }
    return true;
}
inline void poll(SDL_Window *w, bool blocked, std::uint16_t pressed, int lx, int gas, int brake) {
    if (!usb::enabled())
        return;
    if (blocked || !focused(w))
        return stop();
    usb::input = usb::pad_axes(pressed, lx, gas, brake);
    if (pressed & 8)
        motor.close();
    motor.drive(usb::millis());
}
inline std::string status() {
    if (!usb::enabled())
        return {};
    if (usb::gain() < 0)
        return " | USB trace only";
    if (!usb::ready)
        return " | FFB waiting for game";
    if (!motor.device)
        return " | FFB off (F7)";
    return " | FFB " + std::to_string(usb::gain()) + "% (F7 off)";
}
} // namespace wheel_force
