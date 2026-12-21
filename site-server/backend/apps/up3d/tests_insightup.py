"""آزمون‌های insightup (۱۴۰۵/۰۹/۲۹) برای صفحه‌های سه‌بعدی: نامِ فارسیِ کیفیت در نتیجهٔ پروژه (profile_label) و
راهنمای «اجرا روی CPU» فقط وقتی دکمه‌اش در پنل نشان داده می‌شود (کارگری آنلاین است).
اجرا: cd backend && ../venv/bin/python -X utf8 manage.py test apps.up3d.tests_insightup --noinput"""
import re
from types import SimpleNamespace
from unittest import mock

from django.test import SimpleTestCase

from apps.up3d import services as SV


def _info(online):
    """فارسی: dict ِ ساختگیِ waiting_info برای کارِ GPU-لازم بی کارگرِ GPU؛ online = نامِ کارگرهای آنلاین."""
    return {'needs_gpu': True, 'allow_cpu': False, 'online': online, 'eligible': [], 'gpu_online': [],
            'gpu_nodes': [], 'node_queue': [], 'v13': False}


class CpuHintTests(SimpleTestCase):
    """«اجرا روی CPU» در جملهٔ وضعیت فقط وقتی هست که WaitingAlert دکمه‌اش را نشان می‌دهد (canCpu: کارگری آنلاین)."""

    def setUp(self):
        """فارسی: کارِ ساختگیِ رندر با کیفیتِ standard."""
        self.job = SimpleNamespace(kind='render', profile='standard', params={})

    def test_hint_when_cpu_worker_online(self):
        """آزمون: کارگرِ CPU آنلاین ⇐ راهنما هست."""
        st = SV.waiting_status(self.job, _info(['server-cpu']))
        self.assertIn('اجرا روی CPU', st['status'])
        self.assertEqual(st['tone'], 'warn')

    def test_no_hint_without_any_worker(self):
        """آزمون: هیچ کارگری آنلاین نیست ⇐ دکمه نیست، پس جمله هم به آن اشاره نمی‌کند."""
        st = SV.waiting_status(self.job, _info([]))
        self.assertNotIn('اجرا روی CPU', st['status'])
        self.assertIn('هیچ کارگرِ GPU آنلاین نیست', st['status'])
        self.assertNotRegex(st['status'], r'standard')


class ProjectResultLabelTests(SimpleTestCase):
    """نتیجهٔ پروژه در API برچسبِ فارسیِ کیفیت دارد (نشانِ «ویدئو آماده (…)» ِ داشبورد)."""

    def test_project_json_has_persian_profile_label(self):
        """آزمون: project_json(full=False) ⇐ result.profile_label فارسی و بی رقمِ لاتین."""
        from apps.up3d import api
        lv = SimpleNamespace(pk=7, profile='high', files={}, qc={'result': 'pass'})
        p = SimpleNamespace(pk=1, uid='u', title='t', brief={}, created=None, updated=None, poster='', current=None,
                            latest_video=lambda: lv)
        with mock.patch.object(api.SV, 'file_url', return_value=''):
            d = api.project_json(p, full=False)
        self.assertEqual(d['result']['profile'], 'high')
        self.assertTrue(d['result']['profile_label'].startswith('بالا'))
        self.assertFalse(re.search(r'[0-9]', d['result']['profile_label']))
