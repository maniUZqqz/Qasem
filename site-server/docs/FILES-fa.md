# فهرستِ فایل‌های NMarketing — کارِ هر فایل

این فهرست «هر فایلِ منبعِ» پروژه را با یک‌دو خط توضیح می‌دهد، گروه‌بندی‌شده بر اساس پوشه. معماریِ کلی: [`ARCHITECTURE-fa.md`](ARCHITECTURE-fa.md). هر پوشهٔ اصلی یک `README-fa.md` هم دارد.

**چه چیزی اینجا نیست:** فایل‌های تولیدشده یا وندور (مایگریشن‌های Django، `node_modules`، `dist/`، `.next/`، قفل‌ها)، دادهٔ اجرا (`data/`، `logs/`، `media/`)، مدل‌های محلی (`models/`) و باینری‌های بزرگ (`up3d-engine/vendor/`). فایل‌های باینری/تصویری گروهی نوشته شده‌اند.

**منبعِ توضیح‌ها:**

- دستهٔ ۱ — backend/config + services + apps (accounts، ai، ai_engine، common، panel، stores، billing، api_platform، analytics): 441 مدخل
- دستهٔ ۲ — apps (compute، jobs، content، motion، photoedit، thumbs، looks، mascot، brandchar، multiangle، shoot، regen، up3d، template_editor، code_generation): 564 مدخل
- دستهٔ ۳ — apps (customers، inbox، growth_engine، … و processing): 922 مدخل
- دستهٔ ۴ — frontend، website، deploy، tools: 933 مدخل
- بقیه (up3d-engine، motion، docs، ریشه، backend/tools و …): استخراجِ خودکار از docstring/کامنتِ ابتدایی یا عنوانِ فایل.

## فهرستِ بخش‌ها

- ریشهٔ پروژه
- backend — Django (config، apps، services)
- frontend — پنل React
- website — سایتِ عمومی Next.js
- processing — بستهٔ سرورِ پردازش (نودِ GPU)
- up3d-engine — هستهٔ ویدیوی سه‌بعدی
- motion — جعبه‌ابزارِ Remotion
- deploy — نصب و عملیات
- docs — مستندات
- scripts — اسکریپت‌های کمکی
- tools — ابزارهای مخزن


## ریشهٔ پروژه


### `./`

- `.env.production.example` — نمونهٔ `.env` ِ نسخهٔ docker-compose (مقدارهای REQUIRED را پر کنید؛ `docker compose up -d --build`).
- `.gitignore` — فایل‌های نادیده‌گرفتهٔ git در سایتِ عمومی.
- `CHANGELOG-fa.md` — چه چیزی تازه است
- `README.md` — UpMarket (آپ‌مارکت): معرفیِ کوتاهِ پروژه، راهِ اجرا (`start.bat`؛ بدونِ GPU با `AI_API_BASE_URL`) و پیوند به رودمپ، چک‌لیستِ تست، جذبِ مشتری و معماری.
- `ROADMAP.md` — UpMarket (آپ‌مارکت) — رودمپ و راهنمای کامل توسعه
- `VERSION` — شمارهٔ نسخهٔ نرم‌افزار (مثلاً 3.73)؛ با `deploy/nm/bump-version.sh` بالا می‌رود و پنل/سایت از `/api/v1/version/` نشانش می‌دهند.
- `build.json` — دادهٔ JSON (پیکربندی/دارایی).
- `docker-compose.yml` — UpMarket — production stack.
- `doctor.bat` — ============================================================
- `install-redis.bat` — ============================================================
- `start.bat` — ============================================================
- `test.md` — 🌙 چک‌لیست آزمونِ دستیِ سیستمِ اصلی (شبِ پیش از ارائه)
- `verify-all.bat` — ============================================================

## backend — Django (config، apps، services)


### `backend/`

- `.env.example` — نمونهٔ متغیرهای محیطیِ بک‌اند (مقدارِ واقعی در `backend/.env` که در git نیست).
- `.gitignore` — فایل‌های نادیده‌گرفته‌شدهٔ git در بک‌اند.
- `Dockerfile` — ساختِ imageِ docker بک‌اند (نسخهٔ docker-compose).
- `README.md` — UpMarket Backend
- `manage.py` — Django's command-line utility for administrative tasks.
- `requirements-production.txt` — Production-only dependencies.
- `requirements.txt` — Speech to text, for subtitling video the shop filmed themselves. Runs locally,

### `backend/apps/`

- `__init__.py` — نشانگرِ بستهٔ پایتون (معمولاً خالی).

### `backend/apps/accounts/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — اپِ «کاربران و دسترسی»: ثبت‌نام، ورود (JWT و نشست)، «من کیستم» و بازیابیِ رمز.
- `apps.py` — پیکربندیِ اپِ جنگوی `accounts` (نام و برچسب) که در INSTALLED_APPS ثبت می‌شود.
- `password_reset.py` — منطقِ «بازیابیِ رمز»: ساختِ لینکِ یک‌بارمصرف (uid + توکنِ جنگو)، فرستادنِ ایمیل، بررسیِ توکن و ثبتِ رمزِ تازه.
- `account_views.py` — «حساب من»: ویرایشِ نام و ایمیل، تغییرِ رمز، خروج از دستگاه‌های دیگر و درخواستِ بستنِ حساب.
- `admin.py` — فهرستِ درخواست‌های بستنِ حساب در ادمین.
- `authentication.py` — ورود با توکن، با رد کردنِ نشست‌هایی که باطل شده‌اند.
- `models.py` — `AccountState`: زمانِ باطل شدنِ نشست‌ها و درخواستِ بستنِ حساب.
- `sessions.py` — باطل کردنِ نشست‌ها و تازه‌سازیِ توکن.
- `tests_account.py` — آزمونِ «حساب من».
- `serializers.py` — سریالایزرهای DRF برای ثبت‌نام (`RegisterSerializer`) و نمایشِ کاربرِ واردشده (`UserSerializer`).
- `tests.py` — آزمون‌های «accounts» — موضوع: عمومی (3 آزمون در 1 کلاس).
- `tests_password_reset.py` — آزمون‌های «accounts» — موضوع: password reset (27 آزمون در 5 کلاس).
- `urls.py` — مسیرهای احرازِ هویت زیرِ `/api/v1/auth/`: register، login (JWT)، refresh، me، session، و سه گامِ password-reset (درخواست / بررسی / تأیید).
- `views.py` — ویوهای احرازِ هویت: ثبت‌نام (`RegisterView`)، `MeView` (کاربرِ جاری)، سه ویوی بازیابیِ رمز و `SessionLoginView` (پلِ JWT ⇒ نشست).
- `tests_rotate_admin_password.py` — آزمونِ چرخشِ رمزِ مدیر: فایلِ ۶۰۰ بیرون از درخت، رمز چاپ نمی‌شود.

### `backend/apps/accounts/management/commands/`

- `nm_rotate_admin_password.py` — رمزِ مدیر را عوض می‌کند و فقط در فایلِ فقط-root (`/root/.nm-secrets/admin-password.txt`) می‌نویسد؛ رمز چاپ نمی‌شود؛ `--remove-legacy` فایلِ قدیمیِ `data/admin-password.txt` را پاک می‌کند.

### `backend/apps/ai/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — اپِ «هوشِ مصنوعی» (قلبِ محصول): ثبتِ درخواست‌ها و پاسخ‌های AI (AIRequest/AIResponse)، هوشِ محصول و تحلیلِ بازار، موتورهای صدا (audio_*)، رقبا و فرصت‌ها (competitor_*، opportunities)، ترندها (trend*)، تنظیمِ ارائه‌دهنده‌ها و…
- `admin.py` — ثبتِ مدل‌های اپِ `ai` در ادمینِ جنگو (ستون‌ها، فیلتر، جست‌وجو، اقدام‌ها): AIResponseInline، AIRequestAdmin، ProductIntelligenceAdmin، MarketResearchAdmin.
- `admin_audio.py` — ادمینِ «صدا»: انتخابِ موتورِ صدا برای هر نقش (راوی، فضاسازی، نویزگیر)، ترکیبِ صدا (AudioMix) و کتابخانهٔ صداهای واقعی (SoundClip)؛ دکمهٔ «آزمون» هر موتور را با یک نمونهٔ صوتی می‌سنجد.
- `admin_priority.py` — جنگو ادمین ⇐ «اولویتِ هوش مصنوعی (لوکال / متیس)»: همان تنظیمِ پنل (ادمین ⇐ موتورهای AI)، یک ردیفِ واحد.
- `admin_providers.py` — ادمینِ ارائه‌دهنده‌های AI: `ModelProviderAdmin` (محلی ⇄ API) و `StoreAIPolicyAdmin` (سیاستِ داده هر فروشگاه) — جایی که مدیر تعیین می‌کند هر قابلیت با کدام موتور اجرا شود.
- `admin_voice_clone.py` — ادمینِ صداهای شبیه‌سازی‌شده: چه کسی به چه چیزی رضایت داده و وضعیتِ ساختِ هر صدا؛ بیشتر فقط‌خواندنی (ضبط و ساخت از پنل است).
- `apps.py` — پیکربندیِ اپِ جنگوی `ai` (نام، نامِ فارسی، و راه‌اندازیِ اولیه در `ready`).
- `audio_library_models.py` — کتابخانهٔ صدای فروشگاه: مدلِ `AudioAsset` برای هر صدای ساخته‌شده (گویندگی، فضاسازی، موسیقی) با وضعیتِ PENDING/READY/FAILED.
- `audio_models.py` — «هر صدای ویدیو از کجا می‌آید» (با انتخابِ مدیر، نه کد): `AudioEngine` (موتورهای راوی/فضاسازی/نویزگیر)، `AudioMix` (ترکیب) و `SoundClip` (کتابخانهٔ صداهای واقعی).
- `competitor_models.py` — رقبا به‌عنوانِ چیزی که فروشگاه نگه می‌دارد: `Competitor`، `CompetitorProduct` (محصولِ رقیب با قیمتِ مشاهده‌شده) و `Opportunity` (فرصتِ قابلِ‌اجرا).
- `competitor_research.py` — کارِ خودکارِ رقبا: خزشِ سایتشان، پیداکردنِ رقبای تازه و تشخیصِ «رقیبِ کالایی».
- `competitor_tasks.py` — تسکِ پس‌زمینهٔ خزشِ سایتِ رقیب (`crawl_competitor_task`)؛ از `apps.ai.tasks` وارد می‌شود تا worker آن را بشناسد.
- `models.py` — مدل‌های دیتابیسِ اپِ `ai`: AIRequest، AIResponse، ProductIntelligence، ProductEmbedding، MarketResearch، ModelProvider، StoreAIPolicy.
- `opportunities.py` — تبدیلِ داده‌های محصول، رقیب و فروش به «کارهای قابلِ‌اجرا»: گزارشِ سودِ واقعی (`profit_report`)، پیشنهادِ فرصت‌ها (`suggest`، `refresh`، `needs_refresh`)، بررسیِ کانال‌های فروش (`check_channels`) و آمادگیِ داده (`readiness`).
- `priority_models.py` — تنظیمِ اولویتِ هوش مصنوعی (لوکال / متیس) و حافظهٔ کوتاهِ شکست‌ها.
- `research_llm.py` — گامِ اختیاریِ مدل در پژوهشِ رقبا/ترند: هر قابلیت اول بدونِ مدل (قاعده) کار می‌کند و مدل فقط تأیید می‌کند.
- `serializers.py` — سریالایزرهای DRF اپِ `ai` (تبدیلِ مدل ⇄ JSON و اعتبارسنجیِ ورودی): MarketResearchSerializer، ProductIntelligenceSerializer، AIRequestSerializer.
- `services.py` — کمک‌های مشترکِ فراخوانیِ AI: هر فراخوانیِ هماهنگ‌شده در `AIRequest/AIResponse` ثبت (حسابرسی) می‌شود؛ تابعِ اصلی: `recorded_json_call`.
- `signals.py` — سیگنالِ `schedule_product_embedding`: با ذخیرهٔ هر محصول (فقط اگر EMBEDDINGS_ENABLED=true) ساختِ embedding را زمان‌بندی می‌کند. (۱۲/۰۷) و سیگنالِ `post_delete` برای `AudioAsset`: صدایی که پاک شد کارِ صفِ ساختش را (اگر صدای دیگری همان `job_uid` را ندارد) لغو می‌کند تا سرورِ پردازش گفتارِ بی‌صاحب نسازد.
- `tasks.py` — تسک‌های Celery اپِ AI (صفِ `ai`): `analyze_product_task`، `analyze_market_task`، `embed_product_task`، `build_embeddings_task`، `refresh_market_trends`.
- `tests.py` — آزمون‌های «ai» — موضوع: عمومی (18 آزمون در 4 کلاس).
- `tests_boundary.py` — آزمون‌های «ai» — موضوع: boundary (3 آزمون در 1 کلاس).
- `tests_audio_orphans.py` — `audio_normalize --orphans`: گفتارِ بی‌ردیفِ کتابخانهٔ صدا گزارش و با نسخهٔ پشتیبان تراز می‌شود (ffmpeg جعلی).
- `tests_competitor_research.py` — Crawl parsing, «رقیب کالایی» matching, «کجا بفروشم», trend relevance.
- `tests_digital_store.py` — آزمون‌های «ai» — موضوع: digital store (8 آزمون در 3 کلاس).
- `tests_fallback.py` — آزمون‌های «ai» — موضوع: fallback (6 آزمون در 1 کلاس).
- `tests_gateway.py` — آزمون‌های «ai» — موضوع: gateway (29 آزمون در 3 کلاس).
- `tests_models.py` — مدل‌های لوکال (۱۴۰۵/۰۸/۱۲): متنِ روزمره ≠ پژوهش، زنجیرهٔ جایگزین پیش از متیس، و «دانلود مدل» از پنل.
- `tests_opportunities.py` — آزمون‌های «ai» — موضوع: opportunities (37 آزمون در 8 کلاس).
- `tests_opportunity_refresh.py` — آزمون‌های «ai» — موضوع: opportunity refresh (7 آزمون در 1 کلاس).
- `tests_priority.py` — اولویتِ هوش مصنوعی (لوکال / متیس): هر دو ترتیب، هر دسته از شکست، کلیدِ مدار، ثبتِ مسیرِ پاسخ، پیامِ ترکیبیِ دو دلیل.
- `tests_providers.py` — آزمون‌های «ai» — موضوع: providers (17 آزمون در 5 کلاس).
- `tests_routing.py` — آزمون‌های «ai» — موضوع: routing (24 آزمون در 4 کلاس).
- `tests_trends.py` — آزمون‌های «ai» — موضوع: trends (37 آزمون در 5 کلاس).
- `tests_trends_auto.py` — آزمون‌های «ai» — موضوع: trends auto (40 آزمون در 6 کلاس).
- `trend_models.py` — ترندها و ایده‌های محتوا که از آن‌ها ساخته می‌شود: `Trend` (جهانی)، `TrendIdea` (مخصوصِ فروشگاه)، `TrendRefreshState` (وضعیتِ به‌روزرسانی)، `StoreTrendGroups`.
- `trend_refresh.py` — پر نگه‌داشتنِ تبِ ترندها بدونِ فشارِ دکمه: `ensure_fresh()` در صورتِ کهنگی یک به‌روزرسانی صف می‌کند؛ `run()` اجرا، `needs_refresh()`، `is_running()`، `freshness()` وضعیت را می‌گویند.
- `trend_text.py` — شکلِ‌های ریشه‌ای کلمه‌ها تا «ورزشی» و «ورزشکاران» هم «ورزش» شناخته شوند (فارسی و انگلیسی): `stems`، `stem_sequence`، `same_word`، `contains_phrase`.
- `news.py` — خبرِ واقعیِ همان روز از فیدِ رسمیِ خبرگزاری‌ها برای محتوای خبری (`wants_news`، `latest`، `block`، `brief`)؛ حوزه‌ها در `TOPICS`.
- `trends.py` — تبدیلِ «این ترند است» به «این را دربارهٔ این محصول بساز»: ربطِ ترند به فروشگاه (`relevance`)، گروه‌بندی (`detect_groups`)، رتبه‌بندی با مدل (`rank_with_llm`، `rank_for_store`) و ساختنِ پرامپتِ ایده (`build_idea_prompt`).
- `urls.py` — مسیرهای `/api/v1/…` اپِ AI: تحلیلِ محصول و بازار، embeddings، رقبا/فرصت‌ها/گزارشِ سود، ترندها و ایده‌ها، سیاستِ داده، وضعیت و اولویتِ AI (فقط کارکنان) و مدل‌های محلی.
- `views.py` — ویوهای تحلیلِ محصول و بازار: `ProductAnalyzeView` (شروعِ تحلیلِ هوشمندِ محصول)، `ProductIntelligenceView` (خواندنِ نتیجه)، `MarketAnalysisView` (تحلیلِ بازار)، `EmbeddingsView` (وضعیت/ساختِ embedding محصولات).
- `views_competitors.py` — API رقبا، فرصت‌ها و گزارشِ سود در یک ماژول: فهرست/ساخت/ویرایش/غیرفعال‌کردنِ رقیب، ثبتِ محصولِ رقیب، خزش و تطبیق، پیشنهادِ رقیبِ تازه، گزارشِ سود و فهرستِ فرصت‌ها.
- `views_policy.py` — «داده‌هایم کجا می‌روند؟»: نمای مالکِ فروشگاه از سیاستِ داده و اختیارِ او در آن (`StoreAIPolicyView`).
- `views_priority.py` — «اولویتِ هوش مصنوعی: لوکال / متیس» — API ِ پنل (ادمین ⇐ موتورهای AI).
- `views_providers.py` — «کدام مدل چه کاری می‌کند»: API کارتِ «موتور هوش مصنوعی» پنل — وضعیتِ ارائه‌دهنده‌ها (`AIStatusView`) و سنجشِ سلامتِ آن‌ها (`AIProviderHealthView`).
- `views_trends.py` — صفحهٔ ترندها: فهرستِ ترندها با رتبهٔ ربط به فروشگاه (`TrendListView`)، ساختنِ ایده از ترند (`TrendIdeaView`)، رتبه‌بندی با مدل، استفاده/ردِ ایده و ویرایشِ گروه‌های ترند.
- `voice_clone_models.py` — صداهای شبیه‌سازی‌شده: راویِ اختصاصیِ فروشگاه که از چند جمله‌خوانی ساخته می‌شود.
- `tests_marketfix.py` — طوفانِ تکرارِ هوش مصنوعی: مدلِ «شبح»، مدارِ بلندِ اعتبار، حالتِ پس‌زمینه (اولویت/صف) و استفادهٔ دوباره از کارِ در صف.

### `backend/apps/ai/management/`

- `__init__.py` — بستهٔ پایتونیِ `apps/ai/management` (فایلِ خالی؛ فقط برای شناساییِ پکیج).

### `backend/apps/ai/management/commands/`

- `__init__.py` — بستهٔ پایتونیِ `apps/ai/management/commands` (فایلِ خالی؛ فقط برای شناساییِ پکیج).
- `audio_setup.py` — دستورِ مدیریتیِ `manage.py audio_setup`: مدل‌های صدای آفلاین، نویزگیر و کتابخانه‌ی صدای واقعی را روی همین سیستم آماده می‌کند One command that makes every offline sound engine ready on this machine.
- `lipsync_setup.py` — دستورِ مدیریتیِ `manage.py lipsync_setup`: لب‌خوانی (LatentSync) را روی ComfyUI همین سیستم نصب می‌کند Install lip-sync into the ComfyUI on this machine.
- `audio_normalize.py` — گفتارهای آمادهٔ کتابخانهٔ صدا را به هدفِ بلندیِ فروشگاه می‌رساند (`--dry-run` فقط می‌سنجد؛ `--orphans` گفتارِ بی‌ردیف را هم با نسخهٔ پشتیبان تراز می‌کند).

### `backend/apps/ai/migrations/`

- `migrations/` — 21 فایلِ مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).

### `backend/apps/ai_engine/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — اپِ «موتورِ هوشِ مصنوعیِ سایت‌ساز»: تنظیماتِ ارائه‌دهندهٔ AI (AiSettings)، پیشنهادِ تغییر با Diff و تأیید/رد/بازگردانی (AiProposal، AiChange)، لاگِ مسیر‌یابی (AiRouteLog)، اتصال به سرویس (providers.py)، چرخهٔ امنِ تغییر…
- `admin.py` — جنگو ادمین ⇐ «تنظیماتِ هوشِ مصنوعی»: نشانیِ پایه، کلید (توکن) و نامِ مدل.
- `api.py` — APIِ هوشِ مصنوعیِ استودیو: تنظیمات، ساختِ فرانت، دستیارِ مدل، پیشنهادها (Diff + تأیید/رد/بازگردانی).
- `apps.py` — پیکربندیِ اپِ جنگوی `ai_engine` (نام، نامِ فارسی، و راه‌اندازیِ اولیه در `ready`).
- `models.py` — موتورِ هوشِ مصنوعی — فازهای ۰۶ و ۰۷ از idea.md.
- `parking.py` — «هوش مصنوعی در دسترس نبود» در سایت‌ساز: درخواست گم نمی‌شود، با پیامِ روشنِ فارسی می‌ماند و وقتی AI برگردد خودکار اجرا می‌شود.
- `providers.py` — اتصال به سرویسِ هوشِ مصنوعی — با کتابخانهٔ رسمیِ `openai`.
- `services.py` — چرخهٔ امنِ تغییر با AI (idea.md §۶، §۷): ۱.
- `tasks.py` — سایت‌ساز: درخواست‌های AI که چون هوش مصنوعی در دسترس نبود در صف مانده‌اند، با برگشتنِ AI خودکار اجرا می‌شوند (apps/ai_engine/parking.py).
- `tests_parking.py` — سایت‌ساز: وقتی هوش مصنوعی در دسترس نیست (متیس ۴۰۲، گرهٔ خاموش) درخواست گم نمی‌شود: پیامِ فارسیِ روشن، صفِ انتظار، و اجرای خودکار با برگشتنِ AI.
- `tests_routing.py` — مسیریابیِ کارهای متن و کد: اول Qwen روی سرورِ پردازش، بعد Metis.

### `backend/apps/ai_engine/migrations/`

- `migrations/` — 5 فایلِ مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).

### `backend/apps/analytics/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — اپِ «تحلیل و آمار»: خلاصهٔ آمارِ فروشگاه، سری‌های زمانی و داشبوردِ فروش/پشتیبانی — فقط تجمیع روی دادهٔ واقعی، بدونِ مدلِ خودش.
- `apps.py` — پیکربندیِ اپِ جنگوی `analytics` که در INSTALLED_APPS ثبت می‌شود.
- `services.py` — محاسبهٔ آمارِ فروشگاه با تجمیعِ مستقیم روی جدول‌های موجود (محصول، گفت‌وگو، سفارش، درخواستِ AI، کار، انتشار، محتوا).
- `tests.py` — آزمون‌های «analytics» — موضوع: عمومی (4 آزمون در 1 کلاس).
- `tests_sales_window.py` — آزمون‌های «analytics» — موضوع: sales window (5 آزمون در 1 کلاس).
- `urls.py` — مسیرهای تحلیل زیرِ `/api/v1/stores/<store_id>/analytics/`: خلاصه، `timeseries/` و `sales/`.
- `views.py` — ویوهای فقط‌خواندنیِ آمارِ فروشگاه (`StoreAnalyticsView`، `StoreTimeseriesView`، `StoreSalesView`).

### `backend/apps/api_platform/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — اپِ «پلتفرمِ API»: کلیدهای APIِ فروشگاه (APIKey)، لاگِ فراخوانی‌ها (APICall)، احرازِ هویتِ کلید (auth.py)، پنج APIِ عمومی (views.py: عامل فروش، کپشن، ویدیو، پوستر، ویترین) و محیطِ تستِ رایگان (sandbox.py).
- `apps.py` — پیکربندیِ اپِ جنگوی `api_platform` (نام، نامِ فارسی، و راه‌اندازیِ اولیه در `ready`).
- `auth.py` — احرازِ هویتِ سیستمِ خودِ فروشگاه با کلیدِ API (هدرِ `X-Api-Key`) و اندازه‌گیریِ مصرف: `APIKeyAuthentication`، کاربرِ مجازیِ `APIKeyUser`، `record` (ثبتِ فراخوانی در APICall) و `quota_error` (پاسخِ تمام‌شدنِ سهمیه).
- `models.py` — مدل‌های کلیدِ API: `APIKey` (کلیدِ هش‌شده با پیشوندِ قابل‌دیدن، `scopes`، انقضا، ابطال، تستی/واقعی) و `APICall` (لاگِ هر فراخوانی)؛ توابعِ `generate_key` و `hash_key`.
- `sandbox.py` — «محیطِ تست» رایگان: کلیدِ تستی پاسخ‌های ساختگی با همان قالبِ واقعی می‌دهد و سهمیه مصرف نمی‌کند، تا توسعه‌دهنده بدونِ هزینه APIها را امتحان کند. برای محصولِ «استعلام قیمت» جمله‌ای با «استعلام» می‌دهد، نه «۰ تومان».
- `tests.py` — آزمون‌های «api_platform» — موضوع: عمومی (43 آزمون در 7 کلاس).
- `urls.py` — دو دسته مسیر: APIِ عمومی (کلید با `X-Api-Key`) و صفحه‌های مدیریتِ کلیدها در پنل (فهرست/ساخت/ابطال/مصرف).
- `views.py` — پنج APIِ عمومی که روی کارِ پنل یک پوستهٔ نازک‌اند: عاملِ فروش (`SalesAgentAPI`)، کپشن (`CaptionAPI`)، ویدیو (`VideoAPI`)، پوستر (`PosterAPI`)، ویترینِ محصول (`ShowcaseAPI`) و پیگیریِ کار (`PublicJobView`).
- `views_keys.py` — مدیریتِ کلیدهای API از پنل + مستنداتِ همان APIها: `APIKeyListView` (فهرست/ساخت)، `APIKeyDetailView` (ابطال)، `APIUsageView` (مصرفِ اخیر).

### `backend/apps/api_platform/migrations/`

- `migrations/` — 2 فایلِ مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).

### `backend/apps/billing/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — اپِ «پلن، اشتراک و پرداخت»: پلن‌های فروش (Plan)، اشتراکِ هر فروشگاه (Subscription)، مصرفِ سهمیه (Usage)، پرداخت‌ها و رویدادهای حسابرسی (Payment، BillingEvent)، درگاه‌ها (payments/) و «اعتبارِ مشروط به کیفیت» (credits.py).
- `admin.py` — ثبتِ مدل‌های اپِ `billing` در ادمینِ جنگو (ستون‌ها، فیلتر، جست‌وجو، اقدام‌ها): PlanAdmin، UsageInline، SubscriptionAdmin، UsageAdmin، PaymentAdmin، BillingEventAdmin.
- `apps.py` — پیکربندیِ اپِ جنگوی `billing` (نام، نامِ فارسی، و راه‌اندازیِ اولیه در `ready`).
- `credits.py` — «اعتبارِ مشروط به کیفیت»: فروشگاه برای خروجیِ قابل‌استفاده پول می‌دهد نه برای هر خروجی.
- `guards.py` — نگهبانِ سهمیه پیش از هر ویوی تولیدی: `check(...)` و `check_feature(...)` یا `None` (ادامه بده) برمی‌گردانند یا پاسخِ آمادهٔ ۴۰۲ با دلیلِ دقیق.
- `models.py` — مدل‌های دیتابیسِ اپِ `billing`: Plan، Subscription، Usage.
- `payment_models.py` — مدل‌های پرداخت: `Payment` (هر «تلاشِ» پرداخت، حتی ناموفق، برای تحلیل) و `BillingEvent` (دفترِ حسابرسیِ رویدادهای مالی).
- `payment_services.py` — تبدیلِ «پرداخت» به «اشتراکِ فعال» — قواعدِ تغییرناپذیر یک‌جا: فعال‌سازی فقط پس از تأییدِ سمتِ سرور، هر پرداخت حداکثر یک‌بار فعال می‌شود، همهٔ رویدادها در BillingEvent ثبت می‌شود.
- `payment_views.py` — نقطه‌های API پرداخت: فهرستِ درگاه‌ها، شروعِ پرداخت، بازگشت از درگاه (callback؛ تنها نقطهٔ عمومی) و تاریخچهٔ پرداخت.
- `receipts.py` — رسیدِ کارت به کارت: بررسیِ فایل، نگهداریِ خصوصی، وضعیتِ بررسی و خبر دادن به مشتری.
- `serializers.py` — سریالایزرهای DRF اپِ `billing` (تبدیلِ مدل ⇄ JSON و اعتبارسنجیِ ورودی): PlanSerializer، SubscriptionSerializer، UsageSerializer.
- `services.py` — دروازهٔ سهمیه: هر کارِ پرهزینه اول سهمیه را «رزرو» می‌کند (`reserve`)، پس از موفقیت «تأیید» (`commit`) و در شکست «آزاد» (`release`) تا رندرِ ناموفق از ماه کم نشود.
- `signals.py` — سیگنالِ `start_trial`: با ساختِ هر فروشگاه، دورهٔ آزمایشیِ رایگان («دو هفته، بدونِ کارتِ بانکی») بلافاصله آغاز می‌شود.
- `tests.py` — آزمون‌های «billing» — موضوع: عمومی (19 آزمون در 2 کلاس).
- `tests_credits.py` — آزمون‌های «billing» — موضوع: credits (21 آزمون در 5 کلاس).
- `tests_limits.py` — آزمونِ سقف‌های پلن (محصول، انتشار، فروشنده).
- `tests_money.py` — آزمونِ پلن‌ها، دورهٔ آزمایشی، رسیدِ بانکی و فاکتور.
- `tests_payments.py` — آزمون‌های «billing» — موضوع: payments (24 آزمون در 2 کلاس).
- `tests_roles.py` — آزمون‌های «billing» — موضوع: roles (10 آزمون در 1 کلاس).
- `urls.py` — مسیرهای `/api/v1/…` برای پلن‌ها، مصرفِ فروشگاه، اشتراک، تاریخچهٔ مصرف/پرداخت، شروعِ پرداخت و بازگشت از درگاه (callback).
- `views.py` — API پلن و مصرف برای رسمِ نمودارهای پنل: فهرستِ پلن‌ها، مصرفِ فروشگاه، اشتراک، تاریخچهٔ مصرف و بازگشتِ اعتبارِ یک مصرفِ ناخوب (`UsageQualityView`).

### `backend/apps/billing/management/`

- `__init__.py` — بستهٔ پایتونیِ `apps/billing/management` (فایلِ خالی؛ فقط برای شناساییِ پکیج).

### `backend/apps/billing/management/commands/`

- `__init__.py` — بستهٔ پایتونیِ `apps/billing/management/commands` (فایلِ خالی؛ فقط برای شناساییِ پکیج).
- `seed_plans.py` — `manage.py seed_plans`: پلن‌های فروش را می‌سازد؛ دوباره اجرا کردنش قیمت‌های ویرایش‌شده را نگه می‌دارد (`--reset` بازنویسی می‌کند) و فروشگاه‌های پیش از پلن‌ها را بی‌مدت و رایگان می‌کند.

### `backend/apps/billing/migrations/`

- `migrations/` — 4 فایلِ مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).

### `backend/apps/billing/payments/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — ثبتِ درگاه‌ها: `get_provider(key)` تنها راهِ گرفتنِ یک درگاه است؛ `available_providers()` فقط درگاه‌های پیکربندی‌شده، و `default_provider_key()` درگاهِ پیش‌فرض.
- `base.py` — انتزاعِ درگاهِ پرداخت: هر درگاهِ ایرانی سه گام دارد (درخواستِ توکن، هدایتِ مشتری، تأییدِ سمتِ سرور).
- `manual.py` — درگاهِ «کارت به کارت / واریزِ بانکی» که انسان آن را تأیید می‌کند (`ManualTransferProvider`)؛ مشتری واریز و رسید ارسال می‌کند.
- `sandbox.py` — درگاهِ آزمایشی (`SandboxProvider`)، فقط وقتی `PAYMENT_SANDBOX` صریحاً روشن باشد.
- `zarinpal.py` — درگاهِ زرین‌پال (API v4): `ZarinPalProvider`.

### `backend/apps/brandchar/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — بستهٔ پایتونیِ «brandchar»؛ جز علامتِ بسته بودن چیزِ دیگری در این فایل نیست.
- `admin.py` — ثبتِ مدل‌های اپِ «brandchar» در ادمینِ جنگو (/admin/): BrandPersona، BrandCharacter، CharacterRender، UsageEvent.
- `ai_render.py` — تصویرِ هوش مصنوعی از روی همین شخصیت (سه‌بعدی‌نما / تصویرسازی / یکی از ۱۱۶ سبک) روی ComfyUI ِ سرورِ پردازش.
- `apps.py` — پیکربندیِ اپِ Django «brandchar»: نام، برچسب و (در صورتِ وجود) کارهای هنگامِ بالا آمدنِ اپ.
- `concepts.py` — خلقِ هوشمند: «شخصیت را فارسی توصیف کن» ⇒ چند ایدهٔ دیداری (هر کدام یک سندِ کامل) ⇒ انتخاب ⇒ برگهٔ مدل.
- `inject.py` — تزریقِ شخصیتِ برند به هر تولیدکننده‌ای که «به نامِ برند» می‌نویسد — **یک** تابعِ مشترک، یک بلوکِ کران‌دار.
- `models.py` — شخصیتِ برند (پنل ⇒ بخشِ «شخصیتِ برند»): نیمهٔ گفتار (``BrandPersona``) و نیمهٔ دیداری (``BrandCharacter``) برای هر فروشگاه، نسخه‌دار و قابلِ قفل.
- `persona.py` — شخصیتِ برند، نیمهٔ «گفتار»: نام، کهن‌الگو (۱۲ تا)، لحن (۵ لغزنده)، ارزش‌ها، واژه‌های بگو/نگو، شعارها، سیاستِ ایموجی، سلام و خداحافظی، جمله‌های نمونه و صدا.
- `persona_ai.py` — جادوگرِ هوش مصنوعیِ شخصیتِ گفتار: از پروفایلِ فروشگاه و واقعیت‌های تأییدشدهٔ برند یک پیش‌نویس می‌سازد.
- `persona_store.py` — ذخیره و نسخه‌بندیِ شخصیتِ گفتار: ساختن، ذخیره، قفل (تأیید)، بازگرداندن، پیش‌نویسِ خودکار و پیش‌نمایشِ بلوکِ تزریق.
- `selftest.py` — خودآزمونِ قطعیِ شخصیتِ برند (فقط پردازنده؛ بدونِ دیتابیس، بدونِ گره، بدونِ هوش مصنوعی) + دو پیوند به آزمونِ خودکارِ سرورِ پردازش.
- `services.py` — منطقِ شخصیتِ دیداری: ساخت و ویرایش، قفل و نسخه، رندرِ کَش‌دار (پست/استوری، استیکر، برگه، SVG، PDF)، بسته‌یِ خروجی، بررسیِ ثبات.
- `templates.py` — قالب‌های پست و استوری با شخصیتِ برند (استودیوی تصویر): ۱۰ قالبِ آماده؛
- `tests_api.py` — API ِ شخصیتِ برند: نمای کلی، شخصیتِ گفتار، شخصیتِ دیداری (ساخت، ویرایش، لایه‌ها، قفل و نسخه)، پیش‌نمایش، …
- `tests_engine.py` — موتورِ شخصیتِ برند: گرافِ برداری (SVG ⇄ Pillow)، سندِ ظاهر، هر سبک × هر ژست × هر اندازه، کلیدِ رنگ، لوگوی …
- `tests_fixes.py` — رفعِ ایرادهای دورِ بازبینیِ ۱۱/۱۶ برای «شخصیتِ برند»:
- `tests_fixes2.py` — رفعِ ایرادهای دورِ دومِ بازبینی (۱۱/۱۷) برای «شخصیتِ برند»:
- `tests_node.py` — گرهٔ پردازش: ماژولِ ``processing/brandchar_jobs.py`` (انتخابِ پروفایل، کنترل‌ها، ثبتِ کار و گزارشِ قابلیت)، …
- `tests_persona.py` — شخصیتِ گفتار: ۱۲ کهن‌الگو، لحن، نگهبانِ ادعا، پیش‌نویسِ قاعده‌محور (چغر فقط از سندِ واقعیت‌ها)، جادوگرِ هوش …
- `urls.py` — مسیرهای HTTP اپِ «brandchar» (پیشوند: /api/v1/): 43 مسیر؛ هر مسیر به یک نما در views.py وصل است.
- `usage.py` — «همه‌جا به کار ببر»: دکمه‌های واقعی که شخصیتِ برند را به بخش‌های دیگرِ پنل می‌رسانند.
- `views.py` — شخصیتِ برند — API پنل (همه زیرِ ``stores/<id>/brand-character/``؛ دسترسی = همان «محتوا»: خواندن برای اعضا، نوشتن برای مالک/مدیر/بازاریابی/مدیر محتوا).

### `backend/apps/brandchar/engine/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — بستهٔ پایتونیِ «engine»؛ جز علامتِ بسته بودن چیزِ دیگری در این فایل نیست.
- `doc.py` — سندِ شخصیتِ برند: همهٔ ظاهرِ شخصیت یک دیکشنریِ ساده است (داده، نه تصویر).
- `figure.py` — شخصیتِ برداری: همان اسکلت و همان ۲۹ ژستِ ماسکوت، با تنِ پوشیده، چهرهٔ کامل و سه سبکِ کشیدن (تخت، چیبی، استیکرِ خط‌دور).
- `props.py` — وسیله‌های دستِ شخصیتِ برداری (دمبل، برگهٔ برنامه، گوشی، ...). هر وسیله در قابِ «مشت» کشیده می‌شود: مبدأ = جای گرفتنِ دست، بالا = ‎−y، جلو = ‎+x.
- `qa.py` — سنجشِ ثبات برای تصویرِ هوش مصنوعی (نقاشی‌شده، با شیب و سایه) در برابرِ سندِ قفل‌شده.
- `render.py` — ساختنِ تصویر از سندِ شخصیت: پست/استوری، استیکر، SVG، بررسیِ رنگ و شبکهٔ «همهٔ ژست‌ها × اندازه‌ها».
- `sheet.py` — برگهٔ مدلِ شخصیتِ برند (PNG و PDF): هویت، نمای اصلی و آینه‌ای، کلیدِ رنگ، ۸ حالتِ چهره، ۸ ژست، سبک‌ها و (اگر هست) لحنِ گفتار.
- `vector.py` — گرافِ صحنهٔ برداریِ کوچک: مسیرها (پُر/خط)، گروه‌هایی با ماتریسِ آفاین و کاشیِ تصویریِ لوگو.

### `backend/apps/brandchar/management/`

- `__init__.py` — بستهٔ پایتونیِ «management»؛ جز علامتِ بسته بودن چیزِ دیگری در این فایل نیست.

### `backend/apps/brandchar/management/commands/`

- `__init__.py` — بستهٔ پایتونیِ «commands»؛ جز علامتِ بسته بودن چیزِ دیگری در این فایل نیست.
- `brandchar_chagher.py` — پیش‌نویسِ شخصیتِ «چغر»: شخصیتِ گفتار فقط از ``docs/chagher/brand-facts-fa.md`` + یک شخصیتِ مربی با رنگ‌های برندِ چغر؛
- `brandchar_selftest.py` — فرمانِ مدیریتیِ brandchar_selftest: خودآزمونِ شخصیتِ برند (چهار سبک × ژست‌های نمونه × چهار اندازه). منطق در brandchar/selftest.py؛ اگر چیزی رد شود کدِ خروج ۱ است.

### `backend/apps/brandchar/migrations/`

- `migrations/` — 1 فایلِ مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).

### `backend/apps/brandchar/uitest/`

- `README.md` — آزمونِ مرورگریِ «شخصیتِ برند» (Playwright)
- `ui_flow.py` — آزمونِ رابط (Playwright) برای جریانِ «شخصیتِ برند» در پنل: ورود، ساختِ پیش‌نویس، ذخیره، ابزارهای لایه‌ها، …
- `ui_integration.py` — آزمونِ رابط (Playwright) برای یکپارچگیِ شخصیتِ برند با بخش‌های دیگرِ پنل: انتخابِ عکس، قالب‌ها در استودیوی …

### `backend/apps/campaigns/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — بستهٔ پایتون «campaigns» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `admin.py` — تنظیمِ پنلِ ادمینِ کمپین‌ها: Campaign و PublishJob (کارِ انتشار) با ردیفِ درون‌خطیِ کارهای انتشار.
- `apps.py` — پیکربندیِ AppConfig این اپ در Django (اپ «campaigns»).
- `learning.py` — یادگیری از نتیجهٔ پست‌های منتشرشده (فاز ۲۵): آنچه واقعاً بعد از انتشار اتفاق افتاد خوانده و ثبت می‌شود.
- `models.py` — مدل‌های کمپین: Campaign (کمپینِ محتوایی روی یک فروشگاه) و PublishJob (یک کارِ انتشارِ زمان‌بندی‌شده یا فوریِ یک محتوا در یک کانال).
- `scheduling.py` — انتشار در زمانِ آینده (فاز ۲۴): زمان‌بندیِ انتشارِ کمپین بی‌آنکه کسی بیدار باشد.
- `serializers.py` — سریالایزرهای کمپین/کارِ انتشار؛ فیلدهای «مالک‌دار» تضمین می‌کنند محصول/عکس/کپشن/اسکریپتِ انتخاب‌شده متعلق به همان فروشگاهِ کاربر باشد.
- `tasks.py` — تسک‌های انتشار (فاز ۱۵): بسته‌های تأییدشدهٔ کمپین را برای n8n می‌فرستد.
- `tasks_board.py` — Campaign as a task manager. §29.1 of `ایده‌ها پنل.md`.
- `tests.py` — آزمون‌های «tests» (Django TestCase)؛ اجرا: manage.py test
- `tests_board.py` — آزمون‌ها: «board» — The campaign board. §29.1
- `tests_linked_orders.py` — ب۵ — two posts of one product must not both count the same orders.
- `tests_planned.py` — آزمون‌ها: «planned» — The store-level list of planned (dated) campaign tasks, for the calendar.
- `tests_scheduling.py` — آزمون‌ها: «scheduling» — Scheduled publishing and the learning loop — phases 24 and 25.
- `tests_scheduling_guard.py` — آزمون‌ها: «scheduling guard» — Scheduled publishing must obey the owner's approval — audit batch nm_campaigns.
- `urls.py` — مسیرهای API کمپین‌ها (/api/v1/campaigns/…): CRUD، انتشار، زمان‌بندی، بوردِ کارها و عملکرد. استفاده‌کننده‌ها: config/urls.py.
- `views.py` — viewهای کمپین: ViewSetِ CRUD کمپین با اکشن‌های تأیید/رد/انتشار، زمان‌بندی، فهرستِ انتشارهای زمان‌بندی‌شده و گزارشِ عملکرد.
- `views_board.py` — APIِ بوردِ کارهای کمپین (کارِ مدیریتی روی هر کمپین).

### `backend/apps/campaigns/migrations/`

- `migrations/` — 5 فایلِ مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).

### `backend/apps/channel_identity/`

- `README-fa.md` — راهنمای توسعه‌دهندهٔ «هویتِ کانال»: ساختار، قراردادها، مدل‌ها، API و «اگر خواستید X را عوض کنید».
- `__init__.py` — بستهٔ «هویتِ کانال».
- `algorithm.py` — پنلِ «الگوریتم»: اصولِ منبع‌دارِ رتبه‌بندیِ اینستاگرام (کلاسِ اطمینان: رسمی/گزارش‌شده/استنباط) و بررسیِ برنامهٔ بازاریابی با آن‌ها.
- `apps.py` — پیکربندیِ AppConfig این اپ در Django (اپ «channel_identity»).
- `context.py` — `IdentityContext`: نمای فقط‌خواندنیِ هویتِ فعال برای مولدها (واژگان، سیاستِ کپشن/هشتگ، لحن، `visual_prompt`، `prompt_block`).
- `fixes.py` — اصلاح‌های یک‌کلیکیِ قطعیِ متن و لحن (`fix_text`، `apply_to_item`).
- `guard.py` — نگهبانِ هم‌خوانی: سه امتیازِ موضوع/سبک/لحن + هشدارِ فارسی + اصلاح؛ `score_recent` برای N محتوای اخیر.
- `hooks.py` — قلاب‌های مولدها و برنامه (`prompt_block`، `image_suffix`، `hashtag_policy`، `identity_tone`، `annotate_plan`، `guard_plan_item`).
- `models.py` — `ChannelIdentity`، `ChannelIdentityVersion`، `ConsistencyReport`.
- `schema.py` — شکلِ دادهٔ هویت و `clean()` (اعتبارسنجی، خطا/یادداشتِ فارسی، `completeness`، `options`).
- `service.py` — ذخیرهٔ نسخه‌دار، تاریخچه، تفاوت، بازگشت و `context_for`.
- `textutil.py` — ابزارِ متنِ فارسی: یکسان‌سازی، واژه‌شکنی، شمارشِ شکلک/هشتگ، نشانه‌های رسمی/محاوره‌ای.
- `tests.py` — آزمون‌های هویتِ کانال (اعتبارسنجی، نسخه‌بندی، نگهبان، اصلاح، ویزارد، الگوریتم، اتصال به برنامه و مولدها، API).
- `tests_voicech2.py` — آزمون‌های دورِ دوم (voicech2): تطبیقِ واژهٔ کامل/صرفی (جنگ ≠ جنگل)، اعمالِ سیاستِ هشتگِ هویت در کپشن و پیش‌نویسِ برنامه، بدنهٔ غیرِشیء ⇒ ۴۰۰، طرح/گزارشِ چندشدتیِ آزمونِ نود، نگهبانِ «گرهِ بی‌کار»، بررسیِ روشنی پس از rubberband و ضریبِ روشنیِ MOSS.
- `tests_fix1220.py` — آزمون‌های اصلاحِ ۱۲/۲۰: متنِ کوتاهِ بی‌ربط ⇒ «منحرف»، اصلاحِ «بازنویسی در حوزهٔ کانال» (صف ⇒ پولیش با هویت ⇒ سنجشِ دوباره)، فروشگاهِ ساختگی بی‌لاگ، لحنِ پیشنهادیِ ویزارد، لحنِ صداگذاریِ استودیوی ویدیو.
- `urls.py` — مسیرهای URLِ این اپ (به urls اصلی include می‌شود): `/api/v1/stores/<id>/channel-identity/…`.
- `views.py` — API هویتِ کانال (نسخه‌ها، ویزارد، سنجش، اصلاح، امتیازِ هم‌خوانی، الگوریتم).

### `backend/apps/channel_identity/migrations/`

- `0001_initial.py` — جدول‌های هویت، نسخه‌ها و گزارش‌های هم‌خوانی (Django؛ فقط جدولِ تازه).
- `__init__.py` — بستهٔ مهاجرت‌ها.

### `backend/apps/cms/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — بستهٔ پایتون «cms» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `admin.py` — ادمینِ CMS: نوشتنِ مقاله با یک فرم به‌جای کامیتِ git و دیپلوی.
- `apps.py` — پیکربندیِ AppConfig این اپ در Django (اپ «cms»).
- `forms.py` — فرم‌های ادمینِ CMS (یک اصلاحِ مهم برای فیلدهای مقاله).
- `models.py` — مدل‌های CMS: مقاله، دسته، تنظیماتِ سایت، پرسش‌های متداول، نمونه‌کار، SEO و شواهدِ اعتماد (در ادمین نوشته می‌شوند).
- `revalidate.py` — اطلاع‌دادن به سایتِ عمومی که چیزی که نشان می‌دهد عوض شده (revalidate).
- `signals.py` — signalها: ذخیرهٔ کدام مدل کدام بخشِ سایتِ عمومی را کهنه می‌کند.
- `tests.py` — آزمون‌ها: «tests» — Articles written in the admin instead of in a git commit.
- `tests_export.py` — آزمون‌ها: «export» — Keeping the Markdown fallback honest. §2 (website)
- `tests_revalidate.py` — آزمون‌ها: «revalidate» — Saving something the public site shows must tell the public site.
- `tests_site.py` — آزمون‌ها: «site» — The public site's content, once it stopped being a TypeScript constant.
- `urls.py` — مسیرهای URLِ این اپ (به urls اصلی include می‌شود) (اپ «cms»). استفاده‌کننده‌ها: config/urls.py.
- `views.py` — APIِ خواندنیِ محتوای سایتِ عمومی (بدونِ احراز هویت و مناسبِ کش).

### `backend/apps/cms/management/`

- `__init__.py` — بستهٔ پایتون «management» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).

### `backend/apps/cms/management/commands/`

- `__init__.py` — بستهٔ پایتون «commands» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `export_articles.py` — دستورِ خروجیِ مقاله‌ها از دیتابیس به فایل‌های Markdown تا نسخهٔ پشتیبانِ واقعی داشته باشیم.
- `import_articles.py` — دستورِ یک‌باره: مقاله‌های Markdown را به دیتابیس منتقل می‌کند.
- `seed_site_content.py` — دستورِ یک‌باره: محتوای سایتِ عمومی را در دیتابیس می‌ریزد.
- `stitch_showcase.py` — دستور: بخش‌های پنج‌ثانیه‌ایِ یک نمونه‌کار را به یک ویدئو می‌چسباند.

### `backend/apps/cms/migrations/`

- `migrations/` — 5 فایلِ مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).

### `backend/apps/code_generation/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — بستهٔ پایتونیِ «code_generation»؛ جز علامتِ بسته بودن چیزِ دیگری در این فایل نیست.
- `apps.py` — پیکربندیِ اپِ Django «code_generation»: نام، برچسب و (در صورتِ وجود) کارهای هنگامِ بالا آمدنِ اپ.
- `envs.py` — محیطِ پایتونِ جدا برای هر پروژه (idea.md §۸: «نصبِ وابستگی‌ها در محیطِ ایزوله»).
- `generator.py` — ساختِ پروژهٔ جنگو از روی تعریفِ استودیو.
- `models.py` — بی‌مدل؛ فقط موتورِ تولید است (فایل برای قراردادِ جنگو نگه داشته شده).
- `page_meta.py` — عنوان، توضیح، کارتِ اشتراک و نشانِ زبانهٔ صفحه‌های سایتِ ساخته‌شده؛ همه از متن و عکسِ خودِ صفحه.
- `tests_page_meta.py` — آزمونِ سربرگِ صفحه‌ها (page_meta.py).
- `preview_runner.py` — پیش‌نمایشِ زنده: پروژهٔ تولیدشده را روی یک پورتِ جدا اجرا می‌کند.
- `services.py` — کارهای سطحِ بالا روی پروژه: ساختِ قالبِ استاندارد، تولید، وارسی، نسخه، خروجی.
- `tpl.py` — متن‌های ثابتِ پروژهٔ تولیدشده: قالب‌ها، CSS، اپِ سبد، README.
- `vcs.py` — نسخه‌بندی با Git (idea.md §۹): هر «تولیدِ کد» یک commit در پوشهٔ همان پروژه.

### `backend/apps/code_generation/migrations/`

- `migrations/` — 0 فایلِ مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).

### `backend/apps/common/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — اپِ «common»: ابزارهای مشترکِ همهٔ اپ‌ها — مدلِ پایهٔ زمان‌دار، تبدیلِ ارقام/پول فارسی، متنِ فارسی (fatext)، خطای فارسیِ API، رندرِ JSON، نسخهٔ نرم‌افزار و ساختِ slug.
- `bidi.py` — جهتِ نوشتنِ کد و عدد داخلِ متنِ فارسی: `isolate_ltr` (هر قطعهٔ `3552000-83532-0001`، `75 mm`، `wa.me/…` و — ۱۲/۱۳ — رقمِ فارسی/عربی: تلفنِ «۰۹۱۹ ۹۱۲ ۲۵۱۷»، «۱ ۱/۲»، «۶٫۳ bar»، «۲۰ × ۳۰» را چپ‌به‌راست و جدا می‌کند: LRI…PDI، یا LRM برای PowerPoint؛ عددِ تک و بازهٔ دوبخشیِ کوتاه عمداً نه)، `content_dir` (جهتِ صریحِ خانهٔ جدول)، `split_words`، `ltr_runs`، `has_rtl`، `has_rtl_letter`، `strip_marks`؛ از `photoedit/textlayer._shape`، `services/imaging/text_overlay.shape_rtl`، `thumbs/typo._shape`، `design_studio` (typeset، pdf، pptx، render_svg، catalog_pages) صدا زده می‌شود.
- `api_errors.py` — خطاهای API به فارسی: `exception_handler` (در REST_FRAMEWORK["EXCEPTION_HANDLER"] ثبت شده) متنِ انگلیسیِ ۴۰۴ را فارسی می‌کند؛ `api_not_found` پاسخِ ۴۰۴ِ JSON برای هر نشانیِ ناشناختهٔ `api/…` است (آخرین مسیرِ config/urls.py).؛ تورِ ایمنیِ سراسری: عددِ صحیحِ بیش‌ازحد بزرگ در ورودی (`OverflowError` ِ SQL) ⇒ ۴۰۰ فارسیِ `number_too_big`، نه ۵۰۰.
- `fatext.py` — ابزارهای متنِ فارسی: `en_digits`/`fa_digits` (تبدیلِ ارقام)، `fa_datetime` (تاریخ شمسی)، `normalize` (یکدست‌سازیِ نویسه‌ها)، `contains_phrase` (جست‌وجوی عبارت، با گزینهٔ نادیده‌گرفتنِ نفی).
- `models.py` — مدلِ پایهٔ مشترکِ اپ‌ها: `TimeStampedModel` (فیلدهای `created_at` و `updated_at`).
- `numbers.py` — تبدیلِ عددهای فارسی/عربی به عددِ قابل‌خواندن برای کد (`normalize_number_text`، `parse_decimal`) و نمایشِ عدد/پول به فارسی (`fa_digits`، `fa_money`).
- `staff_notify.py` — خبر دادن به کارکنان: اعلانِ داخلِ پنل و ایمیل (اگر تنظیم شده باشد).
- `renderers.py` — رندرِ JSON که هرگز بدنهٔ خالی نمی‌دهد: `NullableJSONRenderer` مقدارِ `None` را به `null` تبدیل می‌کند (در REST_FRAMEWORK["DEFAULT_RENDERER_CLASSES"] ثبت شده).
- `resume_range.py` — ادامهٔ دانلود از وسط پشتِ nginx ِ کَش‌دار (`ResumeRangeMiddleware`، سرآیندِ `X-Resume-Range`)؛ همتای یک‌به‌یکِ `instai/core/resume_range.py`.
- `pieces.py` — فایلی که تکه‌تکه می‌رسد: اندازه‌گیری و نوشتن زیرِ یک قفل، تا تکهٔ تکراری یک بار نوشته شود؛ همتای یک‌به‌یکِ `instai/core/pieces.py`.
- `tests_bidi.py` — آزمونِ `bidi.isolate_ltr` (قاعده‌ها، تکرارپذیری، حالتِ LRM) و رندرِ واقعیِ Pillow/raqm: کدِ `1111-2222-3333` در متنِ فارسی به همان ترتیب کشیده می‌شود؛ (۱۲/۱۳) تلفن و کسرِ رقمِ فارسی، واحد، «×»، «+98»، رقمِ عربی، استثناها، `content_dir`/`split_words`، رندرِ واقعیِ ترتیبِ گروه‌های تلفن و نقطه‌های شکل‌دهیِ پوستر/تامبنیل/لایهٔ متنِ PDF.
- `tests_api_errors.py` — آزمون‌های «common» — موضوع: api errors (۶ آزمون در ۳ کلاس)؛ کلاسِ `IntOverflowTests`: عددِ صحیحِ بزرگ در `/jobs/?store=` و `store_id` ِ site-import ⇒ ۴۰۰/۴۰۴ نه ۵۰۰ (سرریز).
- `tests_autopush_mirror.py` — آزمونِ «ساخت‌های سایت و پنل در آینهٔ عمومی نمی‌مانند»: `git-autopush.sh` را روی ریشه/آینه/راه‌دورِ ساختگی اجرا می‌کند (زبالهٔ `.next.prev-*`، `.next.failed-*`، `dist.*` از آینه می‌رود و به راه‌دور نمی‌رود، کدِ واقعی می‌ماند، اجرای دوم بی‌تغییر است) و می‌بیند مسیرِ `/favicon.ico` پویا (force-dynamic) است (۵ آزمون در ۲ کلاس).
- `tests_css_names.py` — دو صفحهٔ پنل نباید یک نامِ سبک (class) را با دو معنی داشته باشند.
- `tests_fatext.py` — آزمون‌های «common» — موضوع: fatext (10 آزمون در 3 کلاس).
- `tests_ops.py` — آزمونِ «عملیاتِ سرور» (ممیزیِ ۱۴۰۵/۰۸/۲۳، دستهٔ nm_ops): پوشهٔ موقتِ آزمون‌ها، اسکریپت‌های deploy/nm/ops، لاگ، و ۴۰۴ ِ JSON.
- `tests_post_r6_cleanup.py` — آزمونِ `deploy/nm/post-r6-cleanup.sh` روی ریشهٔ موقت: اصلاحِ املای «آباوان»، حذفِ دقیقِ `dist.prev-abaone*` فقط با پنلِ سالم و پرهیز از بقیهٔ `dist.prev-*`.
- `tests_stamp_commit.py` — آزمونِ `bump-version.sh --stamp-commit` و رفتارِ `git-autopush.sh`: بعد از push، هشِ HEAD فقط در commit ِ build.json ِ سرور می‌نشیند (نسخه و تاریخ دست‌نخورده) و نسخهٔ آینه commit ِ خالی دارد؛ هشِ کوتاه/غیرِ هگز و build.json ِ نسخهٔ دیگر بی‌اثر است.
- `tests_versioning.py` — آزمونِ نسخه: خواندنِ فایل‌ها، تحمل‌پذیریِ تجزیه‌گر، دو اندپوینتِ عمومی و bump-version.sh.
- `utils.py` — ابزارهای کوچکِ مشترک: `unique_slug` (slugِ یکتا با پشتیبانی از فارسی) و `with_tag` (فیلترِ رکوردهایی که فهرستِ JSONِ `tags`شان فلان برچسب را دارد، سازگار با SQLite و PostgreSQL).
- `version_urls.py` — مسیرهای نسخه — در config/urls.py زیرِ `api/v1/` سوار می‌شوند.
- `version_views.py` — دو ویوی عمومیِ سبک: `VersionView` (نسخهٔ ساخت) و `ChangelogView` («چه چیزی تازه است»).
- `versioning.py` — خواندنِ نسخهٔ نرم‌افزار از فایل‌های `VERSION`، `build.json` و `CHANGELOG-fa.md` در ریشهٔ پروژه (با کشِ بر پایهٔ تغییرِ فایل).

### `backend/apps/compute/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — بستهٔ پایتونیِ «compute»؛ جز علامتِ بسته بودن چیزِ دیگری در این فایل نیست.
- `admin.py` — ثبتِ مدل‌های گره/کار/لاگ/تنظیمات/آزمون‌ها در ادمینِ جنگو.
- `api.py` — پروتکلِ گره‌های پردازش (همه با سرآیندِ Authorization: Node <token>) + API ِ کارکنان.
- `apps.py` — پیکربندیِ اپ + سیگنالِ pre_save که job_ref را برای کارهای گره می‌گذارد.
- `auto_models.py` — «دانلودِ خودکارِ مدل‌ها»: مدل‌هایی که قابلیتِ روشنِ پنل لازم دارد خودشان روی سرورِ پردازش می‌آیند.
- `autopilot.py` — خودکارها (۱۴۰۵/۰۸/۲۱): شب می‌روم خانه و سرورِ پردازش را روشن می‌کنم؛ همه‌چیز خودش انجام شود.
- `bench_models.py` — جدولِ «آزمونِ مدلِ صدا» روی یک گره: هزینهٔ یک کارِ کوتاهِ استاندارد (تاریخچه، تازه‌ترین اول).
- `bootstrap_fa.py` — متنِ فارسیِ «نصبِ خودکارِ نیازمندی‌ها» برای پنل (۱۴۰۵/۰۸/۲۳).
- `commands.py` — «دستورها» ِ سرورِ پردازش از پنل (۱۴۰۵/۰۸/۱۹).
- `dbretry.py` — SQLite «database is locked» یک خطای واقعی نیست؛ فقط یعنی همین لحظه یک نویسندهٔ دیگر کارش را تمام نکرده.
- `deferred.py` — درخواست‌های هوش مصنوعی که «در صفِ سرورِ پردازش» می‌مانند و خودشان اجرا می‌شوند (۱۴۰۵/۰۸/۲۸).
- `digits.py` — رقم‌های فارسی در «متنِ دیده‌شده» (۱۴۰۵/۰۹/۱۶): `prose_digits` عددهای سادهٔ داخلِ جملهٔ فارسی (عدد، اعشار، ساعت) را فارسی می‌کند و کد، نسخه، نشانی و نامِ مدل را نگه می‌دارد؛ `prose_tree` همین را روی کلیدهای متنیِ یک ساختارِ تودرتو می‌زند (خروجیِ `tonight.build` و کارهای مالک).
- `heal.py` — «خودترمیمی» پس از روشن شدنِ سرورِ پردازش (۱۴۰۵/۰۸/۲۸) — کارهایی که کاربر یک بار خواسته بود ولی چیزی دوباره راهشان نمی‌اندازد.
- `matting.py` — جداسازیِ پس‌زمینهٔ عکس روی سرورِ پردازش — سه مدل (u2netp، isnet، birefnet-lite) که **فقط روی گره** اجرا می‌شوند.
- `model_packages.py` — «مدل‌های سرورِ پردازش»: همهٔ بسته‌های دانلودیِ گره در یک فهرست — نه فقط Ollama.
- `models.py` — سرورهای پردازش (compute nodes) و کارهایی که به آن‌ها سپرده می‌شود.
- `models_platform.py` — مدل‌های «پلتفرمِ گره» (۱۴۰۵/۰۸/۲۱): آزمونِ خودکار، به‌روزرسانیِ خودکار و زمان‌بندیِ عادلانهٔ صف.
- `models_rules.py` — مدلِ «قاعدهٔ زمانیِ پردازش» (ProcessingRule): کارهای سنگینِ هر دسته (دانلود، رندر، متنِ هوشمند، صدا، ویدیو) کِی اجرا شوند؛ هر فروشگاه یا پیش‌فرضِ سراسری.
- `models_report.py` — «گزارشِ سرورهای پردازش»: دو جدولِ سبک که از روی heartbeat ِ گره‌ها پر می‌شوند.
- `ops_status.py` — «آخرین بکاپ» و «آزمون‌های شبانهٔ سایت» برای پنل — فقط خواندنِ فایل‌هایی که اسکریپت‌های سرور می‌نویسند.
- `owner_steps.py` — «کارهایی که فقط خودِ مالک می‌تواند بکند» — در پنل (ابزارها ⇒ سرورهای پردازش ⇒ آزمونِ خودکار) روشن و زنده، نه فقط در یک فایل. (۱۴۰۵/۰۹/۱۶: گامِ «سرورِ پردازش» همهٔ سرورهای فعال را می‌سنجد؛ کارهای مخصوصِ یک نصب از `NM_DATA_DIR/owner-steps-extra.json` می‌آید، نه از کد؛ رقمِ فارسی.)
- `park.py` — «پارک»: کارِ کاربر که به سرورِ پردازش نیاز دارد و سرور خاموش است، شکست نمی‌خورد؛ در صف می‌ماند.
- `queue.py` — نمای «صفِ پردازش»: فهرستِ کارها با وضعیتِ فارسی، جایگاه در صف، چرایِ انتظار، لغو و تلاشِ دوباره؛ هر نوعِ کار (حتی ناشناخته) برچسبِ فارسی دارد (`kind_label`، `KIND_LABEL_DEFAULT`).
- `readiness.py` — «آمادگیِ صبحِ مالک» — فقط‌خواندنی، بی‌دست‌زدن به گره (۱۴۰۵/۰۸/۲۳).
- `rules.py` — «برنامهٔ زمانیِ پردازش» (۱۴۰۵/۰۹/۱۵): ارزیابیِ قاعده‌ها (همین الان، امشب، فردا شب، تاریخ، هر شب، فقط وقتی بیکار، فقط دستی)، نگهبانِ `claim()`، «الان اجرا کن»، بلوکِ دانلودِ عامل و گزارشِ صفحه. (۱۴۰۵/۰۹/۱۶: درست بعد از نیمه‌شب «فردا شب» دیگر «از امروز ۲۳:۰۰» نمی‌گوید.)
- `report.py` — «گزارشِ سرورهای پردازش» — نوشتن و نگه‌داریِ آمار + چند تابعِ خالصِ محاسبه (نماها در views_report.py).
- `retention.py` — نگه‌داریِ فایل‌های کارها (۱۴۰۵/۰۸/۲۴): پوشهٔ هر کارِ تمام‌شده برای همیشه نمی‌ماند.
- `sched.py` — نوبت‌دهیِ عادلانهٔ صف (۱۴۰۵/۰۸/۲۱): کارِ کوتاه پشتِ کارِ بلند گرسنه نمی‌ماند.
- `schedule.py` — زمان‌بندیِ دانلودها: «همین الان»، «در ساعتِ ۰۳:۳۰» یا «در بازهٔ شبانه»؛ «طبقِ تنظیم» از قاعدهٔ دانلودِ rules.py می‌آید (پیش‌فرض: فقط دستی). همه به وقتِ تهران.
- `services.py` — منطقِ صفِ پردازش: ثبتِ کار، انتظار برای نتیجه، گرفتنِ کار توسطِ گره، خروجی و پایان.
- `tasks.py` — تسک‌های Celeryِ compute: maintenance (هر دقیقه؛ صف، پارک، خودکارها، گزارش، نگه‌داری) و run_deferred.
- `tests.py` — صفِ سرورهای پردازش: گرفتنِ اتمیِ کار، تکرارنشدنِ کارِ یکسان، برگشتِ کارِ گرهٔ خاموش، پروتکلِ HTTP.
- `tests_audit_queue.py` — ممیزیِ کیفیتِ صفِ پردازش (۱۴۰۵/۰۸/۲۴): آزمونِ خودکار هرگز جلوتر از کارِ مالک نیست، کارِ بی‌صاحبِ فراموش‌شده …
- `tests_bootstrap_fa.py` — آزمونِ متنِ فارسیِ گزارشِ نصبِ گره در پنل (bootstrap_fa.py).
- `tests_catalog.py` — فهرستِ آزمون‌های پذیرشِ سرورِ پردازش (۱۴۰۵/۰۸/۲۳): هر ویژگی یک آزمون دارد، هر آزمون کاری می‌فرستد که عاملِ …
- `tests_chagher_audio.py` — آزمونِ مجازیِ «صداهای چغر» در خودآزمونِ سرورِ پردازش (selftests/chagher_audio.py).
- `tests_chagher_content.py` — «هر محصولِ چغر تحلیل دارد یا تحلیلش در صف است» در خودآزمونِ چغر (selftests/chagher_content.py).
- `tests_commands.py` — «دستورها» ِ سرورِ پردازش از پنل (۱۴۰۵/۰۸/۱۹): پنل ⇐ heartbeat ⇐ عامل ⇐ گزارش.
- `tests_dbretry.py` — SQLite «database is locked» در صفِ پردازش: تکرار، ساختِ کاملِ کار، و اینکه قفل هرگز کاری را ناموفق نمی‌کند.
- `tests_deferred.py` — «در صفِ سرورِ پردازش» (deferred.py) + ترتیبِ مسیر (اول گره، بعد متیس) + ممیزیِ ایستا: هیچ ویژگی …
- `tests_routes.py` — آزمونِ صفِ کارها: هر کاری که منتظرِ سیستمِ پردازش می‌ماند باید در صفِ `ai` باشد، نه صفِ عمومی.
- `tests_deferred_e.py` — دورِ «تعمیر امشب» (۱۴۰۵/۰۸/۲۸): «در صفِ سرورِ پردازش» برای فروشگاهِ «فقط لوکال» (چغر) هم کار …
- `tests_digits.py` — آزمونِ `digits.py`: عدد/اعشار/ساعت فارسی می‌شود؛ نسخه، IP، نشانی، مدل و کد دست‌نخورده؛ `prose_tree` فقط کلیدهای متنی را می‌زند. (sweep4) نشانیِ نمونه از RFC 5737 (`192.0.2.x`، `198.51.100.x`) و نگهبانِ `PublicFilesHaveNoOfficeAddressTests`: هیچ فایلِ متنیِ عمومیِ مخزن نشانیِ واقعیِ شبکهٔ داخلی (هر 192.168.x.y جز مثال‌های کتابیِ 192.168.0.x/1.x) ندارد؛ قاعده‌ای است، نه فهرستِ نشانی‌های دفتر.
- `tests_e2e_node.py` — «صبحِ مالک» با عاملِ واقعی — آزمونِ سرتاسریِ اختیاری (۱۴۰۵/۰۸/۲۳).
- `tests_gaps_goal.py` — هدفِ کلی («با روشن‌کردنِ سرورِ پردازش همه‌چیز خودکار نصب، اجرا و آزموده شود»): آزمونِ خودکار با روشن‌شدنِ گره …
- `tests_job_detail.py` — ۱۴۰۵/۰۸/۲۱ — پس از شبِ ۰۸/۲۰: هر لغو علتش را می‌گوید، کار با شناسه‌اش پیدا می‌شود، خروجی و ورودیِ هر کار در …
- `tests_matting.py` — photo.matting از سمتِ سایت: توانایی و ردیفِ کار، نگه‌داشتنِ کار تا نصب شدنِ مدل، وضعیت، دانلودِ …
- `tests_model_catalog.py` — «دانلودِ مدل‌ها»: کاتالوگِ ComfyUI / Hugging Face (processing/downloads/*.json) + مدل‌های سرورِ پردازش + …
- `tests_morning.py` — «صبحِ مالک» روی مرزِ سایت (۱۴۰۵/۰۸/۲۳): گره با عاملِ 2.10 روشن می‌شود ⇒ سایت خودش به‌روزرسانی می‌فرستد و تا …
- `tests_node_chain.py` — زنجیرهٔ «گره را روشن می‌کنم و همه‌چیز خودش بالا می‌آید» — سنجشِ سازگاریِ کدِ گره (processing/) با سایت، …
- `tests_ops_status.py` — «آخرین بکاپ» و «آزمون‌های شبانهٔ سایت» در پنل: ops_status.py + GET /api/v1/compute/ops/ (فقط کارکنان).
- `tests_platform.py` — پلتفرمِ گره (۱۴۰۵/۰۸/۲۱): نوبت‌دهیِ عادلانه، راهروی سبک، نوعِ پشتیبانی‌شده، نصبِ خودکار، به‌روزرسانیِ خودکار، …
- `tests_queue.py` — صفِ ماندگار: کارِ گرهٔ خاموش منتظر می‌ماند، با وصل شدنِ گره اجرا می‌شود، قطعِ گره تلاش نمی‌خورد، فقط خطای …
- `tests_readiness.py` — گزارشِ «آمادگیِ صبحِ مالک» (readiness.py، node_readiness، /api/v1/compute/readiness/) — فقط‌خواندنی و درست.
- `tests_rules.py` — «برنامهٔ زمانیِ پردازش»: ارزیابیِ خالصِ حالت‌ها، قاعدهٔ مؤثر، نگهبانِ claim، API (فقط کارکنان)، تنظیمِ قدیمیِ دانلود، بلوکِ عامل.
- `tests_remote_split.py` — جدا شدنِ «ریموتِ کامپیوتر» از NMarketing (۱۴۰۵/۰۸/۲۶).
- `tests_report.py` — «گزارشِ سرورهای پردازش»: نوبت‌های اتصال، نمونه‌های منابع، نگه‌داری (فشرده‌سازی/پاکسازی)، آمارِ کارها، توضیحِ …
- `tests_retention.py` — نگه‌داریِ فایل‌های کارها (retention.py) + سقفِ آپلودِ تکه‌ای (transfer.py): ورودی/بسته/خروجیِ کارِ تمام‌شده …
- `tests_retry.py` — «پردازشِ دوباره» در صفِ پردازش + «مدل‌های سرورِ پردازش» (همهٔ بسته‌های دانلودی).
- `tests_schedule.py` — زمان‌بندیِ دانلودها (۱۴۰۵/۰۸): parser ِ `when`، دانلودِ مدلِ هوش مصنوعی و مدل‌های صدا با زمان، رعایتِ زمان در …
- `tests_selftest_autoedit.py` — آزمونِ ورودی‌های «ویرایشِ خودکار» در آزمونِ پذیرشِ گره (selftests/autoedit.py و بلوکِ autoedit_matte).
- `tests_selftest_instai.py` — آزمونِ ورودیِ «InstAI روی این رایانه» در آزمونِ پذیرشِ گره (selftests/instai.py): ثبت‌شده، اختیاری و مجازی.
- `tests_selftest_language.py` — آزمونِ مسیرِ «زبانِ گفتار» در آزمونِ پذیرشِ گره (بازبینیِ ۱۱/۱۳): نمونهٔ فارسیِ Piper و تشخیصِ خودکارِ زبان.
- `tests_tonight.py` — «پیشرفتِ روشن‌شدنِ سرورِ پردازش» (tonight.py + views_tonight.py؛ نامِ فایل تاریخی است) و خودترمیمی (heal.py).
- `tests_two_pcs.py` — دو سیستمِ پردازش و قطعِ برق: تقسیمِ کار، برداشتنِ کارِ نیمه‌تمام توسطِ سیستمِ روشن، ماندنِ کارها در صف وقتی همه خاموش‌اند.
- `tests_transfer.py` — آزمونِ انتقالِ فایل‌های بزرگِ کارهای گره (transfer.py): دانلودِ بازه‌ای، ازسرگیری و آپلودِ تکه‌ای.
- `tests_update.py` — به‌روزرسانیِ کدِ گره از خودِ سایت: ساختِ بسته (بی مدل/venv/node.json)، فهرست و زیپ با توکنِ گره، دسترسی، …
- `tests_voice_models.py` — «سرورهای پردازش › مدل‌های صدا»: the switches (and what falls back when a model is off), jobs that wait while …
- `tonight.py` — «پیشرفتِ روشن‌شدنِ سرورِ پردازش» (۱۴۰۵/۰۸/۲۸؛ از ۱۴۰۵/۰۹/۱۵ بخشی از «برنامهٔ زمانیِ پردازش») — گزارشِ زنده: چه می‌شود، الان کجاییم، چه چیزی قرمز است. هر سرورِ پردازشی (یکی، چند تا یا هیچ). (۱۴۰۵/۰۹/۱۶: همهٔ سرورهای فعال در `nodes` با روشن/خاموش و آخرین دیدن؛ `?node=` گرهٔ نمایش‌داده‌شده؛ سرورِ خاموش وقتی دیگری روشن است «آماده‌باش» است و کارها را منتظر نگه نمی‌دارد؛ چک‌لیست بی‌نامِ مدل و نسخهٔ ثابت؛ رقمِ فارسی.)
- `transfer.py` — انتقالِ فایل‌های بزرگ برای کارهای گره (رندرِ نهایی): دانلودِ ازسرگیرِ ورودی‌ها و آپلودِ ازسرگیرِ خروجی.
- `packing.py` — باز کردنِ عکسِ کوچک‌شدهٔ خطِ کند و شناختنِ فایلِ تکراری؛ همتای یک‌به‌یکِ `processing/packing.py` و `instai/remote/packing.py`.
- `updates.py` — بستهٔ کدِ «سرورِ پردازش» که گره‌ها خودشان را با آن به‌روز می‌کنند (update.py / Update.bat روی کامپیوترِ گرافیکی).
- `urls.py` — نشانی‌های «سرورهای پردازش» — mounted at /api/v1/compute/ (config/urls.py).
- `views_commands.py` — «دستورها» ِ سرورِ پردازش (۱۴۰۵/۰۸/۱۹) — منطق در commands.py.
- `views_matting.py` — «جداسازیِ پس‌زمینه» برای کارکنان: وضعیتِ سه مدل روی گره‌ها، دانلود (با زمان‌بندی) و تست. ادیتورِ عکس از خودِ ماژولِ `apps.compute.matting` استفاده می‌کند؛
- `views_models.py` — GET /api/v1/compute/models/ — «مدل‌های سرورِ پردازش»: همهٔ بسته‌های دانلودیِ هر گره با وضعیتِ نصب (apps.compute.model_packages) و مدل‌های Ollama کنارشان؛
- `views_ollama.py` — Ollama روی سرورِ پردازش: فهرستِ مجازِ دانلودِ مدل (۱۴۰۵/۰۸/۱۲).
- `views_ops.py` — «عملیاتِ سرور» برای پنل (فقط کارکنان): آخرین بکاپ + آزمون‌های شبانهٔ سایت. GET /api/v1/compute/ops/
- `views_platform.py` — «آزمونِ خودکارِ سرورِ پردازش» و خودکارهای گره (۱۴۰۵/۰۸/۲۱) — فقط کارکنان.
- `views_readiness.py` — GET /api/v1/compute/readiness/ — «اگر همین حالا گره را روشن کنند چه می‌شود؟» (کارکنان؛ فقط‌خواندنی). نگاه کنید به readiness.py.
- `views_report.py` — «گزارشِ سرورهای پردازش» (فقط کارکنان):
- `views_retry.py` — «پردازشِ دوباره» در «صفِ پردازش» (فقط کارکنان).
- `views_rules.py` — API ِ «برنامهٔ زمانیِ پردازش» (فقط کارکنان): گزارش، ذخیره/برداشتنِ قاعده، پیش‌نمایش و «الان اجرا کن»؛ /api/v1/compute/schedule/….
- `views_tonight.py` — پیشرفتِ روشن‌شدنِ سرورِ پردازش (`/compute/startup/`؛ نامِ قدیمیِ `/compute/tonight/` هم می‌ماند) + «درخواست‌های هوش مصنوعیِ صف‌دار». (مسیرِ اصلی `/compute/startup/`؛ `/compute/tonight/` نامِ قدیمیِ همان است.)
- `views_update.py` — به‌روزرسانیِ کدِ سرورهای پردازش از خودِ سایت (بی git و بی GitHub) — توضیح در updates.py.
- `views_voice.py` — «سرورهای پردازش › مدل‌های صدا» (کارکنان): کلیدِ روشن/خاموش، تست، وضعیت و دانلودِ هر مدل روی هر گره.
- `voice_models.py` — «مدل‌های صدا» روی یک گرهٔ پردازش: روشن/خاموشِ هر مدل، تست، نصب‌شده/در حالِ دانلود/نیست، و دانلود.
- `install_wait.py` — «چرا کارِ صف منتظر است وقتی نصبِ خودکارِ چیزی روی سرورِ پردازش تمام نشده» (sweep4): از `caps.bootstrap.blocked_kinds` و `caps.motion` گره جمله‌ای فارسی می‌سازد (نصبِ Blender ناموفق/در حالِ نصب، آزمونِ رندرِ موشن، با علتِ فارسی مثل «ارتباطِ سرورِ پردازش با اینترنت قطع شد»)؛ `queue._wait_reason` از آن استفاده می‌کند؛ فقط متن می‌سازد و چیزی را عوض نمی‌کند. (nmpolish) `status_fa(kind)`: یک جملهٔ فارسیِ یکسان برای صفحهٔ کارِ سه‌بعدی و صفِ پردازش؛ `detail_fa`: پیشرفتِ دانلودِ گره به فارسی.
- `tests_install_wait.py` — آزمونِ `install_wait` و فرمانِ `compute_unblock_waiting`: جمله‌های نصبِ ناموفق/در حالِ نصب/منتظر، علتِ فارسی، گرهِ خاموش با «آخرین گزارش»، موشن، تلاشِ دوبارهٔ کارهای باگِ کیفیتِ jpeg (رندرِ «استودیوی موشن» با دکمهٔ «دوباره» ِ همان صفحه، بقیه با «پردازشِ دوباره» ِ صف)، خطِ «بستهٔ رندرِ موشن کهنه است؟»، دستورِ bootstrap به گرهٔ روشن، و برچسبِ برندِ آزمون‌های خودکار از «بستهٔ برند».

### `backend/apps/compute/management/`

- `__init__.py` — بستهٔ پایتونیِ «management»؛ جز علامتِ بسته بودن چیزِ دیگری در این فایل نیست.

### `backend/apps/compute/management/commands/`

- `__init__.py` — بستهٔ پایتونیِ «commands»؛ جز علامتِ بسته بودن چیزِ دیگری در این فایل نیست.
- `node_readiness.py` — گزارشِ «آمادگیِ صبحِ مالک» برای گره‌ها (فقط‌خواندنی)؛ گزینه‌ها: --node NAME، --json.
- `compute_unblock_waiting.py` — فرمانِ مدیریتی (sweep4): علتِ انتظارِ کارهای `motion.render` / `up3d.render` را گزارش می‌دهد، می‌گوید بستهٔ رندرِ موشنِ منتشرشده برای گره با `render.mjs` ِ فعلی یکی است یا `motion_build --only pack` لازم است، کارهای ناموفقِ باگِ «You can only pass the `quality` option…» را با راهِ تلاشِ دوبارهٔ خودِ NM به صف برمی‌گرداند (رندرِ استودیوی موشن: همان کارِ دکمهٔ «دوباره»؛ بقیه: `queue.retry_ex`) و به گره‌های روشنِ دارای مانع دستورِ «تلاش دوباره برای نصب» می‌فرستد (`--dry-run` فقط گزارش).

### `backend/apps/compute/migrations/`

- `migrations/` — 11 فایلِ (آخری: `0011_reset_workaround_window` — بازنشانیِ بازهٔ میان‌بُرِ ۰۴:۰۰-۰۴:۰۱ به بازهٔ شبانهٔ عادیِ ۰۲:۰۰-۰۷:۰۰؛ پیش‌تر: `0010_processing_rules` — جدولِ قاعده‌های زمانی، «فقط دستی» برای دانلود) مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).

### `backend/apps/compute/selftests/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — نشانگرِ بستهٔ پایتون (معمولاً خالی).
- `asr.py` — آزمونِ تشخیصِ گفتار: صدای Piper (آزمونِ tts_piper) به Vosk و به faster-whisper روی کارت داده می‌شود و متن با …
- `audiofx.py` — آزمونِ صدای محیط (MOSS-SoundEffect) و موسیقی (ACE-Step) — اختیاری؛ موسیقی فقط در «آزمونِ عمیق».
- `autoedit.py` — آزمونِ خودکارِ «تدوینِ خودکارِ حرفه‌ای» روی سرورِ پردازش (دو آزمون؛
- `bootstrap.py` — آزمونِ «همه‌چیزِ لازم خودکار نصب شد؟» — فهرستِ نیازمندی‌های هر ویژگی (requirements.d) روی گره: آماده / در …
- `brandchar.py` — آزمونِ «شخصیتِ برند» — قراردادِ `docs/selftests/brandchar.md`.
- `chagher_audio.py` — آزمونِ «صداهای چغر خودشان ساخته می‌شوند؟» — پیوندِ قراردادِ `docs/selftests/chagher-content.md`. (۱۴۰۵/۰۹/۱۶: فروشگاه‌ها را با «بستهٔ برندِ chagher» (`Store.brand_pack`) پیدا می‌کند، نه شناسهٔ ثابتِ ۳۴؛ کلیدِ آزمون برای پیوستگیِ تاریخچه همان ماند.)
- `chagher_content.py` — آزمونِ «محتوای چغر خودش رها می‌شود؟» — پیوندِ قراردادِ `docs/selftests/chagher-content.md`. (۱۴۰۵/۰۹/۱۶: همان؛ بدونِ فروشگاهِ دارای بسته «قبول: چیزی برای سنجیدن نیست».)
- `comfy.py` — آزمونِ ComfyUI: یک تصویرِ کوچکِ FLUX؛ و (فقط در «آزمونِ عمیق») یک ویدیوی کوتاهِ Wan.
- `crawl21.py` — آزمونِ «خزندهٔ 21st.dev با مرورگرِ بی‌سر» (سایت‌ساز) — کارِ واقعیِ کوچک: `crawl21.run` برای یک قطعهٔ آشنا.
- `crawler.py` — آزمونِ «مشتری‌یاب» — یک کارِ واقعیِ کوچک `crawl.selftest` روی سرورِ پردازش (قراردادِ …
- `deferred_ai.py` — آزمونِ «درخواست‌های هوش مصنوعیِ صف‌دار خودشان اجرا می‌شوند؟» — پیوندِ قراردادِ `docs/selftests/ai-queue.md`.
- `design_studio.py` — آزمونِ خودکارِ «استودیوی طراحی» (قراردادِ docs/selftests/design_studio.md).
- `docs_loader.py` — آزمون‌هایی که ویژگی‌های دیگر فقط با یک فایلِ `docs/selftests/<ویژگی>.md` اعلام کرده‌اند (بدونِ کدِ پایتون).
- `echo.py` — آزمونِ اتصال: کارِ echo از صف تا گره و برگشت (مسیرِ گرفتن، بسته، آپلود و پایان).
- `edit_render.py` — آزمونِ رندرِ نهاییِ ویرایشگرِ ویدیو (edit.render): یک گرافِ ffmpeg که خودش تصویر می‌سازد، با NVENC رمزگذاری و …
- `ffmpeg.py` — آزمونِ رمزگذاریِ سخت‌افزاری: یک ویدیوی دوثانیه‌ای با NVENC ساخته و با NVDEC خوانده می‌شود.
- `gpu.py` — آزمونِ «کارت گرافیک دیده می‌شود؟»: nvidia-smi، درایور، torch.cuda در هر محیطی که torch دارد، onnxruntime با …
- `ideabank.py` — آزمونِ خودکارِ «بانکِ ایده» (پیوندِ قراردادِ docs/selftests/ideabank.md).
- `img2code.py` — آزمونِ خودکارِ «تصویر به کد» (قراردادِ docs/selftests/img2code.md).
- `inbox_bot.py` — آزمونِ ربات پاسخ‌گوی صندوق پیام: یک پرسشِ واقعیِ مشتریِ «چغر» با مدلِ خودِ مالک روی کارت.
- `instai.py` — آزمونِ خودکارِ «InstAI روی این رایانه» — ماژولِ آمادهٔ افتادن در backend/apps/compute/selftests/.
- `looks.py` — آزمونِ «سبک تصویر › تصویرِ نمونه» — پیوندِ قراردادِ `docs/selftests/looks.md`.
- `mascot.py` — آزمونِ «ماسکوتِ برند» — قراردادِ `docs/selftests/mascot.md` (همیشه روشن؛ به گره نیاز ندارد).
- `matting.py` — آزمونِ جداسازیِ پس‌زمینهٔ عکس (u2netp / isnet / birefnet-lite با ONNX روی کارت).
- `mktplan.py` — آزمونِ «کارهای GPUِ برنامهٔ بازاریابی خودشان اجرا می‌شوند؟» — بدونِ کارِ تازه.
- `model_catalog.py` — آزمونِ «دانلودِ مدل‌ها» (کاتالوگِ ComfyUI / Hugging Face + دانلودِ خودکار) روی سرورِ پردازش.
- `motion.py` — آزمونِ «استودیوی موشن» — یک رندرِ واقعیِ ۳ ثانیه‌ای (۵۴۰×۹۶۰، سبکِ «وکتورِ تخت»، متنِ فارسی) با …
- `motion_audio.py` — آزمونِ «موشن با صدا»: یک رندرِ واقعیِ ۳ ثانیه‌ای `motion.render` که صدای آمادهٔ سایت (mix.m4a: افکت‌های …
- `motion_looks.py` — آزمونِ «سبک‌هایِ تازهٔ موشن (از InstAI)» — یک رندرِ واقعیِ ۳ ثانیه‌ای (۵۴۰×۹۶۰) با سبکِ «موزاییک و کاشی» که …
- `motion_styles.py` — آزمونِ «سبکِ تازه‌ی موشن» (سبکِ شخصیِ کاربر) — یک رندرِ واقعیِ ۳ ثانیه‌ای (۵۴۰×۹۶۰) با یک سبکِ ساختگیِ بنفشِ …
- `multiangle.py` — آزمونِ «چندزاویه» — پیوندِ قراردادِ `docs/selftests/multiangle.md` (ویژگیِ چندزاویه خودش هم آزمونِ خودکارِ …
- `net.py` — آزمونِ مقاومت در برابرِ قطعِ اینترنت: نتیجه‌های در انتظارِ ارسال (outbox) و وضعیتِ خطِ گره به سایت، و راهروی …
- `ollama.py` — آزمونِ متن و بینایی با Ollama روی کارت (مدل‌های خودِ مالک؛ هیچ مدلی عوض نمی‌شود).
- `photo_edit.py` — آزمونِ «ویرایشگرِ عکس» (photo.edit / photo.analyze روی سرویسِ عکسِ گره) — ۱۴۰۵/۰۸/۲۳.
- `product3d.py` — آزمونِ «مدل سه‌بعدی از عکس محصول»: لوله و Blender با بطریِ ساختگی (`product3d.selftest`) و ساختِ واقعی با TripoSR روی عکسِ کشیده‌شدهٔ یک بطری (`product3d.build`).
- `pron.py` — آزمونِ «تلفظِ فارسی»: چند جملهٔ ثابت با Piper (پیش و پس از لایهٔ تلفظ) روی گره گفته می‌شود، Whisper روی کارت …
- `requeue.py` — پس از قبولیِ یک آزمون، کارهای قبلاً ناموفقِ همان قابلیت — که به‌خاطرِ سرور شکست خورده بودند
- `runner.py` — اجرای آزمونِ خودکار: ساختنِ اجرا، فرستادنِ کارهای واقعیِ کوچک به گره، سنجش، گزارش، و بازگرداندنِ کارهای …
- `scope.py` — دامنهٔ اجرای آزمونِ خودکار (۱۴۰۵/۰۸/۲۴): کدام آزمون‌ها کِی، و کِی نباید جلوی کارِ مالک را بگیرند.
- `site_styles.py` — آزمونِ خودکارِ «سایت‌ساز: سبکِ طراحی + قطعه‌های آماده در حالتِ AI» (پیوندِ …
- `thumbnails.py` — آزمونِ «تامنیل‌ساز › پس‌زمینهٔ هوش مصنوعی» — پیوندِ قراردادِ `docs/selftests/thumbnails.md`.
- `trends_instagram.py` — آزمونِ خودکارِ «آباگرام» (خواننده‌ی اینستاگرام) روی سرورِ پردازش
- `tts.py` — آزمونِ گفتار: Piper (فارسیِ ساده) و MOSS (فارسیِ طبیعی روی کارت).
- `up3d.py` — آزمونِ خودکارِ رندرِ سه‌بعدی (Blender 4.5، Cycles روی کارتِ گرافیک) — کارِ `up3d.render` (عامل ۲٫۱۲).
- `update_flow.py` — آزمونِ «دستورها»: بعد از دستورِ به‌روزرسانی عامل با نسخهٔ تازه برمی‌گردد (نسخهٔ پیش و پس ثبت می‌شود).
- `brandword.py` — نامِ برند برای فهرستِ آزمون‌های خودکار از «بستهٔ برند» (`brand_packs.PACKS[کلید]["title"]`) خوانده می‌شود، نه ثابت در کد (sweep4).

### `backend/apps/content/`

- `tests_revoice.py` — آزمونِ «همین حرف با صدای دیگر»: شنیدن، درست کردنِ متن، گفتنِ جمله‌جمله و چیدن سرِ زمانِ ضبط.
- `tests_tone_studio.py` — آزمونِ «لحن و احساسِ صدا» در استودیوی صدا (payload کارِ گره، لحنِ پیش‌فرضِ فروشگاه، پردازشِ بعد از برگشتِ فایل، کلیدِ استفادهٔ دوبارهٔ Piper).
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — بستهٔ پایتونیِ «content»؛ جز علامتِ بسته بودن چیزِ دیگری در این فایل نیست.
- `admin.py` — ثبتِ مدل‌های اپِ «content» در ادمینِ جنگو (/admin/): Caption، GeneratedImage، VideoScript.
- `apps.py` — پیکربندیِ اپِ Django «content»: نام، برچسب و (در صورتِ وجود) کارهای هنگامِ بالا آمدنِ اپ.
- `caption_guard.py` — دروازهٔ کیفیتِ متنِ کپشن بر پایهٔ قواعدِ خودِ فروشگاه.
- `product_scene.py` — عکسِ تبلیغاتی با خودِ محصول: صحنهٔ خالی را مدل می‌سازد و پیکسل‌های واقعیِ محصول با سایه رویش می‌نشینند (`cutout`، `prepare`، `finish`، `render`).
- `poster_copy.py` — متن و امضای پوستر: پنج تیترِ پیشنهادی از مدل، سنجشِ هر ادعا با دادهٔ محصول (`problems`)، انتخابِ اولین تیترِ بی‌ایراد (`lines`) و لوگو/سایت/تلفنِ فروشگاه (`signature`).
- `caption_rules.py` — قواعدِ پرامپتِ کپشن که در کد هم اِعمال می‌شود.
- `editor_project.py` — رسانهٔ فضای کارِ ویدیوی «دستی»: سطلِ رسانه (چیزی که روی تایم‌لاین می‌رود) و تبدیلِ ارجاع‌ها به فایلِ واقعی.
- `hashtags.py` — هشتگ‌ها به شکلی که اینستاگرام می‌خواهد و اصلاحِ هشتگ‌های چسبیده.
- `media_cleanup.py` — بهداشتِ دیسکِ ادیتورِ ویدیو (ممیزیِ ۲۰۲۶-۱۱-۱۴): پاک‌کردنِ پس‌مانده‌های ویرایش.
- `models.py` — مدل‌های دیتابیسِ اپِ «content»: هر کلاسِ Model یک جدول است (Caption، GeneratedImage، VideoScript، VideoScene، VideoCut، VideoSegment، EditDecision، UploadedVideo، …
- `serializers.py` — سریالایزرهای DRF اپِ «content»: تبدیلِ مدل‌ها به JSON و اعتبارسنجیِ ورودیِ API (GeneratedImageSerializer، CaptionSerializer، VideoSceneSerializer، …
- `tasks.py` — تسک‌های Celeryِ دامنهٔ محتوا: کپشن، ویدیو، تصویر، صدا و انتشار.
- `tasks_audio.py` — صدای پس‌زمینهٔ ویدیوی اجتماعیِ تمام‌شده: موسیقی و فضای صوتیِ فروشگاه، زیرِ صدای گوینده.
- `tasks_director.py` — کارِ پس‌زمینهٔ «کارگردان»: تحلیل ⇒ برنامه ⇒ ساختِ نسخه‌ها ⇒ (شاید) پیش‌نمایش و نقدِ بصری.
- `tasks_editing.py` — تسک‌های Celeryِ موتورِ ویرایش (بخش‌های ۸ تا ۱۰ طرح).
- `tests.py` — آزمون‌ها
- `tests_audio_advanced.py` — آزمونِ EQ ِ پارامتریک، کمپرسورِ دقیق، تغییرِ زیر و بمی و پژواکِ صدای کلیپ: JSON ِ پروژه گیره می‌شود.
- `tests_audio_studio.py` — «صدا»: speech / effects / music generation, the shop's library, node routing, MOSS as a narrator and a scene …
- `tests_autoedit_api.py` — آزمونِ API ِ ویرایشِ خودکار: بازبینیِ مکث‌ها (پرسش و به‌خاطرسپاری)، اندازهٔ هر شبکه و اجرای پرداخت.
- `tests_autoedit_captions.py` — «زیرنویس: داخلِ تصویر / فایلِ جدا» on the real render path: the same project exported both ways, then the …
- `tests_autoedit_fixes.py` — آزمونِ دیتابیسیِ اصلاح‌های بعد از ویدیوی خودِ مالک (۱۴۰۵/۰۸/۲۳): کتابخانهٔ موسیقیِ آغازین و ...
- `tests_caption_guard.py` — آزمونِ دروازهٔ کیفیتِ کپشن: ادعاهای ممنوع، عددهای شکسته و تکرار.
- `tests_caption_quality.py` — کیفیتِ کپشن، دورِ دوم: آنچه نگهبانِ اول در فروشگاهِ ۳۴ از دست داد.
- `tests_caption_round3.py` — کیفیتِ کپشن، دورِ سوم (بازبینیِ ۱۱/۱۳): خطاهایی که خواننده فوراً می‌بیند و قاعده‌های قبلی نمی‌گرفتند.
- `tests_caption_rules.py` — آزمونِ اعمالِ قاعده‌های خودِ پرامپتِ کپشن روی پاسخِ مدل.
- `tests_product_scene.py` — آزمونِ عکس با محصولِ واقعی: برش، جاگذاری، سایه، دست‌نخوردنِ رنگِ محصول و مسیرِ جایگزین.
- `tests_poster_copy.py` — آزمونِ پوستر: ردِ ادعای بی‌سند و تیترِ «فقط نام»، پوسترِ درست با مدلِ خاموش، امضای فروشگاه، سطحِ زیرِ محصول.
- `tests_clipfx_r5.py` — Round 5 clip tools in the export: «لایهٔ تنظیم» (adjustment layer), «کلیدِ روشنایی» (luma key) and «اصلاحِ …
- `tests_collect.py` — «جمع‌کردنِ فایل‌های پروژه»: one zip with the project and every original it uses.
- `tests_director_api.py` — آزمونِ API ِ کارگردان: کاتالوگ، ابزارهای یک‌کلیکی (director/apply)، reframe ِ خودکار و نسخه‌های پروژه.
- `tests_editing.py` — آزمونِ API ِ ویرایشگر: چه کسی می‌تواند استفاده کند و «پیشنهاد» چه کاری مجاز است.
- `tests_editor_modes.py` — تدوین ویدیو — سه حالت (خودکار / نیمه‌خودکار با دستور / دستی): مسیریابیِ هوشِ مصنوعی (اول Qwen روی سرورِ …
- `tests_editor_pro_api.py` — آزمونِ API ِ فضای «حرفه‌ای»: کاتالوگ، تحلیلِ رسانه (موج، نوارِ فریم، ضرب، گفتار) و پیش‌نمایشِ بازهٔ دقیق.
- `tests_export_defaults.py` — آزمونِ خروجیِ نهایی بدونِ هیچ تنظیماتِ خروجی (که قبلاً با خطای NoneType خراب می‌شد).
- `tests_export_formats.py` — آزمونِ خروجی‌های تک‌بارهٔ ویرایشگرِ دستی: فقط بازهٔ in–out، GIF، یک فریمِ ثابت و فقط صدا.
- `tests_finishing.py` — آزمونِ بعد از بخش‌ها: گذرِ پایانی، صدای پیش‌فرض و صحنه‌های فقط‌محصول.
- `tests_incremental.py` — آزمونِ تولیدِ تدریجیِ ویدیو — ملاکِ پذیرشِ فاز ۲۰.
- `tests_media_cleanup.py` — آزمونِ بهداشتِ دیسکِ ویرایشگرِ ویدیو (ممیزیِ ۱۱/۱۴): حذفِ ویدیو آنچه مالکش بود را برمی‌دارد و ...
- `tests_music_api.py` — آزمونِ نقطه‌های پایانیِ موسیقی: چه کسی می‌تواند استفاده کند و به فروشگاه چه گفته می‌شود (§۷).
- `tests_node_render.py` — آزمونِ رندرِ نهایی روی گرهٔ پردازش، سرتاسری با گرهٔ ساختگی (نخی که کارِ گرهٔ واقعی را می‌کند).
- `tests_node_tools.py` — آزمونِ ردیابی و حذفِ پس‌زمینه از راهِ گرهٔ ساختگی — و بدونِ گره: کارهای سایت.
- `tests_node_wait.py` — آزمونِ دورِ ۵ × صفِ ماندگارِ سرورِ پردازش (apps.compute.park): ویژگی‌هایی که گره می‌خواهند منتظر می‌مانند.
- `tests_parity_render.py` — آزمونِ دورِ ۶ (برابریِ سمتِ رندر): denoise ِ ویدیو، frame blending / optical flow، interpret (deinterlace و ...).
- `tests_render_memory.py` — آزمونِ حافظهٔ رندر: ویرایشِ کارگردان (۱۵–۳۰ برش در ۱۰۸۰×۱۹۲۰) داخلِ ffmpeg حدودِ ۲٫۴ گیگ می‌گرفت و هسته می‌کشتش.
- `tests_render_replace.py` — «رندر و جایگزینی»: the in–out range of a timeline is rendered (clips' own effects only), kept as a new media …
- `tests_translate_captions.py` — آزمونِ ترجمهٔ کپشن (دورِ ۵): دسته‌بندی و ترتیب، اعتبارسنجی، کار و شکست‌های فارسی‌اش.
- `tests_upload_chunked.py` — آزمونِ آپلودِ ازسرگرفتنیِ ویدیو: تکه‌ها به ترتیب، تکهٔ تکراری، شکاف و ازسرگیری با کلید (حتی بعد از بارگذاریِ دوباره).
- `tests_voice_clone.py` — «کلونِ صدا»: consent first, every clip checked, builds and speech through the compute queue, no silent …
- `urls.py` — مسیرهای HTTP اپِ «content» (پیشوند: /api/v1/): 85 مسیر؛ هر مسیر به یک نما در views.py وصل است.
- `views.py` — نماهای HTTP/API اپِ «content» (DRF): CaptionView، VideoScriptView، ImageStudioView، VoiceGenerateView، VideoGenerateView، ProductReadinessView، VideoCutsView، …
- `views_audio.py` — «صدا»: گفتار، افکت/فضا، موسیقیِ پس‌زمینه و کتابخانهٔ صدای فروشگاه.
- `views_autoedit.py` — نقاطِ پایانیِ ویرایشِ خودکار: پرسش از مالک دربارهٔ مکث‌های مشکوک، تبدیلِ یک پروژه به اندازهٔ هر شبکه، پرداختِ نهایی برای آپلود.
- `views_caption_edit.py` — بازنویسیِ دستیِ یک کپشن.
- `views_director.py` — «کارگردان» و ابزارهای یک‌کلیکِ فضای کارِ «دستی» (موسیقی، حذفِ سکوت، بلندیِ صدا، صدای تمیز، میکس، گویندگی).
- `views_editing.py` — API ِ ادیتورِ ویدیو (بخش‌های ۸ تا ۱۰ طرح).
- `views_editor_pro.py` — فضای کارِ «دستی»، بخشِ حرفه‌ای: کاتالوگ (سبک‌ها، فونت‌ها، گذارها، قالب‌های خروجی)، تحلیلِ رسانه (شکل‌موج و ...).
- `views_editor_pro2.py` — فضای کارِ «دستی»، حرفه‌ایِ ۲: LUTِ رنگ، ردیابیِ حرکت، همگام‌سازیِ چنددوربینه، ماسکِ حذفِ پس‌زمینه، وضعیتِ رندرِ گره.
- `views_sound.py` — سمتِ فروشگاهِ صدا: گویندهٔ آن، تلفظ‌ها و صدای صحنه‌ها.
- `views_timeline.py` — API ِ فضای کارِ «دستی»: تایم‌لاین، سطلِ رسانه، پیش‌نمایشِ سبک و رندر.
- `views_upload.py` — آپلودِ تکه‌تکه و قابلِ ادامهٔ ویدیو.
- `views_voice_clone.py` — «کلونِ صدا»: گویندهٔ اختصاصیِ فروشگاه از روی خواندنِ چند جمله.

### `backend/apps/content/management/`

- `__init__.py` — بستهٔ پایتونیِ «management»؛ جز علامتِ بسته بودن چیزِ دیگری در این فایل نیست.

### `backend/apps/content/management/commands/`

- `__init__.py` — بستهٔ پایتونیِ «commands»؛ جز علامتِ بسته بودن چیزِ دیگری در این فایل نیست.
- `autoedit_selftest.py` — پذیرشِ ویرایشِ خودکار روی گرهٔ GPU (نگاه کنید به services/editing/selftest_autoedit.py).
- `director_drafts.py` — نگه‌داریِ پیش‌نویس‌های «کارگردان».
- `queue_autoedit_rerun.py` — ویرایشِ خودکارِ بهبودیافته را برای ویدیوهای تازه‌آپلودشده در صف می‌گذارد (بعد از استقرار یک بار؛ تکرارش بی‌خطر است).
- `repair_caption_copy.py` — خطاهای متنِ پیش‌نویس‌های کپشنِ هوش مصنوعیِ یک فروشگاه (چغر) را یک بار و بی‌خطر درست می‌کند.
- `seed_starter_music.py` — ترک‌های شروعِ کتابخانهٔ موسیقیِ فروشگاه را همین حالا می‌گذارد (ویرایشِ خودکار اولین بارِ نیاز هم خودش می‌گذارد).
- `sweep_editing_media.py` — پس‌ماندهٔ ویدیوهای حذف‌شده را از پوشه‌های ادیتور پاک می‌کند (کارِ روزانه هم همین را می‌کند).
- `tidy_caption_hashtags.py` — هشتگ‌های کپشن‌های ذخیره‌شده را یکدست می‌کند (با «#»، بی‌تکرار، «#pdf» فارسی)؛ `--check` فقط گزارش.

### `backend/apps/content/migrations/`

- `migrations/` — 19 فایلِ مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).

### `backend/apps/customers/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — بستهٔ پایتون «customers» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `admin.py` — تنظیمِ ادمینِ مشتری‌ها، گفتگوها (با پیام‌های درون‌خطی)، سفارش‌ها (با اقلام و رسیدها) و پیگیری‌ها.
- `agent.py` — هماهنگیِ عاملِ فروش: داده‌های واقعیِ فروشگاه را می‌گیرد، یک بار مدل (qwq) را صدا می‌زند و سپس در کد پاسخ را به واقعیت‌ها گره می‌زند (اعتبارسنجیِ شناسهٔ محصول و …). محصولِ «استعلام قیمت» (قیمتِ صفرِ منتشرنشده) به مدل با `price=null` و `price_note` می‌رسد، نه «۰ تومان» و موجودیِ صفر.
- `ai_retry.py` — وقتی هوش مصنوعی نتوانست به مشتری جواب بدهد: این را می‌گوید و هر وقت توانست جواب می‌دهد.
- `apps.py` — پیکربندیِ AppConfig این اپ در Django (اپ «customers»).
- `calls.py` — Call recording and what to do with it — صفحه ۷، the half that was held.
- `links.py` — مقصدِ هر اعلان: وقتی مالک روی آن می‌زند به کدام صفحه می‌رود.
- `models.py` — مدل‌های مشتری/گفتگو/پیام/سفارش/رسید پرداخت/تیکت پشتیبانی/اعلان؛ تابعِ notify اعلانِ درون‌برنامه می‌سازد.
- `outreach.py` — Outbound sales — صفحه ۷، minus the two parts the law does not allow yet.
- `receipts.py` — تبدیلِ عکسِ رسیده در چت به رسیدِ پرداخت.
- `serializers.py` — سریالایزرهای مشتری، گفتگو، پیام، سفارش (با اقلام) و رسید پرداخت.
- `stock.py` — موجودی: رزرو، فروخته‌شده و برگشتِ موجودی.
- `tasks.py` — کارهای پس‌زمینهٔ صندوقِ ورودی (تسک‌های Celery).
- `tests.py` — آزمون‌های «tests» (Django TestCase)؛ اجرا: manage.py test
- `tests_ai_failure.py` — آزمون‌ها: «ai failure» — The AI failing to answer a customer is a state, not a notification.
- `tests_calls.py` — Call recording — صفحه ۷، the half that was held on a legal constraint.
- `tests_inbox.py` — آزمون‌ها: «inbox» — One inbox for every channel. §9.7.
- `tests_inquiry_price.py` — آزمونِ محصولِ «استعلام قیمت» در کاتالوگِ مدلِ فروش (`price=null`، یادداشت، بدونِ موجودیِ صفر) و پاسخِ sandbox؛ محصولِ عادی و قیمتِ صفرِ بدونِ نشانه دست‌نخورده. همچنین کارتِ محصولِ چت (`customers.views.product_card`: `price=null` و `price_inquiry`)، رد‌شدنِ سفارشِ محصولِ استعلامیِ بی‌تنوع (`INQUIRY_ORDER_ERROR`، نه مجموعِ ۰ تومان) و سفارشِ تنوعِ دارای قیمتِ خودش (پس‌ماندهٔ بازبین).
- `tests_notification_links.py` — آزمون‌ها: «notification links» — A notification must open a page that exists — and the right tab of it.
- `tests_outreach.py` — The outbound sales list (صفحه ۷).
- `tests_stock.py` — آزمون‌ها: «stock» — Stock reservation, the confirmation rules, and receipts from a chat.
- `tests_webhook.py` — آزمون‌ها: «webhook» — Messages arriving from a platform.
- `turn.py` — ثبتِ یک «نوبتِ» عامل (پرسش و پاسخ) برای هر کس که بخواهد.
- `urls.py` — مسیرهای API مشتری‌ها: چت، صندوقِ ورودی، سفارش‌ها، رسیدها، تیکت‌ها، تماس‌ها، outreach و وب‌هوکِ ورودیِ کانال‌ها. استفاده‌کننده‌ها: config/urls.py.
- `views.py` — viewهای اصلیِ مشتری: چتِ عمومیِ فروشگاه، فهرستِ گفتگو/پیام/سفارش/تیکت، رسیدِ پرداخت و تصمیمِ سفارش.
- `views_calls.py` — Consent, recordings, and what to say before you dial. صفحه ۷.
- `views_inbox.py` — صندوقِ ورودیِ یکپارچه برای همهٔ کانال‌ها (فهرست، پاسخ، تلاشِ دوباره).
- `views_outreach.py` — The outbound sales list (`ایده‌ها پنل.md` صفحه ۷).
- `views_webhook.py` — نقطهٔ ورودیِ وب‌هوک که پلتفرم‌های پیام‌رسان به آن POST می‌کنند.
- `webhooks.py` — پیام‌هایی که از بیرون می‌رسند: اعتبارسنجیِ فرستنده و تبدیل به گفتگوی صندوقِ ورودی.

### `backend/apps/customers/migrations/`

- `migrations/` — 14 فایلِ مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).

### `backend/apps/design_studio/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — استودیوی طراحی: کاتالوگ محصولات، ارائه (اسلاید) و طراحیِ UI/UX پیش از سایت‌ساز.
- `ai.py` — هوش مصنوعیِ استودیوی طراحی: همان مسیریابِ پروژه (Ollama روی سرورِ پردازش ⇐ متیس) با بازگشتِ قاعده‌ای.
- `apps.py` — پیکربندیِ AppConfig این اپ در Django (اپ «design_studio»).
- `brand.py` — کیتِ برند + «سبک» (look) + «پرسونا» برای استودیوی طراحی — از همان منبع‌هایی که ادیتورِ عکس و ایجنت می‌خوانند.
- `bridges.py` — پل‌ها: «ویرایش در طراح» (ادیتورِ عکس)، «ساخت ویدیو» (سرورِ پردازش)، «ساختِ سایت از این طرح» (سایت‌ساز).
- `catalog_doc.py` — سندِ کاتالوگ: ساختِ خودکارِ صفحه‌ها از محصولات، ساختنِ صحنه، و «چک‌لیستِ چاپخانه» (همان چک‌لیستِ راهنمای فایل‌ها).
- `catalog_pages.py` — قالب‌های صفحهٔ کاتالوگ: جلد، فهرست، متن، شبکهٔ محصول، محصولِ ویژه (hero)، فهرستِ قیمت، لوک‌بوک، گام‌ها، جداکننده و پشتِ جلد. (۱۲/۱۳) `cell_dir`: جهتِ صریحِ هر خانهٔ جدولِ سایز و کد و فهرستِ قیمت از محتوایش؛ `help_title`: عنوانِ کادرِ تماس متناسب با نوعِ فروشگاه. (product3d) صفحهٔ هیرو برای محصولِ دارای مدلِ سه‌بعدیِ عمومی QR ِ «سه‌بعدی و AR» دارد.
- `chagher.py` — «چغر» — بررسیِ واقعیِ کیفیتِ استودیوی طراحی با محصولِ خودِ مالک: یک کاتالوگ، یک ارائهٔ کوتاه و یک طرحِ UI صفحهٔ فرود که به سایت‌ساز (پیش‌نویس) می‌رود.
- `colors.py` — رنگ: ابزارهای کوچکِ هگز، تباینِ WCAG و ساختنِ «پالتِ نقش‌ها» از کیتِ برند + «تمِ سبک» (looks).
- `deck_doc.py` — سندِ ارائه (اسلاید): پیش‌نویسِ قاعده‌ای از محصولات و واقعیت‌های واقعی، پیش‌نویسِ هوش مصنوعی (با نگهبانِ عددِ ساختگی)، ساختنِ صحنه و بازبینی.
- `deck_slides.py` — قالب‌های اسلاید (۱۹۲۰×۱۰۸۰ پیکسل): عنوان، فهرست، متن، محصول، مقایسه، آمار، خط زمان، تیم، دعوت به اقدام، جداکننده و تصویر.
- `exports.py` — خروجی‌ها و «کدام فایل را به چه کسی بده»: PDF چاپی، PDF نمایشی، PNG/JPG هر صفحه، PPTX/PPSX، SVG، توکن‌ها و بسته‌های تحویل (چاپخانه، شبکه‌های اجتماعی، طراحِ بعدی، مشتری…
- `fixtures.py` — دادهٔ ساختگیِ آزمون و خودآزمون (هیچ دادهٔ واقعیِ آدم‌ها نیست؛ فقط نام‌های نمونه، عکسِ تولیدشده و قیمتِ نمونه).
- `fonts.py` — فونت‌های فارسیِ استودیوی طراحی: همان فونت‌های ادیتورِ عکس (همه SIL OFL 1.1) + مجوزِ هر کدام.
- `guard.py` — نگهبانِ «عددِ ساختگی»: هر عددی که در متنِ هوش مصنوعی هست باید در منبعِ واقعی (محصولات، واقعیت‌های برند، شرحِ کاربر) هم باشد.
- `images.py` — تصویرهای صحنه: مرجعِ متنی (``product:12``، ``photo:7``، ``logo``) ⇒ فایلِ واقعیِ همان فروشگاه.
- `layout.py` — چیدمانِ خودکار (Auto Layout) شبیهِ Figma: قاب‌های «پشته» (عمودی/افقی) و «شبکه» با فاصلهٔ داخلی، فاصله و ترازِ فرزندها.
- `models.py` — استودیوی طراحی: سندها (کاتالوگ، ارائه، طراحیِ UI)، خروجی‌های ساخته‌شده و نظرها.
- `outline.py` — متن ⇒ منحنی (outline): هر خطِ متن با همان شکل‌دهیِ Pillow + raqm به ماسکِ پرجزئیات تبدیل و به چندضلعیِ دقیق برگردانده می‌شود.
- `pdf.py` — نویسندهٔ PDF (بی‌وابستگی؛ فقط zlib + Pillow): صفحهٔ برداری با متنِ منحنی‌شده، عکسِ JPEG، شیب، خونریزی، علامتِ برش، پیوند و نشانک. (۱۲/۱۳) لایهٔ متنِ قابلِ‌جست‌وجو (`_visual`) قطعه‌های عدد/تلفن را پیش از چیدن جدا می‌کند.
- `pptx.py` — نویسندهٔ PPTX (بی‌وابستگی؛ فقط zipfile): هر صفحه/اسلاید یک اسلایدِ قابل‌ویرایش — متنِ زنده (راست‌به‌چپ)، شکل، تصویر، یادداشتِ گوینده و پیوند.
- `products.py` — محصولاتِ فروشگاه ⇒ «عکسِ لحظه‌ای» (snapshot) برای کاتالوگ و ارائه؛ محصولِ دارای مدلِ سه‌بعدیِ عمومی `model3d_url` هم می‌گیرد (QR ِ کاتالوگ).
- `render_png.py` — رندرِ صحنه به PNG/JPG با Pillow: شکل، شیب، سایه، تصویر (cover/contain)، متنِ فارسی (raqm)، چرخش و علامتِ برش.
- `render_svg.py` — رندرِ صحنه به SVG (خروجیِ فریم‌های UI): خودکفا، با تصویرِ جاسازی‌شده و متنِ منحنی (پیش‌فرض) یا متنِ زنده.
- `scene.py` — «صحنه»: قراردادِ مشترکِ هندسه بینِ چیدمان‌ها و همهٔ خروجی‌ها.
- `selftest.py` — خودآزمونِ استودیوی طراحی (برای «آزمونِ خودکارِ سرورِ پردازش» و دستِ‌ما).
- `services.py` — لایهٔ سرویسِ استودیوی طراحی: ساخت و ذخیرهٔ سند، ویرایش‌ها (ops)، پیش‌نمایش، خروجی‌ها و نظرها. (۱۲/۱۳) `RENDER_REV` در نامِ کشِ پیش‌نمایش (PNGِ رندرِ قدیمی پس از استقرار دیده نمی‌شود).
- `tasks.py` — کارهای Celery ِ استودیوی طراحی: ساختِ خروجی‌ها (PDF چاپی، بسته‌ها…) پشتِ صف تا درخواستِ وب منتظر نماند.
- `tests_c21.py` — قطعه‌های 21st.dev در «استودیوی طراحی»: بلوکِ c21 در طرحِ UI (جای‌نگهدارِ دقیق با عنوان، دسته، متن‌ها و مجوز) و همان بلوک در «ساختِ سایت از طرح». شبکه و مرورگر در کار…
- `tests_docs.py` — استودیوی طراحی — API و سرویس: ساختِ کاتالوگ از محصولاتِ فروشگاه، ویرایش‌ها (ops)، کنترلِ rev، پیش‌نمایش، خروجی‌ها، ارائه (قاعده‌ای و هوش مصنوعی با نگهبانِ عدد)، طراحیِ…
- `tests_engine.py` — موتورِ چیدمان و متن: ارقام و قیمت، شکستنِ خطِ فارسی، Auto Layout (پشته، ردیف، شبکهٔ راست‌به‌چپ، hug/fill، max_w)، وارسیِ صحنه، رنگ و نگهبانِ عدد.
- `tests_exports.py` — خروجی‌ها: اندازهٔ صفحه و بلید در PDF، علامت برش، PDF نمایشی، اندازهٔ PNG، باز شدنِ PPTX، SVG، و بسته‌های «کدام فایل را به چه کسی بده».
- `tests_fixture_paths.py` — آزمونِ «مسیرِ موقتِ بلند»: اجرای شبانه TMPDIR را بلند می‌کرد (/tmp/nm-nightly-…/nm-testrun-…/…) و ارجاعِ عکسِ «file:<مسیر>» از ۸۰ نویسه می‌گذشت؛ scene.py آن را می‌برید…
- `tests_inquiry.py` — کاتالوگ و ارائه برای محصولِ «استعلام قیمت» (قیمتِ صفرِ منتشرنشده): «رایگان» چاپ نمی‌شود و فهرستِ قیمت ساخته نمی‌شود؛ گزینهٔ `image_fit` عکسِ بلند را بی‌برش می‌گذارد.
- `typeset.py` — حروف‌چینی: اندازه‌گیری، شکستنِ خط، ترازِ دوطرفه و جاگیری با Pillow + raqm (همان موتورِ ادیتورِ عکس). (۱۲/۱۳) «auto» = هر حرفِ فارسی ⇒ راست‌به‌چپ؛ قطعهٔ چندواژه‌ای (تلفن) در شکستنِ خط و ترازِ دوطرفه یک واژه است (`_words`).
- `ui_blocks.py` — بلوک‌های سایت‌ساز ⇒ گره‌های Auto Layout (طرحِ تقریباً نهایی برای فریم‌های UI).
- `ui_doc.py` — سندِ طراحیِ UI/UX («Figma-lite» پیش از سایت‌ساز): فریم‌های دسکتاپ/تبلت/گوشی، قطعه‌های سایت‌ساز، توکن‌ها، پیوندِ نمونهٔ اولیه و «ساختِ سایت از این طرح».
- `ui_frames.py` — فریم‌های UI ⇒ صحنه: توکن‌های طراحی (سبکِ ui-ux-pro-max + رنگِ برند)، متغیرهای روشن/تیره، Auto Layout، راهنمای سبک و نقطه‌های کلیکِ نمونهٔ اولیه.
- `urls.py` — مسیرهای URLِ این اپ (به urls اصلی include می‌شود) (اپ «design_studio»). استفاده‌کننده‌ها: config/urls.py.
- `views.py` — استودیوی طراحی — API پنل (همه زیرِ ``stores/<id>/design/``).
- `qr.py` — QR به‌صورتِ عنصرهای برداریِ صحنه (مستطیل‌های تیره)، بدونِ وابستگیِ تازه (`segno` همان وابستگیِ `nm_insight`)؛ برای پشتِ جلدِ کاتالوگ.
- `tests_market2.py` — خروجیِ قابلِ فروش: مشخصاتِ پاکِ خریدار، صفحهٔ محصولِ پر در هر قطع، ارائهٔ بی اسلایدِ تهی، صفحهٔ فرود با عکسِ واقعی و سایتِ یک‌صفحه‌ای با منوی بخش‌ها.
- `tests_marketfix.py` — پشتِ جلدِ لمس‌شدنی با QR و برچسبِ فارسی، جدولِ سایز و کدِ هر خانواده، رقمِ لاتین برای نشانی/کد، آمارِ واقعیِ ارائه، قالبِ صفحهٔ فرودِ فروشگاهی.
- `tests_fixround.py` — دورِ «اصلاحِ بازار» (۱۲/۰۶): تصویرِ برند به‌جای محصولِ بی‌عکس (`brand_visuals`، گامِ `visuals`)، آمارِ واقعیِ سایت در «عددهای واقعی»، پرترشدنِ «دربارهٔ…» و «مقایسه».
- `tests_bidi_tables.py` — (۱۲/۱۳) جهتِ صریحِ خانه‌های جدولِ سایز و کد و رندرِ واقعیِ PNG با ترتیبِ درست («۱۱۰ mm» راست، «۶٫۳ bar» یک‌تکه چپ، «۱ ۱/۲ in»)، کادرِ تماسِ متناسب، LRM در PPTX، جداساز در SVG، ترازِ دوطرفه با تلفن و نسخهٔ رندر در کشِ پیش‌نمایش.
- `tests_round3.py` — دورِ سومِ «آمادگیِ بازار» (۱۲/۰۷): سطرِ ناقصِ جدولِ سایز و کد (بریده‌شده با سقفِ ۱۵۰۰ نویسه) هرگز چاپ نمی‌شود، جدولِ ساخت‌یافتهٔ `table` در عکسِ لحظه‌ای، ستونِ کدِ گشاد و کدِ بلندِ دوخطی (نه «…»)، `sync_table_pages`، کدِ کاملِ «نمونه کد» در ارائه، ترتیبِ چپ‌به‌راستِ کد در رندرِ واقعی، LRM در PPTX، انتخابِ عکسِ لوک‌بوک (`lookbook_images`).

### `backend/apps/design_studio/licenses/`

- `Vazirmatn-OFL.txt` — ain under this license does not apply to any document created

### `backend/apps/design_studio/management/`

- `__init__.py` — بستهٔ پایتون «management» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).

### `backend/apps/design_studio/management/commands/`

- `__init__.py` — بستهٔ پایتون «commands» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `design_chagher_drafts.py` — ساختِ سه پیش‌نویسِ «چغر» در استودیوی طراحی (کاتالوگ، ارائهٔ کوتاه، طرحِ صفحهٔ فرود) و فرستادنِ طرحِ UI به سایت‌ساز به‌صورتِ پیش‌نویس.
- `design_selftest.py` — خودآزمونِ بی‌گره: ``python manage.py design_selftest`` (خروجی ۰ = قبول).

### `backend/apps/design_studio/migrations/`

- `migrations/` — 1 فایلِ مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).

### `backend/apps/egress/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — بستهٔ پایتون «egress» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `apps.py` — پیکربندیِ AppConfig این اپ در Django (اپ «egress»).
- `fakes.py` — پراکسی‌ها و مقصدهای جعلیِ محلی برای آزمون‌های egress؛ هیچ‌چیز به اینترنتِ واقعی نمی‌رود.
- `models.py` — مدل‌های egress: پراکسی/VPN و جدولِ مسیریابیِ هر سرویس (EgressProxy و مسیرها).
- `signals.py` — تغییرِ پراکسی/مسیر باید فوراً اثر کند: کشِ جدول را پاک می‌کند و پاسخِ «سرور به تلگرام می‌رسد؟» را فراموش می‌کند.
- `state.py` — وضعیتِ egress برای صفحهٔ تنظیمات، کارت‌های صندوق و نودِ GPU (بدونِ هیچ رمزی).
- `tasks.py` — بررسیِ سلامتِ زمان‌بندی‌شدهٔ سرویس‌هایی که از پراکسی می‌روند (تا VPNِ مرده زود دیده شود).
- `tests.py` — آزمون‌ها: «tests» — The proxy / VPN layer: routing, the fake-proxy proofs, Persian errors, the settings API and the guarantee that no secret leaks.
- `tests_sites.py` — آزمون‌ها: «sites» — The call sites: every place that talks to a filtered outside service goes through ``services.egress``, and nothing else does.
- `tests_tunnel.py` — آزمون‌ها: «tunnel» — Raw TCP through a proxy (Telegram's MTProto client, Telethon): CONNECT and SOCKS5 against the fake proxies of ``fakes.py``.
- `urls.py` — مسیرهای URLِ این اپ (به urls اصلی include می‌شود) (اپ «egress»). استفاده‌کننده‌ها: config/urls.py.
- `views.py` — The API of the «پراکسی و VPN» settings page (staff only) and the one endpoint the GPU node reads.

### `backend/apps/egress/migrations/`

- `migrations/` — 2 فایلِ مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).

### `backend/apps/growth_engine/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — UpMarket Growth Engine — an internal customer-acquisition tool (staff only).
- `meta.py` — GET /growth/meta/: واژگان و محدودیت‌هایی که فرانت لازم دارد، از یک منبعِ واحد.
- `urls.py` — همهٔ مسیرهای موتورِ رشد زیرِ /api/v1/growth/ (از config/urls.py).

### `backend/apps/growth_engine/analytics/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — Analytics: the Growth Dashboard numbers (and, later, funnel and conversion reports).
- `registry.py` — نقطهٔ توسعهٔ داشبورد: هر بخش بلوکِ خودش را ثبت می‌کند.
- `services.py` — اعدادِ داشبوردِ موتورِ رشد؛ هر عدد شمارشی از دیتابیس است و چیزی تخمینی نیست.
- `urls.py` — مسیرهای URLِ این اپ (به urls اصلی include می‌شود) (اپ «growth_engine/analytics»). استفاده‌کننده‌ها: growth_engine/urls.py.
- `views.py` — APIِ داشبوردِ موتورِ رشد (DashboardView) که از analytics/services.py تغذیه می‌شود.

### `backend/apps/growth_engine/analytics/tests/`

- `__init__.py` — بستهٔ پایتون «tests» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `test_dashboard.py` — آزمون‌های «dashboard» (Django TestCase)؛ اجرا: manage.py test

### `backend/apps/growth_engine/compliance/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — Compliance: Growth Settings, the do-not-contact list, the daily cap and the audit trail.
- `admin.py` — ادمینِ بخشِ انطباق (compliance): تنظیماتِ رشد، فهرستِ مسدودها (suppression) و سابقهٔ حسابرسی.
- `apps.py` — پیکربندیِ AppConfig این اپ در Django (اپ «growth_engine/compliance»).
- `models.py` — مدل‌های انطباق: تنظیماتِ رشد (هویتِ فرستنده، سقف‌ها، توقفِ اضطراری)، فهرستِ «تماس نگیر» و سابقهٔ حسابرسی.
- `urls.py` — مسیرهای URLِ این اپ (به urls اصلی include می‌شود) (اپ «growth_engine/compliance»). استفاده‌کننده: از طریقِ include در urlهای بالادستی به مسیرها وصل می‌شود.
- `views.py` — APIهای انطباق: تنظیماتِ رشد، توقفِ اضطراری، حسابرسی و فهرستِ مسدود.

### `backend/apps/growth_engine/compliance/migrations/`

- `migrations/` — 1 فایلِ مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).

### `backend/apps/growth_engine/compliance/services/`

- `__init__.py` — بستهٔ پایتون «services» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `audit.py` — سابقهٔ حسابرسیِ فقط‌افزودنی؛ ارتباط‌گیری، تنظیمات و فهرستِ مسدود اینجا می‌نویسند.
- `dashboard.py` — بلوکِ «انطباق» داشبوردِ رشد (تابعِ block) که از طریقِ apps.py به داشبورد ثبت می‌شود.
- `limits.py` — سقفِ روزانهٔ سراسریِ ارسال؛ شمارنده را ارتباط‌گیری ثبت می‌کند و انطباق به آن وابسته نیست.
- `settings.py` — خواندن و تغییرِ تنظیماتِ رشد (اعتبارسنجی‌شده و حسابرسی‌شده).
- `suppression.py` — فهرستِ «تماس نگیر»: هر کس در آن باشد هرگز صف یا پیامی نمی‌گیرد.

### `backend/apps/growth_engine/compliance/tests/`

- `__init__.py` — بستهٔ پایتون «tests» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `test_compliance.py` — آزمون‌های «compliance» (Django TestCase)؛ اجرا: manage.py test

### `backend/apps/growth_engine/core/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — Shared building blocks: permissions, throttles, pagination, normalisation, CSV, job base.
- `conf.py` — تنظیماتِ موتورِ رشد با پیش‌فرض‌های امن (از settings و محیط خوانده می‌شود).
- `csvio.py` — خواندن و نوشتنِ CSV برای موتورِ رشد (رمزگذاری‌های ایرانی و محافظِ فرمول).
- `dbretry.py` — تکرارِ تراکنشِ کوتاهی که SQLite با «database is locked» رد کرده است.
- `dispatch.py` — فرستادنِ تسکِ Celery برای یک کارِ پس‌زمینه.
- `models.py` — مدلِ انتزاعیِ کارِ پس‌زمینه (BackgroundJob) که کارهای وارد کردنِ CSV، کشف و استخراج از آن ارث می‌برند.
- `normalization.py` — توابعِ خالصِ یکدست‌سازیِ داده (نشانی، تلفن، ایمیل، اینستاگرام، متن، کشور) بدونِ Django و بدونِ I/O.
- `pagination.py` — صفحه‌بندیِ مشترکِ APIهای موتورِ رشد (GrowthPagination).
- `permissions.py` — چه کسی اجازهٔ استفاده از موتورِ رشد را دارد.
- `testing.py` — آزمون‌ها: «testing» — Test helpers shared by every Growth Engine test module.
- `throttles.py` — محدودکنندهٔ نرخِ APIهای سنگینِ موتورِ رشد.

### `backend/apps/growth_engine/core/tests/`

- `__init__.py` — بستهٔ پایتون «tests» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `test_csvio.py` — آزمون‌های «csvio» (Django TestCase)؛ اجرا: manage.py test
- `test_dbretry.py` — آزمون‌های «dbretry» (Django TestCase)؛ اجرا: manage.py test
- `test_normalization.py` — آزمون‌های «normalization» (Django TestCase)؛ اجرا: manage.py test
- `test_panel_registration.py` — آزمون‌های «panel registration» (Django TestCase)؛ اجرا: manage.py test

### `backend/apps/growth_engine/crawler/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — بستهٔ پایتون «crawler» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `admin.py` — ادمینِ خزنده (crawler): ماموریت‌ها (CrawlMission)، اجراها (CrawlRun) و کارها (CrawlTask).
- `apps.py` — پیکربندیِ AppConfig این اپ در Django (اپ «growth_engine/crawler»).
- `models.py` — مشتری‌یاب (the customer finder): a general crawling tool on top of the Growth Engine.
- `presets.py` — آنچه می‌شود جست‌وجو کرد: نوع‌های کسب‌وکار (با واژه‌های لازم برای همهٔ منبع‌ها) و ماموریت‌های آماده.
- `tasks.py` — تسک‌های Celeryِ یابنده: اجرای خزش و «tick» دوره‌ای که همه‌چیز را خودکار پیش می‌برد.
- `urls.py` — مسیرهای URLِ این اپ (به urls اصلی include می‌شود) (اپ «growth_engine/crawler»). استفاده‌کننده: از طریقِ include در urlهای بالادستی به مسیرها وصل می‌شود.
- `views.py` — مشتری‌یاب API - mounted under /api/v1/growth/finder/ (``crawler/urls.py``). Staff only, like the rest of the Growth Engine.

### `backend/apps/growth_engine/crawler/engine/`

- `__init__.py` — بستهٔ پایتون «engine» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `candidates.py` — کاندیداها: آنچه منبع‌ها یافته‌اند، یکدست و بینِ منبع‌ها ادغام‌شده (تکراری‌زدایی با نام+تلفن+دامنه+جغرافیا).
- `contactrules.py` — قاعده‌هایی که تعیین می‌کنند کدام مقدارِ تماس واقعاً مالِ خودِ کسب‌وکار است (توابعِ خالص).
- `extras.py` — آنچه تجزیه‌گرِ تماس نمی‌خواند: ساعتِ کار، امتیاز، کلمه‌های صفحه و جزئیاتِ تماسِ بیو.
- `fetch.py` — شیوهٔ ارتباطِ خزنده با وب: مؤدبانه، کش‌دار و بودجه‌دار.
- `finalize.py` — از کاندیدا تا سرنخ: گامِ آخرِ هر اجرا (و هر غنی‌سازیِ دیرهنگام).
- `nodebridge.py` — نودِ پردازش (کامپیوترِ GPU) به‌عنوان کمک‌کارِ خزنده برای کارهای نیازمندِ مرورگر.
- `place.py` — «کسب‌وکار کجاست؟»: بررسیِ مکان بر پایهٔ شواهد (توابعِ خالص؛ بی‌شبکه و بی‌دیتابیس).
- `runner.py` — اجرای یک خزش: برنامه‌ریزی ⇐ کشف ⇐ تکراری‌زدایی ⇐ غنی‌سازی ⇐ نهایی‌سازی؛ با توقف/ادامه/لغو، تلاشِ دوباره، بودجه و دفترچهٔ لاگ.
- `scoring.py` — «امتیازِ تناسب»: how well a found business fits a mission, with every point explained in Persian.
- `textnorm.py` — ابزارهای آشنا با فارسی برای تطبیق: نام‌ها، فاصله‌ها و پاک‌سازی‌های کوچکِ متن (توابعِ خالص).

### `backend/apps/growth_engine/crawler/engine/sources/`

- `__init__.py` — بستهٔ پایتون «sources» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `base.py` — واژگانِ مشترکِ منبع‌ها: کار (Task)، زمینهٔ اجرا (Context) و راه‌های پایانِ یک کار.
- `coaches.py` — منبعِ فهرستِ عمومیِ مربیان ورزشی (morabiyab.com) برای یافتنِ مربی‌های شخصی.
- `directory.py` — منبعِ دایرکتوری‌های عمومیِ کسب‌وکار؛ فقط جاهایی که robots.txt اجازه می‌دهد و فقط داده‌های عمومیِ فهرست.
- `instagram.py` — منبعِ صفحه‌های کسب‌وکارِ اینستاگرام: یافتن با هشتگ/مکان و خواندن با اباگرام روی نودِ پردازش.
- `neshan.py` — Neshan (نشان) Search API - ONLY when the owner has put an API key into the Growth Engine's provider settings.
- `osm.py` — منبعِ OpenStreetMap از راه Overpass (برچسب برای هر نوعِ کسب‌وکار) با Nominatim به‌عنوان جایگزین.
- `search.py` — منبعِ صفحه‌های نتایجِ جست‌وجوی وب: Brave (و با کلیدِ مالک API رسمی)، Bing، DuckDuckGo، Mojeek.
- `website.py` — منبعِ وب‌سایتِ خودِ کسب‌وکار: لینک‌های داخلی به صفحهٔ تماس/درباره را دنبال می‌کند و می‌خواند.

### `backend/apps/growth_engine/crawler/management/`

- `__init__.py` — بستهٔ پایتون «management» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).

### `backend/apps/growth_engine/crawler/management/commands/`

- `__init__.py` — بستهٔ پایتون «commands» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `crawl_repair.py` — دستورِ پاک‌سازیِ آنچه اجراهای قدیمیِ یابنده جا گذاشته‌اند (سرنخ‌های شهرِ غلط، مقدارهای پرکننده/شخصی، املای شهرها).
- `crawl_run.py` — اجرای یک ماموریتِ یابنده از خطِ فرمان (اجرای واقعی روی سرور یا تکرارِ دستی).

### `backend/apps/growth_engine/crawler/migrations/`

- `migrations/` — 1 فایلِ مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).

### `backend/apps/growth_engine/crawler/services/`

- `__init__.py` — بستهٔ پایتون «services» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `dashboard.py` — بلوکِ «یابنده» در داشبوردِ رشد (extra.finder): شمارش‌های ساده از دیتابیس.
- `drafts.py` — پیش‌نویسِ پیام به لحنِ برند: پیامک، ایمیل، فرمِ تماسِ سایت و پیام اینستاگرام/واتس‌اپ/تلگرام.
- `missions.py` — ماموریت‌ها و اجراها: اعتبارسنجیِ بریف، شروع/توقف/ادامه/لغوِ اجرا و زمان‌بندی.
- `pipeline.py` — قیفِ فروشِ یابنده: شش مرحله روی وضعیتِ سرنخ‌ها، یادآورهای پیگیری و ردِ فعالیت.
- `repair.py` — پاک‌سازیِ آنچه اجراهای قدیمی (پیش از قاعده‌های مکان/تماس) در جدول‌های سرنخ گذاشته‌اند.
- `results.py` — فهرستِ نتیجه‌ها، نقطه‌های نقشه و CSV: یک پرس‌وجو در سه شکل.

### `backend/apps/growth_engine/crawler/tests/`

- `__init__.py` — بستهٔ پایتون «tests» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `helpers.py` — آزمون‌ها: «helpers» — Shared test tools: a fake web (nothing real is ever contacted), sample pages and a ready-made mission.
- `test_api_pipeline_drafts.py` — آزمون‌ها: «api pipeline drafts» — The API (staff only), the results list / map / CSV, the pipeline and reminders, and the outreach drafts (approval gates, opt-out, nothing is sent).
- `test_engine_units.py` — آزمون‌ها: «engine units» — Units of the finder's engine: names and distances, candidate merging, the sources' parsers, scoring. No network, no real clock.
- `test_fixes.py` — آزمون‌ها: «fixes» — The fixes after the review of the finder on the live site (2026-11-17): wrong-city leads, false cross-city merges, the personal trainers, personal data and filler values…
- `test_pitch_link.py` — پیامِ معرفی باید نشانیِ سایت داشته باشد، در دو بخشِ پیامک جا شود و ادعای نادرست نگوید (ردیفِ ۶۰، ۱۴۰۵/۱۰/۰۸).
- `test_round3.py` — آزمون‌ها: «round3» — The second fix round after the live review (2026-11-17, site v3.44): the SMS drafts, Instagram discovery by hashtag and location, the repair of old rows, one result per…
- `test_runs.py` — آزمون‌ها: «runs» — A whole run against a fake web: plan -> discover -> dedupe -> enrich -> finalize, pause / resume / cancel, budgets, the schedule, the node hand-over.
- `test_selftest_and_node_contract.py` — آزمون‌ها: «selfand node contract» — The finder's entry in the node acceptance run, and the contract between the site and the node (kinds, capability, install list).

### `backend/apps/growth_engine/discovery/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — Discovery: how businesses enter the lead database - manual entry and CSV import (provider framework: M3).
- `admin.py` — ادمینِ کارهای کشف (DiscoveryJob) با ردیف‌های درون‌خطی.
- `apps.py` — پیکربندیِ AppConfig این اپ در Django (اپ «growth_engine/discovery»).
- `models.py` — مدل‌های کشف: کارِ کشف (وارد کردنِ CSV و جست‌وجوی ارائه‌دهنده)، تنظیماتِ ذخیره‌شدهٔ ارائه‌دهنده‌ها و کشِ جغرافیایی.
- `serializers.py` — سریالایزرهای کشف: کارها و ردیف‌هایشان، بررسی/وارد کردنِ CSV، ثبتِ دستی و تعیینِ تکراری‌ها.
- `signals.py` — signalهایی که ماژول‌های دیگر می‌توانند بشنوند، بی‌آنکه کشف از آن‌ها خبر داشته باشد.
- `tasks.py` — تسک‌های Celeryِ ماژولِ کشف.
- `urls.py` — مسیرهای URLِ این اپ (به urls اصلی include می‌شود) (اپ «growth_engine/discovery»). استفاده‌کننده‌ها: growth_engine/urls.py.
- `views.py` — APIهای کشف: ورودِ دستی و وارد کردنِ CSV (آپلود ⇐ بررسی ⇐ وارد کردن ⇐ کار).

### `backend/apps/growth_engine/discovery/migrations/`

- `migrations/` — 2 فایلِ مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).

### `backend/apps/growth_engine/discovery/providers/`

- `__init__.py` — Discovery providers: ``registry.get("osm")`` -> a ``SearchProvider``.
- `base.py` — چارچوبِ ارائه‌دهنده‌های کشفِ خودکار (SearchProvider، Candidate و …).
- `categories.py` — دسته‌های آمادهٔ کسب‌وکار برای نقشه: برچسبِ فارسی ⇐ برچسب‌های OpenStreetMap.
- `nominatim.py` — تبدیلِ نامِ شهر به ناحیهٔ جست‌وجو با Nominatim (فقط برای همین کار).
- `osm.py` — ارائه‌دهندهٔ کشف از OpenStreetMap با Overpass (داده با مجوز ODbL؛ ذکرِ منبع لازم است و در پنل نشان داده می‌شود).
- `search_api.py` — ارائه‌دهنده‌های اختیاریِ جست‌وجو با API رسمیِ کلیددار (هرگز صفحهٔ نتایجِ خزیده‌شده).

### `backend/apps/growth_engine/discovery/services/`

- `csv_import.py` — واردکردنِ CSV: بررسیِ آزمایشی، ساختِ کار، اجرای آن و حلِ ردیف‌های تکراری.
- `csv_mapping.py` — نگاشتِ ستون‌های CSV: آنچه واردکننده می‌فهمد و حدسِ اولیه از روی سرستون‌ها.
- `csv_upload.py` — دریافتِ امنِ فایلِ CSV و پیش‌نمایشِ آن پیش از هر وارد کردن.
- `geo.py` — شهر ⇐ ناحیهٔ نقشه با کشِ دیتابیس تا یک شهر در بازهٔ CACHE_DAYS دوبار از Nominatim پرسیده نشود.
- `manual.py` — کشفِ دستی: یک کسب‌وکار تایپ‌شده، لینکِ وب‌سایت/اینستاگرام یا نامِ آن.
- `providers_config.py` — خواندن و تغییرِ تنظیماتِ ارائه‌دهنده‌های کشف.
- `rows.py` — پردازشِ ردیف‌ها که بینِ همهٔ انواعِ کارِ کشف مشترک است (ردیفِ CSV و کاندیدای ارائه‌دهنده).
- `search.py` — کشفِ خودکار: یک کارِ جست‌وجو از یک ارائه‌دهنده کسب‌وکار می‌خواهد و هر پاسخ از همان خطِ ورودِ سرنخ می‌گذرد.

### `backend/apps/growth_engine/discovery/tests/`

- `__init__.py` — بستهٔ پایتون «tests» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `helpers.py` — آزمون‌ها: «helpers» — Helpers of the provider tests: a fake web for the OpenStreetMap / search APIs (httpx.MockTransport), mocked fetchers.
- `test_csv.py` — آزمون‌ها: «csv» — CSV upload -> check -> import job -> row report -> resolve duplicates.
- `test_manual.py` — آزمون‌های «manual» (Django TestCase)؛ اجرا: manage.py test
- `test_providers.py` — آزمون‌ها: «providers» — The provider layer: API fetching, Nominatim, Overpass, the keyed search APIs. Everything runs against a fake web.
- `test_search.py` — آزمون‌ها: «search» — Provider settings API (secrets stay secret) and the search job: fetch -> candidates -> leads / duplicates -> resume / cancel.

### `backend/apps/growth_engine/extraction/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — Extraction: contact data read from a lead's OWN website (phones, e-mails, social links, address, contact form).
- `admin.py` — ادمینِ کارها و اجراهای استخراجِ اطلاعاتِ تماس از وب‌سایتِ سرنخ‌ها.
- `apps.py` — پیکربندیِ AppConfig این اپ در Django (اپ «growth_engine/extraction»).
- `models.py` — مدل‌های استخراج: ExtractionJob، ExtractionRun و ExtractionPageLog.
- `receivers.py` — گیرنده‌های signal که در AppConfig.ready وصل می‌شوند.
- `serializers.py` — سریالایزرهای استخراج: کار، جزئیاتِ کار، ساختِ کار، اجرا و لاگِ صفحه‌ها.
- `tasks.py` — تسک‌های Celeryِ ماژولِ استخراج.
- `urls.py` — مسیرهای URLِ این اپ (به urls اصلی include می‌شود) (اپ «growth_engine/extraction»). استفاده‌کننده: از طریقِ include در urlهای بالادستی به مسیرها وصل می‌شود.
- `views.py` — APIهای استخراج (/api/v1/growth/extraction/… و استخراجِ یک سرنخ).

### `backend/apps/growth_engine/extraction/migrations/`

- `migrations/` — 1 فایلِ مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).

### `backend/apps/growth_engine/extraction/services/`

- `__init__.py` — Business logic of the extraction module: parser (pure), crawler, apply, runner.
- `apply.py` — ذخیرهٔ یافته‌های خزش بی‌آنکه چیزی بازنویسی یا دزدیده شود.
- `crawler.py` — خواندنِ یک وب‌سایت: صفحهٔ اصلی و سپس صفحه‌های تماس/درباره/پشتیبانیِ لینک‌شده.
- `dashboard.py` — بلوکِ «استخراج» در داشبوردِ رشد (extra.extraction): شمارش‌های مستقیم از دیتابیس.
- `parser.py` — HTML ⇐ یافته‌ها؛ توابعِ خالص بدونِ شبکه و دیتابیس.
- `runner.py` — کارهای استخراج: ساخت و اجرای آن‌ها.

### `backend/apps/growth_engine/extraction/tests/`

- `__init__.py` — بستهٔ پایتون «tests» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `helpers.py` — آزمون‌ها: «helpers» — Shared helpers of the extraction tests: HTML fixtures, a fake web (httpx.MockTransport) and a mocked SafeFetcher.
- `test_api.py` — آزمون‌ها: «api» — Extraction API: permissions on every endpoint, request validation, response shapes.
- `test_apply.py` — آزمون‌ها: «apply» — Saving findings: provenance, fill-only fields, no duplicates, never stealing another lead's identifier.
- `test_crawler.py` — آزمون‌ها: «crawler» — Reading a whole site through a mocked SafeFetcher: page choice, limits, robots, failures, shared platforms.
- `test_parser.py` — آزمون‌ها: «parser» — The page parser: every extracted field with its confidence tier, and everything it must NOT extract.
- `test_runner.py` — آزمون‌ها: «runner» — Extraction jobs end to end (one lead, selected leads, a whole CSV import), skip rules, cancel, resume, stalled.

### `backend/apps/growth_engine/extraction/tests/fixtures/`

- `about_page.html` — صفحهٔ HTMLِ مصنوعیِ آزمون (بدونِ دادهٔ واقعی).
- `cloudflare_challenge.html` — صفحهٔ HTMLِ مصنوعیِ آزمون (بدونِ دادهٔ واقعی).
- `contact_no_form.html` — صفحهٔ HTMLِ مصنوعیِ آزمون (بدونِ دادهٔ واقعی).
- `contact_with_form.html` — صفحهٔ HTMLِ مصنوعیِ آزمون (بدونِ دادهٔ واقعی).
- `english_home.html` — صفحهٔ HTMLِ مصنوعیِ آزمون (بدونِ دادهٔ واقعی).
- `home_shop.html` — صفحهٔ HTMLِ مصنوعیِ آزمون (بدونِ دادهٔ واقعی).
- `linktree.html` — صفحهٔ HTMLِ مصنوعیِ آزمون (بدونِ دادهٔ واقعی).
- `placeholder_email.html` — صفحهٔ HTMLِ مصنوعیِ آزمون (بدونِ دادهٔ واقعی).
- `spa_shell.html` — صفحهٔ HTMLِ مصنوعیِ آزمون (بدونِ دادهٔ واقعی).
- `support_page.html` — صفحهٔ HTMLِ مصنوعیِ آزمون (بدونِ دادهٔ واقعی).

### `backend/apps/growth_engine/integrations/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — Integrations: adapters for talking to the outside world (outbound HTTP today; providers later).
- `safe_http.py` — HTTP خروجیِ امنِ موتورِ رشد: تنها جایی که می‌داند با وب‌سایتِ غریبه چطور حرف بزند (ضدِ SSRF، egress، محدودیتِ اندازه).

### `backend/apps/growth_engine/integrations/tests/`

- `__init__.py` — بستهٔ پایتون «tests» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `test_safe_http.py` — آزمون‌ها: «safe http» — SafeFetcher against mocked HTTP only (httpx.MockTransport) - nothing here touches the network.

### `backend/apps/growth_engine/knowledge/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — بستهٔ پایتون «knowledge» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `admin.py` — ادمینِ پایگاهِ دانش و پیام‌های تولیدشده.
- `apps.py` — پیکربندیِ AppConfig این اپ در Django (اپ «growth_engine/knowledge»).
- `models.py` — دانشِ محصول (آنچه NM واقعاً ارائه می‌دهد، به زبانِ تیم) و نسخه‌های پیامِ نوشته‌شده با هوش مصنوعی.
- `products.py` — اینکه هر بندِ دانش (و هر کمپین) دربارهٔ کدام محصول است.
- `tasks.py` — تسکِ Celeryِ نویسندهٔ هوش مصنوعی؛ روی صفِ ai اجرا می‌شود (تا کارِ ارسال معطل نماند).
- `urls.py` — مسیرهای URLِ این اپ (به urls اصلی include می‌شود) (اپ «growth_engine/knowledge»). استفاده‌کننده: از طریقِ include در urlهای بالادستی به مسیرها وصل می‌شود.
- `views.py` — APIهای دانش (/api/v1/growth/knowledge/…) و APIهای نویسندهٔ هوش مصنوعی روی یک مورد.

### `backend/apps/growth_engine/knowledge/migrations/`

- `migrations/` — 2 فایلِ مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).

### `backend/apps/growth_engine/knowledge/services/`

- `__init__.py` — بستهٔ پایتون «services» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `ai.py` — تنها جایی که نویسندهٔ هوش مصنوعی با مسیریابِ هوش مصنوعیِ پلتفرم حرف می‌زند.
- `context.py` — آنچه نویسندهٔ هوش مصنوعی اجازهٔ دانستنش را دارد: دانشِ فعالِ محصول و واقعیت‌های موجود دربارهٔ سرنخ.
- `kb.py` — دانشِ محصول: فهرست، ساخت، ویرایش، حذف و برگرداندنِ پیش‌فرض.
- `seed.py` — گذاشتنِ دانش و قالب‌های پیش‌فرض (idempotent: آنچه هست هرگز تغییر نمی‌کند).
- `seed_data.py` — دانشِ پیش‌فرضِ محصول و قالب‌های پیامِ پیش‌فرض.
- `versions.py` — نسخه‌های پیامِ یک مورد: درخواست از هوش مصنوعی، فهرست، مقایسه، تأیید (جایگزینِ متن) و رد.
- `writer.py` — نویسندهٔ پیامِ هوش مصنوعی: یک نسخه از پیامِ یک مورد، فقط بر پایهٔ دانشِ محصول و واقعیت‌های خودِ سرنخ.

### `backend/apps/growth_engine/knowledge/tests/`

- `__init__.py` — بستهٔ پایتون «tests» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `test_knowledge.py` — آزمون‌ها: «knowledge» — The product knowledge (CRUD, defaults that are true, the empty price) and the default templates.
- `test_product_scope.py` — آزمون‌ها: «product scope» — Growth engine for more than one product: every knowledge item and every campaign belongs to a product (NM or Chagher); the AI writer only sees the knowledge of the…
- `test_writer.py` — آزمون‌ها: «writer» — The AI message writer, with the AI replaced: zero real AI calls. What is checked is everything AROUND the model - its prompt, its grounding, the checks on its answer,…

### `backend/apps/growth_engine/leads/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — Leads: the businesses we might sell to, their contact points, notes and history.
- `admin.py` — ادمینِ سرنخ‌ها با راه‌های تماس و پروفایل درون‌خطی، برچسب‌ها، یادداشت‌ها و فعالیت‌ها.
- `api_utils.py` — کمک‌های پاسخ که بینِ viewهای سرنخ و کشف مشترک است.
- `apps.py` — پیکربندیِ AppConfig این اپ در Django (اپ «growth_engine/leads»).
- `choices.py` — واژگانِ ماژولِ سرنخ (مقدارها ذخیره و برچسب‌ها به تیم نشان داده می‌شوند).
- `models.py` — مدل‌های سرنخ: Lead، ContactPoint، BusinessProfile، LeadTag، LeadNote و LeadActivity.
- `serializers.py` — سریالایزرهای ماژولِ سرنخ.
- `urls.py` — مسیرهای URLِ این اپ (به urls اصلی include می‌شود) (اپ «growth_engine/leads»). استفاده‌کننده‌ها: growth_engine/urls.py.
- `views.py` — APIهای سرنخ: فهرست، جزئیات، ویرایش، راه‌های تماس، یادداشت، تاریخچه، عملیاتِ دسته‌ای، خروجی و برچسب.

### `backend/apps/growth_engine/leads/migrations/`

- `migrations/` — 2 فایلِ مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).

### `backend/apps/growth_engine/leads/services/`

- `__init__.py` — Business logic of the leads module (views stay thin and call these).
- `bulk.py` — عملیاتِ دسته‌ایِ روی سرنخ‌های انتخاب‌شده با تعدادِ ثابتی پرس‌وجو.
- `dedupe.py` — تشخیصِ تکراری بر پایهٔ شناسه‌های یکدست‌شده.
- `drafts.py` — LeadDraft: توصیفِ اعتبارسنجی‌شدهٔ یک سرنخ پیش از رسیدن به دیتابیس.
- `editing.py` — ویرایشِ دستیِ سرنخ: فیلدها، راه‌های تماس، یادداشت، برچسب، وضعیت و بایگانی.
- `export.py` — خروجیِ CSV سرنخ‌ها (سرستون‌های فارسی که واردکننده می‌شناسد؛ با محافظِ فرمول).
- `history.py` — نوشتنِ تاریخچهٔ سرنخ؛ هر تغییرِ سرنخ از اینجا می‌گذرد.
- `intake.py` — گذاشتنِ LeadDraft در دیتابیس: ساختِ سرنخِ تازه یا ادغام در سرنخِ موجود.
- `queries.py` — فهرستِ سرنخ: جست‌وجو، فیلتر، مرتب‌سازی و prefetch برای جلوگیری از N+1.
- `scoring.py` — A plain, rule-based «امتیازِ دسترسی» (reachability score) of a lead. No AI, no guessing.
- `tags.py` — برچسب‌ها: در لحظه ساخته می‌شوند و بدونِ توجه به فاصله/نیم‌فاصله/حروفِ بزرگ و کوچک تطبیق می‌خورند.

### `backend/apps/growth_engine/leads/tests/`

- `__init__.py` — بستهٔ پایتون «tests» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `test_api.py` — آزمون‌های «api» (Django TestCase)؛ اجرا: manage.py test
- `test_editing.py` — آزمون‌های «editing» (Django TestCase)؛ اجرا: manage.py test
- `test_intake.py` — آزمون‌ها: «intake» — Draft building, duplicate detection and merging - the heart of the lead database.
- `test_scoring.py` — آزمون‌ها: «scoring» — The rule-based reachability score: every point has a reason, the list and the detail agree, no extra queries per row.

### `backend/apps/growth_engine/outreach/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — Outreach: message templates, campaigns, approved automated submission of plain contact forms, the manual queue.
- `admin.py` — ادمینِ ارتباط‌گیری (outreach): قالب‌ها، کمپین‌ها، موردها، تأییدها و تلاش‌های ارسال (بیشترش فقط‌خواندنی).
- `apps.py` — پیکربندیِ AppConfig این اپ در Django (اپ «growth_engine/outreach»).
- `models.py` — مدل‌های ارتباط‌گیری: کانال، تنظیمِ کانال، قالبِ پیام، کمپین، مورد، تأیید، تلاشِ ارسال و کارِ ارسال.
- `serializers.py` — سریالایزرهای ارتباط‌گیری؛ شکلِ خروجی همان است که صفحه‌های پنل می‌خوانند.
- `tasks.py` — تسک‌های Celeryِ ارتباط‌گیری (کارِ بلند هرگز در خودِ درخواست اجرا نمی‌شود).
- `urls.py` — مسیرهای URLِ این اپ (به urls اصلی include می‌شود) (اپ «growth_engine/outreach»). استفاده‌کننده: از طریقِ include در urlهای بالادستی به مسیرها وصل می‌شود.
- `views.py` — APIهای ارتباط‌گیری (/api/v1/growth/outreach/…): view درخواست را می‌خواند، سرویس را صدا می‌زند و پاسخ را شکل می‌دهد.

### `backend/apps/growth_engine/outreach/channels/`

- `__init__.py` — The channels of outreach: what each one is, what it needs, who it can reach.
- `deeplinks.py` — لینک‌های آمادهٔ کانال‌هایی که آدم دستی با آن‌ها کار می‌کند؛ فقط از گیرندهٔ معتبر ساخته می‌شود.
- `email.py` — کانالِ ایمیل: برای هر موردِ تأییدشده یک پیام از SMTP خودِ اپراتور.
- `sms.py` — کانالِ پیامک: آداپتور به صفِ دروازهٔ NM-Mobile (apps.mobile.api).
- `targets.py` — پیام در یک کانال به کجا می‌رود؟ مناسب‌ترین راهِ تماسِ سرنخ یا هیچ (با دلیل).

### `backend/apps/growth_engine/outreach/migrations/`

- `migrations/` — 3 فایلِ مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).

### `backend/apps/growth_engine/outreach/services/`

- `__init__.py` — بستهٔ پایتون «services» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `approval.py` — تأییدِ انسانیِ موردها: همان پیام + مقصد + فرم، گره‌خورده به اثرانگشت و ثبت‌شده به‌صورتِ تغییرناپذیر.
- `campaigns.py` — کمپین‌ها: ساخت، افزودنِ سرنخ (با همهٔ دلیل‌های ردِ سرنخ) و تغییرِ وضعیت.
- `channel_config.py` — خواندن و تغییرِ تنظیماتِ کانال‌ها (فعال، اولویت، سقف، فاصله، قالبِ پیش‌فرض، SMTP).
- `dashboard.py` — بلوکِ «ارتباط‌گیری» در داشبوردِ رشد (extra.outreach): شمارش‌های مستقیم از دیتابیس.
- `fingerprint.py` — اثرانگشتی که هر تأیید به آن گره می‌خورد.
- `form_analysis.py` — خواندنِ صفحهٔ تماس/تیکت: آیا فرمِ HTMLِ سادهٔ قابلِ ارسال هست و دقیقاً چه چیزی ارسال می‌شود؟
- `form_antibot.py` — تشخیصِ هر چیزی که فرم را برای ارسالِ خودکار نامناسب می‌کند (ضدِ ربات و …).
- `form_mapping.py` — تبدیلِ فرمِ انتخاب‌شده به فهرستِ فیلدهای ارسالی و پر کردنِ صادقانهٔ آن‌ها.
- `form_reasons.py` — چرایی ارسالِ نشدنِ خودکارِ یک فرم/سرنخ: کدهای دلیل و متنِ فارسیِ آن‌ها.
- `generators.py` — مولدهای پیام: بدنهٔ پیام برای یک سرنخ چطور ساخته می‌شود.
- `guard.py` — نگهبان: شش اعتبارسنجیِ لازم برای هر پیامِ خروجی؛ هم هنگامِ تأیید و هم درست پیش از هر ارسال.
- `heuristics.py` — «آیا فرم پیام را پذیرفت؟»: حدس از روی وضعیتِ HTTP و صفحهٔ برگشتی؛ همیشه به‌عنوانِ حدس ثبت می‌شود نه واقعیت.
- `items.py` — تغییرِ پیامِ یک مورد و اثرش بر تأیید.
- `limits.py` — سقفِ روزانه از خودِ تلاش‌ها شمرده می‌شود: هر ردیفِ SendAttempt یک بار مصرفِ سهمِ روز.
- `manual.py` — صفِ دستی: آدم پیام را دستی می‌فرستد و نتیجه را ثبت می‌کند.
- `preparing.py` — آماده‌سازیِ موردها: صفحهٔ تماسِ سرنخ را می‌گیرد، تصمیم می‌گیرد فرمش قابلِ ارسال هست یا نه و اجرای آزمایشی را ذخیره می‌کند.
- `rendering.py` — تبدیلِ قالب به پیامِ نهایی: جای‌نگهدارها، جایگزین‌ها، هشدارها، بلوکِ فرستنده و خطِ انصراف.
- `sending.py` — کارِ ارسال: موردهای تأییدشده را یکی‌یکی، حداکثر یک بار و درونِ همهٔ محدودیت‌ها می‌فرستد.
- `targets.py` — پیام به کجا می‌رود؟ صفحهٔ تماس/تیکتِ خودِ سرنخ که استخراج یافته است.
- `templates.py` — قالب‌های پیام: اعتبارسنجی، پیش‌نمایش و حذف.

### `backend/apps/growth_engine/outreach/tests/`

- `__init__.py` — بستهٔ پایتون «tests» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `helpers.py` — آزمون‌ها: «helpers» — Shared helpers of the outreach tests: a fake web (httpx.MockTransport) with GET and POST routes, mocked fetchers, and factories for leads, settings, templates, campaigns…
- `test_api.py` — آزمون‌ها: «api» — The outreach API: permissions on every endpoint, then the flows the panel uses.
- `test_campaigns.py` — آزمون‌های «campaigns» (Django TestCase)؛ اجرا: manage.py test
- `test_channels_core.py` — آزمون‌ها: «channels core» — Channels: the settings API (secrets stay secret), targets, deep links, SMS sizes, campaign rules, manual channels.
- `test_channels_email.py` — آزمون‌ها: «channels email» — The e-mail channel end to end on the in-memory mail backend: nothing here can reach a real mail server.
- `test_channels_sms.py` — آزمون‌ها: «channels sms» — The SMS channel: an adapter to NM-Mobile's queue. Nothing is sent by this system; the phone does, and its report settles the item.
- `test_form_analysis.py` — آزمون‌ها: «form analysis» — Form analysis: choosing the contact form, mapping fields truthfully, and skipping everything that needs a person.
- `test_manual.py` — آزمون‌ها: «manual» — The manual queue: a person sends by hand and records the outcome.
- `test_prepare_approve.py` — آزمون‌ها: «prepare approve» — Preparing items (the dry run) and approving them. The REAL form analyser runs against local fixture pages served by a fake web.
- `test_rendering.py` — آزمون‌های «rendering» (Django TestCase)؛ اجرا: manage.py test
- `test_sending.py` — آزمون‌ها: «sending» — The send job: what is posted, what is never posted, and every limit. Local fixture forms and a fake web only.

### `backend/apps/growth_engine/outreach/tests/fixtures/forms/`

- `*.html` ×52 — دارایی/داده (نمونه: `arcaptcha.html`، `base_href.html`، `captcha_image.html`، …).

### `backend/apps/growth_engine/outreach/tests/fixtures/pages/`

- `contact_captcha.html` — صفحهٔ HTMLِ مصنوعیِ آزمون (بدونِ دادهٔ واقعی).
- `contact_extra_field.html` — صفحهٔ HTMLِ مصنوعیِ آزمون (بدونِ دادهٔ واقعی).
- `contact_login.html` — صفحهٔ HTMLِ مصنوعیِ آزمون (بدونِ دادهٔ واقعی).
- `contact_ok.html` — صفحهٔ HTMLِ مصنوعیِ آزمون (بدونِ دادهٔ واقعی).
- `neutral.html` — صفحهٔ HTMLِ مصنوعیِ آزمون (بدونِ دادهٔ واقعی).
- `rejected.html` — صفحهٔ HTMLِ مصنوعیِ آزمون (بدونِ دادهٔ واقعی).
- `thanks.html` — صفحهٔ HTMLِ مصنوعیِ آزمون (بدونِ دادهٔ واقعی).

### `backend/apps/growth_engine/sources/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — Sources: where lead data came from (LeadSource) and field-level provenance helpers.
- `apps.py` — پیکربندیِ AppConfig این اپ در Django (اپ «growth_engine/sources»).
- `models.py` — LeadSource: اطلاعاتِ یک سرنخ از کجا (و چطور) آمده است.
- `provenance.py` — کمک‌های ثبتِ منشأِ هر فیلد (provenance).

### `backend/apps/growth_engine/sources/migrations/`

- `migrations/` — 3 فایلِ مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).

### `backend/apps/growth_engine/sources/tests/`

- `__init__.py` — بستهٔ پایتون «tests» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).

### `backend/apps/ideabank/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — بستهٔ پایتون «ideabank» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `ai.py` — مسیرِ هوش مصنوعیِ «ایده بساز»: همان مسیریابِ پروژه (Ollama روی سرورِ پردازش ⇐ متیس، به ترتیبِ تنظیمِ مالک).
- `apps.py` — پیکربندیِ AppConfig این اپ در Django (اپ «ideabank»).
- `bank.py` — بانکِ ایده: ایده‌های آماده (کد) + ایده‌های خودِ فروشگاه (دیتابیس)، جست‌وجو و فیلتر، ستاره، پنهان، کپی، «ایده بساز» و شمارندهٔ استفاده.
- `catalog.py` — ثابت‌های بانکِ ایده: دسته‌ها، قالب‌ها، کانال‌ها و مسیرِ «از این ایده شروع کن» (استودیو / تقویم / تامنیل).
- `demo.py` — نمونهٔ «چغر» برای بانکِ ایده: فقط از ``docs/chagher/brand-facts-fa.md`` (شعار، سرعتِ ساختِ پیش‌نویس، لحنِ برند). هیچ قیمت و آماری ساخته نمی‌شود.
- `fill.py` — پرکردنِ جای‌گیرهای ایده از پروفایلِ فروشگاه: ``{محصول} {فروشگاه} {مخاطب} {حوزه}``.
- `formulas.py` — فرمول‌های آمادهٔ «ایده بساز» (بدونِ هوش مصنوعی): همیشه جواب می‌دهند، حتی وقتی متیس ۴۰۲ می‌دهد یا سرورِ پردازش خاموش است.
- `generator.py` — «ایده بساز»: ایده‌های تازهٔ محتوا برای این فروشگاه، با هوش مصنوعی و، وقتی نیست، با فرمول‌های آمادهٔ فارسی. (۱۲/۰۷) `IdeaPoolExhausted` (زیرکلاسِ `ValueError`) وقتی ایدهٔ تازه‌ای نمانده؛ برنامهٔ بازاریابی با آن کارِ «ایده‌ها» را «نیازمندِ شما» می‌کند.
- `guard.py` — نگهبانِ «ادعای ساختگی» برای بانکِ ایده: عدد، قیمت، درصد، آمار و ادعای تأییدنشده.
- `handoff.py` — «از این ایده شروع کن»: ایده را به استودیوی تولید محتوا، تقویمِ انتشار یا تامنیل‌ساز می‌برد؛ و ایده‌های ترندها را در بانک ذخیره می‌کند.
- `jalali.py` — تبدیلِ تاریخِ شمسی ⇄ میلادی (فقط برای مناسبت‌های ثابتِ تقویمِ شمسی).
- `models.py` — بانکِ ایده: ایده‌های خودِ فروشگاه، ستاره/پنهان و شمارندهٔ «ساخته شد از این ایده».
- `seed_base.py` — سازندهٔ ایده‌های آمادهٔ بانکِ ایده (فایل‌های ``seeds_*.py``).
- `seeds.py` — همهٔ ایده‌های آمادهٔ بانکِ ایده در یک dictِ فقط‌خواندنی (کلید ⇒ ایده). نوشته‌شده در فایل‌های ``seeds_*.py``.
- `seeds_content.py` — ایده‌های آماده: «آموزش و نکتهٔ کاربردی» و «پشت‌صحنه». بدونِ هیچ عدد، قیمت، آمار یا نتیجهٔ ساختگی؛ همه پیش‌نویس‌اند و پیش از انتشار با واقعیتِ فروشگاه تطبیق داده می‌شوند.
- `seeds_occasion.py` — ایده‌های آماده: «مناسبت‌های تقویمِ شمسی».
- `seeds_sell.py` — ایده‌های آماده: «معرفیِ محصول و خدمت» و «پیشنهادِ فروش». هیچ قیمت، درصد، تخفیف یا مهلتِ ساختگی در این‌ها نیست؛ هر جا پیشنهادِ واقعی لازم است جای خالیِ «[...]» گذاشته شده…
- `seeds_talk.py` — ایده‌های آماده: «پرسش‌وپاسخ و رفعِ تردید»، «اثبات اجتماعی» و «چالش و تعامل».
- `selftest.py` — خودآزمونِ بانکِ ایده — دو بخش، بی‌هیچ کلیکی (قرارداد: ``docs/selftests/ideabank.md``).
- `tests_api.py` — API بانکِ ایده: فهرست و فیلتر، ایده‌های خودِ فروشگاه، ستاره/پنهانِ هر فروشگاه، «ایده بساز» (هوش مصنوعی خاموش ⇒ فرمول)، «از این ایده شروع کن» (استودیو، تقویم، تامنیل)…
- `tests_bank.py` — ساز و کارِ بانک: نرمال‌سازی، جست‌وجو و فیلتر، ستاره/پنهانِ **جدا برای هر فروشگاه**، ایده‌های خودِ فروشگاه، کپی، پرکردنِ جای‌گیرها از پروفایل.
- `tests_chagher.py` — آزمونِ «چغر» (محصولِ خودِ مالک، فروشگاهِ ۳۴): ایده‌ها فقط از واقعیت‌های ``docs/chagher/brand-facts-fa.md`` و پروفایلِ فروشگاه؛ بدونِ قیمت و آمار.
- `tests_generator.py` — «ایده بساز»: مسیرِ فرمولیِ همیشه‌کارا (متیس ۴۰۲ / گرهٔ خاموش / هوش مصنوعیِ خاموش) با دلیلِ فارسی، مسیرِ هوش مصنوعی با جوابِ ساختگی و وارسیِ سخت‌گیرانه، بی‌تکراری، هدایت…
- `tests_round3.py` — دورِ سومِ «آمادگیِ بازار» (۱۲/۰۷): کلیشهٔ «بدونِ ادعای علمی یا پزشکی» در هیچ راهِ ساختنِ ایده (فرمول، کاربر، ویرایش، هوش مصنوعی) برای فروشگاهِ غیرِ سلامت نمی‌آید و `ideabank_clean` ایده‌های قدیمی را پاک می‌کند.
- `tests_seeds.py` — ایده‌های آماده: تعداد و دسته‌ها، کامل‌بودن، فارسی‌بودن، و مهم‌تر از همه **هیچ عدد/قیمت/آمار/ادعای ساختگی** در هیچ‌کدام (سنجشِ هر ایده).
- `urls.py` — مسیرهای بانکِ ایده که زیرِ /api/v1/ سوار می‌شوند.
- `views.py` — بانکِ ایده — API پنل (همه زیرِ ``stores/<id>/ideas/``، دسترسیِ «محتوا»).

### `backend/apps/ideabank/management/`

- `__init__.py` — بستهٔ پایتون «management» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).

### `backend/apps/ideabank/management/commands/`

- `__init__.py` — بستهٔ پایتون «commands» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `ideabank_clean.py` — پاک‌کردنِ کلیشهٔ بی‌ربطِ حوزه («بدونِ ادعای علمی یا پزشکی» در فروشگاهِ آبیاری) از ایده‌های ذخیره‌شده: ``manage.py ideabank_clean [--store 39] [--dry-run]`` (۱۲/۰۷؛ همان قاعدهٔ `fill.strip_irrelevant`).
- `ideabank_demo.py` — نمونهٔ «چغر». ``manage.py ideabank_demo [--store 34] [--ai] [--save] [--count 8]``
- `ideabank_selftest.py` — خودآزمونِ بانکِ ایده. ``manage.py ideabank_selftest [--live] [--store 34]``

### `backend/apps/ideabank/migrations/`

- `migrations/` — 1 فایلِ مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).

### `backend/apps/igtrends/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — بستهٔ پایتون «igtrends» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `admin.py` — ادمینِ ترندهای اینستاگرام: seed، حساب، پست، خوشهٔ ترند و اجرای اسکن.
- `apps.py` — پیکربندیِ AppConfig این اپ در Django (اپ «igtrends»).
- `clustering.py` — خوشه‌بندیِ موضوعیِ پست‌های اینستاگرام: «صفحه‌های این نیش همین الان چه می‌سازند».
- `dispatch.py` — درخواست از نودِ پردازش برای خواندنِ اینستاگرام (کارِ ig.scrape) و گرفتنِ پاسخ در دیتابیس.
- `engine.py` — امتیازدهیِ پست‌های یک صفحه و بازسازیِ خوشه‌های موضوعی، آمارِ هشتگ و آمارِ آهنگِ یک فروشگاه.
- `explain.py` — Persian sentences for the numbers: «چرا ترند است» for a topic and for a post. Pure functions.
- `ideas.py` — «ایده بساز» for an Instagram topic: a content brief (hook, what to film, outline, caption draft, hashtags) and a `TrendIdea`.
- `ingest.py` — اعمالِ یک دسته داده (از نود، درخواستِ push یا فایلِ خروجیِ اباگرام) روی دیتابیس؛ idempotent است.
- `models.py` — دادهٔ ترندِ اینستاگرام: حساب‌ها، پست‌ها (با عددها در زمان)، هشتگ، آهنگ، seedِ هر فروشگاه، خوشه‌ها و اجراهای اسکن.
- `normalize.py` — یک شکلِ یکسان برای هر چیزی که می‌رسد: دستهٔ نود، دستهٔ push و خروجیِ JSON اباگرام.
- `scoring.py` — امتیازِ ترندِ پست‌های اینستاگرام: چقدر بهتر از معمولِ صفحه است، چقدر سریع رشد می‌کند و چقدر تازه است.
- `seeds.py` — آنچه فروشگاه پایش می‌کند: صفحه‌ها (اسکن‌شونده)، هشتگ‌ها و کلیدواژه‌ها؛ در پنل ویرایش می‌شود.
- `selftest.py` — آزمونِ پذیرشِ خواننده‌ی اینستاگرام روی نودِ پردازش (برای اجرای خودکارِ خودآزماییِ نود).
- `status.py` — «نود الان می‌تواند اینستاگرام را بخواند؟ اگر نه، آدم دقیقاً چه کند»؛ فقط خواندنِ گزارشِ نود.
- `tasks.py` — تسک‌های Celery ترندهای اینستاگرام: auto_scan (اسکنِ خودکار) و sync (همگام‌سازیِ نتایجِ نود)؛ زمان‌بندی در config/settings.py.
- `testkit.py` — آزمون‌ها: «testkit» — Synthetic data for the tests of apps.igtrends: invented pages and posts in Abagram's shapes. No real person, no real post.
- `tests_api.py` — آزمون‌ها: «api» — The HTTP surface: overview, seeds, import (works with the node off), the token door, scan, briefs, settings.
- `tests_cluster.py` — آزمون‌ها: «cluster» — Topic clustering on synthetic posts (plain dicts): shared topics across pages become clusters, a lone outlier becomes a breakout, generic words do not, and the same…
- `tests_dispatch.py` — آزمون‌ها: «dispatch» — The node side as the site sees it: what the node's report means, queuing a scan, taking a finished job into the tables, the finish hook, the periodic auto scan, the node…
- `tests_ideas.py` — «ایده بساز»: the template brief is honest, the AI brief is validated, the idea lands where the content page can run it.
- `tests_ingest.py` — آزمون‌ها: «ingest» — Batches and exports into the database: cleaning, upserting, snapshots, scoring, clusters, seeds. Synthetic data only.
- `tests_scoring.py` — آزمون‌ها: «scoring» — Scoring: interactions, baseline, velocity vs baseline, growth, recency, format detection. Tables of numbers, no database.
- `tests_text.py` — آزمون‌ها: «text» — Persian caption handling: normalization, hashtags, topic terms, the hook.
- `textproc.py` — Persian-aware text handling for Instagram captions: normalization, hashtags, topic terms, and the «قلاب» (hook).
- `urls.py` — مسیرهای ترندهای اینستاگرام که زیرِ /api/v1/ سوار می‌شوند.
- `views.py` — The panel's «ترندهای اینستاگرام» tab and the token-authenticated ingest door.

### `backend/apps/igtrends/management/`

- `__init__.py` — بستهٔ پایتون «management» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).

### `backend/apps/igtrends/management/commands/`

- `__init__.py` — بستهٔ پایتون «commands» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `igtrends.py` — دستورِ manage.py igtrends: وارد کردنِ خروجی‌های اباگرام و اجرای اسکن/همگام‌سازی از خطِ فرمان.

### `backend/apps/igtrends/migrations/`

- `migrations/` — 1 فایلِ مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).

### `backend/apps/img2code/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — بستهٔ پایتون «img2code» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `admin.py` — ادمینِ تبدیل‌های تصویر به کد (Conversion).
- `apps.py` — پیکربندیِ AppConfig این اپ در Django (اپ «img2code»).
- `mapping.py` — درختِ اجزای mv2code (tree_json) ⇒ سندهای سایت‌ساز (بلوک‌های «بخش»، «ستون‌ها»، «تیتر»، «متن»، «دکمه»، «تصویر»، «فرمِ تماس»…).
- `models.py` — «تصویر به کد»: هر تبدیل یک ردیفِ ``Conversion`` است (تاریخچهٔ هر فروشگاه). فایل‌ها در ``<NM_DATA_DIR>/img2code/conv<id>/`` می‌مانند، نه در پوشهٔ وب؛ همه از راهِ APIِ…
- `netguard.py` — محافظِ نشانی برای «عکس گرفتن از صفحه»: سرورِ ما نباید بتواند به شبکهٔ داخلی (Redis، پایگاه‌داده، پنل‌های محلی، متادیتای ابر) سر بزند.
- `runner.py` — کارگرِ جدا برای «تصویر به کد»: هر کارِ سنگین در یک پردازهٔ خودش اجرا می‌شود (از services.py)، نه داخلِ worker ِ celery.
- `selftest.py` — آزمونِ پذیرشِ «تصویر به کد» (بی‌پایگاه‌داده): یک صفحهٔ کوچکِ ساختگی از آغاز تا سندِ سایت‌ساز؛ هم‌ریشهٔ ``manage.py img2code_check`` و آزمونِ خودکارِ سرورِ پردازش…
- `services.py` — «تصویر به کد»: ساختنِ تبدیل (بارگذاری یا نشانی)، اجرای پس‌زمینه با سقفِ حافظه و زمان، امتیازهای فارسی، فایل‌ها و حذف.
- `sitedraft.py` — «ساختِ صفحه در سایت‌ساز»: درختِ اجزای یک تبدیل ⇒ **پیش‌نویسِ** صفحه (Page + Design) در یک پروژهٔ سایت‌ساز که به همین فروشگاه وصل است.
- `tasks.py` — کارهای پس‌زمینهٔ «تصویر به کد»: اجرای یک تبدیل (یکی‌یکی؛ اگر قفل دست دیگری بود صبر در صف، بدونِ نگه‌داشتنِ نخِ worker) و رُفتن‌های دوره‌ای.
- `tests_api.py` — «تصویر به کد» — کارِ پس‌زمینه (پردازهٔ جدا با سقفِ حافظه/زمان)، API، مجوزِ هر فروشگاه، ساختِ پیش‌نویس در سایت‌ساز، و یک تبدیلِ واقعیِ کوچک.
- `tests_browser.py` — «تصویر به کد» — آزمونِ مرورگرِ واقعی (Playwright) روی دسکتاپ و گوشی؛ فقط وقتی اجرا می‌شود که ``IMG2CODE_BROWSER=1`` باشد (ساختِ vite سنگین است).
- `tests_chagher.py` — سنجشِ واقعی با محصولِ مالک، «چغر»: از صفحهٔ فرودِ واقعیِ فارسی عکس بگیر ⇒ تبدیل ⇒ پیش‌نویسِ سایت‌ساز ⇒ بسنج که متنِ فارسی **متنِ واقعی**، **درست‌چسبیده** و **به ترتیبِ…
- `tests_mapping.py` — «تصویر به کد» — نقشه‌بردارِ درخت ⇒ سندِ سایت‌ساز (خالص، بی‌شبکه و بی‌مرورگر) و محافظِ نشانی.
- `uidesign.py` — «باز کردن در طراحیِ UI»: درختِ اجزای یک تبدیل ⇒ یک **سندِ طراحیِ UI/UX** در «استودیوی طراحی» (فریمِ دسکتاپ + گوشی) که همان‌جا ویرایش، با نمونهٔ کلیک‌پذیر دیده و در پایان…
- `urls.py` — مسیرهای URLِ این اپ (به urls اصلی include می‌شود) (اپ «img2code»). استفاده‌کننده‌ها: config/urls.py.
- `views.py` — API ِ «تصویر به کد» (پنل › ابزارها).

### `backend/apps/img2code/management/`

- `__init__.py` — بستهٔ پایتون «management» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).

### `backend/apps/img2code/management/commands/`

- `__init__.py` — بستهٔ پایتون «commands» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `img2code_check.py` — آزمونِ پذیرشِ «تصویر به کد» روی همین سرور (بی‌پایگاه‌داده؛ فقط پوشهٔ موقت):
- `img2code_demo.py` — نمونهٔ زنده با محصولِ مالک («چغر»، فروشگاهِ ۳۴): از یک صفحهٔ فرودِ واقعی عکس می‌گیرد، تبدیل می‌کند و **پیش‌نویسِ** صفحه را در سایت‌ساز (و، اگر استودیوی طراحی روشن است…

### `backend/apps/img2code/migrations/`

- `migrations/` — 1 فایلِ مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).

### `backend/apps/inbox/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — بستهٔ پایتون «inbox» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `admin.py` — ادمینِ صندوقِ ورودی: اتصالِ کانال‌ها، تنظیمات، پروفایلِ عامل، مخاطب‌ها و ارسالِ گروهی.
- `apps.py` — پیکربندیِ AppConfig این اپ در Django (اپ «inbox»).
- `bot.py` — چه وقت هوش مصنوعی جواب می‌دهد و چه وقت آدم باید جواب بدهد.
- `broadcast.py` — ارسالِ گروهی: یک پیام به یک بخشِ مخاطبان در چند کانال، بدونِ آسیب به کسی.
- `contacts.py` — مخاطب‌ها: یک آدم با هر تعداد کانالی که استفاده کرده است.
- `demo.py` — «چغر» روی صندوق پیام: پیش‌نویسِ تنظیمات + گفتگوهای آزمایشی (علامت‌دار).
- `dispatch.py` — چسب میانِ کلیدِ کانالِ یک گفتگو و آداپتوری که می‌تواند با آن حرف بزند.
- `events.py` — وب‌هوک‌های خروجی: صندوق به سیستم‌های خودِ فروشگاه خبر می‌دهد چه شد (امضا، تلاشِ دوباره).
- `fakes.py` — سرورهای جعلیِ پلتفرم برای آزمون: HTTP واقعی روی localhost و بدونِ mock.
- `files.py` — پیوست‌های کانال‌هایی که این اپ دارد، برای جریانِ رسیدِ پرداخت.
- `followups.py` — پیگیری‌های زمان‌بندی‌شده، یادآوریِ پرداخت و ارسالِ نظرسنجی — در یک اجراکننده.
- `guides.py` — محتوای صفحه‌های اتصال: هر کانال چه می‌خواهد، گام‌به‌گام و به فارسی.
- `hours.py` — ساعتِ کاری: یک تعریف که ربات، ساعتِ SLA و رابط مشترکاً استفاده می‌کنند.
- `ingest.py` — یک دروازه برای هر پیامِ ورودی: وب‌هوک، poller، ویجت، پیامک و API.
- `models.py` — مدل‌های صندوقِ یکپارچهٔ شبکه‌های اجتماعی (آنچه apps.customers ندارد): اتصال کانال، تنظیمات، پروفایل عامل، مخاطب، بخش، ارسال گروهی، پیگیری و …
- `norm.py` — یکدست‌سازهای کوچک و کسل‌کننده که باعث می‌شوند دو کانال یک آدم شوند.
- `owed.py` — «چه کسی منتظرِ جواب است؟»: یک تعریف که همهٔ عددهای صفحه استفاده می‌کنند.
- `publicurl.py` — نشانیِ عمومی که دنیای بیرون با آن به این سایت می‌رسد (برای وب‌هوک‌ها و لینک‌ها).
- `replies.py` — هر چیزی که آدم (یا سیستم) در یک گفتگو می‌نویسد: پاسخ، یادداشت، انتقال و بستن.
- `segments.py` — Segments: a saved question about contacts («مشتریِ دائمی»).
- `serializers.py` — شکل‌های JSON APIِ صندوق (دیکشنری‌های ساده، در یک جا ساخته می‌شوند).
- `shared.py` — شمارنده‌ها و پرچم‌هایی که باید در همهٔ پروسه‌های worker یکسان باشند.
- `signals.py` — کارهایی که باید انجام شود، از هر دری که پیام آمده باشد.
- `sla.py` — ساعتِ SLA: مشتری تا چه مدت حق دارد منتظرِ آدم بماند.
- `sms_gateway.py` — پل میانِ صندوقِ یکپارچه و دروازهٔ گوشیِ apps.mobile.
- `surveys.py` — نظرسنجیِ رضایت پس از بسته‌شدنِ گفتگو.
- `tasks.py` — تسک‌های Celery صندوق؛ همه امنِ اجرای دوباره و اجرای دیرهنگام‌اند.
- `team.py` — تیم: چه کسی می‌تواند گفتگو بگیرد، گفتگوی بعدی به که می‌رسد و سرعتِ هر نفر.
- `tests_adapters.py` — آزمون‌ها: «adapters» — Channel adapters against fake platform servers (real HTTP on localhost).
- `tests_api.py` — آزمون‌ها: «api» — The panel API: list/thread/reply, permissions, channels, CRM, broadcasts, stats.
- `tests_base.py` — آزمون‌ها: «base» — Shared fixtures for the inbox tests. No test here touches the network except `FakePlatform`, a real HTTP server on 127.0.0.1 speaking each platform's format.
- `tests_bot.py` — آزمون‌ها: «bot» — The AI bot's gate and handoff: keywords, off hours, low confidence, data policy.
- `tests_core.py` — آزمون‌ها: «core» — The inbox's core rules: doors, contacts, assignment, presence, SLA, reopening.
- `tests_crm.py` — آزمون‌ها: «crm» — Segments and broadcasts: rules, preview, owner approval, opt-out, rate limits.
- `tests_demo.py` — آزمون‌ها: «demo» — The Chagher draft setup, the node self-test, and the guards that keep both honest.
- `tests_dev.py` — آزمون‌ها: «dev» — Outgoing webhooks (signing, retry, SSRF) and the public API (keys, scopes, sandbox).
- `tests_files.py` — آزمون‌ها: «files» — A payment slip photo sent on Bale / Rubika / WhatsApp reaches the receipt flow.
- `tests_fixes.py` — آزمون‌ها: «fixes» — The second round: what the review of the live inbox found, each with the test that would have caught it.
- `tests_fixes2.py` — آزمون‌ها: «fixes2» — The third round: what the second review of the live inbox found, each with the test that would have caught it.
- `tests_followups.py` — آزمون‌ها: «followups» — Follow-ups, payment reminders and the satisfaction survey.
- `tests_sms.py` — آزمون‌ها: «sms» — SMS through the owner's phones: sending, receiving, and the privacy rules.
- `tests_tasks.py` — آزمون‌ها: «tasks» — The Celery side: polling claims, health sweep, ticks - all runnable twice and late.
- `tests_widget.py` — آزمون‌ها: «widget» — The site-chat widget: public endpoints, sessions, origins, limits, the script.
- `urls.py` — مسیرهای URLِ این اپ (به urls اصلی include می‌شود) (اپ «inbox»). استفاده‌کننده‌ها: config/urls.py.
- `views_channels.py` — صفحه‌های اتصالِ کانال (API) و دروازه‌های ورودیِ پلتفرم‌هایی که به ما POST می‌کنند.
- `views_conversations.py` — APIِ صندوقِ سه‌ستونه: فهرست، رشته پیام، پاسخ، یادداشت، انتقال، بستن و پیگیری.
- `views_crm.py` — CRM: مخاطب‌ها، بخش‌ها، ارسال‌های گروهی و پیگیری‌ها.
- `views_dev.py` — بخشِ توسعه‌دهنده‌ها: وب‌هوک‌های خروجی، API مستند و خودِ APIِ عمومی.
- `views_team.py` — تیم، حضور (presence)، تنظیمات و عددهایی که سرپرستِ تیم می‌خواند.
- `views_widget.py` — APIِ عمومیِ ویجتِ چتِ سایت (/api/v1/widget/<کلید>/…) و اسکریپتِ آن.

### `backend/apps/inbox/adapters/`

- `__init__.py` — Adapter registry: channel key -> adapter class.
- `base.py` — قراردادِ کوچکی که هر کانالِ پیام‌رسان رعایت می‌کند (Adapter، Incoming، خطاها).
- `eitaa.py` — آداپتورِ API ربات ایتا (ایتایار).
- `rubika.py` — آداپتورِ API ربات روبیکا.
- `sms.py` — پیامک از طریقِ گوشی‌های جفت‌شدهٔ مالک (apps.mobile).
- `tgcompat.py` — آداپتورِ APIهای ربات هم‌شکلِ تلگرام: خودِ تلگرام و بله.
- `webchat.py` — ویجتِ چتِ سایت: چیزی برای تحویل ندارد (مشتری خودش می‌خواند).
- `whatsapp.py` — واتس‌اپ Business Cloud API (متا) — به‌طورِ پیش‌فرض خاموش.

### `backend/apps/inbox/docs/`

- `api-fa.md` — API و وب‌هوکِ صندوق پیام

### `backend/apps/inbox/management/`

- `__init__.py` — بستهٔ پایتون «management» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).

### `backend/apps/inbox/management/commands/`

- `__init__.py` — بستهٔ پایتون «commands» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `seed_inbox_demo.py` — دستورِ manage.py seed_inbox_demo: تنظیمِ پیش‌نویسِ صندوق با گفتگوهای آزمایشیِ علامت‌دار.

### `backend/apps/inbox/migrations/`

- `migrations/` — 4 فایلِ مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).

### `backend/apps/inbox/widget/`

- `widget.js` — ویجت گفتگوی سایت - یک اسکریپت، بدون وابستگی. نصب: <script src="https://<نشانی-سرویس>/api/v1/widget/<کلید>.js" async></script> همهٔ چیزهایی که لازم دارد از همین آدرس…

### `backend/apps/insight_hooks/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: چسبِ NM به «کنترل بازدید و بازخورد مارکتینگ» (nm_insight)، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — اتصالِ NM به «کنترل بازدید و بازخورد مارکتینگ»: رویدادها، آداپتورهای پیام، ردیاب در سایت‌های منتشرشده.
- `ab_api.py` — API ِ پنل برای «آزمایش A/B» (فقط کارکنان): ساخت، ویرایش، شروع/توقف و نتیجه با جملهٔ فارسیِ «هنوز کافی نیست / برنده: …».
- `adapters.py` — آداپتورهای NM برای nm_insight: هشدارِ تلگرام (از راهِ egress)، یادآوریِ پیامکی (دروازهٔ apps.mobile) و ایمیلی، لغوِ دریافت؛ پیش‌فرضِ همه خاموش.
- `apps.py` — پیکربندیِ اپِ جنگوی `insight_hooks`؛ هنگامِ بالا آمدن سیگنال‌های رویدادها و ساختِ پیش‌فرض‌ها را وصل می‌کند.
- `events.py` — رویدادهای کسب‌وکارِ NM (ثبت‌نام، ورود، ساختِ فروشگاه، انتخابِ پلن، شروعِ پرداخت، خرید، استفاده از قابلیت) که به صفِ nm_insight می‌روند؛ هرگز استثنا نمی‌اندازند.
- `seed.py` — قیف‌های فروشِ NM، سه قانونِ هشدار و یک قانونِ یادآوریِ غیرفعال؛ بعد از `migrate nm_insight` و با `manage.py insight_seed`.
- `sites.py` — ردیابِ بازدید در سایت‌های منتشرشدهٔ سایت‌ساز از راهِ nginxِ هر سایت (پراکسیِ هم‌مبدأِ /insight/، پیشوندِ مسیر، تزریقِ اسکریپت).
- `tasks.py` — تسک‌های Celery: فلاشرِ آرامِ رویدادها (دسته‌های ۵۰ تایی با مکث، چون SQLite یک نویسنده دارد) و «پرداختِ ناتمام ⇒ سبدِ رهاشده» برای یادآوری.
- `tests_ab.py` — آزمون‌های «insight_hooks» — موضوع: API ِ آزمایش A/B پنل و سرو از راهِ ردیاب.
- `tests_adapters.py` — آزمون‌های «insight_hooks» — موضوع: آداپتورهای تلگرام/پیامک/ایمیل/لغوِ دریافت.
- `tests_base.py` — پایهٔ مشترکِ آزمون‌های اتصال (InsightCase: nm_insight روشن، صفِ حافظه‌ای).
- `tests_clean_review.py` — آزمونِ فرمانِ `insight_clean_review_rows`: فقط ردیف‌های آزمونِ بازبین پاک می‌شوند، بازدیدکنندهٔ واقعی و دارای کاربر دست‌نخورده می‌ماند، دوباره‌اجراپذیر. از minors-fix: ردیفِ «صفحهٔ سایت» (`nm_insight_page`) ِ بی‌رویدادِ مسیرِ آزمون هم پاک می‌شود و صفحه‌ای که هنوز نمونهٔ سرعتِ واقعی دارد می‌ماند.
- `tests_events.py` — آزمون‌های «insight_hooks» — موضوع: رویدادهای ثبت‌نام، ورود، فروشگاه، پلن، پرداخت، قابلیت، پرداختِ ناتمام.
- `tests_legal.py` — آزمون‌های «insight_hooks» — موضوع: هم‌خوانیِ متنِ «سیاست کوکی‌ها» و «آمار بازدید» سایتِ عمومی (`website/lib/legal.ts`) با کوکی‌هایی که nm_insight واقعاً می‌گذارد.
- `tests_legal_text.py` — آزمونِ اینکه متنِ سیاستِ حریم و کوکی‌ها در `website/lib/legal.ts` با رفتارِ واقعیِ ردیاب می‌خواند (نامِ کوکی‌ها، دو سال، IP هش‌شده، ضبطِ نشستِ خاموش) و هیچ ادعای نادرست یا واژهٔ رضایت/انصراف ندارد.
- `tests_sites.py` — آزمون‌های «insight_hooks» — موضوع: متنِ nginxِ ردیاب در سایت‌های منتشرشده.
- `tests_wiring.py` — آزمون‌های «insight_hooks» — موضوع: تنظیمات، middleware، آدرس‌ها، Celery، ادمین، پیوندِ پنل، بذرِ پیش‌فرض‌ها.
- `urls.py` — مسیرهای API ِ آزمایش A/B پنل زیرِ `/api/v1/insight/ab/` (فقط کارکنان).

### `backend/apps/insight_hooks/management/`

- `__init__.py` — فرمان‌های مدیریتیِ اپِ insight_hooks.

### `backend/apps/insight_hooks/management/commands/`

- `__init__.py` — فرمان‌های `manage.py insight_seed`، `insight_check` و `insight_overhead`.
- `insight_check.py` — `manage.py insight_check`: وضعیتِ اتصال (بسته، middleware، آدرس‌ها، ردیس، جدول‌ها، GeoIP، زمان‌بندی، کلیدهای خاموش) را یک‌جا می‌گوید.
- `insight_clean_review_rows.py` — `manage.py insight_clean_review_rows [--apply]`: پاک‌کردنِ ردیف‌های آزمونِ بازبین (utm_campaign=rvreview1203 و رویدادهای /sites/rvtest/) از آمارِ بازدید؛ بدونِ --apply فقط می‌شمارد. از minors-fix: ردیفِ «صفحهٔ سایت» (`nm_insight_page`) ِ مسیرِ آزمون که دیگر رویداد/نمونهٔ سرعتی ندارد هم پاک می‌شود (`counts['pages']`).
- `insight_overhead.py` — `manage.py insight_overhead`: سربارِ middleware روی پشتهٔ واقعیِ NM، با و بدونِ آن (قبل/بعد).
- `insight_seed.py` — `manage.py insight_seed`: ساختِ قیف‌ها و قانون‌های پیش‌فرضِ کنترل بازدید (idempotent).

### `backend/apps/jobs/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — بستهٔ پایتونیِ «jobs»؛ جز علامتِ بسته بودن چیزِ دیگری در این فایل نیست.
- `admin.py` — ثبتِ مدل‌های اپِ «jobs» در ادمینِ جنگو (/admin/): Job.
- `apps.py` — پیکربندیِ اپِ «کارها و صفِ پردازش» (jobs).
- `cancellation.py` — لغوِ واقعیِ کار: فقط پنهان‌کردنِ چرخنده نیست؛ تسکِ Celery و کارِ گره هم متوقف می‌شود.
- `health.py` — سلامتِ سیستم (فاز ۱۸ — پایش): نماهای live/ready/metrics و سنجه‌های «آیا سیستم واقعاً کار می‌کند؟».
- `machine.py` — ماشینِ حالتِ کار: حالت‌هایی که یک کارِ تولید می‌تواند داشته باشد و گذارهای مجاز بینِ آن‌ها.
- `metrics.py` — ثبتِ مدتِ واقعیِ هر رندر (برای تخمینِ زمان و گزارش).
- `models.py` — مدلِ Job: یک کارِ تولید (تحلیل، کپشن، تصویر، ویدیو، صدا، انتشار) با وضعیت، پیشرفت، نتیجه و خطا.
- `resume.py` — ازسرگیریِ کارِ پارک‌شده پس از اینکه آدمی جواب داد (تأیید یا پاسخ به پرسش).
- `retry.py` — «پردازشِ دوباره» برای کارهای فروشگاه (Job) که ناموفق شده‌اند یا لغو شده‌اند.
- `inflight.py` — برگهٔ «در حالِ انجام» برای تسک‌هایی که ردیفِ Job ندارند (موشن، آتلیه، ادیتورِ عکس، خروجیِ سند): کارگرِ صف که پس از به‌روزرسانی برگشت، کارِ نیمه‌کاره را دوباره می‌فرستد.
- `tests_inflight.py` — آزمونِ همین: کارِ قطع‌شده برمی‌گردد، کارِ تمام‌شده نه، و کاری که کارگر را می‌اندازد دور نمی‌زند.
- `serializers.py` — سریالایزرهای DRF اپِ «jobs»: تبدیلِ مدل‌ها به JSON و اعتبارسنجیِ ورودیِ API (JobSerializer).
- `services.py` — کمکی‌های صف: اجرای تسکِ Celery، یا شکستِ صادقانه و فوری وقتی نمی‌شود اجرا کرد.
- `staleness.py` — تشخیص و جمع‌آوریِ کارهای «مرده» (QUEUED/RUNNING که صاحبِ زنده ندارند).
- `stream.py` — ارسالِ زندهٔ پیشرفتِ کار به پنل (SSE) به‌جای اینکه پنل هر ۲٫۵ ثانیه بپرسد.
- `tests.py` — آزمونِ فهرستِ کارها، جمع‌کردنِ کارهای مرده، لغو و dispatch ِ صف.
- `tests_aisetup.py` — آزمونِ انتخابِ موتور برای هر قابلیت و آنچه لانچر با آن می‌کند.
- `tests_cancellation.py` — آزمونِ اینکه لغو باید اعتبار را برگرداند.
- `tests_health.py` — آزمونِ پایش (فاز ۱۸).
- `tests_machine.py` — آزمونِ ماشینِ حالت و دو حرکتی که برای جلوگیری از آن‌ها ساخته شده.
- `tests_metrics.py` — آزمونِ اندازه‌گیریِ رندرها تا فاز ۰٫۵ به حافظهٔ کسی وابسته نباشد.
- `tests_retry.py` — «پردازشِ دوباره» برای کارهای فروشگاه (apps.jobs.retry).
- `tests_store_filter.py` — `GET /api/v1/jobs/?store=<id>`: فقط کارهای همان فروشگاه؛ فروشگاهِ بیگانه یا مقدارِ خراب ⇒ فهرستِ خالی (نه نشتِ داده و نه ۵۰۰).
- `tests_stream.py` — آزمونِ پیشرفتِ زندهٔ کار و سقفی که جلوی از کار افتادنِ سایت را می‌گیرد.
- `urls.py` — مسیرهای HTTP اپِ «jobs» (پیشوند: /api/v1/): 9 مسیر؛ هر مسیر به یک نما در views.py وصل است.
- `views.py` — نماهای HTTP/API اپِ «jobs» (DRF): JobDetailView، JobListView، JobCancelView، JobRetryView. مسیرها در urls.py به این نماها وصل می‌شوند.
- `views_approval.py` — نیمهٔ انسانیِ تولیدِ تدریجی: تأیید، رد، بازتولید و تغییرِ حالتِ یک کار.
- `queue_overview.py` — نمای کاملِ «صفِ تولید»: کارهای منتظرِ سرورِ پردازش/در حالِ ساختِ فروشگاه از همهٔ بخش‌ها (موشن، پوستر، صدا، شخصیت، طراحی، صفِ پردازش)؛ کارِ شخصیتِ برند با `compute_uid` یک‌بار شمرده می‌شود (۱۲/۰۷). (۱۲/۰۷) کارِ پردازشیِ هم‌امضا (`request_hash`) با ردیفِ دامنه‌ای (مثلاً «گوینده») دوباره نمی‌آید و کارهای بی‌صاحبِ هم‌امضا یک ردیف‌اند؛ شمارش = کارهای یکتا.
- `tests_queue_overview.py` — آزمونِ نمای صفِ تولید: شمارشِ بی‌دوباره‌شماری، جداییِ فروشگاه‌ها و API. و حذفِ کارِ بی‌صاحبِ هم‌امضا (`QueueRound4Tests`).

### `backend/apps/jobs/management/`

- `__init__.py` — بستهٔ پایتونیِ «management»؛ جز علامتِ بسته بودن چیزِ دیگری در این فایل نیست.

### `backend/apps/jobs/management/commands/`

- `__init__.py` — بستهٔ پایتونیِ «commands»؛ جز علامتِ بسته بودن چیزِ دیگری در این فایل نیست.
- `aimode.py` — python manage.py aimode — چه چیزی را لانچر باید بالا بیاورد (حالتِ هوش مصنوعیِ این ماشین).
- `aisetup.py` — python manage.py aisetup — یک بار می‌پرسد این ماشین کدام موتورها را اجرا می‌کند و تنظیمات را می‌نویسد.
- `benchmark.py` — python manage.py benchmark — گزارشِ فازِ ۰٫۵ از روی ردیف‌های اندازه‌گیری‌شده.
- `checkmodels.py` — python manage.py checkmodels — آیا مدل‌هایی که پروژه می‌خواهد واقعاً نصب‌اند؟
- `doctor.py` — چرا کار نمی‌کند؟ — یک گزارش از همه‌چیزِ این سیستم، در یک اجرا.
- `schemadoc.py` — `python manage.py schemadoc` — نقشه‌ی واقعی دیتابیس را از خود مدل‌ها می‌نویسد.
- `selftest.py` — python manage.py selftest — همهٔ قابلیت‌های هوش مصنوعی را سرتاسری و بدونِ مدل اجرا می‌کند.
- `whisperbench.py` — python manage.py whisperbench — کدام مدلِ Whisper برای این ماشین مناسب است؟ (اندازه بگیر، حدس نزن).

### `backend/apps/jobs/migrations/`

- `migrations/` — 9 فایلِ مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).

### `backend/apps/looks/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — بستهٔ پایتونیِ «looks»؛ جز علامتِ بسته بودن چیزِ دیگری در این فایل نیست.
- `aliases.py` — نام‌های مستعارِ سبک‌ها (هم‌معنی‌ها) — از InstAI برداشته و برای تبلیغِ فروشگاه تطبیق داده شده.
- `apps.py` — پیکربندیِ اپِ Django «looks»: نام، برچسب و (در صورتِ وجود) کارهای هنگامِ بالا آمدنِ اپ.
- `builtin_styles.py` — سبک‌های داخلی (بخشِ اولِ کتابخانهٔ سبک تصویر) — از InstAI برداشته و برای تبلیغِ فروشگاه تطبیق داده شده.
- `builtin_themes.py` — تم‌های رنگیِ داخلی — از InstAI برداشته و برای تبلیغِ فروشگاه تطبیق داده شده.
- `compose.py` — ساختنِ دستورِ تصویر از یک «سبک» برای هر نوعِ تبلیغ.
- `fit.py` — برازندگیِ هر سبک برای تبلیغِ فروشگاه: کدام تبلیغ، آیا برای عکسِ محصولِ واقعی مجاز است، و پیشنهادِ سبک برای هر نوعِ کسب‌وکار.
- `library.py` — کتابخانهٔ «سبک تصویر» (۱۱۶ سبک + ۲۴ تمِ رنگی): ثبت‌نامِ فقط‌خواندنی در کد، جست‌وجو، فیلتر و ردیفِ عمومیِ API.
- `preview_svg.py` — ساختِ پیش‌نمایشِ SVGِ هر سبک — از InstAI برداشته و تطبیق داده شده.
- `samples.py` — تصویرِ نمونهٔ واقعیِ هر سبک: یک موضوعِ ثابتِ بی‌طرف (یک بطریِ ساده، نه آدم) با FLUX روی سرورِ پردازش.
- `schema.py` — کتابخانهٔ «سبک تصویر»: واژگان و نرمال‌کننده‌ها.
- `selftest.py` — خودآزمونِ «سبک تصویر» روی سرورِ پردازش: یک تصویرِ نمونهٔ ۵۱۲×۵۱۲ از یک سبک (همان مسیرِ ساختِ تصویرِ نمونهٔ سبک‌ها).
- `style_base.py` — ساختارِ پایهٔ تعریفِ یک سبک — از InstAI برداشته و تطبیق داده شده.
- `style_meta.py` — فراداده (برچسب، دسته و ...) سبک‌ها — از InstAI برداشته و تطبیق داده شده.
- `styles_more.py` — سبک‌های بیشتر (بخشِ دومِ کتابخانهٔ سبک تصویر) — از InstAI برداشته و تطبیق داده شده.
- `tasks.py` — کارِ Celery ِ «سبک تصویر»: هر ۵ دقیقه (beat) بدونِ دخالتِ کسی
- `tests_api.py` — API ِ «سبک تصویر» زیرِ /api/v1/looks/: فهرستِ ۱۱۶ سبک با نمونهٔ رنگی، فیلتر، جزئیات، تم‌ها، compose (سبکِ …
- `tests_compose.py` — ساختنِ دستورِ تصویر از سبک: عکسِ محصول فقط «صحنه و نور»، پوستر دستورِ کامل، پس‌زمینه بدونِ آدم، سبکِ نامناسب …
- `tests_integration.py` — «سبک تصویر» در کارِ واقعی: دستورِ استودیوی تصویر، پس‌زمینهٔ هوش مصنوعیِ تامنیل، پالتِ تم‌ها در تامنیل …
- `tests_library.py` — کتابخانهٔ «سبک تصویر»: ۱۱۶ سبک + ۲۴ تم، کامل‌بودنِ داده‌ها، آزمونِ مجوز (نامِ استودیو/برند/هنرمند در هیچ …
- `tests_samples.py` — تصویرِ نمونهٔ واقعیِ سبک‌ها: دسته‌های ۱۲تایی در صفِ ماندگار، گرهٔ خاموش، برداشتنِ نتیجه، تصویرِ خراب، دستورِ …
- `urls.py` — مسیرهای HTTP اپِ «looks» (پیشوند: /api/v1/): 10 مسیر؛ هر مسیر به یک نما در views.py وصل است.
- `views.py` — «سبک تصویر» — API ِ پنل (همه زیرِ ``/api/v1/looks/``؛ خواندن برای هر کاربرِ واردشده).

### `backend/apps/marketing/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — بستهٔ پایتون «marketing» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `admin.py` — ادمینِ صندوقِ سرنخ‌های سایتِ عمومی (Lead).
- `apps.py` — پیکربندیِ AppConfig این اپ در Django (اپ «marketing»).
- `crm.py` — سرنخ ⇐ مشتری ⇐ آغاز به کار ⇐ پشتیبانی ⇐ نگهداشت، به‌صورتِ یک چیز (فاز ۲۶).
- `event_views.py` — دریافتِ رویدادها از سایتِ عمومی (ingest).
- `events.py` — آنالیتیکسِ درون‌خانگی: ثبتِ رویدادهای بازدید/کنش بدونِ سرویس بیرونی.
- `funnel.py` — قیفِ بازاریابی از روی رویدادهای واقعی.
- `gtm.py` — مشتری‌ها از کجا می‌آیند و به کسانی که آن‌ها را آورده‌اند چه بدهکاریم (فاز ۲۶).
- `intelligence.py` — «کدام Campaign/Channel/محتوا/Plan مشتری آورد». Phase 26's DoD.
- `models.py` — مدل‌های سرنخ‌های سایتِ عمومی و رویدادهای بازاریابی.
- `serializers.py` — اعتبارسنجیِ ورودیِ فرمِ سرنخ.
- `tests.py` — آزمون‌های «tests» (Django TestCase)؛ اجرا: manage.py test
- `tests_crm.py` — آزمون‌ها: «crm» — Lead → Customer → Onboarding → Support → Retention, as one thing. Phase 26.
- `tests_events.py` — آزمون‌های «events» (Django TestCase)؛ اجرا: manage.py test
- `tests_gtm.py` — آزمون‌ها: «gtm» — GTM: attribution that does not move, and payouts nothing automatic touches.
- `tests_website_guard.py` — آزمون‌ها: «website guard» — The public website must never send a visitor's browser to a loopback address.
- `urls.py` — مسیرهای API بازاریابی: رویدادها، CRM و بررسیِ کدِ معرفی/تبلیغ (GTM)؛ کدِ معرفی پیش از ساختِ حساب بررسی می‌شود. استفاده‌کننده‌ها: config/urls.py.
- `views.py` — نقطهٔ عمومیِ دریافتِ سرنخ از سایت.
- `views_gtm.py` — APIهای GTM (کدِ معرفی/تبلیغ) — فاز ۲۶.

### `backend/apps/marketing/migrations/`

- `migrations/` — 3 فایلِ مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).

### `backend/apps/mascot/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — بستهٔ پایتونیِ «mascot»؛ جز علامتِ بسته بودن چیزِ دیگری در این فایل نیست.
- `admin.py` — ثبتِ مدل‌های اپِ «mascot» در ادمینِ جنگو (/admin/): Mascot، MascotRender.
- `apps.py` — پیکربندیِ اپِ Django «mascot»: نام، برچسب و (در صورتِ وجود) کارهای هنگامِ بالا آمدنِ اپ.
- `models.py` — ماسکوتِ برند (پنل › فروشگاه › محتوا): یک شخصیتِ کارتونیِ ثابت که با کد کشیده می‌شود؛ در همهٔ پست‌ها، استوری‌ها و تامنیل‌ها دقیقاً یکی است.
- `selftest.py` — خودآزمونِ قطعیِ ماسکوت (فقط پردازنده؛ بدونِ دیتابیس، بدونِ سرورِ پردازش، بدونِ هوش مصنوعی).
- `services.py` — منطقِ ماسکوت: ساخت و ویرایشِ شخصیت، قفل، رندرِ کَش‌دار (پست/استوری، استیکر، برگهٔ مدل)، ثبت در کتابخانهٔ ادیتورِ عکس، بررسیِ ثبات.
- `tests_api.py` — API ِ ماسکوت: ساخت از نقش و رنگ‌های برند، قفل و نسخه، پیش‌نمایش، رندرِ کَش‌دار (۴ اندازه)، استیکر، برگهٔ مدل، …
- `tests_engine.py` — موتورِ ماسکوت: هویت به‌صورتِ داده، ۲۹ ژست، ۸ حالت، ۱۷ پس‌زمینه، ۴ اندازه، استیکر، برگهٔ مدل، کلیدِ رنگ، …
- `tests_integration.py` — ماسکوت ⇄ بقیهٔ NM: تامنیل‌ساز (استیکرِ شفاف = سوژهٔ آماده، بدونِ حذفِ پس‌زمینه)، کتابخانهٔ ادیتورِ عکس، …
- `urls.py` — مسیرهای HTTP اپِ «mascot» (پیشوند: /api/v1/): 12 مسیر؛ هر مسیر به یک نما در views.py وصل است.
- `views.py` — ماسکوت — API پنل (همه زیرِ ``stores/<id>/mascot/``).

### `backend/apps/mascot/engine/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — موتورِ ماسکوتِ برند: آدمک‌چوبیِ کدمحور (فقط Pillow؛ بدونِ GPU و بدونِ هوش مصنوعی). منبع: InstAI instai/render/stick (نگاه کنید به «SOURCE» در هر ماژول).
- `brand.py` — ماسکوتِ فروشگاه: نقش‌های آماده (مربی، فروشنده، آشپز، پیک، مشاور) و ساختنِ spec از رنگ‌های برند.
- `compose.py` — ساختِ تصویر از ماسکوت: پست و استوری با پس‌زمینه، حبابِ گفتار، کپشن، استیکرِ شفاف، برگهٔ مدل و برگهٔ نمونه.
- `copy_guard.py` — متنِ حباب و کپشنِ ماسکوت: نگهبانِ ادعا + جمله‌های پیشنهادیِ بی‌ادعا.
- `parts.py` — قطعه‌های آدمک‌چوبی (فقط Pillow): بدن، سر، دست و پا، چهره، کلاه، شال، وسیله‌ها، شستِ «👍» و نشانِ لوگو روی سینه.
- `poses.py` — ژست‌های ماسکوت (قابِ ثابت) و برچسب‌های بازاریابیِ هر ژست.
- `qa.py` — بررسیِ ثباتِ ماسکوت («کلیدِ رنگ»): آیا هر رنگِ امضای شخصیت در تصویر دیده می‌شود؟
- `rig.py` — اسکلتِ شخصیت (قطعه‌های لایه‌ای با لولا، سلسله‌مراتبِ پدر و فرزند و ترتیبِ عمق) و ریاضیاتِ تبدیل — فقط برای «یک قابِ ثابت».
- `scenes.py` — پس‌زمینه‌های ماسکوت: ۴ صحنهٔ بازاریابی (پیشخوانِ فروشگاه، سالنِ باشگاه، میزِ آشپزخانه، رنگِ برند) + ۱۳ صحنهٔ آمادهٔ InstAI. فقط Pillow؛
- `spec.py` — هویتِ ماسکوت (شخصیتِ ثابتِ برند) به‌صورتِ داده.
- `stage.py` — کشیدنِ یک شخصیت در یک ژست روی بومِ شفاف (یک قابِ ثابت).
- `text.py` — متنِ فارسی روی تصویرِ ماسکوت (حباب، کپشن، برگهٔ مدل) با موتورِ تایپوگرافیِ تامنیل‌ساز.

### `backend/apps/mascot/management/`

- `__init__.py` — بستهٔ پایتونیِ «management»؛ جز علامتِ بسته بودن چیزِ دیگری در این فایل نیست.

### `backend/apps/mascot/management/commands/`

- `__init__.py` — بستهٔ پایتونیِ «commands»؛ جز علامتِ بسته بودن چیزِ دیگری در این فایل نیست.
- `mascot_demo.py` — «ماسکوت» را با رنگ‌ها و لوگوی واقعیِ یک فروشگاه امتحان می‌کند (فقط می‌خواند؛ هیچ ردیفی در دیتابیس و هیچ عکسی در کتابخانه نمی‌سازد).
- `mascot_selftest.py` — خودآزمونِ قطعیِ ماسکوت (فقط پردازنده): همهٔ ژست‌ها × ۴ اندازه؛ کدِ خروج ۱ اگر چیزی رد شد.

### `backend/apps/mascot/migrations/`

- `migrations/` — 1 فایلِ مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).

### `backend/apps/mktplan/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — بستهٔ پایتون «mktplan» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `ai.py` — پولیشِ متنِ پیش‌نویس‌ها با هوش مصنوعی — به ترتیبِ تنظیمِ مالک: اول گرهٔ پردازش (Ollama روی GPU)، بعد متیس.
- `apps.py` — پیکربندیِ AppConfig این اپ در Django (اپ «mktplan»).
- `clock.py` — تاریخ و ساعتِ برنامه (وقتِ تهران، تقویمِ شمسی).
- `errors.py` — (۱۲/۱۳) متنِ خطای نمایشی: خطای خامِ انگلیسی ⇒ جملهٔ فارسی (`public_text`، `is_technical`، الگوهای `KNOWN`)؛ برای پیام/خطای کار و یادداشتِ پیوندها؛ متنِ خام فقط در لاگ.
- `pace.py` — (۱۲/۱۳) تقویمِ زنده: `catch_up` (کارِ منتظرِ تاریخ‌گذشته به امروز و بعد)، `settle_store`/`settle_all` (برنامه‌های یک فروشگاه پشتِ سرِ هم، «دو هفته» اول)، `overlaps` (برای verify)؛ از تیکِ پس‌زمینه و گامِ `calendar`.
- `drafts.py` — پیش‌نویسِ متنی بدونِ هوش مصنوعی — فقط از واقعیت‌های فروشگاه (``facts.store_facts``) و قالب‌های بی‌ادعا. (۱۲/۱۳) دورِ تازه با قلاب/زاویه/پیامکِ دیگر (`_CYCLE_HOOKS`، `CYCLE_SHIFT`، `sms_text`)، `norm_text` و `freshen` (متنِ دورِ قبل تکرار نشود)، `before_after` («قبل و بعد»ِ واقعی)، `who_line` («برای چه کسی؟» کامل). (۱۲/۰۷) ریلز: بازه‌های زمانیِ بی‌حفره، بدنهٔ «چطور شروع کنم؟» (`_start_beat`)، «X یعنی …» به‌جای پرسشِ دوبارهٔ قلاب (`_what_is`)، «گروه‌های اصلی» (`_groups_beat`)، فعلِ فراخوانِ گفتنی از `cta_verb`، و `profile_review_draft` (بازبینیِ پروفایل در دورِ دوم)؛ `_story_beat` پرسشِ بی‌پاسخِ استوری را با بندِ کاملِ جوابش می‌آورد و ریلزِ «اعتراض» تا سه جملهٔ پاسخ را بند می‌کند.
- `facts.py` — واقعیت‌های فروشگاه برای ساختِ برنامه — فقط از چیزهایی که خودِ فروشگاه در NM ثبت کرده.
- `guide.py` — «راهنمای آزمونِ بخش‌ها» — برای هر بخشِ پنل، به بهترین ترتیب: کجاست، چه چیزی را بزنید، چه باید ببینید، چه چیزی منتظرِ سرورِ پردازش است.
- `kinds.py` — نوع‌های کارِ برنامه و پیوندشان به بخش‌های پنل.
- `lines.py` — برنامهٔ «خط‌های محصول»: برای هر خطِ اصلیِ کالا (دسته‌بندیِ پرمحصول) یک پوستر، یک ریلزِ کوتاه، یک کپشنِ هشتگ‌دار و یک کاتالوگ؛ فقط از دادهٔ ثبت‌شدهٔ همان دسته.
- `models.py` — برنامهٔ بازاریابیِ فروشگاه + گزارشِ ایرادِ آزمون.
- `planner.py` — سازندهٔ «برنامهٔ بازاریابی» — یک برنامهٔ دو‌هفته‌ای عمومی برای هر فروشگاه (۱۲/۱۳: نامِ دور با رقمِ فارسی)؛ `start_next_cycle` (۱۲/۰۷): «دورِ بعد» برنامهٔ فعلی را بایگانی (`starter-<n>`) و برنامهٔ دوهفته‌ایِ تازه می‌سازد؛ کارهای پذیرفته‌شده فقط مرجع‌اند (`previous_refs`).
- `producers.py` — تولیدکننده‌ها: برای هر نوعِ کارِ برنامه یک تابع که «کارِ واقعیِ آن بخش» را با همان سرویسِ آن بخش می‌سازد. (۱۲/۱۳) `Ctx` شمارهٔ دور را در واقعیت‌ها می‌گذارد، `cycle_variant`، `prior_cycle_drafts`، نگهبانِ `freshen_item` در `run_one` (برای «نیاز به شما»/«منتظرِ سرور» هم: `_freshen_quietly`)، `bank_topup` (کارِ ایده با ایده‌های استفاده‌نشدهٔ بانک)، `char_job_label`/`POSE_FA` و کنار گذاشتنِ کارِ تصویرِ ناموفقِ شخصیت. (۱۲/۰۷) `p_ideas`: بانکِ پر ⇒ یک بار بی‌موضوع و بعد «نیازمندِ شما» (`IDEAS_FULL_FA`، `ideas_signature`)؛ `public_error` (نامِ کلاسِ پایتون هرگز به مالک نمی‌رسد)؛ `p_profile`/`_profile_review` در دورِ دوم کارهای راه‌اندازیِ دورِ قبل را دوباره نمی‌پذیرد.
- `refs.py` — پیوندِ کارِ برنامه به چیزهای ساخته‌شده در بخش‌های دیگرِ NM، و خواندنِ وضعیتِ زندهٔ آن‌ها. (۱۲/۱۳) `public_note` (یادداشتِ فارسی) و `live_label` (برچسب از عنوانِ امروز با نامِ فارسیِ برند).
- `repair.py` — اصلاحِ محتوای ساخته‌شده با نسخهٔ قبلیِ سازنده (فقط دست‌نخورده‌ها؛ idempotent): «رایگان»ِ ساختگی ⇒ «استعلام قیمت»، شخصیتِ «مربی»ِ نابه‌جا، عددِ خط با آمارِ سایت، ریلزِ بی‌عکس، پیش‌نویس‌های تکراری، املای تلفظ. (۱۲/۰۷) گامِ `queue`: کارِ صفِ گفتارِ بی‌صاحب لغو می‌شود (`fix_queue`)؛ (۱۲/۱۲) گامِ `ideas`: کارِ «ایده‌ها»ی ناموفقِ بانکِ پر صفر و دوباره اجرا می‌شود (`fix_ideas`)؛ (۱۲/۱۳) گام‌های `fresh`، `labels`، `calendar` و کارِ کم‌ایده در `ideas`؛ گامِ `drafts` شمارهٔ دور را می‌شناسد.
- `runner.py` — اجرای برنامه: ساختنِ کارها، همگام‌کردنِ وضعیت‌ها از روی چیزهای ساخته‌شده، و تیکِ پس‌زمینه. (۱۲/۱۳) `derive`: یادداشتِ فارسی، برچسبِ زنده، بخشِ ناموفقِ بی‌جایگزین ⇒ «ناموفق»؛ `counts` با `running`/`planned`؛ `backoff_public` (عقب‌نشینیِ کهنه)؛ تیک تقویم را هم‌گام می‌کند (`pace.settle_all`). (۱۲/۰۷) پیامِ خطا بی‌نامِ کلاسِ پایتون در API؛ کارِ «ایده‌ها»ِ «نیازمندِ شما» با عوض‌شدنِ امضای بانکِ ایده خودکار دوباره امتحان می‌شود.
- `tasks.py` — کارهای پس‌زمینهٔ برنامهٔ بازاریابی (Celery).
- `testkit.py` — ابزارِ مشترکِ آزمون‌های برنامهٔ بازاریابی: یک فروشگاهِ ساختگی با پروفایل، محصول و (اختیاری) کمپین‌های قدیمی. هیچ دادهٔ واقعی‌ای این‌جا نیست.
- `tests_api.py` — API: برنامه، تصمیمِ مالک، راهنمای آزمون، گزارشِ ایراد (با عکس) و محدودیتِ دسترسی.
- `tests_fixes.py` — اصلاح‌های بازبینیِ «اجرای واقعی برای چغر»: متنِ گوینده، قیمتِ تأییدنشده در ارائه/کاتالوگ/ویدیو، پیوندِ هم‌موضوع/هم‌قابِ رسانه‌ها، رندرِ سه‌بعدیِ خودکار، موسیقیِ…
- `tests_guide.py` — راهنمای آزمون: هر صفحهٔ پنل پوشش دارد، سند با داده یکی است، و آزمونِ خودکارِ سرورِ پردازش ثبت شده است.
- `tests_lines.py` — برنامهٔ «خط‌های محصول»: خط‌ها از دسته‌بندیِ واقعی، تکرارپذیری، متنِ بی‌ادعا و اجرای تولیدکننده‌ها (گرهٔ خاموش ⇒ صفِ ماندگار).
- `tests_planner.py` — سازندهٔ برنامه: قالبِ روزها، تکرارپذیری، و این‌که هیچ ادعا یا قیمتی ساخته نمی‌شود.
- `tests_repair.py` — موضوعِ چرخانِ پیش‌نویس‌ها، نگرانیِ واقعیِ ریلز، «استعلام قیمت» در سند، نقشِ شخصیتِ دیداری، عددِ خط با آمارِ سایت، ریلزِ عکس‌دار و فرمانِ `mktplan_repair`.
- `tests_runner.py` — اجرای برنامه: «اول می‌پذیرد، بعد می‌سازد»، تکرارپذیری، وضعیتِ زنده از روی پیوندها، تصمیمِ مالک، پولیشِ هوش مصنوعی.
- `urls.py` — مسیرهای URLِ این اپ (به urls اصلی include می‌شود) (اپ «mktplan»). استفاده‌کننده‌ها: config/urls.py.
- `views.py` — API برنامهٔ بازاریابی، راهنمای آزمون و گزارشِ ایراد.
- `knowledge.py` — خواندنِ «دانشِ برند» (`StoreProfile.business_rules`) به‌صورتِ ساختاریافته: پرسش‌وپاسخ، قدم‌های روندِ کار و اعتراض‌های رایج؛ پیش‌نویس‌ها از همین‌ها پر می‌شوند، نه جای‌گیرِ «[…]».
- `shift.py` — «جابه‌جاییِ تاریخِ برنامه»: تقویمِ یک برنامه از تاریخِ دلخواه شروع می‌شود، بی‌آن‌که محتوای پذیرفته‌شده/ساخته‌شده دور ریخته شود (API: `action=shift`).
- `slots.py` — جای‌گیرهای «[…]» در پیش‌نویس‌ها: یافتن، پرکردن از واقعیت‌های فروشگاه، و گزارشِ آنچه فقط مالک می‌داند (کار ⇐ «نیازمندِ شما»، تأییدش بسته).
- `tracking.py` — لینکِ ردیابی‌شدهٔ `/go/<شناسه>/` با UTM برای هر کارِ محتوایی، وصل به لینک‌های کمپینِ `nm_insight`.
- `tests_marketfix.py` — دورِ «آمادگیِ بازار» (۱۲/۰۵): نامِ فارسیِ برند، جای‌گیرها، هم‌خوانیِ شمارِ خط‌ها، عقب‌نشینیِ پولیش، جابه‌جاییِ تاریخ، لینکِ ردیابی، متنِ گویندهٔ بی‌تکرار، قالبِ هر قالب.
- `tests_fixround.py` — دورِ «اصلاحِ بازار» (۱۲/۰۶): کپشنِ «پولیش‌شدهٔ» قدیمیِ خط‌ها، مقصدِ لینکِ ردیابی، نشانیِ پایه، ارسالِ گروهیِ پیش‌نویس، رقمِ فارسی، قالبِ متفاوتِ هر قالب، هم‌آهنگیِ دو برنامه، بررسی‌های تازهٔ `mktplan_verify`.
- `tests_round3.py` — دورِ سومِ «آمادگیِ بازار» (۱۲/۰۷): جملهٔ بی‌«…» (`slots._short`، `drafts._story_beat`)، ایمیلِ بی‌جملهٔ تکراری، ریلزِ پرتر، عنوانِ گوینده با ریلزِ همراه، ایدهٔ جای‌گیردار بیرون از کارِ آماده، «دورِ بعد» (`start_next_cycle`، `mktplan_shift --next`، API `next_cycle`).
- `tests_round5.py` — (۱۲/۱۳) متنِ خطای فارسیِ یادداشتِ پیوند، کارتِ «ناموفق» به‌جای «آماده»، برچسبِ زنده و ژستِ فارسی، شمارنده‌ها، عقب‌نشینیِ کهنه، تقویمِ زنده و بی‌هم‌پوشانی، دورِ ۲ بی‌تکرارِ دورِ ۱ (نامِ «دورِ ۲»)، «قبل و بعد» و «برای چه کسی؟»، بانکِ ایدهٔ پر از بانک، گام‌های `fresh`/`labels`/`calendar`.
- `tests_round4.py` — دورِ چهارمِ «آمادگیِ بازار» (۱۲/۰۷): بانکِ ایدهٔ پر ⇒ «نیازمندِ شما» (نه «ناموفق»)، متنِ خطای بی‌نامِ کلاسِ پایتون، ریلزِ بی‌حفره با بدنهٔ «چطور شروع کنم؟»، دورِ دومِ بی‌پذیرشِ دوبارهٔ کارهای پروفایل، جاروی صدا که کارِ برنامه را پاک نکند، لغوِ کارِ صفِ بی‌صاحب (گامِ `queue`) و استوری/ریلزِ «اعتراض» با بندِ پاسخ.

### `backend/apps/mktplan/management/`

- `__init__.py` — بستهٔ پایتون «management» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).

### `backend/apps/mktplan/management/commands/`

- `__init__.py` — بستهٔ پایتون «commands» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `bug_reports.py` — گزارش‌های ایرادی که مالک از پنل فرستاده را می‌خواند (برای رفعِ ایراد).
- `marketing_plan_run.py` — «برنامهٔ بازاریابی» را برای یک فروشگاه می‌سازد و اجرا می‌کند (تکرارپذیر؛ چیزِ موجود دوباره ساخته نمی‌شود).
- `mktplan_guide_md.py` — سندِ «راهنمای آزمونِ بخش‌ها» را از ``apps/mktplan/guide.py`` می‌سازد.
- `mktplan_repair.py` — محتوای ساخته‌شدهٔ برنامه‌های بازاریابیِ یک فروشگاه را با سازنده‌های امروز اصلاح می‌کند (قیمت، شخصیت، عددِ خط، ریلزِ بی‌عکس، متنِ تکراری، املای تلفظ؛ ۱۲/۱۳: متنِ تکراریِ دورِ قبل `fresh`، برچسب‌ها `labels`، تقویم `calendar`؛ idempotent).
- `mktplan_shift.py` — تقویمِ یک برنامه را از تاریخِ دلخواه (`--start 2026-12-07`) یا شروعِ پیشنهادی (`--next`) می‌برد، بی‌دورریختنِ محتوا و ساخته‌ها (`--dry-run` فقط می‌گوید چه می‌شد؛ تاریخِ گذشته رد می‌شود).
- `mktplan_verify.py` — بررسیِ فقط‌خواندنیِ «آمادگیِ بازار»: جای‌گیرِ پرنشده، نامِ فارسیِ برند، شمارِ خط‌ها، تاریخِ کهنه، لینکِ ردیابی، بهداشتِ متن؛ ۱۲/۱۳: هم‌پوشانیِ برنامه‌ها، متنِ پیوندها/نامِ برنامه، تکرارِ متنِ دورِ قبل (PASS/FAIL با شواهد؛ کدِ خروج ۱ اگر FAIL).

### `backend/apps/mktplan/migrations/`

- `migrations/` — 1 فایلِ مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).

### `backend/apps/mobile/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — بستهٔ پایتون «mobile» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `admin.py` — ادمینِ موبایل: دستگاه‌ها، پیامک‌ها، opt-out و تماس‌ها.
- `api.py` — APIِ پایدارِ پایتونِ NM-Mobile برای اپ‌های دیگرِ NM (موتورِ رشد، کمپین…)؛ از همین‌جا import شود، نه از اجزای داخلی.
- `apk_info.py` — خواندنِ مشخصاتِ یک فایلِ APK بی هیچ ابزارِ اندروید: نامِ بسته، شمارهٔ نسخه، کمینهٔ اندروید و اثرِ انگشتِ کلیدِ امضا.
- `app_release.py` — انتشارِ برنامهٔ گوشی (NM Mobile) از سایتِ خودمان: گذاشتنِ نسخه، «تازه‌ترین نسخه» و دانلود.
- `app_views.py` — نماهای «برنامهٔ گوشی»: تازه‌ترین نسخه، دانلود و QR (برای همه) و گذاشتن/ویرایشِ نسخه (فقط کارمند از پنل).
- `apps.py` — پیکربندیِ AppConfig این اپ در Django (اپ «mobile»).
- `asr.py` — صدای تماس ⇐ متن، از طریقِ مسیریابِ هوش مصنوعیِ موجودِ NM.
- `assistant_facts.py` — «حقایقی» که دستیارِ حینِ تماس می‌تواند استفاده کند: چه کسی زنگ می‌زند، محصول‌های مورد بحث و خودِ تماس تا اینجا.
- `base.py` — احرازِ هویت، دسترسی‌ها، محدودکننده‌های نرخ و قالبِ خطای APIِ موبایل.
- `callerid.py` — شناساییِ تماس‌گیرنده فقط از دادهٔ خودِ NM.
- `calls.py` — تماس‌ها: ثبتِ زنده، بارگذاریِ فهرستِ تماس، رضایت و ضبط‌ها.
- `lookups.py` — جست‌وجوی پروفایلِ پیام‌رسان برای شناساییِ تماس‌گیرنده (با تأییدِ مالک و محدوده‌ی باریک).
- `models.py` — NM-Mobile: گوشی‌های جفت‌شده، صفِ پیامک، تماس‌ها، قیمتِ کفِ محصول و جست‌وجوهای حفاظت‌شدهٔ پیام‌رسان.
- `monitor.py` — خلاصهٔ پایش و کارهای «امن» که گوشی مجاز به انجامشان است.
- `notes.py` — خلاصه و یادداشتِ گامِ بعدیِ هوش مصنوعی برای تماسِ پیاده‌شده و پاسخ‌های سریعِ دستیارِ حینِ تماس.
- `phone.py` — شماره‌های تلفن و واژه‌های STOP در یک جا تا همهٔ بخش‌های NM-Mobile هم‌نظر باشند.
- `products.py` — جست‌وجوی محصول برای بازاریابِ روی گوشی: قیمت، موجودی، بهای تمام‌شده، سود و کمترین قیمتی که ضرر نیست.
- `sms.py` — دروازهٔ پیامک: NM صف می‌کند، گوشیِ جفت‌شده برمی‌دارد و با سیم‌کارتش می‌فرستد و گزارش می‌دهد.
- `tasks.py` — کارهای پس‌زمینهٔ تماس: رونویسی و سپس یادداشتِ هوش مصنوعی؛ هرگز خطا نمی‌دهد (ردیفِ گیرکرده شبیهِ قابلیتِ خراب است).
- `telegram_provider.py` — جست‌وجوی تلگرامیِ تماس‌گیرنده با MTProto رسمی (Telethon) و با حسابِ تلگرامِ خودِ مالک.
- `tests_admin_assistant.py` — آزمون‌ها: «admin assistant» — Panel endpoints, the AI assistant (fake model only) and the Python API other NM apps use.
- `tests_app_release.py` — آزمونِ «برنامهٔ گوشی از سایتِ خودمان»: خواندنِ APK، قاعده‌های انتشار، پرسشِ نسخه، دانلود، QR و پنل.
- `tests_base.py` — آزمون‌ها: «base» — Shared helpers for the NM-Mobile tests. Nothing here talks to a real SMS gateway, phone, Telegram or AI provider.
- `tests_calls.py` — آزمون‌های «calls» (Django TestCase)؛ اجرا: manage.py test
- `tests_lookups.py` — آزمون‌ها: «lookups» — Messenger lookup guardrails. Every platform is a fake; no real person's number is ever looked up.
- `tests_monitor.py` — آزمون‌های «monitor» (Django TestCase)؛ اجرا: manage.py test
- `tests_pairing.py` — آزمون‌های «pairing» (Django TestCase)؛ اجرا: manage.py test
- `tests_products_callerid.py` — آزمون‌های «products callerid» (Django TestCase)؛ اجرا: manage.py test
- `tests_sms.py` — آزمون‌های «sms» (Django TestCase)؛ اجرا: manage.py test
- `urls.py` — مسیرهای /api/v1/mobile/ (قرارداد در مخزنِ NM-Mobile).
- `views.py` — APIِ موبایل (/api/v1/mobile/…): نقطه‌هایی که گوشی (با توکنِ دستگاه) و در جاهای مشخص پنل (کارمند) استفاده می‌کند.
- `views_admin.py` — Panel side of NM-Mobile («دستگاه‌های موبایل»): devices, SMS queue, opt-outs, approvals, calls, prices, settings, Telegram link.

### `backend/apps/mobile/migrations/`

- `migrations/` — 1 فایلِ مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).

### `backend/apps/motion/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — بستهٔ پایتونیِ «motion»؛ جز علامتِ بسته بودن چیزِ دیگری در این فایل نیست.
- `admin.py` — ثبتِ مدل‌های اپِ «motion» در ادمینِ جنگو (/admin/): MotionRender، MotionAsset.
- `ai.py` — حالتِ «هوش مصنوعی»: ایده به فارسی ⇒ پارامترهای ترکیب (یا کدِ Remotion).
- `apps.py` — پیکربندیِ اپِ Django «motion»: نام، برچسب و (در صورتِ وجود) کارهای هنگامِ بالا آمدنِ اپ.
- `assets.py` — تصویرهای ویدیوی موشن: لوگو، عکسِ محصول، اسکرین‌شات.
- `buildlib.py` — ساختنِ همهٔ چیزهایی که استودیوی موشن لازم دارد؛ idempotent (هر کدام اگر آماده باشد رد می‌شود).
- `catalog.py` — کاتالوگِ سبک‌های «استودیوی موشن» — منبعِ یگانه (motion/remotion/src/styles.generated.json از همین ساخته می‌شود).
- `catalog_looks.py` — سی سبکِ تازه از کتابخانهٔ هنریِ InstAI — فایلِ تولیدشده؛ دستی ویرایش نکنید.
- `components.py` — کتابخانهٔ قطعه‌های آماده (component library): هر «صحنه» یکی از این قطعه‌هاست؛ مدل فقط قطعه را برمی‌دارد و عددهایش را می‌گذارد.
- `critique.py` — نقدِ بصری: ۳ تا ۶ فریمِ کلیدی + طرح ⇒ مدلِ بینایی (qwen3-vl مالک روی گره؛ متیس پشتیبان) ⇒ مشکل‌ها + patch ⇒ اعمال ⇒ فریم‌های تازه، حداکثر ۳ دور.
- `custom.py` — «سبکِ تازه»: سبک‌هایی که کاربر خودش می‌سازد (کاتالوگِ ثابتِ catalog.py دست‌نخورده می‌ماند).
- `custom_ai.py` — «توصیف کن، بساز»: توصیفِ فارسیِ یک سبک ⇒ پیش‌نویسِ توکن‌های سبک.
- `director_bridge.py` — پلِ «کارگردان» ⇄ استودیوی موشن: ابزارِ `motion` ِ کارگردانِ ویدیو از اینجا صحنهٔ موشن می‌سازد، رندر می‌کند و ردیفِ ویدیوی فروشگاه (video:<id>) را برمی‌گرداند تا روی …
- `models.py` — «استودیوی موشن»: تاریخچهٔ رندرها و دارایی‌های بارگذاری‌شده (لوگو، عکسِ محصول، اسکرین‌شات).
- `motionlib.py` — کتابخانهٔ ثابت‌های حرکت: منحنی‌های شتاب، فنرها، حرکت‌های دوربین، خروج‌ها، گذارها و «ناحیهٔ امنِ» هر پلتفرم.
- `patch.py` — ویرایشِ تکه‌ای (patch): «تیتر بزرگ‌تر شود» فقط همان صحنه/فیلد را عوض می‌کند — JSON منبعِ حقیقت است.
- `pipeline.py` — خطِ تولید پیش از رندر: طرح ⇒ [کنترلِ کیفیتِ قاعده‌ای و اصلاحِ خودکار] ⇒ [صدا: گوینده، موسیقی، بیت، مخلوط] ⇒ طرحِ نهایی برای رندر.
- `plans.py` — طرحِ زنده و تاریخچهٔ نسخه‌ها: هر تغییر (کاربر، چت، هوش مصنوعی، اصلاحِ خودکارِ QA) یک نسخه است؛ برگشت و جلوتر فقط نشانگر را جابه‌جا می‌کنند.
- `promptkit.py` — کیتِ پرامپت برای مدل: راهنمای فشردهٔ طراحیِ موشن + نشانه‌های سبکِ انتخابی + فقط قطعه‌هایی که به درخواست می‌خورند + چند نمونهٔ آماده + شمای JSON برای خروجیِ مقیدشده …
- `qa.py` — کنترلِ کیفیتِ قاعده‌ای (بدونِ مدل) + حلقهٔ «بسنج ⇒ اصلاح کن ⇒ دوباره بسنج».
- `qa_browser.py` — اندازه‌گیری روی فریم‌های واقعی: همان بستهٔ رندر (Remotion) در حالتِ QA، با مرورگرِ بی‌سرِ سایت.
- `runner.py` — اجرای رندر روی سرورِ سایت (و ساختنِ توضیحِ کارِ رندر برای گره).
- `safety.py` — اسکنرِ امنیتیِ کدِ کاربر (حالتِ «کد»).
- `said_numbers.py` — عددی که روی صفحه می‌آید باید گفته شده باشد: نمودار و شمارنده فقط از عددهای متن ساخته می‌شود، نه از عددِ ساختگیِ مدل.
- `samples.py` — کدهای نمونهٔ حالتِ «کد (Remotion)». هر سه با اسکنرِ امنیتی و کامپایلر می‌گذرند و رندر می‌شوند (آزمون: tests_code.py).
- `selftest.py` — آزمونِ خودکارِ گره برای «استودیوی موشن»: یک رندرِ قالبیِ ۳ ثانیه‌ای (۵۴۰×۹۶۰) با متنِ فارسی.
- `services.py` — منطقِ «استودیوی موشن»: ساختنِ رندر، فرستادن به گرهٔ پردازش یا رندرِ سایت، پیگیری و ثبتِ ویدیو در رسانهٔ فروشگاه.
- `sound.py` — صدای ویدیوی موشن: گویندهٔ فارسی با زمانِ هر کلمه، موسیقیِ زمینه با بیت، افکت‌های ساختهٔ خودِ سامانه، مخلوط با ducking و -۱۴ LUFS.
- `specs.py` — «طرحِ صحنه» (Scene Plan) نسخهٔ ۲ — تنها منبعِ حقیقتِ ویدیو؛ اعتبارسنجی و پاک‌سازیِ سمتِ سرور.
- `styleaudit.py` — «ممیزیِ سبک‌ها»: هر سبکِ کاتالوگ × {۹:۱۶، ۱۶:۹} با یک طرحِ واقعی، در همان مرورگرِ بی‌سر و همان موتورِ رندرِ تولید، رندر و سنجیده می‌شود (همان `qa_browser.make_measure` + …
- `stylecheck.py` — کنترلِ کیفیتِ «سبکِ تازه» پیش از ذخیره.
- `tasks.py` — کارهای Celery ِ استودیوی موشن.
- `tests_api.py` — API ِ استودیوی موشن + مسیرِ سرورِ پردازش (بی GPU: گرهٔ ساختگی کار را از صف می‌گیرد، ویدیو می‌فرستد، سایت آن …
- `tests_audit.py` — ابزارِ ممیزیِ سبک‌ها (`manage.py motion_style_audit`): با مرورگرِ ساختگی، بدونِ رندرِ واقعی.
- `tests_catalog.py` — کاتالوگِ سبک‌ها: یکپارچگی (بیش از ۶۰ سبکِ یکتا، فیلدهای لازم، فقط مقدارهایی که موتور می‌شناسد)، «تفاوتِ …
- `tests_critique.py` — نقدِ بصری: ۳ تا ۶ فریم ⇒ مدلِ بینا (ساختگی) ⇒ patch ⇒ فریم‌های تازه، تا ۳ دور؛
- `tests_custom.py` — «سبکِ تازه»: رجیستریِ سبک‌ها، اعتبارسنجِ ویرایشگر، نگهبانِ کنتراست، API، کنترلِ کیفیت و رندرِ واقعیِ یک سبکِ …
- `tests_director_motion.py` — ابزارِ «motion» ِ کارگردانِ ویدیو: ساختِ صحنه از متنِ ویرایش، رندر، نشستن روی تایم‌لاین به‌صورتِ کلیپ؛
- `tests_docs.py` — اسناد و قراردادها: README ِ فارسی همهٔ سبک‌ها را دارد، بلوکِ آزمونِ خودکارِ گره درست است و با کدِ کارِ واقعی …
- `tests_e2e.py` — آزمونِ واقعیِ سرتاسری روی همین سرور: رندرِ ۳ ثانیه‌ای ۵۴۰p با متنِ فارسی ⇒ MP4 قابل‌پخش؛ کدِ نمونه؛
- `tests_e2e2.py` — آزمونِ واقعیِ نسخهٔ ۲ روی همین سرور (بدونِ ابزارِ ساخته‌شده خودشان را رد می‌کنند):
- `tests_fix.py` — رفعِ ایرادهای دورِ بازبینی: QA که همگرا نمی‌شد و متن را ریز می‌کرد، دورزدنِ سیاستِ داده در گوینده، هدفِ …
- `tests_lib.py` — کتابخانهٔ قطعه‌ها و ثابت‌های حرکت: فهرستِ پایتون با موتورِ Remotion یکی است، هر نمونه معتبر است، …
- `tests_looks.py` — سی سبکِ تازه از کتابخانهٔ InstAI: همه حساب‌شده‌اند، تولیدشان تکرارپذیر است، هشت «نوعِ» تازهٔ موتور هست و کار …
- `tests_looks_e2e.py` — آزمونِ واقعیِ سی سبکِ تازه از InstAI روی همین سرور (بدونِ ابزارِ ساخته‌شده خودش را رد می‌کند، مثلِ …
- `tests_pass2.py` — دورِ دومِ آزمونِ چغر: پیش‌نویسِ بی‌هوش‌مصنوعیِ «حالتِ هوش مصنوعی» از ایدهٔ فارسیِ واقعی.
- `tests_patch.py` — ویرایشِ تکه‌ای: عملیاتِ patch، اتمی‌بودن، و قاعده‌های فارسیِ «بدونِ هوش مصنوعی» («تیتر بزرگ‌تر شود»، «رنگِ …
- `tests_plan.py` — «طرحِ صحنه» نسخهٔ ۲: شمای نسخه‌دار و اعتبارسنجی، تاریخچه با برگشت/جلوتر، API ِ طرح‌ها، ویرایشِ تکه‌ای و چت، …
- `tests_platform.py` — استودیوی موشن روی «پلتفرمِ گره» (نصبِ خودکار، آزمونِ خودکار): آزمونِ `motion_studio` ثبت است، تا پایانِ نصبِ …
- `tests_promptkit.py` — کیتِ پرامپت: اندازهٔ کران‌دار، فقط قطعه‌های مرتبط، نمونه‌های معتبر، شمای JSON، مسیرِ مدل (ساختگی) و بازگشت به …
- `tests_qa.py` — کنترلِ کیفیتِ قاعده‌ای: آشکارسازها روی طرح‌های «خراب»ِ عمدی (بیرون‌زدگی، هم‌پوشانی، کنتراستِ کم، صحنهٔ کوتاه، …
- `tests_refs.py` — «شخصیتِ برند» در موشن: هر فیلدِ تصویریِ هر قطعه (image_a، image_b، ...
- `tests_sound.py` — صدا: گفتارِ هر صحنه با زمانِ کلمه‌ها (ساختگیِ قطعی)، همگام‌سازیِ متنِ کینتیک/زیرنویس، برشِ روی بیت، افکتِ …
- `tests_specs.py` — spec (پارامترهای ترکیب) و اسکنرِ امنیتیِ کد: اعتبارسنجی، حدها و رد کردنِ هر چیزِ خطرناک.
- `tests_wiring.py` — سیم‌کشیِ صدا میانِ سایت و گره: فایلِ «mix.m4a» به‌عنوانِ ورودیِ کار می‌رود، بی‌هیچ کلیدِ تازه در payload …
- `timeline.py` — خطِ زمانِ ویدیو: طولِ هر صحنه (فریم)، هم‌پوشانیِ گذارها، شروعِ هر صحنه و کلِ ویدیو.
- `urls.py` — مسیرهای HTTP اپِ «motion» (پیشوند: /api/v1/): 33 مسیر؛ هر مسیر به یک نما در views.py وصل است.
- `views.py` — API ِ «استودیوی موشن» (پنل › فروشگاه › محتوا).
- `views_custom.py` — API ِ «سبکِ تازه» (ویرایشگرِ سبکِ استودیوی موشن).
- `views_v2.py` — API ِ نسخهٔ ۲ استودیوی موشن: کتابخانهٔ قطعه‌ها، «طرحِ صحنه»ی زنده با تاریخچه، ویرایشِ تکه‌ای/چت، کنترلِ کیفیت، نقدِ بصری، صدا.
- `tests_frame_format.py` — رگرسیونِ باگِ «You can only pass the `quality` option if `imageFormat` is 'jpeg'» (sweep4): تابعِ `frameFormat` با node، نگهبانِ متنِ `render.mjs`، خودِ Remotion با ورودیِ قدیم/جدید و رندرِ واقعیِ کوچکِ PNG/JPEG/ویدیو (اگر ابزار ساخته شده).

### `backend/apps/motion/management/`

- `__init__.py` — بستهٔ پایتونیِ «management»؛ جز علامتِ بسته بودن چیزِ دیگری در این فایل نیست.

### `backend/apps/motion/management/commands/`

- `__init__.py` — بستهٔ پایتونیِ «commands»؛ جز علامتِ بسته بودن چیزِ دیگری در این فایل نیست.
- `motion_build.py` — فرمانِ مدیریتیِ motion_build: ابزار، فونت‌ها، بستهٔ رندر، پخش‌کننده، مرورگرِ سایت و بستهٔ گرهٔ ویندوزی استودیوی موشن را می‌سازد (idempotent).
- `motion_style_audit.py` — فرمانِ مدیریتیِ motion_style_audit: ممیزیِ دسته‌ایِ سبک‌های استودیوی موشن (هر سبک در ۹:۱۶ و ۱۶:۹ با یک طرحِ واقعی، با QA و برگهٔ تماس). سنگین است؛

### `backend/apps/motion/migrations/`

- `migrations/` — 3 فایلِ مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).

### `backend/apps/motion/thumbs/`

- `*.jpg` ×96 — دارایی/داده (نمونه: `anime-inspired.jpg`، `art-deco.jpg`، `art-nouveau.jpg`، …).

### `backend/apps/motion/thumbs/components/`

- `*.jpg` ×34 — دارایی/داده (نمونه: `app.jpg`، `bar_chart.jpg`، `before_after.jpg`، …).

### `backend/apps/multiangle/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — بستهٔ پایتونیِ «multiangle»؛ جز علامتِ بسته بودن چیزِ دیگری در این فایل نیست.
- `admin.py` — ثبتِ مدل‌های اپِ «multiangle» در ادمینِ جنگو (/admin/): MultiAngleRun.
- `apps.py` — پیکربندیِ اپِ Django «multiangle»: نام، برچسب و (در صورتِ وجود) کارهای هنگامِ بالا آمدنِ اپ.
- `models.py` — «چندزاویه»: هر بار ساختن یک «اجرا» (MultiAngleRun) است — یا چند زاویهٔ مجازی از یک فیلم، یا یک حرکتِ دوربینِ ۲٫۵بعدی، یا آزمونِ خودکارِ سرورِ پردازش.
- `services.py` — «چندزاویه» — منطقِ سایت: انتخاب‌ها، ثبتِ کار روی سرورِ پردازش، همگام‌سازیِ وضعیت، آوردنِ نتیجه به رسانهٔ فروشگاه، ساختِ پروژهٔ ادیتور و آماده‌سازیِ خودکارِ سرورِ پردازش.
- `tasks.py` — کارِ دوره‌ای (beat هر دو دقیقه): هر سرورِ پردازشِ روشنِ چندزاویه‌دار را آماده می‌کند (نصبِ خودکارِ محیط و مدل‌ها) و آزمونِ خودکارش را می‌زند — بی‌آن‌که کسی چیزی را بزند.
- `tests.py` — «چندزاویه»: انتخاب‌ها، مسیردهیِ کار به سرورِ پردازش، گردشِ کاملِ API با یک «گرهٔ» شبیه‌سازی‌شده، پروژهٔ …
- `urls.py` — مسیرهای HTTP اپِ «multiangle» (پیشوند: /api/v1/): 8 مسیر؛ هر مسیر به یک نما در views.py وصل است.
- `views.py` — API ِ «چندزاویه» (پنل › فروشگاه › محتوا).

### `backend/apps/multiangle/migrations/`

- `migrations/` — 1 فایلِ مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).

### `backend/apps/panel/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — بستهٔ پایتونیِ `apps/panel` (فایلِ خالی؛ فقط برای شناساییِ پکیج).
- `admin.py` — ثبتِ مدل‌های اپِ `panel` در ادمینِ جنگو (ستون‌ها، فیلتر، جست‌وجو، اقدام‌ها): PageInline، FeatureInline، PanelSectionAdmin، PanelPageAdmin، PanelFeatureAdmin.
- `api.py` — ویویِ `flags`: درختِ دسته‌ها ⇒ صفحه‌ها ⇒ قابلیت‌ها با وضعیتِ فعال برای کاربرِ جاری؛ پنلِ React با آن منو و قابلیت‌ها را نشان یا پنهان می‌کند.
- `api_domain.py` — دو ویویِ فقط‌کارکنان: `domain_state` (وضعیتِ دامنه/گواهی) و `domain_check` (سنجشِ DNS)؛ محاسبه در domain_status.py و domain_core.py.
- `apps.py` — پیکربندیِ اپِ جنگوی `panel` (نام، نامِ فارسی، و راه‌اندازیِ اولیه در `ready`).
- `domain_core.py` — منطقِ خالصِ «دامنه + SSL» (فقط کتابخانهٔ استاندارد؛ بی جنگو) - هم ابزارِ خطِ فرمان (deploy/nm/nm_domain.py) و هم صفحهٔ «دامنه و SSL» ِ پنل از این می‌خوانند.
- `domain_status.py` — وضعیتِ «دامنه و SSL» برای کارتِ ادمین (فقط خواندنی).
- `models.py` — دفترِ صفحه‌ها و قابلیت‌های پنل — از جنگو ادمین خاموش/روشن می‌شوند.
- `registry.py` — فهرستِ اولیهٔ دسته‌ها/صفحه‌ها/قابلیت‌های پنل و تابعِ `seed()` که آن را (بدونِ بازنویسیِ تنظیماتِ ادمین) در دیتابیس کامل می‌کند.
- `tests.py` — آزمون‌های «panel» — موضوع: عمومی (4 آزمون در 1 کلاس).
- `tests_menu.py` — پاک‌سازیِ منوی پنل (۱۴۰۵/۰۹/۱۵): «امشب» رفته، «برنامهٔ زمانیِ پردازش» زبانه است، «راهنمای آزمون» فقط کارکنان، نامِ ماشین در متنِ منو نیست.
- `tests_menu_audit.py` — ممیزیِ منو (۱۴۰۵/۰۹/۱۶): جدولِ `docs/panel/MENU-AUDIT-fa.md` با `registry.ts` هم‌خوان است (هر صفحه یک ردیف؛ «برای همه/فقط کارکنان/جابه‌جا/تکراری/زبانه» با پرچم‌ها یکی)، صفحه‌های جابه‌جاشده هنوز قابلِ رسیدن‌اند.
- `tests_domain.py` — «دامنه و SSL»: نامِ دامنه، ویرایشِ .env، vhostِ nginx، نشانی‌های ذخیره‌شده، کارتِ ادمین، دستورِ کمکی و خودِ ابزارِ nm-domain.sh (با nginx/certbotِ ساختگی روی پوشهٔ موقت؛ آزمونِ واقعی با Let's Encrypt روی سرور جداست -…
- `urls.py` — مسیرهای `/api/v1/panel/`: `flags/` (وضعیتِ روشن/خاموشِ بخش‌های پنل برای کاربر)، `domain/` و `domain/check/` (کارتِ دامنه و SSLِ کارکنان).

### `backend/apps/panel/management/`

- `__init__.py` — بستهٔ پایتونیِ `apps/panel/management` (فایلِ خالی؛ فقط برای شناساییِ پکیج).

### `backend/apps/panel/management/commands/`

- `__init__.py` — بستهٔ پایتونیِ `apps/panel/management/commands` (فایلِ خالی؛ فقط برای شناساییِ پکیج).
- `nm_domain.py` — کمکِ ابزارِ `nm-domain.sh` که به جنگو نیاز دارد (خودِ ابزار بی جنگو هم کار می‌کند): python manage.py nm_domain report --domain example.ir ⇒ یک خطِ JSON: نشانیِ عمومی/میزبانِ مجاز/CSRF/پروکسیِ SSL و نمونهٔ وب‌هوک و ویجت python…
- `panel_seed.py` — فهرستِ صفحه‌ها/قابلیت‌های پنل را از registry.py کامل می‌کند (ایده‌مپوتنت): python manage.py panel_seed

### `backend/apps/panel/migrations/`

- `migrations/` — 2 فایلِ (آخری: `0002_retire_tonight_page` — برداشتنِ ردیفِ «امشب»، «راهنمای آزمون» فقط‌کارکنان) مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).

### `backend/apps/photoedit/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — بستهٔ پایتونیِ «photoedit»؛ جز علامتِ بسته بودن چیزِ دیگری در این فایل نیست.
- `admin.py` — ثبتِ مدل‌های اپِ «photoedit» در ادمینِ جنگو (/admin/): PhotoAsset، PhotoEdit، PhotoProject، PhotoPreset.
- `apps.py` — پیکربندیِ اپِ Django «photoedit»: نام، برچسب و (در صورتِ وجود) کارهای هنگامِ بالا آمدنِ اپ.
- `batch.py` — «طراحیِ گروهی» (نوبت ۴): یک الگو/دستور + سبکِ برند روی چند عکس ⇒ برای هر عکس یک طراحی (۱ پیشنهاد، دقتِ «سریع») ⇒ مرور در جدول ⇒ ویرایشِ تکی در ویرایشگر ⇒ خروجیِ همه در …
- `blend.py` — حالت‌های ترکیبِ لایه‌ها (W3C Compositing and Blending Level 1) روی آرایه‌های numpy.
- `brand.py` — تنظیماتِ ادیتورِ عکسِ هر فروشگاه (نوبت ۴): «پیش‌فرضِ کمکِ هوش مصنوعی» و «سبکِ برند».
- `catalog.py` — ابزارها و دستورهای خودکارِ «ادیتور عکس».
- `colortools.py` — ابزارهای رنگِ تازه (دورِ ۸): LUT (فایلِ .cube)، «تطبیقِ رنگ با یک عکسِ دیگر»، «انتخابِ آسمان» و «ناحیهٔ تمرکز».
- `develop_np.py` — «ظهور» (develop) روی سرورِ سایت: پورتِ numpy/cv2 ِ موتورِ عکسِ کیت (PersianAiKit.Photo ⇐ Engine/*.cs).
- `effects.py` — «جعبهٔ فیلترها» (نوبت ۴): محو، تیز کردن، نویز، تغییر شکل، سبک‌سازی، رندر، تنظیم‌های رنگیِ «پخته‌شده» و کارهای اندازه/بوم.
- `examples.py` — مثال‌های آمادهٔ دستور برای «طراح خودکار»: از خودِ فروشگاه ساخته می‌شود (نامِ فروشگاه و محصول‌ها).
- `exportfmt.py` — خروجی با قالب‌های دیگر (نوبت ۶ و ۸): TIFF، GIF، PDF، BMP + PSD لایه‌دار + SVGِ شکل‌ها. همه روی سرورِ سایت و بی وابستگیِ تازه.
- `fontreg.py` — فونت‌های فارسیِ ادیتورِ عکس (همه با مجوزِ SIL OFL 1.1؛ متنِ مجوزها کنارِ فایل‌ها در ``fonts/``).
- `frames.py` — «قاب‌اول» (frame-first): هندسهٔ «سند ⇒ بومِ نهایی» و کوچِ پروژه‌های قدیمی (fv=1) به مدلِ جدید (fv=2).
- `fx.py` — افکتِ لایه (سایه، درخشش، خطِ دور) ⇒ داخلِ خودِ تایلِ لایه «پخته» می‌شود، پیش از حالتِ ترکیب، پیدایی و ماسک.
- `inpaint.py` — «پرکردنِ هوشمند»: برشِ اطرافِ ماسک برای FLUX و چسباندنِ برگشتیِ نتیجه روی پیکسل‌های اصل.
- `inpaint_graph.py` — گرافِ ComfyUI برای «پرکردنِ هوشمند» (حذفِ شیء / ساختنِ محتوا در ناحیهٔ ماسک‌شده) با FLUX.
- `kit_catalog.json` — دادهٔ JSON (پیکربندی/دارایی).
- `layers.py` — لایه‌های پروژهٔ ادیتورِ عکس: وارسیِ JSON و ترکیب (compose) با Pillow + numpy.
- `liquify.py` — مایع‌سازی (Liquify): نقشهٔ جابه‌جاییِ ``liquify.bin`` ⇒ عکسِ پایه.
- `matting.py` — جداسازیِ سوژه روی پردازندهٔ سرورِ سایت با مدلِ ONNX ِ آمادهٔ روی همین سرور (بی دانلودِ تازه).
- `matting_nodes.py` — حذفِ پس‌زمینه با چند مدل (دورِ ۸): RVM روی خودِ سایت و u2netp / IS-Net / BiRefNet-lite روی سرورِ پردازش.
- `models.py` — ادیتورِ عکس (پنل › فروشگاه › محتوا): کتابخانهٔ عکس‌ها و نسخه‌های ویرایش.
- `multi.py` — کارهای چندعکسی (دورِ ۸): شیتِ تماس، ادغامِ HDR، پانوراما، پردازشگرِ چند اندازه، و اجرای اکشن روی یک عکس.
- `ops.py` — کارهای سبکِ ادیتورِ عکس روی سرورِ سایت (Pillow + numpy) و اندازه‌گیریِ عکس.
- `paths.py` — مسیرِ قلم (Pen): خمِ بزیه ⇒ چندضلعی ⇒ پوششِ پیکسلی (برای لایهٔ شکلِ ``path`` و برای ماسک).
- `psd.py` — نویسندهٔ فایلِ لایه‌دار (PSD، نسخهٔ ۱، RGB هشت‌بیتی، بی‌فشرده؛ خواندنِ برگشتی خام و ZIP را می‌فهمد) — بدونِ وابستگیِ تازه.
- `psd_import.py` — «بازکردنِ PSD» (دورِ ۸): فایلِ لایه‌دار ⇒ عکسِ تازه در کتابخانه (بومِ شفاف) + پروژهٔ ویرایشگر با هر لایه به‌صورتِ «لایهٔ نقاشی».
- `psd_read.py` — خواندنِ فایلِ لایه‌دار (PSD، نسخهٔ ۱) برای «بازکردنِ PSD» (دورِ ۸) — بدونِ وابستگیِ تازه.
- `redeye.py` — رفعِ قرمزیِ چشم (لایهٔ ``redeye``)، فقط روی کادرِ هر چشم.
- `services.py` — منطقِ ادیتورِ عکس: کتابخانه، نسخه‌ها، صفِ سرورِ پردازش و کارهای سرورِ سایت.
- `smart.py` — «ویرایشِ هوشمند با دستور» روی سرورِ سایت — وقتی سرورِ پردازش (کیت) خاموش است یا اولویتِ هوشِ مصنوعی «اول متیس» است.
- `tasks.py` — کارهای Celery ِ ادیتورِ عکس. هیچ‌کدام منتظرِ سرورِ پردازش نمی‌ماند (نخِ Celery گرو نمی‌رود): poll خودش را دوباره در صف می‌گذارد
- `tests.py` — ادیتورِ عکس: کارهای سرورِ سایت روی عکسِ واقعی، API، صفِ سرورِ پردازش (بی گره ⇐ «منتظر»، با گره ⇐ آماده)، …
- `tests_audit_photo.py` — بازبینیِ کیفیتِ ۱۴ آبان — ادیتورِ عکس: - هشدارهای «کیفیتِ عکس» روی طرحِ گرافیکی (اسلاید) نمی‌افتد، روی عکسِ …
- `tests_designer_market.py` — طراحِ تبلیغ با کالای تنها و عکسِ معمولی: نوشته، برچسب و لوگو روی کالا نمی‌افتد، زمینه از رنگِ برند است، «قبل و بعد» روی سفید.
- `tests_designer.py` — طراحِ خودکار (نیمه‌خودکارِ دستوری): رنگ/کنتراست، تایپوگرافی و جاگیریِ متن، وارسیِ برنامه، مجری، الگوها، وارسی …
- `tests_effects.py` — نوبت ۴: جعبهٔ فیلترها (effects.py + API). بی شبکه، بی هوش مصنوعی، بی مدلِ تازه.
- `tests_frames.py` — «قاب‌اول» (fv=2): ترتیبِ قراردادیِ کارها، پارامترهای تازهٔ crop_format، هندسهٔ قاب (frames.py)، کوچِ …
- `tests_inpaint.py` — «پرکردنِ هوشمند» (FLUX inpaint): انتخابِ مدل و ساختِ گراف از روی توانایی‌های گره، ریاضیِ برش، چسباندنِ …
- `tests_modes.py` — ادیتورِ عکس — سه حالتِ خودکار / نیمه‌خودکار (دستور) / دستی: برشِ دلخواه، منحنی، کارهای انتخاب‌شدهٔ کیت …
- `tests_node.py` — سمتِ گره، بی GPU و بی .NET: همان کدِ agent.py (h_photo_edit، h_photo_analyze، photo_ai_env) در برابرِ یک …
- `tests_pro.py` — ادیتورِ حرفه‌ای: develop_np (پورتِ کیت)، لایه‌ها و ترکیب، پروژه/ماسک، پیش‌تنظیم و اعمالِ گروهی، پیش‌نمایشِ …
- `tests_pro2.py` — «pro 2» سمتِ سرور: قرمزیِ چشم، افکتِ لایه (سایه/درخشش/خطِ دور)، گروه و برش (clip)، مسیرِ قلم (pen) ⇒ ماسک و …
- `tests_r4.py` — نوبت ۴ ادیتور عکس: تنظیماتِ فروشگاه (پیش‌فرضِ هوش مصنوعی)، سبکِ برند در طراحِ خودکار و طراحیِ گروهی.
- `tests_r5.py` — نوبت ۵ ادیتور عکس: لایهٔ نقاشی (paint layer) — نرمال‌سازی، ترکیب، API ذخیره/خواندن، پاک‌سازی، پیش‌تنظیم.
- `tests_r6_actions.py` — نوبت ۶ ادیتور عکس: اکشن‌های ضبط‌شدنی (ذخیره در PhotoPreset با kind="action"). بی شبکه، بی هوش مصنوعی.
- `tests_r6_export.py` — نوبت ۶ ادیتور عکس: خروجی با قالب‌های دیگر (TIFF، GIF، PDF، BMP) و فایلِ لایه‌دارِ PSD. بی شبکه، بی هوش مصنوعی.
- `tests_r6_queue.py` — نوبت ۶ ادیتور عکس: کارهایی که پردازششان روی سرورِ پردازش است و سرور خاموش است «در صف
- `tests_r6_text.py` — نوبت ۶ ادیتور عکس: ویژگی‌های متن — زیرخط، خط‌خوردگی، حروفِ بزرگ و متنِ خمیده (warp). بی شبکه.
- `tests_r6_xform.py` — نوبت ۶: تبدیلِ لایه (کجی، پرسپکتیو، تاب) — اندازه‌گیریِ هندسی روی یک مستطیلِ آبی روی بومِ شفاف.
- `tests_r8_brush.py` — دورِ ۸ ادیتور عکس: قلم‌موی دلخواه (PhotoPreset با kind="brush"). بی شبکه، بی هوش مصنوعی.
- `tests_r8_effects.py` — دورِ ۸: فیلترهای تازه — رنگِ انتخابی (CMYK)، تُن HDR، نقطه‌نقطه، پوستری با خطِ لبه، ساتن، نورپردازیِ چندتایی.
- `tests_r8_export.py` — دورِ ۸: حالت‌های رنگِ خروجی (سیاه‌وسفید، CMYK، ۲۵۶ رنگ، ۱۶ بیت، Lab، پروفایل sRGB) و SVGِ شکل‌ها.
- `tests_r8_matting.py` — دورِ ۸: حذفِ پس‌زمینه با چند مدل — وضعیتِ مدل‌ها، اجرا و مقایسه از راهِ صفِ ماندگار، نتیجه به کتابخانه.
- `tests_r8_misc.py` — دورِ ۸ ادیتور عکس: برچسب/پیوندِ لایه، سبک‌ها (PhotoPreset با kind="style")، شکل‌های مسیر.
- `tests_r8_multi.py` — دورِ ۸: کارهای چندعکسی (شیتِ تماس، HDR، پانوراما، پردازشگر، اکشن)، LUT، تطبیقِ رنگ، انتخابِ آسمان و ناحیهٔ …
- `tests_r8_psd.py` — دورِ ۸: بازکردنِ PSD — خوانندهٔ همه‌منظوره (خام، RLE، ZIP، ZIP با پیش‌بینی، ۱۶ بیت، خاکستری، گروه‌ها) و …
- `tests_r8_text.py` — دورِ ۸: متنِ عمودی، تراز دوطرفه، تورفتگیِ خطِ اول و متن روی مسیر (سمتِ سرور). بی شبکه، بی هوش مصنوعی.
- `tests_smart.py` — «ویرایش با دستور» (kit_smart) وقتی سرورِ پردازش خاموش است یا «اول متیس» است: مسیرِ سایت (smart.py).
- `tests_subject.py` — «قابِ مربعِ فروشگاه» در حالتِ دستی: کالا وسطِ قاب (``crop_format`` با ``subject="auto"`` و ``view``).
- `tests_translate.py` — «پرکردنِ هوشمند»: ترجمهٔ توضیحِ فارسی به انگلیسی — با مترجمِ ساختگی (هیچ آزمونی هوشِ مصنوعیِ واقعی یا اعتبارِ …
- `textlayer.py` — متنِ لایه‌ها: Pillow + raqm (شکل‌دهی و چیدمانِ درستِ فارسی/عربی، دوسویه) با فونتِ وزیرمتن.
- `translate.py` — ترجمهٔ توضیحِ «پرکردنِ هوشمند» از فارسی به انگلیسیِ کوتاه و تحت‌اللفظی (FLUX فارسی را خوب نمی‌فهمد).
- `urls.py` — مسیرهای HTTP اپِ «photoedit» (پیشوند: /api/v1/): 56 مسیر؛ هر مسیر به یک نما در views.py وصل است.
- `views.py` — API ِ «ادیتور عکس» (پنل › فروشگاه › محتوا).
- `views_designer.py` — API ِ «طراحِ خودکار» (نیمه‌خودکار با دستور) — کنارِ API ِ ادیتورِ عکس.
- `views_effects.py` — API ِ «جعبهٔ فیلترها» (نوبت ۴) — کنارِ API ِ ادیتورِ عکس.
- `views_matting.py` — حذفِ پس‌زمینه با چند مدل (دورِ ۸) — API پنل. منطق در ``matting_nodes``.
- `views_multi.py` — کارهای چندعکسی (دورِ ۸) — API. منطق در ``multi``.

### `backend/apps/photoedit/designer/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — طراحِ خودکار (نیمه‌خودکارِ دستوری) ادیتورِ عکس. همه‌چیز لایهٔ قطعی است؛ هوش مصنوعی فقط پر می‌کند (ai.py).
- `ai.py` — بخش‌های هوش مصنوعیِ طراحِ خودکار: برنامه‌ریز (planner) و منتقد (critic).
- `analyze.py` — تحلیلِ قطعیِ عکس برای طراحی (بی هوشِ مصنوعی): روشنایی، پالتِ محصول، زمینه، جای سوژه و جاهای «آرام» برای متن.
- `build.py` — مجری: برنامهٔ طراحی (plan) ⇒ «حالتِ ادیتور» (تنظیم‌ها + لایه‌ها) — همان JSON ِ پروژهٔ ادیتورِ دستی.
- `colorx.py` — رنگ در طراحیِ خودکار: کنتراستِ WCAG، هارمونیِ رنگ از روی پالتِ محصول، پالتِ عکس.
- `engine.py` — رشتهٔ کارِ «طراحِ خودکار»: تحلیل ⇒ برنامه (هوش مصنوعی + الگو) ⇒ ساخت ⇒ وارسی/اصلاحِ قطعی ⇒ پیش‌نمایش ⇒ نقدِ هوش مصنوعی ⇒ اصلاح (حداکثر N دور) ⇒ ۲ تا ۳ پیشنهاد.
- `grid.py` — قاب‌ها، حاشیهٔ امن و شبکهٔ چیدمان.
- `matte.py` — جداکردنِ محصول از زمینه روی سرورِ سایت (بی سرورِ پردازش): GrabCut با شروعِ هوشمند.
- `qa.py` — وارسیِ قطعیِ طراحی (بی هوشِ مصنوعی) و اصلاحِ خودکار.
- `recipes.py` — الگوهای طراحی (recipes): هر الگو از «تحلیلِ عکس + متن‌ها + حال‌وهوا» یک برنامهٔ کامل می‌سازد — بی هوشِ مصنوعی.
- `render.py` — از «حالتِ ادیتور» (همان JSON ِ پروژه) به کارهای سرورِ سایت و تصویر.
- `toolspec.py` — کاتالوگِ ابزارهای «طراحِ خودکار» و وارسیِ سخت‌گیرانهٔ برنامه (plan).
- `typo.py` — تایپوگرافیِ طراحیِ خودکار: مقیاسِ اندازه، جاگیریِ متن بی‌سرریز (فارسیِ راست‌به‌چپ با همان موتورِ سرور)، رقم و قیمتِ فارسی.

### `backend/apps/photoedit/fonts/`

- `Estedad-OFL.txt` — متنِ مجوزِ SIL OFL ِ فونتِ استعداد (کنارِ فایل‌های فونت).
- `Lalezar-OFL.txt` — متنِ مجوزِ SIL OFL ِ فونتِ لالـه‌زار (کنارِ فایل‌های فونت).
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `Sahel-LICENSE.txt` — متنِ مجوزِ فونتِ ساحل (کنارِ فایل‌های فونت).
- `Samim-LICENSE.txt` — متنِ مجوزِ فونتِ صمیم (کنارِ فایل‌های فونت).
- `Shabnam-LICENSE.txt` — متنِ مجوزِ فونتِ شبنم (کنارِ فایل‌های فونت).
- `*.ttf` ×19 — دارایی/داده (نمونه: `Estedad-Bold.ttf`، `Estedad-ExtraBold.ttf`، `Estedad-Light.ttf`، …).

### `backend/apps/photoedit/management/`

- `__init__.py` — بستهٔ پایتونیِ «management»؛ جز علامتِ بسته بودن چیزِ دیگری در این فایل نیست.

### `backend/apps/photoedit/management/commands/`

- `__init__.py` — بستهٔ پایتونیِ «commands»؛ جز علامتِ بسته بودن چیزِ دیگری در این فایل نیست.
- `photoedit_fake_node.py` — گرهٔ پردازشِ ساختگی برای آزمونِ «پیش‌نمایشِ دقیق» و «انتخابِ سوژه» در مرورگر (بی GPU).
- `photoedit_migrate_frames.py` — همهٔ پروژه‌های ادیتورِ عکس را به مدلِ «قاب‌اول» (fv=2) کوچ می‌دهد.
- `photoedit_reanalyze_findings.py` — هشدارهای «کیفیتِ عکس» را برای عکس‌های موجودِ کتابخانه دوباره حساب می‌کند (بازبینیِ ۱۴ آبان).

### `backend/apps/photoedit/migrations/`

- `migrations/` — 6 فایلِ مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).

### `backend/apps/product3d/`

- `__init__.py` — بستهٔ پایتونیِ «product3d» (مدل سه‌بعدی از عکس محصول).
- `README-fa.md` — راهنمای توسعه‌دهندهٔ اپ: جریان، مدل‌ها، API، مجوزِ موتورها، نکته‌های دیسک و صف.
- `admin.py` — ثبتِ مدل‌های اپ در ادمینِ جنگو.
- `apps.py` — پیکربندیِ اپِ Django «product3d».
- `management/commands/product3d_selftest.py` — فرمانِ آزمونِ پذیرشِ گره‌ها (کارِ `product3d.selftest`؛ چاپِ چک‌ها؛ کد خروج ۰ = گذشت).
- `models.py` — `Product3D` (مدل، وضعیت، گزارشِ QC، جدولِ فایل‌ها) و `Product3DPull` (دریافتِ موقتِ فایل از سرورِ پردازش).
- `public.py` — صفحهٔ عمومیِ نمایشِ مدل (iframe-پذیر)، JSON ِ عمومی و سرو کردنِ model-viewer.
- `services.py` — منطقِ سایت: ساخت، تلاشِ دوباره با مدلِ جایگزین/عکسِ بیشتر، همگام‌سازی و آوردنِ بستهٔ وب، دریافتِ فایل‌های بزرگ، کتابخانهٔ عکس/ویدیو، داراییِ up3d (فقط مدیرِ سامانه)، نمایشِ عمومی، متن‌های فارسیِ انتظار؛ رقمِ فارسی در اندازه‌ها (`num_text`)، آمادگیِ موتورها (`engine_ready`)، نشانیِ پایهٔ عمومی از `UPMARKET_PUBLISHING`.
- `tasks.py` — نگهبانِ دوره‌ایِ هر ۳ دقیقه (`apps.product3d.tasks.sweep`).
- `tests.py` — آزمون‌های API و صف با «گرهٔ» شبیه‌سازی‌شده.
- `tests_pipeline.py` — آزمون‌های لولهٔ سرورِ پردازش (ریاضیِ مش، عکس، QC، Blender واقعی، اعتبارسنجی با ورودِ دوباره، لولهٔ کامل).
- `tests_embed.py` — آزمون‌های بلوکِ «مدل سه‌بعدی» در سایت‌ساز (پیوندِ امن، iframe ِ تنبل، جای‌نگهدار).
- `tests_sizes.py` — آزمون‌های اندازهٔ واقعی از مشخصاتِ محصول و API ِ size-hints.
- `tests_wait.py` — آزمونِ سقفِ انتظارِ یک‌هفته‌ای و پیامِ فارسیِ آن.
- `urls.py` — مسیرهای HTTP (پنل و عمومی).
- `views.py` — API ِ پنل: فهرست، ساخت، جزئیات، لغو، تلاشِ دوباره، دریافت، کتابخانه، up3d، نمایشِ عمومی، پیشنهادِ اندازه از مشخصاتِ محصول.
- `vendor/model-viewer.min.js` — model-viewer ۴٫۴٫۰ (Google، Apache-2.0) بدونِ تغییر؛ مجوز: `vendor/LICENSE-model-viewer.txt`.

### `backend/apps/product3d/migrations/`

- `0001_initial.py` — جدول‌های `Product3D` و `Product3DPull`.

### `frontend/src/features/content/product3d/`

- `Product3DPage.tsx` — صفحهٔ «مدل سه‌بعدی از عکس محصول»: وضعیتِ سرورِ پردازش، فرمِ ساخت، فهرست، جزئیات (نمایشگر، ویدیو، زاویه‌ها، QC، پیشنهادها، فایل‌ها، استفاده در NM، کدِ جاسازی).
- `ModelViewer.tsx` — نمایشگرِ model-viewer با بارِ تنبل (بدونِ وابستگیِ تازهٔ npm).
- `api.ts` — کلاینتِ API و نوع‌ها؛ `parseDim` (اندازه با رقمِ فارسی/عربی و «٫»).

### `processing/product3d/`

- `README-fa.md` — نقشهٔ لولهٔ عکس←سه‌بعدی روی سرورِ پردازش.
- `p3d_blender.py` — مرحله‌های Blender: build، render (نگاشتِ رنگِ فروشگاهیِ Khronos PBR Neutral)، encode، validate.
- `p3d_infer.py` — موتورهای تصویر←سه‌بعدی (TripoSR، Hunyuan3D-2 mini، synthetic).
- `p3d_mesh.py` — ریاضیِ مش و سیلوئت (numpy).
- `p3d_pipeline.py` — هماهنگ‌کنندهٔ لوله و بسته‌بندی.
- `p3d_prep.py` — آماده‌سازیِ عکس و حذفِ پس‌زمینه.
- `p3d_qc.py` — کنترلِ کیفیت و حکمِ فارسی (با سقف‌های سختِ سیلوئت، سوراخِ بافت، رنگ و براقی: `cap_verdict`؛ سنجهٔ رنگ و براقیِ مدل در برابرِ عکس: `color_check`).
- `p3d_source.py` — پیش‌بررسیِ عکسِ منبع (خط‌نگاری، تصویرِ خالی، محصولِ خیلی کوچک، هم‌رنگِ پس‌زمینه) با متنِ فارسی؛ سایت پیش از صف و گره پیش از موتور همان را صدا می‌زنند.
- `p3d_selftest.py` — سنجشِ نصب و عکسِ آزمون.
- `p3d_synth.py` — بطری و عکسِ ساختگی برای آزمون.
- `setup_patch.py` — وصلهٔ نصب برای کدِ TripoSR و Hunyuan3D-2 (Hunyuan: pymeshlab اختیاری با جانشینِ `MeshSet`، نشانگرِ `NM-PATCH2`).

### `processing/` — فایل‌های تازهٔ این قابلیت

- `product3d_jobs.py` — انواعِ کارِ `product3d.build/fetch/drop/selftest`، گزارشِ توانایی در heartbeat و نگهداریِ دارایی‌ها روی گره.
- `requirements.d/product3d.json`، `requirements.d/product3d-hunyuan.json` — نصبِ خودکارِ محیط و مدل‌ها (bootstrap.py).

### `tools/` — فایل تازه

- `p3d_browser_check.py` — بررسیِ مرورگرِ بی‌سر (Playwright) برای صفحهٔ عمومیِ نمایشِ مدلِ سه‌بعدی: model-viewer ثبت شده، مدل بار شده، ابعادِ واقعی، RTL، AR، رندرِ غیرِ خالی.

### `tools/p3d_node_e2e/` — آزمونِ سرتاسریِ واقعیِ product3d روی سرورِ پردازش

- `README-fa.md` — هدف، فایل‌ها و اجرای آزمونِ واقعیِ TripoSR/Hunyuan روی عکس‌های واقعیِ محصول.
- `make_kit.sh` — ساختِ کیت (کدِ processing/product3d، ۴ عکسِ واقعیِ کالا، photos.json؛ با ENGINES ⇐ e2e.json ِ دور) روی VPS.
- `when_pc_up.sh` — گذاشتنِ کیت روی PC و ثبتِ کارِ `p3d-e2e[-<دور>]` در NM-Autopilot؛ آوردنِ نتیجه پس از `e2e.done` (نام‌ها از پوشهٔ دور).
- `e2e.ps1` — کارِ پنهانِ SYSTEM روی PC که `p3d_e2e.py` را با پایتونِ venvs/product3d اجرا می‌کند.
- `p3d_e2e.py` — اجرای لوله برای هر عکس × موتورِ دور (`pick_engines`)، `summary.json`، `compare.jpg`، `e2e.done`.
- `test_p3d_e2e.py` — آزمونِ واحد (بی GPU).

### `frontend/tests/` — فایل‌های این قابلیت

- `product3d-render.test.tsx` — رندرِ کارت‌ها و جزئیاتِ «مدل سه‌بعدی از عکس» به HTML (esbuild + node، بی‌مرورگر) و کمک‌های api.ts.
- `browser/product3d_e2e.py` — آزمونِ مرورگریِ بی‌سرِ پنل پس از استقرار (فقط‌خواندنی؛ Playwrightِ سرور).

### `docs/product3d/`

- `README-fa.md` — معماری، انتخابِ مدل، قراردادِ مختصات، خروجی‌ها و عملیاتِ «مدل سه‌بعدی از عکس محصول».

### `backend/apps/products/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — بستهٔ پایتون «products» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `admin.py` — تنظیمِ پنلِ ادمینِ Django برای مدل‌های این اپ (اپ «products»).
- `apps.py` — پیکربندیِ AppConfig این اپ در Django (اپ «products»).
- `digital.py` — آیا این محصول خدمتِ دیجیتال است یا کالای فیزیکی؟
- `inquiry_audit.py` — وارسیِ «قیمتِ ۰» در متن‌های تولیدشده برای محصولاتِ «استعلام قیمت» (فقط‌خواندنی؛ هیچ ردیفی را عوض نمی‌کند).
- `models.py` — مدل‌های کاتالوگِ محصول: Category، Product (موجودی/قیمت/سود)، ProductVariant، ProductAttribute و ProductImage.
- `pricing.py` — «استعلام قیمت»: قیمتِ صفرِ محصولی که قیمتش منتشر نشده «رایگان» نیست (قیمتِ صفر + یادداشتِ «استعلام»)؛ کاتالوگ، ارائه، کارتِ پنل و واقعیت‌های برنامه از همین می‌پرسند.
- `serializers.py` — سریالایزرهای DRF (تبدیلِ مدل ⇄ JSON و اعتبارسنجی) (اپ «products»).
- `tests.py` — آزمون‌های «tests» (Django TestCase)؛ اجرا: manage.py test
- `tests_digital_surfaces.py` — A digital service (Chagher) must not be asked for «other angles» or sent to Digikala to find «competitors»: the product tabs «حالت پیشرفته» and «تحلیل بازار» said…
- `tests_inquiry_everywhere.py` — «استعلام قیمت» همه‌جا (sweep3): پرامپت‌های هوش مصنوعی، APIِ هستهٔ محصول، کاتالوگِ عاملِ فروش، فهرستِ shoot/طراحی، سایتِ تولیدشده و وارسیِ فقط‌خواندنی.
- `tests_is_digital.py` — The product API says which products are services, so the panel stops printing «۹۹۹۹ قابل فروش» for a service that has no stock.
- `tests_no_price.py` — آزمونِ «محصولِ بی‌قیمت = استعلام قیمت» برای هر فروشگاه (sweep2): ساختِ بدونِ `price`، «۰» صریح، APIِ موبایل، بستهٔ کمپین و گزارشِ سود.
- `tests_numbers.py` — آزمون‌ها: «numbers» — Prices and stock typed the way a Persian keyboard produces them.
- `tests_pricing.py` — آزمون‌های «استعلام قیمت»: قیمتِ صفرِ منتشرنشده ≠ رایگان؛ رایگانِ واقعی و قیمتِ مثبت دست‌نخورده.
- `urls.py` — مسیرهای URLِ این اپ (به urls اصلی include می‌شود) (اپ «products»). استفاده‌کننده‌ها: config/urls.py.
- `views.py` — viewهای HTTP/API این اپ (اپ «products»).

### `backend/apps/products/management/`

- `__init__.py` — بستهٔ دستورهای مدیریتیِ اپِ products.

### `backend/apps/products/management/commands/`

- `__init__.py` — دستورهای مدیریتیِ اپِ products (فعلاً فقط price_inquiry_audit: وارسیِ فقط‌خواندنیِ «قیمتِ ۰» برای محصولاتِ استعلامی).
- `price_inquiry_audit.py` — دستورِ `manage.py price_inquiry_audit`: گزارشِ فقط‌خواندنیِ «قیمتِ ۰» در متن‌های تولیدشده برای محصولاتِ «استعلام قیمت».

### `backend/apps/products/migrations/`

- `migrations/` — 6 فایلِ مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).

### `backend/apps/project_importer/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — بستهٔ پایتون «project_importer» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `admin.py` — تنظیمِ پنلِ ادمینِ Django برای مدل‌های این اپ (اپ «project_importer»).
- `analyzer.py` — تحلیلِ ایستای یک پروژهٔ جنگوی موجود (idea.md §۸) — فقط با `ast`، بدونِ اجرای کد.
- `api.py` — APIِ واردکردنِ پروژهٔ جنگوی موجود: فرم/اجرای واردکردن، گزارشِ سازگاری، نصبِ وابستگی‌ها در محیطِ جدا، بازخوانیِ قالب از دیسک.
- `apps.py` — پیکربندیِ AppConfig این اپ در Django (اپ «project_importer»).
- `importer.py` — واردکردنِ پروژهٔ جنگوی موجود: ZIP ⇒ Workspace ⇒ تحلیل ⇒ متادیتای استودیو + گزارشِ سازگاری.
- `models.py` — مدلِ ImportReport: گزارشِ تحلیل/وارد کردنِ یک پروژهٔ Django (سطح و پیام‌ها).

### `backend/apps/project_importer/migrations/`

- `migrations/` — 1 فایلِ مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).

### `backend/apps/projects/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — بستهٔ پایتون «projects» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `admin.py` — تنظیمِ پنلِ ادمینِ Django برای مدل‌های این اپ (اپ «projects»).
- `api.py` — APIِ JSONِ استودیو (زیرِ /api/v1/studio/) — همان منطقِ رابطِ HTML ِ قدیمی، بی‌قالب.
- `api_urls.py` — همهٔ نشانی‌های APIِ استودیو — در config/urls.py با `path("api/v1/studio/", include("apps.projects.api_urls"))` سوار می‌شود. رابطِ گرافیکی صفحه‌های پنلِ React است…
- `apps.py` — پیکربندیِ AppConfig این اپ در Django (اپ «projects»).
- `c21_api.py` — API ِ قطعه‌های 21st در سایت‌ساز (فقط مدیر): پیش‌نمایشِ تصویری، پیش‌نمایشِ زنده با پوستهٔ پروژه، گرفتنِ بلوکِ آمادهٔ درج، و فرمانِ تبدیل.
- `c21st_api.py` — API ِ کاتالوگِ 21st.dev (فقط مدیر): جست‌وجو، وضعیتِ خزش، شروعِ خزش، کلیدِ API ِ مالک و گرفتنِ کدِ یک قطعه.
- `design_sources_api.py` — API ِ «منبع‌های طراحی» (فقط مدیر): کلِ دادهٔ ui-ux-pro-max با جست‌وجو، توکن‌های سبک‌ها، و رهنمودهایی که به هوشِ مصنوعی می‌رسد.
- `helpers.py` — منطقِ مشترکِ APIِ استودیو.
- `models.py` — مدل‌های استودیو — «تعریفِ ساختاریافته»ای که موتورِ تولید از رویش کد می‌سازد.
- `tasks.py` — کارهای پس‌زمینهٔ انتشارِ سایت.
- `tests_builder.py` — آزمون‌های ویرایشگرِ دیداری: سازگاری، رندر، امنیت، API، انتشارِ واقعی و هم‌کاری با AI.
- `tests_c21fix.py` — اصلاحاتِ بازبینیِ ۱۱/۱۶ روی «منبع‌های طراحی + خزندهٔ 21st.dev»:
- `tests_c21r3.py` — اصلاحاتِ دورِ سومِ بازبینی (۱۱/۱۷) روی «منبع‌های طراحی + 21st.dev»:
- `tests_c21r4.py` — اصلاحاتِ دورِ چهارمِ بازبینی (۱۱/۱۷) روی «منبع‌های طراحی + 21st.dev»:
- `tests_c21r5.py` — دورِ پنجمِ بازبینی (۱۱/۱۸) روی «منبع‌های طراحی + 21st.dev»:
- `tests_c21st.py` — کاتالوگِ 21st.dev در سایت‌ساز: خزشِ فهرست (فقط .md)، جست‌وجو، «نزدیک‌ترین قطعهٔ ما»، الهام برای AI زیرِ سقف، کلیدِ API و گرفتنِ کد.
- `tests_c21x.py` — 21st.dev کامل: خزندهٔ مؤدب (robots، نقشهٔ سایت، تلاشِ مجدد، ازسرگیری)، فیلترِ مجوز، منبعِ کد (نمونهٔ استفاده + مخزنِ عمومی)، تبدیلِ React/Tailwind به قطعهٔ امن…
- `tests_chagher_draft.py` — پیش‌نویسِ صفحهٔ فرودِ چغر — کیفیت (۲۰۲۶-۱۱-۱۴): لوگو در سربرگ و پابرگ، نمادِ درست برای هر مورد، بی‌پیوندِ «#»، یک جای تصویرِ روشن (نه اسکرین‌شاتِ ساختگی)، و به‌روزرسانیِ…
- `tests_hosting.py` — آزمون‌های انتشارِ واقعی و کارهای باقی‌مانده: اعتبارسنجی، دامنه‌های ممنوع، بازگشتِ خودکار، ظرفیت، زیرمنو، عدد، نقشه، پیام‌ها و ویرایشِ بی‌خطرِ قالب. فرمان‌های سیستمی…
- `tests_placeholders.py` — «هنوز نمونه است» پیش از انتشار (۲۰۲۶-۱۱-۱۴): «انتشار» سایت را با یک کلیک روی اینترنت می‌برد و متنِ نمونه، شمارهٔ ساختگی، info@example.com و پیوندِ «#» هم همراهش می‌رفت…
- `tests_style_layout.py` — سبک‌های سایت‌ساز در فارسی (۲۰۲۶-۱۱-۱۴): «مجله‌ای» عنوان و توضیح را کنارِ هم می‌چید و حرفِ اولِ درشت (drop cap) حرفِ فارسی را از کلمه می‌کَند؛ تیترِ سربرگ در چند سبک یک…
- `tests_styles.py` — آزمونِ «سبک‌های طراحی + قطعه‌های آماده» در سایت‌ساز.
- `tests_styles_full.py` — کلِ ui-ux-pro-max در سایت‌ساز: واردکننده، همهٔ سبک‌ها (۸۹ تا؛ ۱۴ دست‌ساز + ۷۵ خودکار)، نگاشتِ قلم‌های لاتین به فارسی، API ِ «منبع‌های طراحی» و رهنمودهای کوچکِ AI.
- `tests_styles_openfix.py` — آزمون‌ها: «styles openfix» — Site builder style picker, fixes of the review of 2026-11-13.
- `validators.py` — وارسیِ ورودی‌های فرم‌های گرافیکی — تا هیچ فرمی کدِ خراب نسازد.

### `backend/apps/projects/browser_checks/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `check_all_styles.py` — بررسیِ مرورگریِ همهٔ سبک‌های سایت‌ساز (۱۴ دست‌ساز + تولیدشده از ui-ux-pro-max) از جمله پیش‌نویسِ فرودِ چغر.
- `check_c21_in_styles.py` — بررسیِ مرورگری: آیا کامپوننت‌های واردشدهٔ 21st.dev داخلِ صفحه‌های تم‌دار خوانا می‌مانند؟
- `check_c21_runtime_e2e.py` — بررسیِ سرتاسریِ مرورگری صفحهٔ منتشرشدهٔ بخش‌های تعاملیِ 21st.dev.
- `check_panel_pages.py` — Real-browser check of the new panel pages with the REAL backend: «منبع‌های طراحی» (design sources), the style picker (89 styles, search, groups) and the 21st.dev browser…
- `check_style_layout.py` — بررسیِ چیدمانِ ۱۴ سبکِ سایت‌ساز در مرورگرِ واقعی (فارسی/راست‌به‌چپ).
- `check_text_contrast.py` — بررسیِ کنتراستِ متنِ رندرشدهٔ سبک‌ها (WCAG AA) در مرورگرِ واقعی.
- `render_style_pages.py` — صفحهٔ خانهٔ هر سبک را بدونِ دیتابیس به‌صورتِ HTML مستقل رندر می‌کند و فونت‌ها را کنارش کپی می‌کند.

### `backend/apps/projects/builder/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — بستهٔ پایتون «builder» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `ai_context.py` — آنچه در «حالتِ AI» به مدل می‌رسد: سبکِ انتخاب‌شده (توکن‌ها) + چند قطعهٔ کم‌وبیش مرتبط به‌عنوان آجر — نه کلِ کتابخانه.
- `api.py` — APIِ ویرایشگرِ دیداری — زیرِ /api/v1/studio/projects/<slug>/builder/…
- `blocks_css.py` — CSSِ پایهٔ بلوک‌ها؛ در پروژهٔ تولیدشده می‌شود static/css/blocks.css و بی‌جاوااسکریپت کار می‌کند.
- `c21_contrast.py` — خوانایی قطعه‌های 21st.dev روی پوسته‌های روشن و تیره («جزیرهٔ رنگ»).
- `c21_convert.py` — تبدیلِ قطعهٔ React/Tailwind به «قطعهٔ جاسازی‌شدهٔ امنِ» سایت‌ساز (HTML ساکن + CSSِ محدود به خودش + شکاف‌های متن/تصویر/پیوند).
- `c21_crawl.py` — خزندهٔ مؤدبِ 21st.dev: کلِ فهرستِ عمومی (نقشهٔ سایت)، جزئیاتِ هر قطعه (مجوز، برچسب، وابستگی، کتابخانه)، صفحهٔ کتابخانه‌ها (مخزنِ GitHub) و تصویرِ پیش‌نمایش. قابلِ…
- `c21_embed.py` — بلوکِ «قطعهٔ 21st» (نوعِ ``c21``): یک قطعهٔ تبدیل‌شده (c21_convert) در صفحه؛ رندر، CSS، پیش‌نمایش، پیشنهاد برای AI.
- `c21_net.py` — اتصالِ پایدار به 21st.dev از اینترنتِ ایران (خزندهٔ c21_crawl).
- `c21_node.py` — خزشِ 21st.dev روی سرورِ گرافیکی (کارِ ``crawl21.run``) — راهِ جایگزین وقتی سرورِ سایت نمی‌تواند (مسدود شد، یا صفحه نیازِ مرورگرِ واقعی دارد).
- `c21_pipeline.py` — از کاتالوگِ خزیده‌شده تا قطعهٔ قابلِ درج: برای هر کتابخانه‌ای که مخزنِ عمومیِ GitHub دارد (و مجوزش آزاد است)، قطعه‌های با مجوزِ آزادِ 21st.dev را پیدا می‌کند، «نمونهٔ…
- `c21_rtl.py` — سنجشِ راست‌به‌چپ و موبایلِ قطعه‌های تبدیل‌شده در مرورگرِ واقعی (Chromium بی‌سر) — ``deploy/c21/rtl_check.py``.
- `c21_runtime.py` — رانتایمِ کوچکِ «تعامل» برای قطعه‌های 21st (دورِ ۵، ۱۱/۱۸).
- `c21_source.py` — منبعِ کدِ قطعه‌های 21st.dev — فقط راه‌های روا:
- `c21_translate.py` — فارسی‌کردنِ متن‌های نمونهٔ قطعه‌های 21st.dev (همه انگلیسی‌اند؛ بازبینیِ ۱۱/۱۷: «all text is English»).
- `c21st.py` — کاتالوگِ 21st.dev برای سایت‌ساز: خزیدنِ فهرستِ عمومی (نه کد)، جست‌وجو، «الهام برای AI»، و گرفتنِ کد فقط با کلیدِ API ِ خودِ مالک.
- `canvas.py` — ساختِ پیش‌نمایشِ بوم با همان رندرکننده.
- `canvas_tags.py` — جایگزینِ بی‌خطرِ چند تگ برای بوم: روی بوم نشانی‌های پروژه وجود ندارند.
- `catalog.py` — فهرستِ بلوک‌ها و تنظیماتشان — تنها منبعِ حقیقت (از جمله `model3d`: نمایشگرِ مدلِ سه‌بعدیِ محصول از «مدل سه‌بعدی از عکس»).
- `chagher_draft.py` — پیش‌نویسِ صفحهٔ فرودِ «چغر» با سبکِ طراحی و قطعه‌های آماده — بررسیِ واقعیِ کیفیتِ سایت‌ساز با محصولِ خودِ مالک.
- `clean.py` — پاک‌سازیِ سندِ بلوک‌ها: چیزی که از مرورگر می‌آید هرگز مستقیم به خروجی نمی‌رسد.
- `fonts_extra.py` — قلم‌های فارسی‌پذیرِ افزوده (همه OFL از fontsource؛ پ چ ژ گ ک ی و رقم‌های فارسی در فایلِ هر قلم هست و آزمون با fontTools می‌سنجد).
- `genhook.py` — نقطه‌های اتصال به موتورِ تولید.
- `icons.py` — نمادهای خطیِ درون‌خطی (SVG) — بی‌وابستگی به CDN یا فونتِ نمادین؛ هم در پنل و هم در خروجی.
- `importer.py` — HTML ⇐⇒ بلوک‌ها: هر چیزی که شناخته نشود «کدِ سفارشی» می‌شود؛ هیچ‌وقت حذف نمی‌شود.
- `media.py` — کتابخانهٔ رسانهٔ هر پروژه.
- `nb_filters.py` — عدد و تاریخِ فارسی در بلوک‌های پویا — ساختهٔ استودیو؛ دستی ویرایش نکن.
- `placeholders.py` — «هنوز نمونه است» — جاهایی از سایت که پیش از انتشار روی اینترنت باید با چیزِ واقعی عوض شوند.
- `publish.py` — پیش‌نویس، انتشار، نسخه‌ها و هم‌زمانی با AI/کد.
- `render.py` — تنها رندرکنندهٔ بلوک‌ها: سند ⇐ HTML (قالبِ جنگو) + CSS؛ `model3d_embed` پیوند/کد/توکنِ مدلِ سه‌بعدی را به نشانیِ امنِ نمایشگر تبدیل می‌کند.
- `safe_edit.py` — ویرایشِ متن و عکسِ قالب‌های کدی (پروژهٔ واردشده و قالبِ ویوهای CRUD) بی‌دست‌زدن به تگ‌های قالب.
- `starters.py` — صفحه‌های آمادهٔ فارسی برای شروع + سربرگ و پابرگِ پیش‌فرض.
- `theme.py` — پوستهٔ سایت: رنگ‌ها، فونت‌ها، شکلِ دکمه — یک رنگ را عوض کن، کلِ سایت عوض می‌شود.
- `variants.py` — چیدمانِ بخش‌ها (section variants): هر بلوکِ آماده می‌تواند چند چیدمانِ دیگر هم داشته باشد.

### `backend/apps/projects/builder/assets/chagher/`

- `README.md` — Chagher logo (draft landing page)
- `*.webp` ×1 — دارایی/داده (نمونه: `logo.webp`).

### `backend/apps/projects/builder/assets/fonts/`

- `coverage.json` — دادهٔ JSON (پیکربندی/دارایی).
- `*.txt` ×33 — دارایی/داده (نمونه: `LICENSE-fontsource-almarai.txt`، `LICENSE-fontsource-amiri.txt`، `LICENSE-fontsource-aref-ruqaa.txt`، …).
- `*.woff2` ×79 — دارایی/داده (نمونه: `alexandria-arabic-wght-normal.woff2`، `alexandria-latin-wght-normal.woff2`، `almarai-arabic-400-normal.woff2`، …).

### `backend/apps/projects/builder/components/`

- `__init__.py` — کتابخانهٔ «قطعه‌های آماده» (سربرگ، ویژگی، قیمت، نظر، دعوت، پابرگ، سربرگِ سایت، کارت، گالری).
- `base_css.py` — CSSِ مشترکِ قطعه‌های آماده. همه‌چیز با متغیرهای پوسته (--brand، --ink، --card، --line، --r) و متغیرهای سبک (--st-*، با مقدارِ پیش‌فرض) نوشته شده؛ پس با عوضِ شدنِ سبک یا…
- `engine.py` — موتورِ قالبِ قطعه‌های آماده: یک قالبِ HTML با «شکاف»‌ها ⇒ همان HTMLِ بلوک‌های سایت‌ساز (با ویرایشِ درجا روی بوم).
- `import_sources.py` — سنجشِ مبدأ و مجوزِ قطعه‌های «adapted» — فقط چند درخواستِ سبکِ عمومی، نه خزیدنِ سایت.
- `lib_cards.py` — کارت‌ها (۵ قطعه) و گالری و نوارِ نشان‌ها (۴ قطعه).
- `lib_chrome.py` — سربرگ‌های سایت (۴ قطعه، فقط در «سربرگ») و پابرگ‌ها (۴ قطعه، فقط در «پابرگ»).
- `lib_features.py` — ویژگی‌ها (۶ قطعه)، گام‌ها و روند (۲ قطعه) و پرسش‌های پرتکرار (۱ قطعه).
- `lib_hero.py` — سربرگ‌های بزرگِ ابتدای صفحه (۶ قطعه). متن‌های پیش‌فرض نمونه‌اند و باید با متنِ واقعی عوض شوند.
- `lib_pricing.py` — قیمت و بسته‌ها (۴ قطعه). قیمت‌های پیش‌فرض نمونه‌اند؛ قیمتِ واقعی را خودت بنویس.
- `lib_social.py` — نظرِ مشتریان (۵ قطعه) و دعوت به اقدام (۴ قطعه). متن‌های پیش‌فرض نمونه‌اند؛ هیچ نامِ واقعی، آمار یا قیمتی در آن‌ها نیست.
- `provenance.py` — مبدأ و مجوزِ هر قطعهٔ آماده — برای هر قطعه روشن است از کجا آمده و با چه مجوزی می‌شود به‌کارش برد.
- `spec.py` — سازندهٔ تعریفِ قطعه‌ها: شکاف‌ها (فیلدهای فرمِ تنظیمات) و خودِ قطعه.

### `backend/apps/projects/builder/components/dataset/`

- `LICENSE-magicui.txt` — مجوزِ MIT ِ قطعه‌های magicui واردشده.
- `sources_checked.json` — دادهٔ JSON (پیکربندی/دارایی).

### `backend/apps/projects/builder/styles/`

- `__init__.py` — سبک‌های طراحیِ سایت‌ساز: توکن‌ها، لایهٔ CSS، اعمال روی پوسته و صفحه، و دادهٔ مرجعِ ui-ux-pro-max.
- `check_fonts.py` — گزارشِ پوششِ حروفِ فارسی در قلم‌های سایت‌ساز → `assets/fonts/coverage.json`.
- `css.py` — لایهٔ CSSِ یک سبکِ طراحی: توکن‌ها ⇒ متغیرهای `--st-*` ⇒ قاعده‌هایی که کلاس‌های `nb-*` را به آن‌ها وصل می‌کنند.
- `data.py` — چهارده سبکِ طراحی. هر سبک = توکن‌های طراحی (رنگ، قلم، گردی، سایه، تاری، حاشیه، فاصله، حرکت) + چیدمانِ پیش‌فرضِ بخش‌ها.
- `fonts_fa.py` — نگاشتِ «جفتِ قلمِ لاتین» (۷۴ جفتِ ui-ux-pro-max) به «جفتِ قلمِ فارسیِ مجوزدار».
- `gen_archetypes.py` — «الگو»های ظاهریِ سبک‌های خودکار: هر الگو از یک پالت ``Pal`` توکن‌های ``--st-*`` و چند قاعدهٔ CSSِ ویژه می‌سازد.
- `gen_core.py` — هستهٔ ساختِ سبک‌های خودکار از دادهٔ ui-ux-pro-max: ابزارِ رنگ (تباینِ WCAG) و «الگوهای» ظاهری (archetype).
- `generated.py` — سبک‌های طراحیِ «خودکار» از کلِ دادهٔ ui-ux-pro-max (MIT): برای هر سبکِ آن مخزن که سبکِ دست‌سازی ندارد یک سبکِ کامل می‌سازیم.
- `harden.py` — سخت‌کردنِ خوانایی (بازبینیِ ۱۱/۱۶): «هر سبک تباین‌سنجی شده» فقط جفت‌رنگ‌های پالت را می‌سنجید؛ در مرورگر ۴۱ از ۸۹ سبک متنِ زیر ۴٫۵:۱ داشت (نشانِ بالای هیرو، لینک‌های…
- `import_uiux.py` — وارد کردنِ دادهٔ «ui-ux-pro-max-skill» (مجوز MIT) به یک فایلِ JSON کوچک داخلِ مخزن.
- `import_uiux_full.py` — وارد کردنِ «کاملِ» مخزنِ ui-ux-pro-max-skill (مجوز MIT) به فایل‌های JSONِ داخلِ مخزنِ ما.
- `uiux.py` — دادهٔ کاملِ «ui-ux-pro-max-skill» (MIT، Next Level Builder): سبک‌ها، پالت‌ها، جفتِ قلم‌ها، رهنمودهای UX، الگوهای صفحهٔ فرود، نمودارها، محصولات، استدلالِ طراحی، پشته‌ها…

### `backend/apps/projects/builder/styles/dataset/`

- `LICENSE-ui-ux-pro-max-skill.txt` — مجوزِ MIT ِ مخزنِ ui-ux-pro-max-skill که دادهٔ سبک‌ها از آن واردشده.

### `backend/apps/projects/builder/styles/dataset/uiux/`

- `app.json` — دادهٔ JSON (پیکربندی/دارایی).
- `brand.json` — دادهٔ JSON (پیکربندی/دارایی).
- `charts.json` — دادهٔ JSON (پیکربندی/دارایی).
- `colors.json` — دادهٔ JSON (پیکربندی/دارایی).
- `docs.json` — دادهٔ JSON (پیکربندی/دارایی).
- `fonts.json` — دادهٔ JSON (پیکربندی/دارایی).
- `google_fonts.json` — دادهٔ JSON (پیکربندی/دارایی).
- `icons.json` — دادهٔ JSON (پیکربندی/دارایی).
- `index.json` — دادهٔ JSON (پیکربندی/دارایی).
- `landing.json` — دادهٔ JSON (پیکربندی/دارایی).
- `motion.json` — دادهٔ JSON (پیکربندی/دارایی).
- `products.json` — دادهٔ JSON (پیکربندی/دارایی).
- `react.json` — دادهٔ JSON (پیکربندی/دارایی).
- `reasoning.json` — دادهٔ JSON (پیکربندی/دارایی).
- `slides.json` — دادهٔ JSON (پیکربندی/دارایی).
- `stacks.json` — دادهٔ JSON (پیکربندی/دارایی).
- `styles.json` — دادهٔ JSON (پیکربندی/دارایی).
- `ux.json` — دادهٔ JSON (پیکربندی/دارایی).

### `backend/apps/projects/hosting/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `api.py` — APIِ انتشار روی اینترنت — زیرِ /api/v1/studio/projects/<slug>/hosting/ . فقط کارمند (مثلِ بقیهٔ سایت‌ساز).
- `domains.py` — دامنهٔ سفارشی: پاک‌سازیِ ورودی، سایت‌های ممنوع، بررسیِ DNS و متنِ راهنمای فارسی.
- `publisher.py` — انتشارِ واقعیِ سایت روی اینترنت: نسخه‌سازی، مهاجرت، جابه‌جاییِ اتمی، آزمایشِ سلامت، بازگشتِ خودکار.
- `sysops.py` — تنها جایی که انتشارِ سایت به سیستم‌عامل دست می‌زند (کاربر، systemd، nginx، certbot).

### `backend/apps/projects/management/`

- `__init__.py` — بستهٔ پایتون «management» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).

### `backend/apps/projects/management/commands/`

- `__init__.py` — بستهٔ پایتون «commands» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `c21_crawl.py` — خزشِ مؤدبانهٔ 21st.dev تا تمام شدن (یا تا سقفِ زمان)؛ قابلِ ازسرگیری.
- `c21_pipeline.py` — تبدیلِ قطعه‌های 21st.dev به «قطعهٔ قابلِ درج» (نوبتی؛ قابلِ ازسرگیری).
- `c21_recheck.py` — سنجشِ دوبارهٔ همهٔ قطعه‌های تبدیل‌شده در مرورگر (RTL، «خالیِ ایستا»، خوانایی روی پوستهٔ روشن/تیره، رویِ‌هم‌افتادگی، «بی‌متن»).
- `c21_reconvert.py` — قطعه‌های 21st.dev که پیش‌تر تبدیل شده‌اند را با مبدّلِ تازه دوباره می‌سازد (از همان commit ِ ذخیره‌شده) و در مرورگر می‌سنجد.
- `chagher_landing_draft.py` — ساختِ پروژهٔ پیش‌نویسِ «صفحهٔ فرودِ چغر» در سایت‌ساز (فقط پیش‌نویس؛ منتشر نمی‌شود).
- `refresh_chagher_draft.py` — پیش‌نویس‌های ساخته‌شدهٔ «صفحهٔ فرودِ چغر» را به آخرین طرح می‌رساند: لوگو در سربرگ و پابرگ، نمادهای درست، بی‌پیوندِ «#»، جای تصویرِ بالای صفحه.

### `backend/apps/projects/migrations/`

- `migrations/` — 4 فایلِ مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).

### `backend/apps/projects/tests_data/`

- `__init__.py` — بستهٔ پایتون «tests_data» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `generator_golden.json` — هشِ خروجیِ موتورِ تولید برای سه پروژهٔ نمونهٔ golden_cases.py (با هر تغییرِ عمدیِ موتور در همان کامیت تازه می‌شود).
- `golden_cases.py` — سه پروژهٔ نمونه که خروجیِ موتورِ تولیدشان با کدِ پیش از ویرایشگرِ دیداری ثبت شده (generator_golden.json).

### `backend/apps/pronunciation/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — بستهٔ پایتون «pronunciation» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `admin.py` — تنظیمِ پنلِ ادمینِ Django برای مدل‌های این اپ (اپ «pronunciation»).
- `apps.py` — پیکربندیِ AppConfig این اپ در Django (اپ «pronunciation»).
- `evalrun.py` — «صدا ← تشخیصِ گفتار ← نرخِ خطای واژه»: سنجشِ این‌که لایهٔ تلفظ صدا را واقعاً روشن‌تر کرده.
- `models.py` — «تلفظ»: واژه‌نامهٔ فروشگاه، فهرستِ مشکل‌دارها و نتیجهٔ سنجشِ صدا → متن (ASR).
- `services.py` — منطقِ صفحهٔ «تلفظ»: واژه‌نامهٔ فروشگاه، پیش‌نمایشِ پیش/پس، فهرستِ مشکل‌دار.
- `tasks.py` — کارِ Celery ِ «تلفظ»: هر ۵ دقیقه (beat) سنجش‌های در جریان را یک گام جلو می‌برد و آزمونِ خودکارِ گره را نگه می‌دارد.
- `tests.py` — «تلفظ»: واژه‌نامهٔ فروشگاه، API، لایه روی هر موتور، سنجش (با کارهای ساختگیِ گره) و آزمونِ خودکارِ گره — بدونِ گره، بدونِ شبکه، بدونِ صدای واقعی.
- `tests_integration.py` — آزمون‌ها: «integration» — Integration fixes made at deploy time: (1) the acceptance test of the node kind `voice.pron_asr` (apps/compute/selftests/pron.py: pron_asr): one short Piper recording…
- `tests_round2.py` — «تلفظ»، دورِ دوم: هر نکتهٔ بازبینی یک آزمون دارد (کش، سیاستِ Edge، اعتبارسنجی، ۴۰۴، نگهداریِ فایل‌ها، نشانگرِ IPA، سرنخِ موشن، قلابِ سه‌بعدی).
- `tests_round3.py` — «تلفظ»، دورِ سوم: نمونهٔ صدای تنظیماتِ فروشگاه با لایه عوض می‌شود، پیام و برچسب‌های صفحه، اضافهٔ جمع در API.
- `tests_round4.py` — «تلفظ»، دورِ چهارم: متنِ بی‌صدا (فقط علامت/شکلک) پیامِ فارسی می‌گیرد، ردیفِ کهنهٔ «مشکل‌دار» بسته می‌شود، شمارشِ اضافه در API.
- `tests_round5.py` — «تلفظ»، دورِ پنجم: اضافهٔ خودکار پس از «هر/هیچ/چند»، ستونِ آوا همان است که Piper می‌گیرد، هر واژهٔ مشترک یک بار، «سُبح»، جدولِ ۴×۳ در API و در سند.
- `tests_round6.py` — «تلفظ»، دورِ ششم (رفعِ سریع پس از بازبینیِ v3.54): «بهتر / بهترین» یک واژه‌اند (نه «به» + «تر»)، نویسهٔ کنترلی (NUL) به Piper نمی‌رسد، «دکتر تغذیه» «تغذیهٔ» نمی‌گیرد.
- `urls.py` — مسیرهای URLِ این اپ (به urls اصلی include می‌شود) (اپ «pronunciation»). استفاده‌کننده‌ها: config/urls.py.
- `views.py` — «تلفظ» — API پنل (همه زیرِ ``stores/<id>/pronunciation/``).

### `backend/apps/pronunciation/migrations/`

- `migrations/` — 1 فایلِ مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).

### `backend/apps/regen/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — بستهٔ پایتونیِ «regen»؛ جز علامتِ بسته بودن چیزِ دیگری در این فایل نیست.
- `admin.py` — ثبتِ مدل‌های اپِ «regen» در ادمینِ جنگو (/admin/): RegenSession، RegenVersion.
- `apps.py` — پیکربندیِ اپِ Django «regen»: نام، برچسب و (در صورتِ وجود) کارهای هنگامِ بالا آمدنِ اپ.
- `models.py` — بازسازیِ یک تکه از وسطِ ویدیو: یک «جلسه» برای هر ویدیو، یک «نسخه» برای هر بار ساختن.
- `services.py` — گردشِ کارِ بازسازیِ تکه: منبع ⇐ جلسه ⇐ نسخه (آماده‌سازی ⇐ ساخت روی گره ⇐ چسباندن ⇐ آماده).
- `tasks.py` — کارهای Celery ِ بازسازیِ تکه. هیچ‌کدام منتظرِ سرورِ پردازش نمی‌ماند (نخِ Celery گرو نمی‌رود): poll خودش را هر چند ثانیه دوباره در صف می‌گذارد تا کارِ گره تمام شود.
- `tests.py` — «بازسازیِ یک تکه»: نقشه، گراف، و کلِ گردشِ API با یک ویدیوی واقعی و یک «سرورِ پردازشِ» شبیه‌سازی‌شده.
- `tests_audio.py` — صدای بازه و برش، از راهِ API ِ پنل، با ویدیوی واقعی (ffmpeg): همگامی، طول، crossfade، برش، شکلِ موج.
- `tests_node.py` — سمتِ گره، بی GPU: همان کدِ agent.py (h_comfy_graph ⇐ comfy_upload/comfy_run) با گرافِ «بازسازیِ تکه» در …
- `tests_prompt.py` — «بازسازیِ یک تکه»: ترجمهٔ پرامپتِ فارسی به انگلیسی با مدلِ متنیِ سامانه (apps.regen.services.model_prompt).
- `urls.py` — مسیرهای HTTP اپِ «regen» (پیشوند: /api/v1/): 10 مسیر؛ هر مسیر به یک نما در views.py وصل است.
- `views.py` — API ِ «بازسازیِ یک تکه» (پنل › فروشگاه › محتوا).

### `backend/apps/regen/migrations/`

- `migrations/` — 2 فایلِ مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).

### `backend/apps/shoot/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — بستهٔ پایتونیِ «shoot»؛ جز علامتِ بسته بودن چیزِ دیگری در این فایل نیست.
- `admin.py` — ثبتِ مدل‌های اپِ «shoot» در ادمینِ جنگو (/admin/): ShootSession، ShootTake، ShootOutput.
- `apps.py` — پیکربندیِ اپِ Django «shoot»: نام، برچسب و (در صورتِ وجود) کارهای هنگامِ بالا آمدنِ اپ.
- `checks.py` — وارسیِ هر برداشت، همان لحظه: تاری، نور، «محصول دیده می‌شود و وسطِ کادر است؟».
- `cut.py` — تدوینِ «فیلم‌برداری با راهنما» با موتورِ تبلیغِ کارگردان: برداشت‌های جلسه ⇐ پروژهٔ ادیتور ⇐ فیلمِ نهایی.
- `media.py` — فایل‌ها و ffmpeg ِ «فیلم‌برداریِ هدایت‌شده».
- `models.py` — فیلم‌برداری و عکاسیِ هدایت‌شده (پنل › محتوا، و دکمهٔ «عکس‌برداری با دوربین» در تعریفِ محصول).
- `plan.py` — تحلیلِ محصول ⇐ برنامهٔ عکاسی و فیلم‌برداری (shot plan).
- `poster.py` — پوسترِ تبلیغاتی (و کارتِ پایانیِ ویدیو) با Pillow روی سرورِ سایت.
- `render.py` — تدوینِ خودکار: برداشت‌ها ⇐ ویدیوی تبلیغاتیِ ۹:۱۶ (یا ۱:۱). همه روی سرورِ سایت با ffmpeg (nice).
- `services.py` — جلسه، برداشت (با آپلودِ تکه‌تکه و قابلِ ادامه) و خروجی‌ها.
- `tasks.py` — کارهای Celery ِ فیلم‌برداریِ هدایت‌شده (صفِ پیش‌فرضِ celery؛ همه روی سرورِ سایت به جز حذفِ پس‌زمینه).
- `tests.py` — آزمون‌های فیلم‌برداریِ هدایت‌شده: برنامه، الگوی جایگزین، وارسیِ عکس و ویدیو، آپلودِ تکه‌تکه، تدوین و پوستر.
- `tests_cut.py` — آزمون‌های تدوینِ «فیلم‌برداری با راهنما» با موتورِ تبلیغ (`cut.py`) و چیزهایی که برایش ساخته شد: لرزش‌گیرِ هر قطعه، فیلمِ چرخیدهٔ گوشی، برداشتی که در آن حرف می‌زنند، متنی که مالِ یک نماست، عکس‌ها، کارتِ پایانی در هر قاب.
- `urls.py` — مسیرهای HTTP اپِ «shoot» (پیشوند: /api/v1/): 9 مسیر؛ هر مسیر به یک نما در views.py وصل است.
- `views.py` — API ِ «فیلم‌برداریِ هدایت‌شده» (پنل › محتوا) و «عکس‌برداری با دوربین» (تعریفِ محصول).
- `voice.py` — صدای راهنمای فیلم‌برداری و گویندهٔ تبلیغ، با همان موتورِ گفتارِ سایت (services.audio.tts: Edge/Piper/…).

### `backend/apps/shoot/migrations/`

- `migrations/` — 1 فایلِ مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).

### `backend/apps/site_import/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — ورودِ فروشگاه از روی سایت (site_import): سایتِ خودِ مالک را مؤدبانه می‌خزد و از روی آن فروشگاه، برند و محصول‌های NM را می‌سازد.
- `apps.py` — پیکربندیِ AppConfig این اپ در Django (اپ «site_import»).
- `branding.py` — برند از روی سایت: لوگو (SVG ⇒ PNG)، پروفایلِ برند، متنِ «دانشِ برند»، شخصیتِ گفتار و کیتِ طراحی.
- `crawler.py` — خزندهٔ مؤدبِ سایت: robots.txt، حداکثر یک درخواست در ثانیه، خزشِ قابل‌ادامه، گرفتنِ تکه‌تکهٔ فایل‌های ثابت.
- `extract.py` — خواندنِ یک صفحهٔ HTML: عنوان، مسیر، عکس‌ها، جدول‌های سایز/کد، JSON-LD، پرسش‌وپاسخ، تماس و لوگو (فقط می‌خواند).
- `importer.py` — ساختِ فروشگاهِ NM از روی snapshot: فروشگاه، پروفایل، لوگو، دسته‌ها و مهم‌ترین محصول‌ها (بی‌تکرار، بی‌قیمتِ ساختگی؛ سایز/کدِ فشرده در متن، یک عکسِ WebP).
- `lean.py` — حالتِ «سبک» ورودِ فروشگاه: گزینه‌های حجم (`ImportOptions`)، انتخابِ چرخشیِ محصولِ مهم، فشرده‌سازیِ عکس (WebP ِ ≤۱۲۰۰px)، متنِ فشردهٔ سایز/کد و شمارِ واقعیِ دسته‌ها.
- `models.py` — مدل‌های «ورودِ فروشگاه از روی سایت»: ثبتِ هر ورود (SiteImport) و نگاشتِ «چیزِ سایت ⇐ چیزِ ساخته‌شده در NM» (SiteImportItem).
- `services.py` — هماهنگ‌کنندهٔ ورود: خزش ⇒ snapshot ⇒ سبک‌کردن ⇒ ساختِ فروشگاه ⇒ پاک‌کردنِ دادهٔ خام؛ بستهٔ فشرده (`export_pack`)؛ هم فرمان و هم API/Celery از همین‌جا می‌روند.
- `snapshot.py` — تبدیلِ صفحه‌های خزیده‌شده به «تصویرِ لحظه‌ایِ سایت»: برند، تماس، رنگ، لوگو، دسته‌ها، محصول‌ها و فهرستِ آنچه در سایت نیست.
- `tasks.py` — کارِ پس‌زمینهٔ «ورودِ فروشگاه از سایت» (Celery).
- `testkit.py` — ابزارِ آزمون: یک «سایتِ ساختگی» (برندِ خیالیِ «آکمه») با صفحه‌ها و عکس‌های کوچک؛ بدونِ شبکه و بدونِ دادهٔ واقعی.
- `tests.py` — آزمون‌های ورودِ فروشگاه از سایت: خزندهٔ مؤدب، استخراجِ صفحه، snapshot، ساختِ فروشگاهِ بی‌تکرار (حالتِ کامل) و API.
- `tests_fixes.py` — شمارِ اعلام‌شدهٔ سایت بر شمارِ شمرده‌شده مقدم است، ورودیِ نامعتبرِ API (`store_id`، `languages`) ⇒ ۴۰۰، ورودِ نیمه‌کارِ مانده بسته می‌شود (`expire_stale`) و ضربانِ ورودِ زنده.
- `tests_lean.py` — آزمون‌های حالتِ سبک: گزینه‌ها، انتخابِ محصولِ مهم، عکسِ WebP، متنِ فشرده، شمارِ واقعیِ دسته، بستهٔ فشرده، پاک‌کردنِ خزشِ خام، آمارِ «خط‌های محصول».
- `urls.py` — مسیرهای URLِ این اپ (به urls اصلی include می‌شود) (اپ «site_import»). استفاده‌کننده‌ها: config/urls.py.
- `views.py` — API «ورودِ فروشگاه از روی سایت»: شروعِ یک ورود، فهرست و وضعیتِ ورودهای کاربر.

### `backend/apps/site_import/management/`

- `__init__.py` — بستهٔ پایتون «management» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).

### `backend/apps/site_import/management/commands/`

- `__init__.py` — بستهٔ پایتون «commands» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `site_store_import.py` — فروشگاه را از روی سایتِ خودِ مالک می‌سازد: خزشِ مؤدبانه ⇒ snapshot ⇒ فروشگاه + برند + محصول + عکس؛ اختیاری: برنامه‌های بازاریابی. تکرارپذیر.

### `backend/apps/site_import/migrations/`

- `migrations/` — 1 فایلِ مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).

### `backend/apps/stores/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — اپِ «فروشگاه‌ها»: فروشگاه (Store)، پروفایلِ برند (StoreProfile)، عضویتِ همکاران با نقش (Membership)، سطحِ دسترسی (access.py)، تنظیماتِ «کارمندِ فروش» و اتوماسیونِ محتوا، و راهنمای شروعِ کار (onboarding).
- `access.py` — «چه کسی در یک فروشگاه چه کاری می‌تواند بکند»: نقش‌ها (`Role`: مالک، مدیر، بازاریاب، محتوا، پشتیبان، بیننده) و کارها (BILLING، MEMBERS، SETTINGS، PRODUCTS، CONTENT، …).
- `admin.py` — ثبتِ مدل‌های اپِ `stores` در ادمینِ جنگو (ستون‌ها، فیلتر، جست‌وجو، اقدام‌ها): StoreProfileInline، ContentAutomationInline، StoreAdmin.
- `agent_settings.py` — تنظیماتِ «لحنِ کارمندِ فروش» برای هر فروشگاه: مدلِ `SalesAgentSettings` (لحن، لحنِ سفارشی، عبارت‌های ممنوع و …)، تابعِ `settings_for(store)` (ردیفِ تنظیمات را می‌دهد/می‌سازد) و `violations` (کدام عبارتِ ممنوعه در پاسخِ AI آمده…
- `apps.py` — پیکربندیِ اپِ جنگوی `stores` (نام، نامِ فارسی، و راه‌اندازیِ اولیه در `ready`).
- `content_automation.py` — تنظیماتِ «اتوماسیونِ محتوا» (چقدر کارِ محتوا بدونِ درخواست انجام شود): مدلِ `ContentAutomation` (حالتِ اجرا، روزهای انتشار، تأیید، حالتِ تصویر، طولِ ویدیو) و `automation_for(store)`.
- `models.py` — مدل‌های دیتابیسِ اپِ `stores`: Store، StoreProfile، Membership.
- `onboarding.py` — «این فروشگاه هنوز چه کم دارد؟»: فهرستِ گام‌های شروعِ کار که هر کدام از روی دیتابیس جواب داده می‌شود (نه یک تورِ ثابت).
- `serializers.py` — سریالایزرهای DRF اپِ `stores` (تبدیلِ مدل ⇄ JSON و اعتبارسنجیِ ورودی): StoreProfileSerializer، StoreSerializer.
- `tests.py` — آزمون‌های «stores» — موضوع: عمومی (5 آزمون در 1 کلاس).
- `tests_access.py` — آزمون‌های «stores» — موضوع: access (35 آزمون در 5 کلاس).
- `tests_agent_flagship.py` — آزمون‌های «stores» — موضوع: agent flagship (3 آزمون در 1 کلاس).
- `tests_agent_settings.py` — آزمون‌های «stores» — موضوع: agent settings (23 آزمون در 5 کلاس).
- `tests_automation.py` — آزمون‌های «stores» — موضوع: automation (18 آزمون در 4 کلاس).
- `tests_connections.py` — آزمون‌های «stores» — موضوع: connections (9 آزمون در 1 کلاس).
- `tests_connections_shared.py` — آزمون‌های «stores» — موضوع: connections shared (9 آزمون در 4 کلاس).
- `tests_onboarding.py` — آزمون‌های «stores» — موضوع: onboarding (19 آزمون در 2 کلاس).
- `urls.py` — مسیرهای `/api/v1/stores/…`: روترِ `StoreViewSet` (فهرست/ساخت/پروفایل) به‌علاوهٔ مسیرهای اتوماسیونِ محتوا، اتصال‌ها (حساب‌های اجتماعی)، اعضا، تنظیماتِ کارمندِ فروش و راهنمای شروع.
- `views.py` — ویوهای اصلیِ فروشگاه: `StoreViewSet` (فهرست و ساخت و ویرایش و حذفِ فروشگاه‌هایی که کاربر به آن‌ها دسترسی دارد + `profile`).
- `views_automation.py` — API تنظیماتِ «اتوماسیونِ محتوا» (`StoreContentAutomationView`): GET مقدارها + گزینه‌ها با برچسبِ فارسی، ترتیبِ روزهای هفته و محصولاتِ فروشگاه؛ PATCH ذخیره با اعتبارسنجی.
- `views_connections.py` — API «اتصال‌ها»: توکن NovinHub و ربات تلگرامِ فروشگاه، شناسهٔ حساب‌های اینستاگرام، لینک‌های شبکه‌های اجتماعی و وضعیتِ کانال‌های صندوقِ ورودی (`StoreConnectionsView`).
- `views_members.py` — مدیریتِ همکاران و تنظیماتِ فروشگاه: اعضا (`StoreMembersView` افزودن/فهرست، `StoreMemberView` تغییرِ نقش/حذف)، تنظیماتِ کارمندِ فروش (`StoreAgentSettingsView`) و راهنمای شروع (`StoreOnboardingView`).
- `brand.py` — نامِ نمایشیِ فارسیِ برند (`display_name`): `Store.brand_name_fa`، وگرنه املای تلفظِ سادهٔ نامِ لاتین، وگرنه خودِ نام.
- `brand_packs.py` — «بستهٔ برند» (۱۴۰۵/۰۹/۱۶): رفتارِ ویژهٔ یک برند (نمونهٔ آمادهٔ استودیوی طراحی، واقعیت‌های شخصیتِ برند، جمله‌های ماسکوت، صفحهٔ خودِ فروشگاه در ترندیاب، شعارِ کپشن) با ستونِ `Store.brand_pack` انتخاب می‌شود، نه با نامِ فروشگاه؛ `PACKS`، `pack_key`، `has_pack`، `pack_info`، `stores_with_pack`، `design_sample_info`.
- `tests_brand.py` — آزمون‌های نامِ فارسیِ برند: ترتیبِ انتخاب، سریالایزر و پرکردنِ اولیهٔ مهاجرت.
- `brand_sync.py` — جایگزینیِ نامِ لاتینِ برند با نامِ فارسی در متن‌های ذخیره‌شدهٔ فروشگاه (توضیحِ محصول، دانشِ برند، پاسخِ آماده، ارسالِ گروهیِ پیش‌نویس، کارتِ کمپین، ایده، عنوانِ عکس)؛ نشانی/دامنه و متنِ تأییدشده/منتشرشده دست‌نخورده.
- `tests_brand_sync.py` — آزمونِ `brand_sync` و همگام‌سازی پس از تغییرِ `brand_name_fa` در API.
- `tests_brand_packs.py` — آزمونِ بستهٔ برند: ماژول و مایگریشنِ ۰۰۱۴، نمونهٔ آماده، واقعیت‌های شخصیت، ماسکوت، ترندیاب، شعارِ کپشن، پیش‌تنظیمِ مشتری‌یاب، و نگهبانِ «کدِ عمومی نامِ فروشگاه یا شناسهٔ ثابت نمی‌خواند».

### `backend/apps/stores/migrations/`

- `migrations/` — 14 فایلِ مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).
- `0014_store_brand_pack.py` — ستونِ `Store.brand_pack` («بستهٔ برند») + یک‌بار پرکردن: فروشگاهِ موجودی که نامش «چغر/chagher» دارد بستهٔ «chagher» می‌گیرد (همان رفتارِ پیشین؛ از این به بعد نام چیزی تعیین نمی‌کند).
- `0013_store_brand_name_fa.py` — ستونِ `Store.brand_name_fa` + پرکردنِ اولیه (فقط ردیف‌های خالیِ لاتین‌نام با املای تلفظِ ساده).

### `backend/apps/template_editor/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — بستهٔ پایتونیِ «template_editor»؛ جز علامتِ بسته بودن چیزِ دیگری در این فایل نیست.
- `apps.py` — پیکربندیِ اپِ «ویرایشگرِ قالب» (template_editor). این اپ مدلِ دیتابیسِ خودش را ندارد؛ مدل‌های صفحه در apps.projects اند.
- `models.py` — بی‌مدل؛ فقط برای قراردادِ جنگو (مدل‌های صفحه در apps.projects اند).

### `backend/apps/template_editor/migrations/`

- `migrations/` — 0 فایلِ مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).

### `backend/apps/thumbs/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — بستهٔ پایتونیِ «thumbs»؛ جز علامتِ بسته بودن چیزِ دیگری در این فایل نیست.
- `admin.py` — ثبتِ مدل‌های اپِ «thumbs» در ادمینِ جنگو (/admin/): Thumbnail، IdeaSet.
- `aibg.py` — پس‌زمینهٔ هوش مصنوعی برای تامنیل: FLUX روی کارتِ گرافیکِ سرورِ پردازش (ComfyUI)، از همان مسیرِ «پرکردنِ هوشمند».
- `apps.py` — پیکربندیِ اپِ Django «thumbs»: نام، برچسب و (در صورتِ وجود) کارهای هنگامِ بالا آمدنِ اپ.
- `archetypes.py` — «مودبرد»: الگوهای رایجِ چیدمان در تامنیل‌های پربازدید، پوسترِ فیلم و تخته‌های پینترست — به‌صورتِ توضیحِ گزیده.
- `cutout.py` — بُرشِ سوژه (حذفِ پس‌زمینه) برای تامنیل — از همان ابزارهای ادیتورِ عکس، بدونِ مدلِ تازه.
- `fixtures.py` — تصویرهای ساختگیِ برداری برای پیش‌نمایشِ سبک‌ها و آزمون (هیچ عکسِ آدمِ واقعی یا داده‌ای از کسی در کار نیست).
- `formats.py` — اندازه‌ها و «حاشیهٔ امن» هر پلتفرم برای تامنیل‌ساز.
- `hooks.py` — فرمول‌های آمادهٔ «قلاب» (عنوانِ تامنیل) و مفهومِ تصویری — بخشِ بدونِ هوش مصنوعیِ ایده‌پردازی.
- `ideation.py` — ایده‌پردازیِ تامنیل: «موضوع یا محصول» ⇒ عنوان‌های قلاب‌دار + مفهومِ تصویری + سبکِ پیشنهادی + دستورِ پس‌زمینه. عنوانی که عددِ ساختگی (بیرون از اطلاعاتِ فروشگاه) دارد رد می‌شود.
- `models.py` — تامنیل‌ساز (پنل › فروشگاه › محتوا): تامنیل‌ها و کاورهای ساخته‌شده + تاریخچهٔ ایده‌ها.
- `palette.py` — پالتِ رنگیِ هر طراحی: از رنگ‌های برندِ فروشگاه + «حالِ‌وهوا»ی سبک.
- `phrases.py` — ابزارِ کوتاه‌کردنِ هوشمندِ عبارت‌های فارسی برای عنوان و زیرعنوانِ تامنیل (بدونِ هوش مصنوعی).
- `primitives.py` — تکه‌های تصویریِ سطحِ پایین: گرادیان، پرتو، هاف‌تون، سایه، حاشیهٔ استیکری، ترکیبِ لایه‌ها.
- `references.py` — «مرجع» برای ایده‌پردازیِ تامنیل: یک تصویرِ نمونه (پینِ پینترست، پوسترِ فیلم، یا هر عکسی که شما می‌پسندید) ⇒ رنگ، حال‌وهوا، چیدمان ⇒ ایده‌هایی که با همان حس ساخته می‌شوند.
- `render.py` — موتورِ ساختِ تامنیل: مشخصات (spec) ⇒ تصویرِ لایه‌ایِ نهایی با Pillow (بدونِ مرورگر، بدونِ Django).
- `selftest.py` — خودآزمونِ بخشِ «پس‌زمینهٔ هوش مصنوعی» ِ تامنیل‌ساز روی سرورِ پردازش.
- `services.py` — منطقِ تامنیل‌ساز: ورودی‌ها از فروشگاه ⇒ ساخت (پیش‌نمایش/کامل/نسخه‌های A-B) ⇒ ذخیره، تاریخچه، دانلود، ادیتور عکس.
- `shapes.py` — شکل‌های تزئینیِ تامنیل: فلش، انفجارِ نشان، خطِ زیرِ کلمه، حلقه، کنفتی، چسب‌نواری، آیکنِ فهرست…
- `styles.py` — سبک‌های تامنیل و پوستر — هر کدام یک ترکیبِ لایه‌ایِ واقعی (پس‌زمینه، سوژهٔ بریده، عنوان با حاشیه و سایه، تزئین، نشان، لوگو). برچسبِ بالا هیچ‌وقت از لبهٔ تصویر بیرون نمی‌زند.
- `tasks.py` — کارِ Celery ِ تامنیل‌ساز: تامنیلِ منتظرِ «پس‌زمینهٔ هوش مصنوعی» را تا رسیدنِ تصویر پیگیری می‌کند (بدونِ باز بودنِ پنل).
- `tests_aibg.py` — پس‌زمینهٔ هوش مصنوعی: گرافِ FLUX، انتخابِ مدل از توانایی‌های گره، صفِ ماندگار (گره خاموش/روشن)، تامنیلِ منتظر …
- `tests_api.py` — API ِ تامنیل‌ساز: پیش‌نمایش، ساختِ نسخه‌های A/B، تاریخچه، ویرایش، دانلود، باز کردن در ادیتورِ عکس، فایل …
- `tests_demo.py` — «thumbs_demo»: نمونهٔ سبک‌ها با رنگ و لوگوی واقعیِ یک فروشگاه، بدونِ نوشتن در دیتابیس.
- `tests_fixes.py` — دورِ اصلاحِ تامنیل‌ساز (۱۴۰۵/۰۸/۲۳): هر مشکلی که بازبین دیده بود یک آزمونِ ماندگار دارد.
- `tests_ideation.py` — ایده‌پردازی: فرمول‌های آمادهٔ فارسی (بدونِ هوش مصنوعی)، مسیرِ هوش مصنوعی با جوابِ ساختگی، وارسیِ جواب، متیسِ …
- `tests_parity.py` — آزمونِ اصلاح‌هایی که از محصولِ هم‌ریشه آورده شد: برچسبِ بالا، عددِ ساختگی، موسیقی و پژواک.
- `tests_openfix.py` — آزمونِ اصلاح‌های بازبینیِ ۱۱/۱۳ تامنیل‌ساز (راهنماها در پیش‌نمایش می‌مانند و ...).
- `tests_pass2.py` — دورِ دومِ آزمونِ چغر (۱۴۰۵/۰۸/۲۳): ایرادهایی که با استفادهٔ واقعی از تامنیل‌ساز برای «چغر» پیدا شد.
- `tests_references.py` — «مرجع» برای ایده‌پردازیِ تامنیل (پینترست / پوسترِ فیلم / عکسِ خودتان): تحلیلِ رنگ و چیدمان، گرفتنِ امنِ …
- `tests_render.py` — موتورِ ساختِ تامنیل (بدونِ دیتابیس): هر سبک × هر قالب با متنِ فارسی، حاشیهٔ امن، متنِ بلند، بدونِ عکس، با …
- `typo.py` — متنِ فارسیِ تامنیل: چیدمان، جاگیریِ خودکار، حاشیه/سایه/درخشش/برجسته و کلمهٔ پررنگ‌شده. (۱۲/۱۳) `_shape`: قطعه‌های عدد/تلفنِ رقمِ فارسی در خطِ راست‌به‌چپ جدا می‌شوند.
- `urls.py` — مسیرهای HTTP اپِ «thumbs» (پیشوند: /api/v1/): 22 مسیر؛ هر مسیر به یک نما در views.py وصل است.
- `views.py` — تامنیل‌ساز — API پنل (همه زیرِ ``stores/<id>/thumbnails/``).

### `backend/apps/thumbs/management/`

- `__init__.py` — بستهٔ پایتونیِ «management»؛ جز علامتِ بسته بودن چیزِ دیگری در این فایل نیست.

### `backend/apps/thumbs/management/commands/`

- `__init__.py` — بستهٔ پایتونیِ «commands»؛ جز علامتِ بسته بودن چیزِ دیگری در این فایل نیست.
- `thumbs_demo.py` — «تامنیل‌ساز» را با رنگ‌ها و لوگوی واقعیِ یک فروشگاه امتحان می‌کند (فقط می‌خواند؛ هیچ ردیفی در دیتابیس نمی‌سازد).
- `thumbs_selftest.py` — خودآزمونِ «پس‌زمینهٔ هوش مصنوعی» روی سرورِ پردازش.

### `backend/apps/thumbs/migrations/`

- `migrations/` — 1 فایلِ مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).






### `backend/apps/trade/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — اپِ «trade» — بخشِ تجارت، واردات و صادرات (پروندهٔ معامله، ماشین‌حساب‌ها، اسناد، آموزش).
- `admin.py` — ادمینِ فارسیِ بخشِ تجارت: دادهٔ مرجع، آموزش (قابل‌ویرایش)، و نمای فقط‌خواندنیِ پرونده‌ها برای پشتیبانی.
- `alerts.py` — هشدارهای درون‌برنامه‌ای (فقط داخلِ پنل؛ هیچ پیام/ایمیل/پیامکی بیرون نمی‌رود) از روی دادهٔ جاری. sweep2: عددهای جمله‌ها فارسی‌اند و «ETA» با توضیحِ فارسی می‌آید.
- `apps.py` — پیکربندیِ AppConfig اپِ «trade» (تجارت، واردات و صادرات).
- `calc.py` — ماشین‌حساب‌های تجارت (توابعِ خالص با Decimal، بدونِ دیتابیس): بهای تمام‌شدهٔ واردات، قیمتِ صادراتی، تبدیلِ اینکوترمز،
- `demo.py` — «نمونهٔ آموزشی»: دو پروندهٔ فرضیِ علامت‌دار (صادرات آبپاش به عراق، واردات گرانول) برای یادگیری؛ ساخت دوباره‌اجراپذیر و حذفِ فقط ردیف‌های علامت‌دار.
- `docs_pdf.py` — ساختِ اسنادِ تجاریِ PDF (پیش‌فاکتور، فاکتورِ تجاری، پکینگ‌لیست، قیمت‌دهی/درخواستِ قیمت) به فارسی، انگلیسی یا دوزبانه.
- `learn_extra.py` — تکمیلِ عمقِ محتوای آموزشی (fix1): درس‌های تازه، بخش‌های افزوده به درس‌های کم‌عمق، پرسش‌ها و واژه‌های تازه؛ `seed_learn.all_modules()` آن را اعمال می‌کند.
- `learn_glossary.py` — واژه‌نامهٔ تجارت، واردات و صادرات (فارسی/انگلیسی) برای بخشِ آموزش.
- `learn_help.py` — راهنمای بافتاری: برای هر کلیدِ راهنمایی که مرحله‌ها، وظیفه‌ها، سندها و فیلدها می‌فرستند، «این چیست؟ / چرا مهم است؟ / نکتهٔ عملی».
- `learn_mod_a.py` — محتوای آموزشیِ دورهٔ «آموزشِ تجارت، واردات و صادرات»: فصل‌های ۱ تا ۴ (تصویر کلی، ورود به گود در ایران، کدِ HS و تعرفه، اینکوترمز).
- `learn_mod_b.py` — محتوای آموزشیِ دوره: فصل‌های ۵ تا ۸ (قیمت‌گذاری، روش‌های پرداخت و اعتبار اسنادی، بانک و ارز و تعهدِ ارزی، اسنادِ تجاری و حمل).
- `learn_mod_c.py` — محتوای آموزشیِ دوره: فصل‌های ۹ تا ۱۳ (حمل و لجستیک، گمرک، انطباق و تحریم، بازار و قرارداد و ریسک، دو پروندهٔ کاملِ نمونه).
- `learn_mod_d.py` — محتوای آموزشیِ دورهٔ «آموزشِ تجارت، واردات و صادرات»: فصلِ ۱۴ (ابزارهای بازاریابی، منبع‌یابی و پایشِ هزینه در عمل) + واژه‌ها و راهنماهای بافتاریِ بخش‌های افزوده.
- `learn_sources.py` — منبع‌های ثبت‌شدهٔ محتوای آموزشی (عنوان، نشانی، تاریخِ آخرین بررسی و میزانِ اطمینان) و سازندهٔ «حقیقتِ متغیر».
- `models.py` — مدل‌های اپِ «trade» (تجارت، واردات و صادرات). مدل‌ها در سه فایل نوشته شده‌اند و این‌جا برای جنگو یک‌جا وارد می‌شوند:
- `models_core.py` — مدل‌های اصلیِ بخشِ تجارت (واردات/صادرات)؛ همه به یک فروشگاه (`stores.Store`) وصل‌اند.
- `models_ext.py` — مدل‌های افزودهٔ بخشِ تجارت (دورِ دوم): بازاریابی و منبع‌یابی، گمرک و هزینهٔ واقعی.
- `models_learn.py` — مدل‌های آموزشِ بخشِ تجارت: دوره ⇐ فصل ⇐ درس، واژه‌نامه، آزمونِ هر فصل، راهنمای بافتاریِ هر مرحله/فیلد، و پیشرفتِ هر کاربر.
- `models_ref.py` — دادهٔ مرجعِ سراسریِ بخشِ تجارت (برای همهٔ فروشگاه‌ها یکسان؛ با seed پر می‌شود و از ادمین قابل‌ویرایش است).
- `params.py` — خواندنِ پارامترهای مقرراتی (`RegParam`) و پیش‌فرض‌های هر فروشگاه (`TradeSettings`) برای ماشین‌حساب‌ها.
- `pdfkit.py` — نویسندهٔ PDF کوچک و بی‌وابستگی برای اسنادِ تجارت (فارسی/انگلیسی، راست‌به‌چپ و چپ‌به‌راست). sweep2: در سندِ چپ‌به‌راست هر «ران» فارسیِ میانِ متنِ انگلیسی جدا چیده می‌شود (`_ltr_segments`).
- `rates.py` — نرخِ ارز: ثبتِ دستی و «دریافتِ اختیاری» از یک نشانیِ JSON که خودِ مدیر تنظیم کرده است (پیش‌فرض خاموش).
- `reports.py` — گزارش‌های بخشِ تجارت و خروجیِ اکسل.
- `seed_hs_fa.py` — نامِ فارسیِ ۲۱ بخش و ۹۶ فصلِ HS (ترجمهٔ خلاصه برای آشنایی؛ متنِ رسمیِ تعرفه را از گمرک بخوانید). نامِ سرفصل‌ها در `seed_data/hs_headings_fa.txt` است.
- `seed_learn.py` — ریختنِ محتوای آموزشی (دوره، فصل‌ها، درس‌ها، آزمون‌ها، واژه‌نامه، راهنمای بافتاری) در دیتابیس.
- `seed_ref.py` — دادهٔ مرجعِ اولیهٔ بخشِ تجارت: کشورها، ارزها، اینکوترمز ۲۰۲۰ (۱۱ قاعده)، کانتینرها، پارامترهای مقرراتی و جدولِ HS.
- `serializers.py` — سریالایزرهای DRF اپِ trade: تبدیلِ مدل‌ها به JSON و اعتبارسنجیِ ورودی (از جمله «هر ارجاع باید از همین فروشگاه باشد»). ستون‌های JSONِ «فهرستِ متن» (`compliance_tags` کالا و `tags` طرف) با `_string_list` اعتبارسنجی می‌شوند: غیرِ فهرست ⇒ ۴۰۰ فارسی (پیش‌تر `compliance_tags=5` ⇒ ۵۰۰)؛ پیام‌های محدوده ارقامِ فارسی دارند.
- `serializers_ext.py` — سریالایزرهای مدل‌های افزودهٔ بخشِ تجارت (نمایشگاه، استعلام و پیشنهاد، اظهارنامهٔ گمرکی، هزینهٔ پرونده، قیمت و آمارِ بازار).
- `services.py` — منطقِ دامنهٔ بخشِ تجارت: ساختِ پرونده و برنامهٔ مرحله‌ها، ماشینِ مرحله، شماره‌گذاری، محموله، اعتبار اسنادی، تعهدِ ارزی، نرخ و تعرفه.
- `services_ext.py` — منطقِ افزودهٔ بخشِ تجارت: شمارهٔ استعلام، تبدیلِ هزینه به ریال، مقایسهٔ پیشنهادها، انتخابِ پیشنهاد، سنجشِ برآورد با واقعی، قیفِ طرف‌ها و تحلیلِ بازار.
- `stages.py` — قالبِ مرحله‌های واردات و صادرات (همان فرایندِ پژوهش‌شده، docs/trade/RESEARCH-fa.md) + نوعِ سندها + چک‌لیستِ انطباق + نقطه‌های مسیرِ محموله.
- `tests_admin.py` — آزمونِ دودیِ ادمینِ فارسیِ تجارت: هر مدلِ ثبت‌شده صفحهٔ فهرست و «افزودن» دارد و بدونِ خطا باز می‌شود.
- `tests_api.py` — آزمون‌های API بخشِ تجارت، بخشِ ۱: دسترسی و جداسازیِ فروشگاه‌ها، پرونده‌ها، سطرها، ماشینِ مرحله، کارها، سندها و ساختِ PDF.
- `tests_api2.py` — آزمون‌های API بخشِ تجارت، بخشِ ۲: محموله، پرداخت، اعتبار اسنادی، تعهدِ ارزی، نرخ و ماشین‌حساب‌ها، تعرفه، طرف‌ها، بازارشناسی، هشدار، گزارش و اکسل.
- `tests_api_helpers.py` — ابزارهای مشترکِ آزمون‌های API بخشِ تجارت (ساختِ بدنهٔ درخواست‌ها).
- `tests_backfill.py` — آزمون‌های sweep3: پرکردنِ بازاجراپذیرِ تاریخِ برنامهٔ نقطه‌های مسیرِ محموله‌های موجود از ETD/ETA (تاریخِ دستی دست‌نخورده، `--dry-run`، فیلترِ فروشگاه).
- `tests_base.py` — پایهٔ مشترکِ آزمون‌های بخشِ تجارت: ساختِ فروشگاه، نقش‌ها، کلاینتِ API و دادهٔ مرجع.
- `tests_calc.py` — آزمون‌های ماشین‌حساب‌های تجارت (calc.py) با عددهای دست‌حساب؛ بدون دیتابیس.
- `tests_demo.py` — آزمونِ «نمونهٔ آموزشی» (ساخت، محتوا، دسترسی، حذفِ علامت‌دار) و «پول در راه» در داشبورد.
- `tests_ext.py` — آزمون‌های افزوده‌های بخشِ تجارت (دورِ دوم): نمایشگاه، استعلام و مقایسه، اظهارنامهٔ گمرکی، هزینه و برآورد در برابر واقعی، قیمت و آمارِ بازار، قیفِ طرف‌ها،
- `tests_fix1.py` — آزمون‌های اصلاح‌های fix1: شناسه/کد در مرجع، جست‌وجوی فارسی، فایلِ خصوصی، ورودیِ بدشکلِ ماشین‌حساب، اعتبارسنجی، حذفِ محافظت‌شده، GET بدونِ نوشتن، هشدارِ اینکوترمز، PDF، ادمین و عمقِ آموزش.
- `tests_learn.py` — آزمونِ محتوای آموزشی (دوره، درس، واژه‌نامه، آزمون، راهنمای بافتاری)، دادهٔ مرجع و APIهای آموزش/مرجع/HS.
- `tests_pdf.py` — آزمونِ ساختِ PDFِ اسنادِ تجاری (پیش‌فاکتور، فاکتور، پکینگ‌لیست، قیمت‌دهی) در سه زبانِ fa / en / bi.
- `tests_rates.py` — آزمونِ دریافتِ اختیاریِ نرخِ ارز (`rates.py`): پیش‌فرض خاموش، فقط نشانیِ عمومی، قالب‌های پاسخ و ذخیره.
- `tests_stages.py` — آزمون‌های ماشینِ مرحلهٔ پرونده‌های واردات/صادرات (services.py + stages.py).
- `tests_sweep2.py` — آزمون‌های sweep2: حالتِ خالیِ L/C (۲۰۰ با `lc:null`)، بهترین نمرهٔ آزمون، اکسلِ شمسی، تاریخِ برنامه‌ایِ نقطه‌های مسیر از ETD/ETA، هم‌گامیِ وضعیتِ محموله با خطِ زمانی، رقمِ فارسی در جمله‌های هشدار، جهتِ متنِ PDF و برچسبِ فارسیِ همهٔ وضعیت‌ها.
- `textnorm.py` — نرمال‌سازی و جست‌وجوی متنِ فارسی در سمتِ سرور (ی/ک عربی، اعراب و همزه، ZWNJ ⇔ فاصله، رقم‌ها؛ تطبیقِ کلمه‌به‌کلمه).
- `urls.py` — مسیرهای API بخشِ تجارت؛ زیرِ `/api/v1/` سوار می‌شود (config/urls.py).
- `views.py` — API پنلِ تجارت (همه زیرِ `/api/v1/stores/<store_id>/trade/…`، دسترسیِ «trade»: مالک و مدیر می‌نویسند، بیننده فقط می‌خواند).
- `views_ext.py` — API افزودهٔ بخشِ تجارت (همه زیرِ `/api/v1/stores/<store_id>/trade/…`): نمایشگاه، استعلام و پیشنهاد، اظهارنامهٔ گمرکی، هزینهٔ پرونده، قیمت و آمارِ بازار.
- `views_learn.py` — API دادهٔ مرجع و آموزشِ تجارت (سراسری؛ هر کاربرِ واردشده می‌خواند — لازم نیست عضوِ فروشگاه باشد): `/api/v1/trade/…`.
- `xlsx.py` — نویسندهٔ فایلِ اکسل (.xlsx) بی‌وابستگی (فقط zipfile و XML)، با برگهٔ راست‌به‌چپ، سرستونِ پررنگ و ستون‌های عددی. sweep2: هر تاریخ متنِ شمسیِ «۱۴۰۵/۰۹/۱۵» می‌شود (`jalali_cell_text`).
- `inputs.py` — اعتبارسنجیِ ورودیِ API تجارت (دورِ ششم): شناسه، سال، تاریخ، مبلغ (ارقامِ فارسی و جداکنندهٔ هزارگان؛ NaN/1e400/منفی/بیش از ۱۰¹⁵ رد)، فهرستِ «هزینه‌های دیگر»؛ خطا ⇒ `TradeError` (۴۰۰). برچسبِ فارسیِ فیلترها (`PARAM_LABELS`، `filter_label`: «فیلترِ طرفِ معامله» نه «فیلترِ party») و `fa_num` برای رقمِ فارسی در پیام‌ها («ردیفِ ۱»، «بیش از ۲۰ ردیف»).
- `learn_depth.py` — عمقِ ۷ درسِ کم‌عمق (دورِ ششم): بخشِ افزوده (بیش از ۴۰۰ واژه با مثالِ عددی)، نکته‌های کلیدی و حقیقت‌های متغیرِ دارای منبع و تاریخ؛ `learn_extra` ادغامشان می‌کند.
- `learn_gloss_a.py` — تعریفِ کامل و مثالِ فارسی برای واژه‌های «کلیات»، «بازار و قرارداد» و «اسناد».
- `learn_gloss_b.py` — تعریفِ کامل و مثالِ فارسی برای «پرداخت و بانک» و «ارز» (UCP 600، URC 522، ISBP 745).
- `learn_gloss_c.py` — تعریفِ کامل و مثالِ فارسی برای «حمل و لجستیک»، «گمرک و تعرفه»، «اینکوترمز»، «انطباق و تحریم» و واژه‌های افزوده.
- `learn_glossary_plus.py` — ادغامِ `learn_gloss_a/b/c` (کلید ⇐ تعریف و مثال) و فهرستِ `UNCERTAIN` (واژه‌های دارای «توجه:»)؛ `seed_learn` روی واژه‌نامه می‌نشاندش.
- `tests_depth.py` — آزمونِ عمقِ محتوا: ۷ درس بیش از ۴۰۰ واژه با حقیقتِ دارای منبع؛ ۱۷۴ واژه با تعریف و مثال؛ بازنویسیِ مهاجرت ویرایشِ ادمین را پاک نمی‌کند.
- `tests_fuzz.py` — فازِ «هیچ ورودیِ بدی ۵۰۰ نمی‌دهد» روی همهٔ مسیرهای تجارت + آزمون‌های ایرادهای بازبین (ساختِ سند، هشدار، فیلترِ شناسه، تعرفه، HS، جهتِ متنِ PDF). minors-fix: `ComplianceTagsTests` (ایرادِ بازبینِ مستقل) و `SerializerFieldFuzzTests` که هر فیلدِ نوشتنیِ هر سریالایزرِ trade را خودکار (از روی خودِ سریالایزر، بدونِ فهرستِ دستی) با هر مقدارِ بد پر می‌کند.

### `backend/apps/trade/management/`

- `__init__.py` — بستهٔ دستورهای مدیریتیِ اپِ trade.

### `backend/apps/trade/management/commands/`

- `__init__.py` — دستورهای مدیریتیِ اپِ trade (trade_seed و trade_backfill_milestones؛ هشدارها هنگامِ نیاز محاسبه می‌شوند و نیازی به دستورِ زمان‌بندی‌شده ندارند).
- `trade_backfill_milestones.py` — دستورِ `manage.py trade_backfill_milestones`: «تاریخِ برنامه»ی نقطه‌های حرکت/رسیدنِ محموله‌های موجود را از ETD/ETA پر می‌کند (بازاجراپذیر).
- `trade_seed.py` — دستورِ `manage.py trade_seed`: دادهٔ مرجع و محتوای آموزشیِ بخشِ تجارت را (دوباره‌اجراپذیر) می‌ریزد.

### `backend/apps/trade/migrations/`

- `0001_initial.py` — مهاجرتِ اولِ اپِ trade: همهٔ جدول‌های مرجع، کار و آموزشِ بخشِ تجارت (تولیدشده توسطِ makemigrations؛ دستی ویرایش نمی‌شود).
- `0002_seed.py` — مهاجرتِ داده: دادهٔ مرجع (کشور، ارز، اینکوترمز، کانتینر، پارامترهای قانونی، HS) و محتوای آموزشیِ بخشِ تجارت را می‌ریزد.
- `0003_ext_market_customs.py` — مهاجرتِ سومِ اپِ trade: نمایشگاه، استعلام و پیشنهاد، اظهارنامهٔ گمرکی، هزینهٔ پرونده، قیمت و آمارِ بازار + منبعِ آشنایی/زبانِ سند در Party و محلِ تأمینِ ارز/بانک در Deal (تولیدشده توسطِ makemigrations).
- `0004_private_document_files.py` — مهاجرتِ ۰۰۰۴: فایلِ سندهای پرونده خصوصی (مخزنِ `NM_DATA_DIR/trade_private`، نامِ uuid) + `original_name`؛ فایل‌های قدیمیِ MEDIA منتقل می‌شوند.
- `0005_hs_names_keywords.py` — مهاجرتِ ۰۰۰۵: `HsHeading.keywords_fa` و پرکردنِ نامِ فارسیِ ۸۸۰ سرفصلِ بی‌نام و کلیدواژه‌ها (ویرایشِ ادمین حفظ می‌شود).
- `0006_course_depth.py` — مهاجرتِ ۰۰۰۶: درس‌ها، پرسش‌ها و واژه‌های تازهٔ آموزشی و بخش‌های افزوده به درس‌های موجود (فقط اضافه می‌کند).
- `0007_content_depth_r6.py` — مهاجرتِ ۰۰۰۷ (دورِ ششم): عمقِ ۷ درسِ کم‌عمق و تعریفِ کامل + مثالِ فارسی برای همهٔ ۱۷۴ واژه (فقط ردیف‌های دست‌نخورده؛ ویرایشِ ادمین حفظ می‌شود).
- `__init__.py` — مهاجرت‌های اپِ trade: 0001_initial (ساختار) و 0002_seed (دادهٔ مرجع و آموزشی).

### `backend/apps/trade/seed_data/`

- `hs2022_en.json` — سامانهٔ هماهنگ (HS 2022) به انگلیسی: ۲۱ بخش، ۹۶ فصل، ۱٬۲۲۹ سرفصل؛ منبع `datasets/harmonized-system` (مجوز PDDL 1.0)، فرادادهٔ منبع/مجوز/تاریخ در کلیدِ `_meta`.
- `hs_headings_fa.txt` — ترجمهٔ فارسیِ سرفصل‌های پرکاربرد (`کد|نام`)، ترجمهٔ خودِ ما برای آشنایی (متنِ رسمیِ تعرفه نیست).
- `hs_headings_fa2.txt` — ترجمهٔ فارسیِ ۸۸۰ سرفصلِ بقیه (`کد|نام`)؛ ترجمهٔ خلاصهٔ همین پروژه از متنِ انگلیسی، نه متنِ رسمیِ تعرفهٔ ایران.
- `hs_keywords_fa.txt` — کلیدواژه‌ها و نام‌های رایجِ سرفصل‌های HS برای جست‌وجو (`کد|کلیدواژه‌ها با «،»`)؛ مثلاً «اسپرینکلر» برای ۸۴۲۴.

### `backend/apps/up3d/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — بستهٔ پایتونیِ «up3d»؛ جز علامتِ بسته بودن چیزِ دیگری در این فایل نیست.
- `admin.py` — ثبتِ مدل‌های اپِ «up3d» در ادمینِ جنگو (/admin/): AiSettings، Project، SceneVersion، Job، Worker، Upload.
- `api.py` — REST API (DRF) — زیرِ /api/v1/up3d/ (api_urls.py). پروتکلِ کارگر زیرِ /3d/api/worker/ (urls.py).
- `api_urls.py` — نشانی‌های JSON ِ پنلِ «ویدیوی سه‌بعدی» — زیرِ /api/v1/up3d/ (config/urls.py):
- `apps.py` — پیکربندیِ اپِ «ویدیوی سه‌بعدی» (up3d).
- `models.py` — مدل‌های دیتابیسِ اپِ «up3d»: هر کلاسِ Model یک جدول است (AiSettings، Project، SceneVersion، Worker، Job، Upload). تغییرِ فیلد ⇒ python manage.py makemigrations و migrate.
- `panel.py` — نماهای JSON ِ پنلِ ری‌اکت — جایگزینِ صفحه‌های HTML ِ قدیمی (views.py).
- `services.py` — منطقِ پنل: پروژه، نسخهٔ صحنه، کار، کارگر. وب‌ها و API فقط این‌ها را صدا می‌زنند.
- `tests.py` — ویدیوی سه‌بعدی — چیزهایی که پنل به آن‌ها تکیه می‌کند و با دست بدِ آزمودن‌اند: تنظیمِ دستیِ کیفیت (بازه و …
- `tests_camera_floor.py` — The 3D engine's camera never goes below the floor (review of 2026-11-13: «آشکارسازیِ قهرمان» had ~3 s of …
- `tests_silent_fallback.py` — رندرِ خودکارِ سه‌بعدی (برنامهٔ بازاریابی): اگر سرویسِ صدای آنلاین جواب ندهد (مثلاً اعتبارِ متیس تمام شده، …
- `tests_wait_status.py` — (nmpolish) آزمونِ وضعیتِ یکسانِ «چرا منتظر است» در صفحهٔ کارِ سه‌بعدی: status برابرِ `install_wait.status_fa`، فارسی برای هر نوعِ کار، پیشرفتِ دانلودِ فارسی، `profile_label`.
- `tests_insightup.py` — (insightup) آزمونِ برچسبِ فارسیِ کیفیت در نتیجهٔ پروژه (`profile_label`) و راهنمای «اجرا روی CPU» که فقط با کارگرِ آنلاین (همان شرطِ دکمه) می‌آید.
- `tests_worker_resilience.py` — کارگرِ رندر مثلِ یک بازدیدکنندهٔ ناشناس سقف می‌خورد (۳۰ در دقیقه): «finish»ِ رندرِ تمام‌شده 429 گرفت و کار …
- `urls.py` — نشانی‌های «ویدیوی سه‌بعدی» که باید بی‌سرآیندِ احراز هویت زیرِ /3d/ بمانند (config/urls.py: path("3d/", ...)):

### `backend/apps/up3d/management/`

- `__init__.py` — بستهٔ پایتونیِ «management»؛ جز علامتِ بسته بودن چیزِ دیگری در این فایل نیست.

### `backend/apps/up3d/management/commands/`

- `__init__.py` — بستهٔ پایتونیِ «commands»؛ جز علامتِ بسته بودن چیزِ دیگری در این فایل نیست.
- `up3d_import_legacy.py` — واردکردنِ داده‌های پنلِ مستقلِ قدیمیِ UpMarket 3D (data/up3d.sqlite3) به جدول‌های up3d_* ِ همین دیتابیس.
- `up3d_orchestrator.py` — هماهنگ‌کنندهٔ کارها (نیمهٔ پنل): برنامه‌ریزی، آماده‌سازی (صدا/لب/برچسب)، کنترلِ کیفیت و مونتاژ. رندرِ سنگین این‌جا نیست؛ کارگرها انجامش می‌دهند.
- `up3d_setup.py` — راه‌اندازیِ اولیه: کاربرِ مدیر، کارگرِ محلی، تنظیماتِ AI (اختیاری از متغیرهای محیطی).

### `backend/apps/up3d/migrations/`

- `migrations/` — 1 فایلِ مهاجرتِ دیتابیس (تولیدشده توسطِ `makemigrations`؛ مستند نمی‌شوند).

### `backend/config/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — بستهٔ پیکربندیِ پروژهٔ جنگو (NMarketing / UpMarket).
- `admin_labels.py` — واژه‌نامه‌ی فارسیِ نام فیلدها. چرا یک فایل، و نه `verbose_name=` کنار تک‌تک فیلدها ==================================================== ۵۱۲ برچسب فیلدِ انگلیسی مانده بود.
- `admin_site.py` — پنل ادمین NMarketing — نام‌ها، توضیح‌ها، و چیدمان فهرست اصلی.
- `asgi.py` — ورودیِ ASGI (برای سرورهای ناهمگام مثل uvicorn/daphne).
- `celery.py` — ساختِ برنامهٔ Celery (`app`) برای کارهای پس‌زمینه.
- `logging_utils.py` — لاگِ NMarketing: قالبِ یکدست، زمانِ UTC، خطاها با نشانی و کاربر، و کم‌کردنِ نویزِ تسک‌های هر‌دقیقه.
- `settings.py` — تنظیماتِ جنگوی NMarketing (UpMarket) — یک فایل، هر چیزِ قابل‌تنظیم.
- `studio_router.py` — جدول‌های استودیو همیشه از دیتابیسِ خودِ استودیو خوانده/نوشته شوند.
- `test_runner.py` — آزمون‌ها در /tmp هیچ ردپایی نگذارند. مشکل (۱۴۰۵/۰۸/۲۳): حدود ۶۰ ماژولِ آزمون در لحظهٔ import (بالای فایل) `tempfile.mkdtemp()` می‌زدند و هیچ‌کدام پاک‌اش نمی‌کردند؛ هر اجرا — حتی فقط «پیدا کردنِ آزمون‌ها» — پوشه‌ای به‌جا می‌گذاشت.
- `urls.py` — نقشهٔ مسیرهای (URL) کلِ پروژه — هر اپ مسیرهای خودش را در `apps/<app>/urls.py` دارد و اینجا زیرِ `/api/v1/` سوار می‌شود.
- `wsgi.py` — ورودیِ WSGI برای gunicorn/waitress (راهِ اصلیِ اجرای NM در تولید).

### `backend/services/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — پوشهٔ `services/` = منطقِ کسب‌وکارِ مستقل از جنگو/ویوها: هوشِ مصنوعی (ai)، صدا (audio)، ComfyUI، ویرایشِ ویدیو (editing)، خروجیِ شبکه با پراکسی (egress)، تصویر (imaging)، رسانه (media)، انتشار (publishing)، پژوهش (research)،…
- `gpu.py` — هماهنگیِ حافظهٔ GPU بینِ Ollama و ComfyUI روی یک کارت (به‌صورتِ best-effort): پیش از کارِ ComfyUI مدل‌های Ollama را خالی می‌کند و برعکس (`before_comfyui_work`، `before_ollama_work`، `free_comfyui_memory`، `unload_ollama_models`).
- `hardware.py` — «این ماشین واقعاً چیست؟» (نقشهٔ راه ۸٫۵: ظرفیت را از اندازه‌گیری حساب کن نه از نامِ مدل): GPUها (`gpus`)، VRAM، تعدادِ هسته، RAM و اثرِ انگشت و پروفایلِ سخت‌افزار (`profile`، `fingerprint`).
- `net.py` — بررسیِ سریعِ «آیا این سرویس اصلاً گوش می‌دهد؟» با اتصالِ TCP کوتاه (روی ویندوز رد شدنِ اتصال به localhost چند ثانیه طول می‌کشد): `is_listening(url)` و `clear_cache()`.
- `safenet.py` — GET امنِ خروجی برای قابلیت‌هایی که چیزی را از نشانیِ کاربر/کاتالوگ می‌گیرند (تصویر، صفحه، JSON): فقط http/https، فقط IPهای عمومی (ضدِ SSRF)، سقفِ حجم و ریدایرکت، و redact کردنِ نشانی در لاگ.
- `tests.py` — آزمون‌های «services» — موضوع: عمومی (29 آزمون در 5 کلاس).
- `tests_adcut.py` — «تبلیغ از فیلمِ واقعی»: موتورِ برش روی ضرب، قاب‌های بی‌پرشِ سیاه، رنگِ یکسانِ منبع‌های جورواجور، کادری که محصول را نمی‌اندازد بیرون.
- `tests_audio.py` — آزمون‌های «services» — موضوع: audio (51 آزمون در 13 کلاس).
- `tests_autoedit_asr.py` — آزمون‌های «services» — موضوع: autoedit asr (4 آزمون در 2 کلاس).
- `tests_autoedit_audio.py` — «خروجی همزمان پخش می‌شود و صداها روی هم می‌افتند» — the regression tests of the overlapping-sound bug (1405/08/22).
- `tests_autoedit_brief.py` — آزمون‌های «services» — موضوع: autoedit brief (14 آزمون در 5 کلاس).
- `tests_autoedit_director.py` — آزمون‌های «services» — موضوع: autoedit director (5 آزمون در 1 کلاس).
- `tests_autoedit_fixes.py` — آزمون‌های «services» — موضوع: autoedit fixes (22 آزمون در 5 کلاس).
- `tests_autoedit_more.py` — آزمون‌های «services» — موضوع: autoedit more (29 آزمون در 5 کلاس).
- `tests_autoedit_quality.py` — آزمون‌های «services» — موضوع: autoedit quality (40 آزمون در 5 کلاس).
- `tests_autoedit_selftest.py` — آزمون‌های «services» — موضوع: autoedit selftest (9 آزمون در 1 کلاس).
- `tests_broll.py` — آزمون‌های «services» — موضوع: broll (20 آزمون در 4 کلاس).
- `tests_caption_styles_render.py` — آزمون‌های «services» — موضوع: caption styles render (4 آزمون در 2 کلاس).
- `tests_captions.py` — آزمون‌های «services» — موضوع: captions (19 آزمون در 6 کلاس).
- `tests_color.py` — آزمون‌های «services» — موضوع: color (20 آزمون در 3 کلاس).
- `tests_director.py` — آزمون‌های «services» — موضوع: director (108 آزمون در 16 کلاس).
- `tests_director_titles.py` — آزمون‌های «services» — موضوع: director titles (16 آزمون در 5 کلاس).
- `tests_editing.py` — آزمون‌های «services» — موضوع: editing (61 آزمون در 10 کلاس).
- `tests_editing_digits.py` — دورِ دومِ آزمونِ چغر: رقم‌های نتیجهٔ تدوینِ خودکار فارسی‌اند («۲۰ سکوت، روی‌هم ۱۵ ثانیه»؛ پنل پیش‌تر نیمی را لاتین نشان می‌داد).
- `tests_editing_language.py` — آزمون‌های «services» — موضوع: editing language (15 آزمون در 4 کلاس).
- `tests_editor_pro.py` — آزمون‌های «services» — موضوع: editor pro (31 آزمون در 4 کلاس).
- `tests_editor_pro2.py` — آزمون‌های «services» — موضوع: editor pro2 (38 آزمون در 9 کلاس).
- `tests_effects.py` — آزمون‌های «services» — موضوع: effects (18 آزمون در 2 کلاس).
- `tests_enhance.py` — آزمون‌های «services» — موضوع: enhance (26 آزمون در 8 کلاس).
- `tests_fa_pron.py` — آزمون‌های «services» — موضوع: fa pron (136 آزمون در 19 کلاس).
- `tests_fa_pron_round2.py` — آزمون‌های «services» — موضوع: fa pron round2 (64 آزمون در 11 کلاس).
- `tests_fa_pron_round3.py` — آزمون‌های «services» — موضوع: fa pron round3 (39 آزمون در 8 کلاس).
- `tests_fa_pron_round4.py` — آزمون‌های «services» — موضوع: fa pron round4 (45 آزمون در 6 کلاس).
- `tests_fa_pron_round5.py` — آزمون‌های «services» — موضوع: fa pron round5 (44 آزمون در 8 کلاس).
- `tests_fa_pron_round6.py` — آزمون‌های «services» — موضوع: fa pron round6 (29 آزمون در 5 کلاس).
- `tests_faces.py` — آزمون‌های «services» — موضوع: faces (32 آزمون در 7 کلاس).
- `tests_ffmpeg_real.py` — آزمون‌های «services» — موضوع: ffmpeg real (7 آزمون در 1 کلاس).
- `tests_hardening.py` — آزمون‌های «services» — موضوع: hardening (28 آزمون در 9 کلاس).
- `tests_library.py` — آزمون‌های «services» — موضوع: library (22 آزمون در 6 کلاس).
- `tests_media.py` — آزمون‌های «services» — موضوع: media (11 آزمون در 3 کلاس).
- `tests_media_cache.py` — آزمون‌های «services» — موضوع: media cache (16 آزمون در 6 کلاس).
- `tests_music.py` — آزمون‌های «services» — موضوع: music (21 آزمون در 5 کلاس).
- `tests_narrator.py` — گویندهٔ تبلیغِ فیلمِ واقعی: چه وقت خواسته شده، چه می‌گوید، کجا می‌نشیند و وقتی نشد چه می‌شود.
- `tests_placement.py` — آزمون‌های «services» — موضوع: placement (19 آزمون در 2 کلاس).
- `tests_profile.py` — آزمون‌های «services» — موضوع: profile (20 آزمون در 5 کلاس).
- `tests_qc.py` — آزمون‌های «services» — موضوع: qc (34 آزمون در 6 کلاس).
- `tests_repurpose.py` — آزمون‌های «services» — موضوع: repurpose (20 آزمون در 4 کلاس).
- `tests_rolling_shutter.py` — آزمونِ «رفعِ کج‌شدنِ تصویر»: فیلمِ ساختگی با رولینگ شاترِ دانسته ساخته می‌شود.
- `tests_scene_state.py` — آزمون‌های «services» — موضوع: scene state (18 آزمون در 5 کلاس).
- `tests_modest.py`، `tests_plain_objects.py`، `tests_video_script_points.py` — آزمون‌های پوششِ آدم‌ها، وسایلِ بی‌نوشته و نکته‌های قول‌داده‌شده.
- `tests_silence_intel.py` — آزمون‌های «services» — موضوع: silence intel (28 آزمون در 6 کلاس).
- `tests_subtitles.py` — آزمون‌های «services» — موضوع: subtitles (30 آزمون در 5 کلاس).
- `tests_subtitles_stamp.py` — آزمون‌های «services» — موضوع: subtitles stamp (7 آزمون در 3 کلاس).
- `tests_timeline.py` — آزمون‌های «services» — موضوع: timeline (26 آزمون در 4 کلاس).
- `tests_timeline_project.py` — The «دستی» workspace's timeline: what the panel's JSON becomes, the filtergraph it builds, and a few REAL ffmpeg renders (clip sound, speed, stills, text, transitions, per-clip effects, program-wide tools in stage two).
- `tests_titles.py` — آزمون‌های «services» — موضوع: titles (25 آزمون در 3 کلاس).
- `tests_transcribe.py` — آزمون‌های «services» — موضوع: transcribe (20 آزمون در 5 کلاس).
- `tests_trust.py` — آزمون‌های «services» — موضوع: trust (10 آزمون در 1 کلاس).

### `backend/services/ai/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — بستهٔ فراخوانیِ هوشِ مصنوعی: دروازهٔ سیاست‌دار (gateway.py)، حل‌کنندهٔ ارائه‌دهنده‌ها (providers.py، factory.py)، مسیریابیِ لوکال/متیس (routing.py، priority.py، status.py)، کلاینت‌ها (ollama.py، ollama_remote.py،…
- `embeddings.py` — جست‌وجوی معنایی (برداری) محصول با embeddingهای Ollama.
- `factory.py` — ساختِ کلاینتِ قابل‌استفاده از یک ردیفِ ارائه‌دهنده: می‌داند «چگونه» با Ollama، ComfyUI یا API سازگار با OpenAI صحبت کند، ولی «آیا» اجازه دارد یا نه را gateway تعیین می‌کند.
- `gateway.py` — تنها دروازهٔ بینِ منطقِ کسب‌وکار و هر ارائه‌دهندهٔ AI.
- `model_catalog.py` — فهرستِ مدل‌های لوکالِ شناخته‌شده: اندازه، کار، زنجیرهٔ جایگزین و فهرستِ مجازِ دانلود (۱۴۰۵/۰۸/۱۲).
- `promise.py` — تعدادِ وعده‌داده‌شده در عنوان، مثلِ «سه عادت» (`promised_points`).
- `modest_check.py` — وارسیِ عکسِ ساخته‌شده با مدلِ بینایی: پوششِ آدمِ تصویر مناسبِ انتشار است؟ (`check`، `problems`، `covered_image`: ساختِ دوباره با پرامپتِ محکم‌تر).
- `modest.py` — پوششِ آدم‌ها در تصویر و ویدیوی ساخته‌شده (`modest_people`، `modest_negative`)؛ `NM_MODEST_PEOPLE=0` خاموشش می‌کند.
- `away.py` — یک جملهٔ سادهٔ فارسی برای وقتی هوش مصنوعی جواب نداده است (`away`).
- `model_pull.py` — دانلودِ مدلِ لوکال از پنل: کارِ `ollama.pull` در صفِ سرورِ پردازش (۱۴۰۵/۰۸/۱۲).
- `models_registry.py` — «این ماشین واقعاً چه مدل‌های Ollamaای دارد؟» — نامِ مدل در کد ثابت نیست؛ این ماژول مدل‌های نصب‌شده را می‌خواند و برای هر کار بهترین موجود را برمی‌گرداند: `installed`، `resolve_installed`، `candidates`.
- `ollama.py` — تنها جایی که با APIِ Ollama صحبت می‌کند (`OllamaProvider`): تولیدِ متن/JSON، چتِ تصویری، بازیابی از خروجیِ ناقص (`repair_json`، `close_truncated_json`) و حذفِ زنجیرهٔ استدلال.
- `ollama_remote.py` — Ollama روی سرورِ پردازش (agent://) — همان OllamaProvider، ولی درخواست به‌جای HTTP ِ مستقیم به صفِ apps.compute می‌رود و گره‌ای که Ollama دارد آن را اجرا می‌کند (همان قراردادِ ComfyUI در services/comfyui/remote.py).
- `openai_compat.py` — ارائه‌دهندهٔ چتِ سازگار با OpenAI هم‌شکل با OllamaProvider (OpenAI، OpenRouter، Metis، Groq و …): `OpenAICompatProvider`، با تصویر به‌صورت data-URL و بازیابی از خطاهای موقت.
- `priority.py` — اولویتِ هوش مصنوعی: «اول لوکال» یا «اول متیس» (تصمیمِ مالک، ۱۴۰۵/۰۸/۱۲).
- `providers.py` — «هر قابلیت را چه کسی انجام می‌دهد؟» — منطقِ کسب‌وکار می‌پرسد «چه کسی می‌تواند TEXT را انجام دهد؟» و فهرستِ مرتبِ ارائه‌دهنده‌های حل‌شده (`Resolved`) را می‌گیرد؛ نمی‌داند جواب از ردیفِ دیتابیس آمد یا از پیش‌فرضِ `.env`.
- `router.py` — نگاشتِ «نوعِ کار ⇒ مدل» — نامِ مدل هرگز در منطقِ کسب‌وکار ثابت نمی‌شود: `models_for` فهرستِ مرتبِ مدل‌های واقعاً نصب‌شده را می‌دهد، `model_for` بهترین‌شان را و `configured_model` مقدارِ تنظیم‌شده را.
- `routing.py` — مسیریابیِ هوش مصنوعی: لوکال (Ollama روی سرورِ پردازش) و متیس (API)، با اولویتِ قابلِ تنظیم.
- `status.py` — وضعِ زندهٔ دو مسیرِ هوش مصنوعی (لوکال / متیس) برای پنل و جنگو ادمین، و دکمه‌های «آزمون».
- `background.py` — حالتِ «پس‌زمینه» برای درخواست‌های هوش مصنوعی بی‌منتظر (پولیشِ خودکار): صف به‌جای شکست در ۴۵ ثانیه، اولویتِ ۸۰ پس از تعاملی‌ها (۵۰)، بی‌پناه به متیس.

### `backend/services/ai/prompts/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — پرامپت‌های نسخه‌دارِ AI: هر فایل یک سازندهٔ پرامپت (`build_*_prompt`) و یک اعتبارسنجِ خروجی (`validate_*`) دارد — تحلیلِ محصول، تحلیلِ بازار، عاملِ فروش، کپشن، استودیوی تصویر، فیلم‌نامهٔ ویدیو.
- `captions.py` — پرامپتِ نسخه‌دار برای کپشنِ ویژهٔ هر پلتفرم (فاز ۱۰): `build_captions_prompt` و `validate_captions`.
- `image_studio.py` — پرامپتِ «کارگردانیِ خلاقانهٔ تصویر» (فاز ۹): از دادهٔ محصول یک پرامپتِ انگلیسیِ آمادهٔ FLUX و خلاصهٔ مفهومِ فارسی می‌سازد: `build_image_prompt`، `validate_image`.
- `market_analysis.py` — پرامپتِ تحلیلِ بازار/رقبا (فاز ۶): قاعدهٔ اصلی «هرگز داده‌ٔ رقیب نساز» — واقعیت‌ها فقط از ورودیِ پژوهش می‌آیند.
- `product_analysis.py` — پرامپت‌های تحلیلِ محصول: بینایی (فهمِ هر تصویر) و استدلال (ساختِ «هوشِ محصول»ِ ساخت‌یافته): `build_vision_prompt`، `build_reasoning_prompt`، `validate_intelligence`.
- `sales_agent.py` — پرامپتِ عاملِ فروش (فاز ۷): عامل فقط قیمت/موجودی/ارسال/قوانینی را بگوید که در دادهٔ داده‌شده هست؛ ثبتِ سفارش فقط با تأیید.
- `video_script.py` — پرامپتِ فیلم‌نامهٔ ساخت‌یافتهٔ ویدیوی تبلیغاتی (فاز ۱۱): `visual_prompt`/`motion_prompt` انگلیسی‌اند (برای FLUX/Wan) و گفتار به زبانِ انتخابی.

### `backend/services/audio/`

- `revoice.py` — «همین حرف، با صدای دیگر» — نیمهٔ سایت.
- `revoice_core.py` — «همین حرف، با صدای دیگر» — نیمهٔ بی‌وابستگی: واژه‌های شنیده‌شده ⇐ جمله‌ها، چیدنِ جمله‌های تازه سرِ زمان‌های ضبط، و چسباندنِ آن‌ها به یک صدا.
- `tone.py` — «لحن و احساسِ صدا»: هشت لحن روی شش محور، `ToneSpec`، پیشنهاد/انتخاب و نگاشتِ بومیِ هر موتور.
- `tone_dsp.py` — بخشِ باقی‌ماندهٔ لحن با ffmpeg/numpy (مکث، rubberband با حفظِ فورمنت، شلفِ روشنی، بررسیِ روشنی پس از rubberband (۱۲/۲۱)، loudnorm ≈ −۱۸) و فیلترِ مرجعِ هم‌لحنِ MOSS.
- `moss_level.py` — ترازِ روشنیِ خروجیِ MOSS پیش از لحن: `expected_tilt(text)` و `level_db(text, raw_tilt)`؛ ثابت‌ها از اجراهای واقعی (docs/voice-tone-fa.md).
- `tone_measure.py` — سنجشِ عینیِ لحن (F0، سرعت، شیبِ طیفی، بلندی) و `verify`.
- `tests_tone.py` — آزمون‌های لحن (سیگنالِ ساختگی).
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — بستهٔ «صدا»: گویندگی (tts.py + لایهٔ تلفظِ فارسیِ fa_pron/)، موتورهای صدا (engines.py)، نویزگیری (denoise.py)، فضاسازی و کتابخانهٔ صدا (soundscape.py، library.py)، موسیقی (music.py، starter_music.py)، پردازشِ ضبط (profile،…
- `denoise.py` — حذفِ نویز از صدایی که فروشگاه ضبط کرده، روی همین ماشین: موتورهای DeepFilter، RNNoise، طیفی (noisereduce) و `afftdn` ffmpeg.
- `engines.py` — «کدام موتور جواب می‌دهد» برای سه نقش: گویندگی، فضاسازی/صدا و نویزگیری.
- `lexicon.py` — «اسم باید *گفته* شود نه آنطور که نوشته می‌شود» (بند ۷): واژه‌نامهٔ تلفظِ فروشگاه برای نامِ برندها و واژه‌های خاص (`build`، `store_entries`، `apply`) و خواندنِ عدد (`spell_number`، `spell_numbers_in`).
- `library.py` — موسیقیِ رایگانِ قابل‌استفادهٔ فروشگاه (فاز ۲۲): جست‌وجو و دریافت از منبعِ مجاز با ثبتِ مجوز/اسنادِ ذکرِ منبع.
- `music.py` — موسیقی زیرِ گویندگی و جلوه‌های صوتی روی آن (فاز ۲۲): ما موتور را می‌سازیم و فروشگاه موسیقی را می‌آورد.
- `narration.py` — تبدیلِ گفتارِ نوشته‌شدهٔ یک صحنه به صدایی که منتشر می‌شود (بند ۷): سه قولِ بند ۷ — طولِ صدا با صحنه جور باشد (`estimate_seconds`، `fits`، `tighten`)، گفتار ساخته (`narrate_scene`) و منتشر (`_publish`) شود.
- `node_audio.py` — سه موتورِ صدای GPU روی سرورهای پردازش آن‌طور که سایت می‌بیند: گویندگی و شبیه‌سازیِ صدا (MOSS)، جلوه/فضا (SFX) و …؛ پیدا کردنِ گره (`pick_node`)، صف‌کردنِ کار (`enqueue`)، خواندنِ خروجی (`output_file`)، `NodeMossProvider` برای…
- `polish.py` — از «خروجیِ موتورِ گفتار» تا «صدای گوینده»: صدای خامِ TTS نشانه‌هایی دارد (رامبل زیرِ صدا، تیزیِ بالا، ترازِ ناهمگون)؛ `voice_chain` زنجیرهٔ فیلتر و `polish_voice` آن را اعمال می‌کند.
- `profile.py` — «پروفایلِ صدا» — بخش‌هایی که برای فارسی واقعاً اجرا می‌شوند: جنسیت، سرعت، زیر/بمی، ولوم (`VoiceProfile`).
- `pronounce.py` — تنها دروازهٔ ارائه‌دهنده‌های صدا به لایهٔ تلفظ (`fa_pron`، پایتونِ خالص که روی گرهٔ GPU هم اجرا می‌شود): `prepare` و `text_for` متن را برای یک موتور آماده می‌کنند، `spoken_form` شکلِ گفتاری را می‌دهد و `fingerprint` اثرِ…
- `qc.py` — شنیدنِ گویندگی پیش از مشتری (بند ۷): امتیازِ صدا با سه پرسش — تلفظ، مکث‌ها، هماهنگی؛ `measure` اندازه‌گیری می‌کند و `combine` حکمِ نهایی (`AudioQCReport`) را می‌سازد.
- `say_english.py` — توضیحِ فارسیِ موسیقی و افکت ⇐ چند واژهٔ انگلیسی برای مدلِ صدا، بی مدلِ متن و همان لحظه.
- `soundscape.py` — هر چیزِ ویدیو که حرف‌زدنِ آدم نیست: فضاسازی (bed)، جلوه‌ها (sfx) و کتابخانهٔ صدا.
- `starter_music.py` — نخستین موسیقیِ زمینهٔ فروشگاه که خودِ سایت می‌سازد (سنتز با numpy) تا «موسیقیِ زمینه» از اولین ویرایشِ خودکار کار کند، چه گره روشن باشد چه خاموش: `synthesize`، `write_wav`، `cached_file`، `enabled`.
- `studio.py` — «صدا» — making speech, ambience/effects and background music, and keeping them in the shop's library. (۱۲/۰۷) `plan_linked_ids` و جاروی پیش‌نویس‌ها که صدای وصل‌به‌برنامه را پاک نمی‌کند، و `cancel_orphan_jobs` که کارِ صفِ گفتارِ بی‌صاحب را لغو می‌کند.
- `sync.py` — هر صدا را روی فریمی بگذار که رخدادش اتفاق می‌افتد: مدلِ فیلم‌نامه پیش از ساختِ ویدیو زمانِ صدا را حدس می‌زند، پس بعد از ساختِ تصویر زمانِ واقعیِ حرکت (`local_motion`، `first_transient`) پیدا و صدا به همان فریم منتقل می‌شود…
- `timing.py` — «نامِ محصول را وقتی بگو که محصول روی صحنه است»: گفتارِ هر صحنه از اولین فریم شروع می‌شود ولی ویدیو محصول را دیرتر نشان می‌دهد؛ `plan` شیفتِ لازم را می‌یابد (`appearance`، `name_time`، `speech_span`) و `shift_clip` اعمال می‌کند.
- `transcribe.py` — تبدیلِ گفتار به متن با زمانِ هر واژه (بند ۸ «زیرنویسِ خودکار»): `transcribe(...)` ⇒ `Transcript` با `Segment`ها و `Word`ها؛ `align` و `cues_from_words` زیرنویس می‌سازند؛ خطا: `TranscriptionUnavailable`.
- `tts.py` — گوینده: متن ⇒ صدای انسان از موتوری که مدیر انتخاب کرده؛ شش موتور با یک رابط (`synthesize(text, out_path) -> Path`): Piper (آفلاین)، Edge، Azure، OpenAI، ElevenLabs، gTTS و زنجیرهٔ جایگزین (`ChainTTSProvider`).
- `voice_clone.py` — شبیه‌سازیِ صدا — نیمهٔ سایت: فرد چند جمله می‌خواند (ضبطِ مرورگر یا آپلود)، هر ضبط همین‌جا بررسی می‌شود (مدت، SNR، سطح) و ساختِ صدا روی گرهٔ پردازش انجام می‌شود.
- `loudness.py` — تراز بلندیِ گفتارِ ذخیره‌شده به هدفِ فروشگاه (−۱۸ LUFS) با سقفِ قلهٔ −۱٫۵ dBTP (loudnorm دومرحله‌ای).
- `tests_loudness.py` — آزمونِ تراز بلندی با ffmpeg واقعی روی موجِ ساختگی (بدونِ ffmpeg رد می‌شود).

### `backend/services/audio/fa_pron/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — لایهٔ تلفظِ فارسی پیش از هر موتورِ صدا: متن را نرمال می‌کند (اعداد، تاریخ، اختصارها)، تلفظِ واژه‌ها را از واژه‌نامه/قاعده می‌یابد، اضافه (ezafe) را تشخیص می‌دهد و برای موتورِ صدا آماده می‌کند.
- `dictionary.py` — جست‌وجوی تلفظ: واژه‌نامهٔ فروشگاه > افزوده‌های سراسری > واژه‌نامهٔ مشترک (`lexicon_data.py`).
- `eval_set.py` — مجموعهٔ ثابتِ جمله‌های فارسی برای «رفت‌وبرگشتِ تشخیصِ گفتار» (سنجشِ کیفیتِ تلفظ): هر جمله پر از مواردی است که صدای فارسی را می‌شکند.
- `ezafe.py` — اضافه (ezafe): «-ِ»/«-یِ» نانوشته که اسم را به آنچه بعدش می‌آید وصل می‌کند؛ این ماژول به‌صورتِ محافظه‌کارانه تصمیم می‌گیرد کجا اضافه بیاید (`_decide`، `can_follow`).
- `ezafe_data.py` — فهرست‌های واژهٔ پشتِ قواعدِ محافظه‌کارانهٔ اضافه (`ezafe.py`): هر فهرست متنِ ساده است (واژه‌ها با فاصله/خطِ جدید).
- `ezafe_gold.py` — مجموعهٔ دست‌بررسی‌شدهٔ جمله‌های بازاریابیِ فارسی برای سنجشِ «اضافه» (دورِ ۳ بازبینی): `measure` دقتِ الگوریتمِ فعلی (و v1) را روی آن می‌سنجد؛ `report` و `docs_table` خروجی گزارش می‌دهند.
- `ezafe_v1.py` — الگوریتمِ دورِ ۳ اضافه — فقط نگه‌داشته شده تا اعدادِ «پیش» در سنجشِ اضافه (`ezafe_gold.measure`) بازتولید شود.
- `g2p.py` — حروفِ فارسی ⇒ PN (قواعدِ پشتیبانِ تبدیلِ نوشتار به آوا).
- `latin.py` — واژه‌های لاتین داخلِ متنِ فارسی را آنطور که ایرانی می‌گوید بخوان (مثلاً «Instagram»): املاءِ حروف، تبدیلِ تقریبیِ انگلیسی به PN و `speak_latin`.
- `lexicon_data.py` — واژه‌نامهٔ مشترکِ تلفظ: واژه‌هایی که صدای فارسی بدونِ کمک غلط می‌خواند.
- `normalize.py` — نرمال‌ساز: متنِ نوشته‌شدهٔ فارسی ⇒ متنی که صدا بتواند بخواند.
- `numwords.py` — عدد به کلمهٔ فارسی: اصلی، ترتیبی، اعشار، کسر و رشتهٔ ارقام.
- `phones.py` — لایهٔ آوا: یک نمادگذاریِ داخلی (PN: ASCII، یک نویسه به‌ازای هر آوا برای فارسیِ تهرانی) و تبدیل به IPA، SSML، املاءِ لاتین و … توابع: `parse`، `to_ipa`، `to_ssml_ipa`، `to_respelling`، `syllable_count`.
- `pipeline.py` — از متنِ نوشته تا فهرستِ توکن‌ها با تلفظ: نرمال‌سازی ⇒ توکن‌بندی ⇒ واژه‌نامه/هم‌نویسه/ریخت‌شناسی ⇒ تعیینِ اضافه.
- `quality.py` — نرخِ خطای واژه (WER) برای «رفت‌وبرگشتِ تشخیصِ گفتار» و جدولِ نتایج: جمله را با یک موتور بگو، با تشخیصِ گفتار بشنو، با متنِ اصلی مقایسه کن.
- `render.py` — تبدیلِ `Prepared` به ورودیِ هر موتور: یک رندرکننده برای هر نوع — Piper (آوا/IPA)، Edge (SSML)، موتورهای متنی (متنِ بازنویسی‌شده): `render(prep, engine, opts)` ⇒ `Rendered`.

### `backend/services/audio/rnnoise/`

- `bd.rnnn` — مدلِ RNNoise (نویزگیر) — دادهٔ باینری؛ ویرایش نکنید (فقط با جایگزینیِ فایل).
- `sh.rnnn` — مدلِ RNNoise (نویزگیر، نسخهٔ «sh») — دادهٔ باینری؛ ویرایش نکنید.

### `backend/services/comfyui/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — کلاینتِ ComfyUI برای ساختِ تصویر/ویدیو با گردش‌کارِ JSON: `client.py` (مستقیم HTTP)، `remote.py` (از طریقِ سرورِ پردازش `agent://`) و `workflows.py` (الگوهای نسخه‌دارِ گردش‌کار).
- `client.py` — کلاینتِ ComfyUI (برگرفته از نمونهٔ Flask) با timeout، خطاهای نوع‌دار و نشانیِ قابل‌تنظیم: `ComfyUIClient.generate(workflow, dest_dir, filename)` گردش‌کار را می‌فرستد، منتظر می‌ماند و خروجی را دانلود می‌کند.
- `remote.py` — ComfyUI روی سرورِ پردازش (agent://) — همان ComfyUIClient، ولی کار به‌جای HTTP ِ مستقیم به صفِ apps.compute می‌رود و یکی از سرورهای پردازش (GPU) آن را انجام می‌دهد.
- `workflows.py` — الگوهای نسخه‌دارِ گردش‌کارِ ComfyUI: هر کدام `<name>_<version>.json` + مانیفستِ `<name>_<version>.manifest.json`؛ `load_workflow` بار می‌کند و `patch_workflow` ورودی‌ها (پرامپت، seed، تصویر) را جایگزین می‌کند.

### `backend/services/comfyui/workflows/`

- `flux_img_edit_v1.json` — گردش‌کارِ ComfyUI (قالبِ API) — داده؛ با `workflows.load_workflow` خوانده می‌شود.
- `flux_img_edit_v1.manifest.json` — مانیفستِ گردش‌کارِ ComfyUI: ورودی‌هایی که `patch_workflow` جایگزین می‌کند.
- `flux_txt2img_v1.json` — گردش‌کارِ ComfyUI (قالبِ API) — داده؛ با `workflows.load_workflow` خوانده می‌شود.
- `flux_txt2img_v1.manifest.json` — مانیفستِ گردش‌کارِ ComfyUI: ورودی‌هایی که `patch_workflow` جایگزین می‌کند.
- `latentsync_v1.json` — گردش‌کارِ ComfyUI (قالبِ API) — داده؛ با `workflows.load_workflow` خوانده می‌شود.
- `latentsync_v1.manifest.json` — مانیفستِ گردش‌کارِ ComfyUI: ورودی‌هایی که `patch_workflow` جایگزین می‌کند.
- `wan22_i2v_v1.json` — گردش‌کارِ ComfyUI (قالبِ API) — داده؛ با `workflows.load_workflow` خوانده می‌شود.
- `wan22_i2v_v1.manifest.json` — مانیفستِ گردش‌کارِ ComfyUI: ورودی‌هایی که `patch_workflow` جایگزین می‌کند.

### `backend/services/comfyui/workflows/ui_reference/`

- `README.md` — یادداشتِ مرجعِ فایل‌های UI گردش‌کار.
- `flux_img_edit.ui.json` — گردش‌کارِ ComfyUI (قالبِ API) — داده؛ با `workflows.load_workflow` خوانده می‌شود.
- `flux_txt2img.ui.json` — گردش‌کارِ ComfyUI (قالبِ API) — داده؛ با `workflows.load_workflow` خوانده می‌شود.
- `wan22_i2v.ui.json` — گردش‌کارِ ComfyUI (قالبِ API) — داده؛ با `workflows.load_workflow` خوانده می‌شود.

### `backend/services/content/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — منطقِ محتوا: `readiness.py` (برای ساختنِ نسخهٔ خوب چه چیزی کم است) و `trust.py` («عکسِ واقعی» در پایان ویدیو برای اعتماد).
- `readiness.py` — «برای ساختنِ یک نسخهٔ خوب چه کم است؟» (بند ۲۵): حالتِ ساده آنچه فروشگاه دارد را می‌گیرد؛ این ماژول نیازهای مسدودکننده/غیرمسدودکننده را فهرست می‌کند: `check(...)` و `summary(...)`؛ مدلِ هر نیاز = `Requirement`.
- `trust.py` — «عکسِ واقعی در پایان» (بند ۲۶ و بند ۱ پوستر): پس از همهٔ تصاویرِ تولیدی، عکسِ واقعیِ مالک/محصول به انتهای ویدیو می‌آید تا اعتماد بسازد: `choose`، `open_real_photo`، `append_to_video`، `available`.

### `backend/services/editing/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — بسته‌ی ادیتورِ ویدیو با کد: مغزِ هوشمند (agent.py)، چشم (analysis.py)، لیستِ تصمیم‌های ویرایش (edl.py)، خط زمان چندلایه (timeline.py، compose.py)، صدا (audiofx.py، audioqc.py)، رنگ (color.py، autolook.py، luts.py)،…
- `agent.py` — The brain. §9 — «ادیتور هوشمند: مدل ارزان، ابزار قوی».
- `analysis.py` — The eye. §9 — «بینایی ماشین = چشم (می‌بیند چه خبر است)».
- `audiofx.py` — نیمهٔ صوتیِ خط زمان: زنجیرهٔ هر کلیپ، میکسر (بهره، پَن، بی‌صدا، solo، باس)، دَکینگِ خودکار و مستر: `fx_chain`، `clip_audio`، `duck_spans`، `voiceover_dips`، `pan_gains`.
- `audioqc.py` — کنترلِ کیفیتِ میکسِ «رندرشده»: آیا یک گفتار دو بار پخش می‌شود (پژواک)؟ موسیقی و ضرب (سیگنالِ تونال) «پژواک» شمرده نمی‌شود.
- `autolook.py` — «ظاهرِ خودکار»: نوردهی، کنتراست، تعادلِ سفید، نویز و تیزی برای هر نما از روی اندازه‌گیری‌ها تعیین می‌شود (با حفظِ رنگِ پوست): `plan`، `merge_into_clip`، `summary_fa`.
- `captions.py` — زیرنویسِ خودکار: گفتار ⇐ واژه‌ها ⇐ کلیپ‌های زیرنویس روی تراکِ متن (بند ۲۳٫۴): `words_from_asr`، `group_words`، `caption_clips`، `extract_...`؛ تشخیصِ گفتار روی سرورِ پردازش (Whisper) انجام می‌شود؛ خطا: `CaptionsUnavailable`.
- `collect.py` — «جمع‌کردنِ فایل‌های پروژه» (Collect / Consolidate): every original file a project uses, plus the project itself, in ONE zip that can be kept or moved.
- `color.py` — رنگ به سبکِ Lumetri برای یک کلیپ: پارامترها ⇒ فیلترهای ffmpeg و همان ریاضی تا مرورگر هم بتواند عینِ آن را بسازد (`build_filters`، `clean`، `neutral`، `is_neutral`)، با منحنیِ PCHIP و گیرهای نرم.
- `compose.py` — خط زمان ⇒ یک filtergraph ffmpeg: نیمهٔ تصویر اینجاست (`Builder`، `build_graph`) و نیمهٔ صدا در audiofx.py.
- `edl.py` — لیستِ تصمیم‌های ویرایش (EDL): «چه اتفاقی می‌افتد» پیش از آنکه چیزی اتفاق بیفتد — کدام تکه‌های خط زمان می‌مانند، چه افکت‌هایی اعمال می‌شود و ffmpeg چه فیلتری می‌خواهد؛ `Span`، `EDL`، `build`.
- `errors.py` — خطاهای مشترکِ ماژول‌های ویرایش (در یک ماژولِ برگ تا titles/color/timeline همه همان خطای فارسی را پرتاب کنند): `TimelineError`.
- `export.py` — خروجی گرفتن: پیش‌تنظیم‌های خروجی (`ExportSpec`، `catalogue`، `resolve`)، اجرای ffmpeg با پیشرفت و لغو (`run_ffmpeg`) و «پیش‌نمایشِ دقیق» یک بازهٔ کوتاه؛ ترکیبِ گراف در compose.py انجام می‌شود.
- `framing.py` — ترکیب‌بندیِ بازقاب‌گیریِ خودکار: سوژه کجای کادر بنشیند (نه فقط اینکه پنجره دنبالش کند): `window_target`، `targets`، `lead_directions`، `describe`.
- `heard.py` — تصحیحِ املای گفتارِ شنیده‌شده بی عوض کردنِ حرف (`repair`، `alike`، `hint`، `screen_text`): «موزره» ⇐ «مزرعه»؛ فراخوان: `captions_task`، `director/ctx.py` و `audio/revoice.py`.
- `heard_words.py` — نوشته‌ای که مدلِ گفتار می‌شنود، به فارسیِ درست: واژه‌های دوتکه، نیم‌فاصله و رقم.
- `respell.py` — قاعدهٔ «هم‌صدا»: کدام واژهٔ پیشنهادیِ مدل فقط املای درستِ همان واژهٔ شنیده است (`same_sound`، `pairs`)؛ نفی، عدد و زمانِ فعل هرگز عوض نمی‌شود. همین فایل در InstAI هم هست.
- (۴٫۵۵) `heard.py` ⇐ `own_lines`، `own_spelling`: شعار و نامِ فروشگاه در زیرنویس همیشه با املای خودش؛ آزمون `services/tests_heard.py`
- `keyframes.py` — کلیدفریم: easing، ارزیابی و عبارت‌های ffmpeg.
- `letterbox.py` — تشخیصِ نوارهای سیاهِ دورِ تصویرِ واقعی (فیلمِ گوشی داخلِ قابِ افقی، 4:3 در 16:9، …) و محاسبهٔ پنجرهٔ تصویرِ واقعی: `detect` و `window`.
- `luts.py` — LUTهای رنگ (`.cube`): اعتبارسنجی، ذخیره برای هر فروشگاه، ترکیب با اصل و تحویل به `lut3d` ffmpeg: `parse`، `store`، `listing`، `path_of`، `remove`، `blended`، `write_cube`.
- `masks.py` — ماسک‌های آزاد (Bézier): مسیرِ بسته از نقاطی با لنگر و دو دسته؛ `clean_points`، `flatten`، `render_png`، `render_cached` ⇒ تصویرِ ماسک.
- `mattes.py` — مات‌های حذفِ پس‌زمینه: ویدیوهای خاکستری که گرهٔ پردازش می‌سازد (سفید = سوژه) و برای هر فروشگاه نگه‌داشته می‌شود: `store_file`، `get`، `path_of`، `listing`، `remove`.
- `media_cache.py` — آنچه خط زمان روی یک کلیپ می‌کشد، یک‌بار به‌ازای هر فایل محاسبه و کش می‌شود: قله‌های موج صدا (`waveform`)، نوارِ پیش‌نمایش فریم‌ها (`filmstrip`)، نشانه‌های ضرب و BPM؛ کلیدِ کش از مسیر/اندازه/زمانِ فایل می‌آید و کشِ قدیمی خودکار…
- `multiangle.py` — «چندزاویه» on the site: the shared math, the Persian texts and the editor project (a multicam sequence).
- `multicam.py` — چندکاره (Multicam): چند ضبط از یک رویداد را با صدایشان هم‌تراز می‌کند — دوربین‌ها هیچ‌وقت هم‌زمان شروع نمی‌شوند؛ `offset_between` انحراف را با همبستگیِ متقاطعِ پوشهٔ انرژیِ صدا می‌یابد و `sync` برای یک مجموعه اجرا می‌کند.
- `music_match.py` — انتخابِ موسیقیِ زمینه بر اساسِ «آنچه ویدیو هست» (حال‌وهوا، تمپو، انرژی) نه «تازه‌ترین آهنگِ کتابخانه»: `mood_scores`، `target_for`، `describe_track`، `score`، `rank`، `loop_plan`.
- `noderender.py` — رندرِ نهایی (و پیش‌نویسِ سریع) روی سرورِ پردازش (GPUِ مالک) وقتی سنگین و ارزانِ حمل باشد: `build` بسته‌ٔ کار و فایل‌ها را آماده می‌کند، `queue_text` متن‌ها را می‌فرستد، `pick_node` گره را انتخاب می‌کند؛ خطاها:…
- `placement.py` — «پیش‌نویسِ سریع (یا پیش‌نمایشِ بازه) کجا رندر شود؟» روی خودِ سایت (پیش‌فرض) یا روی گرهٔ پردازش: `decide(...)` ⇒ `Decision` با برآوردِ ثانیه‌ها و بایت‌ها.
- `preferences.py` — «یاد می‌گیرد چطور ادیت می‌کنی». §9. §9 describes the goal exactly: a shop that always lowers the colour, always puts the subtitle high, always cuts pauses over half a second should eventually be able to say «مثل همیشه ادیت کن»…
- `reframe.py` — «بازتنظیمِ قاب»: پنجره‌ای درونِ تصویرِ منبع که قابِ نهایی می‌شود + بازقاب‌گیریِ خودکار که سوژه را دنبال می‌کند: `aspect_value`، `window_size`، `centred`، `sample_subject` (چهره/برجستگی)، `camera...`، `simplify` (کاهشِ نقاط با…
- `retakes.py` — «دوبارگوییِ جمله»: گوینده می‌لغزد و جمله را دوباره می‌گوید؛ آخرین تلاش نگه داشته می‌شود و تلاشِ قبلی بریده می‌شود: `find_retakes`، `cuts_from`، `describe_fa`.
- `safezones.py` — «ناحیه‌های امن»: بخش‌هایی از کادرِ عمودی که رابطِ خودِ پلتفرم می‌پوشاند (نام پروفایل، کپشن، دکمه‌ها)؛ `catalogue`، `margins`، `inside`.
- `scenes.py` — تشخیصِ برشِ نما برای ادیتورِ دستی («تشخیصِ برش‌ها») و ویرایشِ خودکار: ویدیو کجا نما عوض می‌کند؟
- `selftest_autoedit.py` — آزمونِ پذیرشِ بخش‌های وابسته به گرهٔ ویرایشِ خودکار: چیزی که باید لحظهٔ آنلاین‌شدنِ GPU درست کار کند (رندرِ میکس، تشخیصِ گفتار، ماتِ پس‌زمینه): `run_render_mix`، `run_asr`، `run_matte`.
- `shapes.py` — شکل‌ها (مستطیل، بیضی، ستاره، قلب، پیکان، …): توصیفِ برداری ⇐ یک PNGِ شفاف: `clean`، `render_png`، `render_cached`، `catalogue`.
- `silence_intel.py` — هوشِ سکوت: کدام مکث «هوای مرده» است، کدام نشانه‌گذاریِ خودِ گوینده است و کدام را فقط مالک می‌تواند قضاوت کند؛ `find_silences`، `classify`، پاسخ‌های ذخیره‌شدهٔ مالک (`load_answers`).
- `social_sizes.py` — «یک ویرایش، همهٔ شبکه‌ها»: اندازه‌های واقعاً مورد استفادهٔ فروشگاهِ ایرانی و تبدیلِ یک پروژهٔ تمام‌شده به هر کدام: `catalogue`، `for_platform`، `derive_steps`، `derive` ⇒ `Derived`.
- `sourcecolour.py` — «رنگِ درستِ منبع»: هر فیلم و عکسِ مشتری پیش از تدوین به یک رنگِ مشترک (BT.709، همان که گوشی و مرورگر نشان می‌دهند) می‌رسد: `tag_fix` (برچسبِ جاافتاده)، `hdr_steps` (فیلمِ HDRِ آیفون و گوشی‌های تازه)، `TAGGED` و `TAGS` (برچسبِ خروج.
- `steady.py` — لرزش‌گیرِ یک قطعه از تایم‌لاین.
- `stickers.py` — استیکر: بستهٔ کوچکِ داخلیِ PNGهای شفاف (ایموجی از Noto Color Emoji، نشان‌ها و پیکان‌های ساخته‌شده با shapes): `path_of`، `title_of`، `available`.
- `timeline.py` — خط زمانِ چندتراکه و ویرایشِ پروکسی (بند ۲۳٫۴): EDL یک عملیات روی یک منبع است؛ `Timeline` چند تراک، کلیپ، ترنزیشن، سرعت و کلیدفریم را نگه می‌دارد؛ `Clip`، `TextClip`، `Track`، `Timeline` + `cut_segments`، `ramp_speeds`.
- `titles.py` — عنوان‌های فارسی/انگلیسی که با libass رندر می‌شوند (راست‌به‌چپ، شکل‌دهی، فونت): `clean`، `plain_text`، `is_rtl` و ساختِ فایلِ ASS (`_item_ass`) و حالت‌های ورود/خروج/برجسته‌سازیِ واژه‌به‌واژه.
- `tools.py` — The toolbox. §9 — «مدل ارزان = مغز، کد = دست».
- `tracking.py` — ردیابیِ حرکت: دنبال‌کردنِ یک نقطه یا ناحیهٔ کوچک در بخشی از ویدیو (OpenCV Lucas–Kanade): `track(...)`؛ خطاها: `TrackError`، `TrackCancelled`.
- `transitions.py` — کتابخانهٔ ترنزیشن: انواعِ `xfade` ffmpeg با نامِ فارسی و گروه‌بندیِ پنل.
- `translate.py` — ترجمهٔ زیرنویس برای ادیتورِ دستی: خطوطِ یک تراکِ زیرنویس به مدلِ متنِ فروشگاه (سرورِ پردازش) می‌روند و ترجمه برمی‌گردد: `translate(...)`؛ خطا: `TranslateError`.

### `backend/services/editing/director/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — «کارگردان»: ادیتورِ نیمه‌خودکار — از یک جمله تا یک ویدیوی ویرایش‌شده: brief.py (جمله ⇒ خواست)، analyze.py (تحلیلِ فیلم‌ها)، recipes.py (دستورِ پخت)، tools.py (فهرستِ ابزارها)، runner.py (اجرای طرح)، critique.py (نقدِ…
- `adcut.py` — «برشِ تبلیغ»: از چند برداشتِ واقعیِ مشتری یک تبلیغِ کوتاه می‌سازد که چیدمانش کارِ تدوینگر است، نه پشتِ هم گذاشتنِ فیلم‌ها.
- `ai.py` — سه پرسشی که کارگردان از مدل می‌پرسد — و فقط همین‌ها (بقیه قطعی است): `refine_brief` (پالایشِ خواست)، `extra_steps` (گام‌های اضافه)، `vision_review` (بازبینیِ بصری از چند فریم).
- `analyze.py` — آنچه کارگردان پیش از طرح‌ریزی از فیلم‌ها می‌فهمد: نماها، سکوت/گفتار، ضرب‌ها و (در صورتِ امکان) متنِ گفتار؛ توابع: `analyze`، `moment_scores`، `best_windows`، `snap_to_speech`، `pick_segments`.
- `brief.py` — از یک جمله تا «خواست» (brief): آنچه مالک می‌خواهد به‌صورت مقدارهای ساده که دستورهای پخت (recipes) می‌توانند بخوانند.
- `critique.py` — «دستورالعملِ نقد» ویرایش: نقدِ قطعیِ یک پروژهٔ تمام‌شده با هشت وارسی و اصلاح‌های قابلِ‌اجرای خودکار: `critique(project, an, brief)` و `auto_fixes`.
- `ctx.py` — `Ctx` در محدودهٔ فروشگاه: چگونه کارگردان به رسانه‌ها، کش‌های تحلیل، تشخیصِ گفتار و صداهای فروشگاه می‌رسد.
- `drafts.py` — «کارگردان»: lightweight drafts, and the editor settings that go with them.
- `footage.py` — «نگاه به فیلم»: هر نیم‌ثانیه از فیلمِ مشتری چقدر قشنگ، روشن، تیز، پرحرکت و بی‌لرزش است: `measure`، `beauty`، `best_window`.
- `loop.py` — حلقهٔ عاملِ کارگردان: تحلیل ⇒ طرح ⇒ اعمال ⇒ پیش‌نمایش ⇒ نقد ⇒ بازبینی (حداکثر N دور) ⇒ ارائهٔ چند گونه (variant): `run(...)`، `rerun(...)`، `build_variant`؛ تنظیمات در `Options`.
- `narrator.py` — گویندهٔ تبلیغی که از فیلمِ واقعیِ گوشی ساخته می‌شود: متن را می‌نویسد (یا همان متنِ مالک را برمی‌دارد)، با صدای خودِ فروشگاه می‌خواند و طولِ فیلم را با حرفش جور می‌کند.
- `projectops.py` — عملیاتِ خط زمان روی JSON پروژه — همتای پایتونیِ `frontend/.../manual/model.ts`: ساختِ پروژه (`new_project`)، تراک‌ها (`add_track`، `main_track`، …)، کلیپ‌ها (`text_clip`، `split_all`، `delete_clips`)، سرعت و کلیدفریم…
- `recipes.py` — «دستورِ پخت»‌های ویرایش: لایهٔ قطعی که کارگردان را بدونِ هیچ AI به سطحِ حرفه‌ای می‌رساند؛ `build_plan(ctx, variant)` برای هر نوعِ ویدیو (نمایشِ محصول، جعبه‌گشایی، قبل/بعد، حراج، نظر مشتری، اسلایدشو) فهرستِ گام‌ها را می‌سازد؛…
- `runner.py` — اجرای یک طرح روی یک پروژه: هر گام اعتبارسنجی و اعمال می‌شود و یک گامِ بد بقیه را خراب نمی‌کند: `normalize_step`، `describe_step`، `validate_plan`، `apply_steps(project, steps, ctx, platform=)`.
- `spec.py` — واژگانِ کارگردان: «ابزار» چیست، پارامترهایش چگونه سنجیده می‌شود و ابزار از دنیا چه می‌تواند بخواهد: `Param`، `ToolSpec`، `StepError`، `clean_params`، `Ctx`.
- `tools.py` — فهرستِ ابزارهای کارگردان — همان عملیاتِ ادیتورِ دستی به‌صورتِ ابزارهای قابل‌فراخوانی با JSON.

### `backend/services/egress/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — بستهٔ پراکسی/VPN به‌ازای هر سرویس. استفاده: `from services import egress` ⇒ `egress.get("telegram", url)` یا `egress.session_for("novinhub")`.
- `catalog.py` — فهرستِ بستهٔ سرویس‌های بیرونی که اجازهٔ عبور از پراکسی/VPN دارند؛ هر چیزِ بیرون از این فهرست همیشه مستقیم می‌رود.
- `core.py` — «تماس با سرویسِ بیرونی از کدام راه خارج شود؟» — جایی واحد: `route_for(service)` می‌گوید مستقیم یا از کدام پراکسی؛ `session_for`/`get`/`post`/`request` تماس را از همان مسیر می‌زنند.
- `errors.py` — خطای پراکسی به فارسی و بدونِ هیچ رازی: `EgressError`/`EgressTimeout`، `classify` (نوعِ خطا از استثنای requests/httpx/socks)، `message_for` (جملهٔ فارسی) و `from_exception`.
- `probe.py` — دکمهٔ «آزمون»: «دنیا من را از کدام IP می‌بیند و این مسیر به کدام سرویس‌ها می‌رسد؟»؛ `run(route)` و `check_service(...)` با یک مسیر سه پرسش را جواب می‌دهند.
- `socks.py` — کلاینتِ کوچکِ SOCKS5 (RFC 1928 و ۱۹۲۹ نام/رمز) بدونِ بستهٔ ثالث: برای پراکسیِ V2Ray/Xray؛ `connect` تونل را باز می‌کند و `requests_adapter`/`httpx_transport` آن را به requests/httpx وصل می‌کنند.
- `tunnel.py` — سوکتِ خامِ TCP به `host:port` از «درونِ» پراکسیِ یک مسیر، برای کلاینت‌هایی با پروتکلِ خودشان (مثل MTProtoِ تلگرام): `open_socket` و `telethon_kwargs`.
- `util.py` — خواندنِ آنچه مالک برای پراکسی می‌نویسد: نشانی (URL)، `host:port`، `user:pass@host:port` یا `host:port:user:pass`؛ توابع: `parse`، `clean_fields`، `valid_host`، `is_local_host`.

### `backend/services/imaging/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — پردازشِ تصویر: `preprocess.py` (آماده‌سازیِ تصویرِ ورودی) و `text_overlay.py` (نوشتنِ متنِ فارسی روی پوستر).
- `preprocess.py` — پاک‌سازیِ عکسِ محصولِ مالک پیش از دادنش به مدلِ انتشار: `prepare_source_image(source_path, out_path, width, height)` تصویر را با برشِ «پوشاننده» (cover) به اندازهٔ هدف درمی‌آورد.
- `text_overlay.py` — نوشتنِ متنِ فارسی روی پوسترهای تولیدشده (فاز ۹): مدل‌های انتشار نمی‌توانند خطِ فارسی را درست بسازند، پس متن را با PIL (و در صورتِ وجودِ raqm راست‌به‌چپ) روی تصویر می‌گذاریم: `add_poster_text`، `shape_rtl`، `format_price_fa`،… `shape_rtl` با libraqm هر قطعهٔ کد/عدد/تلفن (رقمِ لاتین یا فارسی/عربی) را چپ‌به‌راست و جدا می‌کند و بی‌libraqm همان قطعه‌ها را با LRM نگه می‌دارد (۱۲/۱۳). چیدمانِ پوستر (۴.۵۱): تیترِ دو‌رنگ، زیرخط، قیمت و پای پوستر با لوگو و راهِ تماس (`poster_tones`، `_fit_lines`، `_logo_tile`).

### `backend/services/imaging/fonts/`

- `Vazirmatn-Bold.ttf` — فونتِ وزیرمتن (ضخیم) برای نوشتنِ متنِ فارسی روی پوستر؛ مجوزِ OFL.
- `Vazirmatn-Regular.ttf` — فونتِ وزیرمتن (معمولی) برای متنِ پوستر؛ مجوزِ OFL.

### `backend/services/media/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.

### `backend/services/publishing/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — انتشار و پیام‌رسانی: `channels.py` (آداپتورِ هر کانال برای صندوقِ ورودی)، `novinhub.py` (اینستاگرام)، `n8n.py` (وب‌هوکِ اتوماسیون).
- `channels.py` — یک آداپتور برای هر کانال تا صندوقِ ورودی نداند اینستاگرام چیست (بند ۹٫۷): `Channel` (توانایی‌ها و نیازها)، `get`، `configured`، `status_for`، `send` و ارسال از طریقِ تلگرام/یکپارچه‌سازی.
- `n8n.py` — تحویل به وب‌هوکِ n8n — تنها جایی که با لایهٔ اتوماسیون حرف می‌زند: `send_to_n8n`، `send_message`؛ خطا: `PublishError`.
- `novinhub.py` — انتشار در اینستاگرام از طریقِ NovinHub (مستند: novinhub.com/developers): جریانِ دو مرحله‌ای فایل‌محور — `upload` سپس `create_post`؛ همچنین `post_status`، `post_insights`، `accounts`، `publish_campaign`.

### `backend/services/research/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — پژوهش: خزشِ سایتِ رقیب (shop_crawler)، دادهٔ بازارگاه‌ها و وب (web)، تطبیقِ محصول (product_match)، حضورِ محصول در کانال‌ها (channels)، ترندها (trends)، تحلیلِ تماسِ فروش (call_analysis).
- `call_analysis.py` — «تماسِ فروشِ ضبط‌شده واقعاً چه گفت؟» (صفحهٔ ۷ بند ۲): دو گامِ جدا — رونویسی با Whisper (روی ماشینِ خودمان) و تحلیل با مدل؛ `run(...)` کلِ مسیر را اجرا می‌کند.
- `channels.py` — «کجا بفروشم؟» — is this product sold on Digikala / Basalam / Torob, and how.
- `product_match.py` — «رقیبِ کالایی» — does this competitor sell the same (or a substitutable) product? This module is the one place that decides it.
- `shop_crawler.py` — خواندنِ سایتِ خودِ رقیب: کدام محصول و چه قیمت.
- `trends.py` — «الان مردم دربارهٔ چه حرف می‌زنند؟» (بند ۶ ایده‌ها): منبعِ ترندها (RSS گوگل‌ترندز و …) و آنچه عمداً وانمود نمی‌کنیم؛ `fetch`، `fetch_region`، `parse_rss`، `expand`؛ خطا: `TrendsUnavailable`.
- `web.py` — پژوهشِ خودکارِ رقبا (فاز ۶): کد دادهٔ واقعیِ بازارگاه‌ها را می‌گیرد تا مالک مجبور نباشد دستی وارد کند — `search_digikala`، `search_torob`، `search_basalam`، جست‌وجوی وب (`searxng`/`brave`)، `google_news`؛ منبع‌ها در `SOURCES`.

### `backend/services/video/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — پردازشِ ویدیو با کد (ffmpeg/OpenCV) تا GPU آخرین راه باشد: ffmpeg.py (ابزارهای پایه)، subtitles/broll/repurpose (زیرنویس، پوشش‌های میانی، چندپلتفرمی)، enhance/repair/qc (بهبود، تعمیر و کنترلِ کیفیت)، faces/mouth/product_region…
- `anchor.py` — «قطعهٔ بعدی از کدام فریم شروع شود؟» — قطعهٔ CONTINUE از آخرین فریمِ قبلی ساخته می‌شود (Wan تصویر⇒ویدیو)؛ اگر آخرین فریم تار/حرکتی باشد فریمی تیزتر از چند فریمِ آخر انتخاب می‌شود: `choose(...)` ⇒ `Choice`، `apply`، `sharpness`.
- `broll.py` — B-roll — پوشاندنِ لحظه‌هایی که نمای اصلی چیزی برای نشان‌دادن ندارد (بند ۸): `plan` تصاویرِ کمکی را روی بازه‌های گفتار می‌چیند و `overlay_filters` فیلترِ ffmpeg آن را می‌دهد.
- `enhance.py` — گذرِ پایانی: ویدیوی تولیدشده را با کد نرم‌تر، شفاف‌تر و بزرگ‌تر می‌کند (Wan ۸۳۲×۴۸۰ در ۱۶fps): `build_filters`، `enhance(...)` ⇒ `EnhanceResult`؛ با ffmpeg و اولویتِ پردازشِ پایین.
- `faces.py` — «آدم‌ها و محصول در کادر کجایند؟»: تشخیصِ چهره (YuNet/cascade) و جعبه‌ها (`Box`)، `in_image`/`in_video`، بهترین جای زیرنویس (`best_caption_position`)، پنجرهٔ زوم (`zoom_window`) و `safe_to_zoom`.
- `ffmpeg.py` — ابزارهای پایهٔ FFmpeg: استخراجِ آخرین فریم، الحاق، میکسِ صدا و بررسی (`probe`، `probe_duration`) + اجرای امنِ دستورها (`_run`) و مسیرِ باینری‌ها (`FFMPEG`، `FFPROBE`).
- `frame_stats.py` — آمارِ هر فریم با یک گذرِ ffmpeg — اعدادی که PNGِ نمونه‌ای نمی‌دهد: لرزش، دمِ ثابت و برشِ ناگهانی؛ `measure(...)` و `camera_shake`.
- `lipsync.py` — لب‌خوانی: فردِ روی صحنه گفتارِ راوی را با دهانِ خودش می‌گوید؛ برای صحنه‌های «گوینده در تصویر» رندر به مدلِ لب‌خوانی (LatentSync) روی گره سپرده می‌شود: `enabled`، `node_available`، `sync_segment`، `apply`.
- `mouth.py` — «آیا آدمِ این کلیپ دارد حرف می‌زند؟» — برای صحنه‌های گویندگی نباید بزند؛ حرکتِ دهان از چند فریم سنجیده می‌شود: `analyse` و `check`.
- `product_region.py` — جای محصولِ فروشگاه در فریم از روی عکسِ خودِ محصول: آفلاین و فقط CPU، با ویژگی‌های ORB و RANSAC (`Matcher`، `Found`)؛ `mask_for`، `colour_distance`، `aspect`.
- `qc.py` — «دیدنِ آنچه مدلِ ویدیو واقعاً ساخت، پیش از مشتری» (نقشهٔ راه ۹٫۲): سنجشِ کدمحور (روشنایی، لرزش، ثابت‌ماندن، قطع) و (اختیاری) بازبینیِ بصری با مدل؛ خروجی `QCReport` با حکم و ایرادهای قابل‌اصلاح.
- `repair.py` — «هرچه با کد درست می‌شود با کد درست کن تا GPU آخرین گزینه باشد» (نقشهٔ راه ۹٫۳): از گزارشِ کنترلِ کیفیت `decide` تصمیم می‌گیرد، `filters_for` فیلترِ ffmpeg می‌سازد و `repair_with_code` تعمیر را اجرا می‌کند.
- `repurpose.py` — «یک فیلم‌برداری، همهٔ پلتفرم‌ها» (بند ۱۰): یک ویدیوی تمام‌شده را به نسبت و مدتِ هر پلتفرم (`Format`) برش می‌دهد با دنبال‌کردنِ سوژه: `available_formats`، `make`، `make_all`.
- `rolling_shutter.py` — رفعِ «کج‌شدنِ تصویر در حرکتِ تند» (رولینگ شاتر): خطِ راستِ ستون و در، وقتی گوشی تند می‌چرخد، کج و لرزان می‌شود.
- `scene_state.py` — پیوستگی بینِ قطعه‌های پنج‌ثانیه‌ای فراتر از آخرین فریم: `SceneState` (آدم‌ها، لباس، نور و …) از صحنه ساخته و در پرامپتِ قطعهٔ بعد وارد می‌شود (`from_scene`، `build_prompt`)، و قواعدِ «آدم مجاز است یا نه».
- `subtitles.py` — Subtitles. §8 — «زیرنویس خودکار، با زمان‌بندی هر کلمه».

### `backend/services/video/regen/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — ورودیِ بسته‌ی «بازسازیِ بی‌درزِ یک تکه از ویدیو»: media.py (ffprobe/ffmpeg دقیق)، plan.py (طرح و گرافِ ComfyUI)، stitch.py (از فریم‌های مدل تا تکهٔ نهایی)، assemble.py (چسباندن)، audio.py (صدای بازه)، seams.py (وارسیِ درزها) و…
- `assemble.py` — تکهٔ تازه در ویدیوی کامل: چسباندنِ هوشمند (بی‌رمزگذاریِ دوباره) یا رمزگذاریِ کامل با تنظیماتِ نزدیک به منبع.
- `audio.py` — صدای یک بازه: بماند، بی‌صدا، آرام‌تر، صدای تازه (جای اصلی یا روی آن)، یا برشِ کاملِ بازه.
- `media.py` — ffprobe/ffmpeg برای بازسازیِ تکه: شمارهٔ فریمِ دقیق، ماتریسِ رنگِ صریح، خواندن/نوشتنِ فریمِ خام.
- `plan.py` — نقشهٔ تولید و گرافِ ComfyUI برای یک تکه. مدل‌ها (هر دو Apache-2.0، هر دو با نودهای خودِ ComfyUI، بی نودِ سفارشی): * ``wan22_flf`` — Wan 2.2 I2V A14B با نودِ ``WanFirstLastFrameToVideo`` (همان قالبِ رسمیِ FLF2V ِ ComfyUI): دو…
- `seams.py` — وارسیِ خودکارِ درزها: آیا کسی می‌فهمد این‌جا بریده و چسبانده شده؟
- `selftest.py` — آزمونِ واقعیِ سرتاسریِ بازسازیِ تکه با ffmpeg (بی GPU): `python -m services.video.regen.selftest [--keep]`.
- `selftest_audio.py` — آزمونِ واقعیِ صدای بازه و برش با ffmpeg: `python -m services.video.regen.selftest_audio [--keep]`.
- `stitch.py` — از فریم‌های مدل تا تکه‌ای که به‌جای فریم‌های start…end می‌نشیند — بی‌درز.

### `backend/static/admin/fonts/`

- `*.woff2` ×2 — دارایی/داده (نمونه: `vazirmatn-400.woff2`، `vazirmatn-700.woff2`).

### `backend/static/admin/`

- `upmarket.css` — ============================================================ پنل ادمین آپ‌مارکت — لایه‌ی ظاهری روی ادمین خود جنگو.

### `backend/templates/admin/ai_engine/aisettings/`

- `change_form.html` — قالبِ فرمِ تنظیماتِ هوش مصنوعیِ سایت‌ساز در ادمین.

### `backend/templates/admin/`

- `app_list.html` — قالبِ فهرستِ اپ‌ها در ادمینِ جنگو (چیدمانِ فارسیِ سفارشی).
- `base_site.html` — قالبِ پایهٔ ادمینِ جنگو: عنوانِ تب (نامِ جدول + نامِ سایت) و استایلِ NM.

### `backend/tools/`

- `tone_node_plan.py` — (۱۲/۲۲: `summary` چند گزارش را میانه می‌گیرد، `--neutral-takes`، `report --engine clone_moss`) طرحِ آزمونِ لحن برای سرورِ پردازش (`plan`) و گزارشِ عینیِ پیش/پس از پردازش (`report`) با همان کدِ تولیدی؛ `--engine moss|piper` (Piper: پیکربندیِ دقیقِ `PiperProvider` برای هر لحن)؛ `--intensities medium,high` چند شدت در یک طرح، `report --plan` و حکمِ جدا برای هر شدت (۱۲/۲۰).
- `__init__.py` — نشانگرِ بستهٔ پایتون (معمولاً خالی).
- `e2e_api_test.py` — End-to-end drive of the REAL HTTP API against the fake model stack.
- `fake_ai_stack.py` — Stand-ins for Ollama and ComfyUI, used by `python manage.py selftest`.
- `gen_instai_looks.py` — Generator of the 30 motion styles that came over from InstAI's art-style library (docs/motion/looks-from-instai-fa.md).
- `gen_model_catalog_doc.py` — Writes docs/compute/model-catalog-fa.md from processing/downloads/*.json (the single source of truth).
- `gen_model_manifests.py` — Generates processing/downloads/{image,upscale,control,depth,video-extra}.json - the curated ComfyUI / Hugging Face packages.
- `looks_sheet.py` — Sample sheets of the styles that came over from InstAI: every style in three aspects, through the REAL motion toolchain (tools/stills.mjs + the render bundle).
- `real_smoke.py` — Test the REAL stack, one model at a time — for the machine that has the GPU.
- `verify_all.py` — Run every check there is, and leave a report that explains itself.
- `verify_tail.py` — Pull the part of a log that says WHY a step failed.

### `backend/tools/instai_looks/`

- `mapping.py` — Rules that turn an InstAI style into an NMarketing motion style, and the table of what NM already has.
- `recipes.py` — The 30 InstAI looks that NM did not have, written as NM recipes (the hand-made part of the conversion).
- `snapshot.json` — دادهٔ JSON (پیکربندی/دارایی).

## frontend — پنل React


### `frontend/`

- `.gitignore` — فایل‌های نادیده‌گرفتهٔ git در پنل (وابستگی و خروجیِ ساخت).
- `README.md` — پنل آپ‌مارکت — فرانت‌اند
- `index.html` — صفحهٔ پایهٔ SPA (RTL، فارسی) با اسکریپتِ تم پیش از اولین رنگ‌آمیزی.
- `package-lock.json` — قفلِ نسخهٔ وابستگی‌های npm پنل (تولیدشده).
- `package.json` — وابستگی‌ها و اسکریپت‌های npm پنل (dev/build/preview).
- `tsconfig.json` — تنظیماتِ TypeScript پنل (strict، jsx: react-jsx).
- `vite.config.ts` — پیکربندیِ Vite: base=/panel/، افزونه‌های react و tailwind، پراکسیِ /api و /media به جنگو در توسعه.

### `frontend/public/`

- `favicon.svg` — دارایی باینری/تصویری.

### `frontend/src/`

- `App.tsx` — ریشهٔ پنل: مسیرهای react-router (همهٔ صفحه‌ها)، `AuthProvider`، `FlagsProvider` و گیتِ صفحه‌ها (`PageGate`)؛ صفحه‌های سنگین با `lazyPage` تنبل بار می‌شوند.
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `index.css` — سبکِ سراسریِ پنل: tailwind، متغیرهای رنگِ روشن/تیره، RTL، فونت Vazirmatn و کلاس‌های پایه.
- `main.tsx` — نقطهٔ ورودِ پنل: React را روی عنصرِ #root سوار می‌کند و `App` را رندر می‌کند.
- `types.ts` — نوع‌های TypeScript مشترکِ پنل که شکلِ پاسخ‌های API بک‌اند را وصف می‌کنند (User، Store، Product، Job و …).

### `frontend/src/api/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `client.ts` — کلاینتِ axios به `/api/v1`: افزودنِ توکن JWT، تازه‌سازیِ خودکارِ توکن روی 401، ثبتِ آخرین خطاهای API، `fetchAllPages` و `errorMessage`.
- `fieldErrors.ts` — نامِ فارسیِ خانه‌های فرم در پیامِ خطا.
- `jobStream.ts` — خواندنِ جریانِ SSE ِ پیشرفتِ کارها (`/jobs/{id}/stream/`) با fetch (چون EventSource هدرِ Authorization نمی‌فرستد).

### `frontend/src/components/`

- `AIStatusCard.tsx` — کارتِ وضعیتِ هوش مصنوعی (نودِ GPU / سرویس‌دهنده‌ها) از `/ai/status/`.
- `AgentSettingsCard.tsx` — کارتِ تنظیماتِ عاملِ هوشمندِ فروشگاه (لحن، قوانین، روشن/خاموش) با GET/PATCH ِ `/stores/{id}/agent-settings/`.
- `BeforeAfter.tsx` — مقایسهٔ «قبل/بعد» روی تصویر با لغزنده و اندازه‌گیریِ تغییرات.
- `CodeField.tsx` — فیلدِ ورودیِ کدِ تخفیف/معرف با بررسیِ زنده (`/codes/check/`).
- `DataPolicyCard.tsx` — کارتِ سیاستِ داده و حریم خصوصیِ هوش مصنوعیِ فروشگاه (`/stores/{id}/ai-policy/`).
- `EmbeddingsCard.tsx` — کارتِ وضعیتِ و بازسازیِ embedding های فروشگاه (`/stores/{id}/embeddings/`).
- `FilePick.tsx` — خانهٔ انتخابِ فایل با دکمهٔ فارسی و نامِ فایل؛ جای `<input type="file">`ِ خامِ مرورگر که نوشته‌اش انگلیسی است.
- `Icon.tsx` — مجموعهٔ آیکون‌های SVG دست‌ساز پنل و کامپوننتِ `Icon` (جایگزینِ ایموجی).
- `JobProgress.tsx` — نوارِ پیشرفتِ یک Job (وضعیت، درصد، «در انتظارِ نود»، خطا).
- `Layout.tsx` — قابِ اصلیِ پنل: نوارِ کناری، منوی ابزارها، انتخابِ فروشگاه، عنوانِ تب و `Outlet` ِ صفحه‌ها.
- `MembersCard.tsx` — کارتِ اعضای تیمِ فروشگاه (دعوت، نقش، حذف) از `/stores/{id}/members/`.
- `ModeSwitch.tsx` — کلیدِ «ساده/پیشرفته» ویرایشگرها و هوکِ `useEditorMode` (ذخیره در localStorage).
- `NotificationsBell.tsx` — زنگِ اعلان‌های هدر (`/notifications/`) با علامت‌زدنِ خوانده‌شده.
- `NumberField.tsx` — فیلدِ عددیِ فارسی‌پسند (پذیرشِ ارقامِ فارسی/هزارگان، مقدارِ تمیز به والد).
- `OnboardingCard.tsx` — کارتِ چک‌لیستِ شروعِ کار برای فروشگاهِ تازه (`/stores/{id}/onboarding/`).
- `QueueBadge.tsx` — نشانِ «تعدادِ کارهای در صف» در هدر (`/compute/queue/summary/`).
- `QueuedAi.tsx` — نمایشِ کارهای هوش مصنوعی که چون نود خاموش است در صفِ پایدار مانده‌اند (`/compute/deferred/`) و هوکِ `useQueuedAi`.
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `ReferralCard.tsx` — کارتِ معرفی و نسبت‌دهی (referral/attribution) فروشگاه.
- `SegmentApproval.tsx` — تأییدِ قطعه‌های ساخته‌شده (ویدیو) پیش از ادامه و تغییرِ حالتِ کار (`/jobs/{id}/approve/`, `/mode/`).
- `SegmentQualityChip.tsx` — چیپِ کیفیتِ هر قطعهٔ ساخته‌شده: وضعیتِ تولید (در انتظار/در حال تولید/آماده/ناموفق) و حکمِ کیفیت.
- `SoundDesignCard.tsx` — کارتِ «طراحیِ صدا»: چه کسی روایت را خوانده، چه چیزی زیرِ هر صحنه پخش می‌شود و حکمِ کیفیتِ روایت (عالی/خوب/یک بار گوش بدهید/ضعیف).
- `SubtitleSwitch.tsx` — کلیدِ سه‌حالتهٔ زیرنویس (طبقِ تصمیمِ فروشگاه / روشن / خاموش) با نمایشِ پاسخِ مؤثر کنارِ کنترل.
- `ThemeToggle.tsx` — دکمهٔ تغییرِ پوستهٔ روشن/تیره.
- `UsageWidget.tsx` — ویجتِ مصرف و سهمیهٔ فروشگاه (`/stores/{id}/usage/`).
- `VersionBadge.tsx` — نشانِ نسخهٔ نرم‌افزار (از `/api/v1/version/`) با راهنمای ساختِ آخرین نسخه.
- `Workspace.tsx` — قابِ «فضای کارِ دستی» (فتوشاپ‌مانند/پریمیرمانند): نوارِ عنوان و دکمهٔ تمام‌صفحه (Esc می‌بندد).
- `charts.tsx` — نمودارهای سبکِ SVG (میله‌ای روزانه، کاشیِ آمار، رنگِ سری‌ها).
- `editors.css` — سبک‌های مشترکِ ویرایشگرها.
- `fmt.tsx` — قالب‌بندیِ نمایشی: تاریخ/زمانِ فارسی، موجودیِ نامحدود، متنِ غنی.
- `lazyPage.tsx` — کمکیِ `lazyPage` برای بارگذاریِ تنبل (React.lazy) صفحه‌ها با پیامِ «در حال بارگیری».
- `numberInput.ts` — تبدیلِ ارقام (فارسی⇄لاتین) و پاک‌سازیِ عددِ تایپ‌شده برای فیلدهای عددی.
- `productErrors.ts` — ترجمهٔ خطاهای API ِ محصول به پیامِ فارسی.
- `queue-badge.css` — سبکِ نشانِ صف.
- `ui.tsx` — اجزای پایهٔ رابط: Button، Input، TextArea، Select، Field، Spinner، Badge، Card و … (پایهٔ طراحیِ پنل).
- `version-badge.css` — سبکِ نشانِ نسخه.
- `versionInfo.ts` — منطقِ خالصِ نسخهٔ نرم‌افزار (تجزیهٔ `build.json`، قالبِ زمانِ ساخت، متنِ راهنما) بدونِ React.

### `frontend/src/features/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.

### `frontend/src/features/account/`

- `AccountPage.tsx` — صفحهٔ «حساب من».
- `SupportPage.tsx` — صفحهٔ «پشتیبانی»: فرمِ تماس و راه‌های ارتباط.

### `frontend/src/features/admin/`

- `AdminLayout.tsx` — قابِ بخشِ مدیریت (فقط مدیر): زبانه‌ها و کارتِ «دسترسی ندارید».
- `CrmPage.tsx` — صفحهٔ CRM ِ مدیر: مشتریانِ سایت و وضعیتِ قیف (`/marketing/crm/`).
- `MarketingReportPage.tsx` — گزارشِ بازاریابیِ مدیر (بازدید، ثبت‌نام، منبع‌ها) برای n روز (`/marketing/report/`).
- `ProvidersPage.tsx` — صفحهٔ سرویس‌دهنده‌های هوش مصنوعی: سلامتِ هر کدام و آزمونِ اتصال (`/ai/providers/health/`).
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `RewardsPage.tsx` — صفحهٔ پاداش‌ها و معرفی‌ها (`/marketing/rewards/`).

### `frontend/src/features/ai/`

- `AiPriorityCard.tsx` — کارتِ اولویتِ سرویس‌دهنده‌های هوش مصنوعی (کدام اول: نودِ محلی، Metis …) با ذخیره (`/ai/priority/`).
- `AnswerChip.tsx` — چیپِ «جواب از: لوکال/متیس» که نشان می‌دهد کدام مسیرِ هوش مصنوعی نتیجه را ساخته (answer_info بک‌اند) و آیا به پشتیبان افتاده است.
- `IntelligencePanel.tsx` — پنلِ «هوشِ محصول» (تحلیلِ هوشمندِ یک محصول) از `/products/{id}/intelligence/`.
- `MarketPanel.tsx` — پنلِ تحلیلِ بازار برای محصول (`/products/{id}/market-analysis/`).
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.

### `frontend/src/features/analytics/`

- `AnalyticsPage.tsx` — صفحهٔ آمارِ فروشگاه: خلاصه و سری زمانیِ ۱۴ روزه (`/stores/{id}/analytics/`).
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.

### `frontend/src/features/audio/`

- `RevoicePage.tsx` — «تغییرِ صدا»: یک ضبط (یا صدای یک فیلم) به متن تبدیل می‌شود، کاربر اگر واژه‌ای غلط بود درستش می‌کند و همان حرف با صدای دیگری، سرِ همان زمان‌ها، گفته می‌شود (بک‌اند: services/audio/revoice.py).
- `ToneSelector.tsx` — انتخابگرِ «لحن و احساسِ صدا»: کارتِ لحن‌ها، شدت، ریزتنظیمِ سرعت/زیروبمی، «بشنو» و راهنمای صادقانهٔ موتورها.
- `AssetCard.tsx` — کارتِ یک صدای تولیدشده (گفتار/افکت/موسیقی) و هوکِ `useLiveAsset` که تا نهایی‌شدنِ کارِ نود هر ۳ ثانیه وضعیت را تازه می‌کند.
- `AudioLayout.tsx` — قابِ بخشِ «صدا» (گفتار، کلونِ صدا، افکت، موسیقی، کتابخانه) و Context ِ `useAudio`؛ مدل‌های سنگین فقط روی نودِ GPU.
- `AudioPages.tsx` — صفحه‌های زیرِ «صدا»: گفتار، افکت، موسیقی و کتابخانه (روی `Studios.tsx`).
- `NodeAudioCard.tsx` — کارتِ «مدل‌های صدا» برای هر نودِ پردازش: روشن/خاموش، تست، نصب/دانلودِ مدل‌ها بی‌خط‌فرمان.
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `Studios.tsx` — استودیوهای گفتار (SpeechStudio)، افکت (SfxStudio) و موسیقی (MusicStudio) با ساختنِ صدا روی نود.
- `VideoSoundPanel.tsx` — انتخابِ گوینده/روایتِ ویدیوهای فروشگاه (صدای MOSS، صدای کلون‌شدهٔ فروشگاه، …) داخلِ سازندهٔ ویدیو.
- `api.ts` — کلاینتِ API ِ صدا: موتورها، صداها، افکت‌ها، سبک‌های موسیقی و دارایی‌ها (بک‌اند services/audio).
- `parts.tsx` — اجزای مشترکِ صدا: وضعیتِ موتور (`EngineStatus`)، انتخابِ صدا (`VoicePicker`) و `randomSeed`.
- `useAuthAudio.ts` — هوکی که فایلِ صوتیِ محافظت‌شده را با توکن می‌خواند و blob URL می‌دهد (چون `<audio>` هدر نمی‌فرستد).

### `frontend/src/features/audio/pronunciation/`

- `PronunciationPage.tsx` — صفحهٔ «تلفظ»: آزمونِ پیش/پس، واژه‌نامهٔ مشترک و فروشگاهی، تنظیماتِ لایهٔ تلفظِ فارسی پیش از موتورِ صدا.
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `api.ts` — کلاینتِ API ِ لایهٔ تلفظ (بک‌اند apps/pronunciation): تنظیمات، موتورها و اجرای آزمون.

### `frontend/src/features/auth/`

- `AuthContext.tsx` — Context ِ احراز هویت: ورود/خروج، نگهداریِ کاربرِ جاری و توکن، هوکِ `useAuth`.
- `ForgotPasswordPage.tsx` — صفحهٔ «فراموشیِ رمز»: ارسالِ درخواستِ بازیابی (`/auth/password-reset/`).
- `LoginPage.tsx` — صفحهٔ ورود.
- `LegalLinks.tsx` — پیوندِ قوانین و حریم خصوصی زیرِ ورود و ثبت‌نام.
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `RegisterPage.tsx` — صفحهٔ ثبت‌نام (با کد/پلنِ ازپیش‌انتخاب‌شده از سایت).
- `ResetPasswordPage.tsx` — صفحهٔ تعیینِ رمزِ تازه با توکنِ ایمیل (بررسی و تأیید).
- `track.ts` — گزارشِ تبدیلِ ثبت‌نام (signup) به همان نقطهٔ بازاریابیِ سایتِ عمومی و پذیرشِ نشستِ بازدیدکننده از نشانی.

### `frontend/src/features/billing/`

- `PlanPage.tsx` — صفحهٔ پلن و مصرف: پلن‌های موجود، سهمیه، ارتقا (`/plans/`, `/stores/{id}/usage/`).
- `PaymentsCard.tsx` — پرداخت‌ها و فاکتورها؛ فرستادنِ رسیدِ بانکی و دیدنِ نتیجه.
- `InvoicePage.tsx` — فاکتورِ قابلِ چاپ.
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `pendingCode.ts` — نگهداریِ موقتِ کدِ معرفی/تخفیفِ آمده از پیوند تا هنگامِ ساختنِ فروشگاه.
- `pendingPlan.ts` — نگهداریِ موقتِ پلنی که بازدیدکننده در سایتِ عمومی برگزیده تا پایانِ ثبت‌نام.

### `frontend/src/features/brandchar/`

- `AgentVoice.tsx` — آواتار و سلامِ ایجنتِ فروش از «شخصیتِ برند» (هوکِ `useBrandAgent`)؛ بی‌شخصیت ⇐ چیزی نمایش نمی‌دهد.
- `BrandCharLayout.tsx` — قابِ بخشِ «شخصیتِ برند» با زبانه‌ها و Context ِ `useBrandChar` (شخصیتِ دیداریِ انتخاب‌شده).
- `BrandHeroFill.tsx` — در سایت‌ساز بلوکِ «سربرگِ شخصیتِ برند» را از شخصیتِ فروشگاه پر می‌کند.
- `BrandPickButton.tsx` — دکمهٔ «شخصیتِ برند» در انتخابگرِ عکسِ تامنیل‌ساز (استیکرِ شفافِ نیم‌تنه).
- `BrandTemplatesCard.tsx` — کارتِ «قالب‌های پست و استوری با شخصیتِ برند» (۱۰ قالب) در استودیوی تصویر.
- `CharacterEditor.tsx` — ویرایشگرِ شخصیتِ برند: بدنِ پارامتری که سرور به SVG می‌کشد + لایه‌های برداریِ دستی روی آن.
- `ExportPage.tsx` — صفحهٔ خروجیِ شخصیت (دانلودِ SVG/PNG و بسته‌ها).
- `GalleryPage.tsx` — گالریِ شخصیت و کاربردها (ارسال صحنه به استودیوی موشن).
- `OverviewPage.tsx` — نمای کلیِ شخصیتِ برند و وضعیتِ تکمیلِ آن.
- `PersonaPage.tsx` — صفحهٔ پرسونا: نام، لحن، ارزش‌ها و جمله‌های شخصیتِ برند.
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `ScenesPage.tsx` — صحنه‌های شخصیت (ژست‌ها/پس‌زمینه‌ها) و ساختِ صحنهٔ تازه.
- `StudioPage.tsx` — استودیوی شخصیت: نسخه‌ها و ساخت/ویرایشِ ظاهرِ ماسکوتِ فروشگاه (`/stores/{id}/mascot/`).
- `api.ts` — کلاینتِ API ِ شخصیتِ برند (بک‌اند apps/brandchar): مسیرها، لایه‌ها، نمایه، صحنه‌ها.
- `brandchar.css` — سبکِ صفحه‌های شخصیتِ برند.
- `common.tsx` — اجزای مشترکِ صفحه‌های شخصیتِ برند: فیلدِ رنگ، چیپ‌ها، ویرایشگرِ فهرست، انتخابِ شخصیت و پیام‌های موقت.
- `motionBridge.ts` — پلِ شخصیتِ برند ⇒ استودیوی موشن: صحنه‌ای که گالری می‌گذارد و موشن یک بار می‌خواند (۱۰ دقیقه اعتبار).

### `frontend/src/features/campaigns/`

- `CalendarPage.tsx` — تقویمِ محتوا/انتشارِ کمپین‌ها (جلالی).
- `CampaignBoard.tsx` — تابلوی کانبانِ یک کمپین (قطعه‌ها در ستون‌های وضعیت).
- `CampaignListPage.tsx` — فهرستِ کمپین‌ها: ساخت، انتشار، لغو و عملیاتِ هر کمپین.
- `CampaignsLayout.tsx` — قابِ بخشِ کمپین‌ها با زبانه‌ها و هوکِ `useCampaigns` (برنامه‌ریزی‌شده‌ها و زمان‌بندی‌شده‌ها).
- `PerformancePage.tsx` — عملکردِ کمپین‌ها/پست‌ها (`/stores/{id}/performance/`) و ثبتِ اعدادِ دستی.
- `PublishQueuePage.tsx` — صفِ انتشار: پست‌های آمادهٔ انتشار/در انتظار.
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.

### `frontend/src/features/changelog/`

- `ChangelogPage.tsx` — صفحهٔ «تاریخچهٔ تغییرات» نرم‌افزار از `/api/v1/version/changelog/`.
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.

### `frontend/src/features/content/`

- `AdvancedModePanel.tsx` — پنلِ «حالتِ تولیدِ پیشرفته» (§25) با وارسیِ آمادگیِ محصول (`/products/{id}/readiness/`).
- `AutomationSettings.tsx` — تنظیماتِ اتوماسیون و زمان‌بندیِ تولیدِ محتوا (`/stores/{id}/content-automation/`).
- `CaptionsPanel.tsx` — پنلِ کپشن‌ها و هشتگ‌های اینستاگرام برای محصول.
- `ContentStudioPage.tsx` — صفحهٔ «تولید محتوا» — اصلی‌ترین صفحه با چهار بخشِ تصویر، کپشن، ویدیو و …
- `CutsPanel.tsx` — «یک ویدیو، چند خروجی» (بند ۱۰): برش‌های مختلفِ یک فیلمنامه (`/video-scripts/{id}/cuts/`).
- `ImageStudioPanel.tsx` — پنلِ استودیوی تصویرِ محصول (`/products/{id}/image-studio/`).
- `MusicLibrary.tsx` — کتابخانهٔ موسیقیِ آزادِ قابل‌استفاده برای فروشگاه (§7).
- `ProductionQueuePage.tsx` — «صفِ تولید»: همهٔ کارهای هوش مصنوعیِ فروشگاه در یک جا با لغو/تلاشِ دوباره.
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `RealPhotoPanel.tsx` — «عکسِ واقعی را آخرِ ویدیو بگذار» (`/stores/{id}/video-scripts/{id}/real-photo/`).
- `SceneSoundCell.tsx` — سلولِ صدای یک صحنه: صدای محیط و افکت‌ها؛ سه حالت برای هر نیمه.
- `SubtitleMusicPanel.tsx` — پنلِ زیرنویس و موسیقیِ یک فیلمنامه (`null` = پیروی از پیش‌فرضِ فروشگاه).
- `ToolPicker.tsx` — افزودنِ دستیِ یک ابزارِ تدوین (حذفِ نویز، برش، واترمارک …) از فهرستِ ابزارهای سرور.
- `VideoEditorPage.tsx` — صفحهٔ ویرایشگرِ ویدیو: فهرستِ ویدیوها و تدوینِ خودکار/با دستور/دستی (`/stores/{id}/videos/…`).
- `VideoStudioPanel.tsx` — پنلِ استودیوی ویدیوی محصول: فیلمنامه، صحنه‌ها، صدا و ساخت.

### `frontend/src/features/content/ideas/`

- `IdeasPage.tsx` — «بانکِ ایده»: ایده‌های آمادهٔ فارسی در ۸ دسته با جایگذاریِ محصول.
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `api.ts` — نوع‌ها و فراخوانی‌های «بانکِ ایده» (همه زیرِ یک مسیرِ پایه).
- `ideas.css` — سبکِ بانکِ ایده.
- `logic.ts` — منطقِ خالصِ بانکِ ایده بدونِ شبکه: ارقام، جست‌وجو، تاریخِ جلالی.

### `frontend/src/features/content/mascot/`

- `MascotPage.tsx` — صفحهٔ «ماسکوتِ برند»: ساخت/ویرایشِ ماسکوت، بررسی و دانلود با توکن.
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `api.ts` — کلاینتِ API ِ ماسکوت (بک‌اند apps/mascot).
- `mascot.css` — سبکِ ماسکوت.

### `frontend/src/features/content/motion/`

- `FieldsForm.tsx` — فرمِ فیلدهای قطعه‌های موشن با نامِ فارسیِ فیلدها و انتخابگرِ تصویر.
- `MotionStudioPage.tsx` — «استودیوی موشن»: طرح، قطعه‌ها، پیش‌نمایشِ زنده، چت‌ویرایش و کنترلِ کیفیت.
- `PlanList.tsx` — طرح‌های ذخیره‌شدهٔ فروشگاه: بازکردن، حذف، طرحِ تازه.
- `PlanTools.tsx` — ابزارهای طرح: تاریخچه، چت‌ویرایش، پنلِ کنترلِ کیفیت و صدا.
- `PlayerFrame.tsx` — پیش‌نمایشِ زندهٔ ویدیو (Remotion Player) داخلِ iframe ِ سندباکس.
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `RenderHistory.tsx` — تاریخچهٔ رندرهای طرحِ موشن.
- `ScenePlan.tsx` — برنامهٔ صحنه‌ها و انتخابگرِ قطعه.
- `StyleEditor.tsx` — ویرایشگرِ «سبکِ تازه»: پالت، قلم، پس‌زمینه، بافت و …
- `StyleGallery.tsx` — گالریِ سبک‌های موشن با اقدام‌های سفارشی.
- `api.ts` — کلاینتِ API ِ «استودیوی موشن» (بک‌اند apps/motion).
- `ownerNames.ts` — نام‌هایی که مالک برای سبک‌های موشن نوشته ⇒ شناسهٔ سبک (`ownerLabel`، `styleMatches`).

### `frontend/src/features/content/multiangle/`

- `MultiAnglePage.tsx` — «چندزاویه»: از یک فیلمِ تک‌دوربین چند زاویه با حرکتِ طبیعیِ دوربین.
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `api.ts` — کلاینتِ API ِ چندزاویه (بک‌اند apps/multiangle).

### `frontend/src/features/content/photo/`

- `CompareSlider.tsx` — قبل/بعد با لغزنده روی دو تصویر.
- `ModePanels.tsx` — پنل‌های حالتِ «خودکار» و «با دستور» (`PhotoAutoPanel`، `PhotoPromptPanel`) برای عکس‌های انتخاب‌شده.
- `OfflineChoiceDialog.tsx` — پنجرهٔ «سرورِ پردازش الان خاموش است»: انتخابِ صف‌کردن یا روشِ دیگر.
- `OperationForm.tsx` — فرمِ پارامترهای یک کارِ ویرایش از روی فهرستِ ابزارها (catalog.py).
- `PhotoEditorPage.tsx` — ادیتورِ عکس با سه حالت: خودکار، نیمه‌خودکار (دستور به هوش مصنوعی) و دستی؛ کتابخانه و نسخه‌ها.
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `ResultCard.tsx` — کارتِ نتیجهٔ ویرایش با نشانِ «چه کسی جواب داد» و گام‌ها.
- `SourcePicker.tsx` — انتخابِ عکس از فروشگاه ⇐ کتابخانهٔ ادیتور (رونوشتِ ثابت).
- `StepList.tsx` — فهرستِ گام‌های یک ویرایش (روشن/خاموش، دلیل، تنظیمات، حذف).
- `api.ts` — کلاینتِ API ِ ادیتورِ عکس (بک‌اند apps/photoedit).
- `libraryUtil.ts` — منطقِ خالصِ کتابخانهٔ عکسِ ادیتور: فیلتر، یافته‌ها، نرمال‌سازیِ فارسی.
- `photopage.css` — سبکِ صفحهٔ ادیتورِ عکس.
- `polling.ts` — پایشِ کارهای در حالِ انجامِ ادیتورِ عکس بدونِ فشار (فاصله‌های پلکانی).

### `frontend/src/features/content/photo/designer/`

- `BatchPanel.tsx` — «طراحیِ گروهی»: چند عکس + الگو/دستور + سبکِ برند ⇒ جدولِ نتیجه.
- `BrandForm.tsx` — فرمِ سبکِ برند (رنگ، قلم، لوگو) برای طراحِ خودکار.
- `DesignerPanel.tsx` — پنلِ «طراحِ خودکار»: تحلیل ⇒ برنامه ⇒ اعمال، با گزارشِ دورها.
- `EditorSettings.tsx` — «تنظیماتِ ادیتور عکس»: پیش‌فرضِ کمکِ هوش مصنوعی و سبکِ برند.
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `StepEditor.tsx` — ویرایشِ یک مرحلهٔ طراحی (روشن/خاموش، دلیل، پارامترهای مهم).
- `api.ts` — کلاینتِ API ِ «طراحِ خودکار» (بک‌اند apps/photoedit/views_designer).
- `brandApi.ts` — تنظیماتِ فروشگاه برای ادیتور و برند (`/settings/`).
- `designer.css` — سبکِ طراحِ خودکار.
- `labels.ts` — برچسب‌های فارسیِ گزینه‌ها و پارامترهای طراحِ خودکار.

### `frontend/src/features/content/photo/fonts/`

- `Estedad-Bold.woff` — قلمِ فارسی (دارایی باینری؛ مجوزِ باز).
- `Estedad-ExtraBold.woff` — قلمِ فارسی (دارایی باینری؛ مجوزِ باز).
- `Estedad-Light.woff` — قلمِ فارسی (دارایی باینری؛ مجوزِ باز).
- `Estedad-Medium.woff` — قلمِ فارسی (دارایی باینری؛ مجوزِ باز).
- `Estedad-Regular.woff` — قلمِ فارسی (دارایی باینری؛ مجوزِ باز).
- `Estedad-SemiBold.woff` — قلمِ فارسی (دارایی باینری؛ مجوزِ باز).
- `Lalezar-Regular.woff` — قلمِ فارسی (دارایی باینری؛ مجوزِ باز).
- `Sahel-Black.woff` — قلمِ فارسی (دارایی باینری؛ مجوزِ باز).
- `Sahel-Bold.woff` — قلمِ فارسی (دارایی باینری؛ مجوزِ باز).
- `Sahel-Light.woff` — قلمِ فارسی (دارایی باینری؛ مجوزِ باز).
- `Sahel-Regular.woff` — قلمِ فارسی (دارایی باینری؛ مجوزِ باز).
- `Sahel-SemiBold.woff` — قلمِ فارسی (دارایی باینری؛ مجوزِ باز).
- `Samim-Bold.woff` — قلمِ فارسی (دارایی باینری؛ مجوزِ باز).
- `Samim-Medium.woff` — قلمِ فارسی (دارایی باینری؛ مجوزِ باز).
- `Samim-Regular.woff` — قلمِ فارسی (دارایی باینری؛ مجوزِ باز).
- `Shabnam-Bold.woff` — قلمِ فارسی (دارایی باینری؛ مجوزِ باز).
- `Shabnam-Light.woff` — قلمِ فارسی (دارایی باینری؛ مجوزِ باز).
- `Shabnam-Medium.woff` — قلمِ فارسی (دارایی باینری؛ مجوزِ باز).
- `Shabnam-Regular.woff` — قلمِ فارسی (دارایی باینری؛ مجوزِ باز).

### `frontend/src/features/content/photo/manual/`

- `CurveEditor.tsx` — ویرایشگرِ منحنیِ تُن (Curves) با کشیدنِ نقطه.
- `PhotoWorkspace.tsx` — فضای کارِ ادیتورِ دستیِ عکس: ابزارها، پیش‌نمایشِ زنده، تاریخچه و ذخیره.
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `Sliders.tsx` — لغزنده‌های Camera Raw مانند (`ParamSlider`، `SectionBody`).
- `Viewport.tsx` — نمای عکسِ کاری با زوم، برش و ابزارها.
- `engine.ts` — موتورِ پیش‌نمایشِ زندهٔ ادیتورِ دستی در مرورگر (LUT، منحنی، تنظیمات).
- `model.ts` — مدلِ حالتِ ویرایشِ دستی (غیرمخرب): `EditState`، `defaultState`.

### `frontend/src/features/content/photo/pro/`

- `ActionsCard.tsx` — کارتِ «اکشن‌ها»: ضبط و پخشِ دنباله‌ای از گام‌های ویرایش (`RecState`).
- `CropBar.tsx` — نوارِ برش: اندازهٔ پیکسلیِ عکسِ چرخیده/صاف‌شده و نسبتِ برش.
- `FrameCard.tsx` — کارتِ «قابِ مربعِ فروشگاه (سفید)»: مربعِ ۲۰۰۰ با زمینهٔ سفید و حاشیه (`STORE_FRAME`).
- `FxInspector.tsx` — بازرسِ «جلوه‌های لایه» (سایه، درخشش، دورخط) و `GroupInspector`.
- `GenFillPanel.tsx` — پنلِ «پرکردنِ مولد» (Generative Fill) با ترجمهٔ پرامپتِ فارسی.
- `Histogram.tsx` — هیستوگرامِ زندهٔ RGB و روشنایی با نشانِ سوختگی.
- `LayerInspector.tsx` — بازرسِ لایهٔ انتخاب‌شده (تنظیمات، ماسک، ترکیب، لوگوی فروشگاه …).
- `LayersPanel.tsx` — پنلِ لایه‌ها (فهرست، گروه، ماسک، چشم/قفل، کشیدن).
- `PathsCard.tsx` — کارتِ مسیرهای ذخیره‌شدهٔ قلم (`SavedPath`).
- `PresetsPanel.tsx` — پنلِ پیش‌تنظیم‌ها و کلیپ‌بوردِ کپی/چسباندنِ تنظیمات.
- `ProWorkspace.tsx` — فضای کارِ ادیتورِ حرفه‌ای عکس (فایلِ مرکزی): حالتِ پروژه، ابزارها، لایه‌ها، تاریخچه، ذخیره و خروجی.
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `RedeyeInspector.tsx` — بازرسِ لایهٔ «قرمزیِ چشم».
- `Shortcuts.tsx` — راهنمای میان‌برهای ادیتورِ عکس.
- `Stage.tsx` — صحنهٔ نمایشِ ادیتورِ حرفه‌ای: بومِ WebGL، ابزارها و رویدادهای ماوس/لمس (فایلِ بزرگ).
- `actions.ts` — منطقِ اکشن‌های ضبط‌شدنی (گام‌ها، لایهٔ قابل‌حمل، سقفِ گام).
- `autostraighten.ts` — تشخیصِ خودکارِ کجیِ افق از جهتِ غالبِ لبه‌ها (`detectTilt`).
- `channels.ts` — کانال‌های رنگ (قرمز، سبز، آبی، روشنایی …) برای نمایشِ خاکستری.
- `cropMath.ts` — ریاضیِ تغییرِ اندازهٔ مستطیلِ برش با نسبتِ قفل.
- `fonts.css` — `@font-face` قلم‌های فارسیِ ادیتور (فایل‌های `.woff` در `photo/fonts/`).
- `frame.ts` — «قاب‌اول» (frame-first) در مرورگر: بازتولیدِ همان منطقِ سرور برای فرمت‌های شبکه‌های اجتماعی.
- `genfill.css` — سبکِ پرکردنِ مولد.
- `genfill.ts` — کلاینتِ «پرکردنِ مولد»: ترجمه/پرامپت و `GenFillError`.
- `geo.ts` — ماتریس ۳×۳ و هندسهٔ نما (پرسپکتیو، چرخش، قرینه).
- `gradients.ts` — شیبِ چندتوقفی: توقف‌ها، نرمال‌سازی و رنگ در نقطه.
- `liquify.ts` — مایع‌سازی (Liquify): نقشهٔ جابه‌جاییِ پروژه (`LiquifyStore`).
- `mattingApi.ts` — حذفِ پس‌زمینه با چند مدل: وضعیت و اجرا (`mattingApi`).
- `paint.ts` — لایهٔ نقاشی و خانوادهٔ قلم‌مو (نوع‌ها، حالتِ ضربه، رنگ).
- `panelTypes.ts` — نوع‌های مشترکِ پنل‌های ادیتور (`Hist`، `ProActions`، …).
- `panels.css` — سبکِ پنل‌های ادیتورِ حرفه‌ای.
- `pen.ts` — ابزارِ قلم: مسیرِ بزیه روی بومِ نهایی و تبدیل به شکل/انتخاب (`PenPath`).
- `pro.css` — سبکِ اصلیِ ادیتورِ حرفه‌ای.
- `redeye.ts` — برآوردِ خودکارِ چشمِ قرمز از یک کلیک.
- `selectionOps.ts` — عملیاتِ انتخاب: گسترش، انقباض، نرم‌سازی، حاشیه.
- `selxform.ts` — تبدیلِ خودِ ناحیهٔ انتخاب (`transformSelection`).
- `session.ts` — ابزارها و گزینه‌های ابزار در یک نشست (`ToolId`، `defaultToolOpts`).
- `shapesLib.ts` — کتابخانهٔ شکل‌های آماده (چندضلعی، ستاره، …).
- `smartFocus.ts` — «سوژهٔ خودکار» برای قابِ cover از نقشهٔ انرژی.
- `styleLib.ts` — کتابخانهٔ سبک‌ها (سبکِ لایه، سبکِ متن/شکل).
- `tree.ts` — درختِ لایه‌ها (گروه‌ها): والد/فرزند، عمقِ مجاز.
- `types.ts` — مدلِ پروژهٔ ادیتورِ حرفه‌ای (غیرمخرب): نوعِ لایه، حالت‌های ترکیب، ماسک.

### `frontend/src/features/content/photo/pro/gl/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `engine.ts` — موتورِ پیش‌نمایشِ فوری (WebGL2): فرمول‌های تُن، رنگ، محلی، جزئیات و هندسه (همان کدِ C# کیت).
- `fxbake.ts` — پختنِ جلوه‌های لایه (سایه، درخشش، دورخط) در بافت.
- `glutil.ts` — ابزارِ کوچکِ WebGL2: برنامه، بافت، FBO و یونیفورم (`GLCtx`).
- `pathraster.ts` — رسمِ لایهٔ شکلِ مسیر (قلم) روی بومِ دوبعدی.
- `raster.ts` — رسم‌های دوبعدیِ لایه‌ها (متن، شکل، قلم) برای بافت.
- `shaders.ts` — شیدرهای GLSL موتور (`SH`).

### `frontend/src/features/content/photo/pro/menu/`

- `ChannelsDialog.tsx` — پنجرهٔ «کانال‌ها»: پنج نمای خاکستری از ترکیبِ فعلی.
- `ColorToolsDialog.tsx` — «رنگ از فایل/عکسِ دیگر»: LUT و تطبیقِ رنگ.
- `CommandPalette.tsx` — «جستجوی ابزار» (Ctrl+K) با نام فارسی/انگلیسی.
- `EffectDialog.tsx` — پنجرهٔ فیلتر/افکت با پارامترها و اجرا (`/photo-editor/effects/`).
- `GradientStopsEditor.tsx` — ویرایشگرِ توقف‌های شیب.
- `MattingDialog.tsx` — «حذفِ پس‌زمینه با مدل»: انتخابِ مدل و اجرا.
- `MenuBar.tsx` — منوی کاملِ ادیتور (پرونده/ویرایش/تصویر/لایه/انتخاب/فیلتر/نما …).
- `MultiDialog.tsx` — «کارهای چندعکسی»: شیتِ تماس، ادغامِ HDR، پانوراما.
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `SelDialogs.tsx` — پنجره‌های کوچکِ انتخاب: مقدار، بازهٔ رنگ، انتخابِ ذخیره‌شده.
- `SelXformDialog.tsx` — «تبدیلِ انتخاب»: مقیاس، چرخش و جابه‌جاییِ خودِ ناحیه.
- `ShapeDialog.tsx` — «شکل‌های آماده»: چندضلعی و ستاره.
- `StyleDialog.tsx` — «سبک‌ها»: سبکِ لایه و سبکِ حرف/پاراگراف.
- `effects.css` — سبکِ پنجرهٔ افکت‌ها.
- `effects.ts` — دستورهای «جعبهٔ فیلترها» برای منو و جست‌وجو (`effectCommands`).
- `menu.css` — سبکِ منوی ادیتور.
- `registry.ts` — فهرستِ یگانهٔ دستورهای ادیتورِ عکس (منو، جست‌وجو، میان‌بر).

### `frontend/src/features/content/regen/`

- `AudioPanel.tsx` — صدای همان بازه: بماند/بی‌صدا/آرام‌تر/صدای تازه.
- `PieceRegenPage.tsx` — «بازسازیِ یک تکه»: یک بازه از وسطِ هر ویدیو دوباره ساخته می‌شود.
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `RangePicker.tsx` — انتخابِ بازه روی نوارِ کوچک‌نمایی و شکلِ موج.
- `TimeInput.tsx` — ورودیِ ثانیه با اعشار («۳۰٫۵»، «1:05.25»).
- `VersionCard.tsx` — کارتِ یک نسخهٔ بازسازی‌شده و خلاصهٔ عملِ صدا.
- `Waveform.tsx` — شکلِ موجِ صدا (ستون‌های متقارن) زیرِ خطِ زمان.
- `api.ts` — کلاینتِ API ِ بازسازیِ یک تکه (بک‌اند apps/regen).

### `frontend/src/features/content/thumbs/`

- `IdeasPanel.tsx` — پنلِ «ایده» تامنیل‌ساز: عنوانِ قلاب‌دار + مفهومِ تصویری + سبک.
- `ImagePicker.tsx` — انتخابِ عکس برای تامنیل: کتابخانه، آپلود یا عکسِ محصول.
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `ReferenceBoard.tsx` — «مرجع»: پین/پوستر/عکس ⇒ رنگ و حال‌وهوا.
- `ThumbnailMakerPage.tsx` — «تامنیل‌ساز»: لایه‌ها، سبک‌ها، قالب‌ها و تاریخچه.
- `api.ts` — کلاینتِ API ِ تامنیل‌ساز (بک‌اند apps/thumbs).
- `historyUtil.ts` — منطقِ خالصِ تاریخچه و هشدارهای تامنیل‌ساز.
- `thumbs.css` — سبکِ تامنیل‌ساز.

### `frontend/src/features/content/video/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `ToolForm.tsx` — فرمِ پارامترهای یک ابزارِ ویدیو از روی فهرستِ ابزارهای سرور (`ToolForm`، `OpList`).
- `VideoModes.tsx` — حالت‌های ویرایشِ ویدیو: خودکار (`VideoAutoBlock`)، با دستور (`VideoPromptBlock`) و نتیجه (`EditResult`).
- `api.ts` — کلاینتِ API ِ ادیتورِ ویدیو (بک‌اند apps/content).
- `types.ts` — نوع‌های ویرایشِ ویدیو (`Video`، `Mode`، `EditOutcome`).
- `upload.ts` — آپلودِ تکه‌تکه و ادامه‌پذیر برای اینترنتِ کند (`HttpFail`، وضعیت‌های آپلود).
- `useVideoUpload.tsx` — هوکِ آپلودِ ویدیو و نوارِ پیشرفت (`useVideoUpload`، `UploadProgress`).

### `frontend/src/features/content/video/autoedit/`

- `CaptionLook.tsx` — انتخابگرِ «ظاهرِ زیرنویس» (هفت ظاهرِ آماده).
- `CaptionMode.tsx` — انتخابِ «زیرنویس: داخلِ تصویر / فایلِ جدا».
- `LookCompare.tsx` — «قبل/بعد» نور و رنگِ خودکار.
- `PolishStatus.tsx` — وضعیتِ «تدوینِ حرفه‌ای» از صف تا خروجی.
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `SilenceReview.tsx` — «این مکث را سناریو خواسته؟» — بازبینیِ مکث‌ها.
- `SizesPanel.tsx` — «چند سایز با یک کلیک» برای ریلز/استوری/پست/یوتیوب.
- `SpeechLanguage.tsx` — انتخابِ «زبانِ گفتار» (فارسی/English/تشخیصِ خودکار).
- `api.ts` — API ِ تدوینِ خودکار: مکث‌ها و اندازه‌ها (`fetchSilences`، `saveSilenceAnswers`).
- `logic.ts` — منطقِ خالصِ تدوینِ خودکار (اقدام‌های مکث، برچسب‌ها).

### `frontend/src/features/content/video/director/`

- `DraftsList.tsx` — پیش‌نویس‌های بازنشدهٔ کارگردان.
- `EditorSettings.tsx` — تنظیماتِ ویرایشگرِ ویدیو برای فروشگاه (کمکِ هوش مصنوعی و …).
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `VideoDirector.tsx` — «کارگردان»: ساختِ مرحله‌به‌مرحلهٔ تدوین با ابزارها و پارامترها.
- `api.ts` — کلاینتِ API ِ «کارگردان» (بک‌اند apps/content).
- `director.css` — سبکِ کارگردان.

### `frontend/src/features/content/video/manual/`

- `AudioAdvanced.tsx` — «صدای پیشرفته»: EQ پارامتریک (تا ۵ باند) و کمپرسورِ دقیق برای یک قطعه.
- `AudioEngine.ts` — میکسِ صدای پیش‌نمایش با WebAudio (آینهٔ میکسِ سرور در backend/services/editing)؛ کلاسِ `AudioEngine`.
- `AudioPanel.tsx` — تبِ «صدا» برای یک قطعه: بلندی (dB + کلیدفریم)، پن، محوشدن، EQ و کمپرسور.
- `AutoReframe.tsx` — «بازتنظیمِ خودکارِ قاب»: سرور سوژه (چهره/حرکت) را ردیابی و قاب را تنظیم می‌کند.
- `Bin.tsx` — سطلِ رسانهٔ ویرایشگر (ویدیو/صدا/تصویر/استیکر) با فیلترِ نوع و کشیدن به تایم‌لاین.
- `CaptionsPanel.tsx` — پنلِ زیرنویس: ساخت از گفتار، قالب‌های آماده و پیامِ «در انتظارِ نود».
- `ClipInspector.tsx` — بازرسِ یک کلیپ: تبدیل، محو، سرعت، ماسک و … (ویرایشِ نقطه‌های ماسکِ آزاد).
- `ColorPanel.tsx` — پنلِ رنگِ قطعه (Lumetri‌مانند): لغزنده‌ها، منحنی‌ها، LUT.
- `Compositor.ts` — مونتاژگرِ پیش‌نمایشِ فوری روی Canvas: ترکیبِ لایه‌ها، گذارها و افکت‌ها.
- `CropOverlay.tsx` — «برشِ قاب» روی مانیتورِ برنامه (`CropOverlay`، `CropPanel`).
- `EffectsTab.tsx` — زبانهٔ افکت‌های یک قطعه.
- `ExactPreview.tsx` — پیش‌نمایشِ «دقیق» که سرور رندر می‌کند و نتیجه را (از `/jobs/{id}/`) می‌خواند.
- `ExportPanel.tsx` — پنلِ خروجی: تنظیماتِ رندر، صفِ خروجی‌ها و بلوکِ `project.export`.
- `FadeHandles.tsx` — دستگیره‌های محوشدنِ ابتدا/انتهای قطعه روی تایم‌لاین.
- `Inspector.tsx` — بازرسِ تب‌دارِ ویرایشگر (ابزارها، رنگ، صدا، متن، افکت‌ها، …) برای قطعهٔ انتخاب‌شده.
- `MixerPanel.tsx` — میکسرِ صدا: بلندیِ ترک‌ها روی مقیاسِ −۶۰..۰ دسی‌بل.
- `Monitor.tsx` — مانیتورِ برنامه: پخشِ پیش‌نمایش (پروکسی)، لایه‌های روی تصویر و `useMediaUrls`.
- `MusicPicker.tsx` — انتخابِ موسیقی (صدای ذخیره‌شده یا ساخت) برای پروژه.
- `PickOverlay.tsx` — لایهٔ تعاملیِ روی مانیتور: ماسکِ آزاد (بزیه) و ناحیه (`BezierOverlay`، `RegionOverlay`).
- `ProPanel.tsx` — تبِ «ابزارها»: شکل و استیکر، توالیِ تودرتو، مولتی‌کم، ضرب، ردیابی و …
- `ProjectPicker.tsx` — «پروژه‌های دیگر» در تبِ خروجی.
- `QuickStart.tsx` — راهنمای شروعِ سریع برای پروژهٔ خالی.
- `QuickTemplates.tsx` — «قالب‌های آماده»: تیترِ شروع، کارتِ پایانی و ۹:۱۶‌کردنِ همه.
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `SafeZoneLayer.tsx` — لایهٔ ناحیهٔ امنِ شبکه‌های اجتماعی روی مانیتور.
- `SafeZones.ts` — تعریفِ ناحیه‌های امنِ هر شبکه (حاشیه‌ها).
- `Scopes.tsx` — اسکوپ‌ها (Waveform، Vectorscope، Histogram، RGB Parade) از روی فریم.
- `ShortcutSheet.tsx` — راهنمای میان‌برها («؟»).
- `SoundDialog.tsx` — پنجرهٔ مشترکِ «انتخابِ موسیقی» و «گویندگی از متن».
- `SoundQuick.tsx` — «صداگذاریِ ساده»: بازرسِ سریعِ صدا که VideoWorkspace سیم‌کشی می‌کند.
- `TextPanel.tsx` — پنلِ متن/عنوان/زیرنویس و «اعمال روی همه».
- `TimelineView.tsx` — نمای تایم‌لاین: ترک‌ها، قطعه‌ها، کشیدن، برش، نشانگر.
- `TrimBar.tsx` — نوارِ برشِ لمسی/موبایل و هوکِ `useTouchLayout`.
- `TrimPreview.tsx` — پیش‌نمایشِ فریمِ برش از زمانِ «منبع».
- `VersionsCard.tsx` — «نسخه‌های ذخیره‌شده»: نقطهٔ بازگشتِ پروژه.
- `VideoWorkspace.tsx` — فضای کارِ اصلیِ ویرایشگرِ دستیِ ویدیو: حالتِ پروژه، تایم‌لاین، مانیتور، بازرس، ذخیره و رندر (فایلِ مرکزی).
- `VoiceOverDialog.tsx` — پنجرهٔ ضبطِ گویندگی با میکروفن و آپلودِ آن.
- `VolumeLine.tsx` — خطِ بلندیِ روی قطعه‌های تایم‌لاین (دستگیره‌های بلندی/محو).
- `audio.css` — سبکِ پنلِ صدا.
- `bezier.ts` — ماسکِ آزادِ بزیه؛ همان `flatten` ِ سرور (backend/services/editing/masks.py).
- `clipinspector.css` — سبکِ بازرسِ کلیپ.
- `color.css` — سبکِ پنلِ رنگ.
- `color.ts` — مدلِ رنگِ قطعه (Lumetri‌مانند)، آینهٔ دقیقِ سرور: لغزنده‌ها، منحنی‌ها، `LookDef`.
- `colorTools.ts` — ابزارهای رنگِ خودکار: آمارِ فریم، تعادلِ سفیدی، تطبیقِ رنگ.
- `controls.css` — سبکِ کنترل‌های مشترک.
- `controls.tsx` — کنترل‌های مشترکِ پنل‌ها: لوزیِ کلیدفریم، لغزنده، عدد، بخش، چیپ.
- `exportDefaults.ts` — تنظیماتِ پیش‌فرضِ خروجیِ «نهایی» که پنل می‌فرستد (`finalExport`).
- `frameGrab.ts` — گرفتنِ فریم از ویدیو برای آمارِ رنگ و اسکوپ (`frameUrl`، `grabFrame`).
- `geom.ts` — هندسهٔ جایگذاریِ یک قطعه روی قاب (همان قاعدهٔ رندرِ سرور).
- `inspector.css` — سبکِ بازرس.
- `keyframes.ts` — کلیدفریم‌ها، منحنیِ سرعت (speed ramp) و کم‌کردنِ کلیدها.
- `lut.ts` — خواندن و اعمالِ LUT ِ `.cube` (درون‌یابیِ سه‌خطی) برای پیش‌نمایش.
- `mediaAnalysis.ts` — تحلیلِ رسانه برای تایم‌لاین: شکل‌موج، فیلم‌استریپ، ضرب، گفتار.
- `micRecorder.ts` — ضبط با میکروفنِ مرورگر برای گویندگی (شرط‌ها و پیام‌ها).
- `model.ts` — مدلِ پروژهٔ تایم‌لاین — همان JSON ای که سرور رندر می‌کند: ترک‌ها، قطعه‌ها، افکت‌ها، ماسک، …
- `monitor.css` — سبکِ مانیتور.
- `ops.ts` — عملیاتِ سطحِ بالای ویرایشگر (ریپل، همگام‌سازی، J/L cut) روی مدل، بدونِ رابط.
- `pick.css` — سبکِ لایهٔ انتخاب روی مانیتور.
- `playhead.ts` — «سرِ پخش» (زمانِ فعلیِ تایم‌لاین) بیرون از state ِ React: `createPlayhead`، `usePlayhead`.
- `projectLabel.ts` — برچسب‌های مدت و تاریخِ پروژه در فهرست.
- `propanel.css` — سبکِ پنلِ ابزارها.
- `r4ops.ts` — ویرایش‌های دورِ ۴ (توابعِ خالص): برش، درج، رویه‌گذاری، قطعه از منبع.
- `r5fx.ts` — ابزارهای قطعهٔ دورِ ۵ (لایهٔ تنظیم و …).
- `r5ops.ts` — ویرایش‌های دورِ ۵: حذفِ ریپلِ هم‌گام، ویرایش با متنِ گفتار.
- `r5queue.ts` — صفِ چندخروجی (ریلز، یوتیوب، تلگرام …) و قالب‌ها.
- `r5replace.ts` — «رندر و جایگزینی»: قطعه با نسخهٔ رندرشدهٔ خودش عوض می‌شود.
- `r5translate.ts` — ترجمهٔ زیرنویس: خط‌های زیرنویس و زبان‌های مقصد.
- `r6ops.ts` — ویرایش‌های دورِ ۶: برچسب و یادداشتِ رسانه.
- `reframe.ts` — ریاضیِ «برشِ قاب» (Reframe): پنجره‌ای در خودِ منبع با کلیدِ مرکز.
- `reframeApi.ts` — فراخوانیِ API ِ بازکادربندیِ هوشمند (`/stores/{id}/editor/reframe/`).
- `scopes.css` — سبکِ اسکوپ‌ها.
- `shapes.ts` — شکل‌های برداری (مستطیل، دایره، ستاره، قلب، فلش …) برای رسم و ماسک.
- `sound.css` — سبکِ صداگذاری.
- `soundApi.ts` — API ِ «صداگذاریِ ساده/کارگردان» (`directorApply`).
- `soundOps.ts` — عملیاتِ خالصِ «صداگذاریِ ساده» روی پروژه (دوکینگ و سطوحِ گفتار/موسیقی).
- `text.css` — سبکِ پنلِ متن.
- `textRender.ts` — رسمِ عنوان/زیرنویس روی بومِ مانیتور — آینهٔ رندرِ سرور (قلم، راست‌به‌چپ).
- `timeline.css` — سبکِ تایم‌لاین.
- `tracking.ts` — ردیابیِ حرکت سمتِ مرورگر (سرور OpenCV مسیر را می‌دهد): ساده‌سازیِ سری و نقطه‌یابی.
- `workspace.css` — سبکِ فضای کارِ ویرایشگرِ ویدیو.

### `frontend/src/features/content/video/registry/`

- `CommandPalette.tsx` — پالتِ فرمان (Ctrl+K): جست‌وجوی ابزار و اجرای ویژگی.
- `MenuBar.tsx` — منوی کاملِ فارسیِ ویرایشگر (پرونده/ویرایش/کلیپ/سکانس/نشانگر/گرافیک/رنگ/صدا …).
- `PanelHost.tsx` — میزبانِ پنجره‌های شناورِ ناقفل (تاریخچه، ویرایشگرِ میان‌برها، …).
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `core-edit.ts` — ویژگی‌های هستهٔ ویرایش در «ثبتِ ویژگی‌ها» (`CORE_EDIT`).
- `core-ui.ts` — ویژگی‌های هستهٔ رابط (`CORE_UI`).
- `features.ts` — فهرستِ واحدِ همهٔ ویژگی‌های ادیتور (`ALL_FEATURES`، `FEATURE_BY_ID`) برای منو، جست‌وجو و میان‌بر.
- `index.ts` — خروجیِ ثبتِ ویژگی‌ها: `ALL_PANELS`.
- `keymap.ts` — لایهٔ میان‌برها: تبدیلِ رویدادِ صفحه‌کلید به ترکیبِ نرمال، مستقل از زبانِ صفحه‌کلید.
- `keystore.ts` — حالتِ مشترکِ میان‌برهای کاربر (بازنویسی‌ها، حالتِ ضبطِ کلید).
- `new-features.ts` — ویژگی‌های دورِ چهارم (`NEW_FEATURES`).
- `new-panels.ts` — پنجره‌های شناورِ دورِ چهارم (`NEW_PANELS`).
- `panels.tsx` — پنجره‌های هسته (تاریخچهٔ تغییرها و …) `CORE_PANELS`.
- `r4-edit.ts` — ویژگی‌های ویرایشِ دورِ ۴: مانیتورِ منبع، درج/رویه‌گذاری، بستنِ فاصله، …
- `r4-goto.tsx` — پنجرهٔ «رفتن به زمانِ دقیق» («۱:۲۳»، ثانیه …).
- `r4-graph.tsx` — گرافِ کلیدفریم (`KeyframeGraph`) و چسباندنِ کلیدها.
- `r4-markers.tsx` — پنجرهٔ فهرستِ نشانگرها (نام، رنگ، نوع، زمان).
- `r4-panels.tsx` — فهرستِ پنجره‌های شناورِ دورِ ۴ (`R4_PANELS`).
- `r4-replace.tsx` — پنجرهٔ جایگزینیِ فیلمِ قطعه با رسانهٔ همنوع.
- `r4-settings.ts` — ویژگی‌های «تنظیماتِ ویرایشگر» (`SETTINGS_FEATURES`).
- `r4-source.tsx` — مانیتورِ منبع: دیدنِ رسانه پیش از گذاشتن روی تایم‌لاین.
- `r5-color.tsx` — پنجره‌های تطبیقِ رنگ و Hue vs (`ColorMatchPanel`، `HueVsPanel`).
- `r5-features.ts` — ویژگی‌های دورِ ۵ (رنگِ خودکار، قفلِ همگامی، ویرایش با متن …) `R5_FEATURES`.
- `r5-fxpanel.tsx` — ابزارهای قطعه: کلیدِ روشنایی (Luma key)، اصلاحِ لنز، نقطهٔ لنگر.
- `r5-panels.tsx` — ویرایش با متنِ گفتار (`TranscriptPanel`) و مسیرِ حرکت (`MotionPathPanel`).
- `r5-pick.tsx` — قطره‌چکانِ نقطه روی مانیتور (`PointOverlay`).
- `r5-queuepanel.tsx` — پنجرهٔ صفِ چندخروجی (`OutputQueuePanel`).
- `r5-translatepanel.tsx` — پنجرهٔ ترجمهٔ زیرنویس تایم‌لاین.
- `r6-features.ts` — ویژگی‌های دورِ ۶ (رسانه، تفسیر، فریم، گذارِ پیش‌فرض، …) `R6_FEATURES`.
- `r6-panels.tsx` — پنجره‌های دورِ ۶: برچسبِ رسانه، آفلاین، گذارِ پیش‌فرض، حرکتِ متن.
- `registry.css` — سبکِ منو، پالتِ فرمان و پنجره‌های شناور.
- `search.ts` — جست‌وجوی ابزار (فارسی/انگلیسی/مترادف) با امتیازدهی و «اخیراً».
- `types.ts` — «ثبتِ ویژگی‌ها»: نوعِ `FeatureDef`، منوها، `WorkspaceApi`.

### `frontend/src/features/customers/`

- `CallPanel.tsx` — پنلِ تماسِ مشتری با رضایت و ضبط (`…/consent/`, `…/recordings/`).
- `ChatPage.tsx` — صفحهٔ گفتگوی فروش با مشتریان (فهرستِ گفتگوها و پیام‌ها، `/conversations/{id}/messages/`).
- `OrdersPage.tsx` — فهرستِ سفارش‌ها و تغییرِ وضعیتِ هر سفارش (`/orders/{id}/{action}/`).
- `OutreachPage.tsx` — ارتباط‌گیریِ فروش با مشتریانِ بالقوه (prospects) و پیام‌های پیشنهادی.
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `ReceiptsPage.tsx` — رسیدهای پرداخت: بررسی و تأیید/ردِ رسیدِ سفارش.
- `SalesLayout.tsx` — قابِ بخشِ فروش با زبانه‌ها و Context ِ `useSales` (آمارِ ۳۰ روزه).
- `SalesOverviewPage.tsx` — نمای کلیِ فروش (شاخص‌ها و نمودار).
- `TicketsPage.tsx` — تیکت‌های پشتیبانی مشتریان و بستنِ تیکت (`/tickets/{id}/resolve/`).

### `frontend/src/features/design/`

- `C21Panel.tsx` — پنلِ قطعه‌های آمادهٔ 21st.dev در استودیوی طراحی (جست‌وجو، پیش‌نمایش، درج؛ فقط مجوزِ آزاد و HTMLِ امن).
- `DesignPages.tsx` — صفحه‌های خانه/فهرست/راهنمای «استودیوی طراحی».
- `DocEditor.tsx` — ویرایشگرِ سندِ طراحی (فرمِ فیلدهای هر نوعِ صفحه/اسلاید).
- `ExportDialog.tsx` — پنجرهٔ خروجیِ سندِ طراحی (PDF/PNG/HTML/PPTX).
- `PresenterPage.tsx` — نمای ارائه‌دهنده: اسلایدِ جاری و بعدی، یادداشتِ گوینده و زمان‌سنج.
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `UiEditor.tsx` — ویرایشگرِ رابط (بلوک‌ها و مشخصه‌ها بر پایهٔ سایت‌ساز).
- `api.ts` — کلاینتِ API ِ «استودیوی طراحی» (بک‌اند apps/design_studio).
- `design.css` — سبکِ استودیوی طراحی.
- `fields.ts` — تعریفِ فیلدهای فرمِ هر نوعِ صفحهٔ کاتالوگ و هر نوعِ اسلاید (هر نوعِ بک‌اند اینجا فرم دارد).
- `hooks.ts` — هوک‌های سندِ طراحی: `useDocEditor` (ذخیره با rev و تازه‌سازی روی ۴۰۹)، `usePreview`، `useOverview`، `useDebounced`.
- `labels.ts` — برچسب‌های فارسیِ نوعِ گره‌ها و مسیرِ سایت‌ساز.
- `parts.tsx` — اجزای مشترکِ استودیوی طراحی: فیلدِ رنگ، Field، بومِ صفحه (`PageCanvas`) و تامنیل.
- `routes.tsx` — مسیرهای `/stores/:id/design/…` (هر صفحه پشتِ کلیدِ registry).

### `frontend/src/features/growth/`

- `GrowthLayout.tsx` — قابِ «جذب مشتری» (فقط کارکنان): عنوان و زبانه‌ها؛ سرور هر درخواست را دوباره بررسی می‌کند.
- `MetaContext.tsx` — Context ِ متادیتای موتورِ رشد (`GET /growth/meta/`: وضعیت‌ها، نوع‌ها، کشورها، سقفِ CSV) و هوکِ `useMeta`.
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `api.ts` — کمکی‌های نازکِ روی کلاینتِ axios برای موتورِ رشد: تابعِ `g(...)`، دانلود، مدیریتِ خطای فیلدی.
- `format.ts` — قالب‌بندیِ تاریخِ جلالی، «چند وقت پیش»، عدد و حجم برای صفحه‌های رشد.
- `index.tsx` — مسیرهای `/growth/…` (هر صفحه پشتِ `PageGate` با کلیدِ registry).
- `types.ts` — نوع‌های API ِ موتورِ رشد (بازتابِ serializer های backend/apps/growth_engine).

### `frontend/src/features/growth/components/`

- `Modal.tsx` — پنجرهٔ گفت‌وگوی عمومی (`Modal`) و `ConfirmDialog` با Esc، قفلِ اسکرول و مدیریتِ فوکوس.
- `Pagination.tsx` — صفحه‌بندی «۱ تا ۲۵ از ۱٬۲۴۰» با قبلی/بعدی.
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `bits.tsx` — اجزای کوچکِ مشترکِ رشد: نشانِ وضعیت، نشانِ کار، چیپِ برچسب، `LoadState`، `Kbd`.

### `frontend/src/features/growth/components/dashboard/`

- `Bars.tsx` — میله‌های افقیِ داشبورد (`HBars`) متناسب با بزرگ‌ترین مقدار.
- `ExtraBlocks.tsx` — بلوک‌های افزودهٔ داشبورد که ماژول‌های دیگر (`dashboard.extra.<name>`) می‌دهند.

### `frontend/src/features/growth/components/discovery/`

- `AutoDiscovery.tsx` — «کشفِ خودکار»: یافتنِ کسب‌وکار از منبعِ آزاد (OpenStreetMap) یا فراهم‌کنندهٔ دارای کلید.
- `CsvMappingStep.tsx` — گامِ ۲ ویزاردِ CSV: نگاشتِ ستون‌ها به فیلدها، پیش‌فرض‌ها و اجرای آزمایشیِ تک‌تکِ ردیف‌ها.
- `CsvUploadStep.tsx` — گامِ ۱ ویزاردِ CSV: انتخاب/رها کردنِ فایل (سرور اندازه، نوع و کدگذاری را وارسی می‌کند).
- `CsvWizard.tsx` — ویزاردِ چهارگامهٔ ورودِ CSV؛ گامِ ۴ پیشرفتِ زندهٔ کار و گزارش.
- `DuplicateDialog.tsx` — پنجرهٔ «این کسب‌وکار از قبل هست»: نمایشِ لیدِ موجود، آنچه ادغام عوض می‌کند و ادغام/رد.
- `JobPanel.tsx` — پنلِ یک ورودِ CSV: پیشرفتِ زنده (هر ۱٫۵ ثانیه)، لغو/ازسرگیری و گزارشِ ردیف‌به‌ردیف.
- `JobReport.tsx` — گزارشِ ردیف‌به‌ردیفِ پایانِ یک ورودِ CSV.
- `ManualForm.tsx` — فرمِ ورودِ دستی (چهار زبانه با فیلدهای لازمِ متفاوت).
- `MergePreviewTable.tsx` — جدولِ پیش‌نمایشِ ادغام فیلد‌به‌فیلد؛ بدونِ تیکِ «جایگزین شود» چیزی بازنویسی نمی‌شود.
- `ProviderDialog.tsx` — تنظیماتِ یک فراهم‌کنندهٔ کشف: روشن/خاموش، تنظیمات و کلیدهای API (کلید هرگز نشان داده نمی‌شود).
- `RecentJobs.tsx` — «ورودی‌های اخیر»: همهٔ ورودی‌های CSV و کشفِ خودکار؛ هر کدام قابلِ بازکردن.
- `ResolveDialogs.tsx` — پنجره‌های حلِ تکراری: ادغامِ یک ردیف (`RowMergeDialog`) و ادغامِ دسته‌ای (`BulkMergeDialog`).

### `frontend/src/features/growth/components/extraction/`

- `ExtractionProgress.tsx` — پیشرفتِ زندهٔ یک کارِ استخراجِ مشخصاتِ تماس (هر ۲ ثانیه).
- `ExtractionTab.tsx` — زبانهٔ «استخراج» لید: اجرای استخراج‌گر روی سایتِ خودِ لید و نمایشِ یافته‌ها با مدرک و اطمینان.
- `api.ts` — صف‌کردنِ کارِ استخراج برای چند لید و برچسب‌های فارسیِ دلیل‌ها/فیلدها.

### `frontend/src/features/growth/components/leads/`

- `BulkBar.tsx` — نوارِ عملیاتِ گروهی روی لیدهای انتخاب‌شده (گزارشِ واقعیِ هر عمل؛ حذف ابتدا تأیید می‌گیرد).
- `ContactsTab.tsx` — زبانهٔ «راه‌های تماس» لید: گروه‌بندی بر اساس نوع، افزودن/ویرایش/حذف.
- `DncDialog.tsx` — قرار دادنِ لید در فهرستِ «تماس نگیر»؛ همهٔ شناسه‌های لید مسدود می‌شود.
- `FormField.tsx` — فیلدِ فرمِ دارای برچسب، راهنما و خطای فیلد؛ `groupErrors`.
- `HistoryTab.tsx` — زبانهٔ «تاریخچهٔ» لید: رویدادها با مقدارِ قدیم⇒جدید و نتیجهٔ صف.
- `InfoTab.tsx` — زبانهٔ «اطلاعات» لید: ویرایشِ فیلدها با منشأ؛ فقط تغییرها ذخیره می‌شود.
- `LeadFiltersPanel.tsx` — پنلِ همهٔ فیلترهای فهرستِ لید؛ هر تغییر مستقیم به نشانیِ صفحه می‌رود.
- `LeadHeader.tsx` — کارتِ بالای صفحهٔ لید: نام، وضعیت، برچسب‌ها، بایگانی/تماس نگیر/حذف.
- `LeadTable.tsx` — جدولِ لیدها (≥۶۴۰px) و فهرستِ کارتیِ موبایل؛ انتخاب با صفحه است.
- `NotesTab.tsx` — زبانهٔ «یادداشت‌ها»ی لید (افزودن/ویرایش/حذف با ثبت در تاریخچه).
- `OwningLeadDialog.tsx` — پنجره‌ای برای زمانی که ویرایش، وبسایت/اینستاگرام/تلفن/ایمیلِ لیدِ دیگری را می‌گیرد (۴۰۹).
- `SummaryCards.tsx` — ستونِ کناریِ صفحهٔ لید: تاریخ‌ها، منشأ و همهٔ «منبع»ها.
- `TagEditor.tsx` — ویرایشِ برچسب‌های لید به‌صورت چیپ.
- `ToggleChip.tsx` — قرصِ روشن/خاموش برای چیپ‌های فیلتر.
- `hooks.ts` — `useDebounced` (مقدار پس از توقفِ تغییر) و `splitList`.
- `provenance.ts` — تجزیهٔ منشأ (`manual`/`csv:…`/`extract:…`) به متنِ قابل‌نمایش.
- `queryState.ts` — فیلترهای فهرستِ لید در query string (قابل‌لینک، رفرش و بازگشت): `readFilters`/`toParams`.

### `frontend/src/features/growth/components/outreach/`

- `AiWriterPanel.tsx` — نویسندهٔ هوشمندِ یک قلمِ پیام: درخواستِ نسخه، مدرک و هشدار، مقایسه با متنِ فعلی، تأیید.
- `ChannelBits.tsx` — اجزای کانال: چیپِ کانال، سنجِ پیامک، گیرنده، برنامهٔ کانال و اقدام‌های دستی.
- `DryRun.tsx` — اجرای آزمایشی: دقیقاً چه چیزی به فرم POST می‌شود (نام، مقدار، منبعِ مقدار).
- `ItemsPanel.tsx` — اقلامِ یک کمپین: فیلترِ وضعیت، جست‌وجو، انتخاب، تأیید/لغو/حذفِ دسته‌ای و بازبینی.
- `LeadPicker.tsx` — جست‌وجو و انتخابِ یک یا چند لید (`GET /growth/leads/?q=`).
- `ManualQueue.tsx` — صفِ کارِ دستی: یک لید در هر نوبت، پیامِ بزرگ و میانبرِ کلیدی با کدِ فیزیکیِ کلید.
- `NewCampaignDialog.tsx` — پنجرهٔ «کمپینِ تازه»: نام، قالب، حالت و لیدها؛ ابتدا کمپین ساخته و سپس اقلام اضافه می‌شود.
- `ReviewDialog.tsx` — پنجرهٔ بازبینیِ یک قلم: پیامِ دقیق + اجرای آزمایشی.
- `TemplateEditor.tsx` — ساخت/ویرایشِ قالبِ پیام با دکمه‌های جاینگهدار و پیش‌نمایشِ زنده.
- `shared.tsx` — اجزای مشترکِ پیام‌رسانی: نشانِ وضعیتِ قلم/کمپین/حالت، `Ltr`، `Flash`.

### `frontend/src/features/growth/finder/`

- `FinderLayout.tsx` — قابِ «مشتری‌یاب» و Context ِ `useFinder` (انواعِ کسب‌وکار، پیش‌تنظیم‌ها، منبع‌ها، مراحل، وضعیتِ نود).
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `index.tsx` — مسیرهای `/growth/finder/…` (هر صفحه کلیدِ ادمینیِ خودش را دارد).
- `types.ts` — نوع‌های API ِ مشتری‌یاب (`/api/v1/growth/finder/…`).

### `frontend/src/features/growth/finder/components/`

- `LeadPanel.tsx` — پنجرهٔ همهٔ دربارهٔ یک کسب‌وکارِ یافت‌شده: امتیاز و دلیل، راه‌های تماس، نقشه، مرحله، پیگیری و یادداشت.
- `MissionForm.tsx` — فرمِ ساخت/ویرایشِ مأموریت: چه کسی را، از کجا، با چه اندازهٔ خزش، هر چند وقت و چه بگوییم.
- `ResultMap.tsx` — نقشهٔ کوچکِ بدونِ کتابخانه (کاشی‌های OpenStreetMap با ریاضیِ Web Mercator) با نشانگرِ رنگیِ امتیاز.
- `RunPanel.tsx` — یک اجرا به‌صورت زنده: شش مرحله، پیشرفت، یافته‌ها، دفتر و کنترل‌ها (مکث/ازسرگیری/لغو).
- `bits.tsx` — اجزای مشترکِ مشتری‌یاب: برچسبِ سطح، نشانِ امتیاز، فهرستِ دلیل‌ها، نوارِ پیشرفت.

### `frontend/src/features/growth/finder/pages/`

- `DraftsPage.tsx` — «پیش‌نویسِ پیام‌ها»: متن‌های ساخته‌شده به لحنِ برند به‌ازای هر کسب‌وکار/کانال؛ تأیید چیزی نمی‌فرستد.
- `MissionsPage.tsx` — «مأموریت‌ها»: پیش‌تنظیم‌های یک‌کلیکی، ساختِ دستی، اجرا و پایش.
- `PipelinePage.tsx` — «پایپ‌لاینِ فروش»: شش ستون با کشیدنِ کارت و یادآورهای پیگیری.
- `ResultsPage.tsx` — «نتیجه‌ها و نقشه»: فهرست و نقشه، فیلتر، برچسب، یادداشت و خروجی CSV.

### `frontend/src/features/growth/outreach/`

- `api.ts` — کمکی‌های صفحه‌های پیام‌رسانی (`O`، `asList`، `fieldErrorsOf`، `useSettings`).
- `labels.ts` — واژگان و رنگِ فارسیِ هر وضعیت/دلیلِ API ِ پیام‌رسانی.
- `types.ts` — نوع‌های API ِ انطباق + پیام‌رسانی طبقِ docs/growth-engine/DESIGN-EXT.md.

### `frontend/src/features/growth/pages/`

- `CampaignPage.tsx` — صفحهٔ یک کمپین: عنوان و اقدام‌ها، موانعِ ارسال، شمارنده‌های زنده، کارِ در حال اجرا، اقلام و صفِ دستی.
- `ChannelsPage.tsx` — «کانال‌ها»: کدام راه‌ها روشن‌اند، ترتیبِ تلاش، سقفِ روزانه و فاصله، قالبِ پیش‌فرض.
- `DashboardPage.tsx` — «داشبوردِ جذب مشتری»: همهٔ عددها شمارشِ دیتابیس‌اند (`GET /growth/dashboard/`).
- `DiscoveryPage.tsx` — «کشفِ مشتری»: ورودِ دستیِ کسب‌وکار (وبسایت، اینستاگرام، نام، فرمِ کامل یا CSV) و کشفِ خودکار.
- `KnowledgePage.tsx` — «دانشِ محصول»: آنچه NM واقعاً ارائه می‌دهد، به زبانِ تیم (متن‌های پیش‌فرض از خودِ محصول).
- `LeadDetailPage.tsx` — «جزئیاتِ لید»: سربرگ + پنج زبانه + ستونِ کناری؛ زبانه در نشانی (`?tab=`).
- `LeadsPage.tsx` — «دیتابیسِ لیدها»: جست‌وجو، فیلتر، مرتب‌سازی، صفحه‌بندی و عملیاتِ گروهی (همه در نشانی).
- `OutreachPage.tsx` — «پیام‌رسانی»: فهرستِ کمپین‌ها؛ `?new=1&lead_ids=` پنجرهٔ کمپینِ تازه را باز می‌کند.
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `SettingsPage.tsx` — تنظیماتِ موتورِ رشد/پیام‌رسانی (سقف‌ها، آمادگی، انطباق).
- `SuppressionPage.tsx` — «تماس نگیر»: شناسه‌هایی که هرگز نباید پیام بگیرند؛ افزودن همهٔ لیدهای مرتبط را هم مسدود می‌کند.
- `TemplatesPage.tsx` — «قالب‌های پیام» برای هر کانال (بی‌نیاز از هوش مصنوعی؛ نویسندهٔ هوشمند اختیاری است).

### `frontend/src/features/identity/`

- `README-fa.md` — راهنمای توسعه‌دهندهٔ رابطِ «هویتِ کانال».
- `ChannelIdentityPage.tsx` — صفحهٔ «هویتِ کانال»: زبانه‌های هویت، ویزارد، امتیازِ هم‌خوانی، الگوریتم و تاریخچه؛ ذخیرهٔ نسخه‌دار با یادداشت.
- `IdentityEditor.tsx` — فرمِ ویرایشِ هویت (هدف، حوزه، مخاطب، ستون‌ها، سبک و کپشن، لحن، ریتم، هرگز نکن).
- `IdentityPanels.tsx` — ویزارد، امتیازِ هم‌خوانی و سنجشِ متن (`ReportView`)، پنلِ الگوریتمِ منبع‌دار، تاریخچه با بازگشت.
- `api.ts` — کلاینتِ API هویتِ کانال و نوع‌ها.
- `identity.css` — چیدمانِ صفحه (رنگ‌ها از توکن‌های index.css).

### `frontend/src/features/inbox/`

- `BotPage.tsx` — تنظیماتِ ربات/پاسخ‌گوی خودکارِ صندوق پیام.
- `BroadcastsPage.tsx` — «ارسالِ گروهی» از صندوق پیام: ساخت و پایشِ پیام‌های همگانی.
- `ChannelsPage.tsx` — کانال‌های صندوق پیام (اتصالِ تلگرام/اینستاگرام/… و وضعیتِ هر کدام).
- `Composer.tsx` — جعبهٔ نوشتنِ پاسخ با پیشنهادِ میانبر (`/سلام`) و منشن (`@`).
- `CrmPage.tsx` — «مشتریان» صندوق: فهرست و پروفایلِ مشتریِ یکپارچه از همهٔ کانال‌ها.
- `CustomerPane.tsx` — پنلِ راستِ گفتگو: همهٔ آنچه دربارهٔ این مشتری از همهٔ کانال‌ها می‌دانیم.
- `DeveloperPage.tsx` — مستنداتِ توسعه‌دهندگان (API/وب‌هوک) با نمایشگرِ کوچکِ Markdown بدونِ وابستگیِ تازه.
- `FollowUpsPage.tsx` — «پیگیری‌ها»: یادآورهای گفتگوهای نیازمندِ پیگیری.
- `InboxLayout.tsx` — قابِ «صندوق پیام» برای همهٔ کانال‌ها و هوکِ `useInbox`؛ «حضور» را هر ۶۰ ثانیه به سرور می‌فرستد.
- `InboxPage.tsx` — صندوقِ یکپارچه: فهرستِ گفتگوها (نمایشِ بیشتر) و گفتگوی انتخاب‌شده.
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `TeamPage.tsx` — تیمِ پاسخ‌گوی صندوق: اعضا و تقسیمِ گفتگو.
- `ThreadPane.tsx` — پنجرهٔ یک گفتگو: پیام‌ها، ارسالِ پاسخ، تلاشِ دوباره (`/inbox/{id}/retry/`).
- `api.ts` — کلاینتِ API ِ صندوق پیام (همه زیرِ `/stores/:id/inbox/`): `ib`، get/post/patch/put و انواع.
- `format.ts` — قالب‌بندیِ مدت و زمانِ فارسی («۵ دقیقه»، «۲ ساعت و ۱۰ دقیقه»، پیش).
- `inbox.css` — سبکِ صندوق پیام.

### `frontend/src/features/looks/`

- `LookPicker.tsx` — انتخابگرِ «سبک تصویر» (۱۱۶ سبکِ هنری و ۲۴ تمِ رنگی) برای تبلیغ بدونِ نوشتنِ پرامپتِ انگلیسی.
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `api.ts` — کلاینتِ API ِ «سبک تصویر» (بک‌اند apps/looks).
- `lookSearch.ts` — جست‌وجوی سبک‌ها در مرورگر با همان قاعدهٔ سرور (fold/matches).
- `looks.css` — سبکِ انتخابگرِ سبک.

### `frontend/src/features/marketing/`

- `ItemTone.tsx` — لحنِ صدا و هشدارِ هویتِ کانال برای یک کارِ برنامه: تغییرِ لحن با نمونهٔ شنیداری، اصلاحِ یک‌کلیکی و «عمدی است».
- `BugReportButton.tsx` — دکمهٔ «گزارشِ ایراد» کنارِ قرصِ نسخه: بخش، توضیح و تصویر را به `/bug-reports/` می‌فرستد.
- `MarketingPlanPage.tsx` — صفحهٔ «برنامهٔ بازاریابی»: وضعیتِ هر قلم، تصمیم‌ها و اجرا (`/stores/{id}/marketing-plan/`). (۱۲/۱۳) کارت‌های «در حالِ ساخت»/«هنوز ساخته نشده» (جمعِ کارت‌ها = کل) و پیامِ عقب‌نشینیِ کهنه بی‌تناقض با «سرورِ پردازش روشن است».
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `TestGuidePage.tsx` — راهنمای آزمونِ بخش‌ها برای مالک.
- `api.ts` — کلاینتِ API ِ برنامهٔ بازاریابی و رویدادِ بازکردنِ پنجرهٔ گزارشِ ایراد.
- `marketing.css` — سبکِ صفحه‌های بازاریابی.

### `frontend/src/features/marketing/ab/`

- `AbTestsPage.tsx` — صفحهٔ «آزمایش A/B» (فقط کارکنان): فهرست، ساخت/ویرایش (صفحه، المان، نسخه‌ها با وزن، رویدادِ هدف)، شروع/توقف و نتیجه با جملهٔ «هنوز کافی نیست / برنده».
- `README-fa.md` — راهنمای فارسیِ این پوشه: صفحهٔ آزمایش A/B، فایل‌ها و جاهایی که برای تغییر باید دید.
- `api.ts` — کلاینتِ API ِ آزمایش A/B پنل (`/api/v1/insight/ab/…`): ساخت، ویرایش، حذف، شروع/توقف و گزارش.
- `model.ts` — منطقِ خالصِ صفحهٔ A/B (بدونِ React و شبکه): نوع‌ها، پیش‌نویسِ فرم، تبدیلِ فرم به بدنهٔ API، اعتبارسنجیِ فارسی، درصد و بهبود.

### `frontend/src/features/mobile/`

- `AppReleaseCard.tsx` — کارتِ «برنامهٔ گوشی» در «دستگاه‌های موبایل»: نشانیِ دانلود و QR، نسخهٔ روی سایت، گذاشتنِ نسخهٔ تازه و تاریخچه.
- `MobilePage.tsx` — پنلِ «دستگاه‌های موبایل» (NM-Mobile اندروید): جفت‌شدن، صفِ پیامک و لغو، تماس‌ها و رضایت.
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.

### `frontend/src/features/panel/`

- `FlagsContext.tsx` — پرچم‌های پنل (`GET /panel/flags/`): کدام دسته/صفحه/قابلیت برای کاربر روشن است؛ `FlagsProvider`، `useFlags`، `useFeature`، `Feature`، `PageGate`.
- `NotFoundCard.tsx` — کارتِ «صفحه پیدا نشد» (بدونِ هوکِ احراز هویت و قاب، برای آزمونِ ساده).
- `NotFoundPage.tsx` — مسیرِ «پیدا نشد» و `LegacyRedirect` برای آدرس‌های قدیمیِ پنل.
- `PageTitle.tsx` — عنوانِ تبِ مرورگر را از `titleFor` می‌گذارد.
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `notFound.ts` — پیشنهادِ «شاید این صفحه‌ها را می‌خواستید» با فاصلهٔ ویرایشی (`suggestPages`).
- `registry.ts` — فهرستِ منوی پنل — تنها منبعِ حقیقتِ دسته‌ها و صفحه‌ها (کلیدها با backend/apps/panel/registry.py یکی است).
- `tabTitle.ts` — ساختنِ عنوانِ تبِ مرورگر از registry.ts.

### `frontend/src/features/products/`

- `ProductDetailsPage.tsx` — صفحهٔ مشخصات، عکس‌ها و ویژگی‌های محصول (آنچه کاربر خودش وارد می‌کند).
- `ProductLayout.tsx` — قابِ صفحهٔ محصول با زبانه‌ها و هوکِ `useProduct`.
- `pricing.ts` — متنِ قیمت و موجودیِ محصول برای کارت و قاب: قیمتِ صفر + یادداشتِ «استعلام» ⇒ «استعلام قیمت» و «موجودی: استعلام»/«پیش‌سفارش» (نه «۰ تومان» و «ناموجود»).
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `tabs.tsx` — زبانه‌های محصول (هوش، بازار، تصاویر، کپشن، ویدیو، پیشرفته) که پنل‌های موجود را رندر می‌کنند.

### `frontend/src/features/shoot/`

- `CaptureFlow.tsx` — جریانِ عکاسی/فیلم‌برداری با راهنما: دستور ⇐ دوربین ⇐ آپلودِ تکه‌تکه ⇐ وارسی ⇐ بعدی/دوباره.
- `GuidedShootPage.tsx` — «فیلم‌برداریِ هدایت‌شده»: محصول ⇐ تحلیل ⇐ برنامه ⇐ عکاسی ⇐ تدوینِ خودکار ⇐ ویدیو و پوستر.
- `LiveCamera.tsx` — «دوربینِ زنده» تمام‌صفحه با کادر، فلش، شمارشِ معکوس و جمله‌های راهنما (فقط https/localhost).
- `OutputsPanel.tsx` — تدوینِ خودکار و خروجی‌ها: ویدیوی تبلیغاتی (۹:۱۶، ۱:۱) و پوستر.
- `PlanEditor.tsx` — ویرایشِ برنامهٔ تحلیل‌شده؛ سرور هر تغییر را دوباره اعتبارسنجی می‌کند.
- `Portal.tsx` — رندرِ لایه‌های تمام‌صفحه مستقیم زیرِ body (دور از قابِ دارای انیمیشن).
- `ProductCameraButton.tsx` — دکمهٔ «عکس‌برداری با دوربین» در تعریفِ محصول.
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `ShotGuide.tsx` — نقشهٔ مرجعِ هر زاویه (`ShotDiagram`) و فلش‌های روی دوربینِ زنده (`LiveOverlay`).
- `api.ts` — کلاینتِ API ِ فیلم‌برداریِ هدایت‌شده (بک‌اند apps/shoot): جلسه‌ها، زاویه‌ها، آپلود، خروجی‌ها.
- `voice.ts` — صدای راهنمای دوربین: فایلِ سایت، یا گفتارِ مرورگر، یا فقط لرزش (`useCueVoice`).

### `frontend/src/features/stores/`

- `ApiKeysPage.tsx` — کلیدهای API ِ فروشگاه و مصرف (`/stores/{id}/api-keys/`) با نمونهٔ cURL قابل‌کپی.
- `CompetitorsPage.tsx` — رقبا و قیمت‌ها: ورودِ دستی یا «یافتنِ خودکارِ رقبا».
- `ConnectionsPage.tsx` — اتصالِ شبکه‌های اجتماعی (توکن نوین‌هاب، حساب‌ها، لینک‌ها) `/stores/{id}/connections/`.
- `DashboardPage.tsx` — داشبوردِ فروشگاه‌ها: فهرست/ساختِ فروشگاه و اشتراک.
- `InboxPage.tsx` — صندوقِ پیامِ قدیمیِ فروشگاه (قبل از صندوقِ یکپارچه) با تلاشِ دوباره برای پیام‌های بی‌پاسخ.
- `InstagramTrends.tsx` — روندهای اینستاگرام: اسکن، موضوع‌ها و ذخیره در بانکِ ایده.
- `OpportunitiesPage.tsx` — «چه کاری بکنم که بیشتر بفروشم؟» و اعدادِ پشتِ هر پاسخ (`/stores/{id}/opportunities/`, `/profit/`).
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `SiteImportCard.tsx` — کارتِ «ساخت فروشگاه از روی سایت» در داشبورد: نشانیِ سایت ⇒ پیشرفتِ ورود (`/site-import/`) ⇒ شمارنده‌ها و «چه نبود».
- `StoreAgentPage.tsx` — صفحهٔ قوانینِ ایجنتِ فروش (لحن، همیشه بگو، هرگز نگو، اجازهٔ تخفیف).
- `BrandToneCard.tsx` — کارتِ «لحنِ پیش‌فرضِ صدا» در پروفایلِ برند: انتخاب، شنیدنِ نمونه و ذخیرهٔ لحنِ پیش‌فرضِ فروشگاه (`GET/PATCH /stores/{id}/voice/`، `POST …/voice/preview/`).
- `StoreBrandPage.tsx` — پروفایلِ برند: لحن، قوانین و اطلاعاتِ پرداخت (`PATCH /stores/{id}/profile/`) + کارتِ لحنِ پیش‌فرضِ صدا (`BrandToneCard`).
- `StoreDataPage.tsx` — سیاستِ داده و وضعیتِ موتورهای هوش مصنوعی.
- `StoreLayout.tsx` — قابِ صفحهٔ فروشگاه با زبانه‌ها و Context ِ `useStore`.
- `StoreProductsPage.tsx` — محصولاتِ فروشگاه و افزودنِ محصول.
- `StoreTeamPage.tsx` — اعضای فروشگاه و دعوت (شش نقش).
- `StoreVoiceClonePage.tsx` — کلونِ صدا: رضایت ⇐ خواندنِ جمله‌ها (ضبط/فایل) ⇐ ساختِ صدای فروشگاه.
- `StoreVoicePage.tsx` — صدا و گوینده: انتخابِ گوینده و موتورها برای فروشگاه (`/stores/{id}/voice/`).
- `TrendsPage.tsx` — روندها: وضعیتِ آخرین پرکردن، منطقه‌ها و گروه‌های روند (`/stores/{id}/trends/`).
- `VoiceTabs.tsx` — زبانه‌های «صدا و گوینده»: گوینده و کلونِ صدا.

### `frontend/src/features/tools/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.

### `frontend/src/features/tools/compute/`

- `AutoModelsCard.tsx` — کارتِ «دانلودِ خودکارِ مدل‌ها»: مدل‌های موردنیازِ قابلیت‌های روشنِ پنل خودشان روی سرورِ پردازش می‌آیند (`/compute/models/auto/`).
- `CapabilityPills.tsx` — قرص‌های توانایی‌های هر سرورِ پردازش در ردیفِ «سرورها» (فقط برچسبِ فارسیِ مجاز).
- `ComputeTabs.tsx` — نوارِ زبانه‌های «سرورهای پردازش» (سرورها، برنامهٔ زمانی، صف، آزمون، گزارش، مدل‌ها) و `ComputeFrame` که App.tsx دورِ هر صفحهٔ این بخش می‌گذارد.
- `faDigits.ts` — رقم‌های فارسی در متنِ دیده‌شده (۱۴۰۵/۰۹/۱۶)؛ همتای `backend/apps/compute/digits.py`.
- `compute-tabs.css` — سبکِ نوارِ زبانه‌ها (فقط توکن‌های پنل).
- `DownloadSchedule.tsx` — کارتِ «زمان‌بندیِ دانلود»: تنظیمِ کلیِ زمانِ دانلودِ مدل‌ها (`/compute/settings/`).
- `DownloadWhen.tsx` — انتخابگرِ «زمانِ دانلود» (طبقِ تنظیمِ کلی/الان/زمان‌بندی) کنارِ هر دکمهٔ دانلود و هوکِ `useDownloadSettings`.
- `ModelsPage.tsx` — صفحهٔ «دانلودِ مدل‌ها»: یک جا برای همهٔ مدل‌های هوش مصنوعیِ سرورِ پردازش، و کارتِ ورودیِ آن (`ModelsEntryCard`).
- `NodeCommands.tsx` — «دستورها»ی یک سرورِ پردازش: به‌روزرسانی، راه‌اندازیِ دوباره، ساختِ ویرایشگرها، وضعیت و لاگ (`/compute/nodes/{id}/commands/`).
- `NodeModelsCard.tsx` — «مدل‌های سرورِ پردازش»: بسته‌های دانلودیِ ComfyUI/Hugging Face (تصویر، ویدیو، صدا، …) با دکمهٔ دانلود.
- `OllamaModelsCard.tsx` — «مدل‌های متن و بینایی (Ollama)»: دانلود/لغوِ مدل‌ها (`/ai/models/pull/`).
- `OpsStatus.tsx` — دو کارتِ «عملیاتِ سرور» (فقط کارکنان): آخرین بکاپ (`BackupLine`) و آزمون‌های شبانه (`SiteTestsCard`).
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `capabilities.css` — سبکِ قرص‌های توانایی.
- `capabilities.ts` — منطقِ خالصِ نمایشِ توانایی‌های سرورِ پردازش (بدونِ React): برچسب‌ها و ردیف‌های فنی.
- `index.tsx` — صفحهٔ «سرورهای پردازش» (GPU بی‌IP ثابت): فهرست و وضعیتِ نودها، ثبتِ سرورِ تازه، تنظیمات، دستورها و مدل‌ها.
- `nodeModels.ts` — منطقِ خالصِ صفحهٔ «دانلودِ مدل‌ها» و کارتِ مدل‌های سرور: وضعیتِ بسته، مجوز، جاشدنِ VRAM.
- `ops-status.css` — سبکِ کارت‌های عملیاتِ سرور.
- `opsModel.ts` — منطقِ خالصِ نمایشِ «بکاپِ شبانه» و «آزمون‌های شبانهٔ سایت».
- `schedule.ts` — منطقِ خالصِ «زمان‌بندیِ دانلود» (بازه‌ها به وقتِ تهران).
- `useModelsListing.ts` — هوکِ `GET /compute/models/`: بسته‌های هر سرور + مدل‌های Ollama + تنظیمِ دانلودِ خودکار در یک درخواست.

### `frontend/src/features/tools/compute/queue/`

- `DeviceInfo.tsx` — «روی چه دستگاهی اجرا شد؟» (GPU/CPU و علتِ آن) برای کارهای پردازشی.
- `JobOutputs.tsx` — خروجیِ یک کارِ پردازشی در جزئیاتِ آن.
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `StoreJobs.tsx` — پنلِ «کارهای فروشگاه‌ها که ناموفق یا لغو شدند» با تلاشِ دوباره (`/compute/store-jobs/`).
- `index.tsx` — صفحهٔ «صفِ پردازش»: کارهای منتظرِ نود، فیلترها، لغو/تلاشِ دوباره (`/compute/queue/`).
- `model.ts` — منطقِ خالصِ صفحهٔ صفِ پردازش و نشانِ بالای صفحه (گروه‌بندی، علتِ انتظار، متن‌ها).
- `queue.css` — سبکِ صفحهٔ صفِ پردازش.

### `frontend/src/features/tools/compute/report/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `index.tsx` — «گزارشِ سرورهای پردازش» (فقط کارکنان): یک درخواست کلِ صفحه را می‌سازد (`/compute/report/`).
- `model.ts` — منطقِ خالصِ گزارشِ سرورهای پردازش: آمارِ کار، روشن‌بودن، نشست‌ها.
- `parts.tsx` — اجزای نمودار/جدولِ گزارش: `CopyButton`، `TimelineBar`، `LineChart`، `StatTable`.
- `report.css` — سبکِ گزارشِ سرورهای پردازش.

### `frontend/src/features/tools/compute/selftest/`

- `OwnerSteps.tsx` — «کارهایی که فقط خودِ شما می‌توانید بکنید»: چک‌لیستِ مالک برای سرورِ پردازش (`/compute/owner-steps/`).
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `index.tsx` — صفحهٔ «آزمونِ خودکارِ سرورِ پردازش» (فقط کارکنان): اجرا و نتیجهٔ آزمون‌ها (`/compute/selftests/`).
- `model.ts` — نوع‌ها و واژه‌های فارسیِ صفحهٔ آزمونِ خودکار.
- `selftest.css` — سبکِ صفحهٔ آزمونِ خودکار.

### `frontend/src/features/tools/compute/rules/`

- `Progress.tsx` — بخشِ «پیشرفتِ روشن‌شدنِ سرورِ پردازش» (چک‌لیست، به‌روزرسانی ⇒ نصب ⇒ آزمون ⇒ کارهای منتظر)؛ قبلاً صفحهٔ جدای «امشب» بود. (۱۴۰۵/۰۹/۱۶: `NodePicker` — کارتِ هر سرورِ پردازشِ فعال با روشن/خاموش، آخرین ارتباط و نسخه؛ انتخابِ سرورِ نمایش؛ رقمِ فارسی.)
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `RuleCard.tsx` — کارتِ قاعدهٔ یک دستهٔ کار: «الان چه می‌شود و کِی»، فرم، پیش‌نمایشِ زنده، «الان اجرا کن»، «برگرداندن به پیش‌فرض».
- `index.tsx` — صفحهٔ «برنامهٔ زمانیِ پردازش» (زبانهٔ سرورهای پردازش؛ فقط کارکنان؛ /tools/compute/schedule).
- `model.ts` — منطقِ خالصِ برنامهٔ زمانی: نوع‌های API، فرم، اعتبارسنجی، بدنهٔ درخواست و برچسب‌های فارسی (آزمون: tests/compute-rules.test.ts). (برچسب‌های «منبعِ قاعده» ساده و فارسی شد.)
- `progress.css` — سبکِ بخشِ پیشرفت.
- `rules.css` — سبکِ صفحهٔ برنامهٔ زمانی.

### `frontend/src/features/tools/domain/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `index.tsx` — صفحهٔ «دامنه و SSL» (فقط خواندنی، فقط کارکنان): وضعیتِ فعلی، بررسیِ DNS و گام‌های راه‌اندازی (`/panel/domain/`).
- `model.ts` — نوع‌ها و کمکی‌های خالصِ صفحهٔ دامنه (گواهی، وضعیت، گزارشِ DNS).
- `parts.tsx` — اجزای صفحهٔ دامنه: دکمهٔ رونوشت، خطِ فرمان، کارتِ وضعیت، نتیجهٔ بررسی و گام‌ها.

### `frontend/src/features/tools/egress/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `egress.css` — سبکِ صفحهٔ پراکسی.
- `index.tsx` — صفحهٔ «پراکسی و VPN» (فقط کارکنان): پراکسیِ خروجیِ هر سرویس، آزمون و وضعیتِ سلامت (`/egress/…`).
- `model.ts` — شکلِ پاسخ‌های `/api/v1/egress/` و چند تابعِ کوچکِ نمایش.

### `frontend/src/features/tools/img2code/`

- `ImageToCodePage.tsx` — صفحهٔ «تصویر به کد»: اسکرین‌شات ⇒ HTML/CSSِ قابل‌ویرایش و پیش‌نویسِ صفحه در سایت‌ساز.
- `NewForm.tsx` — فرمِ «تبدیلِ تازه»: اسکرین‌شات یا نشانیِ صفحه + حالتِ دقیق/واکنش‌گرا + زبان.
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `ResultView.tsx` — نمایشِ نتیجهٔ تبدیل: پیش‌نمایش، کد، امتیاز و بازبینی.
- `api.ts` — کلاینتِ API ِ «تصویر به کد» (بک‌اند apps/img2code).
- `img2code.css` — سبکِ «تصویر به کد».

### `frontend/src/features/tools/studio/`

- `AiBox.tsx` — کادرِ «با هوشِ مصنوعی عوض کن» روی صفحه/بخشِ مشترک/قالبِ ویو (یک درخواست به پیشنهاددهنده).
- `AiHomePage.tsx` — خانهٔ هوشِ مصنوعیِ هر پروژهٔ سایت‌ساز: ساختِ فرانت، دستیارِ مدل و فهرستِ پیشنهادها.
- `AiProposalPage.tsx` — صفحهٔ یک پیشنهادِ هوش مصنوعی: «قبل/بعد» همهٔ تغییرها و تأیید/ردِ دسته‌جمعی.
- `AiSettingsPage.tsx` — تنظیماتِ هوشِ مصنوعیِ سایت‌ساز: سرویس، نشانی، کلید، مدل.
- `AppDetailPage.tsx` — صفحهٔ یک اپِ جنگو در پروژه: مدل‌ها، ویوها، نشانی‌ها، کد و مشخصات.
- `BackendPage.tsx` — «بک‌اندِ گرافیکی»: اپ‌ها و مدل‌های پروژه.
- `C21stBrowser.tsx` — مرورگرِ کاتالوگِ 21st.dev (فهرستِ عمومی با رعایتِ robots) و نشانِ ایستا/تعاملی.
- `DesignPicker.tsx` — «حالتِ AI»: انتخابِ سبکِ طراحی و سنجاق‌کردنِ قطعه‌ها برای پیشنهادِ هوش مصنوعی.
- `DesignSourcesPage.tsx` — «منبع‌های طراحی»: مخزنِ ui-ux-pro-max-skill (MIT) و خطِ لولهٔ 21st.
- `ErDiagram.tsx` — نمودارِ مدل‌ها و رابطه‌ها (هر اپ یک ستون، هر مدل یک جدول).
- `FieldEditPage.tsx` — ویرایشِ یک فیلدِ مدل.
- `FieldForm.tsx` — فرمِ مشترکِ افزودن/ویرایشِ فیلد (`FieldForm`، `emptyField`، `fromField`).
- `FilesPage.tsx` — فایل‌های پروژه: کدِ واقعیِ جنگو (همان که در ZIP می‌آید).
- `FrontendPage.tsx` — فرانتِ سه‌بخشی: صفحه‌ها و بخش‌های مشترک.
- `HistoryPage.tsx` — تاریخچهٔ نسخه‌های پروژه (Git) و دیدنِ هر نسخه.
- `ImportPage.tsx` — واردکردنِ پروژهٔ جنگوی موجود (ZIP یا پوشه روی سرور).
- `ImportReportPage.tsx` — گزارشِ سازگاریِ پروژهٔ واردشده و محیطِ اجرا (وابستگی‌ها).
- `ModelEditPage.tsx` — ویرایشِ مدل: فیلدها، مشخصات، ادمین، کد و ویوها.
- `PageEditPage.tsx` — ویرایشِ یک صفحه (بدنه + CSS) یا قالبِ واردشده، با بررسیِ رفت‌وبرگشتِ ویرایشگرِ دیداری.
- `PreviewPage.tsx` — پیش‌نمایشِ زندهٔ پروژه روی پورتِ جدا.
- `ProjectCreatePage.tsx` — ساختِ پروژه: نام و نوعِ سایت؛ بقیه را ویرایشگرِ دیداری می‌پرسد.
- `ProjectDetailPage.tsx` — نمای کلیِ پروژه و اقدام‌ها (مهاجرت، ساخت، …).
- `ProjectListPage.tsx` — فهرستِ پروژه‌ها — صفحهٔ اولِ سایت‌ساز.
- `QuickEditPage.tsx` — ویرایشِ درجای متن و عکسِ قالب‌های کدی (پروژهٔ واردشده).
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `RouteEditPage.tsx` — ویرایشِ یک نشانی (route).
- `RoutesPage.tsx` — نقشهٔ کاملِ نشانی‌های سایت و افزودنِ نشانی.
- `SettingsPage.tsx` — تنظیماتِ پروژه — `settings.py` ِ گرافیکی.
- `SharedEditPage.tsx` — ویرایشِ هدر/فوتر/CSSِ مشترک.
- `ViewEditPage.tsx` — ویرایشِ ویو: رفتار، قالب، CSS، پیش‌نمایش و کد.
- `api.ts` — کمک‌تابع‌های مشترکِ صفحه‌های سایت‌ساز: نشانیِ پایه، خطا، تاریخ.
- `c21st.css` — سبکِ مرورگرِ 21st.
- `common.tsx` — تکه‌های مشترکِ صفحه‌های سایت‌ساز: `statusTone`، `Loading`، `SectionHead` و …
- `designsrc.css` — سبکِ صفحهٔ منبع‌های طراحی.
- `index.tsx` — مسیرهای سایت‌ساز زیرِ `/tools/studio/*` در قابِ پنل.
- `shell.tsx` — قابِ سایت‌ساز (`StudioShell`، `ProjectShell`) و Context ِ `useProject`.
- `types.ts` — نوع‌های API ِ استودیو/سایت‌ساز (`/api/v1/studio/…`).
- `visualEntry.tsx` — نشانیِ ورود به ویرایشگرِ دیداریِ یک صفحه (`openVisual`، `VisualCta`).

### `frontend/src/features/tools/studio/builder/`

- `Builder.tsx` — ویرایشگرِ دیداریِ سایت‌ساز: تمام‌صفحه و lazy؛ بوم، پنل‌ها، ذخیرهٔ خودکار و انتشار.
- `PublishCheck.tsx` — پنجرهٔ «پیش از انتشار»: یافته‌های متنِ نمونه/پیوندِ خالی و … قبل از انتشارِ زنده.
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `StartPage.tsx` — گامِ اولِ کاربرِ تازه‌کار: انتخابِ قالبِ شروع.
- `builder.css` — سبکِ ویرایشگرِ دیداری.
- `canvas.ts` — کنترل‌کنندهٔ بوم (iframe): محتوا همان خروجیِ رندرکنندهٔ سرور است؛ کلاسِ `CanvasCtl`.
- `designKit.tsx` — سبکِ طراحی و قطعه‌های آمادهٔ سایت‌ساز: `StylePicker`، `ComponentsPanel`.
- `doc.ts` — مدلِ سند و عملیاتِ درختیِ ویرایشگرِ دیداری (رندر فقط سمتِ سرور).
- `editSession.ts` — «ذخیرهٔ حینِ نوشتن»: تایمرها و کلاسِ `EditSession` برای ذخیرهٔ تأخیری.
- `fields.tsx` — فرم‌سازِ تنظیماتِ بلوک‌ها از روی تعریفِ سرور (catalog.py).
- `panels.tsx` — پنل‌های کناریِ ویرایشگر: کتابخانه، طرح، پوسته، منو، رسانه.
- `publishFindings.ts` — بررسیِ پیش از انتشار: متنِ نمونه، شمارهٔ ساختگی، پیوندِ خالی، تصویرِ نمونه.
- `saveSync.ts` — منطقِ خالصِ «ذخیرهٔ خودکار» (وضعیتِ ذخیره، تأخیرِ تلاشِ دوباره).
- `types.ts` — نوع‌های ویرایشگرِ دیداری (رنگ‌های پوسته، سبک، منو).

### `frontend/src/features/tools/studio/hosting/`

- `HostingPage.tsx` — صفحهٔ «انتشار روی اینترنت» در پروژه.
- `HostingPanel.tsx` — پنلِ انتشار: وضعیت، پیشرفتِ کارِ پس‌زمینه، دامنه و پیام‌ها.
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `hosting.css` — سبکِ پنلِ انتشار.

### `frontend/src/features/tools/up3d/`

- `AssetsPage.tsx` — کتابخانهٔ دارایی‌های سه‌بعدی (هر دسته یک تب).
- `DashboardPage.tsx` — داشبوردِ «ویدیوی سه‌بعدی»: معرفی، سه گامِ شروع و آماده‌باشِ سامانه.
- `DocsPage.tsx` — راهنمای UpMarket 3D و نشانی‌های API ِ `/api/v1/up3d/`.
- `JobPage.tsx` — جزئیاتِ یک کارِ رندر: مراحل، وضعیت، کارگرِ گیرنده، خروجی‌ها.
- `JobsPage.tsx` — فهرستِ کارها (هر ۴ ثانیه به‌روز می‌شود).
- `NewProjectPage.tsx` — «تبلیغِ تازه» در سه گامِ شماره‌دار (محصول، …).
- `PackGuide.tsx` — راهنمای «بستهٔ دارایی»: چیدمانِ zip، manifest و محدودیت‌ها.
- `PacksPanel.tsx` — «بسته‌های دارایی»: بارگذاری zip و وارسیِ manifest.
- `ProjectPage.tsx` — ویرایشگرِ پروژهٔ سه‌بعدی: جریانِ راهنمای پنج‌گامه.
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `Shell.tsx` — قابِ بخشِ سه‌بعدی: عنوان + زیرصفحه‌ها + شمارنده‌های زنده.
- `TokenPage.tsx` — توکنِ API ِ کاربر (برای SDK، خطِ فرمان و curl).
- `ViewerPage.tsx` — نمایشگرِ سه‌بعدیِ خروجیِ GLB یک کار (انیمیشن و دوربین‌های شات‌ها).
- `WorkersPage.tsx` — کارگرهای رندر: فهرست، افزودن، فعال/غیرفعال و فایلِ راه‌اندازی.
- `api.ts` — دسترسی به بک‌اندِ «ویدیوی سه‌بعدی» (همه زیرِ `/api/v1/up3d/`).
- `format.ts` — قالب‌بندیِ بی‌وابستگی (ارقامِ فارسی و مدت) برای آزمون‌های node؛ (insightup) `profileFa` (نامِ فارسیِ کیفیت) و `logFa`/`logLineFa` (گزارش و پیامِ کار به فارسی با رقمِ فارسی، فقط نمایش)؛ (insightup-fix) `resFa` (۷۲۰p/۴K ⇐ «… پیکسل»)، `versionFa` (نسخهٔ عامل/Blender با رقمِ فارسی) و `canRunOnCpu` (شرطِ یگانهٔ دکمهٔ «اجرا روی CPU» و راهنمای داشبورد).
- `index.tsx` — مسیرهای «ویدیوی سه‌بعدی» زیرِ `/tools/3d/*`.
- `queueText.ts` — متنِ «در صف بگذار» وقتی کارگرِ مناسب (GPU) آنلاین نیست؛ و (nmpolish) `waitText()`: وضعیتِ یکسانِ کارِ منتظر از `waiting.status` ِ سرور.
- `shared.tsx` — قطعه‌های مشترکِ بخشِ سه‌بعدی: برچسبِ وضعیت، مراحلِ کار، خطِ کار، پیام‌ها.
- `types.ts` — شکلِ داده‌های «ویدیوی سه‌بعدی» (همان JSON ِ backend/apps/up3d).
- `up3d.css` — سبکِ بخشِ سه‌بعدی.

### `frontend/src/features/tools/up3d/editor/`

- `BottomPanels.tsx` — کارت‌های زیرِ خطِ زمان: ایرادها، ویرایش با AI، کد، نسخه‌ها.
- `Inspector.tsx` — بازرسِ قطعهٔ انتخاب‌شدهٔ خطِ زمان (حرکت، گفتار، دوربین، چهره، نگاه، نوشته).
- `LookPanel.tsx` — «نگاه و لنز»: رنگ‌نگاریِ AgX، نوردهی، عمقِ میدان و …
- `ParamInputs.tsx` — ورودی‌های یک دارایی از روی `params` ِ manifest ِ آن.
- `QualityPanel.tsx` — بخشِ «کیفیت و رندر»: پنج پروفایل و تنظیمِ دستی.
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `SceneSettings.tsx` — تنظیماتِ صحنه (محیط و نور، بازیگران، محصول‌ها، صدا) تکه‌تکه.
- `SidePanels.tsx` — بخشِ «خروجی‌ها»: پیش‌نمایش، خروجی‌ها و کارهای پروژه.
- `Summary.tsx` — کارتِ «خلاصه و وضعیت» کنارِ ویرایشگر.
- `Timeline.tsx` — خطِ زمانِ شش‌شیاره: خط‌کش، کشیدنِ قطعه و لبه.
- `fields.tsx` — ورودی‌های «پیش‌نویسی» که فقط هنگامِ ترکِ فیلد ثبت می‌کنند.
- `model.ts` — مدلِ ویرایشگر: شیارها، برچسب‌های فارسی، ساختِ قطعهٔ تازه و تولیدِ کد از سند.

### `frontend/src/features/tools/up3d/scene/`

- `HelpPanel.tsx` — راهنمای کوتاهِ ویرایشگرِ آزاد.
- `Library.tsx` — کتابخانهٔ دارایی‌ها و بسته‌ها؛ کشیدنِ کارت به نما.
- `Outliner.tsx` — فهرستِ صحنه (محیط، آدم‌ها، محصول‌ها، اشیا، نورها، دوربین‌ها).
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `RenderDrawer.tsx` — کشوی «رندر» داخلِ ویرایشگرِ آزاد.
- `SceneEditorPage.tsx` — «ویرایشگرِ آزاد»: نمای سه‌بعدی، گیزمو، خطِ زمان؛ سادهٔ Blender/Unreal.
- `SceneInspector.tsx` — بازرسِ ویرایشگرِ آزاد برای شیء/کلید/…
- `SceneTimeline.tsx` — خطِ زمانِ ویرایشگرِ آزاد (نماها، کلیدها).
- `Viewport.tsx` — نمای سه‌بعدیِ ویرایشگر (react-three-fiber): مدار/جابه‌جایی، گیزمو، رها کردنِ دارایی.
- `anim.ts` — ریاضیِ کلیدهای ویرایشگرِ آزاد؛ عیناً مثلِ `up3d/keys.py` و موتورِ Blender.
- `clock.ts` — ساعتِ ویرایشگر بیرون از state ِ React (`Clock`، `useClockTime`، `useClockPlaying`).
- `editor.css` — سبکِ ویرایشگرِ آزاد.
- `loaders.ts` — بارگذاریِ مدل‌های نما و پیش‌نمایشِ دارایی‌ها (`usePreview`، `rebuildPreview`).
- `model.ts` — مدلِ ویرایشگرِ آزاد: اشیا (محیط، آدم‌ها، محصول، نور، دوربین) و انتخاب.
- `objects.tsx` — اشیای نمای سه‌بعدی؛ مختصاتِ Blender (Z بالا، متر).

### `frontend/src/features/trade/`

- `CalcExport.tsx` — ماشین‌حسابِ «قیمتِ صادراتی»: از هزینه و سود تا قیمتِ EXW، FCA، FOB، CFR، CIF، CIP و DAP به ارز، سودِ ریالی و تعهدِ ارزیِ ناشی از فروش.
- `CalcLanded.tsx` — ماشین‌حسابِ «بهای تمام‌شدهٔ واردات»: ارزشِ گمرکی، حقوقِ ورودی، عوارض، ارزش‌افزوده و هزینه‌های محلی با ریز و سهمِ هر جزء؛ ذخیرهٔ برآورد.
- `CalcPage.tsx` — صفحهٔ «ماشین‌حساب‌های تجارت» با زبانه‌ها و فهرستِ برآوردهای ذخیره‌شده (`EstimatesList`).
- `CalcSmall.tsx` — ماشین‌حساب‌های کوچک: تبدیلِ اینکوترمز، چینشِ کانتینر، تاریخ‌های L/C، تبدیلِ ارز و امتیازِ بازار.
- `CurrencyPage.tsx` — صفحهٔ «نرخِ ارز و تعهد»: نرخ‌ها با منبع و کهنگی، تعهدِ ارزیِ صادرات و عددهای مقرراتیِ پیش‌فرض با نشانِ اطمینان.
- `DealJourney.tsx` — زبانهٔ «مسیر» در صفحهٔ پرونده: قدمِ بعد و چرایش، نوارِ مرحله‌ها، کارها، سندها (آپلود/دانلود)، تکمیل/مسدود/ردکردن/بازگشایی با نمایشِ موانع.
- `DealPage.tsx` — صفحهٔ یک پرونده: خلاصه، کنش‌ها (ویرایش، توقف، لغو، حذف) و ۱۰ زبانه از یک خواندنِ `deals/<id>/full/`.
- `DealTabs.tsx` — زبانه‌های پرونده: کالاها، اسناد + ساختِ PDF، انطباق، محموله‌ها، پرداخت و L/C، اظهارنامه، هزینه‌ها و «برآورد در برابر واقعی»، تاریخچه.
- `DealWizard.tsx` — جادوگرِ پنج‌گامهٔ «پروندهٔ تازه» با توضیحِ هر گام، معنیِ اینکوترمز و هشدارِ ناسازگاریِ حمل؛ و مشخصاتِ فرمِ ویرایشِ پرونده.
- `DealsPage.tsx` — فهرستِ پرونده‌های واردات و صادرات با فیلتر (جهت، وضعیت، مرحله، جست‌وجو) و نوارِ پیشرفت.
- `FairsPage.tsx` — صفحهٔ «نمایشگاه‌ها»: برنامه‌ریزی، هزینه، هدف، نتیجه و شمارِ طرف‌های آمده از آن‌جا.
- `HomePage.tsx` — نمای کلیِ تجارت: شمارنده‌ها، قدمِ بعد، هشدارها («دیدم»)، پول در راه، پرونده‌ها در هر مرحله، تعهدها، محموله‌ها، پیشرفتِ آموزش و «نمونهٔ آموزشی».
- `HsBrowser.tsx` — مرورگر و جست‌وجوی کدِ HS (بخش ⇐ فصل ⇐ سرفصل) و کادرِ «پیدا کردنِ کد» برای فرم‌ها.
- `LearnPage.tsx` — صفحه‌های آموزش: دوره (۱۴ فصل) با پیشرفت و جست‌وجو، درس، آزمونِ فصل با نمره‌دهیِ سرور و واژه‌نامه.
- `MarketPage.tsx` — صفحهٔ «بازار: آمار و قیمت»: بازارشناسی با امتیازِ شش معیار، آمارِ تجارت، قیمت‌های دیده‌شده و تحلیلِ بازار.
- `PartiesPage.tsx` — صفحهٔ «طرف‌های معامله»: قیفِ سرنخ ⇒ مشتری، فهرست، و جزئیات (یادداشت و قدمِ بعد، غربالگری، سابقه).
- `PayParts.tsx` — اجزای پول: جدولِ پرداخت‌ها («انجام شد»، عقب‌افتاده)، ویرایشگرِ اعتبارِ اسنادی با مهلت‌ها و چک‌لیست، پنلِ تعهدِ ارزی و تسویه.
- `PaymentsPage.tsx` — صفحهٔ «پرداخت‌ها و اعتبارِ اسنادی».
- `ProductsPage.tsx` — صفحهٔ «کالاها و کدِ HS»: کالاها، مرورگرِ HS و تعرفه‌های ثبت‌شده با نشانِ کهنگی.
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها، APIهایی که صدا می‌زند و جاهایی که برای تغییر باید دید.
- `ReportsPage.tsx` — صفحهٔ «گزارش‌های تجارت» و خروجیِ اکسل (۱۳ برگه).
- `RfqsPage.tsx` — استعلام‌ها: فهرست و صفحهٔ هر استعلام با پیشنهادها، جدولِ مقایسهٔ هم‌پایه و «برگزین».
- `ShipmentParts.tsx` — اجزای محموله: فرم، کارتِ جزئیات با نقطه‌های مسیر و کانتینر، تغییرِ سریعِ وضعیت.
- `ShipmentsPage.tsx` — صفحهٔ «محموله‌ها» و زبانهٔ اظهارنامه‌های گمرکی.
- `TradeLayout.tsx` — قابِ بخشِ تجارت: سرصفحه، زبانه‌ها، نقشِ کاربر، پنجرهٔ راهنما و «تنظیماتِ اسناد و هشدارها».
- `api.ts` — لایهٔ APIِ تجارت: درخواست‌ها، تبدیلِ خطا به «مشکل» (پیام + کد + دادهٔ کمکی)، دانلودِ فایلِ احرازشده و هوکِ `useLoad`.
- `calcParts.tsx` — اجزای مشترکِ ماشین‌حساب‌ها: هوکِ اجرا، ریز و میلهٔ سهم، هشدار و منبعِ پیش‌فرض‌ها، ذخیرهٔ برآورد، ویرایشگرِ ردیف‌ها.
- `context.tsx` — زمینهٔ مشترکِ تجارت: فروشگاه و نقش، دادهٔ مرجع (ارز، اینکوترمز، کشور، enumها، قالبِ مرحله‌ها) و فهرست‌های کمکیِ منوها.
- `dates.ts` — تقویمِ شمسی (از `Intl`)، خواندنِ تاریخِ تایپ‌شده (شمسی/میلادی) و «n روز مانده».
- `format.ts` — قالب‌بندیِ مبلغِ رشته‌ای با BigInt (بدونِ float)، ریال ⇒ تومان و تجزیهٔ متنِ درس به بلوک.
- `forms.tsx` — فرم‌سازِ داده‌محور (`FieldSpec`، `FormGrid`، `RecordModal`) برای همهٔ فرم‌های ثبت/ویرایش.
- `labels.ts` — (sweep2) نامِ فارسیِ همهٔ وضعیت‌ها (`STATUS_FA`، `statusLabelFa`، `enumLabelAny`)، زبانِ سند، نوعِ یادداشتِ طرف و درصدِ بهترین نمرهٔ آزمون (`quizBestPct`)؛ بدونِ React.
- `learnTools.ts` — نگاشتِ `tool_hint` درس‌ها به صفحه/زبانهٔ رابط.
- `routes.tsx` — مسیرهای `/stores/:id/trade/*` و ۱۳ صفحه پشتِ `PageGate`.
- `trade.css` — شیوه‌نامهٔ بخشِ تجارت (پیشوندِ `tr-`، فقط متغیرهای طراحیِ پنل ⇒ تیره/روشن خودکار).
- `ui.tsx` — اجزای مشترکِ رابط: «؟» و راهنمای بافتاری، «این صفحه چه می‌کند؟»، نشانِ اطمینان، مبلغ، تاریخِ شمسی، مودال، زبانه، تأییدِ دومرحله‌ای، نمایشِ خطا.

### `frontend/src/hooks/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `perfCount.ts` — شمارندهٔ رندرِ توسعه‌ای برای سنجشِ اینکه هر بخش چند بار دوباره ساخته می‌شود.
- `useEvent.ts` — هوک‌های `useEvent` و `useStableFns`: تابعی با هویتِ ثابت که همیشه آخرین نسخهٔ callback را صدا می‌زند (برای فرزندهای React.memo).
- `useHistory.ts` — هوکِ تاریخچهٔ undo/redo برای ویرایشگرها (گام‌های نام‌دار، مقایسهٔ ساختاریِ سریع به‌جای JSON.stringify).
- `useJobRunner.ts` — هوکِ اجرای کارِ پس‌زمینه: ساختنِ job، پیگیریِ پیشرفت (SSE/poll)، لغو و ازسرگیری پس از رفرش.

### `frontend/tests/`

- `tone-identity-ui.test.tsx` — رابطِ لحن و هویتِ کانال: انتخابگر، فرمِ هویت و گزارشِ نگهبان با دکمهٔ اصلاحِ یک‌کلیکی.
- `ab-model.test.ts` — آزمونِ منطقِ خالصِ صفحهٔ «آزمایش A/B»: فرم ⇄ بدنهٔ API، اعتبارسنجیِ فارسی، درصد و بهبود، رنگِ جملهٔ نتیجه.
- `autoedit-logic.test.ts` — آزمونِ منطقِ «تدوینِ خودکار»: پاسخ به پرسشِ مکث‌ها، پنجرهٔ شنیدن، شمارش‌ها، و اینکه صدای «قبل/بعد» هرگز روی هم نمی‌افتد.
- `brandchar-apipath.test.ts` — «شخصیتِ برند»: نشانیِ دانلودی که سرور می‌دهد (/api/v1/stores/...) باید پیش از رفتن به کلاینتِ پنل (که خودش baseURL=/api/v1 دارد) بریده شود؛ وگرنه /api/v1/api/v1/.
- `chagher-fmt.test.tsx` — کمکی‌های نمایشِ متنِ سرور به آدم: یک شکلِ تاریخ (شمسی، وقتِ تهران)، «**پررنگ**» و «`کد`» رندر شوند، و سرویسِ دیجیتال «۹۹۹۹ عدد» نشان داده نشود.
- `compute-capabilities.test.tsx` — «توانایی‌های سرورِ پردازش» در ردیفِ سرورها: فقط برچسب‌های فارسیِ مجاز؛ کلیدهای فنیِ عامل (data_dir، commands، disk_free_gb، gpu_util_pct.
- `compute-models-render.test.tsx` — «دانلودِ مدل‌ها» — رندرِ کارت‌ها به HTML (react-dom/server، بی مرورگر): گروه‌های تازه، مجوز، VRAM، «نیاز دارد»، دانلودِ خودکار، Ollama کنارِ بسته‌ها و پیوندها.
- `compute-node-models.test.ts` — آزمونِ منطقِ خالصِ «مدل‌های سرورِ پردازش» و «پردازشِ دوباره» در صفِ پردازش (بدونِ مرورگر).
- `compute-queue.test.ts` — آزمونِ منطقِ خالصِ «صفِ پردازش» و نشانِ هدر (بدونِ مرورگر): مدتِ زمان، زمانِ نسبی، رنگِ برچسب، جایگاه، ستونِ انتظار، هشدارِ سرورِ خاموش، پارامترهای درخواست، لغوِ گروهی.
- `compute-rules.test.ts` — آزمونِ منطقِ خالصِ «برنامهٔ زمانیِ پردازش» (فرم، اعتبارسنجی، وقتِ تهران، برچسب‌ها) و اینکه منو دیگر «امشب» ندارد و «برنامهٔ زمانی» زبانهٔ بخشِ پردازش است.
- `compute-fadigits.test.ts` — آزمونِ `faDigits` (عدد/ساعت فارسی؛ نسخه، IP و مدل دست‌نخورده).
- `compute-rules-render.test.tsx` — رندرِ ایستای کارتِ هر دستهٔ «برنامهٔ زمانیِ پردازش» و نوارِ زبانه‌ها: حالت‌های مجاز، «الان اجرا کن»، متنِ فارسیِ بدونِ رقمِ لاتین و بدونِ نامِ ماشین.
- `compute-progress-nodes.test.tsx` — رندرِ «انتخابگرِ سرور» (دو سرور، یک سرور، هیچ)، رقمِ فارسی و نبودنِ نامِ مدل/نسخهٔ ثابت در `Progress.tsx`.
- `compute-report.test.ts` — آزمونِ منطقِ خالصِ «گزارشِ سرورهای پردازش» (بدونِ مرورگر): قالبِ اعداد و اندازه، تاریخِ شمسی و بازهٔ زمانی، نشانیِ درخواست و CSV، کاهشِ نقاطِ نمودار و مسیرِ SVG.
- `compute-schedule.test.ts` — آزمونِ منطقِ خالصِ «زمان‌بندیِ دانلود» (بدونِ مرورگر): ساعت و بازه، حسابِ وقتِ تهران (UTC+3:30 ثابت)، بازهٔ نیمه‌شب، فرمِ تنظیمِ کلی، انتخابگرِ زمانِ هر دانلود.
- `generic-ui-no-store-names.test.ts` — نگهبان: در `frontend/src` نامِ هیچ فروشگاه/برند/ماشینی (چغر، اباوان، ABAone، DESKTOP-…) نیست.
- `design-fields.test.ts` — «استودیوی طراحی»: هر نوعِ صفحهٔ کاتالوگ و هر نوعِ اسلایدِ بک‌اند فرمِ ویرایش دارد و فیلدها شکلِ درستی دارند.
- `design-labels.test.ts` — «استودیوی طراحی»: نامِ لایه‌ها هرگز «undefined» نیست، و پیوندِ «بازکردن در سایت‌ساز» به صفحه‌ای می‌رسد که واقعاً در مسیرِ p/:slug/builder/:target/:pk? هست.
- `domain-card.test.tsx` — «دامنه و SSL» — کمک‌های خالص و رندرِ کارت‌ها به HTML (react-dom/server، بی مرورگر)، و هم‌خوانیِ فهرستِ منو با بک‌اند.
- `editor-perf.test.ts` — آزمونِ روانیِ ویرایشگرِ دستیِ ویدیو (۱۴۰۵/۰۸/۲۳): مقایسهٔ ساختاریِ تاریخچه (jsonEqual) باید عیناً همان JSON.stringify(a) === JSON.stringify(b) باشد.
- `editor-scopes-layout.test.ts` — فضای کارِ ویدیو: با اسکوپِ باز، قابِ پیش‌نمایش نباید زیرِ اسکوپ و نوارِ پخش له شود (۱۴۰۵/۰۸/۲۴؛ روی ۷۶۸ پیکسل قاب ۱۶ پیکسل بود). خودِ چیدمان در مرورگر اندازه‌گیری شد.
- `egress-model.test.ts` — آزمونِ منطقِ خالصِ صفحهٔ «پراکسی و VPN» (بدونِ مرورگر): برچسب‌ها، رنگِ وضعیت، متنِ مسیر، زمان و تأخیر.
- `ideas-bank.test.ts` — آزمونِ منطقِ خالصِ «بانکِ ایده» (بدونِ مرورگر): جست‌وجوی هم‌شکلِ فارسی (همان قاعدهٔ سرور) و ارقامِ فارسی.
- `motion-owner-names.test.ts` — آزمونِ جست‌وجوی سبک‌های موشن با نام‌هایی که مالک نوشته است. cd frontend && node_modules/.bin/esbuild tests/motion-owner-names.test.ts --bundle --platform=node…
- `motion-style-editor.test.ts` — آزمونِ منطقِ ویرایشگرِ «سبکِ تازه» (ratio / toDoc) و اینکه گالری سبک‌های شخصی را می‌شناسد.
- `number-input.test.ts` — قیمت و موجودی با ارقام فارسی: «۳۰۰۰۰۰» دیگر کادر را خالی نمی‌کند، و آنچه عدد نیست بی‌صدا دور ریخته نمی‌شود.
- `ops-status.test.ts` — آزمونِ منطقِ خالصِ «آخرین بکاپ» و «آزمون‌های شبانهٔ سایت» (بدونِ مرورگر).
- `photo-audit.test.ts` — بازبینیِ کیفیتِ ۱۴ آبان — ادیتورِ عکس و تامنیل‌ساز: منطقِ خالصِ سمتِ مرورگر (بی DOM).
- `photo-crop.test.ts` — آزمونِ منطقِ برشِ ادیتورِ عکس (بدونِ مرورگر): اندازهٔ عددی با نسبتِ قفل، تشخیصِ خودکارِ کجیِ افق.
- `photo-r4-registry.test.ts` — آزمونِ فهرستِ یگانهٔ دستورها (نوبت ۴): هیچ دستورِ مرده‌ای نباشد، نام‌ها یکتا و بدونِ نامِ برندِ دیگران، جستجو درست.
- `photo-r5-paint.test.ts` — آزمونِ نوبت ۵: ریاضیِ سطلِ رنگ + PaintStore (نسخه‌ها/برگشت/بودجهٔ حافظه) با یک <canvas> ِ ساختگی. رسمِ قلم‌مو را آزمونِ مرورگر (Playwright) می‌سنجد.
- `photo-r6-actions.test.ts` — آزمونِ نوبت ۶: اکشن‌های ضبط‌شدنی — تفاوتِ دو حالت ⇒ عمل‌ها ⇒ اجرا روی عکسِ دیگر.
- `photo-r6-text.test.ts` — آزمونِ نوبت ۶: فرمولِ متنِ خمیده در مرورگر باید با backend/apps/photoedit/textlayer.py (warp_params / warp_extra) یکی باشد.
- `photo-r7-pen.test.ts` — آزمونِ نوبت ۷: ویرایشِ مسیرِ قلم (افزودن/برداشتنِ نقطه، برعکس، نقطه‌گذاریِ میانی) و کانال‌ها.
- `photo-r8-misc.test.ts` — آزمونِ دورِ ۸: شیبِ چندتوقفی (gradients.ts) و متنِ عمودی (هم‌ارزِ backend textlayer.vertical_lines).
- `pricing-inquiry.test.ts` — «استعلام قیمت» در پنل (sweep3): `isInquiry` به پرچمِ `price_inquiry` اعتماد می‌کند و بدونِ آن به قاعدهٔ قدیمی برمی‌گردد؛ برچسبِ قیمت و موجودی هرگز «۰ تومان»/«ناموجود» نمی‌شود.
- `shell-notfound-title.test.tsx` — قابِ پنل: «صفحه پیدا نشد» (مسیرِ `*` و آدرس‌های قدیمی)، عنوانِ تب از روی فهرستِ منو، و تمِ روشن پیش از اولین رنگ‌آمیزی.
- `shell-scroll-anchor.test.ts` — آزمونِ «هدرِ چسبان روی دکمه‌ها نمی‌افتد» (۱۴۰۵/۰۸/۲۴): scrollIntoView({block:"start"}) بالای قاب را به لبهٔ بالای صفحه می‌برد و هدرِ چسبانِ پنل (زنگ + تم + نشانِ صف.
- `site-autosave.test.ts` — ذخیرهٔ خودکارِ ویرایشگرِ سایت‌ساز: متنی که روی بوم تایپ می‌شود نباید گم شود، شکستِ ذخیره باید دوباره تلاش کند، و بررسیِ «هنوز نمونه است» پیش از انتشار.
- `site-design-kit.test.tsx` — «سبکِ طراحی و قطعه‌های آماده» در ویرایشگرِ دیداری — رندرِ انتخابگرِ سبک و کتابخانهٔ قطعه‌ها به HTML (react-dom/server، بی مرورگر): هر ۱۴ سبک کارتِ خودش را دارد.
- `site-publish-check.test.tsx` — پنجرهٔ «پیش از انتشار» (render به HTML با react-dom/server، بی مرورگر): گروه‌ها، شمارنده با رقمِ فارسی، «برو به این بلوک»، سه کنش (برو درستش کنم · بله.
- `site-style-library.test.tsx` — انتخابگرِ سبکِ ویرایشگرِ دیداری با ۸۹ سبک: جست‌وجو، گروه‌ها، «روشن/تیره»، «نمایشِ بیشتر»، منبعِ سبک (دست‌ساز/خودکار از ui-ux-pro-max) — رندرِ react-dom/server.
- `thumbs-reference.test.ts` — تامنیل‌ساز: ایده‌ای که از «مرجع» آمده رنگ و سمتِ سوژه را هم اعمال می‌کند؛ ایدهٔ معمولی همان رفتارِ قبل را دارد.
- `thumbs-spec.test.ts` — تامنیل‌ساز: منطقِ خالصِ سمتِ مرورگر (ایده ⇒ spec، spec ِ پیش‌فرض) — ساخت: esbuild --bundle --platform=node ⇒ node
- `trade-format.test.ts` — آزمونِ توابعِ خالصِ بخشِ تجارت: مبلغِ رشته‌ای (BigInt)، تقویمِ شمسی (رفت‌وبرگشتِ ۷۰ سال)، خواندنِ تاریخ، متنِ درس، نگاشتِ ابزارِ درس‌ها و نشانیِ امنِ پیوند.
- `trade-sweep2.test.ts` — آزمونِ sweep2: ورودیِ عددی با ارقامِ فارسی/هزارگان (`cleanNumberInput`)، پاک‌سازیِ کدِ HS و شناسه‌ها، نامِ فارسیِ همهٔ کلیدهای وضعیتِ سرور، بهترین نمرهٔ آزمون (شیء یا عدد).
- `up3d-fa-labels.test.ts` — (insightup) آزمونِ نامِ فارسیِ کیفیت (`profileFa`) و گزارشِ کارِ فارسی با رقمِ فارسی (`logFa`): برچسبِ وضعیت، گام، کنترلِ کیفیت، دستگاه، خطای ۴۰۲ ِ سرویس؛ (insightup-fix) `resFa`، `versionFa` و `canRunOnCpu`.
- `up3d-queue.test.ts` — آزمونِ متنِ «در صف بگذار» در «کیفیت و رندر»ِ ویدیوی سه‌بعدی (بدونِ مرورگر): وقتی کارگرِ GPU آنلاین نیست دکمه و پیام چه می‌گویند، و توستِ بعد از ساختنِ کار.
- `version-info.test.ts` — آزمونِ نشانِ نسخه: اعتبارسنجیِ پاسخ، تاریخِ شمسی، راهنمای شناور، فهرستِ تغییرها.
- `video-pickers.test.tsx` — «زبانِ گفتار» و «ظاهرِ زیرنویس» در تدوینِ خودکار (بازبینیِ ۱۱/۱۳): هر سه زبان و هر هفت ظاهر انتخاب‌شدنی‌اند، پیش‌فرض‌ها همان رفتارِ قبلی‌اند.
- `video-pro2.test.ts` — آزمونِ منطقِ ویرایشگر (بدونِ مرورگر): J/L-cut، پیوندِ نیمه‌های تقسیم، ریپلِ خودکار، قطعِ روی ضرب، توالیِ تودرتو، مولتی‌کم، ردیابی و پختنِ مسیر، هندسهٔ جایگذاری، شکل.
- `video-r4-mic.test.ts` — آزمونِ ضبط با میکروفون: روشن/خاموش‌شدن بر پایهٔ https، قالبِ فایل، نامِ فایل و پیام‌های خطا.
- `video-r4-ops.test.ts` — آزمونِ ویرایش‌های دورِ چهارم: درج و رویه‌گذاری، سه‌نقطه‌ای، بستنِ فاصله، انتخابِ به عقب، زمان و SRT.
- `video-r4-registry.test.ts` — آزمونِ «ثبتِ ویژگی‌ها» (منوی کامل + جستجوی ابزار + میان‌برها) — بدونِ مرورگر.
- `video-r5-color.test.ts` — آزمونِ ابزارهای رنگِ خودکار: رنگِ خودکار، تطبیقِ رنگ، قطره‌چکانِ تعادلِ سفید، و منحنیِ Hue-vs. داور = خودِ `applyColor` (همان کدی که پیش‌نمایش را می‌سازد).
- `video-r5-exportdefaults.test.ts` — آزمونِ «تنظیماتِ خروجیِ نهایی همیشه کامل و درست است». cd frontend && node_modules/.bin/esbuild tests/video-r5-exportdefaults.test.ts --bundle --platform=node…
- `video-r5-fx.test.ts` — آزمونِ ابزارهای قطعهٔ دورِ پنجم: لایهٔ تنظیم، کلیدِ روشنایی، اصلاحِ لنز، نقطهٔ لنگر.
- `video-r5-ops.test.ts` — آزمونِ ویرایش‌های دورِ پنجم: قفلِ همگامی، ویرایش با متنِ گفتار، مسیرِ حرکت، پوشه‌ها و جستجوی رسانه، متنِ عمودی.
- `video-r5-queue.test.ts` — آزمونِ صفِ چندخروجی و «رندر و جایگزینی». cd frontend && node_modules/.bin/esbuild tests/video-r5-queue.test.ts --bundle --platform=node --format=esm…
- `video-r5-translate.test.ts` — آزمونِ ترجمهٔ زیرنویس (منطقِ خالصِ پنل). cd frontend && node_modules/.bin/esbuild tests/video-r5-translate.test.ts --bundle --platform=node --format=esm…
- `video-r5-upload.test.ts` — آزمونِ آپلودِ ادامه‌پذیر (بدونِ مرورگر): یک «سرورِ ساختگی» که تکه‌ها را می‌گیرد و می‌شود قطع و خراب‌اش کرد.
- `video-r6-ops.test.ts` — آزمونِ ویرایش‌های دورِ ششم: برچسب و یادداشت، تفسیرِ فیلم، رسانهٔ گم‌شده، Replace edit، بلندیِ ترک، گذارِ پیش‌فرض، هم‌اندازه‌کردنِ موسیقی، غلتشِ متن.
- `video-ui-trio.test.tsx` — بازبینیِ کیفیت ۱۱/۱۴ — سه خرابیِ کوچکِ ادیتورِ ویدیو: اعلانِ «در صف» در تبِ زیرنویس، جدولِ قبل/بعد، و انتخابِ پروژه در تبِ خروجی.

### `frontend/tests/browser/img2code/`

- `entry.tsx` — Harness for the real-browser check of «تصویر به کد» (backend/apps/img2code/tests_browser.py).
- `index.html` — صفحهٔ پایهٔ harness ِ آزمونِ مرورگریِ «تصویر به کد».
- `vite.config.ts` — Harness build for the real-browser check of «تصویر به کد» (backend/apps/img2code/tests_browser.py).

### `frontend/tests/browser/`

- `identity_tone_e2e.py` — آزمونِ مرورگریِ بی‌پنجره و فقط‌خواندنیِ «هویتِ کانال» و «لحن» بعد از استقرار (Playwright).
- `identity_write_e2e.py` — آزمونِ مرورگریِ «نوشتن» فقط روی کپیِ stage: ذخیره/نسخه/بازگشتِ هویت، ویزارد، اصلاح‌های یک‌کلیکیِ کارِ برنامه، لحنِ دستیِ کار و «بشنو».
- `panel-harness.tsx` — Harness for the real-browser check of the new panel pages (design sources, style picker, 21st browser).
- `trade_e2e.py` — آزمونِ مرورگریِ بخشِ تجارت (Playwright): دو پرونده تا آخرین مرحله، PDF، ماشین‌حساب‌ها با عددِ دست‌حساب، پرداخت/تعهد/استعلام، اکسل، نقش‌ها و موبایل؛ دادهٔ آزمون را پاک می‌کند.
- `schedule_e2e.py` — آزمونِ مرورگریِ (Playwright، بی‌پنجره) «برنامهٔ زمانیِ پردازش» و پاک‌سازیِ منو: هدایتِ /tools/compute/tonight، قاعده‌ها و پیش‌نمایش، فروشگاه، پیشرفتِ روشن‌شدن، «فقط دستی»، موبایل.
- `menufix2_e2e.py` — آزمونِ مرورگریِ فقط‌خواندنیِ دورِ menufix2 (Playwright، بی‌پنجره): ریدایرکتِ «برنامهٔ زمانی»، کارتِ هر دو سرورِ پردازش، انتخابگرِ گره، فازِ «آماده‌باش»، بی‌متنِ نسخه/مدلِ ثابت، رقمِ فارسی در پیشرفت و آزمون، و منوی بدونِ چتِ قدیمی/ماسکوت.

## website — سایتِ عمومی Next.js


### `website/`

- `.env.example` — نمونهٔ متغیرهای محیطیِ سایتِ عمومی (نشانی‌های API؛ مقدارِ واقعی در .env.local / .env.production.local که در git نیست).
- `.gitignore` — فایل‌های نادیده‌گرفتهٔ git در سایتِ عمومی.
- `Dockerfile` — ساختِ imageِ docker سایتِ عمومی (چندمرحله‌ای؛ خروجیِ standalone ِ Next.js).
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `README.md` — سایت عمومی NMarketing
- `middleware.ts` — میان‌افزارِ Next: فارسی از ریشه سرو می‌شود (`/pricing` به `/fa/pricing` بازنویسی می‌شود بی‌آنکه نشانی عوض شود)، `/en/…` دست‌نخورده می‌ماند و `/fa/…` مستقیم به نشانیِ بدونِ پیشوند ریدایرکت (۳۰۸) می‌شود تا صفحه یک نشانی داشته باشد.
- `next-env.d.ts` — تایپ‌های تولیدشدهٔ Next.js (ویرایش نمی‌شود).
- `next.config.mjs` — پیکربندیِ Next.js: خروجیِ standalone برای Docker، rewrite ِ `/api/*` به Django (فقط در توسعه؛ در تولید nginx جلوتر است)، ریدایرکتِ نشانی‌های قدیمیِ `upmarket-vs-*` و تنظیمِ تصویر.
- `package-lock.json` — قفلِ نسخهٔ وابستگی‌های npm (تولیدشده؛ دست نزنید).
- `package.json` — وابستگی‌ها و اسکریپت‌های npm سایتِ عمومی (dev/build/start و بررسی‌های ساخت).
- `postcss.config.mjs` — پیکربندیِ PostCSS (tailwind).
- `tsconfig.json` — تنظیماتِ TypeScript سایتِ عمومی (alias ِ @/ به ریشهٔ website).
- `tsconfig.tsbuildinfo` — کشِ ساختِ افزایشیِ TypeScript (تولیدشده توسطِ tsc؛ دست نزنید، پاک‌کردنش بی‌ضرر است).

### `website/app/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `globals.css` — سبکِ سراسریِ سایتِ عمومی (tailwind + متغیرهای رنگِ روشن/تیره + RTL).
- `icon.tsx` — آیکونِ سایت (ساخته‌شده هم‌رنگِ پالت).
- `manifest.ts` — مانیفستِ وب‌اپ.
- `robots.ts` — robots.txt.
- `sitemap.ts` — نقشهٔ سایت با اولویتِ صفحه‌ها (فارسی/انگلیسی).

### `website/app/[locale]/[...rest]/`

- `page.tsx` — صفحهٔ catch-all که هر نشانیِ ناشناخته را به ۴۰۴ِ برنددار تبدیل می‌کند (بدونِ آن، نشانیِ نامطابق ۴۰۴ِ خامِ Next می‌داد).

### `website/app/[locale]/about/`

- `page.tsx` — صفحهٔ «دربارهٔ ما» سایتِ عمومی.

### `website/app/[locale]/acceptable-use/`

- `page.tsx` — صفحهٔ حقوقیِ «سیاستِ استفادهٔ مجاز» (از `lib/legal.ts` با `LegalPage`).

### `website/app/[locale]/blog/[slug]/`

- `opengraph-image.tsx` — تصویرِ OpenGraph هر مقاله (تیتر به‌صورت تصویر برای اشتراک‌گذاری).
- `page.tsx` — صفحهٔ یک مقالهٔ وبلاگ (فقط فارسی) با JSON-LD و پیوندهای مرتبط.

### `website/app/[locale]/blog/category/[slug]/`

- `page.tsx` — فهرستِ مقاله‌های یک دسته (فقط فارسی).

### `website/app/[locale]/blog/`

- `page.tsx` — فهرستِ وبلاگ و دسته‌ها (مقاله‌ها فقط فارسی‌اند).

### `website/app/[locale]/blog/tag/[tag]/`

- `page.tsx` — فهرستِ مقاله‌های یک برچسب.

### `website/app/[locale]/case-studies/[slug]/`

- `page.tsx` — صفحهٔ یک «مطالعهٔ موردی» به ترتیبِ بخش‌های §11.

### `website/app/[locale]/case-studies/`

- `page.tsx` — فهرستِ مطالعه‌های موردی (§11)؛ تا وقتی خالی است صفحه وجود ندارد.

### `website/app/[locale]/compare/[slug]/`

- `page.tsx` — صفحهٔ مقایسهٔ منصفانهٔ NM با یک جایگزین.

### `website/app/[locale]/compare/`

- `page.tsx` — فهرستِ صفحه‌های مقایسه.

### `website/app/[locale]/contact/`

- `copy.ts` — متنِ صفحهٔ «تماس با ما» (دو زبان).
- `page.tsx` — صفحهٔ «تماس با ما» با `ContactForm`.

### `website/app/[locale]/cookie-policy/`

- `page.tsx` — صفحهٔ حقوقیِ «سیاستِ کوکی».

### `website/app/[locale]/`

- `copy.ts` — متنِ صفحهٔ اصلی (جدا از `dict.ts` چون در جای دیگر استفاده نمی‌شود).
- `layout.tsx` — چیدمانِ ریشه‌ای زبان‌دار (`<html lang dir>`، هدر، فوتر، تحلیل، اسکریپتِ تم)؛ `app/layout.tsx` عمداً وجود ندارد.
- `not-found.tsx` — صفحهٔ ۴۰۴ داخلِ چیدمانِ زبان.
- `opengraph-image.tsx` — تصویرِ OpenGraph ِ صفحهٔ اصلی (ساخته‌شده تا متن هرگز از مدل جدا نیفتد).
- `page.tsx` — صفحهٔ اصلیِ سایتِ عمومی: قهرمان، ویژگی‌ها، قیمت، پرسش‌ها.

### `website/app/[locale]/customers/`

- `page.tsx` — صفحهٔ «مشتریان» (فقط کسانی که اجازهٔ نمایش داده‌اند، §12).

### `website/app/[locale]/faq/`

- `page.tsx` — صفحهٔ «پرسش‌های متداول» (از ادمین/`lib/faq.ts`) با JSON-LD.

### `website/app/[locale]/features/[slug]/`

- `page.tsx` — صفحهٔ اختصاصیِ یک ویژگی.

### `website/app/[locale]/features/`

- `page.tsx` — نمای کلیِ ویژگی‌ها و تصمیم‌های مهندسی.

### `website/app/[locale]/how-it-works/`

- `page.tsx` — صفحهٔ «چطور کار می‌کند».

### `website/app/[locale]/pricing/`

- `copy.ts` — متنِ صفحهٔ قیمت‌گذاری.
- `page.tsx` — صفحهٔ قیمت‌گذاری: قیمت‌ها از بک‌اندِ زنده (`/api/v1/plans/`) و revalidate ِ ۵ دقیقه.

### `website/app/[locale]/privacy-policy/`

- `page.tsx` — صفحهٔ حقوقیِ «حریم خصوصی».

### `website/app/[locale]/refund-policy/`

- `page.tsx` — صفحهٔ حقوقیِ «بازگشت وجه».

### `website/app/[locale]/resources/[kind]/`

- `page.tsx` — چهار بخشِ «منابع» (راهنما، قالب، …) به‌عنوان نشانیِ جدا (§19).

### `website/app/[locale]/resources/`

- `copy.ts` — متنِ `/resources` و بخش‌هایش.
- `page.tsx` — صفحهٔ «منابع»؛ تا وقتی کتابخانه خالی است ۴۰۴ می‌دهد.

### `website/app/[locale]/showcase/`

- `copy.ts` — متنِ صفحهٔ «نمونه‌کارها».
- `page.tsx` — صفحهٔ «نمونه‌کارها» با محتوا از بک‌اند (`/api/v1/site/showcase/`).

### `website/app/[locale]/solutions/[slug]/`

- `page.tsx` — صفحهٔ راه‌حلِ یک صنف («من X می‌فروشم»).

### `website/app/[locale]/solutions/`

- `page.tsx` — فهرستِ راه‌حل‌های صنفی.

### `website/app/[locale]/terms/`

- `page.tsx` — صفحهٔ حقوقیِ «شرایط استفاده».

### `website/app/[locale]/testimonials/`

- `page.tsx` — صفحهٔ «نظرات مشتریان» (§13؛ بدونِ داده‌ساختارِ Review عمداً).

### `website/app/[locale]/tools/[slug]/`

- `page.tsx` — صفحهٔ یک ابزارِ رایگان (اجرا در مرورگرِ بازدیدکننده).

### `website/app/[locale]/tools/`

- `page.tsx` — فهرستِ ابزارهای رایگان.

### `website/app/[locale]/use-cases/[slug]/`

- `page.tsx` — صفحهٔ یک «مورد استفاده» با HowTo ِ فقط برای گام‌های واقعاً کارا.

### `website/app/[locale]/use-cases/`

- `page.tsx` — فهرستِ موردهای استفاده.

### `website/app/api/revalidate/`

- `route.ts` — وب‌هوکِ POST که پس از تغییرِ محتوا در ادمینِ Django کشِ صفحه‌ها را تازه می‌کند.

### `website/app/favicon.ico/`

- `route.ts` — `GET /favicon.ico` ← ریدایرکتِ دائمی (۳۰۸) به آیکونِ ساخته‌شدهٔ سایت (`/icon`)؛ پیش‌تر ۴۰۴ بود و هر بارگذاری یک خطای کنسول می‌ساخت. با `export const dynamic = "force-dynamic"` تا Next.js برای هر درخواست «Failed to update prerender cache» ننویسد (رفتارِ بیرونی همان ۳۰۸ است).

### `website/app/feed.xml/`

- `route.ts` — خوراکِ RSS ِ وبلاگ.

### `website/assets/`

- `Vazirmatn-Bold.ttf` — قلمِ وزیرمتن (ضخیم) برای تصاویرِ OpenGraph (مجوزِ OFL).
- `Vazirmatn-Regular.ttf` — قلمِ وزیرمتن (معمولی) برای تصاویرِ OpenGraph (مجوزِ OFL).

### `website/components/`

- `Analytics.tsx` — ثبتِ بازدید صفحه و کلیکِ CTA (یک شنوندهٔ delegated) با `lib/track.ts`.
- `AuroraCanvas.tsx` — هالهٔ متحرکِ پشتِ بخشِ قهرمان: WebGL اگر دستگاه بکشد، وگرنه CSS.
- `ContactForm.tsx` — فرمِ «تماس» که به API ِ بک‌اند می‌فرستد (موضوع‌ها همان enum بک‌اند).
- `Footer.tsx` — پاورقیِ سایت (پیوندها، نسخه).
- `Header.tsx` — سربرگِ سایت (ناوبری، تغییرِ زبان/تم)؛ نامِ برند را سرور می‌دهد.
- `JsonLd.tsx` — درجِ بلوک‌های داده‌ساختارِ JSON-LD.
- `LegalPage.tsx` — رندرِ مشترکِ پنج صفحهٔ حقوقی.
- `LocaleToggle.tsx` — کلیدِ زبان که خواننده را روی همان صفحه نگه می‌دارد.
- `NotFoundView.tsx` — بدنهٔ ۴۰۴ِ برنددار (کلاینت چون نیازِ `useParams` دارد).
- `PointerGlow.tsx` — درخششِ زیرِ اشاره‌گر روی عنصرهای `.glow-edge` (یک شنونده برای کل صفحه).
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `SectionHead.tsx` — سرتیترِ بخش (سطحِ heading قابل‌تنظیم برای سئو).
- `ThemeToggle.tsx` — کلیدِ روشن/تیره (به‌یادسپاریِ انتخاب در مرورگر).
- `VersionBadge.tsx` — نشانِ «v2.60» گوشهٔ فوتر با پیوند به صفحهٔ «چه چیزی تازه است» ِ پنل.
- `VersionLive.tsx` — کلاینت‌کامپوننتِ نشانِ نسخهٔ فوتر که پس از mount از `/api/v1/version/` نسخهٔ تازه را می‌گیرد (sweep4)؛ HTMLِ از پیش ساخته‌شده همیشه یک نسخه عقب بود چون VERSION بعد از ساختِ سایت بالا می‌رود.

### `website/components/tools/`

- `ToolRunner.tsx` — اجرای ابزارهای رایگان در مرورگر (کپشن، بیو، …) با `lib/tools/engine.ts`.

### `website/content/blog/`

- `تحلیل-رقبا-بدون-حدس.md` — مقالهٔ وبلاگ (Markdown)؛ پشتیبانِ فایل‌محورِ `lib/blog.ts` وقتی API در دسترس نیست.
- `سئو-فروشگاه-اینترنتی.md` — مقالهٔ وبلاگ (Markdown)؛ پشتیبانِ فایل‌محورِ `lib/blog.ts` وقتی API در دسترس نیست.
- `هزینه-واقعی-تیم-بازاریابی.md` — مقالهٔ وبلاگ (Markdown)؛ پشتیبانِ فایل‌محورِ `lib/blog.ts` وقتی API در دسترس نیست.
- `ویدیو-کوتاه-برای-فروشگاه.md` — مقالهٔ وبلاگ (Markdown)؛ پشتیبانِ فایل‌محورِ `lib/blog.ts` وقتی API در دسترس نیست.
- `پاسخ-به-دایرکت-مشتری.md` — مقالهٔ وبلاگ (Markdown)؛ پشتیبانِ فایل‌محورِ `lib/blog.ts` وقتی API در دسترس نیست.
- `چرا-عکس-محصول-واقعی-مهم-است.md` — مقالهٔ وبلاگ (Markdown)؛ پشتیبانِ فایل‌محورِ `lib/blog.ts` وقتی API در دسترس نیست.
- `کپشن-اینستاگرام-که-می-فروشد.md` — مقالهٔ وبلاگ (Markdown)؛ پشتیبانِ فایل‌محورِ `lib/blog.ts` وقتی API در دسترس نیست.

### `website/content/showcase/`

- `works.json` — دادهٔ نمونه‌کارهای همراهِ کد (پشتیبانِ API) — با `scripts/sync-showcase.mjs` پر می‌شود.

### `website/lib/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `api.ts` — یک راهِ واحدِ فراخوانیِ بک‌اند با timeout یکسان (`ask`، `askReach`، `announce`)؛ (nmpolish) «جوابِ خالی» از «بک‌اند در دسترس نیست» جداست (لاگِ live/empty/unreachable). `site.ts` و `seoPages.ts` هم با `askReach` لاگ می‌کنند: ۴xx («empty») دیگر «backend unreachable» نوشته نمی‌شود.
- `apiBase.ts` — نشانیِ Django برای سرورِ Next (فقط سمتِ سرور، `internalApiBase`).
- `blog.ts` — مقاله‌های وبلاگ از بک‌اند با فایل‌های Markdown به‌عنوان پشتیبان (`getPosts`).
- `compare.ts` — دادهٔ صفحه‌های مقایسه (`comparisonsFor`، `getComparison`).
- `content.ts` — متن‌های بازاریابی در دو زبان (هر ادعایی که سایت می‌کند اینجاست؛ قیمت‌ها از بک‌اند).
- `dict.ts` — واژه‌های رابط (ناوبری، دکمه‌ها، فوتر) در دو زبان (`dict`).
- `faq.ts` — پرسش‌های متداول از ادمین با پشتیبانِ نسخهٔ همراهِ کد.
- `featurePages.ts` — صفحه‌های اختصاصیِ ویژگی‌ها (`featurePagesFor`، `getFeaturePage`).
- `i18n.ts` — زیرساختِ زبان: فارسی در ریشه و انگلیسی با پیشوندِ `/en` (`LOCALES`، `isLocale`).
- `legal.ts` — متنِ صفحه‌های حقوقی (پیش‌نویسِ صادقانه؛ مشاورهٔ حقوقی نیست). سیاستِ حریمِ خصوصی و کوکی‌ها دقیقاً می‌گویند چه ثبت می‌شود: کوکی‌های `nmi_v`/`nmi_vj`/`nmi_s`/`nmi_cl` (حدودِ دو سال)، `localStorage` ِ `nmi_vid`، `sessionStorage` ِ `upmarket.sid`، IPِ هش‌شده، نگه‌داری، ضبطِ نشستِ پیش‌فرض خاموش؛ بدونِ نوار و پرسشِ رضایت.
- `mobileApp.ts` — «برنامهٔ گوشی» (NM Mobile): تازه‌ترین نسخه از همین سرور، برای صفحهٔ /app، فوتر و نقشهٔ سایت.
- `plans.ts` — دریافتِ پلن‌ها از بک‌اند و قالبِ تومان (`getPlans`، `toman`).
- `proof.ts` — مطالعه‌های موردی، مشتریان، نظرات و منابع (§11، §12، §13، §19).
- `publicApi.ts` — نشانیِ API برای کدی که در مرورگرِ بازدیدکننده اجرا می‌شود (`NEXT_PUBLIC_*`).
- `seo.ts` — کمکی‌های داده‌ساختار (Organization، WebSite، BreadcrumbList، …) و `SITE_URL`.
- `seoPages.ts` — راه‌حل‌ها، موردهای استفاده، صفحه‌های ویژگی و مقایسه‌ها از ادمین روی نسخهٔ همراهِ کد ادغام می‌شوند.
- `showcase.ts` — نمونه‌کارهای واقعی از ادمین با پشتیبانِ همراهِ کد (`getWorks`).
- `site.ts` — نام، شعار، تماس و کلیدواژه‌های سایت از ادمین (`getSite`).
- `solutions.ts` — صفحه‌های راه‌حلِ صنفی (`solutionsFor`، `getSolution`).
- `track.ts` — کلاینتِ تحلیلِ درونی (first-party): جلسه، رویدادها، `flush` و ثبتِ هنگامِ ترک صفحه. (کامنتِ طراحی با متنِ حقوقی هم‌خوان شد؛ رفتار عوض نشده است.)
- `useCases.ts` — صفحه‌های «مورد استفاده» (`useCasesFor`، `getUseCase`).
- `version.ts` — نسخهٔ نرم‌افزار برای نشانِ فوتر از `/api/v1/version/`.
- `versionFormat.ts` — بخشِ خالصِ قالب‌بندیِ نسخه (نوع، regex، `parseVersion`، `versionTitle`) که هم سرور و هم مرورگر import می‌کنند؛ جدا از `version.ts` تا نشانیِ loopbackِ `apiBase.ts` وارد باندلِ مرورگر نشود (sweep4).

### `website/lib/tools/`

- `engine.ts` — موتورِ ابزارهای رایگان؛ کاملاً در مرورگر (بدونِ مدل) — `generateCaption`، بیو و …
- `meta.ts` — فهرستِ ابزارها (`toolsFor`، `getTool`، `toolSlugs`).

### `website/public/showcase/`

- `accessory.png` — دارایی باینری/تصویری.
- `apparel.png` — دارایی باینری/تصویری.
- `decor-seg1.mp4` — دارایی باینری/تصویری.
- `decor-seg2.mp4` — دارایی باینری/تصویری.
- `decor-seg3.mp4` — دارایی باینری/تصویری.
- `decor-seg4.mp4` — دارایی باینری/تصویری.
- `decor-seg5.mp4` — دارایی باینری/تصویری.
- `decor.mp4` — دارایی باینری/تصویری.
- `decor.png` — دارایی باینری/تصویری.

### `website/scripts/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `check-static-no-localhost.mjs` — اسکریپتِ ساخت: اگر JavaScriptِ ارسالی به بازدیدکننده نشانیِ loopback داشت بیلد را رد می‌کند.
- `site_browser_check.py` — آزمونِ مرورگریِ سایتِ عمومی (Playwright): فرمِ تماس، سربرگ روی گوشی و ۴۰۴ِ برنددار؛ اجرا: `python site_browser_check.py BASE_URL OUT_DIR [--submit]`.
- `sync-showcase.mjs` — کپیِ خروجیِ واقعیِ نمونه به سایت و دوختنِ ویدیو (برای `public/showcase`).
- `test-api-reach.mjs` — (nmpolish) آزمونِ واحدِ `lib/api.ts` بی‌شبکه: جوابِ خالی «empty» است نه «backend unreachable»؛ اجرا: `cd website && node scripts/test-api-reach.mjs`.

## processing — بستهٔ سرورِ پردازش (نودِ GPU)


### `processing/`

- `.gitignore` — فایل‌های نادیده‌گرفتهٔ git در بستهٔ پردازش.
- `.nm-moved-to-data.json` — دادهٔ JSON (پیکربندی/دارایی).
- `Build-Editors.bat` — ============================================================================================
- `Download-Models.bat` — ================================================================
- `Install-Matting.bat` — ================================================================
- `Open-Abagram.bat` — ================================================================
- `README-FA.md` — سرورِ پردازش — راهنمای کوتاه (نسخهٔ ۲٫۱)
- `README-dev-fa.md` — نودِ پردازش (processing)
- `README.md` — UpMarket Processing Node
- `START.bat` — ================================================================
- `Setup-Services.bat` — UpMarket processing node - one-time setup of the photo / video / voice editors (PersianAiKit).
- `Test-Matting.bat` — ================================================================
- `Update.bat` — به‌روزرسانِ نود: آخرین نسخهٔ بستهٔ پردازش را از سایت می‌آورد و همین پوشه را به‌جا به‌روز می‌کند (فایل را سایت هم سرو می‌کند).
- `abagram_jobs.py` — اباگرام (خوانندهٔ اینستاگرام) به‌عنوان سرویسِ محلیِ مدیریت‌شدهٔ این نود + انواعِ کارِ ig.scrape و ig.health.
- `agent.py` — عاملِ نودِ پردازشِ UpMarket (کامپیوترِ GPU): از سرور کار می‌گیرد، اجرا می‌کند و نتیجه را برمی‌گرداند.
- `asr_jobs.py` — asr.transcribe: تبدیلِ گفتار به متن با faster-whisper روی GPU (فقط کتابخانهٔ استانداردِ پایتون).
- `asr_pieces.py` — شنیدنِ یک ضبط، تکه به تکه: ضبط سرِ مکث‌ها بریده می‌شود و هر تکه جدا به مدلِ گفتار می‌رسد.
- `asr_worker.py` — کارگرِ گفتار به متن با faster-whisper؛ داخلِ محیطِ asr اجرا می‌شود و asr_jobs.py آن را شروع می‌کند.
- `autostart.py` — راه‌اندازیِ خودکارِ نود وقتی کامپیوتر روشن می‌شود.
- `bootstrap.py` — نصبِ خودکار و idempotentِ هرچه یک قابلیت روی نود لازم دارد.
- `brandchar_jobs.py` — استودیوی شخصیتِ برند روی نودِ GPU: کارِ brandchar.render (نسخهٔ تصویرسازی‌شده/سه‌بعدی از شخصیتِ مالک).
- `sound_fill.py` — افکتِ صدا را پیش از فرستادن می‌سنجد: صدای پیوسته‌ای (آب، باران، موتور…) که بیشترش سکوت است دوباره ساخته می‌شود و بلندی یکدست می‌شود.
- `brandmark.py` — پاک کردنِ نشانِ برندی که مدلِ ویدیو از خودش روی لباس کشیده است.
- `crawl21_jobs.py` — کارِ نودیِ crawl21.run: خزندهٔ 21st.dev سایت‌ساز با مرورگرِ واقعی.
- `crawl_jobs.py` — نیمهٔ سنگینِ «مشتری‌یاب» روی نودِ پردازش: کارهای crawl.run / crawl.render / crawl.selftest.
- `design_jobs.py` — Node side of the Design studio («استودیوی طراحی»): `edit.slides_mp4` - a deck's slide pictures -> one MP4 with cross-fades, on this GPU.
- `download_models.py` — یک دانلودکننده برای هر مدلی که این نود می‌تواند اجرا کند.
- `edit_jobs.py` — edit.track و edit.matte: دو کارِ کوچکترِ ویرایشگرِ ویدئو روی نود.
- `edit_render.py` — edit.render: رندرِ نهاییِ ویرایشگرِ ویدئو روی همین کامپیوتر.
- `edit_rvm.py` — Robust Video Matting روی نود: روشِ سریع و پایدارِ جداکردنِ سوژه از ویدئو.
- `edit_track.py` — ردگیریِ حرکت: دنبال‌کردنِ یک نقطه یا ناحیهٔ کوچک در بازه‌ای از ویدئو (OpenCV Lucas–Kanade).
- `gpu.py` — کمک‌های «اولویت با GPU» نودِ پردازش.
- `instai_jobs.py` — InstAI (استودیوی انیمیشن/داستانِ مالک) به‌عنوان همسایهٔ این نود: پیدا کردن، نگهداری و به‌روزرسانی.
- `instance_lock.py` — فقط یک عامل برای هر پوشهٔ داده (قفلِ تک‌نمونه).
- `model_auto.py` — دانلودِ خودکارِ مدل‌های نودِ پردازش (کاتالوگِ مدل).
- `motion_jobs.py` — استودیوی موشن روی نود: motion.render — ویدئوی کدمحور (Remotion 4) که روی GPU همین کامپیوتر رندر می‌شود.
- `multiangle_core.py` — Multi-angle video from ONE camera: the pure math (agent 2.11, feature «چندزاویه»).
- `multiangle_engine.py` — The pixels of «چندزاویه»: subject tracking, virtual cameras, the auto-edit and 2.5D camera moves (agent 2.11).
- `multiangle_jobs.py` — Node side of «چندزاویه» (multi-angle video from one camera): job kinds, heartbeat capabilities and the AUTOMATIC install (agent 2.11).
- `nm_data.py` — جایی که این نود هر چیزِ دانلودشده، ساخته‌شده یا شخصی را نگه می‌دارد (جدا از کد).
- `nm_fetch.py` — یک دانلودکنندهٔ پایدار برای هر چیزِ بزرگی که نود از سایت می‌گیرد (بستهٔ به‌روزرسانی، ویرایشگرها، Blender …).
- `ollama_jobs.py` — ollama.chat / ollama.generate روی نود با خروجیِ جریانی.
- `outbox.py` — صندوقِ خروجی: نتیجهٔ تمام‌شده هرگز به‌خاطرِ در دسترس نبودنِ لحظه‌ایِ سایت گم نمی‌شود.
- `packing.py` — عکس برای خطِ کند کوچک می‌شود (WebP) و حافظهٔ «فایل‌هایی که دارم»؛ همتای یک‌به‌یکِ `backend/apps/compute/packing.py`.
- `photo_matting.py` — جداسازیِ پس‌زمینهٔ عکس روی نود (u2netp، IS-Net، BiRefNet-lite با ONNX) ⇐ PNG برش‌خورده با آلفا و ماسک.
- `pron_asr_worker.py` — گفتار به متنِ دسته‌ای برای بررسیِ تلفظ؛ داخلِ محیطِ asr اجرا می‌شود.
- `pron_jobs.py` — بررسیِ تلفظ روی نودِ GPU (کارهای pron.*).
- `pron_synth_worker.py` — گفتارِ Piper برای بررسیِ تلفظ؛ داخلِ محیطِ pron اجرا می‌شود.
- `requirements-worker.txt` — کارگرِ رندر به هیچ بستهٔ پایتونیِ بیرونی نیاز ندارد (فقط Python 3.10+ و Blender 4.5 LTS).
- `selftest_jobs.py` — انواعِ کارِ نودیِ آزمونِ پذیرشِ خودکار: کارهای کوچکِ واقعی که مسیرِ GPU این کامپیوتر را ثابت می‌کنند.
- `setup_kit.py` — آماده‌سازیِ ویرایشگرهای PersianAiKit (عکس/ویدئو/صدا) روی این نود یک‌جا.
- `site.json` — دادهٔ JSON (پیکربندی/دارایی).
- `up3d_jobs.py` — up3d.render: موتورِ ویدئوی سه‌بعدی (Blender 4.5، Cycles روی GPU) به‌عنوان کارِ صفِ پردازش.
- `update.py` — به‌روزرسانیِ درجای پوشهٔ سرورِ پردازش بدونِ git و بدونِ خطِ فرمان (Update.bat آن را اجرا می‌کند).
- `worker-3d.bat` — ============================================================

### `processing/abagram/`

- `NM-NODE.patch` — وصلهٔ (patch) مخصوصِ اتصالِ اباگرام به نودِ NM نسبت به نسخهٔ اصلی.
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `SOURCE.md` — Abagram (آباگرام) — vendored copy for the NMarketing processing node
- `app.py` — سایتِ آزمایشیِ محلیِ اباگرام: ورود به اینستاگرام از راهِ پنجرهٔ مرورگرِ واقعی و خواندنِ پروفایل‌ها با همان نشست.
- `ig_accounts.py` — حساب‌های اینستاگرامِ کاربر که هر بار یکی‌شان فعال است؛ هر حساب پوشهٔ مرورگر و نشستِ خودش را دارد.
- `ig_auth.py` — Who may use the site (his order 2026-11-05): a login with an AbaOne account — LoginApi, the same four steps as the AbaOne site's own login page (/chk → /getCo → /getYear…
- `ig_browse.py` — «پردازش» step 2 in ONE browser window (his design, 2026-11-02): the window opens once, the candidates are read one after another in score order, and it closes only at…
- `ig_budget.py` — لایهٔ ایمنی: سقف‌های قابلِ تغییر، شمارشِ درخواست‌ها (ساعتی و روزانه) و مکث پس از هشدارِ اینستاگرام.
- `ig_comments.py` — نظرها و لایک‌کننده‌های یک پست: از JSONِ داخلِ HTML پست و از پاسخ‌های خودِ اینستاگرام.
- `ig_common.py` — مشترکِ همهٔ گام‌ها: تنظیمات از محیط، دو استثنا و ابزارهای کوچکِ متن.
- `ig_deep.py` — خواندنِ زیرِ پست (نظرها و لایک‌کننده‌ها) با مرورگرِ واردشده؛ mixin برای LoginJob.
- `ig_detect.py` — سنجه‌های صفحه برای جریانِ ورود به اینستاگرام: انتخابگرها، خواندنِ خطا و طبقه‌بندیِ وضعیت.
- `ig_export.py` — The JSON of one page («دریافت JSON»): everything saved about it — its profile, posts, highlights, stories, reels, similar pages, comments, the list of downloaded files,…
- `ig_files.py` — عکس و ویدئوی پست‌ها، هایلایت‌ها و استوری‌ها روی دیسک، یک پوشه برای هر نفر.
- `ig_follow.py` — خواندنِ «چه کسی او را دنبال می‌کند» و «او چه کسانی را»؛ mixin برای LoginJob.
- `ig_grid.py` — خواندنِ پست‌های بیشتر از آنچه صفحهٔ پروفایل در ابتدا دارد، با اسکرولِ شبیهِ شستِ دست.
- `ig_harvest.py` — خواندنِ کاملِ فهرستِ دنبال‌کننده/دنبال‌شونده (هزاران نفر)؛ mixin برای LoginJob.
- `ig_health.py` — سلامتِ حساب برای برگهٔ پایش: لاگِ رویدادهای مهم (اینستاگرام گفت صبر کن، خط قطع شد، نشست رفت).
- `ig_import.py` — Taking a page's JSON in («آپلود JSON»): the format ig_export writes (abagram-page). What is new is added, what is newer replaces ours, what we have newer stays; a…
- `ig_login.py` — یک کار در هر زمان: یک پنجرهٔ واقعیِ Chromium را از اینستاگرام می‌گذراند (ورود، بررسیِ نشست، خواندنِ پروفایل).
- `ig_lookup.py` — Reading many profiles fast («پردازش»). A mixin for LoginJob, job mode 'lookup'. One browser session for a whole batch: the first person's profile is opened like a hand,…
- `ig_media.py` — دانلودِ عکس و ویدئوی پست‌ها، هایلایت‌ها و استوریِ فعال؛ بدونِ مرورگر.
- `ig_monitor.py` — «رصدها»: the pages he watches. Each watched page is checked about twice a day (every `every_h` hours, give or take a few minutes so the times never form a fixed…
- `ig_more.py` — پاسخ‌های دیگرِ صفحهٔ پروفایل: نوارِ هایلایت و فهرستِ حساب‌های مشابه (توابعِ خالص).
- `ig_people.py` — دنبال‌کننده/دنبال‌شونده: آدم‌هایی که اینستاگرام در دیالوگِ پروفایل فهرست می‌کند، از JSONِ پاسخ‌های خودش.
- `ig_posts.py` — پست‌ها: آنچه پاسخ‌های اینستاگرام دربارهٔ پست‌های یک نفر می‌گوید (توابعِ خالص).
- `ig_prefs.py` — تنظیماتی که کاربر در سایت عوض می‌کند و خودِ موتور می‌خواند (data/settings.json).
- `ig_process.py` — «پردازش»: who among a page's saved followers (or following) may matter. Step 1, the filter, asks nothing of Instagram: words he chooses are looked for in each person's…
- `ig_profile.py` — پروفایل چیست: عددها و متنِ آن از صفحه، پاسخ‌های API اینستاگرام و متای صفحه ادغام می‌شود.
- `ig_proxy.py` — نمایشِ عکس و ویدئوی اینستاگرام در صفحهٔ خودمان (پراکسیِ محتوا به‌خاطر Cross-Origin-Resource-Policy).
- `ig_queue.py` — The queue: «استخراج کامل» of one person (every step, in chunks, waiting for the budget when it is full) and the watch on a sent follow request (checked every…
- `ig_reader.py` — خواندنِ یک پروفایل با مرورگرِ واردشده؛ mixin برای LoginJob (ig_login.py).
- `ig_reels.py` — خواندنِ استوریِ فعال و آیتم‌های هایلایت با مرورگرِ واردشده؛ mixin برای LoginJob.
- `ig_request.py` — فرستادنِ درخواستِ دنبال‌کردن به حسابِ خصوصی، مثل دست: پروفایل را باز و «Follow» را می‌زند و پاسخِ اینستاگرام را می‌خواند.
- `ig_runs.py` — Every finished job, kept for «فعالیت»: what ran, for whom, how it went, its steps and its whole log. One file per run in data/runs/ plus a small index of the newest…
- `ig_score.py` — Scores for «پردازش»: who among a list's people matters most, and what each one is. Two moments: - before any profile is read, from the list itself (pre_score): public or…
- `ig_share.py` — Splitting the work between several copies of آباگرام (his rule, 2026-11-06: the project is copied to several computers, there is no shared database, and no person or…
- `ig_store.py` — هر آنچه دربارهٔ یک نفر ذخیره شده، یک پوشه برای هر نوع (posts، highlights، followers …).
- `ig_stories.py` — رییل‌های استوری: استوریِ فعال و آیتم‌های هایلایت از JSONِ داخلِ HTMLِ صفحه.
- `ig_trend.py` — خواندنِ ترند (نودِ NMarketing): پست‌های اخیرِ یک صفحه با عددهایشان از آنچه خواندنِ پروفایل قبلاً دارد.
- `ig_vpn.py` — دروازهٔ VPN دفتر (Xray Gateway، پورتالِ /me): ترافیکِ این کامپیوتر از کدام کشور خارج می‌شود و تغییرِ آن.
- `ig_xlsx.py` — نویسندهٔ ساده‌ی xlsx (بدونِ بستهٔ اضافه): یک برگهٔ راست‌به‌چپ با سرستونِ ثابت و فیلتر.
- `requirements-node.lock.txt` — Abagram on the NMarketing processing node: exact versions (the set the office copy runs with). Python 3.10-3.12, Windows.
- `requirements.txt` — وابستگی‌های پایتونِ اباگرام.

### `processing/abagram/static/`

- `app.js` — What each outcome means, in plain Persian. The raw Instagram text is shown next to it.
- `index.html` — صفحهٔ رابطِ وبِ اباگرام.
- `style.css` — سبکِ رابطِ وبِ اباگرام.

### `processing/abagram/static/css/`

- `*.css` ×27 — دارایی/داده (نمونه: `activity.css`، `activitypage.css`، `base.css`، …).

### `processing/abagram/static/fonts/`

- `OFL.txt` — ain under this license does not apply to any document created
- `*.woff2` ×1 — دارایی/داده (نمونه: `Vazirmatn-var.woff2`).

### `processing/abagram/static/js/core/`

- `api.js` — Talking to the local server (app.py). Never throws on HTTP errors; throws only when the server is unreachable.
- `dom.js` — Building DOM without HTML strings: Instagram's text can never run as markup.
- `format.js` — Persian numbers, dates and sizes. Every number the person reads goes through here.
- `jobs.js` — Starting reading jobs (each opens the Chromium window and asks Instagram), with their cost shown first.
- `livewindow.js` — Instagram's page of a login that waits for him, when Chromium has no window (the server). The page is shown here, live:
- `motion.js` — Motion that answers an action: open, close, move. Transform/opacity only; instant when reduced motion is asked.
- `overlay.js` — Dialogs, sheets, menus and confirms: scrim, Esc, focus trap, focus restore, page scroll lock.
- `router.js` — Hash routes: deep links and the back button work everywhere.
- `share.js` — «تقسیم کار» (Settings; server: ig_share.py): several copies of آباگرام on different computers split the work, and every page
- `store.js` — App state, events and the one poller of /api/status. Views subscribe; nothing else polls.
- `ui.js` — Small shared widgets. Their look lives in css/ui.css (and buttons/inputs in base.css).
- `zoom.js` — Every picture can be opened large. The viewer itself is the one from MIRA/Exhibition (js/vendor/viewer.js,

### `processing/abagram/static/js/`

- `main.js` — Boot: the shell, the routes, and which view shows where (page column, drawer panel, overlays on top).

### `processing/abagram/static/js/views/`

- `activity.js` — «فعالیت»: a page of its own. Everything the engine does, each one apart — the job running now, the queue's tasks, the jobs that
- `actmodel.js` — «فعالیت»: one list of everything the engine does — the job running now, the queue's tasks and the jobs that ended — and
- `carousel.js` — «آلبوم»: the slides of one post (pictures and videos), Instagram's carousel mirrored for RTL. The track follows the
- `comments.js` — «کامنت‌ها»: the comment rows under a post (Instagram's own rows, mirrored for RTL) and the «liked by» line.
- `exchange.js` — «تبادلِ JSON» (his order 2026-11-05): a page's whole JSON out — its profile, posts, highlights, its followers / following
- `gate.js` — «ورود به آباگرام» (his order 2026-11-05): the site's own door, shown before anything else loads. An AbaOne username and
- `home.js` — «خانه»: a stories tray of the newest saved profiles, then the paged list of every profile read so far.
- `jobbar.js` — The slim bar under a profile header while a reading job works on that person: what it does, its latest line,
- `login.js` — Login page: Instagram's centered card, mirrored for RTL. The password goes only into the /api/login body.
- `monitoring.js` — «مانیتورینگ»: the dashboard of the whole engine — what runs now, the queue, this hour's usage against the caps, the
- `monitors.js` — «رصدها»: the pages he watches. Each one had a full extraction (and its whole followers list, if he asked), then a check
- `notify.js` — News from the queue (a follow request accepted, a full extraction finished): a toast, a desktop notification when he
- `outcome.js` — The end of a reading job: what was saved (with a way to open it), or what went wrong and what to do next.
- `pagejobs.js` — Work on one page that runs through the queue: «استخراج کامل» (with its live progress card) and the follow request
- `people.js` — People dialog: followers, following, likers of a post and similar accounts — Instagram's list, mirrored.
- `post.js` — «پست»: Instagram's post viewer, mirrored for RTL. Desktop: one dialog with the media pane and the info pane side by
- `process.js` — «پردازش»: who among a page's followers matters most. Step 1 scores everyone from the saved list alone (public or private, a
- `profile-tabs.js` — Profile tabs: the posts grid, the reels grid and «about this account» (docs/ui/views.md#profile-tabs).
- `profile.js` — Profile page (#/u/<name>, /reels, /about): Instagram's profile header mirrored for RTL, the highlights tray and the
- `search.js` — «جستجو»: find a saved profile or read a new one from Instagram. A drawer beside the nav; a full page on phones.
- `settings.js` — «تنظیمات» (docs/ui/views.md → settings): session, limits, usage, connection, look, files.
- `shell.js` — The frame around every page: sidebar (desktop) / icon rail (tablet, or while a drawer is open) / phone top bar and
- `stories.js` — Story and highlight player (#/u/<name>/stories, #/u/<name>/hl/<id>): Instagram's full-screen viewer, mirrored for RTL.
- `vpn.js` — «VPN و نشانی» in settings: the office gateway's exit country for this computer = the address Instagram sees.

### `processing/abagram/tests/`

- `mock_ig.py` — آزمون‌ها: «mock ig» — A tiny stand-in for instagram.com, used only to test the login flow offline.
- `nm_fixture.py` — آزمون‌ها: «nm fixture» — Synthetic data in Abagram's own shapes (NMarketing node tests). Invented pages: no real person, no real post.
- `nm_node_e2e.py` — آزمون‌ها: «nm node e2e» — Node-mode end to end: the real Abagram (IGS_NODE_MODE=1) + the mock Instagram + the real abagram_jobs.scrape().
- `test_node_mode.py` — آزمون‌ها: «node mode» — IGS_NODE_MODE (NMarketing node): the key is the only door; /api/trend/<page> answers with the trend fields only. python tests/test_node_mode.py (needs fastapi, httpx,…
- `test_trend_unit.py` — آزمون‌ها: «trend unit» — ig_trend (NMarketing node): the recent posts of one page, nothing else. python tests/test_trend_unit.py

### `processing/assets/characters/presenter_f_01/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/characters/presenter_f_02/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/characters/presenter_m_01/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/environments/boutique/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/environments/home_living/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/environments/neon_stage/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/environments/open_air/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/environments/stage/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/environments/studio_warm/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/hdri/`

- `SOURCES.md` — HDRI lighting environments (Poly Haven, CC0)
- `*.hdr` ×4 — دارایی/داده (نمونه: `kloofendal_48d_partly_cloudy_puresky.hdr`، `photo_studio_loft_hall.hdr`، `studio_small_09.hdr`، …).

### `processing/assets/lighting/daylight_window/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/lighting/dramatic/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/lighting/golden_hour/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/lighting/hdri_daylight/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/lighting/hdri_loft/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/lighting/hdri_studio/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/lighting/hdri_sunset/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/lighting/neon_night/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/lighting/soft_beauty/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/lighting/studio_softbox/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/lighting/three_point/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/lighting/warm_store/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/motions/hand_on_chest/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/motions/idle/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/motions/look_at/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/motions/nod/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/motions/open_arms/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/motions/pick_up/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/motions/point_at/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/motions/present/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/motions/put_down/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/motions/rotate_show/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/motions/spray/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/motions/talk/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/motions/thumbs_up/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/motions/wave_hello/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/overlay_styles/clean/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/overlay_styles/luxury/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/products/box_package/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/products/can_drink/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/products/cream_jar/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/products/custom_model/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/products/logo_3d/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/products/material_object/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/products/perfume_bottle/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/products/phone_showcase/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/products/text_3d/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/render_profiles/animatic/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/render_profiles/high/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/render_profiles/preview/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/render_profiles/standard/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/render_profiles/ultra/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/shots/close_up/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/shots/logo_front/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/shots/medium/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/shots/medium_close/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/shots/phone_angle/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/shots/phone_front/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/shots/product_hero/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/shots/product_macro/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/shots/stage_hero/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/shots/stage_low/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/shots/stage_macro/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/shots/stage_wide/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/shots/three_quarter/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/shots/wide/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/voices/fa_female_nova/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/voices/fa_female_shimmer/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/voices/fa_male_echo/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/voices/fa_male_onyx/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/assets/voices/silent/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `processing/audio/`

- `tone_probe.py` — آزمونِ لحن روی همین سرورِ پردازش: یک جمله را با MOSS (یا با `--engine piper` با Piper) در چند لحن می‌سازد (`--fake` بدونِ مدل)؛ `--wait-idle` فقط وقتی عاملِ NM کاری ندارد اجرا می‌شود و با رسیدنِ کارِ مشتری کنار می‌رود (کدِ ۳، ادامه از همان ردیف)؛ ردیفِ `reference_file` برای نمونهٔ مرجعِ InstAI (۱۲/۲۰).
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `_common.py` — اسکلتِ مشترکِ کارگرهای صوتیِ GPU (MOSS-TTS و MOSS-SoundEffect).
- `acestep_server.py` — موسیقیِ پس‌زمینه با ACE-Step 1.5 از راهِ REST API خودش.
- `moss_sfx_server.py` — فضاسازی و جلوه‌های صوتی با MOSS-SoundEffect v2.0.
- `moss_tts_server.py` — گفتارِ فارسی و کلونِ صدا با MOSS-TTS-Realtime به‌همراهِ LoRA فارسی.

### `processing/downloads/`

- `control.json` — دادهٔ JSON (پیکربندی/دارایی).
- `depth.json` — دادهٔ JSON (پیکربندی/دارایی).
- `image.json` — دادهٔ JSON (پیکربندی/دارایی).
- `matting.json` — دادهٔ JSON (پیکربندی/دارایی).
- `multiangle.json` — دادهٔ JSON (پیکربندی/دارایی).
- `photo.json` — دادهٔ JSON (پیکربندی/دارایی).
- `upscale.json` — دادهٔ JSON (پیکربندی/دارایی).
- `video-extra.json` — دادهٔ JSON (پیکربندی/دارایی).
- `video.json` — دادهٔ JSON (پیکربندی/دارایی).
- `voice.json` — دادهٔ JSON (پیکربندی/دارایی).

### `processing/engine/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `run.py` — ورودیِ Blender: blender -b --python engine/run.py -- --mode render --compiled job/compiled.json --out job/

### `processing/engine/rigs/`

- `cmu.json` — دادهٔ JSON (پیکربندی/دارایی).
- `mixamo.json` — دادهٔ JSON (پیکربندی/دارایی).
- `mpfb_default.json` — دادهٔ JSON (پیکربندی/دارایی).

### `processing/engine/up3d_engine/`

- `__init__.py` — موتورِ UpMarket 3D داخلِ Blender. فقط «برنامهٔ اجرایی» (compiled) را اجرا می‌کند و تصمیم نمی‌گیرد.
- `anim.py` — هستهٔ انیمیشن: کانال‌های نرم + نوشتنِ سریعِ کلیدها.
- `bake.py` — پختن (bake): یک دور روی همهٔ فریم‌ها با اسکلتِ ارزیابی‌شده.
- `camera.py` — دوربین: هر شات یک دوربین با قاب‌بندی از manifest (ارتفاعِ قاب، نقطهٔ لنگر، لنز، دیافراگم) + حرکت (push_in، pull_out، orbit، crane، handheld، rack_focus…) + دنبال‌کردنِ…
- `characters.py` — فراهم‌کننده‌های کاراکتر.
- `clips.py` — منبعِ حرکتِ «کلیپ» (mocap: BVH / FBX) — بازهدف‌گیری (retarget) روی هر بازیگر.
- `ctx.py` — وضعیتِ مشترکِ ساختِ صحنه (برنامهٔ اجرایی، بازیگرها، محصول‌ها، نگه‌داشتن‌ها، گزارش).
- `environments.py` — محیط‌ها (رویه‌ای). اندازهٔ میز/پیشخوان از روی «سطح‌ها»ی manifest ساخته می‌شود، پس جای محصول و ارتفاعِ میز همیشه با هم می‌خوانند.
- `export.py` — خروجیِ سه‌بعدی برای «بازی/وب/نرم‌افزارِ دیگر»: GLB (وب، Unity، Godot، Unreal)، FBX، USD، BLEND.
- `face.py` — چهره: هماهنگیِ لب (ویسم‌ها)، حالتِ چهره، پلک‌زدن، ابرو و حرکتِ سرِ هم‌زمان با گفتار.
- `keys.py` — کلیدهای ویرایشگرِ آزاد داخلِ Blender: نمونه‌برداری در هر فریم + نوشتنِ کلید روی شیء.
- `lighting.py` — نورپردازی از روی manifest: هر نور = زاویه نسبت به سوژه و دوربین، فاصله، اندازه، توان، دمای رنگ. آسمان/محیط با HDRI (پیش‌فرض: HDRI های همراهِ Blender؛ ارتقا: HDRI ِ واقعی…
- `main.py` — نقطهٔ ورودِ موتور: برنامهٔ اجرایی (compiled.json) ⇐ صحنهٔ کامل ⇐ رندر / عکس / خروجیِ سه‌بعدی.
- `materials.py` — کتابخانهٔ موادِ PBR.
- `motions.py` — کتابخانهٔ حرکتِ رویه‌ای.
- `products.py` — محصول‌ها: ساختِ مدل، برچسب، نقطهٔ گرفتن، و چسباندن به دست.
- `render.py` — تنظیمِ رندر از روی «پروفایل» + تشخیصِ خودکارِ GPU + رندرِ فریم‌ها با گزارشِ پیشرفت.
- `rig.py` — ریگِ کنترلیِ بازیگر.
- `util.py` — کمک‌های مشترکِ موتور (داخلِ Blender).

### `processing/requirements.d/`

- `abagram.json` — دادهٔ JSON (پیکربندی/دارایی).
- `asr-gpu.json` — دادهٔ JSON (پیکربندی/دارایی).
- `asr-large.json` — دادهٔ JSON (پیکربندی/دارایی).
- `autoedit.json` — دادهٔ JSON (پیکربندی/دارایی).
- `blender-3d-presenters.json` — دادهٔ JSON (پیکربندی/دارایی).
- `blender-3d.json` — نصبِ Blender 4.5.14 روی نود؛ از sweep4 قلمِ `adopt` دارد: نصبِ قدیمیِ بی‌نشانگر که با اندازه، CRC32 و sha256 ِ `blender.exe` و چند فایل/پوشهٔ بستهٔ رسمی بخواند پذیرفته می‌شود و ۳۸۰ مگابایتِ دیگر دانلود نمی‌شود.
- `brandchar.json` — دادهٔ JSON (پیکربندی/دارایی).
- `crawl.json` — دادهٔ JSON (پیکربندی/دارایی).
- `crawl21.json` — دادهٔ JSON (پیکربندی/دارایی).
- `ffmpeg-nvenc.json` — دادهٔ JSON (پیکربندی/دارایی).
- `gpu-runtime.json` — دادهٔ JSON (پیکربندی/دارایی).
- `node-js.json` — دادهٔ JSON (پیکربندی/دارایی).
- `pron.json` — دادهٔ JSON (پیکربندی/دارایی).

### `processing/tests/`

- `test_abagram_jobs.py` — آزمون‌ها: «abagram jobs» — abagram_jobs.py (the Instagram reader of the node), without Instagram, without a browser and without internet: a fake Abagram HTTP server stands in for the service, fake…
- `test_agent_audio.py` — آزمون‌ها: «agent audio» — agent.py 1.7 GPU audio engines, without a GPU: the real worker scripts run in --fake mode (a test tone instead of a voice), ACE-Step's API is faked here, the site is…
- `test_agent_tone.py` — آزمون‌ها: «لحنِ صدا» در عاملِ گره — لیستِ سفیدِ فیلترِ مرجعِ هم‌لحن، ساختِ مرجعِ هم‌لحن با ffmpeg و رسیدنِ پارامترهای نمونه‌برداری (top_p، gap…) به کارگرِ MOSS؛ بدونِ GPU و مدل.
- `test_agent_commands.py` — آزمون‌ها: «agent commands» — agent 2.10: the panel's commands (status / update / restart / build / logs) through the heartbeat (2026-11-10).
- `test_agent_downloads.py` — آزمون‌ها: «agent downloads» — agent.py 2.6: downloads on a schedule, the durable-queue robustness, the numbers for the report page and the banner.
- `test_agent_ollama_pull.py` — agent.py `ollama.pull` (the panel's «دانلود مدل») against a fake Ollama server and a fake site (stdlib only).
- `test_agent_platform.py` — آزمون‌ها: «agent platform» — agent 2.11 end to end on the agent module: kinds advertised, device verdict in the finish meta, the outbox on a dead line, the panel command «bootstrap», autostart…
- `test_agent_service_start.py` — آزمون‌ها: «agent service start» — agent 2.8 (1405/08/17): services start through cmd.exe into a UTF-8 log, a .bat runs in its own folder, old UTF-16 logs read.
- `test_agent_setup.py` — agent.py 1.8: the voice-model switches, the benchmark («تست»), downloads asked from the panel, the background downloader and the start-up checklist - without a GPU (the…
- `test_agent_voice.py` — آزمون‌ها: «agent voice» — agent.py voice handlers against a fake PersianAiKit Voice server (stdlib only; runs on Windows and Linux).
- `test_asr_language.py` — آزمون‌ها: «asr language» — The node's speech language (review of 2026-11-13): Persian default, English, and "auto" (language detection).
- `test_asr_models.py` — آزمون‌ها: «asr models» — The node picks the best Whisper model it really has (agent 2.19) - Persian cuts and subtitles need better ears than `small`.
- `test_asr_pieces.py` — آزمونِ شنیدنِ تکه‌به‌تکه (`asr_pieces.py`): جای آرام بلند می‌شود و تکه‌ها سرِ مکث‌اند.
- `test_autoedit_manifest.py` — آزمون‌ها: «autoedit manifest» — The automatic video edit asks nothing of the node's owner (agent 2.11 platform).
- `test_autostart.py` — آزمون‌ها: «autostart» — agent 2.11: autostart.py - the user's Startup folder shortcut (no admin), idempotent, switch-off honoured.
- `test_bootstrap.py` — آزمون‌ها: «bootstrap» — agent 2.11: bootstrap.py - declarative, idempotent installs with fake installers (no network, no pip).
- `test_brandmark.py` — پاک کردنِ نشانِ برندی که مدلِ ویدیو روی لباس کشیده (brandmark.py): روی کلیپِ ساختگی، بی مدل و بی کارتِ گرافیک.
- `test_crawl21.py` — آزمون‌ها: «crawl21» — crawl21.run - the node side of the 21st.dev crawler: robots.txt rules, the crawl loop (with a fake Playwright), the agent handler, the install list and the automatic…
- `test_crawl_jobs.py` — آزمون‌ها: «crawl jobs» — crawl_jobs.py (the customer finder's node half), without a real browser and without the internet: a local web server stands in for the sites, a fake renderer stands in…
- `test_data_and_update.py` — آزمون‌ها: «data and update» — Agent 2.0: the data folder outside the code (nm_data.py), moving older copies' downloads into it, and the in-place update from the site (update.py) - with fake folder…
- `test_download_models.py` — آزمون‌ها: «download models» — download_models.py against a local fake internet (stdlib only; Windows and Linux).
- `test_edit_jobs.py` — آزمون‌ها: «edit jobs» — agent 2.2: the video editor's jobs on the node - edit.render (resumable download + upload, cache, NVENC -> CPU fallback, cancel, the Persian-title self-test, caps),…
- `test_edit_rvm.py` — آزمون‌ها: «edit rvm» — agent 2.5: Robust Video Matting on the node - the pure rules (downsample ratio, which Python, the manifest), the model fetch from the site (lazy, checked, resumable…
- `test_gpu.py` — آزمون‌ها: «gpu» — agent 2.11: gpu.py - GPU-first helpers (nvidia-smi samples, device verdict, ffmpeg NVENC choice, Ollama context size).
- `test_instai_jobs.py` — آزمون‌ها: «instai jobs» — instai_jobs.py (InstAI as a neighbour of the node): finding the folder, reading its state, updating an old folder by itself, starting it once, never touching a running…
- `test_instance_lock.py` — آزمون‌ها: «instance lock» — One agent per data folder. The second START.bat window must not become a second agent (two GPU jobs on a one-slot node, two installers in the same venvs ...) and must…
- `test_model_catalog_node.py` — آزمون‌ها: «model catalog node» — Model catalog on the node: the curated ComfyUI / Hugging Face manifests, the downloader's catalog features (`needs`, `aliases`, licence classes, --catalog, --status) and…
- `test_motion_jobs.py` — آزمون‌ها: «motion jobs» — motion_jobs.py (agent): the automatic, idempotent installer of the motion studio toolchain and the `motion.render` handler.
- `test_multiangle_audio_start.py` — آزمون‌ها: «multiangle audio start» — multiangle_engine.read_audio honours --start (review of 2026-11-13: the cut plan listened to the first seconds whatever --start said).
- `test_multiangle_core.py` — agent 2.11: the pure math of «چندزاویه» (multiangle_core.py): camera paths, crop windows, cut points, tracking, 2.5D warps.
- `test_multiangle_jobs.py` — «چندزاویه» on the node: the heartbeat keys, the automatic install, the engine command line, and the REAL engine on a tiny synthetic job.
- `test_nm_fetch.py` — آزمون‌ها: «nm fetch» — nm_fetch.py - the downloader every big download goes through: resume, growing waits, 30-minute patience, size + sha256. A local server plays the flaky site (cuts the…
- `test_node_readiness.py` — آزمون‌ها: «node readiness» — agent 2.23 - the owner's morning, node side: a standby window must not run old code after an update (found by the 11/13 review), and the shipped requirement files are…
- `test_ollama_stream.py` — آزمون‌ها: «ollama stream» — agent 2.11: streamed ollama.generate / ollama.chat against a fake Ollama that streams slowly, loads slowly, stalls or is down.
- `test_outbox.py` — آزمون‌ها: «outbox» — agent 2.11: a finished result is never lost to a bad line - outbox, resumable chunks, connectivity state, log spool.
- `test_photo_matting.py` — آزمون‌ها: «photo matting» — agent 2.7: photo.matting - u2netp / IS-Net / BiRefNet-lite on the node (photo_matting.py).
- `test_pron_jobs.py` — آزمون‌ها: «pron jobs» — pron_jobs.py (the pronunciation check on the node) without Piper, without Whisper, without a GPU: the two workers are replaced by fakes, the agent by a tiny stand-in.
- `test_pron_reconcile.py` — آزمون‌ها: «pron reconcile» — The node worker's copy of the Piper reconciliation must equal the site's (backend/services/audio/fa_pron/phones.py).
- `test_service_errors.py` — آزمون‌ها: «service errors» — A local service that IS running but answers slowly is reported as a read timeout («is running but did not answer within N s»), never as «not reachable» (that is only for…
- `test_product3d_jobs.py` — آزمون‌ها: «product3d jobs» — سمتِ گرهٔ «مدل سه‌بعدی از عکس»: ثبتِ انواعِ کار و heartbeat، کلیدِ امن، آمادگیِ موتورها، آزادسازیِ کارت (MANAGER یا Ollama ِ مستقیم)، ردِ کارِ ساخت پیش از آمادگی/بی‌تأییدِ قلمرو، نگه‌داشتنِ N مدل، حذفِ یک مدل.
- `test_up3d_jobs.py` — آزمون‌ها: «up3d jobs» — agent 2.12: up3d_jobs.py - the 3D video engine (Blender / Cycles) as the compute job `up3d.render`.

### `processing/tools/PersianAiKit/Photo/`

- `.gitignore` — نادیده‌گرفتنِ خروجیِ ساختِ .NET در کیتِ عکس.
- `AI.md` — ویرایش با هوشِ مصنوعیِ بینا (کم‌هزینه)
- `FEATURES.md` — ابزارهای ویرایشگرِ عکس
- `PersianAiKit.Photo.sln` — پروژهٔ .NET (ساختِ کیتِ هوشِ فارسی).
- `README.md` — ویرایشگرِ عکس (PersianAiKit.Photo)
- `Run-SelfTest.bat` — Photo editor - install self-test (light: under 1 GB RAM, about 15 seconds)
- `Run-Server.bat` — Photo editor (PersianAiKit.Photo) - web editor + HTTP API for other programs and AI (http://localhost:5670)

### `processing/tools/PersianAiKit/Photo/research/`

- `EditPhoto.txt` — # ۰. عکس از نگاه فتوشاپ
- `Photoshop_Features_FA.xlsx` — جدولِ پژوهشیِ قابلیت‌های ادیتورِ عکس (مرجعِ توسعه؛ فایلِ اکسل).
- `idea-store-photos.txt` — یادداشتِ ایده‌های عکسِ فروشگاهی (پژوهش).

### `processing/tools/PersianAiKit/Photo/samples/`

- `*.jpg` ×2 — دارایی/داده (نمونه: `desk.jpg`، `pliers.jpg`).
- `*.png` ×1 — دارایی/داده (نمونه: `pliers.mask-birefnet.png`).

### `processing/tools/PersianAiKit/Photo/src/PersianAiKit.Photo.SelfTest/`

- `PersianAiKit.Photo.SelfTest.csproj` — پروژهٔ .NET (ساختِ کیتِ هوشِ فارسی).
- `Program.cs` — آزمونِ نصبِ ویرایشگرِ عکس — روی همین ماشین، سبک (زیرِ ۱GB حافظه):

### `processing/tools/PersianAiKit/Photo/src/PersianAiKit.Photo.Server/`

- `PersianAiKit.Photo.Server.csproj` — پروژهٔ .NET (ساختِ کیتِ هوشِ فارسی).
- `Program.cs` — سرویسِ HTTPِ ویرایشگرِ عکس (PersianAiKit.Photo) — «فوتوشاپِ وب» در / و همان ابزارها برای هر برنامه و هر هوشِ مصنوعی:
- `appsettings.json` — دادهٔ JSON (پیکربندی/دارایی).

### `processing/tools/PersianAiKit/Photo/src/PersianAiKit.Photo.Server/wwwroot/`

- `app.css` — ویرایشگرِ عکس — زمینهٔ خاکستریِ خنثی (مثلِ فتوشاپ/لایت‌روم) تا چشم رنگ را درست ببیند
- `app.js` — ویرایشگرِ عکس — «فوتوشاپِ وب».
- `index.html` — صفحهٔ وبِ سرورِ داخلیِ کیتِ عکس.

### `processing/tools/PersianAiKit/Photo/src/PersianAiKit.Photo/Ai/`

- `OnnxModels.cs` — پایهٔ مدل‌های ONNX: بارِ تنبل (اولین استفاده)، یک اجرا در هر لحظه.
- `SystemMemory.cs` — حافظهٔ آزادِ دستگاه — پیش از اجرای مدلِ سنگین وارسی می‌شود تا کامپیوتر قفل نکند.
- `VisionAgent.cs` — تنظیماتِ ویرایشگرِ هوشمند. هر سرویسِ سازگار با OpenAI که عکس می‌پذیرد (OpenRouter، AvalAI، LM Studio، Ollama، …).

### `processing/tools/PersianAiKit/Photo/src/PersianAiKit.Photo/Engine/`

- `Analysis.cs` — اندازه‌گیری‌های یک عکس — برای تنظیمِ خودکار و برای هوشِ مصنوعی (متنِ کوتاه به‌جای عکسِ بزرگ ⇒ ارزان‌تر).
- `ColorOps.cs` — وایبرنس، اشباع، رنگ‌به‌رنگ (HSL) و رنگ‌دهیِ سایه/روشنی — هر پیکسل در فضای HSV.
- `Detail.cs` — نویزگیری (روشنایی: Non-Local Means؛ رنگ: صاف کردنِ لبه‌آگاهِ کانال‌های a و b) و شارپ (ماسکِ غیرشارپ روی روشنایی).
- `Geometry.cs` — اصلاحِ لنز (اعوجاج، تاریکیِ گوشه)، چرخش (با بزرگ‌نماییِ خودکار تا گوشهٔ خالی نماند)، برش و قرینه — روی رنگ و شفافیت با هم.
- `Local.cs` — کارهای «محلی» و لبه‌آگاه: روشنی‌ها/سایه‌ها، بافت و وضوح، مه‌زدایی. شعاع‌ها به نسبتِ اندازهٔ عکس‌اند ⇒ پیش‌نمایش و خروجی یکی.
- `Matte.cs` — گزارشِ تمیزیِ لبه بعد از حذفِ پس‌زمینه.
- `Output.cs` — آخرِ کار: تمیزکاریِ لبهٔ کالا، بزرگ‌نماییِ هوشمند، قابِ مربعِ فروشگاه، تغییرِ اندازه، و در آخر گذاشتن روی رنگِ تازه (با سایه) و شارپِ نهایی.
- `PhotoEngine.cs` — اجرای «نسخهٔ ویرایش» روی عکس. ترتیب مثلِ Camera Raw است (هر مرحله روی خروجیِ قبلی):
- `PhotoImage.cs` — عکس در حینِ کار: رنگ به‌صورتِ BGRِ اعشاری (۰ تا ۱) و در صورتِ وجود، شفافیت (۰ تا ۱).
- `Px.cs` — کارهای پیکسلیِ سریع (حلقهٔ موازی روی سطرها) و فیلترهای پایه.
- `QuickMatte.cs` — نتیجهٔ حذفِ سبکِ پس‌زمینه: ماسک (۰ تا ۱، اندازهٔ خودِ عکس)، اطمینان (۰ تا ۱) و توضیحِ فارسی.
- `Tone.cs` — تعادلِ سفیدی، نوردهی و همهٔ منحنی‌های سراسری (سطوح، سفید/سیاه، کنتراست، روشنیِ میانه، منحنیِ تُن).

### `processing/tools/PersianAiKit/Photo/src/PersianAiKit.Photo/`

- `FeatureDoc.cs` — ساختنِ FEATURES.md از روی <see cref="ToolCatalog"/> (همان منبعِ صفحه و ابزارهای هوشِ مصنوعی) + جدولِ پوششِ ۶۲ قابلیتِ
- `PersianAiKit.Photo.csproj` — پروژهٔ .NET (ساختِ کیتِ هوشِ فارسی).
- `PhotoModels.cs` — جای مدل‌های هوشِ مصنوعی:
- `PhotoService.cs` — یک عکس در کتابخانه: فایلِ اصلی (دست‌نخورده) + نسخهٔ ویرایش + ماسکِ پس‌زمینه (اگر ساخته شده).
- `Presets.cs` — یک «فیلتر» (پریست): نسخهٔ ویرایشِ آماده که روی نسخهٔ فعلی می‌نشیند.
- `Recipe.cs` — «نسخهٔ ویرایش»: همهٔ تنظیم‌های یک عکس، غیرمخرب (عکسِ اصلی دست نمی‌خورد). همین JSON را صفحهٔ وب می‌سازد،
- `ToolCatalog.cs` — یک لغزنده: کلید در recipe.adjust، بازه، پیش‌فرض و توضیحِ فارسی (برای صفحه، هوشِ مصنوعی و سند).

### `processing/tools/PersianAiKit/Photo/tools/`

- `Download-Models.ps1` — Download the photo models again (new computer, or the models folder was deleted). Needs internet.

### `processing/tools/PersianAiKit/Video/`

- `.gitignore` — نادیده‌گرفتنِ خروجیِ ساختِ .NET در کیتِ ویدیو.
- `AI.md` — ویرایشِ ویدیو با هوشِ مصنوعیِ بینا (کم‌هزینه)
- `FEATURES.md` — ابزارهای ویرایشگرِ ویدیو
- `PersianAiKit.Video.sln` — پروژهٔ .NET (ساختِ کیتِ هوشِ فارسی).
- `README.md` — ویرایشگرِ ویدیو (PersianAiKit.Video)
- `Run-SelfTest.bat` — Video editor - install self-test (light: tiny synthetic clips, about 30 seconds, under 200 MB RAM)
- `Run-Server.bat` — Video editor (PersianAiKit.Video) - web editor + HTTP API for other programs and AI (http://localhost:5680)

### `processing/tools/PersianAiKit/Video/research/`

- `EditVideo.txt` — ## ۰. مفاهیم پایه
- `Premiere_Features_FA.xlsx` — جدولِ پژوهشیِ قابلیت‌های ادیتورِ ویدیو (مرجعِ توسعه؛ فایلِ اکسل).

### `processing/tools/PersianAiKit/Video/samples/`

- `*.mp4` ×1 — دارایی/داده (نمونه: `demo.mp4`).

### `processing/tools/PersianAiKit/Video/src/PersianAiKit.Video.SelfTest/`

- `PersianAiKit.Video.SelfTest.csproj` — پروژهٔ .NET (ساختِ کیتِ هوشِ فارسی).
- `Program.cs` — آزمونِ نصبِ ویرایشگرِ ویدیو — روی همین ماشین، سبک (کلیپ‌های ساختگیِ ۱ تا ۶ ثانیه‌ای، ۳۲۰ پیکسل):

### `processing/tools/PersianAiKit/Video/src/PersianAiKit.Video.Server/`

- `PersianAiKit.Video.Server.csproj` — پروژهٔ .NET (ساختِ کیتِ هوشِ فارسی).
- `Program.cs` — سرویسِ HTTPِ ویرایشگرِ ویدیو (PersianAiKit.Video) — «پریمیرِ وب» در / و همان ابزارها برای هر برنامه و هر هوشِ مصنوعی:
- `appsettings.json` — دادهٔ JSON (پیکربندی/دارایی).

### `processing/tools/PersianAiKit/Video/src/PersianAiKit.Video.Server/wwwroot/`

- `app.css` — ویرایشگرِ ویدیو — زمینهٔ خاکستریِ خنثی (مثلِ پریمیر) تا چشم رنگ را درست ببیند
- `app.js` — ویرایشگرِ ویدیو — «پریمیرِ وب».
- `index.html` — صفحهٔ وبِ سرورِ داخلیِ کیتِ ویدیو.

### `processing/tools/PersianAiKit/Video/src/PersianAiKit.Video/Ai/`

- `VisionAgent.cs` — تنظیماتِ ویرایشگرِ هوشمند. هر سرویسِ سازگار با OpenAI که عکس می‌پذیرد (OpenRouter، LM Studio، Ollama، …).

### `processing/tools/PersianAiKit/Video/src/PersianAiKit.Video/Engine/`

- `Analysis.cs` — اندازه‌گیری‌های یک ویدیو — برای تنظیمِ خودکار و برای هوشِ مصنوعی (متنِ کوتاه به‌جای فیلم ⇒ ارزان).
- `ColorLut.cs` — همهٔ ابزارهای «نقطه‌ای»ِ رنگ و نور (تعادلِ سفیدی، نوردهی، روشنی‌ها/سایه‌ها، سطوح، کنتراست، منحنی‌ها، HSL، وایبرنس، اشباع، رنگ‌دهی،
- `FFmpegTool.cs` — نتیجهٔ یک اجرای ffmpeg/ffprobe.
- `FilterGraph.cs` — نتیجهٔ پاسِ اولِ loudnorm (برای هم‌سطح‌سازیِ دقیق و خطی در پاسِ دوم).
- `MediaInfo.cs` — مشخصاتِ یک فایلِ ویدیو از ffprobe. عرض و ارتفاع «نمایشی»اند (چرخشِ گوشی حساب شده — ffmpeg هنگامِ خواندن خودش می‌چرخاند).

### `processing/tools/PersianAiKit/Video/src/PersianAiKit.Video/`

- `FeatureDoc.cs` — ساختنِ FEATURES.md از روی <see cref="ToolCatalog"/> و <see cref="Presets"/> (همان منبعِ صفحه و هوشِ مصنوعی)
- `PersianAiKit.Video.csproj` — پروژهٔ .NET (ساختِ کیتِ هوشِ فارسی).
- `Presets.cs` — یک «پریست»: نسخهٔ آماده که روی نسخهٔ فعلی می‌نشیند.
- `ToolCatalog.cs` — یک لغزنده: کلید در recipe.adjust، بازه، پیش‌فرض، توضیحِ فارسی و معادلِ پریمیر (برای صفحه، هوشِ مصنوعی و سند).
- `VideoRecipe.cs` — «نسخهٔ ویرایشِ ویدیو»: همهٔ تنظیم‌های یک کلیپ، غیرمخرب (فایلِ اصلی دست نمی‌خورد). همین JSON را صفحهٔ وب می‌سازد،
- `VideoService.cs` — یک ویدیو در کتابخانه: فایلِ اصلی (دست‌نخورده) + مشخصات.

### `processing/tools/PersianAiKit/Video/tools/`

- `Install-FFmpeg.ps1` — Install FFmpeg (the video engine) - needs internet. Everything in this project runs through ffmpeg.exe / ffprobe.exe.

### `processing/tools/PersianAiKit/Voice/`

- `.gitignore` — نادیده‌گرفتنِ خروجیِ ساختِ .NET در کیتِ صدا.
- `PersianAiKit.Voice.sln` — پروژهٔ .NET (ساختِ کیتِ هوشِ فارسی).
- `README.md` — صدای فارسی (PersianAiKit.Voice)
- `Run-SelfTest.bat` — Persian voice - install self-test: text tools, text-to-speech, speech-to-text
- `Run-Server.bat` — Persian voice (PersianAiKit.Voice) - HTTP server + test page (http://localhost:5600)
- `Setup-Voice.bat` — PersianAiKit - install the voice service (natural voices, voice cloning, sound of anything). Guide: VOICE-SETUP.md
- `VOICE-SETUP.md` — راهنمای صدا: گفتارِ طبیعی، کلونِ صدا و صدای هر چیز

### `processing/tools/PersianAiKit/Voice/samples/voice/`

- `README.txt` — توضیحِ نمونه‌های صدا.
- `*.wav` ×11 — دارایی/داده (نمونه: `natural-amir.wav`، `natural-arash.wav`، `natural-bahram.wav`، …).

### `processing/tools/PersianAiKit/Voice/src/PersianAiKit.Voice.SelfTest/`

- `PersianAiKit.Voice.SelfTest.csproj` — پروژهٔ .NET (ساختِ کیتِ هوشِ فارسی).
- `Program.cs` — آزمونِ نصبِ پروژهٔ صدا — روی همین ماشین: ابزارهای متن، متن ⇒ گفتار (Piper)، گفتار ⇒ متن (Vosk)

### `processing/tools/PersianAiKit/Voice/src/PersianAiKit.Voice.Server/`

- `PersianAiKit.Voice.Server.csproj` — پروژهٔ .NET (ساختِ کیتِ هوشِ فارسی).
- `Program.cs` — سرویسِ HTTPِ صدای فارسی (PersianAiKit.Voice) — برای هر زبانی (PHP، Python، Node، C#، …) + صفحهٔ آزمایش در /
- `SelfSignedCert.cs` — گواهیِ خودامضای https برای شبکهٔ داخلی. چرا: مرورگرِ گوشی میکروفون و دوربین را فقط در «محیطِ امن» می‌دهد (https یا localhost).
- `VoiceGateway.cs` — پلِ کیت به سرویسِ صدای پایتونی (voice/gateway.py): گفتارِ طبیعی، کلونِ صدا، صدای هر چیز — VOICE-SETUP.md.
- `appsettings.json` — دادهٔ JSON (پیکربندی/دارایی).

### `processing/tools/PersianAiKit/Voice/src/PersianAiKit.Voice.Server/wwwroot/`

- `index.html` — صفحهٔ وبِ سرورِ داخلیِ کیتِ صدا.
- `persian-voice.js` — PersianVoice — کلاینتِ مرورگر برای سرویسِ صدای فارسی (پروژهٔ Voice؛ بی‌وابستگی؛ در هر صفحه‌ای کپی و استفاده کنید).

### `processing/tools/PersianAiKit/Voice/src/PersianAiKit.Voice/Asr/`

- `VoskAsr.cs` — <param name="Text">متنِ شنیده‌شده (بی‌نقطه‌گذاری؛ عددها با حروف — برای رقم <see cref="Text.PersianText.WordsToDigits"/>).</param>
- `WavFile.cs` — خواندن و ساختنِ WAVِ PCMِ ۱۶بیتی — بی‌کتابخانه.

### `processing/tools/PersianAiKit/Voice/src/PersianAiKit.Voice/`

- `PersianAiKit.Voice.csproj` — پروژهٔ .NET (ساختِ کیتِ هوشِ فارسی).
- `VoiceModels.cs` — جای مدل‌های صدا. ساختارِ پوشهٔ models:

### `processing/tools/PersianAiKit/Voice/src/PersianAiKit.Voice/Text/`

- `PersianText.cs` — ابزارهای متنِ فارسی که هر سه بخش لازم دارند:

### `processing/tools/PersianAiKit/Voice/src/PersianAiKit.Voice/Tts/`

- `PiperTts.cs` — مسیرِ piper.exe (در پوشه‌اش espeak-ng-data و dllها هم باید باشند).

### `processing/tools/PersianAiKit/Voice/tools/`

- `Download-Models.ps1` — Download the base voice models again (new computer, or the models folder was deleted). Needs internet.
- `download_voice_models.py` — دانلودِ مدل‌های صدای PersianAiKit (راهنما: VOICE-SETUP): برنامه‌ریزی، دانلودِ ادامه‌پذیر و بررسیِ sha256.
- `voice-clone-script-fa.txt` — متنِ خواندن برای کلونِ صدا (VOICE-SETUP.md بخشِ ۶)

### `processing/tools/PersianAiKit/Voice/voice/`

- `config.example.json` — دادهٔ JSON (پیکربندی/دارایی).
- `gateway.py` — دروازهٔ HTTPِ سرویسِ صدا: tts و sfx، بانکِ صدا، سنجشِ کیفیت (WER) و اتصال به موتورها.
- `requirements.txt` — PersianAiKit voice service - light tier (CPU). Python 3.10-3.13 (ai-edge-litert on Windows: x64 only).
- `sfx_glossary_fa.json` — دادهٔ JSON (پیکربندی/دارایی).

### `processing/tools/PersianAiKit/Voice/voice/engines/`

- `__init__.py` — بستهٔ پایتون «engines» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `pocket.py` — موتورِ تبدیلِ متن به گفتارِ Pocket با کلونِ صدا از نمونهٔ مرجع (آماده‌سازیِ مرجع، سکوت‌بُری، synthesize).
- `sfx.py` — تولیدِ جلوه‌های صوتی: StableAudioSfx، اجراکننده و مترجمِ پرامپتِ فارسی به انگلیسی.
- `textfa.py` — نرمال‌سازیِ متنِ فارسی برای گفتار: عدد به حروف، رشته‌های لاتین، جمله‌بندی.
- `wavio.py` — خواندن/نوشتن/نمونه‌برداریِ دوبارهٔ فایل‌های WAV.

### `processing/tools/PersianAiKit/Voice/voice/engines/sa3/`

- `LICENSE` — مجوزِ موتورِ صدای sa3.
- `__init__.py` — بستهٔ پایتون «sa3» (فایلِ خالی؛ فقط برای شناساییِ پوشه به‌عنوان package).
- `pipeline.py` — خطِ تولیدِ صدای Stable Audio 3: توکنایزر، رمزگذارِ متن (T5Gemma)، DiT و نمونه‌برداری با زمان‌بندیِ pingpong.
- `rung_decoder.py` — رمزگشایِ پله‌ایِ SAME-L با یک فایل tflite چندامضایی (زیرگراف‌های ایستا برای rungهای ۱۶ تا ۲۵۶).

### `processing/tools/PersianAiKit/Voice/voice/voices/`

- `mana-cc0.txt` — یادداشتِ مجوزِ CC0 ِ صدای «mana».
- `voices.json` — دادهٔ JSON (پیکربندی/دارایی).
- `*.wav` ×9 — دارایی/داده (نمونه: `mana-cc0.wav`، `piper-amir.wav`، `piper-ganji.wav`، …).

### `processing/up3d/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `__init__.py` — UpMarket 3D — هستهٔ مستقل از موتور.
- `__main__.py` — اجرای مستقیمِ بستهٔ up3d (python -m up3d) که به cli.main می‌رود. استفاده‌کننده: (importِ ایستا یافت نشد؛ نقطهٔ ورود/اجرای مستقیم، یا با نامِ رشته‌ای فراخوانی می‌شود).
- `assemble.py` — مونتاژِ نهایی با FFmpeg: ویدئوی رندرشده + گفتار (هر جمله سرِ زمانش) + موسیقی (زیرِ گفتار آرام می‌شود) + نوشته‌ها با محو شدنِ نرم ⇐ MP4 (H.264 + AAC، آمادهٔ…
- `assets.py` — دفترِ دارایی‌ها.
- `blender.py` — اجرای موتورِ Blender (بی‌مانیتور) و خواندنِ پیشرفت.
- `cli.py` — خطِ فرمان: python -m up3d <فرمان>
- `client.py` — کلاینتِ HTTP ِ پنل (فقط کتابخانهٔ استاندارد؛ روی کارگرِ ویندوز هم بی‌نصبِ اضافه کار می‌کند).
- `compiler.py` — سندِ صحنه ⇐ برنامهٔ اجرایی (compiled).
- `director.py` — کارگردانِ هوشِ مصنوعی.
- `fatext.py` — نوشتنِ متنِ فارسی روی تصویر (چسبیدنِ حروف + راست‌به‌چپ).
- `keys.py` — کلیدهای ویرایشگرِ آزاد (ویرایشگرِ صحنهٔ پنل) — ریاضیِ مشترکِ نمونه‌برداری.
- `labels.py` — برچسبِ محصول: نام، برند، رنگ و عکسِ کاربر ⇐ یک تصویر که روی بدنهٔ مدلِ سه‌بعدی می‌نشیند.
- `lipsync.py` — هماهنگیِ لب برای فارسی.
- `overlays.py` — نوشته‌های روی تصویر (عنوان، زیرنویسِ گفتار، دعوت به خرید، قیمت، نشان) ⇐ PNG ِ شفافِ هم‌اندازهٔ ویدئو. مونتاژ (assemble) هر کدام را در بازهٔ زمانی‌اش با محو شدنِ نرم روی…
- `packs.py` — بسته‌های دارایی (asset packs) — افزودنِ محیط/صحنه، شخص، حرکت، محصول، نور و نمای دوربین بی‌نوشتنِ کد.
- `paths.py` — مسیرها. همه از ریشهٔ پروژه یا متغیرهای محیطی؛ روی لینوکس و ویندوز یکسان.
- `pipeline.py` — خطِ تولید. دو نیمه دارد تا رندرِ سنگین روی هر کارگری (سرور یا PC با GPU) اجرا شود:
- `probe_gpu.py` — آزمونِ «Cycles کارتِ گرافیک را می‌بیند؟» (موتورِ ۱٫۳؛ فقط کتابخانهٔ استاندارد).
- `qc.py` — کنترلِ کیفیتِ خودکار.
- `scene.py` — سندِ صحنه — قراردادِ مشترک.
- `screens.py` — صفحهٔ نمونهٔ اپلیکیشن برای گوشیِ نمایش (موتورِ ۱٫۳).
- `sdk.py` — ساختِ صحنه با کد (SDK).
- `templates.py` — قالب‌های قاعده‌محور: از «خلاصهٔ کار» (brief) بی‌نیاز به هوشِ مصنوعی یک سندِ صحنهٔ معتبر می‌سازند. کارگردانِ AI هم وقتی مدل در دسترس نیست یا خروجی‌اش رد شد، به همین‌ها…
- `templates_ad.py` — قالب‌های تبلیغاتیِ آماده (موتورِ ۱٫۳): بی‌مجری، بی‌صدای راوی، با استیجِ محصول، نورِ حرفه‌ای و دوربینِ سینمایی.
- `text3d.py` — متن و لوگوی سه‌بعدی (موتورِ ۱٫۳).
- `tts.py` — متن ⇐ گفتار. فراهم‌کننده‌ها قابلِ تعویض‌اند و خروجیِ همه یک فایلِ WAV است.
- `validate.py` — وارسیِ سندِ صحنه + گرافِ حرکت + ترمیمِ خودکار.
- `worker.py` — کارگرِ رندر. روی سرور (اولویتِ پایین) یا هر کامپیوترِ دیگری (مثلاً PC با RTX) اجرا می‌شود، از پنل کار می‌گیرد، Blender را اجرا می‌کند و خروجی را برمی‌گرداند.

### `processing/upmarket_comfyui_flask/`

- `README_FA.md` — UpMarket AI Studio — پنل Flask برای ComfyUI
- `START_UPMARKET.bat` — راه‌اندازِ پلِ ComfyUI + Flask (نسخهٔ قدیمی‌ترِ رابطِ نود).
- `app.py` — سرورِ Flaskِ پلِ ComfyUI: ارسالِ کار، پایشِ خروجی و تبدیلِ workflow گرافیکی به API.
- `config.json` — دادهٔ JSON (پیکربندی/دارایی).
- `profiles.json` — دادهٔ JSON (پیکربندی/دارایی).
- `requirements.txt` — وابستگی‌های پایتونِ پلِ ComfyUI/Flask.

### `processing/upmarket_comfyui_flask/static/`

- `style.css` — سبکِ رابطِ پلِ ComfyUI/Flask.

### `processing/upmarket_comfyui_flask/templates/`

- `index.html` — صفحهٔ اصلیِ رابطِ پلِ ComfyUI/Flask.
- `settings.html` — صفحهٔ تنظیماتِ پلِ ComfyUI/Flask (آپلودِ workflow ِ تصویر/ویدیو).

### `processing/upmarket_comfyui_flask/workflows/`

- `README.txt` — راهنمای گذاشتنِ workflow های ComfyUI (Save API Format) و تنظیمِ شناسهٔ نودها.
- `image_api.json` — دادهٔ JSON (پیکربندی/دارایی).
- `image_edit_api.json` — دادهٔ JSON (پیکربندی/دارایی).
- `video_api.json` — دادهٔ JSON (پیکربندی/دارایی).

### `processing/upmarket_comfyui_flask/workflows/source_graphs/`

- `First image.json` — دادهٔ JSON (پیکربندی/دارایی).
- `First_image_edit_with_input.json` — دادهٔ JSON (پیکربندی/دارایی).
- `wan22_14B_i2v_simple.json` — دادهٔ JSON (پیکربندی/دارایی).

## up3d-engine — هستهٔ ویدیوی سه‌بعدی


### `up3d-engine/`

- `README.md` — UpMarket 3D — موتورِ ساختِ ویدئوی تبلیغاتیِ سه‌بعدی با هوشِ مصنوعی
- `requirements-worker.txt` — کارگرِ رندر به هیچ بستهٔ پایتونیِ بیرونی نیاز ندارد (فقط Python 3.10+ و Blender 4.5 LTS).
- `up3d.sh` — مدیریتِ UpMarket 3D روی سرور: `install|start|stop|restart|status|logs` (venv، وابستگی، مهاجرت، سرویس‌ها).

### `up3d-engine/assets/characters/presenter_f_01/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).

### `up3d-engine/assets/characters/presenter_f_02/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).

### `up3d-engine/assets/characters/presenter_m_01/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).

### `up3d-engine/assets/environments/boutique/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).

### `up3d-engine/assets/environments/home_living/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).

### `up3d-engine/assets/environments/neon_stage/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).

### `up3d-engine/assets/environments/open_air/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).

### `up3d-engine/assets/environments/stage/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).

### `up3d-engine/assets/environments/studio_warm/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).

### `up3d-engine/assets/fonts/`

- `OFL.txt` — ain under this license does not apply to any document created
- `*.ttf` ×4 — دارایی/داده (نمونه: `Vazirmatn-Black.ttf`، `Vazirmatn-Bold.ttf`، `Vazirmatn-Medium.ttf`، …).

### `up3d-engine/assets/hdri/`

- `SOURCES.md` — HDRI lighting environments (Poly Haven, CC0)
- `*.hdr` ×4 — دارایی/داده (نمونه: `kloofendal_48d_partly_cloudy_puresky.hdr`، `photo_studio_loft_hall.hdr`، `studio_small_09.hdr`، …).

### `up3d-engine/assets/lighting/daylight_window/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).

### `up3d-engine/assets/lighting/dramatic/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).

### `up3d-engine/assets/lighting/golden_hour/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).

### `up3d-engine/assets/lighting/hdri_daylight/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).

### `up3d-engine/assets/lighting/hdri_loft/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).

### `up3d-engine/assets/lighting/hdri_studio/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).

### `up3d-engine/assets/lighting/hdri_sunset/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).

### `up3d-engine/assets/lighting/neon_night/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).

### `up3d-engine/assets/lighting/soft_beauty/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).

### `up3d-engine/assets/lighting/studio_softbox/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).

### `up3d-engine/assets/lighting/three_point/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).

### `up3d-engine/assets/lighting/warm_store/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).

### `up3d-engine/assets/motions/hand_on_chest/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).
- `*.mp4` ×1 — دارایی/داده (نمونه: `preview.mp4`).

### `up3d-engine/assets/motions/idle/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).
- `*.mp4` ×1 — دارایی/داده (نمونه: `preview.mp4`).

### `up3d-engine/assets/motions/look_at/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).
- `*.mp4` ×1 — دارایی/داده (نمونه: `preview.mp4`).

### `up3d-engine/assets/motions/nod/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).
- `*.mp4` ×1 — دارایی/داده (نمونه: `preview.mp4`).

### `up3d-engine/assets/motions/open_arms/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).
- `*.mp4` ×1 — دارایی/داده (نمونه: `preview.mp4`).

### `up3d-engine/assets/motions/pick_up/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).
- `*.mp4` ×1 — دارایی/داده (نمونه: `preview.mp4`).

### `up3d-engine/assets/motions/point_at/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).
- `*.mp4` ×1 — دارایی/داده (نمونه: `preview.mp4`).

### `up3d-engine/assets/motions/present/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).
- `*.mp4` ×1 — دارایی/داده (نمونه: `preview.mp4`).

### `up3d-engine/assets/motions/put_down/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).
- `*.mp4` ×1 — دارایی/داده (نمونه: `preview.mp4`).

### `up3d-engine/assets/motions/rotate_show/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).
- `*.mp4` ×1 — دارایی/داده (نمونه: `preview.mp4`).

### `up3d-engine/assets/motions/spray/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).
- `*.mp4` ×1 — دارایی/داده (نمونه: `preview.mp4`).

### `up3d-engine/assets/motions/talk/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).
- `*.mp4` ×1 — دارایی/داده (نمونه: `preview.mp4`).

### `up3d-engine/assets/motions/thumbs_up/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).
- `*.mp4` ×1 — دارایی/داده (نمونه: `preview.mp4`).

### `up3d-engine/assets/motions/wave_hello/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).
- `*.mp4` ×1 — دارایی/داده (نمونه: `preview.mp4`).

### `up3d-engine/assets/overlay_styles/clean/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `up3d-engine/assets/overlay_styles/luxury/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `up3d-engine/assets/products/box_package/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).

### `up3d-engine/assets/products/can_drink/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).

### `up3d-engine/assets/products/cream_jar/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).

### `up3d-engine/assets/products/custom_model/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `up3d-engine/assets/products/logo_3d/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).

### `up3d-engine/assets/products/material_object/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).

### `up3d-engine/assets/products/perfume_bottle/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).

### `up3d-engine/assets/products/phone_showcase/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).

### `up3d-engine/assets/products/text_3d/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).

### `up3d-engine/assets/render_profiles/animatic/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `up3d-engine/assets/render_profiles/high/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `up3d-engine/assets/render_profiles/preview/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `up3d-engine/assets/render_profiles/standard/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `up3d-engine/assets/render_profiles/ultra/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `up3d-engine/assets/shots/close_up/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).

### `up3d-engine/assets/shots/logo_front/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).

### `up3d-engine/assets/shots/medium/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).

### `up3d-engine/assets/shots/medium_close/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).

### `up3d-engine/assets/shots/phone_angle/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).

### `up3d-engine/assets/shots/phone_front/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).

### `up3d-engine/assets/shots/product_hero/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).

### `up3d-engine/assets/shots/product_macro/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).

### `up3d-engine/assets/shots/stage_hero/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).

### `up3d-engine/assets/shots/stage_low/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).

### `up3d-engine/assets/shots/stage_macro/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).

### `up3d-engine/assets/shots/stage_wide/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).

### `up3d-engine/assets/shots/three_quarter/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).

### `up3d-engine/assets/shots/wide/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.jpg` ×1 — دارایی/داده (نمونه: `thumbnail.jpg`).

### `up3d-engine/assets/voices/fa_female_nova/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `up3d-engine/assets/voices/fa_female_shimmer/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `up3d-engine/assets/voices/fa_male_echo/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `up3d-engine/assets/voices/fa_male_onyx/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `up3d-engine/assets/voices/silent/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `up3d-engine/docs/`

- `ARCHITECTURE.md` — معماریِ UpMarket 3D (برای توسعه‌دهنده)
- `IDEA.md` — موتورِ ساختِ ویدئوی تبلیغاتیِ سه‌بعدی با هوشِ مصنوعی — UpMarket 3D
- `idea.original.md` — معماری کامل موتور تولید ویدئوی تبلیغاتی سه‌بعدی با هوش مصنوعی برای UpMarket

### `up3d-engine/docs/example-pack/`

- `README.txt` — توضیحِ بستهٔ نمونهٔ UpMarket 3D: هر پوشه یک دارایی با manifest.json.
- `pack.json` — دادهٔ JSON (پیکربندی/دارایی).

### `up3d-engine/docs/example-pack/cam_hero_low/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `up3d-engine/docs/example-pack/light_sunset/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `up3d-engine/docs/example-pack/presenter_young_m/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.

### `up3d-engine/docs/example-pack/room_simple/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `*.glb` ×1 — دارایی/داده (نمونه: `room.glb`).

### `up3d-engine/docs/example-pack/wave_mocap/`

- `manifest.json` — مشخصاتِ (manifest) یک دارایی/بسته.
- `wave.bvh` — نمونهٔ دادهٔ حرکت (BVH) برای بستهٔ نمونه.

### `up3d-engine/engine/rigs/`

- `cmu.json` — دادهٔ JSON (پیکربندی/دارایی).
- `mixamo.json` — دادهٔ JSON (پیکربندی/دارایی).
- `mpfb_default.json` — دادهٔ JSON (پیکربندی/دارایی).

### `up3d-engine/engine/`

- `run.py` — ورودیِ Blender: blender -b --python engine/run.py -- --mode render --compiled job/compiled.json --out job/

### `up3d-engine/engine/up3d_engine/`

- `__init__.py` — نشانگرِ بستهٔ پایتون (معمولاً خالی).
- `anim.py` — هستهٔ انیمیشن: کانال‌های نرم + نوشتنِ سریعِ کلیدها.
- `bake.py` — پختن (bake): یک دور روی همهٔ فریم‌ها با اسکلتِ ارزیابی‌شده.
- `camera.py` — دوربین: هر شات یک دوربین با قاب‌بندی از manifest (ارتفاعِ قاب، نقطهٔ لنگر، لنز، دیافراگم) + حرکت (push_in، pull_out، orbit، crane، handheld.
- `characters.py` — فراهم‌کننده‌های کاراکتر.
- `clips.py` — منبعِ حرکتِ «کلیپ» (mocap: BVH / FBX) — بازهدف‌گیری (retarget) روی هر بازیگر.
- `ctx.py` — وضعیتِ مشترکِ ساختِ صحنه (برنامهٔ اجرایی، بازیگرها، محصول‌ها، نگه‌داشتن‌ها، گزارش).
- `environments.py` — محیط‌ها (رویه‌ای). اندازهٔ میز/پیشخوان از روی «سطح‌ها»ی manifest ساخته می‌شود، پس جای محصول و ارتفاعِ میز همیشه با هم می‌خوانند.
- `export.py` — خروجیِ سه‌بعدی برای «بازی/وب/نرم‌افزارِ دیگر»: GLB (وب، Unity، Godot، Unreal)، FBX، USD، BLEND.
- `face.py` — چهره: هماهنگیِ لب (ویسم‌ها)، حالتِ چهره، پلک‌زدن، ابرو و حرکتِ سرِ هم‌زمان با گفتار.
- `keys.py` — کلیدهای ویرایشگرِ آزاد داخلِ Blender: نمونه‌برداری در هر فریم + نوشتنِ کلید روی شیء.
- `lighting.py` — نورپردازی از روی manifest: هر نور = زاویه نسبت به سوژه و دوربین، فاصله، اندازه، توان، دمای رنگ. آسمان/محیط با HDRI (پیش‌فرض: HDRI های همراهِ Blender.
- `main.py` — نقطهٔ ورودِ موتور: برنامهٔ اجرایی (compiled.json) ⇐ صحنهٔ کامل ⇐ رندر / عکس / خروجیِ سه‌بعدی.
- `materials.py` — کتابخانهٔ موادِ PBR.
- `motions.py` — کتابخانهٔ حرکتِ رویه‌ای.
- `products.py` — محصول‌ها: ساختِ مدل، برچسب، نقطهٔ گرفتن، و چسباندن به دست.
- `render.py` — تنظیمِ رندر از روی «پروفایل» + تشخیصِ خودکارِ GPU + رندرِ فریم‌ها با گزارشِ پیشرفت.
- `rig.py` — ریگِ کنترلیِ بازیگر.
- `util.py` — کمک‌های مشترکِ موتور (داخلِ Blender).

### `up3d-engine/up3d/`

- `__init__.py` — نشانگرِ بستهٔ پایتون (معمولاً خالی).
- `__main__.py` — نقطهٔ ورودِ `python -m up3d` (خطِ فرمانِ سه‌بعدی).
- `assemble.py` — مونتاژِ نهایی با FFmpeg: ویدئوی رندرشده + گفتار (هر جمله سرِ زمانش) + موسیقی (زیرِ گفتار آرام می‌شود) + نوشته‌ها با محو شدنِ نرم ⇐ MP4 (H.264 + AAC.
- `assets.py` — دفترِ دارایی‌ها.
- `blender.py` — اجرای موتورِ Blender (بی‌مانیتور) و خواندنِ پیشرفت.
- `cli.py` — خطِ فرمان: python -m up3d <فرمان>
- `client.py` — کلاینتِ HTTP ِ پنل (فقط کتابخانهٔ استاندارد؛ روی کارگرِ ویندوز هم بی‌نصبِ اضافه کار می‌کند).
- `compiler.py` — سندِ صحنه ⇐ برنامهٔ اجرایی (compiled).
- `director.py` — کارگردانِ هوشِ مصنوعی.
- `fatext.py` — نوشتنِ متنِ فارسی روی تصویر (چسبیدنِ حروف + راست‌به‌چپ).
- `keys.py` — کلیدهای ویرایشگرِ آزاد (ویرایشگرِ صحنهٔ پنل) — ریاضیِ مشترکِ نمونه‌برداری.
- `labels.py` — برچسبِ محصول: نام، برند، رنگ و عکسِ کاربر ⇐ یک تصویر که روی بدنهٔ مدلِ سه‌بعدی می‌نشیند.
- `lipsync.py` — هماهنگیِ لب برای فارسی.
- `overlays.py` — نوشته‌های روی تصویر (عنوان، زیرنویسِ گفتار، دعوت به خرید، قیمت، نشان) ⇐ PNG ِ شفافِ هم‌اندازهٔ ویدئو.
- `packs.py` — بسته‌های دارایی (asset packs) — افزودنِ محیط/صحنه، شخص، حرکت، محصول، نور و نمای دوربین بی‌نوشتنِ کد.
- `paths.py` — مسیرها. همه از ریشهٔ پروژه یا متغیرهای محیطی؛ روی لینوکس و ویندوز یکسان.
- `pipeline.py` — خطِ تولید. دو نیمه دارد تا رندرِ سنگین روی هر کارگری (سرور یا PC با GPU) اجرا شود:
- `probe_gpu.py` — آزمونِ «Cycles کارتِ گرافیک را می‌بیند؟» (موتورِ ۱٫۳؛ فقط کتابخانهٔ استاندارد).
- `qc.py` — کنترلِ کیفیتِ خودکار.
- `scene.py` — سندِ صحنه — قراردادِ مشترک.
- `screens.py` — صفحهٔ نمونهٔ اپلیکیشن برای گوشیِ نمایش (موتورِ ۱٫۳).
- `sdk.py` — ساختِ صحنه با کد (SDK).
- `templates.py` — قالب‌های قاعده‌محور: از «خلاصهٔ کار» (brief) بی‌نیاز به هوشِ مصنوعی یک سندِ صحنهٔ معتبر می‌سازند. کارگردانِ AI هم وقتی مدل در دسترس نیست یا خروجی‌اش رد شد.
- `templates_ad.py` — قالب‌های تبلیغاتیِ آماده (موتورِ ۱٫۳): بی‌مجری، بی‌صدای راوی، با استیجِ محصول، نورِ حرفه‌ای و دوربینِ سینمایی.
- `text3d.py` — متن و لوگوی سه‌بعدی (موتورِ ۱٫۳).
- `tts.py` — متن ⇐ گفتار. فراهم‌کننده‌ها قابلِ تعویض‌اند و خروجیِ همه یک فایلِ WAV است.
- `validate.py` — وارسیِ سندِ صحنه + گرافِ حرکت + ترمیمِ خودکار.
- `worker.py` — کارگرِ رندر. روی سرور (اولویتِ پایین) یا هر کامپیوترِ دیگری (مثلاً PC با RTX) اجرا می‌شود، از پنل کار می‌گیرد، Blender را اجرا می‌کند و خروجی را برمی‌گرداند.

### `up3d-engine/windows/`

- `start-worker-for-server.bat.tpl` — قالبِ فایلِ راه‌اندازیِ کارگرِ ویندوزیِ مخصوصِ یک سرور (سایت پرش می‌کند).
- `start.bat` — ================================================================
- `stop.bat` — خاموش کردنِ پنل، هماهنگ‌کننده و کارگر (و Blender ِ در حالِ رندر)
- `test.bat` — آزمونِ این کامپیوتر: هستهٔ برنامه + تشخیصِ کارتِ گرافیک + یک ویدئوی کوتاهِ واقعی از سر تا ته
- `راهنما - اجرا روی سیستمِ گرافیکی.md` — UpMarket 3D روی کامپیوترِ دارای کارتِ گرافیک (ویندوز)

### `up3d-engine/worker-windows/`

- `README.md` — کارگرِ GPU روی ویندوز
- `start-worker.bat.tpl` — قالبِ فایلِ راه‌اندازیِ کارگرِ ویندوزی (سایت پرش می‌کند).

## motion — جعبه‌ابزارِ Remotion


### `motion/remotion/`

- `ICONS-LICENSE.txt` — مجوزِ آیکون‌های همراهِ قالب‌های موشن.
- `tsconfig.json` — دادهٔ JSON (پیکربندی/دارایی).

### `motion/remotion/public/fonts/`

- `*.ttf` ×2 — دارایی/داده (نمونه: `vazirmatn-project-400-normal.ttf`، `vazirmatn-project-700-normal.ttf`).
- `*.woff2` ×136 — دارایی/داده (نمونه: `abril-fatface-latin-400-normal.woff2`، `amiri-arabic-400-normal.woff2`، `amiri-arabic-700-normal.woff2`، …).

### `motion/remotion/src/`

- `Root.tsx` — ریشهٔ Remotion: ثبتِ ترکیب‌ها (`Composition`) با قالبِ اصلی و بارگذارِ طرحِ کاربر.
- `Template.tsx` — ───────────────────────────────────────────── timeline: scene lengths, overlaps (transitions, one per JOIN), total
- `anim.ts` — ───────────────────────────────────────────── transitions between scenes
- `bg.tsx` — helpers ---------------------------------------------------------------------------------------------------------
- `brand.ts` — Brand colours on top of a style's palette. PURE (only util.ts, which needs `remotion` for its seeded random; a plain-node test stubs that).
- `comp-brand.tsx` — Brand character component («شخصیتِ برند»): the owner's cartoon character enters, waves / points / gives a thumbs-up, and a speech bubble shows the
- `comp-data.tsx` — Component library, part 1: DATA pieces - growing bar chart, drawing line chart, donut, counters, progress ring / bars, price card,
- `comp-text.tsx` — Component library, part 2: TEXT and LAYOUT pieces - kinetic title, lower third, checklist, steps / timeline, icon grid, feature cards,
- `ctx.tsx` — ───────────────────────────────────────────── brand colours on top of the style palette
- `decor.tsx` — اجزای تزئینیِ پس‌زمینه/لایه برای قالب‌های موشن (از `bg` و `ctx`).
- `deps.ts` — What a code-mode composition may `import`. Anything else is refused (by the site's scanner and again here at run time).
- `emoji.generated.json` — دادهٔ JSON (پیکربندی/دارایی).
- `fit.tsx` — AUTO-FIT text: wrap + shrink-to-fit by MEASURING the real font (canvas measureText = the same shaping engine as the page, so Persian
- `fonts.generated.json` — دادهٔ JSON (پیکربندی/دارایی).
- `fonts.licenses.json` — دادهٔ JSON (پیکربندی/دارایی).
- `icons.generated.json` — دادهٔ JSON (پیکربندی/دارایی).
- `index.tsx` — ورودِ Remotion: `registerRoot(Root)`.
- `kit.tsx` — Shared building blocks of the component library: the safe-area Stage, entering elements, rules, badges, icons, cue-synced delays.
- `looks.tsx` — New background / decoration kinds that came over with the «سبک‌های تازه از InstAI» port (docs/motion/looks-from-instai-fa.md).
- `nm-api.tsx` — The small public API that code-mode compositions can import: import { StyleProvider, T, Card, Background, getStyle } from "nm-motion";
- `presets.ts` — Easing + spring PRESET LIBRARY: the model never writes a cubic-bezier or spring numbers - it picks a NAME ("ease": "out-expo", "spring": "bouncy").
- `qa.tsx` — QA probe: when the composition is rendered with `spec.qa`, the page reports the GEOMETRY of every text block / box it drew (console line "NMQA:{json}")
- `registry.ts` — The component registry: the 9 classic scene types + the component library. A test (backend/apps/motion/tests_lib.py) keeps this list identical to
- `scenes.tsx` — ───────────────────────────────────────────── scene templates
- `style-def.ts` — Inline style definitions: a render may carry its OWN style (`spec.style_def`, a StyleDef written by the style editor, backend/apps/motion/custom.py)
- `styles.generated.json` — دادهٔ JSON (پیکربندی/دارایی).
- `tex.tsx` — بافت‌ها/نویزِ پس‌زمینه برای قالب‌های موشن.
- `text.tsx` — engraved metal: a gold ramp that always reads on its background (the old fixed brown ramp vanished on dark parchment); a dark edge on a light
- `timeline.ts` — The timeline of a plan: frames of every scene, the overlaps of the transitions (one per JOIN), the start of every scene and the total.
- `types.ts` — Types shared by the motion engine (the Remotion bundle on the node/site AND the in-panel player).
- `user.tsx` — Code mode: the user's composition (compiled to CommonJS by the site / the panel) is loaded here and run inside the page.
- `util.ts` — the light colour keeps its place wherever it reads (contrast >= 3, the WCAG floor for large/bold text); on a mid-tone background (coral, amber,

### `motion/remotion/src/player/`

- `main.tsx` — The in-panel live preview. Served by the site at /api/v1/motion/player/ and shown in a sandboxed <iframe> (no same-origin, no network:

### `motion/toolchain/`

- `package-lock.json` — دادهٔ JSON (پیکربندی/دارایی).
- `package.json` — دادهٔ JSON (پیکربندی/دارایی).

### `motion/tools/`

- `build-player.mjs` — Builds the in-panel player (Remotion Player + the engine + sucrase) into one script with esbuild.
- `build-shell.mjs` — Bundles the Remotion project (motion/remotion) with @remotion/bundler into a static folder: the "shell" that the site
- `compile.mjs` — Turns the user's TSX into a plain script (CommonJS wrapped in a factory) with sucrase.
- `gen_component_thumbs.py` — Thumbnails of the component library: one real still of every component (its Persian sample, flat-vector style, 9:16) -> backend/apps/motion/thumbs/components/<id>.jpg.
- `gen_emoji.py` — Extracts a fixed, curated list of Twemoji graphics (CC-BY 4.0) into motion/remotion/src/emoji.generated.json.
- `gen_icons.py` — Extracts a fixed, curated list of Lucide icons (ISC licence) into motion/remotion/src/icons.generated.json.
- `gen_style_table.py` — Prints (or, with --update <file.md>, rewrites between <!-- styles:begin --> and <!-- styles:end -->) the Markdown table of every style.
- `prepare-fonts.mjs` — Copies the fonts the styles use from the @fontsource packages (SIL Open Font License) into remotion/public/fonts
- `qa.mjs` — QA tool: renders key frames of a plan with the page in QA mode (spec.qa) and collects, per frame, the GEOMETRY of every text block / box that the page
- `render.mjs` — The renderer. ONE script for the site's server render, the GPU node (Windows) and the thumbnails.
- `stills.mjs` — QA tool: renders many stills of the Template composition with ONE browser (a contact-sheet of every scene type, a style under test ...).
- `thumbs.mjs` — Renders one still per style (the gallery thumbnails) - and, with --qa, a second one with cards (for looking at the styles).

## deploy — نصب و عملیات


### `deploy/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `README.md` — راهنمای استقرارِ Docker/compose (قدیمی‌تر از نصبِ systemd ِ `deploy/nm`).
- `backup.sh` — دامپِ شبانهٔ پایگاه‌دادهٔ PostgreSQL در نسخهٔ docker-compose (pg_dump فشرده با پاک‌سازیِ فایل‌های قدیمی).
- `nginx.conf` — nginx ِ reverse proxy برای نسخهٔ docker-compose: سایت در `/`، API زیرِ `/api`، فایل‌ها زیرِ `/media`.

### `deploy/c21/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `README.md` — توضیحِ مبدلِ قطعه‌های React/Tailwind (کاتالوگِ 21st.dev) به HTMLِ ایستا.
- `convert.mjs` — مبدلِ سمتِ سرور: قطعهٔ React/Tailwind ⇒ HTML ایستا + CSSِ محدودشده (بدونِ مرورگر)؛ `node convert.mjs job.json out.json`.
- `extras.css` — انیمیشن‌های رایجِ کتابخانه‌های قطعه (marquee، fade، accordion …) که tailwind.config آن‌ها را ندارد.
- `install.sh` — نصب/تازه‌سازیِ جعبه‌ابزارِ مبدل در `/opt/nm-c21` (idempotent؛ نیازمندِ Node 20).
- `package.json` — وابستگی‌های جعبه‌ابزارِ مبدلِ c21 (جدا از node_modules پنل).
- `rtl_check.py` — بررسیِ RTL/موبایلِ قطعه‌های تبدیل‌شده در مرورگرِ واقعی (Playwright).
- `shims.mjs` — جایگزین‌های امنِ کتابخانه‌هایی که قطعه‌های React معمولاً import می‌کنند (cn، motion، آیکون …) برای خروجیِ ایستا.
- `shims_interact.mjs` — جایگزین‌های اجزای تعاملی (آکاردئون، تب …) که همهٔ پنل‌ها را در HTML می‌گذارند تا runtime سایت بازشان کند.

### `deploy/nm/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `README_FA.md` — نصب و بازگردانیِ NMarketing روی سرورِ سایت: چیدمانِ پوشه‌ها، سرویس‌ها و پورت‌ها.
- `build-kit-packages.sh` — ساختِ دو بستهٔ دانلودیِ نودهای پردازش (کیت برنامه‌ها و مدل‌ها) بعد از جابه‌جاییِ سرور.
- `bump-version.sh` — بالا بردنِ شمارهٔ نسخهٔ NMarketing (۲٫۶۰ ⇒ ۲٫۶۱)؛ از install.sh و autopush هم صدا زده می‌شود. گزینهٔ `--stamp-commit <هش>` فقط commit ِ build.json را عوض می‌کند (بعد از push).
- `env.production` — الگوی `backend/.env` ِ تولید (install.sh جای‌نگهدارها را پر می‌کند).
- `owner-steps-extra.example.json` — نمونهٔ فایلِ کارهای مخصوصِ یک نصب برای «کارهایی که فقط خودِ مالک می‌تواند بکند» (`NM_DATA_DIR/owner-steps-extra.json`)؛ همان کارِ «تأییدِ واقعیت‌های چغر» که پیش‌تر در کدِ `owner_steps.py` بود.
- `git-autopush.sh` — همگام‌سازیِ کدِ سرور با مخزنِ عمومیِ GitHub (دو پوشه: site-server و processing-server) هر ۶ ساعت. از minors-fix: build.json ِ آینه commit ِ خالی دارد و بعد از push موفق هشِ HEAD روی build.json ِ سرور نوشته می‌شود تا `/api/v1/version/` با HEAD گیت‌هاب یکی باشد. **ساخت‌های سایت و پنل هرگز در آینه نمی‌مانند** (دورِ دومِ لفت‌اوور): `website/.next*` (از جمله `.next.prev-*` و `.next.failed-*`) و `frontend/dist.*` هم از rsync کنار گذاشته می‌شوند و اگر در اجراهای پیشین رفته باشند در هر اجرا از آینه پاک می‌شوند (rsync بدونِ `--delete-excluded` چیزِ مستثنی را پاک نمی‌کند، پس پاک‌سازیِ صریح هم هست)؛ آزمون: `apps.common.tests_autopush_mirror`. پوشهٔ بازگشتِ ساخت را بیرون از درختِ اجرا نگه دارید (مثلاً `/root/backups/<کار>/`)، نه کنارِ `website/.next`.
- `install-img2code.sh` — نصبِ وابستگی‌های «تصویر به کد» (tesseract، بستهٔ mv2code) بدونِ torch.
- `install.sh` — نصب/به‌روزرسانیِ کاملِ NMarketing روی سرور (venv، .env، migrate، ساختِ پنل، systemd، nginx)؛ idempotent.
- `nginx-port_8040.conf` — nginx ِ پورتِ 8040: سایتِ عمومی `/`، پنل `/panel/`، جنگو `/api/ /admin/ …`، فایل‌های ایستا.
- `nm-celery-beat.service` — سرویسِ systemd ِ celery beat (زمان‌بندِ کارهای دوره‌ای).
- `nm-insight-geoip.service` — تنها به‌روزرسانی‌کنندهٔ فایلِ GeoIPِ مشترکِ NM، چغر و InstAI (دانلود در فایلِ موقت، سنجش و rename اتمی).
- `nm-insight-geoip.timer` — تایمرِ systemd: ماهی یک بار (روزِ ۳، ۰۴:۱۰) به‌روزرسانیِ فایلِ GeoIPِ مشترک.
- `nm-celery-node.service` — سرویسِ systemd ِ کارگرِ celery برای کارهای وابسته به نودِ پردازش (صف‌های ai و gpu).
- `nm-celery.service` — سرویسِ systemd ِ کارگرِ celery ِ صفِ عمومی (کارهای دقیقه‌ای و نگهداری).
- `nm-domain.sh` — پوستهٔ نازکِ فراخوانیِ `nm_domain.py` (نصب با symlink در `/root/nm-domain.sh`).
- `nm-git-autopush.service` — واحدِ systemd ِ oneshot که `git-autopush.sh` را اجرا می‌کند.
- `nm-git-autopush.timer` — تایمرِ systemd: هر ۶ ساعت (و ۱۵ دقیقه پس از بوت) autopush.
- `nm-up3d-orchestrator.service` — سرویسِ systemd ِ هماهنگ‌کنندهٔ ویدیوی سه‌بعدی (برنامه‌ریزی، پیش‌پردازش، QC، مونتاژ).
- `nm-up3d-worker.service` — سرویسِ systemd ِ کارگرِ رندرِ CPU سه‌بعدی (فقط پیش‌نمایش/انیماتیک).
- `nm-web.service` — سرویسِ systemd ِ gunicorn ِ جنگو روی ‎:8041.
- `nm-website.service` — سرویسِ systemd ِ سایتِ عمومی (Next.js روی ‎:3001).
- `nm.sh` — مدیریتِ سریعِ سرویس‌ها: `status|restart|stop|start|logs|update`.
- `nm_domain.py` — ابزارِ «دامنه و SSL»: نشاندنِ NM روی دامنهٔ مالک با HTTPS (Let's Encrypt)، بررسیِ DNS و وضعیت؛ پشتِ `nm-domain.sh`.
- `post-r6-cleanup.sh` — پاک‌سازیِ یک‌بارهٔ پس‌ماندهٔ دورِ ششم (`--apply`): املای «اباوان» در `data/abaone-brief.json`، حذفِ `frontend/dist.prev-abaone*` فقط با پنلِ سالم، و ردیف‌های آزمونِ بازبین در آمارِ بازدید.
- `requirements-img2code.txt` — وابستگی‌های افزودهٔ «تصویر به کد» (mv2code با commit ِ سنجاق‌شده).
- `retire-old.sh` — بازنشستگیِ نسخه‌های مستقلِ قدیمی (سایت‌سازِ solo و پنلِ 3D) پس از وارسیِ سایتِ یکپارچه.
- `run-marketing-plan.sh` — ساخت و اجرای «برنامهٔ بازاریابی» برای یک فروشگاه پس از استقرار.
- `uiux-mirror.sh` — آینهٔ مخزنِ ui-ux-pro-max-skill (MIT) روی سرور برای ورودِ سبک‌ها.
- `nm-website-warm.sh` — گرم‌کردنِ سایتِ عمومی پس از ری‌استارت (sweep4): منتظرِ بک‌اند و Next می‌ماند، صفحه‌های اصلی را یک‌بار می‌خواند؛ اگر در لاگ «backend unreachable» دید کشِ برچسب‌دار را با وب‌هوکِ `/api/revalidate` باطل می‌کند، از پنجرهٔ revalidate می‌گذرد و دوباره می‌خواند؛ تا Next «کپیِ داخلِ مخزن» را نگه ندارد. فقط GET و باطل‌کردنِ کش؛ همیشه کدِ ۰.
- `nm-website.service.d/warm.conf` — drop-in ِ systemd (sweep4): پس از هر شروعِ `nm-website`، `nm-website-warm.sh` در پس‌زمینه اجرا می‌شود.

### `deploy/nm/checks/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `motion_styles_panel_check.py` — آزمونِ مرورگریِ گالریِ سبک‌های موشن و ویرایشگرِ «سبکِ تازه» (دسکتاپ و موبایل).
- `remote_split_check.py` — بررسیِ اینکه بعد از جدا شدنِ ابزارِ دسترسیِ راه‌دور هیچ ردی در درخت، بسته‌ها، ساختِ پنل و آینهٔ عمومی نمانده.
- `trends_panel_check.py` — آزمونِ مرورگریِ زبانهٔ روندهای بازار در پنلِ زنده.

### `deploy/nm/ops/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `install-ops.sh` — نصبِ ابزارهای عملیاتِ سرور (اسکریپت‌ها، logrotate، cron) idempotent.
- `nm-backup` — بکاپِ شبانهٔ NM (دیتابیس‌ها با `sqlite3 .backup`، فایل‌ها، ۷ نسخهٔ آخر) ساعتِ ۰۳:۵۰ از cron.
- `nm-logrotate.conf` — چرخشِ لاگ‌های NM (روزانه، ۱۴ نسخه، copytruncate).
- `nm-nightly-tests` — اجرای شبانهٔ آزمون‌ها اپ‌به‌اپ با nice و قفلِ سنگین؛ خروجی `test-report.json` برای صفحهٔ «خودآزمایی».
- `nm-ops.cron` — زمان‌بندیِ کارهای عملیات در `/etc/cron.d/nm-ops` (نگهبان، بکاپ، پاک‌سازیِ tmp، آزمون‌های شبانه).
- `nm-reload` — بازنشانیِ بی‌وقفهٔ gunicorn با سیگنال HUP (به‌جای `systemctl restart nm-web`).
- `nm-insight-ghosts` — پاک‌سازیِ دستیِ «بازدیدکنندهٔ شبح» nm_insight (آزمایشی؛ `--apply` اول پشتیبانِ sqlite3-backup می‌گیرد).
- `nm-tmp-sweep` — پاک‌سازیِ روزانهٔ پس‌ماندهٔ آزمون‌ها در `/tmp` (فقط نام‌های مشخص و قدیمی‌تر از یک روز).
- `nm-watchdog` — نگهبانِ `/healthz` هر دو دقیقه؛ پس از سه شکستِ پشتِ‌هم nm-web را ری‌استارت می‌کند.

### `deploy/nm/wheels/`

- `README.md` — توضیحِ چرخِ همراهِ mv2code (نصبِ بدونِ اینترنت).
- `SHA256SUMS` — چکیدهٔ sha256 ِ چرخ‌ها.
- `mv2code-2.3.0-py3-none-any.whl` — چرخِ pip ِ mv2code v2.3.0 (باینری؛ مستند نمی‌شود).

### `deploy/node/sim/`

- `LAST-RUN.txt` — خروجیِ آخرین اجرای شبیه‌سازی (سابقه).
- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `README.md` — راهنمای شبیه‌سازیِ «گره روشن می‌شود» (به‌روزرسانی ⇒ اجرا ⇒ گزارش) بدونِ گرهٔ واقعی.
- `fake_ollama.py` — جایگزینِ ساختگیِ Ollama برای شبیه‌سازیِ نود (مدل‌ها و پاسخ‌های قالبی).
- `sim-cleanup.sh` — پایانِ شبیه‌سازی: توقف، پاک‌کردنِ نودها/کارهای آزمایشی (فقط روی رونوشتِ دیتابیس)، unmount.
- `sim-final.sh` — شبیه‌سازیِ نهاییِ «امشب» روی نسخهٔ آزمایشی (نود 2.10 + Ollama ساختگی ⇒ به‌روزرسانی ⇒ خودآزمون ⇒ صفِ AI).
- `sim-loop.sh` — حلقهٔ `START.bat` روی لینوکس: اجرای agent سپس `update.py --agent-exited`.
- `sim-old.sh` — ساختِ پوشهٔ «2.10» (کدِ رایانهٔ GPU مالک) و راه‌اندازی به‌عنوانِ نودِ SIM-OLD-210.
- `sim-results.sh` — چاپِ آخرین اجرای خودآزمونِ نودِ شبیه‌سازی.
- `sim-setup.sh` — راه‌اندازیِ یک‌بارهٔ شبیه‌سازی: پوشهٔ کار، دیسکِ داده با سقف و fixture ِ 2.10.
- `sim-status.sh` — چاپِ وضعیتِ نودها و خودآزمون‌های شبیه‌سازی.
- `sim-tick.sh` — شبیه‌سازیِ Celery beat روی نسخهٔ آزمایشی (`apps.compute.tasks.maintenance()` هر چند ثانیه).
- `sim_run.py` — پوشش‌دهندهٔ agent.py واقعی با چند نوعِ کارِ ارزان برای شبیه‌سازی.

### `deploy/node/sim/old210/`

- `edit_render.py` — fixture: کدِ edit.render ِ agent 2.10 (رندرِ نهاییِ ویرایشگر روی رایانهٔ نود) — نسخهٔ قدیمی به‌عمد دست‌نخورده.
- `nm_data.py` — fixture: پوشهٔ دادهٔ نود در نسخهٔ 2.10 — به‌عمد دست‌نخورده.
- `nm_fetch.py` — fixture: دانلودرِ مقاوم در نسخهٔ 2.10 — به‌عمد دست‌نخورده.
- `update.py` — fixture: به‌روزرسانِ نود در نسخهٔ 2.10 — به‌عمد دست‌نخورده.

## docs — مستندات


### `docs/`

- `API.md` — UpMarket — API Reference
- `ARCHITECTURE-fa.md` — معماریِ کلِ NMarketing برای توسعه‌دهنده: نمودارِ متنی، مسیرِ درخواست و دادهٔ AI، کارهای پس‌زمینه، نود، استقرار و «اگر خواستید X را عوض کنید».
- `ARCHITECTURE.md` — معماری آپ‌مارکت
- `DATABASE.md` — نقشه‌ی دیتابیس
- `DOCS-PROGRESS-nm3.md` — پیشرفتِ مستندسازی — دستهٔ ۳ (NM: اپ‌های projects … egress + processing)
- `DOCS-PROGRESS.md` — پیشرفتِ مستندسازیِ کد: کدام پوشه‌ها کامنت‌گذاری و اثبات شده‌اند و چطور تکرار شود.
- `VERIFICATION.md` — UpMarket — چطور بدون مدل‌ها، کل پروژه را تست کنیم
- `brand-character.md` — شخصیتِ برند (پنل ⇐ بخشِ «شخصیتِ برند»)
- `c21-crawler.md` — 21st.dev: خزندهٔ مؤدب، تبدیل به قطعهٔ امن و کارِ گرهٔ GPU
- `design-sources.md` — منبع‌های طراحی: کلِ ui-ux-pro-max-skill در سایت‌ساز
- `design-studio-e2e.py` — مرورگرِ واقعی (Playwright، Chromium بی‌سر) روی «استودیوی طراحی»، دسکتاپ ۱۴۴۰×۹۰۰ و گوشی ۳۹۰×۸۴۴ — همان آزمونی که پیش از تحویل روی stage اجرا شد.
- `design-studio.md` — استودیوی طراحی: کاتالوگ، ارائه و طراحیِ UI/UX
- `gaps-round-fa.md` — بستنِ شکاف‌های دورِ آخر (۱۴۰۵/۰۸/۲۴)
- `ideabank.md` — بانکِ ایده برای فروشگاه (۱۴۰۵/۰۸/۲۴)
- `img2code.md` — «تصویر به کد» (پنل › استودیوی طراحی)
- `insight-fa.md` — «کنترل بازدید و بازخورد مارکتینگ» در NM: چه نشان می‌دهد، رویدادها، نصب، لینک و QRِ کمپین، روشن‌کردنِ تلگرام و یادآوری، سایت‌های منتشرشده، عیب‌یابی.
- `looks.md` — سبک تصویر: ۱۱۶ سبکِ هنری و ۲۴ تمِ رنگی (پنل › محتوا › استودیوی تصویر و تامنیل‌ساز)
- `marketing-plan.md` — برنامهٔ بازاریابی (دو هفتهٔ آغازین + «خط‌های محصول»)، راهنمای آزمونِ بخش‌ها و «گزارشِ ایراد» (`apps/mktplan`)
- `mascot.md` — ماسکوتِ برند (پنل ⇐ فروشگاه ⇐ محتوا ⇐ «ماسکوتِ برند»)
- `site-import-fa.md` — ورودِ فروشگاه از روی سایت (`apps/site_import`): چطور کار می‌کند، فرمان و API، و نتیجهٔ اولین اجرای واقعی (ABAone)
- `site-builder-audit-1405-08-23-fa.md` — سایت‌ساز و ویدیوی سه‌بعدی — بازبینیِ کیفیت (۱۴۰۵/۰۸/۲۳)
- `site-builder.md` — ویرایشگرِ دیداریِ سایت‌ساز: تصمیم‌ها و دلیل‌ها
- `site-styles-and-components.md` — سبک‌های طراحی و قطعه‌های آمادهٔ سایت‌ساز
- `thumbnails.md` — تامنیل‌ساز (پنل › فروشگاه › محتوا › «تامنیل‌ساز»)
- `up3d-engine-1.3-fa.md` — ویدیوی سه‌بعدی — موتورِ ۱٫۳ و رندرِ خودکار روی سرورِ پردازش (۱۴۰۵/۰۸/۲۳)

### `docs/audit/`

- `nm-trendsweb-fa.md` — ترندهای بازار و سایتِ عمومی — اصلاحاتِ ممیزیِ ۱۴۰۵/۰۸/۲۴ (دستهٔ nm_trendsweb)
- `nm_campaigns-fa.md` — بازبینی کیفیت: کمپین‌ها و کپشن‌ها (۲۳ آبان ۱۴۰۵)

### `docs/chagher/`

- `brand-facts-fa.md` — چغر — واقعیت‌های برند برای تولیدِ محتوا (۱۴۰۵/۰۸/۱۶)
- `finder-chagher-fa.md` — چغر و «مشتری‌یاب» — پیدا کردنِ مربی‌ها و باشگاه‌ها (۱۴۰۵/۰۸/۲۶)
- `marketing-run-fa.md` — اجرای برنامهٔ بازاریابی برای چغر (۱۴۰۵/۰۸/۲۷)
- `qa-1405-08-22-fa.md` — وارسیِ زندهٔ NMarketing با فروشگاهِ «چغر» — ۱۴۰۵/۰۸/۲۲ (ویرایشِ دوم: ۱۴۰۵/۰۸/۲۳)
- `test-guide-fa.md` — راهنمای آزمونِ بخش‌ها — چغر

### `docs/compute/`

- `downloads-inventory-fa.md` — فهرستِ دانلودها و زمان‌بندیِ آن‌ها (عاملِ ۲٫۶)
- `gpu-audit-fa.md` — ممیزیِ «کارتِ گرافیک اول» — هرچه روی سرورِ پردازش اجرا می‌شود (عامل ۲٫۱۱)
- `model-catalog-fa.md` — فهرستِ مدل‌ها: ComfyUI و Hugging Face (دانلودِ مدل‌ها)
- `node-platform-fa.md` — پلتفرمِ سرورِ پردازش (عامل ۲٫۱۱ و اصلاح‌های پس از آن) — کارتِ گرافیک اول، خودنصب، آزمونِ خودکار، خودکارها
- `node-readiness-fa.md` — آمادگیِ صبحِ مالک — گره را روشن می‌کنی، بقیه خودکار است (۱۴۰۵/۰۸/۲۳)
- `photo-matting-fa.md` — جداسازیِ پس‌زمینهٔ عکس روی سرورِ پردازش (سه مدل)
- `queue-api-fa.md` — صفِ ماندگارِ سرورِ پردازش — راهنمای برنامه‌نویس (برای عامل‌های ادیتور)
- `queue-audit-fa.md` — ممیزیِ صفِ پردازش — وقتی سرورِ پردازش خاموش است چه می‌شد و حالا چه می‌شود
- `queue-hygiene-fa.md` — نظافتِ صفِ پردازش (۱۴۰۵/۰۸/۲۴ — ممیزیِ کیفیت)
- `version-fa.md` — نسخهٔ نرم‌افزار (v2.60)

### `docs/deploy/`

- `domain-fa.md` — NM روی دامنهٔ ایرانیِ شما، با https (راهنمای قدم‌به‌قدم)

### `docs/editor-perf/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `probe.py` — Editor smoothness probe: scripted playback / scrubbing / drag / shortcuts on the manual video editor, printing numbers as JSON.

### `docs/editors/`

- `autoedit-fa.md` — تدوینِ خودکارِ حرفه‌ای (۱۴۰۵/۰۸/۲۲)
- `multiangle-fa.md` — «چندزاویه» — چند زاویه از یک دوربین، با حرکتِ طبیعیِ دوربین
- `photo-audit-fa.md` — ادیتور عکس — بررسی و برنامه (نوبت ۳، ۱۴۰۵/۰۸/۱۴)
- `photo-designer-fa.md` — طراحِ خودکار (نیمه‌خودکارِ ادیتور عکس) — راهنمای فنی
- `photo-parity-fa.md` — برابریِ قابلیت‌های ادیتورِ عکسِ NM با یک ویرایشگرِ تصویرِ حرفه‌ای
- `video-audit-fa.md` — ادیتور ویدیو (پریمیرِ ان‌مارکت) — بررسی، کارهای انجام‌شده و راهنما
- `video-director-tools.md` — کارگردانِ ویدیو — فهرستِ ابزارها (TOOL CATALOG)
- `video-parity-fa.md` — مقایسهٔ قابلیت‌ها: ادیتورِ ویدیوی NM در برابرِ یک ادیتورِ حرفه‌ایِ تایم‌لاین‌دار
- `video-quality-audit-fa.md` — بازبینیِ کیفیتِ ادیتورِ ویدیو (۱۴۰۵/۰۸/۲۳)

### `docs/egress/`

- `proxy-fa.md` — پراکسی و VPN برای هر سرویس (۱۴۰۵/۰۸/۲۷)

### `docs/growth-engine/`

- `API.md` — مرجعِ API «جذب مشتری»
- `ARCHITECTURE.md` — معماریِ «جذب مشتری» (Growth Engine) — بررسیِ مخزن (Milestone 0)
- `DESIGN-EXT.md` — Growth Engine - extension design: contact extraction, compliance, outreach
- `MODULES.md` — ماژول‌های «جذب مشتری»
- `OPERATIONS.md` — راهبریِ «جذب مشتری» — استقرار، تنظیمات، توقف، پاک‌کردن، بازگشت
- `README.md` — جذب مشتری (Growth Engine) — راهنما
- `SPEC.md` — مشخصاتِ کاملِ پیاده‌سازیِ «موتورِ رشد» (Growth Engine).
- `crawler-real-runs-fa.md` — مشتری‌یاب — دو اجرای واقعی روی وبِ زنده (۱۴۰۵/۰۸/۲۶، از سرورِ سایت، روی کپیِ آزمایشیِ دیتابیس)

### `docs/growth-engine/modules/`

- `channels.md` — کانال‌ها (M4) — فرم، ایمیل، پیامک، پیام‌رسان‌ها، تماس
- `crawler.md` — مشتری‌یاب (Customer Finder) — ابزارِ خزش برای پیدا کردنِ مشتری، برای هر فروشگاه
- `discovery-providers.md` — کشفِ خودکار (M3) — منبع‌های رایگان و مجاز
- `extraction.md` — ماژول `extraction` — خواندنِ اطلاعاتِ تماس از سایتِ خودِ کسب‌وکار
- `knowledge.md` — دانشِ محصول و نویسندهٔ هوشمند (M5)
- `outreach.md` — ماژول `outreach` — قالبِ پیام، کمپین، ارسالِ خودکارِ فرمِ باز (با تأیید) و صفِ دستی

### `docs/inbox/`

- `overview-fa.md` — صندوق یکپارچهٔ پیام (نیم‌چت‌مانند) — راهنمای فنی و عملیاتی

### `docs/instai/`

- `node-neighbour-fa.md` — InstAI روی رایانهٔ GPUدار: خودکار به‌روز، روشن و آزمایش‌شده

### `docs/motion/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `looks-from-instai-fa.md` — سی سبکِ تازهٔ موشن از کتابخانهٔ هنریِ InstAI
- `style-audit-1405-08-26-fa.md` — ممیزیِ سبک‌های استودیوی موشن — ۱۴۰۵/۰۸/۲۶

### `docs/node/`

- `ai-route-audit-fa.md` — ممیزیِ مسیرِ هوش مصنوعی: اول گره، بعد متیس؛ هر دو خاموش ⇒ «در صفِ سرورِ پردازش» (۱۴۰۵/۰۸/۲۸)
- `schedule-fa.md` — برنامهٔ زمانیِ پردازش (کارهای سنگین کِی اجرا شوند) و آنچه با روشن‌شدنِ هر سرورِ پردازش خودکار انجام می‌شود (جایگزینِ سندِ «امشب»).

### `docs/ops/`

- `nm-ops-fa.md` — عملیاتِ سرورِ NMarketing — بکاپ، نگهبان، لاگ، ری‌لود، آزمون‌ها

### `docs/panel/`

- `MENU-AUDIT-fa.md` — ممیزیِ کاملِ منوی پنل (۱۴۰۵/۰۹/۱۶): هر ورودی و صفحه ⇒ برای همه / فقط کارکنان / جابه‌جا شد / حذف از منو (تکراری) / زبانه، و چرا؛ با آزمونِ هم‌خوانی (`apps.panel.tests_menu_audit`).

### `docs/pronunciation/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `baseline-results.json` — دادهٔ JSON (پیکربندی/دارایی).
- `engines-fa.md` — هر موتورِ صدا چه چیزی را می‌پذیرد؟ (اندازه‌گیری‌شده، ۱۴۰۵/۰۸/۲۶)
- `ezafe-fa.md` — اضافهٔ خودکار: محتاط، و شمرده‌شده (دورِ ۴ و اصلاحِ دورِ ۵)
- `lexicon-vs-espeak-fa.md` — واژه‌هایی که عمقِ `lexicon` برای Piper عوض می‌کند (آوای espeak در برابرِ آوای ما)
- `results-fa.md` — نتیجهٔ سنجشِ صدا ← تشخیصِ گفتار (دورِ پنجم)
- `selftest-fa.md` — آزمونِ خودکارِ گره برای «تلفظ»

### `docs/sales-system/`

- `00-راهنما.md` — سیستم فروش علمی — راهنمای مجموعه
- `00-╪▒╪º┘ç┘å┘à╪º.md` — سیستم فروش علمی — راهنمای مجموعه
- `01-مدل-مرجع.md` — مدل مرجع — «سیستم فروش علمی» یعنی چه
- `01-┘à╪»┘ä-┘à╪▒╪¼╪╣.md` — مدل مرجع — «سیستم فروش علمی» یعنی چه
- `02-گفتگوی-فروش.md` — گفتگوی فروش — از «پاسخ‌گو» به «فروشنده»
- `02-┌»┘ü╪¬┌»┘ê█î-┘ü╪▒┘ê╪┤.md` — گفتگوی فروش — از «پاسخ‌گو» به «فروشنده»
- `03-مشتری-و-چرخه-عمر.md` — مشتری و چرخه‌ی عمر — از «گفتگو» به «رابطه»
- `03-┘à╪┤╪¬╪▒█î-┘ê-┌å╪▒╪«┘ç-╪╣┘à╪▒.md` — مشتری و چرخه‌ی عمر — از «گفتگو» به «رابطه»
- `04-پیشنهاد-قیمت-و-تخفیف.md` — پیشنهاد، قیمت و تخفیف
- `04-┘╛█î╪┤┘å┘ç╪º╪»-┘é█î┘à╪¬-┘ê-╪¬╪«┘ü█î┘ü.md` — پیشنهاد، قیمت و تخفیف
- `05-استراتژی-برند-و-محتوا.md` — استراتژی، برند و محتوا — از «تولید» به «تولید برای یک جایگاه»
- `05-╪º╪│╪¬╪▒╪º╪¬┌ÿ█î-╪¿╪▒┘å╪»-┘ê-┘à╪¡╪¬┘ê╪º.md` — استراتژی، برند و محتوا — از «تولید» به «تولید برای یک جایگاه»
- `06-سنجش-انتساب-و-آزمایش.md` — سنجش، انتساب و آزمایش — از «عدد» به «شاهد»
- `06-╪│┘å╪¼╪┤-╪º┘å╪¬╪│╪º╪¿-┘ê-╪ó╪▓┘à╪º█î╪┤.md` — سنجش، انتساب و آزمایش — از «عدد» به «شاهد»
- `07-نقشه-راه.md` — نقشه‌ی راه — ترتیب ساختن
- `07-┘å┘é╪┤┘ç-╪▒╪º┘ç.md` — نقشه‌ی راه — ترتیب ساختن

### `docs/selftests/`

- `README.md` — آزمونِ خودکارِ سرورِ پردازش — افزودنِ آزمونِ یک ویژگی
- `ai-queue.md` — آزمونِ «درخواست‌های هوش مصنوعیِ صف‌دار» (`ai_queue`)
- `autoedit.md` — Node self-test: the automatic edit (`autoedit`)
- `brandchar.md` — آزمونِ خودکارِ «شخصیتِ برند»
- `chagher-content.md` — خودآزمونِ «محتوای چغر» روی سرورِ پردازش
- `crawler.md` — آزمونِ خودکارِ «مشتری‌یاب»
- `design_studio.md` — خودآزمونِ «استودیوی طراحی» (برای آزمونِ پذیرشِ خودکارِ سرورِ پردازش)
- `egress-proxy.md` — آزمونِ خودکارِ پراکسیِ سرورِ پردازش (برای وصل‌شدن به `apps/compute/selftests/`)
- `ideabank.md` — خودآزمونِ «بانکِ ایده» (برای آزمونِ پذیرشِ خودکارِ سرورِ پردازش)
- `img2code.md` — «تصویر به کد» — آزمونِ پذیرش
- `looks.md` — خودآزمونِ «سبک تصویر › تصویرِ نمونه» (برای آزمونِ پذیرشِ خودکارِ سرورِ پردازش)
- `mascot.md` — خودآزمونِ «ماسکوتِ برند» (برای آزمونِ پذیرشِ خودکارِ سرورِ پردازش)
- `model-catalog.md` — Self-test: model catalog («دانلودِ مدل‌ها») on the GPU node
- `motion-audio.md` — آزمونِ خودکارِ سرورِ پردازش — استودیوی موشن با صدا
- `motion-looks.md` — آزمونِ خودکارِ سرورِ پردازش — سبک‌هایِ تازهٔ موشن (از InstAI)
- `motion-styles.md` — آزمونِ خودکارِ سرورِ پردازش — «سبکِ تازه‌ی» موشن (سبکِ شخصیِ کاربر)
- `motion.md` — آزمونِ خودکارِ سرورِ پردازش — استودیوی موشن
- `multiangle.md` — آزمونِ خودکارِ سرورِ پردازش: «چندزاویه»
- `thumbnails.md` — خودآزمونِ «تامنیل‌ساز › پس‌زمینهٔ هوش مصنوعی» (برای آزمونِ پذیرشِ خودکارِ سرورِ پردازش)


### `docs/trade/`

- `API-fa.md` — همهٔ مسیرها و بدنه‌های API تجارت (فروشگاهی و سراسری) و نقشهٔ صفحه‌ها به API برای رابطِ پنل.
- `DESIGN-fa.md` — طراحیِ بخشِ تجارت: هدف، قیدها، نگاشت به خواسته‌ها و به `idea.md`، معماری، مدلِ داده، محتوای seed و کارِ بخشِ ۲ (رابطِ پنل).
- `RESEARCH-fa.md` — پژوهشِ تجارتِ خارجی برای ایران: فرایندِ مرحله‌به‌مرحله، اینکوترمز، اعتبار اسنادی، HS، پارامترهای مقرراتی با منبع و تاریخ، و محدودیت‌های پژوهش.
- `SOURCES-fa.md` — دادهٔ همراه (HS، فونت)، مجوزها، کتابخانه‌ها و منبعِ محتوای آموزشی.
- `UI-fa.md` — رابطِ پنلِ تجارت (بخشِ ۲): نقشهٔ ۱۳ صفحه، سه مسیرِ اصلیِ تازه‌کار، تصمیم‌های طراحی (فرم‌سازِ داده‌محور، مبلغِ رشته‌ای، بازخوانیِ سبک)، آزمون‌ها و آنچه ساخته نشد.
- `registry-rows.txt` — ردیف‌های آمادهٔ رجیستریِ پنل (۱۳ صفحهٔ «تجارت خارجی») که بخشِ ۲ ثبت می‌کند.

### `docs/trends/`

- `abagram-packs-fa.md` — بسته‌های آینه‌شدهٔ آباگرام روی سایت
- `instagram-fa.md` — ترندهای اینستاگرام + آباگرام روی سرورِ پردازش (۱۴۰۵/۰۸/۲۱)

## scripts — اسکریپت‌های کمکی


### `scripts/`

- `gen_photo_kit_catalog.py` — Builds backend/apps/photoedit/kit_catalog.json from the PersianAiKit.Photo C# sources (ToolCatalog.cs + Presets.cs).
- `revalidate-secret.ps1` — # Symptom this removes: you edit the blog or the pricing in the Django admin,

## tools — ابزارهای مخزن


### `tools/`

- `check_comments_only.py` — ثابت می‌کند تغییر «فقط کامنت/docstring» است: Python با ast پس از حذفِ docstring ها، TS/JS با esbuild --minify و دنبالهٔ توکن‌های TypeScript، CSS/Dart/sh با حذفِ کامنت‌ها؛ فایلِ ردشده با --revert برمی‌گردد.
- `check_comments_only_tokens.mjs` — کمکیِ check_comments_only.py: دنبالهٔ توکن‌های درختِ TypeScript (بدونِ کامنت/JSDoc) را برای فایل‌های TS/JS مقایسه می‌کند.
- `test_check_comments_only.py` — آزمونِ واحدِ `check_comments_only.py` (۱۲ مورد: Python، TS/TSX، CSS، sh، Dart؛ حالتِ مثبت و منفی). اجرا: `python tools/test_check_comments_only.py`.

### `tools/docgen/`

- `README-fa.md` — راهنمای فارسیِ این پوشه: هدف، فایل‌ها و جاهایی که برای تغییر باید دید.
- `docgen.py` — Docstring/comment generator for the NM "docs batch 2" job.
- `fa_vocab.py` — Persian vocabulary for the docstring generator (verbs -> verbal nouns, nouns -> bare words).
- `fa_vocab_extra.py` — More words for the docstring generator (merged into fa_vocab.VERBS / NOUNS by docgen.py).

## توضیحِ پوشه‌ای (داده و دارایی‌هایی که فهرستِ تک‌تکِ فایل ندارند)

- `backend/services/media/__init__.py` — رسانه: `files.py` (مسیرها و ذخیره) و `api_media.py` (تولیدِ تصویر/ویدیو از طریقِ API به‌جای ComfyUI).
- `backend/services/media/api_media.py` — تولیدِ تصویر و ویدیو از طریقِ یک APIِ HTTP (جایگزینِ ComfyUI): `generate_image`، `generate_video`، `replicate_health`؛ درخواست را می‌فرستد، منتظرِ نتیجه می‌ماند و فایل را دانلود می‌کند.
- `backend/services/media/files.py` — ورودی/خروجیِ رسانه با هر نوعِ ذخیره‌سازی (محلی یا S3): ffmpeg و Pillow مسیرِ روی دیسک می‌خواهند؛ `reading(field)` فایل را (در صورتِ نیاز از ذخیره‌ساز) به مسیرِ محلی می‌آورد، `store(field, local_path)` خروجی را ذخیره می‌کند و…
- `backend/services/video/models/face_detection_yunet_2023mar.onnx` — مدلِ تشخیصِ چهرهٔ YuNet (OpenCV Zoo، مجوزِ MIT) برای `services/video/faces.py` — دادهٔ باینری.
- `backend/apps/projects/builder/assets/fonts/` — فونت‌های woff2 که سایت‌ساز با خودش می‌دهد (۱۱۳ فایل؛ مجوزها کنارشان).
- `backend/apps/projects/builder/assets/chagher/` — دارایی‌های صفحهٔ فرودِ «چغر».
- `backend/apps/design_studio/licenses/` — مجوزِ فونت‌ها/دارایی‌های استودیوی طراحی.
- `processing/**.bat` — اسکریپت‌های راه‌اندازی/نصب روی ویندوزِ نود؛ `processing/site.json`، `requirements*.txt` — پیکربندی و وابستگی‌های نود.
- `processing/upmarket_comfyui_flask/{templates,static,workflows,*.json}` — رابط، گردش‌کارها و پروفایل‌های پلِ ComfyUI.
- `processing/abagram/static/` — رابطِ وبِ اباگرام (JS/CSS)؛ `processing/tools/PersianAiKit/**/*.cs` — بخش‌های C# کیتِ هوشِ فارسی (مستندسازیِ آن‌ها در این دسته نیست).

### `backend/apps/motionlib/`

- `README-fa.md` — راهنمای فارسیِ این پوشه.
- `__init__.py` — «کتابخانهٔ حرکت و مدل» (motionlib): یک سرویسِ مشترک برای همهٔ جاهایی که شخصیت را حرکت می‌دهند.
- `admin.py` — ثبتِ مدل‌های کتابخانهٔ حرکت و مدل در ادمینِ جنگو (فقط‌خواندنیِ تقریبی؛ ویرایشِ اصلی از پنل است).
- `apps.py` — پیکربندیِ اپِ Django «motionlib»: نام، برچسب و نامِ نمایشی.
- `builder.py` — سازندهٔ شخصیت و «حرکت‌ساز» (نوارِ زمانی).
- `catalog.py` — جست‌وجو، دیدپذیری، سریال‌سازی و بارگذاریِ «بسته»ی کتابخانه.
- `core.py` — دسترسی به هستهٔ مشترکِ ریاضی (``processing/motionlib_core``) از داخلِ Django.
- `exporters.py` — خروجی به Blender و رُبلاکس — اعتبارسنجیِ درخواست، ساختِ کارِ گره، و راهنمای فارسیِ وارد کردن.
- `ingest.py` — بارگذاریِ حرکت و مدل توسطِ کاربر — وارسیِ امن، بازهدف‌گیری و ذخیره.
- `models.py` — مدل‌های دیتابیسِ «کتابخانهٔ حرکت و مدل».
- `nodejobs.py` — کارهای سنگین روی سرورِ پردازش (Blender بی‌سر) از راهِ صفِ ماندگارِ compute.
- `puppet.py` — ژستِ دوبعدیِ عروسک (ماسکوت / شخصیتِ برند) از یک حرکتِ کتابخانه: «lib:<slug>@<ثانیه>».
- `sources.py` — شناسنامهٔ منبع‌ها و مجوزها — هر کلیپ و مدلِ کتابخانه به یکی از این منبع‌ها وصل است و مجوز/ارجاعش در پنل نشان داده می‌شود.
- `storage.py` — مسیرهای فایلِ کتابخانهٔ حرکت و مدل روی سایت (فقط فراداده، کلیپ‌های فشرده و پیش‌نمایش‌های کوچک).
- `tasks.py` — تسک‌های Celeryِ «کتابخانهٔ حرکت و مدل»: همگام‌سازیِ نتیجهٔ کارهای گره (هر دقیقه).
- `tests_api.py` — API ِ «کتابخانهٔ حرکت و مدل»: جست‌وجو و فیلتر، جزئیات و مجوزِ هر کلیپ، دادهٔ کلیپ/BVH/ژستِ دوبعدی، مدل‌ها، بارگذاریِ حرکت و مدل
- `tests_nodejobs.py` — کارهای سرورِ پردازش برای کتابخانهٔ حرکت: صفِ ماندگار، قراردادِ ورودی/خروجی، همگام‌سازیِ نتیجه (مدل، حرکت، خروجی، پیش‌نمایش)،
- `tests_puppet.py` — ژستِ دوبعدیِ عروسک از حرکتِ کتابخانه («lib:<slug>@<t>») و اتصال به موتورِ ماسکوت/شخصیتِ برند: نامِ معتبر، قراردادِ زاویه‌ها،
- `tests_support.py` — کمکِ آزمون‌های motionlib: ساختِ «بستهٔ کتابخانه»ی ساختگی (کلیپ‌های دست‌کلیدی + دو مدلِ ساختگی)، کاربر و فروشگاه، و پایهٔ آزمونِ API.
- `tests_up3d.py` — پل به «ویدیوی سه‌بعدی» (up3d): کلیپ‌های کتابخانه ⇒ بستهٔ دارایی (BVH + manifest) که دفترِ دارایی‌های موتور می‌پذیرد؛
- `up3d_bridge.py` — پل به «ویدیوی سه‌بعدی» (up3d): کلیپ‌های کتابخانه ⇒ بستهٔ دارایی (asset pack) از نوعِ «motion» با فایلِ BVH.
- `urls.py` — مسیرهای HTTP اپِ «motionlib» (پیشوند: /api/v1/): خواندنِ کتابخانه (motionlib/…) و نوشتنِ فروشگاه (stores/<id>/motionlib/…).
- `views.py` — API ِ «کتابخانهٔ حرکت و مدل» (همه زیرِ ``/api/v1/``).

### `backend/apps/motionlib/management/commands/`

- `__init__.py` — بستهٔ پایتونیِ «commands»؛ جز علامتِ بسته بودن چیزِ دیگری در این فایل نیست.
- `motionlib_load_pack.py` — ``manage.py motionlib_load_pack <پوشه> [--up3d]`` — بستهٔ ساخته‌شده روی سرورِ پردازش (pack/) را به سایت می‌آورد.
- `motionlib_selftest.py` — ``manage.py motionlib_selftest`` — خودآزمونِ سریعِ هسته و کتابخانه (بدونِ شبکه و گره).

### `processing/motionlib_core/`

- `README-fa.md` — راهنمای فارسیِ هستهٔ ریاضی.
- `__init__.py` — هستهٔ کتابخانهٔ حرکت و مدل (motionlib_core) — پایتونِ خالص + numpy، بدونِ Django و بدونِ Blender.
- `author.py` — ساختنِ کلیپِ دست‌کلیدی (keyframed) روی NM-H22 با پارامترهای انسانی — «ژست‌ساز».
- `bvh.py` — خواندن و نوشتنِ BVH (Biovision Hierarchy) — بدونِ هیچ وابستگی جز numpy.
- `clean.py` — پاک‌سازیِ حرکت روی NM-H22: نمونه‌برداریِ مجدد، فیلترِ لرزش، برش، جهتِ شروع، زمین، پایِ لغزنده (IK)، حلقه‌کردن و آمار.
- `fixtures.py` — دادهٔ آزمونیِ ساختگی (بدونِ هیچ دادهٔ واقعی/مجوزدار): BVH و GLB/VRM با اسکلتِ NM-H22 — برای آزمون‌ها و مستندات.
- `gltf.py` — خواندنِ امنِ glTF / GLB / VRM (بدونِ اجرای هیچ کد) — اسکلت، انیمیشن، آمارِ مدل و مجوزِ VRM.
- `geomcheck.py` — مقایسهٔ رأس‌های پوست‌دارِ خروجیِ بازخوانده‌شده با مدلِ منبع (کلِ بدن و هر قطعه)، پارگیِ پوست بی مرجع (`torn`)، چرخشِ هر استخوان (`compare_bones`) و رنگِ مواد (`compare_colors`)؛ خروجیِ خراب رد می‌شود.
- `natural.py` — لایهٔ «طبیعی‌ساز» — آنچه حرکتِ شخصیت را زنده می‌کند، روی کلیپ‌های NM-H22.
- `packfmt.py` — قالبِ فشردهٔ کلیپ — «NM-Clip v1» (JSON + base64؛ چرخش‌ها int16، ریشه float32) و ذخیره/بارگذاری با gzip.
- `pipeline.py` — زنجیرهٔ استانداردِ تمیزکردنِ حرکت — یک جا برای کتابخانهٔ داخلی، بارگذاریِ کاربر و حرکت‌ساز.
- `pose2d.py` — حرکتِ سه‌بعدی ⇒ ژستِ دوبعدیِ «عروسک» (شخصیتِ برند / ماسکوت / InstAI).
- `quat.py` — ریاضیِ چهارگان (quaternion) و ماتریسِ چرخش — فقط numpy؛ ترتیبِ مؤلفه‌ها (x, y, z, w).
- `retarget.py` — بازهدف‌گیری (retarget) میانِ هر اسکلتِ انسان‌نما و اسکلتِ مشترکِ NM-H22 (و برعکس).
- `roblox.py` — رُبلاکس: نگاشتِ NM-H22 ⇒ R15، محدودیت‌های وارد کردن و اعتبارسنجیِ مدل.
- `skeleton.py` — اسکلتِ مشترکِ «NM-H22» — ۲۲ استخوانِ انسان‌نما با نامِ استانداردِ VRM Humanoid.
- `stickfig.py` — رندرِ ساده و سریعِ «آدمِ خطی» از کلیپِ NM-H22 با Pillow — برای بازبینیِ دیداری، تصویرِ بندانگشتیِ پشتیبان و تست‌ها.

### `processing/motionlib_node/`

- `README-fa.md` — راهنمای فارسیِ ابزارهای گره.
- `__init__.py` — بستهٔ «motionlib_node»: اسکریپت‌های سمتِ سرورِ پردازش برای کتابخانهٔ حرکت (Blender بی‌سر، دریافت و ساختِ کتابخانه، پیش‌نمایش).
- `blender_ops.py` — عملیاتِ Blender بی‌سر برای «کتابخانهٔ حرکت و مدل» — روی سرورِ پردازش (و برای کارهای کوچک روی سایت).
- `build_library.py` — ساختِ کتابخانهٔ حرکت و مدل از منبع‌های دریافت‌شده (روی سرورِ پردازش) — اجرای یک‌باره و ازسرگیر.
- `build_previews.py` — ساختِ پیش‌نمایشِ ویدیوییِ (mp4، ۱۲fps، ۳۲۰px) و بندانگشتیِ کلیپ‌های کتابخانه روی یک مدلِ مانکن — اجرای ازسرگیر.
- `fetch_sources.py` — دریافتِ منبع‌های حرکت و مدل (فقط مجوزهای تجاریِ آزاد) روی سرورِ پردازش — اجرای یک‌باره و ازسرگیر.
- `make_fixture.py` — سازندهٔ «مدلِ آزمایشیِ ساختگی» برای آزمون‌ها — داخلِ Blender اجرا می‌شود (هیچ دادهٔ واقعی یا مجوزداری ندارد).
- `runner.py` — اجرای عملیاتِ Blenderِ کتابخانهٔ حرکت (blender_ops.py) از پایتونِ معمولی — مشترک بینِ عاملِ گره، ابزارهای ساختِ کتابخانه و آزمون‌ها.

### `processing/` (افزودهٔ کتابخانهٔ حرکت)

- `motionlib_jobs.py` — کارهای motionlib.* روی گره (Blender بی‌سر): وارسیِ مدل، اسکلت‌گذاری، وارد کردن، خروجیِ Blender/رُبلاکس، پیش‌نمایش.

### `frontend/src/features/tools/motionlib/`

- `README-fa.md` — راهنمای فارسیِ رابط.
- `ExportPage.tsx` — صفحهٔ «خروجی»: مدل + چند حرکت ⇒ Blender (.blend با اکشن‌های نام‌دار، .glb، .fbx) و رُبلاکس (FBX سازگار با R15)، وضعیتِ کارها،
- `LibraryPage.tsx` — صفحهٔ «حرکت‌ها»: جست‌وجو و فیلتر در کتابخانه، پیش‌نمایشِ ویدیویی، دیدنِ زندهٔ حرکت روی مدلِ دلخواه (با لایهٔ طبیعی‌ساز) و
- `ModelsPage.tsx` — صفحهٔ «مدل‌ها و سازندهٔ شخصیت»: مدل‌های آمادهٔ کتابخانه + مدل‌های بارگذاری‌شدهٔ فروشگاه، دیدنِ مدل با یک حرکت، وضعیتِ اسکلت،
- `MotionBuilderPage.tsx` — صفحهٔ «حرکت‌ساز»: نوارِ زمانیِ کلیپ‌ها (برش، سرعت، قرینه، هم‌آمیزی، تکرار) و کلیدهای ژست (پارامترهای انسانی)، لایه‌های زنده‌ساز
- `MotionViewer.tsx` — نمایشگرِ سه‌بعدیِ حرکت: مدلِ انتخاب‌شده + کلیپِ انتخاب‌شده، با بازهدف‌گیریِ زنده در مرورگر (three.js / react-three-fiber).
- `Shell.tsx` — قابِ «کتابخانهٔ حرکت و مدل»: عنوان، نوارِ زبانه‌ها، وضعیتِ سرورِ پردازش و Context ِ مشترک (`useMl`).
- `SourcesPage.tsx` — صفحهٔ «منابع و مجوزها»: هر منبعِ کتابخانه با مجوز و متنِ ذکرِ منبع، و فهرستِ «نیامده: مجوز» (AMASS، Mixamo، Bandai Namco …).
- `UploadPage.tsx` — صفحهٔ «بارگذاری»: حرکت (BVH، GLB/glTF؛ FBX و blend از راهِ سرورِ پردازش)، مدل (GLB، VRM، FBX، OBJ، blend) و «وارد کردن از Blender»
- `api.ts` — کلاینتِ API ِ «کتابخانهٔ حرکت و مدل» (بک‌اند apps/motionlib، همه زیرِ `/api/v1/motionlib/` و `/api/v1/stores/<id>/motionlib/`).
- `index.tsx` — مسیرهای «کتابخانهٔ حرکت و مدل» زیرِ `/stores/:id/motion-library/*`.
- `motionlib.css` — «کتابخانهٔ حرکت و مدل» — فقط کلاس‌های ml-

### `frontend/src/features/tools/motionlib/runtime/`

- `nmh22.ts` — ثابت‌های اسکلتِ مشترکِ NM-H22 (۲۲ استخوانِ VRM) — از processing/motionlib_core/skeleton.py ساخته شده؛ با آن یکی نگه دارید
- `player.ts` — پخش‌کنندهٔ حرکت روی یک مدلِ three.js — بازهدف‌گیریِ NM-H22 ⇒ استخوان‌های مدل + لایهٔ «طبیعی‌ساز»؛ `resolveRoles` نامِ استخوانِ bone_map را عیناً یا به شکلِ پاک‌شدهٔ GLTFLoader («Wrist.L» ⇐ «WristL») پیدا می‌کند.
- `retarget.ts` — بازهدف‌گیریِ کلیپِ NM-H22 روی هر مدلِ انسان‌نما در مرورگر — همان ریاضیِ processing/motionlib_core/retarget.py (بدونِ وابستگی به three).

---
ساخته‌شده با `merge_files.py` از فهرستِ دسته‌ها؛ جمعِ فایل‌های فهرست‌شده: 4448.


### «الان چه کاری انجام می‌شود» (عاملِ ۲٫۴۵)
- `processing/now_files.py` — بخشِ «فایل‌ها» ِ صفحهٔ «الان»: هر پوشه و مدل کجاست، برای چیست، حجم (فقط خواندن، شمارش در پس‌زمینه).
- `processing/now_open.py` — پس از ورود به ویندوز صفحهٔ «الان» را یک بار در مرورگر باز می‌کند (میان‌برِ Startup).
- `processing/tests/test_now_files.py` — آزمون‌های این دو و میان‌برِ Startup.
- `processing/now_info.py` — منطقِ خالصِ صفحهٔ «الان»: معنای کارها/برنامه‌ها، اتصال‌های راه‌دور، پوشاندنِ رازها، تشخیصِ کندی، کنترل‌های مجاز.
- `processing/now_page.py` — صفحهٔ محلیِ 127.0.0.1:8799 درونِ عامل: کنترل‌ها، جمع‌آوری، سرورِ HTTP با CSRF، همگام‌سازی با پنل.
- `processing/now_page.html` — رابطِ فارسیِ صفحه (RTL، رقمِ فارسی، تازه‌سازیِ ۵ ثانیه‌ای، کادرِ تأیید).
- `processing/node_helper.py` — دستیارِ SYSTEM: دیدنِ نشست‌های راه‌دور و اجرای کنترل‌های راه‌دور با زمان‌سنجِ بازکردن.
- `processing/Install-Now-Helper.bat` — نصبِ یک‌بارهٔ دستیار با تأییدِ مدیر + میان‌برِ همگانی.
- `processing/tests/test_now_page.py` — آزمون‌های صفحه، دستیار، میان‌بر و قلاب‌های عامل.
- `processing/tests/now_page_headless.py` — بازبینیِ مرورگریِ headless ِ صفحه با دادهٔ ساختگی (روی VPS؛ عرضِ ۳۹۰ و ۱۲۰۰، تأیید، مکث، نبودِ راز).
- `backend/apps/compute/now.py` — صفِ گره با «برای چه»، عکسِ کارتِ پنل، کنترل‌های کارکنان، برگرداندن به صف.
- `backend/apps/compute/views_now.py` — نماهای `node/now/`، `node/jobs/<uid>/requeue/`، `nodes/<pk>/now/`.
- `backend/apps/compute/tests_now.py` — آزمون‌های سمتِ سایت.
- `frontend/src/features/tools/compute/NodeNowCard.tsx` — کارتِ «الان» در صفحهٔ سرورهای پردازشِ پنل (دکمهٔ «الان»).


## سخت‌سازیِ تولیدِ سرورهای پردازش (nodeprod، عاملِ ۲٫۴۶، ۱۴۰۵/۰۹/۲۹)

- `processing/node_ready.py` — (تازه) `EnvBlocks` (نوع‌های بستهٔ گره برای `caps.env_blocked`)، `models_incomplete` (نشانهٔ NM_MODELS_INCOMPLETE)، `system_disk_free_gb` / `system_drive_name` (فضای C:).
- `processing/ollama_guard.py` — (تازه) تشخیصِ Ollama ِ بیرونی/برنامهٔ سینی، خواندن/نوشتنِ تنظیم‌های جاافتاده در HKCU\Environment، هشدارِ فارسی.
- `processing/agent.py` — نسخهٔ ۲٫۴۶؛ `NodeNotReady`، `prepare_models_on_node`، `migrate_old_starts` + `OLD_DEFAULT_STARTS`، `ollama_guard_status`، کلیدهای تازهٔ heartbeat (`env_blocked`، `disk_sys_free_gb`، `ollama_model_choice`، `ollama_guard`)، شاخهٔ `NodeNotReady` در `run_job`.
- `processing/audio/acestep_server.py` — `resolve_home`، `missing_parts`، `link_checkpoints`، `narrow_model_checks`، `refuse_download` (کدِ خروجِ ۳).
- `processing/ollama_jobs.py` — `choose_model` (جایگزینِ نصب‌شده + پروفایلِ think)؛ Ollama ِ در دسترس‌نبود / مدلِ نبود ⇐ `NodeNotReady`.
- `processing/START.bat` — حلقهٔ بازراه‌اندازی بی `timeout.exe` (خوابِ پایتون، ping پشتیبان).
- `processing/tests/test_node_prod.py` — (تازه) آزمون‌های بالا (۲۰ آزمون).
- `backend/apps/compute/node_guard.py` — (تازه) `note_not_ready`، `not_ready_here`، `env_blocked`، `ollama_blocked`، `model_alternatives`، `release_pins`، `requeue_restarted`.
- `backend/apps/compute/node_health.py` — (تازه) `health(node)`: عددهای سلامت و هشدارهای فارسیِ گره.
- `backend/apps/compute/services.py` — `job_blocked` سه قاعدهٔ تازه؛ `finish` شاخهٔ `node_not_ready`؛ `expire_overdue` ⇐ `release_pins`.
- `backend/config/settings.py` — هفت تنظیمِ اختیاریِ تازه (`NM_COMPUTE_MAX_NOT_READY`، `NM_COMPUTE_PIN_FALLBACK_MIN`، `NM_COMPUTE_SELFTEST_OFFLINE_MIN`، `NM_NODE_DOWN_ALERT_MIN`، `NM_NODE_SYS_DISK_LOW_GB`، `NM_NODE_DATA_DISK_LOW_GB`، `NM_NODE_GPU_HOT_C`) با پیش‌فرض.
- `backend/apps/compute/api.py` — `_after_restart` (heartbeat/claim)، کلیدِ `health` در `node_json`.
- `backend/apps/compute/tests_nodeprod.py` — (تازه) آزمون‌های سایت.
- `backend/services/ai/ollama_remote.py` — `model_alternatives` در کارِ `ollama.generate`.
- `frontend/src/features/tools/compute/NodeHealth.tsx` — (تازه) نوارِ سلامت و هشدارهای گره؛ `index.tsx` آن را زیرِ `ResourceMeters` نشان می‌دهد.

## رفعِ کمبودهای سخت‌سازیِ تولید (nodeprod-fix، عاملِ ۲٫۴۷، ۱۴۰۵/۰۹/۳۰)

- `backend/apps/compute/transfer.py` — `DISK_RESERVE` از settings، `disk_wait_text`، `disk_hold`؛ ۵۰۷ در `output_chunks` ⇐ `node_guard.requeue_for_site_disk`.
- `backend/apps/compute/node_guard.py` — بخشِ ۶: `site_free_bytes`، `reset_free_cache`، `site_disk_need`، `site_disk_waiting`، `site_disk_blocked`، `note_site_disk`، `requeue_for_site_disk`؛ `release_pins` سنجاقِ منتظرِ دیسک را نگه می‌دارد.
- `backend/apps/compute/services.py` — `job_blocked` + `site_disk_blocked`؛ `audio_blocked` + `caps.audio_jobs_ready`؛ پیامِ مهلتِ انتظارِ کارِ منتظرِ دیسک.
- `backend/apps/compute/api.py` — `error_fa` و کلیدِ `last_error_fa` در `node_json`.
- `backend/apps/compute/report.py` — قاعدهٔ `dll_missing`.
- `backend/config/settings.py` — `NM_COMPUTE_UPLOAD_RESERVE_MB` (۲۰۴۸)، `NM_COMPUTE_SITE_DISK_MAX_REQUEUE` (۲۰).
- `backend/apps/compute/tests_nodeprod_fix.py` — (تازه) آزمون‌های سایت؛ `tests_retention.py` با رفتارِ تازهٔ ۵۰۷ و ذخیرهٔ ۲ گیگ.
- `processing/outbox.py` — «HTTP 507» ⇐ «wait» (نتیجه می‌ماند، `flush` ادامه می‌دهد).
- `processing/node_ready.py` — `weights_complete`، `MIN_WEIGHT_BYTES`، `WEIGHT_EXTS`.
- `processing/agent.py` — نسخهٔ ۲٫۴۷؛ `audio_jobs_ready` و کلیدِ heartbeat ِ `audio_jobs_ready`؛ پیامِ «دیسکِ سایت پر است» در `finish_result`.
- `processing/tests/test_node_prod_fix.py` — (تازه) آزمون‌های عامل.
- `frontend/src/features/tools/compute/NodeHealth.tsx` — ممیزِ فارسی؛ `index.tsx` — `last_error_fa`.

## فایل‌های تازهٔ ۴٫۵۵

- `backend/apps/common/contacts.py` — راهِ تماسِ درست در همهٔ متن‌ها (`own_contacts`، `true_contacts`)
- `backend/apps/common/sizes.py` — اندازهٔ درستِ کالا در متن (`wrong_size`، `true_sizes`)
- `backend/apps/common/spelling.py` — غلطِ یک‌حرفیِ مدل در متنِ فارسی (`fix`)
- `backend/apps/mktplan/carousel.py` — کاروسل: پیش‌نویس ⇐ اسلایدهای آمادهٔ انتشار با رنگ و لوگوی برند
- `backend/apps/up3d/own_voice.py` — گویندهٔ فارسیِ خودی برای ویدیوی سه‌بعدی (`begin`، `speak`)
- `backend/apps/up3d/tests_presenter.py` — آزمونِ مجریِ سه‌بعدی: نور و بدن، لباس، قابِ دست، گرفتن از لبه
- `backend/services/ai/pictures.py` — آماده‌کردنِ عکس برای مدلِ بینایی (`for_model`، `for_models`)
- `up3d-engine/up3d/shape.py` — شکلِ کالا در ویدیوی سه‌بعدی: مدلِ خودش، گوشی یا جعبهٔ برند (`shape_for`، `with_shape`)
- `backend/services/video/product_lock.py` — «قفلِ کالا»: کالای واقعی و سایه‌اش قاب‌به‌قاب روی صحنهٔ خالیِ زنده (`plate_prompt`، `clean_until`، `timeline`، `track`، `window`، `compose`)؛ فراخوان: `apps/content/tasks.py` ⇐ `_product_lock`
- `backend/apps/common/sizes.py` — سنجشِ اندازه‌های متنِ تبلیغ با دادهٔ کالا (`wrong_size`، `true_sizes`، `values`)؛ فراخوان: `poster_copy`، `caption_rules`، `motion/honest`، `shoot/plan`، `prompts/captions`
- `backend/apps/common/tests_sizes.py` — آزمونِ اندازه‌ها (کسرِ ناقص، «21/2»ِ جدول، درصدِ ساختگی، تاریخ)
- `backend/apps/common/contacts.py` — سایت، ایمیل، تلفن و شناسهٔ متنِ تبلیغ فقط از دادهٔ خودِ فروشگاه (`own_contacts`، `true_contacts`)؛ فراخوان: `motion/ai`، `shoot/plan`، `prompts/captions`
- `backend/apps/common/tests_contacts.py` — آزمونِ نشانیِ ساختگی (جایگزینی، حذف، نشانیِ گفتهٔ کاربر)
- `backend/services/ai/pictures.py` — عکسِ آمادهٔ مدلِ بینایی: WebP، شفاف و خیلی بزرگ ⇒ JPEG (`for_model`، `for_models`)؛ فراخوان: `services/ai/ollama.py` ⇐ `generate`
- `backend/services/tests_ai_pictures.py` — آزمونِ آماده‌سازیِ عکس برای مدلِ بینایی (WebP شفاف، عکسِ خیلی بزرگ، فایلِ خراب)
- `backend/services/tests_market_research.py` — آزمونِ تحلیلِ رقیبان (جست‌وجو بی نامِ خودِ برند، کالای هم‌جنس، پیامِ فارسیِ خطا، بازارگاه رقیب نیست)
- `up3d-engine/up3d/shape.py` — شکلِ سه‌بعدیِ کالا از خودِ کالا (`shape_for`، `with_shape`)؛ فراخوان: `up3d/templates.py`، `up3d/templates_ad.py`، `up3d/director.py`
- `backend/apps/up3d/tests_shape.py` — آزمونِ شکلِ کالا، جای عنوان و مجریِ پیش‌فرض در ویدیوی سه‌بعدی
- `backend/apps/mktplan/carousel.py` — اسلایدهای آمادهٔ کاروسل از متنِ پیش‌نویس (`parse`، `pages`، `render`، `refresh`)؛ فراخوان: پیش‌نویسِ برنامهٔ بازاریابی
- `backend/apps/mktplan/tests_carousel.py` — آزمونِ کاروسل
- `backend/apps/up3d/own_voice.py` — گویندهٔ ویدیوی سه‌بعدی با صدای سیستمِ خودمان (`begin`، `speak`)؛ فراخوان: `up3d-engine/up3d/tts.py`
- `backend/apps/up3d/tests_own_voice.py` — آزمونِ صدای خودیِ ویدیوی سه‌بعدی
- `backend/apps/up3d/tests_real_product.py` — آزمونِ کالای واقعی در فیلمِ سه‌بعدی (قاب، وضوح، جا، جرقه، نور)
- `backend/apps/motion/tests_true_advice.py` — آزمونِ صحنهٔ بی‌حرکت و توصیهٔ درست در موشن
- `processing/tests/test_sfx_low_memory.py` — آزمونِ جلوهٔ صوتی روی کارتِ کم‌حافظه، برشِ سکوت و بلندیِ یکدست
- `processing/tests/test_audio_cancel.py` — آزمونِ لغو و پیشرفت هنگامِ ساختِ صدا
- `backend/services/tests_product_lock.py` — آزمونِ قفلِ کالا (کالا در همهٔ قاب‌ها همان عکس، صحنه‌ای که ناگهان عوض شد، دوربینِ لغزان)
- `backend/apps/motion/honest.py` — پاک کردنِ ادعای بی‌پشتوانه و سایزِ ناخوانا از صحنه‌های موشن (`clean`، `known_text`، `mixed_units`)؛ فراخوان: `apps/motion/ai.py`؛ آزمون `tests_honest.py`
- `backend/apps/content/tests_caption_truth.py` — آزمونِ ادعای کپشن، «آیا می‌دانید» و موضوعِ صحنهٔ فیلم‌نامه
- `backend/apps/mktplan/tests_shortmsg.py` — آزمونِ پیامک، دایرکت و «دوباره بساز»
- `processing/pair/` — کیتِ بردنِ سیستمِ پردازش به کامپیوترِ دوم: `make_kit.py` (ساختِ بسته)، `first.ps1`، `pair.py` (فرستنده و گیرنده)، `window.ps1` (پنجرهٔ پیشرفت)، `activate.ps1`، `harden.ps1`، `README-fa.md`
