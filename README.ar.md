<!-- markdownlint-disable-next-line MD041 -->
[English](README.md) | **العربية** | [简体中文](README.zh.md) | [Deutsch](README.de.md) | [Русский](README.ru.md) | [Français](README.fr.md) | [Türkçe](README.tr.md) | [Español](README.es.md) | [Italiano](README.it.md) | [Português](README.pt.md) | [日本語](README.ja.md) | [한국어](README.ko.md)

<div dir="rtl">

# كليبر لطابعة Ender 3 V3 SE مع الشاشة الأصلية

نسخة من كليبر تدعم شاشة طابعة Creality Ender 3 V3 SE الأصلية دعمًا كاملًا، دون أي تعديل على العتاد.
واجهة معاد تصميمها بـ12 لغة، وقائمة أدوات على غرار Fluidd، واتصال سريع ومنظّم بالشاشة.
مشتقة من [jpcurti/ender3-v3-se-klipper-with-display](https://github.com/jpcurti/ender3-v3-se-klipper-with-display).
الموقع: [24bit192khz.github.io/ender3-v3-se-klipper-with-display](https://24bit192khz.github.io/ender3-v3-se-klipper-with-display/ar/)

![الشاشة أثناء الطباعة، مرسومة من مخرجات البرنامج](e3v3se_docs/images/demo-ar.gif)

*رُسمت من المخرجات الحقيقية للبرنامج بنموذج الشاشة في بيئة الاختبار؛ سيُضاف تسجيل بالكاميرا لاحقًا.*

## التثبيت

لينكس (Debian و Ubuntu و Raspberry Pi OS و Armbian) و Proxmox:

<div dir="ltr">

```sh
curl -fsSL 24bit192khz.github.io/e3v3se|bash
```

لا يوجد `curl` (نسخة Debian أو Ubuntu مصغّرة)؟ ثبّته أولًا: `sudo apt install curl`.

</div>

ويندوز 10/11 (PowerShell بصلاحية المسؤول):

<div dir="ltr">

```powershell
irm 24bit192khz.github.io/e3v3se/w|iex
```

</div>

يبحث الأمر عن الطابعة على منفذ USB ويفحص ما يعمل عليها:

- كليبر على لوحة C13: يُحدَّث برنامج اللوحة عبر USB (يُكتب على بطاقة microSD داخل الطابعة، ثم تُطفأ
  الطابعة وتُشغَّل مرة واحدة).
- برنامج Creality الأصلي، أو لوحة C14: يُجهَّز ملف البرنامج وتُعرض خطوات بطاقة microSD، ويكمل التثبيت
  حين تستجيب اللوحة بكليبر.
- لا شيء على USB: يخبرك بما تفحصه (الكهرباء، كابل نقل البيانات، المنفذ).

بعدها يثبّت كليبر (هذه النسخة) و Moonraker و Fluidd، ويثبّت ملف الشاشة بلغتك (نحو 18 دقيقة)، ويفحص
الطابعة والخدمات واتصال الشاشة. بعدها تجد Fluidd على العنوان <span dir="ltr">`http://<host>/`</span>.

للتحديث شغّل الأمر نفسه مرة أخرى. وعلى الجهاز نفسه يؤدي <span dir="ltr">`e3v3se update`</span> العمل نفسه،
ويشغّل <span dir="ltr">`e3v3se check`</span> الفحوص. وإذا لم يعمل كليبر بعد تحديث، تُستعاد النسخة السابقة.

- Debian و Ubuntu و Raspberry Pi OS و Armbian: تثبيت مباشر. إذا كان كليبر مثبتًا مسبقًا (مثلًا عبر
  KIAUH) يُحوَّل إلى هذا المستودع، ويُحتفظ بملف `printer.cfg` الموجود.
- خادم Proxmox VE: حاوية Debian مع منفذ USB الخاص بالطابعة، ويحدّثها الأمر في المرة التالية.
- ويندوز: WSL2 مع Debian، ويُمرَّر منفذ USB الخاص بالطابعة عبر usbipd-win. يطلب ويندوز إعادة تشغيل
  واحدة؛ بعدها شغّل الأمر مرة أخرى.
- الأنظمة الأخرى (توزيعات لينكس الأخرى و macOS و BSD) غير مدعومة. أسهل خيار هو Raspberry Pi عليه
  Raspberry Pi OS Lite.

الخيارات: <span dir="ltr">`E3V3SE_LANG=ar`</span> (لغة الشاشة) و <span dir="ltr">`E3V3SE_SCREEN=skip`</span>
و <span dir="ltr">`E3V3SE_FIRMWARE=skip`</span> و <span dir="ltr">`E3V3SE_NO_PRINTER=1`</span>، مثل
<span dir="ltr">`curl -fsSL 24bit192khz.github.io/e3v3se|E3V3SE_LANG=ar bash`</span>.
السكربتات: [scripts/e3v3se](scripts/e3v3se).

## المزايا

- صفحات رئيسية وطباعة ومعاينة ملفات معاد تصميمها، تعرض صورة الملف المصغرة من برنامج التقطيع والوقت والفتيل
  وبيانات الطبقة
- معاينة حية للطبقة أثناء الطباعة، وصفحة للأجزاء لإلغاء جزء واحد (exclude object)
- قائمة «المزيد»: المراوح، وضبط السرعة والتدفق و Pressure Advance والسحب، وخريطة السرير ثلاثية
  الأبعاد، والتصوير المتسارع، وسجل الطباعة، والرسائل، ومعلومات النظام
- الإنجليزية مع إحدى هذه اللغات: العربية (من اليمين إلى اليسار)، والصينية، والألمانية، والروسية،
  والفرنسية، والتركية، والإسبانية، والإيطالية، والبرتغالية، واليابانية، والكورية. تُسأل عن اللغة
  مرة واحدة عند أول تشغيل ثم تُحفظ
- شاشة إقلاع بالأسلوب نفسه بدل الموجة الزرقاء من Creality
- تُرسم الصفحات من صور مخزنة في الشاشة، ويُنظَّم الإرسال بردود الشاشة نفسها: لا صفحات ناقصة ولا وميض
- اتصال بالشاشة بسرعة 230400 baud يُتفاوض عليه عند كل تشغيل، ويتعافى تلقائيًا بعد انقطاع الكهرباء
- يعمل أيضًا مع ملف شاشة Creality وبرنامج اللوحة الأصلي، لكن بسرعة أقل

## برنامج اللوحة الأم

حمّله من [صفحة الإصدارات](https://github.com/24bit192kHz/ender3-v3-se-klipper-with-display/releases).
تعرف إصدار لوحتك من <span dir="ltr">`Control > Info > Hardware version`</span> في البرنامج الأصلي، أو من
الملصق على اللوحة.

| اللوحة | المعالج | الملف | مكانه في بطاقة الذاكرة |
| --- | --- | --- | --- |
| CR4NS200320C13 | STM32F103، محمّل إقلاع 28 KiB | `klipper-c13.bin` | جذر البطاقة |
| CR4NS200320C14 | STM32F401، محمّل إقلاع 64 KiB | `klipper-c14.bin` | مجلد `STM32F4_UPDATE` |

غيّر اسم الملف إلى اسم لم تستخدمه اللوحة من قبل (مثل `fw-20261202.bin`)، وانسخه إلى بطاقة microSD
بنظام FAT32، ثم ضع البطاقة وشغّل الطابعة. يستغرق التحديث نحو دقيقة.

عبر USB (لوحة C13)، مع بقاء بطاقة microSD بنظام FAT32 داخل الطابعة:

<div dir="ltr">

```sh
sudo systemctl stop klipper
~/klipper/scripts/flash-sdcard.sh -f klipper-c13.bin /dev/serial/by-id/usb-1a86_USB_Serial-if00-port0 creality-ender3-v3-se-c13
```

</div>

ثم أطفئ الطابعة وشغّلها، ونفّذ <span dir="ltr">`sudo systemctl start klipper`</span>.

يكبّر هذا البرنامج ذاكرة جسر الشاشة من 192 إلى 255 بايت ويبلغ كليبر بحجمها، فيستخدم كليبر الشاشة
بسرعتها الكاملة. لبنائه بنفسك استخدم `make menuconfig` مع `test/configs/displayv3se.config` (لوحة C13)
أو `test/configs/displayv3se-c14.config` (لوحة C14).

## ملف الشاشة

تحتاج الصفحات الجديدة ملف شاشة من صفحة الإصدار، ملف لكل لغة ثانية: `tjc-ar.tft` و `tjc-zh.tft`
و `tjc-de.tft` و `tjc-ru.tft` و `tjc-fr.tft` و `tjc-tr.tft` و `tjc-es.tft` و `tjc-it.tft`
و `tjc-pt.tft` و `tjc-ja.tft` و `tjc-ko.tft`. يحوي كل ملف الإنجليزية وتلك اللغة وتسميات Creality
الأصلية لها. ثبّته من كليبر والطابعة خاملة (نحو 18 دقيقة):

<div dir="ltr">

```
DISPLAY_FLASH FILE=~/printer_data/config/tjc-ar.tft
```

</div>

أو انسخه إلى `TJC_SET/tjc.tft` في بطاقة microSD داخل منفذ الشاشة. ثم اضبط
<span dir="ltr">`custom_tft: True`</span> و `custom_tft_language`. ملف Creality الرسمي يعيد الشكل
الأصلي. لبناء الملف بنفسك راجع [scripts/e3v3se_tft](scripts/e3v3se_tft).

## الإعدادات

<div dir="ltr">

```ini
[e3v3se_display]
custom_tft: True
custom_tft_language: arabic

[save_variables]
filename: ~/printer_data/config/variables.cfg
```

</div>

| الخيار | الافتراضي | الوصف |
| --- | --- | --- |
| `custom_tft` | `False` | استخدام الصفحات المخزنة في ملف الشاشة المخصص |
| `custom_tft_language` | `arabic` | اللغة الثانية لملف الشاشة المثبَّت: arabic أو chinese أو german أو russian أو french أو turkish أو spanish أو italian أو portuguese أو japanese أو korean |
| `fast_baud` | `230400` مع هذا البرنامج | سرعة اتصال الشاشة؛ القيمة `0` تبقيها 115200 |
| `bridge_query_time` | `0.005` | الفاصل بين نقل ردود الشاشة، بالثواني |
| `bridge_buffer` | يُقرأ من اللوحة | فقط لإصدارات 255 بايت التي لا تبلغ عن حجمها |
| `language` | `english` | لغة ملف شاشة Creality (دون `custom_tft`) |
| `logging` | `False` | سجل مفصل لاتصال الشاشة |

يحفظ <span dir="ltr">`[save_variables]`</span> اللغة المختارة وسرعة الاتصال. ماكرو القوائم: أقسام
<span dir="ltr">`[e3v3se_display MACRO1]`</span> فيها `label` و `gcode` و `icon` اختياري؛ تظهر في
«متفرقات» و«المزيد > الماكروهات».

الأوامر: <span dir="ltr">`DISPLAY_LANGUAGE LANG=en|ar|ask`</span> و<span dir="ltr">`DISPLAY_FLASH FILE=`</span>
و<span dir="ltr">`DISPLAY_SHOW PAGE=`</span> (رسم صفحة دون ضغط الأزرار) و `DISPLAY_TX` (إحصاءات الاتصال)
و `DISPLAY_REDRAW`.

ماكروهات الطباعة (`e3v3se-macros.cfg`، يضيفها أمر التثبيت). كود البداية في برنامج التقطيع:

```
PRINT_START BED=[bed_temperature_initial_layer_single] EXTRUDER=[nozzle_temperature_initial_layer]
```

كود النهاية: `PRINT_END`. يقيس `PRINT_START` ارتفاع الفوهة بحساس PRTouch كما يفعل برنامج Creality (يوقفه `variable_auto_z_offset: 0`)، ثم يعيد المحاور إلى الصفر ويسخّن ويقيس شبكة السرير لمنطقة الطباعة ويرسم خط التنظيف بجانبها؛ فعّل تسمية الأجسام (label objects) في برنامج التقطيع. وأيضًا `LOAD_FILAMENT` و`UNLOAD_FILAMENT` و`M600` و`PID_EXTRUDER` و`PID_BED`؛ أما `PAUSE` و`RESUME` و`CANCEL_PRINT` فمن ماكروهات Fluidd.

## الأداء

الزمن الوسيط من الطلب حتى اكتمال رسم الصفحة، مقيسًا على الشاشة (لوحة C13، هذا البرنامج، 230400 baud،
ملف الشاشة المخصص):

| الصفحة | الزمن |
| --- | --- |
| الأجزاء | 61 ms |
| النظام | 72 ms |
| الرئيسية | 75 ms |
| المزيد | 82 ms |
| الطباعة ومعاينة الملف | 91-93 ms |
| الماكروهات | 129 ms |
| السجل | 154 ms |
| خريطة السرير (ثلاثية الأبعاد) | 169 ms |

مع برنامج اللوحة الأصلي وملف شاشة Creality تستغرق الصفحات 0.2 إلى 0.7 ثانية. أثناء الطباعة يُحدّ
إرسال الشاشة بـ40 بايت كل 10 ms حتى لا يزاحم أوامر الحركة.

## ما الذي اختُبر

| الجزء | الحالة |
| --- | --- |
| برنامج الشاشة وملف الشاشة واتصال 230400 والتعافي بعد انقطاع الكهرباء | على طابعة بلوحة C13 وبرنامج الإصدار |
| `klipper-c13.bin` | ثبّت أمر التثبيت الإصدار v2026.12.3 (Klipper v0.14.0) عبر USB بإطفاء وتشغيل واحد؛ ويقرأ البرنامج حجم الذاكرة من اللوحة |
| تحديث ملف الشاشة (`DISPLAY_FLASH`) | ثُبّت والاتصال على 230400؛ وفُحص الملفان العربي والروسي على الشاشة |
| البرنامج الأصلي | على الطابعة نفسها مع تعطيل الذاكرة الكبيرة برمجيًا |
| `klipper-c14.bin` | مبني من هذا المصدر ومفحوص دون طابعة؛ لم يُثبَّت بعد على لوحة C14 |
| أمر التثبيت، التعرف على الطابعة | يميّز بين Klipper و Marlin الأصلي عبر USB ويتعرف على لوحة C13؛ وعند انشغال المنفذ أو عدم استجابة الطابعة يعطي تلميحًا واضحًا |
| أمر التثبيت، Proxmox | حاوية Debian 13 جديدة: Klipper و Moonraker و Fluidd وملف الشاشة والفحوص؛ وإعادة تشغيل الأمر نفسه حدّثت الحاوية نفسها |
| أمر التثبيت، تحديث برنامج اللوحة | استُبدل برنامج Klipper قديم على لوحة C13 عبر USB (دون إخراج البطاقة) بعد إطفاء الطابعة وتشغيلها؛ ومع Marlin الأصلي يعرض أمر التثبيت خطوات بطاقة microSD |
| ماكروهات الطباعة، ارتفاع الفوهة بـ PRTouch | قاس PRTouch ارتفاع الفوهة على الطابعة (قراءتان بفارق 0.01 مم)؛ وشُغّلت الماكروهات في وضع الاختبار دون طابعة في Klipper (البداية، خط التنظيف، تغيير الخيط، النهاية)؛ ولم تُجرَّب في طباعة حقيقية بعد |
| أمر التثبيت، تثبيتات موجودة | نُقل تثبيت jpcurti فيه ملفات منسوخة يدويًا إلى هذا الفرع، وحُدّث تثبيت من أمر التثبيت السابق؛ وبقيت ماكروهات المستخدم و printer.cfg كما هي |
| أمر التثبيت، أجهزة لينكس | حاويات جديدة بـ Debian 12 و 13 و Ubuntu 22.04 و 24.04 (بحساب root وبحساب عادي)؛ وإعادة تشغيل الأمر حدّثتها |
| أمر التثبيت، ويندوز | ويندوز 11 24H2 و tiny11 (تثبيت جديد دون طابعة) بالإصدار الأول من أمر التثبيت لويندوز؛ ويُطلب من ويندوز 10 الأقدم من الإصدار 19044.2311 التحديث. لم يُعَد اختبار الإصدار الحالي على ويندوز بعد |
| أنظمة أخرى | يتوقف Fedora و Arch و Alpine برسالة "غير مدعوم" قبل تنزيل أي شيء |

الملاحظات مرحب بها في صفحة issues.

## التطوير

- اختبارات دون اتصال على نموذج للشاشة بدقة البكسل: `test/e3v3se_display/run_all.sh`
- مولّد ملف الشاشة والترجمات: [scripts/e3v3se_tft](scripts/e3v3se_tft)
- صور العرض المتحركة والموقع: [scripts/e3v3se_site](scripts/e3v3se_site)
- برنامج الشاشة: `klippy/extras/e3v3se_display.py` و `TJC3224.py` و `fl_more.py` و `rd_job.py` و `rd_layers.py`
- ملاحظات للمساهمين ووكلاء البرمجة: [AGENTS.md](AGENTS.md)

## الشكر والترخيص

مبني على [Klipper](https://www.klipper3d.org/) ودعم الشاشة من [jpcurti](https://github.com/jpcurti/ender3-v3-se-klipper-with-display)
والجسر التسلسلي من E4ST2W3ST وإعدادات [0xD34D](https://github.com/0xD34D/ender3-v3-se-klipper-config).
الترخيص GPLv3، راجع [COPYING](COPYING). يستخدم مولّد ملف الشاشة شيفرة صيغة TJC من naedioba و Clark
Scheff و Max Zuidberg (GPLv3) وخطوط IBM Plex Sans (رخصة SIL Open Font License 1.1؛ وأعيدت تسمية
النسخ المقتطعة الصينية واليابانية والكورية إلى E3V3SE Sans كما تشترط الرخصة). يحوي ملف الشاشة المخصص
برنامج شاشة Creality وخطوطها دون تعديل. الترجمات مرحب بها عبر pull requests.

</div>
