# معماریِ NMarketing (UpMarket) — راهنمای توسعه‌دهنده

> هدف این سند: کسی که با Claude Code کار نمی‌کند هم بتواند بفهمد پروژه چطور ساخته شده، یک درخواست از کجا به کجا می‌رود،
> کارهای پس‌زمینه چه‌اند، و «اگر خواستم X را عوض کنم، کدام فایل‌ها را باید ببینم».
> فهرستِ **همهٔ فایل‌ها و کارِ هر کدام**: [`FILES-fa.md`](FILES-fa.md). مستنداتِ محصولی/عمقیِ قدیمی‌تر (AI، خطِ ویدیو، دیتابیس، API):
> [`ARCHITECTURE.md`](ARCHITECTURE.md)، [`DATABASE.md`](DATABASE.md)، [`API.md`](API.md).
> هر پوشهٔ اصلی یک `README-fa.md` هم دارد. پیشرفتِ مستندسازیِ کد: [`DOCS-PROGRESS.md`](DOCS-PROGRESS.md).

## ۱. شکلِ کلی

NMarketing «کارمندِ فروش و بازاریابیِ هوش مصنوعی» برای فروشگاه‌های آنلاین است: فروشگاه و کاتالوگ ⇒ هوشِ محصول و بازار ⇒ تولیدِ
محتوا (عکس، کپشن، ویدیو، صدا، سه‌بعدی) ⇒ تأیید ⇒ انتشار ⇒ آمار؛ به‌علاوهٔ صندوقِ پیام، جذبِ مشتری، سایت‌ساز و ابزارهای مدیریتی.

```
                       اینترنت / مرورگر                               رایانهٔ GPU (ویندوز، بی IP ثابت)
                             │                                          ┌─────────────────────────────┐
                             ▼                                          │ processing/  (agent.py)      │
        ┌────────────── nginx :8040 ──────────────┐                     │  ComfyUI · Ollama · TTS ·    │
        │ /            → Next.js (website)  :3001  │                     │  ویرایشگرهای عکس/ویدیو/صدا   │
        │ /panel/      → فایل‌های ساخته‌شدهٔ React  │                     └──────────────▲──────────────┘
        │ /api /admin /3d … → gunicorn/Django :8041│  ◄── heartbeat/claim/finish (HTTP، Authorization: Node …)
        │ /static /media /3d/files → فایل مستقیم   │                                    │
        └───────────────┬──────────────────────────┘                                    │
                        ▼                                                                │
   Django 5 + DRF (backend/)  ───────────────►  Redis  ◄──► Celery (worker: celery / ai+gpu، beat)
     apps/*  (دامنه‌ها)                              │
     services/* (منطق و ادغام‌ها)  ───────►  SQLite data/db.sqlite3  +  data/studio.sqlite3
                        │
                        ├─► لایهٔ AI: services/ai ⇒ «نودِ محلی اول، Metis دوم»  (درگاهِ خروجی: services/egress)
                        ├─► صفِ ماندگارِ کارهای وابسته به نود: apps/compute (ComputeJob / deferred / park)
                        └─► سه‌بعدی: apps/up3d + up3d-engine (Blender، کارگرها)
```

- **پایگاه‌داده:** SQLite (WAL، `busy_timeout`) در `data/db.sqlite3`؛ اگر `DATABASE_URL` تنظیم باشد PostgreSQL. جدول‌های سایت‌ساز
  (`projects`، `code_generation`، `template_editor`، `ai_engine`، `project_importer`) در پایگاهِ دوم `data/studio.sqlite3` می‌نشینند
  (`backend/config/studio_router.py`).
- **زبان و منطقه:** فارسی، راست‌به‌چپ، تقویم جلالی، `TIME_ZONE=Asia/Tehran`. نوشته‌های رابط فارسی‌اند؛ نامِ فنی‌ها لاتین می‌مانند.
- **نسخه:** فایلِ `VERSION` (مثلاً 3.73) با `deploy/nm/bump-version.sh` بالا می‌رود؛ پنل و سایت آن را از `/api/v1/version/` نشان می‌دهند.

## ۲. نقشهٔ پوشه‌های سطحِ بالا

| پوشه | چیست |
|---|---|
| `backend/` | Django: `config/` (تنظیمات، URL، Celery، ادمین)، `apps/*` (هر دامنه یک اپ)، `services/*` (منطقِ مشترک و ادغام با بیرون)، `templates/`، `tools/` |
| `frontend/` | پنلِ React + Vite + TypeScript (`src/`، `tests/`)؛ ساختِ آن زیرِ `/panel/` سرو می‌شود |
| `website/` | سایتِ عمومی Next.js (App Router، فارسی/انگلیسی، سئو) |
| `processing/` | بستهٔ «سرورِ پردازش» که روی رایانهٔ GPU اجرا می‌شود (`agent.py`، `START.bat`، `Update.bat`، کارگرهای ASR/TTS/ComfyUI) |
| `up3d-engine/` | هستهٔ ویدیوی سه‌بعدی: `up3d/` (پایتون)، `engine/` (Blender)، `assets/`، کارگرهای ویندوز |
| `motion/` | جعبه‌ابزارِ Remotion برای «استودیوی موشن» (قالب‌ها و رندر) |
| `deploy/` | نصب، systemd، nginx، ابزارهای عملیات، دامنه/SSL، autopush، مبدلِ c21، شبیه‌سازیِ نود |
| `docs/` | مستندات (معماری، API، دیتابیس، طراحی‌ها، راهنماهای عملیات) |
| `scripts/` | اسکریپت‌های کمکیِ توسعه/ساخت |
| `data/` ، `logs/` ، `models/` ، `venv/` | **در git نیستند**: دیتابیس‌ها و فایل‌های کاربران، لاگ‌ها، مدل‌های محلی، محیطِ پایتون |
| `tools/` | ابزارهای مخزن، از جمله `check_comments_only.py` (اثباتِ «فقط کامنت») |

## ۳. مسیرِ یک درخواست (HTTP)

1. مرورگر به nginx (پورت 8040) می‌رسد (`deploy/nm/nginx-port_8040.conf`):
   - `/` ⇒ Next.js روی `127.0.0.1:3001` (سرویس `nm-website`)؛
   - `/panel/` ⇒ فایل‌های `frontend/dist/` (SPA؛ `index.html` بدونِ کش)؛
   - `/api/…`، `/admin/`، `/3d/`، `/compute/`، `/healthz`، `/readyz`، `/metrics` ⇒ gunicorn روی `127.0.0.1:8041` (سرویس `nm-web`)؛
   - `/api/v1/jobs/<id>/stream/` ⇒ همان gunicorn با تنظیماتِ بدونِ بافر (SSE)؛
   - `/static/`، `/media/`، `/3d/files/` ⇒ مستقیم از دیسک.
2. Django (`backend/config/urls.py`) نشانی را به `apps/<اپ>/urls.py` می‌دهد؛ همهٔ API ها زیرِ `/api/v1/…` هستند. مستنداتِ زندهٔ OpenAPI: `/api/docs/`.
3. **View ها نازک‌اند** (اعتبارسنجی + اجازه)؛ کارِ واقعی در `apps/<اپ>/services.py` و `backend/services/*` است.
4. احراز هویت: JWT (`rest_framework_simplejwt`)، سرآیند `Authorization: Bearer …`؛ پنل توکن را در localStorage دارد و `frontend/src/api/client.ts`
   روی 401 با `/api/v1/auth/refresh/` تازه‌اش می‌کند. گره‌های پردازش با `Authorization: Node <token>` (`apps/compute/api.py`)، کارگرهای سه‌بعدی با توکنِ خودشان.
5. **مستأجر (tenant):** `Store` (فروشگاه) مرزِ داده است؛ هر queryset و اجازه باید به فروشگاهِ کاربر محدود شود (`apps/stores`). بخش‌های «فقط کارکنان»
   (سرورهای پردازش، پراکسی، دامنه، جذب مشتری، …) در سرور هم بررسی می‌شوند، نه فقط در منو.
6. پاسخ به پنل می‌رسد؛ برای کارهای بلند پنل `POST` می‌کند، یک `Job` می‌گیرد و پیشرفت را با SSE (یا polling) دنبال می‌کند.

## ۴. جریانِ یک کارِ هوش مصنوعی (از دکمه تا نتیجه)

```
پنل: POST /api/v1/…  ──►  view  ──►  ساختِ Job (apps/jobs: ماشینِ حالت + پیشرفت)  ──►  Celery task (صفِ ai یا gpu)
                                                                                          │
                                                          services/ai (درگاهِ واحد: هیچ فراخوانیِ مستقیم به مدل در اپ‌ها نیست)
                                                          │  سیاستِ داده‌ی فروشگاه؟ ⇒ مسیریابِ مدل ⇒ نمونهٔ پرامپتِ نسخه‌دار
                                                          ├─ نودِ محلیِ GPU روشن است؟ ⇒ ComputeJob در apps/compute؛ نود claim می‌کند، اجرا و upload/finish
                                                          ├─ نود خاموش است؟ ⇒ کار «ماندگار» در صف می‌ماند (deferred/park) و با روشن‌شدنِ نود اجرا می‌شود
                                                          └─ یا سرویسِ ابریِ Metis (از راهِ services/egress، با پراکسیِ هر سرویس)
                                                          │
                              نتیجه ⇒ ردیفِ دیتابیس + فایل (UUID) ⇒ Job کامل ⇒ SSE به پنل ⇒ پنل صفحه را تازه می‌کند
```

- **نودِ GPU از ۱۴۰۵/۰۸ به بعد گاهی هفته‌ها خاموش است**؛ پس هیچ کارِ وابسته به نود نباید منتظرش بماند: یا در صفِ ماندگار می‌ماند، یا پیامِ «در صف» می‌دهد
  (`frontend/src/components/QueuedAi.tsx`، `apps/compute/deferred.py`، `park.py`، `tonight.py`، و زمانِ مجازِ اجرا در `rules.py`).
- پرامپت‌ها نسخه‌دارند (`services/ai/prompts/`) و هر درخواست در `AIRequest` ثبت می‌شود؛ خروجیِ ماشینی همیشه JSON ساختاریافته با اعتبارسنجی/ترمیم است.
- مسیریابیِ مدل: `services/ai/router.py` (`TASK_REASONING`، `RESEARCH`، `VISION`، `CODE`) و اولویتِ سرویس‌دهنده‌ها از پنل (`/ai/priority/`).

## ۵. کارهای پس‌زمینه (Celery + systemd)

| سرویس systemd | چه می‌کند |
|---|---|
| `nm-web` | gunicorn (۲ worker × ۸ نخ) روی :8041؛ `nm-reload` بازنشانیِ بی‌وقفه |
| `nm-celery` | صفِ `celery` (کارهای دقیقه‌ای/نگهداری؛ ۴ نخ) |
| `nm-celery-node` | صف‌های `ai` و `gpu` (کارهای وابسته به نود و همهٔ کارهایی که منتظرِ مدل می‌مانند؛ ۱۶ نخ) — ری‌استارتش وسطِ کارِ نود کار را نیمه می‌گذارد |
| `nm-celery-beat` | زمان‌بندِ دوره‌ای (برنامه در `data/celerybeat-schedule`) |
| `nm-website` | Next.js روی :3001 |
| `nm-up3d-orchestrator` | `manage.py up3d_orchestrator`: برنامه‌ریزی/پیش‌پردازش/QC/مونتاژِ کارهای سه‌بعدی |
| `nm-up3d-worker` | کارگرِ رندرِ CPU روی خودِ سرور (پیش‌نمایش)؛ رندرِ سنگین روی کارگرهای GPU |
| `nm-git-autopush.timer` | هر ۶ ساعت کد را به مخزنِ عمومیِ GitHub می‌فرستد |

کارهای دوره‌ای (`CELERY_BEAT_SCHEDULE` در `backend/config/settings.py`): انتشارِ پست‌های زمان‌بندی‌شده (هر ۶۰ ثانیه)، آزادسازیِ رزروهای منقضی، جمع‌آوریِ عملکردِ پست‌ها،
تلاشِ دوبارهٔ پاسخ‌های ناموفقِ AI به مشتری، و `apps.compute.tasks.maintenance` (هر ۶۰ ثانیه: autopilot، خودآزمون، بیدارکردنِ کارهای parked). مسیریابیِ صف‌ها: `CELERY_TASK_ROUTES`.
اگر Redis در دسترس نباشد `CELERY_TASK_ALWAYS_EAGER=auto` کارها را داخلِ همان درخواست اجرا می‌کند (فقط برای توسعه).

کارهای عملیاتِ سرور (cron از `deploy/nm/ops/nm-ops.cron`، ساعت‌ها به UTC): نگهبانِ `/healthz` هر ۲ دقیقه (`nm-watchdog`)، بکاپِ شبانه (`nm-backup`)،
پاک‌سازیِ tmp (`nm-tmp-sweep`) و آزمون‌های شبانه (`nm-nightly-tests`؛ خروجی `data/test-report.json`).

## ۶. سرورِ پردازش (نودِ GPU)

برنامهٔ `processing/agent.py` روی رایانهٔ ویندوزِ دارای GPU اجرا می‌شود (`START.bat`؛ به‌روزرسانی با `Update.bat`؛ داده‌ها در `NMarketing-data` جدا از کد).
نود همیشه **خودش به سایت وصل می‌شود** (heartbeat ⇒ claim ⇒ دریافتِ بستهٔ کار ⇒ progress ⇒ upload ⇒ finish) و نیازی به IP ثابت ندارد؛ پروتکل در
`backend/apps/compute/api.py`. هر نوعِ کار (kind) یک ماژول در `processing/*_jobs.py` دارد (ویرایش، ASR، ComfyUI، موشن، چندزاویه، آباگرام، …).
ثبتِ نودِ تازه، دانلودِ مدل‌ها، دستورها، خودآزمون و «برنامهٔ زمانیِ پردازش» همه از پنل (`frontend/src/features/tools/compute`) انجام می‌شود.

**برنامهٔ زمانیِ پردازش** (۱۴۰۵/۰۹/۱۵؛ جایگزینِ صفحهٔ یک‌شبهٔ «امشب»): هر دستهٔ کارِ سنگین (دانلود، رندر، متنِ هوشمند، صدا، ویدیو) برای هر فروشگاه (یا پیش‌فرضِ سراسری)
یک قاعدهٔ زمانی دارد — `ProcessingRule` در `apps/compute/models_rules.py`، منطق در `apps/compute/rules.py`، API در `views_rules.py` (`/api/v1/compute/schedule/…`، فقط کارکنان).
حالت‌ها: همین الان · امشب · فردا شب · تاریخ و ساعتِ مشخص · هر شب بین دو ساعت · فقط وقتی سرورِ پردازش بیکار است · (فقط دانلود) فقط دستی؛ همه به وقتِ تهران.
پیش‌فرضِ دانلود «فقط دستی» است (هیچ دانلودی خودکار شروع نمی‌شود؛ دانلودی که کاربر با دکمه می‌زند همان لحظه شروع می‌شود)؛ بقیه «همین الان».
اجرا: `services.claim()` کارهای دستهٔ بسته را به گره نمی‌دهد (`rules.gate`)، `queue._wait_reason` دلیلِ انتظار را می‌گوید، heartbeat به عاملِ گره بلوکِ `downloads`
(با کلیدهای `manual`/`allowed`/`next_open`) می‌دهد. کارِ سیستمی (آزمونِ خودکار، به‌روزرسانی) و کاری که کاربر صریحاً «الان» زده (`released_at`) معاف است.
پنل: زبانهٔ «برنامهٔ زمانی» در بخشِ «سرورهای پردازش» (`/tools/compute/schedule`، `features/tools/compute/rules/`)؛ نشانیِ قدیمیِ `/tools/compute/tonight` به آن هدایت می‌شود.
پیشرفتِ روشن‌شدنِ سرور (چک‌لیست، به‌روزرسانی ⇒ نصب ⇒ آزمون ⇒ کارهای منتظر) همان‌جا پایینِ صفحه است (`/api/v1/compute/startup/`؛ `tonight.py`).
چند سرورِ پردازش (۱۴۰۵/۰۹/۱۶): هر سرورِ فعال (مثلاً دو کامپیوترِ گرافیکی) کارتِ خودش را در بخشِ پیشرفت دارد؛ `/api/v1/compute/startup/` فهرستِ `nodes` (روشن/خاموش، آخرین دیدن، نسخه) را می‌دهد و `?node=` گرهٔ نمایش را انتخاب می‌کند. کارها به هر سرورِ روشنی می‌روند و سرورِ خاموش هیچ‌چیز را منتظر نگه نمی‌دارد.
بازهٔ میان‌بُرِ ۰۴:۰۰-۰۴:۰۱ (دانلودِ خودکار نشود) در دادهٔ تنظیمات هم به بازهٔ شبانهٔ عادی بازنشانی شد (`compute/migrations/0011`).
شبیه‌سازیِ این زنجیره بدونِ نودِ واقعی: `deploy/node/sim/`.

## ۷. سایتِ عمومی (`website/`)

Next.js با App Router: فارسی در ریشه (`middleware.ts` ⇒ rewrite به `/fa`) و انگلیسی با `/en`. متن‌ها در `lib/*.ts` و `copy.ts`ها، و محتوای ویرایش‌پذیر
(قیمت‌ها، نمونه‌کارها، وبلاگ، FAQ، صفحه‌های سئو) از API ِ Django می‌آید (`apps/cms`، `apps/billing`) با پشتیبانِ نسخهٔ همراهِ کد. `app/api/revalidate` با
وب‌هوکِ ادمین کشِ صفحه‌ها را تازه می‌کند. تحلیلِ درونی (`lib/track.ts`) رویدادها را به `/api/v1/events/` (اپ `marketing`) می‌فرستد.

## ۸. پنلِ مدیریت (`frontend/`)

SPA با React 18 + TypeScript + Vite + Tailwind 4، زیرِ `/panel/` (`vite.config.ts: base="/panel/"`). همهٔ مسیرها فقط در `src/App.tsx` تعریف می‌شوند؛
منوی کناری از `src/features/panel/registry.ts` ساخته می‌شود (کلیدهایش با `backend/apps/panel/registry.py` یکی است) و ادمین می‌تواند هر صفحه را از «پرچم‌ها» خاموش کند.
هر دامنه یک پوشه زیرِ `src/features/` است؛ کارهای مشترک در `components/` (اجزا)، `hooks/` و `api/client.ts`. آزمون‌های منطقِ خالص (بدونِ مرورگر) در
`frontend/tests/` با esbuild + node اجرا می‌شوند. جزئیات: `frontend/src/README-fa.md`.

## ۹. استقرار و پیکربندی

- **نصب/به‌روزرسانی:** `bash deploy/nm/install.sh` (idempotent): venv، `backend/.env` از `deploy/nm/env.production`، migrate، کاربرِ admin، ساختِ پنل و سایت، واحدهای systemd و nginx.
  مدیریتِ روزمره: `deploy/nm/nm.sh status|restart|stop|start|logs [web|celery|beat|website|3d]|update`.
- **پیکربندی از محیط می‌آید**، نه از کد: `backend/.env` (بارگذاری‌شده **بدونِ override**؛ متغیرِ محیطیِ فرایند مقدم است)، `deploy/nm/ai.env` (کلیدِ API ِ AI)،
  `website/.env.production.local`، `data/up3d-worker.env`. کلیدهای اصلیِ `.env`: `SECRET_KEY`، `DEBUG`، `ALLOWED_HOSTS`، `CSRF_TRUSTED_ORIGINS`، `REDIS_URL`، `SQLITE_PATH`
  (یا `DATABASE_URL`)، `MEDIA_ROOT`، `NM_DATA_DIR`، `UP3D_ROOT`/`UP3D_DATA`، `PUBLIC_BASE_URL`، `PANEL_URL`، `WEBSITE_URL`، `WEBSITE_REVALIDATE_SECRET`، `EMAIL_*`،
  `AI_MODE_TEXT/IMAGE/VIDEO`، `COMFYUI_BASE_URL`، `FFMPEG_BIN`. **هیچ رازی در git نمی‌رود** (`backend/.env`، `deploy/nm/ai.env`، `website/.env*`، `data/` در `.gitignore` و autopush حذف می‌شوند).
- **دامنه و SSL:** `deploy/nm/nm-domain.sh example.ir --www` (اول `--dry-run`)؛ راهنما: `docs/deploy/domain-fa.md`.
- **بکاپ:** شبانه (`nm-backup`: دیتابیس‌ها با `sqlite3 .backup`)؛ پیش از هر migration یک بکاپِ دستی بگیرید.
- **آینهٔ عمومی:** `deploy/nm/git-autopush.sh` پوشهٔ `site-server/` (همین مخزن) و `processing-server/` را به `maniUZqqz/Qasem` می‌فرستد؛ **مخزن عمومی است** — داده یا راز نگذارید. **ساخت‌های سایت و پنل هرگز در آینه نمی‌مانند** (دورِ دومِ لفت‌اوور): `website/.next*` (از جمله `.next.prev-*` و `.next.failed-*`) و `frontend/dist.*` هم از rsync کنار گذاشته می‌شوند و اگر در اجراهای پیشین رفته باشند در هر اجرا از آینه پاک می‌شوند (rsync بدونِ `--delete-excluded` چیزِ مستثنی را پاک نمی‌کند، پس پاک‌سازیِ صریح هم هست)؛ آزمون: `apps.common.tests_autopush_mirror`. پوشهٔ بازگشتِ ساخت را بیرون از درختِ اجرا نگه دارید (مثلاً `/root/backups/<کار>/`)، نه کنارِ `website/.next`.
- **آزمون:** `cd backend && ../venv/bin/python -X utf8 manage.py test apps.<اپ> --noinput` (آزمون‌ها `tests*.py` کنارِ هر اپ‌اند)؛ پنل: `npx tsc --noEmit -p .` و `frontend/tests/`؛
  سایت: `npx tsc --noEmit`. چک‌لیستِ کامل: `docs/VERIFICATION.md`.

## ۱۰. اگر خواستید X را عوض کنید ⇐ این فایل‌ها

| می‌خواهید … | ببینید |
|---|---|
| یک **صفحهٔ تازه در پنل** بگذارید | `frontend/src/features/<دامنه>/…` + مسیر در `frontend/src/App.tsx` + منو در `features/panel/registry.ts` + کلیدِ هم‌نام در `backend/apps/panel/registry.py` |
| **رنگ/تم/ظاهرِ کلی** پنل | `frontend/src/index.css`، `components/ui.tsx`، `components/Icon.tsx` |
| یک **API تازه** (اندپوینت) | `backend/apps/<اپ>/urls.py` + `views*.py` + منطق در `services.py`؛ اگر اپِ تازه است در `config/urls.py` و `INSTALLED_APPS` (`config/settings.py`) ثبت شود؛ سپس `docs/API.md` |
| **مدلِ داده** تازه / فیلد تازه | `backend/apps/<اپ>/models*.py` + `manage.py makemigrations` + بکاپِ پیش از `migrate`؛ ادمین: `admin.py` |
| **منوی ادمینِ Django / نام‌های فارسیِ مدل‌ها** | `backend/config/admin_site.py`، `admin_labels.py`، `admin.py` هر اپ |
| یک **کارِ پس‌زمینهٔ دوره‌ای** | تابعِ task در `apps/<اپ>/tasks.py` + مدخل در `CELERY_BEAT_SCHEDULE` (`config/settings.py`) + صفِ آن در `CELERY_TASK_ROUTES` |
| **مدل/پرامپتِ AI** عوض شود | `backend/services/ai/router.py`، `services/ai/prompts/`، `priority.py`؛ تنظیمِ زنده از پنل ⇒ ادمین ⇒ هوش مصنوعی (`/ai/priority/`) |
| یک **نوعِ کارِ تازه برای نودِ GPU** | `processing/<نام>_jobs.py` (ثبت در `HANDLERS` ِ `agent.py`) + سمتِ سایت در `apps/compute` (و کدِ اپ مربوط) + به‌روزرسانیِ نسخهٔ بستهٔ پردازش |
| **ادیتورِ ویدیو** | منطق/رندرِ سرور: `backend/services/editing/`؛ مرورگر: `frontend/src/features/content/video/manual/` (مدلِ پروژه `model.ts` باید با سرور هم‌شکل بماند) |
| **ادیتورِ عکس** | سرور: `backend/apps/photoedit/` ؛ مرورگر: `frontend/src/features/content/photo/` (حرفه‌ای: `pro/` با شیدرهای WebGL) |
| **سایتِ عمومی**: متن/صفحه/قیمت | `website/app/[locale]/…`، `website/lib/*`؛ دادهٔ ویرایش‌پذیر ⇒ ادمینِ Django (`apps/cms`)؛ قیمت ⇒ پلن‌ها در `apps/billing` |
| **زبان/ریدایرکتِ سایتِ عمومی** | `website/middleware.ts`، `website/lib/i18n.ts`، `website/next.config.mjs` |
| **پورت/مسیرهای nginx** | `deploy/nm/nginx-port_8040.conf` (سپس `nginx -t && nginx -s reload`) |
| تنظیمِ یک **سرویس systemd** (نخ‌ها، پورت) | `deploy/nm/nm-*.service` ⇒ `systemctl daemon-reload` ⇒ `nm-reload` یا `systemctl restart …` |
| **زمان‌بندیِ بکاپ/نگبان/آزمون‌های شبانه** | `deploy/nm/ops/nm-ops.cron` و اسکریپت‌های کنارش (نصب: `install-ops.sh`) |
| **دامنه و HTTPS** | `deploy/nm/nm_domain.py` (و `nm-domain.sh`) |
| **متغیرِ محیطیِ تازه** | خواندن در `backend/config/settings.py` (`os.getenv`) + نمونه در `deploy/nm/env.production` + ذکر در همین سند |
| **پراکسی/VPN برای یک سرویسِ بیرونی** | `backend/services/egress/` و `backend/apps/egress`؛ پنل ⇒ ابزارها ⇒ «پراکسی و VPN» |
| **اعلان/پیام به کاربر** (ایمیل/پیامک/تلگرام) | اپِ مربوط (`apps/customers`، `apps/inbox`، `apps/growth_engine`، `apps/mobile`)؛ **ارسال به آدم‌های واقعی فقط وقتی مالک روشن کرده** |
| **کنترل بازدید و بازخورد مارکتینگ** (چه کسی آمد، از کدام کمپین/QR، قیف، اتریبیوشن، هشدارِ تلگرام، یادآوریِ پرداختِ ناتمام) | بسته‌ٔ `nm_insight` (middleware + ادمینِ فارسی `/admin/nm_insight/`) + چسبِ NM در `backend/apps/insight_hooks/` (رویدادها، آداپتورها، ردیابِ سایت‌های منتشرشده، API ِ «آزمایش A/B» `ab_api.py` + صفحهٔ پنل `frontend/src/features/marketing/ab/` در `/tools/ab`)؛ ردیابِ ۱٫۱٫۵ شناسهٔ بازدیدِ اول را خودش می‌سازد (بدونِ «بازدیدکنندهٔ شبح»)؛ متنِ «سیاست کوکی‌ها»ی سایتِ عمومی (`website/lib/legal.ts`) با کوکی‌های واقعی هم‌خوان و `/favicon.ico` به `/icon` ریدایرکت می‌شود؛ فایلِ GeoIP مشترکِ سه پروژه است (`/var/lib/nm-insight-geoip/`، یک تایمرِ ماهانه)؛ تنظیم: انتهای `backend/config/settings.py`؛ راهنما: `docs/insight-fa.md` |
| **تجارت، واردات، صادرات** (پرونده و مرحله‌ها، ماشین‌حساب‌ها، اسناد PDF، ارز و تعهد، نمایشگاه/استعلام/گمرک/هزینه/بازار، آموزش) | `backend/apps/trade/` ([`README-fa.md`](../backend/apps/trade/README-fa.md)، [`docs/trade/`](trade/DESIGN-fa.md)): مدل در `models_*.py`، قاعده در `calc.py`/`stages.py`/`services*.py`، API در `views*.py`، محتوا در `learn_*.py`؛ رابط در `frontend/src/features/trade/` ([`README-fa.md`](../frontend/src/features/trade/README-fa.md)، [`docs/trade/UI-fa.md`](trade/UI-fa.md)) |
| **ساختِ فروشگاه از روی سایتِ مالک** (خزشِ مؤدبانه ⇒ فروشگاه، برند، مهم‌ترین محصول‌ها با سایز/کدِ فشرده و عکسِ سبک؛ بی‌قیمتِ ساختگی) | `backend/apps/site_import/` (`crawler.py` ⇒ `snapshot.py` ⇒ `lean.py` ⇒ `importer.py`)؛ فرمان `manage.py site_store_import`؛ API `/api/v1/site-import/`؛ کارتِ داشبورد `frontend/src/features/stores/SiteImportCard.tsx`؛ شرح: `docs/site-import-fa.md` |
| **برنامهٔ بازاریابیِ «خط‌های محصول»** (برای هر دستهٔ اصلی پوستر، ریلز، کپشن، کاتالوگ؛ GPU در صفِ ماندگارِ نود) | `backend/apps/mktplan/lines.py` + تولیدکننده‌های `line_*` در `producers.py` + `planner.ensure_plan(key="lines")`؛ `manage.py marketing_plan_run --plan lines`؛ پنل: زبانهٔ «خط‌های محصول» در صفحهٔ برنامهٔ بازاریابی |
| **قیمتِ منتشرنشده («استعلام قیمت»)** در کاتالوگ/ارائه/کارتِ محصول (قیمتِ صفر + یادداشتِ «استعلام» ≠ رایگان) | `backend/apps/products/pricing.py` ⇐ `design_studio/products.py` (snapshot)، `catalog_pages.py`/`deck_slides.py` (`price_note`)، `mktplan/producers.py` (`apply_inquiry`)، پنل: `frontend/src/features/products/pricing.ts` |
| **اصلاحِ محتوای قدیمیِ برنامه‌های بازاریابی** پس از رفعِ ایرادِ سازنده (فقط دست‌نخورده‌ها؛ idempotent) | `backend/apps/mktplan/repair.py` + `manage.py mktplan_repair --store <id>`؛ شرح: `docs/marketing-plan.md` |
| **نقشِ شخصیتِ دیداریِ خودکار** (فروشنده/مربی/آشپز/پیک/مشاور از حوزهٔ کار) | `backend/apps/brandchar/services.py` (`suggest_role`) ⇐ `mktplan/producers.py` (`p_character`) |
| **نامِ فارسیِ برند** در کپشن/هشتگ/کاتالوگ/ارائه/پوستر (`Store.brand_name_fa`؛ نامِ لاتین فقط برای نشانی/لوگو) | `backend/apps/stores/brand.py` (`display_name`) + `models.py` + پنل: «پروفایل برند ⇐ نامِ فارسیِ برند»؛ `mktplan/facts.py` (`brand`) ⇒ `drafts.py`، `lines.py`؛ طراحی: `design_studio/brand.py` |
| **جای‌گیرِ «[…]»ِ پیش‌نویس‌ها** (پرشدن از دانشِ برند، «نیازمندِ شما»، بسته‌بودنِ تأیید) | `backend/apps/mktplan/knowledge.py` + `slots.py` + `drafts.py` (قالبِ هر قالب) + `views.py` (۴۰۹ هنگامِ تأیید) |
| **جابه‌جاییِ تاریخِ برنامه** (بی‌دورریختنِ محتوا؛ دکمهٔ «برنامه را از این روز شروع کن») | `backend/apps/mktplan/shift.py` + `views.py` (`action=shift|merge`) + پنل: `features/marketing/MarketingPlanPage.tsx` |
| **لینکِ ردیابی‌شدهٔ `/go/<شناسه>/`** برای هر کارِ برنامه | `backend/apps/mktplan/tracking.py` (لینکِ `nm_insight`؛ UTM؛ `PUBLIC_BASE_URL`) + گامِ `links` در `repair.py` |
| **عقب‌نشینی/صف/اولویتِ هوش مصنوعیِ پس‌زمینه** (پولیشِ خودکار) | `backend/services/ai/background.py` + `routing.py` (`_call_local`) + `ollama_remote.py` + `apps/compute/services.py` (`enqueue(reuse_inflight)`) + `apps/mktplan/ai.py`، `runner.py` (`polish_item`، `tick`) |
| **صفِ تولیدِ فروشگاه** (کارهای منتظرِ GPU از همهٔ بخش‌ها) | `backend/apps/jobs/queue_overview.py` + `GET /api/v1/stores/<id>/queue-overview/` + پنل: `features/content/ProductionQueuePage.tsx` |
| **کاتالوگ: پشتِ جلدِ لمس‌شدنی با QR، جدولِ سایز و کدِ هر خانواده، فهرست/دربارهٔ پرتر** | `backend/apps/design_studio/catalog_pages.py` (`back`، `size_table`، `toc`) + `products.py` (`size_table`) + `qr.py` + `brand.py` (`contacts`) |
| **قالبِ صفحهٔ فرود بر پایهٔ نوعِ فروشگاه** (فروشگاهِ کالا ≠ SaaS) | `backend/apps/design_studio/ui_doc.py` (`is_product_shop`، `shop_blocks`) |
| **تراز بلندیِ گویندهٔ ذخیره‌شده** (−۱۸ LUFS، قله ≤ −۱ dBFS) | `backend/services/audio/loudness.py` ⇐ `studio.py` (`_level`)؛ گفتارهای قدیمی: `manage.py audio_normalize --store <id>` |
| **رمزِ مدیرِ بیرونِ درختِ پروژه** | `backend/apps/accounts/management/commands/nm_rotate_admin_password.py` + `deploy/nm/install.sh` |
| یک **آزمون** | کنارِ همان اپ: `backend/apps/<اپ>/tests_*.py`؛ پنل: `frontend/tests/*.test.ts(x)` |

