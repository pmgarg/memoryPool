# Manual walkthrough on one x86-64 Linux computer

Use this guide to show a customer how to start from an empty dashboard, design a pool, download a generated SDK, compile their own program and connect it to the UI. For a short presentation with everything connected automatically, use [the three-minute demo](README.md). For a board, continue with [AArch64](AARCH64.md).

| Window | Purpose | Address |
|---|---|---|
| Terminal A | Strata portal and SDK generator | http://127.0.0.1:3101 |
| Browser | Pool designer, monitoring and analysis | http://127.0.0.1:3101 |
| Terminal B | First C++ receiver with eight frame slots | 127.0.0.1 port 9415 |
| Terminal C | Optional second receiver with twelve slots | 127.0.0.1 port 9416 |

The browser talks to the portal. The portal polls each process through its own probe once per second. These three services can all run on the same machine. **Stop the automatic demo with q before starting this guide.** Keep the application terminals open.

## 1. Prepare a clean project in Terminal A

Use Bash on x86-64 Linux with glibc 2.33+, Python 3.10+ and GCC/G++ supporting C++17. These commands are for Ubuntu 22.04/24.04 or Debian 12/13.

```bash
uname -m
getconf GNU_LIBC_VERSION
sudo apt update
sudo apt install -y git build-essential python3 unzip curl
cd "$HOME"
git clone --depth 1 --filter=blob:none --sparse https://github.com/pmgarg/memoryPool.git strata-show
cd "$HOME/strata-show"
git sparse-checkout set examples include src docs web tests
python3 --version
g++ --version
```

If you already have the repo, use `git pull --ff-only origin main` inside it instead of cloning again. Substitute your actual project path for `$HOME/strata-show` below. If using a sparse checkout, include the directories listed above. Check that `examples/live-demo/receiver.cpp` exists.

## 2. Approve the two probe ports and start the UI

Open `targets.json` in the project root. The `direct` list is the set of endpoints the portal may poll. Add `"127.0.0.1:9415"` and `"127.0.0.1:9416"` to it. This copyable command does that for you while preserving existing entries. It changes only the local configuration.

```bash
cd "$HOME/strata-show"
python3 - <<'PY'
import json
from pathlib import Path
p = Path('targets.json')
cfg = json.loads(p.read_text())
for addr in ('127.0.0.1:9415', '127.0.0.1:9416'):
    if addr not in cfg['direct']:
        cfg['direct'].append(addr)
p.write_text(json.dumps(cfg, indent=2) + '\n')
PY
python3 portal.py --bind 127.0.0.1 --port 3101
```

