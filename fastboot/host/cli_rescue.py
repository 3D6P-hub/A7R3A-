#!/usr/bin/env python3
"""CLI(AdbWinApi)-based rescue transport for the fastboot route.

Why this exists: on some Windows hosts pyusb/libusb bulk transfers stall
(pipe error) against the stage1/stage2 DWC3 gadget while the Android
platform-tools `fastboot` CLI (AdbWinApi) works. This tool drives the whole
rescue chain through the CLI instead of pyusb:

  enter   -> Pico BootROM inject (stage1) and wait for 18D1:4EE0
  stage2  -> fastboot stage <stage2.bin> ; oem load:fe300000 ; oem call:fe300001
  fetch   -> chunked `fastboot fetch <part> <tmp> <off> <size>` (small chunks;
             large single reads can wedge the gadget on degraded units)
  flash   -> fastboot flash <part> <sparse image>
  verify  -> compare a fetched region against a backup image slice (SHA-256)

Operational notes (see docs/rescue-runbook.md):
  * Camera switch must be ON (boot loop). OFF+USB = charging mode (054C:0994)
    which BYPASSES BootROM serial boot; injection then silently fails.
  * BootROM samples the carrier only at power-on. Align injection with a real
    power cycle (switch OFF->ON) or use --reset-delay to place records in the
    power-on window. Verified: --record-gap 0.0144 --reset-delay 0.5.
  * `oem call` jumps to stage2 which re-enumerates USB; its reply read normally
    times out. That is expected; confirm stage2 via `getvar version-bootloader`.
  * Sustained large bulk transfers (IN or OUT) can wedge the gadget on degraded
    units; use small chunks and re-enter (fresh inject) after a wedge.

Only use on cameras you own or are authorised to repair. Flash writes are
restricted to partitions you explicitly name; boot0/boot1/partition-table are
NOT writable here by design.
"""
import argparse
import hashlib
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
STAGE2 = HERE.parent / 'prebuilt' / 'stage2-flash.bin'
INJECT = HERE.parent / 'pico' / 'inject_payload.py'
BOOT0_DEFAULT = None  # caller must supply --boot0
STAGE2_LOAD = 0xFE300000
NO_WRITE = {'nflashaB0', 'nflashaB1'}


def fb(args, fb_exe, timeout):
    try:
        p = subprocess.run([fb_exe] + args, capture_output=True, text=True,
                           timeout=timeout)
        return (p.stdout or '') + (p.stderr or ''), p.returncode
    except subprocess.TimeoutExpired:
        return 'TIMEOUT', -1


def sha(b):
    return hashlib.sha256(b).hexdigest()


def cmd_enter(a):
    inj = [sys.executable, '-B', str(INJECT), '--port', a.port,
           '--file', str(HERE.parent / 'prebuilt' / 'stage1.bin'),
           '--duration', str(a.duration), '--record-gap', str(a.record_gap),
           '--reset-delay', str(a.reset_delay)]
    if a.boot0:
        inj += ['--boot0', str(a.boot0)]
    for attempt in range(1, a.retries + 1):
        print(f'[enter] attempt {attempt}', flush=True)
        subprocess.run(inj, capture_output=True, text=True, timeout=a.duration + 60)
        deadline = time.monotonic() + a.wait
        while time.monotonic() < deadline:
            out, _ = fb(['devices'], a.fastboot, 10)
            if 'fastboot' in out and '????' not in out:
                print('[enter] stage1 enumerated', flush=True)
                return 0
            time.sleep(2)
        print('[enter] no enumeration; if camera shows 054C:0994 it is in '
              'charging mode -> switch OFF->ON and retry', flush=True)
    return 1


def cmd_stage2(a):
    out, rc = fb(['stage', str(a.stage2)], a.fastboot, 30)
    if 'OKAY' not in out:
        print('[stage2] stage failed: ' + out.strip(), flush=True)
        return 1
    out, rc = fb(['oem', f'load:{STAGE2_LOAD:08x}'], a.fastboot, 30)
    if 'OKAY' not in out:
        print('[stage2] load failed: ' + out.strip(), flush=True)
        return 1
    fb(['oem', f'call:{STAGE2_LOAD | 1:08x}'], a.fastboot, 6)  # timeout expected
    out, _ = fb(['getvar', 'version-bootloader'], a.fastboot, 15)
    if 'a7r3-stage2' in out:
        print('[stage2] running: ' + out.strip().splitlines()[0], flush=True)
        return 0
    print('[stage2] not confirmed: ' + out.strip(), flush=True)
    return 1