## ۱۰ب. دورِ «آمادگیِ بازار» (۱۴۰۵/۰۹/۱۴)

آزمونِ بازارِ چغر و ABAone (`/root/stage/market-test-1205/REPORT.md`) چند ایرادِ عمومی نشان داد؛ همه در کدِ NM و برای هر فروشگاه رفع شده (هیچ‌چیز به شناسهٔ فروشگاه وصل نیست):

1. **نامِ فارسیِ برند** (`Store.brand_name_fa`، مهاجرتِ `stores.0013`): کپشن، هشتگ (`#اباوان`)، امضا، کاتالوگ، ارائه و پوستر نامِ فارسی را می‌نویسند؛ توضیحِ فروشگاه بی‌جملهٔ تکراری و بی‌تاریخِ میلادی ساخته می‌شود (`fatext.dedupe_text`، `jalalize_iso_dates`).
2. **جای‌گیرِ «[…]»**: پرسش‌وپاسخ/قدم‌های «دانشِ برند» به‌جای جای‌گیر می‌آید (`knowledge.py`)؛ فقط چیزی که مالک می‌داند می‌ماند و کار «نیازمندِ شما» می‌شود و تأییدش ۴۰۹ می‌دهد (`slots.py`).
3. **شمارِ خط‌ها**: شمارِ «n خانواده، m کد» در متنِ هر کارِ خط با `meta.line` همگام می‌ماند (`lines.sync_numbers`؛ ریشهٔ «۳۱۸ به‌جای ۳۲۵»: متنِ ریلز/کاتالوگ پس از اصلاحِ آمار تازه نمی‌شد).
4. **هوش مصنوعیِ پس‌زمینه** (`services/ai/background.py`): پولیش در صفِ گره می‌ماند (نه شکست در ۴۵ ثانیه)، اولویتِ ۸۰ پس از تعاملی‌ها (۵۰)، درخواستِ یکسانِ در صف دوباره صف نمی‌شود، عقب‌نشینیِ پلکانیِ ۱۵/۴۵/۱۲۰/۳۶۰/۷۲۰ دقیقه پس از شکست، «همان قالب» ⇒ `ai_wait` پاک نمی‌شود، «گره سرگرم» شکست نیست، مدارِ ۴۰۲ یک ساعت باز می‌ماند، مدلِ «شبح» (`does not support generate`) مثلِ «نصب نیست» است.
5. **تقویم**: `shift.py` برنامه را از هر تاریخ شروع می‌کند (محتوا و پیوندها دست‌نخورده)؛ دو برنامهٔ هم‌زمان هشدار و «هم‌آهنگ‌کردن» دارند.
6. **طراحی**: پشتِ جلدِ کاتالوگ با برچسبِ فارسی، پیوندِ لمس‌شدنیِ لاتین و QR؛ صفحهٔ «جدولِ سایز و کد» برای هر خانواده (از دادهٔ ثبت‌شدهٔ محصول)؛ فهرست و «دربارهٔ ما» پرتر؛ ارائه با آمارِ واقعیِ سایت و مقایسهٔ بی‌ویژگیِ داخلی؛ صفحهٔ فرودِ فروشگاهی برای فروشگاهِ کالا.
7. **اندازه‌گیری و صف**: لینکِ `/go/<شناسه>/` برای هر کار (UTM + `nm_insight`)، «صفِ تولید» همهٔ کارهای منتظرِ GPU را می‌شمارد، تراز بلندیِ گفتار، رمزِ مدیرِ فقط-root.

«پولیش‌شدهٔ بی‌اثر»: پولیشِ قدیمی خروجیِ بی‌تغییر را هم «انجام‌شده» می‌گرفت؛ گامِ `drafts` (`repair.noop_polish`) آن‌ها را با قالبِ تازه می‌سازد و دوباره در صفِ پولیش می‌گذارد؛ بازنویسیِ واقعی می‌ماند.

اصلاحِ محتوای موجودِ فروشگاه‌ها: `manage.py mktplan_repair --store <id>` (گام‌های تازه: `brand`، `drafts`، `linesync`، `docs`، `visuals`، `links`)؛ هیچ‌چیز منتشر یا فرستاده نمی‌شود.

## ۱۰پ. دورِ «اصلاحِ بازار» (۱۴۰۵/۰۹/۱۶)

بازبینیِ مستقل پس از دورِ بالا چند باقی‌ماندهٔ عمومی را نشان داد؛ همه در کدِ NM رفع شد (هیچ‌چیز به شناسهٔ فروشگاه وصل نیست):

1. **کپشنِ «پولیش‌شدهٔ» قدیمیِ خط‌ها**: `repair.fix_linesync` متنی را که فقط همان قالبِ قدیمی (نشانهٔ «از طریقِ استعلام»، یا `noop_polish`) است دوباره از قالبِ امروز می‌سازد و `polished` را برمی‌دارد تا هوش مصنوعی دوباره پولیشش کند؛ تغییرِ `meta.line` (صفحهٔ محصولِ شاخص، یادداشتِ ستون‌های مرتبِ فارسی) حتی بی‌تغییرِ متن ذخیره می‌شود؛ `mktplan_verify` بررسیِ `caption_stale` دارد.
2. **نامِ فارسیِ برند بیرون از برنامه**: `stores/brand_sync.py` (`persianize_store_texts`) توضیحِ محصول‌ها، دانشِ برند (جز خطِ «یادداشتِ مالک»)، پاسخِ آماده، ارسالِ گروهیِ پیش‌نویس، کارتِ کمپین، کپشنِ ذخیره‌شده، ایده، عنوانِ عکسِ کتابخانه و نامِ شخصیتِ قفل‌نشده را فارسی می‌کند؛ از گامِ `brand` و پس از تغییرِ `brand_name_fa` در API صدا زده می‌شود؛ ورودِ از سایت (`importer`) از اول نامِ فارسی را می‌نویسد؛ کارتِ کمپینِ برنامه با نامِ فارسی ساخته می‌شود (`producers._plan_campaign`، کارتِ لاتینِ قدیمی همان کارت است). `mktplan_verify` بررسیِ `brand_texts` دارد.
3. **لینکِ ردیابی**: مقصدِ نگرانیِ «سایز و کد» صفحهٔ محصولِ همان خط است (`tracking.landing_for(variant)`)؛ ارسالِ گروهیِ پیش‌نویسِ پیامک همان متنِ کار را با لینکِ ردیابی به‌جای نشانیِ خام می‌گیرد (`tracking.sendable/sync_broadcasts`)؛ نشانیِ پایه آی‌پی/http/پورتِ خاص باشد هشدارِ فارسی در پنل و `mktplan_verify` می‌آید (`tracking.base_problem`؛ جایگزینی با دامنه: `PUBLIC_BASE_URL` + `mktplan_repair --only links`).
4. **رقم و قالب**: شماره‌گذاریِ قالب‌ها (`اسلاید ۲)`، `فریم ۳)`، `قدمِ ۱:`، `(۸۸ نویسه)`) و پیامِ جابه‌جایی فارسی است (`fatext.fa_text_digits`)؛ هر قالب قلاب و فراخوانِ خودش را دارد (`drafts.kind_hook/kind_cta`: کاروسل=شعار، استوری=پرسشِ نظرسنجی با دو نکتهٔ کوتاه، ریلز=پرسشِ گفتنی)؛ زاویهٔ «دعوت به شروع» پرسشِ همکاریِ فروشنده را برای مشتری نمی‌آورد؛ بررسیِ «عددِ ساختگی» خطِ لینکِ ردیابی را نمی‌خواند؛ `mktplan_verify` بررسیِ `digits` دارد.
5. **طراحی**: محصولِ بی‌عکس (اپ/سرویس) صحنهٔ شخصیتِ برند را می‌گیرد (`design_studio/products.brand_visuals`، گامِ `repair visuals` برای نمونه‌های دستی مثلِ چغر)؛ «عددهای واقعی» آمارِ اعلام‌شدهٔ سایت (`products.site_totals` ⇐ `site_import.services.declared_totals`؛ جملهٔ «گروه‌های کالا در سایت» توضیحِ فروشگاه هم با همان snapshot یکی می‌شود: `refresh_group_sentence`، گامِ `numbers`)؛ «دربارهٔ…» در کاتالوگ/ارائه و کارتِ «مقایسه» با دادهٔ ثبت‌شده پرتر (`catalog_doc.about_extras`، `deck_doc._comparison_columns`).
6. **تقویم و پنل**: «هم‌آهنگ‌کردن» همیشه «خط‌های محصول» را بعد از «برنامهٔ دو هفته» می‌برد (هرگز زودتر نمی‌برد)؛ جابه‌جاییِ تاریخ یک گامِ تأیید دارد؛ «صفِ تولید» خروجیِ ویدیوِ منتظرِ سرور را یک‌بار و «منتظرِ سرور» می‌شمارد (`jobs/queue_overview.py`)؛ `audio_normalize --orphans` گفتارِ بی‌ردیف را با نسخهٔ پشتیبان تراز می‌کند.

## ۱۰ت. دورِ سومِ «آمادگیِ بازار» (۱۴۰۵/۰۹/۱۶ — بازبینیِ مستقل پس از v4.12)

سه ایرادِ بزرگ و چند ایرادِ کوچکِ باقی‌مانده؛ همه در کدِ NM و برای هر فروشگاه رفع شد (هیچ‌چیز به شناسهٔ فروشگاه وصل نیست):

1. **جدولِ سایز و کد**: ریشهٔ «سطرِ آخرِ خراب» سقفِ ۱۵۰۰ نویسهٔ `products.snapshot` بود که توضیحِ محصول را وسطِ سطر می‌برید. حالا عکسِ لحظه‌ای جدولِ کامل را ساخت‌یافته نگه می‌دارد (`row["table"]`، `products.parse_size_table`) و `desc` فقط جملهٔ معرفی است؛ سندِ قدیمی (فقط `desc` بریده) سطرِ ناقص را دور می‌ریزد (`products.size_table`: سطرِ کم‌تر از شمارِ اعلام‌شده، کدِ تهی/کوتاه/کم‌خط‌تیره). یادداشتِ «N ردیفِ اول از M» از سطرهای واقعاً چاپ‌شده و کلِ اعلام‌شدهٔ سایت می‌آید. ستونِ کد به اندازهٔ بلندترین کد پهن می‌شود و کدِ بلندتر بعد از «-» روی دو خط می‌شکند (`typeset._split_long`)؛ `catalog_doc.sync_table_pages` صفحه‌های جدول را با جدولِ تازه هم‌گام می‌کند و «به‌روزرسانیِ محصولات» (`sync_products`) آن را صدا می‌زند.
2. **جهتِ کد و عدد**: در متنِ فارسی رقمِ بعد از حرف «عددِ عربی» می‌شود و بخش‌های `3552000-83532-0001` برعکس چیده می‌شد. `common/bidi.py` هر قطعهٔ لاتین/عددی را چپ‌به‌راست و جدا می‌کند؛ از دو نقطهٔ شکل‌دهی می‌گذرد (`photoedit/textlayer._shape` برای همهٔ رندرهای استودیوی طراحی/تامبنیل و `services/imaging/text_overlay.shape_rtl` برای پوسترِ فروشگاه) پس ارائه، کاتالوگ، پوستر و صفحهٔ فرود یکی‌اند؛ PPTX با LRM و SVGِ متنی با جداساز. متنِ ذخیره‌شدهٔ سند و ویرایشگر دست‌نخورده می‌ماند.
3. **کلیشهٔ بی‌ربط**: «بدونِ ادعای علمی یا پزشکی» فقط در حوزهٔ سلامت/ورزش می‌ماند (`ideabank/fill.strip_irrelevant`)؛ هر راهِ ساختنِ ایده (`formulas.rule_ideas`، `bank.create_idea/update_idea`، هوش مصنوعی، کپی) از همان می‌گذرد و `manage.py ideabank_clean` ایده‌های قدیمی را پاک می‌کند.
4. **کوچک‌ها**: «دورِ بعد» برنامهٔ تازه است نه تاریخ‌زدنِ دوباره (`planner.start_next_cycle`، `mktplan_shift --next`، API `action=next_cycle`)؛ «صفِ تولید» کارِ شخصیتِ برند را دوبار نمی‌شمارد و هر نوعِ کار برچسبِ فارسی دارد؛ عنوانِ گوینده از ریلزِ همراه می‌آید و صدای منتظر هم‌نام می‌شود (`producers._follow_companion_title`)؛ ایمیلِ بی‌جملهٔ تکراری، استوریِ بی‌«…»، ریلزِ «دعوت به شروع»/«مسیرِ سفارش» پرتر؛ ایدهٔ جای‌گیردار در کارِ آمادهٔ برنامه نمی‌آید؛ لوک‌بوک فقط عکسِ بزرگ، پُر و چگال می‌گیرد و قابِ «contain» دارد؛ کمتر از ۳ عکسِ شایسته ⇒ بی‌لوک‌بوک (`products.lookbook_images`)؛ جملهٔ «گروه‌های کالا در سایت» در قوانینِ کسب‌وکار هم با snapshot یکی می‌شود (`refresh_group_sentence`).
5. **دورِ چهارم (۱۲/۰۷)**: بانکِ ایدهٔ پر خطا نیست؛ کارِ «ایده‌ها» اول یک بار بی‌موضوع (با نامِ محصول‌های فروشگاه) امتحان می‌کند و اگر باز ایده‌ای نماند «نیازمندِ شما» می‌شود با پیامِ فارسی و با عوض‌شدنِ بانک خودکار ادامه می‌یابد (`producers.p_ideas`، `ideas_signature`، `generator.IdeaPoolExhausted`)؛ پیامِ خطای هر کار بی‌نامِ کلاسِ پایتون نمایش داده می‌شود (`producers.public_error`)؛ دورِ دوم کارهای راه‌اندازیِ پروفایلِ دورِ قبل را دوباره نمی‌پذیرد و «بازبینیِ پروفایل» می‌سازد (`producers._profile_review`)؛ ریلزِ بی‌حفره با بدنهٔ «چطور شروع کنم؟» (`drafts._start_beat`) و بدنهٔ «اعتراض» از چند جملهٔ پاسخ، استوریِ بی‌پرسشِ بی‌جواب (`drafts._story_beat`)؛ صدای وصل‌به‌برنامه را جاروی یک‌روزه پاک نمی‌کند، صدای پاک‌شده کارِ صفش را لغو می‌کند (`studio.sweep_drafts`، سیگنالِ `post_delete`) و گامِ `mktplan_repair --only queue` کارِ بی‌صاحبِ قدیمی را لغو می‌کند و گامِ `--only ideas` کارِ ایدهٔ ناموفقِ بانکِ پرِ قدیمی را دوباره اجرا می‌کند؛ «صفِ تولید» کارِ هم‌امضا را دوباره نمی‌شمارد (`queue_overview`).

اصلاحِ محتوای موجود: `mktplan_repair --store <id> --only numbers,docs,drafts` (کاتالوگ و ارائه از نو با جدولِ تازه ساخته می‌شود)، `ideabank_clean`، و برای چغر `mktplan_shift --store 34 --plan starter --next`.

## ۱۰ث. «لحن و احساسِ صدا» و «هویتِ کانال» (۱۴۰۵/۰۹/۲۱)

دو قابلیتِ به‌هم‌پیوسته (شرحِ کامل: [`voice-tone-fa.md`](voice-tone-fa.md) و [`channel-identity-fa.md`](channel-identity-fa.md)):

```
 تنظیماتِ صدا / استودیوی صدا / کارِ برنامه ──► ToneSpec (لحن + شدت + ریزتنظیم)         services/audio/tone.py
        │                                          │
        │            native_for(موتور) ◄───────────┘   هر موتور بخشِ بومیِ خودش را می‌گیرد
        ▼                                          │
 get_tts_provider(store, tone=…) ──► Piper / Edge / Azure / OpenAI / ElevenLabs / MOSS (نود) / gTTS / کلون
        │  (BaseTTSProvider.synthesize ⇒ _apply_tone)            │
        ▼                                                         ▼
 tone_dsp.apply: مکث ⇒ rubberband(فورمنت‌نگه‌دار) ⇒ شلفِ روشنی ⇒ بررسیِ روشنی ⇒ loudnorm ≈ −۱۸ LUFS      tone_measure.verify (F0، سرعت، روشنی)

 هویتِ کانال (apps/channel_identity)  ──►  hooks.prompt_block / image_suffix / hashtag_policy / identity_tone / annotate_plan
        ▲                                          │
 ویزارد (از داده‌های فروشگاه، با تأیید)             ▼
        │                              مولدها: کپشن، اسکریپت، ایده، پوستر، برنامه، صدا
 نسخه‌بندی (service.save_version)                   │
                                                    ▼
                             نگهبانِ هم‌خوانی (guard.check) در runner.sync_item ⇒ «نیازمندِ شما» + اصلاحِ یک‌کلیکی
```

- **لحن**: هشت لحن روی شش محور؛ هر موتور فقط بخشِ بومیِ خودش را اجرا می‌کند و باقی با پردازشِ ffmpeg؛ بدونِ لحنِ انتخاب‌شده خروجی دقیقاً مثلِ پیش است. روی نودِ MOSS فقط `agent.h_moss_tts` پارامترهای نمونه‌برداری و مرجعِ هم‌لحن را می‌گیرد.
- **هویتِ کانال**: یک پروفایلِ نسخه‌دار برای هر (فروشگاه، کانال)؛ بدونِ نسخهٔ ثبت‌شده همهٔ قلاب‌ها خالی‌اند و هیچ رفتاری عوض نمی‌شود.
- **انحرافِ موضوع (۱۲/۲۰)**: هشدارِ `topic_off` اصلاحِ یک‌کلیکیِ «بازنویسی در حوزهٔ کانال» دارد: `fixes.apply_to_item` کار را با `meta.identity_refocus` و `ai_wait` در صف می‌گذارد ⇒ تیکِ برنامه `runner.polish_item` را با `extra=_refocus_extra` (بلوکِ هویت + «در حوزه بمان») صدا می‌زند ⇒ متنِ تازه ⇒ `sync_item` دوباره می‌سنجد. واژه‌های هشتگ هم جزوِ متنِ سنجشِ موضوع‌اند.
- **لحنِ هر صداگذاریِ ویدیو (۱۲/۲۰)**: `POST /video-scripts/<id>/voice/` و `generate/` لحنِ اختیاری می‌گیرند ⇒ `Job.context["tone"]` ⇒ `generate_voice_task` ⇒ `get_tts_provider(tone=…)`؛ انتخابگر در `VideoStudioPanel.tsx`.
- **دورِ دوم (voicech2، ۱۲/۲۰–۲۱)**: (۱) لحن روی MOSSِ واقعیِ نود ۴۲ اندازه‌گیری شد و نگاشت اصلاح شد: `tone_dsp._bright_check` (rubberband خروجیِ MOSS را تیره می‌کرد) و `tone.MOSS_BRIGHT_GAIN`؛ جدول در `docs/voice-tone-fa.md`. (۲) نگهبانِ هویت واژه را «کامل + پسوندِ صرفی» می‌سنجد (`textutil.stem_of`/`phrase_in`؛ جنگ ≠ جنگل). (۳) `hooks.apply_hashtag_policy` را خودِ مولدها صدا می‌زنند (`services/ai/prompts/captions.validate_captions` و `apps/mktplan/drafts.hashtags_from`). (۴) بدنهٔ غیرِشیء در نماهای هویت، صدای فروشگاه و صداگذاریِ ویدیو ⇒ ۴۰۰ (پیش‌تر ۵۰۰). (۵) آزمونِ نود: `tone_probe.py --wait-idle` (هرگز کنارِ کارِ مشتری) و طرحِ چندشدتی.
- **اصلاحِ دورِ دوم (voicech2-fix، ۱۲/۲۲)**: اصلاحِ یک‌کلیکیِ «حذفِ واژه» با همان تطبیقِ نگهبان (`textutil.spans`)؛ «م/ت/ش» و واژه‌های مستقلِ هم‌شکل در `suffix_ok`/`INDEPENDENT`؛ ویزارد نفی را می‌فهمد (`غیررسمی`)؛ ترازِ روشنیِ MOSS (`services/audio/moss_level.py`) با متنِ گفتار که از `tts._apply_tone` و `studio._tone_post` می‌آید؛ موتورِ لحنِ `clone_moss`؛ جدولِ چنداجرا در `docs/voice-tone-fa.md`؛ `PUT channel-identity` با `data`ِ غیرِشیء ⇒ ۴۰۰ (`bad_data`) و بی نسخهٔ خالی.
- **اتصال‌ها**: `mktplan.runner._identity_gate` (پیش از «آماده»)، `mktplan.planner.ensure_plan` (لحنِ پیشنهادی)، `services/ai/prompts/product_analysis.brand_context`، `image_studio.build_image_prompt`، `ideabank/generator.build_prompt`، `services/audio/tts._choose_tone`.
- **اگر خواستید عوض کنید**: لحنِ تازه ⇒ `tone.TONES`؛ نگاشتِ موتور ⇒ `tone.native_for` + همان `Provider` در `tts.py`؛ قاعدهٔ نگهبان ⇒ `channel_identity/guard.py` + `fixes.py`؛ اصلِ الگوریتم ⇒ `algorithm.PRINCIPLES` (با منبع و تاریخ).

## ۱۱. قراردادهای کد و مستندات

- **توضیح در کد:** سربرگِ هر فایل می‌گوید چه می‌کند، چه نمادهایی دارد و چه کسی از آن استفاده می‌کند؛ هر تابع/کامپوننت/کلاس یک توضیحِ کوتاهِ فارسی دارد
  (ورودی، خروجی، اثرِ جانبی). قراردادِ فایل‌های TS: `/** … */`؛ Python: docstring.
- **تغییرِ مستندسازی هرگز رفتار را عوض نمی‌کند** — این با `python tools/check_comments_only.py` (ast برای Python، esbuild + توکن‌های TypeScript برای TS/JS،
  حذفِ کامنت برای CSS/sh) ثابت می‌شود؛ فایلِ ردشده برمی‌گردد. پیش از commit ِ هر تغییرِ فقط‌-مستندسازی آن را اجرا کنید.
- فایل‌های ساخته‌شده/وندور/داده (مایگریشن‌ها، lock ها، `dist/`، `.next/`، مدل‌ها) مستند نمی‌شوند.
- UI ِ فارسی، راست‌به‌چپ و هم‌سبکِ بخش‌های موجود؛ نامِ محصولاتِ Adobe در رابط نیاید.

<!-- docsnm2:begin -->
## پیوست — اپ‌های رسانه و پردازش (دستهٔ ۲ مستندسازی)


### ۱. اپ‌ها یک‌نگاهی

| اپ | کار |
|---|---|
| `compute` | صفِ ماندگارِ کارهای سنگین + پروتکلِ «گرهٔ پردازش» (GPU) + پنلِ صف/گزارش/برنامهٔ زمانی/به‌روزرسانی |
| `jobs` | مدلِ `Job` (کارِ تولیدِ محتوا)، ماشینِ حالت، لغو/تلاشِ دوباره/ازسرگیری، پیشرفتِ زنده، سلامت |
| `content` | کپشن، ادیتورِ ویدیو («دستی»، «کارگردان»، ویرایشِ خودکار)، صدا، آپلودِ تکه‌تکه |
| `motion` | استودیوی موشن (Remotion): طرحِ صحنه ⇒ ویدیو |
| `photoedit` | ادیتورِ عکس: لایه‌ها، فیلترها، PSD، پرکردنِ هوشمند، طراحِ خودکار |
| `thumbs` | تامنیل‌ساز (Pillow) |
| `looks` | کتابخانهٔ «سبک تصویر» (۱۱۶ سبک + ۲۴ تم) |
| `motionlib` | کتابخانهٔ حرکت و مدل: حرکتِ طبیعی (موشن‌کپچر/دست‌کلیدی با مجوز)، مدلِ انسان‌نما، بارگذاری/ساخت، خروجی به Blender و رُبلاکس؛ مشترکِ up3d، ماسکوت/شخصیتِ برند و InstAI |
| `mascot` / `brandchar` | ماسکوتِ آدمک‌چوبی / شخصیتِ برند (گفتار + دیداری) |
| `multiangle` | چندزاویه (زاویهٔ مجازی، حرکتِ دوربینِ ۲٫۵بعدی) |
| `product3d` | مدل سه‌بعدی از عکس محصول (Blender + TripoSR پیش‌فرض و Hunyuan3D-2 mini جایگزین روی سرورِ پردازش؛ QC ِ شکل/بافت/رنگ؛ up3d فقط مدیرِ سامانه؛ GLB/USDZ/FBX/OBJ/Blend، QC، نمایشگرِ عمومی، بلوکِ «مدل سه‌بعدی» در سایت‌ساز، اندازهٔ واقعی از مشخصاتِ محصول) — [`docs/product3d/README-fa.md`](product3d/README-fa.md)؛ آزمونِ سرتاسریِ واقعی روی سرورِ پردازش: `tools/p3d_node_e2e/` |
| `shoot` | فیلم‌برداریِ هدایت‌شده با گوشی + تدوینِ خودکار |
| `regen` | بازسازیِ یک تکه از وسطِ ویدیو |
| `up3d` | ویدیوی سه‌بعدی (پنل + پروتکلِ کارگرِ رندر) |
| `code_generation` | ساختِ پروژهٔ جنگو از تعریفِ استودیو |
| `template_editor` | خالی (فقط ثبت در INSTALLED_APPS) |

### ۲. جریانِ یک درخواستِ رسانه‌ای (نمودارِ متنی)

```
 پنل React (/panel/)
      │  HTTP JSON  (/api/v1/stores/<id>/<ویژگی>/...)
      ▼
 gunicorn ⇒ Django ⇒ apps/<app>/urls.py ⇒ views.py (DRF) ⇒ services.py
      │
      ├─ کارِ سبک ........ همان‌جا روی سرورِ سایت (Pillow / numpy / ffmpeg)
      │
      ├─ کارِ پس‌زمینه ... apps/<app>/tasks.py (Celery) ◄─ Redis ◄─ beat (config/settings.py: CELERY_BEAT_SCHEDULE)
      │        │              پیشرفت روی `Job` (apps/jobs) ⇒ پنل با stream.py (SSE) یا فهرستِ jobs می‌خواند
      │        ▼
      └─ کارِ سنگین ...... apps.compute.services.enqueue / enqueue_durable  ⇒  ردیفِ ComputeJob (SQLite)
                                   ▲  heartbeat / claim / package / progress / upload / finish
                                   │  (HTTP، سرآیندِ Authorization: Node <token>؛ apps/compute/api.py)
                          «گرهٔ پردازش» = برنامهٔ processing/ روی کامپیوترِ GPU
                          (اگر خاموش بود: کار «پارک/ماندگار» می‌ماند و با روشن شدنِ گره اجرا می‌شود)
```

فایل‌های کار: زیرِ `NM_DATA_DIR` (پوشهٔ هر کار: `<data>/<job.dir_rel>/inputs|outputs`)، رسانه‌های کاربر زیرِ `MEDIA_ROOT`. خروجیِ کارِ گره از `/api/v1/compute/jobs/<uid>/outputs/<name>` برای کاربرِ واردشده خوانده می‌شود.

### ۳. چرخهٔ عمرِ کارِ گره

`QUEUED` ⇒ (گره `claim` می‌کند) `CLAIMED` ⇒ (`progress`) `RUNNING` ⇒ `COMPLETED` | `FAILED` | `CANCELLED`.
گرهٔ خاموش‌شده: `requeue_stale` (هر دقیقه از `compute.tasks.maintenance`) کار را دوباره `QUEUED` می‌کند؛ ناموفقِ قابلِ‌تکرار تا `max_attempts` دوباره صف می‌شود (`services.finish`).

### ۴. کارهای دوره‌ایِ این دسته (beat)

- `apps.compute.tasks.maintenance` — هر ۶۰ ثانیه (صف، پارک، خودکارها، به‌تعویق‌افتاده‌ها، خودترمیمی، گزارش، نگه‌داریِ فایل‌ها).
- `apps.looks.tasks.step` — هر ۳۰۰ ثانیه (تصویرِ نمونهٔ سبک‌ها).
- `apps.thumbs.tasks.selftest_when_online` — هر ۳۰۰ ثانیه.
- `apps.multiangle.tasks.*` — هر ۱۲۰ ثانیه (آماده‌سازیِ گرهِ چندزاویه‌دار).
- `apps.product3d.tasks.sweep` — هر ۱۸۰ ثانیه (آوردنِ نتیجهٔ ساخت‌های تمام‌شده، پاک‌کردنِ دریافت‌های منقضی).
(فهرستِ کامل: `config/settings.py` ⇒ `CELERY_BEAT_SCHEDULE`.)

### ۵. اگر خواستید X را عوض کنید ⇐ کجا

