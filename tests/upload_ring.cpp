#include "gs/gpu/upload_ring.hpp"
#include <array>
#include <cstdio>
#include <deque>
#include <random>

int main() {
    struct Entry { unsigned offset, words, serial; };
    constexpr unsigned capacity = 256;
    std::deque<Entry> ring;
    unsigned head = 0, serial = 1;
    auto insert = [&](unsigned words) {
        if (!ps2::gs::gpu::reserve_upload(ring, head, words, capacity, [&] {
                if (ring.front().serial == serial) return false;
                ring.pop_front();
                return true;
            })) return false;
        ring.push_back({head, words, serial});
        head += words;
        return true;
    };
    for (int i = 0; i < 16; ++i)
        if (!insert(16)) return 1;
    if (ring.size() != 16 || insert(1)) return 2;
    ++serial;
    if (!insert(16) || ring.size() != 16) return 3;

    // Compare against a flat occupancy map and pin random earlier entries
    // as if they were referenced again by a pending GPU submission.
    std::mt19937 rng(173);
    for (unsigned i = 0; i < 50000; ++i) {
        if (rng() % 3 == 0) ring[rng() % ring.size()].serial = serial;
        const unsigned n = 1 + rng() % 64;
        const unsigned pos = head + n > capacity ? 0 : head;
        std::array<bool, capacity> pinned{};
        for (auto e : ring)
            if (e.serial == serial)
                for (unsigned j = e.offset; j < e.offset + e.words; ++j) pinned[j] = true;
        bool blocked = false;
        for (unsigned j = head; j < (pos == head ? head + n : capacity + n); ++j)
            if (pinned[j % capacity]) blocked = true;
        if (insert(n) == blocked) return 4;
        if (blocked) {
            ++serial;
            if (!insert(n)) return 5;
        }
        if (ring.back().offset != pos) return 6;
        std::array<bool, capacity> used{};
        for (auto e : ring) {
            if (e.offset + e.words > capacity) return 7;
            for (unsigned j = e.offset; j < e.offset + e.words; ++j) {
                if (used[j]) return 8;
                used[j] = true;
            }
        }
        if (rng() % 11 == 0) ++serial;
    }
    std::puts("PASS 50000 uploads, in-flight references and wrap");
}
