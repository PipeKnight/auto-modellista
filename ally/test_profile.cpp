#include "ally_game.hpp"
#include "ally_steering.hpp"
#include <cassert>
#include <iostream>
#include <filesystem>
namespace ps2 { uint8_t g_ram[0x2000000]{}; }

// Invoke in a private temporary directory with a new filename.
int main(int argc, char** argv) {
    using namespace ally_game;
    assert(argc == 2 && !std::filesystem::exists(argv[1]));
    ps2::os::set_env("AM_PROFILE_PATH", argv[1]);
    // Matched US race capture, frame 5010. A factor-of-ten error leaves
    // steering at full travel even at highway speeds.
    constexpr uint32_t car = 0x534110, sample = 0x42e77f4e;
    std::memcpy(ps2::g_ram+0x53f170, &car, sizeof(car));
    std::memcpy(ps2::g_ram+car+0x17c, &sample, sizeof(sample));
    frame();
    assert(road_speed.load() == 115);
    assert(ally::Steering::curve(1, road_speed.load()) < 0.82);
    std::memset(ps2::g_ram+0x53f170, 0, sizeof(car));
    frame();
    assert(road_speed.load() == 0);
    constexpr uint32_t buffer = 0x1000000;
    std::memcpy(ps2::g_ram+0x54a6b0, &buffer, sizeof(buffer));
    checkpoint();
    assert(!std::filesystem::exists(argv[1]));
    before_load(); after_load();
    for (auto b : blocks) {
        ps2::g_ram[b.address] = 0x42;
        ps2::g_ram[b.address+b.length-1] = 0x91;
    }
    checkpoint();
    const auto expected = saved;
    first_load = true;
    before_load();
    assert(std::memcmp(card_buffer(), expected.data(), profile_size) == 0);
    after_load();

    // An independently changed card supersedes the automatic copy.
    std::memset(card_buffer(), 0x19, profile_size);
    first_load = true;
    before_load();
    assert(card_buffer()[0] == 0x19 && card_buffer()[profile_size-1] == 0x19);
    after_load(); after_pack(); checkpoint();
    assert(written);

    // Damaged or partial files must never replace valid native data.
    const auto f = std::fopen(argv[1], "wb");
    assert(f);
    std::fputc(0, f);
    std::fclose(f);
    first_load = true;
    before_load();
    assert(card_buffer()[0] == 0x19 && card_buffer()[profile_size-1] == 0x19);
    std::filesystem::remove(argv[1]);
    std::cout << "PASS: all eleven data blocks, newer card and interrupted save\n";
}
