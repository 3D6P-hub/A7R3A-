# 救砖操作 Runbook（实机沉淀）

> 配套工具：[`host/cli_rescue.py`](../host/cli_rescue.py)（CLI/AdbWinApi 传输）、
> [`pico/inject_payload.py`](../pico/inject_payload.py)、[`host/restore_rescue.py`](../host/restore_rescue.py)。
> 新手照做版：[救砖实操教程](rescue-tutorial.md)。本文记录 2026-12-10~11 实机救砖中验证/排除的操作要点。**只在你拥有或获授权维修的相机上使用。**

## 0. 红线（不可违反）
- 只写**确诊损坏**且**持有备份**的分区；写后尽量回读验证。
- **绝不写 boot0/boot1/分区表**；`cli_rescue.py flash` 对 `nflashaB0/B1` 直接拒绝。
- 不修改 stage1/stage2/自制 payload；不做盲 MMIO 探针。
- 第三方（送修）写入**不可信**：回机先校验 n2/n4 格式/内容再上电（见 §6）。

## 1. 开关状态决定能否注入
- **开关 ON** = 正常启动/砖时 boot loop → BootROM 串口启动可达 → 可注入。
- **开关 OFF + USB** = **充电模式（`054C:0994`）**，**绕过 BootROM 串口启动** → 注入静默失败。
- 早期 boot loop（如 `0x300E`）在内核 USB 初始化**之前**失败 → **0994/18D1/0000 全不枚举**属预期，**不是 USB 硬件坏**。
- 每次 flash/复位后相机可能落充电态 → 再次注入前**开关 OFF→ON** 回 boot loop。

## 2. 上电采样窗口（注入成败关键）
- BootROM **只在上电瞬间**采样 Multi 载波；GP27 为**热复位**，不重采样。
- 首接 Multi/Pico（相机已上电）后直接注入常失败；**载波在线时做真电源循环（开关 OFF→ON）** 才进串口。
- 验证参数：`--record-gap 0.0144 --reset-delay 0.5`（矩阵首轮命中）；
  大记录间隔 `--record-gap 0.144` 亦曾使 stage1 枚举（给 ROM 处理大 MEM_WRITE 的时间）。
- 自证 `--self-proof`（1长7短 `0x2007`）用于确认链路/ROM 接管；注入间歇时多重试+开关循环。

## 3. 传输栈选择
- 部分 Windows 主机上 **pyusb/libusb bulk 会 stall（pipe error）**，而 **fastboot CLI(AdbWinApi) 正常**。
  此时改用 `cli_rescue.py`（stage/load/call/fetch/flash 全走 CLI）。
- 驱动：Zadig 预设 **Android GUID WinUSB**（`A7M4-Fastboot.cfg`）；libwdi 自动生成驱动曾致大 bulk 异常。
- `oem call:fe300001` 跳转 stage2 会重枚举 USB，**其回包读超时属预期**；用 `getvar version-bootloader` 确认 stage2。

## 4. 大传输 wedge 与分块
- 退化机台上**持续大 bulk（IN 或 OUT）会 wedge**：IN 读约 2 笔 4KB/会话；OUT 大分区中途可能坏。
- 读用**小分块**（`cli_rescue.py fetch --chunk 4096`）；wedge 后**新鲜注入重进**再续。
- 写用 sparse（`restore_rescue.py --prepare-only` 产 `.simg`）；`flash` 输出中
  `Fetching super … no partition` 为 Android fastboot **良性提示**，勿误判失败。

## 5. 分区角色速查（A7R3/A7R3A SDM2）
- n2 = 设置 `/setting`（vfat）；n4 = 校准（`CMMeX` 头）；n5 = WBI 自愈；
  n7 = rootfs(ext2)；n10 = `/etc`+`/tmp`(vfat)；n15 = /usr app 库(ext2)；
  n6/n11 = vfat 数据；n3 = vfat FAT16。boot0/1 = 引导；LBA0 = SDM2 表(`642800.1`)。
- 腐坏签名：`0xAA/0x8A/0xAE/0xEA` 交替 = bit 级；**FAT 表/文件头零化** = 零填；
  与备份的**结构化差异**（如送修重写 n2/n4）≠ 腐坏，需按格式/内容判读。

## 6. 送修回机校验（本次根因教训）
- 本次持久砖根因 = **第三方送修把 n2 写成 TLV 裸数据（非 vfat）/n4 校准不匹配** → 挂 `/setting` → 早期 boot loop。
- 恢复健康 n2(vfat)+n4(CMMeX) 后立即开机。**回机先读 n2/n4 头判格式**（vfat `eb3c90`/`CMMeX`），再上电。
- 保留送修前备份是救命资产；n2/n4 恢复为送修前态后需重新配置设置/检查校准。

## 7. 保持力鉴别
- 恢复后重读**原腐坏区**与备份比对（`cli_rescue.py verify`）；MATCH=保持住。
- 每会话 IN 仅约 2 笔 4KB → 多会话抽样拼证据；不要据此 extrapolate 全片。