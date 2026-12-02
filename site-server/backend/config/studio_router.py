# -*- coding: utf-8 -*-
"""جدول‌های استودیو همیشه از دیتابیسِ خودِ استودیو خوانده/نوشته شوند.

⚠ بدونِ این، استودیوی داخلِ پروژهٔ اصلی با db.sqlite3ِ پروژهٔ اصلی کار می‌کرد
   و پروژه‌هایی که در استودیوی مستقل (پورت ۸۰۲۰) ساخته شده بودند را نمی‌دید —
   دو فهرستِ جدا با یک پوشهٔ مشترک. حالا هر دو یک منبعِ حقیقت دارند.
"""
STUDIO_APPS = {'projects', 'code_generation', 'template_editor', 'ai_engine', 'project_importer'}


class StudioRouter:
    """روتِرِ دیتابیس: مدل‌های اپ‌های استودیو (STUDIO_APPS) را همیشه از دیتابیسِ جدای `studio`
    می‌خواند/می‌نویسد و بقیه را از `default`.
    در settings.py در `DATABASE_ROUTERS` ثبت شده است؛ بدون آن، استودیو و پروژهٔ اصلی دو فهرستِ جدا می‌دیدند.
    """

    def db_for_read(self, model, **hints):
        """دیتابیسِ خواندن: اگر مدل از اپِ استودیو باشد `'studio'`، وگرنه None (یعنی تصمیم با روترهای
        بعدی/پیش‌فرض).
        """
        return 'studio' if model._meta.app_label in STUDIO_APPS else None

    def db_for_write(self, model, **hints):
        """دیتابیسِ نوشتن: همانندِ خواندن — مدل‌های استودیو در `'studio'`، بقیه پیش‌فرض."""
        return 'studio' if model._meta.app_label in STUDIO_APPS else None

    def allow_relation(self, a, b, **hints):
        """اجازهٔ ارتباطِ (ForeignKey) بین دو مدل فقط وقتی هر دو از یک سو (هر دو استودیو یا هر دو
        غیراستودیو) باشند؛ در غیر این صورت None (تصمیم با جنگو).
        """
        sa = a._meta.app_label in STUDIO_APPS
        sb = b._meta.app_label in STUDIO_APPS
        return True if sa == sb else None

    def allow_migrate(self, db, app_label, **hints):
        """مهاجرتِ اپ‌های استودیو فقط روی دیتابیسِ `studio` و بقیهٔ اپ‌ها فقط روی `default` اجرا شود
        (خروجی True/False).
        """
        if app_label in STUDIO_APPS:
            return db == 'studio'
        return db == 'default'
