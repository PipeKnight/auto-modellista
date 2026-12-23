#pragma once
#include "ps2/wheel_feedback.hpp"
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdio>
#include <cstring>

// One full-speed wheel on OHCI root port 1. Only the guest USBD control
// and periodic interrupt lists are needed. Never DMA outside IOP RAM.
namespace ps2::wheel_usb {
struct Controller {
    using U = std::uint32_t;
    using B = std::uint8_t;
    U *r;
    B *ram;
    U size;
    std::uint64_t last = 0;
    U frame = 0, port = 0, done = 0, blockedAt = 0;
    U last_input = ~0u;
    std::array<B, 8> setup{};
    Mixer mixer{};
    void restore() {
        reset();
        frame = blockedAt = r[14] & 65535;
        port = r[21];
        done = r[12];
    }
    bool valid(U a, U n) const { return a > 0 && a < size && n <= size - a; }
    U get(U a) const {
        U v = 0;
        if (valid(a, 4))
            std::memcpy(&v, ram + a, 4);
        return v;
    }
    void put(U a, U v) {
        if (valid(a, 4))
            std::memcpy(ram + a, &v, 4);
    }
    void reset() {
        last = frame = port = done = blockedAt = 0;
        last_input = ~0u;
        setup = {};
        mixer = {};
        if (enabled())
            silence();
    }
    void write(U index, U value) {
        if (index == 2) {
            if (value & 1) {
                reset();
                std::memset(r, 0, 24 * sizeof(U));
            }
            r[2] |= value & 6;
        } else if (index == 21) {
            port &= ~(value & 0x1f0000);
            if (value & 16) {
                mixer = {};
                blockedAt = frame;
                silence();
                port |= 0x100102;
                r[3] |= 64;
            }
            if (value & 1) {
                port &= ~2u;
                mixer = {};
                blockedAt = frame;
                silence();
            }
            if (value & 2)
                port |= 2;
        }
    }
    U read(U index) const {
        if (index == 21)
            return port;
        if (index == 22)
            return 0x100;
        if (index == 14)
            return frame & 0xffff;
        if (index == 13)
            return 0x2a2f;
        return 0;
    }
    U reply(B *dst, U cap) {
        static constexpr B hid[] = {
            5,    1,    9, 4,    0xa1, 1,    0x15, 0,    0x26, 0xff, 3, 0x75, 10, 0x95, 1, 9,    0x30, 0x81,
            2,    5,    9, 0x19, 1,    0x29, 12,   0x25, 1,    0x75, 1, 0x95, 12, 0x81, 2, 0x95, 2,    0x81,
            3,    0x75, 8, 0x95, 4,    0x26, 0xff, 0,    5,    1,    9, 0x32, 9,  0x39, 9, 0x33, 9,    0x34,
            0x81, 2,    6, 0,    0xff, 9,    1,    0x75, 8,    0x95, 7, 0x91, 2,  0xc0};
        static constexpr B dev[] = {18, 1, 0x10, 1, 0, 0, 0, 8, 0x6d, 4, 0x94, 0xc2, 0, 0, 0, 1, 0, 1};
        static constexpr B cfg[] = {9, 2,    41, 0, 1, 1,    0,    0x80, 40, 9, 4,    0,           0, 2,
                                    3, 0,    0,  0, 9, 0x21, 0x10, 1,    0,  1, 0x22, sizeof(hid), 0, 7,
                                    5, 0x81, 3,  8, 0, 10,   7,    5,    2,  3, 8,    0,           10};
        auto send = [&](const B *p, U n) {
            n = std::min(n, cap);
            std::memcpy(dst, p, n);
            return n;
        };
        if (setup[1] == 6) {
            if (setup[3] == 1)
                return send(dev, sizeof(dev));
            if (setup[3] == 2)
                return send(cfg, sizeof(cfg));
            if (setup[3] == 0x22)
                return send(hid, sizeof(hid));
            if (setup[3] == 3) {
                B s[64] = {4, 3, 9, 4};
                if (setup[2]) {
                    const char *name = "Logitech Driving Force";
                    s[0] = 2 + 2 * std::strlen(name);
                    for (int i = 0; name[i]; ++i)
                        s[2 + i * 2] = name[i];
                }
                return send(s, s[0]);
            }
        }
        std::memset(dst, 0, cap);
        return cap;
    }
    void transfer(U ep, U dir, B *data, U &n) {
        if (!ep && !dir && n == 8) {
            std::memcpy(setup.data(), data, 8);
        } else if (dir == 2 && n) {
            if (ep == 0)
                n = reply(data, n);
            else if (ep == 1) {
                const auto value = input.load();
                if (gain() < 0 && value != last_input) {
                    std::fprintf(stderr, "[wheel-usb] %u IN x=%u gas=%u brake=%u\n",
                                 frame, value & 1023, (value >> 16) & 255, value >> 24);
                    last_input = value;
                }
                auto bytes = report(value);
                n = std::min(n, 7u);
                std::memcpy(data, bytes.data(), n);
                if (frame - blockedAt >= 10000 && !ready.load()) {
                    mixer = {};
                    ready = true;
                }
            }
        } else if (ep == 2 && dir == 1 && (n == 7 || n == 8)) {
            // WRC sends seven command bytes in an eight-byte interrupt transfer.
            // A new stop-all sequence can precede another motor sweep.
            if (data[0] == 0xf3) {
                blockedAt = frame;
                mixer = {};
                silence();
            }
            const int force = mixer.apply(data);
            if (ready.load())
                output = sample(millis(), force);
            if (gain() < 0)
                std::fprintf(stderr, "[wheel-usb] %u FX %02x %02x %02x %02x %02x %02x %02x level=%d%s\n",
                             frame, data[0], data[1], data[2], data[3], data[4], data[5], data[6], force,
                             ready.load() ? "" : " blocked");
        }
    }
    void walk(U ed) {
        for (int i = 0; i < 96 && valid(ed, 16) && !(ed & 15); ++i, ed = get(ed + 12) & ~15u) {
            U flags = get(ed), head = get(ed + 8), tail = get(ed + 4) & ~15u;
            if ((flags & 0xc000) || (head & 1))
                continue;
            const U ep = (flags >> 7) & 15;
            for (int j = 0; j < 12; ++j) {
                U td = head & ~15u;
                if (td == tail || !valid(td, 16))
                    break;
                U status = get(td), next = get(td + 8) & ~15u, begin = get(td + 4), end = get(td + 12);
                U dir = (flags >> 11) & 3;
                if (!dir)
                    dir = (status >> 19) & 3;
                U len = 0;
                if (begin) {
                    if (end < begin || end - begin >= 1024 || !valid(begin, end - begin + 1))
                        break;
                    len = end - begin + 1;
                }
                U wanted = len;
                transfer(ep, dir, ram + begin, len);
                U cc = (len < wanted && !(status & (1u << 18))) ? 9u : 0u;
                put(td, (status & 0x03ffffff) | (cc << 28));
                put(td + 4, len == wanted ? 0 : begin + len);
                head = next | ((head ^ 2u) & 2u);
                put(ed + 8, head);
                put(td + 8, done);
                done = td;
                if (ep)
                    break;
            }
        }
    }
    bool tick(std::uint64_t now) {
        if ((r[1] & 192) != 128 || !valid(r[6], 256))
            return false;
        if (now < last)
            last = 0;
        if (now - last < 36864)
            return false;
        last = now;
        ++frame;
        const U base = r[6];
        put(base + 128, frame & 65535);
        if (frame == 100 && !port) {
            port = 0x10101;
            r[3] |= 64;
            std::fprintf(stderr, "[wheel-usb] Driving Force connected, physical output off\n");
        }
        if (port & 2) {
            if (r[1] & 16)
                walk(r[8]);
            if (r[1] & 32)
                walk(r[10]);
            if (r[1] & 4)
                walk(get(base + 4 * (frame & 31)));
            r[2] &= ~6u;
        }
        if (done && !(r[3] & 2) && !get(base + 132)) {
            put(base + 132, done | ((r[3] & r[4]) ? 1 : 0));
            done = 0;
            r[3] |= 2;
        }
        r[14] = frame;
        r[21] = port;
        r[12] = done;
        if (r[4] & 4)
            r[3] |= 4;
        if (!(frame & 0x7fff))
            r[3] |= 32;
        return (r[4] & 0x80000000u) && (r[3] & r[4] & 0x7fffffff);
    }
};
} // namespace ps2::wheel_usb
