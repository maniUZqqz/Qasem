# آزمونِ سرتاسریِ واقعیِ «مدل سه‌بعدی از عکس محصول» روی سرورِ پردازش (tools/p3d_node_e2e)

> راهنمای توسعه‌دهنده (فارسی). معماریِ کامل: [`docs/product3d/README-fa.md`](../../docs/product3d/README-fa.md).

هدف: مقایسهٔ موتورِ پیش‌فرض (TripoSR) و جایگزین (Hunyuan3D-2 mini، اگر نصب باشد) روی عکس‌های **واقعیِ** محصول، با همان لولهٔ `processing/product3d` که کارِ `product3d.build` اجرا می‌کند، بی‌آنکه منتظرِ یک عامل (Claude) یا روشن‌بودنِ دائمیِ سرورِ پردازش بمانیم.

## فایل‌ها

- `make_kit.sh` — روی VPS کیت را می‌سازد (`$S/kit.zip`): کپیِ `processing/product3d/*.py` و `photo_matting.py`، چهار عکسِ واقعی (سه اتصالِ آبیاریِ ABAone و فوم‌رولرِ کاتالوگِ چغر؛ عکسِ کالا، بی دادهٔ شخصی) و `photos.json`.
- `when_pc_up.sh` — از cron (`/etc/cron.d/nm-p3d-e2e`، هر ۱۰ دقیقه): وقتی سرورِ پردازش در دسترس شد کیت را در `C:\NM-Server\product3d-e2e` باز می‌کند و کارِ `p3d-e2e` را در NM-Autopilot ثبت می‌کند (`/root/gpu-node/pc-add-job.sh`)؛ پس از `e2e.done` نتیجه‌ها را به `$S/real/` می‌آورد و فایلِ cron ِ خودش را برمی‌دارد. هیچ چیزی روی PC پاک یا ری‌استارت نمی‌شود.
- `e2e.ps1` — کارِ پنهانِ SYSTEM روی PC: پایتونِ `venvs/product3d` را پیدا و `p3d_e2e.py` را اجرا می‌کند (لاگ: `e2e.log`).
- `p3d_e2e.py` — برای هر عکس × موتورِ آماده یک ساختِ کامل (حذفِ پس‌زمینه، تصویر←سه‌بعدی، Blender، خروجی‌ها، رندر، QC) و نوشتنِ `summary.json` (امتیاز و حکمِ QC، شباهتِ سیلوئت، زمان‌ها)، `compare.jpg` (برگهٔ مقایسه) و `e2e.done`. نبودِ وزنِ TripoSR یا حافظهٔ کمِ کارت ⇒ بی `e2e.done` بیرون می‌رود تا دورِ بعدی دوباره امتحان کند؛ هیچ دانلودی نمی‌کند.
- `test_p3d_e2e.py` — آزمونِ واحد (بی GPU): یافتنِ موتورها و حالتِ «منتظر».

حافظهٔ کارت: پیش از اجرا Ollama و ComfyUI آزاد می‌شوند؛ اگر ComfyUI بیکار است ولی حافظه را نگه داشته بسته می‌شود (عاملِ NM دوباره روشنش می‌کند)؛ اگر ComfyUI کار دارد آزمون تا دورِ بعدیِ Autopilot صبر می‌کند.

۰۹/۲۸: ثبتِ ۰۹/۲۲ ِ کار آرگومان‌ها را از دست داده بود (فقط `-NoProfile` ⇐ PowerShell ِ بی‌کار)؛ با `add-job.ps1` ِ خودِ PC دوباره ثبت شد.

## اجرا

```
S=/root/stage/product3d-e2e bash tools/p3d_node_e2e/make_kit.sh
cp tools/p3d_node_e2e/when_pc_up.sh $S/ && echo '*/10 * * * * root '$S'/when_pc_up.sh >/dev/null 2>&1' > /etc/cron.d/nm-p3d-e2e
# نتیجه: $S/real/summary.json و compare.jpg ؛ لاگ: $S/pc.log
```
آزمون: `python3 -m unittest tools/p3d_node_e2e/test_p3d_e2e.py` (از ریشهٔ مخزن).

## دورها (۱۴۰۵/۰۹/۲۸)

هر دور پوشهٔ خودش را دارد و چیزی از دورِ دیگر را نمی‌نویسد: `/root/stage/product3d-e2e[-<دور>]` روی VPS ⇐ `C:\NM-Server\<همان نام>` روی PC، کارِ
`p3d-e2e[-<دور>]` در NM-Autopilot. `ENGINES=<موتورها>` در `make_kit.sh` فایلِ `e2e.json` را در کیت می‌گذارد؛ `p3d_e2e.py` تا نصبِ همهٔ آن موتورها منتظر
می‌ماند (`pick_engines`) و `e2e.done` را فقط وقتی می‌نویسد که هر موتور دستِ کم یک ساختِ موفق داشت. `when_pc_up.sh` نامِ پوشه، کار و فایلِ cron را از
نامِ پوشهٔ خودش می‌گیرد.

- دورِ ۱ (`product3d-e2e`): انجام شد ۰۹/۲۸ — نتیجه در `docs/product3d/README-fa.md` (بخشِ «آزمونِ واقعیِ سرتاسری»).
- دورِ `r2` (`ENGINES=triposr`): همان چهار عکس با نگاشتِ رنگِ تازه و سقف‌های QC.
- دورِ `hy` (`ENGINES=hunyuan`): موتورِ جایگزین، وقتی وزن‌هایش رسید.

```
S=/root/stage/product3d-e2e-r2 ENGINES=triposr bash tools/p3d_node_e2e/make_kit.sh && cp tools/p3d_node_e2e/when_pc_up.sh /root/stage/product3d-e2e-r2/
bash /root/stage/product3d-e2e-r2/when_pc_up.sh     # PC در دسترس ⇐ کیت + ثبتِ کار؛ دفعه‌های بعد ⇐ وضعیت؛ پس از e2e.done ⇐ نتیجه در real/
```
