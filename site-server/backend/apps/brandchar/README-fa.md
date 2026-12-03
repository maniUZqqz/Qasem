# اپِ شخصیتِ برند (brandchar)

> راهنمای توسعه‌دهنده (فارسی). مسیر: `backend/apps/brandchar/`. این فایل را هر کسی که اپ را تغییر می‌دهد باید به‌روز نگه دارد؛ بخشِ «نقشهٔ فایل‌ها»، مدل‌ها، مسیرها و تسک‌ها از روی کد ساخته شده‌اند.

## این اپ چه می‌کند

شخصیتِ برند در دو نیمه:
1. **گفتار** (`persona.py`، `persona_store.py`، `persona_ai.py`): نام، کهن‌الگو (۱۲ تا)، لحن (۵ لغزنده)، ارزش‌ها، ...؛ ذخیره/نسخه/قفل؛ جادوگرِ هوش مصنوعی. با `inject.py` این شخصیت در **پرامپتِ هر تولیدکنندهٔ متنِ «به نامِ برند»** تزریق می‌شود.
2. **دیداری** (`engine/`، `services.py`، `ai_render.py`، `concepts.py`، `templates.py`): شخصیتِ برداری با همان اسکلت و ژست‌های ماسکوت ولی با تنِ پوشیده و چهرهٔ کامل؛ رندرِ کَش‌دار، برگهٔ مدل (PNG/PDF)، تصویرِ هوش مصنوعی از روی همان شخصیت، ۱۰ قالبِ پست/استوری.
- «همه‌جا به کار ببر»: دکمه‌هایی که شخصیت را به بخش‌های دیگرِ پنل می‌برند (`usage.py`).
- API زیرِ `stores/<id>/brand-character/` (`views.py`)؛ مدل‌ها در `models.py`؛ آزمونِ رابط با Playwright در `uitest/` (دستی).

## نقشهٔ فایل‌ها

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
- `services.py` — منطقِ شخصیتِ دیداری: ساخت و ویرایش (نقشِ پیش‌فرضِ هر فروشگاه از حوزهٔ کارش: `suggest_role` ⇒ فروشنده/مربی/آشپز/پیک/مشاور؛ پیش‌تر همه «مربیِ ورزشی» بودند)، قفل و نسخه، رندرِ کَش‌دار (پست/استوری، استیکر، برگه، SVG، PDF)، بسته‌یِ خروجی، بررسیِ ثبات.
- `templates.py` — قالب‌های پست و استوری با شخصیتِ برند (استودیوی تصویر): ۱۰ قالبِ آماده؛
- `urls.py` — مسیرهای HTTP اپِ «brandchar» (پیشوند: /api/v1/): 43 مسیر؛ هر مسیر به یک نما در views.py وصل است.
- `usage.py` — «همه‌جا به کار ببر»: دکمه‌های واقعی که شخصیتِ برند را به بخش‌های دیگرِ پنل می‌رسانند.
- `views.py` — شخصیتِ برند — API پنل (همه زیرِ ``stores/<id>/brand-character/``؛ دسترسی = همان «محتوا»: خواندن برای اعضا، نوشتن برای مالک/مدیر/بازاریابی/مدیر محتوا).

**پوشهٔ `engine/`**

- `doc.py` — سندِ شخصیتِ برند: همهٔ ظاهرِ شخصیت یک دیکشنریِ ساده است (داده، نه تصویر).
- `figure.py` — شخصیتِ برداری: همان اسکلت و همان ۲۹ ژستِ ماسکوت، با تنِ پوشیده، چهرهٔ کامل و سه سبکِ کشیدن (تخت، چیبی، استیکرِ خط‌دور).
- `props.py` — وسیله‌های دستِ شخصیتِ برداری (دمبل، برگهٔ برنامه، گوشی، ...). هر وسیله در قابِ «مشت» کشیده می‌شود: مبدأ = جای گرفتنِ دست، بالا = ‎−y، جلو = ‎+x.
- `qa.py` — سنجشِ ثبات برای تصویرِ هوش مصنوعی (نقاشی‌شده، با شیب و سایه) در برابرِ سندِ قفل‌شده.
- `render.py` — ساختنِ تصویر از سندِ شخصیت: پست/استوری، استیکر، SVG، بررسیِ رنگ و شبکهٔ «همهٔ ژست‌ها × اندازه‌ها».
- `sheet.py` — برگهٔ مدلِ شخصیتِ برند (PNG و PDF): هویت، نمای اصلی و آینه‌ای، کلیدِ رنگ، ۸ حالتِ چهره، ۸ ژست، سبک‌ها و (اگر هست) لحنِ گفتار.
- `vector.py` — گرافِ صحنهٔ برداریِ کوچک: مسیرها (پُر/خط)، گروه‌هایی با ماتریسِ آفاین و کاشیِ تصویریِ لوگو.

**پوشهٔ `management/commands/`**

