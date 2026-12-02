# Troubleshooting

## The installer does not find the printer

Run `e3v3se detect`. It tells what it sees on USB and what to check: printer switched on, the USB-C port on
the printer's left side, a data cable (many charging cables have no data wires), another USB port, or a
program that already uses the port (OctoPrint, another Klipper).

## The printer does not answer after a firmware update

Switch it off and on once more. After the bootloader writes a new firmware the board sometimes needs a
second start.

## The board does not take a .bin from the microSD card

- C13 board: the file goes in the card root; C14 board: in the folder `STM32F4_UPDATE/`.
- The file name must differ from the last one flashed; rename it (for example add the date) and try again.
- The card must be FAT32 with 4 KiB clusters (cards up to 32 GB; format a large card as a smaller partition).
  The update runs only when the printer is switched on, not on a Klipper restart.

## The screen shows wrong or broken pictures

The screen file and the driver must match. Run the install line again (it re-uploads the screen file when it
changed), or set `custom_tft: False` in `[e3v3se_display]` to use the stock screen file layout.

## Something else does not work

Run `e3v3se check`, then [open an issue](https://github.com/24bit192kHz/ender3-v3-se-klipper-with-display/issues)
with its output and `~/printer_data/logs/klippy.log`.
