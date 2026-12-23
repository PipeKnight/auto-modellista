#pragma once
#include <algorithm>
#include <array>

// One downshift per launch. Do not mix loading stalls, paused time or
// samples collected on opposite sides of the PAL refresh selector.
class AutoScale {
    std::array<double, 256> samples{};
    unsigned count = 0, slow = 0;
    double elapsed = 0;
    bool last_pal = false;
public:
    bool enabled = false;

    void reset() { count = slow = 0; elapsed = 0; }
    bool observe(double ms, bool pal) {
        if (!enabled) return false;
        if (pal != last_pal) {
            reset();
            last_pal = pal;
        }
        if (!(ms > 0 && ms <= 100) || count == samples.size()) {
            reset();
            return false;
        }
        samples[count++] = ms;
        elapsed += ms;
        if (elapsed < 1000) return false;
        std::sort(samples.begin(), samples.begin() + count);
        const double median = (samples[(count - 1) / 2] + samples[count / 2]) * 0.5;
        slow = median > 1030.0 / (pal ? 50 : 60) ? slow + 1 : 0;
        elapsed = count = 0;
        if (slow < 2) return false;
        enabled = false;
        return true;
    }
};
