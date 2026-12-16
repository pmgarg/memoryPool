# Integrating Strata

Use a Linux x86-64 build host with GNU Make, GCC, G++ (C++17) and glibc 2.33 or newer for the memory analyzer. For ARM64 install the matching GNU cross toolchain and target sysroot (Debian packages `gcc-aarch64-linux-gnu g++-aarch64-linux-gnu`). The target needs compatible glibc and libstdc++ when using the probe. Rebuild against your board SDK for deployment. The supplied binaries use Debian 13 toolchains.

## Build and link

The generated ZIP contains the selected profile, headers, source, Makefile, examples and libraries if the compiler was available. Keep the matching config header and library together. Use a fresh directory for each profile. In the extracted SDK run the following for x86-64.

```sh
make -B TARGET=x86_64 all examples
B=build/x86_64
gcc -std=c11 -pthread -Iinclude -Wl,-E examples/basic.c "$B/libstrata.a" -o app-c
g++ -std=c++17 -pthread -Iinclude -Wl,-E examples/pmr.cpp "$B/libstrata.a" -o app-cpp
./app-c
./app-cpp
```

For AArch64 use `make -B TARGET=aarch64 all examples` and `aarch64-linux-gnu-gcc` / `aarch64-linux-gnu-g++`. Set `CROSS` to the compiler prefix including its trailing hyphen if it differs. Set `SYSROOT` only when required. Copy the executables and any probe library and configuration to Linux on the board.

## C11

Call `st_init()` once in each process before starting workers. The pool lives for the process lifetime. All classes share the configured power-of-two alignment. For example, use the following with the default profile.

```c
#include "strata.h"
int process_frame(void) {
    void *p = st_alloc(4096, 64);
    if (!p) return -1;
    /* Use at most 4096 bytes. */
    return st_free(p);
}
```

The smallest fitting class is the only candidate. Exhaustion returns NULL. Oversize requests, unsupported alignment and calls before initialization also return NULL. A zero-byte request takes a smallest-class block. There is no heap fallback. Treat blocks as uninitialized on reuse. Releasing NULL is harmless. Foreign, interior or already free pointers return a positive errno value. Do not access a returned slot. Raw pointer release cannot detect a stale pointer once its address is reused.

For a single lock attempt use `st_try_alloc(bytes, alignment, &ptr)` and `st_try_free(ptr)`. On contention EBUSY leaves ownership unchanged. Defer an unsuccessful return to a bounded owner queue. Never discard a busy pointer. A failed allocation sets the output to NULL. The other allocation errors are EINVAL (bad alignment or output), EAGAIN (before init), E2BIG (no fitting size) and ENOSPC (full class). These are non-waiting mutex operations. Do not call them from signal handlers.

With tracing enabled use `st_acquire(bytes, alignment, tag, &id)` and `st_release(ptr, id)`. Tags are application-defined 32-bit ownership markers. IDs are 64-bit per-process sequence numbers. A mismatched generation returns ESTALE on a busy slot. After stopping producers and draining queues, inspect every class with `st_stats(i, &stats)`, iterate slots below `stats.capacity` with `st_active(i, slot, &record)` and compare surviving tags against intentional long-lived owners. A return value of ENOENT means the slot is free. `st_history(i, age, &record)` returns recent releases starting at age zero.

For bounded reads, `st_oldest(index, records, limit)` copies at most 12 oldest outstanding records and `st_recent(index, records, limit)` copies recent returns, newest first. Both return the copied count. Supply a buffer with room for the requested limit.

## C++17 PMR

```cpp
#include "strata.hpp"
#include <vector>
#include <string>

int main() {
    if (st_init()) return 1;
    strata::resource pool;
    std::pmr::vector<std::pmr::string> labels(&pool);
    labels.reserve(8);
    labels.emplace_back(120, 'x');
    std::pmr::vector<float> iq(&pool);
    iq.reserve(1024);
    iq.resize(1024);
    // Reuse capacity in the processing loop.
}
```

