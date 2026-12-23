// Real generated VU1 libraries, with no game or disc.
#include "ps2/vu_live.hpp"
#include "ps2/os.hpp"
#include "vurecomp_gen.hpp"
#include "hw.hpp"
#include "vu_micro.hpp"

#include <chrono>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <map>
#include <thread>

namespace fs = std::filesystem;
namespace live = ps2::vu::live;
using Clock = std::chrono::steady_clock;

static int indirect() {
    // Both targets are reached via runtime register values. A cold run
    // interprets the entire chain before the worker builds its first DLL.
    const std::uint32_t words[] = {
        0x4a020800u, 0x000002ffu,  // JALR vi2, vi1
        0x1004004au, 0x000002ffu,  // delay: vi4 = 74
        0x10030049u, 0x400002ffu,  // return: vi3 = 73 [E]
        0x8000033cu, 0x000002ffu,
        0x48001000u, 0x000002ffu,  // JR vi2
        0x1005004bu, 0x000002ffu,  // delay: vi5 = 75
    };
    std::memcpy(ps2::g_vu1_code, words, sizeof words);
    ps2::vu::code_changed(1);
    const auto execute = [] {
        ps2::vu::reset();
        auto &r = ps2::vu::regs(1);
        r.vi[1] = 4;
        ps2::vu::run(1, 0);
        return r.vi[2] == 2 && r.vi[3] == 73 && r.vi[4] == 74 && r.vi[5] == 75;
    };
    if (!execute() || !live::drain()) return 1;
    const auto before = ps2::vu::interpreted_calls();
    if (!before || !execute()) return 1;
    if (ps2::vu::interpreted_calls() != before) {
        std::fprintf(stderr, "Warm JALR/JR still needed the interpreter\n");
        return 1;
    }
    return 0;
}

int main(int argc, char **argv) {
    if (argc != 2) return 2;
    const std::string mode = argv[1];
    if (mode == "indirect" && !ps2::os::set_env("AM_DRAIN_LIVE", "1")) return 1;
    const auto cache = fs::current_path() / ("vu-test-" + mode + "-" + std::to_string(Clock::now().time_since_epoch().count()));
    if (!fs::create_directory(cache)) return 1;
    live::start(ps2::os::utf8(cache));
    if (!live::active()) return 1;
    if (mode == "indirect") return indirect();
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
