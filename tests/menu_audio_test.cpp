// Virtual 48 kHz stereo device. No hardware, game or card required.
#include "stretch.hpp"
#include <algorithm>
#include <cassert>
#include <cstdio>

static void tone(std::int16_t *out, std::size_t frames) {
    if (frames) out[0] = 123;
}

int main() {
    ps2sound::PlaybackGate gate;
    for (unsigned mask = 0; mask < 16; ++mask) {
        for (double ms : {0.0, 100.0, 134.99, 135.0, 250.0}) {
            unsigned starts = gate.open(!(mask & 1), mask & 2, mask & 4, !(mask & 8));
            assert(starts == !!mask);
            for (int i = 1; i <= 30; ++i) {
                starts += gate.present(ms);
                assert(starts == unsigned(mask || ms >= 135.0 || i >= 6));
            }
        }
    }
    for (bool stretch : {false, true}) {
        ps2sound::PipeConfig config;
        config.stretch = stretch;
        ps2sound::SoundPipe p(config);
        std::int16_t block[960];
        std::fill_n(block, 960, 4000);
        for (int i = 0; i < 10; ++i) p.push(block, 480, i * .01);
        p.render(block, 480, .1);
        const auto start = p.stats();
        assert(start.played == 480);
        const auto queued = p.queued_ms();
        p.hold_menu_audio(true);
        for (int i = 0; i < 540; ++i) {
            p.render(block, 480, .11 + i * .01, tone);
            assert(block[0] == 123);
            if (!i) assert(block[1] > 0 && block[1] < 4000);
            assert(block[959] == 0);
            if (i) assert(std::all_of(block + 1, block + 960, [](auto s) { return s == 0; }));
        }
        auto held = p.stats();
        std::printf("stretch=%d, menu dry=%llu, silent frames=%llu\n", stretch,
                    (unsigned long long)held.dry, (unsigned long long)held.silence);
        assert(held.dry == 0 && held.silence == 0 && held.played == start.played);
        assert(queued == p.queued_ms() && held.consumed == start.consumed);
        p.hold_menu_audio(false);
        p.note_wait(5.4);
        p.render(block, 480, 5.51);
        assert(p.stats().played == 960 && p.stats().dry == 0);
        assert(block[0] < 4000 && block[959] == 4000);
        // A genuine stop outside the menu must still register.
        for (int i = 0; i < 100; ++i) p.render(block, 480, 5.52 + i * .01);
        assert(p.stats().dry > 0 && p.stats().silence > 0);
        ps2sound::SoundPipe ending(config);
        std::fill_n(block, 960, 4000);
        for (int i = 0; i < 15; ++i) ending.push(block, 480, i * .01);
        for (int i = 0; i < 100; ++i) {
            ending.drain(480);
            ending.render(block, 480, .15 + i * .01);
            if (i < 5) assert(block[959] == 4000 && !ending.shutdown_frames());
            if (ending.shutdown_frames() == 480) assert(block[0] > 0 && block[959] == 0);
            if (ending.shutdown_frames() > 480) assert(std::all_of(block, block + 960, [](auto s) { return !s; }));
        }
        assert(ending.shutdown_frames() && !ending.stats().dry && !ending.stats().silence);

        // F8: a positive old queue, then a negative restored timeline.
        // The next callback must hear the join, not silence or the old queue.
        ps2sound::SoundPipe restored(config);
        std::fill_n(block, 960, 4000);
        for (int i = 0; i < 10; ++i) restored.push(block, 480, i * .01);
        restored.render(block, 480, .1);
        restored.flush();
        std::fill_n(block, 960, -4000);
        for (int i = 0; i < 5; ++i) restored.push(block, 480, .105);
        restored.render(block, 480, .11);
        assert(block[0] > 3800 && block[0] < 4000);
        for (int i = 2; i < 960; ++i) {
            assert(block[i] <= block[i - 2] && block[i - 2] - block[i] < 100);
            if (i >= 192) assert(block[i] == -4000);
        }
        assert(restored.stats().played == 960 && !restored.stats().dry && !restored.stats().silence);
        for (int i = 0; i < 100; ++i) restored.render(block, 480, .12 + i * .01);
        assert(restored.stats().dry && restored.stats().silence);
    }
}
