"""تنظیماتِ جنگوی NMarketing (UpMarket) — **یک فایل، هر چیزِ قابل‌تنظیم**.
ترتیبِ بخش‌ها: core (SECRET_KEY، DEBUG، INSTALLED_APPS، MIDDLEWARE) ⇐ database (SQLite یا
PostgreSQL) ⇐ i18n/static/media ⇐
امنیتِ تولید ⇐ logging ⇐ DRF/JWT ⇐ CORS ⇐ Celery/Redis + برنامهٔ زمان‌بندی (CELERY_BEAT_SCHEDULE) ⇐
پرداخت ⇐ پشتهٔ هوش مصنوعی (UPMARKET_AI) ⇐
پژوهشِ وب ⇐ انتشار (n8n) ⇐ ایمیل ⇐ ذخیرهٔ رسانه ⇐ ابزارهای ادغام‌شدهٔ NMarketing (compute، پروژه‌ها،
up3d، inbox، egress و …).
مقدارها از متغیرهای محیطی می‌آیند: اول `backend/.env` و بعد `backend/.env.local` (مخصوصِ هر ماشین،
برنده است). زیرِ `manage.py test` فایل‌های .env
خوانده نمی‌شوند (آزمون‌ها بسته‌اند) مگر `NM_TEST_USE_DOTENV=1`.
اگر خواستید: ⇒ اپِ تازه اضافه کنید: INSTALLED_APPS (+ مسیرش در config/urls.py)؛ تسکِ زمان‌بندی‌شده:
CELERY_BEAT_SCHEDULE؛
مدلِ هوش مصنوعی/آدرسِ سرویس: UPMARKET_AI؛ مسیرِ داده/لاگ: NM_DATA_DIR و NM_LOG_DIR؛ دیتابیس:
DATABASE_URL یا SQLITE_PATH.
همهٔ مقدارهای محرمانه (رمز، توکن) فقط در .env بمانند، نه در کد.

UpMarket — Django settings.

All infrastructure values are environment-driven (see ../.env.example) so the
same codebase runs on the dev machine (no AI services) and on the main system
(Ollama + ComfyUI + Redis installed) without code changes.
"""
from datetime import timedelta
from pathlib import Path
from config.links import public_link
import os
import sys

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# ── آزمون‌ها بسته (hermetic) اجرا می‌شوند (۱۴۰۵/۰۸/۲۳، دستهٔ nm_ops) ────────────────────────────────────────
# زیرِ `manage.py test` فایل‌های .env / .env.local خوانده نمی‌شوند: روی سرور PUBLIC_BASE_URL، EMAIL_HOST، کلیدِ Metis و Redis از .env
# می‌آمد و ~۱۰ آزمونِ بی‌گناه قرمز می‌شد (و آزمونی می‌توانست تماسِ واقعیِ پولی بگیرد). این مقدارها در آزمون ثابت‌اند؛ دادهٔ آزمون هم
# اگر NM_DATA_DIR / MEDIA_ROOT صادر نشده باشد در پوشهٔ موقتِ همین اجرا می‌افتد (config/test_runner.py پاکش می‌کند)، نه در دادهٔ زنده.
# برای دیدنِ رفتارِ .env در آزمون:  NM_TEST_USE_DOTENV=1
_HERMETIC_TESTS = "test" in sys.argv and os.getenv("NM_TEST_USE_DOTENV") != "1"
if not _HERMETIC_TESTS:
    load_dotenv(BASE_DIR / ".env")
    # `.env` is committed and travels between the two machines, so it cannot hold
    # anything that differs BETWEEN them — the address of Ollama and of ComfyUI
    # most of all. `.env.local` is per machine and never committed; it is read
    # last and wins. Without it, one machine's addresses kept overwriting the
    # other's on every pull.
    load_dotenv(BASE_DIR / ".env.local", override=True)
else:
    import tempfile as _tf

    _TEST_ROOT = Path(_tf.gettempdir()) / f"nm-testrun-{os.getpid()}-root"
    # مقدارِ ثابت (حتی اگر پوسته چیز دیگری صادر کرده باشد) + حذفِ هرچه تماسِ بیرونی یا ایمیلِ واقعی می‌سازد (پیش‌فرضِ خودِ کد می‌ماند)
    os.environ.update({"PUBLIC_BASE_URL": "http://localhost:8000", "CELERY_TASK_ALWAYS_EAGER": "true"})
    for _name in ("EMAIL_HOST", "EMAIL_HOST_USER", "EMAIL_HOST_PASSWORD", "AI_API_BASE_URL", "AI_API_KEY", "AI_MODE_TEXT", "AI_MODE_IMAGE",
                  "AI_MODE_VIDEO", "MEDIA_API_TOKEN", "MEDIA_API_BASE_URL"):
        os.environ.pop(_name, None)
    os.environ.setdefault("NM_DATA_DIR", str(_TEST_ROOT / "data"))
    os.environ.setdefault("MEDIA_ROOT", str(_TEST_ROOT / "media"))
    os.environ.setdefault("NM_LOG_DIR", str(_TEST_ROOT / "logs"))


def env_bool(name: str, default: bool = False) -> bool:
    """متغیرِ محیطیِ `name` را به بولی می‌خواند: «1/true/yes/on» (بدونِ توجه به بزرگی/کوچکیِ حروف) ⇐
    True، هر چیزِ دیگر ⇐ False؛ اگر متغیر نباشد `default` به‌کار می‌رود.
    """
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


def env_list(name: str, default: str = "") -> list[str]:
    """متغیرِ محیطیِ `name` را به فهرستِ رشته‌ها می‌خواند (جداکننده «,»، فاصله‌ها و موارد خالی حذف
    می‌شود)؛ اگر نباشد از `default` می‌خواند.
    """
    raw = os.getenv(name, default)
    return [item.strip() for item in raw.split(",") if item.strip()]


def prefer_ipv4_localhost(url: str) -> str:
    """Rewrite a `localhost` URL to 127.0.0.1.

    On Windows `localhost` resolves to ::1 first. Ollama, ComfyUI and Redis all
    bind IPv4 only, so every single call first waits ~2 seconds for the IPv6
    attempt to be refused — measured here: 3 requests to http://localhost:11434
    took 6.16s, the same 3 to http://127.0.0.1:11434 took 0.05s. A job makes
    several such calls, so this is seconds of pure waiting per action.

    Only the literal host `localhost` is rewritten; an explicit ::1 or a remote
    host is left exactly as configured.
    """
    from urllib.parse import urlsplit, urlunsplit

    try:
        parts = urlsplit(url)
        if (parts.hostname or "").lower() != "localhost":
            return url
        netloc = "127.0.0.1" if parts.port is None else f"127.0.0.1:{parts.port}"
        if parts.username:
            credentials = parts.username + (f":{parts.password}" if parts.password else "")
            netloc = f"{credentials}@{netloc}"
        return urlunsplit((parts.scheme, netloc, parts.path, parts.query, parts.fragment))
    except ValueError:
        return url


# ---------------------------------------------------------------- core
# هستهٔ جنگو: کلیدِ امنیتی، DEBUG، هاست‌های مجاز، فهرستِ اپ‌ها (INSTALLED_APPS)، میان‌افزارها و قالب‌ها.
# در حالتِ تولید (DEBUG=false) بدونِ DJANGO_SECRET_KEY واقعی و بدونِ ALLOWED_HOSTS مشخص، برنامه عمداً بالا نمی‌آید.
SECRET_KEY = os.getenv("DJANGO_SECRET_KEY", "dev-insecure-key-change-on-main-system")
DEBUG = env_bool("DJANGO_DEBUG", True)
if not DEBUG and SECRET_KEY == "dev-insecure-key-change-on-main-system":
    from django.core.exceptions import ImproperlyConfigured

    raise ImproperlyConfigured(
        "DJANGO_SECRET_KEY must be set to a long random value when DJANGO_DEBUG=false "
        "(JWTs are signed with it)."
    )
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "*")
if not DEBUG and ALLOWED_HOSTS == ["*"]:
    from django.core.exceptions import ImproperlyConfigured

    raise ImproperlyConfigured(
        "DJANGO_ALLOWED_HOSTS نمی‌تواند در production برابر * باشد — "
        "دامنه‌های واقعی را بنویسید."
    )

INSTALLED_APPS = [
    # پنل ادمینِ خودمان: همان ادمین جنگو، با نام و توضیح فارسی.
    # config/admin_site.py می‌گوید چرا.
    "config.admin_site.UpMarketAdminConfig",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # third-party
    "rest_framework",
    "rest_framework_simplejwt",
    "corsheaders",
    "drf_spectacular",
    # UpMarket domains
    "apps.accounts",
    "apps.stores",
    "apps.products",
    "apps.jobs",
    "apps.ai",
    "apps.customers",
    "apps.content",
    "apps.campaigns",
    "apps.analytics",
    "apps.cms",
    "apps.billing",
    "apps.marketing",
    "apps.api_platform",
]
# بازسازیِ یک تکه از وسطِ ویدیو (پنل › محتوا)
INSTALLED_APPS += ["apps.regen"]
# ادیتورِ عکس (پنل › محتوا): کتابخانهٔ عکس، نسخه‌ها، کیتِ PersianAiKit.Photo روی سرورِ پردازش
INSTALLED_APPS += ["apps.photoedit"]
# فیلم‌برداری و عکاسیِ هدایت‌شده (پنل › محتوا، و «عکس‌برداری با دوربین» در تعریفِ محصول)
INSTALLED_APPS += ["apps.shoot"]
# چندزاویه: چند زاویهٔ مجازی از یک دوربین + حرکتِ دوربینِ ۲٫۵بعدی (پنل › محتوا؛ کارِ سنگین روی سرورِ پردازش)
INSTALLED_APPS += ["apps.multiangle"]
# مدل سه‌بعدی از عکس محصول: عکس ⇐ مدلِ سه‌بعدیِ تمیز و بافت‌دار (Blender + TripoSR روی سرورِ پردازش)؛ پنل › محتوا
INSTALLED_APPS += ["apps.product3d"]
# تامنیل‌ساز (پنل › محتوا): کاورِ یوتیوب/اینستاگرام/پینترست و پوستر، با ایده‌پردازی و پس‌زمینهٔ هوش مصنوعی
INSTALLED_APPS += ["apps.thumbs"]
# ماسکوتِ برند (پنل › محتوا): شخصیتِ کارتونیِ ثابتِ کدمحور برای پست، استوری و تامنیل؛ بدونِ GPU و بدونِ هوش مصنوعی
INSTALLED_APPS += ["apps.mascot"]
# شخصیتِ برند (پنل › بخشِ «شخصیتِ برند»): لحنِ گفتار + شخصیتِ دیداری (ادیتورِ برداری، خلقِ هوشمند، استفاده در همه‌جا)
INSTALLED_APPS += ["apps.brandchar"]
# بانکِ ایده (پنل › محتوا): ایده‌های آمادهٔ فارسی، ستاره/پنهان، ایده‌ساز با هوش مصنوعی یا فرمول، و «از این ایده شروع کن»
INSTALLED_APPS += ["apps.ideabank"]
# «سبک تصویر» (پنل › محتوا): کتابخانهٔ ۱۱۶ سبکِ هنری و ۲۴ تمِ رنگی (از InstAI)؛ استودیوی تصویر، پس‌زمینهٔ تامنیل و پالتِ تامنیل از آن می‌خوانند
INSTALLED_APPS += ["apps.looks"]
INSTALLED_APPS += ["apps.motionlib"]            # کتابخانهٔ حرکت و مدل (motionlib)
# «تلفظ» (پنل › صدا): لایهٔ تلفظِ فارسی پیش از هر موتورِ صدا، واژه‌نامهٔ فروشگاه، فهرستِ مشکل‌دار و سنجشِ صدا ← تشخیصِ گفتار
INSTALLED_APPS += ["apps.pronunciation"]

