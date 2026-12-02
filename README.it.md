<!-- markdownlint-disable-next-line MD041 -->
[English](README.md) | [العربية](README.ar.md) | [简体中文](README.zh.md) | [Deutsch](README.de.md) | [Русский](README.ru.md) | [Français](README.fr.md) | [Türkçe](README.tr.md) | [Español](README.es.md) | **Italiano** | [Português](README.pt.md) | [日本語](README.ja.md) | [한국어](README.ko.md)

# Klipper per la Ender 3 V3 SE con il display originale

Klipper con supporto completo per il display originale della Creality Ender 3 V3 SE, senza modifiche
all'hardware. Un'interfaccia ridisegnata in 12 lingue, un menu strumenti in stile Fluidd e un
collegamento con il display veloce e cadenzato.
Fork di [jpcurti/ender3-v3-se-klipper-with-display](https://github.com/jpcurti/ender3-v3-se-klipper-with-display).
Sito: [24bit192khz.github.io/ender3-v3-se-klipper-with-display](https://24bit192khz.github.io/ender3-v3-se-klipper-with-display/it/)

![Il display durante una stampa, generato dall'output del driver](e3v3se_docs/images/demo-it.gif)

*Generato dall'output reale del driver con il modello del display del banco di prova; seguirà una registrazione con videocamera.*

## Installazione

Linux, Raspberry Pi, Proxmox:

```sh
curl -fsSL 24bit192khz.github.io/e3v3se|bash
```

Windows 10/11 (PowerShell come amministratore):

```powershell
irm 24bit192khz.github.io/e3v3se/w|iex
```

Il comando installa Klipper (questo fork), Moonraker e Fluidd e aggiunge la configurazione del display.
Fluidd è poi raggiungibile su `http://<host>/`.

- Debian, Ubuntu, Raspberry Pi OS, Armbian: installazione diretta. Un'installazione di Klipper esistente
  (ad esempio da KIAUH) viene spostata su questo repository; il `printer.cfg` esistente viene mantenuto.
- Host Proxmox VE: un nuovo container LXC Debian con la porta USB della stampante.
- Altri Linux (Arch, Fedora, openSUSE, Alpine, Rocky): Docker Compose.
- Windows: WSL2 con Debian; usbipd-win inoltra la porta USB della stampante. Windows chiede un riavvio;
  dopo il riavvio esegui di nuovo lo stesso comando.
- macOS e i BSD non possono eseguire il software host di Klipper; usa un Raspberry Pi o un altro
  computer Linux.

Con `E3V3SE_METHOD=native|docker|lxc` si sceglie il metodo. Script:
[scripts/e3v3se](scripts/e3v3se), [docker/e3v3se](docker/e3v3se).

## Funzionalità

- Pagine home, stampa e anteprima del file ridisegnate, con miniatura dello slicer, tempo, filamento e
  dati sugli strati
- Anteprima dello strato in corso durante la stampa; una pagina oggetti per annullare singoli pezzi
  (exclude object)
- Menu «Altro»: ventole, regolazione di velocità, flusso, pressure advance e retrazione, mesh 3D del
  piano, timelapse, cronologia di stampa, console, informazioni di sistema
- Inglese più una lingua a scelta: arabo (da destra a sinistra), cinese, tedesco, russo, francese,
  turco, spagnolo, italiano, portoghese, giapponese, coreano. La lingua viene chiesta una sola volta al
  primo avvio e poi ricordata
- Schermata di avvio nello stesso stile al posto dell'onda blu di Creality
- Pagine disegnate con immagini salvate nel display e cadenzate dalle risposte del display stesso:
  nessuna pagina incompleta o tremolante
- Collegamento con il display a 230400 baud, negoziato a ogni avvio; si ripristina da solo dopo
  un'interruzione di corrente
- Funziona anche con il file del display di Creality e il firmware originale della scheda, ma più
  lentamente

## Firmware della scheda

Scaricalo dalla [pagina delle release](https://github.com/24bit192kHz/ender3-v3-se-klipper-with-display/releases).
La versione della scheda si trova nel firmware originale in `Control > Info > Hardware version` o
sull'etichetta della scheda madre.

| Scheda | MCU | File | Posizione sulla scheda SD |
| --- | --- | --- | --- |
| CR4NS200320C13 | STM32F103, bootloader da 28 KiB | `klipper-c13.bin` | radice della scheda |
| CR4NS200320C14 | STM32F401, bootloader da 64 KiB | `klipper-c14.bin` | cartella `STM32F4_UPDATE` |

Rinomina il file con un nome che la scheda non ha mai flashato (ad esempio `fw-20261202.bin`), copialo
su una scheda microSD in FAT32, inserisci la scheda e accendi la stampante. Il flash richiede circa un
minuto.

Via USB (C13), con una scheda microSD in FAT32 lasciata nella stampante:

```sh
sudo systemctl stop klipper
~/klipper/scripts/flash-sdcard.sh -f klipper-c13.bin /dev/serial/by-id/usb-1a86_USB_Serial-if00-port0 creality-ender3-v3-se-c13
```

Poi spegni e riaccendi la stampante ed esegui `sudo systemctl start klipper`.

Questo firmware porta il buffer del ponte del display da 192 a 255 byte e ne comunica la dimensione a
Klipper, che quindi usa il display alla massima velocità. Per compilarlo da te: `make menuconfig` con
`test/configs/displayv3se.config` (C13) o `test/configs/displayv3se-c14.config` (C14).

## File del display

Le pagine ridisegnate richiedono un file del display della release, uno per ogni seconda lingua:
`tjc-ar.tft`, `tjc-zh.tft`, `tjc-de.tft`, `tjc-ru.tft`, `tjc-fr.tft`, `tjc-tr.tft`, `tjc-es.tft`,
`tjc-it.tft`, `tjc-pt.tft`, `tjc-ja.tft`, `tjc-ko.tft`. Ognuno contiene l'inglese, quella lingua e le
etichette proprie di Creality per essa. Flashalo da Klipper con la stampante inattiva (circa 18 minuti):

```
DISPLAY_FLASH FILE=~/printer_data/config/tjc-it.tft
```

oppure copialo come `TJC_SET/tjc.tft` su una scheda microSD nello slot del display. Poi imposta
`custom_tft: True` e `custom_tft_language`. Il file del display ufficiale di Creality ripristina
l'aspetto originale. Per creare il file da te, vedi [scripts/e3v3se_tft](scripts/e3v3se_tft).

## Configurazione

```ini
[e3v3se_display]
custom_tft: True
custom_tft_language: italian

[save_variables]
filename: ~/printer_data/config/variables.cfg
```

| Opzione | Predefinito | Descrizione |
| --- | --- | --- |
| `custom_tft` | `False` | Usa le pagine salvate nel file del display personalizzato |
| `custom_tft_language` | `arabic` | Seconda lingua del file del display flashato: arabic, chinese, german, russian, french, turkish, spanish, italian, portuguese, japanese, korean |
| `fast_baud` | `230400` con questo firmware | Velocità del collegamento con il display; `0` resta a 115200 |
| `bridge_query_time` | `0.005` | Ogni quanto la scheda inoltra le risposte del display, in secondi |
| `bridge_buffer` | letto dalla scheda | Solo per build da 255 byte che non comunicano la dimensione |
| `language` | `english` | Lingua del file del display di Creality (senza `custom_tft`) |
| `logging` | `False` | Registro dettagliato del collegamento con il display |

`[save_variables]` memorizza la lingua scelta e la velocità del collegamento. Macro di menu: sezioni
`[e3v3se_display MACRO1]` con `label`, `gcode` e `icon` facoltativo; compaiono in `Varie` e
`Altro > Macro`.

Comandi: `DISPLAY_LANGUAGE LANG=en|<codice lingua>|ask`, `DISPLAY_FLASH FILE=`,
`DISPLAY_SHOW PAGE=` (disegna una pagina senza premere tasti), `DISPLAY_TX` (statistiche del
collegamento), `DISPLAY_REDRAW`.

## Prestazioni

Tempo mediano dalla richiesta alla pagina completamente disegnata, misurato sul display (scheda C13,
questo firmware, 230400 baud, file del display personalizzato):

| Pagina | Tempo |
| --- | --- |
| Oggetti | 61 ms |
| Sistema | 72 ms |
| Home | 75 ms |
| Altro | 82 ms |
| Stampa, anteprima del file | 91-93 ms |
| Macro | 129 ms |
| Cronologia | 154 ms |
| Mesh del piano (3D) | 169 ms |

Con il firmware originale della scheda e il file del display di Creality le pagine richiedono
0,2-0,7 s. Durante la stampa il traffico verso il display è limitato a 40 byte ogni 10 ms per non
interferire con i comandi di movimento.

## Cosa è stato testato

| Parte | Stato |
| --- | --- |
| Driver del display, file del display, collegamento a 230400, ripristino dopo un'interruzione di corrente | Su una stampante con scheda C13 e il firmware della release |
| `klipper-c13.bin` | Flashato via USB; il driver legge dalla scheda la dimensione del buffer |
| Aggiornamento del file del display (`DISPLAY_FLASH`) | Flashato con il collegamento a 230400; file arabo e russo verificati sul display |
| Firmware originale | Stessa stampante con il buffer grande disattivato via software |
| `klipper-c14.bin` | Compilato da questi sorgenti; non ancora flashato |
| Installer, Linux | Container nuovi senza stampante: Debian 13 (LXC Proxmox), Ubuntu 24.04, Fedora 44, openSUSE 16, Arch, Alpine 3.24, Rocky 10; un'installazione esistente del progetto originale è stata spostata |
| Installer, Windows | Windows 11 24H2 e tiny11, installazioni nuove senza stampante; a Windows 10 precedente alla build 19044.2311 viene chiesto di aggiornarsi |
| Installer, BSD | FreeBSD 15.1 si ferma con un messaggio chiaro |

Le segnalazioni sono benvenute nelle issue.

## Sviluppo

- Test offline su un modello del display a livello di pixel: `test/e3v3se_display/run_all.sh`
- Generatore del file del display e traduzioni: [scripts/e3v3se_tft](scripts/e3v3se_tft)
- GIF dimostrative e sito: [scripts/e3v3se_site](scripts/e3v3se_site)
- Driver del display: `klippy/extras/e3v3se_display.py`, `TJC3224.py`, `fl_more.py`, `rd_job.py`, `rd_layers.py`
- Note per collaboratori e agenti di programmazione: [AGENTS.md](AGENTS.md)

## Riconoscimenti e licenza

Basato su [Klipper](https://www.klipper3d.org/), [il supporto display di jpcurti](https://github.com/jpcurti/ender3-v3-se-klipper-with-display),
il ponte seriale di E4ST2W3ST e [la configurazione della stampante di 0xD34D](https://github.com/0xD34D/ender3-v3-se-klipper-config).
GPLv3, vedi [COPYING](COPYING). Il generatore del file del display usa il codice del formato TJC di
naedioba, Clark Scheff e Max Zuidberg (GPLv3) e i font IBM Plex Sans (SIL Open Font License 1.1; i
sottoinsiemi cinese, giapponese e coreano sono rinominati E3V3SE Sans come richiesto dalla licenza). Il
file del display personalizzato contiene il programma e i font del display di Creality senza modifiche.
Le traduzioni sono benvenute come pull request.
