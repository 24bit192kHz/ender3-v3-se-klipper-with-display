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

Linux (Debian, Ubuntu, Raspberry Pi OS, Armbian) e Proxmox:

```sh
curl -fsSL 24bit192khz.github.io/e3v3se|bash
```

Manca `curl` (Debian o Ubuntu minimale)? Installalo prima: `sudo apt install curl`.

Windows 10/11 (PowerShell come amministratore):

```powershell
irm 24bit192khz.github.io/e3v3se/w|iex
```

Il comando trova la stampante sull'USB e verifica cosa esegue:

- Klipper su una scheda C13: il firmware della scheda viene aggiornato via USB (scritto sulla scheda
  microSD nella stampante, poi un ciclo di spegnimento e accensione).
- Firmware Creality, o scheda C14: il file del firmware viene preparato e vengono mostrati i passaggi
  con la scheda microSD; l'installazione prosegue quando la scheda risponde con Klipper.
- Niente sull'USB: indica cosa controllare (alimentazione, cavo dati, porta).

Poi installa Klipper (questo fork), Moonraker e Fluidd, flasha il file del display nella tua lingua
(circa 18 minuti) e controlla stampante, servizi e collegamento con il display. Fluidd è poi
raggiungibile su `http://<host>/`.

Per aggiornare, esegui di nuovo lo stesso comando. Sulla macchina stessa `e3v3se update` fa lo stesso e
`e3v3se check` esegue i controlli. Se Klipper non si avvia dopo un aggiornamento, viene ripristinata la
versione precedente.

- Debian, Ubuntu, Raspberry Pi OS, Armbian: installazione diretta. Un'installazione di Klipper esistente
  (ad esempio da KIAUH) viene spostata su questo repository; il `printer.cfg` esistente viene mantenuto.
- Host Proxmox VE: un container Debian con la porta USB della stampante; il comando lo aggiorna la volta
  successiva.
- Windows: WSL2 con Debian; usbipd-win inoltra la porta USB della stampante. Windows chiede un riavvio;
  dopo il riavvio esegui di nuovo il comando.
- Gli altri sistemi (altre distribuzioni Linux, macOS, BSD) non sono supportati. Un Raspberry Pi con
  Raspberry Pi OS Lite è la soluzione più semplice.

Opzioni: `E3V3SE_LANG=it` (lingua del display), `E3V3SE_SCREEN=skip`, `E3V3SE_FIRMWARE=skip`,
`E3V3SE_NO_PRINTER=1`, ad esempio `curl -fsSL 24bit192khz.github.io/e3v3se|E3V3SE_LANG=it bash`.
Script: [scripts/e3v3se](scripts/e3v3se).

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

Macro di stampa (`e3v3se-macros.cfg`, aggiunte dall'installer). G-code iniziale nello slicer:

```
PRINT_START BED=[bed_temperature_initial_layer_single] EXTRUDER=[nozzle_temperature_initial_layer]
```

G-code finale: `PRINT_END`. `PRINT_START` misura l'offset Z con il sensore PRTouch come il firmware Creality (`variable_auto_z_offset: 0` lo disattiva), fa l'homing, scalda, rileva la mesh del piano nell'area di stampa e spurga accanto; attiva l'etichettatura degli oggetti (label objects) nello slicer. Anche `LOAD_FILAMENT`, `UNLOAD_FILAMENT`, `M600`, `PID_EXTRUDER`, `PID_BED`; `PAUSE`, `RESUME` e `CANCEL_PRINT` vengono dalle macro client di Fluidd.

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
| `klipper-c13.bin` | v2026.12.3 (Klipper v0.14.0) installata via USB dall'installer, con un solo spegnimento e riaccensione; il driver legge la dimensione del buffer dalla scheda |
| Aggiornamento del file del display (`DISPLAY_FLASH`) | Flashato con il collegamento a 230400; file arabo e russo verificati sul display |
| Firmware originale | Stessa stampante con il buffer grande disattivato via software |
| `klipper-c14.bin` | Compilato da questo sorgente e verificato senza stampante; non ancora scritto su una scheda C14 |
| Installer, rilevamento della stampante | Klipper e il Marlin di fabbrica distinti via USB; scheda C13 riconosciuta; una porta occupata o una stampante che non risponde dà un avviso chiaro |
| Installer, Proxmox | Container Debian 13 nuovo: Klipper, Moonraker, Fluidd, file dello schermo, controlli; rieseguire la riga ha aggiornato lo stesso container |
| Installer, aggiornamento del firmware | Vecchio firmware Klipper di una C13 sostituito via USB (senza estrarre la scheda) dopo spegnimento e riaccensione; con il Marlin di fabbrica l'installer mostra i passaggi con la microSD |
| Macro di stampa, offset Z con PRTouch | Offset Z misurato con PRTouch sulla stampante (due letture a 0,01 mm di distanza); le macro sono state eseguite nella modalità di test senza stampante di Klipper (inizio, spurgo, cambio filamento, fine); nessuna stampa reale con esse finora |
| Installer, installazioni esistenti | Un'installazione jpcurti con file copiati a mano è passata a questo fork e un'installazione del precedente installer è stata aggiornata; macro proprie e printer.cfg mantenuti |
| Installer, computer Linux | Container nuovi con Debian 12 e 13, Ubuntu 22.04 e 24.04 (come root e come utente normale); rieseguire la riga li ha aggiornati |
| Installer, Windows | Windows 11 24H2 e tiny11 (installazioni nuove senza stampante) con la prima versione dell'installer per Windows; a Windows 10 precedente alla build 19044.2311 viene chiesto di aggiornarsi. La versione attuale non è ancora stata ritestata su Windows |
| Altri sistemi | Fedora, Arch e Alpine si fermano con «non supportato» prima di scaricare qualsiasi cosa |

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
