# A7R3A救砖流程（Sony A7R3 / A7R3A 服务模式与救砖工具包）

**简体中文** | [English](README.en.md)

面向 **Sony A7R3（`ILCE-7RM3`）与 A7R3A（`ILCE-7RM3A`）** 的独立 USB 服务模式（`Senser`）
与 BootROM 救砖工具包。本仓库 = **上游 A7R3 工具包**（服务模式 + 两级裸机 fastboot）
**＋ 本仓库的 A7R3A 实机救砖开发**（CLI 救援传输、救砖 Runbook、根因定位与分区恢复）。

**机型/固件验证矩阵**：

| 路线 | A7R3 v3.10 `37113_08.2019110603` | A7R3A fw1.00 `37161_01.2021032401` |
|---|---|---|
| 服务模式 `linux/` | ✅ 上游实机验证 | ❌ 未验证 |
| 救砖 `fastboot/`（Pico 注入） | ✅ 上游造砖→救砖闭环 | ✅ **本仓库实机救砖成功（2026-12-11）** |
| CLI 救援传输 `cli_rescue.py` | 适用 | ✅ 本仓库实机使用 |

> 只在你自己拥有或获机主授权维修的相机上使用。本项目与 Sony 无隶属关系，也未获其背书。
> 上游与指导作者致谢见 [ACKNOWLEDGEMENTS.md](ACKNOWLEDGEMENTS.md)。

## 本仓库的开发与实机贡献（A7R3A fw1.00）

在上游基础上，本仓库新增并实机验证：

- **[`fastboot/host/cli_rescue.py`](fastboot/host/cli_rescue.py)**：CLI(AdbWinApi) 救援传输。
  某些 Windows 主机上 pyusb/libusb bulk 会 stall（pipe error）而 fastboot CLI 正常；
  本工具把 enter/stage2/fetch(分块)/flash/verify 全走 CLI，并对 boot0/boot1 拒写。
- **[救砖 Runbook](fastboot/docs/rescue-runbook.md)**（[en](fastboot/docs/rescue-runbook.en.md)）：
  实机沉淀的操作要点——**上电采样窗口**（BootROM 只在上电瞬间采样载波，GP27 热复位不重采样）、
  **充电态绕过**（OFF+USB=0994 绕过串口启动）、**大传输 wedge 与分块**、红线、**送修回机校验 n2/n4**。
- **2026-12-10~11 A7R3A 实机救砖**：
  - 打通 Pico pp16 → BootROM 注入 → stage1(`18d1:4ee0`) → stage2 → eMMC 读/写/回读全链；
  - 实测注入参数 `--record-gap 0.0144 --reset-delay 0.5`（及大记录 `0.144`）、开关 OFF→ON 对齐上电窗口；
  - **根因定位**：持久 boot loop(0x300E) 的病根 = **第三方送修写错 n2（TLV 裸数据非 vfat）/n4 校准**，
    而非硬件/n11；恢复健康 n2/n4 后立即开机；
  - 累计恢复 **15 个用户分区**（n1/2/3/4/5/6/7/10/12/13/15/16/17/18/23），boot0/1/分区表/n11 未动；
  - **保持力鉴别**：恢复后重读原腐坏区与备份比对 MATCH（数据保持住）；
  - 腐坏签名判读：`0xAA/8A/AE/EA` 交替=bit 级、FAT/文件头零化=零填、结构化差异≠腐坏。
- 关键指导来自上游作者 dino2048（重试/载波 0.144/改用 CLI），见 [ACKNOWLEDGEMENTS.md](ACKNOWLEDGEMENTS.md)。

## 目录结构

