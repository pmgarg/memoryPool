"""Run the same C++ application with two real generated SDKs on localhost."""
import argparse
import io
import json
import os
from pathlib import Path
import platform
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from http.server import ThreadingHTTPServer
import zipfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
import generate
import portal

HOST = "127.0.0.1"
MENU = "n normal | b burst 9 | f fill+1 | h hold one | r return all | c CPU | m heap test | s status | q quit"


def profile(path):
    cfg = generate.validate(json.loads(path.read_text()))
    if cfg['bind'] != HOST:
        raise ValueError("Use a profile bound to 127.0.0.1.")
    if not all(cfg[k] for k in ('live', 'trace', 'pool', 'cpu', 'memory')):
        raise ValueError("Enable all five features for this live walkthrough.")
    # The frame, filter and large request must use three separate classes.
    sizes = [b for b, _ in cfg['classes']]
    selected = [next((b for b in sizes if b >= n), None) for n in (768, 3500, 12000)]
    if None in selected or len(set(selected)) != 3:
        raise ValueError("Provide distinct fits for 768, 3500 and 12000 bytes, e.g. 1024, 4096, 16384.")
    return cfg


def build(cfg, folder, sdk):
    target = cfg['target']
    root = None
    compiler = ['g++']
    if target == 'aarch64':
        compiler = ['aarch64-linux-gnu-g++']
        root = os.getenv('STRATA_ARM_SYSROOT') or os.getenv('SYSROOT')
        if root:
            compiler.append('--sysroot=' + root)
    if sdk:
        # Rebuild the user's extracted, trusted SDK locally for the host ABI.
        if (sdk / 'include/strata_config.h').read_text() != generate.header(cfg):
            raise ValueError("Headers and profile differ. Extract a fresh Strata SDK.")
        for subdir in ('src', 'include'):
            shutil.copytree(sdk / subdir, folder / subdir)
        shutil.copyfile(sdk / 'Makefile', folder / 'Makefile')
        shutil.copyfile(sdk / 'strata.ini', folder / 'strata.ini')
        if (folder / 'strata.ini').read_text().splitlines() != ['bind=' + HOST, f"port={cfg['port']}"]:
            raise ValueError("Use the original SDK strata.ini matching its profile.")
        subprocess.run(['make', '-s', '-j2', 'all'], cwd=folder, check=True,
                       env=dict(os.environ, SYSROOT=root) if root else None)
    else:
        payload, compiled = generate.generate(cfg.copy())
        if not compiled:
            raise ValueError("Install make, gcc, g++ and binutils for the selected target.")
        with zipfile.ZipFile(io.BytesIO(payload)) as archive:
            archive.extractall(folder)
    subprocess.run(compiler + ['-std=c++17', '-O2', '-Wall', '-Wextra', '-pthread',
                    '-fno-builtin-malloc', '-fno-builtin-free', '-Iinclude', '-Wl,-E',
                    str(HERE / 'receiver.cpp'), f'build/{target}/libstrata.a', '-o', 'receiver'],
                   cwd=folder, check=True)


def send(children, key):
    for _, child in children:
        child.stdin.write(key + '\n')
        child.stdin.flush()
    for name, child in children:
        line = child.stdout.readline()
        if not line:
            raise RuntimeError(name + " exited unexpectedly.")
        print(name, '|', line.rstrip(), flush=True)


def wait_for(targets, predicate, description):
    for _ in range(65):
        values = [portal.read(t) for t in targets]
        if all('classes' in v for v in values) and predicate(values):
            return values
        time.sleep(.1)
    raise RuntimeError("Timed out waiting for " + description)


def check(targets, children):
    def state(used, misses, peaks):
        def matches(values):
            rows = [next(c for c in v['classes'] if c['size'] == 4096) for v in values]
            return ([c['used'] for c in rows] == used and [c['misses'] for c in rows] == misses
                    and [c['peak'] for c in rows] == peaks)
        return matches
    wait_for(targets, state([3, 3], [0, 0], [3, 3]), 'initial load')
    send(children, 'b')
    samples = wait_for(targets, state([8, 9], [1, 0], [8, 9]), 'burst')
    if not all({17, 42, 77} <= {r['tag'] for r in v['active']} for v in samples):
        raise RuntimeError("Missing PMR, frame or independent large allocation")
    oldest = [next(r['id'] for r in v['active'] if r['tag'] == 42) for v in samples]
    send(children, 'h')
    values = wait_for(targets, state([1, 1], [1, 0], [8, 9]), 'held blocks')
    if not all(len(v['active']) == 1 and v['active'][0]['id'] == oid for v, oid in zip(values, oldest)):
        raise RuntimeError("Held ID changed")
    send(children, 'r')
    values = wait_for(targets, state([0, 0], [1, 0], [8, 9]), 'drain')
    if any(v['active'] or not any(r['id'] == oid for r in v['recent']) for v, oid in zip(values, oldest)):
        raise RuntimeError("Missing return record")
    send(children, 'c')
    send(children, 'm')
    wait_for(targets, lambda vs: all(all((v['rates'].get(k) or 0) > 0 for k in ('malloc','free','new','delete'))
             and any(t['name'] == 'iq-worker' and (t['cpu'] or 0) > 0 for t in v['threads']) for v in vs),
             'CPU and heap activity')
    send(children, 'f')
    wait_for(targets, state([8, 12], [2, 1], [8, 12]), 'capacity plus one')
    print("PASS: live class usage, misses, IDs, returns, PMR, threads and heap counters.")