# استودیوی موشن (Remotion): ویدیو از روی کد؛ رندرِ نهایی روی سرورِ پردازش
INSTALLED_APPS += ["apps.motion"]
# استودیوی طراحی: کاتالوگ، ارائه و طراحیِ UI/UX
INSTALLED_APPS += ["apps.design_studio"]
# برنامهٔ بازاریابیِ دو‌هفته‌ای، راهنمای آزمونِ بخش‌ها و «گزارشِ ایراد» (پنل › محتوا)
INSTALLED_APPS += ["apps.mktplan"]
# هویتِ کانال: هدف، حوزه، سبک و لحنِ ثابتِ هر کانال + نگهبانِ هم‌خوانی + پنلِ الگوریتم (پنل › فروشگاه › هویتِ کانال)
INSTALLED_APPS += ["apps.channel_identity"]
# تجارت، واردات و صادرات (پنل › تجارت خارجی): پروندهٔ معامله با ماشینِ مرحله، ماشین‌حساب‌ها، اسنادِ PDF، تعهدِ ارزی، آموزش
INSTALLED_APPS += ["apps.trade"]

# ورودِ فروشگاه از روی سایت (apps.site_import): خزشِ مؤدبانهٔ سایتِ مالک ⇒ فروشگاه، برند، محصول و عکس (فرمان site_store_import و /api/v1/site-import/)
INSTALLED_APPS += ["apps.site_import"]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "apps.common.resume_range.ResumeRangeMiddleware",        # ادامهٔ دانلود از وسط، پشتِ nginx ِ کَش‌دار
    "django.contrib.sessions.middleware.SessionMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# ---------------------------------------------------------------- database
# دیتابیس: اگر DATABASE_URL پر باشد PostgreSQL، وگرنه SQLite (مسیر از SQLITE_PATH). روتر و دیتابیسِ جدای «studio» هم اینجا تعریف می‌شود (config/studio_router.py).
# SQLite for development, PostgreSQL for production.
#
# SQLite takes a single writer at a time. That is fine for one developer and
# fatal for the target architecture: hundreds of shops, Celery workers, and
# long-running jobs all writing at once. The capacity model sells 283
# concurrent customers, so the database has to survive them.
#
# Set DATABASE_URL and Postgres is used; leave it empty and SQLite is, with no
# other change anywhere. Migrations stay engine-agnostic either way.
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()

if DATABASE_URL:
    from urllib.parse import unquote, urlparse

    _db = urlparse(DATABASE_URL)
    if _db.scheme not in ("postgres", "postgresql"):
        from django.core.exceptions import ImproperlyConfigured

        raise ImproperlyConfigured(
            f"DATABASE_URL scheme «{_db.scheme}» پشتیبانی نمی‌شود — postgres:// لازم است."
        )
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": (_db.path or "/upmarket").lstrip("/"),
            "USER": unquote(_db.username or ""),
            "PASSWORD": unquote(_db.password or ""),
            "HOST": _db.hostname or "127.0.0.1",
            "PORT": str(_db.port or 5432),
            # Reuse connections instead of opening one per request. Under
            # Celery + web workers this is the difference between a handful of
            # connections and hundreds.
            "CONN_MAX_AGE": int(os.getenv("DB_CONN_MAX_AGE", "60")),
            "CONN_HEALTH_CHECKS": True,
            "OPTIONS": {
                "connect_timeout": int(os.getenv("DB_CONNECT_TIMEOUT", "10")),
            },
        }
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": Path(os.getenv("SQLITE_PATH", BASE_DIR / "db.sqlite3")),
            "OPTIONS": {
                # WAL lets readers work while one writer holds the lock, and a
                # busy timeout turns "database is locked" into a short wait
                # rather than an instant error. Both only matter in dev, but
                # they make dev behave a little more like production.
                "init_command": "PRAGMA busy_timeout=30000; PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL;",
                # صفِ پردازش و کارهای Celery هم‌زمان می‌نویسند و SQLite یک نویسنده دارد. ۱) ثانیهٔ انتظارِ قفل ۵ ⇒ ۳۰ (نویسندهٔ
                # کُندِ دیگر، مثلاً ورودِ CSV، کارِ صف را «database is locked» نکند)؛ ۲) تراکنش با BEGIN IMMEDIATE شروع شود:
                # با پیش‌فرضِ DEFERRED هر «خواندن ⇒ نوشتن» داخلِ atomic() اگر کسی میانِ‌اش نوشته بود فوراً (بی‌انتظار) خطا می‌داد.
                # (Django ≥ 5.1). تکرارِ نوشتن‌های صف: apps/compute/dbretry.py
                "timeout": 30,
                "transaction_mode": "IMMEDIATE",
            },
        }
    }

    if "test" in sys.argv:
        # LiveServerTestCase + an IN-MEMORY test database = Django hands the SAME sqlite connection to the test thread and to every thread
        # of the live server (and eager Celery tasks run inside those). Two threads then fetch and commit on one connection, and sqlite fails at
        # random with "Cursor needed to be reset because of commit/rollback and can no longer be fetched from" (tests_node_tools, tests_node_render).
        # A FILE test database gives every thread its own connection (WAL + busy_timeout above make them wait for each other instead of failing).
        # One uniquely named file per test process, in the temp folder: nothing is left in the project and two test runs never meet. Tests only: no effect at runtime.
        import tempfile as _tempfile
        import uuid as _uuid

        DATABASES["default"]["TEST"] = {"NAME": str(Path(_tempfile.gettempdir()) / f"nm-test-{os.getpid()}-{_uuid.uuid4().hex[:8]}.sqlite3")}
        # آزمونِ تند: NM_TEST_DB = رونوشتِ یک پایگاهِ از پیش مهاجرت‌کرده + --keepdb ⇒ ساختنِ دوبارهٔ همهٔ جدول‌ها (چند دقیقه) لازم نیست (processing/README آزمون)
        if os.getenv("NM_TEST_DB"):
            DATABASES["default"]["TEST"] = {"NAME": os.environ["NM_TEST_DB"]}
        DATABASES["default"]["OPTIONS"]["init_command"] = "PRAGMA journal_mode=WAL; PRAGMA busy_timeout=20000; PRAGMA synchronous=OFF;"
        # آزمون‌ها داخلِ یک تراکنشِ فراگیر (TestCase) اجرا می‌شوند؛ BEGIN IMMEDIATE آن‌جا نخ‌های هم‌زمانِ آزمون را قفل می‌کرد
        DATABASES["default"]["OPTIONS"].pop("transaction_mode", None)
        DATABASES["default"]["OPTIONS"]["timeout"] = 20

# Refuse to run production on SQLite. Getting this wrong is silent until the
# first concurrent write, and by then there are real customers on it.
if not DEBUG and not DATABASE_URL:
    import warnings

    warnings.warn(
        "DJANGO_DEBUG=false ولی DATABASE_URL تنظیم نشده — production روی SQLite "
        "اجرا می‌شود. برای PostgreSQL مقدار DATABASE_URL را بگذارید.",
        RuntimeWarning,
        stacklevel=2,
    )

# به خواستِ مالک (۱۴۰۵/۰۷/۲۳) هیچ قاعده‌ای برای سادگیِ رمز نیست: رمزِ کوتاه/عددی هم پذیرفته می‌شود
# (ثبت‌نام، بازیابیِ رمز و فرم‌های کاربر در جنگو ادمین همه از همین فهرست می‌خوانند).
AUTH_PASSWORD_VALIDATORS = []

# ---------------------------------------------------------------- i18n / static / media
# زبان (فارسی/راست‌به‌چپ)، منطقهٔ زمانی، فایل‌های استاتیک و مدیا (MEDIA_ROOT) و سقفِ حجمِ آپلود (MAX_UPLOAD_MB).
# فارسی، چون کاربرِ این سیستم فارسی‌زبان است.
#
# این یک خط از هر تغییر دیگری در ادمین بیشتر اثر دارد: جنگو ترجمه‌ی کامل
# فارسیِ پنل ادمین را همراه خودش دارد، و «fa» یک زبان راست‌به‌چپ است، پس
# کل چیدمان هم خودبه‌خود برمی‌گردد. بدون این، نامِ فارسیِ مدل‌ها وسط
# دکمه‌های Add/Change و فیلترهای انگلیسی می‌نشست — همان «قاطی بودن»ی که
# در عمل آزاردهنده است.
LANGUAGE_CODE = "fa"
TIME_ZONE = os.getenv("TIME_ZONE", "UTC")
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"] if (BASE_DIR / "static").exists() else []
STATIC_ROOT = Path(os.getenv("STATIC_ROOT", BASE_DIR / "staticfiles"))
MEDIA_URL = "/media/"
MEDIA_ROOT = Path(os.getenv("MEDIA_ROOT", BASE_DIR / "media"))

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# Upload limits (uploads are untrusted input)
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB", "10"))
DATA_UPLOAD_MAX_MEMORY_SIZE = MAX_UPLOAD_MB * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = MAX_UPLOAD_MB * 1024 * 1024

# ---------------------------------------------------------------- production security
# سخت‌گیری‌های امنیتیِ خودکار وقتی DEBUG=false است (کوکیِ امن، HSTS و …).
# Activated automatically when DJANGO_DEBUG=false on the deployment machine.
if not DEBUG:
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SESSION_COOKIE_SECURE = env_bool("SESSION_COOKIE_SECURE", False)
    CSRF_COOKIE_SECURE = env_bool("CSRF_COOKIE_SECURE", False)
    SECURE_SSL_REDIRECT = env_bool("SECURE_SSL_REDIRECT", False)
    SECURE_HSTS_SECONDS = int(os.getenv("SECURE_HSTS_SECONDS", "0"))
    # nm_insight 1.1.2: پیش‌نمایشِ «نقشهٔ حرارتی» در ادمین، صفحهٔ سایت را در یک قابِ هم‌مبدأ باز می‌کند؛ DENY آن را خالی می‌کرد.
    # فقط هم‌مبدأ مجاز است (سایتِ دیگر هنوز نمی‌تواند NM را در قاب بگذارد)؛ nginx هم SAMEORIGIN می‌فرستد.
    X_FRAME_OPTIONS = "SAMEORIGIN"

# ---------------------------------------------------------------- logging
# پیکربندیِ لاگ: خروجی به کنسول (journal) با زمانِ UTC، و هشدار/خطاها (WARNING به بالا) در `<NM_LOG_DIR>/django-errors.log` (چرخشی، ۱۰ مگابایت × ۵ نسخه) به‌همراهِ مسیر/متد/کاربر؛ فیلتر و قالب‌ها در config/logging_utils.py.
# (۱۴۰۵/۰۸/۲۳، nm_ops) قالبِ یکدست با زمانِ UTC («…Z»)؛ نویزِ تسک‌های هر‌چند‌دقیقه‌یک‌بار کم می‌شود؛ و هر WARNING به بالا (با نشانی و شناسهٔ کاربر)
# در logs/django-errors.log هم می‌ماند — ردِ خطاهای ۵۰۰ دیگر با journal ِ مشترک نمی‌پرد. چرخشِ بقیهٔ لاگ‌ها: deploy/nm/ops/nm-logrotate.conf
_LOG_DIR = Path(os.getenv("NM_LOG_DIR") or (BASE_DIR.parent / "logs"))
try:
    _LOG_DIR.mkdir(parents=True, exist_ok=True)
except OSError:  # پوشهٔ لاگ ساخته نشد (دسترسی): فقط کنسول
    _LOG_DIR = None

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {
        "request_info": {"()": "config.logging_utils.RequestInfoFilter"},
        "quiet_periodic": {"()": "config.logging_utils.QuietPeriodicTasksFilter"},
    },
    "formatters": {
        "verbose": {
            "()": "config.logging_utils.UtcFormatter",
            "format": "{asctime} {levelname} [{name}] {message}",
            "style": "{",
        },
        "errors": {
            "()": "config.logging_utils.UtcFormatter",
            "format": "{asctime} {levelname} [{name}] {message} (path={path} method={method} user={user_id})",
            "style": "{",
        },
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "verbose"},
        **(
            {
                "errors_file": {
                    "class": "logging.handlers.RotatingFileHandler",
                    "filename": str(_LOG_DIR / "django-errors.log"),
                    "maxBytes": 10 * 1024 * 1024,
                    "backupCount": 5,
                    "encoding": "utf-8",
                    "delay": True,
                    "level": "WARNING",
                    "formatter": "errors",
                    "filters": ["request_info"],
                }
            }
            if _LOG_DIR is not None
            else {}
        ),
    },
    "root": {
        "handlers": ["console", *(["errors_file"] if _LOG_DIR is not None else [])],
        "level": os.getenv("LOG_LEVEL", "INFO"),
    },
    "loggers": {
        "django.request": {"level": "WARNING"},
        "services": {"level": "INFO"},
        "apps": {"level": "INFO"},
        # «Task X received / succeeded» برای تسک‌های هر‌چند‌دقیقه‌یک‌بار و پولرها (۸۵٪ ِ celery.log)؛ WARNING و بالاتر همیشه می‌ماند
        "celery.worker.strategy": {"filters": ["quiet_periodic"]},
        "celery.app.trace": {"filters": ["quiet_periodic"]},
    },
}

