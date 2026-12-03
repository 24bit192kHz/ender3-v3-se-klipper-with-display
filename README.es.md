<!-- markdownlint-disable-next-line MD041 -->
[English](README.md) | [العربية](README.ar.md) | [简体中文](README.zh.md) | [Deutsch](README.de.md) | [Русский](README.ru.md) | [Français](README.fr.md) | [Türkçe](README.tr.md) | **Español** | [Italiano](README.it.md) | [Português](README.pt.md) | [日本語](README.ja.md) | [한국어](README.ko.md)

# Klipper para la Ender 3 V3 SE con la pantalla original

Klipper con soporte completo para la pantalla original de la Creality Ender 3 V3 SE, sin cambios de
hardware. Una interfaz rediseñada en 12 idiomas, un menú de herramientas al estilo de Fluidd y una
conexión con la pantalla rápida y sincronizada.
Fork de [jpcurti/ender3-v3-se-klipper-with-display](https://github.com/jpcurti/ender3-v3-se-klipper-with-display).
Sitio web: [24bit192khz.github.io/ender3-v3-se-klipper-with-display](https://24bit192khz.github.io/ender3-v3-se-klipper-with-display/es/)

![La pantalla durante una impresión, generada a partir de la salida del controlador](e3v3se_docs/images/demo-es.gif)

*Generado a partir de la salida real del controlador con el modelo de pantalla del entorno de pruebas; habrá una grabación con cámara más adelante.*

## Instalación

Linux (Debian, Ubuntu, Raspberry Pi OS, Armbian) y Proxmox:

```sh
curl -fsSL 24bit192khz.github.io/e3v3se|bash
```

¿No hay `curl` (Debian o Ubuntu mínimo)? Instálalo primero: `sudo apt install curl`.

Windows 10/11 (PowerShell como administrador):

```powershell
irm 24bit192khz.github.io/e3v3se/w|iex
```

El comando busca la impresora en el USB y comprueba qué ejecuta:

- Klipper en una placa C13: el firmware de la placa se actualiza por USB (se escribe en la tarjeta
  microSD de la impresora y después se apaga y enciende una vez).
- Firmware de Creality, o una placa C14: se prepara el archivo de firmware y se muestran los pasos con
  la tarjeta microSD; la instalación continúa cuando la placa responde con Klipper.
- Nada en el USB: indica qué revisar (alimentación, cable de datos, puerto).

Después instala Klipper (este fork), Moonraker y Fluidd, graba el archivo de pantalla en tu idioma
(unos 18 minutos) y comprueba la impresora, los servicios y la conexión con la pantalla. Después,
Fluidd está en `http://<host>/`.

Para actualizar, ejecuta el mismo comando de nuevo. En el propio equipo, `e3v3se update` hace lo mismo
y `e3v3se check` ejecuta las comprobaciones. Si Klipper no arranca después de una actualización, se
restaura la versión anterior.

- Debian, Ubuntu, Raspberry Pi OS, Armbian: instalación directa. Una instalación de Klipper existente
  (por ejemplo, de KIAUH) se cambia a este repositorio; el `printer.cfg` existente se conserva.
- Servidor Proxmox VE: un contenedor Debian con el puerto USB de la impresora; el comando lo actualiza
  la próxima vez.
- Windows: WSL2 con Debian; usbipd-win redirige el puerto USB de la impresora. Windows pide un
  reinicio; después ejecuta el comando otra vez.
- Otros sistemas (otras distribuciones de Linux, macOS, BSD) no son compatibles. Una Raspberry Pi con
  Raspberry Pi OS Lite es el equipo más sencillo.

Opciones: `E3V3SE_LANG=es` (idioma de la pantalla), `E3V3SE_SCREEN=skip`, `E3V3SE_FIRMWARE=skip`,
`E3V3SE_NO_PRINTER=1`, por ejemplo `curl -fsSL 24bit192khz.github.io/e3v3se|E3V3SE_LANG=es bash`.
Scripts: [scripts/e3v3se](scripts/e3v3se).

## Funciones

- Páginas de inicio, impresión y vista previa de archivo rediseñadas, con la miniatura del laminador,
  el tiempo, el filamento y los datos de capa
- Vista previa de la capa actual durante la impresión; una página de objetos para cancelar piezas
  individuales (exclude object)
- Menú «Más»: ventiladores, ajuste de velocidad, flujo, pressure advance y retracción, malla 3D de la
  cama, timelapse, historial de impresión, consola, información del sistema
- Inglés más uno de estos idiomas: árabe (de derecha a izquierda), chino, alemán, ruso, francés, turco,
  español, italiano, portugués, japonés, coreano. El idioma se pregunta una vez en el primer arranque y
  se recuerda
- Pantalla de arranque con el mismo estilo en lugar de la ola azul de Creality
- Páginas dibujadas con imágenes guardadas en la pantalla y sincronizadas con sus propias respuestas:
  sin páginas incompletas ni parpadeos
- Conexión con la pantalla a 230400 baudios, negociada en cada arranque; se recupera sola tras un corte
  de luz
- También funciona con el archivo de pantalla de Creality y el firmware original de la placa, pero más
  despacio

## Firmware de la placa

Descárgalo de la [página de versiones](https://github.com/24bit192kHz/ender3-v3-se-klipper-with-display/releases).
La versión de la placa aparece en el firmware original en `Control > Info > Hardware version` o en la
etiqueta de la placa base.

| Placa | MCU | Archivo | Ubicación en la tarjeta SD |
| --- | --- | --- | --- |
| CR4NS200320C13 | STM32F103, cargador de arranque de 28 KiB | `klipper-c13.bin` | raíz de la tarjeta |
| CR4NS200320C14 | STM32F401, cargador de arranque de 64 KiB | `klipper-c14.bin` | carpeta `STM32F4_UPDATE` |

Cambia el nombre del archivo por uno que la placa no haya grabado antes (por ejemplo,
`fw-20261202.bin`), cópialo a una tarjeta microSD en FAT32, insértala y enciende la impresora. La
grabación tarda alrededor de un minuto.

Por USB (C13), con una tarjeta microSD en FAT32 dentro de la impresora:

```sh
sudo systemctl stop klipper
~/klipper/scripts/flash-sdcard.sh -f klipper-c13.bin /dev/serial/by-id/usb-1a86_USB_Serial-if00-port0 creality-ender3-v3-se-c13
```

Luego apaga y enciende la impresora y ejecuta `sudo systemctl start klipper`.

Este firmware amplía el búfer del puente de la pantalla de 192 a 255 bytes y comunica su tamaño a
Klipper, que entonces usa la pantalla a toda velocidad. Para compilarlo tú mismo: `make menuconfig` con
`test/configs/displayv3se.config` (C13) o `test/configs/displayv3se-c14.config` (C14).

## Archivo de pantalla

Las páginas rediseñadas necesitan un archivo de pantalla de la versión, uno por cada segundo idioma:
`tjc-ar.tft`, `tjc-zh.tft`, `tjc-de.tft`, `tjc-ru.tft`, `tjc-fr.tft`, `tjc-tr.tft`, `tjc-es.tft`,
`tjc-it.tft`, `tjc-pt.tft`, `tjc-ja.tft`, `tjc-ko.tft`. Cada uno contiene el inglés, ese idioma y las
etiquetas propias de Creality para él. Grábalo desde Klipper con la impresora en reposo (unos 18
minutos):

```
DISPLAY_FLASH FILE=~/printer_data/config/tjc-es.tft
```

o cópialo como `TJC_SET/tjc.tft` en una tarjeta microSD en la ranura de la pantalla. Después configura
`custom_tft: True` y `custom_tft_language`. El archivo de pantalla oficial de Creality devuelve el
aspecto original. Para generar el archivo tú mismo, consulta [scripts/e3v3se_tft](scripts/e3v3se_tft).

## Configuración

```ini
[e3v3se_display]
custom_tft: True
custom_tft_language: spanish

[save_variables]
filename: ~/printer_data/config/variables.cfg
```

| Opción | Predeterminado | Descripción |
| --- | --- | --- |
| `custom_tft` | `False` | Usar las páginas guardadas en el archivo de pantalla personalizado |
| `custom_tft_language` | `arabic` | Segundo idioma del archivo de pantalla grabado: arabic, chinese, german, russian, french, turkish, spanish, italian, portuguese, japanese, korean |
| `fast_baud` | `230400` con este firmware | Velocidad de la conexión con la pantalla; `0` mantiene 115200 |
| `bridge_query_time` | `0.005` | Cada cuánto reenvía la placa las respuestas de la pantalla, en segundos |
| `bridge_buffer` | se lee de la placa | Solo para compilaciones de 255 bytes que no comunican el tamaño |
| `language` | `english` | Idioma del archivo de pantalla de Creality (sin `custom_tft`) |
| `logging` | `False` | Registro detallado de la conexión con la pantalla |

`[save_variables]` guarda el idioma elegido y la velocidad de conexión. Macros de menú: secciones
`[e3v3se_display MACRO1]` con `label`, `gcode` e `icon` opcional; aparecen en `Varios` y
`Más > Macros`.

Comandos: `DISPLAY_LANGUAGE LANG=en|<código de idioma>|ask`, `DISPLAY_FLASH FILE=`,
`DISPLAY_SHOW PAGE=` (dibuja una página sin pulsar nada), `DISPLAY_TX` (estadísticas de la conexión),
`DISPLAY_REDRAW`.

Macros de impresión (`e3v3se-macros.cfg`, las añade el instalador). G-code de inicio en el laminador:

```
PRINT_START BED=[bed_temperature_initial_layer_single] EXTRUDER=[nozzle_temperature_initial_layer]
```

G-code final: `PRINT_END`. `PRINT_START` mide el desfase Z con el sensor PRTouch como el firmware de Creality (`variable_auto_z_offset: 0` lo desactiva), hace home, calienta, mide la malla de la cama en la zona de impresión y purga al lado; activa el etiquetado de objetos (label objects) en el laminador. También `LOAD_FILAMENT`, `UNLOAD_FILAMENT`, `M600`, `PID_EXTRUDER`, `PID_BED`; `PAUSE`, `RESUME` y `CANCEL_PRINT` vienen de las macros de cliente de Fluidd.

## Rendimiento

Tiempo mediano desde la petición hasta la página dibujada por completo, medido en la pantalla (placa
C13, este firmware, 230400 baudios, archivo de pantalla personalizado):

| Página | Tiempo |
| --- | --- |
| Objetos | 61 ms |
| Sistema | 72 ms |
| Inicio | 75 ms |
| Más | 82 ms |
| Impresión, vista previa de archivo | 91-93 ms |
| Macros | 129 ms |
| Historial | 154 ms |
| Malla de la cama (3D) | 169 ms |

Con el firmware original de la placa y el archivo de pantalla de Creality, las páginas tardan
0,2-0,7 s. Durante la impresión, el tráfico hacia la pantalla se limita a 40 bytes cada 10 ms para no
interferir con las órdenes de movimiento.

## Qué se ha probado

| Parte | Estado |
| --- | --- |
| Controlador de pantalla, archivo de pantalla, conexión a 230400, recuperación tras un corte de luz | En una impresora con placa C13 y el firmware de la versión |
| `klipper-c13.bin` | v2026.12.3 (Klipper v0.14.0) instalada por USB con el instalador, con un solo apagado y encendido; el controlador lee el tamaño del búfer de la placa |
| Actualización del archivo de pantalla (`DISPLAY_FLASH`) | Grabado con la conexión a 230400; archivos en árabe y ruso comprobados en la pantalla |
| Firmware original | La misma impresora con el búfer grande desactivado por software |
| `klipper-c14.bin` | Compilado desde este código y comprobado sin impresora; aún no grabado en una placa C14 |
| Instalador, detección de la impresora | Klipper y el Marlin de fábrica se distinguen por USB; se reconoce la placa C13; un puerto ocupado o una impresora que no responde da un aviso claro |
| Instalador, Proxmox | Contenedor Debian 13 nuevo: Klipper, Moonraker, Fluidd, archivo de pantalla y comprobaciones; volver a ejecutar la línea actualizó el mismo contenedor |
| Instalador, actualización del firmware | Firmware Klipper antiguo de una C13 sustituido por USB (sin sacar la tarjeta) tras apagar y encender; con el Marlin de fábrica el instalador muestra los pasos con la tarjeta microSD |
| Macros de impresión, desfase Z con PRTouch | Desfase Z medido con PRTouch en la impresora (dos lecturas a 0,01 mm); las macros se ejecutaron en el modo de prueba sin impresora de Klipper (inicio, purga, cambio de filamento, final); aún sin impresión real con ellas |
| Instalador, instalaciones existentes | Una instalación de jpcurti con archivos copiados a mano se pasó a este fork, y se actualizó una instalación del instalador anterior; se conservaron las macros propias y printer.cfg |
| Instalador, equipos Linux | Contenedores nuevos con Debian 12 y 13, Ubuntu 22.04 y 24.04 (como root y como usuario normal); ejecutar la línea de nuevo los actualizó |
| Instalador, Windows | Windows 11 24H2 y tiny11 (instalaciones nuevas sin impresora) con la primera versión del instalador de Windows; a Windows 10 anterior a la compilación 19044.2311 se le pide actualizar. La versión actual aún no se ha vuelto a probar en Windows |
| Otros sistemas | Fedora, Arch y Alpine se detienen con «no compatible» antes de descargar nada |

Los comentarios son bienvenidos en las issues.

## Desarrollo

- Pruebas sin conexión contra un modelo de la pantalla a nivel de píxel: `test/e3v3se_display/run_all.sh`
- Generador del archivo de pantalla y traducciones: [scripts/e3v3se_tft](scripts/e3v3se_tft)
- GIF de demostración y sitio web: [scripts/e3v3se_site](scripts/e3v3se_site)
- Controlador de pantalla: `klippy/extras/e3v3se_display.py`, `TJC3224.py`, `fl_more.py`, `rd_job.py`, `rd_layers.py`
- Notas para colaboradores y agentes de programación: [AGENTS.md](AGENTS.md)

## Créditos y licencia

Basado en [Klipper](https://www.klipper3d.org/), [el soporte de pantalla de jpcurti](https://github.com/jpcurti/ender3-v3-se-klipper-with-display),
el puente serie de E4ST2W3ST y [la configuración de impresora de 0xD34D](https://github.com/0xD34D/ender3-v3-se-klipper-config).
GPLv3, consulta [COPYING](COPYING). El generador del archivo de pantalla usa el código del formato TJC
de naedioba, Clark Scheff y Max Zuidberg (GPLv3) y las fuentes IBM Plex Sans (SIL Open Font License 1.1;
los subconjuntos chino, japonés y coreano se renombran E3V3SE Sans, como exige la licencia). El archivo
de pantalla personalizado contiene el programa y las fuentes de pantalla de Creality sin cambios. Las
traducciones son bienvenidas como pull requests.
