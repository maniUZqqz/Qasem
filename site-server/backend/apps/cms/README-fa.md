# مدیریتِ محتوای سایتِ عمومی (cms)

> مسیر: `backend/apps/cms/` — این فایل را کسی که بخواهد این بخش را **بدونِ کمکِ Claude** بفهمد و تغییر بدهد می‌خواند. فهرستِ کاملِ فایل‌ها: `docs/FILES-fa.md`.

## این بخش چه می‌کند

محتوای سایتِ عمومی (مقاله، دسته، تنظیمات، پرسش‌های متداول، نمونه‌کار، SEO، شواهدِ اعتماد) در ادمین نوشته می‌شود نه در git. `views.py` فقط‌خواندنی و بدونِ احراز هویت است؛ با هر ذخیره، `signals.py` و `revalidate.py` سایتِ عمومی را خبر می‌کنند تا همان لحظه تازه شود.

## ساختارِ فایل‌ها

| فایل | کار |
|---|---|
| `admin.py` | ادمینِ CMS: نوشتنِ مقاله با یک فرم به‌جای کامیتِ git و دیپلوی. |
| `apps.py` | پیکربندیِ AppConfig این اپ در Django (اپ «cms»). |
| `forms.py` | فرم‌های ادمینِ CMS (یک اصلاحِ مهم برای فیلدهای مقاله). |
| `models.py` | مدل‌های CMS: مقاله، دسته، تنظیماتِ سایت، پرسش‌های متداول، نمونه‌کار، SEO و شواهدِ اعتماد (در ادمین نوشته می‌شوند). |
| `revalidate.py` | اطلاع‌دادن به سایتِ عمومی که چیزی که نشان می‌دهد عوض شده (revalidate). |
| `signals.py` | signalها: ذخیرهٔ کدام مدل کدام بخشِ سایتِ عمومی را کهنه می‌کند. |
| `urls.py` | مسیرهای URLِ این اپ (به urls اصلی include می‌شود) (اپ «cms»). استفاده‌کننده‌ها: config/urls.py. |
| `views.py` | APIِ خواندنیِ محتوای سایتِ عمومی (بدونِ احراز هویت و مناسبِ کش). |

زیرپوشه‌ها:

- `management/` — 4 فایلِ پایتون

## مدل‌های دیتابیس

- `Category` — One shelf. An article has exactly one.
- `Article` — One blog post.
- `Redirect` — An old URL that should keep working.
- `SiteSettings` — The handful of strings that appear on every page.
- `ShowcaseItem` — One real output: a product, its poster, its video and its caption.
- `ShowcaseSegment` — A five-second clip, kept because the stitched file is derived from it.
- `FaqItem` — One question and its answer.
- `SeoPage` — One marketing page, written in the admin.
- `SeoBullet` — One line in one of a page's lists.
- `SeoStep` — A titled paragraph: a step, an answer, a "how".
- `SeoRow` — One line of a comparison table.
- `CustomerLogo` — A business that uses the product (§12).
- `CaseStudy` — One customer's before and after (§11).
- `Testimonial` — What a customer said (§13), in their words.
- `Resource` — A guide, template, checklist or e-book (§19).

> تغییرِ مدل یعنی مهاجرت: `cd backend && ../venv/bin/python manage.py makemigrations <app>` سپس `migrate`؛ پیش از مهاجرتِ دیتابیسِ زنده نسخهٔ پشتیبان بگیرید.

## مسیرهای API/صفحه (از urlهای واقعیِ Django)

- `GET /api/v1/blog/articles/` ⇐ ArticleList
- `GET /api/v1/blog/articles/<str:slug>/` ⇐ ArticleDetail
- `GET /api/v1/blog/categories/` ⇐ CategoryList
- `GET /api/v1/blog/redirects/` ⇐ RedirectList
- `GET /api/v1/site/settings/` ⇐ SiteSettingsView
- `GET /api/v1/site/showcase/` ⇐ ShowcaseList
- `GET /api/v1/site/faq/` ⇐ FaqList
- `GET /api/v1/site/pages/` ⇐ SeoPageList
- `GET /api/v1/site/proof/` ⇐ ProofView
- `GET /api/v1/site/resources/` ⇐ ResourceList

## دستورهای manage.py

- `python manage.py export_articles` — دستورِ خروجیِ مقاله‌ها از دیتابیس به فایل‌های Markdown تا نسخهٔ پشتیبانِ واقعی داشته باشیم.
- `python manage.py import_articles` — دستورِ یک‌باره: مقاله‌های Markdown را به دیتابیس منتقل می‌کند.
- `python manage.py seed_site_content` — دستورِ یک‌باره: محتوای سایتِ عمومی را در دیتابیس می‌ریزد.
- `python manage.py stitch_showcase` — دستور: بخش‌های پنج‌ثانیه‌ایِ یک نمونه‌کار را به یک ویدئو می‌چسباند.

## وابستگی به اپ‌های دیگر

از این اپ‌ها import می‌کند (تعدادِ importها): `common` (2)، `billing` (1).

## آزمون‌ها

4 فایلِ آزمون: `tests.py`، `tests_export.py`، `tests_revalidate.py`، `tests_site.py`.

اجرا:

```
cd backend && ../venv/bin/python -X utf8 manage.py test apps.cms --noinput
```

(روی سرور، کارهای سنگین با `flock -w 3600 /root/nm-heavy.lock <دستور>` پشتِ هم اجرا شوند.)

## اگر خواستید X را عوض کنید ⇐ این فایل‌ها

- **یک بخشِ تازه در سایتِ عمومی** ⇐ models.py + views.py + urls.py + signals.py (کدام مدل کدام بخش را کهنه می‌کند)
- **انتقالِ محتوا** ⇐ دستورهای import_articles / export_articles / seed_site_content

## قراردادِ مستندسازی

هر فایل یک docstring ماژول (کارِ فایل، اجزای اصلی، چه کسی آن را صدا می‌زند) و هر کلاس/تابع یک docstring (کار، ورودی/خروجی، اثرِ جانبی) دارد. اگر کدی را عوض کردید، docstringِ همان تابع را هم به‌روز کنید. بررسیِ اینکه یک تغییرِ مستندسازی «فقط کامنت» بوده: `python tools/check_comments_only.py`.
