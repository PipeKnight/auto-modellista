// Optional hardware test. Each read is compared to the original guest
// words, including a depth transfer queued at the previous resolution.
#include "gs/gpu/gpu.hpp"
#include "ps2/os.hpp"
#include <cstdio>
#include <random>
#include <string>

int main() {
    using namespace ps2::gs;
    const auto fault = ps2::os::env("PS2_TEST_SCALE_FAIL");
    init();
    if (gpu::mode() != gpu::Mode::primary) return 77;
    const auto initial = gpu::current_scale();
    if (initial != (fault.starts_with("boot:") ? 1u : 2u)) return 1;
    std::mt19937 rnd(586);
    std::vector<std::uint32_t> vram(kMemorySize / 4 * initial * initial), clut(512), raw(kMemorySize / 4);
    for (auto &v : clut) v = rnd();
    for (auto &v : vram) v = rnd();
    for (unsigned i = 0; i < raw.size(); ++i) raw[i] = vram[i * initial * initial];
    gpu::write_state(vram, initial, clut);
    gpu::trip_save(0, 0, kMemorySize);
    auto verify = [&](unsigned expected, bool original) {
        std::vector<std::uint32_t> read, palette;
        unsigned scale = 0;
        gpu::read_state(read, scale, palette);
        if (scale != expected || palette != clut || read.size() != raw.size() * scale * scale) return false;
        if (original) return read == vram;
        for (unsigned i = 0; i < read.size(); ++i)
            if (read[i] != raw[i / (scale * scale)]) return false;
        return true;
    };
    if (gpu::change_scale(0) || gpu::change_scale(5) || !verify(initial, true)) return 2;
    if (fault.starts_with("live:")) {
        if (gpu::change_scale(3) || !verify(initial, true)) return 3;
        ps2::os::set_env("PS2_TEST_SCALE_FAIL", "");
    }
    std::vector<std::uint32_t> picture, depth(raw.size());
    unsigned w = 0, h = 0;
    bool packed = false, field = false;
    for (auto scale : {1u, 3u, 4u, 2u, 1u}) {
        if (scale == gpu::current_scale()) continue;
        gpu::DisplaySource src{0, 1, 0, 0, 0, 64, 32, true, {}};
        gpu::display_async(src, picture, w, h, packed, field);
        if (!gpu::change_scale(scale) || !verify(scale, false)) return 4;
        if (gpu::display_async(src, picture, w, h, packed, field)) return 5;
        gpu::wait_idle();
        if (!gpu::display_async(src, picture, w, h, packed, field) || w != 64 * scale || h != 32 * scale) return 6;
        gpu::trip_read(0, kMemorySize, reinterpret_cast<std::uint8_t *>(depth.data()));
        if (depth != raw) return 7;
    }
    gpu::wait_idle();
    std::printf("PASS scale transitions, VRAM, CLUT, old depth ticket, SDL ring, fault=%s\n", fault.c_str());
}
