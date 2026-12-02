<div dir="rtl">

[English](README.md) | **العربية**

# كليبر لطابعة Ender 3 V3 SE مع الشاشة الأصلية

نسخة من كليبر تدعم شاشة طابعة Creality Ender 3 V3 SE الأصلية دعمًا كاملًا، دون أي تعديل على العتاد.
هذا المستودع مشتق من [jpcurti/ender3-v3-se-klipper-with-display](https://github.com/jpcurti/ender3-v3-se-klipper-with-display)،
ويضيف واجهة معاد تصميمها، ودعم اللغة العربية، وقائمة أدوات على غرار Fluidd، واتصالًا أسرع بالشاشة.

## المزايا

- شاشة إقلاع بالأسلوب نفسه بدل الموجة الزرقاء من Creality
- صفحات رئيسية وطباعة ومعاينة ملف جديدة، تعرض صورة الملف المصغرة من برنامج التقطيع والوقت والفتيل وبيانات الطبقة
- معاينة حية للطبقة أثناء الطباعة، وصفحة للقطع لإلغاء قطعة واحدة دون إيقاف الطباعة
- قائمة «المزيد»: المراوح، وضبط السرعة والتدفق وPressure Advance والسحب، وخريطة السرير ثلاثية الأبعاد،
  والتصوير المتتابع، وسجل الطباعة، والطرفية، ومعلومات النظام
- الإنجليزية مع لغة ثانية: العربية (من اليمين إلى اليسار) أو أي لغة تدعمها Creality (الصينية والألمانية والروسية
  والفرنسية والتركية والإسبانية والإيطالية والبرتغالية واليابانية والكورية)؛ تُسأل عن اللغة مرة واحدة عند أول تشغيل ثم تُحفظ
- تُرسم الصفحات من صور مخزنة في الشاشة، ويُضبط الإرسال بردود الشاشة نفسها، فلا تظهر صفحات ناقصة أو وميض
- اتصال اختياري بسرعة 230400 baud يُتفاوض عليه عند كل تشغيل، ويتعافى تلقائيًا بعد انقطاع الكهرباء
- يعمل مع ملف الشاشة الأصلي وبرنامج اللوحة الأصلي بسرعة أقل؛ أما ملف الشاشة وبرنامج اللوحة من هذا المستودع
  فيتيحان التصميم الكامل والسرعة القصوى

## التثبيت

أمر واحد يثبت كليبر (هذه النسخة) وMoonraker وFluidd ويضيف إعدادات الشاشة.

| النظام | الأمر |
| --- | --- |
| Raspberry Pi OS و Debian و Ubuntu و Armbian | <code dir="ltr">curl -fsSL https://raw.githubusercontent.com/24bit192kHz/ender3-v3-se-klipper-with-display/master/scripts/e3v3se/get.sh &#124; bash</code> |
| خادم Proxmox VE (ينشئ حاوية LXC) | الأمر نفسه، بصلاحية root على الخادم |
| توزيعات لينكس الأخرى (Arch و Fedora و openSUSE و Alpine) | الأمر نفسه؛ يستخدم Docker Compose |
| ويندوز 10/11 (WSL2 و usbipd) | <code dir="ltr">irm https://raw.githubusercontent.com/24bit192kHz/ender3-v3-se-klipper-with-display/master/scripts/e3v3se/get.ps1 &#124; iex</code> (في PowerShell بصلاحية المسؤول) |

بعدها تجد Fluidd على العنوان <span dir="ltr">`http://<host>/`</span>. إذا كان كليبر مثبتًا مسبقًا (مثلًا عبر KIAUH)
يُحوَّل إلى هذا المستودع، ويُحتفظ بملف `printer.cfg` الموجود وتُضاف إليه الأقسام الناقصة فقط.
لاختيار طريقة التثبيت بنفسك استخدم <span dir="ltr">`E3V3SE_METHOD=native|docker|lxc`</span>.

لا يستطيع macOS تمرير منفذ USB الخاص بالطابعة إلى كليبر؛ استخدم Raspberry Pi أو أي جهاز لينكس.

## برنامج اللوحة الأم

حمّله من [صفحة الإصدارات](https://github.com/24bit192kHz/ender3-v3-se-klipper-with-display/releases).
تعرف نوع لوحتك من <span dir="ltr">`Control > Info > Hardware version`</span> في البرنامج الأصلي، أو من الملصق على اللوحة.

| اللوحة | المعالج | الملف | مكانه في بطاقة الذاكرة |
| --- | --- | --- | --- |
| CR4NS200320C13 | STM32F103، محمل إقلاع 28 KiB | `klipper-c13.bin` | جذر البطاقة |
| CR4NS200320C14 | STM32F401، محمل إقلاع 64 KiB | `klipper-c14.bin` | مجلد `STM32F4_UPDATE` |

غيّر اسم الملف إلى اسم لم تستخدمه اللوحة من قبل (مثل `fw-20261202.bin`)، وانسخه إلى بطاقة microSD
بنظام FAT32، ثم ضع البطاقة وشغّل الطابعة. يستغرق التحديث نحو دقيقة.

**عبر USB (لوحة C13):** مع بقاء بطاقة microSD بنظام FAT32 داخل الطابعة، يكتب كليبر البرنامج إلى البطاقة،
ويثبّته محمّل الإقلاع عند التشغيل التالي:

<div dir="ltr">

```sh
sudo systemctl stop klipper
~/klipper/scripts/flash-sdcard.sh -f klipper-c13.bin /dev/serial/by-id/usb-1a86_USB_Serial-if00-port0 creality-ender3-v3-se-c13
# أطفئ الطابعة وشغّلها، ثم: sudo systemctl start klipper
```

</div>

لم يُجرَّب بعد على لوحة C14.

يكبّر هذا البرنامج ذاكرة جسر الشاشة من 192 إلى 255 بايت ويبلغ كليبر بحجمها، فيرسل كليبر إلى الشاشة
بالسرعة الكاملة ويفعّل 230400 baud.

## ملف الشاشة (اختياري)

الصفحات الجديدة تحتاج ملف شاشة من صفحة الإصدار، ملف لكل لغة ثانية: `tjc-ar.tft` للعربية، و`tjc-de.tft` للألمانية، وهكذا لباقي اللغات. ثبّته من كليبر والطابعة متوقفة
(نحو 18 دقيقة):

<div dir="ltr">

```
DISPLAY_FLASH FILE=~/printer_data/config/tjc-ar.tft
```

</div>

أو انسخه إلى `TJC_SET/tjc.tft` في بطاقة microSD داخل منفذ الشاشة، ثم أضف <span dir="ltr">`custom_tft: True`</span> و<span dir="ltr">`custom_tft_language`</span> بلغة الملف (الافتراضي arabic).
ملف Creality الأصلي يعيد الشكل الأصلي. لبناء الملف بنفسك من ملف Creality الرسمي V1.1.0 راجع
[scripts/e3v3se_tft](scripts/e3v3se_tft).

## الإعدادات

<div dir="ltr">

```ini
[e3v3se_display]
custom_tft: True

[save_variables]
filename: ~/printer_data/config/variables.cfg
```

</div>

| الخيار | الافتراضي | الوصف |
| --- | --- | --- |
| `custom_tft` | `False` | استخدام الصفحات المخزنة في ملف الشاشة الجديد (التصميم الجديد والعربية) |
| `custom_tft_language` | `arabic` | اللغة الثانية لملف الشاشة المثبَّت: arabic أو chinese أو german أو russian أو french أو turkish أو spanish أو italian أو portuguese أو japanese أو korean |
| `fast_baud` | `230400` مع برنامج 255 بايت | سرعة اتصال الشاشة؛ القيمة `0` تبقيها 115200 |
| `bridge_query_time` | `0.005` | الفاصل بين نقل ردود الشاشة، بالثواني |
| `bridge_buffer` | يُقرأ من اللوحة | فقط للوحات ببرنامج 255 بايت لا يبلغ عن حجمه |
| `language` | `english` | لغة ملف الشاشة الأصلي |
| `logging` | `False` | سجل مفصل لاتصال الشاشة |

الأوامر: <span dir="ltr">`DISPLAY_LANGUAGE LANG=en|ar|ask`</span> و<span dir="ltr">`DISPLAY_FLASH FILE=`</span>
و<span dir="ltr">`DISPLAY_SHOW PAGE=`</span> و`DISPLAY_TX` و`DISPLAY_REDRAW`.

## الأداء

الزمن الوسيط من الطلب حتى اكتمال رسم الصفحة، مقيسًا على الشاشة (لوحة C13، برنامج 255 بايت، 230400 baud،
ملف الشاشة الجديد):

| الصفحة | الزمن |
| --- | --- |
| القطع | 61 ms |
| النظام | 72 ms |
| الرئيسية | 75 ms |
| المزيد | 82 ms |
| الطباعة ومعاينة الملف | 91-93 ms |
| الماكرو | 129 ms |
| السجل | 154 ms |
| خريطة السرير ثلاثية الأبعاد | 169 ms |

مع البرنامج الأصلي وملف الشاشة الأصلي تستغرق الصفحات 0.2 إلى 0.7 ثانية.

## ما الذي اختُبر

| الجزء | الحالة |
| --- | --- |
| برنامج الشاشة وملف الشاشة واتصال 230400 والتعافي بعد انقطاع الكهرباء | على طابعة بلوحة C13 تعمل ببرنامج الإصدار |
| ملف `klipper-c13.bin` في الإصدار | ثُبّت عبر USB بأداة `flash-sdcard.sh`، ويقرأ البرنامج حجم الذاكرة من اللوحة |
| تحديث ملف الشاشة عبر USB (`DISPLAY_FLASH`) | جُرّب والاتصال على 230400: انتقل إلى 115200 وثبّت الملف ثم عاد إلى 230400 |
| سلوك البرنامج الأصلي | على الطابعة نفسها مع تعطيل الذاكرة الكبيرة برمجيًا (48 بايت كل 10 ms، و115200) |
| ملف `klipper-c14.bin` | مبني من هذا المصدر ولم يُثبَّت بعد |
| أمر التثبيت على لينكس | جُرّب في حاويات جديدة (دون طابعة): Proxmox LXC و Debian 13 و Ubuntu 24.04 (تثبيت مباشر)، و Fedora 44 و openSUSE 16 و Arch و Alpine 3.24 و Rocky 10 (عبر Docker) |
| أمر التثبيت على BSD | FreeBSD 15.1: يتوقف برسالة واضحة (برنامج كليبر على الحاسوب يحتاج لينكس) |
| ويندوز (WSL2 و usbipd) | ويندوز 10 الأقدم من الإصدار 19044.2311: يتوقف ويطلب تحديث ويندوز. ويندوز 11 24H2 و tiny11 (دون متجر ولا winget)، تثبيت جديد دون طابعة: يفعّل الميزات ويطلب إعادة التشغيل، ثم يثبّت WSL و Debian و usbipd-win وكليبر و Moonraker و Fluidd بالأمر نفسه؛ يعمل Fluidd على http://localhost/ |

## الترخيص

مبني على [Klipper](https://www.klipper3d.org/) ودعم الشاشة من [jpcurti](https://github.com/jpcurti/ender3-v3-se-klipper-with-display)
وإعدادات [0xD34D](https://github.com/0xD34D/ender3-v3-se-klipper-config). الترخيص GPLv3، راجع [COPYING](COPYING).
الخط: IBM Plex Sans Arabic (رخصة SIL Open Font License 1.1).

</div>