# زمانِ لاگِ celery (worker و beat) هم UTC با «Z» (config/celery.py مبدل را روی هندلرها می‌گذارد)
CELERY_WORKER_LOG_FORMAT = "[%(asctime)sZ: %(levelname)s/%(processName)s] %(message)s"
CELERY_WORKER_TASK_LOG_FORMAT = "[%(asctime)sZ: %(levelname)s/%(processName)s] %(task_name)s[%(task_id)s]: %(message)s"

# ---------------------------------------------------------------- DRF / auth
# تنظیمِ Django REST Framework: احرازِ هویت با JWT یا نشست، دسترسیِ پیش‌فرض «واردشده»، خروجیِ JSON، سقفِ درخواست (throttle) و صفحه‌بندی؛ همچنین مستندِ OpenAPI (drf-spectacular).
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "apps.accounts.authentication.PanelJWTAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    # `Response(None)` must serialise to the JSON literal `null`; DRF's stock
    # renderer emits zero bytes, which is not parseable JSON (apps.common.renderers)
    "DEFAULT_RENDERER_CLASSES": [
        "apps.common.renderers.NullableJSONRenderer",
        "rest_framework.renderers.BrowsableAPIRenderer",
    ],
    # the stock English 404 text becomes Persian (apps.common.api_errors)
    "EXCEPTION_HANDLER": "apps.common.api_errors.exception_handler",
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 20,
    "DEFAULT_THROTTLE_CLASSES": [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": os.getenv("THROTTLE_ANON", "30/minute"),
        "user": os.getenv("THROTTLE_USER", "240/minute"),
        # The public contact form is the only anonymous write endpoint we have.
        # A person sends one message; anything near this ceiling is a script.
        "lead": os.getenv("THROTTLE_LEAD", "5/hour"),
        # Analytics is batched, so a real visit is a handful of requests.
        "event": os.getenv("THROTTLE_EVENT", "120/hour"),
        # Password reset. Tight on purpose: each request sends a real email to
        # someone who did not necessarily ask for it, so an unthrottled
        # endpoint is a way to harass a shop owner's inbox from the outside.
        "password_reset": os.getenv("THROTTLE_PASSWORD_RESET", "5/hour"),
        # The public API. Separate from the monthly allowance: that stops a
        # shop spending more GPU than they paid for, this stops a loop in
        # their code spending all of it in ten seconds.
        "public_api": os.getenv("THROTTLE_PUBLIC_API", "60/minute"),
        # A public endpoint that says whether a string is a real code is
        # an oracle; this is what stops it being enumerated at speed.
        "code_check": os.getenv("THROTTLE_CODE_CHECK", "20/minute"),
    },
}

# Throttling off during automated tests (rate limits would make them flaky)
IS_TEST = "test" in sys.argv
#: رانرِ آزمون: پوشهٔ موقتِ هر اجرا + پاک‌کردنش (config/test_runner.py)
TEST_RUNNER = "config.test_runner.NMTestRunner"

#: «موسیقیِ زمینه» for a shop whose library has none: the site makes six starter tracks itself (services.audio.starter_music).  Off in the test runs
#: (a minute of synthesis per shop is not what a unit test is about); the tests of that module switch it on with override_settings.
AUTOEDIT_STARTER_MUSIC = os.getenv("AUTOEDIT_STARTER_MUSIC", "0" if IS_TEST else "1") not in ("0", "false", "False", "")
if IS_TEST:
    REST_FRAMEWORK["DEFAULT_THROTTLE_CLASSES"] = []

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(hours=12),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
}

SPECTACULAR_SETTINGS = {
    "TITLE": "NMarketing API",
    "DESCRIPTION": "AI Sales & Marketing Employee for online stores",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    # مستنداتِ API (با مسیرهای مدیریتی) فقط برای کارمند؛ حتی وقتی DEBUG روشن است
    "SERVE_PERMISSIONS": ["rest_framework.permissions.IsAdminUser"],
}

# ---------------------------------------------------------------- CORS
# CORS و CSRF: چه مبداهایی از مرورگر می‌توانند API را صدا بزنند و پشتِ پراکسیِ TLS چه چیزی مورد اعتماد است.
# Note: the vite dev server proxies /api same-origin, so CORS is only relevant
# when the frontend is served from a different origin.
_cors_origins = env_list("CORS_ALLOWED_ORIGINS")
if _cors_origins:
    CORS_ALLOWED_ORIGINS = _cors_origins
    CORS_ALLOW_CREDENTIALS = True
else:
    # dev convenience only; credentials stay off with a wildcard origin
    CORS_ALLOW_ALL_ORIGINS = DEBUG

# Behind a TLS-terminating proxy Django sees plain HTTP, so it rejects admin
# POSTs whose Origin says https unless the origin is listed here. Symptom is a
# 403 on login that looks like a wrong password.
CSRF_TRUSTED_ORIGINS = env_list("CSRF_TRUSTED_ORIGINS")

# Trust the proxy's protocol header so `request.is_secure()` is right; without
# it secure cookies are never set and an SSL redirect loops.
if env_bool("USE_PROXY_SSL_HEADER", not DEBUG):
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")

# ---------------------------------------------------------------- Celery / Redis
# Celery و Redis: آدرسِ broker/result، و برنامهٔ زمان‌بندیِ تسک‌ها (CELERY_BEAT_SCHEDULE) — هر کارِ دوره‌ای اینجا ثبت می‌شود.
# CELERY_BROKER_URL is what compose sets and what Celery's own docs use;
# REDIS_URL is kept because start.bat and the dev machine already use it.
# Reading only one of the two meant the deployed workers silently fell back to
# localhost and found no broker.
CELERY_BROKER_URL = prefer_ipv4_localhost(
    os.getenv("CELERY_BROKER_URL")
    or os.getenv("REDIS_URL")
    or "redis://127.0.0.1:6379/0"
)
CELERY_RESULT_BACKEND = prefer_ipv4_localhost(
    os.getenv("CELERY_RESULT_BACKEND") or CELERY_BROKER_URL
)

# ---- scheduled work ------------------------------------------------------
# One beat, asking "what is due?" every minute.
#
# Celery can schedule a task for a future moment and it is the wrong tool here:
# a worker restart loses every pending eta, and these workers restart routinely
# because they share one GPU. A scan over rows survives anything that can be
# restarted.
CELERY_BEAT_SCHEDULE = {
    "publish-scheduled-posts": {
        "task": "apps.campaigns.tasks.run_scheduled_publishes",
        "schedule": float(os.getenv("SCHEDULE_TICK_SECONDS", "60")),
        # Do not pile up: if the beat was down for an hour, one run catches up.
        "options": {"expires": 120},
    },
    "release-expired-reservations": {
        "task": "apps.customers.tasks.release_expired_reservations",
        "schedule": float(os.getenv("RESERVATION_TICK_SECONDS", "900")),
        "options": {"expires": 600},
    },
    "collect-post-performance": {
        "task": "apps.campaigns.tasks.collect_performance",
        "schedule": float(os.getenv("PERFORMANCE_TICK_SECONDS", "3600")),
        "options": {"expires": 1800},
    },
}


# ---- customers: answer the customers the AI could not answer ---------------
# (apps.customers.ai_retry; its own block, apart from the entries above.)
# Every tick the task asks the router whether any AI path is usable *right now*
# and does nothing — no model call, no notification — while none is, so it is
# safe while the GPU node is off for days. When the node (or the API) is back,
# waiting conversations are answered within one tick; past the window they go
# to a person instead.
CUSTOMER_AI_RETRY = {
    "WINDOW_HOURS": float(os.getenv("CUSTOMER_AI_RETRY_HOURS", "12")),
    "PER_RUN": int(os.getenv("CUSTOMER_AI_RETRY_PER_RUN", "3")),
    "GAP_MINUTES": float(os.getenv("CUSTOMER_AI_RETRY_GAP_MINUTES", "5")),
    "MAX_ATTEMPTS": int(os.getenv("CUSTOMER_AI_RETRY_MAX_ATTEMPTS", "6")),
    # «پیام شما رسید» — one neutral line to a real customer when the AI fails.
    "SEND_ACK": os.getenv("CUSTOMER_AI_FAILURE_ACK", "1") == "1",
}
CELERY_BEAT_SCHEDULE["retry-failed-ai-replies"] = {
    "task": "apps.customers.tasks.retry_failed_ai_replies",
    "schedule": float(os.getenv("CUSTOMER_AI_RETRY_TICK_SECONDS", "300")),
    "options": {"expires": 240},
}


def _redis_is_up(url: str, timeout: float = 0.6) -> bool:
    """One TCP connect to the broker. Never raises."""
    import socket
    from urllib.parse import urlparse

    parsed = urlparse(url or "")
    try:
        with socket.create_connection(
            (parsed.hostname or "localhost", parsed.port or 6379), timeout=timeout
        ):
            return True
    except OSError:
        return False


# CELERY_TASK_ALWAYS_EAGER=auto (the default) picks the mode by looking at the
# machine instead of making the user edit .env: Redis up → real queue (video
# generation works); Redis down → run AI jobs inside the request so everything
# else still works. `true`/`false` still force a mode. (beter.md v2 #5)
_EAGER_RAW = os.getenv("CELERY_TASK_ALWAYS_EAGER", "auto").strip().lower()
if _EAGER_RAW in {"", "auto"}:
    CELERY_TASK_ALWAYS_EAGER = not _redis_is_up(CELERY_BROKER_URL)
    CELERY_MODE_SOURCE = "auto"
else:
    CELERY_TASK_ALWAYS_EAGER = _EAGER_RAW in {"1", "true", "yes", "on"}
    CELERY_MODE_SOURCE = "env"

if IS_TEST:  # tests must never depend on a Redis being up on the dev machine
    CELERY_TASK_ALWAYS_EAGER = True
    CELERY_MODE_SOURCE = "test"
CELERY_TASK_EAGER_PROPAGATES = True
CELERY_BROKER_CONNECTION_RETRY_ON_STARTUP = True
# AI (Ollama) work and GPU (ComfyUI) work run on dedicated queues so heavy
# generation can be capped independently (GPU_CONCURRENCY_LIMIT).
#: task modules that are not an app's tasks.py (autodiscovery only finds tasks.py)
CELERY_IMPORTS = ("apps.content.tasks_audio",)
CELERY_TASK_ROUTES = {
    "apps.content.tasks.generate_video_task": {"queue": "gpu"},
    "apps.content.tasks.generate_image_task": {"queue": "gpu"},
    "apps.ai.tasks.*": {"queue": "ai"},
    "apps.content.tasks.*": {"queue": "ai"},
    "apps.campaigns.tasks.*": {"queue": "ai"},
    "apps.motion.tasks.*": {"queue": "ai"},     # رندرِ سایت و پیگیریِ رندرِ گره (کارِ طولانیِ منتظر؛ کارگرِ node با ۸ نخ)
}

