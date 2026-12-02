"""اجرای مستقیمِ بستهٔ up3d (python -m up3d) که به cli.main می‌رود.
استفاده‌کننده: (importِ ایستا یافت نشد؛ نقطهٔ ورود/اجرای مستقیم، یا با نامِ رشته‌ای فراخوانی
می‌شود).
"""
import sys

from .cli import main

sys.exit(main())
