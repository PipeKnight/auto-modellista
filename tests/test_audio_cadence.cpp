#include "stretch.hpp"
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <vector>
using namespace ps2sound;
// Feed PAL or NTSC audio in frame-sized bursts at a slower, steady host rate.
// After two seconds of settling, compare the tempo against the production rate.
static int cadence(int fps, int rate, int block) {
    PipeConfig config;
    SoundPipe pipe(config);
    const int count = kRate / fps;
    std::vector<std::int16_t> tone(count * 2, 1000), out(block * 2);
    int input = 0;
    double sum = 0, mean = 0, worst = 0, jump = 0, before = 1, high = 0;
    int n = 0;
    for (int t = 0; t < kRate * 8; t += block) {
        while (input <= t) {
            pipe.push(tone.data(), count, input / double(kRate));
            pipe.frame(input / double(kRate));
            input += int(std::round(kRate / double(rate)));
        }
        pipe.render(out.data(), block, t / double(kRate));
        double tempo = pipe.tempo();
        if (t >= 2 * kRate) {
            const double error = std::abs(tempo - rate / double(fps));
            worst = std::max(worst, error);
            jump = std::max(jump, std::abs(tempo - before));
            sum += error * error;
            mean += tempo;
            high = std::max(high, pipe.queued_ms());
            n++;
        }
        before = tempo;
    }
    const auto st = pipe.stats();
    std::printf("%d %d %d %.4f %.4f %.4f %.4f %.0f %d %d\n", fps, rate, block, mean / n, std::sqrt(sum / n),
                worst, jump, high, int(st.dry), int(st.dropped));
    const double rms = std::sqrt(sum / n);
    const double target = rate / double(fps);
    if (st.dry || st.dropped || high > 120 || rms > 0.055 || jump > 0.35)
        return 1;
    if (rate == 40 && (rms > 0.03 || jump > 0.15))
        return 1;
    if (rate == fps && (jump > 0 || mean / n != 1.0))
        return 1;
    return std::abs(mean / n - target) > 0.02;
}
int main() {
    int errors = 0;
    std::puts("fps rate block mean rms worst jump queue_ms dry dropped");
    for (int fps : {50, 60})
        for (int rate : {15, 25, 30, 35, 38, 40, 42, 45, 46, 48, 50, 53, 55, 57, 60})
            if (rate <= fps)
                for (int block : {256, 480, 512, 1024})
                    errors += cadence(fps, rate, block);
    std::printf("failures=%d\n", errors);
    return errors ? 1 : 0;
}