# A7R3A Rescue Process (Sony A7R3 / A7R3A Service-Mode & Rescue Toolkit)

**English** | [简体中文](README.md)

Standalone USB Service Mode (`Senser`) and BootROM rescue toolkit for the Sony
A7R3 (`ILCE-7RM3`) and A7R3A (`ILCE-7RM3A`). This repo = **the upstream A7R3
toolkit** (service mode + two-stage bare-metal fastboot) **plus this repo's
A7R3A field-rescue development** (CLI rescue transport, rescue runbook, root-cause
analysis and partition restore).

**Model / firmware validation matrix**:

| Route | A7R3 v3.10 `37113_08.2019110603` | A7R3A fw1.00 `37161_01.2021032401` |
|---|---|---|
| Service mode `linux/` | ✅ upstream field-validated | ❌ unvalidated |
| Rescue `fastboot/` (Pico inject) | ✅ upstream brick→rescue loop | ✅ **this repo field-rescued 2026-12-11** |
| CLI rescue transport `cli_rescue.py` | applicable | ✅ used in this repo's field rescue |

> Use only on cameras you own or are authorized to service. Not affiliated with
> or endorsed by Sony. Credits: [ACKNOWLEDGEMENTS.md](ACKNOWLEDGEMENTS.md).

## This repo's development & field contribution (A7R3A fw1.00)

On top of upstream, this repo adds and field-validates:

- **[`fastboot/host/cli_rescue.py`](fastboot/host/cli_rescue.py)**: CLI (AdbWinApi)
  rescue transport. On some Windows hosts pyusb/libusb bulk stalls (pipe error)
  while the fastboot CLI works; this tool drives enter/stage2/chunked-fetch/flash/verify
  entirely via CLI and refuses writes to boot0/boot1.
- **[Rescue runbook](fastboot/docs/rescue-runbook.en.md)**
  ([zh](fastboot/docs/rescue-runbook.md)): field-verified operational notes —
  **power-on sampling window** (BootROM samples the carrier only at power-on; GP27
  warm reset does not re-sample), **charging-mode bypass** (OFF+USB = 0994 bypasses
  serial boot), **large-transfer wedge & chunking**, red lines, **post-service n2/n4 verification**.
- **2026-12-10~11 A7R3A field rescue**:
  - full chain Pico pp16 → BootROM inject → stage1 (`18d1:4ee0`) → stage2 → eMMC read/write/readback;
  - measured injection params `--record-gap 0.0144 --reset-delay 0.5` (and `0.144` for large records), switch OFF→ON to align the power-on window;
  - **root cause**: persistent boot loop (0x300E) was **service-miswritten n2 (raw TLV, not vfat) / n4 calibration**, not hardware/n11; restoring healthy n2/n4 booted immediately;
  - **15 user partitions restored** (n1/2/3/4/5/6/7/10/12/13/15/16/17/18/23); boot0/1/table/n11 untouched;
  - **retention test**: re-read formerly-corrupt regions after restore == backup (MATCH);
  - corruption signatures: `0xAA/8A/AE/EA` alternation = bit-level; zeroed FAT/file headers = zero-fill; structured diffs ≠ corruption.
- Decisive guidance from upstream author dino2048 (retry / carrier 0.144 / use CLI): see [ACKNOWLEDGEMENTS.md](ACKNOWLEDGEMENTS.md).

## Layout

```text
linux/
  host/                     terminal server/client, backup, BootROM, verify, driver tools
  helpers/bootrom-reader/   ARM Linux read-only /dev/mem helper (0xffff0000-0xffff5fff)
  vendor/pmca/              bundled MIT Sony-PMCA-RE USB/Senser subset
  win_driver/               bundled wdi-simple.exe (LGPL-3.0), temporary libusb-win32 binding
  examples/                 validated A7R3 partition layout TSV
  tests/                    offline unit + simulated-camera tests

fastboot/
  stage1/                   bare-metal ARMv7-A USB transport + fastboot loader (6516 B)
  stage2/                   eMMC SDHCI + SDM2 + Darwin keepalive fastboot stage2 (7532 B)
  host/                     USB bootstrap, readback compare, restore helpers + cli_rescue.py
  pico/                     RP2040 Pico serial injector (--boot0 / --self-proof) + firmware
  prebuilt/                 ARM GCC 10.2.1 images, manifest.json, SHA256SUMS
  docs/                     bringup/hardware/recovery/long-session + rescue-runbook

ACKNOWLEDGEMENTS.md         upstream & guiding-author credits
```

## Prerequisites

**Service-mode route (A7R3 v3.10, working camera)**:
- Python 3.10+, `pyusb` + `pycryptodomex` (`pip install -r requirements.txt`)
- Camera USB set to **Mass Storage** (`054C:0BFF`); Windows bind `libusb-win32`(libusb0) to `054C:0BFF`/`054C:0336`
- ≥ 6 GiB free disk for two-pass full eMMC backup

