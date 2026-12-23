#pragma once

#include <cstdint>
#include <cstring>
#include <vector>

namespace ps2::gs {
// SDL receives full pictures or one row from each identical pair. History
// holds the raw submitted picture, never a blend or the next frame's mode.
class FieldHistory {
    std::vector<std::uint32_t> previous_;
    std::uint32_t width_ = 0;
    bool paired_ = false;

    static void expand(std::vector<std::uint32_t> &pixels, std::size_t width) {
        const auto half = pixels.size();
        pixels.resize(half * 2);
        for (auto end = half; end; end -= width) {
            const auto *src = pixels.data() + end - width;
            auto *dst = pixels.data() + 2 * (end - width);
            std::memcpy(dst + width, src, width * sizeof(*src));
            if (dst != src) std::memcpy(dst, src, width * sizeof(*src));
        }
    }

public:
    void process(std::vector<std::uint32_t> &pixels, std::uint32_t width, bool paired, bool blend) {
        const auto size = pixels.size() * (paired ? 2 : 1);
        const bool same = width && width == width_ && size == previous_.size() * (paired_ ? 2 : 1);
        width_ = width;
        if (!same || !blend) {
            previous_ = pixels;
        } else {
            // Only a transition between storage layouts needs full history.
            if (paired != paired_) {
                if (paired) expand(pixels, width);
                else expand(previous_, width);
            }
            for (std::size_t i = 0; i < pixels.size(); ++i) {
                const auto c = pixels[i], old = previous_[i];
                pixels[i] = (c & old) + (((c ^ old) & 0xFEFEFEFEu) >> 1);
                previous_[i] = c;
            }
            if (paired && !paired_) {
                for (std::size_t i = width; i < size / 2; i += width)
                    std::memcpy(previous_.data() + i, previous_.data() + 2 * i, width * sizeof(pixels[0]));
                previous_.resize(size / 2);
            }
        }
        paired_ = paired;
        if (paired && pixels.size() < size) expand(pixels, width);
    }
};
}
