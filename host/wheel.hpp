#pragma once
#include "ps2/os.hpp"
#include <SDL.h>
#include <algorithm>
#include <array>
#include <cmath>
#include <filesystem>
#include <fstream>
#include <string>
#include <vector>

// The game still sees a DualShock 2. Keep raw SDL joysticks out of the
// GameController path so that one physical axis cannot be applied twice.
namespace wheel {
struct Device {
    SDL_Joystick *handle;
    std::string id;
    std::vector<int> rest;
};
struct Binding {
    std::string id = "-";
    int index = -1, idle = 0, end = 0;
    bool same(const Binding &b) const { return id == b.id && index == b.index; }
};
struct Profile {
    // Left, right, throttle, brake, L1, R1, Circle, Cross, Start.
    std::array<Binding, 9> map;
    int dead = 3, range = 100;
    bool valid() const {
        if (dead < 0 || dead > 20 || range < 25 || range > 100) return false;
        for (int i = 0; i < 9; ++i) {
            const auto &b = map[i];
            if (i >= 4 && b.id == "-" && b.index == -1) continue;
            if (b.id.size() < 33 || b.index < 0 || b.index > 255 ||
                b.id.size() > 40 || b.id == "-") return false;
            if (i >= 4) continue;
            if (b.idle < -32768 || b.idle > 32767 || b.end < -32768 || b.end > 32767 ||
                std::abs(b.end - b.idle) < 4096) return false;
        }
        auto opposite = [&](int n) {
            auto &a = map[n], &b = map[n+1];
            return a.idle == b.idle && (a.end < a.idle) != (b.end < b.idle);
        };
        return map[0].same(map[1]) && opposite(0) && !map[0].same(map[2]) &&
               !map[0].same(map[3]) && (!map[2].same(map[3]) || opposite(2));
    }
};

inline std::vector<Device> devices;
inline Profile active, draft;
inline std::filesystem::path file;
inline bool ready = false, armed = false;
inline int step = -1;
inline std::string notice;
inline bool enabled() {
    static const bool use = ps2::os::env("PS2_PAD_PROFILE") == "wheel";
    return use;
}
inline void load(const std::filesystem::path &path) {
    file = path;
    armed = ready = false;
    step = -1;
    notice.clear();
    std::ifstream in(file);
    Profile p;
    std::string version;
    if (!(in >> version >> p.dead >> p.range) || version != "wheel-v1") return;
    for (auto &b : p.map) if (!(in >> b.id >> b.index >> b.idle >> b.end)) return;
    if (p.valid()) { active = p; ready = true; }
}
inline bool save() {
    auto tmp = file;
    tmp += ".tmp";
    std::ofstream out(tmp);
    out << "wheel-v1 " << draft.dead << ' ' << draft.range << '\n';
    for (auto &b : draft.map)
        out << b.id << ' ' << b.index << ' ' << b.idle << ' ' << b.end << '\n';
    out.close();
    if (!out) return false;
    std::error_code ec;
    std::filesystem::rename(tmp, file, ec);
    return !ec;
}
inline void close() {
    for (auto &d : devices) SDL_JoystickClose(d.handle);
    devices.clear();
    step = -1;
    armed = false;
}
inline void scan() {
    close();
    for (int i = 0; i < SDL_NumJoysticks(); ++i) {
        auto *j = SDL_JoystickOpen(i);
        if (!j) continue;
        char guid[33] = {};
        SDL_JoystickGetGUIDString(SDL_JoystickGetGUID(j), guid, sizeof(guid));
        int ordinal = 0;
        for (auto &d : devices) if (d.id.compare(0, 32, guid) == 0) ++ordinal;
        devices.push_back({j, std::string(guid) + "-" + std::to_string(ordinal), {}});
    }
    notice.clear();
}
inline Device *find(const Binding &b) {
    for (auto &d : devices)
        if (d.id == b.id && SDL_JoystickGetAttached(d.handle)) return &d;
    return nullptr;
}
inline bool connected() {
    for (int i = 0; i < 4; ++i) {
        const auto &b = active.map[i];
        auto *d = find(b);
        if (!d || b.index >= SDL_JoystickNumAxes(d->handle)) return false;
    }
    return true;
}
inline std::string title() {
    static const char *prompts[] = {
        "Center wheel and release pedals", "Hold left lock", "Hold right lock",
        "Center and hold only full throttle", "Hold only full brake",
        "L1 / left paddle", "R1 / right paddle", "Circle", "Cross / accept", "Start"
    };
    if (step >= 0)
        return "Wheel | " + notice + prompts[step] +
            (step < 5 ? " + F6 | Esc cancels" : " | press button or F6 to skip | Esc cancels");
    if (!notice.empty()) return "Wheel | " + notice;
    if (!ready) return "Wheel | F6 to calibrate in windowed mode";
    if (!connected()) return "Wheel | reconnect wheel and pedals | F6 to calibrate";
    if (!armed) return "Wheel | release both pedals to enable";
    return {};
}
inline void capture() {
    notice.clear();
    if (step < 0) {
        scan();
        draft = Profile{};
        if (ready) {
            draft.dead = active.dead;
            draft.range = active.range;
        }
        step = 0;
        return;
    }
    SDL_JoystickUpdate();
    if (step == 0) {
        if (devices.empty()) { notice = "No devices | "; return; }
        for (auto &d : devices) {
            d.rest.clear();
            for (int i = 0; i < SDL_JoystickNumAxes(d.handle); ++i)
                d.rest.push_back(SDL_JoystickGetAxis(d.handle, i));
        }
    } else if (step <= 4) {
        Binding best;
        int distance = 4095;
        for (auto &d : devices) for (int i = 0; i < static_cast<int>(d.rest.size()); ++i) {
            Binding b{d.id, i, d.rest[i], SDL_JoystickGetAxis(d.handle, i)};
            if (step == 2 && !b.same(draft.map[0])) continue;
            if (step >= 3 && b.same(draft.map[0])) continue;
            int delta = std::abs(b.end - b.idle);
            if (delta > distance) { distance = delta; best = b; }
        }
        if (best.index < 0) { notice = "Move axis further | "; return; }
        draft.map[step-1] = best;
        if (step == 2 && (best.end < best.idle) == (draft.map[0].end < best.idle)) {
            notice = "Use opposite direction | "; return;
        }
        if (step == 4 && !draft.valid()) { notice = "Invalid axes | "; return; }
    }
    if (++step == 10) {
        step = -1;
        active = draft;
        ready = true;
        armed = false;
        if (!save()) notice = "Save failed, session only | F6 to retry";
    }
}
inline bool event(const SDL_Event &e, SDL_Window *window) {
    if (!enabled()) return false;
    if (e.type == SDL_JOYDEVICEADDED || e.type == SDL_JOYDEVICEREMOVED) {
        scan();
        return true;
    }
    if (e.type == SDL_CONTROLLERDEVICEADDED || e.type == SDL_CONTROLLERDEVICEREMOVED ||
        e.type == SDL_CONTROLLERBUTTONDOWN || e.type == SDL_CONTROLLERBUTTONUP ||
        e.type == SDL_CONTROLLERAXISMOTION) return true;
    if (e.type == SDL_KEYDOWN && !e.key.repeat && e.key.keysym.scancode == SDL_SCANCODE_F6)
        capture();
    else if (step < 0) return false;
    else if (e.type == SDL_KEYDOWN && e.key.keysym.scancode == SDL_SCANCODE_ESCAPE) {
        step = -1;
        armed = false;
        notice.clear();
    } else if (step >= 5 && e.type == SDL_JOYBUTTONDOWN) {
        for (auto &d : devices) if (SDL_JoystickInstanceID(d.handle) == e.jbutton.which) {
            for (int i = 4; i < step - 1; ++i)
                if (draft.map[i].id == d.id && draft.map[i].index == e.jbutton.button) {
                    notice = "Already used | ";
                    if (window) SDL_SetWindowTitle(window, title().c_str());
                    return true;
                }
            draft.map[step-1] = {d.id, e.jbutton.button};
            capture();
            break;
        }
    } else return e.type == SDL_KEYDOWN;
    if (window) SDL_SetWindowTitle(window, title().c_str());
    return true;
}
inline void read(std::uint16_t &pressed, std::uint8_t &lx, std::uint8_t &brake, std::uint8_t &gas) {
    if (!ready || step >= 0 || !connected()) { armed = false; return; }
    auto axis = [](int i) {
        const auto &b = active.map[i];
        const int raw = SDL_JoystickGetAxis(find(b)->handle, b.index);
        double deflection = double(raw - b.idle) / (b.end - b.idle);
        const double low = active.dead / 100.0, high = i < 2 ? active.range / 100.0 : 1.0;
        return std::clamp((deflection - low) / (high - low), 0.0, 1.0);
    };
    const int throttle = std::lround(255 * axis(2)), stop = std::lround(255 * axis(3));
    if (!armed && (throttle || stop)) return;
    armed = true;
    const double steering = axis(1) - axis(0);
    if (steering != 0) lx = static_cast<std::uint8_t>(128 + std::lround(steering * (steering > 0 ? 127 : 128)));
    constexpr int bits[] = {10, 11, 13, 14, 3};
    for (int i = 4; i < 9; ++i) {
        const auto &b = active.map[i];
        if (auto *d = find(b); d && b.index < SDL_JoystickNumButtons(d->handle) &&
            SDL_JoystickGetButton(d->handle, b.index)) pressed |= 1u << bits[i-4];
    }
    if (throttle && !(pressed & 0x4000)) { gas = throttle; pressed |= 0x4000; }
    if (stop && !(pressed & 0x8000)) { brake = stop; pressed |= 0x8000; }
}
} // namespace wheel