**Rescue route (A7R3/A7R3A, bricked camera)**:
- RP2040 Pico + **pp16 push-pull firmware**; Multi wiring GP28→pad7(RX/carrier), GP27→pad9(RST), GND
- Camera switch **ON** (boot loop); OFF+USB = charging mode bypasses serial boot
- Camera USB-C→PC; Zadig **Android-GUID WinUSB** (`A7M4-Fastboot.cfg` preset)
- Android platform-tools `fastboot` (CLI transport); pyusb optional (use cli_rescue when bulk stalls)
- **Pre-service / healthy backups** (rescue writes only confirmed-corrupt partitions you back up)

## Service-mode single-session workflow (A7R3 v3.10)

```powershell
cd linux
python -B .\host\a7r3_terminal_server.py --owner-authorized-exec --session-dir session\run-01 --idle-timeout 3600
# submit structured actions via --request-file:
#   preflight, emmc-info, sdm2-probe, backup-read, bootrom-dump,
#   raw-backup (mode: "filecontrol"), close
```

`mode:"filecontrol"` streams `/dev/nflasha`, `/dev/nflashaB0`, `/dev/nflashaB1` via
length-delimited Senser frames (`FileControl READ 0xff01`), **zero camera-side writes**,
no tmpfs staging. After `close` (`state=closed`, `terminal_closed=true`), power off,
wait for access LED off, unplug USB, remove battery ~30 s.

## Rescue workflow (fastboot; A7R3 v3.10 upstream / A7R3A this repo)

**Step-by-step field tutorial (Chinese): [rescue-tutorial.md](fastboot/docs/rescue-tutorial.md).**

```powershell
cd fastboot
# 1. inject stage1 (switch ON; retry + OFF->ON to align power-on window when intermittent)
python -B pico\inject_payload.py --port COM3 --boot0 <backup>\nB0.bin `
    --file prebuilt\stage1.bin --duration 18 --record-gap 0.0144 --reset-delay 0.5
