#pragma once

#include <cstdint>

namespace ps2::gs::gpu {
// Entries are ordered by insertion, not by address. When wrapping, retire
// the tail first. Otherwise only an intersecting entry can block the write.
template<class Ring, class Evict>
bool reserve_upload(const Ring &ring, std::uint32_t &head, std::uint32_t words,
                    std::uint32_t capacity, Evict evict_front) {
    if (head + words > capacity) {
        while (!ring.empty() && ring.front().offset >= head)
            if (!evict_front()) return false;
        head = 0;
    }
    while (!ring.empty() && ring.front().offset < head + words &&
           ring.front().offset + ring.front().words > head)
        if (!evict_front()) return false;
    return true;
}
}
