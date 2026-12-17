# Run the same receiver on an AArch64 Linux board

Keep the **UI on your x86-64 Linux workstation**. Build [receiver.cpp](receiver.cpp) for 64-bit ARM and move just the application, its matching ARM probe and its configuration to the board. The pool is linked into the executable. No Python, UI or compiler is required on the board when cross-compiling.

**An IP change alone cannot convert an x86 executable into an ARM executable.** Once the ARM build is deployed, a new board address only affects routing and the bind address. No source edit is required.

The native x86-64 and emulated AArch64 builds were tested using the same application, generated SDKs and dashboard. QEMU verifies behavior. Real board timing, the board's libraries, networking and hardware I/O still need validation.

## 1. Check your board

In a terminal on the board, run the following.

```bash
uname -m
getconf GNU_LIBC_VERSION
ip -4 addr show
```

Look for **aarch64** and **glibc 2.33 or later** for the memory profiler. A dynamically linked application also needs a compatible C++ runtime and Linux procfs. For a vendor or Yocto image, use the matching toolchain and target sysroot. A 32-bit ARM or musl image needs different support. The example uses synthetic data and does not access RF hardware.

The examples below use `192.168.1.50` as the board IP and `radio` as the SSH user. Replace them with your values.

## 2. Generate an ARM SDK on the workstation

