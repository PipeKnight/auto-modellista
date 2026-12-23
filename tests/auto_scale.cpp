#include "auto_scale.hpp"
#include <cstdio>

int main() {
    for (bool pal : {false, true}) {
        AutoScale a;
        const auto drive = [&](int n, double ms) {
            for (int i = 1; i <= n; ++i) if (a.observe(ms, pal)) return i;
            return 0;
        };
        if (drive(300, 30)) return 1;
        a.enabled = true;
        if (drive(300, pal ? 20.5 : 17.1)) return 2;
        a.reset();
        if (drive(40, 25) || drive(1, 101) || drive(40, 25) || drive(1, 0)) return 3;
        if (drive(40, 25) || drive(100, 10) || drive(79, 25) || !drive(1, 25)) return 4;
        if (drive(300, 25) || a.enabled) return 5;
        a.enabled = true;
        a.reset();
        if (drive(40, 25) || a.observe(25, !pal) || drive(80, 25) != 80) return 6;
    }
    std::puts("PASS 50/60 Hz, loading, pause, recovery, mode change and single downshift");
}
