#pragma once
#include <cstdint>

// The game's clock when no sound device sets the pace. `last` is when the previous picture was due. True: wait until `last`, which is now the
// time this picture is due. False: more than two pictures late (a load, a hold), so count again from now rather than rush to catch up.
// A picture can be ready before the previous one was due (the wait ended early); it then waits longer and no wait is ever left out.
inline bool next_picture_due(std::uint64_t &last, std::uint64_t now, std::uint64_t period) {
    if (last && now < last + 2 * period) {
        last += period;
        return true;
    }
    last = now;
    return false;
}
