<!-- markdownlint-disable-next-line MD041 -->
[English](README.md) | [العربية](README.ar.md) | [简体中文](README.zh.md) | [Deutsch](README.de.md) | **Русский** | [Français](README.fr.md) | [Türkçe](README.tr.md) | [Español](README.es.md) | [Italiano](README.it.md) | [Português](README.pt.md) | [日本語](README.ja.md) | [한국어](README.ko.md)

# Klipper для Ender 3 V3 SE со штатным дисплеем

Klipper с полной поддержкой штатного дисплея Creality Ender 3 V3 SE, без изменений в железе.
Переработанный интерфейс на 12 языках, меню инструментов как в Fluidd и быстрая связь с дисплеем
с управлением потоком.
Форк [jpcurti/ender3-v3-se-klipper-with-display](https://github.com/jpcurti/ender3-v3-se-klipper-with-display).
Сайт: [24bit192khz.github.io/ender3-v3-se-klipper-with-display](https://24bit192khz.github.io/ender3-v3-se-klipper-with-display/ru/)

![Дисплей во время печати, отрисованный по выводу драйвера](e3v3se_docs/images/demo-ru.gif)

*Отрисовано по реальному выводу драйвера моделью дисплея из тестового стенда; видео с камеры будет позже.*

## Установка

Linux, Raspberry Pi, Proxmox:

```sh
curl -fsSL 24bit192khz.github.io/e3v3se|bash
```

Windows 10/11 (PowerShell от имени администратора):

```powershell
irm 24bit192khz.github.io/e3v3se/w|iex
```

Команда устанавливает Klipper (этот форк), Moonraker и Fluidd и добавляет настройки дисплея. Затем
Fluidd доступен по адресу `http://<host>/`.

- Debian, Ubuntu, Raspberry Pi OS, Armbian: прямая установка. Уже установленный Klipper (например,
  через KIAUH) переключается на этот репозиторий; существующий `printer.cfg` сохраняется.
- Хост Proxmox VE: новый LXC-контейнер с Debian и USB-портом принтера.
- Другие Linux (Arch, Fedora, openSUSE, Alpine, Rocky): Docker Compose.
- Windows: WSL2 с Debian, USB-порт принтера пробрасывается через usbipd-win. Windows попросит
  перезагрузку; после неё выполните ту же команду ещё раз.
- macOS и BSD не могут запускать хост-часть Klipper; используйте Raspberry Pi или другой компьютер
  с Linux.

Способ установки можно выбрать через `E3V3SE_METHOD=native|docker|lxc`. Скрипты:
[scripts/e3v3se](scripts/e3v3se), [docker/e3v3se](docker/e3v3se).

## Возможности

- Переработанные главная страница, страница печати и предпросмотр файла с миниатюрой из слайсера,
  временем, расходом пластика и данными о слоях
- Просмотр текущего слоя во время печати; страница объектов для отмены отдельных деталей
  (exclude object)
- Меню «Ещё»: вентиляторы, настройка скорости, потока, pressure advance и ретракта, 3D-сетка стола,
  таймлапс, история печати, консоль, сведения о системе
- Английский плюс один язык на выбор: арабский (справа налево), китайский, немецкий, русский,
  французский, турецкий, испанский, итальянский, португальский, японский, корейский. Язык
  спрашивается один раз при первом запуске и запоминается
- Заставка при включении в том же стиле вместо синей волны Creality
- Страницы рисуются из картинок, хранящихся в дисплее, а темп задают ответы самого дисплея: без
  недорисованных и мигающих страниц
- Связь с дисплеем на 230400 бод, согласуется при каждом запуске; после отключения питания
  восстанавливается сама
- Работает и с файлом дисплея Creality и штатной прошивкой платы, но медленнее

## Прошивка платы

Скачайте на [странице релизов](https://github.com/24bit192kHz/ender3-v3-se-klipper-with-display/releases).
Версию платы можно посмотреть в штатной прошивке в `Control > Info > Hardware version` или на наклейке
платы.

| Плата | MCU | Файл | Место на SD-карте |
| --- | --- | --- | --- |
| CR4NS200320C13 | STM32F103, загрузчик 28 КиБ | `klipper-c13.bin` | корень карты |
| CR4NS200320C14 | STM32F401, загрузчик 64 КиБ | `klipper-c14.bin` | папка `STM32F4_UPDATE` |

Переименуйте файл в имя, которое плата ещё не прошивала (например, `fw-20261202.bin`), скопируйте на
microSD-карту с FAT32, вставьте карту и включите принтер. Прошивка занимает около минуты.

Через USB (C13), если в принтере стоит microSD-карта с FAT32:

```sh
sudo systemctl stop klipper
~/klipper/scripts/flash-sdcard.sh -f klipper-c13.bin /dev/serial/by-id/usb-1a86_USB_Serial-if00-port0 creality-ender3-v3-se-c13
```

Затем выключите и включите принтер и выполните `sudo systemctl start klipper`.

Эта прошивка увеличивает буфер моста дисплея с 192 до 255 байт и сообщает его размер Klipper, который
тогда работает с дисплеем на полной скорости. Собрать самостоятельно: `make menuconfig` и
`test/configs/displayv3se.config` (C13) или `test/configs/displayv3se-c14.config` (C14).

## Файл дисплея

Новым страницам нужен файл дисплея из релиза, по одному на каждый дополнительный язык: `tjc-ar.tft`,
`tjc-zh.tft`, `tjc-de.tft`, `tjc-ru.tft`, `tjc-fr.tft`, `tjc-tr.tft`, `tjc-es.tft`, `tjc-it.tft`,
`tjc-pt.tft`, `tjc-ja.tft`, `tjc-ko.tft`. Каждый содержит английский, этот язык и собственные надписи
Creality для него. Прошивается из Klipper, когда принтер не печатает (около 18 минут):

```
DISPLAY_FLASH FILE=~/printer_data/config/tjc-ru.tft
```

или скопируйте его как `TJC_SET/tjc.tft` на microSD-карту в слоте дисплея. Затем задайте
`custom_tft: True` и `custom_tft_language`. Официальный файл дисплея Creality возвращает штатный вид.
Как собрать файл самостоятельно: [scripts/e3v3se_tft](scripts/e3v3se_tft).

## Настройка

```ini
[e3v3se_display]
custom_tft: True
custom_tft_language: russian

[save_variables]
filename: ~/printer_data/config/variables.cfg
```

| Параметр | По умолчанию | Описание |
| --- | --- | --- |
| `custom_tft` | `False` | Использовать страницы, хранящиеся в собственном файле дисплея |
| `custom_tft_language` | `arabic` | Второй язык прошитого файла дисплея: arabic, chinese, german, russian, french, turkish, spanish, italian, portuguese, japanese, korean |
| `fast_baud` | `230400` с этой прошивкой | Скорость связи с дисплеем; `0` оставляет 115200 |
| `bridge_query_time` | `0.005` | Как часто плата передаёт ответы дисплея, в секундах |
| `bridge_buffer` | читается с платы | Только для сборок на 255 байт, которые не сообщают размер |
| `language` | `english` | Язык файла дисплея Creality (без `custom_tft`) |
| `logging` | `False` | Подробный журнал связи с дисплеем |

`[save_variables]` хранит выбранный язык и скорость связи. Макросы меню: секции
`[e3v3se_display MACRO1]` с `label`, `gcode` и необязательным `icon`; они появляются в `Разное`
и `Ещё > Макросы`.

Команды: `DISPLAY_LANGUAGE LANG=en|<код языка>|ask`, `DISPLAY_FLASH FILE=`,
`DISPLAY_SHOW PAGE=` (нарисовать страницу без нажатий), `DISPLAY_TX` (статистика связи),
`DISPLAY_REDRAW`.

## Производительность

Медианное время от запроса до полностью нарисованной страницы, измерено на дисплее (плата C13, эта
прошивка, 230400 бод, собственный файл дисплея):

| Страница | Время |
| --- | --- |
| Объекты | 61 мс |
| Система | 72 мс |
| Главная | 75 мс |
| Ещё | 82 мс |
| Печать, предпросмотр файла | 91-93 мс |
| Макросы | 129 мс |
| История | 154 мс |
| Сетка стола (3D) | 169 мс |

Со штатной прошивкой платы и файлом дисплея Creality страницы рисуются 0,2-0,7 с. Во время печати
трафик дисплея ограничен 40 байтами на 10 мс, чтобы не мешать командам движения.

## Что проверено

| Часть | Состояние |
| --- | --- |
| Драйвер дисплея, файл дисплея, связь на 230400, восстановление после отключения питания | На принтере с платой C13 и прошивкой из релиза |
| `klipper-c13.bin` | Прошит через USB; драйвер читает размер буфера с платы |
| Обновление файла дисплея (`DISPLAY_FLASH`) | Прошито при связи на 230400; арабский и русский файлы проверены на дисплее |
| Штатная прошивка | Тот же принтер с программно отключённым большим буфером |
| `klipper-c14.bin` | Собран из этого исходного кода; ещё не прошивался |
| Установщик, Linux | Новые контейнеры без принтера: Debian 13 (Proxmox LXC), Ubuntu 24.04, Fedora 44, openSUSE 16, Arch, Alpine 3.24, Rocky 10; существующая установка из основного проекта переключена |
| Установщик, Windows | Windows 11 24H2 и tiny11, чистые установки без принтера; Windows 10 до сборки 19044.2311 получает просьбу обновиться |
| Установщик, BSD | FreeBSD 15.1 останавливается с понятным сообщением |

Отзывы приветствуются в issues.

## Разработка

- Офлайн-тесты на пиксельной модели дисплея: `test/e3v3se_display/run_all.sh`
- Сборщик файла дисплея и переводы: [scripts/e3v3se_tft](scripts/e3v3se_tft)
- Демо-GIF и сайт: [scripts/e3v3se_site](scripts/e3v3se_site)
- Драйвер дисплея: `klippy/extras/e3v3se_display.py`, `TJC3224.py`, `fl_more.py`, `rd_job.py`, `rd_layers.py`
- Заметки для участников и ИИ-агентов: [AGENTS.md](AGENTS.md)

## Благодарности и лицензия

Основано на [Klipper](https://www.klipper3d.org/), [поддержке дисплея от jpcurti](https://github.com/jpcurti/ender3-v3-se-klipper-with-display),
последовательном мосте E4ST2W3ST и [конфигурации принтера от 0xD34D](https://github.com/0xD34D/ender3-v3-se-klipper-config).
GPLv3, см. [COPYING](COPYING). Сборщик файла дисплея использует код формата TJC от naedioba, Clark
Scheff и Max Zuidberg (GPLv3) и шрифты IBM Plex Sans (SIL Open Font License 1.1; китайский, японский
и корейский поднаборы как того требует лицензия переименованы в E3V3SE Sans). Собственный файл дисплея
содержит программу и шрифты дисплея Creality без изменений. Переводы принимаются через pull request.
