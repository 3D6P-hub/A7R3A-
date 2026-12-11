# A7R3A 救砖实操教程（照着做版）

> 面向：手里有一台**砖了/疑似砖了**的 Sony A7R3 / A7R3A，想自己救的人。
> 本文是 2026-12-10~11 实机救砖的**可复现操作日志**：按顺序做，每步给命令、给判据、给坑。
> 配套：[Runbook（要点速查）](rescue-runbook.md) · [bringup 全记录](bringup.md) · [recovery](recovery.md) · [CLI 工具](../host/cli_rescue.py)。
> **红线**：只写确诊坏且你有备份的分区；绝不写 boot0/boot1/分区表；不改 stage1/stage2；不做盲 MMIO。
> **免责**：只救你自己拥有或获授权的相机；操作有风险，后果自负。

---

## 阶段 0 · 先备齐，再动手

**硬件**
- RP2040 Pico（Zero 即可）+ **pp16 push-pull 固件**（`zve10_uart_pp 16`）。Open-drain 固件在 R3/R3A 的 Multi 口（RX 高阻无上拉）不工作。
- Multi 插头接线：**GP28→pad7（相机 RX/载波）**、**GP27→pad9（RST）**、**GND**；GP29→pad8(TX) 可选。核对 [hardware.md](hardware.md) 针脚图。
- 相机 **USB-C→电脑**（数据）；Multi→Pico（串口）。板子第二 Type-C 是 Multi-USB，**救砖不用它**。
- 电池在位；**开关能 OFF/ON 循环**（后面反复用）。

**软件**
- Python 3.10+ venv：`pyserial`、`pyusb`、`libusb-package`（`pip install -r requirements.txt`）。
- Android platform-tools **fastboot.exe**（CLI 传输，关键）。
- **Zadig** + 预设 `A7M4-Fastboot.cfg`（Android GUID WinUSB）。给 `18D1:4EE0` 装；**别给 Pico/0994 装**。

**备份（最重要）**
- 救砖只消耗**你自己的健康备份**。没有备份→先用 `linux/` 服务模式路线做两遍 raw 备份（活机才能做）。
- **送修前/健康期备份是救命资产**；送修回机后先校验 n2/n4（见阶段 4）。

---

## 阶段 1 · 读状态：灯 + USB 枚举

**LED 码**（长=(code>>12)-1，短=code&0xFFF）：
| 灯 | 含义 |
|---|---|
| 2长14短 `0x300E` | 相机自身 boot loop（砖） |
| 1长7短 `0x2007` | 自证桩跑起来＝串口链路+ROM 接管 OK |
| 2s 一短 | stage1 心跳（在 fastboot 里等主机） |
| 灭 | halted/充电/关；或早期 boot loop 无 USB |

**USB 枚举**（`Get-PnpDevice` 或 Zadig）：
| VID:PID | 含义 |
|---|---|
| `054C:0994` | 充电 gadget（内核起来了；**OFF+USB 充电态**） |
| `054C:0BFF`/`0336` | MSC/服务模式（活机 Linux 起来了） |
| `18D1:4EE0` | stage1/stage2 fastboot（救砖通道） |
| `0000:0002/0003` | 描述符请求失败（USB 应答边际/wedge） |
| 无任何设备 | 早期 boot loop（USB 没起）**或**没上电/线没接；**不等于 USB 硬件坏** |

> 坑：**OFF+USB=充电态会绕过 BootROM 串口启动**→注入静默失败。注入前确保 **ON+boot loop**。

---

## 阶段 2 · 进救砖通道（注入 stage1）

```powershell
cd fastboot
# 自证：确认链路/ROM（看灯 1长7短）
python -B pico\inject_payload.py --port COM3 --boot0 <bak>\nB0.bin --self-proof --duration 15 --record-gap 0.0144
# 注 stage1（开关 ON）
python -B pico\inject_payload.py --port COM3 --boot0 <bak>\nB0.bin --file prebuilt\stage1.bin --duration 18 --record-gap 0.0144 --reset-delay 0.5
```

**判据**：`18D1:4EE0` 出现（约 30–60s，等待窗口给足 ≥70s）。
**不进怎么办（按顺序试）**：
1. 看是否落充电(0994)→**开关 OFF→ON** 回 boot loop 再注。
2. **上电窗口**：BootROM 只在上电瞬间采样载波。载波开着时做开关 OFF→ON（真电源循环），或加大 `--reset-delay`。
3. 重试 2–3 次（间歇正常）；大记录可试 `--record-gap 0.144`。
4. 重插 Multi/GP28（接触漂移）；换 USB 口/线。
5. 自证都不进→链路/接线/固件问题，回阶段 0 核对，别硬注。

> 坑：别在 stage1 活着时反复重注（会把它复位掉）；枚举慢≠失败，给足窗口。

---

## 阶段 3 · 加载 stage2（拿到 eMMC 读写能力）