Pass an ownership tag with `strata::resource pool(105);` to identify PMR allocations when tracing is enabled. In builds using -fno-exceptions a failed PMR request terminates the process. Use st_try_alloc for a recoverable path. Use PMR-aware types at every nesting level. Plain std::vector, std::string, ordinary new, third-party code, and copies that select the default resource may still use the heap. Pass the resource explicitly when copying. Keep the resource alive longer than all containers using it. A growing vector may need both old and new buffers concurrently. Account for alignment, rehash and implementation-specific node sizes. Allocation failure throws std::bad_alloc. Exception machinery can itself allocate. Reserve and validate before entering time-critical code. Use the nonthrowing C entry points for recoverable exhaustion there.

## Optional profiling

With tracing alone, the program reads records through the C API. Enabling at least one of pool reporting, processor profiling or memory profiling adds libstrata_probe.so. Profilers without HTTP emit one JSON line per second to stderr. The library starts a sampling thread at process launch. It is unsuitable for use in hard real-time builds. HTTP requires STRATA_CONFIG. Use a long-lived executable for measurements.

```sh
B=build/x86_64
STRATA_CONFIG="$PWD/strata.ini" LD_PRELOAD="$PWD/$B/libstrata_probe.so" ./your-app
# In another terminal
curl http://127.0.0.1:9411/v1/stats
```

For existing dynamically linked glibc applications, launch with the same environment. CPU and memory metrics work independently of the pool. Pool statistics require linking libstrata.a and exporting the symbols with -Wl,-E. A running uninstrumented program must be restarted. Do not preload into privileged programs, statically linked executables, programs with another allocator/interposer or sanitizer, or fork-without-exec workloads. A parent and its children must not try to serve the same port. The probe must remain loaded until process exit.

For a test that audits one thread, include strata_heap.h from a memory-enabled SDK and link the shared probe with `-Lbuild/x86_64 -lstrata_probe` before other libraries. Set LD_LIBRARY_PATH to that directory at runtime. Take two `st_thread_heap()` snapshots around the region of interest on the same thread. Compare all six cumulative counters. Run this for each worker. Calls hidden within libc, custom allocation paths, aligned C routines and direct memory mappings can bypass these counters. A zero delta supports a claim about observed calls only.

## Connectivity

Use one config per process. The default is loopback.

```ini
bind=127.0.0.1
port=9411
```

The HTTP API is read-only plaintext with no authentication. Keep the probe on loopback behind SSH, or restrict it to an isolated trusted lab network. The operator portal also assumes a trusted single user. Never expose it directly to the internet.

For direct connections approve exact endpoints in the portal host's targets.json. For a jump host configure one tunnel per process as below. The IP is the final board, and each local port must be free and unique.

```json
{
  "direct": ["127.0.0.1:9411"],
  "tunnels": [
    {"ip":"192.0.2.20","port":9412,"user":"lab","jump":"ops@bastion.example","local":19412}
  ]
}
```

Optionally set STRATA_SSH_CONFIG to a dedicated OpenSSH configuration file. Configure keys, SSH host aliases and verified known_hosts entries on the portal host for both hops. Confirm the route with `ssh -J ops@bastion.example lab@192.0.2.20`. Start or restart `python3 portal.py` and use Add process with the matching address, board port and SSH fields. The portal opens an OpenSSH local forward through the jump host. It never receives passwords through the browser. Restart the portal to reconnect a failed tunnel. Removing a row hides it in that browser. Remove the route from targets.json and restart to stop polling and forwarding.

## Reading the HTTP API

- GET /v1/stats returns a cached JSON snapshot updated approximately once a second. Missing keys indicate disabled or unavailable features. CPU and rates need two samples.
- GET /v1/records?class=0&offset=0 returns active records for up to 1024 slots starting at the offset. Increment offset in steps of 1024 until capacity. The first page also includes up to 256 recent returns for the class. Requires HTTP, pool reporting and tracing.
- Class indices are zero-based, in increasing size order. ID strings preserve 64-bit precision in JavaScript. Times use CLOCK_MONOTONIC in milliseconds for HTTP and nanoseconds for C. A zero freed time indicates an active slot. A scan spans multiple locks and may race with workers. Quiesce workers for an exact accounting. The dashboard Pause button only freezes its display.
