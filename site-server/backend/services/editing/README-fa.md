# ادیتورِ ویدیو با کد

> مسیر: `backend/services/editing/` — این فایل را برای توسعه‌دهنده‌ای نوشته‌ایم که قرار است بدونِ Claude کد را بفهمد و عوض کند.

مغزِ هوشمند (`agent.py`)، چشم (`analysis.py`)، لیستِ تصمیم‌های ویرایش (`edl.py`)، خط زمانِ چندتراک (`timeline.py`، `compose.py`، `export.py`)، صدا (`audiofx.py`، `audioqc.py`)، رنگ (`color.py`، `autolook.py`، `luts.py`)، متن/زیرنویس (`titles.py`، `captions.py`)، بازقاب‌گیری (`reframe.py`، `framing.py`)، رندر روی گره (`noderender.py`) و کارگردانِ خودکار (`director/`). فایل‌های داده (در صورتِ وجود): `.cube` و فونت‌ها.

## فایل‌ها

| فایل | کارش |
|---|---|
| `__init__.py` | بسته‌ی ادیتورِ ویدیو با کد: مغزِ هوشمند (agent.py)، چشم (analysis.py)، لیستِ تصمیم‌های ویرایش (edl.py)، خط زمان چندلایه (timeline.py، compose.py)، صدا (audiofx.py، audioqc.py)، رنگ (color.py، autolook.py، luts.py)،… |
| `agent.py` | The brain. §9 — «ادیتور هوشمند: مدل ارزان، ابزار قوی». |
| `analysis.py` | The eye. §9 — «بینایی ماشین = چشم (می‌بیند چه خبر است)». |
| `audiofx.py` | نیمهٔ صوتیِ خط زمان: زنجیرهٔ هر کلیپ، میکسر (بهره، پَن، بی‌صدا، solo، باس)، دَکینگِ خودکار و مستر: `fx_chain`، `clip_audio`، `duck_spans`، `voiceover_dips`، `pan_gains`. |
| `heard_words.py` | نوشتهٔ مدلِ گفتار به فارسیِ درست (واژهٔ دوتکه، نیم‌فاصله، رقم) با همان زمان‌ها؛ برای زیرنویس و «تغییرِ صدا». با `instai/voicetone/heard_words.py` یکی است. |
| `audioqc.py` | کنترلِ کیفیتِ میکسِ «رندرشده»: آیا یک گفتار دو بار پخش می‌شود (پژواک)؟ |
| `autolook.py` | «ظاهرِ خودکار»: نوردهی، کنتراست، تعادلِ سفید، نویز و تیزی برای هر نما از روی اندازه‌گیری‌ها تعیین می‌شود (با حفظِ رنگِ پوست): `plan`، `merge_into_clip`، `summary_fa`. |
| `captions.py` | زیرنویسِ خودکار: گفتار ⇐ واژه‌ها ⇐ کلیپ‌های زیرنویس روی تراکِ متن (بند ۲۳٫۴): `words_from_asr`، `group_words`، `caption_clips`، `extract_...`؛ تشخیصِ گفتار روی سرورِ پردازش (Whisper) انجام می‌شود؛ خطا: `CaptionsUnavailable`. |
| `collect.py` | «جمع‌کردنِ فایل‌های پروژه» (Collect / Consolidate): every original file a project uses, plus the project itself, in ONE zip that can be kept or moved. |
| `color.py` | رنگ به سبکِ Lumetri برای یک کلیپ: پارامترها ⇒ فیلترهای ffmpeg و همان ریاضی تا مرورگر هم بتواند عینِ آن را بسازد (`build_filters`، `clean`، `neutral`، `is_neutral`)، با منحنیِ PCHIP و گیرهای نرم. |
| `compose.py` | خط زمان ⇒ یک filtergraph ffmpeg: نیمهٔ تصویر اینجاست (`Builder`، `build_graph`) و نیمهٔ صدا در audiofx.py. |
| `edl.py` | لیستِ تصمیم‌های ویرایش (EDL): «چه اتفاقی می‌افتد» پیش از آنکه چیزی اتفاق بیفتد — کدام تکه‌های خط زمان می‌مانند، چه افکت‌هایی اعمال می‌شود و ffmpeg چه فیلتری می‌خواهد؛ `Span`، `EDL`، `build`. |
| `errors.py` | خطاهای مشترکِ ماژول‌های ویرایش (در یک ماژولِ برگ تا titles/color/timeline همه همان خطای فارسی را پرتاب کنند): `TimelineError`. |
| `export.py` | خروجی گرفتن: پیش‌تنظیم‌های خروجی (`ExportSpec`، `catalogue`، `resolve`)، اجرای ffmpeg با پیشرفت و لغو (`run_ffmpeg`) و «پیش‌نمایشِ دقیق» یک بازهٔ کوتاه؛ ترکیبِ گراف در compose.py انجام می‌شود. |
| `framing.py` | ترکیب‌بندیِ بازقاب‌گیریِ خودکار: سوژه کجای کادر بنشیند (نه فقط اینکه پنجره دنبالش کند): `window_target`، `targets`، `lead_directions`، `describe`. |
| `keyframes.py` | کلیدفریم: easing، ارزیابی و عبارت‌های ffmpeg. |
| `letterbox.py` | تشخیصِ نوارهای سیاهِ دورِ تصویرِ واقعی (فیلمِ گوشی داخلِ قابِ افقی، 4:3 در 16:9، …) و محاسبهٔ پنجرهٔ تصویرِ واقعی: `detect` و `window`. |
| `luts.py` | LUTهای رنگ (`.cube`): اعتبارسنجی، ذخیره برای هر فروشگاه، ترکیب با اصل و تحویل به `lut3d` ffmpeg: `parse`، `store`، `listing`، `path_of`، `remove`، `blended`، `write_cube`. |
| `masks.py` | ماسک‌های آزاد (Bézier): مسیرِ بسته از نقاطی با لنگر و دو دسته؛ `clean_points`، `flatten`، `render_png`، `render_cached` ⇒ تصویرِ ماسک. |
| `mattes.py` | مات‌های حذفِ پس‌زمینه: ویدیوهای خاکستری که گرهٔ پردازش می‌سازد (سفید = سوژه) و برای هر فروشگاه نگه‌داشته می‌شود: `store_file`، `get`، `path_of`، `listing`، `remove`. |
| `media_cache.py` | آنچه خط زمان روی یک کلیپ می‌کشد، یک‌بار به‌ازای هر فایل محاسبه و کش می‌شود: قله‌های موج صدا (`waveform`)، نوارِ پیش‌نمایش فریم‌ها (`filmstrip`)، نشانه‌های ضرب و BPM؛ کلیدِ کش از مسیر/اندازه/زمانِ فایل می‌آید و کشِ قدیمی خودکار… |
| `multiangle.py` | «چندزاویه» on the site: the shared math, the Persian texts and the editor project (a multicam sequence). |
| `multicam.py` | چندکاره (Multicam): چند ضبط از یک رویداد را با صدایشان هم‌تراز می‌کند — دوربین‌ها هیچ‌وقت هم‌زمان شروع نمی‌شوند؛ `offset_between` انحراف را با همبستگیِ متقاطعِ پوشهٔ انرژیِ صدا می‌یابد و `sync` برای یک مجموعه اجرا می‌کند. |
| `music_match.py` | انتخابِ موسیقیِ زمینه بر اساسِ «آنچه ویدیو هست» (حال‌وهوا، تمپو، انرژی) نه «تازه‌ترین آهنگِ کتابخانه»: `mood_scores`، `target_for`، `describe_track`، `score`، `rank`، `loop_plan`. |
| `noderender.py` | رندرِ نهایی (و پیش‌نویسِ سریع) روی سرورِ پردازش (GPUِ مالک) وقتی سنگین و ارزانِ حمل باشد: `build` بسته‌ٔ کار و فایل‌ها را آماده می‌کند، `queue_text` متن‌ها را می‌فرستد، `pick_node` گره را انتخاب می‌کند؛ خطاها:… |
| `placement.py` | «پیش‌نویسِ سریع (یا پیش‌نمایشِ بازه) کجا رندر شود؟» روی خودِ سایت (پیش‌فرض) یا روی گرهٔ پردازش: `decide(...)` ⇒ `Decision` با برآوردِ ثانیه‌ها و بایت‌ها. |
| `preferences.py` | «یاد می‌گیرد چطور ادیت می‌کنی». §9. §9 describes the goal exactly: a shop that always lowers the colour, always puts the subtitle high, always cuts pauses over half a second should eventually be able to say «مثل همیشه ادیت کن»… |
| `reframe.py` | «بازتنظیمِ قاب»: پنجره‌ای درونِ تصویرِ منبع که قابِ نهایی می‌شود + بازقاب‌گیریِ خودکار که سوژه را دنبال می‌کند: `aspect_value`، `window_size`، `centred`، `sample_subject` (چهره/برجستگی)، `camera...`، `simplify` (کاهشِ نقاط با… |
| `retakes.py` | «دوبارگوییِ جمله»: گوینده می‌لغزد و جمله را دوباره می‌گوید؛ آخرین تلاش نگه داشته می‌شود و تلاشِ قبلی بریده می‌شود: `find_retakes`، `cuts_from`، `describe_fa`. |
| `safezones.py` | «ناحیه‌های امن»: بخش‌هایی از کادرِ عمودی که رابطِ خودِ پلتفرم می‌پوشاند (نام پروفایل، کپشن، دکمه‌ها)؛ `catalogue`، `margins`، `inside`. |
| `scenes.py` | تشخیصِ برشِ نما برای ادیتورِ دستی («تشخیصِ برش‌ها») و ویرایشِ خودکار: ویدیو کجا نما عوض می‌کند؟ |
| `selftest_autoedit.py` | آزمونِ پذیرشِ بخش‌های وابسته به گرهٔ ویرایشِ خودکار: چیزی که باید لحظهٔ آنلاین‌شدنِ GPU درست کار کند (رندرِ میکس، تشخیصِ گفتار، ماتِ پس‌زمینه): `run_render_mix`، `run_asr`، `run_matte`. |
| `shapes.py` | شکل‌ها (مستطیل، بیضی، ستاره، قلب، پیکان، …): توصیفِ برداری ⇐ یک PNGِ شفاف: `clean`، `render_png`، `render_cached`، `catalogue`. |
| `silence_intel.py` | هوشِ سکوت: کدام مکث «هوای مرده» است، کدام نشانه‌گذاریِ خودِ گوینده است و کدام را فقط مالک می‌تواند قضاوت کند؛ `find_silences`، `classify`، پاسخ‌های ذخیره‌شدهٔ مالک (`load_answers`). |
| `social_sizes.py` | «یک ویرایش، همهٔ شبکه‌ها»: اندازه‌های واقعاً مورد استفادهٔ فروشگاهِ ایرانی و تبدیلِ یک پروژهٔ تمام‌شده به هر کدام: `catalogue`، `for_platform`، `derive_steps`، `derive` ⇒ `Derived`. |
| `steady.py` | لرزش‌گیرِ یک قطعهٔ خطِ زمان (`steady: true`): فقط همان ثانیه‌ها، یک بار، در کش؛ `crop_needed` اندازهٔ برش را از لرزشِ همان فیلم حساب می‌کند. نسخه‌ای که آرام‌تر نشد دور ریخته می‌شود. |
| `sourcecolour.py` | رنگِ یکسان برای همهٔ منبع‌ها (BT.709): فیلمِ بی‌نشان، فیلمِ HDRِ گوشی‌های تازه و نشانِ رنگِ خروجی: `look_filter`، `tag_fix`، `hdr_steps`، `TAGGED`، `TAGS`. |
| `stickers.py` | استیکر: بستهٔ کوچکِ داخلیِ PNGهای شفاف (ایموجی از Noto Color Emoji، نشان‌ها و پیکان‌های ساخته‌شده با shapes): `path_of`، `title_of`، `available`. |
| `timeline.py` | خط زمانِ چندتراکه و ویرایشِ پروکسی (بند ۲۳٫۴): EDL یک عملیات روی یک منبع است؛ `Timeline` چند تراک، کلیپ، ترنزیشن، سرعت و کلیدفریم را نگه می‌دارد؛ `Clip`، `TextClip`، `Track`، `Timeline` + `cut_segments`، `ramp_speeds`. |
| `titles.py` | عنوان‌های فارسی/انگلیسی که با libass رندر می‌شوند (راست‌به‌چپ، شکل‌دهی، فونت): `clean`، `plain_text`، `is_rtl` و ساختِ فایلِ ASS (`_item_ass`) و حالت‌های ورود/خروج/برجسته‌سازیِ واژه‌به‌واژه. |
| `tools.py` | The toolbox. §9 — «مدل ارزان = مغز، کد = دست». |
| `tracking.py` | ردیابیِ حرکت: دنبال‌کردنِ یک نقطه یا ناحیهٔ کوچک در بخشی از ویدیو (OpenCV Lucas–Kanade): `track(...)`؛ خطاها: `TrackError`، `TrackCancelled`. |
| `transitions.py` | کتابخانهٔ ترنزیشن: انواعِ `xfade` ffmpeg با نامِ فارسی و گروه‌بندیِ پنل. |
| `translate.py` | ترجمهٔ زیرنویس برای ادیتورِ دستی: خطوطِ یک تراکِ زیرنویس به مدلِ متنِ فروشگاه (سرورِ پردازش) می‌روند و ترجمه برمی‌گردد: `translate(...)`؛ خطا: `TranslateError`. |
| `director/` | زیرپوشه — جزئیات در `director/README-fa.md` (اگر هست) یا فهرستِ `docs/FILES-fa.md` |

## اگر خواستید X را عوض کنید ⇒ این فایل‌ها

- **ابزارِ ویرایشِ تازه برای مدلِ ادیتور** ⇒ `tools.py`
- **افکت یا ترنزیشنِ تازه** ⇒ `transitions.py`، `color.py`
- **پیش‌تنظیمِ خروجی** ⇒ `export.py` ⇒ `catalogue`
- **رفتارِ کارگردانِ خودکار** ⇒ `director/` (به README آن نگاه کنید)

## ارتباط با بقیه

رابطِ دستیِ ادیتور در `frontend/src/features/.../manual`؛ پروژه‌های ویرایش در `apps/content`.

## قراردادِ کد

- بالای هر فایل یک docstringِ فارسی می‌گوید فایل چه می‌کند؛ هر تابع/کلاس هم docstring دارد (ورودی، خروجی، اثرِ جانبی).
- مهاجرت‌ها (`migrations/`) فقط یک سرفایلِ کوتاه دارند.
- برای اطمینان از اینکه فقط کامنت عوض شده: `python tools/check_comments_only.py` (از ریشهٔ مخزن).
