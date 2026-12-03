<!-- markdownlint-disable-next-line MD041 -->
[English](README.md) | [العربية](README.ar.md) | [简体中文](README.zh.md) | **Deutsch** | [Русский](README.ru.md) | [Français](README.fr.md) | [Türkçe](README.tr.md) | [Español](README.es.md) | [Italiano](README.it.md) | [Português](README.pt.md) | [日本語](README.ja.md) | [한국어](README.ko.md)

# Klipper für den Ender 3 V3 SE mit dem Originaldisplay

Klipper mit voller Unterstützung für das Originaldisplay des Creality Ender 3 V3 SE, ohne Hardwareänderung.
Eine neu gestaltete Oberfläche in 12 Sprachen, ein Werkzeugmenü wie in Fluidd und eine schnelle,
getaktete Displayverbindung.
Fork von [jpcurti/ender3-v3-se-klipper-with-display](https://github.com/jpcurti/ender3-v3-se-klipper-with-display).
Website: [24bit192khz.github.io/ender3-v3-se-klipper-with-display](https://24bit192khz.github.io/ender3-v3-se-klipper-with-display/de/)

![Das Display während eines Drucks, aus der Ausgabe des Treibers gerendert](e3v3se_docs/images/demo-de.gif)

*Aus der echten Ausgabe des Treibers mit dem Displaymodell der Testumgebung gerendert; eine Kameraaufnahme folgt.*

## Installation

Linux (Debian, Ubuntu, Raspberry Pi OS, Armbian) und Proxmox:

```sh
curl -fsSL 24bit192khz.github.io/e3v3se|bash
```

Kein `curl` (minimales Debian oder Ubuntu)? Zuerst installieren: `sudo apt install curl`.

Windows 10/11 (PowerShell als Administrator):

```powershell
irm 24bit192khz.github.io/e3v3se/w|iex
```

Der Befehl sucht den Drucker am USB-Anschluss und prüft, was darauf läuft:

- Klipper auf einer C13-Platine: Die Firmware wird über USB aktualisiert (auf die microSD-Karte im
  Drucker geschrieben, dann einmal aus- und einschalten).
- Creality-Firmware oder eine C14-Platine: Die Firmware-Datei wird bereitgestellt und die Schritte mit
  der microSD-Karte werden angezeigt; die Installation läuft weiter, sobald die Platine mit Klipper
  antwortet.
- Nichts am USB: Es wird angezeigt, was zu prüfen ist (Strom, Datenkabel, Anschluss).

Danach werden Klipper (dieser Fork), Moonraker und Fluidd installiert, die Displaydatei in Ihrer
Sprache geflasht (etwa 18 Minuten) und Drucker, Dienste und Displayverbindung geprüft. Fluidd ist dann
unter `http://<host>/` erreichbar.

Zum Aktualisieren denselben Befehl erneut ausführen. Auf dem Rechner selbst macht `e3v3se update`
dasselbe, `e3v3se check` führt die Prüfungen aus. Startet Klipper nach einem Update nicht, wird die
vorherige Version wiederhergestellt.

- Debian, Ubuntu, Raspberry Pi OS, Armbian: direkte Installation. Eine vorhandene Klipper-Installation
  (zum Beispiel aus KIAUH) wird auf dieses Repository umgestellt; eine vorhandene `printer.cfg` bleibt
  erhalten.
- Proxmox-VE-Host: ein Debian-Container mit dem USB-Anschluss des Druckers; der Befehl aktualisiert ihn
  beim nächsten Mal.
- Windows: WSL2 mit Debian, der USB-Anschluss des Druckers wird mit usbipd-win weitergereicht. Windows
  verlangt einen Neustart; danach den Befehl erneut ausführen.
- Andere Systeme (andere Linux-Distributionen, macOS, BSD) werden nicht unterstützt. Ein Raspberry Pi
  mit Raspberry Pi OS Lite ist der einfachste Host.

Optionen: `E3V3SE_LANG=de` (Displaysprache), `E3V3SE_SCREEN=skip`, `E3V3SE_FIRMWARE=skip`,
`E3V3SE_NO_PRINTER=1`, zum Beispiel `curl -fsSL 24bit192khz.github.io/e3v3se|E3V3SE_LANG=de bash`.
Skripte: [scripts/e3v3se](scripts/e3v3se).

## Funktionen

- Neu gestaltete Start-, Druck- und Dateivorschauseiten mit Slicer-Vorschaubild, Zeit, Filament und
  Schichtdaten
- Live-Schichtvorschau beim Drucken; eine Objektseite zum Abbrechen einzelner Teile (Exclude Object)
- Menü „Mehr“: Lüfter, Anpassung von Geschwindigkeit, Fluss, Pressure Advance und Rückzug,
  3D-Bettnetz, Zeitraffer, Druckverlauf, Konsole, Systeminformationen
- Englisch plus eine weitere Sprache: Arabisch (von rechts nach links), Chinesisch, Deutsch, Russisch,
  Französisch, Türkisch, Spanisch, Italienisch, Portugiesisch, Japanisch, Koreanisch. Die Sprache wird
  beim ersten Start einmal abgefragt und gespeichert
- Startbildschirm im selben Stil statt der blauen Welle von Creality
- Seiten aus im Display gespeicherten Bildern, getaktet durch die Antworten des Displays: keine
  unvollständigen oder flackernden Seiten
- Displayverbindung mit 230400 Baud, bei jedem Start ausgehandelt; erholt sich nach einem Stromausfall
  von selbst
- Funktioniert auch mit Crealitys Displaydatei und der Original-Mainboard-Firmware, dann langsamer

## Mainboard-Firmware

Download auf der [Release-Seite](https://github.com/24bit192kHz/ender3-v3-se-klipper-with-display/releases).
Die Mainboard-Version steht in der Originalfirmware unter `Control > Info > Hardware version` oder auf
dem Aufkleber des Mainboards.

| Mainboard | MCU | Datei | Ort auf der SD-Karte |
| --- | --- | --- | --- |
| CR4NS200320C13 | STM32F103, 28-KiB-Bootloader | `klipper-c13.bin` | Hauptverzeichnis |
| CR4NS200320C14 | STM32F401, 64-KiB-Bootloader | `klipper-c14.bin` | Ordner `STM32F4_UPDATE` |

Die Datei auf einen Namen umbenennen, den das Mainboard noch nicht geflasht hat (zum Beispiel
`fw-20261202.bin`), auf eine FAT32-microSD-Karte kopieren, die Karte einstecken und den Drucker
einschalten. Das Flashen dauert etwa eine Minute.

Über USB (C13), mit einer FAT32-microSD-Karte im Drucker:

```sh
sudo systemctl stop klipper
~/klipper/scripts/flash-sdcard.sh -f klipper-c13.bin /dev/serial/by-id/usb-1a86_USB_Serial-if00-port0 creality-ender3-v3-se-c13
```

Danach den Drucker aus- und wieder einschalten und `sudo systemctl start klipper` ausführen.

Diese Firmware vergrößert den Puffer der Displaybrücke von 192 auf 255 Byte und meldet die Größe an
Klipper, das dann mit voller Displaygeschwindigkeit arbeitet. Selbst bauen mit `make menuconfig` und
`test/configs/displayv3se.config` (C13) oder `test/configs/displayv3se-c14.config` (C14).

## Displaydatei

Die neuen Seiten brauchen eine Displaydatei aus dem Release, eine pro Zweitsprache: `tjc-ar.tft`,
`tjc-zh.tft`, `tjc-de.tft`, `tjc-ru.tft`, `tjc-fr.tft`, `tjc-tr.tft`, `tjc-es.tft`, `tjc-it.tft`,
`tjc-pt.tft`, `tjc-ja.tft`, `tjc-ko.tft`. Jede enthält Englisch, diese Sprache und Crealitys eigene
Beschriftungen dafür. Aus Klipper flashen, während der Drucker nicht druckt (etwa 18 Minuten):

```
DISPLAY_FLASH FILE=~/printer_data/config/tjc-de.tft
```

oder als `TJC_SET/tjc.tft` auf eine microSD-Karte im Kartenschacht des Displays kopieren. Danach
`custom_tft: True` und `custom_tft_language` setzen. Crealitys offizielle Displaydatei stellt das
Originalaussehen wieder her. Die Datei selbst bauen: siehe [scripts/e3v3se_tft](scripts/e3v3se_tft).

## Konfiguration

```ini
[e3v3se_display]
custom_tft: True
custom_tft_language: german

[save_variables]
filename: ~/printer_data/config/variables.cfg
```

| Option | Standard | Beschreibung |
| --- | --- | --- |
| `custom_tft` | `False` | Die in der eigenen Displaydatei gespeicherten Seiten verwenden |
| `custom_tft_language` | `arabic` | Zweite Sprache der geflashten Displaydatei: arabic, chinese, german, russian, french, turkish, spanish, italian, portuguese, japanese, korean |
| `fast_baud` | `230400` mit dieser Firmware | Geschwindigkeit der Displayverbindung; `0` bleibt bei 115200 |
| `bridge_query_time` | `0.005` | Wie oft das Mainboard Antworten des Displays weiterleitet, in Sekunden |
| `bridge_buffer` | vom Mainboard gelesen | Nur für 255-Byte-Builds, die die Größe nicht melden |
| `language` | `english` | Sprache von Crealitys Displaydatei (ohne `custom_tft`) |
| `logging` | `False` | Ausführliches Protokoll der Displayverbindung |

`[save_variables]` speichert die gewählte Sprache und die Verbindungsgeschwindigkeit. Menü-Makros:
Abschnitte `[e3v3se_display MACRO1]` mit `label`, `gcode` und optional `icon`; sie erscheinen unter
`Sonstiges` und `Mehr > Makros`.

Befehle: `DISPLAY_LANGUAGE LANG=en|<Sprachcode>|ask`, `DISPLAY_FLASH FILE=`,
`DISPLAY_SHOW PAGE=` (eine Seite ohne Tastendruck zeichnen), `DISPLAY_TX` (Verbindungsstatistik),
`DISPLAY_REDRAW`.

Druckmakros (`e3v3se-macros.cfg`, vom Installer hinzugefügt). Start-G-Code im Slicer:

```
PRINT_START BED=[bed_temperature_initial_layer_single] EXTRUDER=[nozzle_temperature_initial_layer]
```

End-G-Code: `PRINT_END`. `PRINT_START` misst den Z-Offset mit dem PRTouch-Sensor wie Creality's Firmware (`variable_auto_z_offset: 0` schaltet das ab), referenziert, heizt, tastet ein Bettnetz des Druckbereichs ab und zieht daneben eine Reinigungslinie; im Slicer die Objektbeschriftung (Label objects) einschalten. Dazu `LOAD_FILAMENT`, `UNLOAD_FILAMENT`, `M600`, `PID_EXTRUDER`, `PID_BED`; `PAUSE`, `RESUME` und `CANCEL_PRINT` kommen aus den Client-Makros von Fluidd.

## Leistung

Medianzeit von der Anfrage bis zur fertig gezeichneten Seite, am Display gemessen (C13-Mainboard,
diese Firmware, 230400 Baud, eigene Displaydatei):

| Seite | Zeit |
| --- | --- |
| Objekte | 61 ms |
| System | 72 ms |
| Start | 75 ms |
| Mehr | 82 ms |
| Druck, Dateivorschau | 91-93 ms |
| Makros | 129 ms |
| Verlauf | 154 ms |
| Bettnetz (3D) | 169 ms |

Mit Original-Mainboard-Firmware und Crealitys Displaydatei dauern Seiten 0,2-0,7 s. Während des
Drucks ist der Displayverkehr auf 40 Byte pro 10 ms begrenzt, damit er Bewegungsbefehle nicht stört.

## Was getestet wurde

| Teil | Stand |
| --- | --- |
| Displaytreiber, Displaydatei, 230400-Verbindung, Erholung nach Stromausfall | An einem Drucker mit C13-Mainboard und der Release-Firmware |
| `klipper-c13.bin` | v2026.12.3 (Klipper v0.14.0) vom Installer über USB installiert, einmal aus- und eingeschaltet; der Treiber liest die Puffergröße vom Mainboard |
| Aktualisierung der Displaydatei (`DISPLAY_FLASH`) | Bei 230400 Baud geflasht; arabische und russische Datei am Display geprüft |
| Original-Firmware | Derselbe Drucker mit per Software abgeschaltetem großen Puffer |
| `klipper-c14.bin` | Aus diesem Quellcode gebaut und offline geprüft; noch nicht auf ein C14-Mainboard geflasht |
| Installer, Druckererkennung | Klipper und originale Marlin-Firmware werden über USB unterschieden; C13 erkannt; ein belegter Port oder ein Drucker, der nicht antwortet, ergibt einen klaren Hinweis |
| Installer, Proxmox | Frischer Debian-13-Container: Klipper, Moonraker, Fluidd, Bildschirmdatei, Prüfungen; erneutes Ausführen der Zeile aktualisierte denselben Container |
| Installer, Firmware-Update | Alte Klipper-Firmware auf einem C13 über USB ersetzt (ohne Karte herauszunehmen), nach Aus- und Einschalten; bei originaler Marlin zeigt der Installer die Schritte mit der microSD-Karte |
| Druckmakros, PRTouch-Z-Offset | Z-Offset am Drucker mit PRTouch gemessen (zwei Messungen 0,01 mm auseinander); die Makros liefen im Offline-Testmodus von Klipper (Start, Reinigungslinie, Filamentwechsel, Ende); noch kein echter Druck damit |
| Installer, bestehende Installationen | Eine jpcurti-Installation mit von Hand kopierten Dateien auf diesen Fork umgestellt und eine Installation des vorigen Installers aktualisiert; eigene Makros und printer.cfg blieben erhalten |
| Installer, Linux-Rechner | Frische Container mit Debian 12 und 13, Ubuntu 22.04 und 24.04 (als root und als normaler Benutzer); erneutes Ausführen der Zeile hat sie aktualisiert |
| Installer, Windows | Windows 11 24H2 und tiny11 (Neuinstallationen ohne Drucker) mit der ersten Version des Windows-Installers; Windows 10 vor Build 19044.2311 wird zum Update aufgefordert. Die aktuelle Version wurde unter Windows noch nicht erneut getestet |
| Andere Systeme | Fedora, Arch und Alpine brechen mit „nicht unterstützt“ ab, bevor etwas heruntergeladen wird |

Rückmeldungen sind in den Issues willkommen.

## Entwicklung

- Offline-Tests gegen ein Pixelmodell des Displays: `test/e3v3se_display/run_all.sh`
- Displaydatei-Builder und Übersetzungen: [scripts/e3v3se_tft](scripts/e3v3se_tft)
- Demo-GIFs und Website: [scripts/e3v3se_site](scripts/e3v3se_site)
- Displaytreiber: `klippy/extras/e3v3se_display.py`, `TJC3224.py`, `fl_more.py`, `rd_job.py`, `rd_layers.py`
- Hinweise für Mitwirkende und Coding-Agenten: [AGENTS.md](AGENTS.md)

## Danksagung und Lizenz

Basiert auf [Klipper](https://www.klipper3d.org/), [jpcurtis Displayunterstützung](https://github.com/jpcurti/ender3-v3-se-klipper-with-display),
der seriellen Brücke von E4ST2W3ST und [0xD34Ds Druckerkonfiguration](https://github.com/0xD34D/ender3-v3-se-klipper-config).
GPLv3, siehe [COPYING](COPYING). Der Displaydatei-Builder nutzt den TJC-Formatcode von naedioba, Clark
Scheff und Max Zuidberg (GPLv3) und die Schriften IBM Plex Sans (SIL Open Font License 1.1; die
chinesischen, japanischen und koreanischen Teilmengen heißen, wie die Lizenz verlangt, E3V3SE Sans).
Die eigene Displaydatei enthält Crealitys Displayprogramm und Schriften unverändert. Übersetzungen sind
als Pull Requests willkommen.
