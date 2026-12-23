#pragma once

#include "memory.hpp"
#include "os.hpp"

namespace ps2::iop::sio2 {
// Pressure from the most recent nine-byte analog poll. Zero means no
// override: the game handles button release and other pad modes itself.
std::uint8_t polled_pedal(unsigned port, bool brake);
}

namespace am_pedals {

// At the exit of the digital ramp, before the game's assists and physics.
// The game adds 12 for Cross or 8 for Square per update up to 127. Keep
// that rise time and limit the demand only while the matching button is on.
inline void limit(std::uint32_t car, bool brake) {
#if defined(AM_US) || defined(AM_PAL)
#ifdef AM_US
    constexpr unsigned players = 0x53f170, driver = 0x6f0;
#else
    constexpr unsigned players = 0x5105c0, driver = 0x6e0;
#endif
    static const auto profile = ps2::os::env("PS2_PAD_PROFILE");
    static const bool racing = profile == "racing-triggers" || profile == "wheel";
    if (!racing || car < 0x100000 || car > ps2::kRamSize - driver - 2) return;
    const unsigned port = ps2::ld8(car + driver);
    if (port > 1 || ps2::ld8(car + driver + 1) || ps2::ld32(players + port * 4) != car) return;
    const unsigned pressure = ps2::iop::sio2::polled_pedal(port, brake);
    if (!pressure || pressure == 255) return;
    const unsigned pad = ps2::ld32(car + driver - 28);
    if (pad < 0x100000 || pad > ps2::kRamSize - 12 || !(ps2::ld32(pad + 8) & (brake ? 0x100u : 0x10u))) return;
    const unsigned demand = car + (brake ? 299 : 298);
    const unsigned cap = (pressure * 127 + 127) / 255;
    if (ps2::ld8(demand) > cap) ps2::st8(demand, static_cast<std::uint8_t>(cap));
#else
    (void)car;
    (void)brake;
#endif
}

} // namespace am_pedals
