# -*- coding: utf-8 -*-
"""پس از ورود به ویندوز صفحهٔ «الان چه کاری انجام می‌شود» را یک بار در مرورگر باز می‌کند (agent 2.51).

میان‌برِ پوشهٔ Startup با pythonw اجرایش می‌کند (بی پنجرهٔ سیاه). اول صبر می‌کند صفحه جواب بدهد؛ اگر تا ۱۰ دقیقه نیامد، چیزی باز نمی‌کند.
    pythonw now_open.py [port]
"""
import sys
import time
import urllib.request
import webbrowser


def wait_and_open(port, opener=webbrowser.open, limit_s=600, sleep=time.sleep, clock=time.monotonic):
    """صبر تا جواب دادنِ صفحه، بعد یک بار باز کردن.

    ورودی: port، opener، limit_s، sleep، clock (برای آزمون)؛ خروجی: bool (باز شد؟).
    """
    url = "http://127.0.0.1:%d/" % int(port)
    end = clock() + limit_s
    direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))   # پراکسیِ ویندوز برای 127.0.0.1 نه
    while clock() < end:
        try:
            with direct.open(url, timeout=5) as r:
                if r.status == 200:
                    opener(url)
                    return True
        except OSError:
            pass
        sleep(3)
    return False


if __name__ == "__main__":
    wait_and_open(sys.argv[1] if len(sys.argv) > 1 else 8799)
