<!-- markdownlint-disable-next-line MD041 -->
[English](README.md) | [العربية](README.ar.md) | [简体中文](README.zh.md) | [Deutsch](README.de.md) | [Русский](README.ru.md) | [Français](README.fr.md) | **Türkçe** | [Español](README.es.md) | [Italiano](README.it.md) | [Português](README.pt.md) | [日本語](README.ja.md) | [한국어](README.ko.md)

# Orijinal ekranlı Ender 3 V3 SE için Klipper

Creality Ender 3 V3 SE'nin orijinal ekranını donanım değişikliği gerektirmeden tam olarak destekleyen
Klipper. 12 dilde yeniden tasarlanmış arayüz, Fluidd tarzı bir araçlar menüsü ve hızlı, akışı
düzenlenmiş bir ekran bağlantısı.
[jpcurti/ender3-v3-se-klipper-with-display](https://github.com/jpcurti/ender3-v3-se-klipper-with-display) projesinin çatalıdır.
Web sitesi: [24bit192khz.github.io/ender3-v3-se-klipper-with-display](https://24bit192khz.github.io/ender3-v3-se-klipper-with-display/tr/)

![Baskı sırasında ekran, sürücünün çıktısından oluşturuldu](e3v3se_docs/images/demo-tr.gif)

*Test düzeneğinin ekran modeliyle sürücünün gerçek çıktısından oluşturuldu; kamera kaydı daha sonra eklenecek.*

## Kurulum

Linux (Debian, Ubuntu, Raspberry Pi OS, Armbian) ve Proxmox:

```sh
curl -fsSL 24bit192khz.github.io/e3v3se|bash
```

`curl` yok mu (minimal Debian veya Ubuntu)? Önce kurun: `sudo apt install curl`.

Windows 10/11 (yönetici olarak PowerShell):

```powershell
irm 24bit192khz.github.io/e3v3se/w|iex
```

Komut yazıcıyı USB'de bulur ve üzerinde ne çalıştığını kontrol eder:

- C13 kartta Klipper: kart yazılımı USB üzerinden güncellenir (yazıcının içindeki microSD karta
  yazılır, ardından yazıcı bir kez kapatılıp açılır).
- Creality yazılımı veya C14 kart: yazılım dosyası hazırlanır ve microSD kart adımları gösterilir; kart
  Klipper ile yanıt verdiğinde kurulum devam eder.
- USB'de hiçbir şey yok: neyin kontrol edileceğini söyler (güç, veri kablosu, bağlantı noktası).

Ardından Klipper'ı (bu çatal), Moonraker'ı ve Fluidd'i kurar, ekran dosyasını seçtiğiniz dilde yükler
(yaklaşık 18 dakika) ve yazıcıyı, servisleri ve ekran bağlantısını kontrol eder. Fluidd daha sonra
`http://<host>/` adresinde açılır.

Güncellemek için aynı komutu tekrar çalıştırın. Bilgisayarın kendisinde `e3v3se update` aynı işi yapar,
`e3v3se check` kontrolleri çalıştırır. Bir güncellemeden sonra Klipper başlamazsa önceki sürüm geri
yüklenir.

- Debian, Ubuntu, Raspberry Pi OS, Armbian: doğrudan kurulum. Mevcut bir Klipper kurulumu (örneğin
  KIAUH ile kurulmuş) bu depoya geçirilir; mevcut `printer.cfg` korunur.
- Proxmox VE sunucusu: yazıcının USB bağlantı noktasıyla bir Debian kapsayıcısı; komut bir sonraki
  sefer onu günceller.
- Windows: Debian ile WSL2; yazıcının USB bağlantı noktası usbipd-win ile aktarılır. Windows bir kez
  yeniden başlatma ister; ardından komutu tekrar çalıştırın.
- Diğer sistemler (diğer Linux dağıtımları, macOS, BSD) desteklenmez. En basit seçenek Raspberry Pi OS
  Lite yüklü bir Raspberry Pi'dir.

Seçenekler: `E3V3SE_LANG=tr` (ekran dili), `E3V3SE_SCREEN=skip`, `E3V3SE_FIRMWARE=skip`,
`E3V3SE_NO_PRINTER=1`, örneğin `curl -fsSL 24bit192khz.github.io/e3v3se|E3V3SE_LANG=tr bash`.
Betikler: [scripts/e3v3se](scripts/e3v3se).

## Özellikler

- Dilimleyici küçük resmi, süre, filament ve katman bilgileriyle yeniden tasarlanmış ana sayfa, baskı
  sayfası ve dosya önizlemesi
- Baskı sırasında anlık katman önizlemesi; tek tek parçaları iptal etmek için nesneler sayfası
  (exclude object)
- "Daha fazla" menüsü: fanlar, hız, akış, pressure advance ve geri çekme ayarları, 3B tabla ağı,
  hızlandırılmış çekim, baskı geçmişi, konsol, sistem bilgileri
- İngilizce ve şu dillerden biri: Arapça (sağdan sola), Çince, Almanca, Rusça, Fransızca, Türkçe,
  İspanyolca, İtalyanca, Portekizce, Japonca, Korece. Dil ilk açılışta bir kez sorulur ve hatırlanır
- Creality'nin mavi dalgası yerine aynı tarzda bir açılış ekranı
- Sayfalar ekranda saklanan resimlerden çizilir ve ekranın kendi yanıtlarıyla zamanlanır: yarım kalan
  veya titreyen sayfa yoktur
- Her açılışta belirlenen 230400 baud ekran bağlantısı; elektrik kesintisinden sonra kendiliğinden
  toparlanır
- Creality'nin ekran dosyası ve orijinal kart yazılımıyla da çalışır, ancak daha yavaştır

## Kart yazılımı

[Sürümler sayfasından](https://github.com/24bit192kHz/ender3-v3-se-klipper-with-display/releases) indirin.
Kartın sürümü orijinal yazılımda `Control > Info > Hardware version` altında veya ana kartın
etiketinde yazar.

| Kart | MCU | Dosya | SD karttaki yeri |
| --- | --- | --- | --- |
| CR4NS200320C13 | STM32F103, 28 KiB önyükleyici | `klipper-c13.bin` | kartın kök dizini |
| CR4NS200320C14 | STM32F401, 64 KiB önyükleyici | `klipper-c14.bin` | `STM32F4_UPDATE` klasörü |

Dosyayı kartın daha önce yüklemediği bir adla yeniden adlandırın (örneğin `fw-20261202.bin`), FAT32
biçimli bir microSD karta kopyalayın, microSD kartı takın ve yazıcıyı açın. Yükleme yaklaşık bir dakika sürer.

USB üzerinden (C13), yazıcıda FAT32 biçimli bir microSD kart takılıyken:

```sh
sudo systemctl stop klipper
~/klipper/scripts/flash-sdcard.sh -f klipper-c13.bin /dev/serial/by-id/usb-1a86_USB_Serial-if00-port0 creality-ender3-v3-se-c13
```

Ardından yazıcıyı kapatıp açın ve `sudo systemctl start klipper` komutunu çalıştırın.

Bu yazılım ekran köprüsünün arabelleğini 192 bayttan 255 bayta çıkarır ve boyutu Klipper'a bildirir;
Klipper da ekran bağlantısını tam hızda kullanır. Kendiniz derlemek için `make menuconfig` ile
`test/configs/displayv3se.config` (C13) veya `test/configs/displayv3se-c14.config` (C14) kullanın.

## Ekran dosyası

Yeni sayfalar için sürümdeki ekran dosyalarından biri gerekir, ikinci dil başına bir tane:
`tjc-ar.tft`, `tjc-zh.tft`, `tjc-de.tft`, `tjc-ru.tft`, `tjc-fr.tft`, `tjc-tr.tft`, `tjc-es.tft`,
`tjc-it.tft`, `tjc-pt.tft`, `tjc-ja.tft`, `tjc-ko.tft`. Her biri İngilizceyi, o dili ve Creality'nin o
dil için kendi etiketlerini içerir. Yazıcı boştayken Klipper'dan yükleyin (yaklaşık 18 dakika):

```
DISPLAY_FLASH FILE=~/printer_data/config/tjc-tr.tft
```

veya ekranın kart yuvasındaki bir microSD karta `TJC_SET/tjc.tft` olarak kopyalayın. Ardından
`custom_tft: True` ve `custom_tft_language` ayarlayın. Creality'nin resmi ekran dosyası orijinal
görünümü geri getirir. Dosyayı kendiniz oluşturmak için: [scripts/e3v3se_tft](scripts/e3v3se_tft).

## Yapılandırma

```ini
[e3v3se_display]
custom_tft: True
custom_tft_language: turkish

[save_variables]
filename: ~/printer_data/config/variables.cfg
```

| Seçenek | Varsayılan | Açıklama |
| --- | --- | --- |
| `custom_tft` | `False` | Özel ekran dosyasında saklanan sayfaları kullan |
| `custom_tft_language` | `arabic` | Yüklenen ekran dosyasının ikinci dili: arabic, chinese, german, russian, french, turkish, spanish, italian, portuguese, japanese, korean |
| `fast_baud` | bu yazılımla `230400` | Ekran bağlantı hızı; `0` 115200'de kalır |
| `bridge_query_time` | `0.005` | Kartın ekran yanıtlarını iletme sıklığı, saniye cinsinden |
| `bridge_buffer` | karttan okunur | Yalnızca boyutu bildirmeyen 255 baytlık derlemeler için |
| `language` | `english` | Creality ekran dosyasının dili (`custom_tft` olmadan) |
| `logging` | `False` | Ekran bağlantısının ayrıntılı kaydı |

`[save_variables]` seçilen dili ve bağlantı hızını saklar. Menü makroları: `label`, `gcode` ve isteğe
bağlı `icon` içeren `[e3v3se_display MACRO1]` bölümleri; `Diğer` ve `Daha fazla > Makrolar` altında
görünür.

Komutlar: `DISPLAY_LANGUAGE LANG=en|<dil kodu>|ask`, `DISPLAY_FLASH FILE=`,
`DISPLAY_SHOW PAGE=` (tuşa basmadan bir sayfa çizer), `DISPLAY_TX` (bağlantı istatistikleri),
`DISPLAY_REDRAW`.

Baskı makroları (`e3v3se-macros.cfg`, kurulum ekler). Dilimleyicide başlangıç G-code'u:

```
PRINT_START BED=[bed_temperature_initial_layer_single] EXTRUDER=[nozzle_temperature_initial_layer]
```

Bitiş G-code'u: `PRINT_END`. `PRINT_START`, Creality yazılımı gibi Z ofsetini PRTouch sensörüyle ölçer (`variable_auto_z_offset: 0` bunu kapatır), eksenleri sıfırlar, ısıtır, baskı alanının tabla ağını ölçer ve yanına temizleme çizgisi çeker; dilimleyicide nesne etiketlemeyi (label objects) açın. Ayrıca `LOAD_FILAMENT`, `UNLOAD_FILAMENT`, `M600`, `PID_EXTRUDER`, `PID_BED`; `PAUSE`, `RESUME` ve `CANCEL_PRINT` Fluidd'in istemci makrolarından gelir.

## Performans

İstekten sayfanın tamamen çizilmesine kadar geçen ortanca süre, ekran üzerinde ölçüldü (C13 kart, bu
yazılım, 230400 baud, özel ekran dosyası):

| Sayfa | Süre |
| --- | --- |
| Nesneler | 61 ms |
| Sistem | 72 ms |
| Ana sayfa | 75 ms |
| Daha fazla | 82 ms |
| Baskı, dosya önizlemesi | 91-93 ms |
| Makrolar | 129 ms |
| Geçmiş | 154 ms |
| Tabla ağı (3B) | 169 ms |

Orijinal kart yazılımı ve Creality ekran dosyasıyla sayfalar 0,2-0,7 sn sürer. Baskı sırasında ekran
trafiği, hareket komutlarıyla çakışmaması için 10 ms'de 40 baytla sınırlanır.

## Neler test edildi

| Bölüm | Durum |
| --- | --- |
| Ekran sürücüsü, ekran dosyası, 230400 bağlantı, elektrik kesintisinden sonra toparlanma | C13 kartlı ve sürüm yazılımlı bir yazıcıda |
| `klipper-c13.bin` | v2026.12.3 (Klipper v0.14.0) kurulum tarafından USB üzerinden kuruldu, bir kez kapatıp açıldı; sürücü arabellek boyutunu karttan okur |
| Ekran dosyası güncelleme (`DISPLAY_FLASH`) | Bağlantı 230400'deyken yüklendi; Arapça ve Rusça dosyalar ekranda kontrol edildi |
| Orijinal yazılım | Aynı yazıcı, büyük arabellek yazılımla kapatılmış |
| `klipper-c14.bin` | Bu kaynaktan derlendi ve yazıcısız kontrol edildi; henüz bir C14 kartına yüklenmedi |
| Kurulum, yazıcı algılama | Klipper ile fabrika Marlin USB üzerinden ayırt edilir; C13 kartı tanınır; port meşgulse veya yazıcı yanıt vermiyorsa açık bir ipucu verilir |
| Kurulum, Proxmox | Yeni Debian 13 kapsayıcı: Klipper, Moonraker, Fluidd, ekran dosyası, kontroller; aynı satırı yeniden çalıştırmak aynı kapsayıcıyı güncelledi |
| Kurulum, ürün yazılımı güncellemesi | C13 üzerindeki eski Klipper yazılımı USB ile değiştirildi (kart çıkarılmadan), kapatıp açtıktan sonra; fabrika Marlin'de kurulum microSD kart adımlarını gösterir |
| Baskı makroları, PRTouch Z ofseti | Z ofseti yazıcıda PRTouch ile ölçüldü (iki ölçüm arasında 0,01 mm fark); makrolar Klipper'ın yazıcısız test modunda çalıştırıldı (başlangıç, temizleme çizgisi, filament değişimi, bitiş); onlarla henüz gerçek baskı yapılmadı |
| Kurulum, mevcut kurulumlar | Elle kopyalanmış dosyaları olan bir jpcurti kurulumu bu fork'a geçirildi ve önceki kurulum aracıyla yapılmış bir kurulum güncellendi; kullanıcının makroları ve printer.cfg korundu |
| Kurulum, Linux bilgisayarlar | Yeni Debian 12 ve 13, Ubuntu 22.04 ve 24.04 kapsayıcıları (root ve normal kullanıcı olarak); satırı yeniden çalıştırmak onları güncelledi |
| Kurulum, Windows | Windows 11 24H2 ve tiny11 (yazıcısız temiz kurulumlar), Windows kurulumunun ilk sürümüyle; 19044.2311 sürümünden eski Windows 10 için güncelleme istenir. Güncel sürüm Windows'ta henüz yeniden test edilmedi |
| Diğer sistemler | Fedora, Arch ve Alpine hiçbir şey indirmeden "desteklenmiyor" mesajıyla durur |

Geri bildirimlerinizi issues bölümüne bekliyoruz.

## Geliştirme

- Ekranın piksel modeline karşı çevrimdışı testler: `test/e3v3se_display/run_all.sh`
- Ekran dosyası oluşturucu ve çeviriler: [scripts/e3v3se_tft](scripts/e3v3se_tft)
- Tanıtım GIF'leri ve web sitesi: [scripts/e3v3se_site](scripts/e3v3se_site)
- Ekran sürücüsü: `klippy/extras/e3v3se_display.py`, `TJC3224.py`, `fl_more.py`, `rd_job.py`, `rd_layers.py`
- Katkıda bulunanlar ve kodlama ajanları için notlar: [AGENTS.md](AGENTS.md)

## Teşekkür ve lisans

[Klipper](https://www.klipper3d.org/), [jpcurti'nin ekran desteği](https://github.com/jpcurti/ender3-v3-se-klipper-with-display),
E4ST2W3ST'nin seri köprüsü ve [0xD34D'nin yazıcı yapılandırması](https://github.com/0xD34D/ender3-v3-se-klipper-config) temel alınmıştır.
GPLv3, bkz. [COPYING](COPYING). Ekran dosyası oluşturucu; naedioba, Clark Scheff ve Max Zuidberg'in TJC
biçim kodunu (GPLv3) ve IBM Plex Sans yazı tiplerini (SIL Open Font License 1.1; Çince, Japonca ve
Korece alt kümeler lisansın gerektirdiği gibi E3V3SE Sans olarak yeniden adlandırılmıştır) kullanır.
Özel ekran dosyası, Creality'nin ekran programını ve yazı tiplerini değiştirilmeden içerir. Çeviriler
pull request olarak memnuniyetle karşılanır.
