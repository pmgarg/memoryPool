# Strata design and research notes

## Decision

Choose segregated fixed-block pools for known frame, descriptor and work-buffer sizes. Use a C11 implementation with a C++17 PMR adapter. Generate capacities before deployment. Keep the profiling thread and heap interposition out of the release build. This is a baseline for measurement on a board with a defined workload and deadline. No one allocator is optimal across all SDR pipelines.

![Build and runtime architecture](architecture.svg)

### Why this model

| Candidate | Strength | Trade-off for continuous processing |
|---|---|---|
| Fixed-size slab per class, selected | Independent capacity budgets, reusable slots and simple ownership checks | Rounding waste and stranded capacity. Plan sizes from observed requests |
| Monotonic arena | Cheap bulk reset after a bounded processing phase | A single late consumer can hold an entire phase open |
| Standard PMR pool resource | Transparent STL integration, general-purpose small objects | Can grow via its upstream resource. Chunk sizes and replenishment are implementation-dependent |
| Variable-size allocator such as TLSF | More flexibility for variable requests on one arena | Coalescing and fragmentation complicate proving that N frame buffers will be available |
| DPDK-style per-core caches | Reduce shared lock traffic at high concurrency | Cores can hold idle capacity. Requires a cross-core return policy and additional sizing |

