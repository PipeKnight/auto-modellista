#pragma once
#include "ps2/memory.hpp"
#include "ps2/os.hpp"
#include <vector>
#include <algorithm>
#include <array>
#include <atomic>
#include <cmath>
#include <cstddef>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <string>

namespace ally_game {
// SLUS-20642. These are the same persistent blocks and order used by
// Save_game_data_set and Load_game_data_set. Racing and graphics RAM stay out.
struct Block { unsigned address, length; };
inline constexpr Block blocks[] = {
    {0x503ca0, 0x50}, {0x503c50, 0x48}, {0x502cd0, 0xf78},
    {0x502b90, 0x14}, {0x4f5e90, 0xcd00}, {0x4e2b10, 0x13380},
    {0x4dd170, 0x704}, {0x503f10, 0xaa0}, {0x3b59b0, 0x10},
    {0x4b8240, 0x728}, {0x4b8970, 0x300}
};
inline constexpr size_t profile_size = [] {
    size_t n = 0;
    for (auto b : blocks) n += b.length;
    return n;
}();
static_assert(profile_size == 0x22c80);
using Bytes = std::array<unsigned char, profile_size>;
inline constexpr uint64_t legacy_magic = 0x31454c49464f5250ULL; // PROFILE1
inline constexpr uint64_t magic = 0x32454c49464f5250ULL; // PROFILE2
inline constexpr size_t garage = 0x50+0x48+0xf78+0x14+0xcd00+0x13380;
// Save_game_data_set and Load_game_data_set both address 0x4e0000-10272.
inline constexpr size_t play_time = garage + (0x4dd7e0 - 0x4dd170);
inline constexpr size_t legacy_time = garage + 0x650;
struct Header { uint64_t format, card, last_save, previous_save, checksum; };
inline Header header{magic, 0, 0, 0, 0};
inline Bytes saved{}, current{};
inline bool ready = false, loading = false, written = false, first_load = true;
inline bool preserve_existing = true;
inline unsigned ticks = 0;
inline std::atomic<int> road_speed{0};
inline const std::string& path() {
    static const auto file = ps2::os::env("AM_PROFILE_PATH");
    return file;
}
inline uint32_t word(unsigned a) {
    uint32_t v;
    std::memcpy(&v, ps2::g_ram+a, sizeof(v));
    return v;
}
inline uint64_t digest(const void* data, size_t n, uint64_t h = 14695981039346656037ULL) {
    const auto p = static_cast<const uint8_t*>(data);
    for (size_t i=0; i<n; ++i) h = (h ^ p[i]) * 1099511628211ULL;
    return h;
}
inline uint64_t signature(const Header& h, const Bytes& data) {
    return digest(data.data(), data.size(), digest(&h, offsetof(Header, checksum)));
}
inline uint8_t* card_buffer() {
    const unsigned a = word(0x54a6b0);
    return a >= 0x100000 && a <= 0x2000000-profile_size ? ps2::g_ram+a : nullptr;
}
// A quick state contains RAM, not the card currently in the slot. Do not
// attach an unrelated garage to the active card after rewinding with F8.
inline void state_loaded(bool same_card) {
    if (!ready && !loading) return;
    if (same_card && ready && !loading) return;
    loading = false;
    ready = written = false;
    preserve_existing = true;
    header = {magic, 0, 0, 0, 0};
    std::fprintf(stderr, "[progress] cannot match state to card; waiting for a native load or save\n");
}
// The game has already verified the native card data when it enters its unpacker.
inline void before_load() {
    auto dst = card_buffer();
    if (path().empty() || !dst) return;
    loading = true;
    const auto id = digest(dst, profile_size);
    Header disk{};
    bool restore = false;
    if (first_load) {
        if (FILE* f = ps2::os::open(path(), "rb")) {
            restore = std::fread(&disk, sizeof(disk), 1, f) == 1 &&
                (disk.format == magic || disk.format == legacy_magic) &&
                (id == disk.card || id == disk.last_save || id == disk.previous_save) &&
                std::fread(saved.data(), 1, saved.size(), f) == saved.size() &&
                std::fgetc(f) == EOF && !std::ferror(f) && signature(disk, saved) == disk.checksum;
            std::fclose(f);
        }
    }
    if (first_load) preserve_existing = !restore || disk.format == legacy_magic;
    if (restore && disk.format == legacy_magic) {
        // Ally wrote the live counter 32 bytes before the actual field.
        // Recover the overwritten word from the matching native save.
        uint32_t live, native;
        std::memcpy(&live, saved.data() + legacy_time, sizeof(live));
        std::memcpy(&native, saved.data() + play_time, sizeof(native));
        if (live > native) std::memcpy(saved.data() + play_time, &live, sizeof(live));
        std::memcpy(saved.data() + legacy_time, dst + legacy_time, sizeof(live));
        std::fprintf(stderr, "[progress] upgraded PROFILE1 play counter\n");
    }
    if (restore) std::memcpy(dst, saved.data(), saved.size());
    header = {magic, id, 0, 0, 0};
    written = false;
    first_load = false;
    std::fprintf(stderr, "[progress] %s\n", restore ? "automatic profile restored" : "native card loaded");
}
inline void after_load() {
    if (loading) { ready = true; loading = false; }
}
inline void after_pack() {
    auto src = card_buffer();
    if (path().empty() || !src) return;
    const auto id = digest(src, profile_size);
    if (!ready) { header.card = id; ready = true; }
    if (header.last_save != id) {
        header.previous_save = header.last_save;
        header.last_save = id;
        written = false;
    }
}
// A replaced card, a new game or a damaged checkpoint can leave another
// player's only copy beside the native card. Never overwrite it in place.
inline bool preserve_profile() {
    namespace fs = std::filesystem;
    const auto source = ps2::os::path(path());
    std::error_code ec;
    if (!fs::exists(source, ec)) return !ec;
    for (unsigned i = 0; i < 1000; ++i) {
        auto backup = source;
        backup += ".previous" + (i ? "." + std::to_string(i) : std::string());
        if (fs::copy_file(source, backup, ec)) {
            std::fprintf(stderr, "[progress] previous profile kept as %s\n", ps2::os::utf8(backup.filename()).c_str());
            return true;
        }
        if (ec != std::errc::file_exists) return false;
    }
    return false;
}
inline void checkpoint() {
    if (!ready || loading || path().empty()) return;
    size_t offset = 0;
    for (auto b : blocks) {
        std::memcpy(current.data()+offset, ps2::g_ram+b.address, b.length);
        offset += b.length;
    }
    // The native packer also copies the live play counter into Garage_Work.
    const auto sys = word(0x3b5a24);
    if (sys == 0x53f190) {
        std::memcpy(current.data()+play_time, ps2::g_ram+sys+0x58, 4);
    }
    if (written && current == saved) return;
    if (preserve_existing) {
        if (!preserve_profile()) {
            std::fprintf(stderr, "[progress] cannot back up previous profile; checkpoint skipped\n");
            return;
        }
        preserve_existing = false;
    }
    header.checksum = signature(header, current);
    // std::rename cannot replace an existing file on Windows.
    std::vector<unsigned char> data(sizeof(header) + current.size());
    std::memcpy(data.data(), &header, sizeof(header));
    std::memcpy(data.data() + sizeof(header), current.data(), current.size());
    std::string error;
    if (ps2::os::replace_file(path(), data.data(), data.size(), &error)) {
        saved = current;
        if (!written) std::fprintf(stderr, "[progress] automatic profile saved\n");
        written = true;
    } else {
        std::fprintf(stderr, "[progress] %s\n", error.c_str());
    }
}
inline void frame() {
    static const bool metric = ps2::os::env("AM_METRIC") == "1";
    if (metric && word(0x3b5a24) == 0x53f190) ps2::g_ram[0x53f3ef] = 0;
    const unsigned car = word(0x53f170);
    // US Suzuka telemetry at car+0x17c is already in km/h: the float
    // reads 115.75 while the metric dashboard displays 115.
    float kmh = 0;
    if (car >= 0x100000 && car < 0x1fff000)
        std::memcpy(&kmh, ps2::g_ram+car+0x17c, 4);
    road_speed.store(std::isfinite(kmh) ? int(std::min(std::abs(kmh), 500.f)) : 0, std::memory_order_relaxed);
    if (++ticks >= 120) { ticks = 0; checkpoint(); }
}
}