| می‌خواهم | بروید به |
|---|---|
| نوعِ کارِ تازه روی گره | `compute/services.py` (`CAPABILITY_PREFIXES`) + `compute/models.py` (`capability_for`) + `compute/queue.py` (`KIND_LABELS`) + `processing/` |
| متنِ «چرا در صف است» | `compute/queue.py` |
| رفتارِ ویژهٔ یک برند (نمونهٔ آمادهٔ طراحی، واقعیت‌های شخصیتِ برند، جمله‌های ماسکوت، شعارِ کپشن، صفحهٔ خودِ فروشگاه در ترندیاب) | `stores/brand_packs.py` + ستونِ `Store.brand_pack` (ادمین؛ نه نامِ فروشگاه) |
| ممیزیِ منوی پنل (برای همه / فقط کارکنان / جابه‌جا / تکراری / زبانه) | `docs/panel/MENU-AUDIT-fa.md` + `frontend/src/features/panel/registry.ts` + `apps/panel/tests_menu_audit.py` |
| کارهای سنگین کِی اجرا شوند (امشب، فردا شب، هر شب، دستی، …) | `compute/rules.py` + `compute/models_rules.py` + `compute/views_rules.py` + `frontend/src/features/tools/compute/rules/` |
| صفحه/زبانهٔ تازه در منوی پنل | `panel/registry.py` + `frontend/src/features/panel/registry.ts` (زبانه: `menu: false`؛ صفحهٔ برداشته‌شده: `RETIRED_PAGES` + migration) |
| نگه‌داریِ فایلِ کارها | `compute/retention.py` |
| وضعیت/گذارِ کارِ تولید | `jobs/machine.py`، `jobs/models.py` |
| کپشن/هشتگ | `content/caption_rules.py`، `content/caption_guard.py`، `content/hashtags.py` |
| ابزارِ ادیتورِ ویدیو | `content/views_*.py`، `content/tasks_editing.py` |
| سبکِ موشنِ تازه | `motion/catalog.py` (سپس `manage.py motion_build`) |
| افکتِ ادیتورِ عکس | `photoedit/effects.py`، `photoedit/catalog.py` |
| سبکِ تامنیل | `thumbs/styles.py` |
| سبکِ تصویر | `looks/builtin_styles.py`، `looks/styles_more.py` |
| ژستِ ماسکوت | `mascot/engine/poses.py` |
| تزریقِ شخصیتِ برند در یک تولیدکنندهٔ متن | `brandchar/inject.py` |
<!-- docsnm2:end -->

## پیوست — پس‌ماندهٔ دورِ ششم (بستهٔ minors)

اصلاح‌های کوچکِ بعد از بازبینیِ مستقلِ دورِ ششم؛ فایل‌ها در [`FILES-fa.md`](FILES-fa.md):

- **ورودیِ بدشکل ⇒ ۴۰۰ (نه ۵۰۰) در API تجارت:** `apps/trade/inputs.py` (شناسه، سال، تاریخ، مبلغ با ارقامِ فارسی و جداکنندهٔ هزارگان، فهرستِ «هزینه‌های دیگر»)؛ `StoreView.store` بدنهٔ غیرِ شیء را رد می‌کند و `handle_exception` سرریزِ عددی را ۴۰۰ می‌کند؛ `serializers.TradeModelSerializer` ستون‌های صحیح را به بازهٔ نوعِ ستون (و «روز» را به ۳۶۵۰) محدود می‌کند؛ `alerts.ahead_days` مقدارِ ذخیره‌شدهٔ سرریزکننده را می‌برد. فازِ همهٔ مسیرها: `tests_fuzz.py`.
- **PDF دوزبانه:** `pdfkit.shape(text, rtl)` — سندِ `en`/`bi` چپ‌به‌راست است و جهتِ بند از اولین حرفِ قوی تعیین می‌شود؛ خطِ «English — فارسی (L/C)» وارونه نمی‌شود.
- **آموزش:** `learn_depth.py` (۷ درسِ کم‌عمق ⇒ بیش از ۴۰۰ واژه با منبع) و `learn_glossary_plus.py` (+`learn_gloss_a/b/c.py`: تعریفِ کامل و مثالِ فارسی برای ۱۷۴ واژه)؛ مهاجرتِ `0007` فقط ردیف‌های دست‌نخوردهٔ بذرپاشی‌شده را به‌روز می‌کند.
- **حریمِ خصوصی (بدونِ نوار و پرسش):** صفحه‌های «سیاستِ حریمِ خصوصی» و «سیاستِ کوکی‌ها» (`website/lib/legal.ts`) اکنون دقیقاً می‌گویند چه ثبت می‌شود: کوکیِ `nmi_v` (و `nmi_vj`، `nmi_vid`، `nmi_s`)، IPِ هش‌شده و ماندگاری؛ هیچ نوارِ رضایت یا گزینهٔ انصراف اضافه نشده است.
- **پاک‌سازیِ آمار و پس‌مانده‌ها:** `manage.py insight_clean_review_rows` (فقط ردیف‌های `utm_campaign=rvreview1203` و رویدادهای `/sites/rvtest/`؛ پیش‌فرض dry-run) و `deploy/nm/post-r6-cleanup.sh` (املای «اباوان» در `data/abaone-brief.json`، حذفِ `frontend/dist.prev-abaone*` فقط با پنلِ سالم).
- **`/api/v1/version/` و کامیت:** `build.json` پیش از کامیتِ آینه نوشته می‌شود (`bump-version.sh` در `git-autopush.sh`) و یک کامیت نمی‌تواند هشِ خودش را داشته باشد؛ پس مقدارِ لحظهٔ bump «آخرین کامیتِ آینه پیش از ساختِ این نسخه» است. **اصلاح در minors-fix:** `git-autopush.sh` بعد از push موفق `bump-version.sh --stamp-commit <HEAD>` را اجرا می‌کند و فقط commit ِ `build.json` ِ *سرور* را عوض می‌کند (نسخه و تاریخ دست‌نخورده)؛ نسخهٔ `build.json` در آینهٔ عمومی همیشه commit ِ خالی دارد (وگرنه هر push یک کامیتِ تازهٔ بی‌پایان می‌ساخت). نتیجه: `/api/v1/version/` بلافاصله با HEAD گیت‌هاب یکی است (کشِ `versioning` با تغییرِ mtime ِ فایل خودش نو می‌شود).
- **«استعلام قیمت» در عاملِ فروش:** محصولِ بی‌قیمتِ ورودِ از سایت (`apps.products.pricing.product_is_inquiry`) در کاتالوگی که به مدلِ فروش داده می‌شود `price=null` + `price_note` دارد (نه «۰.۰۰» و موجودیِ صفر) و پاسخِ sandbox «۰ تومان» نمی‌گوید (`customers/tests_inquiry_price.py`). پس‌ماندهٔ فرانت‌اند و سفارش در بستهٔ minors-fix بسته شد (پایین).
- **متنِ حقوقیِ سایتِ عمومی:** `website/lib/legal.ts` فقط توصیفِ درست است (بدونِ نوار، پرسش یا انصراف): کوکی‌های `nmi_*`، `localStorage` ِ `nmi_vid`، `sessionStorage` ِ `upmarket.sid`، IPِ هش‌شده، نگه‌داری و ضبطِ نشستِ پیش‌فرض خاموش؛ آزمون: `insight_hooks/tests_legal_text.py`. برای دیده‌شدن، سایتِ Next.js باید دوباره ساخته شود.
- **از قبل انجام‌شده (آزموده‌شده در `site_import/tests_fixes.py` و `jobs/tests_store_filter.py`):** `POST /api/v1/site-import/` با `store_id` غیرعددی ⇒ ۴۰۰؛ ورودهای نیمه‌کارِ کهنه با `SiteImport.objects.expire_stale()` بسته می‌شوند؛ `GET /api/v1/jobs/?store=` (فروشگاهِ ناموجود یا غیرعددی ⇒ فهرستِ خالی). **تازه (بستهٔ minors):** عددِ صحیحِ بسیار بزرگ (مثلاً `?store=99999999999999999999` یا `store_id` ِ بیست‌رقمی) در هیچ مسیرِ API دیگر ۵۰۰ نمی‌دهد: `apps/common/api_errors.exception_handler` سرریزِ SQL را ۴۰۰ فارسیِ `number_too_big` می‌کند (آزمون: `IntOverflowTests`).

## پیوست — تجارتِ خارجی (`apps/trade`)

بخشِ «تجارت خارجی» پنل (واردات، صادرات و آموزش). خلاصهٔ معماری؛ جزئیات: [`trade/DESIGN-fa.md`](trade/DESIGN-fa.md)، پژوهش و منبع‌ها: [`trade/RESEARCH-fa.md`](trade/RESEARCH-fa.md)، API: [`trade/API-fa.md`](trade/API-fa.md).

```
 پنل (React، بخشِ ۲)  ──►  /api/v1/stores/<id>/trade/…   (دسترسیِ access.TRADE؛ مالک/مدیر می‌نویسند، بیننده می‌خواند)
                     └──►  /api/v1/trade/{ref,hs,learn}/…  (مرجع و آموزش؛ هر کاربرِ واردشده)
 views.py / views_ext.py / views_learn.py ──► serializers*.py ──► services.py / services_ext.py ──► models_*.py
                                                   │                  │
                       calc.py (Decimal خالص)  ◄───┘     stages.py (قالبِ مرحله/سند/انطباق، داده‌محور)
 alerts.py (هشدارِ محاسبه‌ای)، reports.py + xlsx.py (گزارش و اکسل)، docs_pdf.py + pdfkit.py (PDF فارسی/انگلیسی)
```

- **ورودیِ API:** هر عددِ ورودی از `inputs.*` یا `calc.dec*` می‌گذرد؛ ورودیِ بد ۴۰۰ فارسی است (نگاه کنید به پیوندِ «پس‌ماندهٔ دورِ ششم»).
- **ماشینِ مرحله:** هر پرونده هنگامِ ساخت از قالبِ جهتِ خودش (واردات ۹، صادرات ۱۱ مرحله) کار/سند/بندِ انطباق می‌گیرد؛ تمام‌کردنِ مرحله بدونِ موارد الزامی ممکن نیست (مگر `force`).
- **هیچ نرخِ مقرراتی در کد نیست:** نرخ‌ها در `RegParam`/`TariffEntry`/`TradeSettings` با منبع، تاریخِ بررسی و میزانِ اطمینان؛ ماشین‌حساب‌ها `defaults_used` را گزارش می‌دهند.
- **هیچ‌چیز بیرون نمی‌رود:** هشدارها فقط درون‌برنامه‌اند؛ تنها شبکهٔ اختیاری دریافتِ نرخ از نشانیِ خودِ مدیر و فقط وقتی روشن باشد.
- **دادهٔ همراه:** مرجع (کشور، ارز، اینکوترمز، کانتینر، پارامتر)، HS (PDDL)، دوره/واژه‌نامه/راهنما؛ با مهاجرتِ `0002_seed` یا `manage.py trade_seed` ریخته می‌شود.
- **دورِ دوم (افزوده‌ها):** `models_ext.py` + `services_ext.py` + `serializers_ext.py` + `views_ext.py` (نمایشگاه، استعلام و مقایسه، اظهارنامه، هزینه و برآورد در برابر واقعی، قیمت و آمارِ بازار).
- **رابطِ پنل (بخشِ ۲، `frontend/src/features/trade/`):** گروهِ منوی «تجارت خارجی» با ۱۳ صفحه (کلیدهای `trade_*` در `registry.ts` و `apps/panel/registry.py`؛ راهنمای آزمون در `mktplan/guide.py`). مسیرها زیرِ `/panel/stores/:id/trade/*` (`routes.tsx`، تنبل با `lazyPage`). قابِ `TradeLayout` نقشِ کاربر را از `GET /stores/<id>/` می‌خواند (مالک/مدیر می‌نویسند، بیننده فقط می‌بیند، بقیه پیامِ بی‌دسترسی؛ در منو هم نمی‌آید). فرم‌ها داده‌محورند (`forms.tsx`: `FieldSpec` ⇒ `FormGrid`/`RecordModal`)؛ مبلغ‌ها رشته‌اند و با `BigInt` نمایش داده می‌شوند (`format.ts`)؛ تاریخ‌ها شمسی‌اند و ورودی «شمسی یا میلادی» را می‌خواند (`dates.ts`). راهنمای بافتاری: دکمهٔ «؟» ⇒ `GET /trade/learn/help/?keys=` و «این صفحه چه می‌کند؟» در بالای هر صفحه. افزوده‌های بک‌اندِ بخشِ ۲: `demo.py` («نمونهٔ آموزشی»، `GET/POST/DELETE demo/`) و کلیدِ `money_in_transit` در `dashboard/`.
- **اصلاح‌های fix1 (۱۲ آذر ۱۴۰۵):** `textnorm.py` (جست‌وجوی فارسیِ نرمال‌شده)؛ `FlexiblePkField` در `serializers.py` (شناسه یا کد برای ارز/اینکوترمز/کشور/کانتینر)؛ مخزنِ خصوصیِ فایلِ سندها `PrivateTradeStorage` در `models_core.py` (زیرِ `NM_DATA_DIR/trade_private`، نامِ uuid، دانلودِ احرازشده در `views.DealDocumentDownloadView`)؛ `calc.guarded` برای ۴۰۰ به‌جای ۵۰۰؛ `services.delete_blockers` (۴۰۹ برای طرف/کالای در حالِ استفاده)؛ `params.peek_settings` (GET چیزی نمی‌نویسد)؛ `learn_extra.py` (درس‌ها و پرسش‌های تازه) و مهاجرت‌های `0004` (فایلِ خصوصی)، `0005` (نامِ فارسیِ HS + کلیدواژه)، `0006` (عمقِ آموزش).
- **سرویس و فرایندِ تازه ندارد:** نه Celery، نه سرویسِ systemd، نه متغیرِ محیطی، نه وابستگیِ تازه (فقط `fonttools` که پیشتر هم نصب بود و حالا در `requirements.txt` صریح است).

## پیوست — پس‌ماندهٔ دورِ ششم (بستهٔ minors-fix)

بستن آخرین ایرادهای بازبینیِ مستقل از بستهٔ minors؛ فایل‌ها در [`FILES-fa.md`](FILES-fa.md):

- **`compliance_tags` غیرِ فهرست ⇒ ۴۰۰ (نه ۵۰۰):** `serializers._string_list` برای ستون‌های JSONِ «فهرستِ متن» (`ProductSer.compliance_tags`، `PartySer.tags`)؛ عدد، بولی، شیء، رشتهٔ ساده، مورد غیرِ متن و برچسبِ نامجاز پیامِ فارسی می‌گیرند. فازِ تازه `tests_fuzz.SerializerFieldFuzzTests` فهرستِ فیلدها را از خودِ سریالایزرها می‌خواند (نه از بدنه‌های دست‌نویس) تا هر ستونِ JSONِ آیندهٔ بی‌اعتبارسنجی همان لحظه گرفته شود.
- **پیام‌های فارسی:** برچسبِ فیلتر فارسی است (`inputs.PARAM_LABELS`/`filter_label`: «فیلترِ طرفِ معامله») و ارقامِ پیام‌ها فارسی (`inputs.fa_num`، «ردیفِ ۱»، «بیش از ۲۰ ردیف»، «بین ۰ و ۱۰۰»).
- **پاک‌سازیِ آمار:** `insight_clean_review_rows` ردیفِ «صفحهٔ سایت» (`nm_insight_page`) ِ مسیرِ آزمون را هم می‌برد (فقط اگر دیگر رویداد/نمونهٔ سرعتی به آن وصل نباشد).
- **«استعلام قیمت» تا ته:** کارتِ محصولِ چت (`customers.views.product_card`)، `ChatPage.tsx`، بَج‌های موبایل (`MobilePage.tsx`، `mobile.products.serialize`، `assistant_facts`) و فرمِ ویرایشِ محصول (`ProductDetailsPage.tsx`: کادرِ قیمت خالی با «استعلام قیمت»، قیمتِ خالی ارسال نمی‌شود) «۰ تومان» نمی‌نویسند؛ سفارش از چنین محصولی (بدونِ تنوعِ دارای قیمت) رد می‌شود (`agent.INQUIRY_ORDER_ERROR`) نه این‌که مجموعِ ۰ ثبت شود.
- **نسخه و کامیت:** بالا (بخشِ `/api/v1/version/`).
- **باقی‌مانده:** این بند در دورِ بعد بسته شد؛ جدولِ سودِ `OpportunitiesPage` (قیمت و موجودی)، فهرستِ محصولِ `shoot`، انتخابگرِ محصولِ طراحی و payloadِ کمپین دیگر «۰» نمی‌نویسند (پیوستِ sweep2 و sweep3 پایین). فقط محصولِ **واقعاً رایگان** (قیمتِ صریحِ ۰ بدونِ یادداشتِ «استعلام»، مثلِ بستهٔ رایگانِ چغر) هنوز «۰» دارد و عمداً دست‌نخورده است.

## پیوست — پس‌ماندهٔ دورِ ششم (بستهٔ sweep2)

باقی‌ماندهٔ کارِ «minors»: کادرهای عددیِ پنلِ تجارت، هشت مورد از بازبینیِ trade2 و نشتِ «قیمتِ ۰» (ABAone و هر فروشگاهِ دیگر)؛ فایل‌ها در [`FILES-fa.md`](FILES-fa.md):

- **ورودیِ عددیِ پنلِ تجارت، یک کمکیِ مشترک:** `components/numberInput.ts` (`cleanNumberInput` برای مبلغ، `cleanCodeInput` برای کدِ HS/پیشوند، `latinIdText` برای شناسه‌های چپ‌به‌راست) + کادرِ `NumberField`؛ در بخشِ تجارت `ui.MoneyField` همان را می‌پوشاند. فرمِ «ساختِ سندِ PDF» (`DealTabs.tsx`) دیگر ارقامِ فارسیِ کرایه/بیمه/تخفیف را بی‌صدا پاک نمی‌کند؛ فیلدهای `ltr` در `forms.tsx` و فیلدِ `code: true` ارقامِ فارسی را لاتین می‌کنند (HS، کوتاژ، سوئیفت، تلفن، شمارهٔ کانتینر).
- **وضعیت‌ها همه فارسی:** `features/trade/labels.ts` (`STATUS_FA`، `statusLabelFa`) و `ui.StatusBadge`: اگر برچسب داده نشود از جدولِ ثابت یا فهرست‌های `ref/enums` نامِ فارسی می‌آید؛ «planned/in_transit» دیگر روی خانه و گزارش‌ها نمی‌آید. نامِ فارسیِ زبانِ سند و نوعِ یادداشتِ طرف هم از همان‌جاست.
- **`GET deals/<id>/lc/`:** پروندهٔ بی‌اعتبار ۲۰۰ با `{lc: null, check: null, shipment_date_used: null}` می‌دهد (حالتِ خالی)، نه ۴۰۴ (کنسولِ مرورگر هر بار خطا می‌گرفت).
- **آموزش:** `learn/course/` در هر فصل `quiz_best = {correct,total,pct,passed}` (بهترین بر پایهٔ درصد) می‌دهد و `LearnPage` درصد را از همین می‌خواند؛ صفحهٔ درس هم «این صفحه چه می‌کند؟» (`PageHelp`) دارد.
- **اکسل شمسی:** `xlsx._cell` هر تاریخ را متنِ شمسی با رقمِ فارسی («۱۴۰۵/۰۹/۱۵») می‌نویسد، مثلِ پنل (پیش‌تر سریالِ میلادی).
- **خطِ زمانیِ محموله:** `services.sync_milestone_plan` («تاریخِ برنامه»ی نقطه‌های حرکت/رسیدن از ETD/ETA؛ تاریخِ دستی دست‌نخورده)، `services.sync_status_to_timeline` (پیشرفتِ وضعیت، مثلاً «در راه»، تاریخِ واقعیِ همان نقطه و ATD/ATA ِ خالی را پر می‌کند؛ برگشت و «لغو» اثری ندارند) و `ShipmentView.update` که هر دو را بعد از ویرایش صدا می‌زند.
- **جمله‌های ساخته‌شده در سرور:** هشدارها و رویدادهای تاریخچه رقمِ فارسی دارند (`services.fa_digits`، `services.fa_amount`: «تا ۳ روزِ دیگر»، «۵٬۰۰۰ USD») و «ETA» با توضیحِ فارسی می‌آید؛ شناسه‌ها (شمارهٔ پرونده/محموله) لاتین می‌مانند.
- **جهتِ متنِ PDF:** `pdfkit._ltr_segments` — در سندِ چپ‌به‌راست (en/bi) هر «ران» فارسی جدا و راست‌به‌چپ چیده می‌شود تا «30% advance (پیش‌پرداخت ۳۰٪), 70% …» پرانتز و رقم‌های بیرونی‌اش را به درونِ ران نکشد (الگوریتمِ یونیکد رقمِ لاتینِ بعد از حرفِ فارسی را عددِ عربی می‌شمارد).
- **ساختِ سریعِ طرف در جادوگر:** کشورِ همان گام (مقصد/مبدأ) به طرفِ تازه ارث می‌رسد (`DealWizard.tsx`).
- **«قیمت با استعلام» برای هر فروشگاه:** محصولی که بدونِ کلیدِ `price` ساخته شود (پنل: کادرِ قیمتِ خالی) `ProductSerializer.create` ⇒ قیمتِ صفر + `NO_PRICE_NOTE` (واژهٔ «استعلام») می‌گیرد؛ قیمتِ صریحِ «۰» همان رایگانِ واقعی می‌ماند. سطح‌ها: بستهٔ کمپین (`campaigns.tasks.build_payload`: `price=null` + `price_note`)، APIِ موبایل (`price_note`، سود/حاشیهٔ `null`)، گزارشِ سود (`price_inquiry` و `OpportunitiesPage`)، فرمِ ویرایشِ محصول (موجودیِ خالی هم ارسال نمی‌شود). سفارش از محصولِ استعلامی همچنان تا ثبتِ قیمت رد می‌شود (`agent.INQUIRY_ORDER_ERROR`).

## پیوست — پس‌ماندهٔ دورِ ششم (بستهٔ sweep3)

بستنِ پنج ایرادِ بازبینِ sweep2 («قیمتِ ۰» در بقیهٔ سطح‌ها و پرامپت‌های هوش مصنوعی، APIِ هستهٔ محصول، جدولِ سود، تاریخِ برنامهٔ محموله‌های موجود، مستندِ کهنه)؛ فایل‌ها در [`FILES-fa.md`](FILES-fa.md):

- **پرامپت‌های هوش مصنوعی:** `products/pricing.py` حالا «چطور استعلام کنیم» را هم از اطلاعاتِ تماسِ خودِ فروشگاه می‌سازد (`inquiry_contact`، `inquiry_how_fa`، `inquiry_ways_en`، `inquiry_prompt_line`؛ فقط از `Store.contact` و `Store.social_links`؛ شماره یا نشانیِ ثبت‌نشده ساخته نمی‌شود). `services/ai/prompts/product_analysis.product_context` برای محصولِ استعلامی به‌جای «Price: 0.00 IRT» می‌نویسد «NOT PUBLISHED - this product is sold by price inquiry … The customer can ask for the price through: WhatsApp …, phone …, website …» و پرامپتِ کپشن، تصویر، فیلم‌نامه، «هوشِ محصول» و تحلیلِ بازار هر کدام یک قاعدهٔ یک‌خطی برای همین حالت دارند. محصولِ عادی و محصولِ واقعاً رایگان (قیمتِ صفرِ بدونِ نشانهٔ «استعلام») همان خطِ پیشین را می‌گیرند. نسخهٔ پرامپت‌ها عوض نشد (آزمون‌های موجود آن را قفل کرده‌اند)؛ کارهای پرامپتیِ قدیمیِ صف فقط سابقه‌اند.
- **عاملِ فروش، shoot، طراحی، سایتِ تولیدشده:** `customers.agent.catalog_payload(products, store)` راه‌های تماسِ فروشگاه را به `price_note` اضافه می‌کند؛ `shoot` (فهرستِ محصول و `session_dict`: `price=null` + `price_inquiry`؛ پرامپتِ برنامهٔ عکاسی: «قیمت: استعلام قیمت…»)، انتخابگرِ محصولِ استودیوی طراحی (`design_studio.views._product_rows`: `price=null` + `price_note`؛ «ثبت‌شده: ۰» برای محصولِ استعلامی نمی‌آید) و قالبِ سایتِ تولیدشده (`code_generation/tpl.py`: قیمتِ صفر ⇒ «استعلام قیمت» و «تومان» فقط کنارِ عدد) «۰» نمی‌نویسند. پوسترِ `content/tasks` از قبل چیزی نمی‌کشید (`format_price_fa(0) = ""`).
- **APIِ هستهٔ محصول:** `GET/POST/PATCH /api/v1/products/…` (و فهرست) علاوه بر `price` (که **همان مثلِ قبل** می‌ماند تا مشتری‌های موجود نشکنند) دو فیلدِ فقط‌خواندنی دارد: `price_inquiry` (بولی) و `price_note` («استعلام قیمت» یا null) — همان قراردادِ APIِ موبایل و کارتِ چت. پنل `isInquiry` را اول از `price_inquiry` می‌خواند و فقط بدونِ آن به قاعدهٔ «قیمتِ صفر + واژهٔ استعلام» برمی‌گردد.
- **جدولِ سودِ فرصت‌ها:** ستونِ «موجودی» برای محصولِ استعلامیِ بی‌موجودی «استعلام» می‌نویسد (نه «۰»)؛ `stock` در API عددی می‌ماند.
- **تاریخِ برنامهٔ محموله‌های موجود:** `trade.services.backfill_milestone_plans` + `manage.py trade_backfill_milestones [--dry-run] [--store N]`. فقط «تاریخِ برنامه»ی **خالی**ِ نقطه‌های حرکت/رسیدن را از ETD/ETA پر می‌کند (حملِ پیک: در راه/تحویل)، تاریخِ دستی را هرگز بازنویسی نمی‌کند و بازاجراپذیر است؛ مهاجرت لازم ندارد.
- **وارسیِ متن‌های تولیدشده:** `products/inquiry_audit.py` + `manage.py price_inquiry_audit [--store N] [--json]` (فقط‌خواندنی، هیچ ردیفی را عوض نمی‌کند): محصولِ استعلامی و رایگانِ هر فروشگاه، کپشن/فیلم‌نامه/هوشِ محصولِ دارای نشانهٔ «۰ تومان/رایگان» و کارهای پرامپتیِ قدیمی (`ollama.generate` با «Price: 0.00») را می‌شمارد. بازسازیِ هر متنِ مشکوک با دکمهٔ خودِ برنامه است، نه ویرایشِ دستیِ ردیف. نتیجهٔ روی دادهٔ زندهٔ ۱۴۰۵/۰۹/۱۶: ۶۲ کارِ «Price: 0.00» که بازبین دید، ۶۰ تایش مالِ دو محصولِ **واقعاً رایگانِ چغر** (قیمتِ صفر بدونِ یادداشتِ استعلام؛ عمداً دست‌نخورده) و ۲ تایش مالِ یک محصولِ استعلامیِ ABAone است که کپشنِ ساخته‌شده از آن‌ها قیمتی ندارد؛ متنِ مشکوکی برای بازسازی نبود.
- **مستندِ کهنه:** بندِ «باقی‌مانده (عمداً)» در پیوستِ minors-fix اصلاح شد.
- **سرویس و فرایندِ تازه ندارد:** نه مهاجرت، نه وابستگی، نه متغیرِ محیطی، نه سرویسِ systemd، نه تغییرِ سمتِ گرهٔ پردازش. تنها گامِ استقرار: ساختِ پنل، `nm-reload` و ری‌استارتِ celery (پرامپت‌ها در کارگر اجرا می‌شوند) و یک‌بار `trade_backfill_milestones`.

## پیوست — پس‌ماندهٔ دورِ ششم (بستهٔ sweep4)

باگِ `motion.render` که ۱۴ کار را نگه داشته بود، دو کارِ `up3d.render` که در صف مانده بود و ایرادهای کوچکِ بازبین‌های menufix2/sweep3/lofix؛ فایل‌ها در [`FILES-fa.md`](FILES-fa.md).

