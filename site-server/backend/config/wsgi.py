"""ورودیِ WSGI برای gunicorn/waitress (راهِ اصلیِ اجرای NM در تولید).
`DJANGO_SETTINGS_MODULE` را روی config.settings می‌گذارد و `application` را می‌سازد؛
واحدِ gunicorn آن را به‌صورت `config.wsgi:application` صدا می‌زند.
"""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

application = get_wsgi_application()

from apps.common import memory  # noqa: E402 - بعد از بالا آمدنِ جنگو

memory.web()                       # پروسهٔ سایت حافظهٔ آزاد را پس می‌دهد (سرورِ ۴ گیگابایتی، سه سایت)
