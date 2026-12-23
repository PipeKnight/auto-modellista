// Fail allocations in the test process only. Exercise the real render and VU
// rings, including messages too large for the reduced allocation.
#include "gs/queue.hpp"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <new>
#include <vector>

namespace {
unsigned failures, attempts;

bool refuse(std::size_t n) {
    if (n < (4u << 20)) return false;
    return ++attempts <= failures;
}
}

void *operator new[](std::size_t n) {
    if (refuse(n)) throw std::bad_alloc();
    return ::operator new(n);
}
void *operator new[](std::size_t n, const std::nothrow_t &) noexcept {
    return refuse(n) ? nullptr : ::operator new(n, std::nothrow);
}
void operator delete[](void *p) noexcept { ::operator delete(p); }
void operator delete[](void *p, std::size_t) noexcept { ::operator delete(p); }

int main(int argc, char **argv) {
    using namespace ps2::gs::queue;
    failures = argc > 1 ? std::atoi(argv[1]) : 3;
    for (auto size : {32u << 20, 8u << 20}) {
        attempts = 0;
        Ring ring;
        try {
            ring.start(size);
        } catch (const std::bad_alloc &) {
            std::fprintf(stderr, "Allocation failure escaped on attempt %u\n", attempts);
            return 2;
        }
        if (!ring.active() || attempts != failures + 1) return 3;
        std::vector<std::uint8_t> message(1310721, 0x7c);
        for (unsigned id = 0; id < 600; ++id) {
            unsigned n = (id % 100 == 99) ? message.size() : 64003;
            message[0] = id & 255;
            ring.post(kGif, id, 42, message.data(), n);
            Header h;
            const std::uint8_t *p;
            if (!ring.peek(h, p) || h.bytes != n || h.arg0 != id || h.arg1 != 42 ||
                h.type != kGif || std::memcmp(message.data(), p, n)) return 4;
            ring.pop(h);
        }
        if (!ring.empty()) return 5;
        std::printf("PASS %u MiB, %u retries, 600 messages\n", size >> 20, failures);
    }
}