Zephyr [memory slabs](https://docs.zephyrproject.org/latest/kernel/memory_management/slabs.html) explain the fixed-block technique. DPDK's [mempool library](https://doc.dpdk.org/guides/prog_guide/mempool_lib.html) documents optional per-core caches. The C++ [memory resource specification](https://eel.is/c++draft/mem.res) describes upstream replenishment and the throwing allocation contract. Strata uses its own bounded resource so it can assign capacities per class, expose IDs and fail without replenishing. It has no upstream resource.

### Allocation path and concurrency

- One pool per process. The generated configuration expands to aligned arrays in static storage. Initialization touches payload and builds the free lists. One index and occupancy flag per slot are outside the payload. Tracing adds an ID, birth and release times, requested size, slot and tag. The probe does not expose payload or addresses.
- Search up to 24 ascending classes, then pop or push one slot under a per-class pthread mutex. Lookup is O(number of classes), and the list operation is O(1) after locking. There is no heap fallback and no implicit borrowing. Misses count only exhaustion of a fitting class. Invalid and oversized requests fail separately. Per-class counters remain in the base library.
- Locks may block, and tracing adds a global atomic ID increment and clock reads. This implementation has no worst-case wall-clock bound. For stringent deadlines benchmark on the target and consider sharding by worker with bounded single-producer/single-consumer return queues. Specify the owner and shutdown protocol before changing to that model.
- Trace history defaults to 256 recent releases per class. Select 16, 64, 128 or 256 entries per class. It wraps. All busy slots keep their metadata until returned. The dashboard samples a subset for fast display, and the export reads all slots plus retained history in pages. A circular list keeps live blocks in allocation order, so a one-second sample copies the oldest 12 under one lock per class regardless of capacity. History snapshots copy at most the configured ring length under a second lock. The full export locks each slot separately. Stop submissions, drain the pipeline, then take a scan for a consistent leak review. A permanent lossless archive would require a separately sized event stream with overflow accounting.

### Sizing a board profile

Illustrative sizing for two channels of complex signed 16-bit samples, 2,048 samples per channel per frame, gives 2 × 2 × 2 × 2,048 = 16,384 bytes per frame. At 1,000 frames per second and an 8 ms worst-case consumer hold, budget at least 8 queued frames plus in-flight producers, consumers and burst margin. If those reserve 2, 2 and 4 respectively, start with 16 blocks, or 256 KiB. Re-evaluate under overload. Include vector growth, nested strings, FFT scratch space and intentional retained buffers. The delivered six-class example is illustrative.

| Block bytes | Slots | Payload KiB |
|---:|---:|---:|
|64|512|32|
|256|256|64|
|1,024|128|128|
|4,096|96|384|
|16,384|64|1,024|
|65,536|32|2,048|
|Total|1,088|3,680|

The portal reports payload capacity, equal to the sum of size × count. Class utilization is used slots / slots. Overall utilization weights by rounded block bytes. Internal waste is the sum of block size minus requested bytes for busy slots. Inspect the final ELF, linker map and runtime high-water marks before committing memory.

Measured with GNU size on pool.o in each generated static library, bytes, GCC 14. These are data + BSS only. They exclude code, the separate probe, stack, page tables and application memory.

| Target | Release | Tracing | Increment |
|---|---:|---:|---:|
| x86-64 | 3,777,712 | 3,903,760 | 126,048 |
| AArch64 | 3,777,760 | 3,903,808 | 126,048 |

### ARM Linux and hardware boundaries

- Use the actual board cache-line and SIMD alignment requirements. Configurations support 64, 128 or 256 byte alignment. Measure cache misses, false sharing and memory bandwidth before adding padding. These choices do not establish DMA eligibility.
- Static user-space arrays have contiguous virtual addresses. For hardware buffers use the appropriate kernel driver, DMA mapping and ownership/synchronization API. A possible extension is a separate backend for driver-exported buffers with explicit completion fences. Refer to the Linux [DMA API guide](https://docs.kernel.org/core-api/dma-api-howto.html).
- Linux can fault in pages and preempt workers. Consider checked mlockall, pre-touching code/data and stack, CPU affinity and bounded queues within the application's deployment policy. Account for locked-memory limits. See [mlock(2)](https://man7.org/linux/man-pages/man2/mlock.2.html). Strata leaves scheduler, affinity and locking policy to the host application.
- Before acceptance, replay peak arrivals and delayed consumers on the target. Compare warm and cold p50, p99, p99.9 and maximum acquire/release time, overruns, major/minor faults and worker jitter, with and without the probe. Measure RSS and class peaks during a long soak. Exercise each exhaustion path. Require zero unexpected outstanding tags after drain and zero observed heap deltas for critical workers. Set numerical latency gates with the client's board and deadline.

## Measurements and limitations

| Metric | Definition | Interpretation |
|---|---|---|
| Process and thread CPU | 100 × CPU seconds / elapsed monotonic seconds. Process time uses CLOCK_PROCESS_CPUTIME_ID. Per-thread time uses the sum of utime and stime ticks divided by clock ticks per second | One busy core is 100%. A process can exceed 100%. Match TID and start time. First sample is null. Up to 256 threads, including the observer |
| Resident memory | /proc/self/statm resident pages × page size | Approximate. Shared pages can be counted more than once across processes |
| Static storage | Main executable ELF64 .data and .bss section sizes | Excludes shared libraries, TLS, other sections and stack. Absent if section headers are unavailable |
| Dynamic storage | glibc mallinfo2 uordblks + hblkhd | Allocator estimate, including overhead, caches and allocator-backed mappings. Coverage depends on glibc. Excludes direct application mmap and custom heaps |
| Calls per second | Differences in observed malloc, free, calloc, realloc, new and delete entry counts over elapsed time | C++ paths bypass public malloc/free for single attribution. Counts include attempted calls. Headline combines malloc and new only |
| Pool history | Monotonic times and stable per-process allocation IDs | Quiesce before final reconciliation. Free rows older than the history window are discarded |

Use the Linux [process CPU clock](https://man7.org/linux/man-pages/man3/clock_gettime.3.html) and read thread CPU counters as specified by [proc_pid_stat(5)](https://man7.org/linux/man-pages/man5/proc_pid_stat.5.html) and the kernel [procfs documentation](https://docs.kernel.org/filesystems/proc.html). Heap interpretation follows [mallinfo(3)](https://man7.org/linux/man-pages/man3/mallinfo.3.html). Do not add RSS, static, allocator and pool measurements together.

The optional probe uses ELF symbol interposition and glibc-specific internal entry points for forwarding. The forwarding ABI is glibc-specific and requires target validation. It uses initial-exec TLS and avoids recording its sampling thread in call counts. Probe CPU, static buffers, RSS, allocator usage and lock contention can still affect the workload. Review glibc [Replacing malloc](https://sourceware.org/glibc/manual/latest/html_node/Replacing-malloc.html) and test the exact target runtime. Direct system calls, internal allocator paths, replacement allocators and compiler-elided operations can evade observation. A whole-process zero-allocation statement requires additional independent verification.

### Remote monitoring

The portal host polls approved addresses every second independently of the browser and retains 60 samples per process. The browser refreshes the table once per second. Values are sampled independently, so cross-process totals can have small time offsets. Pausing freezes the display only. The portal maintains a single operator's configured SSH routes using OpenSSH [ProxyJump and local forwarding](https://man.openbsd.org/ssh.1). For setup and limitations see [Integration](INTEGRATION.md).

### Verification status

The native and emulated suites exercised C and C++, nested PMR containers, a full class with spare larger blocks, stale IDs, invalid release, concurrent access and successful-path heap counters. The native portal was tested against four local demo processes. All 30 valid feature combinations were built for each target, including CPU-only, memory-only, logging without HTTP and pool-only. An existing /bin/sleep was launched with the optional preload. ARM functional checks ran in QEMU user mode. An OpenSSH client traversed two isolated SSH test nodes to the live probe. Real board timing, driver integration, the customer's binary and their network remain unverified. See [verification](VERIFICATION.md) and the [advisor data flow](advisor-flow.svg).