# ---------------------------------------------------------------- payments
# تنظیمِ پرداخت و اشتراک (زرین‌پال، حواله‌ٔ دستی، دورهٔ صورت‌حساب و مهلتِ تأخیر).
# Gateway credentials. With none of these set the product still runs: the only
# offered method is a bank transfer a human confirms, which is what the
# business does today.
UPMARKET_PAYMENT = {
    "ZARINPAL_MERCHANT_ID": os.getenv("ZARINPAL_MERCHANT_ID", ""),
    "ZARINPAL_SANDBOX": env_bool("ZARINPAL_SANDBOX", False),
    "MANUAL_ACCOUNT_INFO": os.getenv("MANUAL_ACCOUNT_INFO", ""),
    "DEFAULT_PROVIDER": os.getenv("PAYMENT_DEFAULT_PROVIDER", ""),
    "PERIOD_DAYS": int(os.getenv("BILLING_PERIOD_DAYS", "30")),
    # Days a lapsed subscription keeps working. Cutting someone off the moment
    # a renewal fails loses customers whose card simply expired.
    "GRACE_DAYS": int(os.getenv("BILLING_GRACE_DAYS", "3")),
    # Where the gateway sends the browser back to.
    "CALLBACK_BASE": public_link(os.getenv("PAYMENT_CALLBACK_BASE", ""), os.getenv("PUBLIC_BASE_URL", ""), "", "http://127.0.0.1:8000"),
    "PANEL_URL": public_link(os.getenv("PANEL_URL", ""), os.getenv("PUBLIC_BASE_URL", ""), "/panel", "http://127.0.0.1:5173"),
    # درگاهِ آزمایشی (فعال‌سازی بدونِ پول)؛ فقط با درخواستِ صریح، حتی وقتی DEBUG روشن است
    "SANDBOX": env_bool("PAYMENT_SANDBOX", False),
    # مشخصاتِ فروشنده که روی فاکتور چاپ می‌شود (نام، شناسه و …)؛ خالی = چاپ نمی‌شود
    "INVOICE_SELLER_INFO": os.getenv("INVOICE_SELLER_INFO", ""),
}
# بیشترین حجمِ فایلِ رسیدِ واریز
RECEIPT_MAX_MB = int(os.getenv("RECEIPT_MAX_MB", "8"))
# نشانیِ ایمیلِ کسانی که باید از پیام‌ها و رسیدها خبر شوند (با ویرگول)؛ خالی = ایمیلِ همهٔ کارکنان
STAFF_NOTIFY_EMAILS = os.getenv("STAFF_NOTIFY_EMAILS", "")

# ---------------------------------------------------------------- UpMarket AI stack
# پشتهٔ هوش مصنوعی: نشانیِ API سازگار با OpenAI (Metis و …) یا Ollama/ComfyUI محلی، نامِ مدل‌ها و زمان‌سنج‌ها — خوانده‌شده در `services/ai`.
UPMARKET_AI = {
    # --- API mode ------------------------------------------------------
    # Setting AI_API_BASE_URL flips text+vision from the local Ollama box to
    # any OpenAI-compatible API (Metis, AvalAI, Liara, OpenAI itself). This is
    # the .env shortcut for what ModelProvider rows already do in the admin —
    # so a machine with no GPU can run the whole product. Admin rows still win
    # when they exist; this only replaces the built-in default.
    "AI_API_BASE_URL": os.getenv("AI_API_BASE_URL", "").rstrip("/"),
    "AI_API_KEY": os.getenv("AI_API_KEY", ""),
    "AI_API_MODEL_TEXT": os.getenv("AI_API_MODEL_TEXT", "gpt-4o-mini"),
    "AI_API_MODEL_VISION": os.getenv("AI_API_MODEL_VISION", "gpt-4o-mini"),
    "AI_API_TIMEOUT": int(os.getenv("AI_API_TIMEOUT", "180")),
    # Per-capability choice: local hardware, or an API. The launcher asks once
    # and writes these, so choosing an API for video alone does not stop Ollama
    # and choosing one for text alone does not stop ComfyUI.
    "AI_MODE_TEXT": os.getenv("AI_MODE_TEXT", ""),
    "AI_MODE_IMAGE": os.getenv("AI_MODE_IMAGE", ""),
    "AI_MODE_VIDEO": os.getenv("AI_MODE_VIDEO", ""),
    # Image/video over an API (Replicate-style). Without a token, "api" for
    # these falls back to local rather than leaving the product unable to
    # render with no error until the first job.
    "MEDIA_API_BASE_URL": os.getenv("MEDIA_API_BASE_URL", "https://api.replicate.com/v1/predictions"),
    "MEDIA_API_TOKEN": os.getenv("MEDIA_API_TOKEN", ""),
    "MEDIA_API_MODEL_IMAGE": os.getenv("MEDIA_API_MODEL_IMAGE", ""),
    "MEDIA_API_MODEL_VIDEO": os.getenv("MEDIA_API_MODEL_VIDEO", ""),
    "MEDIA_API_TIMEOUT": int(os.getenv("MEDIA_API_TIMEOUT", "900")),
    # Data policy for stores that have not chosen one (apps.ai.StoreAIPolicy).
    # HYBRID = any active provider may answer, which is how every install
    # behaved before the policy layer existed. An operator who promises local
    # processing to every customer sets LOCAL_ONLY here and means it.
    "AI_DEFAULT_POLICY": os.getenv("AI_DEFAULT_POLICY", "HYBRID").upper(),
    # Quality guarantee: how many goes at one output before it stops being
    # charged for (apps.billing.credits). One miss is luck, two a coincidence,
    # three means the model cannot do this job today.
    "QUALITY_MAX_ATTEMPTS": int(os.getenv("QUALITY_MAX_ATTEMPTS", "3")),
    # Auto mode pauses on the QC VERDICT (REVIEW or REGENERATE, i.e. below
    # QC_REVIEW). This older fraction is kept only as an extra floor for
    # deployments that set it explicitly; the verdict is what decides.
    "QUALITY_PAUSE_THRESHOLD": float(os.getenv("QUALITY_PAUSE_THRESHOLD", "0.7")),
    # How many renders one segment may take inside a single Auto run before
    # the best of them is kept and a person is asked. Each extra attempt is a
    # full Wan render; the quality guarantee (QUALITY_MAX_ATTEMPTS) caps the
    # chain across runs and makes the last one free.
    "SEGMENT_AUTO_ATTEMPTS": int(os.getenv("SEGMENT_AUTO_ATTEMPTS", "2")),
    # Vision QC verdict boundaries (services.video.qc). ROADMAP §9.2 calls these
    # "نمونه" — they are placeholders until phase 0.5 runs real renders and the
    # thresholds are calibrated against output someone actually judged.
    "QC_EXCELLENT": float(os.getenv("QC_EXCELLENT", "90")),
    "QC_GOOD": float(os.getenv("QC_GOOD", "80")),
    "QC_REVIEW": float(os.getenv("QC_REVIEW", "70")),
    # Live-progress streams held open per gunicorn process. Each one occupies a
    # worker thread for its whole life, so this must stay well under the thread
    # count or watching a render would starve every other request.
    "MAX_SSE_STREAMS": int(os.getenv("MAX_SSE_STREAMS", "4")),
    # ---- channel credentials (services.publishing.channels) ---------------
    # Each channel names what it needs; a missing value means that channel is
    # off and the inbox says which key is missing, rather than showing a
    # generic "unavailable" the shop cannot act on.
    "TELEGRAM_BOT_TOKEN": os.getenv("TELEGRAM_BOT_TOKEN", ""),
    "WHATSAPP_TOKEN": os.getenv("WHATSAPP_TOKEN", ""),
    "WHATSAPP_PHONE_ID": os.getenv("WHATSAPP_PHONE_ID", ""),
    # --- receiving from Meta (Instagram DMs, WhatsApp) -------------------
    # Separate from the sending tokens above on purpose: a shop can publish to
    # Instagram through NovinHub long before the app is approved to *read*
    # DMs, and collapsing the two would switch off a working publisher.
    #
    # APP_SECRET signs every delivery — without it an unsigned payload is
    # refused rather than trusted. VERIFY_TOKEN is the one Meta echoes back
    # during the subscription handshake.
    "META_APP_SECRET": os.getenv("META_APP_SECRET", ""),
    "META_VERIFY_TOKEN": os.getenv("META_VERIFY_TOKEN", ""),
    "SMS_API_KEY": os.getenv("SMS_API_KEY", ""),
    # --- the public marketing site ---------------------------------------
    # Where the Next.js site is, so a change in the Django admin can tell it
    # to drop the page it has cached (apps/cms/revalidate.py). Without the
    # secret the site refuses the request, and an edit then takes up to two
    # minutes to show — which reads to the person who made it as "the site
    # is not connected to the admin at all".
    "WEBSITE_URL": os.getenv("WEBSITE_URL", "http://127.0.0.1:3001"),
    "WEBSITE_REVALIDATE_SECRET": os.getenv("WEBSITE_REVALIDATE_SECRET", ""),
    "OLLAMA_BASE_URL": prefer_ipv4_localhost(
        os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    ),
    # cold call on the main system = model load from disk (1-3 min) + long
    # generation; 180 timed out intermittently (beter.md #2)
    "OLLAMA_TIMEOUT": int(os.getenv("OLLAMA_TIMEOUT", "600")),
    "OLLAMA_RETRIES": int(os.getenv("OLLAMA_RETRIES", "2")),
    "MODEL_REASONING": os.getenv("OLLAMA_MODEL_REASONING", "qwq:32b"),
    "MODEL_VISION": os.getenv("OLLAMA_MODEL_VISION", "qwen3-vl:30b"),
    "MODEL_CODER": os.getenv("OLLAMA_MODEL_CODER", "qwen3-coder:30b"),
    # tried in order when the preferred model is not installed or fails; any
    # name not actually pulled on the machine is skipped automatically
    "MODEL_FALLBACKS": env_list(
        "OLLAMA_MODEL_FALLBACKS",
        ",".join(
            [
                os.getenv("OLLAMA_MODEL_VISION", "qwen3-vl:30b"),
                os.getenv("OLLAMA_MODEL_CODER", "qwen3-coder:30b"),
            ]
        ),
    ),
    # false = fail on the first model instead of trying the next one
    "MODEL_FALLBACK_ENABLED": env_bool("OLLAMA_MODEL_FALLBACK", True),
    # how many models one call may try in total. 2 keeps the worst case at
    # roughly twice a timeout — a live sales chat must not spend half an hour
    # walking down the model list.
    "MODEL_MAX_ATTEMPTS": max(1, int(os.getenv("OLLAMA_MODEL_MAX_ATTEMPTS", "2"))),
    # How long Ollama keeps a model in VRAM after a call. VRAM safety comes
    # from explicitly evicting the OTHER models before heavy work (services.gpu),
    # so this can stay at Ollama's own 5m default: a shorter value would force
    # an 18 GB reload from disk (1-3 min) between two steps of the same demo.
    "OLLAMA_KEEP_ALIVE": os.getenv("OLLAMA_KEEP_ALIVE", "5m"),
    # context window per request; smaller = less KV cache = more room for
    # weights on the GPU. 0 = let Ollama decide.
    "OLLAMA_NUM_CTX": int(os.getenv("OLLAMA_NUM_CTX", "8192")),
    # Generation cap for JSON answers. A market analysis with competitors is a
    # genuinely long object: cutting this too low truncates the JSON and the
    # answer fails validation, which is far worse than the extra seconds.
    "OLLAMA_NUM_PREDICT_JSON": int(os.getenv("OLLAMA_NUM_PREDICT_JSON", "4096")),
    "COMFYUI_BASE_URL": prefer_ipv4_localhost(
        os.getenv("COMFYUI_BASE_URL", "http://127.0.0.1:8188")
    ),
    "COMFYUI_TIMEOUT": int(os.getenv("COMFYUI_TIMEOUT", "900")),
    "COMFYUI_POLL_INTERVAL": float(os.getenv("COMFYUI_POLL_INTERVAL", "2.0")),
    # Lip-sync for scenes where the person speaks the narration to camera
    # (services/video/lipsync.py, LatentSync 1.6 on ComfyUI). Only scenes the
    # shop marks «گوینده در تصویر» are touched.
    "LIPSYNC_ENABLED": os.getenv("LIPSYNC_ENABLED", "1") not in ("0", "false", "False"),
    # Move each scene's narration so the product's name is said when the
    # product appears on screen (services/audio/timing.py).
    "NARRATION_FOLLOWS_PRODUCT": os.getenv("NARRATION_FOLLOWS_PRODUCT", "1") not in ("0", "false", "False"),
    "LIPSYNC_STEPS": int(os.getenv("LIPSYNC_STEPS", "20")),
    "LIPSYNC_LIPS_EXPRESSION": float(os.getenv("LIPSYNC_LIPS_EXPRESSION", "1.5")),
    "VIDEO_SEGMENT_DURATION": int(os.getenv("VIDEO_SEGMENT_DURATION", "5")),
    # --- finishing pass on every generated video (services/video/enhance.py)
    # Runs on THIS server with ffmpeg, so it works with the GPU node offline:
    # 16→32 fps motion interpolation, 480p→720p lanczos, light denoise and
    # deband, contrast-adaptive sharpening, x264 CRF 18. Off in tests (the
    # suite renders fake files); VIDEO_ENHANCE=0 turns it off here too.
    "VIDEO_ENHANCE": env_bool("VIDEO_ENHANCE", not IS_TEST),
    "VIDEO_ENHANCE_FPS": int(os.getenv("VIDEO_ENHANCE_FPS", "32")),
    # mci (motion-compensated, ~22 s per 5 s segment on 2 free cores) | blend | off
    "VIDEO_ENHANCE_INTERPOLATION": os.getenv("VIDEO_ENHANCE_INTERPOLATION", "mci"),
    "VIDEO_ENHANCE_SHORT_SIDE": int(os.getenv("VIDEO_ENHANCE_SHORT_SIDE", "720")),
    "VIDEO_ENHANCE_LONG_SIDE": int(os.getenv("VIDEO_ENHANCE_LONG_SIDE", "1280")),
    "VIDEO_ENHANCE_SHARPEN": float(os.getenv("VIDEO_ENHANCE_SHARPEN", "0.45")),
    "VIDEO_ENHANCE_DENOISE": os.getenv("VIDEO_ENHANCE_DENOISE", "1.5:1.5:4:4"),
    "VIDEO_ENHANCE_DEBAND": env_bool("VIDEO_ENHANCE_DEBAND", True),
    # نگهبانِ همهٔ فریم‌ها و تعمیرِ خودکار (services/video/autofix.py)؛ بی سرورِ پردازشِ توانا هیچ اثری ندارد. VIDEO_AUTOFIX=0 خاموشش می‌کند
    "VIDEO_AUTOFIX": env_bool("VIDEO_AUTOFIX", True),
    # کارتِ پایانی با عکسِ واقعیِ کالا (services/video/endcard.py)؛ هر ویدیو جدا هم می‌تواند نخواهد (end_card: false)
    "VIDEO_END_CARD": env_bool("VIDEO_END_CARD", not IS_TEST),
    "VIDEO_ENHANCE_CRF": int(os.getenv("VIDEO_ENHANCE_CRF", "18")),
    # medium, not slow: on these 2 shared cores slow saved ~2% size at CRF 18
    "VIDEO_ENHANCE_PRESET": os.getenv("VIDEO_ENHANCE_PRESET", "medium"),
    "VIDEO_ENHANCE_NICE": int(os.getenv("VIDEO_ENHANCE_NICE", "10")),
    # After the video is stitched, voice it automatically (narration +
    # ambience/effects + the shop's music if set) — the shop should not have
    # to find a second button to get sound. Off in tests (no TTS there).
    "VIDEO_AUTO_VOICE": env_bool("VIDEO_AUTO_VOICE", not IS_TEST),
    "GPU_CONCURRENCY_LIMIT": int(os.getenv("GPU_CONCURRENCY_LIMIT", "1")),
    # single-GPU VRAM coordination: unload Ollama models before ComfyUI work
    # and free ComfyUI VRAM before/after heavy Ollama work (best-effort)
    "GPU_AUTO_UNLOAD": env_bool("GPU_AUTO_UNLOAD", True),
    # Which voice / ambience / noise-removal engine is used is chosen in the
    # admin («موتورهای صدا», apps.ai.AudioEngine). TTS_PROVIDER only decides the
    # order on an install whose engine table is still empty.
    "TTS_PROVIDER": os.getenv("TTS_PROVIDER", "edge"),
    # Where downloaded offline engines live (Piper voices, DeepFilterNet).
    # Empty = Code/UpMarket/models. `manage.py audio_setup` fills it.
    "AUDIO_MODELS_DIR": os.getenv("AUDIO_MODELS_DIR", ""),
    "DEEPFILTER_BIN": os.getenv("DEEPFILTER_BIN", ""),
    # --- speech to text ------------------------------------------------
    # Whisper runs on our own box, unlike the voice engine. That asymmetry is
    # worth knowing: a `Local Only` shop cannot generate narration (edge-tts is
    # Microsoft's) but *can* subtitle the video they filmed themselves.
    "WHISPER_MODEL": os.getenv("WHISPER_MODEL", "small"),
    "WHISPER_DEVICE": os.getenv("WHISPER_DEVICE", "auto"),
    "TTS_VOICE": os.getenv("TTS_VOICE", "fa-IR-FaridNeural"),
    "TTS_LANGUAGE": os.getenv("TTS_LANGUAGE", "fa"),
    # per-narration-language voices (edge-tts voice names)
    "TTS_VOICE_FA": os.getenv("TTS_VOICE_FA", os.getenv("TTS_VOICE", "fa-IR-FaridNeural")),
    "TTS_VOICE_EN": os.getenv("TTS_VOICE_EN", "en-US-ChristopherNeural"),
    # semantic product search — OFF until an embedding model is installed on
    # the main system; everything falls back to keyword retrieval when off
    "EMBEDDINGS_ENABLED": env_bool("EMBEDDINGS_ENABLED", False),
    "MODEL_EMBEDDING": os.getenv("OLLAMA_MODEL_EMBEDDING", "nomic-embed-text"),
}

