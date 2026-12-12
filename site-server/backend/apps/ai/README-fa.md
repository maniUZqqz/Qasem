# هوشِ مصنوعی (قلبِ محصول)

> مسیر: `backend/apps/ai/` — این فایل را برای توسعه‌دهنده‌ای نوشته‌ایم که قرار است بدونِ Claude کد را بفهمد و عوض کند.

ثبتِ درخواست/پاسخ‌های AI، هوشِ محصول و تحلیلِ بازار، موتورهای صدا (`audio_*`، `admin_audio.py`)، رقبا و فرصت‌ها (`competitor_*`، `opportunities.py`)، ترندها (`trend*`)، تنظیمِ ارائه‌دهنده‌ها و اولویتِ لوکال/متیس (`ModelProvider`، `AiPriority`)، سیاستِ داده (`StoreAIPolicy`) و دستورهای راه‌اندازیِ صدا/لب‌خوانی (`management/commands/`). منطقِ اصلیِ فراخوانیِ مدل در `services/ai/*` است.

## فایل‌ها

| فایل | کارش |
|---|---|
| `__init__.py` | اپِ «هوشِ مصنوعی» (قلبِ محصول): ثبتِ درخواست‌ها و پاسخ‌های AI (AIRequest/AIResponse)، هوشِ محصول و تحلیلِ بازار، موتورهای صدا (audio_*)، رقبا و فرصت‌ها (competitor_*، opportunities)، ترندها (trend*)، تنظیمِ ارائه‌دهنده‌ها و… |
| `admin.py` | ثبتِ مدل‌های اپِ `ai` در ادمینِ جنگو (ستون‌ها، فیلتر، جست‌وجو، اقدام‌ها): AIResponseInline، AIRequestAdmin، ProductIntelligenceAdmin، MarketResearchAdmin. |
| `admin_audio.py` | ادمینِ «صدا»: انتخابِ موتورِ صدا برای هر نقش (راوی، فضاسازی، نویزگیر)، ترکیبِ صدا (AudioMix) و کتابخانهٔ صداهای واقعی (SoundClip)؛ دکمهٔ «آزمون» هر موتور را با یک نمونهٔ صوتی می‌سنجد. |
| `admin_priority.py` | جنگو ادمین ⇐ «اولویتِ هوش مصنوعی (لوکال / متیس)»: همان تنظیمِ پنل (ادمین ⇐ موتورهای AI)، یک ردیفِ واحد. |
| `admin_providers.py` | ادمینِ ارائه‌دهنده‌های AI: `ModelProviderAdmin` (محلی ⇄ API) و `StoreAIPolicyAdmin` (سیاستِ داده هر فروشگاه) — جایی که مدیر تعیین می‌کند هر قابلیت با کدام موتور اجرا شود. |
| `admin_voice_clone.py` | ادمینِ صداهای شبیه‌سازی‌شده: چه کسی به چه چیزی رضایت داده و وضعیتِ ساختِ هر صدا؛ بیشتر فقط‌خواندنی (ضبط و ساخت از پنل است). |
| `apps.py` | پیکربندیِ اپِ جنگوی `ai` (نام، نامِ فارسی، و راه‌اندازیِ اولیه در `ready`). |
| `audio_library_models.py` | کتابخانهٔ صدای فروشگاه: مدلِ `AudioAsset` برای هر صدای ساخته‌شده (گویندگی، فضاسازی، موسیقی) با وضعیتِ PENDING/READY/FAILED. |
| `audio_models.py` | «هر صدای ویدیو از کجا می‌آید» (با انتخابِ مدیر، نه کد): `AudioEngine` (موتورهای راوی/فضاسازی/نویزگیر)، `AudioMix` (ترکیب) و `SoundClip` (کتابخانهٔ صداهای واقعی). |
| `competitor_models.py` | رقبا به‌عنوانِ چیزی که فروشگاه نگه می‌دارد: `Competitor`، `CompetitorProduct` (محصولِ رقیب با قیمتِ مشاهده‌شده) و `Opportunity` (فرصتِ قابلِ‌اجرا). |
| `competitor_research.py` | کارِ خودکارِ رقبا: خزشِ سایتشان، پیداکردنِ رقبای تازه و تشخیصِ «رقیبِ کالایی». |
| `competitor_tasks.py` | تسکِ پس‌زمینهٔ خزشِ سایتِ رقیب (`crawl_competitor_task`)؛ از `apps.ai.tasks` وارد می‌شود تا worker آن را بشناسد. |
| `models.py` | مدل‌های دیتابیسِ اپِ `ai`: AIRequest، AIResponse، ProductIntelligence، ProductEmbedding، MarketResearch، ModelProvider، StoreAIPolicy. |
| `opportunities.py` | تبدیلِ داده‌های محصول، رقیب و فروش به «کارهای قابلِ‌اجرا»: گزارشِ سودِ واقعی (`profit_report`)، پیشنهادِ فرصت‌ها (`suggest`، `refresh`، `needs_refresh`)، بررسیِ کانال‌های فروش (`check_channels`) و آمادگیِ داده (`readiness`). |
| `priority_models.py` | تنظیمِ اولویتِ هوش مصنوعی (لوکال / متیس) و حافظهٔ کوتاهِ شکست‌ها. |
| `research_llm.py` | گامِ اختیاریِ مدل در پژوهشِ رقبا/ترند: هر قابلیت اول بدونِ مدل (قاعده) کار می‌کند و مدل فقط تأیید می‌کند. |
| `serializers.py` | سریالایزرهای DRF اپِ `ai` (تبدیلِ مدل ⇄ JSON و اعتبارسنجیِ ورودی): MarketResearchSerializer، ProductIntelligenceSerializer، AIRequestSerializer. |
| `services.py` | کمک‌های مشترکِ فراخوانیِ AI: هر فراخوانیِ هماهنگ‌شده در `AIRequest/AIResponse` ثبت (حسابرسی) می‌شود؛ تابعِ اصلی: `recorded_json_call`. |
| `signals.py` | سیگنالِ `schedule_product_embedding`: با ذخیرهٔ هر محصول (فقط اگر EMBEDDINGS_ENABLED=true) ساختِ embedding را زمان‌بندی می‌کند. |
| `tasks.py` | تسک‌های Celery اپِ AI (صفِ `ai`): `analyze_product_task`، `analyze_market_task`، `embed_product_task`، `build_embeddings_task`، `refresh_market_trends`. |
| `tests.py` | آزمون‌های «ai» — موضوع: عمومی (18 آزمون در 4 کلاس). |
| `tests_audio_orphans.py` | `audio_normalize --orphans`: گفتارِ بی‌ردیفِ کتابخانهٔ صدا گزارش و با نسخهٔ پشتیبان تراز می‌شود. |
| `tests_boundary.py` | آزمون‌های «ai» — موضوع: boundary (3 آزمون در 1 کلاس). |
| `tests_competitor_research.py` | Crawl parsing, «رقیب کالایی» matching, «کجا بفروشم», trend relevance. |
| `tests_digital_store.py` | آزمون‌های «ai» — موضوع: digital store (8 آزمون در 3 کلاس). |
| `tests_fallback.py` | آزمون‌های «ai» — موضوع: fallback (6 آزمون در 1 کلاس). |
| `tests_gateway.py` | آزمون‌های «ai» — موضوع: gateway (29 آزمون در 3 کلاس). |
| `tests_models.py` | مدل‌های لوکال (۱۴۰۵/۰۸/۱۲): متنِ روزمره ≠ پژوهش، زنجیرهٔ جایگزین پیش از متیس، و «دانلود مدل» از پنل. |
| `tests_opportunities.py` | آزمون‌های «ai» — موضوع: opportunities (31 آزمون در 7 کلاس). |
| `tests_opportunity_refresh.py` | آزمون‌های «ai» — موضوع: opportunity refresh (7 آزمون در 1 کلاس). |
| `tests_priority.py` | اولویتِ هوش مصنوعی (لوکال / متیس): هر دو ترتیب، هر دسته از شکست، کلیدِ مدار، ثبتِ مسیرِ پاسخ، پیامِ ترکیبیِ دو دلیل. |
| `tests_providers.py` | آزمون‌های «ai» — موضوع: providers (17 آزمون در 5 کلاس). |
| `tests_routing.py` | آزمون‌های «ai» — موضوع: routing (24 آزمون در 4 کلاس). |
| `tests_trends.py` | آزمون‌های «ai» — موضوع: trends (30 آزمون در 4 کلاس). |
| `tests_trends_auto.py` | آزمون‌های «ai» — موضوع: trends auto (40 آزمون در 6 کلاس). |
| `trend_models.py` | ترندها و ایده‌های محتوا که از آن‌ها ساخته می‌شود: `Trend` (جهانی)، `TrendIdea` (مخصوصِ فروشگاه)، `TrendRefreshState` (وضعیتِ به‌روزرسانی)، `StoreTrendGroups`. |
| `trend_refresh.py` | پر نگه‌داشتنِ تبِ ترندها بدونِ فشارِ دکمه: `ensure_fresh()` در صورتِ کهنگی یک به‌روزرسانی صف می‌کند؛ `run()` اجرا، `needs_refresh()`، `is_running()`، `freshness()` وضعیت را می‌گویند. |
| `trend_text.py` | شکلِ‌های ریشه‌ای کلمه‌ها تا «ورزشی» و «ورزشکاران» هم «ورزش» شناخته شوند (فارسی و انگلیسی): `stems`، `stem_sequence`، `same_word`، `contains_phrase`. |
| `trends.py` | تبدیلِ «این ترند است» به «این را دربارهٔ این محصول بساز»: ربطِ ترند به فروشگاه (`relevance`)، گروه‌بندی (`detect_groups`)، رتبه‌بندی با مدل (`rank_with_llm`، `rank_for_store`) و ساختنِ پرامپتِ ایده (`build_idea_prompt`). |
| `urls.py` | مسیرهای `/api/v1/…` اپِ AI: تحلیلِ محصول و بازار، embeddings، رقبا/فرصت‌ها/گزارشِ سود، ترندها و ایده‌ها، سیاستِ داده، وضعیت و اولویتِ AI (فقط کارکنان) و مدل‌های محلی. |
| `views.py` | ویوهای تحلیلِ محصول و بازار: `ProductAnalyzeView` (شروعِ تحلیلِ هوشمندِ محصول)، `ProductIntelligenceView` (خواندنِ نتیجه)، `MarketAnalysisView` (تحلیلِ بازار)، `EmbeddingsView` (وضعیت/ساختِ embedding محصولات). |
| `views_competitors.py` | API رقبا، فرصت‌ها و گزارشِ سود در یک ماژول: فهرست/ساخت/ویرایش/غیرفعال‌کردنِ رقیب، ثبتِ محصولِ رقیب، خزش و تطبیق، پیشنهادِ رقیبِ تازه، گزارشِ سود و فهرستِ فرصت‌ها. |
| `views_policy.py` | «داده‌هایم کجا می‌روند؟»: نمای مالکِ فروشگاه از سیاستِ داده و اختیارِ او در آن (`StoreAIPolicyView`). |
| `views_priority.py` | «اولویتِ هوش مصنوعی: لوکال / متیس» — API ِ پنل (ادمین ⇐ موتورهای AI). |
| `views_providers.py` | «کدام مدل چه کاری می‌کند»: API کارتِ «موتور هوش مصنوعی» پنل — وضعیتِ ارائه‌دهنده‌ها (`AIStatusView`) و سنجشِ سلامتِ آن‌ها (`AIProviderHealthView`). |
| `views_trends.py` | صفحهٔ ترندها: فهرستِ ترندها با رتبهٔ ربط به فروشگاه (`TrendListView`)، ساختنِ ایده از ترند (`TrendIdeaView`)، رتبه‌بندی با مدل، استفاده/ردِ ایده و ویرایشِ گروه‌های ترند. |
| `voice_clone_models.py` | صداهای شبیه‌سازی‌شده: راویِ اختصاصیِ فروشگاه که از چند جمله‌خوانی ساخته می‌شود. |
| `migrations/` | 21 فایلِ مهاجرتِ دیتابیس؛ با `makemigrations` ساخته می‌شوند و دستی ویرایش نمی‌شوند |
| `management/` | زیرپوشه — جزئیات در `management/README-fa.md` (اگر هست) یا فهرستِ `docs/FILES-fa.md` |

