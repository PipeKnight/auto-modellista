// Start this executable through the live EE/VU compiler path. Neither
// compile nor link may retain a state file opened by the saving thread.
#include "live_build.hpp"
#include "ps2/os.hpp"
#include <cstdio>
#include <io.h>
#include <fstream>

namespace fs = std::filesystem;

int main(int argc, char **argv) {
    if (argc > 1) {
        const auto handle = reinterpret_cast<HANDLE>(std::strtoull(
            ps2::os::env("AM_TEST_SAVE_HANDLE").c_str(), nullptr, 10));
        wchar_t name[1024]{};
        const DWORD size = GetFinalPathNameByHandleW(handle, name, 1024, 0);
        if (size && size < 1024 && fs::path(name).filename() == "quick.state.tmp") {
            std::fprintf(stderr, "compiler inherited the open quick-state file\n");
            return 2;
        }
        std::puts("stdout redirected");
        std::fprintf(stderr, "stderr redirected\n");
        return 0;
    }

    ps2::live::Job job;
    job.compiler = fs::absolute(argv[0]);
    job.work = fs::current_path() / ("handle test " + std::to_string(GetCurrentProcessId()));
    if (!fs::create_directory(job.work)) return 1;
    job.include_dir = job.work;
    job.sources = {job.work / "probe.cpp"};
    job.library = job.work / "probe.dll";
    job.say = [](const std::string &text) { std::fprintf(stderr, "%s\n", text.c_str()); };
    auto *file = ps2::os::open(ps2::os::utf8(job.work / "quick.state.tmp"), "wb");
    if (!file) return 1;
    const auto value = _get_osfhandle(_fileno(file));
    DWORD flags = 0;
    if (!GetHandleInformation(reinterpret_cast<HANDLE>(value), &flags) || !(flags & HANDLE_FLAG_INHERIT) ||
        !ps2::os::set_env("AM_TEST_SAVE_HANDLE", std::to_string(value))) return 1;
    ps2::live::Timing timing;
    const bool success = ps2::live::compile_and_link(job, timing);
    std::fclose(file);
    std::ifstream log(job.work / "log.txt");
    std::string line;
    int out = 0, err = 0;
    while (std::getline(log, line)) {
        if (line == "stdout redirected") ++out;
        if (line == "stderr redirected") ++err;
    }
    log.close();
    if (!success || out != 2 || err != 2) return 1;
    fs::remove_all(job.work);
    std::puts("PASS: compiler and linker have redirected streams and no quick-state handle");
}
