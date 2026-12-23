#include "ally_game.hpp"
#include "ally_steering.hpp"
#include <cassert>
#include <iostream>
#include <filesystem>
#include <fstream>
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
    const auto bytes = [](const std::string& file) {
        std::ifstream in(ps2::os::path(file), std::ios::binary);
        assert(in);
        return std::string(std::istreambuf_iterator<char>(in), {});
    };
    const auto original = bytes(path());
    const auto previous = path() + ".previous";
    assert(!std::filesystem::exists(previous));
    first_load = true;
    before_load();
    assert(std::memcmp(card_buffer(), expected.data(), profile_size) == 0);
    after_load();
    ps2::g_ram[blocks[0].address] = 0x87;
    checkpoint();
    state_loaded(true);
    assert(ready && !std::filesystem::exists(previous));
    const auto advanced = bytes(path());
    assert(advanced != original);

    // An independently changed card supersedes the automatic copy.
    std::memset(card_buffer(), 0x19, profile_size);
    state_loaded(false);
    ps2::g_ram[blocks[0].address] = 0x99;
    checkpoint();
    assert(!ready && bytes(path()) == advanced);
    first_load = true;
    before_load();
    assert(card_buffer()[0] == 0x19 && card_buffer()[profile_size-1] == 0x19);
    after_load(); after_pack(); checkpoint();
    assert(written && bytes(previous) == advanced);

    // Damaged or partial files must never replace valid native data.
    const auto f = std::fopen(argv[1], "wb");
    assert(f);
    std::fputc(0, f);
    std::fclose(f);
    first_load = true;
    before_load();
    assert(card_buffer()[0] == 0x19 && card_buffer()[profile_size-1] == 0x19);
    after_load();
    checkpoint();
    assert(written && bytes(previous) == advanced && bytes(previous + ".1") == std::string(1, '\0'));
    std::filesystem::remove(previous);
    std::filesystem::remove(previous + ".1");

    // The original Ally writer put live play time at +0x650. The real
    // loader reads +0x670. A migrated file must keep the native word it
    // displaced and a subsequent checkpoint must use the live value.
    constexpr size_t old = 0x210a4 + 0x650, counter = 0x210a4 + 0x670;
    constexpr uint32_t sys = 0x53f190, time = 8764, later = 12001;
    Bytes legacy{};
    std::memcpy(legacy.data()+old, &time, 4);
    Header v1{legacy_magic, 0, 0, digest(card_buffer(), profile_size), 0};
    v1.checksum = signature(v1, legacy);
    {
        std::ofstream out(argv[1], std::ios::binary);
        out.write(reinterpret_cast<const char*>(&v1), sizeof(v1));
        out.write(reinterpret_cast<const char*>(legacy.data()), legacy.size());
        assert(out);
    }
    const auto source = bytes(path());
    first_load = true;
    before_load();
    assert(word(buffer+old) == 0x19191919 && word(buffer+counter) == time);
    after_load();
    std::memcpy(ps2::g_ram+0x3b5a24, &sys, 4);
    std::memcpy(ps2::g_ram+sys+0x58, &later, 4);
    std::memcpy(ps2::g_ram+0x4dd170+0x650, card_buffer()+old, 4);
    checkpoint();
    assert(bytes(previous) == source && bytes(path()).substr(0, 8) == "PROFILE2");
    assert(!std::memcmp(saved.data()+counter, &later, 4));
    assert(!std::memcmp(saved.data()+old, card_buffer()+old, 4));
    std::filesystem::remove(previous);
    std::filesystem::remove(argv[1]);
    std::cout << "PASS: eleven blocks, state/card mismatch, interrupted save and PROFILE1 migration\n";
}
