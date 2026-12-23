// Compare submitted SDL readbacks to a synchronous display of the same
// GS samples. Change layout on every submission, before collecting it.
#include "gs/field_history.hpp"
#include "gs/gpu/gpu.hpp"
#include <cstdio>
#include <cstdlib>
#include <random>

int main() {
    using namespace ps2::gs;
    init();
    if (gpu::mode() != gpu::Mode::primary) return 77;
    const unsigned scale = std::getenv("PS2_SCALE") ? std::atoi(std::getenv("PS2_SCALE")) : 1;
    if (scale < 1 || scale > 4) return 2;
    std::mt19937 rnd(109);
    std::vector<std::uint32_t> vram(kMemorySize / 4 * scale * scale);
    for (auto &v : vram) v = rnd();
    gpu::write_state(vram, scale, {});
    FieldHistory history;
    std::vector<std::uint32_t> expected, pixels;
    unsigned w = 0, h = 0, prev_width = 0, prev_height = 0;
    bool prev_field = false, prev_packed = false;
    unsigned packed = 0;
    for (unsigned i = 0; i <= 32; ++i) {
        gpu::DisplaySource src{0, 2, 0, i, 3 * i, 64 + (i % 3), 48u + (i % 4 == 3), i % 4 != 0, {}};
        bool paired = false, field = false;
        const bool got = gpu::display_async(src, pixels, w, h, paired, field);
        if (got != (i != 0)) return 3;
        if (got) {
            if (w != prev_width || h != prev_height || field != prev_field || paired != prev_packed) return 4;
            packed += paired;
            history.process(pixels, w, paired, false);
            if (pixels != expected) {
                std::fprintf(stderr, "Display copy mismatch at %u: %ux%u, paired=%u\n", i, w, h, paired);
                return 5;
            }
        }
        gpu::wait_idle();
        gpu::display(src, expected, prev_width, prev_height);
        prev_field = src.halved;
        prev_packed = scale >= 3 && prev_field && !(src.height & 1);
        if (expected.empty() || expected.front() == expected.back()) return 6;
    }
    gpu::wait_idle();
    std::printf("PASS 32 asynchronous pictures at %ux, %u packed\n", scale, packed);
}