- `brandchar_chagher.py` — پیش‌نویسِ شخصیتِ «چغر»: شخصیتِ گفتار فقط از ``docs/chagher/brand-facts-fa.md`` + یک شخصیتِ مربی با رنگ‌های برندِ چغر؛
- `brandchar_selftest.py` — فرمانِ مدیریتیِ brandchar_selftest: خودآزمونِ شخصیتِ برند (چهار سبک × ژست‌های نمونه × چهار اندازه). منطق در brandchar/selftest.py؛ اگر چیزی رد شود کدِ خروج ۱ است.

## مدل‌های دیتابیس

- `BrandPersona` (`models.py`) — فیلدها: `store`، `data`، `version`، `locked`، `locked_at`، `active`، `source`، `updated_by`
- `PersonaVersion` (`models.py`) — فیلدها: `persona`، `version`، `data`، `source`، `note`، `created_by`
- `BrandCharacter` (`models.py`) — فیلدها: `store`، `created_by`، `name`، `role`، `doc`، `brand_colours`، `version`، `locked`، `locked_at`، `is_primary`، `concept`، `last_check` …
- `CharacterVersion` (`models.py`) — فیلدها: `character`، `version`، `doc`، `note`، `created_by`
- `CharacterRender` (`models.py`) — فیلدها: `character`، `store`، `created_by`، `kind`، `key`، `doc_hash`، `version`، `locked`، `params`، `qa`، `width`، `height` …
- `CharacterConcept` (`models.py`) — فیلدها: `store`، `created_by`، `description`، `options`، `source`، `note`، `chosen`، `character`
- `CharacterAIJob` (`models.py`) — فیلدها: `character`، `store`، `created_by`، `compute_uid`، `mode`، `look`، `prompt`، `pose`، `state`، `message`، `error`، `params` …
- `UsageEvent` (`models.py`) — فیلدها: `store`، `character`، `surface`، `ref`، `meta`، `created_by`
- `SiteBinding` (`models.py`) — فیلدها: `project_slug`، `store`

تغییرِ فیلد یا مدلِ تازه ⇒ در پوشهٔ `backend/`: `../venv/bin/python manage.py makemigrations brandchar` و سپس `migrate` (روی سرورِ زنده فقط از راهِ پروتکلِ استقرار؛ پیش از migrate از دیتابیس با sqlite3 backup نسخه بگیرید).

## مسیرهای API

- `/api/v1/stores/<int:store_id>/brand-character/` ⇒ `OverviewView` (GET) در `views.py`
- `/api/v1/stores/<int:store_id>/brand-character/node/` ⇒ `NodeView` (GET) در `views.py`
- `/api/v1/stores/<int:store_id>/brand-character/persona/` ⇒ `PersonaView` (GET، PUT) در `views.py`
- `/api/v1/stores/<int:store_id>/brand-character/persona/draft/` ⇒ `PersonaDraftView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/brand-character/persona/lock/` ⇒ `PersonaLockView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/brand-character/persona/unlock/` ⇒ `PersonaUnlockView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/brand-character/persona/active/` ⇒ `PersonaActiveView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/brand-character/persona/versions/` ⇒ `PersonaVersionsView` (GET) در `views.py`
- `/api/v1/stores/<int:store_id>/brand-character/persona/restore/` ⇒ `PersonaRestoreView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/brand-character/persona/prompt/` ⇒ `PersonaPromptView` (GET) در `views.py`
- `/api/v1/stores/<int:store_id>/brand-character/characters/` ⇒ `CharactersView` (GET، POST) در `views.py`
- `/api/v1/stores/<int:store_id>/brand-character/characters/<int:pk>/` ⇒ `CharacterView` (GET، PATCH، DELETE) در `views.py`
- `/api/v1/stores/<int:store_id>/brand-character/characters/<int:pk>/lock/` ⇒ `LockView`
- `/api/v1/stores/<int:store_id>/brand-character/characters/<int:pk>/unlock/` ⇒ `UnlockView`
- `/api/v1/stores/<int:store_id>/brand-character/characters/<int:pk>/primary/` ⇒ `PrimaryView`
- `/api/v1/stores/<int:store_id>/brand-character/characters/<int:pk>/publish-mascot/` ⇒ `PublishMascotView`
- `/api/v1/stores/<int:store_id>/brand-character/characters/<int:pk>/check/` ⇒ `CheckView`
- `/api/v1/stores/<int:store_id>/brand-character/characters/<int:pk>/cover/` ⇒ `CoverView`
- `/api/v1/stores/<int:store_id>/brand-character/characters/<int:pk>/versions/` ⇒ `VersionsView` (GET) در `views.py`
- `/api/v1/stores/<int:store_id>/brand-character/characters/<int:pk>/restore/` ⇒ `RestoreView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/brand-character/characters/<int:pk>/preview/` ⇒ `PreviewView`
- `/api/v1/stores/<int:store_id>/brand-character/characters/<int:pk>/svg/` ⇒ `SvgView`
- `/api/v1/stores/<int:store_id>/brand-character/characters/<int:pk>/render/` ⇒ `RenderView`
- `/api/v1/stores/<int:store_id>/brand-character/characters/<int:pk>/sticker/` ⇒ `StickerView`
- `/api/v1/stores/<int:store_id>/brand-character/characters/<int:pk>/sheet/` ⇒ `SheetView`
- `/api/v1/stores/<int:store_id>/brand-character/characters/<int:pk>/sheet-pdf/` ⇒ `SheetPdfView`
- `/api/v1/stores/<int:store_id>/brand-character/characters/<int:pk>/svg-file/` ⇒ `SvgFileView`
- `/api/v1/stores/<int:store_id>/brand-character/characters/<int:pk>/export/` ⇒ `ExportView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/brand-character/characters/<int:pk>/renders/` ⇒ `RendersView` (GET) در `views.py`
- `/api/v1/stores/<int:store_id>/brand-character/characters/<int:pk>/renders/<int:rid>/` ⇒ `RenderItemView` (GET، DELETE) در `views.py`
- `/api/v1/stores/<int:store_id>/brand-character/characters/<int:pk>/renders/<int:rid>/download/` ⇒ `RenderDownloadView` (GET) در `views.py`
- `/api/v1/stores/<int:store_id>/brand-character/characters/<int:pk>/ai-render/` ⇒ `AIRenderView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/brand-character/characters/<int:pk>/ai-jobs/` ⇒ `AIJobsView` (GET) در `views.py`
- `/api/v1/stores/<int:store_id>/brand-character/concepts/` ⇒ `ConceptsView` (GET، POST) در `views.py`
- `/api/v1/stores/<int:store_id>/brand-character/concepts/<int:cid>/choose/` ⇒ `ConceptChooseView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/brand-character/templates/` ⇒ `TemplatesView` (GET) در `views.py`
- `/api/v1/stores/<int:store_id>/brand-character/templates/<str:tid>/render/` ⇒ `TemplateRenderView` (POST) در `views.py`
- `/api/v1/stores/<int:store_id>/brand-character/usage/` ⇒ `UsageView` (GET) در `views.py`
- `/api/v1/stores/<int:store_id>/brand-character/use/motion/` ⇒ `UseMotionView`
- `/api/v1/stores/<int:store_id>/brand-character/use/thumbnail/` ⇒ `UseThumbnailView`
- `/api/v1/stores/<int:store_id>/brand-character/use/site-hero/` ⇒ `UseSiteHeroView`
- `/api/v1/stores/<int:store_id>/brand-character/use/director/` ⇒ `UseDirectorView`
- `/api/v1/stores/<int:store_id>/brand-character/use/inbox/` ⇒ `UseInboxView` (GET) در `views.py`