```powershell
python -B host\cli_rescue.py --fastboot <path>\fastboot.exe stage2
# 等价手动：fastboot stage prebuilt\stage2-flash.bin ; fastboot oem load:fe300000 ; fastboot oem call:fe300001
python -B host\cli_rescue.py --fastboot <path>\fastboot.exe --help  # 看子命令
fastboot getvar version-bootloader   # 应回 a7r3-stage2-flash-…
```

> 坑：`oem call` 的回包读**超时属预期**（stage2 重枚举 USB）；用 getvar 确认，别当失败。
> 坑：pyusb bulk stall(pipe error) 的机器→**全程用 CLI**（cli_rescue），别死守 pyusb。
> 坑：同一 stage1 会话**不要重复加载 stage2**。

---

## 阶段 4 · 诊断：先读后写，判腐坏 vs 合法差异

```powershell
fastboot oem partition                      # SDM2 表（核对尺寸/magic 642800.1）
python -B host\cli_rescue.py --fastboot … fetch nflasha7 n7.head.bin --size 4096 --chunk 4096
python -B host\cli_rescue.py --fastboot … verify nflasha7 <bak>\n7.bin n7.head.bin
```

**判读**：
- `0xAA/8A/AE/EA` 交替＝bit 级腐坏；**FAT 表/文件头零化**＝零填腐坏 → 确诊坏，可恢复。
- **结构化差异≠腐坏**：送修重写的 n2(设置)/n4(校准) 与旧备份不同是**合法**；看格式（n2 应 vfat `eb3c90`；n4 应 `CMMeX`）。
- **送修回机必查 n2/n4 格式**：本次根因就是送修把 n2 写成 TLV 裸数据（非 vfat）→挂 /setting→boot loop。
- **保持力鉴别**：恢复后重读原腐坏区==备份→保持住；每会话 IN 仅 ~2 笔 4KB，多会话抽样。
- boot0/1 头、分区表也要核对（排除早期 boot 资产坏）。

> 坑：大单块 fetch 会 wedge→**分块 4096**；wedge 后**新鲜注入重进**再续。
> 坑：无备份的分区（如 n11）**不要盲刷**；先定位或找同型号同固件 donor。

---

## 阶段 5 · 恢复：只写确诊坏区

```powershell
python -B host\restore_rescue.py --backup-dir <bak> --image n7.bin --partitions nflasha7 --prepare-only --out-dir prep
python -B host\cli_rescue.py --fastboot … flash nflasha7 prep\nflasha7.simg
python -B host\cli_rescue.py --fastboot … verify nflasha7 <bak>\n7.bin rb.bin   # 回读验证
```

- 逐个分区做；**写后尽量回读 verify**。
- `flash` 输出里 `Fetching super … no partition` 是**良性**提示，别误判失败（看 `Finished` 且无 `Command failed`）。
- 大分区 OUT 中途 wedge→重进续刷（sparse 从头覆写，安全）。
- **n2/n4 若送修写错**：用健康备份恢复（会回退送修重置/校准，之后重配设置/查校准）。

---

## 阶段 6 · 开机测试 + 收尾

1. 开关 OFF→ON（或拔电池冷启；注意 Multi 反灌时拔电池不断电，需全断或开关循环）。
2. 看出屏/菜单/正常枚举＝成功；仍 0x300E→回阶段 4 找未覆盖坏区（n11/n4/n2/硬件）。
3. 成功后：**重配设置、检查校准/画质**；保留备份+日志；M5 等修改用安全方式重做。
4. 远程反复失败+硬件征兆（USB 双向持续 wedge、串口边际、多分区 bit 腐坏）→**交台架/售后**物理检测，别无限盲试。

---

## 常见坑速查

| 现象 | 原因 | 处理 |
|---|---|---|
| 注入静默失败/无 18d1 | 充电态绕过 / 上电窗口没对齐 / wedge | OFF→ON；载波在线冷启；重进 |
| 连 0994 都无 | 早期 boot loop USB 没起（非硬件坏） | 正常；注入进 stage1 才有 18d1 |
| Zadig 看到 4ee0 但命令 hang | 通道 wedge（节点在≠功能在） | 新鲜注入 |
| pyusb pipe error | 主机 libusb bulk stall | 改 CLI(cli_rescue) |
| 大 fetch/flash 中途坏 | 持续大传输 wedge | 分块/重进续 |
| 刷很多分区仍砖 | 病根在未覆盖区(n2/n4/n11)或硬件 | 先判 n2/n4 格式；定位再刷 |
| 枚举"突然好了" | 窗口对齐+根因修复的累积 | 非运气；按阶段做 |

---

## 参考
- [Runbook 速查](rescue-runbook.md) · [bringup](bringup.md) · [hardware](hardware.md) · [recovery](recovery.md) · [long-session](long-session.md)
- [cli_rescue.py](../host/cli_rescue.py) · [restore_rescue.py](../host/restore_rescue.py) · [inject_payload.py](../pico/inject_payload.py)
- [ACKNOWLEDGEMENTS](../../ACKNOWLEDGEMENTS.md)（指导作者 dino2048 的关键提示是本救砖转折点）