<!-- markdownlint-disable-next-line MD041 -->
[English](README.md) | [العربية](README.ar.md) | [简体中文](README.zh.md) | [Deutsch](README.de.md) | [Русский](README.ru.md) | [Français](README.fr.md) | [Türkçe](README.tr.md) | [Español](README.es.md) | [Italiano](README.it.md) | [Português](README.pt.md) | **日本語** | [한국어](README.ko.md)

# 純正ディスプレイ付き Ender 3 V3 SE 向け Klipper

Creality Ender 3 V3 SE の純正ディスプレイを、ハードウェアを改造せずに完全サポートする Klipper です。
12 言語に対応した新しいインターフェース、Fluidd のようなツールメニュー、高速でペース制御された
ディスプレイ通信を備えています。
[jpcurti/ender3-v3-se-klipper-with-display](https://github.com/jpcurti/ender3-v3-se-klipper-with-display) のフォークです。
ウェブサイト：[24bit192khz.github.io/ender3-v3-se-klipper-with-display](https://24bit192khz.github.io/ender3-v3-se-klipper-with-display/ja/)

![印刷中の画面（ドライバーの出力から描画）](e3v3se_docs/images/demo-ja.gif)

*テスト環境のディスプレイモデルで、ドライバーの実際の出力から描画したものです。カメラでの録画は後日追加します。*

## インストール

Linux（Debian、Ubuntu、Raspberry Pi OS、Armbian）と Proxmox：

```sh
curl -fsSL 24bit192khz.github.io/e3v3se|bash
```

`curl` がない場合（最小構成の Debian や Ubuntu）は先にインストールします：`sudo apt install curl`

Windows 10/11（管理者として PowerShell を実行）：

```powershell
irm 24bit192khz.github.io/e3v3se/w|iex
```

コマンドは USB 上のプリンターを見つけ、何が動いているかを確認します：

- C13 ボードで Klipper が動作中：ボードのファームウェアを USB 経由で更新します（プリンター内の
  microSD カードに書き込み、電源を 1 回入れ直します）。
- Creality のファームウェア、または C14 ボード：ファームウェアファイルを用意し、microSD カードでの
  手順を表示します。ボードが Klipper で応答するとインストールを続けます。
- USB に何もない：確認すべき点（電源、データ通信対応のケーブル、ポート）を表示します。

続いて Klipper（このフォーク）、Moonraker、Fluidd をインストールし、選んだ言語の画面ファイルを書き込み
（約 18 分）、プリンター、サービス、ディスプレイ通信を確認します。その後、Fluidd は
`http://<host>/` で開けます。

更新するには同じコマンドをもう一度実行します。そのマシン上では `e3v3se update` でも同じことができ、
`e3v3se check` で確認だけを実行できます。更新後に Klipper が起動しない場合は、前のバージョンに戻します。

- Debian、Ubuntu、Raspberry Pi OS、Armbian：直接インストールします。既存の Klipper（KIAUH で入れた
  ものなど）はこのリポジトリに切り替わり、既存の `printer.cfg` はそのまま残ります。
- Proxmox VE ホスト：プリンターの USB ポートを割り当てた Debian コンテナを作成し、次回はそれを更新します。
- Windows：WSL2 上の Debian を使い、プリンターの USB ポートを usbipd-win で転送します。Windows の再起動を
  1 回求められるので、再起動後にもう一度コマンドを実行してください。
- その他のシステム（ほかの Linux ディストリビューション、macOS、BSD）には対応していません。いちばん簡単
  なのは Raspberry Pi OS Lite を入れた Raspberry Pi です。

オプション：`E3V3SE_LANG=ja`（画面の言語）、`E3V3SE_SCREEN=skip`、`E3V3SE_FIRMWARE=skip`、
`E3V3SE_NO_PRINTER=1`。例：`curl -fsSL 24bit192khz.github.io/e3v3se|E3V3SE_LANG=ja bash`。
スクリプト：[scripts/e3v3se](scripts/e3v3se)。

## 機能

- スライサーのサムネイル、時間、フィラメント、レイヤー情報を表示する、新デザインのホーム、印刷、
  ファイルプレビュー画面
- 印刷中のレイヤープレビューと、個別のパーツをキャンセルできるオブジェクト画面（exclude object）
- 「その他の機能」メニュー：ファン、速度・流量・プレッシャーアドバンス・リトラクトの調整、3D
  ベッドメッシュ、タイムラプス、印刷履歴、コンソール、システム情報
- 英語に加えて次のいずれか 1 言語：アラビア語（右から左）、中国語、ドイツ語、ロシア語、
  フランス語、トルコ語、スペイン語、イタリア語、ポルトガル語、日本語、韓国語。言語は初回起動時に
  一度だけ選び、以後は記憶されます
- Creality の青い波の代わりに、同じデザインの起動画面
- 画面に保存した画像でページを描き、画面自身の応答に合わせて送信するため、途中までしか描かれない
  ページやちらつきがありません
- 230400 bps のディスプレイ通信。起動のたびに自動で設定し、停電後も自動で復帰します
- Creality の画面ファイルと純正のボードファームウェアでも動作します（速度は下がります）

## ボードのファームウェア

[リリースページ](https://github.com/24bit192kHz/ender3-v3-se-klipper-with-display/releases)からダウンロードします。
ボードのバージョンは、純正ファームウェアの `Control > Info > Hardware version` またはメインボードの
ラベルで確認できます。

| ボード | MCU | ファイル | SD カード上の場所 |
| --- | --- | --- | --- |
| CR4NS200320C13 | STM32F103、28 KiB ブートローダー | `klipper-c13.bin` | カードのルート |
| CR4NS200320C14 | STM32F401、64 KiB ブートローダー | `klipper-c14.bin` | フォルダー `STM32F4_UPDATE` |

ファイル名を、そのボードでまだ書き込んだことのない名前（例：`fw-20261202.bin`）に変えて、FAT32 の
microSD カードにコピーし、カードを挿してプリンターの電源を入れます。書き込みは 1 分ほどで終わります。

USB 経由（C13）：プリンターに FAT32 の microSD カードを挿したまま実行します。

```sh
sudo systemctl stop klipper
~/klipper/scripts/flash-sdcard.sh -f klipper-c13.bin /dev/serial/by-id/usb-1a86_USB_Serial-if00-port0 creality-ender3-v3-se-c13
```

その後、プリンターの電源を入れ直し、`sudo systemctl start klipper` を実行します。

このファームウェアはディスプレイ用ブリッジのバッファーを 192 バイトから 255 バイトに広げ、その
サイズを Klipper に伝えます。これにより Klipper はディスプレイを最高速度で使います。自分でビルド
する場合は、`make menuconfig` で `test/configs/displayv3se.config`（C13）または
`test/configs/displayv3se-c14.config`（C14）を使います。

## 画面ファイル

新しい画面には、リリースにある画面ファイルが必要です。第 2 言語ごとに 1 つあります：`tjc-ar.tft`、
`tjc-zh.tft`、`tjc-de.tft`、`tjc-ru.tft`、`tjc-fr.tft`、`tjc-tr.tft`、`tjc-es.tft`、`tjc-it.tft`、
`tjc-pt.tft`、`tjc-ja.tft`、`tjc-ko.tft`。それぞれ英語、その言語、そして Creality 純正のその言語の
ラベルを含みます。プリンターが待機中のときに Klipper から書き込みます（約 18 分）：

```
DISPLAY_FLASH FILE=~/printer_data/config/tjc-ja.tft
```

または、ディスプレイのカードスロットに挿す microSD カードに `TJC_SET/tjc.tft` としてコピーします。
その後 `custom_tft: True` と `custom_tft_language` を設定します。Creality 公式の画面ファイルを
書き込むと元の見た目に戻ります。画面ファイルを自分で作る方法は
[scripts/e3v3se_tft](scripts/e3v3se_tft) を参照してください。

## 設定

```ini
[e3v3se_display]
custom_tft: True
custom_tft_language: japanese

[save_variables]
filename: ~/printer_data/config/variables.cfg
```

| オプション | 既定値 | 説明 |
| --- | --- | --- |
| `custom_tft` | `False` | カスタム画面ファイルに保存したページを使う |
| `custom_tft_language` | `arabic` | 書き込んだ画面ファイルの第 2 言語：arabic、chinese、german、russian、french、turkish、spanish、italian、portuguese、japanese、korean |
| `fast_baud` | このファームウェアでは `230400` | ディスプレイ通信の速度。`0` で 115200 のまま |
| `bridge_query_time` | `0.005` | ボードがディスプレイの応答を転送する間隔（秒） |
| `bridge_buffer` | ボードから読み取り | サイズを報告しない 255 バイト版のビルド専用 |
| `language` | `english` | Creality の画面ファイルの言語（`custom_tft` を使わない場合） |
| `logging` | `False` | ディスプレイ通信の詳細ログ |

`[save_variables]` は選んだ言語と通信速度を保存します。メニューマクロ：`label`、`gcode`、
省略可能な `icon` を持つ `[e3v3se_display MACRO1]` セクションで定義し、`その他` と
`その他の機能 > マクロ` に表示されます。

コマンド：`DISPLAY_LANGUAGE LANG=en|<言語コード>|ask`、`DISPLAY_FLASH FILE=`、
`DISPLAY_SHOW PAGE=`（ボタンを押さずにページを描画）、`DISPLAY_TX`（通信の統計）、
`DISPLAY_REDRAW`。

印刷マクロ（`e3v3se-macros.cfg`、インストーラーが追加）。スライサーの開始 G-code：

```
PRINT_START BED=[bed_temperature_initial_layer_single] EXTRUDER=[nozzle_temperature_initial_layer]
```

終了 G-code：`PRINT_END`。`PRINT_START` は Creality のファームウェアと同じく PRTouch センサーで Z オフセットを測定し（`variable_auto_z_offset: 0` で無効）、ホーミング、加熱、印刷範囲のベッドメッシュ測定、その横でのパージを行います。スライサーでオブジェクトのラベル付け（label objects）を有効にしてください。ほかに `LOAD_FILAMENT`、`UNLOAD_FILAMENT`、`M600`、`PID_EXTRUDER`、`PID_BED`。`PAUSE`、`RESUME`、`CANCEL_PRINT` は Fluidd のクライアントマクロです。

## 性能

要求からページの描画完了までの時間の中央値。ディスプレイ上で測定（C13 ボード、このファームウェア、
230400 bps、カスタム画面ファイル）：

| ページ | 時間 |
| --- | --- |
| オブジェクト | 61 ms |
| システム | 72 ms |
| ホーム | 75 ms |
| その他の機能 | 82 ms |
| 印刷、ファイルプレビュー | 91-93 ms |
| マクロ | 129 ms |
| 履歴 | 154 ms |
| ベッドメッシュ（3D） | 169 ms |

純正のボードファームウェアと Creality の画面ファイルでは、1 ページに 0.2〜0.7 秒かかります。
印刷中は移動コマンドの妨げにならないよう、ディスプレイへの通信量を 10 ms あたり 40 バイトに制限します。

## テスト済みの項目

| 項目 | 状態 |
| --- | --- |
| ディスプレイドライバー、画面ファイル、230400 通信、停電からの復帰 | C13 ボードとリリース版ファームウェアのプリンターで確認 |
| `klipper-c13.bin` | インストーラーが v2026.12.3（Klipper v0.14.0）を USB 経由で導入、電源の入れ直しは 1 回。ドライバーはボードからバッファーサイズを読み取ります |
| 画面ファイルの更新（`DISPLAY_FLASH`） | 230400 通信中に書き込み。アラビア語とロシア語のファイルを実機の画面で確認 |
| 純正ファームウェア | 同じプリンターで、大きなバッファーをソフトウェアで無効にして確認 |
| `klipper-c14.bin` | このソースからビルドし、プリンターなしで確認済み。C14 ボードにはまだ書き込んでいません |
| インストーラー（プリンター検出） | USB 経由で Klipper と純正 Marlin を判別し、C13 ボードを認識。ポート使用中やプリンターが応答しないときはわかりやすい案内を表示 |
| インストーラー（Proxmox） | 新しい Debian 13 コンテナ：Klipper、Moonraker、Fluidd、画面ファイル、チェック。同じ 1 行を再実行すると同じコンテナを更新 |
| インストーラー（ファームウェア更新） | C13 の古い Klipper ファームウェアを USB 経由で置き換え（カードの抜き差し不要）、電源を入れ直して反映。純正 Marlin の場合は microSD カードの手順を表示 |
| 印刷マクロ、PRTouch による Z オフセット | 実機で PRTouch が Z オフセットを測定（2 回の測定差 0.01 mm）。マクロは Klipper のオフラインテストモードで実行（開始、パージ、フィラメント交換、終了）。実際の印刷はまだ |
| インストーラー（既存のインストール） | ファイルを手でコピーした jpcurti のインストールをこのフォークに切り替え、旧インストーラーのインストールを更新。ユーザーのマクロと printer.cfg はそのまま |
| インストーラー（Linux） | 新しい Debian 12 と 13、Ubuntu 22.04 と 24.04 のコンテナ（root と一般ユーザー）。同じ 1 行の再実行で更新 |
| インストーラー（Windows） | Windows 11 24H2 と tiny11 の新規インストール（プリンターなし）で Windows 用インストーラーの最初の版を確認。19044.2311 より前の Windows 10 には更新を促します。現在の版は Windows でまだ再テストしていません |
| その他のシステム | Fedora、Arch、Alpine は何もダウンロードせず「サポート対象外」と表示して終了 |

報告は issues へお寄せください。

## 開発

- ディスプレイのピクセルモデルを使ったオフラインテスト：`test/e3v3se_display/run_all.sh`
- 画面ファイルのビルダーと翻訳：[scripts/e3v3se_tft](scripts/e3v3se_tft)
- デモ GIF とウェブサイト：[scripts/e3v3se_site](scripts/e3v3se_site)
- ディスプレイドライバー：`klippy/extras/e3v3se_display.py`、`TJC3224.py`、`fl_more.py`、`rd_job.py`、`rd_layers.py`
- コントリビューターとコーディングエージェント向けのメモ：[AGENTS.md](AGENTS.md)

## クレジットとライセンス

[Klipper](https://www.klipper3d.org/)、[jpcurti によるディスプレイ対応](https://github.com/jpcurti/ender3-v3-se-klipper-with-display)、
E4ST2W3ST のシリアルブリッジ、[0xD34D のプリンター設定](https://github.com/0xD34D/ender3-v3-se-klipper-config)をもとにしています。
ライセンスは GPLv3 です（[COPYING](COPYING)）。画面ファイルのビルダーは naedioba、Clark Scheff、
Max Zuidberg による TJC 形式のコード（GPLv3）と IBM Plex Sans フォント（SIL Open Font License 1.1。
中国語・日本語・韓国語のサブセットはライセンスの規定により E3V3SE Sans に改名）を使用しています。
カスタム画面ファイルには、Creality の画面プログラムとフォントが無改変で含まれています。
翻訳はプルリクエストで歓迎します。