## فرمان‌های مدیریتی

- `python manage.py brandchar_chagher` — پیش‌نویسِ شخصیتِ «چغر»: شخصیتِ گفتار فقط از ``docs/chagher/brand-facts-fa.md`` + یک شخصیتِ مربی با رنگ‌های برندِ چغر؛
- `python manage.py brandchar_selftest` — فرمانِ مدیریتیِ brandchar_selftest: خودآزمونِ شخصیتِ برند (چهار سبک × ژست‌های نمونه × چهار اندازه). منطق در brandchar/selftest.py؛

## آزمون‌ها

6 فایلِ آزمون با حدودِ 155 آزمون. اجرا (روی سرور، سنگین است ⇒ زیرِ قفل): 

```
cd /var/www/NM/upmarket/backend
flock -w 3600 /root/nm-heavy.lock ../venv/bin/python -X utf8 manage.py test apps.brandchar --noinput
```

## اگر خواستید X را عوض کنید ⇐ این فایل‌ها

- نقطهٔ تزریقِ شخصیت در یک تولیدکنندهٔ متنِ تازه ⇒ `inject.py` (`INJECTION_POINTS`).
- قالبِ پست/استوریِ تازه ⇒ `templates.py`.
- وسیلهٔ دستِ شخصیت ⇒ `engine/props.py`؛ ظاهرِ شخصیت ⇒ `engine/figure.py`.
- فیلدِ تازهٔ شخصیتِ گفتار ⇒ `persona.py` + `persona_store.py`.

## نکته‌های ایمنی

- هر فایلِ پایتون با یک docstring/کامنتِ سرفایل شروع می‌شود و هر کلاس/تابع توضیحِ خودش را دارد؛ پیش از تغییر همان‌ها را بخوانید و پس از تغییرِ رفتار، توضیح را هم درست کنید.
- بیشترِ فایل‌ها (نه همه) در سرِ خود یک «نقشهٔ فایل» دارند (اجزا و وابستگی‌ها؛ و «توسط» وقتی فایلِ دیگری آن را import می‌کند)؛ فایل‌هایی که اجزا/وابستگیِ خاصی ندارند (کوچک، مایگریشن، آزمونِ ساده) نقشه ندارند. با تغییرِ ساختار نقشه را به‌روز کنید.
- ابزارِ اثباتِ «فقط کامنت عوض شده»: `tools/check_comments_only.py`.
