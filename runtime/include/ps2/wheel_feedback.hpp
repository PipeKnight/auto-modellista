#pragma once
#include "ps2/os.hpp"
#include <algorithm>
#include <array>
#include <atomic>
#include <chrono>
#include <cstdint>
#include <string_view>

// Shared by the IOP and SDL host. No driver calls on the guest thread.
namespace ps2::wheel_usb {
inline int parse(std::string_view s) {
    if (s == "trace")
        return -1;
    if (s.empty() || s.size() > 2 || s.front() == '0')
        return 0;
    int n = 0;
    for (char c : s) {
        if (c < '0' || c > '9')
            return 0;
        n = n * 10 + c - '0';
    }
    return n <= 20 ? n : 0;
}
inline int gain() {
    static const int setting = os::env("PS2_PAD_PROFILE") == "wheel" ? parse(os::env("PS2_WHEEL_FFB")) : 0;
    return setting;
}
inline bool enabled() { return gain() != 0; }
inline std::uint64_t millis() {
    using namespace std::chrono;
    return duration_cast<milliseconds>(steady_clock::now().time_since_epoch()).count();
}
using Byte = std::uint8_t;
using Report = std::array<Byte, 7>;
constexpr std::uint32_t axes(int x, Byte gas, Byte brake) {
    return std::uint32_t(x) | (std::uint32_t(gas) << 16) | (std::uint32_t(brake) << 24);
}
constexpr std::uint32_t pad_axes(std::uint16_t pressed, int lx, int gas, int brake) {
    const int x = lx > 128 ? 511 + (lx - 128) * 512 / 127 : lx * 511 / 128;
    return axes(x, (pressed & 0x4000) ? gas : 0, (pressed & 0x8000) ? brake : 0);
}
constexpr Report report(std::uint32_t v) {
    Byte gas = v >> 16, brake = v >> 24;
    return {Byte(v), Byte((v >> 8) & 3), 0, 255, 8, Byte(255 - gas), Byte(255 - brake)};
}
inline std::atomic<std::uint32_t> input{axes(511, 0, 0)};
inline std::atomic<std::uint64_t> output{0};
inline std::atomic<unsigned> generation{0};
inline std::atomic<bool> ready{false};
inline void silence() {
    ready = false;
    output = 0;
    ++generation;
}

// Logitech short commands. The slot mask is in the high nibble.
// Treat unknown effect downloads as silence, never as a signed force.
struct Mixer {
    std::array<int, 4> levels{};
    unsigned playing = 0;
    static constexpr int level(int b) { return b < 127 ? b - 127 : b > 128 ? b - 128 : 0; }
    int apply(const Byte *p) {
        const unsigned mask = p[0] >> 4, op = p[0] & 15;
        if (op == 3)
            playing &= ~mask;
        if (op == 2)
            playing |= mask;
        if (op == 0 || op == 1 || op == 12) {
            for (int i = 0; i < 4; i++)
                if (mask & (1u << i)) {
                    if (p[1] == 0)
                        levels[i] = level(p[2 + i]);
                    else if (p[1] == 8 && !(i & 1))
                        levels[i] = level(p[2 + i / 2]);
                    else
                        levels[i] = 0;
                }
            if (!op)
                playing &= ~mask;
            else
                playing |= mask;
        }
        int sum = 0;
        for (int i = 0; i < 4; i++)
            if (playing & (1u << i))
                sum += levels[i];
        return std::clamp(sum, -127, 127);
    }
};
constexpr std::uint64_t sample(std::uint64_t now, int force) {
    return (now << 8) | std::uint64_t(force + 127);
}
constexpr int demand(std::uint64_t event, std::uint64_t now, int percent, bool invert) {
    if (!event || percent <= 0 || percent > 20 || now - (event >> 8) > 200)
        return 0;
    const int v = int(event & 255) - 127;
    // LGDEV sends a steady +1 while idle. Keep that bias in the trace,
    // but do not continuously refresh a constant effect at rest.
    if (v >= -1 && v <= 1)
        return 0;
    return v * percent * 32767 / (12700) * (invert ? -1 : 1);
}
} // namespace ps2::wheel_usb