# 2. load stage2 via CLI (oem call reply timeout is expected; confirm via getvar)
python -B host\cli_rescue.py --fastboot <path>\fastboot.exe stage2
# 3. chunked read / verify / restore (write only confirmed-corrupt partitions)
python -B host\cli_rescue.py --fastboot <path>\fastboot.exe fetch nflasha7 out.bin --size 8388608 --chunk 4096
python -B host\cli_rescue.py --fastboot <path>\fastboot.exe verify nflasha7 <backup>\n7.bin out.bin
python -B host\restore_rescue.py --backup-dir <backup> --image n7.bin --partitions nflasha7 --prepare-only --out-dir prep
python -B host\cli_rescue.py --fastboot <path>\fastboot.exe flash nflasha7 prep\nflasha7.simg
```

See the [rescue runbook](fastboot/docs/rescue-runbook.en.md) for red lines; after a wedge, re-enter with a fresh inject and resume.

## Offline verification

```powershell
python -B .\host\a7r3_verify.py manifest --manifest <backup_dir>\manifest.json
python -B .\host\a7r3_verify.py sums --sums <backup_dir>\SHA256SUMS
python -B .\host\a7r3_verify.py slices --read1 <backup_dir>\nflasha.read1.bin --read2 <backup_dir>\nflasha.read2.bin --layout examples\partitions.a7r3.sample.tsv --json <backup_dir>\offline-verification.json
python -B .\host\a7r3_verify.py sdm2 --image <nflasha.read1.bin> --layout-out examples\partitions.a7r3.sample.tsv
```

## Field validation

**A7R3 v3.10 (upstream, Windows 10/11)**:
- single-session USB service mode (`054C:0BFF`→`054C:0336`, length-delimited Senser, skip `StopSenser` on exit)
- read-only `preflight` (BusyBox v1.13.4, Linux 3.0.27_nl-rt106+), `emmc-info`, `sdm2-probe` (SDM2 `642800.1`, 30 entries/16 active user partitions), `backup-read`
- two-pass 24 KiB BootROM dump (`two_pass_match=true`, `helper_removed=true`)
- `mode="filecontrol"` two-pass full raw eMMC backup (1,962,934,272 B ×2, 217.20 s, ~18 MiB/s; both passes identical)
- offline verification + 20 offline unit tests + 24 server self-checks
- Pico inject + bare-metal fastboot brick→rescue loop (2026-11-29), 3 cross-reboot stability cycles PASS

**A7R3A fw1.00 (this repo, 2026-12-10~11)**:
- Pico pp16 self-proof (1-long-7-short 0x2007) → stage1 enum → stage2 → eMMC read/write/readback full chain
- 15 user partitions restored; n6 head+FAT readback MATCH, n7/10/15 readback MATCH; retention samples MATCH
- root cause = service-miswritten n2/n4; normal boot/screen/menu after restore
- measured: charging bypass, power-on sampling window, large-transfer wedge (IN ~2×4KB/session), CLI transport replacing pyusb

**Unvalidated / known boundaries**:
- `mode="tmpfs"` chunk_kib=8192 short blocks + `umount EBUSY` (112 MiB RAM) → use `filecontrol`
- **Service mode on A7R3A / non-v3.10 unvalidated**; `backup-write`/`a7r3_backup_files.py` on hardware, macOS/Linux hosts unvalidated
- raw eMMC images are Linux block-driver reads (no RPMB/OTP/eFuse; not validated restore images)

## License

SPDX-License-Identifier: GPL-3.0-or-later

Our **own code** (linux/ host tools; fastboot/ stage1+stage2+host+pico additions/modifications,
incl. `cli_rescue.py` and the runbook) is **GNU GPLv3** ([LICENSE](LICENSE)).

This repo is an A7R3 port + A7R3A rescue extension of
[dino2048/zv-e10-toolkit](https://github.com/dino2048/zv-e10-toolkit) (**MIT**,
Copyright (c) 2026 dino2048); upstream MIT retained in
[licenses/MIT-zv-e10-toolkit.txt](licenses/MIT-zv-e10-toolkit.txt).
Bundled third parties keep their licenses ([NOTICE.md](NOTICE.md)): `linux/vendor/pmca` (MIT),
`linux/win_driver/wdi-simple.exe` (LGPL-3.0, libwdi). Bare-metal fastboot inherited from
`DavidBuchanan314/ILCE-7M4-RE` has an unclear upstream notice; see [NOTICE.md](NOTICE.md) and
[licenses/ILCE-7M4-RE-payloads-fastboot-LICENSE.txt](licenses/ILCE-7M4-RE-payloads-fastboot-LICENSE.txt).

## Acknowledgements

See [ACKNOWLEDGEMENTS.md](ACKNOWLEDGEMENTS.md) (special thanks to guiding author dino2048). Upstream chain retained:

- **[dino2048/zv-e10-toolkit](https://github.com/dino2048/zv-e10-toolkit)** (MIT) — direct upstream; we adapted to A7R3 BootROM entry, single-port DWC3, EMMC0, SDM2 16 partitions, Darwin keepalive and field-validated, then extended rescue to A7R3A.
- **[nolan2628](https://github.com/nolan2628)** Sony-ZVE-10-Camtool / ZVE10-Astra-Public — ZV-E10 ecosystem & credit cross-check.
- **[DavidBuchanan314/ILCE-7M4-RE](https://github.com/DavidBuchanan314/ILCE-7M4-RE)** — original stage1/stage2 DWC3/SDHCI/registers and `serialboot.pio`.
- **[cokeenet/zve10-qemu](https://github.com/cokeenet/zve10-qemu)** (MIT) — UART boot protocol / partition map / hardware reference.
- **[ma1co/Sony-PMCA-RE](https://github.com/ma1co/Sony-PMCA-RE)** (MIT) — USB/Senser transport & handshake.
- **[pbatard/libwdi](https://github.com/pbatard/libwdi)** (LGPL-3.0) & **[libusb-win32](https://github.com/mcuee/libusb-win32)** — Windows driver binding.
- **[earlephilhower/arduino-pico](https://github.com/earlephilhower/arduino-pico)** (LGPL-2.1) & **[raspberrypi/pico-sdk](https://github.com/raspberrypi/pico-sdk)** (BSD-3-Clause) — Pico firmware build chain.
- **Sony official `ILCE-7RM3` GPL kernel source** — offline parameter cross-checks (not redistributed).

Upstream chain also retained:
[xyzhangxin/sony-a6700-powerful](https://github.com/xyzhangxin/sony-a6700-powerful) (GPL-3.0),
[ma1co/OpenMemories-Platform](https://github.com/ma1co/OpenMemories-Platform) (MIT),
[YuuLuo/a7c2-service-preload](https://github.com/YuuLuo/a7c2-service-preload),
[leogenot/sony-a7iv-feature-research](https://github.com/leogenot/sony-a7iv-feature-research) (MIT).

## Release scope (not published)

- `linux/session/`, `linux/backups/`: per-camera private backups (raw eMMC, boot0/1, calibration, settings, certs). Local only, gitignored.
- `ref/`: local reference (Sony GPL source, third-party tools, Pico intermediates). Not redistributed.
- All Sony firmware binaries/dumps (partition slices, `*.simg`, drill scratch). Only self-compiled payloads ship (`fastboot/prebuilt/*.bin`, Pico `.uf2`).
- `offline-verification.json`, `*-backup-property.json`, logs: machine-bound.

Rescue consumes **backups you made yourself via the linux/ route**; this repo contains no device images or Sony firmware.