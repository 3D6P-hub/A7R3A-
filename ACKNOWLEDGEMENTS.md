# 致谢 / Acknowledgements

本仓库站在巨人肩膀上，并在实机救砖中得到关键指导。特此致谢。

## 特别感谢：指导作者
- **dino2048**（[zv-e10-toolkit](https://github.com/dino2048/zv-e10-toolkit) 作者、A7R3 移植者）：
  提供本工具包的基础（服务模式 + Pico BootROM 救砖路线），并在 2026-12-11 实机救砖中给予关键指导——
  - 「多试几次就进去了」：注入间歇时坚持重试＋开关循环；
  - 「调整载波频率 / 把某参数改成 0.144s」：促成 `--record-gap 0.144` 使 stage1 大记录枚举成功；
  - 「为什么一定要用 pyusb？我那边无问题才在用」：点明改用 **fastboot CLI(AdbWinApi)** 传输，绕开本机 pyusb bulk stall。
  这些提示是本次救砖成功的直接转折点。谨致谢忱。

## 上游与第三方
- **DavidBuchanan314 / [ILCE-7M4-RE](https://github.com/DavidBuchanan314/ILCE-7M4-RE)**：裸机 fastboot（stage1/stage2）上游基础；许可声明见 `licenses/ILCE-7M4-RE-payloads-fastboot-LICENSE.txt`。
- **dino2048 / zv-e10-toolkit**（MIT）：本仓库移植来源；全文见 `licenses/MIT-zv-e10-toolkit.txt`。
- **Sony-PMCA-RE 贡献者**（MIT）：USB/Senser 协议子集（`linux/vendor/pmca`）。
- **libwdi / libusb-win32 / libusb 作者**：Windows 驱动绑定与 USB 后端（`linux/win_driver`，LGPL-3.0）。
- **Sony**：官方 `ILCE-7RM3` GPL 内核源码，用于硬件参数离线核对。

## 实机贡献
- 2026-12-11 A7R3A fw1.00 救砖：根因定位（送修写错 n2/n4）、15 分区恢复、上电采样窗口/充电绕过/wedge 分块等操作要点沉淀于
  [救砖 Runbook](fastboot/docs/rescue-runbook.md)。

---

# Acknowledgements (English)

This repo stands on giants' shoulders and was unblocked by field guidance.

## Special thanks: the guiding author
- **dino2048** (author of [zv-e10-toolkit](https://github.com/dino2048/zv-e10-toolkit), A7R3 port):
  provided the toolkit base (service mode + Pico BootROM rescue) and gave decisive
  guidance during the 2026-12-11 field rescue:
  - "try a few more times and it goes in" → persist with retries + switch cycling;
  - "adjust the carrier / change a parameter to 0.144s" → `--record-gap 0.144` made stage1 large-record enumeration work;
  - "why insist on pyusb? I only use it because it works on my side" → switch to the **fastboot CLI (AdbWinApi)** transport, bypassing local pyusb bulk stalls.
  These hints were the turning point of the rescue. Thank you.

## Upstream & third parties
- **DavidBuchanan314 / ILCE-7M4-RE**: bare-metal fastboot (stage1/stage2) upstream; notice in `licenses/`.
- **dino2048 / zv-e10-toolkit** (MIT): port source; full text in `licenses/MIT-zv-e10-toolkit.txt`.
- **Sony-PMCA-RE contributors** (MIT): USB/Senser subset (`linux/vendor/pmca`).
- **libwdi / libusb-win32 / libusb authors**: Windows driver binding & USB backend (LGPL-3.0).
- **Sony**: official `ILCE-7RM3` GPL kernel source for offline parameter cross-checks.

## Field contribution
- 2026-12-11 A7R3A fw1.00 rescue: root cause (service-miswritten n2/n4), 15-partition restore,
  power-on sampling window / charging bypass / wedge chunking — see the [rescue runbook](fastboot/docs/rescue-runbook.en.md).