# پوشهٔ product3d (سرورِ پردازش)

> راهنمای توسعه‌دهنده (فارسی). لولهٔ «عکس محصول ← مدلِ سه‌بعدی» روی گرهٔ GPU. توضیحِ کامل: [`docs/product3d/README-fa.md`](../../docs/product3d/README-fa.md). عاملِ گره این پوشه را با `product3d_jobs.py` (کنارِ `agent.py`) به کار می‌گیرد.

## نقشهٔ فایل‌ها

- `p3d_pipeline.py` — هماهنگ‌کنندهٔ لوله (فرایندِ مستقل با پایتونِ `venvs/product3d`): عکس‌ها ← موتور ← جهت‌یابی ← Blender ← QC ← بسته. پروتکلِ stdout: `NMPROGRESS`/`NMRESULT`/`NMERROR`.
- `p3d_prep.py` — چرخشِ EXIF، حذفِ پس‌زمینه (آلفای خودِ عکس > IS-Net از راهِ `photo_matting.Matter` > روشِ کلاسیکِ بی‌مدل)، بریدنِ مربعی، امتیازِ کیفیتِ عکس.
- `p3d_source.py` — پیش‌بررسیِ عکسِ منبع (خط‌نگاری، تصویرِ خالی، محصولِ خیلی کوچک، هم‌رنگِ پس‌زمینه) با متنِ فارسی؛ سایت پیش از صف و گره پیش از موتور همان را صدا می‌زنند.
  `p3d_qc.mesh_checks` و `solid_verdict` (پس‌بررسی): تختی، ضخامتِ میانگینِ جسم، تکهٔ جداافتاده و اختلافِ ابعاد؛ حکمِ تازهٔ `failed` = مدلِ خراب.
- `p3d_infer.py` — موتورها: `triposr` (MIT؛ پیش‌فرض)، `hunyuan` (Hunyuan3D-2 mini؛ شرطِ قلمرو)، `synthetic` (آزمون).
- `p3d_mesh.py` — numpy-only (در پایتونِ Blender هم کار می‌کند): PLY، ۲۴ چرخشِ مکعب، سیلوئت و IoU، yaw، نگاشتِ UV ِ متعامد، وزنِ دید، توپولوژی، تکه‌های متصل، پوششِ UV.
- `p3d_blender.py` — مرحله‌های Blender: `build` (پاک‌سازی، مقیاسِ واقعی، LOD، UV، پختِ آلبیدو از رنگِ رأس و عکس‌های تصویرشده و نرمال‌مپ، متریالِ PBR، خروجی‌ها)، `render` (استودیو؛ نگاشتِ رنگِ «Khronos PBR Neutral» برای رنگِ واقعیِ کالا — `product_color_management`)، `encode` (MP4)، `validate` (ورودِ دوبارهٔ خروجی‌ها).
- `p3d_qc.py` — سنجه‌ها، امتیاز، حکمِ فارسی، مشکل‌ها و پیشنهادها؛ `cap_verdict` سقفِ حکم با سیلوئتِ ضعیف، بافتِ سوراخ یا رنگِ غلط؛ `color_check` رنگِ مدل (رندرِ شفافِ روبه‌رو) را با عکس می‌سنجد (ΔE در Lab).
- `p3d_synth.py` — بطری و عکسِ ساختگی برای آزمون و `product3d.selftest`.
- `p3d_selftest.py` — `--env` (سنجشِ نصب برای bootstrap) و `--make-photo`.
- `setup_patch.py` — وصلهٔ idempotent: TripoSR (scikit-image به‌جای torchmcubes، rembg تنبل، پیکربندیِ DINO محلی) و Hunyuan (pymeshlab اختیاری با جانشینِ `MeshSet`؛ نشانگرِ `NM-PATCH2` — وصلهٔ قدیمیِ `pymeshlab = None` import را خراب می‌کرد)؛ `--wheels` چرخ‌های torch را پس از نصبِ درست پاک می‌کند.

آزادسازیِ کارت پیش از هر ساخت در `../product3d_jobs.py` (`free_vram`): موتورِ صوتی، Ollama، ComfyUI (`/free`) و `gpu-peers.json` از راهِ `MANAGER` ِ عامل، مثلِ رندرِ up3d.

مجوزِ کدهای بیرونی: TripoSR (MIT) و Hunyuan3D-2 (جامعهٔ Tencent) **وندور نمی‌شوند**؛ گره آن‌ها را از commit ِ پین‌شده دانلود می‌کند (`requirements.d/product3d*.json`).
