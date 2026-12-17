# Strata • Linux static pools and optional profiling

Release 1.0.0 for x86-64 Linux and AArch64 Linux. The demo uses four actual Linux processes with synthetic workloads. It does not require SDR hardware.

## Live receiver example

[Three-minute presentation](examples/live-demo/README.md) · [Manual UI, SDK and C++ setup](examples/live-demo/MANUAL.md) · [AArch64 cross-build and board connection](examples/live-demo/AARCH64.md)

On x86-64 Linux with the prerequisites below, run `python3 examples/live-demo/show.py` and open http://127.0.0.1:3100. Type **b** and press Enter in the terminal. Compare the 4 KiB class across both processes. The eight-slot build drops one of nine frames. The twelve-slot build serves all nine. Type **q** to stop.

## Videos

| Video | Duration | Supporting files |
| --- | --- | --- |
| [Download the overview](https://raw.githubusercontent.com/pmgarg/memoryPool/main/videos/Strata-Overview.mp4) | 1 min | [Transcript](videos/Strata-Overview.md) · [Captions](videos/Strata-Overview.en.srt) |
| [Download the walkthrough](https://raw.githubusercontent.com/pmgarg/memoryPool/main/videos/Strata-Walkthrough.mp4) | 6 min 7 sec | [Transcript](videos/Strata-Walkthrough.md) · [Captions](videos/Strata-Walkthrough.en.srt) |

Both videos use sample Linux workloads and synthetic English narration. The walkthrough follows a recorder requesting 97 buffers, from the first missed request through a new build with 128 slots.

## Customer package

- [User manual](docs/User-Manual.pdf) describes startup, profiles, providers, exports and troubleshooting.
- [Engineering design](docs/Engineering-Design.pdf) includes the architecture, data flow and verification limits.
- [Release report](docs/VERIFICATION.md) lists test commands and recorded evidence.
- [SDKs](SDKs/) contains four generated ZIPs for x86-64 and AArch64, each with a debug build and a pool-only release build.
- The full archive includes the optional x86-64 offline Qwen model pack in local-ai/ with third-party licenses. Use `python3 run.py --local-model` for the offline demo. The slim archive supports built-in checks, Ollama, Claude CLI, Anthropic, OpenAI and a configured compatible endpoint.

For a Git checkout, run the showcase from the repository root. See [Offline AI setup](docs/OFFLINE.md) for the optional local model.

For a separately packaged release, verify the archive against SHA256SUMS before extracting. Extract to a fresh directory, enter strata/ and verify the inner manifest with `sha256sum -c MANIFEST.sha256`. Keep the portal on localhost. Use an authenticated private tunnel for remote access. This is a single-operator deployment.

## Run the showcase

On an x86-64 Linux workstation with Python 3.10+, GNU Make, GCC, G++ and glibc 2.33+ run the following from the project directory.

```sh
python3 run.py
```

Open http://127.0.0.1:3000 and wait two seconds for CPU deltas. Keep ports 9411–9414 free. Stop with Ctrl+C. For your own targets, configure targets.json and use `python3 portal.py` without the demo. The web app has no third-party package or CDN dependency.

### Three-minute walkthrough

1. Select **FFT engine**. Show the live process CPU, pool capacity and the peak markers. The upper charts aggregate the connected processes. The lower chart follows the selected process.
2. Open **Threads** to identify the worker consuming CPU. In **Memory**, explain why heap call rate, heap size, ELF sections and RSS answer different questions. The demo intentionally exercises both libc and the static pool.
3. Open **Allocation trace**. Pause the display, inspect IDs, age and owner tags, then export the full active scan and recent release history. Resume. Outstanding blocks can be legitimate live data.
4. In **Pool designer**, change the count for 4096-byte frames. Add a class, save, and choose **Generate SDK**. Pick AArch64 to download the debug build. Choose **Pool only** and generate again for a release comparison. Save downloads under different names. The configuration changes the next build, never the running workload.
5. In **Advisor** select a process. Ask about CPU, heap, pool capacity or block lifetime. Compare the recommendation with its source evidence, then download the report.
6. Show the PMR example and run `make test audit` to demonstrate exhaustion and observed heap calls. Use **Defaults** and **Save profile** to restore the demo configuration.

The portal saves the profile and displayed endpoints in browser storage. **Generate SDK** also saves the current profile and builds a ZIP. For automation use `python3 generate.py profile.json` with a profile from a generated ZIP. The portal build host needs the matching compiler. A missing compiler produces a source-only ZIP. For ARM cross-builds see [Integration](docs/INTEGRATION.md).

## Verification

```sh
make -j4 demo test audit extended
python3 tests/probe.py
python3 tests/profiles.py
make -j4 TARGET=aarch64 RUN="qemu-aarch64 -L /usr/aarch64-linux-gnu" demo test audit extended
python3 tests/probe.py --arm
# Optional UI regression with Playwright, Chromium and both compilers
python3 tests/ui.py 3000
```

The testing targets use the repository's six-class debug profile. SDK ZIPs instead include the two small integration examples tailored to the minimum supported sizes.

- [Client briefing](docs/Strata-brief.pdf)
- [Architecture and research](docs/DESIGN.md)
- [Integration, protocols and SSH](docs/INTEGRATION.md)
- [C API](include/strata.h) and [PMR adapter](include/strata.hpp)
- [Thread-local heap audit](tests/noheap.cpp) and [stress and error tests](tests/core.cpp)