# ---------------------------------------------------------------- web research
# جست‌وجوی وب برای پژوهشِ رقبا (SearXNG / Brave / هیچ‌کدام).
# General web search for competitor sites — proper, non-blocking providers only:
#   searxng = self-hosted metasearch (recommended; your own instance, never blocked)
#   brave   = official Brave Search API (free-tier key)
#   none    = marketplace sources only (Digikala/Torob)
UPMARKET_RESEARCH = {
    "WEB_SEARCH_PROVIDER": os.getenv("WEB_SEARCH_PROVIDER", "none").lower(),
    "SEARXNG_BASE_URL": prefer_ipv4_localhost(
        os.getenv("SEARXNG_BASE_URL", "http://127.0.0.1:8888")
    ).rstrip("/"),
    "BRAVE_API_KEY": os.getenv("BRAVE_API_KEY", ""),
}

# ---------------------------------------------------------------- publishing (n8n)
# انتشار: NovinHub (اینستاگرام) و وب‌هوکِ n8n.
UPMARKET_PUBLISHING = {
    # NovinHub — managed Instagram publishing (https://novinhub.com/developers).
    # A per-store token on StoreProfile overrides this shared one.
    "NOVINHUB_BASE_URL": os.getenv("NOVINHUB_BASE_URL", "https://api.novinhub.com/token/v2"),
    "NOVINHUB_TOKEN": os.getenv("NOVINHUB_TOKEN", ""),
    "N8N_WEBHOOK_URL": os.getenv("N8N_WEBHOOK_URL", ""),
    "N8N_WEBHOOK_TOKEN": os.getenv("N8N_WEBHOOK_TOKEN", ""),
    # used to build absolute media URLs inside webhook payloads
    "PUBLIC_BASE_URL": os.getenv("PUBLIC_BASE_URL", "http://localhost:8000").rstrip("/"),
}


# ---------------------------------------------------------------- email
# ایمیل (فقط برای بازیابیِ رمز): SMTP از متغیرهای EMAIL_*؛ بدونِ آن در تولید عمداً بالا نمی‌آید.
#
# There is exactly one thing email is used for: letting someone who forgot
# their password back in. That makes it load-bearing rather than optional —
# without it, every lost password becomes a support message to the founders.
#
# The default backend prints the message to the console instead of sending it.
# That is right for development and **wrong for production**, so the guard
# below refuses to start if nothing is configured and DEBUG is off: a silently
# discarded reset email is worse than a server that will not boot, because the
# customer sees "we sent you a link" and waits.

EMAIL_HOST = os.getenv("EMAIL_HOST", "").strip()
EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = os.getenv("EMAIL_USE_TLS", "true").lower() in ("1", "true", "yes")
EMAIL_USE_SSL = os.getenv("EMAIL_USE_SSL", "false").lower() in ("1", "true", "yes")
EMAIL_TIMEOUT = int(os.getenv("EMAIL_TIMEOUT", "20"))
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", "no-reply@nmarketing.ir")

if EMAIL_HOST:
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
else:
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

#: How long a reset link stays usable. Three days is Django's default and is
#: too generous for a link that can take over an account; one day still covers
#: "I asked at midnight and read my email after work".
PASSWORD_RESET_TIMEOUT = int(os.getenv("PASSWORD_RESET_TIMEOUT", str(60 * 60 * 24)))

if not DEBUG and not EMAIL_HOST and not IS_TEST:
    from django.core.exceptions import ImproperlyConfigured

    raise ImproperlyConfigured(
        "EMAIL_HOST تنظیم نشده است. بدون آن، ایمیل بازیابی رمز فقط در لاگ سرور "
        "چاپ می‌شود و هیچ‌وقت به دست کاربر نمی‌رسد — یعنی هر کسی رمزش را گم کند "
        "باید دستی با شما تماس بگیرد. مقادیر EMAIL_* را در .env پر کنید."
    )


# ---------------------------------------------------------------- media storage
# ذخیرهٔ فایل‌ها: محلی (پیش‌فرض) یا S3 سازگار (آروان/لیارا/MinIO) با MEDIA_STORAGE=s3.
#
# Files live on a local volume by default and that is right for development.
# It stops being right the moment there is more than one machine, or a deploy
# that replaces a container: a volume is not shared, and a rendered video the
# shop is about to publish is on exactly one box.
#
# Phase 23 (the editing engine) is what made this urgent — uploaded source
# video is now first-class data, not a by-product we can regenerate.
#
# S3-compatible rather than AWS-specific, because the realistic providers here
# are Iranian (ArvanCloud, Liara) and MinIO for a self-hosted box. All three
# speak the same protocol.
MEDIA_STORAGE = os.getenv("MEDIA_STORAGE", "local").lower()

if MEDIA_STORAGE == "s3":
    try:
        import storages  # noqa: F401
    except ImportError as exc:  # pragma: no cover - deployment guard
        from django.core.exceptions import ImproperlyConfigured

        raise ImproperlyConfigured(
            "MEDIA_STORAGE=s3 است ولی django-storages نصب نیست. "
            "یا `pip install django-storages[s3]` را بزنید یا MEDIA_STORAGE را "
            "به local برگردانید. اگر بی‌صدا رد می‌شدیم، سرور فایل‌ها را روی "
            "ولوم کانتینر می‌نوشت و اولین دیپلوی بعدی همه‌ی ویدیوهای رندرشده "
            "را با خودش می‌برد."
        ) from exc

    _s3 = {
        "bucket_name": os.getenv("S3_BUCKET", ""),
        "endpoint_url": os.getenv("S3_ENDPOINT_URL", ""),
        "access_key": os.getenv("S3_ACCESS_KEY", ""),
        "secret_key": os.getenv("S3_SECRET_KEY", ""),
        "region_name": os.getenv("S3_REGION", ""),
        # Private by default. A bucket of customer product photos and unreleased
        # campaign videos is not a public directory, and "we will lock it down
        # later" has never once happened.
        "default_acl": os.getenv("S3_ACL", "private"),
        "querystring_auth": os.getenv("S3_SIGNED_URLS", "true").lower() == "true",
        "file_overwrite": False,
    }
    _missing = [k for k in ("bucket_name", "access_key", "secret_key") if not _s3[k]]
    if _missing and not IS_TEST:
        from django.core.exceptions import ImproperlyConfigured

        raise ImproperlyConfigured(
            f"MEDIA_STORAGE=s3 است ولی این‌ها خالی‌اند: {', '.join(_missing)}. "
            "S3_BUCKET، S3_ACCESS_KEY و S3_SECRET_KEY را در .env پر کنید."
        )

    STORAGES = {
        "default": {"BACKEND": "storages.backends.s3.S3Storage", "OPTIONS": _s3},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
        },
    }