## اگر خواستید X را عوض کنید ⇒ این فایل‌ها

- **تحلیلِ محصول یا بازار** ⇒ `tasks.py`، `services.py`، `views.py`
- **اولویتِ لوکال/متیس در ادمین** ⇒ `admin_priority.py`، `priority_models.py`، `views_priority.py`
- **منطقِ فرصت‌ها و گزارشِ سود** ⇒ `opportunities.py`
- **ترندها و ایده‌ها** ⇒ `trends.py`، `trend_refresh.py`، `views_trends.py`

## سیگنالِ صدای پاک‌شده (۱۲/۰۷)

`signals.cancel_job_of_deleted_audio` (`post_delete` روی `AudioAsset`): کارِ صفِ ساختِ صدای پاک‌شده (اگر هنوز تمام نشده و صدای دیگری همان `job_uid` را ندارد) لغو می‌شود تا سرورِ پردازش گفتارِ بی‌صاحب نسازد.

## ارتباط با بقیه

تسک‌ها در صفِ Celery «ai»؛ پیکربندی از `config/settings.py` ⇒ `UPMARKET_AI`.

## قراردادِ کد

- بالای هر فایل یک docstringِ فارسی می‌گوید فایل چه می‌کند؛ هر تابع/کلاس هم docstring دارد (ورودی، خروجی، اثرِ جانبی).
- مهاجرت‌ها (`migrations/`) فقط یک سرفایلِ کوتاه دارند.
- برای اطمینان از اینکه فقط کامنت عوض شده: `python tools/check_comments_only.py` (از ریشهٔ مخزن).