- **موشن (`motion.render`):** `motion/tools/render.mjs` برای PNG هم `jpegQuality` می‌فرستاد و Remotion آن را رد می‌کرد («You can only pass the `quality` option if `imageFormat` is 'jpeg'») ⇒ آزمونِ رندرِ موشنِ گره شکست می‌خورد ⇒ `caps.motion.state=failed` ⇒ `services.motion_blocked`. اصلاح: تابعِ `frameFormat()` (jpeg ⇒ با کیفیت، png/webp ⇒ بی‌کیفیت) برای تصویر و ویدیو. رسیدن به گره: `render.mjs` در بستهٔ رندر است و هشِ آن در شناسهٔ بسته (`buildlib.source_hash`) ⇒ `manage.py motion_build --only pack` بستهٔ تازه می‌سازد و نودِ موشن خودش (حلقهٔ `motion_jobs._loop`) بسته را می‌گیرد و آزمون را دوباره می‌زند؛ بی‌به‌روزرسانیِ عامل. آزمون: `motion/tests_frame_format.py` (+ رندرِ واقعی روی VPS).
- **سه‌بعدی (`up3d.render`):** کارها درست نگه داشته می‌شدند (`services.bootstrap_blocked`) چون `blocked_kinds["up3d.render"]="blender-3d: failed"`: نصبِ خودکارِ Blender روی گره دانلودِ ۳۸۰ مگابایتی را با خطِ ناپایدار نتوانسته بود، در حالی که Blender نصب‌شده بود و فقط نشانگرِ `.nm-bootstrap.json` نداشت (نصبِ قدیمیِ `worker-3d.bat`). اصلاحِ ریشه‌ای سمتِ گره: `bootstrap._adopt_existing` (قلمِ `adopt` با اندازه + CRC32 + sha256 ِ فایل‌های بستهٔ رسمی). وارسیِ واقعی روی گرهٔ ۴۲ (۱۴۰۵/۰۹/۲۲، فقط‌خواندنی): `vendor/blender/blender.exe` همان ۹۶٬۰۹۳٬۱۴۴ بایت و همان sha256 ِ فایلِ داخلِ `blender-windows.zip` ِ سایت را دارد، `4.5/datafiles` و `4.5/scripts` هستند و نشانگرِ `.nm-bootstrap.json` نیست؛ پس با رسیدنِ عاملِ تازه (به‌روزرسانیِ خودکارِ autopilot با عوض‌شدنِ شناسهٔ بستهٔ کد) و شروعِ دوبارهٔ عامل، Blender پذیرفته می‌شود و فقط آیتمِ `gpu` (Cycles کارت را می‌بیند) اجرا می‌شود. اصلاحِ سمتِ سایت: `compute/install_wait.py` علتِ واقعی را فارسی می‌نویسد («نصبِ خودکارِ «…» روی سرورِ پردازشِ «…» ناموفق بود (ارتباطِ … قطع شد)؛ خودش دوباره تلاش می‌کند»)، حتی وقتی گره خاموش است (آخرین گزارش)؛ همین متن برای موشن، هم در «صفِ پردازش» و هم در صفحهٔ «استودیوی موشن» (`motion.services._queue_reason`: متنِ زندهٔ صف به‌جای متنِ لحظهٔ ساختِ کار)؛ `up3d.services.node_install_state` و متنِ پنلِ سه‌بعدی («ناموفق»، نه «در حالِ نصب») هم فارسی و درست شد. فرمانِ `manage.py compute_unblock_waiting` علتِ انتظار را گزارش می‌دهد، می‌گوید بستهٔ رندرِ موشنِ گره هنوز کهنه است یا نه، و ناموفق‌های باگِ موشن را با راهِ تلاشِ دوبارهٔ خودِ NM برمی‌گرداند (رندرِ «استودیوی موشن» با همان کارِ دکمهٔ «دوباره» ِ آن صفحه: بازنشانی + `motion.tasks.dispatch`). روی دادهٔ زندهٔ ۱۴۰۵/۰۹/۲۲ هیچ کارِ ناموفقی با این خطا نیست: ۱۴ رندرِ موشن (۱۲ «در صف» + ۲ «منتظرِ سرور») و ۲ کارِ `up3d.render` همه QUEUED اند و با آماده‌شدنِ گره خودشان اجرا می‌شوند؛ بازگرداندن لازم ندارند.
- **آدرسِ خصوصیِ دفتر در فایل‌های عمومی:** نشانی‌های واقعیِ شبکهٔ داخلیِ دفتر (یکی در دو fixtureِ آزمونِ ارقام: `compute/tests_digits.py` و `frontend/tests/compute-fadigits.test.ts`؛ یکی در `services/tests_hardening.py`، `backend/.env.example` و `ROADMAP.md`) و یک نشانیِ نمونهٔ شبکهٔ خانگی در `.env.production.example` در HEAD با نشانیِ مستندات (`192.0.2.x`، `198.51.100.x`؛ RFC 5737) عوض شد؛ تاریخچه بازنویسی نشد و خودِ نشانی‌ها عمداً این‌جا تکرار نمی‌شوند. مثال‌های کتابیِ SSRF (`10.0.0.0/8`، `10.1.2.3`، `172.16.0.0/12`، `192.168.0.0/16` و …) در آزمون‌ها و فهرستِ بازه‌های ممنوعِ egress می‌مانند. نگهبان: `compute/tests_digits.py: PublicFilesHaveNoOfficeAddressTests` — در فایل‌های متنیِ عمومی هر 192.168.x.y جز مثال‌های کتابیِ 192.168.0.x/192.168.1.x را نشانیِ واقعیِ شبکهٔ داخلی می‌شمارد و رد می‌کند؛ فهرستِ نشانی‌های دفتر (حتی هششان، که در فضای کوچکِ IPv4 برگشت‌پذیر است) در مخزن نیست.
- **برچسبِ آزمون‌های خودکار:** `compute/selftests/brandword.py` — نامِ برند در برچسب/توضیحِ آزمون‌های کارکنان از `brand_packs.PACKS[…]["title"]` می‌آید، نه ثابت در کد.
- **سایتِ تولیدشده:** ستونِ `price_inquiry` در مدلِ پیش‌فرضِ محصول؛ قیمتِ صفرِ بی‌پرچم «رایگان»، با پرچم «استعلام قیمت»، سایتِ قدیمیِ بی‌ستون مثلِ قبل «استعلام قیمت».
- **نسخهٔ پرامپت‌ها:** هوشِ محصول ۳⇒۴، کپشن ۶⇒۷، تصویر ۴⇒۵، فیلم‌نامه ۷⇒۸، تحلیلِ بازار ۴⇒۵ تا خروجیِ قدیمیِ «Price: 0.00 IRT» از روی `prompt_version` کهنه دیده شود.
- **فوتر و سایتِ عمومی:** `VersionLive.tsx` نسخه را در مرورگر از `/api/v1/version/` تازه می‌کند (HTMLِ از پیش ساخته‌شده یک نسخه عقب بود)؛ `lib/versionFormat.ts` بخشِ خالصِ آن است. `lib/api.ts` پیش از تسلیم به «کپیِ داخلِ مخزن» یک تلاشِ دوباره با مهلتِ بلندتر دارد (نه هنگامِ `next build`)؛ `deploy/nm/nm-website-warm.sh` پس از ری‌استارت صفحه‌ها را با بک‌اندِ زنده گرم می‌کند و اگر صفحه‌ای کپیِ مخزن را کش کرده بود، کشِ برچسب‌دار را باطل و پس از پنجرهٔ revalidate دوباره می‌خواند؛ drop-in ِ `deploy/nm/nm-website.service.d/warm.conf` آن را پس از هر شروعِ سرویس در پس‌زمینه اجرا می‌کند (تنها تغییرِ سرویس در این بسته؛ `daemon-reload` لازم است).
- **توضیحِ فارسی:** docstringِ فارسی برای ۱۲ تابع/کلاسِ باقی‌مانده در پرامپت‌ها و سریالایزرهای sweep3، پنج واحدِ menufix2 و ۱۹ تابعِ داخلیِ `schedule_e2e.py`؛ و یک خطِ فارسی در آغازِ docstringِ انگلیسیِ ۶۲ تابع/کلاسِ دیگرِ همهٔ فایل‌های پایتونیِ این بسته (حالا هر تابع و کلاسِ این فایل‌ها توضیحِ فارسی دارد؛ وارسی با ast). `up3d-engine/engine/up3d_engine/camera.py` و `main.py` همان docstringهای نسخهٔ گره (`processing/engine/…`) را گرفتند — کد یکی بود و فقط توضیح‌ها فرق داشت (و سه تابعِ `camera.py` ـ eased، handheld_offsets، spin_products ـ در هر دو نسخه docstringِ فارسی گرفتند)؛ آزمونِ `up3d.tests_camera_floor.NodeCopyTests` که روی زنده (۴٫۱۸) قرمز بود سبز می‌شود.
- **سرویس و فرایندِ تازه ندارد:** نه مهاجرت، نه وابستگی، نه متغیرِ محیطی. سمتِ گره: فقط `processing/bootstrap.py` و `requirements.d/blender-3d.json` (به‌روزرسانیِ خودکارِ عامل آن‌ها را می‌رساند).

## پیوست — کتابخانهٔ حرکت و مدل (`apps/motionlib`، ۱۴۰۵/۰۹/۲۱)

**هدف:** حرکتِ شخصیت در NM «خیلی غیرطبیعی» بود؛ یک سرویسِ مشترک برای همهٔ جاهایی که شخصیت را حرکت می‌دهند. راهنمای کامل: `backend/apps/motionlib/README-fa.md`.

| بخش | کجا | کار |
|---|---|---|
| هستهٔ ریاضی | `processing/motionlib_core/` | اسکلتِ NM-H22، BVH/glTF، بازهدف‌گیری، پاک‌سازی (لغزشِ پا، حلقه)، کلیپِ دست‌کلیدی، طبیعی‌ساز، ژستِ دوبعدی، رُبلاکس |
| سایت | `backend/apps/motionlib/` | مدل/API/بارگذاری/سازنده/حرکت‌ساز/خروجی، پلِ up3d، ژستِ عروسک، `/api/v1/motionlib/…` |
| گره | `processing/motionlib_jobs.py` + `motionlib_node/` | کارهای `motionlib.*` با Blender بی‌سر، ساختِ کتابخانه (دانلود، پردازش، پیش‌نمایش) |
| رابط | `frontend/src/features/tools/motionlib/` (+`runtime/`) | `/stores/:id/motion-library` — نمایشگرِ three با بازهدف‌گیریِ زنده |
| اتصال‌ها | `up3d_bridge.py`، `mascot/engine/stage.py` (`lib:`)، InstAI (`instai/render/puppet/motionlib.py`) | همهٔ جاهای حرکت یک کتابخانه |

**جریان:** منبع (BVH/glTF/FBX/blend) ⇒ بازهدف‌گیری روی NM-H22 ⇒ پاک‌سازی ⇒ NM-Clip (≈۲۰ کیلوبایت) روی سایت؛ فایل‌های سنگین روی گرهٔ پردازش (دیسکِ سایت کم است). حرکت روی هر مدل با `G = D·F_کلیپ·F_مدل⁻¹·R_مدل` پخش می‌شود (بی‌نیاز به هم‌نامی یا هم‌شکلیِ ژستِ استراحت؛ پای IKِ جداشده جابه‌جایی می‌گیرد).
**ایمنی:** فایلِ کاربر داده است نه کد (glTF فقط JSON/باینری، مرجعِ بیرونی رد، `.blend` با `--disable-autoexec`)؛ سقف‌ها در `ingest.LIMITS`؛ دیدپذیری private/store/global.
**گره خاموش؟** کارِ `motionlib.*` ماندگار صف می‌ماند؛ دیدن/بارگذاریِ BVH و GLB/VRM/سازنده/حرکت‌ساز به گره نیاز ندارند.
**مجوز:** فقط منبعِ تجاریِ آزاد (CMU، CC BY 4.0، CC0، NM Original)؛ AMASS/HumanML3D/Bandai/Mixamo خام/… «نیامده: مجوز» (`sources.py`).
**ماسکوت و شخصیتِ برند:** گزینه‌های ژست (`mascot.services.options_public` و همان در `brandchar`) دستهٔ «حرکتِ طبیعی (کتابخانهٔ حرکت)» می‌گیرند: تا ۲۴ ژستِ `lib:<حرکت>@<ثانیه>` (از هر دسته به نوبت، لحظهٔ گویا با `puppet.peak_time`)؛ پس همهٔ انتخابگرهای ژستِ پنل (صحنه، گالری، خروجی، استودیو، ویرایشگر) بی‌تغییرِ رابط ژستِ طبیعی دارند. کتابخانهٔ خالی ⇒ همان ۲۹ ژستِ دستی.
**up3d:** کلیپ‌های کتابخانه بستهٔ داراییِ «motionlib» در انتخابگرِ حرکتِ ویرایشگرند (`up3d_bridge.sync_pack`، همراهِ کار به کارگر فرستاده می‌شوند). از ۰۹/۲۹ قالب‌ها هم پیش‌فرض حرکتِ طبیعی می‌گیرند (`up3d/templates.NATURAL_FOR` در up3d-engine و همان در نسخهٔ گره `processing/up3d/templates.py`): دست تکان دادن ⇐ موشن‌کپچرِ CMU 111_37، ایستادن ⇐ 100STYLE «خنثی»، شستِ بالا و دست روی سینه ⇐ کلیپ‌های NM؛ با `brief.natural_motions=false` یا بی‌بسته همان رویه‌ای. «حرف زدن» (هم‌گام با صدا و لب) و حرکت‌های دست روی محصول (برداشتن/گذاشتن/چرخاندن/اسپری) رویه‌ای می‌مانند چون کلیپِ ضبط‌شده جای دست را با محصول هماهنگ نمی‌کند. multiangle فقط دوربین است و شخصیتی را حرکت نمی‌دهد.

**اصلاحیهٔ بازبینی ۰۹/۲۹:** (۱) زبانه‌های پنل نشانیِ مطلق دارند (`Shell.tabHref`؛ پیوندِ نسبی زیرِ مسیرِ ستاره‌دار به نشانی اضافه می‌شد و صفحه خالی می‌شد). (۲) مجوزِ ترکیب/پخته = سخت‌گیرانه‌ترین جزء با ترتیبِ `builder.LICENCE_RANK` (user-upload > brand > CC BY > CMU > NM-Original > CC0؛ ناشناخته = user-upload)؛ هشدارِ بارگذاری در ذکرِ منبع می‌ماند و مجوزِ همهٔ اجزا در `stats.source_licences`. (۳) InstAI با کلیدِ فقط‌خواندنیِ دامنهٔ `motionlib` (`manage.py motionlib_issue_key --env-file /etc/instai/instai.env`) واقعاً از کتابخانه می‌خواند. (۴) خروجیِ GLB: شیءهای کمکی (شکلِ استخوان، Emptyهای بی‌فرزندِ «…_end») پیش از نوشتن پاک می‌شوند و اعتبارسنج مش/مثلث را از خودِ فایل هم می‌شمارد (`glb_file_stats`)؛ «Icosphere»ی که پس از وارد کردنِ GLB در Blender دیده می‌شود ساختهٔ خودِ واردکنندهٔ glTF ِ Blender (مجموعهٔ glTF_not_exported) است، نه بخشی از فایل. (۵) اسکلت‌گذاریِ خودکار فقط پس از `motionlib_core.bodyshape.humanoid_shape` (مکعب/بطری/شیءِ کم‌مثلث ⇒ `rig_status=not_humanoid` با دلیل). (۶) نامِ فارسیِ Action در blend/fbx/glb حفظ می‌شود (`motionlib_core.naming.blender_name`؛ رُبلاکس ASCII با نگاشتِ نامِ فارسی در گزارش) و نامِ کاربر روی کلیپ‌های FBX/blend می‌نشیند (`ingest.clip_label`). (۷) پیامِ کارِ در صف از وضعیتِ واقعیِ گره (`nodejobs.queued_text`). (۸) بندانگشتیِ مدل‌ها (`motionlib_model_thumbs`)، قدِ یکسان‌شده به متر (`ingest.normalized_height`، مهاجرتِ دادهٔ 0002) و نامِ یکتای کلیپ‌ها (`catalog.dedupe_clip_names`). (۹) حذفِ مدل پوشه‌اش را هم برمی‌دارد. **جای فایل‌ها (درست‌شدهٔ ادعای قبلی):** فایل‌های سنگین (منبع‌های خام، مدلِ کاملِ نرمال، .blend و خروجی‌های کامل) روی گره‌اند؛ روی سایت فقط چیزی است که پنل برای پخشِ زنده لازم دارد: کلیپ‌های فشرده، GLBِ سبکِ مدل‌ها، بندانگشتی‌ها و MP4ِ کوتاهِ پیش‌نمایش (کلِ کاتالوگ ≈ ۳۳ مگابایت). پخشِ مستقیمِ پیش‌نمایش‌ها از گره عمداً انجام نشد: گره پشتِ NAT است و همیشه روشن نیست.

**اصلاحیهٔ ۱۰/۰۱:** خروجیِ رُبلاکس درست شد و اعتبارسنجِ خروجی حالا هندسهٔ پوست‌دارِ فایلِ بازخوانده را با مدلِ منبع می‌سنجد (`motionlib_core/geomcheck.py`)؛ فایلِ خراب تحویل نمی‌شود. در `product3d` عکسِ نامناسب پیش از صف رد می‌شود (`p3d_source.py`) و مدلِ خراب حکمِ `failed` و وضعیتِ «ناموفق» می‌گیرد.

**اصلاحیهٔ دومِ ۱۰/۰۱ (خروجیِ حرکت و عکس به سه‌بعدی):** پوستی که به استخوانِ بالادستِ لگن (Body) وزن داشت در مبدأ جا می‌ماند و هنگامِ راه‌رفتن کش می‌آمد؛ `blender_ops.merge_orphan_weights` آن را به لگن می‌دهد (خروجی و پیش‌نمایش). اعتبارسنج سه سنجهٔ تازه دارد که به مرجع وابسته نیستند یا جزئی‌ترند: `geomcheck.torn` (پارگی و جاماندن)، `compare_bones` (چرخشِ هر استخوان، حدِ ۳ درجه) و `compare_colors`؛ و در رُبلاکس هر قطعهٔ بدن جدا سنجیده می‌شود. رنگِ «رنگِ رأس × ضریب» پیش از نوشتنِ FBX ساده می‌شود (`simplify_materials_for_fbx`). سایت کارِ خروجی را فقط به عاملی با motionlib ≥ ۱٫۱ و ساختِ «عکس به سه‌بعدی» را فقط به عاملِ ≥ ۲٫۵۰ می‌دهد (`compute.services.motionlib_blocked`، `product3d_blocked`) و خروجی‌های ساختِ قدیم را نشانه می‌گذارد (`motionlib.nodejobs.public_result`).

## پیوست — دورِ «بازبینیِ بازارِ ۴» (بستهٔ mktfix3، ۱۴۰۵/۰۹/۲۲)

دو ایرادِ بزرگ و ایرادهای کوچکِ بازبینِ مستقلِ mktfix2 روی چغر (۳۴) و اباوان (۳۹)؛ همه عمومی و بی‌شناسهٔ فروشگاه:

- **طراحِ تبلیغ با عکسِ شفاف** ⇐ `apps/photoedit/designer/` (بخشِ «کالای تنها ⇒ صحنهٔ تازه» در README همان پوشه): کالا میانِ نوشته‌ها جا می‌گیرد، زمینه از رنگِ برند ساخته می‌شود و برچسب و لوگو در گوشهٔ خالی می‌نشینند. پیش از این بیشترِ الگوها با عکسِ شفاف زمینهٔ شطرنجی چاپ می‌کردند.
- **ترتیبِ عدد و تلفنِ رقمِ فارسی در همهٔ سندها** ⇐ `apps/common/bidi.py`: قطعهٔ چپ‌به‌راست حالا رقمِ فارسی/عربی، کسر («۱ ۱/۲»)، واحد («۶٫۳ bar»)، «×» و «+98» را هم می‌شناسد؛ تلفنِ «۰۹۱۹ ۹۱۲ ۲۵۱۷» در کاتالوگ، ارائه و صفحهٔ فرود دیگر «۲۵۱۷ ۹۱۲ ۰۹۱۹» کشیده نمی‌شود. مسیرها: `photoedit/textlayer._shape` (PNG/PDF/SVG-منحنی)، `render_svg` (SVGِ متنی)، `pptx` (LRM)، `pdf._visual` (لایهٔ متنِ قابلِ‌جست‌وجو)، `text_overlay.shape_rtl` (پوسترِ فروشگاه)، `thumbs/typo._shape` (تامبنیل). کشِ پیش‌نمایشِ طراحی با `design_studio.services.RENDER_REV` کلید می‌خورد تا PNGِ رندرِ قدیمی پس از استقرار دیده نشود.

## پیوست — «الان چه کاری انجام می‌شود» روی هر سرورِ پردازش (عاملِ ۲٫۴۵، ۱۴۰۵/۰۹/۲۸)

```
کامپیوترِ پردازش                                              سایتِ NM
 agent.py ──(Job.progress)──► now_page.Control ── ETA/مکث/لغو/برگرداندن
    │                               │
    ├─ now_page.Now ◄── nvidia-smi / Ollama / ComfyUI / دانلودها
    │      ▲   └── control/helper-snap.json ◄── node_helper.py (SYSTEM): فرایندها، TCP، رخدادهای SSH، کارهای تونل
    │      │                                   ▲ control/helper-in/*.json (فقط کنترل‌های مجاز) + زمان‌سنج‌های بازکردن
    │   http://127.0.0.1:8799 (Host/Origin + CSRF)  ◄── مرورگرِ همان کامپیوتر (میان‌برِ دسکتاپ)
    │
    ├─ GET  /api/v1/compute/node/now/  ─────────────────► now.node_queue (صف + purpose_fa)
    └─ POST /api/v1/compute/node/now/ (۱۵–۶۰ ثانیه) ────► now.store_snapshot ◄── پنل: NodeNowCard ⇄ /compute/nodes/<pk>/now/
```
- هزینه وقتی صفحه بسته است و پنل نگاه نمی‌کند: صفر (فقط هر ۶۰ ثانیه یک POST ِ کوچک از حافظهٔ عامل؛ بی PowerShell).
- قفل‌نشدنِ مالک: بستنِ دسترسی و مکثِ تونل همیشه زمان‌دار و خودکار باز می‌شوند؛ مکثِ تونل تیکِ «می‌دانم» می‌خواهد.
- ایمنی: صفحه فقط روی 127.0.0.1؛ هیچ توکن/رمز/کلیدی نشان داده نمی‌شود (`now_info.mask`)؛ دستیار فقط pid ِ نشست‌های شناخته‌شده را می‌بندد.
- **جهتِ صریحِ خانه‌های جدول** ⇐ `design_studio/catalog_pages.cell_dir` (= `bidi.content_dir`) و `typeset.is_rtl` («auto» = هر حرفِ فارسی ⇒ راست‌به‌چپ): خانهٔ «۹۰ mm · بات فیوژن · ۲۶ · ۶٫۳ bar» راست‌به‌چپ با قطعه‌های جدا چیده می‌شود؛ سایز و کد چپ‌به‌راست. خطِ تراز‌دوطرفه و شکستنِ خط تلفن را یک واژه می‌بینند.
- **برنامهٔ بازاریابی** (`apps/mktplan`): متنِ خطای فارسی همه‌جا (`errors.py`؛ یادداشتِ پیوندها هم)، کارتِ دارای بخشِ ناموفق «ناموفق» است نه «آماده» و دوباره در صفِ ماندگار ساخته می‌شود، برچسبِ پیوند از عنوانِ امروز با نامِ فارسیِ برند و ژستِ فارسی، نامِ دور با رقمِ فارسی، شمارنده‌های کامل، عقب‌نشینیِ کهنهٔ «سرور خاموش» بی‌تناقض، **تقویمِ زنده** (`pace.py`: کارِ منتظرِ تاریخ‌گذشته نمی‌ماند و دو برنامهٔ یک فروشگاه روی هم نمی‌افتند؛ تیکِ هر ۱۰ دقیقه)، **دورِ تازه بی‌تکرار** (قلاب/زاویه/پیامکِ دورِ تازه + نگهبانِ `producers.freshen_item`)، کاروسلِ «قبل و بعد»ِ واقعی، «برای چه کسی؟» کامل، کارِ «بانکِ ایده» پر از ایده‌های استفاده‌نشدهٔ بانک. فرمان‌ها: `mktplan_repair --only drafts,fresh,ideas,labels,calendar` و بررسی‌های تازهٔ `mktplan_verify` (`overlap`، `refs_text`، `cycle_repeats`).
- **پنل**: کارت‌های آمارِ «برنامهٔ بازاریابی» با «در حالِ ساخت» و «هنوز ساخته نشده» (جمع = کل).
- **بی‌تغییر**: نه مهاجرت، نه وابستگیِ تازه، نه متغیرِ محیطی، نه سرویس؛ سمتِ گرهٔ پردازش تغییری ندارد. «نشانیِ پایهٔ لینک‌ها» (`PUBLIC_BASE_URL`) کارِ مالک است (NM دامنه ندارد).

## پیوست — پس‌ماندهٔ دورِ ششم (بستهٔ nmpolish، ۱۴۰۵/۰۹/۲۸)

ایرادهای کوچکِ بازبینِ sweep4؛ فایل‌ها در [`FILES-fa.md`](FILES-fa.md).

- **«backend unreachable» پس از ری‌استارتِ سایتِ عمومی — علتِ واقعی:** بک‌اند در دسترس بود و در چند ده میلی‌ثانیه جواب می‌داد، ولی جوابِ `/api/v1/site/showcase/`، `/api/v1/site/faq/` و `/api/v1/blog/articles/` **فهرستِ خالی** بود (هنوز ردیفی در ادمین ثبت نشده). `lib/showcase.ts`، `lib/faq.ts` و `lib/blog.ts` «خالی» را با «در دسترس نیست» یکی می‌گرفتند و همان پیامِ گمراه‌کننده را می‌نوشتند؛ برای همین تلاشِ دوباره و گرم‌کردنِ sweep4 اثری نداشت (کندی/ترتیبِ شروع/fetch ِ زمانِ ساخت علت نبود). اصلاح: `lib/api.ts` حالا `askReach()` دارد ({data، reached}) و `announce()` (در `showcase`/`faq`/`blog`/`site`/`seoPages`) سه حالت: `live` / `empty` («the backend answered with no rows yet — showing the copy in this repo») / `unreachable` (فقط وقتی بک‌اند واقعاً جواب نداد؛ تنها حالتِ warn). هر موضوع/حالت یک بار در هر پروسه لاگ می‌شود و تغییرِ حالت دوباره لاگ می‌شود. رفتارِ صفحه عوض نشد: خالی یا قطع ⇐ همان کپیِ مخزن نشان داده می‌شود. `deploy/nm/nm-website-warm.sh` می‌ماند (لایهٔ دوم برای قطعیِ واقعی). آزمون: `website/scripts/test-api-reach.mjs`؛ اثبات: ۳ ری‌استارتِ واقعیِ سرورِ standalone ِ ساخته‌شده از همین کد (پورتِ جدا) ⇐ ۰ خطِ «backend unreachable»، در برابرِ کپیِ ساختِ زنده که با همان بک‌اند این خط را می‌نوشت.
- **وضعیتِ یکسانِ کارِ سه‌بعدیِ منتظر:** صفحهٔ کار هم‌زمان «در صفِ سرورِ پردازش است و خودکار اجرا می‌شود» و «منتظرِ کارگر — کسی مناسب نیست» می‌گفت، با «standard»، «413 فریم، 720x1280»، «~1033 دقیقه» و «150.5 MB of 380.2 MB (39%) 17 KB/s». حالا `up3d.services.waiting_info` کلیدهای `status`/`badge`/`tone` را می‌دهد (`waiting_status`): کارگرِ آماده ⇐ صفِ سرورِ پردازش (عیناً `compute.install_wait.status_fa("up3d.render")`، همان منطقِ «چرا منتظر است» ِ صفِ پردازش) ⇐ سرورِ با عاملِ قدیمی ⇐ کیفیتِ GPU بی‌کارگر ⇐ بی‌کارگر؛ برای هر نوعِ کار (render/export/contact/thumbnail). پنل (`queueText.waitText`) همین یک جمله را در سرصفحه، کادرِ «وضعیت»، عنوانِ هشدار و فهرستِ کارها نشان می‌دهد (پیامِ کهنهٔ لحظهٔ آماده‌سازی برای کارِ منتظر پنهان است). `install_wait.detail_fa` پیشرفتِ دانلودِ گره را فارسی می‌کند («۱۵۰٫۵ از ۳۸۰٫۲ مگابایت دانلود شده (۳۹٪)، ۱۷ کیلوبایت در ثانیه») و متنِ فنیِ انگلیسیِ ناشناخته را به پنل نمی‌فرستد؛ `job_json.profile_label` نامِ فارسیِ کیفیت است؛ پیام و لاگِ تازهٔ کار رقمِ فارسی دارند. آزمون: `up3d/tests_wait_status.py`، `frontend/tests/up3d-queue.test.ts`.
- **توضیحِ فارسی:** شکاف‌های باقی‌ماندهٔ فایل‌های sweep4 (نوع‌ها و تابع‌های `website/lib/*.ts`، `VersionBadge.tsx`، `versionFormat.ts`، کمکی‌های دو آزمونِ فرانت) پر شد. `motion/tools/render.mjs` عمداً دست نخورد: هشِ آن جزوِ شناسهٔ بستهٔ رندرِ موشنِ گره است و هر تغییری (حتی کامنت) دانلودِ دوبارهٔ بستهٔ بزرگ روی خطِ ناپایدارِ سرورِ پردازش را لازم می‌کند؛ همراهِ تغییرِ کارکردیِ بعدیِ آن انجام شود.
- **تاریخچهٔ git ِ عمومی:** نشانیِ شبکهٔ داخلیِ دفتر هنوز در commitهای قدیمیِ مخزنِ عمومی هست (HEAD پاک است)؛ بازنویسیِ تاریخچه تصمیمِ مالک است و انجام نشد.
- **سرویس و فرایندِ تازه ندارد:** نه مهاجرت، نه وابستگی، نه متغیرِ محیطی، نه تغییرِ systemd، نه تغییرِ سمتِ گره. استقرار: ساختِ پنل، ساختِ سایتِ عمومی (`next build` + کپیِ static/public/assets) و ری‌استارتِ `nm-website`، `nm-reload`.


## پیوست — سخت‌سازیِ تولیدِ سرورهای پردازش (بستهٔ nodeprod، عاملِ ۲٫۴۶، ۱۴۰۵/۰۹/۲۹)

خواستِ مالک (۰۹/۲۹): «با قطعِ برق و همه‌چیز وارد تولیدِ واقعی می‌شویم؛ هر دو سیستمِ پردازش باید درست، بهینه و پایدار کار کنند.» همهٔ
قاعده‌ها عمومی‌اند (برای گرهٔ هر مشتری، بی شمارهٔ گرهٔ خاص). فایل‌ها در [`FILES-fa.md`](FILES-fa.md).

- **موسیقی (ACE-Step) از پوشهٔ دادهٔ گره** — `processing/audio/acestep_server.py`: `--home` (پیش‌فرض NM_DATA، پوشهٔ کد فقط عقب‌نشینیِ
  قدیمی) و فرمانِ پیش‌فرضِ `services.json` با `--home "${NM_DATA}"`؛ پیش‌فرضِ کهنهٔ نوشته‌شده در `services.json` خودکار عوض می‌شود
  (`agent.migrate_old_starts`؛ فرمانِ دست‌نوشتهٔ مالک دست نمی‌خورد). junction ِ `<code>\vendor` دیگر لازم نیست (اگر باشد هم کار می‌کند).
  API ِ خودِ ACE-Step چک‌پوینت‌ها را همیشه از `<repo>\checkpoints` می‌خواند؛ بخش‌های لازمی که فقط در `models\acestep\checkpoints` ِ NM
  هست با پیوند (junction) در دسترس می‌شوند و پوشهٔ موجود هرگز پاک نمی‌شود.
- **هیچ دانلودی داخلِ زمانِ کارِ مشتری** — بررسیِ «مدلِ اصلی» ِ ACE-Step (که LM ِ ۴ گیگابایتی را هم می‌خواست و روی اولین کار ۵ تا ۱۰
  گیگابایت دانلود می‌کرد) به سه بخشی که بار می‌شود محدود شد و هر دانلودِ خودکارش ممنوع است: سرور با خطِ `NM_MODELS_INCOMPLETE` و کدِ
  ۳ بسته می‌شود. عامل (`prepare_audio`) در این حالت و وقتی مدل نیست/در حالِ دانلود است، دانلود را «کارِ خودِ گره» می‌کند
  (`prepare_models_on_node` ⇐ `DOWNLOADS.start`: بازهٔ دانلود، «فقط دستی» و مکثِ مالک رعایت می‌شود) و سایت کار را فقط به گره‌ای می‌دهد
  که مدل را دارد (`caps.audio` + `services.audio_blocked`، مثلِ قبل).
- **«گره آماده نیست» تلاشِ کار را نمی‌سوزاند** — عامل: `NodeNotReady` (سرویس بالا نیامد / مدل نیست / در حالِ دانلود / Ollama در
  دسترس نیست / مدل روی همین گره نیست) ⇐ پایانِ تکرارپذیر با `meta.node_not_ready` + `why_fa` + `wait_s`، و همان نوع تا `wait_s` روی گره
  بسته می‌شود (`node_ready.EnvBlocks` ⇐ `caps.env_blocked`). سایت (`node_guard.note_not_ready` در `services.finish`): تلاش برمی‌گردد،
  دلیلِ فارسی پیامِ کار می‌شود، همان کار تا مهلت به همان گره داده نمی‌شود (`not_ready_here`) ولی گرهٔ توانای دیگر همان لحظه می‌گیردش؛
  سقف `NM_COMPUTE_MAX_NOT_READY` (۲۰) تا حلقهٔ بی‌پایان نشود. `job_blocked` هم `env_blocked` را رعایت می‌کند.
- **عاملِ کشته/به‌روزشده در چند ثانیه برمی‌گردد و کارش گم نمی‌شود** — `START.bat` دیگر `timeout.exe` صدا نمی‌زند (زیرِ اجرای پنهان با
  ورودیِ NUL فوراً برمی‌گشت و شیمِ `timeout.cmd` بی `call` هرگز برنمی‌گشت): خوابِ ۱۰ ثانیه‌ایِ پایتون، `ping` پشتیبان. سایت
  (`api._after_restart` ⇐ `node_guard.requeue_restarted`): وقتی `caps.started_at` ِ heartbeat عوض شد (اولین پیامِ فرایندِ تازه، پیش از
  گرفتنِ هر کار)، کارهای در حالِ اجرای همان گره که پیش از این لحظه (ساعتِ سایت) گرفته شده بودند بی‌شمارشِ تلاش همان لحظه به صف
  برمی‌گردند (سقفِ `NM_COMPUTE_MAX_LOST`)؛ خروجیِ ماندهٔ صندوقِ عامل با `adopt_orphan` همچنان پذیرفته می‌شود.