elif MEDIA_STORAGE != "local":
    from django.core.exceptions import ImproperlyConfigured

    raise ImproperlyConfigured(
        f"MEDIA_STORAGE='{MEDIA_STORAGE}' را نمی‌شناسیم — local یا s3."
    )

#: Whether media is somewhere every worker can reach. Read by the health
#: endpoint and by anything that hands a local path to ffmpeg: those callers
#: need a real file on disk, and on S3 they have to fetch it first.
MEDIA_IS_SHARED = MEDIA_STORAGE != "local"


# =====================================================================
# NMarketing — ابزارهای ادغام‌شده: سرورهای پردازش (apps.compute)،
# سایت‌ساز (apps.projects و دوستانش، دیتابیسِ جدا) و ویدیوی سه‌بعدی (apps.up3d)
# =====================================================================
import sys as _sys

NM_DATA_DIR = Path(os.getenv("NM_DATA_DIR", BASE_DIR / "data"))
NM_DATA_DIR.mkdir(parents=True, exist_ok=True)
NM_COMPUTE_DEDUPE_HOURS = int(os.getenv("NM_COMPUTE_DEDUPE_HOURS", "72"))
NM_COMPUTE_TIMEOUT = int(os.getenv("NM_COMPUTE_TIMEOUT", "1800"))
# سخت‌سازیِ تولیدِ سرورهای پردازش (۱۴۰۵/۰۹/۲۹؛ apps/compute/node_guard.py و node_health.py) — همه با پیش‌فرضِ امن:
# چند بار «گره آماده نیست» بی‌شمارشِ تلاش؛ چند دقیقه بعد سنجاقِ کارِ واقعی به گرهٔ ناتوان/خاموش آزاد شود؛ آزمونِ خودکارِ
# گرهٔ خاموش پس از چند دقیقه لغو شود؛ آستانه‌های هشدارِ صفحهٔ گره (دقیقهٔ خاموشی، گیگابایتِ C: و درایوِ داده، دمای کارت)
NM_COMPUTE_MAX_NOT_READY = int(os.getenv("NM_COMPUTE_MAX_NOT_READY", "20"))
NM_COMPUTE_PIN_FALLBACK_MIN = int(os.getenv("NM_COMPUTE_PIN_FALLBACK_MIN", "30"))
NM_COMPUTE_SELFTEST_OFFLINE_MIN = int(os.getenv("NM_COMPUTE_SELFTEST_OFFLINE_MIN", "60"))
# ۱۴۰۵/۰۹/۳۰: جای خالی‌ای که پس از ذخیرهٔ نتیجهٔ هر کار روی دیسکِ سایت باید بماند (مگابایت؛ پیش‌تر ثابتِ ۳۰۷۲) و سقفِ دفعه‌هایی که
# کار به‌خاطرِ دیسکِ پرِ سایت بی‌شمارشِ تلاش به صف برمی‌گردد (compute.transfer / compute.node_guard)
NM_COMPUTE_UPLOAD_RESERVE_MB = int(os.getenv("NM_COMPUTE_UPLOAD_RESERVE_MB", "2048"))
NM_COMPUTE_SITE_DISK_MAX_REQUEUE = int(os.getenv("NM_COMPUTE_SITE_DISK_MAX_REQUEUE", "20"))
NM_NODE_DOWN_ALERT_MIN = int(os.getenv("NM_NODE_DOWN_ALERT_MIN", "10"))
NM_NODE_SYS_DISK_LOW_GB = float(os.getenv("NM_NODE_SYS_DISK_LOW_GB", "40"))
NM_NODE_DATA_DISK_LOW_GB = float(os.getenv("NM_NODE_DATA_DISK_LOW_GB", "20"))
NM_NODE_GPU_HOT_C = float(os.getenv("NM_NODE_GPU_HOT_C", "85"))

INSTALLED_APPS += [
    "django.contrib.humanize",
    "rest_framework.authtoken",
    "apps.compute",
    "apps.panel",
    "apps.up3d",
    "apps.projects",
    "apps.code_generation",
    "apps.template_editor",
    "apps.ai_engine",
    "apps.project_importer",
]
REST_FRAMEWORK["DEFAULT_AUTHENTICATION_CLASSES"].append("rest_framework.authentication.TokenAuthentication")
LOGIN_URL = "/admin/login/"
DATA_UPLOAD_MAX_MEMORY_SIZE = 50 * 1024 * 1024

# --- سایت‌ساز (studio): دیتابیسِ خودش + کارگاه‌های پروژه‌ها
DATABASES["studio"] = {
    "ENGINE": "django.db.backends.sqlite3",
    "NAME": Path(os.getenv("STUDIO_DB", NM_DATA_DIR / "studio.sqlite3")),
    "OPTIONS": {"timeout": 30, "init_command": "PRAGMA journal_mode=WAL;"},
}
if "test" in sys.argv and os.getenv("NM_TEST_DB"):
    DATABASES["studio"]["TEST"] = {"NAME": os.environ["NM_TEST_DB"] + ".studio"}
DATABASE_ROUTERS = ["config.studio_router.StudioRouter"]
WORKSPACES_ROOT = Path(os.getenv("STUDIO_WORKSPACES", NM_DATA_DIR / "studio-workspaces"))
WORKSPACES_ROOT.mkdir(parents=True, exist_ok=True)
PREVIEW_PORT_RANGE = (8601, 8650)
PREVIEW_BIND = os.getenv("STUDIO_PREVIEW_BIND", "0.0.0.0")
IMPORT_SERVER_ROOTS = [x for x in os.getenv("STUDIO_IMPORT_ROOTS", "/var/www").split(",") if x]
AI_RUN_SYNC = os.getenv("STUDIO_AI_SYNC", "False") == "True"
if "fa" not in dict(globals().get("LANGUAGES", [])):
    LANGUAGES = [("fa", "فارسی"), ("en", "English")]

# --- ویدیوی سه‌بعدی (up3d): هسته/موتور/دارایی‌ها کنارِ backend، داده‌ها در data/up3d
UP3D_ROOT = Path(os.getenv("UP3D_ROOT", BASE_DIR.parent / "up3d-engine"))
UP3D_DATA_DIR = Path(os.getenv("UP3D_DATA", NM_DATA_DIR / "up3d"))
UP3D_DATA_DIR.mkdir(parents=True, exist_ok=True)
UP3D_FILES_URL = "/3d/files/"
os.environ.setdefault("UP3D_ROOT", str(UP3D_ROOT))
os.environ.setdefault("UP3D_DATA", str(UP3D_DATA_DIR))
if str(UP3D_ROOT) not in _sys.path:
    _sys.path.insert(0, str(UP3D_ROOT))

CELERY_BEAT_SCHEDULE["compute-maintenance"] = {
    "task": "apps.compute.tasks.maintenance",
    "schedule": 60.0,
    "options": {"expires": 50},
}
# درخواست‌های هوش مصنوعیِ «در صفِ سرورِ پردازش» (compute.deferred): کارِ هوش مصنوعی است و تا ۱۵ دقیقه منتظرِ نوبتِ گره می‌ماند ⇒ روی صفِ «ai» ِ nm-celery-node؛
# نخِ صفِ دقیقه‌ای (celery، ۴ نخ) را اشغال نکند
CELERY_TASK_ROUTES["apps.compute.tasks.run_deferred"] = {"queue": "ai"}
# نتیجهٔ سرورِ پردازش بی‌بازبودنِ صفحه به فروشگاه بیاید (compute.homecoming)؛ آوردنِ ویدیو چند ثانیه تا چند دقیقه است ⇒ صفِ ai
CELERY_BEAT_SCHEDULE["compute-bring-home"] = {"task": "apps.compute.tasks.bring_home", "schedule": 120.0, "options": {"expires": 100}}
CELERY_TASK_ROUTES["apps.compute.tasks.bring_home"] = {"queue": "ai"}
# هر کارِ دیگری که جوابِ مدلِ متن، زیرنویس یا گفتار را «منتظر می‌ماند». پیش‌تر در صفِ ۴نخیِ celery بودند: چهار زیرنویسِ منتظر کافی بود تا بریدنِ یک ویدیو هم شروع نشود
# (آزمونِ دو فروشگاه، ۱۴۰۵/۱۰/۰۵). کارِ سنگینِ خودِ سایت (رندر، موج، پراکسی) عمداً در celery می‌ماند.
for _name in (
    "apps.ai.competitor_tasks.*", "apps.content.tasks_director.*", "apps.content.tasks_audio.mix_sound_task",
    "apps.content.tasks_editing.captions_task", "apps.content.tasks_editing.transcribe_upload_task",
    "apps.content.tasks_editing.translate_captions_task", "apps.content.tasks_editing.build_subtitles_task",
    "apps.customers.tasks.analyse_call", "apps.customers.tasks.answer_inbound", "apps.customers.tasks.retry_conversation",
    "apps.customers.tasks.retry_failed_ai_replies", "inbox.answer_later", "apps.mktplan.tasks.run_plan_task",
    "apps.mobile.tasks.process_call", "apps.regen.tasks.prepare_session_task", "apps.shoot.tasks.*",
    "apps.photoedit.tasks.run_design_task", "apps.photoedit.tasks.genfill_translate_job_task", "apps.projects.tasks.run_site_job",
    "apps.growth_engine.extraction.tasks.run_extraction_job", "apps.growth_engine.outreach.tasks.run_prepare_job",
):
    CELERY_TASK_ROUTES[_name] = {"queue": "ai"}
del _name
# تامنیل‌ساز: آزمونِ خودکارِ «پس‌زمینهٔ هوش مصنوعی» روی سرورِ پردازش (کار را در صفِ ماندگار می‌گذارد؛ با روشن‌شدنِ گره خودش اجرا و سنجیده می‌شود)
CELERY_BEAT_SCHEDULE["thumbs-selftest"] = {
    "task": "apps.thumbs.tasks.selftest_when_online",
    "schedule": 300.0,
    "options": {"expires": 250},
}
# سبک تصویر: تصویرهای نمونهٔ واقعیِ ۱۱۶ سبک (دستهٔ ۱۲تایی در صفِ ماندگار، با روشن‌شدنِ سرورِ پردازش خودکار) + آزمونِ خودکارِ یک تصویر
CELERY_BEAT_SCHEDULE["looks-samples"] = {
    "task": "apps.looks.tasks.step",
    "schedule": 300.0,
    "options": {"expires": 250},
}
# تلفظ: سنجش‌های «صدا ← تشخیصِ گفتار» را (کارهای ماندگارِ گره) پیش می‌برد و نتیجه را جمع می‌کند؛ گره خاموش باشد در صف می‌مانند
CELERY_BEAT_SCHEDULE["pronunciation-step"] = {
    "task": "apps.pronunciation.tasks.step",
    "schedule": 300.0,
    "options": {"expires": 250},
}
# چندزاویه: سرورِ پردازشِ روشن را خودکار آماده می‌کند (نصبِ محیط و مدل‌ها) و آزمونِ خودکارش را می‌زند
CELERY_BEAT_SCHEDULE["multiangle-autocheck"] = {
    "task": "apps.multiangle.tasks.autocheck",
    "schedule": 120.0,
    "options": {"expires": 100},
}
# مدل سه‌بعدی از عکس: مدل‌های در حالِ ساخت را هم‌گام می‌کند (نتیجه بی‌حضورِ کاربر هم به سایت بیاید) و درخواست‌های دریافتِ منقضی را پاک می‌کند
CELERY_BEAT_SCHEDULE["product3d-sweep"] = {
    "task": "apps.product3d.tasks.sweep",
    "schedule": 180.0,
    "options": {"expires": 150},
}


