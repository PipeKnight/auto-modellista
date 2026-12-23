#pragma once
#include <atomic>
#include <cstdint>

namespace ps2::mix {
// The sum of 24 voices can exceed the range of a single 16-bit sample.
inline std::int32_t master_sample(std::int32_t sum, std::int32_t volume) {
    return static_cast<std::int32_t>((std::int64_t(sum) * volume) >> 15);
}

inline std::atomic<int> headroom_db{0};
constexpr int unity = 65536;
constexpr int gain_for(int db) {
    // Q16, 10^(-dB/20). Invalid requests always restore original volume.
    return db == 3 ? 46396 : db == 6 ? 32846 : db == 9 ? 23253 : db == 12 ? 16462 : unity;
}

struct Gain {
    // Host-only. One envelope for both channels, never applied to guest rings.
    int current = 0, target = 0, remaining = 0;
    void begin(int db) {
        const int next = gain_for(db);
        if (!current) current = next;
        if (next != target) {
            target = next;
            remaining = current == target ? 0 : 240;  // 5 ms at 48 kHz
        }
    }
    int advance() {
        if (remaining) {
            current += (target - current) / remaining;
            --remaining;
        }
        return current;
    }
};

inline std::int32_t attenuate(std::int32_t sample, int gain) {
    if (gain == unity) return sample;
    const auto product = std::int64_t(sample) * gain;
    return static_cast<std::int32_t>((product + (product < 0 ? -unity/2 : unity/2)) / unity);
}
}  // namespace ps2::mix