def serve(args, configs, server, directory, children):
    for i, cfg in enumerate(configs):
        port = cfg['port']
        size, count = next(pair for pair in cfg['classes'] if pair[0] >= 3500)
        label = ('Baseline' if not i else 'Resized') if len(configs) == 2 else 'Receiver'
        name = f"{label} ({count} slots)"
        target = dict(name=name, ip=HOST, port=port)
        portal.demo.append(target)
        portal.routes[portal.identity(target)] = (HOST, port)
        if args.monitor_only:
            continue
        with socket.socket() as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind((HOST, port))
        folder = directory / str(port)
        folder.mkdir()
        print(f"Building {name} with {size}-byte blocks, probe {HOST}:{port} ...", flush=True)
        build(cfg, folder, args.sdk)
        probe = f"./build/{cfg['target']}/libstrata_probe.so"
        command = ['./receiver']
        env = os.environ.copy()
        if args.arm:
            # Only preload the ARM library inside the guest.
            command = ['qemu-aarch64', '-L', os.getenv('QEMU_LD_PREFIX', '/usr/aarch64-linux-gnu'),
                       '-E', 'LD_PRELOAD=' + probe, '-E', 'STRATA_CONFIG=./strata.ini'] + command
        else:
            env.update(LD_PRELOAD=probe, STRATA_CONFIG='./strata.ini')
        child = subprocess.Popen(command, cwd=folder, text=True, stdin=subprocess.PIPE,
                                 stdout=subprocess.PIPE, env=env)
        children.append((name, child))
        if not child.stdout.readline():
            raise RuntimeError("Receiver startup failed")
    portal.DEFAULT = configs[0]
    stop = threading.Event()

    def poll():
        while not stop.is_set():
            for key in portal.routes:
                portal.fetch(key)
            stop.wait(1)
    poller = threading.Thread(target=poll, daemon=True)
    poller.start()
    try:
        if children:
            wait_for(portal.demo, lambda vs: all(v['pid'] == child.pid for v, (_, child)
                     in zip(vs, children)), 'the correct probe PIDs')
        print(f"Open http://{HOST}:{args.port} in a private browser window.", flush=True)
        if args.monitor_only:
            server.serve_forever()
            return
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            if args.check:
                check(portal.demo, children)
                return
            print(MENU)
            send(children, 's')
            while True:
                command = input('Command + Enter > ').strip().lower()
                if command == 'q':
                    return
                if command in list('nbfhrcms'):
                    send(children, command)
                else:
                    print(MENU)
        finally:
            server.shutdown()
    finally:
        stop.set()
        poller.join(3)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=3100, help='Dashboard port')
    parser.add_argument('--arm', action='store_true', help='Cross-build and use QEMU AArch64 on x86-64')
    group = parser.add_mutually_exclusive_group()
    group.add_argument('--profile', type=Path, help='Generate and run a single JSON profile')
    group.add_argument('--sdk', type=Path, help='Rebuild from a trusted extracted SDK directory')
    group.add_argument('--monitor-only', action='store_true', help='UI only, listening for both probes')
    group.add_argument('--check', action='store_true', help='Run the scripted rehearsal and exit')
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error('Invalid dashboard port')
    if not args.monitor_only and (sys.platform != 'linux' or platform.machine() != 'x86_64'):
        parser.error('This example requires x86-64 Linux')
    if args.sdk:
        args.profile = args.sdk / 'profile.json'
    paths = [args.profile] if args.profile else [HERE/'pool-8.json', HERE/'pool-12.json']
    configs = [profile(path) for path in paths]
    for cfg in configs:
        if args.arm and not args.sdk:
            cfg['target'] = 'aarch64'
        if (cfg['target'] == 'aarch64') != args.arm:
            parser.error('For an AArch64 SDK use --arm. Otherwise use an x86-64 SDK.')
    children = []
    with ThreadingHTTPServer((HOST, args.port), portal.Handler) as server, tempfile.TemporaryDirectory() as tmp:
        try:
            serve(args, configs, server, Path(tmp), children)
        finally:
            for _, child in children:
                child.stdin.close()
            for _, child in children:
                try:
                    child.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()
    if any(child.returncode for _, child in children):
        raise RuntimeError("Receiver did not shut down cleanly")


if __name__ == '__main__':
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        pass
    except (ValueError, OSError, RuntimeError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