- **سنجاق به گرهٔ خاموش انباشته نمی‌شود** — `node_guard.release_pins` (هر دقیقه از `expire_overdue`): آزمونِ خودکارِ گره‌ای که بیش از
  `NM_COMPUTE_SELFTEST_OFFLINE_MIN` (۶۰) دقیقه خاموش است با یادداشتِ فارسی لغو می‌شود؛ کارِ واقعیِ سنجاق‌شده پس از
  `NM_COMPUTE_PIN_FALLBACK_MIN` (۳۰) دقیقه، اگر گرهٔ خواسته‌شده خاموش است یا نمی‌تواند بگیردش، به هر گرهٔ توانا سپرده می‌شود (node.*،
  کلونِ صدا و گفتارِ صدای ساخته‌شدهٔ کیت سنجاقِ سخت‌اند).
- **سلامتِ گره در پنل** — heartbeat از پیش دما/VRAM/مصرفِ کارت و فضای درایوِ داده را داشت؛ عاملِ ۲٫۴۶ فضای درایوِ سیستم
  (`disk_sys_free_gb`، C:) را هم می‌فرستد. `node_health.health` (کلیدِ `health` در `nodes/`) هشدارهای فارسی می‌سازد: خاموشِ بیش از
  `NM_NODE_DOWN_ALERT_MIN` (۱۰) دقیقه، C: ِ کمتر از `NM_NODE_SYS_DISK_LOW_GB` (۴۰)، درایوِ دادهٔ کمتر از `NM_NODE_DATA_DISK_LOW_GB` (۲۰)،
  کارتِ داغ‌تر از `NM_NODE_GPU_HOT_C` (۸۵)؛ و نوع‌های بستهٔ گره و هشدارِ Ollama ِ بیرونی. پنل: `NodeHealth.tsx` زیرِ نوارهای حافظه.
- **Ollama ِ برنامهٔ سینیِ مالک** — `processing/ollama_guard.py`: سرورِ گوش‌دهنده‌ای که عامل روشنش نکرده را تشخیص می‌دهد، چهار تنظیمِ
  «یک مدل / بی‌هم‌زمانی / flash attention / KV q8» را در محیطِ کاربر (HKCU\Environment) می‌خواند و فقط کلیدهای **جاافتاده** را
  ماندگار می‌نویسد (مقدارِ خودِ مالک دست نمی‌خورد؛ `NM_OLLAMA_FIX_ENV=0` ⇐ فقط هشدار)؛ برنامهٔ مالک بسته یا ری‌استارت نمی‌شود — با باز و
  بسته شدنِ بعدیِ آن اعمال می‌شود. `caps.ollama_guard` + هشدارِ فارسی در لاگ (هر ۶ ساعت یک بار) و پنل.
- **مدلِ متنِ هر گره** — `ollama_remote.generate` به کار `model_alternatives` (زنجیرهٔ همان نوع از `model_catalog.CHAINS`؛ با تصویر
  زنجیرهٔ بینایی) می‌دهد؛ صف (`node_guard.ollama_blocked`) کار را فقط به گره‌ای می‌دهد که مدل یا (عاملِ ۲٫۴۶، `caps.ollama_model_choice`)
  یکی از جایگزین‌ها را دارد؛ عامل (`ollama_jobs.choose_model`) اولین جایگزینِ نصب‌شده را اجرا می‌کند و کلیدِ `think` را برای مدلِ تازه
  درست می‌کند (Qwen3 ⇐ `false`، بقیه ⇐ حذف). فهرستِ مدلِ نامعلوم ⇐ رفتارِ قبلی.
- **بی‌تغییر**: نه مهاجرت، نه وابستگیِ تازه، نه سرویسِ تازه. متغیرهای اختیاریِ تازه (همه با پیش‌فرض): `NM_COMPUTE_MAX_NOT_READY`،
  `NM_COMPUTE_PIN_FALLBACK_MIN`، `NM_COMPUTE_SELFTEST_OFFLINE_MIN`، `NM_NODE_DOWN_ALERT_MIN`، `NM_NODE_SYS_DISK_LOW_GB`،
  `NM_NODE_DATA_DISK_LOW_GB`، `NM_NODE_GPU_HOT_C`؛ روی گره: `NM_ACESTEP_ALLOW_DOWNLOAD`، `NM_NODE_AUTO_PREPARE`، `NM_OLLAMA_FIX_ENV`.

## پیوست — رفعِ کمبودهای سخت‌سازیِ تولید (بستهٔ nodeprod-fix، عاملِ ۲٫۴۷، ۱۴۰۵/۰۹/۳۰)

- **دیسکِ پرِ سایت کارِ مشتری را نمی‌سوزاند** — نتیجهٔ کارِ تمام‌شده اگر به‌خاطرِ کمیِ جای دیسکِ سایت پذیرفته نشود
  (`compute.transfer.upload_refusal` ⇐ ۵۰۷)، دیگر `FAILED` نمی‌شود: `node_guard.requeue_for_site_disk` آن را بی‌شمارشِ تلاش با پیامِ
  انتظارِ فارسی به صف برمی‌گرداند و `result.site_disk = {need, count, since, node}` می‌نویسد. تا جای خالی کمتر از `need` است
  `node_guard.site_disk_blocked` (داخلِ `services.job_blocked`) آن را به هیچ گره‌ای نمی‌دهد، `release_pins` سنجاقش را آزاد نمی‌کند و
  `transfer.disk_hold` به GET/PUT ِ تکه‌های همان کار ۵۰۷ می‌دهد (بی `adopt_orphan`). صندوقِ خروجیِ عاملِ ۲٫۴۷ ۵۰۷ را «wait» می‌گیرد:
  نتیجه را نگه می‌دارد و بقیهٔ ورودی‌ها را معطل نمی‌کند؛ با آزاد شدنِ جا همان نتیجه می‌رسد و کار با همان یک تلاش تمام می‌شود (اگر
  نرسید، کار دوباره ساخته می‌شود). سقف `NM_COMPUTE_SITE_DISK_MAX_REQUEUE` (۲۰)؛ مهلتِ انتظارِ مالک (`max_wait`) دلیلِ «جای دیسکِ سایت» را می‌نویسد.
- **ذخیرهٔ دیسکِ سایت** — `transfer.DISK_RESERVE` از `NM_COMPUTE_UPLOAD_RESERVE_MB` (پیش‌فرض ۲۰۴۸، پیش‌تر ثابتِ ۳ گیگ): همان ذخیرهٔ
  دانلودِ بستهٔ مدل و بالای آستانهٔ ۱۵۰۰ مگابایتیِ `/root/nm-disk-emergency.sh`. برای برگرداندنِ رفتارِ قبلی: `NM_COMPUTE_UPLOAD_RESERVE_MB=3072` در `.env`.
- **مسیریابیِ پیش‌دستانهٔ موتورهای صوتی** — عاملِ ۲٫۴۷ در heartbeat `caps.audio_jobs_ready` را هم می‌فرستد (`agent.audio_jobs_ready`):
  نصب کامل، بسته در حالِ دانلود نیست و هیچ وزنی ناقص نیست (`node_ready.weights_complete`: کمتر از ۱ مگابایت یا با «.part»).
  `services.audio_blocked` با `False` کار را اصلاً به آن گره نمی‌دهد. کارهای Ollama از پیش با فهرستِ مدل‌ها، و مات‌کردن/چندزاویه/سه‌بعدی
  با `caps.*_ready` پیش‌دستانه بودند؛ `NodeNotReady` فقط پشتیبانِ موارد پیش‌بینی‌نشده است.
- **پنل** — آخرین خطای گره با توضیحِ فارسی (`api.error_fa` ⇐ `report.explain`؛ قاعدهٔ تازهٔ `dll_missing` برای «Unable to load DLL»)
  و متنِ خام در راهنمای موس؛ عددهای سلامتِ گره با ممیزِ فارسی «٫».

## پیوست — insightup (۱۴۰۵/۰۹/۲۹): nm_insight ۱٫۲٫۴ و برچسب‌های فارسیِ صفحه‌های سه‌بعدی

- **nm_insight ۱٫۲٫۴ در NM:** کدِ NM عوض نمی‌شود؛ فقط wheel ِ ۱٫۲٫۴ (`/opt/nm-insight/dist`)، `collectstatic` و `nm-reload` (مهاجرت ندارد؛ هنوز `0010`). سپس یک بار، بعد از نسخهٔ پشتیبانِ دیتابیس با sqlite3 backup API،
  `manage.py nm_insight_reclassify_scanners --apply`: بازدیدکننده‌هایی که فقط مسیرهای کاوشِ اسکنر (‎/.env‎، ‎/.git/config‎، ‎/wp-login.php‎ …) را خواسته‌اند ربات می‌شوند و این مسیرها از «پربازدیدترین صفحه‌ها» ِ حالتِ بی‌ربات بیرون می‌روند.
  وارسی: `/root/stage/insightup-verify.py` (فقط‌خواندنی) و `manage.py nm_insight_check_counts` (هر عددِ لینک‌دار == ردیف‌های فهرستِ مقصد). جزئیاتِ ارتقا: `docs/insight-fa.md`.
- **صفحه‌های سه‌بعدی بی متنِ انگلیسی/رقمِ لاتین:** نشانِ «ویدئو آماده (…)» ِ داشبورد نامِ فارسیِ کیفیت را از `result.profile_label` (سرور: `services.profile_title`) می‌گیرد؛
  گزارشِ لحظه‌به‌لحظه و پیامِ کار با `format.logFa` نمایش داده می‌شوند (برچسبِ وضعیت، گامِ موتور، کیفیت، نتیجهٔ کنترلِ کیفیت، دستگاه و خطای انگلیسیِ سرویس ⇐ فارسی، همهٔ رقم‌ها فارسی).
  متنِ ذخیره‌شده و کارگر/گره دست نمی‌خورند — فقط نمایش؛ پس گزارشِ کارهای قدیمی هم فارسی دیده می‌شود. صفحهٔ کارگرها و دارایی‌ها هم کیفیت و عددها را فارسی نشان می‌دهند.
- **راهنمای «اجرا روی CPU» فقط با دکمه:** جملهٔ وضعیتِ کارِ GPU-لازم (`services.waiting_status`) فقط وقتی به «اجرا روی CPU» اشاره می‌کند که کارگری آنلاین است،
  یعنی همان شرطی که `WaitingAlert` دکمه را نشان می‌دهد (`canCpu`)؛ کادرِ «کارگرهای رندر» ِ داشبورد هم فقط وقتی کارگرِ CPU ِ آنلاین هست از آن نام می‌برد.
- **سرویس و فرایندِ تازه ندارد:** نه مهاجرتِ NM، نه وابستگی، نه متغیرِ محیطی، نه تغییرِ systemd، نه تغییرِ سمتِ گره. استقرار: پنل (tsc + vite build) و `nm-reload`.

### insightup-fix (۱۴۰۵/۱۰/۰۱): باقیِ متنِ لاتینِ صفحه‌های سه‌بعدی

- **ستونِ «کیفیت» ِ فهرستِ کارها** (`JobsPage`) و **آمارِ سرعتِ هر کیفیت** در جدولِ کارگرها (`WorkersPage`) دیگر شناسهٔ خام (`standard`/`animatic`) نشان نمی‌دهند؛ هر دو از `format.profileFa` می‌گذرند.
- **بی پسوندِ لاتینِ وضوح:** `format.resFa` «720p/4K» را «۷۲۰ پیکسل/۲۱۶۰ پیکسل» می‌کند و `profileFa` برچسبِ سرور (`profile_label`) را هم از آن رد می‌کند؛ خطِ توانِ داشبورد «۷۲۰ / ۱۰۸۰ / ۲۱۶۰ پیکسل» است و اندازه‌های راهنما رقمِ فارسی دارند.
  نسخهٔ عامل و Blender با `format.versionFa` («2.49» ⇒ «۲٫۴۹»). متنِ API و رجیستری دست نمی‌خورد (فقط نمایش).
- **راهنمای «اجرا روی CPU» = دکمه:** شرطِ دکمه یک‌جا در `format.canRunOnCpu(job)` است؛ `WaitingAlert` از همان استفاده می‌کند و داشبورد فقط وقتی راهنما را نشان می‌دهد که
  `waiting.some(canRunOnCpu)` باشد، یعنی دکمه واقعاً روی همان صفحه دیده شود (کارگرِ CPU ِ آنلاین به‌تنهایی کافی نیست).
- بی مهاجرت، وابستگی، متغیرِ محیطی، سرویس یا تغییرِ سمتِ گره؛ آزمون: `frontend/tests/up3d-fa-labels.test.ts`.
- **ویرایشگرِ پروژه** (`editor/Summary`، `SidePanels`، `QualityPanel`): نامِ کیفیت با `profileFa`، نتیجهٔ کنترلِ کیفیت با `format.qcFa` و وضوح با «پیکسل»؛ `api.label` هم از `resFa` می‌گذرد.
- **هش‌های طلاییِ موتورِ تولید** (`apps/projects/tests_data/generator_golden.json`) با تغییرِ عمدیِ «استعلام قیمت/رایگان» هماهنگ شد (دو آزمونِ `CompatTests`).

## پیوست — دورِ «کارِ واقعی با دو فروشگاه» (نسخهٔ ۴٫۴۷، عاملِ ۲٫۵۳، ۱۴۰۵/۱۰/۰۵)

ایرادهایی که با کار کردنِ واقعی از پنلِ دو فروشگاه پیدا شد، و جای اصلاحِ هر کدام:

- **خواندنِ عدد در گفتار** (`services/audio/lexicon.py` ⇐ `spell_numbers_in`): اول تاریخ و شمارهٔ تلفن با `fa_pron.normalize.spell_dates/spell_phones`
  به شیوهٔ گفتاری نوشته می‌شود، بعد عددهای دیگر؛ کدی که با صفر شروع می‌شود رقم‌به‌رقم خوانده می‌شود.
- **جای خالیِ «[a]» در متنِ ویرایش‌شده** (`apps/mktplan/ai.py` ⇐ `polish_outcome`): اگر مدل جای خالیِ تازه‌ای بسازد که در پیش‌نویس نبود، متنِ خودِ ما می‌ماند.
- **صفحهٔ فرودِ فروشگاهِ خدماتی** (`apps/design_studio/ui_doc.py` ⇐ `starter_blocks`/`service_blocks`، دادهٔ آن `apps/mktplan/knowledge.points_from_store`):
  از دانشِ برندِ خودِ فروشگاه پر می‌شود؛ قیمتِ نمونه و متنِ نمایشی نمی‌آید.
- **مدلِ متن به اندازهٔ رایانه** (`processing/ollama_jobs.py`، `services/ai/model_catalog.py`): مدلی که در حافظهٔ کارت و رمِ رایانه جا نمی‌شود انتخاب نمی‌شود، چون صفِ همهٔ کارها را می‌بندد.
- **جابه‌جا شدنِ پوشهٔ ComfyUI** (`processing/agent.py` ⇐ `load_services_cfg`، `comfy_start_gone`، `comfy_env_follow`): اگر مسیرِ ذخیره‌شده دیگر نیست، عامل دوباره دنبالش می‌گردد.
- **نصبِ ناقصِ Vosk** (`processing/`، بخشِ نصبِ گفتار ⇒ متن): فایل‌های ویندوزیِ جامانده خودکار گرفته می‌شود.
- **صفحهٔ نرم‌افزارِ ساختگی در ویدیوی هوش مصنوعی** (`services/video/scene_state.py` ⇐ `shows_screen`، `without_screens`، `NO_SCREENS`):
  مدلِ ویدیو نوشته و صفحهٔ برنامه را بی‌معنی می‌سازد؛ پس صحنه‌ای که موبایل یا داشبورد نشان بدهد پیش از ساخت به صحنهٔ واقعیِ آدم و محیط تبدیل می‌شود.
  قاعدهٔ همین در پرامپتِ سناریو هم هست (`services/ai/prompts/video_script.py`).
- **نمرهٔ ویدیویی که دیده نشده** (`services/video/qc.py` ⇐ `unseen_cap`): اگر مدلِ بینا تصویر را ندیده باشد، نمره هرگز «عالی» نمی‌شود و پنل «خودتان ببینید» می‌نویسد.
- **مدلِ بینا** (`services/ai/model_catalog.py`، `processing/ollama_jobs.py`): فقط مدلی برای دیدنِ تصویر انتخاب می‌شود که واقعاً بخشِ بینایی دارد. روی کارتِ ۱۲ گیگی `gemma3:12b-vision` جا می‌شود.
- **حسابِ بستهٔ توکن در گفتگو با مشتری** (`apps/customers/agent.py` ⇐ `credit_math`): تعداد و قیمتِ هر بسته را خودِ برنامه حساب می‌کند و به مدل می‌دهد؛ عددی که در داده‌ها نیست رد می‌شود.
- **ادعای ساختگی در کپشن** (`apps/content/caption_guard.py`، `caption_rules.py`): نقلِ قولِ مشتریِ خیالی و عددی که از دادهٔ فروشگاه نیامده پذیرفته نمی‌شود.
- **صفِ کارهای منتظر** (`config/settings.py` ⇐ `CELERY_TASK_ROUTES`): هر کاری که منتظرِ سیستمِ پردازش می‌ماند در صفِ `ai` است، نه `celery`؛ وگرنه چهار کارِ منتظر، انتشارِ زمان‌بندی‌شده را هم نگه می‌داشت.
  کارِ تازه‌ای که `run_generation` یا نوبتِ نود را صدا می‌زند باید به همین فهرست اضافه شود (`apps/compute/tests_routes.py` این را می‌سنجد).
- **موسیقی و صدا** (`services/audio/studio.py`، `node_audio.py`، `services/editing/audioqc.py`): سکوتِ آخرِ موسیقی بریده می‌شود، موسیقیِ زیرِ گفتار تا آخر ادامه دارد و خروجیِ درستِ نود برداشته می‌شود.
- **رنگ و کیفیتِ مدلِ سه‌بعدی** (`processing/product3d/p3d_pipeline.py`، `p3d_qc.py`): رنگِ مدل با عکسِ اصلی مقایسه و اصلاح می‌شود.
- **کاتالوگ** (`apps/design_studio/catalog_doc.py`): قیمتِ دو واحدی در یک خط، و زیرِ QR نشانیِ واقعی.
- **عکسِ کاملِ کالا در کاتالوگ و ارائه** (`apps/design_studio/images.py` ⇐ `crop_cuts`؛ `catalog_pages.py` ⇐ `Ctx.fit`؛ `deck_slides.py` ⇐ `_picture`):
  پیش از چیدن، پهنای محتوای عکس با قابِ صفحه مقایسه می‌شود؛ اگر برش بخشی از کالا یا نوشتهٔ عکس را ببُرد، عکس کامل گذاشته می‌شود. عکسِ بی‌پس‌زمینه سایهٔ جعبه‌ای نمی‌گیرد.
- **خروجیِ قابلِ فروشِ استودیوی طراحی** (`apps/design_studio/products.py` ⇐ `buyer_specs`، `pitch`، `order_lead`؛ `catalog_pages.py` ⇐ `_feature`، `_wide_cards`؛ `deck_doc.py`؛ `ui_doc.py` ⇐ `shop_blocks`، `to_site`):
  کاتالوگ، ارائه و صفحهٔ فرود با مشخصاتِ پاک‌شدهٔ واقعی، عکسِ واقعی و صفحهٔ پر ساخته می‌شود. قاعده‌ها در `apps/design_studio/README-fa.md` بخشِ «خروجیِ قابلِ فروش».
- **سایتِ مشتری در گوگل و واتساپ** (`apps/code_generation/page_meta.py`؛ جای نوشتنش `generator.py` ⇐ `_templates` و `tpl.py` ⇐ `BASE_TPL`، `PAGE_TPL`): عنوانِ زبانه، توضیح،
  کارتِ اشتراک و نشانِ مرورگر از متن و عکسِ خودِ همان صفحه ساخته می‌شود. سایت‌های قبلی با انتشارِ بعدی می‌گیرند. سبد و تسویه‌حساب در گوگل نمی‌آیند.
- **کارت‌های عکس‌دارِ سایت‌ساز** (`apps/projects/builder/components/lib_cards.py`): عکس تا لبهٔ کارت می‌رسد؛ پنج، شش و نُه کارت در سه ستون و روی گوشی دو کارت در هر ردیف. قاعده‌ای که باید از
  `.nbc .nbc-card` جلو بزند با `.nbc ` شروع می‌شود، وگرنه بی‌اثر است.
- **تامنیل: کارتِ عکس و کلاژ** (`apps/thumbs/render.py` ⇐ `put_photo`، `styles.py` ⇐ `_collage_cells`، `_cut_on_card`): کلاژ به شمارِ عکس‌های واقعی چیده می‌شود (یک عکس = یک کارتِ بزرگ روی دو کاغذِ رنگی)؛
  سایه روی بومِ بزرگ‌تر از کارت کشیده می‌شود؛ نمادِ فهرست زیرِ برچسب می‌نشیند و در بنرِ کم‌ارتفاع حذف می‌شود. همتای InstAI: `instai/covers/engine/` (نسخهٔ ۰٫۳۴٫۱).
- **سندِ تجاری برای مشتری** (`apps/trade/docs_pdf.py`، `pdfkit.py`): لوگو و راهِ تماس از فروشگاه، مبلغ به حروف، تلفنِ بین‌المللی در سندِ انگلیسی، ستونِ خالی حذف و ستون‌ها هم‌راستا.
- **لنگرِ بخش در سایت‌ساز** (`apps/projects/builder/clean.py` ⇐ `ANCHOR_RE`؛ `builder/render.py` ⇐ `attrs`): `props.anchor` همان `id`ِ بخش می‌شود و منوی سایتِ یک‌صفحه‌ای با `#products` به آن می‌پرد.
- **جدا کردنِ پس‌زمینه روی کارتِ گرافیک** (`processing/photo_matting.py` ⇐ `dml_no_fusion`، `device_note`): BiRefNet با یکی‌کردنِ گرافِ DirectML بیش از ۱۲ گیگ می‌خواست
  و بی‌صدا به پردازنده می‌افتاد. آن بهینه‌سازی برای این مدل خاموش است و اگر باز هم به پردازنده بیفتد، علتش در نتیجهٔ کار نوشته می‌شود.
- **پیشنهاد نکردنِ سرویسِ خراب** (`processing/agent.py` ⇐ `ServiceManager.startable`، `_start_failed`، `START_RETRY_S`): سرویسی که دو بار پشتِ هم بالا نیامده یا برنامه‌اش پاک شده
  ده دقیقه «آماده» اعلام نمی‌شود؛ وگرنه کار به رایانه‌ای می‌رفت که نمی‌توانست انجامش بدهد.
- **گفتار ⇒ متن در نصبِ تازه** (`processing/requirements.d/asr-gpu.json`، `processing/asr_worker.py` ⇐ `opens_audio`): faster-whisper نسخهٔ کتابخانه‌هایش را باز گذاشته
  و نصبِ تازه نسخه‌های ناسازگار می‌آورد (`av`، `requests`، `setuptools`)؛ همه را ثابت کرده‌ایم و باید با هم عوض شوند. وارسیِ نصب هم حالا یک فایلِ صدا را واقعاً باز می‌کند، نه این‌که فقط کارت را ببیند.
- **نشانهٔ ثبتِ ماژول‌های عامل** (`multiangle_jobs.py`، `product3d_jobs.py`، `brandchar_jobs.py`، `motionlib_jobs.py` ⇐ `register`): هر ماژول روی `Capabilities.probe` یک پوشش می‌گذارد؛
  پوششِ تازه باید نشانه‌های قبلی‌ها را نگه دارد، وگرنه ثبتِ دوباره پوششِ تکراری می‌سازد.
- **اولین تماسِ نود پس از به‌روزرسانی** (`apps/compute/api.py` ⇐ `heartbeat`؛ `autopilot.on_heartbeat(step=False)`؛ `selftests/runner.py` ⇐ `start_run`): در جوابِ heartbeat فقط فهرستِ آزمون‌ها ثبت می‌شود
  و کارهایش را `autopilot.tick` (هر دقیقه) می‌سازد. پیش از این همان یک درخواست بیش از ۶۰ ثانیه طول می‌کشید و نود «سایت در دسترس نیست» می‌دید. دکمه‌های «آزمون» و «دوباره» در پنل هم با `step=False` فوری جواب می‌دهند.
- **آمارِ گفتگوها** (`apps/analytics/services.py` ⇐ `real_conversations`): گفتگوی آزمایشیِ خودِ صاحبِ فروشگاه در پنل، مشتری حساب نمی‌شود.
- **نامِ کارِ منتظر در صف** (`apps/jobs/queue_overview.py` ⇐ `_job_titles`): هر ردیف می‌گوید برای کدام مطلب است («تولید کپشن: …»).
- **وقتی سیستمِ پردازش خاموش است** (`apps/customers/views.py` ⇐ گفتگوی آزمایشی؛ `apps/customers/ai_retry.py`): پنل می‌گوید مشتریِ واقعی در این حالت چه می‌بیند (پیامِ «پیام شما رسید») و این‌که جوابِ کامل بعداً خودکار می‌رود.

## پیوست — دورِ «خروجیِ قابلِ فروش» (نسخهٔ ۴٫۴۹، عاملِ ۲٫۵۴، ۱۴۰۵/۱۰/۰۵)

خروجی‌های واقعیِ دو فروشگاه یکی‌یکی با چشمِ مشتری دیده شد. هر چه قابلِ فروش نبود، همان‌جا در کد اصلاح شد:

- **عکسِ تبلیغاتی با خودِ محصول** (`apps/content/product_scene.py`؛ فراخوان `apps/content/tasks.py` ⇐ `generate_image_task`، `_product_anchor`): مدلِ تصویر فقط صحنهٔ خالی را
  می‌سازد و پیکسل‌های واقعیِ محصول با سایه روی آن می‌نشینند، پس شکل و رنگِ کالا عوض نمی‌شود. جا و اندازهٔ محصول در هر نوع عکس در `BOXES` است، متنِ صحنه در `stage_prompt`، سایه در `cast_shadow`.
  محصولی که بریده نشود (صفحهٔ گوشی، کارتِ خدمات) از مسیرِ قبلی (`flux_img_edit`) می‌رود. فریمِ آغازِ ویدیو هم از همین‌جا می‌آید.
- **عکسِ شفاف** (`services/imaging/preprocess.py` ⇐ `flatten`، `STUDIO_GREY`): عکسِ بی‌پس‌زمینه پیش از رفتن به مدل روی خاکستریِ روشن می‌نشیند؛ قبلاً زمینه‌اش سیاه می‌شد.
- **نوشتهٔ غلط روی وسایل** (`services/ai/prompts/image_studio.py` ⇐ `plain_objects`، `PLAIN`): مدلِ تصویر نامِ برند را غلط روی لیوان و ساک چاپ می‌کرد؛ نام‌ها از پرامپت حذف و وسایل ساده خواسته می‌شود.
- **پوششِ آدم‌ها** (`services/ai/modest.py`): آدمِ داخلِ تصویر و ویدیو همیشه لباسِ کامل دارد. خاموش‌کردن برای فروشِ خارجی: `NM_MODEST_PEOPLE=0`.
- **قولِ عنوان** (`services/ai/promise.py` ⇐ `promised_points`؛ مصرف در `services/ai/prompts/video_script.py`، `apps/motion/ai.py`، `apps/motion/promptkit.py`): اگر عنوان «سه عادت» قول بدهد، هر سه
  باید با نام بیایند؛ جوابی که نیاورده یک بار برمی‌گردد.
- **کالای بیگانه در ویدیو** (`services/video/scene_state.py`): صحنه‌ای که کالایی جز کالای فروشگاه نشان بدهد پیش از ساخت اصلاح می‌شود.
- **عکسِ محصول در موشن** (`apps/motion/product_shot.py`، `motion/remotion/src/scenes.tsx`، `decor.tsx`): عکسِ واقعی در صحنه می‌آید و کامل دیده می‌شود؛ شکل‌های تزئینی از روی نوشته کنار می‌روند.
- **قابِ عمودیِ پُر** (`motion/remotion/src/fit.tsx` ⇐ `tallScale`، `rowsSize`؛ پرچمِ `roomy` در `ctx.tsx`): اندازه‌ها برای ضلعِ ۱۰۸۰ نوشته شده بود و در استوری فقط یک‌سومِ وسط پر می‌شد. حالا متن و
  کارت‌ها تا جایی که در کادر جا شوند بزرگ می‌شوند. صحنه‌ای که لایه‌ای رویش دارد یا اندازهٔ دستی گرفته (`font_scale`) مثلِ قبل می‌ماند.
- **حجمِ موشن** (`motion/tools/render.mjs` ⇐ `bitrateCap`): سبکِ روزنامه‌ای با دانهٔ کاغذ ۷۴ مگابایت می‌شد. سقف به اندازهٔ قاب حساب می‌شود؛ کلیدِ `max_kbps` در کار آن را عوض می‌کند و ۰ یعنی بی‌سقف.
- **ایدهٔ بی‌ربط** (`apps/ideabank/generator.py`): ایده باید دربارهٔ موضوعِ نوشته‌شده باشد؛ مناسبتِ دور، خبرِ ساختگی و «یک روز در دفترِ ما» پذیرفته نمی‌شود.
- **نمرهٔ صادقانهٔ سه‌بعدی** (`processing/product3d/p3d_qc.py`) و **موتورِ پیش‌فرض** (`apps/product3d/services.py` ⇐ `best_engine`): اگر Hunyuan3D نصب باشد همان انتخاب می‌شود و «عالی» فقط برای مشِ تمیز است.
- **پیامِ ساده وقتی هوش مصنوعی جواب نمی‌دهد** (`services/ai/away.py`): یک جملهٔ فارسی برای همهٔ بخش‌ها؛ دلیلِ فنی در `ai.reason` و لاگ می‌ماند.
- **کارِ مشتری پشتِ یک ویدیوی طولانی** (`apps/compute/park.py` ⇐ `held_by_other_work`، `apps/compute/services.py` ⇐ `main_busy`): تا وقتی سیستمِ پردازش سرگرمِ کارِ دیگری است، نوبت‌های رفته
  شمرده نمی‌شوند. قبلاً کار بعد از چهار نوبت «ناموفق» می‌شد، در حالی که فقط در صف بود.
- **ارسالِ فایل در پس‌زمینه** (`processing/agent.py` ⇐ `mark_delivering`، `main_lane_busy`، `DELIVER_SLOTS`): وقتی فایل ساخته شد کارت آزاد است و کارِ بعدی شروع می‌شود. متنِ
  `DELIVERING_TEXT`ِ عامل و `SENDING_TEXT`ِ سایت (`apps/compute/services.py`) باید یکی بماند؛ سایت از همان جمله می‌فهمد کارت آزاد است.
- **حافظهٔ موتورِ تصویر** (`processing/agent.py` ⇐ `reap_comfy`): ComfyUI بعد از ده دقیقه بیکاری حافظه را پس می‌دهد.
- **آزمون بی‌ساختنِ دوبارهٔ دیتابیس** (`config/test_runner.py`، `NM_TEST_DB`): نشانیِ یک sqlite آماده را می‌گیرد؛ هر دسته آزمون چند دقیقه زودتر تمام می‌شود.

