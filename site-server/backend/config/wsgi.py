"""ورودیِ WSGI برای gunicorn/waitress (راهِ اصلیِ اجرای NM در تولید).
`DJANGO_SETTINGS_MODULE` را روی config.settings می‌گذارد و `application` را می‌سازد؛
واحدِ gunicorn آن را به‌صورت `config.wsgi:application` صدا می‌زند.
"""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

application = get_wsgi_application()
