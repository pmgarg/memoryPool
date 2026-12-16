# Strata 1.0.0 verification report

## Scope

The operator host is Debian 13 Linux x86-64. The ARM target is GNU/Linux AArch64 under QEMU user mode. GCC 14, GNU Make and glibc were used. A passing result describes the stated fixture and version. QEMU is used for functionality only. The archive is intended for a trusted single operator with approved targets. The probe and portal have no built-in HTTP authentication.

| Area | Test and outcome |
|---|---|
| SDK generation | 30 valid switch combinations on each architecture, 60 builds total. Ran C and C++ examples in each combination. Checked archive integrity, configuration, trace and interposition symbols and the ELF machine type of probes. Two empty HTTP combinations rejected per target. See [matrix](evidence/matrix.log) |
| Pool | Six workers completed 120,000 allocation and return cycles per target. Tested class isolation, exhaustion, stale IDs, double returns, bounds and alignment. Independent reference model checked 100,000 randomized operations, ring wrap and busy simulation per target |
| PMR | Nested strings, tagged resource, container growth and exhaustion, no-exceptions/no-RTTI success path, and a successful 10,000-cycle mixed C and PMR path with unchanged observed heap counters |
| Sanitizers | Native AddressSanitizer and UndefinedBehaviorSanitizer core and randomized suites passed. Sanitizers run separately from allocator interposition |
| Optional profiling | Native and ARM emulated probes returned real process and worker activity, pool snapshots and positive heap rates. Eight selected native feature profiles tested with independent glibc program /bin/sleep, HTTP and stderr |
| Portal | Chromium tested process selection, trace export, adding and removing processes, saving a profile, importing JSON, rejecting malformed input, downloading x86-64 and AArch64 SDKs and mobile widths. See [UI](evidence/ui.log) |
| Connectivity | OpenSSH ProxyJump through two isolated loopback AsyncSSH nodes to a real process endpoint. Stale samples hidden and repeated PID history reset tested |
| Offline advisor | Qwen2.5 0.5B Instruct Q4_K_M and llama.cpp b6000 served over a private Unix socket. The browser obtained a real reviewed action, downloaded a report and switched providers |
| Ollama and compatible | Ollama 0.11.4 with a local Qwen model ran both its native API and its compatible Chat Completions endpoint with strict JSON schema. See [provider log](evidence/providers.log) |
| OpenAI and Anthropic | Simulated request and response contracts only. Tests checked API paths, credential headers, rejected consent, unsupported actions, hidden keys and HTTP 401 handling. No live account used |
| Claude CLI | Inspected installed CLI 2.1.348 help for required flags and checked invocation and response handling with a test double. No authenticated request made |

[Runtime log](evidence/runtime.log) • [Local timing observations](evidence/benchmark.log). The benchmark is single-threaded and includes the cost of timing each operation. The tracing-enabled 4 KiB allocation and return pair had a median of 120 ns and a p99 of 131 ns on this particular host. The observed maximum was 91,414 ns. This is neither a target latency guarantee nor a comparative ranking.

## Repeat the checks

From the source root, on a host with the matching cross compiler, QEMU and target runtime installed:

```sh
make -j2 demo test audit extended
make benchmark
python3 tests/probe.py
python3 tests/profiles.py
python3 tests/services.py
make -j2 TARGET=aarch64 RUN="qemu-aarch64 -L /usr/aarch64-linux-gnu" demo test audit extended
python3 tests/probe.py --arm
python3 tests/matrix.py
```

Set QEMU_LD_PREFIX for a non-default runtime and STRATA_ARM_SYSROOT for a custom cross sysroot used by the generator. For Make, pass SYSROOT explicitly when necessary. For browser tests install Playwright with system Chromium at /usr/bin/chromium. For the SSH fixture install AsyncSSH. Launch the demo with both compilers available to its server. Run the following in a second terminal.

```sh
python3 tests/ui.py 3000
python3 tests/advisor_ui.py 3000  # full version with --local-model
python3 tests/ssh.py
python3 tests/providers_live.py your-local-ollama-model
```

For native sanitizers use -fsanitize=address,undefined on src/pool.c and tests/core.cpp with -pthread and -Iinclude. Link tests/ownership.cpp separately with -Wl,--wrap=pthread_mutex_trylock. Do not preload the probe in sanitizer runs.

## Customer environment checks

Verify the actual compiler, loader, ABI, Linux permissions, SSH routes, provider authentication and model selection. Exercise sustained overload, cold pages, real device ownership and deadline violations on the intended physical hardware. Test uninstrumented deployment independently. A zero observed heap delta excludes only the entry points measured during that test. Application code, libraries, exception support and direct mappings can follow other paths.