def cmd_fetch(a):
    out_path = Path(a.out)
    total = a.size
    chunk = a.chunk
    with open(out_path, 'wb') as fh:
        off = a.offset
        while off < a.offset + total:
            n = min(chunk, a.offset + total - off)
            tmp = out_path.with_suffix('.chunk')
            o, rc = fb(['fetch', a.partition, str(tmp), str(off), str(n)],
                       a.fastboot, 60)
            if 'OKAY' not in o or not tmp.exists() or tmp.stat().st_size != n:
                print(f'[fetch] wedge/fail at {off}; re-enter and resume', flush=True)
                return 1
            fh.write(tmp.read_bytes())
            tmp.unlink()
            off += n
    print(f'[fetch] {out_path} {out_path.stat().st_size} B', flush=True)
    return 0


def cmd_flash(a):
    if a.partition in NO_WRITE:
        print('[flash] refused: boot area is not writable by this tool', flush=True)
        return 2
    o, rc = fb(['flash', a.partition, str(a.image)], a.fastboot, a.timeout)
    ok = 'Finished' in o and 'Command failed' not in o
    print('[flash] ' + ('OK' if ok else 'FAIL'), flush=True)
    if not ok:
        print(o.strip()[-800:], flush=True)
    return 0 if ok else 1


def cmd_verify(a):
    tmp = Path(a.out)
    o, rc = fb(['fetch', a.partition, str(tmp), str(a.offset), str(a.size)],
               a.fastboot, 60)
    if 'OKAY' not in o or not tmp.exists():
        print('[verify] fetch failed', flush=True)
        return 1
    live = tmp.read_bytes()
    with open(a.backup, 'rb') as fh:
        fh.seek(a.offset)
        bk = fh.read(a.size)
    ok = sha(live) == sha(bk)
    print(f'[verify] {a.partition}[{a.offset}:+{a.size}] '
          f'{"MATCH" if ok else "DIFF"}', flush=True)
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--fastboot', default='fastboot')
    sub = ap.add_subparsers(dest='cmd', required=True)

    e = sub.add_parser('enter', help='inject stage1 and wait for enumeration')
    e.add_argument('--port', required=True)
    e.add_argument('--boot0', required=True)
    e.add_argument('--duration', type=float, default=18)
    e.add_argument('--record-gap', type=float, default=0.0144)
    e.add_argument('--reset-delay', type=float, default=0.5)
    e.add_argument('--wait', type=float, default=70)
    e.add_argument('--retries', type=int, default=3)
    e.set_defaults(fn=cmd_enter)

    s = sub.add_parser('stage2', help='load+call stage2 via CLI')
    s.add_argument('--stage2', type=Path, default=STAGE2)
    s.set_defaults(fn=cmd_stage2)

    f = sub.add_parser('fetch', help='chunked partition read')
    f.add_argument('partition')
    f.add_argument('out')
    f.add_argument('--offset', type=int, default=0)
    f.add_argument('--size', type=int, required=True)
    f.add_argument('--chunk', type=int, default=4096)
    f.set_defaults(fn=cmd_fetch)

    w = sub.add_parser('flash', help='flash a sparse image to a user partition')
    w.add_argument('partition')
    w.add_argument('image', type=Path)
    w.add_argument('--timeout', type=float, default=150)
    w.set_defaults(fn=cmd_flash)

    v = sub.add_parser('verify', help='compare fetched region to backup slice')
    v.add_argument('partition')
    v.add_argument('backup', type=Path)
    v.add_argument('out')
    v.add_argument('--offset', type=int, default=0)
    v.add_argument('--size', type=int, default=4096)
    v.set_defaults(fn=cmd_verify)

    a = ap.parse_args()
    sys.exit(a.fn(a))


if __name__ == '__main__':
    main()