- **خبرِ واقعی با منبع** (نسخهٔ ۴٫۵۰؛ `services/research/news.py`): وقتی موضوع «خبر» باشد، تیترهای همین روزها از فیدِ رسمیِ ایسنا، مهر، ایرنا، ورزش سه و زومیت گرفته می‌شود و مدل فقط از همان‌ها
  می‌نویسد. مصرف: ایده بساز (`apps/ideabank/generator.py`؛ نشانیِ خبر در فیلدِ `news`ِ ایده)، موشن (`apps/motion/ai.py` ⇐ `news_for`، `credit_news`)، کپشن و فیلم‌نامه (`apps/content/tasks.py` ⇐ `brief`).
  حوزهٔ تازه = یک ردیف در `TOPICS`. خبرِ مرگ، جنگ و سیاست کنار می‌رود (`_SENSITIVE`). فید در دسترس نبود ⇒ همان جای خالیِ «تیتر و منبعِ خبرِ واقعی».

- **خودِ محتوا، نه وعدهٔ محتوا** (۴٫۵۰): مدل نکته‌ها را در کلیدِ جداگانهٔ `points` می‌نویسد، چون دستورِ «مشخص بنویس» به‌تنهایی کافی نبود. در ایده (`generator.py` ⇐ `_points`) نکته‌ها با «•» زیرِ
  توضیح می‌مانند و `handoff.brief_text` همه را به «هدف»ِ کپشن و فیلم‌نامه می‌برد (برای همین `objective` متنِ آزاد شد: `content.0020`). در کپشن (`caption_rules.with_points`) اگر مدل فقط برچسبِ نکته‌ها را
  در متن گذاشته باشد، خودِ نکته‌ها جایش می‌نشیند. شعار، برچسب و جملهٔ بی‌فعل نکته نیست (`_SLOGAN`، `_LABEL`، `_VERB_END`).
- **عنوان‌های موجود به مدل** (`near_titles`): فقط ۱۲ عنوانِ هم‌موضوع؛ با فهرستِ بلند مدلِ کوچک همان عنوان‌ها را رونویسی می‌کرد. تکراری را همیشه کد می‌اندازد.

- **زمینهٔ استودیویی بی هوش مصنوعی** (`apps/content/product_scene.py` ⇐ `backdrop`، `studio`، `studio_source`): عکسِ شفاف یا کوچک پیش از ابزاری که شفافیت را نمی‌فهمد به عکسِ کاملِ ۱۰۸۰ با سایه تبدیل می‌شود؛ مصرف: `apps/multiangle/services.py` ⇐ `create_move`.

همتاهای InstAI (نسخهٔ ۰٫۳۵): `instai/agents/promise.py`، `instai/styles/modest.py`، `remotion/render.mjs` ⇐ `bitrateCap`، `instai/remote/agent.py` ⇐ `_send_later`.

**خانوادهٔ NM و InstAI:** بخش‌های صدا، بندانگشتی، تدوین، شخصیت و عاملِ پردازش در هر دو پروژه از یک ریشه‌اند. هر اصلاحی که در یکی می‌کنید همان روز در دیگری هم ببرید.

**کتابچهٔ نگهداری** (هر چیز کجاست، نصب، برگرداندن، معنیِ خطاها؛ برای کسی که بدونِ دستیار کار می‌کند) عمداً در مخزن نیست، چون نشانیِ سرورها را دارد. روی خودِ سرور است: `/root/HANDBOOK-fa.md`.

## پیوست — دورِ «پوستر و موشنِ قابلِ چاپ» (نسخهٔ ۴٫۵۱، ۱۴۰۵/۱۰/۰۵)

پوستر و موشنِ واقعیِ چغر و اباوان با چشمِ مشتری دیده شد؛ این‌ها ایراد داشتند و اصلاح شدند:

- **طرحِ پوستر** (`services/imaging/text_overlay.py` ⇐ `add_poster_text`): تیترِ درشتِ راست‌چین با خط و رنگِ برند، زیرخط، برچسبِ قیمت، و پای پوستر با لوگو، نام، تلفن و سایت. زمینهٔ نوشته
  (`poster_tones`) همان رنگِ برند است که تیره شده و رنگِ روشنش تا تضادِ ۵ بالا می‌رود. فایل تا پهنای `POSTER_WIDTH` (`apps/content/tasks.py`) بزرگ می‌شود.
- **متنِ پوستر** (`apps/content/poster_copy.py`): تیتر از پرسشی جدا می‌آید، نه از پرامپتِ تصویر. `problems` هر ادعا (`CLAIMS`)، عدد، کلیشه و «نامِ تنها» را با `facts` می‌سنجد. مدل جواب نداد ⇒ نامِ محصول و مشخصاتِ خودش.
  ادعای تازه‌ای باید سنجیده شود؟ یک عبارت به `CLAIMS` اضافه کنید.
- **سطحِ زیرِ محصول** (`apps/content/product_scene.py` ⇐ `stage_prompt`، `_SURFACE`، `GROUND`): صحنه‌ای که میز و سنگ ندارد (دشت، آسمان) یک تخته‌سنگ می‌گیرد؛ در پوستر سطح از میانهٔ کادر شروع می‌شود (`BOXES["POSTER"]`).
- **موشن: اول نکته‌ها، بعد صحنه‌ها** (`apps/motion/ai.py` ⇐ `points_rule`، `place_points`؛ `services/ai/promise.py`): عنوانی که «سه نکته» قول می‌دهد همان سه نکته را نشان می‌دهد. دانسته‌های محصول از
  `apps/motion/product_shot.py` ⇐ `facts_line` به پرامپت می‌رود؛ راهِ تماسِ صحنهٔ آخر از `store_address`.
- **موشن: چیدمان** (`motion/remotion/src/`): تزئین‌ها با `avoidText` (util.ts) از نوشته دور می‌مانند؛ `canUpper` نشانیِ سایت و نامِ برند را تمام‌بزرگ نمی‌کند؛ اندازهٔ متن پس از رسیدنِ فونت دوباره سنجیده می‌شود (`__NM_FONTS_GEN` در `ctx.tsx` و `fit.tsx`).
- **کارِ نیمه‌کاره پس از به‌روزرسانی** (`apps/jobs/retry.py` ⇐ `resume_orphans`، `apps/jobs/inflight.py`): کارگرِ صف که دوباره بالا آمد، کارهایی را که وسطشان قطع شده بود از سر می‌گیرد؛ کارهای ردیفِ Job از `retry`
  و کارهای بی‌ردیف (موشن، آتلیه، ادیتورِ عکس، خروجیِ سند) از `inflight.SAFE`. تسکِ تازه‌ای که ورودی‌اش فقط شناسهٔ ردیف است را می‌توان به همین فهرست افزود.
- **کالای دراز** (`apps/content/product_scene.py` ⇐ `VERY_LONG`، `lay`، `flat_prompt`): لوله و میله اگر ایستاده بیایند باریک و معلق دیده می‌شوند. دو تکه‌اش اریب روی یک سطح از نمای بالا می‌نشیند و هر دو سرش پیداست.
- **پیشنهادهای «فرصت‌ها»** (`apps/ai/opportunities.py` ⇐ `RULES_VERSION`، `_idle_suggestions`، `_data_suggestions`، `readiness`): فروشگاهی که فروشِ ثبت‌شده یا قیمت ندارد، به‌جای ده ردیفِ یکسانِ «فروشی نداشته» کارِ به‌دردبخور
  می‌بیند (راهِ تماس، عکس، متنِ کوتاه). از سرویسِ دیجیتال موجودیِ انبار و از فروشگاهِ استعلامی قیمتِ خرید خواسته نمی‌شود. قاعده عوض شد ⇒ `RULES_VERSION` را یکی بالا ببرید تا ردیف‌های قدیمی دوباره ساخته شوند.
- **ایده از ترند** (`apps/ai/trends.py` ⇐ `shortlist`، `field_of`، `news_ideas`، `unproved`، `_answers`): فقط چند ترندِ مرتبط به مدل می‌رود تا پرامپت در پنجره‌اش جا شود. ترندی به فروشگاه نخورد ⇒ خبرِ واقعیِ حوزهٔ خودش
  (منبعِ `FIELD_NEWS`) با همان ایده‌سازِ صفحهٔ «ایده‌ها». «فناوری» فقط وقتی حوزه است که حوزهٔ دیگری نباشد (نرم‌افزارِ مربی‌ها ⇐ خبرِ ورزش).
- **پنجرهٔ مدلِ متن** (`services/ai/ollama.py` ⇐ `room_for`، `CTX_TOP`): پرامپتِ بلند پنجره را پله‌ای بزرگ می‌کند. قبلاً اولِ پرامپت بی‌صدا بریده می‌شد و مدل مثالِ داخلِ پرامپت را رونویسی می‌کرد. همتای InstAI: `instai/providers/ollama.py`.
- **متنِ قالب‌های شخصیت** (`apps/brandchar/templates.py` ⇐ `LINES`، `shop_line`، `defaults`): جمله‌ها از معرفی و شعارِ خودِ فروشگاه و با لحنِ خودش («تو» یا «شما») می‌آید.
- **حرکتِ دوربین دورِ محصول** (`processing/multiangle_engine.py` ⇐ `CardWarper`، `run_card`، `load_layers`؛ هندسه در `multiangle_core.py` ⇐ `card_flow`، `invert_flow`، `card_amount`): محصولِ بی‌پس‌زمینه با سه لایهٔ
  جدا (زمینه، سایه، محصول) می‌رود، پس پاره و نقطه‌نقطه نمی‌شود و یک نورِ نرم از رویش می‌گذرد. لایه‌ها را سایت می‌سازد (`product_scene.studio`، `layer_files`، `studio_layers`) و همراهِ عکس می‌فرستد؛ عاملِ قدیمی‌تر از ۲٫۵۵ آن‌ها را
  نادیده می‌گیرد. برای عکسِ معمولی همان نقشهٔ عمق می‌ماند، ولی کانون با `safe_focus` هیچ‌وقت خیلی پشتِ سوژه نمی‌افتد. اندازهٔ خروجیِ عمودی حالا ۱۰۸۰×۱۹۲۰ است (قبلاً ۶۰۶×۱۰۸۰).
- **نشانیِ ثابتِ فایل‌های صدا** (`processing/requirements.d/pron.json`، `audio_setup.py` ⇐ `VOICES_REV`): صاحبِ مخزنِ Piper در آذر ۱۴۰۵ فایلِ صدای امیر را روی `main` عوض کرد و نصبِ «سنجشِ تلفظ» شکست خورد. نشانیِ هر فایلی که sha256 دارد
  باید به یک commit اشاره کند، نه به شاخه.
- **راهنمای فیلم‌برداری** (`apps/shoot/plan.py` ⇐ `category_of`، `is_service`، `SERVICE_ANGLES`، `SERVICE_MOVES`): محصولی که جسم ندارد دستهٔ «خدمات» می‌گیرد و هیچ‌وقت «دورش بچرخ» نمی‌شنود، حتی اگر مدل بنویسد. ویژگی‌ها از همان پالایشِ کاتالوگ و موشن می‌آیند (`product_facts`)؛ متنِ روی ویدیو از `spoken_fact` و دعوتِ پایان از `default_cta`.

## پیوستِ ۴٫۵۲ (۱۴۰۵/۱۰/۰۵)

- **صبر برای هوش مصنوعی** (`services/ai/routing.py` ⇐ `_alive_after`، `patient_claim_timeout`، `in_worker`): گرهٔ آنلاین ولی شلوغ فقط وقتی پس از ۴۵ ثانیه رها می‌شود که مسیرِ دیگر امیدی به جواب داشته باشد. کلیدِ ردشده یا اعتبارِ تمام‌شده (`priority.LONG_TRIP`) امید حساب نمی‌شود؛ اگر مسیرِ دیگر همان لحظه شکست خورد، یک بارِ دیگر و با صبر به گره برمی‌گردد. مهلت: کارِ Celery تا ۹۰۰ ثانیه (`AI_NODE_CLAIM_TIMEOUT_SOLO`)، درخواستِ وب تا ۱۷۰ ثانیه (`AI_NODE_CLAIM_TIMEOUT_WEB`).
- **رنگِ مدلِ سه‌بعدی** (`processing/product3d/p3d_mesh.py` ⇐ `visibility`، `photo_weights`، `paint_from_photos`): موتورِ Hunyuan فقط شکل می‌دهد. سطحِ دیده‌شده رنگِ عکس را می‌گیرد، سطحِ نادیده میانهٔ رنگِ نزدیک‌ترین قطعهٔ دیده‌شده را؛ عکس روی سطحی که پشتِ سطحِ دیگری است نمی‌افتد. در Blender (`make_bake_source_material`) سهمِ رنگِ پایه برابرِ «۱ منهای پوششِ واقعیِ عکس» است.
- **اندازهٔ زاویه‌های مجازی** (`processing/multiangle_core.py` ⇐ `rows_for`): سقف و کفِ اندازه برای ضلعِ کوتاه است، پس فیلمِ عمودیِ ۷۲۰×۱۲۸۰ ریلزِ ۷۲۰×۱۲۸۰ می‌دهد نه ۴۰۴×۷۲۰.

## پیوستِ ۴٫۵۳ (۱۴۰۵/۱۰/۰۵): خروجی‌ای که می‌شود با آن فروخت

- **یک لحن در هر متن** (`apps/common/fa_register.py` ⇐ `mixed`، `to_written`، `unify`): کپشن و متنِ تبلیغی که «می‌کنه» و «می‌شود» را با هم دارد معیار می‌شود؛ متنِ یک‌دستِ محاوره‌ای انتخابِ کانال است و می‌ماند. فراخوان: `services/ai/prompts/captions.py`، `apps/shoot/plan.py`. همتا در InstAI: `instai/publishing/fa_register.py`.
- **ادعای راست در تبلیغ** (`apps/content/poster_copy.py` ⇐ `unsupported`؛ `apps/shoot/plan.py` ⇐ `honest_raw`): «تضمین»، «بهترین نسخهٔ خودتان» و مانندِ آن فقط وقتی می‌ماند که در دادهٔ محصول باشد؛ کالای «استعلامِ قیمت» هرگز «همین حالا بخرید» نمی‌گیرد. متنی که خودِ کاربر می‌نویسد از این صافی رد نمی‌شود.
- **ویدیوی سناریو عمودی است** (`VideoScript.aspect`، `VideoScript.frame`؛ مهاجرتِ `content/0021`): سناریوی تازه ۹:۱۶ (۴۸۰×۸۳۲) رندر می‌شود، ۱:۱ و ۱۶:۹ هم انتخابی‌اند؛ ویدیوهای پیشین افقی می‌مانند. اندازهٔ زیرنویسِ کادرِ عمودی از پهنا حساب می‌شود (`subtitles.size_for_frame`). خدمات و آموزشِ بی‌عکس صحنهٔ آغاز را از خودِ سناریو می‌گیرند (`tasks._anchor_for_segment`).
- **جای صحنهٔ عکس** (`apps/content/product_scene.py` ⇐ `_PLACES`): «کارگاه»، «باشگاه» و «گلخانه» با جزئیاتِ خودشان به مدلِ تصویر گفته می‌شود تا کالای صنعتی در آشپزخانه ننشیند.
- **راهنمای فیلم‌برداری** (`apps/shoot`): عکسِ بی‌زمینه روی سفید می‌نشیند و همان برش می‌ماند (`services.cutout_rel`)؛ پوستر تا ۱۵ دقیقه منتظرِ حذفِ زمینه می‌ماند و کارِ تکراری در صف نمی‌گذارد (`poster.request_cutout`)؛ تدوین هم‌زمان یکی است (`render._edit_slot`)؛ نمای افقی در کادرِ عمودی بزرگ‌تر و با لبهٔ محو است (`render.fit_graph`)؛ صدای نهایی ‎-14 LUFS است (`render.settle_audio`).
- **نوبتِ عادلانه** (`apps/compute/sched.py` ⇐ `effective`): کاری که زیاد مانده کم‌کم جلو می‌آید؛ عکس و صدا دیگر پشتِ رشتهٔ بی‌پایانِ متن نمی‌مانند. کارِ خودکارِ پس‌زمینه جلو نمی‌افتد.
- **خروجی خودش به خانه می‌آید** (`apps/compute/homecoming.py`، هر ۱۲۰ ثانیه): نتیجهٔ چندزاویه، شخصیتِ برند و ویدیوی اسلاید بی‌آنکه کسی صفحه را باز کند ذخیره می‌شود.
- **ایده‌ای که حرف دارد** (`apps/ideabank/generator.py` ⇐ `_HOLLOW`، `polish`، `_is_question`): پرسش و شعار نکته حساب نمی‌شود، جای خالیِ «{…}» به کاربر نمی‌رسد؛ خبرِ بی‌فایده حداکثر سه تاست (`services/research/news.py`).
- **پوشیدگی** (`services/ai/modest.py`): قاعدهٔ لباسِ پوشیده برای بازسازیِ صحنه، رنگ‌آمیزیِ عکس و زمینهٔ کاور هم هست. وسیله و لباسِ شخصیت به شغل می‌خورد (`apps/brandchar/concepts.py` ⇐ `fit_to_trade`).

## پیوستِ ۴٫۵۴ (۱۴۰۵/۱۰/۰۶): خروجیِ خدمات و خبر، و طرحی که از دستورِ فارسی کامل می‌شود

همهٔ این‌ها از دیدنِ خروجیِ واقعیِ دو فروشگاهِ چغر و اباوان پیدا شد؛ شمارهٔ خروجیِ خراب کنارِ هر تابع نوشته شده است.

- **عکسِ آغازِ موشنِ خدمات و خبر** (`apps/motion/scene_photo.py` ⇐ `make`، `place`، `with_scene_picture`): موشنی که عکسِ محصول ندارد (آموزش، خدمات، خبر) یک عکسِ ساختهٔ FLUX می‌گیرد؛ خبر بی آدم و پرچم است و زیرش «تصویر تزئینی است» می‌آید. کالا هرگز ساخته نمی‌شود. فراخوان: `apps/motion/ai.py` ⇐ `script_from_idea(picture=True)`.
- **آیکنِ درست** (`apps/motion/icon_words.py`): آیکنِ هر کارت از واژه‌های خودِ کارت می‌آید (بدن‌سازی ⇐ دمبل)، نه از حدسِ مدل.
- **جمله‌های معنادار در موشن** (`apps/motion/sense.py`): «۱ ۱/۲ اینچ» ⇐ «۱٫۵ اینچ» (`inch_decimals`)، دکمهٔ بی‌فعل ⇐ «شروع کنید» یا «تماس بگیرید» (`cta_button`)، ویدیوی خبر با تیترِ خودِ منبع باز می‌شود (`news_first`).
- **ویدیوی خدمات آدم دارد** (`services/video/scene_state.py` ⇐ `is_service`، `service_shot_prompt`؛ `services/ai/prompts/video_script.py` نسخهٔ ۱۱): هر صحنه جایی دیگر و آدمِ مشغول؛ کاغذ و صفحهٔ برنامه فقط برای چاپخانه. «تضمین می‌کند» فقط اگر ضمانت در دادهٔ محصول باشد (`_plain_promise`).
- **پوششِ بی‌تناقض** (`services/ai/modest.py` ⇐ `_loosen`): لباسِ تنگ یا کوتاه در پرامپت گشاد و بلند می‌شود تا کنارِ «روسری و لباسِ گشاد» دو حرفِ متناقض نباشد؛ وقتی خودِ لباس کالاست (`loosen=False`) دست نمی‌خورد.
- **عکسِ خدمات از نو** (`apps/content/tasks.py` ⇐ `edits_photo`): کاورِ گرافیکیِ یک خدمت عکسِ کالا نیست؛ فقط «بهبودِ عکس» آن را ویرایش می‌کند.
- **لبهٔ میز بیرونِ قاب** (`apps/content/product_scene.py` ⇐ `EMPTY`): کالا جلوتر از لبهٔ پیشخوان معلق نمی‌شود.
- **تیترِ پوستر** (`apps/content/poster_copy.py` نسخهٔ ۳): وقتی دادهٔ محصول فقط اندازه است، تیتر می‌گوید کالا چه کاری می‌کند.
- **طراحِ عکس بی هوشِ مصنوعی** (`apps/photoedit/designer/ask.py` ⇐ `read`): دستورِ فارسی تکه‌تکه می‌شود؛ حرفِ آگهی تیتر، «برای …» موضوع یا مخاطب، «دعوت به …» دکمه. حرف با طراح («تیترِ کوتاه»، «زمینه تیره باشد») هرگز چاپ نمی‌شود. نامِ محصولِ وصل‌شده به عکس تیترِ جایگزین است (`engine.item_of`، `recipes.merged_copy`) و نوشتهٔ راهنما («قیمت را وارد کنید») دیگر هیچ‌وقت روی طرح نمی‌رود.
- **نوشته روی صورت نه** (`designer/recipes.py` ⇐ `text_low`، جایگاهِ `talk` در `designer/grid.py`): در عکسِ خدمات و هر جا بالای عکس شلوغ است تیتر بالای دکمه می‌نشیند. سه پیشنهاد سه ظاهرِ جدا دارند (سایه، سایهٔ راست‌چین، نوارِ رنگی) و تیترِ بلند در مرزِ معنایی دوخطی می‌شود (`designer/typo.py` ⇐ `balance`).
- **عکسِ کامل در استوری و بنرِ افقی** (`designer/recipes.py` ⇐ `_whole`، `designer/build.py` ⇐ `shifted_view`، پارامترِ `shift` در گامِ قاب): وقتی برش بیش از ۳۰٪ عکس را می‌خورد، عکس کامل می‌ماند و دورش زمینهٔ مات می‌آید؛ بنرِ افقی عکس را چپ و نوشته را راست می‌گذارد. لوگوی مربع در قابِ افقی از ۱۷٪ ارتفاع بلندتر نمی‌شود (`_logo_w`).
- **تخفیفِ «چه چیز»** (`designer/ask.py` ⇐ `_on_sale`): «تخفیف ۲۰ درصدی شیرِ انشعاب برای باغدارها» ⇐ تیترِ «تخفیف شیر انشعاب» و «ویژهٔ باغدارها»؛ دعوتی که دکمه شده دوباره به‌صورتِ متن چاپ نمی‌شود.
- **بازوی آبپاش آدم نیست** (`services/video/scene_state.py` ⇐ `_BODY`): واژهٔ «arm» تنها دیگر جملهٔ خودِ کالا را از صحنه نمی‌بُرد.
- **صدا پشتِ مشتری** (`apps/pronunciation/evalrun.py` ⇐ `_priority`): وارسیِ خودکارِ همهٔ صداها با اولویتِ ۱۳۰ پشتِ کارِ مشتری می‌ماند.
- **شلوارِ ورزشیِ گشاد** (`services/ai/modest.py` ⇐ `_PANTS`، `_CLOTHES_SPORT`؛ `services/ai/prompts/image_studio.py` ⇐ `validate_image(product=…)`): «training trousers» را مدلِ تصویر لگ می‌کشید؛ برای خانم «baggy wide-leg sweatpants» گفته می‌شود. در عکسِ استودیو فقط وقتی که خودِ لباس کالای فروشگاه نباشد.
- **لباسِ ورزشی با نامِ ساده** (`services/ai/modest.py` ⇐ `unbranded`): «sports t-shirt»، «training trousers» و مانندِ آن ⇐ «plain …». مدلِ عکس و ویدیو با این واژه‌ها نشانِ یک برندِ خارجی روی شلوار می‌کشید و در تبلیغِ مشتری دردسرِ حقوقی دارد؛ «no logos» گفتن هم خودِ نشان را می‌آورد. وقتی لباس خودش کالای فروشگاه است دست نمی‌خورد (`loosen=False`). همتای InstAI: `instai/styles/modest.py`.
- **لینکِ کپشن** (`apps/content/caption_rules.py` ⇐ `platform_links`): اینستاگرام لینکِ داخلِ کپشن را باز نمی‌کند ⇒ فقط «لینک در بیو» می‌ماند و نشانیِ واتساپ شماره می‌شود؛ تلگرام بیو ندارد ⇒ «از این لینک».
- **هشتگِ سالم** (`apps/content/hashtags.py` ⇐ `clean`): نیم‌فاصله، خط‌تیره و نشانه‌ها «_» می‌شود؛ هشتگ در آن نقطه بریده می‌شد. همتا در InstAI: `publishing/hashtags.py`.
- **موضوعِ چندبخشیِ ایده** (`apps/ideabank/formulas.py` ⇐ `topic_parts`، `generator.py` ⇐ `_generate_parts`): «توسعهٔ فردی؛ خبرِ ورزشی» دو موضوع است؛ هر بخش جدا پرسیده می‌شود و ایده‌ها یکی در میان می‌آیند.
- **لغو، کارت گرافیک را هم آزاد می‌کند** (`apps/jobs/cancellation.py` ⇐ `_drop_compute`): تکهٔ در صفِ کارِ لغوشده از صفِ سرورِ پردازش بیرون می‌آید؛ پیش‌تر کارت برای کارِ لغوشده کار می‌کرد.
- **ربطِ ترند** (`apps/ai/trends.py` ⇐ `COMMON_LATIN`، `_WEB_ADDRESS`، دستهٔ «کشاورزی و آبیاری»): واژهٔ روزمرهٔ انگلیسیِ نامِ کالا (ball، top) و نشانیِ سایت ربط نمی‌سازد. میانِ هم‌ربط‌ها ایران اول است (`views_trends.py` ⇐ `rank`).
- **خبرِ به‌دردبخور** (`services/research/news.py` ⇐ `_DULL`، `latest`): خبرِ قیمتِ روز و بیمهٔ اجتماعی فقط وقتی ایده می‌شود که دو خبرِ بهتر نباشد. همتا در InstAI: `ideabank/news.py`.
- **جملهٔ «همان آدم» برای خدمات** (`services/video/scene_state.py` ⇐ `_SAME_PERSON`): پرامپتِ صحنهٔ خدمات دیگر «همان کالا» نمی‌گوید.
- **ژستِ ایستادهٔ ماسکوت** (`apps/mascot/engine/poses.py` ⇐ `STANCE`، `_standing`): پاها و دستِ آزاد روی تنه نمی‌افتند و دستِ سلام کنارِ سر است، نه جلوی صورت. همتا در InstAI: `render/stick/poses.py`.
- **خودِ عکس هم وارسی می‌شود** (`services/ai/modest_check.py` ⇐ `check`، `covered_image`؛ `modest.py` ⇐ `stricter`): مدلِ تصویر همیشه به پرامپت گوش نمی‌دهد (شکمِ برهنه در پوسترِ ۵۲ چغر). عکسِ آدم‌دار با مدلِ بینایی دیده می‌شود؛ نامناسب ⇒ یک بار دیگر با لباسِ نام‌برده، و بهترینِ دو عکس می‌ماند (`metadata.cover_check`، `job.result.warning`). بینایی در دسترس نبود ⇒ عکس نگه داشته می‌شود. فراخوان: `generate_image_task` و فریمِ آغازِ ویدیو (`_flux_anchor`).
- **«مدل CUDU23» و «نر و ماده» آدم نیست** (`services/ai/modest.py` ⇐ `people_only`، `_THING`): پیش از گشتنِ آدم در پرامپت، واژه‌های هم‌شکل پاک می‌شوند؛ وگرنه برای اتصالِ آبیاری «model wearing a t-shirt» نوشته می‌شد. هر جای تازه‌ای که آدم را از متن می‌فهمد از همین تابع بپرسد.
- **کالا در زمینهٔ هم‌رنگش گم نمی‌شود** (`apps/content/product_scene.py` ⇐ `tone`، `contrasting`، `stands_out`): کالای تیره زمینهٔ روشن می‌گیرد و برعکس؛ اگر پس از ساخت فاصلهٔ رنگ کمتر از ۲۴ بود یک بار دیگر با زمینهٔ مطمئن ساخته می‌شود.
- **زیرنویسِ گفتار سه مرحله دارد**: شنیدن (`services/editing/captions.py` ⇐ `transcribe_wav`؛ عاملِ 2.57 نام‌های فروشگاه را با `payload.hint` می‌گیرد) ⇐ تصحیحِ املا (`services/editing/heard.py` ⇐ `repair`) ⇐ بریدنِ خط و جای آن (`group_words(fits=…)`، `lines_fit`، `safe_y`). تصحیح فقط پیشنهادِ **هم‌صدا** را می‌پذیرد (`editing/respell.py` ⇐ `pairs`، با InstAI بایت‌به‌بایت یکی)؛ واژهٔ تازه، حذف، عددِ متفاوت، نفی و زمانِ فعل رد می‌شود و مدلِ متن خاموش بود ⇒ همان واژه‌های خام. رونوشتِ خام و تصحیح‌شده جدا کش می‌شوند (`asr-….json` و `asr-…-spelled.json`). زیرنویس بیشتر از دو خط نیست، روی «و/از/برای» تمام نمی‌شود و پایینش بالای نوارِ شبکه می‌ماند.
- **پیامِ کوتاه، کوتاه می‌ماند** (`apps/mktplan/drafts.py` ⇐ `LIMITS`، `too_long`، `flipped`، `lost_structure`؛ `ai.py` ⇐ `polish_outcome(key=…)`): پولیشِ هوش مصنوعی پیامکِ اباوان را ۹۰۰ نویسه کرده بود. جوابِ بلند، جملهٔ وارونه («زمان را در نوشتنِ برنامه صرف کنند») و متنی که شمارهٔ اسلاید یا زمانِ صحنه را انداخته کنار می‌رود. پیش‌نویس‌های خرابِ موجود: `manage.py mktplan_repair --store N --only short`.
- **راهِ مشتری، نه راهِ همکار** (`apps/mktplan/drafts.py` ⇐ `_how_lines`، `partner_steps`): فروشگاهی که قدم‌های ثبت‌شده‌اش «فرمِ همکاری» است، برای مشتری مسیرِ «کالا، سایز و کد، استعلام» را می‌گوید و برای همکار پستی جدا دارد.
- **بازکردنِ سایتِ کند** (`apps/img2code/runner.py` ⇐ `goto`): صفحه پس از آماده‌شدنِ متن گرفته می‌شود و حداکثر ۱۵ ثانیه برای بقیه صبر می‌شود؛ سایتی که یک فایلش هرگز تمام نمی‌شد «باز نشد» می‌گرفت.
- **محصولِ بی‌زمینه در موشن** (`motion/remotion/src/scenes.tsx`): عکسِ شفاف دیگر هالهٔ مات ندارد.

آزمون‌ها: `apps/motion/tests_scene_photo.py`، `services/tests_video_people.py`، `services/tests_modest.py`، `apps/content/tests_product_scene.py`، `apps/content/tests_poster_copy.py`، `apps/photoedit/tests_designer_ask.py`، `apps/pronunciation/tests.py`.

### ویدیوی محصول: نمای نزدیک، باد و طولِ زمینه