# برنامهٔ بازاریابی: هر ۱۰ دقیقه وضعیتِ کارها را از چیزهای ساخته‌شده تازه می‌کند و کارهای منتظرِ هوش مصنوعی/سرورِ پردازش را پیش می‌برد
CELERY_BEAT_SCHEDULE["mktplan-tick"] = {
    "task": "apps.mktplan.tasks.tick",
    "schedule": 600.0,
    "options": {"expires": 500},
}


# ── انتشارِ واقعیِ سایت‌ها (apps/projects/hosting) ──
NM_SITES_ROOT = Path(os.getenv("NM_SITES_ROOT", "/var/www/NM/sites"))
NM_SITES_PUBLIC_IP = os.getenv("NM_SITES_PUBLIC_IP", "87.107.160.17")
# این بازه در فایروال از قبل باز است (مالِ پیش‌نمایش است). سایت‌ها از بالا برمی‌دارند و پیش‌نمایش از پایین.
NM_SITES_PORT_RANGE = (int(os.getenv("NM_SITES_PORT_LOW", "8621")), int(os.getenv("NM_SITES_PORT_HIGH", "8650")))
NM_SITES_MAX = int(os.getenv("NM_SITES_MAX", "10"))
NM_SITES_MIN_DISK_MB = int(os.getenv("NM_SITES_MIN_DISK_MB", "1500"))
NM_SITES_MIN_MEM_MB = int(os.getenv("NM_SITES_MIN_MEM_MB", "500"))
NM_SITES_MEMORY_MAX_MB = int(os.getenv("NM_SITES_MEMORY_MAX_MB", "192"))
NM_SITES_CPU_QUOTA = int(os.getenv("NM_SITES_CPU_QUOTA", "40"))
# سایت‌ساز: درخواستِ AI که چون هوش مصنوعی در دسترس نبود در صف مانده، با برگشتنِ AI خودکار اجرا می‌شود
CELERY_BEAT_SCHEDULE["ai-parked-resume"] = {
    "task": "apps.ai_engine.tasks.resume_parked",
    "schedule": 300.0,
    "options": {"expires": 280},
}
# سایت‌ساز: کاتالوگِ 21st.dev (فقط فهرستِ عمومیِ .md؛ بار اولِ خالی و بعد هفته‌ای یک بار)
CELERY_BEAT_SCHEDULE["c21st-catalog-refresh"] = {
    "task": "apps.projects.tasks.c21st_refresh",
    "schedule": 21600.0,
    "options": {"expires": 3600},
}
# 21st.dev: قطعه‌های با مجوزِ آزاد ⇒ قطعهٔ قابلِ درج (نوبتی؛ تمام‌شده‌ها دوباره کار نمی‌شوند) و جمع‌کردنِ نتیجهٔ کارِ گره (crawl21.run)
CELERY_BEAT_SCHEDULE["c21-convert"] = {
    "task": "apps.projects.tasks.c21_convert",
    "schedule": 21600.0,
    "options": {"expires": 3600},
}
CELERY_BEAT_SCHEDULE["c21-node-collect"] = {
    "task": "apps.projects.tasks.c21_node_collect",
    "schedule": 600.0,
    "options": {"expires": 300},
}
CELERY_BEAT_SCHEDULE["published-sites-daily"] = {
    "task": "apps.projects.tasks.published_sites_daily",
    "schedule": 86400.0,
    "options": {"expires": 7200},
}
# صداهایی که با خطای قدیمیِ MOSS (BFloat16) ناموفق شدند، به‌محضِ آنلاین‌شدنِ سرورِ پردازش خودشان یک بار دوباره ساخته می‌شوند
CELERY_BEAT_SCHEDULE["audio-retry-stale-failed"] = {
    "task": "apps.content.tasks_audio.retry_stale_failed_audio",
    "schedule": 300.0,
    "options": {"expires": 240},
}


# ── Growth Engine (جذب مشتری) ──────────────────────────────────────────────────────────
# ابزارِ داخلیِ جذبِ مشتری (فقط کارکنان). معماری و مستندات: docs/growth-engine/
INSTALLED_APPS += ["apps.growth_engine.sources", "apps.growth_engine.leads", "apps.growth_engine.discovery", "apps.growth_engine.extraction", "apps.growth_engine.compliance", "apps.growth_engine.outreach", "apps.growth_engine.knowledge", "apps.growth_engine.crawler"]
REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"].update(
    {
        "growth_upload": os.getenv("THROTTLE_GROWTH_UPLOAD", "30/hour"),
        "growth_export": os.getenv("THROTTLE_GROWTH_EXPORT", "30/hour"),
        "growth_bulk": os.getenv("THROTTLE_GROWTH_BULK", "60/minute"),
    }
)
# مشتری‌یاب: تیکِ ۵ دقیقه‌ای (زمان‌بندیِ مأموریت‌ها، بیدارکردنِ اجراهای خواب، سپردنِ کار به سرورِ پردازش و گرفتنِ جواب)
CELERY_BEAT_SCHEDULE["growth-crawler-tick"] = {"task": "apps.growth_engine.crawler.tasks.tick", "schedule": 300.0, "options": {"expires": 240}}
# هر کلید اختیاری است؛ پیش‌فرض‌ها در apps/growth_engine/core/conf.py هستند.
GROWTH_ENGINE = {
    "CSV_MAX_BYTES": int(os.getenv("GROWTH_CSV_MAX_MB", "5")) * 1024 * 1024,
    "CSV_MAX_ROWS": int(os.getenv("GROWTH_CSV_MAX_ROWS", "10000")),
    # the address in the User-Agent must be a real page that says who is fetching (nmarketing.ir does not exist yet)
    **({"HTTP_USER_AGENT": os.getenv("GROWTH_HTTP_USER_AGENT")} if os.getenv("GROWTH_HTTP_USER_AGENT") else {}),
}


# --- NM-Mobile (برنامهٔ همراهِ اندروید): گوشی‌ها، دروازهٔ پیامک، تماس‌ها، قیمتِ پایین، شناساییِ تماس‌گیرنده
INSTALLED_APPS += ["apps.mobile"]

# --- صندوقِ یکپارچهٔ شبکه‌های اجتماعی (apps.inbox): کانال‌ها، تیم، ربات، ارسال گروهی، CRM، API و وب‌هوک
INSTALLED_APPS += ["apps.inbox"]
#: Test / on-premise override of a platform's API root, e.g. {"BALE": "http://127.0.0.1:9001"}.
#: Only settings can set it - a store owner must never be able to point the poller at an address.
INBOX_API_BASES = {}
CELERY_BEAT_SCHEDULE["inbox-poll-channels"] = {"task": "inbox.poll_channels", "schedule": 30.0, "options": {"expires": 25}}
CELERY_BEAT_SCHEDULE["inbox-sla-tick"] = {"task": "inbox.sla_tick", "schedule": 60.0, "options": {"expires": 50}}
CELERY_BEAT_SCHEDULE["inbox-followups-tick"] = {"task": "inbox.followups_tick", "schedule": 60.0, "options": {"expires": 50}}
CELERY_BEAT_SCHEDULE["inbox-broadcast-tick"] = {"task": "inbox.broadcast_tick", "schedule": 60.0, "options": {"expires": 50}}
CELERY_BEAT_SCHEDULE["inbox-deliver-webhooks"] = {"task": "inbox.deliver_webhooks", "schedule": 60.0, "options": {"expires": 50}}
CELERY_BEAT_SCHEDULE["inbox-health-sweep"] = {"task": "inbox.health_sweep", "schedule": 600.0, "options": {"expires": 500}}


# --- نسخهٔ نرم‌افزار: فایل VERSION کنار ریشه (apps/common/versioning.py؛ نشانِ «v2.60» در پنل، ادمین و سایت)
from apps.common.versioning import read_version as _nm_read_version  # noqa: E402

NM_VERSION = _nm_read_version() or "0.00"


# ── Instagram trends (apps.igtrends): the trend finder's Instagram source. Pages are read by Abagram on the processing node
# (compute job ig.scrape); the batch comes back into these tables. Manual import of Abagram JSON files works with the node off.
INSTALLED_APPS += ["apps.igtrends"]
CELERY_BEAT_SCHEDULE["igtrends-auto-scan"] = {"task": "apps.igtrends.tasks.auto_scan", "schedule": 1800.0, "options": {"expires": 900}}
CELERY_BEAT_SCHEDULE["igtrends-sync"] = {"task": "apps.igtrends.tasks.sync", "schedule": 600.0, "options": {"expires": 500}}


# ویرایشگرِ ویدیو: جارویِ روزانهٔ فایل‌های بی‌صاحب (پوشهٔ کاریِ ویدیویی که دیگر نیست و فایلِ آپلودیِ بی‌ردیف؛ فقط قدیمی‌ها، با لاگ) — apps/content/media_cleanup.py
CELERY_BEAT_SCHEDULE["editing-media-sweep"] = {"task": "apps.content.tasks_editing.sweep_editing_media", "schedule": 86400.0, "options": {"expires": 7200}}

# ── Market trends fill themselves (nm_trendsweb) ────────────────────────────────────────────────────────────────────
# «ترندهای بازار» used to be fed only by a button, so the tab was empty most days. apps.ai.tasks.refresh_market_trends reads every
# country plus the indirect Instagram source twice a day (03:07 and 15:07 in the project's time zone); opening the tab with data
# older than 12 hours queues one more (apps.ai.trend_refresh). No AI model is needed.
from celery.schedules import crontab as _crontab  # noqa: E402

CELERY_BEAT_SCHEDULE["market-trends-refresh"] = {
    "task": "apps.ai.tasks.refresh_market_trends",
    "schedule": _crontab(minute=7, hour="3,15"),
    "options": {"expires": 3600},
}


# ── تصویر به کد (پنل › استودیوی طراحی): اسکرین‌شات ⇒ صفحهٔ قابل‌ویرایش؛ موتور = بستهٔ mv2code (deploy/nm/requirements-img2code.txt) ──
INSTALLED_APPS += ["apps.img2code"]
#: «باز کردن در طراحیِ UI» (استودیوی طراحی روشن است ⇒ همان‌جا یک سندِ UI ساخته و باز می‌شود)؛ برای خاموش‌کردن: IMG2CODE_UI_DESIGN=0
IMG2CODE_UI_DESIGN = os.getenv("IMG2CODE_UI_DESIGN", "1") not in ("0", "false", "no", "off") and "apps.design_studio" in INSTALLED_APPS
# تبدیل‌های گیرکرده را ناموفق و پوشه‌های بی‌ردیف را پاک می‌کند
CELERY_BEAT_SCHEDULE["img2code-sweep"] = {"task": "apps.img2code.tasks.sweep", "schedule": 900.0, "options": {"expires": 600}}


# ── پراکسی و VPN برای هر سرویس (پنل › ابزارها › «پراکسی و VPN») ─────────────────────────────────────────────────────────
# فقط سرویس‌هایی که در services/egress/catalog.py هستند (تلگرام، اینستاگرام، واتساپ، موتورهای جست‌وجو …) و فقط وقتی ادمین در پنل
# مسیرشان را «از راهِ پراکسی» بگذارد از آن می‌روند؛ پیش‌فرض همه مستقیم است. پراکسی هرگز متغیرِ محیطیِ فرایند نمی‌شود (HTTP_PROXY نداریم).
INSTALLED_APPS += ["apps.egress"]
#: جدولِ مسیرها در حافظهٔ هر فرایند این‌قدر ثانیه نگه داشته می‌شود (ذخیرهٔ تازه همان‌جا فوراً اعمال می‌شود)
EGRESS_CACHE_SECONDS = float(os.getenv("EGRESS_CACHE_SECONDS", "5"))
#: دکمهٔ «آزمایش»: سرویس‌های «آدرسِ من چیست» (ipinfo.io و دو جایگزین) و نشانیِ آزمایشِ هر سرویس را می‌شود با متغیرِ محیطی عوض کرد
#: (EGRESS_IP_ECHO_URLS = نشانی‌ها با ویرگول؛ EGRESS_PROBE_URLS_JSON = {"telegram": [["برچسب", "https://…"]]}) - مثلاً اگر ipinfo.io هم بسته باشد.
EGRESS_IP_ECHO_URLS = tuple(u.strip() for u in os.getenv("EGRESS_IP_ECHO_URLS", "").split(",") if u.strip()) or None
try:
    import json as _egress_json

    EGRESS_PROBE_URLS = _egress_json.loads(os.getenv("EGRESS_PROBE_URLS_JSON", "") or "null") or None
