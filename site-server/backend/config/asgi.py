"""ورودیِ ASGI (برای سرورهای ناهمگام مثل uvicorn/daphne).
متغیر `DJANGO_SETTINGS_MODULE` را روی config.settings می‌گذارد و شیِ `application` را می‌سازد.
روی سرورِ زنده از wsgi.py با gunicorn استفاده می‌شود؛ این فایل فقط برای اجرای ناهمگام است.
"""

import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

application = get_asgi_application()
