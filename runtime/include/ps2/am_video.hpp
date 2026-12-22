#pragma once

#include "generated.hpp"
#include "os.hpp"
#include <cstdio>

namespace am_video {

// PeterDelta's SLES-51191 692C87AD 480p patch selects non-interlaced
// SDTV, frame mode, only after the player selects 60 Hz. Keep the choice
// dynamic: the same video routine runs before and after the selector.
inline void configure(ps2::Cpu &c) {
    static const bool enabled = ps2::os::env("AM_PAL_480P") == "1";
    if (!enabled) return;
    const unsigned selector = ps2::ld16(0x011e1f9c);
    std::fprintf(stderr, "[pal] selector %u, interlace %u mode 0x%X field %u\n",
                 selector, c.r[5].h[0], c.r[6].h[0], c.r[7].h[0]);
    if (selector != 1 || c.r[6].h[0] != 2) return;
    ps2::set32(c.r[5], 0);
    ps2::set32(c.r[6], 0x50);
    ps2::set32(c.r[7], 1);
}

} // namespace am_video
