// Real generated VU1 libraries, with no game or disc.
#include "ps2/vu_live.hpp"
#include "ps2/os.hpp"
#include "vurecomp_gen.hpp"

#include <chrono>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <map>
#include <thread>

namespace fs = std::filesystem;
namespace live = ps2::vu::live;
using Clock = std::chrono::steady_clock;

int main(int argc, char **argv) {
    if (argc != 2) return 2;
    const std::string mode = argv[1];
    const auto cache = fs::current_path() / ("vu-test-" + mode + "-" + std::to_string(Clock::now().time_since_epoch().count()));
    if (!fs::create_directory(cache)) return 1;
    live::start(ps2::os::utf8(cache));
    if (!live::active()) return 1;
    std::map<std::uint64_t, unsigned> expected;
    const auto queue = [&](unsigned value) {
        ps2::vurecomp::Input in;
        in.code.resize(16384);
        // [E] IADDIU vi3, vi0, value; NOP in the delay slot.
        const std::uint32_t words[] = {0x10030000u | value, 0x400002ffu, 0x8000033cu, 0x000002ffu};
        std::memcpy(in.code.data(), words, sizeof words);
        in.key = ps2::vurecomp::input_key(in);
        expected[in.key] = value;
        live::unknown(in.key, 0, in.code.data());
    };
    queue(73);
    if (mode == "late") {
        const auto start = Clock::now();
        while (!live::ready() && Clock::now() - start < std::chrono::seconds(90))
            std::this_thread::sleep_for(std::chrono::milliseconds(10));
        if (!live::ready()) return 1;
    }
    queue(74);
    queue(74);
    if (mode == "cancel") {
        live::shutdown();
        return live::active() || live::ready();
    }
    const bool success = live::drain();
    if (mode == "failure") return success || live::ready();
    if (!success || live::active()) return 1;
    for (const auto &program : live::take()) {
        ps2::Vu0Regs regs{};
        alignas(16) std::uint8_t memory[16384]{};
        program.function(regs, memory);
        if (!expected.contains(program.key) || regs.vi[3] != expected.at(program.key)) return 1;
        expected.erase(program.key);
    }
    return expected.empty() ? 0 : 1;
}