```text
linux/
  host/                     终端服务端/客户端、备份、BootROM、校验、驱动工具
  helpers/bootrom-reader/   ARM Linux 只读 /dev/mem 助手（0xffff0000-0xffff5fff）
  vendor/pmca/              内置的 MIT Sony-PMCA-RE USB/Senser 子集
  win_driver/               内置 wdi-simple.exe（LGPL-3.0），临时绑定 libusb-win32
  examples/                 已验证的 A7R3 分区布局 TSV（partitions.a7r3.sample.tsv）
  tests/                    离线单元测试与模拟相机测试

fastboot/
  stage1/                   裸机 ARMv7-A USB 传输 + fastboot 加载器（6516 B）
  stage2/                   eMMC SDHCI + SDM2 + Darwin 保活 fastboot 第二级（7532 B）
  host/                     USB 引导、回读比较、恢复助手 + cli_rescue.py（CLI 救援传输）
  pico/                     RP2040 Pico 串口注入器（--boot0 / --self-proof）+ 固件
  prebuilt/                 ARM GCC 10.2.1 配套镜像、manifest.json、SHA256SUMS
  docs/                     bringup/hardware/recovery/long-session + rescue-runbook（实机救砖要点）

ACKNOWLEDGEMENTS.md         上游与指导作者致谢
```

## 前置条件

**服务模式路线（A7R3 v3.10，活机）**：
- Python 3.10+，`pyusb` 与 `pycryptodomex`（`pip install -r requirements.txt`）
- 相机 USB 设 **Mass Storage**（`054C:0BFF`）；Windows 绑 `libusb-win32`(libusb0) 到 `054C:0BFF`/`054C:0336`
  （`python host/a7r3_win_driver.py status|install-msc|restore`）
- 两遍完整 eMMC 备份 ≥ 6 GiB 空闲磁盘

**救砖路线（A7R3/A7R3A，砖机）**：
- RP2040 Pico + **pp16 push-pull 固件**；Multi 口接线 GP28→pad7(RX/载波)、GP27→pad9(RST)、GND
- 相机**开关 ON**（boot loop）；OFF+USB 为充电态会绕过串口启动
- 相机 USB-C→电脑；Zadig 绑 **Android GUID WinUSB**（`A7M4-Fastboot.cfg` 预设）
- Android platform-tools `fastboot`（CLI 传输）；pyusb 可选（某些主机 bulk stall 时改用 cli_rescue）
- 持有**送修前/健康期备份**（救砖只写确诊坏区且有备份者）

## 服务模式单会话工作流（A7R3 v3.10）

在 `linux/` 目录执行：

```powershell
# 1. 启动一个持久会话
python -B .\host\a7r3_terminal_server.py --owner-authorized-exec --session-dir session\run-01 --idle-timeout 3600

# 2. 通过 --request-file 在同一会话上提交结构化动作
#    动作：preflight、emmc-info、sdm2-probe、backup-read、bootrom-dump、
#          raw-backup（推荐 mode: "filecontrol"）、close
```

`mode: "filecontrol"` 用长度定界 Senser 帧（`a7r3_senser.py`）经 `FileControl READ (0xff01)`
流式读 `/dev/nflasha`、`/dev/nflashaB0`、`/dev/nflashaB1`，**相机侧零写入**、无 tmpfs 暂存压力。
提交 `close` 确认 `state=closed`、`terminal_closed=true` 后关相机、等访问灯灭、拔 USB、取电池约 30s 干净结束。

## 救砖工作流（fastboot；A7R3 v3.10 上游 / A7R3A 本仓库实机）

**新手照做版：[救砖实操教程](fastboot/docs/rescue-tutorial.md)**（阶段 0–6 + 坑速查）。

```powershell
cd fastboot
# 1. 注入 stage1（开关 ON；间歇时重试 + 开关 OFF->ON 对齐上电窗口）
python -B pico\inject_payload.py --port COM3 --boot0 <backup>\nB0.bin `
    --file prebuilt\stage1.bin --duration 18 --record-gap 0.0144 --reset-delay 0.5
