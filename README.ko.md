<!-- markdownlint-disable-next-line MD041 -->
[English](README.md) | [العربية](README.ar.md) | [简体中文](README.zh.md) | [Deutsch](README.de.md) | [Русский](README.ru.md) | [Français](README.fr.md) | [Türkçe](README.tr.md) | [Español](README.es.md) | [Italiano](README.it.md) | [Português](README.pt.md) | [日本語](README.ja.md) | **한국어**

# 순정 디스플레이를 쓰는 Ender 3 V3 SE용 Klipper

하드웨어를 바꾸지 않고 Creality Ender 3 V3 SE의 순정 디스플레이를 완전히 지원하는 Klipper입니다.
12개 언어로 새로 디자인한 인터페이스, Fluidd 스타일의 도구 메뉴, 빠르고 흐름이 조절되는 디스플레이
통신을 제공합니다.
[jpcurti/ender3-v3-se-klipper-with-display](https://github.com/jpcurti/ender3-v3-se-klipper-with-display)의 포크입니다.
웹사이트: [24bit192khz.github.io/ender3-v3-se-klipper-with-display](https://24bit192khz.github.io/ender3-v3-se-klipper-with-display/ko/)

![출력 중인 화면(드라이버 출력으로 렌더링)](e3v3se_docs/images/demo-ko.gif)

*테스트 환경의 디스플레이 모델로 드라이버의 실제 출력을 렌더링했습니다. 카메라 녹화는 나중에 추가합니다.*

## 설치

Linux(Debian, Ubuntu, Raspberry Pi OS, Armbian)와 Proxmox:

```sh
curl -fsSL 24bit192khz.github.io/e3v3se|bash
```

`curl`이 없다면(최소 설치 Debian 또는 Ubuntu) 먼저 설치하세요: `sudo apt install curl`

Windows 10/11(관리자 권한 PowerShell):

```powershell
irm 24bit192khz.github.io/e3v3se/w|iex
```

명령이 USB에서 프린터를 찾고 무엇이 실행 중인지 확인합니다:

- C13 보드에서 Klipper 실행 중: 보드 펌웨어를 USB로 업데이트합니다(프린터 안의 microSD 카드에 기록한
  뒤 전원을 한 번 껐다 켭니다).
- Creality 펌웨어이거나 C14 보드: 펌웨어 파일을 준비하고 microSD 카드 단계를 보여 줍니다. 보드가
  Klipper로 응답하면 설치를 계속합니다.
- USB에 아무것도 없음: 확인할 점(전원, 데이터 케이블, 포트)을 알려 줍니다.

그다음 Klipper(이 포크), Moonraker, Fluidd를 설치하고, 선택한 언어의 화면 파일을 기록하고(약 18분),
프린터, 서비스, 디스플레이 통신을 확인합니다. 이후 Fluidd는 `http://<host>/`에서 열 수 있습니다.

업데이트하려면 같은 명령을 다시 실행하세요. 해당 컴퓨터에서는 `e3v3se update`도 같은 일을 하고,
`e3v3se check`는 확인만 실행합니다. 업데이트 후 Klipper가 시작되지 않으면 이전 버전으로 되돌립니다.

- Debian, Ubuntu, Raspberry Pi OS, Armbian: 직접 설치합니다. 기존 Klipper 설치(예: KIAUH로 설치한
  경우)는 이 저장소로 전환되고, 기존 `printer.cfg`는 그대로 유지됩니다.
- Proxmox VE 호스트: 프린터 USB 포트를 연결한 Debian 컨테이너를 만들고, 다음 실행 때는 그 컨테이너를
  업데이트합니다.
- Windows: WSL2의 Debian을 사용하고, 프린터 USB 포트는 usbipd-win으로 전달합니다. Windows가 한 번
  재시작을 요구하므로 재시작한 뒤 명령을 다시 실행하세요.
- 그 밖의 시스템(다른 Linux 배포판, macOS, BSD)은 지원하지 않습니다. 가장 간단한 방법은 Raspberry Pi
  OS Lite를 설치한 Raspberry Pi입니다.

옵션: `E3V3SE_LANG=ko`(화면 언어), `E3V3SE_SCREEN=skip`, `E3V3SE_FIRMWARE=skip`,
`E3V3SE_NO_PRINTER=1`. 예: `curl -fsSL 24bit192khz.github.io/e3v3se|E3V3SE_LANG=ko bash`.
스크립트: [scripts/e3v3se](scripts/e3v3se).

## 기능

- 슬라이서 썸네일, 시간, 필라멘트, 레이어 정보를 보여 주는 새 디자인의 홈, 출력, 파일 미리보기 화면
- 출력 중 현재 레이어 미리보기와, 개별 부품을 취소하는 객체 화면(exclude object)
- '더보기' 메뉴: 팬, 속도·유량·프레셔 어드밴스·리트랙트 조정, 3D 베드 메시, 타임랩스, 출력 기록,
  콘솔, 시스템 정보
- 영어와 다음 중 한 언어: 아랍어(오른쪽에서 왼쪽), 중국어, 독일어, 러시아어, 프랑스어, 터키어,
  스페인어, 이탈리아어, 포르투갈어, 일본어, 한국어. 처음 시작할 때 한 번만 언어를 묻고 기억합니다
- Creality의 파란 물결 대신 같은 스타일의 부팅 화면
- 화면에 저장된 이미지로 페이지를 그리고 화면의 응답에 맞춰 전송하므로, 덜 그려지거나 깜박이는
  페이지가 없습니다
- 230400 baud 디스플레이 통신. 시작할 때마다 자동으로 맞추고, 정전 후에도 스스로 복구합니다
- Creality 화면 파일과 순정 보드 펌웨어로도 동작합니다(속도는 느려짐)

## 보드 펌웨어

[릴리스 페이지](https://github.com/24bit192kHz/ender3-v3-se-klipper-with-display/releases)에서 받으세요.
보드 버전은 순정 펌웨어의 `Control > Info > Hardware version`이나 메인보드 라벨에서 확인할 수
있습니다.

| 보드 | MCU | 파일 | SD 카드 위치 |
| --- | --- | --- | --- |
| CR4NS200320C13 | STM32F103, 28 KiB 부트로더 | `klipper-c13.bin` | 카드 루트 |
| CR4NS200320C14 | STM32F401, 64 KiB 부트로더 | `klipper-c14.bin` | `STM32F4_UPDATE` 폴더 |

파일 이름을 보드가 아직 기록한 적 없는 이름(예: `fw-20261202.bin`)으로 바꿔 FAT32 microSD 카드에
복사하고, 카드를 꽂은 뒤 프린터를 켜세요. 기록은 1분 정도 걸립니다.

USB로 기록(C13), 프린터에 FAT32 microSD 카드를 꽂아 둔 상태에서:

```sh
sudo systemctl stop klipper
~/klipper/scripts/flash-sdcard.sh -f klipper-c13.bin /dev/serial/by-id/usb-1a86_USB_Serial-if00-port0 creality-ender3-v3-se-c13
```

그다음 프린터를 껐다 켜고 `sudo systemctl start klipper`를 실행하세요.

이 펌웨어는 디스플레이 브리지 버퍼를 192바이트에서 255바이트로 늘리고 그 크기를 Klipper에 알립니다.
그러면 Klipper가 디스플레이를 최대 속도로 사용합니다. 직접 빌드하려면 `make menuconfig`에서
`test/configs/displayv3se.config`(C13) 또는 `test/configs/displayv3se-c14.config`(C14)를 사용하세요.

## 화면 파일

새 디자인 페이지를 쓰려면 릴리스의 화면 파일이 필요하며, 두 번째 언어마다 하나씩 있습니다: `tjc-ar.tft`,
`tjc-zh.tft`, `tjc-de.tft`, `tjc-ru.tft`, `tjc-fr.tft`, `tjc-tr.tft`, `tjc-es.tft`, `tjc-it.tft`,
`tjc-pt.tft`, `tjc-ja.tft`, `tjc-ko.tft`. 각 파일에는 영어, 해당 언어, 그리고 그 언어용 Creality 순정
레이블이 들어 있습니다. 프린터가 대기 중일 때 Klipper에서 기록하세요(약 18분):

```
DISPLAY_FLASH FILE=~/printer_data/config/tjc-ko.tft
```

또는 디스플레이의 카드 슬롯에 꽂는 microSD 카드에 `TJC_SET/tjc.tft`로 복사하세요. 그다음
`custom_tft: True`와 `custom_tft_language`를 설정합니다. Creality 공식 화면 파일을 기록하면 원래
모습으로 돌아갑니다. 화면 파일을 직접 만드는 방법은 [scripts/e3v3se_tft](scripts/e3v3se_tft)를
참고하세요.

## 설정

```ini
[e3v3se_display]
custom_tft: True
custom_tft_language: korean

[save_variables]
filename: ~/printer_data/config/variables.cfg
```

| 옵션 | 기본값 | 설명 |
| --- | --- | --- |
| `custom_tft` | `False` | 사용자 화면 파일에 저장된 페이지 사용 |
| `custom_tft_language` | `arabic` | 기록한 화면 파일의 두 번째 언어: arabic, chinese, german, russian, french, turkish, spanish, italian, portuguese, japanese, korean |
| `fast_baud` | 이 펌웨어에서는 `230400` | 디스플레이 통신 속도. `0`이면 115200 유지 |
| `bridge_query_time` | `0.005` | 보드가 디스플레이 응답을 전달하는 간격(초) |
| `bridge_buffer` | 보드에서 읽음 | 크기를 알리지 않는 255바이트 빌드 전용 |
| `language` | `english` | Creality 화면 파일의 언어(`custom_tft`를 쓰지 않을 때) |
| `logging` | `False` | 디스플레이 통신 상세 로그 |

`[save_variables]`는 선택한 언어와 통신 속도를 저장합니다. 메뉴 매크로: `label`, `gcode`와 선택
항목 `icon`을 가진 `[e3v3se_display MACRO1]` 섹션으로 정의하며, `기타`와 `더보기 > 매크로`에
표시됩니다.

명령: `DISPLAY_LANGUAGE LANG=en|<언어 코드>|ask`, `DISPLAY_FLASH FILE=`,
`DISPLAY_SHOW PAGE=`(버튼을 누르지 않고 페이지 그리기), `DISPLAY_TX`(통신 통계), `DISPLAY_REDRAW`.

출력 매크로(`e3v3se-macros.cfg`, 설치 프로그램이 추가). 슬라이서 시작 G-code:

```
PRINT_START BED=[bed_temperature_initial_layer_single] EXTRUDER=[nozzle_temperature_initial_layer]
```

종료 G-code: `PRINT_END`. `PRINT_START`는 Creality 펌웨어처럼 PRTouch 센서로 Z 오프셋을 측정하고(`variable_auto_z_offset: 0`으로 끔), 호밍, 가열, 출력 영역의 베드 메시 측정, 그 옆에 퍼지 라인을 그립니다. 슬라이서에서 객체 라벨(label objects)을 켜세요. 그 밖에 `LOAD_FILAMENT`, `UNLOAD_FILAMENT`, `M600`, `PID_EXTRUDER`, `PID_BED`. `PAUSE`, `RESUME`, `CANCEL_PRINT`는 Fluidd의 클라이언트 매크로입니다.

## 성능

요청부터 페이지를 다 그릴 때까지 걸린 시간의 중앙값, 디스플레이에서 측정(C13 보드, 이 펌웨어,
230400 baud, 사용자 화면 파일):

| 페이지 | 시간 |
| --- | --- |
| 객체 | 61 ms |
| 시스템 | 72 ms |
| 홈 | 75 ms |
| 더보기 | 82 ms |
| 출력, 파일 미리보기 | 91-93 ms |
| 매크로 | 129 ms |
| 기록 | 154 ms |
| 베드 메시(3D) | 169 ms |

순정 보드 펌웨어와 Creality 화면 파일에서는 페이지당 0.2~0.7초가 걸립니다. 출력 중에는 이동 명령을
방해하지 않도록 디스플레이 통신량을 10 ms당 40바이트로 제한합니다.

## 테스트한 항목

| 항목 | 상태 |
| --- | --- |
| 디스플레이 드라이버, 화면 파일, 230400 통신, 정전 후 복구 | C13 보드와 릴리스 펌웨어를 쓰는 프린터에서 확인 |
| `klipper-c13.bin` | 설치 프로그램이 USB로 v2026.12.3(Klipper v0.14.0)을 설치, 전원 껐다 켜기 1회; 드라이버가 보드에서 버퍼 크기를 읽음 |
| 화면 파일 업데이트(`DISPLAY_FLASH`) | 230400 통신 중에 기록함. 아랍어와 러시아어 파일을 실제 화면에서 확인 |
| 순정 펌웨어 | 같은 프린터에서 큰 버퍼를 소프트웨어로 끄고 확인 |
| `klipper-c14.bin` | 이 소스로 빌드하고 프린터 없이 확인; 아직 C14 보드에 기록하지 않음 |
| 설치 프로그램, 프린터 감지 | USB로 Klipper와 순정 Marlin을 구분하고 C13 보드를 인식. 포트가 사용 중이거나 프린터가 응답하지 않으면 분명한 안내를 표시 |
| 설치 프로그램, Proxmox | 새 Debian 13 컨테이너: Klipper, Moonraker, Fluidd, 화면 파일, 점검. 같은 한 줄을 다시 실행하면 같은 컨테이너를 업데이트 |
| 설치 프로그램, 펌웨어 업데이트 | C13의 오래된 Klipper 펌웨어를 USB로 교체(카드 분리 없이), 전원을 껐다 켠 뒤 적용. 순정 Marlin이면 microSD 카드 단계를 안내 |
| 출력 매크로, PRTouch Z 오프셋 | 실제 프린터에서 PRTouch로 Z 오프셋 측정(두 번 측정 차이 0.01 mm); 매크로는 Klipper 오프라인 테스트 모드에서 실행(시작, 퍼지, 필라멘트 교체, 종료); 아직 실제 출력은 없음 |
| 설치 프로그램, 기존 설치 | 파일을 수동으로 복사한 jpcurti 설치를 이 포크로 전환하고, 이전 설치 프로그램으로 만든 설치를 업데이트; 사용자 매크로와 printer.cfg 유지 |
| 설치 프로그램, Linux | 새 Debian 12·13, Ubuntu 22.04·24.04 컨테이너(root와 일반 사용자); 같은 한 줄을 다시 실행하면 업데이트 |
| 설치 프로그램, Windows | Windows 용 설치 프로그램의 첫 버전으로 Windows 11 24H2와 tiny11에서 확인(프린터 없는 새 설치). 빌드 19044.2311 이전의 Windows 10에는 업데이트를 안내. 현재 버전은 아직 Windows에서 다시 테스트하지 않음 |
| 기타 시스템 | Fedora, Arch, Alpine은 아무것도 내려받기 전에 "지원하지 않음" 메시지를 보여 주고 멈춤 |

문제나 의견은 issues에 남겨 주세요.

## 개발

- 디스플레이 픽셀 모델을 사용한 오프라인 테스트: `test/e3v3se_display/run_all.sh`
- 화면 파일 빌더와 번역: [scripts/e3v3se_tft](scripts/e3v3se_tft)
- 데모 GIF와 웹사이트: [scripts/e3v3se_site](scripts/e3v3se_site)
- 디스플레이 드라이버: `klippy/extras/e3v3se_display.py`, `TJC3224.py`, `fl_more.py`, `rd_job.py`, `rd_layers.py`
- 기여자와 코딩 에이전트를 위한 메모: [AGENTS.md](AGENTS.md)

## 감사의 말과 라이선스

[Klipper](https://www.klipper3d.org/), [jpcurti의 디스플레이 지원](https://github.com/jpcurti/ender3-v3-se-klipper-with-display),
E4ST2W3ST의 시리얼 브리지, [0xD34D의 프린터 설정](https://github.com/0xD34D/ender3-v3-se-klipper-config)을 바탕으로 합니다.
라이선스는 GPLv3입니다([COPYING](COPYING)). 화면 파일 빌더는 naedioba, Clark Scheff, Max Zuidberg의
TJC 형식 코드(GPLv3)와 IBM Plex Sans 글꼴(SIL Open Font License 1.1, 중국어·일본어·한국어 서브셋은
라이선스에 따라 E3V3SE Sans로 이름을 바꿈)을 사용합니다. 사용자 화면 파일에는 Creality의 화면
프로그램과 글꼴이 수정 없이 들어 있습니다. 번역은 풀 리퀘스트로 환영합니다.