Leave Terminal A running. Use **portal.py** here. The separate `run.py` command starts four built-in demo processes. Open [the local UI](http://127.0.0.1:3101) in a fresh private browser window. **0 connected** is expected. Adding an endpoint to the allowlist does not create a row in the UI. You will do that in step 6. Restart the portal after any change to `targets.json`.

## 3. Design the first pool in the browser

1. Click **Pool designer → Defaults**. Delete the 65,536-byte row using its trash icon. Edit the five remaining counts to match the table. You can also click **Import JSON** and select [pool-8.json](pool-8.json) from `examples/live-demo/`.
2. Under **Build target**, choose **x86-64 · Linux** and **Block alignment** 64. Each size must be a unique multiple of the alignment.
3. Turn on **Allocation tracing**, **Pool metrics**, **CPU profiler**, **Memory profiler** and **Live HTTP API**. Choose 64 recent releases per class. Enter **Bind IPv4** `127.0.0.1` and **Port** `9415`.
4. Confirm **74 KiB static payload** excluding metadata. Click **Save profile**. This saves browser settings. **Export JSON** optionally saves the reusable profile to your computer.
5. Click **Generate SDK**, confirm **Linux target → x86-64**, then **Build & download**. Save the ZIP as **pool-8.zip** in your Downloads folder. If the browser auto-saves `strata-x86_64-profiling.zip`, rename it to `pool-8.zip`.

| Block size in bytes | Block count | Why it is here |
|---:|---:|---|
| 64 | 32 | Small control records, unused in this example |
| 256 | 16 | Spare space to show class isolation |
| 1024 | 4 | One 768-byte PMR vector, tag 17 |
| 4096 | 8 | Each 3,500-byte frame needs one slot, tag 42 |
| 16384 | 2 | A separate 12,000-byte request, tag 77 |

![First profile with eight 4 KiB slots, all profiling options and port 9415](images/designer.png)

## 4. Integrate the downloaded SDK in Terminal B

The example is a normal C++17 application. Copy it beside the extracted SDK to show it can build without paths to Strata's repository headers. Use a new directory for each SDK. If the directory already exists, choose a new name throughout.

```bash
mkdir "$HOME/strata-sdk8"
cd "$HOME/strata-sdk8"
unzip "$HOME/Downloads/pool-8.zip"
cp "$HOME/strata-show/examples/live-demo/receiver.cpp" .
cat strata.ini
cat include/strata_config.h
make -B -j2 all
ls -lh build/x86_64/libstrata.a build/x86_64/libstrata_probe.so
```

Expect `bind=127.0.0.1` and `port=9415`. The ZIP may contain prebuilt libraries. The make command rebuilds them locally, including when only source was downloaded. Keep the matching headers, libraries and profile from the same SDK.

### Explain the integration to the customer

Open [receiver.cpp](receiver.cpp) in an editor. The example already contains these steps. You can compile the file unchanged.

- Include `"strata.hpp"` to get the C API and PMR adapter. Call `st_init()` once before the processing threads start.
- `take()` wraps `st_acquire(bytes, alignment, tag, &id)`. Check the pointer before using it. Store both pointer and ID until the buffer is returned. A null result drops that frame.
- `put()` calls `st_release(pointer, id)`. Check the return code before discarding ownership. When tracing is compiled out, the example uses `st_alloc` and `st_free`.
- `receive()` places a vector of 192 floats in a Strata PMR resource. Its 768-byte allocation uses the 1,024-byte class. The resource must outlive the vector. Destroy the vector to return its storage. Calling `clear()` alone can retain capacity.
- `work()` generates synthetic CPU load. Its optional heap comparison is disabled at startup.

For a small integration in another program, the essential operations look like this inside a C++ function. This snippet uses a tracing-enabled SDK. The full example adds checks and handles multiple frames.

```cpp
#include "strata.hpp"
#include <vector>

int process_one_frame() {  // Call after st_init() succeeds in main.
    uint64_t id = 0;
    void* frame = st_acquire(3500, 64, 42, &id);
    if (!frame) return 1;
    // Process the frame here.
    return st_release(frame, id);
}

void process_filter() {
    strata::resource pool(17);
    std::pmr::vector<float> taps(&pool);
    taps.resize(192, 0.5f);
}  // taps returns its storage before pool is destroyed.
```

A C application includes `strata.h` instead. See [the C example](../basic.c) and the generated SDK's `examples/basic.c`. Ordinary STL containers and unrelated library allocations do not automatically use the pool.

## 5. Compile and run manually in Terminal B

```bash
cd "$HOME/strata-sdk8"
g++ -std=c++17 -O2 -pthread -fno-builtin-malloc -fno-builtin-free \
    -Iinclude -Wl,-E receiver.cpp build/x86_64/libstrata.a -o receiver

STRATA_CONFIG=./strata.ini \
LD_PRELOAD=./build/x86_64/libstrata_probe.so \
./receiver
```

- `-Iinclude` selects the generated headers. The static library supplies the pool. Put it after the application source.
- `-Wl,-E` exports executable symbols so the probe can read the pool. The two `-fno-builtin` flags preserve the deliberate heap comparison calls.
- `LD_PRELOAD` loads the probe into this one program. `STRATA_CONFIG` points it at the address configuration. Keep both assignments on the launch command.

The terminal should show `3/3 frames accepted`, `4096 B: 3/8`, `misses 0` and `large OK`. It is now waiting for a command. In a spare terminal, check the probe independently.

```bash
curl -fsS http://127.0.0.1:9415/v1/stats | python3 -m json.tool
```

## 6. Connect the running process to the UI

Go to **Live monitor → Add process**. Fill in the following fields.

| Field | Entry |
|---|---|
| Process name | Receiver 8 |
| Board IPv4 | 127.0.0.1 |
| Probe port | 9415 |
| SSH jump host and Board SSH user | Leave both blank |

![Adding the receiver on the local machine](images/add.png)

Click **Add process**. Allow two or three seconds for **1 connected** and CPU deltas. Select **Receiver 8 → Overview**. The PID should match the PID in the HTTP response. The process row aggregates all classes. Scroll down to see each class separately.

## 7. Demonstrate a full class and trace one buffer

Type a single letter followed by **Enter** in Terminal B, then wait for two dashboard refreshes. Each state persists.

1. Type **b** once. Nine frames request 3,500 bytes each. In **Overview** the **4 KiB** row reads **8 / 8**, **100% peak**, **1 miss**. The 16 KiB class shows **1 / 2**. The independent large request succeeded. Strata does not borrow a larger slot or fall back to malloc for the ninth frame.
2. Optional analysis while the class is full. Select **Advisor → Receiver 8 → Built-in checks · No model → Pool sizing → Analyze process**. Review the evidence. No key or model is needed. The checks may suggest trialling ten blocks. We choose twelve to leave three spare slots for this burst. Analysis does not change a running pool.
3. Return to **Live monitor → Allocation trace**. Note the oldest active tag 42 ID printed by the receiver. Type **h**. The queue drains except for that one frame. Its age keeps increasing. This deliberate hold demonstrates how to investigate an outstanding buffer. It is not proof of a leak.
4. Select **Export all records** to get the JSON. The UI shows a bounded sample. For a repeatable export, leave the receiver in this state until the download finishes. **Pause** freezes the browser display only. Resume before continuing.
5. Type **r**. The ID now shows **Returned** and a release timestamp. All classes return to zero in use. Peak and misses remain until the process restarts.

![Eight of eight slots occupied with one missed request](images/burst-8.png)

![One active frame remains after the queue drains](images/hold.png)

## 8. Show thread CPU and deliberate heap activity

- Select **Threads** and type **c**. Watch `iq-worker` for several seconds. Type **c** again to reduce load. 100% represents one logical CPU. Actual values depend on scheduling.
- Select **Memory** and type **m**. The comparison loop deliberately calls malloc/free and C++ new/delete. Watch calls per second rise. Type **m** again to stop it. Heap activity can be high while RSS stays nearly flat. Static sections, heap estimates, pool capacity and RSS overlap.
- Type **n** for three frames or **s** to print the current state. For a separate heap audit of the framework's successful paths, run `make audit` from the repository root.

![Heap rates during the optional comparison loop](images/heap.png)

## 9. Resize, rebuild and compare two processes

Keep Receiver 8 running. In **Pool designer** change just the **4096** row's count to **12** and **Port** to **9416**. The payload becomes **90 KiB**. Alternatively import [pool-12.json](pool-12.json). Save, generate and download again. Rename the new file to **pool-12.zip**. Changing a browser profile never changes storage inside a running executable.

To demonstrate customization, use **Add class**, enter size **8192** and count **2**, then use its trash icon to remove it before generating. For this comparison the count and port should be the only differences.

**Terminal C** runs the same application source against the new SDK.

```bash
mkdir "$HOME/strata-sdk12"
cd "$HOME/strata-sdk12"
unzip "$HOME/Downloads/pool-12.zip"
cp "$HOME/strata-show/examples/live-demo/receiver.cpp" .
make -B -j2 all
g++ -std=c++17 -O2 -pthread -fno-builtin-malloc -fno-builtin-free \
    -Iinclude -Wl,-E receiver.cpp build/x86_64/libstrata.a -o receiver
STRATA_CONFIG=./strata.ini LD_PRELOAD=./build/x86_64/libstrata_probe.so ./receiver
```

Use **Add process** again with **Receiver 12**, `127.0.0.1`, port **9416**, and blank SSH fields. Type **b** in Terminal C. Select each process in turn. For a side-by-side comparison, open the portal in another tab and select a different row in each tab.

| First burst after a fresh start | 4 KiB in use | Free | Peak | Misses |
|---|---:|---:|---:|---:|
| Receiver 8 | 8 / 8 | 0 | 100% | 1 |
| Receiver 12 | 9 / 12 | 3 | 75% | 0 |

![The larger pool handles the identical burst with no misses](images/burst-12.png)

If you already drained Receiver 8, its peak and misses preserve the first result. Repeating **b** adds another miss on that process. Type **f** to request exactly one more frame than the selected build can fit. Receiver 12 then accepts 12 of 13 and records its first miss.

To finish, type **q** in Terminals B and C. Stop the portal with **Ctrl+C** in Terminal A. For a deployment exercise, choose **Pool only** and generate a fresh SDK. The same receiver compiles with its non-tracing path. Run `./receiver` without the preload. That build has no live monitoring.

## If something goes wrong

| Symptom | Check |
|---|---|
| No dashboard | Keep Terminal A running. Use port 3101 for the UI, never 9415. |
| Approve this endpoint | Check the exact IP and port in the project’s targets.json and restart Terminal A. |
| Address already in use | Stop the automatic example or the previous process with q. Check `ss -lnt` for the conflicting port. |
| Old rows or profile | Start a fresh private session. The browser remembers settings by address and UI port. |
| Probe offline | Check `pwd`, `cat strata.ini`, library paths and the curl test. Wait two refreshes. |
| CPU visible but no classes | Recompile with `-Wl,-E`, the matching libstrata.a, and Pool metrics enabled. |
| No probe library | Enable all five features, download again and run make inside a fresh SDK folder. |
| Wrong counts | Check `profile.json` in the extracted SDK. Recompile and restart the correct receiver. |
| PID or timestamps differ from screenshots | These values belong to the current process and boot. Compare counts and IDs within a run. |

For remote targets, follow [the board guide](AARCH64.md). Keep both HTTP services private. The probe and portal have no built-in HTTP authentication.
