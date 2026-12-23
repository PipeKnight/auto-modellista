// Compare the exact four-lane path to scalar VU0, and the SDL field
// history to per-channel arithmetic on full, uncompressed pictures.
#include "ps2/vu_ops.hpp"
#include "gs/field_history.hpp"
#include <cstdio>
#include <random>

int main() {
    using namespace ps2;
    using namespace ps2::vuops;
    std::mt19937 rng(12345);
    constexpr std::uint32_t edge[] = {0, 1, 0x7fffff, 0x800000, 0x80800000, 0x80000000,
        0x3f800000, 0xbf800000, 0x3fffffff, 0x40000000, 0x40000001, 0x7f7fffff,
        0x7f800000, 0x7fffffff, 0xffffffff, 0xff800000};
    for (unsigned i = 0; i < 1000064; ++i) {
        v4u a{}, b{};
        for (unsigned j = 0; j < 4; ++j) {
            a[j] = i < 64 ? edge[i / 4] : rng();
            b[j] = i < 64 ? edge[(i % 4) * 4 + j] : rng();
        }
        const auto out = vmul_exact(a, b);
        for (unsigned j = 0; j < 4; ++j)
            if (out[j] != fp::mul(a[j], b[j])) {
                std::fprintf(stderr, "Product mismatch: %08x * %08x\n", a[j], b[j]);
                return 1;
            }
    }
    gs::FieldHistory history;
    std::vector<std::uint32_t> previous;
    unsigned stride = 0;
    for (unsigned i = 0; i < 8192; ++i) {
        const unsigned width = (i / 12) % 2 ? 7 : 21;
        const unsigned height = (width == 7 ? 18 : 6) + (i / 64 % 2) * 2;
        const bool paired = rng() & 1, blend = rng() & 1;
        std::vector<std::uint32_t> full(width * height), input(full.size() / (paired ? 2 : 1));
        for (auto &p : input) p = rng();
        for (unsigned j = 0; j < full.size(); ++j)
            full[j] = input[paired ? (j / width / 2) * width + j % width : j];
        auto expected = full;
        if (stride == width && previous.size() == full.size() && blend) {
            for (unsigned j = 0; j < full.size(); ++j) {
                unsigned value = 0;
                for (unsigned shift = 0; shift < 32; shift += 8)
                    value |= ((((full[j] >> shift) & 255) + ((previous[j] >> shift) & 255)) / 2) << shift;
                expected[j] = value;
            }
        }
        history.process(input, width, paired, blend);
        if (input != expected) {
            std::fprintf(stderr, "Field mismatch at %u (%ux%u)\n", i, width, height);
            return 2;
        }
        stride = width;
        previous.swap(full);
    }
    std::puts("PASS 4000256 exact products and 8192 field transitions");
}