except ValueError:
    EGRESS_PROBE_URLS = None
# سرویس‌هایی که از پراکسی می‌روند هر ده دقیقه خودکار آزموده می‌شوند (کارتِ صندوق و صفحهٔ تنظیمات تازه بماند؛ اگر هیچ‌کدام پراکسی ندارند کاری نمی‌کند)
CELERY_BEAT_SCHEDULE["egress-check-routed"] = {"task": "egress.check_routed", "schedule": 600.0, "options": {"expires": 500}}


# ── کنترل بازدید و بازخورد مارکتینگ (بستهٔ nm_insight) ────────────────────────────────────────────────────────────────
# بخشِ فارسیِ «کنترل بازدید و بازخورد مارکتینگ» در ادمین (/admin/nm_insight/…): چه کسی آمد، از کجا (UTM/QR/اینستاگرام …)، چه کرد،
# الان آنلاین است یا نه، قیف و اتریبیوشن و A/B و نقشهٔ حرارتی، هشدارِ تلگرام و یادآوریِ پرداختِ ناتمام. بسته بیرون از PyPI و خصوصی است
# (pip install /opt/nm-insight/dist/nm_insight-*.whl)؛ اگر نصب نباشد NM مثلِ قبل بالا می‌آید و این بخش نیست.
# مستندِ کامل: docs/insight-fa.md و backend/apps/insight_hooks/README-fa.md.
#   NM_INSIGHT_ENABLED=0     کلِ اتصال را خاموش می‌کند (اپ، middleware، آدرس‌ها، زمان‌بندی)
#   NM_INSIGHT_SITES=0       ردیاب را در nginxِ سایت‌های منتشرشدهٔ سایت‌ساز نمی‌گذارد
#   NM_INSIGHT_REDIS_URL     ردیسِ صفِ رویدادها (پیش‌فرض db 5؛ NM خودش از db 0 استفاده می‌کند)
#   NM_INSIGHT_TEST_ON=1     در اجرای آزمون‌ها هم روشن بماند (پیش‌فرض: آزمون‌ها خاموش‌اند)
try:
    import nm_insight as _nm_insight  # noqa: F401
    from nm_insight.conf import DEFAULTS as _NMI_DEFAULTS

    NM_INSIGHT_INSTALLED = True
except ImportError:
    NM_INSIGHT_INSTALLED = False
    _NMI_DEFAULTS = {}
#: بسته نصب و کلیدِ NM_INSIGHT_ENABLED خاموش نیست ⇒ اپ، جدول‌ها، ادمین و آدرس‌ها هستند
NM_INSIGHT_ON = NM_INSIGHT_INSTALLED and env_bool("NM_INSIGHT_ENABLED", True)
#: «زنده»: middleware، رویدادها، زمان‌بندی و ردیابِ سایت‌ها. در اجرای آزمون‌ها پیش‌فرض خاموش است تا هزاران آزمونِ دیگرِ NM دست‌نخورده بمانند
NM_INSIGHT_ACTIVE = NM_INSIGHT_ON and ((not IS_TEST) or env_bool("NM_INSIGHT_TEST_ON", False))
NM_INSIGHT_SITES = NM_INSIGHT_ACTIVE and env_bool("NM_INSIGHT_SITES", True)
NM_INSIGHT_UPSTREAM = os.getenv("NM_INSIGHT_UPSTREAM", "http://127.0.0.1:8041")
INSTALLED_APPS += ["apps.insight_hooks"]
if NM_INSIGHT_ON:
    import hashlib as _hashlib

    INSTALLED_APPS += ["nm_insight"]
    if NM_INSIGHT_ACTIVE:
        MIDDLEWARE += ["nm_insight.middleware.InsightMiddleware"]  # بعد از AuthenticationMiddleware (کاربرِ JWT/نشست را می‌بیند)
    NM_INSIGHT = {
        # ردیسِ صف: در آزمون‌ها None (صفِ حافظه‌ای)؛ اگر ردیس بایستد درخواست‌ها هیچ اثری نمی‌بینند (بسته fail-open است)
        "REDIS_URL": None if IS_TEST else os.getenv("NM_INSIGHT_REDIS_URL", "redis://127.0.0.1:6379/5"),
        "KEY_PREFIX": os.getenv("NM_INSIGHT_KEY_PREFIX", "nm:insight:"),
        "ENABLED": NM_INSIGHT_ACTIVE,
        "FLUSH_THREAD": False,                         # فلاشر = Celery beat (nm-insight-flush)، نه نخِ داخلِ فرایند
        "FLUSH_BATCH": 50,                             # دسته‌های کوچک ⇒ قفلِ نوشتنِ SQLite زیرِ نیم‌ثانیه (apps/insight_hooks/tasks.py)
        "SITE_NAME": "NMarketing",
        "API_PREFIXES": ["/api/"],
        # سرورِ Next.js (سایتِ عمومیِ NM) هنگامِ ساختِ هر صفحه با نامِ «node» به API می‌زند؛ آن بازدیدکننده نیست ⇒ ربات حساب شود
        # (در آمارِ پیش‌فرض و «الان آنلاین» نمی‌آید؛ فقط در صفحهٔ «ربات‌ها» دیده می‌شود)
        "BOT_UA_EXTRA": [r"^node$"],
        # پیش‌فرض‌های بسته + سروصداهای داخلیِ NM (کارگرِ رندرِ سه‌بعدی هر چند ثانیه claim می‌زند؛ گرهٔ پردازش، اعلان، flags…)
        "EXCLUDE_PREFIXES": list(_NMI_DEFAULTS.get("EXCLUDE_PREFIXES", [])) + [
            "/readyz", "/metrics", "/3d/", "/api/v1/compute/", "/api/v1/mobile/", "/api/v1/jobs/", "/api/v1/notifications",
            "/api/v1/panel/flags", "/api/v1/version", "/api/schema", "/api/docs",
            "/api/v1/insight/",   # APIِ خودِ پنلِ A/B (کارمند است، نه بازدیدکننده)
        ] + ([] if env_bool("NM_INSIGHT_TRACK_PANEL", False) else [
            # ۱۲/۰۵ (آزمونِ بازار A6): گزارش‌های NM «کارکنان و آزمونگرها» را می‌شمرد (/panel/stores/39/…، حساب‌های QA)، نه مخاطبِ سایتِ فروشگاه‌ها؛ پنل از آمار بیرون است.
            # برای شمردنِ پنل: NM_INSIGHT_TRACK_PANEL=1. بُعدِ فروشگاه: لینک‌های کمپینِ برنامه ``utm_campaign=s<فروشگاه>-<برنامه>`` و ``notes=store=…`` دارند (mktplan/tracking.py).
            "/panel/",
        ]),
        # رویدادهای کسب‌وکار (ثبت‌نام، سبد، پرداخت، خرید، ورود) فقط از سرور می‌آیند؛ مرورگر نمی‌تواند جعلشان کند
        # ۱۴۰۵/۰۹/۲۲ (nm_insight ۱٫۲٫۰): «move» = شبکهٔ درشتِ حرکتِ ماوس برای لایهٔ «حرکت» ِ نقشهٔ حرارتی (یک رویداد هنگامِ ترکِ صفحه)؛
        # رویدادِ کسب‌وکار نیست، پس قاعدهٔ بالا («پول/ثبت‌نام فقط از سرور») سرِ جایش است.
        "BEACON_TYPES": ["pageview", "click", "scroll", "custom", "move"],
        "APP_API_TYPES": ["pageview", "click", "scroll", "custom"],
        # NM اپِ موبایلِ آمارگیر ندارد؛ /insight/e فقط با کلیدِ سرور باز می‌شود (بدونِ آن ۴۰۳)
        "API_KEYS": [os.getenv("NM_INSIGHT_API_KEY") or _hashlib.sha256((SECRET_KEY + "|nm-insight-e").encode()).hexdigest()[:40]],
        "DATA_DIR": str(NM_DATA_DIR),                  # پوشهٔ داده (فایلِ GeoIPِ اختصاصیِ NM، اگر فایلِ مشترک نبود)
        # فایلِ GeoIP (≈۱۲۵ مگ) یک نسخهٔ مشترک برای NM و چغر و InstAI است (دیسکِ سرور تنگ است): اول فایلِ مشترک، بعد نسخهٔ خودِ NM.
        # فقط یک تایمرِ ماهانهٔ systemd (nm-insight-geoip.timer) آن را تازه می‌کند؛ NM فقط می‌خواند.
        "GEOIP_PATH": [os.getenv("NM_INSIGHT_GEOIP_SHARED", "/var/lib/nm-insight-geoip/dbip-city-lite.mmdb"),
                       os.path.join(str(NM_DATA_DIR), "geoip", "dbip-city-lite.mmdb")],
        "CART_URL": public_link(os.getenv("PANEL_URL", ""), os.getenv("PUBLIC_BASE_URL", ""), "/panel", "/panel").rstrip("/") + "/",
        # آداپتورها: همه پیش‌فرض خاموش‌اند تا مالک در ادمین (تنظیمات) روشن کند
        "TELEGRAM_ADAPTER": "apps.insight_hooks.adapters.telegram",
        "SMS_ADAPTER": "apps.insight_hooks.adapters.sms",
        "EMAIL_ADAPTER": "apps.insight_hooks.adapters.email",
        "OPTOUT_CHECKER": "apps.insight_hooks.adapters.optout",
        "USER_NAME": "apps.insight_hooks.adapters.display_name",   # نامِ داخلِ یادآوری (nm_insight ۱٫۲٫۵؛ نسخهٔ قدیمی‌تر این کلید را نادیده می‌گیرد)
    }
    # فلاشر و کارهای شبانهٔ بسته روی Celery beat (هر کدام `expires` دارد تا صفِ کارگر روی هم نیفتد)
    from nm_insight.tasks import BEAT_SCHEDULE as _NMI_BEAT

    _NMI_EXPIRES = {"nm-insight-flush": 25, "nm-insight-alerts": 50, "nm-insight-reminders": 600,
                    "nm-insight-analysis": 3600, "nm-insight-cleanup": 3600, "nm-insight-geoip": 86400}
    for _nmi_key, _nmi_entry in _NMI_BEAT.items():
        CELERY_BEAT_SCHEDULE[_nmi_key] = {**_nmi_entry, "options": {"expires": _NMI_EXPIRES.get(_nmi_key, 600)}}
    # به‌روزرسانیِ ماهانهٔ GeoIP را فقط تایمرِ systemd انجام می‌دهد (فایل بینِ سه پروژه مشترک است)؛ دو به‌روزرسانی‌کننده نباشد
    if not env_bool("NM_INSIGHT_GEOIP_BEAT", False):
        CELERY_BEAT_SCHEDULE.pop("nm-insight-geoip", None)
    # فلاشرِ آرام (دسته‌های ۵۰ تایی + مکث) به‌جای تسکِ فلاشرِ خودِ بسته: قفلِ نوشتنِ SQLite را کوتاه نگه می‌دارد
    CELERY_BEAT_SCHEDULE["nm-insight-flush"] = {"task": "insight_hooks.flush_gently", "schedule": 30.0, "options": {"expires": 25}}
    # پرداختِ ناتمام ⇒ «سبدِ رهاشده» (برای یادآوری؛ apps/insight_hooks/tasks.py)
    CELERY_BEAT_SCHEDULE["insight-rearm-unpaid"] = {"task": "insight_hooks.rearm_unpaid_payments", "schedule": 600.0, "options": {"expires": 500}}


# کتابخانهٔ حرکت و مدل: همگام‌سازیِ نتیجهٔ کارهای سرورِ پردازش (هر دقیقه)
CELERY_BEAT_SCHEDULE["motionlib-sync"] = {
    "task": "apps.motionlib.tasks.sync",
    "schedule": 60.0,
    "options": {"expires": 55},          # کارگرِ شلوغ ⇒ نوبت‌های کهنه جمع نمی‌شوند
}
