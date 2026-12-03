<!-- markdownlint-disable-next-line MD041 -->
[English](README.md) | [العربية](README.ar.md) | **简体中文** | [Deutsch](README.de.md) | [Русский](README.ru.md) | [Français](README.fr.md) | [Türkçe](README.tr.md) | [Español](README.es.md) | [Italiano](README.it.md) | [Português](README.pt.md) | [日本語](README.ja.md) | [한국어](README.ko.md)

# 适用于 Ender 3 V3 SE 原装屏幕的 Klipper

完整支持 Creality Ender 3 V3 SE 原装屏幕的 Klipper，无需改动硬件。
重新设计的界面支持 12 种语言，另有类似 Fluidd 的工具菜单和快速、有节奏的屏幕连接。
派生自 [jpcurti/ender3-v3-se-klipper-with-display](https://github.com/jpcurti/ender3-v3-se-klipper-with-display)。
网站：[24bit192khz.github.io/ender3-v3-se-klipper-with-display](https://24bit192khz.github.io/ender3-v3-se-klipper-with-display/zh/)

![打印过程中的屏幕（由驱动程序输出渲染）](e3v3se_docs/images/demo-zh.gif)

*由测试工具的屏幕模型根据驱动程序的真实输出渲染；实拍录像稍后提供。*

## 安装

Linux（Debian、Ubuntu、Raspberry Pi OS、Armbian）和 Proxmox：

```sh
curl -fsSL 24bit192khz.github.io/e3v3se|bash
```

没有 `curl`（精简版 Debian 或 Ubuntu）？先安装：`sudo apt install curl`。

Windows 10/11（以管理员身份运行 PowerShell）：

```powershell
irm 24bit192khz.github.io/e3v3se/w|iex
```

该命令会在 USB 上查找打印机并检查其运行的固件：

- C13 主板上运行 Klipper：通过 USB 更新主板固件（写入打印机内的 microSD 卡，然后断电重启一次）。
- 运行创想三维原厂固件，或为 C14 主板：准备好固件文件并显示 microSD 卡操作步骤；主板以 Klipper 响应后继续安装。
- USB 上没有设备：提示需要检查的项目（电源、数据线、接口）。

随后安装 Klipper（本分支）、Moonraker 和 Fluidd，刷入你所选语言的屏幕文件（约 18 分钟），并检查打印机、服务和屏幕连接。之后可在 `http://<host>/` 打开 Fluidd。

再次运行同一命令即可更新。在主机上，`e3v3se update` 作用相同，`e3v3se check` 运行检查。如果更新后 Klipper 无法启动，会自动恢复到之前的版本。

- Debian、Ubuntu、Raspberry Pi OS、Armbian：直接安装。已有的 Klipper（例如通过 KIAUH 安装）会切换到本仓库；已有的 `printer.cfg` 会保留。
- Proxmox VE 主机：创建一个带打印机 USB 端口的 Debian 容器；下次运行命令时会更新该容器。
- Windows：WSL2 中的 Debian，打印机的 USB 端口由 usbipd-win 转发。Windows 会要求重启一次，重启后再次运行该命令。
- 其他系统（其他 Linux 发行版、macOS、BSD）不受支持。最简单的主机是装有 Raspberry Pi OS Lite 的树莓派。

选项：`E3V3SE_LANG=zh`（屏幕语言）、`E3V3SE_SCREEN=skip`、`E3V3SE_FIRMWARE=skip`、`E3V3SE_NO_PRINTER=1`，例如 `curl -fsSL 24bit192khz.github.io/e3v3se|E3V3SE_LANG=zh bash`。脚本：[scripts/e3v3se](scripts/e3v3se)。

## 功能

- 重新设计的主页、打印页和文件预览页，显示切片缩略图、时间、耗材和层信息
- 打印时实时层预览；对象页可取消单个零件（exclude object）
- 「更多」菜单：风扇、速度、流量、压力提前和回抽调整、3D 热床网格、延时摄影、打印历史、
  控制台、系统信息
- 英语加以下一种语言：阿拉伯语（从右到左）、中文、德语、俄语、法语、土耳其语、西班牙语、
  意大利语、葡萄牙语、日语、韩语。首次启动时询问一次语言并记住
- 同风格的开机画面，取代 Creality 的蓝色波浪
- 页面由存储在屏幕中的图片绘制，并按屏幕自身的回复控制节奏：不会出现残缺或闪烁的页面
- 230400 波特率屏幕连接，每次启动时自动协商；断电后自动恢复
- 也可配合 Creality 的屏幕文件和原装主板固件使用，但速度较慢

## 主板固件

从[发布页面](https://github.com/24bit192kHz/ender3-v3-se-klipper-with-display/releases)下载。
主板版本可在原装固件的 `Control > Info > Hardware version` 中查看，或查看主板标签。

| 主板 | MCU | 文件 | SD 卡位置 |
| --- | --- | --- | --- |
| CR4NS200320C13 | STM32F103，28 KiB 引导程序 | `klipper-c13.bin` | 卡根目录 |
| CR4NS200320C14 | STM32F401，64 KiB 引导程序 | `klipper-c14.bin` | 文件夹 `STM32F4_UPDATE` |

将文件重命名为主板未刷写过的名称（例如 `fw-20261202.bin`），复制到 FAT32 格式的 microSD 卡，
插入卡后打开打印机。刷写大约需要一分钟。

通过 USB 刷写（C13），打印机中需插着一张 FAT32 microSD 卡：

```sh
sudo systemctl stop klipper
~/klipper/scripts/flash-sdcard.sh -f klipper-c13.bin /dev/serial/by-id/usb-1a86_USB_Serial-if00-port0 creality-ender3-v3-se-c13
```

然后关闭并重新打开打印机，再运行 `sudo systemctl start klipper`。

该固件将屏幕桥接缓冲区从 192 字节扩大到 255 字节，并将大小报告给 Klipper，使屏幕以全速运行。
也可以用 `make menuconfig` 和 `test/configs/displayv3se.config`（C13）或
`test/configs/displayv3se-c14.config`（C14）自行编译。

## 屏幕文件

新界面需要发布页面中的屏幕文件，每种第二语言一个：`tjc-ar.tft`、`tjc-zh.tft`、`tjc-de.tft`、
`tjc-ru.tft`、`tjc-fr.tft`、`tjc-tr.tft`、`tjc-es.tft`、`tjc-it.tft`、`tjc-pt.tft`、`tjc-ja.tft`、
`tjc-ko.tft`。每个文件包含英语、该语言以及 Creality 为该语言提供的标签。在打印机空闲时从
Klipper 刷写（约 18 分钟）：

```
DISPLAY_FLASH FILE=~/printer_data/config/tjc-zh.tft
```

或将其复制到 microSD 卡的 `TJC_SET/tjc.tft` 并插入屏幕的卡槽。然后设置 `custom_tft: True`
和 `custom_tft_language`。Creality 官方屏幕文件可恢复原装外观。自行编译屏幕文件请参阅
[scripts/e3v3se_tft](scripts/e3v3se_tft)。

## 配置

```ini
[e3v3se_display]
custom_tft: True
custom_tft_language: chinese

[save_variables]
filename: ~/printer_data/config/variables.cfg
```

| 选项 | 默认值 | 说明 |
| --- | --- | --- |
| `custom_tft` | `False` | 使用自定义屏幕文件中存储的页面 |
| `custom_tft_language` | `arabic` | 已刷写屏幕文件的第二语言：arabic、chinese、german、russian、french、turkish、spanish、italian、portuguese、japanese、korean |
| `fast_baud` | 使用本固件时为 `230400` | 屏幕连接速度；`0` 保持 115200 |
| `bridge_query_time` | `0.005` | 主板转发屏幕回复的间隔（秒） |
| `bridge_buffer` | 从主板读取 | 仅用于未报告大小的 255 字节版本固件 |
| `language` | `english` | Creality 屏幕文件的语言（不使用 `custom_tft` 时） |
| `logging` | `False` | 屏幕连接的详细日志 |

`[save_variables]` 用于保存语言选择和连接速度。菜单宏：带有 `label`、`gcode` 和可选 `icon` 的
`[e3v3se_display MACRO1]` 段落，会出现在 `其他` 和 `更多 > 宏` 中。

命令：`DISPLAY_LANGUAGE LANG=en|<语言代码>|ask`、`DISPLAY_FLASH FILE=`、
`DISPLAY_SHOW PAGE=`（不按键即可绘制页面）、`DISPLAY_TX`（连接统计）、`DISPLAY_REDRAW`。

打印宏（`e3v3se-macros.cfg`，由安装程序添加）。切片软件起始 G-code：

```
PRINT_START BED=[bed_temperature_initial_layer_single] EXTRUDER=[nozzle_temperature_initial_layer]
```

结束 G-code：`PRINT_END`。`PRINT_START` 会像 Creality 固件一样用 PRTouch 传感器测量 Z 偏移（`variable_auto_z_offset: 0` 可关闭），然后归零、加热、对打印区域测量网床并在旁边挤出清洁线；请在切片软件中开启对象标签。另有 `LOAD_FILAMENT`、`UNLOAD_FILAMENT`、`M600`、`PID_EXTRUDER`、`PID_BED`；`PAUSE`、`RESUME` 和 `CANCEL_PRINT` 来自 Fluidd 的客户端宏。

## 性能

从请求到页面绘制完成的中位时间，在屏幕上实测（C13 主板、本固件、230400 波特率、自定义屏幕文件）：

| 页面 | 时间 |
| --- | --- |
| 对象 | 61 ms |
| 系统 | 72 ms |
| 主页 | 75 ms |
| 更多 | 82 ms |
| 打印、文件预览 | 91-93 ms |
| 宏 | 129 ms |
| 历史 | 154 ms |
| 热床网格（3D） | 169 ms |

使用原装主板固件和 Creality 屏幕文件时，页面需要 0.2-0.7 秒。打印期间屏幕流量限制为每 10 毫秒
40 字节，以免影响运动指令。

## 测试情况

| 部分 | 状态 |
| --- | --- |
| 屏幕驱动、屏幕文件、230400 连接、断电恢复 | 在一台使用 C13 主板和发布版固件的打印机上测试 |
| `klipper-c13.bin` | 安装程序通过 USB 安装 v2026.12.3（Klipper v0.14.0），断电重启一次；驱动从主板读取缓冲区大小 |
| 屏幕文件更新（`DISPLAY_FLASH`） | 在 230400 连接下刷写；阿拉伯语和俄语文件已在屏幕上检查 |
| 原装固件 | 同一台打印机，以软件方式禁用大缓冲区 |
| `klipper-c14.bin` | 已用本源码编译并离线检查；尚未刷入 C14 主板 |
| 安装程序，打印机识别 | 通过 USB 区分 Klipper 与原厂 Marlin；识别 C13 主板；端口被占用或打印机无响应时给出明确提示 |
| 安装程序，Proxmox | 全新 Debian 13 容器：Klipper、Moonraker、Fluidd、屏幕文件和检查；再次运行同一命令会更新同一个容器 |
| 安装程序，固件更新 | C13 上的旧版 Klipper 固件经 USB 替换（无需取出存储卡），断电重启后生效；原厂 Marlin 时安装程序会显示 microSD 卡操作步骤 |
| 打印宏、PRTouch Z 偏移 | 在打印机上用 PRTouch 测得 Z 偏移（两次读数相差 0.01 mm）；宏在 Klipper 离线测试模式中运行（开始、清洁线、换料、结束）；尚未用它们进行实际打印 |
| 安装程序，已有安装 | 带手动复制文件的 jpcurti 安装已切换到本分支，旧版安装程序的安装已更新；用户自己的宏和 printer.cfg 保持不变 |
| 安装程序，Linux 主机 | 全新的 Debian 12 和 13、Ubuntu 22.04 和 24.04 容器（root 和普通用户）；再次运行同一行命令即完成更新 |
| 安装程序，Windows | 用 Windows 安装程序的第一个版本在 Windows 11 24H2 和 tiny11 上测试（全新安装，无打印机）；早于 19044.2311 的 Windows 10 会被提示更新。当前版本尚未在 Windows 上重新测试 |
| 其他系统 | Fedora、Arch 和 Alpine 在下载任何内容之前显示“不支持”并停止 |

欢迎在 issues 中反馈。

## 开发

- 针对屏幕像素模型的离线测试：`test/e3v3se_display/run_all.sh`
- 屏幕文件生成器和翻译：[scripts/e3v3se_tft](scripts/e3v3se_tft)
- 演示 GIF 和网站：[scripts/e3v3se_site](scripts/e3v3se_site)
- 屏幕驱动：`klippy/extras/e3v3se_display.py`、`TJC3224.py`、`fl_more.py`、`rd_job.py`、`rd_layers.py`
- 贡献者和编程代理说明：[AGENTS.md](AGENTS.md)

## 致谢与许可

基于 [Klipper](https://www.klipper3d.org/)、[jpcurti 的屏幕支持](https://github.com/jpcurti/ender3-v3-se-klipper-with-display)、
E4ST2W3ST 串口桥接以及 [0xD34D 的打印机配置](https://github.com/0xD34D/ender3-v3-se-klipper-config)。
采用 GPLv3 许可，见 [COPYING](COPYING)。屏幕文件生成器使用 naedioba、Clark Scheff 和 Max Zuidberg
的 TJC 格式代码（GPLv3）以及 IBM Plex Sans 字体（SIL Open Font License 1.1；中文、日文和韩文子集
按许可要求更名为 E3V3SE Sans）。自定义屏幕文件中包含未经改动的 Creality 屏幕程序和字体。
欢迎通过 pull request 提交翻译。
