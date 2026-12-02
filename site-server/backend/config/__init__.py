"""بستهٔ پیکربندیِ پروژهٔ جنگو (NMarketing / UpMarket).
اینجا فقط `celery_app` را در دسترس می‌گذارد تا هنگام بالا آمدنِ جنگو، Celery هم بارگذاری شود
(`config/celery.py`). تنظیمات در settings.py، مسیرها در urls.py، ورودی‌های اجرا در wsgi.py/asgi.py.
"""

from .celery import app as celery_app

__all__ = ("celery_app",)
