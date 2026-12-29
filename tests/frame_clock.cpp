// The clock used without a sound device keeps the game's speed (no game data, nothing waits: the time is simulated).
#include "frame_clock.hpp"
#include <cstdio>
#include <cstdlib>

static int g_failed = 0;
static void expect(bool good, const char *what, double value) {
    std::printf("%s %s (%.3f)\n", good ? "ok  " : "FAIL", what, value);
    g_failed += !good;
}

// Pictures a second over 6,000 pictures that take `work` ns, when a wait ends up to `early` ns too soon or up to `late` ns too late.
static double rate(std::uint64_t work, std::uint64_t early, std::uint64_t late) {
    const std::uint64_t period = 1000000000 / 60, start = 5000000000;
    std::uint64_t now = start, last = 0, seed = 1;
    for (int i = 0; i < 6000; ++i) {
        now += work;
        if (next_picture_due(last, now, period)) {
            seed = seed * 6364136223846793005u + 1442695040888963407u;
            const std::uint64_t wake = last - early + (seed >> 33) % (early + late + 1);
            if (now < wake) now = wake;
        }
    }
    return 6000e9 / static_cast<double>(now - start);
}

int main() {
    const auto near = [](double a, double b) { return a > b - 0.03 && a < b + 0.03; };
    double r = rate(300000, 0, 0);
    expect(near(r, 60), "short pictures, exact waits", r);
    r = rate(300000, 999999, 0);
    expect(near(r, 60), "short pictures, waits that end up to 1 ms early", r);
    r = rate(300000, 0, 3000000);
    expect(near(r, 60), "short pictures, waits that end up to 3 ms late", r);
    r = rate(12000000, 999999, 3000000);
    expect(near(r, 60), "long pictures, both", r);
    r = rate(25000000, 0, 0);
    expect(near(r, 40), "a computer that is too slow is not held back", r);

    std::uint64_t last = 1000;
    expect(!next_picture_due(last, 1000 + 2 * 500, 500) && last == 2000, "two pictures late: counts again from now", static_cast<double>(last));
    expect(next_picture_due(last, 1900, 500) && last == 2500, "ready before the last one was due: still waits", static_cast<double>(last));
    return g_failed != 0;
}
