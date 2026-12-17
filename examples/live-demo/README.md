# Can the receiver handle nine frames?

Show the same C++17 application with two different static memory pools. Both processes and the Strata UI run on **one x86-64 Linux computer**. The receiver simulates a burst of signal frames. No board, radio, cloud API or model is required.

**[Manual setup from an empty UI](MANUAL.md)** · **[AArch64 board and QEMU](AARCH64.md)** · [Application code](receiver.cpp) · [Small pool](pool-8.json) · [Resized pool](pool-12.json)

## Before the meeting

Use x86-64 Linux with glibc 2.33 or newer, Python 3.10+, GNU Make and GCC/G++ with C++17 support. On Ubuntu 22.04/24.04 or Debian 12/13, install missing tools once.

```bash
sudo apt update
sudo apt install -y git build-essential python3 unzip curl
```

Get a fresh checkout, skipping the large videos. If you already have the latest code, open a terminal at the project root instead.

```bash
git clone --depth 1 --filter=blob:none --sparse https://github.com/pmgarg/memoryPool.git strata-show
cd strata-show
git sparse-checkout set examples include src docs web tests
```

Run this optional rehearsal from the project root. It builds both SDKs and receivers, checks live HTTP samples, and exits. Look for **PASS**. No browser is needed for the check.

```bash
python3 examples/live-demo/show.py --check
```

## Start the live presentation

```bash
python3 examples/live-demo/show.py
```

Open [http://127.0.0.1:3100](http://127.0.0.1:3100) in a fresh private browser window. Keep the terminal beside it. The launcher uses the real SDK generator and profiler. It registers two local processes on ports 9415 and 9416 and polls them every second. Wait for **2 connected**. Leave the launcher running.

## Three-minute script

Enter one letter in the **terminal**, press **Enter**, then allow two or three seconds for the dashboard to catch up. Each state stays in place until you change it.

| Action | Where to look | What to tell the audience |
|---|---|---|
| Select **Baseline (8 slots)** | **Overview**, 4 KiB row | Three 3,500-byte frames are in use. Each occupies one 4,096-byte slot. |
| Type `b` once | Same row | Nine frames arrive. Eight fit. One request fails even though the 16 KiB class still has a free slot. |
| Click **Resized (12 slots)** | **Overview** | The identical burst uses 9 of 12 slots, or 75%. Zero misses. Four more slots cost 16 KiB in payload. |
| Type `h` | **Allocation trace** | Only the oldest frame remains active. Compare its ID to the terminal. Its age grows until we release it. |
| Type `r` | **Allocation trace**, then **Overview** | The ID moves to Returned. Usage reaches zero. Peak and misses retain the process history. |
| Type `c` | **Threads** | The synthetic work increases on iq-worker. Type `c` again to reduce it. |
| Type `m` | **Memory** | A separate test loop deliberately calls malloc/free and new/delete. Type `m` again to stop it. |
| Type `f` | **Overview** | Each receiver asks for its own capacity plus one. Both classes fill and each gains one miss. |
| Type `n`, then `s` | Both windows | Restore three frames and print the current status. |
| Type `q` | Terminal | Return all blocks and stop both receivers and the UI. |

### What success looks like after the first burst

![The first pool is full and has one miss](images/burst-8.png)

![The resized pool serves nine frames with three slots free](images/burst-12.png)

The table in **Overview** is per class. The process bar combines payload bytes across classes. A low overall percentage can hide a full class. Each repeated burst resets the queue and increments the baseline miss count again. Restart for clean counters.

## Use your own generated SDK

Stop the launcher first. The following are independent alternatives, each serving one receiver. Use the five monitoring features and separate classes for 768, 3,500 and 12,000 bytes. The launcher expects loopback and an unchanged generated configuration. Only run SDKs you trust.

```bash
python3 examples/live-demo/show.py --profile examples/live-demo/pool-8.json
# Or use the extracted SDK directory from the manual walkthrough
python3 examples/live-demo/show.py --sdk "$HOME/strata-sdk8"
```

If port 3100 is occupied, add `--port 3110` and browse to port 3110. A busy probe port requires stopping the previous receiver or choosing different probe ports in the profiles. The launcher uses temporary build directories. For permanent binaries and a completely manual demonstration, follow [the manual](MANUAL.md).

This demonstration measures a specific sample workload. The PMR vector and frame storage use static pools. Thread startup, the C++ runtime and diagnostics can allocate separately. Run `make audit` in the repository root for the separate 10,000-cycle observed heap test.
