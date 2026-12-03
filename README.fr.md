<!-- markdownlint-disable-next-line MD041 -->
[English](README.md) | [العربية](README.ar.md) | [简体中文](README.zh.md) | [Deutsch](README.de.md) | [Русский](README.ru.md) | **Français** | [Türkçe](README.tr.md) | [Español](README.es.md) | [Italiano](README.it.md) | [Português](README.pt.md) | [日本語](README.ja.md) | [한국어](README.ko.md)

# Klipper pour l'Ender 3 V3 SE avec l'écran d'origine

Klipper avec une prise en charge complète de l'écran d'origine de la Creality Ender 3 V3 SE, sans
modification matérielle. Une interface repensée en 12 langues, un menu d'outils inspiré de Fluidd et
une liaison avec l'écran rapide et cadencée.
Fork de [jpcurti/ender3-v3-se-klipper-with-display](https://github.com/jpcurti/ender3-v3-se-klipper-with-display).
Site : [24bit192khz.github.io/ender3-v3-se-klipper-with-display](https://24bit192khz.github.io/ender3-v3-se-klipper-with-display/fr/)

![L'écran pendant une impression, rendu à partir de la sortie du pilote](e3v3se_docs/images/demo-fr.gif)

*Rendu à partir de la sortie réelle du pilote par le modèle d'écran du banc de test ; un enregistrement vidéo suivra.*

## Installation

Linux (Debian, Ubuntu, Raspberry Pi OS, Armbian) et Proxmox :

```sh
curl -fsSL 24bit192khz.github.io/e3v3se|bash
```

Pas de `curl` (Debian ou Ubuntu minimal) ? Installez-le d'abord : `sudo apt install curl`.

Windows 10/11 (PowerShell en administrateur) :

```powershell
irm 24bit192khz.github.io/e3v3se/w|iex
```

La commande trouve l'imprimante sur l'USB et vérifie ce qu'elle exécute :

- Klipper sur une carte C13 : le firmware de la carte est mis à jour par USB (écrit sur la carte
  microSD de l'imprimante, puis un arrêt et redémarrage).
- Firmware Creality, ou carte C14 : le fichier du firmware est préparé et les étapes avec la carte
  microSD sont affichées ; l'installation continue dès que la carte répond avec Klipper.
- Rien sur l'USB : la commande indique quoi vérifier (alimentation, câble de données, port).

Elle installe ensuite Klipper (ce fork), Moonraker et Fluidd, flashe le fichier d'écran dans votre
langue (environ 18 minutes) et vérifie l'imprimante, les services et la liaison avec l'écran. Fluidd
est ensuite accessible à `http://<host>/`.

Relancez la même commande pour mettre à jour. Sur la machine elle-même, `e3v3se update` fait la même
chose et `e3v3se check` lance les vérifications. Si Klipper ne démarre pas après une mise à jour, la
version précédente est restaurée.

- Debian, Ubuntu, Raspberry Pi OS, Armbian : installation directe. Une installation existante de Klipper
  (par exemple via KIAUH) est basculée sur ce dépôt ; le `printer.cfg` existant est conservé.
- Hôte Proxmox VE : un conteneur Debian avec le port USB de l'imprimante ; la commande le met à jour la
  fois suivante.
- Windows : WSL2 avec Debian, le port USB de l'imprimante est transmis par usbipd-win. Windows demande un
  redémarrage ; relancez ensuite la commande.
- Les autres systèmes (autres distributions Linux, macOS, BSD) ne sont pas pris en charge. Un Raspberry
  Pi avec Raspberry Pi OS Lite est l'hôte le plus simple.

Options : `E3V3SE_LANG=fr` (langue de l'écran), `E3V3SE_SCREEN=skip`, `E3V3SE_FIRMWARE=skip`,
`E3V3SE_NO_PRINTER=1`, par exemple `curl -fsSL 24bit192khz.github.io/e3v3se|E3V3SE_LANG=fr bash`.
Scripts : [scripts/e3v3se](scripts/e3v3se).

## Fonctionnalités

- Pages d'accueil, d'impression et d'aperçu de fichier repensées, avec la miniature du trancheur, la
  durée, le filament et les données de couche
- Aperçu de la couche en cours pendant l'impression ; une page objets pour annuler des pièces une à une
  (exclude object)
- Menu « Plus » : ventilateurs, réglage de la vitesse, du débit, du pressure advance et de la
  rétraction, maillage 3D du plateau, timelapse, historique d'impression, console, informations système
- L'anglais plus une langue au choix : arabe (de droite à gauche), chinois, allemand, russe, français,
  turc, espagnol, italien, portugais, japonais, coréen. La langue est demandée une seule fois au premier
  démarrage puis mémorisée
- Écran de démarrage dans le même style au lieu de la vague bleue de Creality
- Pages dessinées à partir d'images stockées dans l'écran, au rythme des réponses de l'écran : aucune
  page incomplète ou qui clignote
- Liaison avec l'écran à 230400 bauds, négociée à chaque démarrage ; reprise automatique après une
  coupure de courant
- Fonctionne aussi avec le fichier d'écran de Creality et le firmware de carte d'origine, plus lentement

## Firmware de la carte

À télécharger sur la [page des releases](https://github.com/24bit192kHz/ender3-v3-se-klipper-with-display/releases).
La version de la carte figure dans le firmware d'origine sous `Control > Info > Hardware version` ou sur
l'étiquette de la carte mère.

| Carte | MCU | Fichier | Emplacement sur la carte SD |
| --- | --- | --- | --- |
| CR4NS200320C13 | STM32F103, bootloader 28 Kio | `klipper-c13.bin` | racine de la carte |
| CR4NS200320C14 | STM32F401, bootloader 64 Kio | `klipper-c14.bin` | dossier `STM32F4_UPDATE` |

Renommez le fichier avec un nom que la carte n'a encore jamais flashé (par exemple `fw-20261202.bin`),
copiez-le sur une carte microSD en FAT32, insérez la carte et allumez l'imprimante. Le flash prend
environ une minute.

Par USB (C13), avec une carte microSD en FAT32 laissée dans l'imprimante :

```sh
sudo systemctl stop klipper
~/klipper/scripts/flash-sdcard.sh -f klipper-c13.bin /dev/serial/by-id/usb-1a86_USB_Serial-if00-port0 creality-ender3-v3-se-c13
```

Éteignez puis rallumez l'imprimante, puis lancez `sudo systemctl start klipper`.

Ce firmware agrandit le tampon du pont de l'écran de 192 à 255 octets et en indique la taille à
Klipper, qui utilise alors l'écran à pleine vitesse. Pour le compiler vous-même : `make menuconfig` avec
`test/configs/displayv3se.config` (C13) ou `test/configs/displayv3se-c14.config` (C14).

## Fichier d'écran

Les pages repensées nécessitent un fichier d'écran de la release, un par seconde langue : `tjc-ar.tft`,
`tjc-zh.tft`, `tjc-de.tft`, `tjc-ru.tft`, `tjc-fr.tft`, `tjc-tr.tft`, `tjc-es.tft`, `tjc-it.tft`,
`tjc-pt.tft`, `tjc-ja.tft`, `tjc-ko.tft`. Chacun contient l'anglais, cette langue et les libellés
propres de Creality pour elle. À flasher depuis Klipper, imprimante au repos (environ 18 minutes) :

```
DISPLAY_FLASH FILE=~/printer_data/config/tjc-fr.tft
```

ou copiez-le en `TJC_SET/tjc.tft` sur une carte microSD dans le lecteur de l'écran. Réglez ensuite
`custom_tft: True` et `custom_tft_language`. Le fichier d'écran officiel de Creality rétablit l'aspect
d'origine. Pour construire le fichier vous-même, voir [scripts/e3v3se_tft](scripts/e3v3se_tft).

## Configuration

```ini
[e3v3se_display]
custom_tft: True
custom_tft_language: french

[save_variables]
filename: ~/printer_data/config/variables.cfg
```

| Option | Défaut | Description |
| --- | --- | --- |
| `custom_tft` | `False` | Utiliser les pages stockées dans le fichier d'écran personnalisé |
| `custom_tft_language` | `arabic` | Seconde langue du fichier d'écran flashé : arabic, chinese, german, russian, french, turkish, spanish, italian, portuguese, japanese, korean |
| `fast_baud` | `230400` avec ce firmware | Vitesse de la liaison avec l'écran ; `0` reste à 115200 |
| `bridge_query_time` | `0.005` | Fréquence à laquelle la carte transmet les réponses de l'écran, en secondes |
| `bridge_buffer` | lu sur la carte | Uniquement pour les builds 255 octets qui n'indiquent pas la taille |
| `language` | `english` | Langue du fichier d'écran de Creality (sans `custom_tft`) |
| `logging` | `False` | Journal détaillé de la liaison avec l'écran |

`[save_variables]` mémorise la langue choisie et la vitesse de la liaison. Macros de menu : sections
`[e3v3se_display MACRO1]` avec `label`, `gcode` et `icon` facultatif ; elles apparaissent dans
`Divers` et `Plus > Macros`.

Commandes : `DISPLAY_LANGUAGE LANG=en|<code de langue>|ask`, `DISPLAY_FLASH FILE=`,
`DISPLAY_SHOW PAGE=` (dessine une page sans appui sur le bouton), `DISPLAY_TX` (statistiques de
liaison), `DISPLAY_REDRAW`.

Macros d'impression (`e3v3se-macros.cfg`, ajoutées par l'installateur). G-code de début dans le trancheur :

```
PRINT_START BED=[bed_temperature_initial_layer_single] EXTRUDER=[nozzle_temperature_initial_layer]
```

G-code de fin : `PRINT_END`. `PRINT_START` mesure le décalage Z avec le capteur PRTouch comme le firmware Creality (`variable_auto_z_offset: 0` le désactive), fait l'origine, chauffe, mesure le maillage du plateau sur la zone d'impression et purge à côté ; activez l'étiquetage des objets (label objects) dans le trancheur. Aussi `LOAD_FILAMENT`, `UNLOAD_FILAMENT`, `M600`, `PID_EXTRUDER`, `PID_BED` ; `PAUSE`, `RESUME` et `CANCEL_PRINT` viennent des macros client de Fluidd.

## Performances

Temps médian entre la demande et la page entièrement dessinée, mesuré sur l'écran (carte C13, ce
firmware, 230400 bauds, fichier d'écran personnalisé) :

| Page | Durée |
| --- | --- |
| Objets | 61 ms |
| Système | 72 ms |
| Accueil | 75 ms |
| Plus | 82 ms |
| Impression, aperçu de fichier | 91-93 ms |
| Macros | 129 ms |
| Historique | 154 ms |
| Maillage du plateau (3D) | 169 ms |

Avec le firmware de carte d'origine et le fichier d'écran de Creality, une page prend 0,2 à 0,7 s.
Pendant l'impression, le trafic vers l'écran est limité à 40 octets par 10 ms pour ne pas gêner les
commandes de mouvement.

## Ce qui a été testé

| Élément | État |
| --- | --- |
| Pilote d'écran, fichier d'écran, liaison à 230400, reprise après coupure | Sur une imprimante avec une carte C13 et le firmware de la release |
| `klipper-c13.bin` | v2026.12.3 (Klipper v0.14.0) installée par USB par l'installateur, un seul redémarrage électrique ; le pilote lit la taille du tampon sur la carte |
| Mise à jour du fichier d'écran (`DISPLAY_FLASH`) | Flashé avec la liaison à 230400 ; fichiers arabe et russe vérifiés sur l'écran |
| Firmware d'origine | Même imprimante avec le grand tampon désactivé par logiciel |
| `klipper-c14.bin` | Compilé depuis ce code et vérifié hors ligne ; pas encore flashé sur une carte C14 |
| Installateur, détection de l'imprimante | Klipper et le Marlin d'origine distingués par USB ; carte C13 reconnue ; un port occupé ou une imprimante qui ne répond pas donne un message clair |
| Installateur, Proxmox | Conteneur Debian 13 neuf : Klipper, Moonraker, Fluidd, fichier d'écran, vérifications ; relancer la ligne a mis à jour le même conteneur |
| Installateur, mise à jour du firmware | Ancien firmware Klipper d'une C13 remplacé par USB (sans retirer la carte) après extinction et rallumage ; avec le Marlin d'origine, l'installateur affiche les étapes avec la carte microSD |
| Macros d'impression, décalage Z par PRTouch | Décalage Z mesuré par PRTouch sur l'imprimante (deux mesures à 0,01 mm l'une de l'autre) ; les macros ont tourné dans le mode de test hors ligne de Klipper (début, purge, changement de filament, fin) ; pas encore d'impression réelle avec elles |
| Installateur, installations existantes | Une installation jpcurti avec des fichiers copiés à la main est passée sur ce fork, et une installation de l'installateur précédent a été mise à jour ; macros et printer.cfg de l'utilisateur conservés |
| Installateur, machines Linux | Conteneurs neufs Debian 12 et 13, Ubuntu 22.04 et 24.04 (en root et en utilisateur normal) ; relancer la ligne les a mis à jour |
| Installateur, Windows | Windows 11 24H2 et tiny11 (installations neuves sans imprimante) avec la première version de l'installateur Windows ; Windows 10 avant le build 19044.2311 est invité à se mettre à jour. La version actuelle n'a pas encore été retestée sous Windows |
| Autres systèmes | Fedora, Arch et Alpine s'arrêtent avec « non pris en charge » avant tout téléchargement |

Les retours sont les bienvenus dans les issues.

## Développement

- Tests hors ligne sur un modèle de l'écran au pixel près : `test/e3v3se_display/run_all.sh`
- Générateur du fichier d'écran et traductions : [scripts/e3v3se_tft](scripts/e3v3se_tft)
- GIF de démonstration et site : [scripts/e3v3se_site](scripts/e3v3se_site)
- Pilote d'écran : `klippy/extras/e3v3se_display.py`, `TJC3224.py`, `fl_more.py`, `rd_job.py`, `rd_layers.py`
- Notes pour les contributeurs et les agents de code : [AGENTS.md](AGENTS.md)

## Remerciements et licence

Basé sur [Klipper](https://www.klipper3d.org/), [la prise en charge de l'écran par jpcurti](https://github.com/jpcurti/ender3-v3-se-klipper-with-display),
le pont série d'E4ST2W3ST et [la configuration d'imprimante de 0xD34D](https://github.com/0xD34D/ender3-v3-se-klipper-config).
GPLv3, voir [COPYING](COPYING). Le générateur du fichier d'écran utilise le code du format TJC de
naedioba, Clark Scheff et Max Zuidberg (GPLv3) et les polices IBM Plex Sans (SIL Open Font License 1.1 ;
les sous-ensembles chinois, japonais et coréen sont renommés E3V3SE Sans comme l'exige la licence). Le
fichier d'écran personnalisé contient le programme et les polices d'écran de Creality sans modification.
Les traductions sont bienvenues sous forme de pull requests.
