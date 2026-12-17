// Example Linux application. The only Strata dependency here is the generated SDK.
#include "strata.hpp"
#include <atomic>
#include <chrono>
#include <cinttypes>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <optional>
#include <pthread.h>
#include <thread>
#include <vector>

namespace {
constexpr size_t frame_bytes = 3500;
constexpr uint32_t frame_tag = 42;
struct Block {
    void* data = nullptr;
    uint64_t id = 0;
};

// Reserve the handle table statically, sized for the first class that can fit a frame.
constexpr size_t frame_capacity() {
#define PICK(i, bytes, count) if (bytes >= frame_bytes) return count;
    ST_CLASSES(PICK)
#undef PICK
    return 0;
}
static_assert(frame_capacity() > 0, "Add a class of at least 3500 bytes");
Block frames[frame_capacity()];
size_t held = 0;
Block large;
strata::resource pmr(17);
std::optional<std::pmr::vector<float>> filter;
std::atomic<bool> running{true}, heavy{false}, heap_test{false};

Block take(size_t bytes, uint32_t tag) {
    Block block;
#if ST_TRACE
    block.data = st_acquire(bytes, 64, tag, &block.id);
#else
    (void)tag;
    block.data = st_alloc(bytes, 64);
#endif
    if (block.data) std::memset(block.data, 0, bytes);
    return block;
}

void put(Block& block) {
    if (!block.data) return;
#if ST_TRACE
    int rc = st_release(block.data, block.id);
#else
    int rc = st_free(block.data);
#endif
    if (rc) {
        std::fprintf(stderr, "Return failed (%d), id=%" PRIu64 "\n", rc, block.id);
        std::abort();
    }
    block = {};
}

void drain(size_t keep = 0) {
    while (held > keep) put(frames[--held]);
    filter.reset(); // Destroy the PMR vector. clear() alone would retain capacity.
    put(large);
}

void receive(size_t requests) {
    drain();
    filter.emplace(&pmr);
    filter->resize(192, 0.5f);  // 768 bytes in the 1 KiB class
    for (size_t i = 0; i < requests; ++i) {
        Block frame = take(frame_bytes, frame_tag);
        if (!frame.data) break; // Drop this frame, with no heap fallback.
        frames[held++] = frame;
    }
    // An independent request still succeeds when the frame class is full.
    large = take(12000, 77);
    std::printf("%zu/%zu frames accepted, %zu dropped | ", held, requests, requests-held);
}

// Synthetic signal-processing load. The worker owns its samples and never reads
// the frame handles, so the main thread can drain the queue while it runs.
void work() {
    using namespace std::chrono;
    pthread_setname_np(pthread_self(), "iq-worker");
    uint32_t phase = 1;
    volatile uint32_t sink = 0;
    while (running) {
        auto start = steady_clock::now();
        auto until = start + milliseconds(heavy ? 11 : 1);
        do {
            for (int i = 0; i < 2048; ++i) phase = phase * 1664525u + 1013904223u;
            sink = phase;
        } while (steady_clock::now() < until);
        // Deliberate comparison traffic, off by default. Never used to serve a frame.
        if (heap_test) {
            for (int i = 0; i < 20; ++i) {
                void* a = std::malloc(96);
                if (a) *static_cast<volatile unsigned char*>(a) = 1;
                std::free(a);
                void* b = ::operator new(128);
                *static_cast<volatile unsigned char*>(b) = 2;
                ::operator delete(b);
            }
        }
        std::this_thread::sleep_until(start + milliseconds(20));
    }
    (void)sink;
}

void report() {
    for (size_t i = 0; i < st_count(); ++i) {
        st_class c{};
        if (st_stats(i, &c)) std::abort();
        if (c.size >= frame_bytes) {
            std::printf("%zu B: %zu/%zu, peak %zu, misses %" PRIu64, c.size,
                        c.used, c.capacity, c.peak, c.misses);
            break;
        }
    }
    if (held && frames[0].id) std::printf(" | oldest frame #%" PRIu64, frames[0].id);
    std::printf(" | large %s | CPU %s | heap test %s\n", large.data ? "OK" : "idle",
                heavy ? "high" : "low", heap_test ? "ON" : "off");
    std::fflush(stdout);
}
} // namespace

int main() {
    if (st_init()) return 1;
    pthread_setname_np(pthread_self(), "frame-control");
    std::fprintf(stderr, "n normal, b burst, f fill+1, h hold oldest, r return all, "
                         "c CPU, m heap test, s status, q quit\n");
    try {
        receive(3);
    } catch (const std::bad_alloc&) {
        std::fprintf(stderr, "Cannot allocate the PMR buffer. Check your classes.\n");
        return 2;
    }
    report();
    std::thread worker(work);
    char line[64];
    while (std::fgets(line, sizeof line, stdin) && line[0] != 'q') {
        switch (line[0]) {
        case 'n': receive(3); break;
        case 'b': receive(9); break;
        case 'f': receive(frame_capacity()+1); break;
        case 'h': drain(1); break;
        case 'r': drain(); break;
        case 'c': heavy = !heavy; break;
        case 'm': heap_test = !heap_test; break;
        default: break;
        }
        report();
    }
    running = false;
    worker.join();
    drain();
    for (size_t i = 0; i < st_count(); ++i) {
        st_class c{};
        if (st_stats(i, &c) || c.used) return 3;
    }
    return 0;
}