Follow [manual setup steps 1–3](MANUAL.md#1-prepare-a-clean-project-in-terminal-a) for the checkout and portal. On Debian or Ubuntu install the GNU cross toolchain.

```bash
sudo apt update
sudo apt install -y gcc-aarch64-linux-gnu g++-aarch64-linux-gnu binutils-aarch64-linux-gnu libc6-dev-arm64-cross
aarch64-linux-gnu-g++ -dumpmachine
```

1. Open [the portal](http://127.0.0.1:3101) and select **Pool designer → Import JSON → pool-8.json** from `examples/live-demo`.
2. **After importing**, set **Architecture** to **AArch64 · Linux**. The saved example profile initially selects x86-64. Leave the five features on, 64-byte alignment and eight blocks of 4,096 bytes.
3. For SSH, keep **Bind IPv4** at `127.0.0.1` and **Port** at `9415`. For an isolated direct network, follow step 5B.
4. Select **Save profile → Generate SDK → AArch64 → Build & download**. Rename the download from `strata-aarch64-profiling.zip` to `arm-8.zip`. A source-only ZIP is sufficient when compiling yourself.

## 3. Cross-compile the SDK and application together

In another terminal on the x86-64 workstation, use a fresh folder.

```bash
mkdir "$HOME/strata-arm8"
cd "$HOME/strata-arm8"
unzip "$HOME/Downloads/arm-8.zip"
cp "$HOME/strata-show/examples/live-demo/receiver.cpp" .
make -B -j2 TARGET=aarch64 CROSS=aarch64-linux-gnu- all
aarch64-linux-gnu-g++ -std=c++17 -O2 -pthread \
    -fno-builtin-malloc -fno-builtin-free -Iinclude -Wl,-E \
    receiver.cpp build/aarch64/libstrata.a -o receiver
file receiver build/aarch64/libstrata_probe.so
cat strata.ini
```

Both ELF files must report ARM aarch64. If you use a vendor toolchain, set `CROSS` to its prefix, pass `SYSROOT=/path/to/board-sysroot` to make and pass the same `--sysroot=/path/to/board-sysroot` to the vendor C++ compiler. Do not mix host, board or profile versions.

**Alternative native board build.** If the board has a full compiler and build tools, transfer the extracted ARM SDK and receiver.cpp to the board instead. In that directory run the following. Skip the workstation copy step and use the resulting runtime files from that directory.

```bash
make -B -j2 TARGET=aarch64 CROSS= all
g++ -std=c++17 -O2 -pthread -fno-builtin-malloc -fno-builtin-free \
    -Iinclude -Wl,-E receiver.cpp build/aarch64/libstrata.a -o receiver
cp build/aarch64/libstrata_probe.so .
```

## 4. Copy and launch on the board

On the workstation, from the cross-build folder, set your own login and address.

```bash
cd "$HOME/strata-arm8"
BOARD=radio@192.168.1.50
ssh "$BOARD" 'mkdir -p "$HOME/strata-arm8"'
scp receiver build/aarch64/libstrata_probe.so strata.ini "$BOARD:~/strata-arm8/"
ssh "$BOARD"
```

On the board, check dependencies. If you want direct networking, change `strata.ini` as described in 5B before launching.

```bash
cd "$HOME/strata-arm8"
chmod +x receiver
ldd ./receiver
ldd ./libstrata_probe.so
STRATA_CONFIG=./strata.ini LD_PRELOAD=./libstrata_probe.so ./receiver
```

Keep the terminal open. Type the single-letter commands on **the board**. If a version of GLIBC or GLIBCXX is missing, rebuild against that image’s SDK or build natively. Do not replace the board's system libraries.

## 5A. Connect over SSH, recommended

Keep `bind=127.0.0.1` on the board. In a spare workstation terminal, forward a free local port. This allows a simultaneous x86 receiver on workstation port 9415.

```bash
ssh -NT -o ExitOnForwardFailure=yes -L 127.0.0.1:19415:127.0.0.1:9415 radio@192.168.1.50
```

Leave SSH running. For a jump host, add `-J operator@bastion.example` to the ssh command before the destination, replacing the example host. Use approved SSH keys and verify host fingerprints. When a terminal tunnel is already active, leave both SSH fields blank in the UI.

- On the **workstation**, append `"127.0.0.1:19415"` to the `direct` array in the project’s `targets.json`. Keep the existing entries. Restart `python3 portal.py --bind 127.0.0.1 --port 3101` from the project root.
- Check `curl -fsS http://127.0.0.1:19415/v1/stats | python3 -m json.tool` from the workstation.
- In **Live monitor → Add process** set name **ARM receiver**, Board IPv4 **127.0.0.1**, Probe port **19415**. Click **Add process**.

For the portal-managed jump server option, use the [tunnels configuration](../../docs/INTEGRATION.md#connectivity) instead of running a terminal tunnel. Match the board IP, port, user and jump host in the UI.

## 5B. Connect directly by IP on an isolated trusted lab network

The probe serves read-only plaintext HTTP with no authentication. Restrict the board firewall to the operator workstation. Use SSH on any shared or untrusted network.

1. On the **board**, edit `strata.ini` to match an IPv4 address actually assigned to the board. If the receiver is running, type **q**, then relaunch it after editing.

   ```ini
   bind=192.168.1.50
   port=9415
   ```

2. In the **workstation** project’s `targets.json`, add `"192.168.1.50:9415"` to `direct`. A minimal example for simultaneous local and ARM processes follows. Preserve other routes you still need.

   ```json
   {
     "direct": ["127.0.0.1:9415", "127.0.0.1:9416", "192.168.1.50:9415"],
     "tunnels": []
   }
   ```

3. Restart Terminal A’s portal. Check `curl -fsS http://192.168.1.50:9415/v1/stats | python3 -m json.tool` on the workstation.
4. In **Live monitor → Add process**, enter **ARM receiver**, **192.168.1.50**, **9415**. Leave SSH fields blank. The browser still opens **http://127.0.0.1:3101** on the workstation.
5. If the board changes IP, update the bind address on the board, the workstation allowlist, and the UI row using its pencil button. Restart both services. The pool stays unchanged.

## 6. Compare like for like

Use the **same pool profile** on x86 and ARM. Start each process fresh and enter the same sequence in each terminal. Wait two or three seconds after each action. The 4 KiB class should show the following.

| Command | Eight-slot build | Twelve-slot build |
|---|---|---|
| Startup | 3 / 8, zero misses | 3 / 12, zero misses |
| b | 8 / 8, one miss | 9 / 12, zero misses |
| h | 1 / 8, oldest frame held | 1 / 12, oldest frame held |
| r | 0 / 8, peak 100% | 0 / 12, peak 75% |

The pool payload, class counts, usage, tags and miss pattern are deterministic here. **CPU is not the only measurement that can change.** RSS, heap estimates, ELF static sizes, sampled call rates, PIDs, TIDs, timings and timestamps depend on architecture, libraries, scheduling and runtime. Compare allocation IDs within one process lifetime. The program can reuse a number in another process.

For the second ARM build, import `pool-12.json`, reselect AArch64 and use port 9416. Use a separate directory, executable and matching probe. For simultaneous SSH connections, forward local 19416 to board 9416 and approve the new endpoint. Use **q** to stop each receiver and **Ctrl+C** to stop the tunnel and portal.

## No board available today

Use QEMU user-mode emulation on the x86-64 workstation. Install the cross compiler from step 2 first. Stop previous receivers using ports 9415 and 9416. From the repository root run the following.

```bash
sudo apt install -y qemu-user
python3 examples/live-demo/show.py --arm --check
python3 examples/live-demo/show.py --arm
```

Open [the automatic demo](http://127.0.0.1:3100) and follow the [presentation script](README.md#three-minute-script). For manual emulation of just the cross-built binary, stop that launcher and run the following from the ARM SDK directory. Use loopback for this test. Connect with the manual UI on port 3101 as described in [the x86 guide](MANUAL.md).

```bash
cd "$HOME/strata-arm8"
qemu-aarch64 -L /usr/aarch64-linux-gnu \
    -E STRATA_CONFIG=./strata.ini \
    -E LD_PRELOAD=./build/aarch64/libstrata_probe.so ./receiver
```

Pass the ARM environment through QEMU’s `-E` flags so the host emulator never tries to load an ARM shared object. Emulated CPU usage is not an estimate of board performance.
