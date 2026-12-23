// Compile this test with the candidate backend's host/stretch.cpp.
#include "stretch.hpp"
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <vector>

using namespace ps2sound;
static int check(int gap, int block, bool enabled, double ratio, int fps, bool clocked=false) {
    PipeConfig config;
    config.stretch = enabled;
    config.max_ratio = ratio;
    SoundPipe pipe(config);
    const int count = kRate / fps;
    std::vector<std::int16_t> tone(count * 2), out(block * 2);
    int input = 0;
    auto push = [&](int t) {
        for(int i = 0; i < count; ++i) {
            tone[i*2] = static_cast<short>(12000 * std::sin((input++ % 120) * 6.28318530718 / 120));
            tone[i*2+1] = tone[i*2];
        }
        pipe.push(tone.data(), count, t / double(kRate));
        pipe.frame(t / double(kRate));
    };
    int next = 0, faults = 0;
    if (!clocked) while (!pipe.full()) push(0);
    std::uint64_t initial_stretch = 0;
    int zeros = 0, worst = 0, clipped = 0;
    int previous = 0, crossings = 0;
    for(int t=0; t<kRate*4; t+=block) {
        // A producer can finish a frame in half the nominal interval.
        // Leave the remaining time to the audio clock as in normal playback.
        while (next <= t) {
            if (next >= kRate && next < kRate + gap*48) {
                next = kRate + gap*48;
            } else if (clocked) {
                push(next);
                const double steer = std::clamp((pipe.queued_ms()-90.)/90.*.02, -.01, .01);
                const int interval = int(std::round(count*(1.+steer)));
                pipe.note_wait((interval-count/2)/double(kRate));
                next += interval;
            } else if (pipe.full()) {
                pipe.note_wait(0.001);
                next += 48;
            } else {
                push(next);
                next += count / 2;
            }
        }
        pipe.render(out.data(),block,t / double(kRate));
        if (t < kRate*3/4) {
            initial_stretch = pipe.stats().stretched;
            continue;
        }
        for (int i=0; i<block; ++i) {
            const int v = out[i*2];
            if (t + i >= kRate && t + i < kRate*2 && previous <= 0 && v > 0) ++crossings;
            previous = v;
            if (v != int(out[i*2+1]) || std::abs(v) > 18000) ++clipped;
            zeros = v == 0 ? zeros+1 : 0;
            worst = std::max(worst, zeros);
        }
    }
    const auto stats = pipe.stats();
    std::printf("clock=%d fps=%d block=%d gap=%d stretch=%d limit=%.1f dry=%llu silence=%.1f zeros=%.1f stretched=%.1f min=%.3f queue=%.1f end=%.3f bad=%d pitch=%d\n",
        clocked,fps,block,gap,enabled,ratio,(unsigned long long)stats.dry,stats.silence/48.,worst/48.,stats.stretched/48.,stats.slowest,pipe.queued_ms(),pipe.tempo(),clipped,crossings);
    // The test tone has 400 cycles per second even through a stalled producer.
    if (gap<=150 && enabled && ratio==5 && std::abs(crossings-400)>4) faults++;
    if (!gap && stats.stretched != initial_stretch) faults++;
    if (gap<=150 && enabled && ratio==5 && (stats.dry || worst>5)) faults++;
    if (stats.dropped || pipe.tempo()<0.999 || pipe.queued_ms()>110 || stats.slowest < 1./ratio-0.00001 || clipped) faults++;
    if ((!enabled || ratio==1) && (stats.stretched || !stats.dry)) faults++;
    if (gap>500 && !stats.dry) faults++;
    return faults;
}
// A replay can submit three frames of sound before the first GPU upload completes.
// The first 400 ms pause must not split that burst into two audible pieces.
static int check_start(int fps, int block) {
    PipeConfig config;
    SoundPipe pipe(config);
    const int count = kRate / fps;
    std::vector<std::int16_t> tone(count * 2, 2000), out(block * 2);
    for (int n = 0; n < 3; ++n) {
        pipe.push(tone.data(), count, n / double(fps));
        pipe.frame(n / double(fps));
    }
    for (int t = 0; t < kRate * 2 / 5; t += block)
        pipe.render(out.data(), block, 3.0 / fps + t / double(kRate));
    int faults = pipe.stats().played != 0;
    for (int n = 0; n < 4 && !pipe.full(); ++n) {
        pipe.push(tone.data(), count, 0.5 + n / double(fps));
        pipe.frame(0.5 + n / double(fps));
    }
    pipe.render(out.data(), block, 0.6);
    auto stats = pipe.stats();
    if (stats.dry || stats.dropped || stats.played != static_cast<unsigned>(block)) ++faults;
    return faults;
}

int main() {
    int failed=0;
    for(int fps : {50,60}) for(int block : {256,480,512,1024}) {
        failed+=check_start(fps, block);
        for (int gap : {0, 60, 96, 120, 150, 320, 900}) failed+=check(gap,block,true,5,fps);
        for (int gap : {0, 60, 96, 120, 150, 320, 900}) failed+=check(gap,block,true,5,fps,true);
        failed+=check(150,block,false,5,fps);
        failed+=check(150,block,true,2,fps);
        failed+=check(150,block,true,1,fps);
    }
    std::printf("failures=%d\n",failed);
    return failed?1:0;
}