- `product_lock.detail_view` پرجزئیات‌ترین جای عکس را پیدا می‌کند و `glide` دوربین را آرام به آن می‌برد. بزرگ‌نمایی به اندازهٔ عکس بسته است (`CLOSE`، `SHARP`، `CLOSE_LEAST`): عکسِ کوچک کمتر بزرگ می‌شود تا تار نشود.
- زمینهٔ زنده ۴۹ قاب است (`PLATE_FRAMES`، `plate_frames`) و روی کلِ صحنه پخش می‌شود؛ زمانِ ساخت را بیش از نصف کم کرد. باد و نور از `plate_prompt` می‌آید، نه از کالا.
- `services/video/enhance.py`: `even_rate` صحنه‌های یک ویدیو را هم‌نرخ می‌کند، `motion_filters` حرکت را نرم می‌کند، و `TooSlow` یعنی مهلت تمام شد ⇐ همان ویدیو با زنجیرهٔ سبک‌تر ساخته می‌شود (نه نسخهٔ کوچکِ خام).

### موشن: توصیهٔ درست، خبرِ راست، بی‌تکرار (`apps/motion/`)

- `ai.true_advice`: هر توصیهٔ روی فیلم یک بار از نگاهِ متخصصِ همان کار سنجیده می‌شود. جوابِ مدل فقط وقتی پذیرفته می‌شود که خودش یک کارِ مشخص باشد (`_orders`، `_instructs`).
- `ai.true_heading`: تیترِ «این سه اشتباه را نکنید» بالای سه کارِ درست، پیام را وارونه می‌کرد؛ تیتر اصلاح می‌شود.
- `ai.fit_seconds` مدت را به خواستهٔ کاربر می‌رساند و `ai.no_dead_time` صحنهٔ کم‌متن را کوتاه می‌کند.
- `sense.news_only`: در ویدیوی خبری هیچ ردیفی بیرون از متنِ خبر نمی‌آید. `sense.no_repeats`: اسلایدِ خالی و فهرستی که ردیف‌هایش قبلاً خوانده شده حذف می‌شود؛ همیشه دستِ‌کم سه صحنه می‌ماند.
- `sound.mood_of` و `rank_music`: موسیقی با سبکِ موشن جور است.
- `motion/remotion/src`: ردیف‌ها با سرعتِ خواندن می‌آیند و کارت‌ها یک اندازهٔ مشترک دارند.

### راستیِ متن‌ها در همهٔ خروجی‌ها (`apps/common/`)

- `contacts.true_contacts`: نشانی، شماره و شناسه فقط همان است که فروشگاه ثبت کرده؛ ساختهٔ مدل حذف یا با درست عوض می‌شود.
- `sizes.true_sizes`، `sizes.wrong_size`: اندازهٔ کالا با دادهٔ خودِ کالا سنجیده می‌شود («۱ ۱/۲ اینچ» دیگر «۱/۲ اینچ» نمی‌شود).
- `fatext.half_spaces`: نیم‌فاصلهٔ جاافتاده («می توانید» ⇐ «می‌توانید»).

### تحلیلِ بازار و محصول (`services/research/`، `services/ai/`)

- `web.trade_words` رشتهٔ فروشگاه را از متن‌های خودش می‌فهمد، `web.market_query` جست‌وجو را می‌سازد، `web.relevant` کالای ناهم‌جنس و تکراری را کنار می‌گذارد و `web.plain_error` خطا را فارسی می‌گوید.
- `prompts/market_analysis.honest_competitor`: حدسِ بی‌سند دربارهٔ کیفیتِ رقیب حذف و نامِ بازارگاه از نامِ فروشنده جدا می‌شود.
- `services/ai/pictures.py`: هر عکس پیش از رفتن به مدل به JPEG/PNG با اندازهٔ درست تبدیل می‌شود؛ پیش‌تر WebP و عکسِ شفاف تحلیل را نیمه‌کاره می‌گذاشت.

### کاروسل (`apps/mktplan/carousel.py`)

پیش‌نویسِ متنی ⇐ `parse` ⇐ اسلایدهای آمادهٔ انتشار با رنگ، لوگو و راهِ تماسِ برند. اندازهٔ نوشته را `_fit` پیدا می‌کند تا هیچ خطی بیرون نزند.

### صدا و موسیقی

- `services/audio/studio.py`: سکوتِ آغاز، میان و پایانِ موسیقی بریده و طول دقیق می‌شود (`_quiet_db`).
- `processing/audio/moss_sfx_server.py`: `lean_vram` مدل را تکه‌تکه روی کارت می‌آورد (۲۰ دقیقه ⇐ حدودِ یک دقیقه روی کارتِ ۱۲ گیگ) و `finish_sound` بلندی را یکدست می‌کند.
- `processing/agent.py` ۲٫۵۹: کارِ صدا وسطِ کار لغو می‌شود و WAV پیش از ارسال به m4a تبدیل می‌شود (`compact_audio`) تا خطِ اینترنتِ کند، صفِ دیگران را نگه ندارد.

### صفِ پردازش و دیسک (`apps/compute/`)

- `sched._warm_first` کارِ بعدیِ همان موتورِ گرم را کمی جلو می‌آورد؛ `sched.linger` چند ثانیه برای جملهٔ بعدیِ یک گویندگی صبر می‌کند.
- `retention.tight_disk`: وقتی جای خالی به ذخیرهٔ لازم برای پذیرشِ نتیجه نزدیک شود، فایل‌های واسطِ کارهای تمام‌شده زودتر پاک می‌شود (`TIGHT_DAYS`: ۲ روز تمام‌شده، ۵ روز شکست‌خورده، ۱ روز لغوشده). خروجیِ کاربر هیچ‌وقت در این فهرست نیست.

### ویدیوی سه‌بعدی (`up3d-engine/` و رونوشتِ گره در `processing/`)

هر تغییرِ موتور باید در **هر دو** رونوشت باشد؛ `NodeCopyTests` این را می‌سنجد.

- **کالا** (`up3d/shape.py`): `shape_for` مدلِ سه‌بعدیِ خودِ کالا، وگرنه گوشی (اپ و خدمات)، وگرنه جعبهٔ برند را برمی‌گزیند. `templates_ad.fit_height` کلِ پهنای کالا را در قاب نگه می‌دارد و `camera.product_fstop` همهٔ عمقش را واضح.
- **پرشِ سیاه** (`render.forget_scene_after`): اگر کالا در فریمِ بعد می‌ایستد، دادهٔ کهنهٔ Cycles دور ریخته می‌شود.
- **صدا** (`apps/up3d/own_voice.py`): گویندهٔ فارسیِ خودمان؛ سرویسِ بیرونی فقط اگر خودِ کاربر تنظیم کرده باشد.
- **دستِ مجری** (`engine/up3d_engine/`):
  1. `rig._curl_axes` محورِ خمِ هر بندِ انگشت را از هندسهٔ کفِ دست می‌سازد. پیش‌تر جهت با آزمون‌وخطا پیدا می‌شد و همهٔ انگشت‌ها برعکس خم می‌شدند.
  2. `products.held_by_edge` چیزِ تخت (گوشی، کارت) را می‌شناسد و `edge_grasp` آن را از لبه می‌گیرد تا رویش دیده شود؛ بقیه با کفِ دست.
  3. `products.fit_fingers` هر انگشت را می‌بندد تا به سطحِ واقعیِ کالا برسد؛ انگشت نه داخلِ کالا می‌رود و نه در هوا می‌ماند.
  4. `rig.lean_for` می‌گوید تنه چند درجه خم شود و زانو چقدر پایین بیاید تا دست دقیق به کالا برسد. خطای گرفتن از ۵۲ میلی‌متر به کمتر از ۱ رسید.
  5. `ctx.regrip` هنگامِ رفتن از «برداشتن» به «نشان‌دادن» جای کالا در دست را نرم عوض می‌کند.
  6. `rig._limit_eye` چرخشِ چشم را محدود می‌کند و بقیهٔ نگاه را سر می‌برد؛ پیش‌تر چشم یک‌دست سفید می‌شد.
- **قابِ `hands`** (`assets/shots/hands`): چهره، دست‌ها و میز با هم؛ هر قالبی که کالا را برمی‌دارد از آن استفاده می‌کند.
- **نور** (`assets/lighting/soft_beauty`): صفحهٔ نورِ پس‌زمینه از بدنِ مجری رد می‌شد و روی شانه نوارِ سوخته می‌انداخت.
- **لباس** (`assets/characters/*`): لباسِ بی‌نشان و پوشیده. فهرستِ لباس‌های ممنوع در `tests_presenter.NEVER` است.
- قالبِ «توصیهٔ صمیمی» دیگر نمی‌گوید «خودم امتحان کردم»؛ مجریِ ساختگی جای مشتری حرف نمی‌زند.

### خبر و آموزش در کپشن و متنِ گوینده (`services/research/news.py`، `services/ai/prompts/`)

- `news.worth` خبرِ ایران را جلو می‌اندازد و خبرِ حساس (جنگ، مرگ، جراحت) را کنار می‌گذارد؛ `news.rows_for` ردیف‌های خبر و `news.lead` خبرِ اصلی را می‌دهد؛ `news.told` می‌سنجد که متن همان خبر را گفته یا نه.
- `captions._tell_news` و `video_script._tell_news`: وقتی موضوع «خبر» است، تیترِ واقعی و نامِ منبع («به گزارشِ مهر: …») حتماً در متن هست؛ پیش‌تر مدل فقط دربارهٔ «خبرهای داغ» کلی‌گویی می‌کرد. پروندهٔ `news.py` با InstAI (`instai/ideabank/news.py`) یکی است؛ هر تغییر باید در هر دو باشد.
- `caption_rules.wants_tips`: وقتی موضوع آموزش یا نکته است، فهرستِ کپشن باید خودِ نکته‌ها باشد، نه تعریف از فروشگاه.

### املا، کدِ انبار و پیوند (`apps/common/spelling.py`، `apps/content/caption_rules.py`)

- `spelling.fix(text, known)` غلطِ یک‌حرفیِ مدل را با واژه‌های خودِ کالا و فهرستِ کوتاهِ واژه‌های رشته درست می‌کند («کشاورفی» ⇒ «کشاورزی»). `fatext.half_spaces` آن را صدا می‌زند، پس پوستر، اسلاید، موشن و پیش‌نویس هم درست می‌شوند.
- `caption_rules.without_codes` کدِ انبار را از متنِ مشتری برمی‌دارد؛ `caption_rules.platform_links` در اینستاگرام به‌جای نشانیِ خام «(لینک در بیو)» می‌نویسد، چون آنجا نشانی باز نمی‌شود.
- عددهای کپشن فارسی نوشته می‌شود (`fa_text_digits`) و «وزنِ ۳۰۰ گرم نشان‌دهندهٔ استحکام است» و مانندِ آن حذف می‌شود.

### چهرهٔ مجریِ سه‌بعدی (`engine/up3d_engine/characters.py`)

- `_tint_skin(body, tint)`: رنگِ پوستِ مدلِ خام خیلی روشن بود؛ `skin_tint` در شناسنامهٔ هر مجری (`assets/characters/*/manifest.json`) آن را گرم‌تر می‌کند. تصویرِ پوست درونِ یک گروهِ متریال است، پس تابع داخلِ گروه‌ها را هم می‌گردد. کاربر هم از «رنگِ پوست» عوضش می‌کند.

آزمون‌ها: `apps/up3d/tests_presenter.py`، `tests_real_product.py`، `tests_shape.py`، `tests_own_voice.py`، `apps/motion/tests_true_advice.py`، `apps/common/tests_contacts.py`، `tests_sizes.py`، `apps/mktplan/tests_carousel.py`، `apps/compute/tests_retention.py`، `services/tests_ai_pictures.py`، `services/tests_market_research.py`، `processing/tests/test_sfx_low_memory.py`، `test_audio_cancel.py`.

## نسخهٔ ۴٫۵۶ — کالای واقعی در ویدیو (۱۴۰۵/۱۰/۰۶)

- **قفلِ کالا** (`services/video/product_lock.py`): مدلِ ویدیو (Wan) شکلِ کالا را حدس می‌زند؛ در ویدیوی آبپاشِ اباوان بازو چرخید و پایه به تکه‌های خیالی تبدیل شد. حالا کالا اصلاً به
  مدل داده نمی‌شود:
  1. `apps/content/product_scene.py` ⇐ `plate` صحنهٔ خالی را با FLUX می‌سازد؛ `lock_parts` لایهٔ کالا و سایه‌اش را دو برابرِ کادر آماده می‌کند.
  2. Wan فقط همان صحنهٔ خالی را با دوربینِ ثابت زنده می‌کند (`plate_prompt`: باد در مزرعه، ریزگرد در باشگاه، نور در کارگاه).
  3. `compose` کالا و سایه را روی هر قاب می‌نشاند. `track` لغزشِ دوربینِ مدل را از سطحِ زیرِ کالا می‌خواند و کالا همان‌قدر جابه‌جا می‌شود؛ هر قاب با قابِ پیش از خودش سنجیده می‌شود.
     اگر مدل ناگهان چیزی وارد کرد (در مزرعه یک دست با مشتی گندم آمد)، `clean_until` همان‌جا می‌بُرد و `timeline` بخشِ سالم را روی کلِ صحنه پخش می‌کند؛ بخشِ سالمِ کمتر از `LEAST` قاب ⇒ زمینهٔ ثابت.
  4. حرکتِ دوربین از خودِ ماست (`MOVES`، `window`): کالا هیچ‌وقت بریده نمی‌شود و پایینش بالاتر از زیرنویس می‌ماند.
  کجا: `apps/content/tasks.py` ⇐ `_product_lock` در `generate_video_task`، فقط برای صحنه‌های بی‌آدم. کالای پوشیدنی و صحنهٔ آدم‌دار مثلِ قبل با خودِ مدل ساخته می‌شود. گزارش در
  `VideoSegment.metadata["product_lock"]` است.
- **کارِ لغوشده زنده نمی‌شود** (`apps/jobs/models.py` ⇐ `_heed_cancel`): کارگر حالتِ کهنه در حافظه داشت و «لغو شد» را با «منتظرِ تأیید» پاک می‌کرد. تکه‌ای که هنگامِ لغو در حالِ ساخت بوده
  حساب نمی‌شود، ولی فایلش برای بارِ بعد می‌ماند.

- **موسیقیِ هم‌حالِ سبک** (`apps/motion/sound.py` ⇐ `mood_of`، `rank_music`، `pick_music`): موشنِ «ورزشی و پرانرژی» زیرِ پیانوی آرامِ ۷۲ ضرب ساخته می‌شد. حال‌وهوا از سبک می‌آید
  (`STYLE_MOOD`، و برای بقیه `GROUP_MOOD`) و آهنگ با همان سنجهٔ ادیتورِ خودکار (`services/editing/music_match.py`) انتخاب می‌شود. آهنگ‌های هم‌ارزش نوبتی می‌آیند تا همهٔ ویدیوهای یک
  فروشگاه یک آهنگ نداشته باشند. **سبکِ تازه** در کاتالوگ خودبه‌خود حال‌وهوای گروهش را می‌گیرد؛ گروهِ تازه را در `GROUP_MOOD` بنویسید (آزمونِ `MusicMood` یادآوری می‌کند).
- **طرحِ توخالی** (`apps/motion/ai.py` ⇐ `hollow_plan`): «یک عادتِ کوچک» وعده داده می‌شد و هیچ‌جا گفته نمی‌شد کدام عادت. اگر بینِ عنوان و دعوت چیزی نباشد، کمبود به مدل گفته و یک بار دیگر پرسیده می‌شود.
- **پالایهٔ ادعا دقیق‌تر شد** (`apps/content/poster_copy.py` ⇐ `CLAIMS`، `apps/content/caption_rules.py`): «۱۰ دقیقه پیاده‌روی» با ادعای «دقیق» یکی گرفته می‌شد و نکته‌های تمرینی حذف
  می‌شدند. توصیهٔ درست («محکم نگه دارید»، «تمرینِ مقاومتی»، «مطمئن شوید») دیگر ادعا نیست؛ همان واژه‌ها دربارهٔ کالا هنوز بی‌سند رد می‌شوند.
- **ویرایشِ یک تکه** (`apps/regen/services.py` ⇐ `TEXT_VIDEO`): تصویرِ موشنِ نوشته‌دار با هوش مصنوعی از نو کشیده نمی‌شود (نوشته‌ها خراب می‌شد)؛ پیام می‌گوید از ویرایشِ موشن استفاده کنید. صدای همان ویدیو قابلِ ویرایش است.
- **اندازهٔ راست در آگهی** (`apps/common/sizes.py` ⇐ `wrong_size`، `true_sizes`): آبپاشِ «۱ ۱/۲ اینچ» روی پوستر «۱/۲ اینچ» شد، چون سنجشِ قدیم «1/2» را داخلِ «1 1/2» پیدا می‌کرد. حالا
  مقدارِ عدد سنجیده می‌شود: کسرِ بی عددِ صحیح کامل می‌شود و اندازه‌ای که در دادهٔ کالا نیست حذف. پوستر و تبلیغِ فیلم‌برداری (`poster_copy.unsupported`)، کپشن (`caption_rules.claim_problem`) و موشن
  (`honest.clean`) همه از همین یک تابع استفاده می‌کنند. **یکای تازه** را در `_UNIT` و `_SIZED` بنویسید.
- **برچسبِ بی‌تکرار** (`apps/motion/product_shot.py` ⇐ `short_fact`): «نازل: دو نازل برنجی» ⇒ «دو نازل برنجی».
- **موسیقیِ گره** (`services/audio/studio.py` ⇐ `_music_post`): سکوتِ اول (یک بار ۱۷ ثانیه) و آخر با آستانهٔ خودِ قطعه (`_quiet_db`) بریده می‌شود و قطعهٔ کوتاه‌شده با همپوشانیِ دوثانیه‌ای به طولِ
  خواسته‌شده می‌رسد. عاملِ ۲٫۵۹ (`processing/agent.py` ⇐ `compact_audio`) موسیقی را m4a می‌فرستد: ۲۵ مگابایت ⇒ ۱٫۵؛ پیش‌تر سه ارسالِ هم‌زمان با اینترنتِ کند کارتِ گرافیک را ده دقیقه بی‌کار نگه می‌داشت.
- **صبرِ درست پشتِ کارت** (`apps/compute/services.py` ⇐ `wait(queue_s=…)`): مسیریاب به کارِ پشتِ‌صحنه ۹۰۰ ثانیه صف می‌داد ولی سقفِ کلی (۲×مهلت+۶۰) آن را پس از ۳۶۰ ثانیه لغو می‌کرد؛ پشتِ یک کلیپِ ۱۱ دقیقه‌ای
  طرحِ موشن همیشه پیش‌نویسِ ساده می‌شد. حالا سقف دستِ‌کم «صف + اجرا + ۶۰» است و `deferred.STALE_RUN_S` چهل‌وپنج دقیقه.
- **«سه کار …» هم قولِ نکته است** (`services/ai/promise.py`)، و دعوتِ کلیشه‌ای («X همراه شماست») جایش را به خودِ دعوت می‌دهد (`honest.clean`).
- **نشانیِ ساختگی نه** (`apps/common/contacts.py` ⇐ `true_contacts`): مدل در پایانِ موشن «chaghar.com» و «abaone.ir» نوشت، نشانی‌هایی که مالِ فروشگاه نیست. سایت، ایمیل، تلفن و شناسه‌ای که نه در
  دادهٔ فروشگاه است و نه در خواستهٔ کاربر، با نشانیِ خودِ فروشگاه عوض می‌شود یا حذف. موشن (`ai.own_contacts_only`)، کپشن (`validate_captions(said=…)`) و تبلیغِ فیلم‌برداری از همین تابع می‌گیرند.
- **یک پایان** (`apps/motion/ai.py` ⇐ `one_ending`): طرحِ موشن فقط یک صحنهٔ دعوت دارد؛ و وقتی ایده «یک عادت» یا «یک راز» است (`ONE_THING`)، خودِ آن عادت باید نام برده شود.
- **واژهٔ اشتباه** (`apps/motion/honest.py` ⇐ `_SLIPS`): «برنامه‌نویسی» به‌جای «برنامه‌ریزی»، مگر این‌که خودِ کاربر از برنامه‌نویسی گفته باشد.
- **بهبودِ کیفیت همیشه چیزی می‌دهد** (`services/video/enhance.py` ⇐ `time_limit`، `TooSlow`): مهلت با بزرگیِ فریم زیاد می‌شود (صحنهٔ کالای قفل ۲٫۲۵ برابرِ فریمِ Wan است)؛ اگر نرم‌کردنِ حرکت باز هم نرسید،
  اندازه و وضوح بدونِ آن ساخته می‌شود. پیش‌تر پس از ده دقیقه همان ویدیوی خام می‌ماند.
- **حرکتِ روانِ ویدیوی کالا** (`product_lock.SMOOTH_FPS`، `enhance.motion_filters`): ۱۶ ⇒ ۳۲ قاب در خودِ قفلِ کالا و فقط روی زمینهٔ کوچک انجام می‌شود. پرداختِ همان ویدیو از ۵۲۶ ثانیه به ۴۵ ثانیه رسید و لبه و
  نوشتهٔ کالا دیگر موج برنمی‌دارد. صحنهٔ آدم‌دار (۱۶ قاب) پیش از دوخت با `enhance.even_rate` هم‌نرخ می‌شود و `concat_videos` بزرگ‌ترین اندازه و تندترین نرخ را نگه می‌دارد.
- **مدتِ خواسته‌شده** (`apps/motion/ai.py` ⇐ `fit_seconds`): موشنِ ۲۰ ثانیه‌ای ۳۳ ثانیه می‌شد؛ هر صحنه تا وقتِ خواندنش کوتاه می‌شود و اگر باز بلند بود یک صحنهٔ میانیِ کم‌اهمیت می‌رود. نکته‌های وعده‌داده‌شده می‌مانند.
- **عکسِ مدلِ بینایی** (`services/ai/pictures.py` ⇐ `for_model`): سایت عکسِ کالا را WebP نگه می‌دارد و Ollama با WebP نه خطا می‌داد نه جواب، خودش می‌افتاد؛ «تحلیلِ محصول» برای چنین کالایی هرگز تمام
  نمی‌شد. حالا هر عکس پیش از مدل JPEG می‌شود (شفافیت روی سفید، ضلعِ بلند تا ۱۵۳۶). **فراخوانِ تازه‌ای که عکس به مدل می‌دهد** کارِ اضافه‌ای لازم ندارد: `OllamaProvider.generate` خودش انجام می‌دهد.
- **خودترمیمیِ بی‌تکرار** (`apps/compute/heal.py` ⇐ `_live_states`): وضعِ «RUNNING» زنده شمرده نمی‌شد و تا پایانِ هر تحلیل، هر دقیقه یک تحلیلِ تکراری به صف می‌رفت. حالا هر وضعِ غیرِپایانی زنده است و کاری که کاربر لغو کرده برنمی‌گردد.
- **جمله‌های یک گویندگی پشتِ هم** (`apps/compute/sched.py` ⇐ `linger`، `NEAR`، `LINGER_S`): بینِ دو جملهٔ یک گویندگی، کارت یک ویدیوی یازده‌دقیقه‌ای برمی‌داشت و مدلِ صدا هر بار از نو بارگذاری می‌شد. حالا کارت پس از هر
  جمله تا ۱۵ ثانیه منتظرِ جملهٔ بعدی می‌ماند و موتورِ گرم جلوتر است، به شرطی که اولویتِ کارِ دیگر خیلی بالاتر نباشد.
- **رقیبِ راست‌گو** (`services/research/web.py` ⇐ `market_query`، `relevant`، `plain_error`؛ `services/ai/prompts/market_analysis.py` ⇐ `honest_competitor`): نامِ برندِ خودِ فروشگاه در جست‌وجوی رقیب نمی‌آید (بازارگاه‌ها به‌خاطرِ
  «ABAone» آبپاشِ آرایشگری می‌آوردند)؛ ردیف‌ها با همان `product_match` سنجیده می‌شوند و نامربوط و تکراری کنار می‌رود، مگر این‌که هم‌جنس کمتر از `MIN_RELEVANT` باشد؛ ترب و باسلام «رقیب» نیستند، «کجا می‌فروشد»اند؛ حدسِ «احتمالاً کیفیتش
  پایین‌تر است» حذف می‌شود. ⚠ دیجی‌کالا جست‌وجوی خودکار را بسته و ترب گاهی کپچا می‌دهد: دور زده نمی‌شود، پیامِ فارسی می‌آید. قیمتِ سایت‌های رقیب یک سرویسِ جست‌وجو می‌خواهد (`WEB_SEARCH_PROVIDER`).
- **جای واقعیِ کاربرد** (`services/ai/prompts/video_script.py` ⇐ `_PLACE_RULE`): فیلم‌نامه برای آبپاشِ مزرعه «استودیو» می‌نوشت و پشتِ کالا گلدانِ آپارتمان می‌آمد؛ حالا `state.location` جای کاربردِ کالاست و قفلِ کالا همان را می‌سازد.
- **شکلِ کالا در ویدیوی سه‌بعدی** (`up3d-engine/up3d/shape.py` ⇐ `shape_for`، `with_shape`): پیش‌فرضِ موتور «شیشهٔ عطر» بود و «رایزر پلیمری» و «برنامهٔ ورزشی» هر دو روی شیشهٔ عطر نوشته می‌شد. حالا: مدلِ سه‌بعدیِ خودِ کالا (اگر با همین
  نام ساخته شده) ⇐ گوشی برای اپ و خدمات ⇐ شیشه، قوطی یا جارِ کرم برای همان جنس ⇐ جعبهٔ برند برای بقیه. کارگردانِ هوش مصنوعی هم شکل را حدس نمی‌زند. عنوان در قابِ مجری روی سینه می‌آید (`templates.lift_titles`)، دعوتِ پیش‌فرض نامِ همان برند را
  دارد، و مجریِ پیش‌فرض آقاست چون دارایی‌های آزاد روسری ندارند و چنین تبلیغی در ایران منتشر نمی‌شود.
- **کالای واقعی در فیلمِ سه‌بعدی** (`engine/up3d_engine/{products,camera,render}.py`، `up3d/templates_ad.py`، `assets/lighting/golden_hour`): با رندرِ واقعیِ آبپاشِ اباوان دیده و رفع شد.
  ۱) *جا*: مدلِ فروشگاه ۲۵ سانت پشتِ پایه می‌نشست، چون وارونِ جای پایه در `from_file` ضرب می‌شد؛ حالا جایش نسبت به پایه است (`matrix_basis`). همین ریشهٔ تاری و بیرون‌رفتن از قاب بود.
  ۲) *قاب*: `fit_height` کلِ پهنای کالا را در تمامِ حرکتِ دوربین داخلِ قاب نگه می‌دارد. حرکتِ تازهٔ دوربین را هم در `MOVE_REACH` (قالب) و هم در `SWING` (دوربین) بنویسید.
  ۳) *وضوح*: `product_fstop` دیافراگم را تا جایی می‌بندد که کلِ عمقِ کالا واضح باشد؛ دیافراگمی که کاربر داده دست نمی‌خورد. دوربین از رویهٔ پایه پایین‌تر نمی‌رود (`cam_min`).
  ۴) *جرقه*: Cycles با `use_persistent_data` در اولین قابِ ایستا هنوز شکلِ «در حرکت» را داشت و کالا یک فریم سیاه می‌شد؛ `forget_scene_after` همان‌جا صحنه را از نو می‌سازد.
  ۵) *رنگ*: «ساعتِ طلایی» همه چیز را نارنجی می‌کرد؛ نورِ جلو حالا نزدیکِ روز است و گرما از لبه و آسمان می‌آید.
  ⚠ موتور **دو رونوشت** دارد: `up3d-engine/` (سایت) و `processing/` (سیستمِ پردازش). هر تغییر در هر دو؛ آزمونِ `NodeCopyTests` کدِ همهٔ فایل‌ها را می‌سنجد.
- **صدای خودی در ویدیوی سه‌بعدی** (`apps/up3d/own_voice.py`، `up3d/tts.py`): گویندهٔ ویدیوی سه‌بعدی فقط سرویسِ پولی را می‌شناخت و با کلیدِ نامعتبر ویدیو شکست می‌خورد. حالا اول صدای سیستمِ خودمان، بعد بقیه.
- **اسلایدِ آمادهٔ کاروسل** (`apps/mktplan/carousel.py`): کارِ «کاروسل» فقط متن بود؛ حالا همان متن با رنگ، فونت و لوگوی برند (۱۰۸۰×۱۳۵۰) کشیده می‌شود و در کتابخانهٔ «ادیتور عکس» می‌نشیند. متن که عوض شود اسلایدها از نو
  کشیده می‌شوند، مگر عکسی که مالک رویش کار کرده. کارتِ گرافیک لازم ندارد.
- **رشتهٔ فروشگاه در رقیب‌یابی** (`services/research/web.py` ⇐ `trade_words`، `GENERIC_TRADE`): «درپوش فشاریِ اتصالات» درپوشِ آب‌سردکن و پایهٔ صندلی می‌آورد. واژه‌های همه‌جایی رشته نیستند و کالای کوتاه‌نام فقط با همان رشته
  سنجیده می‌شود؛ «رقیبی پیدا نشد» جوابِ درستی است، قیمتِ درپوشِ صندلی نه.
- **ضرباهنگِ موشن** (`motion/remotion/src/kit.tsx` ⇐ `itemDelay`، `accentOnCard`؛ `fit.tsx` ⇐ `sameSize`): در صحنهٔ بلند ردیف‌ها با سرعتِ خواندن می‌آیند (نه همه در دو ثانیهٔ اول)، کارت‌های یک ردیف یک اندازه نوشته دارند و کاشیِ آیکون در
  رنگِ کارت گم نمی‌شود. پس از هر تغییرِ `motion/` باید `manage.py motion_build --only shell player` و بعد `--only pack` اجرا شود (نصب‌کننده خودش می‌کند).
- **صحنهٔ مرده و توصیهٔ غلط نه** (`apps/motion/ai.py` ⇐ `no_dead_time`، `true_advice`): موشنِ خبرِ چغر ۷٫۵ ثانیه یک جملهٔ بی‌حرکت داشت و موشنِ یخبندان نوشته بود «یخ‌زدایی را شروع کنید»، پیش از آن‌که یخی باشد. صحنهٔ کم‌حرف کوتاه و زمانش
  به صحنه‌های پرحرف داده می‌شود؛ جمله‌های آموزشی یک بار جدا و بدونِ فضای تبلیغ از مدل پرسیده می‌شوند و جملهٔ نادرست با جملهٔ درستِ هم‌اندازه عوض می‌شود.
- **نیم‌فاصله** (`apps/common/fatext.py` ⇐ `half_spaces`): «لوله ها» ⇒ «لوله‌ها»، «می شود» ⇒ «می‌شود». کپشن، پوستر، کاروسل، پیش‌نویسِ برنامه و موشن همه از همین یک تابع می‌گیرند.
- **جلوهٔ صوتی روی کارتِ ۱۲ گیگ** (`processing/audio/moss_sfx_server.py` ⇐ `lean_vram`، `finish_sound`): سه بخشِ مدل با هم در کارت جا نمی‌شد و ویندوز آن را به رم می‌ریخت؛ هر صدا ۲۰ دقیقه طول می‌کشید. حالا هر بخش فقط هنگامِ کارِ
  خودش روی کارت است و فقط همان چند ثانیهٔ خواسته‌شده ساخته می‌شود: حدودِ یک دقیقه. سکوتِ آغاز و پایان بریده و بلندی یکدست می‌شود. همین فایل در InstAI هم هست (`instai/voice_servers/`)؛ هر تغییر در هر دو.