# 2. CLI 加载 stage2（oem call 回包超时属预期；getvar 确认）
python -B host\cli_rescue.py --fastboot <path>\fastboot.exe stage2
# 3. 分块回读 / 校验 / 恢复（只写确诊坏区）
python -B host\cli_rescue.py --fastboot <path>\fastboot.exe fetch nflasha7 out.bin --size 8388608 --chunk 4096
python -B host\cli_rescue.py --fastboot <path>\fastboot.exe verify nflasha7 <backup>\n7.bin out.bin
python -B host\restore_rescue.py --backup-dir <backup> --image n7.bin --partitions nflasha7 --prepare-only --out-dir prep
python -B host\cli_rescue.py --fastboot <path>\fastboot.exe flash nflasha7 prep\nflasha7.simg
```

要点与红线见 [救砖 Runbook](fastboot/docs/rescue-runbook.md)；wedge 后新鲜注入重进再续。

## 离线校验

```powershell
python -B .\host\a7r3_verify.py manifest --manifest <backup_dir>\manifest.json
python -B .\host\a7r3_verify.py sums --sums <backup_dir>\SHA256SUMS
python -B .\host\a7r3_verify.py slices --read1 <backup_dir>\nflasha.read1.bin --read2 <backup_dir>\nflasha.read2.bin --layout examples\partitions.a7r3.sample.tsv --json <backup_dir>\offline-verification.json
python -B .\host\a7r3_verify.py sdm2 --image <nflasha.read1.bin> --layout-out examples\partitions.a7r3.sample.tsv
```

## 实机验证

**A7R3 v3.10（上游，Windows 10/11）**：
- 单会话 USB 服务模式（`054C:0BFF`→`054C:0336`，长度定界 Senser 帧，退出跳过 `StopSenser`）
- 只读 `preflight`（BusyBox v1.13.4、Linux 3.0.27_nl-rt106+）、`emmc-info`、`sdm2-probe`
  （SDM2 `642800.1`，30 条目/16 活跃用户分区）、`backup-read`
- 两遍 24 KiB BootROM 转储（`two_pass_match=true`、`helper_removed=true`）
- `mode="filecontrol"` 两遍完整 raw eMMC 备份（1,962,934,272 B ×2，217.20 s，约 18 MiB/s；两遍完全一致）
- 离线校验 + 20 离线单元测试 + 24 服务端自检
- Pico 注入 + 裸机 fastboot 造砖→救砖闭环（2026-11-29），3 轮跨重启回写稳定全 PASS

**A7R3A fw1.00（本仓库，2026-12-10~11）**：
- Pico pp16 注入自证（1长7短 0x2007）→ stage1 枚举 → stage2 → eMMC 读/写/回读全链
- 恢复 15 用户分区；n6 回读头+FAT MATCH、n7/10/15 回读 MATCH；保持力抽样 MATCH
- 根因=送修写错 n2/n4；恢复后正常开机出屏/菜单
- 实测：充电态绕过、上电采样窗口、大传输 wedge（IN ~2×4KB/会话）、CLI 传输替代 pyusb

**未验证 / 已知边界**：
- `mode="tmpfs"` chunk_kib=8192 短块 + `umount EBUSY`（112 MiB RAM）→ 用 `filecontrol`
- **A7R3A/非 v3.10 的服务模式路线未验证**；`backup-write`/`a7r3_backup_files.py` 实机、macOS/Linux 主机未验证
- raw eMMC 镜像为 Linux 块驱动读取结果（不含 RPMB/OTP/eFuse，非已验证恢复镜像）

## 许可

SPDX-License-Identifier: GPL-3.0-or-later

本仓库**自有代码**（linux/ 主机工具、fastboot/ stage1+stage2+host+pico 中我们新增/修改部分，
含 `cli_rescue.py` 与 runbook）采用 **GNU GPLv3**（见 [LICENSE](LICENSE)）。

本仓库是 [dino2048/zv-e10-toolkit](https://github.com/dino2048/zv-e10-toolkit)
（**MIT**，Copyright (c) 2026 dino2048）的 A7R3 移植＋A7R3A 救砖扩展，上游 MIT 全文保留在
[licenses/MIT-zv-e10-toolkit.txt](licenses/MIT-zv-e10-toolkit.txt)。
内置第三方保留各自许可（见 [NOTICE.md](NOTICE.md)）：`linux/vendor/pmca`(MIT)、
`linux/win_driver/wdi-simple.exe`(LGPL-3.0, libwdi)。继承自 `DavidBuchanan314/ILCE-7M4-RE`
的裸机 fastboot 上游许可声明不明确，详见 [NOTICE.md](NOTICE.md) 与
[licenses/ILCE-7M4-RE-payloads-fastboot-LICENSE.txt](licenses/ILCE-7M4-RE-payloads-fastboot-LICENSE.txt)。

## 致谢

见 [ACKNOWLEDGEMENTS.md](ACKNOWLEDGEMENTS.md)（特别感谢指导作者 dino2048）。沿上游致谢链保留：

- **[dino2048/zv-e10-toolkit](https://github.com/dino2048/zv-e10-toolkit)**（MIT）——直接上游；
  我们按 A7R3 BootROM 入口、单端口 DWC3、EMMC0、SDM2 16 分区、Darwin 保活参数适配并实机验证，
  并在 A7R3A 上扩展救砖。
- **[nolan2628](https://github.com/nolan2628)** Sony-ZVE-10-Camtool / ZVE10-Astra-Public——ZV-E10 生态与署名核对来源。
- **[DavidBuchanan314/ILCE-7M4-RE](https://github.com/DavidBuchanan314/ILCE-7M4-RE)**——stage1/stage2 DWC3/SDHCI/寄存器与 `serialboot.pio` 最初来源。
- **[cokeenet/zve10-qemu](https://github.com/cokeenet/zve10-qemu)**（MIT）——UART boot 协议/分区图/硬件参考。
- **[ma1co/Sony-PMCA-RE](https://github.com/ma1co/Sony-PMCA-RE)**（MIT）——USB/Senser 传输与握手。
- **[pbatard/libwdi](https://github.com/pbatard/libwdi)**（LGPL-3.0）与 **[libusb-win32](https://github.com/mcuee/libusb-win32)**——Windows 驱动绑定。
- **[earlephilhower/arduino-pico](https://github.com/earlephilhower/arduino-pico)**（LGPL-2.1）与
  **[raspberrypi/pico-sdk](https://github.com/raspberrypi/pico-sdk)**（BSD-3-Clause）——Pico 固件构建链。
- **Sony 官方 `ILCE-7RM3` GPL 内核源码**——离线核对硬件参数依据（不随仓库分发）。

沿上游致谢链一并保留：
[xyzhangxin/sony-a6700-powerful](https://github.com/xyzhangxin/sony-a6700-powerful)（GPL-3.0）、
[ma1co/OpenMemories-Platform](https://github.com/ma1co/OpenMemories-Platform)（MIT）、
[YuuLuo/a7c2-service-preload](https://github.com/YuuLuo/a7c2-service-preload)、
[leogenot/sony-a7iv-feature-research](https://github.com/leogenot/sony-a7iv-feature-research)（MIT）。

## 发布范围（不公开的内容）

- `linux/session/`、`linux/backups/`：逐机私有备份（raw eMMC、boot0/1、标定、设置、证书）。仅本地，已 gitignore。
- `ref/`：本地参考资料（Sony GPL 源码、第三方工具、Pico 中间产物）。不再分发。
- 所有 Sony 固件二进制/转储（分区切片、`*.simg`、演练 scratch）。随仓库只发布自编译 payload
  （`fastboot/prebuilt/*.bin`、Pico `.uf2`）。
- `offline-verification.json`、`*-backup-property.json`、日志：与具体机器绑定。

救砖流程消耗**你自己用 linux/ 路线做出来的备份**；本仓库不含任何设备镜像或 Sony 固件。