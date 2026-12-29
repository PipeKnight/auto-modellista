// When does the runtime leave the usual way of uploading? Speeds as measured: 1.2 GB/s in normal play, 2.3 MB/s with the fault.
#include "../runtime/src/gs/gpu/slow_uploads.hpp"
#include <cstdio>

namespace {
int g_failures = 0;
// The number of uploads until the change, or 0 when it never comes. 60 a second unless they take longer.
template <class Bytes, class Time> long mixed(long count, Bytes bytes, Time seconds) {
    SlowUploads s;
    double took = 0;
    for (long i = 1; i <= count; ++i) {
        const double before = took < 1 / 60.0 ? 1 / 60.0 - took : 0;
        took = seconds(i);
        if (s.add(bytes(i), took, before)) return i;
    }
    return 0;
}
template <class Time> long until(double bytes, long count, Time seconds) { return mixed(count, [bytes](long) { return bytes; }, seconds); }
void check(const char *what, long got, long want) {
    if (got != want) { std::printf("FAIL %s: %ld instead of %ld\n", what, got, want); ++g_failures; }
}
}  // namespace

int main() {
    const auto fault = [](double bytes) { return [bytes](long) { return bytes / 2.3e6; }; };
    check("7 MB with the fault", until(7e6, 100, fault(7e6)), 2);
    check("0.5 MB with the fault", until(0.5e6, 100, fault(0.5e6)), 2);
    check("50 KB with the fault", until(50e3, 100, fault(50e3)), 13);
    check("7 MB in normal play", until(7e6, 100000, [](long) { return 7e6 / 1.2e9; }), 0);
    check("1 KB with 30 us of overhead", until(1e3, 1000000, [](long) { return 30e-6; }), 0);
    check("a hiccup of 100 ms at every second upload", until(7e6, 100000, [](long i) { return i % 2 ? 0.1 : 0.006; }), 0);
    check("a pause of a minute during one upload", until(7e6, 1000, [](long i) { return i == 500 ? 60.0 : 0.006; }), 0);
    check("a pause of 0.4 s once a second", until(1e5, 100000, [](long i) { return i % 60 ? 0.0001 : 0.4; }), 0);
    check("a pause of 0.4 s once a second, 7 MB", until(7e6, 100000, [](long i) { return i % 60 ? 0.006 : 0.4; }), 0);
    // the fault in only a part of the uploads
    const auto part = [](double small, double large) { return [=](long i) { return i % 2 ? small : large; }; };
    check("0.1 MB with the fault", until(1e5, 100, fault(1e5)), 7);
    check("0.1 MB with the fault, tiny ones between", mixed(100, part(1e5, 1e3), [](long i) { return i % 2 ? 1e5 / 2.3e6 : 1e3 / 2.3e6; }), 13);
    check("0.1 MB with the fault at every second upload", until(1e5, 100, [](long i) { return i % 2 ? 1e5 / 2.3e6 : 0.0001; }), 27);
    check("0.1 MB with the fault between healthy 7 MB", mixed(100, part(1e5, 7e6), [](long i) { return i % 2 ? 1e5 / 2.3e6 : 0.006; }), 27);
    // a busy computer takes the processor away for 4 to 30 ms, in one of eight uploads
    unsigned seed = 1;
    const auto busy = [&seed](double normal) { return [&seed, normal](long) { seed = seed * 1103515245u + 12345u; const unsigned n = seed >> 16 & 0x7FFF; return normal + (n % 8 ? 0.0 : 0.004 + n % 26 * 0.001); }; };
    check("a busy computer, 0.1 MB", until(1e5, 1000000, busy(0.0002)), 0);
    check("a busy computer, 7 MB at 100 MB/s", until(7e6, 1000000, busy(0.07)), 0);
    check("a slow computer, 7 MB at 60 MB/s", until(7e6, 100000, [](long) { return 7e6 / 60e6; }), 0);
    check("ten hiccups of 20 ms in a row", until(1e5, 10, [](long) { return 0.02; }), 0);
    if (!g_failures) std::puts("slow uploads: all checks passed");
    return g_failures != 0;
}