- **لغو هنگامِ ساختِ صدا** (`processing/agent.py` ⇐ `audio_run`): عامل تا پایانِ درخواست منتظر می‌ماند و «لغو» دیده نمی‌شد. حالا هر ده ثانیه از سایت می‌پرسد، پیشرفت را می‌گوید و با لغو موتور را می‌ایستاند.
- **ژستِ شخصیت** (`apps/mascot/engine/poses.py`): در فکر، شست، نگه‌داشتن و ایست دستِ آزاد مثلِ ایستادن از تنه دور است و روی نشانِ سینه نمی‌افتد.

آزمون‌ها: `apps/up3d/tests_real_product.py`، `apps/up3d/tests_own_voice.py`، `apps/mktplan/tests_carousel.py`، `apps/motion/tests_true_advice.py`، `processing/tests/test_sfx_low_memory.py`، `processing/tests/test_audio_cancel.py`، `apps/up3d/tests_shape.py`، `services/tests_market_research.py`، `services/tests_ai_pictures.py`، `apps/compute/tests_tonight.py`، `apps/common/tests_contacts.py`، `services/tests_enhance.py`، `apps/common/tests_sizes.py`، `services/tests_ffmpeg_real.py` (`MusicAndBedTests`)، `apps/compute/tests_queue.py`، `processing/tests/test_agent_audio.py`، `services/tests_product_lock.py`، `apps/jobs/tests_cancellation.py`، `apps/motion/tests_sound.py` (`MusicMood`)، `apps/motion/tests_honest.py`، `apps/content/tests_poster_copy.py`، `apps/regen/tests_audio.py`.

## نسخهٔ ۴٫۵۵ — خروجی‌ای که مشتری به آن اعتماد می‌کند (۱۴۰۵/۱۰/۰۶)

دورِ آزمونِ واقعی روی دو فروشگاه (چغر و اباوان): هر خروجی با چشم دیده شد و هر ایراد در کد اصلاح شد.

- **ComfyUI پشتِ دسکتاپ مرورگر باز نمی‌کند** (`processing/agent.py` ⇐ `comfy_without_browser`). نسخهٔ قابل‌حملِ ComfyUI هنگامِ روشن شدن خودش مرورگر باز می‌کند؛ عامل در
  session 0 اجرا می‌شود، پس آن مرورگر نامرئی بود ولی پروفایلِ کاربر را نگه می‌داشت و هر صفحه‌ای که بعد از آن روی دسکتاپ باز می‌شد (میان‌بُرِ «الان چه کاری انجام می‌شود») داخلِ همان
  می‌رفت و هیچ پنجره‌ای نمی‌آمد. عامل از فایلِ راه‌اندازِ کاربر رونوشتی با `--disable-auto-launch` در پوشهٔ داده می‌سازد و همان را در پوشهٔ ComfyUI اجرا می‌کند؛ فایلِ کاربر دست نمی‌خورد.
  نشانهٔ این عیب روی هر سیستمی: مرورگرِ بی‌پنجره با `SessionId 0` و نشانیِ `127.0.0.1:8188`. InstAI از اول ComfyUI را بی مرورگر روشن می‌کند (`core/discovery.py`).
- **ادعای بی‌پشتوانه نداریم.** معیار یکی است: «دانسته‌های کالا» (`apps/content/poster_copy.py` ⇐ `facts`). پوستر با `unsupported`، کپشن با
  `apps/content/caption_rules.py` ⇐ `claim_problem`/`without_claims`، و موشن با `apps/motion/honest.py` ⇐ `clean` سنجیده می‌شود. در موشن جای بندِ حذف‌شده مشخصهٔ
  واقعیِ کالا می‌آید. حرفی که خودِ کاربر در ایده نوشته آزاد است.
- **کپشن یک بار دیگر پرسیده می‌شود** (`apps/content/tasks.py` ⇐ `generate_captions_task`): اگر جواب ادعا یا ایراد داشت، همان ایرادها به مدل گفته می‌شود
  (`services/ai/prompts/captions.py` ⇐ `retry_note`) و جوابِ بهتر می‌ماند. «آیا می‌دانید» (`plain_opening`) و بازهٔ وارونه (`ordered_ranges`) درجا درست می‌شود.
- **صحنهٔ فیلم‌نامه همیشه خودِ کالا را دارد** (`services/video/scene_state.py`): «A hand holding a valve» ⇐ «Close-up of a valve» (`product_in_hand`)؛ واژهٔ فارسی و
  «کد روی برچسب» از پرامپتِ تصویر می‌رود (`readable_scene`)؛ نامِ انگلیسی از ویژگیِ «نام (en)» خوانده می‌شود (`english_name`).
- **عکسِ محصولِ موشن درست پیدا می‌شود** (`apps/motion/product_shot.py`): نیم‌فاصله همان فاصله است («لی‌فلت» = «لی فلت»)؛ فهرستِ دو یکایی (اینچ و میلی‌متر قاطی) نشان
  داده نمی‌شود؛ نامِ برند روی فیلم فارسی است (`apps/motion/ai.py` ⇐ `_brand_name`).
- **چندزاویه فقط از فیلمِ دوربین** (`apps/multiangle/services.py` ⇐ `is_text_video`): موشنِ نوشته‌دار در فهرست نمی‌آید، چون نمای نزدیک نوشته را نصفه می‌بُرد.
- **نقشهٔ فنی عکسِ محصول نیست** (`apps/content/product_scene.py` ⇐ `drawing_card`، `photo_problem`): نقشهٔ خطی روی کارتِ سفید می‌نشیند و کاربر خبردار می‌شود؛ عکسِ خالی
  پیش از ساخت رد می‌شود.
- **پیامک و دایرکت دلیل دارند** (`apps/mktplan/drafts.py` ⇐ `reasons`، `sms_text`، `dm_text`): چه کسی، چرا، چه کار کند، لینک، لغو؛ زیرِ ۲۰۰ حرف. متنِ کهنه با
  `manage.py mktplan_repair --only short` عوض می‌شود. «دوباره بساز» روی ایده‌ها ایدهٔ تازه می‌سازد و خبرِ کهنه را کنار می‌گذارد (`producers.py` ⇐ `Ctx.again`).
- **زیرنویس**: شعارِ خودِ فروشگاه همیشه با املای خودش می‌آید (`services/editing/heard.py` ⇐ `own_spelling`) و سطرها در جای نفس می‌شکنند
  (`services/editing/captions.py` ⇐ `group_words`).
- **لحنِ یک‌دست** (`apps/common/fa_register.py`): «مهمه» ⇐ «مهم است»، «بدید» ⇐ «بدهید». خبرِ پزشکی برای فروشگاهِ غیرِسلامت آخر می‌آید (`services/research/news.py`).
- **عاملِ ۲٫۵۸** (`processing/agent.py`، `edit_render.py` ⇐ `upload_resumable`): از لحظه‌ای که فقط فایل در راه است، کارت برای کارِ بعدی آزاد می‌شود؛ پیش‌تر ۶۶ مگابایت
  ویدیو روی وای‌فای کارت را یازده دقیقه بی‌کار نگه می‌داشت. سنجشِ تلفظ هم موتورِ MOSS را خودش روشن می‌کند.
- **پوسترِ خبری خبر دارد** (`apps/content/poster_copy.py` ⇐ `news_row`، `news_lines`): پوسترِ محصولِ «خبرِ روز» تیترِ یک خبرِ واقعیِ همان روز را با نامِ منبع و تاریخ
  می‌نویسد؛ پیش‌تر فقط یک شعارِ کلی داشت. امضای پوستر هم نامِ فارسیِ فروشگاه است (`_shop_name`).
- **کالای درازِ کج راست می‌شود** (`apps/content/product_scene.py` ⇐ `straight`): لوله و رایزرِ کج عکس‌برداری‌شده افقی می‌شود و روی زمین می‌خوابد، نه این‌که کج در هوا بماند.
- **تلاشِ دوباره ردیفِ تکراری نمی‌سازد** (`apps/brandchar/concepts.py`، `apps/thumbs/ideation.py`، `apps/ideabank/generator.py` ⇐ `deferred_*`): تا هوش مصنوعی آزاد نشده،
  درخواستِ در صف هیچ چیزی ذخیره نمی‌کند؛ پیش‌تر هر سه دقیقه یک ردیفِ قاعده‌ایِ تازه به فهرستِ مشتری می‌افزود.
- **بردنِ همه چیز به سیستمِ دوم** (`processing/pair/`): سیستمِ اول `first.ps1` را اجرا می‌کند و بسته می‌سازد (`make_kit.py`)؛ سیستمِ دوم همه چیز را از شبکهٔ خانه می‌گیرد
  (`pair.py`) و فعال می‌شود (`activate.ps1`). راز (توکن، گواهی) در مخزن نیست. راهنما: `processing/pair/README-fa.md`.

هم‌ارزها در InstAI ۰٫۳۶٫۳: `instai/ideabank/news.py`، `instai/publishing/fa_register.py` (لحن، «آیا می‌دانید»، بازهٔ عددی)، `instai/identity/check.py`.

آزمون‌ها: `apps/motion/tests_honest.py`، `apps/motion/tests_product_shot.py`، `apps/content/tests_caption_truth.py`، `apps/mktplan/tests_shortmsg.py`، `apps/multiangle/tests.py`،
`services/tests_heard.py`، `processing/tests/test_agent_platform.py`، `processing/pair/tests/test_pair.py`.

## آنچه مشتری هنگامِ خطا و قطعی می‌بیند

- **متنِ خطا:** `apps/common/friendly_errors.py` تنها نگاشتِ «متنِ خام ⇐ جملهٔ سادهٔ فارسی» است. هنگامِ نمایش اجرا می‌شود (رندررِ API، جریانِ زندهٔ کارها، اعلان‌ها)، پس ردیف‌های قدیمی هم پوشش دارند. کارمندان متنِ خام را می‌بینند. نوعِ تازهٔ خطا را فقط همین‌جا اضافه کنید.
- **انتشار:** اینستاگرام فقط با توکنِ نوین‌هاب و شناسهٔ حساب منتشر می‌شود؛ راهِ دیگر، دکمه‌های دانلود و کپی در صفحهٔ کمپین است (`ManualPublish`). صفحهٔ «اتصال شبکه‌ها» راهِ گرفتنِ توکن را قدم‌به‌قدم می‌گوید.
- **قطعیِ سرور:** `frontend/src/components/ServiceGuard.tsx` (خطای صفحه و «در حالِ وصل شدنِ دوباره»)، `backend/templates/500.html` و `deploy/nm/maintenance/nm-updating.html` (صفحهٔ ۵۰۲ تا ۵۰۴؛ تنظیمِ nginx در `deploy/nm/nginx-maintenance.conf`).
- **نشانیِ لینک‌ها:** `backend/config/links.py`؛ وقتی `PUBLIC_BASE_URL` دامنه باشد، لینکِ پیام‌ها و خروجی‌ها از همان ساخته می‌شود، نه از IP یا localhost.
- **«چه چیزی تازه است»:** `CHANGELOG-fa.md` را مشتری می‌خواند؛ نامِ فروشگاه، دستور و نشانیِ داخلی در آن ممنوع است (`apps/common/tests_public_changelog.py`).

## آدمِ خواب و دوربینِ داخلِ عکس (۱۴۰۵/۱۰/۰۹)

- **چرا مدلِ ویدیو نه:** هر چیزی را که نامش بیاید بزرگ حرکت می‌دهد. از «دهان باز می‌ماند» خمیازه ساخت، از «پتو با نفس بالا می‌آید» چادر، و از «کاملاً بی‌حرکت» سری که به نیم‌رخ می‌چرخد.
- **راهِ ما:** `services/video/framing.sleeps_alone(متنِ صحنه)` ⇐ `apps/content/tasks.py` همان صحنه را با `autofix.photo_move(..., breath=framing.BREATH)` می‌سازد: دوربینِ عمقی داخلِ قابِ آغاز (کارِ `multiangle.move`) و نفسی به بلندیِ ۰٫۳۵٪ تصویر (`multiangle_core.breath_curve`، `breath_weight`). نگهبانِ ویدیو و ساختِ دوباره لازم ندارد. دو نفر در قاب ⇐ مدلِ ویدیو با جملهٔ «fast asleep».
- **خط‌های صاف:** `multiangle_core.splat_backward` جابه‌جایی را به خانهٔ صحیح گرد می‌کرد و دورِ همه‌چیز دندانه می‌افتاد؛ حالا اعشاری است. همهٔ حرکت‌های ۲٫۵بعدی (محصول، عکس، فیلم) از همین می‌گذرند.
- همتای InstAI: `production/hero.rests`، `production/depth_shots.depth_clip(breath=…)`. دو فایلِ موتور در هر دو مخزن بایت‌به‌بایت یکی‌اند.

## آگهی از فیلمِ واقعیِ گوشی (۱۴۰۵/۱۰/۰۹)

- **چرا:** مدل‌های ویدیوی رایگان آدم و کالا را در کلِ یک آگهی طبیعی نگه نمی‌دارند. تصویرِ واقعی طبیعی است؛ پس کارِ برنامه تدوینِ خوب است، نه ساختنِ تصویر.
- **راه:** `director/footage.py` هر نیم‌ثانیه را نمره می‌دهد ⇐ `director/adcut.py` بهترین تکه‌ها را روی ضربِ موسیقی می‌چیند ⇐ `autolook` نور و رنگ ⇐ `steady` لرزش ⇐ `tools._footage_card` کارتِ پایانی. «فیلم‌برداری با راهنما» (`apps/shoot/cut.py`) و ادیتورِ خودکار هر دو از همین می‌گذرند.
- **لرزش‌گیر:** کتابخانهٔ تازهٔ vidstab مسیر را فقط داخلِ `zoom` می‌چیند؛ با مقدارِ پیشینِ ۱ درصد لرزشِ شدید تقریباً می‌ماند (۷٫۷ ⇐ ۶٫۷ پیکسل). `steady.crop_needed` اندازه را می‌سنجد: دستِ آرام ۲، راه رفتن ۳٫۵، تکانِ شدید تا ۱۲ درصد. لرزشِ فیلمِ راه رفتن ۰٫۸۱ ⇐ ۰٫۰۸.
- **فیلمِ ایستادهٔ گوشی** خوابیده ذخیره می‌شود و یک برچسبِ چرخش دارد؛ هر جا اندازهٔ تصویر لازم است `services.video.ffmpeg.shown_size(stream)`.
- **نورِ پشت:** آسمانِ روشن یعنی «عکس روشن است»، نه «زیادی نور خورده»؛ `autolook` به‌جای تاریک کردنِ همه‌چیز سایه‌ها را باز می‌کند.
- **رنگ:** `sourcecolour.py`. هر منبع پیش از تدوین BT.709 می‌شود و خروجی نشانِ رنگ دارد.

آزمون‌ها: `services/tests_adcut.py`، `apps/shoot/tests_cut.py`، `services/tests_autoedit_quality.py`.

## خطِ ضعیف و سیستمِ پردازشِ شلوغ (۱۴۰۵/۱۰/۰۹)

- **نتیجه تکه‌تکه می‌رسد:** `processing/outbox.py` ⇐ `Pace`. خطِ سالم فایل را یک‌جا می‌فرستد. بعد از هر قطعی اندازهٔ تکه یک‌چهارم می‌شود (تا ۶۴ کیلوبایت)، عامل از سایت می‌پرسد چقدر رسیده و از همان‌جا ادامه می‌دهد. پیش‌تر صدای ۳۰۰ کیلوبایتی نُه بار از اول می‌رفت و هیچ‌وقت نمی‌رسید.
- **کارِ آماده دوباره ساخته نمی‌شود:** ضربانِ عامل شناسهٔ نتیجه‌هایی را که در نوبتِ فرستادن‌اند می‌گوید (`capabilities.outbox.uids`) و `services.keep_delivering` مهلتشان را تازه می‌کند یا اگر به صف برگشته‌اند پسشان می‌دهد؛ `run_job` هم کاری را که نتیجه‌اش در صندوق است دوباره اجرا نمی‌کند. نتیجهٔ کوچک جلوتر از فیلمِ بزرگ می‌رود.
- **به‌روزرسانی روی خطِ ضعیف:** `processing/update.py` وقتی از پنل خواسته شود (`NM_UPDATE_ASKED=1`) شش بار امتحان می‌کند و اگر نشد «نشد» می‌گوید؛ پیش‌تر «انجام شد» می‌گفت و سایت بیست دقیقه به آن سیستم کار نمی‌داد. `apps/compute/autopilot.py` هم بعد از سه دقیقه دوباره می‌خواهد (`RETRY_SOON`).
- **توضیحِ فارسیِ موسیقی و افکت:** `services/audio/say_english.py` واژه‌های معمولی را همان لحظه انگلیسی می‌کند. مدلِ متن فقط برای واژهٔ ناآشنا صدا زده می‌شود و اگر سرگرم بود، همان واژه‌های شناخته کافی است؛ پیش‌تر مشتری سه دقیقه صبر می‌کرد و خطا می‌گرفت.
- **جوابِ دیر، «ناموفق» نیست:** `services/ai/routing.py` ⇐ `_all_failed`. وقتی سیستمِ پردازش کارِ متن را برمی‌دارد ولی کارت دستِ کارِ دیگری است و جواب در مهلت نمی‌رسد (`timeout`)، کارِ مشتری مثلِ «خاموش» و «شلوغ» در صفِ `apps/compute/park.py` می‌ماند. سقفش `MAX_BUSY_ROUNDS` است. آزمون: `apps/compute/tests_dbretry.py`.
- **کپشن برای همین کالا دعوت می‌کند:** `caption_rules.without_foreign_call` فروشِ کالای دیگر («۵۰ توکن را تهیه کنید») را از تهِ متن برمی‌دارد و `shop_call` خواستهٔ صاحبِ فروشگاه را به درخواستِ دوم می‌دهد. `fa_register.reader_verb` فعلِ سوم‌شخص را وسطِ حرف زدن با «شما» درست می‌کند (همتا: `instai/publishing/fa_register.py`).
- **یک عدد خلاصه نیست:** کاتالوگ و ارائه وقتی فقط یک ردیف دارند کارتِ «آمار» نمی‌سازند (`catalog_doc`، `deck_doc.auto_facts`).

- **عکس روی خطِ کند کوچک می‌رود (۴٫۶۵):** `processing/packing.py` (رونوشتِ بایت‌به‌بایتش در سایت: `apps/compute/packing.py`). وقتی خط کمتر از ۱۲۰ کیلوبایت در ثانیه می‌برد یا قطع می‌شود (`Pace.slow`)، عکسِ رنگی با WebP ِ کیفیتِ ۹۶ می‌رود که یک‌پنجمِ PNG است و `transfer.output_chunks` همان لحظه PNG ذخیره‌اش می‌کند. نقاب و نقشهٔ عمق هرگز فشرده نمی‌شود. خطِ سالم هیچ فرقی نمی‌بیند. سایتِ قدیمی که در جوابِ «چقدر رسیده؟» `packs` نمی‌گوید خودِ PNG را می‌گیرد.
- **فایلی که گره دارد دوباره نمی‌رود (۴٫۶۵):** `packing.Known` نتیجه‌ها و ورودی‌های اخیر را (تا ۳ گیگابایت، در `<داده>/known`) با چکیده نگه می‌دارد. گره در گرفتنِ بستهٔ کار سرآیندِ `X-NM-Known` را می‌فرستد و `services.package` آن فایل‌ها را در بسته نمی‌گذارد (`here` در payload.json). در چهار روز از ۹۶ مگابایت ورودی ۴۸ مگابایت تکراری بود و ۱۷ مگابایت را خودِ گره ساخته بود.
- **به‌روزرسانی فقط با فایل‌های عوض‌شده (۴٫۶۵):** `update.download_changes` از `POST update/changes/` یک زیپِ کوچک می‌گیرد (`updates.changes`)؛ بینِ دو نسخه چند صد کیلوبایت است، نه ۱۵ مگابایت. نشد ⇒ همان بستهٔ کامل.
- **دانلودِ قطع‌شده از وسط ادامه پیدا می‌کند (۴٫۶۶):** nginx ِ پنل با `proxy_cache` روشن سرآیندِ `Range` را به برنامه نمی‌داد و هر قطعی فایل را از صفر شروع می‌کرد (بستهٔ ۱۵ مگابایتی سه بار). گره (`nm_fetch._open`، `agent.Api.download`) همان را در `X-Resume-Range` هم می‌فرستد و میان‌افزارِ `apps/common/resume_range.py` سرِ جایش می‌گذارد. برای پخشِ فیلم در مرورگر این کافی نیست: در nginx باید `proxy_cache off` باشد.
- **تکه‌ای که دوبار فرستاده شد یک بار نوشته می‌شود (۴٫۶۸):** روی خطِ کند فرستنده بعد از مهلت همان تکه را دوباره می‌فرستد و هر دو نسخه با هم می‌رسند. اندازه‌گیری و نوشتن حالا زیرِ یک قفل است (`apps/common/pieces.py`، فراخوان `compute/transfer.output_chunks`)؛ نسخهٔ دیررسیدهٔ تکهٔ اول هم پیشرفت را پاک نمی‌کند. پیش‌تر فیلمِ ۵٫۴ مگابایتی ۶٫۳ مگابایت شد و همه‌اش از صفر رفت.
- **فایلِ در راه جلوی کار و به‌روزرسانی را نمی‌گیرد (۴٫۶۸):** `services.outbox_uids` می‌گوید کدام کارها فقط منتظرِ ارسال‌اند؛ `autopilot.node_idle` آن‌ها را «مشغول» نمی‌شمارد. گره هم بایت‌ها را همان لحظه روی دیسک می‌نویسد (`nm_fetch.some`)، پس بستهٔ کوچک با هر قطعی از صفر شروع نمی‌شود.
- **کارِ تمام‌شده‌ای که کسی منتظرش نمانده (۴٫۶۸):** زنجیرهٔ پیگیریِ موشن، عکس، نمای دوباره و کاور با ری‌استارتِ سایت می‌مُرد و صفحه تا ابد «در حالِ رندر» می‌ماند. `homecoming.py` حالا این چهار را هم سه دقیقه پس از پایانِ کار می‌بندد.
- **درزِ تکهٔ بازسازی‌شده دیده نمی‌شود (۴٫۶۸):** `services/video/regen/stitch.build_piece` فریمِ قدیم و تازه را فقط وقتی در هم محو می‌کند که روی هم بیفتند (`same_place`، نیم‌درصدِ پراختلاف‌ترین نقطه‌ها زیرِ ۲۴)؛ وقتی دوربین یا آدم جابه‌جا شده، محو کردن خطِ دوتایی می‌ساخت. این هم برای «نمای دوباره» است و هم برای تعمیرِ خودکارِ کلیپ (`services/video/autofix.rebuild_window`). گزارش در `dissolved` می‌گوید کدام درز محو شده. همتای InstAI: `render/retake.py`.
- **موشن بی‌محتوا نمی‌ماند (۴٫۶۸):** `apps/motion/ai.py`: `tidy_lists` فهرستی را که مدل به شکلِ متن یا شیء نوشته همان اول فهرست می‌کند (`specs.loose_rows`)؛ «توخالی بودن» روی صحنه‌های سالم سنجیده می‌شود (`sound_scenes`)؛ و اگر بارِ دوم هم بینِ عنوان و دکمه چیزی نبود، `teach` فقط سه جملهٔ به‌دردبخور می‌پرسد و همان یک صحنهٔ فهرست می‌شود. درستیِ جمله‌ها را مثلِ همیشه `true_advice` می‌سنجد. پیش از این، موشنِ بیست‌ثانیه‌ایِ چغر فقط یک عنوان و یک دکمه شده بود.
- **زیرنویسِ موشن از زمانِ واقعیِ واژه‌ها (۴٫۶۹):** «گوش» بعد از قبولِ برداشت همان فایل را با زمان می‌شنود (`processing/hear.Ear.clock`، `pron_asr_worker` با `words`، عاملِ ۲٫۶۹) و زمانِ واژه‌ها با جوابِ گفتار می‌آید. `services/audio/listen.clock_of` آن را می‌خواند، `studio.sync` در `params.clock` نگه می‌دارد (اگر لحن فایل را کش نداده باشد) و `apps/motion/sound.prepare` دیگر کارِ دومی برای تشخیصِ گفتار نمی‌فرستد. همتا: InstAI `voicetone/hear.py`.
- **صورتِ گوینده از کنارِ قاب بیرون نمی‌رود (۴٫۶۹):** `services/video/guard_core.aside_flags` از روی کادرِ چهره می‌فهمد دوربین از گوینده رد شده است: تهِ اضافه بریده می‌شود، وگرنه کلِ نما از نو. نمای باز و پشت کردن به دوربین ایراد نیست. همتا: InstAI `production/guard_core.py`.
- **عکسی که فقط دیده می‌شود سبک می‌رود (۴٫۷۳):** `services/ai/glance.py`. پرسشِ «کالای توی کلیپ همان کالاست؟» پنج قابِ PNG (۲٫۸ مگابایت) می‌برد و روی خطِ کند ده دقیقه می‌ماند، درحالی‌که مدلِ بینایی خودش عکس را به ۸۹۶ نقطه می‌رساند. حالا `ollama_remote._materialize_images` هر عکس را به اندازهٔ همان مدل (۱۰۲۴ برای Gemma، ۱۶۰۰ برای مدلی که ریزنوشته می‌خواند) و JPEG می‌فرستد: حدودِ یک‌دهم. همتای یکسانِ InstAI: `instai/providers/glance.py`. آزمون: `services/tests_glance.py`.
- **فیلمِ زنده «رها شده» نمی‌خورد (۴٫۷۶):** یک قطعه پشتِ کارتِ شلوغ و خطِ کند بیشتر از چهل دقیقه ساکت می‌ماند و `apps/jobs/staleness.reap` آن را ناموفق می‌کرد، در حالی که سیستمِ پردازش داشت همان را می‌ساخت. حالا `alive_on_a_node` اول کارهای گرهِ همان سفارش (`ComputeJob.job_ref`) را می‌بیند: باز باشند یا تازه تمام شده باشند، سفارش زنده است. آزمون: `apps/jobs/tests.py`.

همتای InstAI ۰٫۴۴: `instai/remote/packing.py`، `instai/remote/agent.py` ⇐ `Pace`، `_send_file` و `download_inputs`، `instai/jobs/worker_api.py` ⇐ `_output_piece`.
آزمون‌ها: `processing/tests/test_outbox.py`، `processing/tests/test_data_and_update.py`، `apps/compute/tests_platform.py`، `apps/content/tests_audio_studio.py`، `apps/design_studio/tests_market2.py`.

## سفارش چه کسی و چه حرکتی را می‌خواهد؟ (۱۴۰۵/۱۰/۱۰)

سه چیز از خودِ جملهٔ سفارش خوانده می‌شود، بی مدل:

- **چه کسی حرف می‌زند؟** `services/video/presenter_look.py` (`seats`، `names_someone`؛ مشترک با InstAI) می‌گوید گوینده در کدام صحنه رو به دوربین است و آیا آدمی نام برده شده. «برای باغداران» مخاطب است، نه آدمِ فیلم. `services/ai/prompts/on_camera.py` همین را به پرامپت می‌گوید و بعد از سناریو، «گوینده در تصویر» را برای همان صحنه روشن می‌کند. دلیل: سناریوی ۶۱ باغدارِ سفارش را حذف کرده بود، چون کالا پوشیدنی نیست.
- **کدام حرکت؟** `services/ai/prompts/moves.py`: عضوِ نام‌برده («گردن و شانه») جلوتر از موقعیت («پشتِ میز») است، و «یک حرکت» یعنی فقط یکی. دلیل: در سناریوی ۶۰ برای گردن، کششِ لگن آمده بود.
- **فیلمِ «یک حرکت» چه داستانی دارد؟** `video_script._one_move`: چرا (`moves.HOOKS`، بی ادعای درمان) ⇐ خودِ حرکت ⇐ دعوت. صحنهٔ بی‌ربط کنار می‌رود و صحنهٔ اضافه همان حرکت را با «آرام و بی حبسِ نفس» نشان می‌دهد. دلیل: در سناریوی ۶۳ وسطِ فیلمِ کششِ گردن، صحنهٔ «هدف‌گذاری» آمده بود.
- **گویندهٔ آخر چه کسی است؟** `on_camera._same_person`: همان کسی که حرکت را نشان داده، بعد پرتکرارترین آدمِ فیلم، بعد نزدیک‌ترین صحنه؛ «همان مربی» دیگر آدمِ تازه نمی‌شود.
- **چه چیزی در تصویر نباشد؟** `services/video/framing.py` (مشترک): آینه (بازتاب آدمِ دوم می‌شود) و دستِ یکی روی تنِ دیگری (دستِ سوم می‌آورد) از متنِ صحنه کنار می‌رود.
- **عکسِ شروع و ویدیو دو دستورِ جدا دارند (۴٫۷۵):** `scene_state.compile_prompt(still=True)` برای عکس همهٔ صحنه را می‌گوید (ظاهر، حالتِ تن، کار، جا، نور؛ تا ۱۵۰ واژه، بی حرکت)؛ دستورِ ویدیو کوتاه و حرکت‌محور می‌ماند (۲۸ واژه از صحنه)، چون عکس بقیه را نشان می‌دهد. دلیل: با یک دستورِ مشترک، جملهٔ ظاهر جا را پر می‌کرد و «پشتِ میز، در اتاقِ کار» به مدلِ عکس نمی‌رسید. آزمون: `services/tests_still_prompt.py`. در InstAI از اول جدا بوده است.

## چرا فیلم بعد از قطع و وصل از اول ساخته نمی‌شود؟ (۱۴۰۵/۱۰/۱۰)

کارِ فیلم در Celery است و کارت در سیستمِ پردازش. نصبِ نسخه، ری‌استارت یا قطعِ اینترنت کارِ Celery را از نو اجرا می‌کند. پیش‌تر هر بار عددِ تصادفیِ تازه‌ای می‌آمد؛ گراف «تازه» دیده می‌شد و تکهٔ ساخته‌شده یا در حالِ ساخت دور ریخته می‌شد.

- `services/comfyui/steady.py`: عدد از شمارهٔ کار، دفعهٔ «دوباره»، نما و شمارهٔ تلاش درمی‌آید؛ همان کار همان گراف را می‌فرستد. «دوباره بساز» عدد را عوض می‌کند.
- `apps/compute/services.enqueue(reuse_job_ref=…)`: خروجیِ آمادهٔ همان گراف برمی‌گردد، و اگر هنوز در حالِ ساخت است سفارش به همان کار وصل می‌شود؛ فقط برای همان کارِ فروشگاه، تا لغوِ یکی دیگری را نبُرد.
- نگهبانِ حرکت (`services/video/autofix.py`) هم همین راه را می‌رود.
- در InstAI لازم نیست: عددِ هر نما در پایگاهِ داده است و از اول ثابت بوده.
- **نصبِ نسخه به پای فیلم نوشته نمی‌شود (۴٫۷۴):** وقتی خودمان کارگرِ صف را خاموش می‌کنیم، `apps/jobs/inflight.note_stop` نشانه می‌گذارد و `retry.resume_orphans` کار را از سر می‌گیرد، هر چند بار که باشد. سقفِ دو بار فقط برای افتادنِ ناگهانی است (قطعِ برق، پر شدنِ حافظه). عددِ شروع هم فقط وقتی عوض می‌شود که آدم «پردازشِ دوباره» بزند (`_asked_again` در context).
- آزمون: `services/tests_steady_seed.py`.
