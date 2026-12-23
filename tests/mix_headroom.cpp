// Run against the same header used by both SPU2 backends.
#include "ps2/mix_headroom.hpp"
#include <cassert>
#include <cmath>
#include <initializer_list>
#include <cstdio>

int main() {
    using namespace ps2::mix;
    assert(headroom_db.load() == 0);
    for (int volume : {-32768, -20000, -1, 0, 1, 12345, 32767}) {
        for (int sum = -24 * 32768; sum <= 24 * 32768; sum += 7) {
            assert(master_sample(sum, volume) == std::floor(double(sum) * volume / 32768));
        }
    }
    assert(master_sample(70000, 32767) > 65536);
    assert(master_sample(-70000, 32767) < -65536);
    assert(gain_for(-3) == unity && gain_for(4) == unity);
    assert(attenuate(70954, gain_for(9)) < 32767);
    assert(attenuate(70954, gain_for(6)) > 32767);
    for (int db : {0, 3, 6, 9, 12}) {
        Gain env;
        env.begin(db);
        assert(env.advance() == gain_for(db));
        for (int x = -800000; x <= 800000; x += 13) {
            const int z = attenuate(x, env.current);
            assert(z == -attenuate(-x, env.current));
            assert(std::abs(z) <= std::abs(x));
            if (!db) assert(z == x);
            assert(std::abs(z - x * std::pow(10.0, -db / 20.0)) < 7);
        }
        for (int target : {12, 0, 3, 9, 6}) {
            for (int i = 0; i < 240; ++i) {
                if (i % 32 == 0) env.begin(target);
                const int before = env.current;
                assert(std::abs(env.advance() - before) <= 205);
            }
            assert(env.current == gain_for(target));
        }
    }
    puts("PASS wide master, symmetric pre-clamp gain, unity, bounds and stereo ramp");
}
