# Rescue Runbook (field-verified)

> Tools: [`host/cli_rescue.py`](../host/cli_rescue.py) (CLI/AdbWinApi transport),
> [`pico/inject_payload.py`](../pico/inject_payload.py), [`host/restore_rescue.py`](../host/restore_rescue.py).
> Distilled from the 2026-12-10~11 field rescue. **Use only on cameras you own or are authorised to repair.**

## 0. Red lines
- Write only **confirmed-corrupt** partitions you **hold a backup** of; verify by readback where possible.
- **Never write boot0/boot1/partition table**; `cli_rescue.py flash` refuses `nflashaB0/B1`.
- No modified stage1/stage2, no homemade payloads, no blind MMIO probes.
- **Third-party (service) writes are untrusted**: verify n2/n4 format/content before powering on (§6).

## 1. Switch state gates injection
- **ON** = normal boot / boot-loop when bricked → BootROM serial boot reachable → injectable.
- **OFF + USB** = **charging mode (`054C:0994`)** which **bypasses BootROM serial boot** → injection silently fails.
- Early boot loop (e.g. `0x300E`) fails **before** kernel USB init → **no 0994/18D1/0000 enumeration is expected**, not a USB hardware fault.
- After flash/reset the camera may fall to charging; **switch OFF→ON** before re-injecting.

## 2. Power-on sampling window (key to injection)
- BootROM samples the Multi carrier **only at power-on**; GP27 is a **warm reset** and does not re-sample.
- Injecting right after first connect (camera already on) often fails; do a **real power cycle (OFF→ON) with carrier live**.
- Verified: `--record-gap 0.0144 --reset-delay 0.5`; `--record-gap 0.144` also worked for stage1 (gives ROM time for large MEM_WRITE).
- `--self-proof` (1-long-7-short `0x2007`) confirms link/ROM takeover; retry + switch-cycle when intermittent.

## 3. Transport choice
- On some Windows hosts **pyusb/libusb bulk stalls (pipe error)** while **fastboot CLI (AdbWinApi) works** → use `cli_rescue.py`.
- Driver: Zadig preset **Android-GUID WinUSB** (`A7M4-Fastboot.cfg`); libwdi auto-generated drivers misbehaved on large bulk.
- `oem call:fe300001` re-enumerates USB into stage2; **its reply read timing out is expected**; confirm via `getvar version-bootloader`.

## 4. Large-transfer wedge & chunking
- On degraded units **sustained large bulk (IN or OUT) wedges**: IN ~2×4KB reads/session; OUT large partitions may fail mid-way.
- Read in **small chunks** (`fetch --chunk 4096`); after a wedge **re-enter with a fresh inject** and resume.
- Write via sparse (`restore_rescue.py --prepare-only` → `.simg`); `Fetching super … no partition` in flash output is a **benign** Android fastboot message.

## 5. Partition roles (A7R3/A7R3A SDM2)
- n2 settings `/setting` (vfat); n4 calibration (`CMMeX`); n5 WBI self-heal; n7 rootfs (ext2);
  n10 `/etc`+`/tmp` (vfat); n15 /usr app libs (ext2); n6/n11 vfat data; n3 vfat FAT16.
  boot0/1 = boot; LBA0 = SDM2 table (`642800.1`).
- Corruption signatures: `0xAA/0x8A/0xAE/0xEA` alternation = bit-level; **zeroed FAT/file headers** = zero-fill.
  Structured diffs vs backup (e.g. service-rewritten n2/n4) ≠ corruption; judge by format/content.

## 6. Post-service verification (root-cause lesson)
- The persistent brick here was caused by **service writing n2 as raw TLV (not vfat) / mismatched n4 calibration** → `/setting` mount fail → early boot loop.
- Restoring healthy n2 (vfat) + n4 (`CMMeX`) booted immediately. **Read n2/n4 heads and check format** (`eb3c90` / `CMMeX`) before powering on after service.
- Pre-service backups are life-saving; after restoring n2/n4 to pre-service state, reconfigure settings / check calibration.

## 7. Retention test
- Re-read **formerly-corrupt regions** after restore and compare to backup (`cli_rescue.py verify`); MATCH = held.
- IN allows ~2×4KB per session → sample across sessions; do not extrapolate to the whole device.