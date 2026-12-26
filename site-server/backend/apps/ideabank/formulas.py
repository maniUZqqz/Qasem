"""فرمول‌های آمادهٔ «ایده بساز» (بدونِ هوش مصنوعی): همیشه جواب می‌دهند، حتی وقتی متیس ۴۰۲ می‌دهد یا سرورِ پردازش خاموش است.

SOURCE: روشِ ``thumbs.hooks.rule_ideas`` (همین مخزن، apps/thumbs/hooks.py) — فرمولِ فارسیِ آزموده + چرخشِ قطعی (بدونِ تصادف) تا هر بارِ دیگر ایده‌های
تازه بدهد — برای ایده‌های محتوا بازنویسی شده.

اصلِ ایمنی: هیچ عدد، قیمت، درصد، آمار یا نتیجه‌ای ساخته نمی‌شود. اگر ایده‌ای به دادهٔ واقعی نیاز دارد جای خالیِ «[...]» می‌گذارد. ایده‌ای که دربارهٔ
«واقعیتِ برند» است فقط همان جمله‌ای را می‌آورد که خودِ کاربر نوشته.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import re
from dataclasses import dataclass

from . import fill, guard
from .catalog import CATEGORIES
from .seeds import BUILTIN_IDEAS


@dataclass(frozen=True)
class Formula:
    """ساختارِ دادهٔ «Formula» (dataclass)"""
    key: str
    category: str
    format: str
    channel: str
    title: str          # {m} موضوع، {a} مخاطب، {s} فروشگاه، {f} واقعیتِ کوتاه‌شده، {F} جملهٔ کاملِ واقعیت
    logline: str
    hook: str
    shoot: str
    cta: str
    tags: tuple[str, ...] = ()
    needs_fact: bool = False
    long_title: str = ""      # عنوانِ جایگزین وقتی واقعیت بلند است و در عنوان جا نمی‌شود
    long_hook: str = ""
    fact_kind: str = "any"    # "any" هر جمله | "statement" فقط جملهٔ خبری (نه شعار) | "slogan" فقط شعار/دستورِ تبلیغاتی


FORMULAS: tuple[Formula, ...] = (
    # ── آموزش و نکتهٔ کاربردی
    Formula("tip_mistake", "tips", "reel", "instagram", "اشتباهِ رایج دربارهٔ {m}",
            "یک اشتباهِ رایج دربارهٔ {m} را نشان بدهید و راهِ درستش را بگویید؛ فقط چیزی که از تجربهٔ خودتان می‌دانید.",
            "دربارهٔ {m} این اشتباه را نکن.", "اول روشِ اشتباه، بعد روشِ درست؛ نمای نزدیک و متنِ کوتاه روی تصویر.", "برای کسی بفرست که لازمش دارد",
            ("آموزش", "اشتباهِ رایج")),
    Formula("tip_start", "tips", "carousel", "both", "{m} را از کجا شروع کنیم؟",
            "راهنمای شروعِ {m} برای تازه‌کارها؛ هر اسلاید یک گام و اسلایدِ آخر جمع‌بندی.",
            "تازه سراغِ {m} آمده‌ای؟ از اینجا شروع کن.", "هر گام یک عکسِ ساده با نوشتهٔ کوتاه؛ اسلایدِ آخر دعوت به پرسش.", "ذخیره کن",
            ("آموزش", "تازه‌کار")),
    Formula("tip_checklist", "tips", "carousel", "both", "چک‌لیستِ {m} برای {a}",
            "فهرستِ تیک‌خورِ کارهایی که {a} پیش از شروعِ {m} باید انجام بدهند؛ ساده و قابلِ ذخیره.",
            "قبل از شروعِ {m} این فهرست را مرور کن.", "اسلایدهای تمیز با کادرِ تیک و رنگِ برند؛ نامِ {s} در پایین.", "ذخیره کن و تیک بزن",
            ("چک‌لیست", "ذخیره‌کردنی")),
    Formula("tip_myth", "tips", "story", "instagram", "افسانه یا واقعیت؟ دربارهٔ {m}",
            "یک باورِ رایج دربارهٔ {m} را در استوری بگذارید، مخاطب رأی بدهد، بعد جوابِ درست را با توضیحِ کوتاه بگویید.",
            "این جمله دربارهٔ {m} افسانه است یا واقعیت؟", "دو استوری: جمله با برچسبِ رأی‌گیری و جوابِ درست با یک تصویرِ ساده.", "حدست را رأی بده",
            ("افسانه یا واقعیت", "تعاملی")),
    Formula("tip_compare", "tips", "carousel", "instagram", "دو روش برای {m}؛ هر کدام برای چه کسی؟",
            "دو راهِ رایج برای {m} را صادقانه کنارِ هم بگذارید و بگویید هر کدام برای چه کسی مناسب است؛ بدونِ بدگویی از دیگران.",
            "برای {m} کدام روش به کارِ تو می‌آید؟", "دو ستونِ ساده با عکس؛ هر ستون: مناسبِ چه کسی و چه محدودیتی دارد.", "نظرت را بنویس",
            ("مقایسه", "صادقانه")),
    Formula("tip_quick", "tips", "reel", "instagram", "ترفندی کوتاه دربارهٔ {m}",
            "یک ترفندِ کوتاه که همان چند ثانیه نشان داده می‌شود و {a} می‌توانند همان لحظه امتحانش کنند.",
            "این ترفندِ {m} را امتحان کن.", "یک برداشتِ پیوسته از خودِ کار؛ بدونِ مقدمه و بدونِ موسیقیِ شلوغ.", "امتحان کن و بنویس",
            ("نکتهٔ سریع", "ریلز")),
    Formula("tip_season", "tips", "photo", "instagram", "نکتهٔ این فصل دربارهٔ {m}",
            "یک توصیهٔ کوتاه دربارهٔ {m} که به فصلِ جاری مربوط است؛ بدونِ ادعای علمی یا پزشکی.",
            "این فصل دربارهٔ {m} یک چیز را فراموش نکن.", "یک عکسِ ساده با حالِ فصل و یک جمله روی تصویر.", "ذخیره کن",
            ("فصلی", "نکتهٔ سریع")),
    # ── پشت‌صحنه
    Formula("behind_make", "behind", "reel", "instagram", "پشتِ صحنهٔ {m}",
            "نشان بدهید {m} چطور آماده یا ارائه می‌شود؛ هرچه را می‌شود نشان داد، نه رازِ کار.",
            "پشتِ {m} چه می‌گذرد؟ ببین.", "برداشت‌های کوتاه از هر مرحله، با یک جملهٔ ساده برای هر مرحله.", "کدام مرحله جالب‌تر بود؟",
            ("پشت‌صحنه", "روندِ کار")),
    Formula("behind_day", "behind", "reel", "instagram", "یک روزِ کاریِ {s}",
            "تکه‌های کوتاهی از یک روزِ واقعیِ کارِ {s}، بدونِ ادیتِ سنگین.",
            "ببین پشتِ {s} در یک روز چه می‌گذرد.", "چند برداشتِ چند‌ثانیه‌ای از لحظه‌های واقعی: باز‌کردنِ در، بسته‌بندی، پاسخ به مشتری.", "چه بخشی را بیشتر دوست داشتی؟",
            ("پشت‌صحنه", "یک روز کاری")),
    Formula("behind_why", "behind", "story", "both", "چرا سراغِ {m} رفتیم؟",
            "دلیلِ واقعیِ انتخابِ {m} را در چند استوری بگویید؛ فقط آنچه واقعاً بوده، بدونِ اغراق.",
            "چرا {m}؟ ماجرایش این است.", "چند استوریِ متنی یا خودتان رو به دوربین؛ بدونِ دراماتیک‌کردن.", "تو هم تجربه‌ای داری؟ بنویس",
            ("داستانِ برند", "صداقت")),
    Formula("behind_tools", "behind", "carousel", "instagram", "ابزارهایی که برای {m} به کار می‌بریم",
            "ابزار، نرم‌افزار یا وسیله‌هایی که برای {m} هر روز استفاده می‌کنید؛ هر اسلاید یکی با یک جمله.",
            "این‌ها چیزهایی است که پشتِ {m} هر روز به کارمان می‌آید.", "هر اسلاید یک ابزار با یک جمله دربارهٔ این‌که برای چه به کار می‌آید.",
            "تو چه ابزاری را رها نمی‌کنی؟", ("ابزار", "پشت‌صحنه")),
    # ── معرفیِ محصول و خدمت
    Formula("prod_intro", "product", "reel", "instagram", "معرفیِ {m} در یک ریلِ کوتاه",
            "{m} را در چند ثانیه نشان بدهید: چیست، به چه کاری می‌آید و برای چه کسی است.",
            "{m} را در یک نگاه ببین.", "نمای تمیز و نزدیک، سپس یک صحنهٔ استفادهٔ واقعی؛ متنِ روی تصویر با یک جمله.", "برای سفارش پیام بده",
            ("معرفی", "ریلز")),
    Formula("prod_in_use", "product", "photo", "instagram", "{m} در یک صحنهٔ واقعی",
            "به‌جای عکسِ ساده روی زمینهٔ سفید، {m} را همان‌جا که به کار می‌رود نشان بدهید.",
            "{m} در زندگیِ واقعی این‌طور دیده می‌شود.", "یک عکسِ نورِ طبیعی حینِ استفاده؛ قاب را باز بگذارید تا محیط هم دیده شود.", "تو چطور استفاده‌اش می‌کنی؟",
            ("عکسِ واقعی", "در حالِ استفاده")),
    Formula("prod_for_whom", "product", "carousel", "both", "{m} برای {a}",
            "صادقانه بگویید {m} به کارِ {a} چطور می‌آید و کجا مناسب نیست؛ اعتماد از همین رو‌راستی می‌آید.",
            "اگر {a} هستید، {m} را این‌طور ببینید.", "اسلایدِ «مناسبِ شما اگر…» و اسلایدِ «شاید مناسب نباشد اگر…» با مثالِ ساده.", "اگر مطمئن نیستی بپرس",
            ("مناسبِ چه کسی", "صادقانه")),
    Formula("prod_detail", "product", "carousel", "instagram", "نزدیک‌تر به {m}",
            "چند نمای نزدیک از جزئیاتِ {m}؛ هر اسلاید یک جزئیات با یک جمله.",
            "حالا که نزدیک‌تر شدی، این را ببین.", "عکسِ نزدیک با نورِ ثابت؛ در هر اسلاید یک نکتهٔ واقعی دربارهٔ ساخت یا کیفیت.", "اسلایدِ بعدی را ببین",
            ("جزئیات", "نمای نزدیک")),
    Formula("prod_story", "product", "reel", "both", "داستانِ {m}",
            "ماجرای واقعیِ ایده یا انتخابِ {m} را در یک ریلِ کوتاه بگویید؛ فقط آنچه واقعاً بوده، بدونِ اغراق.",
            "چرا سراغِ {m} رفتیم؟", "صدای خودتان روی چند نما از کار؛ هیچ ادعای بی‌سندی نکنید.", "نظرت را بنویس",
            ("داستانِ محصول", "ریلز")),
    # ── پرسش‌وپاسخ و رفعِ تردید
    Formula("faq_top", "faq", "reel", "instagram", "پرسشِ همیشگیِ مشتری‌ها دربارهٔ {m}",
            "رایج‌ترین پرسشِ دایرکت دربارهٔ {m} را انتخاب کنید و در یک ریلِ کوتاه جواب بدهید.",
            "این پرسش را دربارهٔ {m} بارها شنیده‌ایم؛ جوابش این است.", "خودتان رو به دوربین؛ جواب را در یک نفس و بدونِ مقدمه بدهید.", "پرسشِ بعدی را بنویس",
            ("پرسشِ رایج", "ریلز")),
    Formula("faq_doubt", "faq", "reel", "instagram", "اگر دربارهٔ {m} تردید داری",
            "به تردیدِ رایجِ مشتری دربارهٔ {m} مستقیم جواب بدهید: چه کسی بخرد و چه کسی نه.",
            "مطمئن نیستی {m} به کارت می‌آید؟ این را ببین.", "گفت‌وگوی ساده رو به دوربین؛ یک مثالِ واقعی بدونِ نام و بدونِ عدد.", "تردیدت را بنویس",
            ("تردید", "رفعِ تردید")),
    Formula("faq_ask", "faq", "story", "instagram", "هر چه دربارهٔ {m} می‌خواهی بپرس",
            "یک استوریِ باز برای پرسش‌های مخاطب دربارهٔ {m}؛ جواب‌ها را در استوری‌های بعد بدهید.",
            "دربارهٔ {m} چه می‌خواهی بدانی؟", "برچسبِ «پرسش» روی یک عکسِ ساده؛ روزِ بعد جواب‌ها را بگذارید.", "پرسشت را بفرست",
            ("از ما بپرس", "تعاملی")),
    # ── اثبات اجتماعی (قالبِ خالی؛ همیشه دادهٔ واقعی لازم دارد)
    Formula("proof_review", "proof", "photo", "instagram", "تجربهٔ یک مشتری از {m}",
            "قالبِ خالیِ بازنشرِ نظرِ واقعیِ یک مشتری دربارهٔ {m}؛ فقط با اجازهٔ نوشتهٔ او و بدونِ ویرایشِ نظر.",
            "یک مشتری دربارهٔ {m} نوشت: «[متنِ واقعیِ نظر]».", "کادرِ ساده با رنگِ برند و متنِ [متنِ واقعیِ نظر]؛ نام فقط با اجازه.", "تجربهٔ خودت را بنویس",
            ("نظرِ مشتری", "قالبِ خالی")),
    # ── چالش و تعامل
    Formula("engage_poll", "engage", "story", "instagram", "رأی‌گیری دربارهٔ {m}",
            "دو گزینه از {m} (مدل، رنگ، روش) را کنارِ هم بگذارید و رأی بگیرید؛ نتیجه را بعداً در استوری بگویید.",
            "کدام را برای {m} انتخاب می‌کنی؟", "دو عکسِ هم‌اندازه با برچسبِ نظرسنجی در یک استوری.", "رأی بده",
            ("نظرسنجی", "استوری")),
    Formula("engage_quiz", "engage", "story", "instagram", "آزمونِ کوتاه دربارهٔ {m}",
            "چند پرسشِ چندگزینه‌ای و سرگرم‌کننده دربارهٔ {m}؛ بعد از هر رأی جوابِ درست و توضیحِ یک‌خطی.",
            "دربارهٔ {m} این را درست جواب می‌دهی؟", "چند استوریِ پشتِ‌هم با برچسبِ آزمون؛ پرسش‌ها از دانشِ واقعیِ کارتان.", "نتیجه‌ات را بنویس",
            ("آزمون", "تعاملی")),
    Formula("engage_caption", "engage", "photo", "instagram", "برای این عکسِ {m} کپشن بنویس",
            "یک عکسِ جالب از {m} بگذارید و از مخاطب بخواهید کپشنِ پیشنهادیِ خودش را در کامنت بنویسد.",
            "این عکس منتظرِ یک کپشن است.", "یک عکسِ بامزه یا جذاب، بدونِ متنِ اضافه.", "کپشنت را بنویس",
            ("کپشن بنویس", "سرگرمی")),
    Formula("engage_challenge", "engage", "reel", "instagram", "چالشِ این هفته: {m}",
            "یک چالشِ سادهٔ هفتگی دربارهٔ {m} با هشتگِ مخصوص و قوانینِ روشن؛ پاداشِ واقعی را فقط اگر دارید بنویسید.",
            "این هفته یک چالش داریم؛ شرکت می‌کنی؟", "ریلِ توضیحِ چالش با نمونهٔ خودتان؛ قوانین روی تصویر: [قوانینِ واقعیِ چالش].", "با هشتگ شرکت کن",
            ("چالش", "ریلز")),
    Formula("engage_guess", "engage", "reel", "instagram", "حدس بزن: یک نمای نزدیک از {m}",
            "یک نمای خیلی نزدیک از چیزی در کارِ {m} و بعد دور شدنِ آهستهٔ دوربین؛ مخاطب حدسش را کامنت می‌کند.",
            "حدس بزن این چیست.", "یک برداشتِ پیوسته که از نمای نزدیک شروع می‌شود و آهسته باز می‌شود.", "حدست را بنویس",
            ("حدس بزن", "ریلز")),
    # ── پیشنهادِ فروش (شرایطِ واقعی را فروشگاه پر می‌کند)
    Formula("offer_weekly", "offer", "photo", "both", "پیشنهادِ این هفته برای {m}",
            "پیشنهادِ واقعیِ این هفته دربارهٔ {m} را در یک عکسِ تمیز بگذارید؛ شرط و مهلتش را فقط خودِ شما می‌دانید.",
            "این هفته برای {m} یک پیشنهاد داریم: [پیشنهادِ واقعیِ شما].", "عکسِ {m} با نوارِ ساده و متنِ [پیشنهادِ واقعیِ شما] و [مدتِ واقعیِ پیشنهاد].",
            "برای سفارش پیام بده", ("پیشنهادِ هفته", "فروش")),
    Formula("offer_consult", "offer", "story", "instagram", "پیش از خریدِ {m} بپرس",
            "به مخاطب بگویید می‌تواند پیش از خریدِ {m} پرسش بفرستد؛ مشاورهٔ بی‌تعهد از هر تبلیغی مؤثرتر است.",
            "قبل از خریدِ {m} هر چه می‌خواهی بپرس.", "استوریِ ساده با برچسبِ پرسش و ساعتِ پاسخ‌گوییِ واقعی: [ساعتِ واقعیِ پاسخ‌گویی].", "پرسشت را بفرست",
            ("مشاوره", "تعاملی")),
    Formula("offer_howto", "offer", "carousel", "both", "چطور {m} را سفارش بدهم؟",
            "راهِ سفارشِ {m} را گام‌به‌گام نشان بدهید تا مشتریِ مردد از پیچیدگی نترسد؛ فقط راه‌های واقعیِ خودتان را بنویسید.",
            "سفارشِ {m} از این ساده‌تر نمی‌شود.", "هر گام یک اسلاید: [راهِ واقعیِ سفارش]، پرداخت، ارسال؛ برای هر گام یک آیکونِ ساده.", "همین حالا شروع کن",
            ("چطور سفارش بدهم", "راهنما")),
    # ── «واقعیتِ برند»: فقط وقتی کاربر خودش جمله‌ای نوشته باشد
    Formula("fact_say", "product", "reel", "both", "یک واقعیت دربارهٔ {s}",
            "این جمله را که خودتان نوشته و تأیید کرده‌اید در یک ریلِ کوتاه بگویید: «{F}».",
            "{F}", "خودتان رو به دوربین یا همان جمله به‌صورتِ متنِ بزرگِ روی تصویر؛ بدونِ اضافه‌گویی و بدونِ عددِ تازه.", "بیشتر بدانید",
            ("واقعیتِ برند", "ریلز"), True, "", "", "statement"),
    Formula("fact_card", "tips", "photo", "both", "کارتِ یک‌جمله‌ای: {f}",
            "همان جمله‌ای که خودتان نوشته‌اید («{F}») را در یک کارتِ تمیز با رنگ‌ها و فونتِ برند بگذارید.",
            "{F}", "کارتِ ساده با فونتِ برند؛ نامِ {s} در پایین. هیچ چیزی به جمله اضافه نکنید.", "ذخیره کن",
            ("واقعیتِ برند", "کارت"), True, "کارتِ یک‌جمله‌ای از واقعیتِ {s}"),
    Formula("fact_faq", "faq", "story", "instagram", "پرسش و پاسخ دربارهٔ «{f}»",
            "از مخاطب بخواهید دربارهٔ این جمله («{F}») هر چه می‌خواهد بپرسد و جواب‌ها را در استوری‌های بعد بدهید.",
            "دربارهٔ «{f}» چه می‌خواهی بدانی؟", "برچسبِ «پرسش» روی همان جمله؛ جواب‌ها را فقط از دانشِ واقعیِ خودتان بدهید.", "پرسشت را بفرست",
            ("واقعیتِ برند", "پرسش‌وپاسخ"), True, "پرسش و پاسخ دربارهٔ یکی از واقعیت‌های {s}", "دربارهٔ {s} چه می‌خواهی بدانی؟", "statement"),
    # شعار (جملهٔ امری/تبلیغاتی) «واقعیت» نیست: برایش قالبِ جدا داریم تا «پرسش و پاسخ دربارهٔ شعار» ساخته نشود
    Formula("fact_slogan", "product", "reel", "both", "شعارِ {s} در یک ریلِ کوتاه",
            "شعارِ خودتان («{F}») را در یک ریلِ کوتاه به صحنه ببرید؛ شعار را عوض نکنید و چیزی به آن اضافه نکنید.",
            "{F}", "چند برداشتِ کوتاه از چیزی که شعار می‌گوید و نوشتهٔ بزرگِ شعار در پایانِ ریل.", "همین حالا شروع کن",
            ("شعارِ برند", "ریلز"), True, "", "", "slogan"),
)
BY_KEY = {f.key: f for f in FORMULAS}
assert len(BY_KEY) == len(FORMULAS), "کلیدِ فرمول‌ها یکتا نیست"


TITLE_MAX = 120


def _fact_fits(f: Formula, fact: str) -> bool:
    """جملهٔ برند به این قالب می‌خورد؟ (شعار فقط به قالبِ شعار و کارت؛ جملهٔ خبری به «واقعیت» و «پرسش و پاسخ».)"""
    if f.fact_kind == "any":
        return True
    return fill.is_slogan(fact) == (f.fact_kind == "slogan")


def _rot(seed: str) -> int:
    """عددِ چرخشِ پایدار از روی یک seed (هشِ SHA-256) برای انتخابِ فرمول.

    ورودی: seed؛ خروجی: int.
    """
    return int(hashlib.sha256(seed.encode("utf-8")).hexdigest()[:12], 16)


def _render(f: Formula, *, m: str, a: str, s: str, fact: str = "") -> dict:
    """ساختِ خروجی (متدِ «render»)

    ورودی: f, m, a, s, fact=''؛ خروجی: dict.
    """
    clipped = fill.clip_phrase(fact, 7, 56) if fact else ""
    short = clipped if clipped == fact.strip() else ""           # واقعیتِ بلند در عنوان نمی‌آید (نیمه‌کاره بریده نشود)
    title = f.title if short or "{f}" not in f.title else (f.long_title or f.title)
    hook = f.hook if short or "{f}" not in f.hook else (f.long_hook or f.hook)

    def sub(text: str) -> str:
        """جایگزینِ {m}، {a}، … در متنِ فرمول با مقدارهای انتخاب‌شده.

        ورودی: text؛ خروجی: str.
        """
        return text.replace("{m}", m).replace("{a}", a).replace("{s}", s).replace("{f}", short).replace("{F}", fact)

    title_text = sub(title)
    if len(title_text) > TITLE_MAX:
        return None                                              # عنوان نیمه‌کاره بریده نمی‌شود: این فرمول برای این موضوع کنار می‌رود
    return {"category": f.category, "format": f.format, "channel": f.channel, "tags": list(f.tags), "title": title_text, "logline": sub(f.logline)[:600],
            "hook": sub(hook)[:300], "shoot": sub(f.shoot)[:600], "cta": sub(f.cta)[:80], "occasion": None, "formula": f.key}


def upcoming_occasion(today: _dt.date | None = None, within_days: int = 45) -> dict | None:
    """نزدیک‌ترین مناسبتِ ثابتِ شمسی در ``within_days`` روزِ آینده (برای پیشنهادِ «مناسبتِ پیش‌رو»)."""
    from . import bank

    best = None
    for key, d in BUILTIN_IDEAS.items():
        occ = d.get("occasion")
        if not occ:
            continue
        info = bank.occasion_info(occ, today)
        if info and info["days"] <= within_days and (best is None or info["days"] < best[1]["days"]):
            best = (key, info)
    return {"key": best[0], **best[1]} if best else None


_DIACRITICS = re.compile("[\u064b-\u0652\u0654\u0670]")
_GENERIC_TAIL = re.compile(r"(?:^|\s)(?:محصول|محصولات|محصولی|کالا|کالاها|کالای|خدمت|خدمات|فروشگاه|برند)(?:[\s\u200c]*(?:ها|های|هایمان|مان|ما|خودمان|شما|تان))*$")


def is_angle(topic: str) -> bool:
    """آیا این «موضوع» فقط زاویهٔ نگاه است و نامِ چیزی در آن نیست؟ «معرفیِ کاربردیِ محصول» و «مزیت‌های خدماتِ ما» ⇒ True؛ «کمربندِ چرمی» ⇒ False.

    چرا: قالب‌ها موضوع را جای نامِ محصول می‌گذارند؛ با چنین موضوعی «سفارشِ معرفیِ کاربردیِ محصول» ساخته می‌شد (آزمونِ دو فروشگاه، ۲۰۲۶-۱۲-۲۶).
    ورودی: topic؛ خروجی: bool.
    """
    return bool(_GENERIC_TAIL.search(_DIACRITICS.sub("", str(topic or "")).strip(" .!؟?")))


#: موضوعی که «چیز» نیست، «بحث» است: آبیاریِ کم‌مصرف، عادتِ تمرین، خبرهای ورزشی. این‌ها را نه می‌شود خرید و نه سفارش داد
_SUBJECT = re.compile(r"^(?:آموزش|عادت|خبر|اخبار|نکته|نکات|روش|راهنما|چطور|چگونه|چرا|اشتباه|مراقبت|نگهداری|آبیاری|انتخاب|توسعه|انگیز|سلامت|تغذیه|تمرین|ورزش|بدن ?ساز|"
                      r"یادگیری|مدیریت|صرفه ?جویی|کاهش|افزایش|پیشگیری|سبک|مصرف|اهمیت|تاثیر|تأثیر)")
#: قالب‌هایی که موضوع را کالا می‌گیرند («پیش از خریدِ …»، «چطور … را سفارش بدهم؟»)
_THING_ONLY = {"behind_make", "behind_why", "behind_tools", "prod_intro", "prod_in_use", "prod_for_whom", "prod_detail", "prod_story", "faq_doubt", "proof_review",
               "engage_caption", "engage_guess", "offer_weekly", "offer_consult", "offer_howto"}


def topic_parts(topic: str) -> list[str]:
    """موضوعِ چندبخشی را جدا می‌کند: «توسعهٔ فردی و بدن‌سازی؛ خبرِ ورزشیِ روز» ⇒ دو موضوع. ورودی: topic؛ خروجی: فهرستِ یک تا چهار موضوع.

    چرا: قالب‌ها کلِ متن را جای یک موضوع می‌گذاشتند («چالشِ این هفته: توسعهٔ فردی و بدن‌سازی؛ خبرِ ورزشیِ روز») و مدل هم فقط یکی از دو بخش را
    می‌نوشت (ایده‌های ۲۶۹ تا ۲۸۲ چغر، ۱۴۰۵/۱۰/۰۵). ویرگول و «و» جدا نمی‌کند، چون درونِ یک موضوع هم می‌آید."""
    parts = [p.strip(" .،,") for p in re.split(r"\s*(?:[؛;|\n]|\s[/+]\s)\s*", str(topic or "")) if p.strip(" .،,")]
    return list(dict.fromkeys(parts))[:4] or [""]


def is_subject(topic: str) -> bool:
    """آیا موضوع یک بحث است، نه چیزی که فروخته شود؟ «آبیاریِ کم‌مصرف» ⇒ True؛ «آبپاشِ گیربکسی» ⇒ False. ورودی: topic؛ خروجی: bool."""
    return bool(_SUBJECT.search(_DIACRITICS.sub("", str(topic or "")).replace("\u200c", " ").strip()))


def rule_ideas(*, ctx: dict, topic: str = "", product_name: str = "", facts: list[str] | None = None, category: str = "", count: int = 6,
               variation: int = 0, liked: list[dict] | None = None, taken: set[str] | None = None, source: str = "", today: _dt.date | None = None,
               product_names: list[str] | None = None) -> list[dict]:
    """ایده‌های فرمولی (قطعی). ⇒ فهرستِ ایده‌های normalised با کلیدِ اضافهٔ ``formula``.

    موضوعِ ایده به این ترتیب: محصولِ انتخاب‌شده (اگر ``topic`` نامِ آن را ندارد، ``topic`` زاویهٔ نگاه می‌شود و در توضیحِ ایده می‌آید)، ``topic``،
    ``product_names`` (محصول‌های خودِ فروشگاه، هر ایده برای یکی از آن‌ها) و آخرِ همه حوزهٔ فروشگاه. ``topic`` ِ کلی (``is_angle``) هرگز موضوع نمی‌شود. ``liked``: ایده‌های ستاره‌دار؛ دسته و قالبِ آن‌ها در انتخابِ فرمول وزن می‌گیرد.
    ``taken``: عنوان‌های موجود (title_key) تا ایده‌ی تکراری ساخته نشود."""
    from . import bank

    values = ctx["values"]
    product, wanted = fill.product_phrase(product_name), fill.clip_phrase(topic, 8, 64)
    angle = ""
    if wanted and (is_angle(topic) or (product and bank.title_key(product) not in bank.title_key(topic))):
        angle, wanted = " ".join(topic.split())[:120], ""
    subject = bool(wanted) and is_subject(wanted)
    if subject:                                            # «آبیاریِ کم‌مصرف برای کشاورز و باغدار»: مخاطب در خودِ قالب هست
        short = wanted.split(" برای ")[0].strip()
        wanted = short if len(short.split()) >= 2 else wanted
    chosen = wanted or product
    ms: list[str] = [chosen] if chosen else list(dict.fromkeys(x for x in (fill.product_phrase(n) for n in (product_names or [])) if x))
    if not ms:
        ms = [(values["محصول"] if ctx["known"]["محصول"] else "") or (values["حوزه"] if ctx["known"]["حوزه"] else "") or "کارتان"]
    a, s = values["مخاطب"], values["فروشگاه"]
    facts = [f.strip() for f in (facts or []) if f and f.strip()][:5]
    taken = set(taken or set())
    liked_cat = {x["category"] for x in (liked or [])}
    liked_fmt = {x["format"] for x in (liked or [])}
    count = max(1, min(12, int(count or 6)))

    pool: list[tuple[Formula, str, str]] = []
    for f in FORMULAS:
        if category and f.category != category:
            continue
        if f.needs_fact:
            pool += [(f, fact, ms[0]) for fact in facts if _fact_fits(f, fact)]
        else:
            # «{m} برای {a}» وقتی خودِ موضوع «… برای …» است («نرم‌افزار برای مربیان ورزشی») «برای» را دوبار می‌آورد
            pool += [(f, "", m) for m in ms if not ("برای {a}" in f.title and " برای " in m)]
    if subject:
        pool = [x for x in pool if x[0].key not in _THING_ONLY] or pool

    def score(item: tuple[Formula, str, str]) -> tuple:
        """امتیازدهی (متدِ «score»)

        ورودی: item؛ خروجی: tuple.
        فراخوانی می‌کند: _rot.
        """
        f, fact, m = item
        boost = (2 if f.category in liked_cat else 0) + (1 if f.format in liked_fmt else 0) + (2 if fact else 0)
        slot = 0 if category else int("[" in f.hook)      # قلابِ جای‌خالی‌دار ([متنِ واقعیِ نظر]) بی‌کارِ مالک آماده نیست ⇒ بعد از ایده‌های آماده
        return (slot, -boost, _rot(f"{topic}|{m}|{variation}|{f.key}|{fact}"))

    ranked = sorted(pool, key=score)
    out: list[dict] = []
    seen_cat: dict[str, int] = {}
    seen_key: dict[str, int] = {}
    # بدونِ دسته: از هر دسته یکی، تا ایده‌ها گوناگون باشند؛ بعد دورِ دوم. با چند محصول هر فرمول در هر دور برای یک محصول می‌آید.
    for rnd in range(4 if len(ms) > 1 else 3):
        for f, fact, m in ranked:
            if len(out) >= count:
                break
            if not category and seen_cat.get(f.category, 0) > rnd:
                continue
            if not fact and seen_key.get(f.key, 0) > rnd:
                continue
            if any(o["formula"] == f.key and o.get("_fact") == fact and o.get("_m") == m for o in out):
                continue
            idea = _render(f, m=m, a=a, s=s, fact=fact)
            if idea is None:
                continue
            idea = fill.clean_idea(idea, health=bool(ctx.get("health", True)))     # قالبِ فرمول کلیشهٔ حوزهٔ سلامت دارد؛ فروشگاهِ غیرِ سلامت ⇒ بی‌آن
            k = bank.title_key(idea["title"])
            if k in taken:
                continue
            if guard.problems(" ".join(idea[x] for x in ("title", "logline", "hook", "shoot", "cta")), source or topic):
                continue
            if angle:
                idea["logline"] = f"{idea['logline']} زاویه‌ای که خواستید: «{angle}»."[:600]
            idea["_fact"], idea["_m"] = fact, m
            taken.add(k)
            seen_cat[f.category] = seen_cat.get(f.category, 0) + 1
            seen_key[f.key] = seen_key.get(f.key, 0) + 1
            out.append(idea)

    # مناسبتِ پیش‌رو (فقط وقتی دسته خواسته نشده یا «مناسبت» است)
    if (not category or category == "occasion") and len(out) < count:
        up = upcoming_occasion(today)
        if up:
            base = bank._builtin_normalized()[up["key"]]
            idea = {**base, "title": f"مناسبتِ پیش‌رو: {base['occasion']['name']}", "formula": "occasion_soon", "_fact": ""}
            idea["logline"] = f"«{base['occasion']['name']}» نزدیک است؛ همین حالا برنامهٔ پستِ آن را بنویسید. " + base["logline"]
            if bank.title_key(idea["title"]) not in taken:
                out.append(idea)
    for o in out:
        o.pop("_fact", None)
        o.pop("_m", None)
    return out[:count]


def category_label(key: str) -> str:
    """برچسب‌گذاریِ «category»

    ورودی: key؛ خروجی: str.
    """
    return CATEGORIES[key]["fa"]
