# اپِ محتوا: کپشن، ویدیو و صدا (content)

> راهنمای توسعه‌دهنده (فارسی). مسیر: `backend/apps/content/`. این فایل را هر کسی که اپ را تغییر می‌دهد باید به‌روز نگه دارد؛ بخشِ «نقشهٔ فایل‌ها»، مدل‌ها، مسیرها و تسک‌ها از روی کد ساخته شده‌اند.

## این اپ چه می‌کند

دامنهٔ «محتوا» در پنل (فروشگاه › محتوا). بخش‌های اصلی:
- **کپشن**: ساختِ کپشن با هوش مصنوعی (`tasks.py`)، قواعدِ پرامپت و دروازهٔ کیفیت (`caption_rules.py`، `caption_guard.py`)، هشتگ‌ها (`hashtags.py`)، بازنویسیِ دستی (`views_caption_edit.py`).
- **ادیتورِ ویدیو**: فضای کارِ «دستی» (تایم‌لاین، سطلِ رسانه، پیش‌نمایش، رندر — `views_timeline.py`، `editor_project.py`، `views_editor_pro*.py`)، موتورِ ویرایش (`views_editing.py`، `tasks_editing.py`)، **«کارگردان»** (ویرایشِ نیمه‌خودکار: تحلیل ⇒ برنامه ⇒ نسخه‌ها — `views_director.py`، `tasks_director.py`) و ویرایشِ خودکار (`views_autoedit.py`).
- **صدا**: گفتار، افکت/فضا، موسیقیِ پس‌زمینه، کتابخانهٔ صدا (`views_audio.py`، `views_sound.py`، `tasks_audio.py`) و «کلونِ صدا» (`views_voice_clone.py`).
- **چهرهٔ مرجع** (`same_person.py`): پیش از فیلم از هر آدمِ داستان یک عکسِ آرامِ نیم‌تنه ساخته می‌شود و همهٔ صحنه‌ها از روی همان کشیده می‌شود، تا اخم یا حالتِ دستِ صحنهٔ اول به بقیه نرود.
- **آپلودِ تکه‌تکه و قابلِ ادامه** (`views_upload.py`) و **بهداشتِ دیسک** (`media_cleanup.py`).

مدل‌ها در `models.py`، نشانی‌ها در `urls.py` (زیرِ `/api/v1/`). کارهای سنگینِ ویرایش روی گرهٔ پردازش (اپِ `compute`) رندر می‌شوند و در نبودِ گره ماندگار صف می‌شوند.

## نقشهٔ فایل‌ها

- `admin.py` — ثبتِ مدل‌های اپِ «content» در ادمینِ جنگو (/admin/): Caption، GeneratedImage، VideoScript.
- `apps.py` — پیکربندیِ اپِ Django «content»: نام، برچسب و (در صورتِ وجود) کارهای هنگامِ بالا آمدنِ اپ.
- `caption_guard.py` — دروازهٔ کیفیتِ متنِ کپشن بر پایهٔ قواعدِ خودِ فروشگاه.
- `caption_rules.py` — قواعدِ پرامپتِ کپشن که در کد هم اِعمال می‌شود.
- `editor_project.py` — رسانهٔ فضای کارِ ویدیوی «دستی»: سطلِ رسانه (چیزی که روی تایم‌لاین می‌رود) و تبدیلِ ارجاع‌ها به فایلِ واقعی.
- `hashtags.py` — هشتگ‌ها به شکلی که اینستاگرام می‌خواهد و اصلاحِ هشتگ‌های چسبیده.
- `media_cleanup.py` — بهداشتِ دیسکِ ادیتورِ ویدیو (ممیزیِ ۲۰۲۶-۱۱-۱۴): پاک‌کردنِ پس‌مانده‌های ویرایش.
- `models.py` — مدل‌های دیتابیسِ اپِ «content»: هر کلاسِ Model یک جدول است (Caption، GeneratedImage، VideoScript، VideoScene، VideoCut، VideoSegment، EditDecision، UploadedVideo، …
- `same_person.py` — همان آدم در همهٔ صحنه‌های فیلم: صحنهٔ تازه کنارِ عکسِ صحنهٔ آماده کشیده می‌شود و ماسک نیمهٔ آماده را نگه می‌دارد (گردشِ کارِ `flux_beside`). این راه برای صحنه‌هایی است که راهنمای تن دارند: حرکت‌های ورزشی و «آدمِ گوینده در تصویر». بعد از آن `same_face` سرِ همان آدم را با FLUX.2 klein (گردشِ کارِ `flux2_face`) روی عکسِ تازه می‌گذارد؛ اگر بدن عوض شود عکسِ قبلی می‌ماند. صحنه‌های بی‌راهنما با `in_new_scene` از روی عکسِ آمادهٔ همان آدم کشیده می‌شوند.
- `serializers.py` — سریالایزرهای DRF اپِ «content»: تبدیلِ مدل‌ها به JSON و اعتبارسنجیِ ورودیِ API (GeneratedImageSerializer، CaptionSerializer، VideoSceneSerializer، …
- `tasks.py` — تسک‌های Celeryِ دامنهٔ محتوا: کپشن، ویدیو، تصویر، صدا و انتشار.
- `tasks_audio.py` — صدای پس‌زمینهٔ ویدیوی اجتماعیِ تمام‌شده: موسیقی و فضای صوتیِ فروشگاه، زیرِ صدای گوینده.
- `tasks_director.py` — کارِ پس‌زمینهٔ «کارگردان»: تحلیل ⇒ برنامه ⇒ ساختِ نسخه‌ها ⇒ (شاید) پیش‌نمایش و نقدِ بصری.
- `tasks_editing.py` — تسک‌های Celeryِ موتورِ ویرایش (بخش‌های ۸ تا ۱۰ طرح).
- `tests_tone_studio.py` — آزمونِ «لحن و احساسِ صدا» در استودیوی صدا: payload کارِ گره، لحنِ پیش‌فرضِ فروشگاه، پردازشِ بعد از برگشتِ فایل (اندازه‌گیری‌شده)، کلید استفادهٔ دوبارهٔ Piper.
- `urls.py` — مسیرهای HTTP اپِ «content» (پیشوند: /api/v1/): 85 مسیر؛ هر مسیر به یک نما در views.py وصل است.
- `views.py` — نماهای HTTP/API اپِ «content» (DRF): CaptionView، VideoScriptView، ImageStudioView، VoiceGenerateView، VideoGenerateView، ProductReadinessView، VideoCutsView، …
- `views_audio.py` — «صدا»: گفتار، افکت/فضا، موسیقیِ پس‌زمینه و کتابخانهٔ صدای فروشگاه.
- `views_autoedit.py` — نقاطِ پایانیِ ویرایشِ خودکار: پرسش از مالک دربارهٔ مکث‌های مشکوک، تبدیلِ یک پروژه به اندازهٔ هر شبکه، پرداختِ نهایی برای آپلود.
- `views_caption_edit.py` — بازنویسیِ دستیِ یک کپشن.
- `views_director.py` — «کارگردان» و ابزارهای یک‌کلیکِ فضای کارِ «دستی» (موسیقی، حذفِ سکوت، بلندیِ صدا، صدای تمیز، میکس، گویندگی).
- `views_editing.py` — API ِ ادیتورِ ویدیو (بخش‌های ۸ تا ۱۰ طرح).
- `views_editor_pro.py` — فضای کارِ «دستی»، بخشِ حرفه‌ای: کاتالوگ (سبک‌ها، فونت‌ها، گذارها، قالب‌های خروجی)، تحلیلِ رسانه (شکل‌موج و ...).
- `views_editor_pro2.py` — فضای کارِ «دستی»، حرفه‌ایِ ۲: LUTِ رنگ، ردیابیِ حرکت، همگام‌سازیِ چنددوربینه، ماسکِ حذفِ پس‌زمینه، وضعیتِ رندرِ گره.
- `views_sound.py` — سمتِ فروشگاهِ صدا: گویندهٔ آن، تلفظ‌ها و صدای صحنه‌ها.
- `views_timeline.py` — API ِ فضای کارِ «دستی»: تایم‌لاین، سطلِ رسانه، پیش‌نمایشِ سبک و رندر.
- `views_upload.py` — آپلودِ تکه‌تکه و قابلِ ادامهٔ ویدیو.
- `views_voice_clone.py` — «کلونِ صدا»: گویندهٔ اختصاصیِ فروشگاه از روی خواندنِ چند جمله.

**پوشهٔ `management/commands/`**

- `autoedit_selftest.py` — آزمونِ پذیرشِ ویرایشِ خودکار روی گرهٔ GPU (services/editing/selftest_autoedit.py).
- `director_drafts.py` — نگه‌داریِ پیش‌نویس‌های «کارگردان».
- `queue_autoedit_rerun.py` — ویرایشِ خودکارِ بهتر را برای ویدیوهایی که فروشگاه به‌تازگی آپلود کرده دوباره در صف می‌گذارد (بعد از استقرار یک بار؛ تکرارش بی‌خطر است).
- `repair_caption_copy.py` — خطاهای متنِ پیش‌نویس‌های کپشنِ هوش مصنوعیِ یک فروشگاه (چغر) را یک بار و بی‌خطر درست می‌کند.
- `seed_starter_music.py` — آهنگ‌های اولیه را همین حالا به کتابخانهٔ موسیقیِ یک فروشگاه می‌افزاید (ویرایشِ خودکار هم اولین باری که موسیقی لازم شود خودش همین کار را می‌کند).
- `sweep_editing_media.py` — پس‌ماندِ ویدیوهای حذف‌شده را از پوشه‌های ویرایشگر پاک می‌کند (کارِ روزانه هم همین کار را می‌کند).

## مدل‌های دیتابیس

- `Caption` (`models.py`) — فیلدها: `store`، `product`، `platform`، `tone`، `objective`، `short_text`، `medium_text`، `long_text`، `hashtags`، `cta`، `about_image`، `about_video` …
- `GeneratedImage` (`models.py`) — فیلدها: `store`، `product`، `kind`، `concept`، `prompt_en`، `negative_en`، `style`، `instructions`، `source_image`، `image`، `workflow_version`، `source_request` …
- `VideoScript` (`models.py`) — فیلدها: `store`، `product`، `concept`، `objective`، `cta`، `total_duration`، `narration_language`، `status`، `final_video`، `voice_audio`، `sound_design`، `final_video_voiced` …
- `VideoScene` (`models.py`) — فیلدها: `script`، `index`، `duration`، `visual_prompt`، `motion_prompt`، `narration`، `transition`، `state`، `sound`، `speaker_on_camera`
- `VideoCut` (`models.py`) — فیلدها: `script`، `format`، `video`، `trimmed`، `has_audio`
- `VideoSegment` (`models.py`) — فیلدها: `script`، `index`، `status`، `anchor_source`، `video`، `last_frame`، `retry_count`، `error`، `metadata`، `scene_state`
- `EditDecision` (`models.py`) — فیلدها: `store`، `video`، `tool`، `params`، `accepted`، `source`
- `UploadedVideo` (`models.py`) — فیلدها: `store`، `product`، `title`، `video`، `edited`، `state`، `duration`، `has_audio`، `facts`، `edit_outcome`، `transcript`، `subtitles_enabled` …
- `VideoProject` (`models.py`) — فیلدها: `store`، `title`، `data`، `state`، `output`، `render_info`، `error`
- `DirectorDraft` (`models.py`) — فیلدها: `store`، `run`، `job_id`، `key`، `title`، `score`، `length`، `data`، `expires_at`، `project`، `promoted_at`

تغییرِ فیلد یا مدلِ تازه ⇒ در پوشهٔ `backend/`: `../venv/bin/python manage.py makemigrations content` و سپس `migrate` (روی سرورِ زنده فقط از راهِ پروتکلِ استقرار؛ پیش از migrate از دیتابیس با sqlite3 backup نسخه بگیرید).

## مسیرهای API

- لحنِ صدا: `GET /api/v1/audio/tones/` ⇒ `ToneOptionsView` و `POST /api/v1/stores/<int:store_id>/voice/tone-suggest/` ⇒ `ToneSuggestView` در `views_sound.py`؛ `GET/PATCH …/voice/` و `POST …/voice/preview/` فیلدهای `tone`، `tone_intensity`، `tone_rate`، `tone_pitch` را هم می‌گیرند؛ `POST …/audio/assets/` با `tone` گفتارِ همان لحن را می‌سازد.
- `/api/v1/products/<int:pk>/captions/` ⇒ `CaptionView` (GET، POST) در `views.py`
- `/api/v1/products/<int:pk>/captions/<int:caption_id>/` ⇒ `CaptionDetailView` (PATCH) در `views_caption_edit.py`
- `/api/v1/products/<int:pk>/image-studio/` ⇒ `ImageStudioView` (GET، POST) در `views.py`
- `/api/v1/products/<int:pk>/video-script/` ⇒ `VideoScriptView` (GET، POST) در `views.py`
- `/api/v1/products/<int:pk>/readiness/` ⇒ `ProductReadinessView` (GET) در `views.py`
- `/api/v1/video-scripts/<int:pk>/generate/` ⇒ `VideoGenerateView` (POST) در `views.py`
- `/api/v1/video-scripts/<int:pk>/voice/` ⇒ `VoiceGenerateView` (POST) در `views.py`
- `/api/v1/video-scripts/<int:pk>/scenes/<int:index>/sound/` ⇒ `SceneSoundView` (PATCH) در `views_sound.py`
- `/api/v1/video-scripts/<int:pk>/scenes/<int:index>/on-camera/` ⇒ `SceneSpeakerView` (PATCH) در `views_sound.py`
- `/api/v1/stores/<int:store_id>/voice/` ⇒ `StoreVoiceView` (GET، PATCH) در `views_sound.py`
- `/api/v1/stores/<int:store_id>/voice/preview/` ⇒ `VoicePreviewView` (POST) در `views_sound.py`
- `/api/v1/stores/<int:store_id>/voice/clones/` ⇒ `ClonedVoiceListView` (GET، POST) در `views_voice_clone.py`
- `/api/v1/stores/<int:store_id>/voice/clones/<int:pk>/` ⇒ `ClonedVoiceDetailView` (GET، PATCH، DELETE) در `views_voice_clone.py`
- `/api/v1/stores/<int:store_id>/voice/clones/<int:pk>/clips/` ⇒ `ClonedVoiceClipsView` (POST) در `views_voice_clone.py`
- `/api/v1/stores/<int:store_id>/voice/clones/<int:pk>/clips/<int:index>/` ⇒ `ClonedVoiceClipView` (DELETE) در `views_voice_clone.py`
- `/api/v1/stores/<int:store_id>/voice/clones/<int:pk>/clips/<int:index>/audio/` ⇒ `ClonedVoiceClipAudioView` (GET) در `views_voice_clone.py`
- `/api/v1/stores/<int:store_id>/voice/clones/<int:pk>/build/` ⇒ `ClonedVoiceBuildView` (POST) در `views_voice_clone.py`
- `/api/v1/stores/<int:store_id>/voice/clones/<int:pk>/sample/` ⇒ `ClonedVoiceSampleView` (GET) در `views_voice_clone.py`
- `/api/v1/stores/<int:store_id>/voice/clones/<int:pk>/test/` ⇒ `ClonedVoiceTestView` (POST) در `views_voice_clone.py`
- `/api/v1/stores/<int:store_id>/voice/clones/<int:pk>/test/<uuid:uid>/` ⇒ `ClonedVoiceTestStatusView` (GET) در `views_voice_clone.py`
- `/api/v1/stores/<int:store_id>/voice/clones/<int:pk>/test/<uuid:uid>/audio/` ⇒ `ClonedVoiceTestAudioView` (GET) در `views_voice_clone.py`
- `/api/v1/stores/<int:store_id>/voice/clones/<int:pk>/use/` ⇒ `ClonedVoiceUseView` (POST) در `views_voice_clone.py`
- `/api/v1/stores/<int:store_id>/audio/` ⇒ `AudioOverviewView` (GET) در `views_audio.py`
- `/api/v1/stores/<int:store_id>/audio/assets/` ⇒ `AudioAssetListView` (GET، POST) در `views_audio.py`
- `/api/v1/stores/<int:store_id>/audio/assets/upload/` ⇒ `AudioAssetUploadView` (POST) در `views_audio.py`
- `/api/v1/stores/<int:store_id>/audio/assets/<int:pk>/` ⇒ `AudioAssetDetailView` (GET، PATCH، DELETE) در `views_audio.py`
- `/api/v1/stores/<int:store_id>/audio/assets/<int:pk>/retry/` ⇒ `AudioAssetRetryView` (POST) در `views_audio.py`
- `/api/v1/stores/<int:store_id>/audio/assets/<int:pk>/file/` ⇒ `AudioAssetFileView` (GET) در `views_audio.py`
- `/api/v1/stores/<int:store_id>/video-scripts/<int:pk>/sound-mix/` ⇒ `VideoSoundMixView` (GET، POST) در `views_audio.py`
- `/api/v1/audio/sounds/` ⇒ `SoundCatalogueView` (GET) در `views_sound.py`
- `/api/v1/video-scripts/<int:pk>/cuts/` ⇒ `VideoCutsView` (GET، POST) در `views.py`
- `/api/v1/stores/<int:store_id>/editor/bin/` ⇒ `EditorBinView` (GET) در `views_timeline.py`
- `/api/v1/stores/<int:store_id>/editor/proxy/` ⇒ `EditorProxyView` (POST) در `views_timeline.py`
- `/api/v1/stores/<int:store_id>/editor/subtitles/` ⇒ `EditorSubtitlesView` (POST) در `views_timeline.py`
- `/api/v1/stores/<int:store_id>/editor/projects/` ⇒ `ProjectListView` (GET، POST) در `views_timeline.py`
- `/api/v1/stores/<int:store_id>/editor/projects/<int:pk>/` ⇒ `ProjectDetailView` (GET، PUT، DELETE) در `views_timeline.py`
- `/api/v1/stores/<int:store_id>/editor/projects/<int:pk>/render/` ⇒ `ProjectRenderView` (POST) در `views_timeline.py`
- `/api/v1/stores/<int:store_id>/editor/catalogue/` ⇒ `EditorCatalogueView` (GET) در `views_editor_pro.py`
- `/api/v1/stores/<int:store_id>/editor/analysis/` ⇒ `EditorAnalysisView` (GET) در `views_editor_pro.py`
- `/api/v1/stores/<int:store_id>/editor/projects/<int:pk>/preview/` ⇒ `ProjectPreviewView` (POST) در `views_editor_pro.py`
- `/api/v1/stores/<int:store_id>/editor/projects/<int:pk>/renders/` ⇒ `ProjectRendersView` (GET) در `views_editor_pro.py`
- `/api/v1/stores/<int:store_id>/editor/captions/status/` ⇒ `CaptionsStatusView` (GET) در `views_editor_pro.py`
- `/api/v1/stores/<int:store_id>/editor/captions/` ⇒ `CaptionsView` (POST) در `views_editor_pro.py`
- `/api/v1/stores/<int:store_id>/editor/projects/<int:pk>/collect/` ⇒ `ProjectCollectView` (POST) در `views_editor_pro.py`
- `/api/v1/stores/<int:store_id>/editor/captions/translate/` ⇒ `CaptionsTranslateView` (POST) در `views_editor_pro.py`
- `/api/v1/stores/<int:store_id>/editor/luts/` ⇒ `EditorLutsView` (GET، POST) در `views_editor_pro2.py`
- `/api/v1/stores/<int:store_id>/editor/luts/<str:key>/` ⇒ `EditorLutDetailView` (DELETE) در `views_editor_pro2.py`
- `/api/v1/stores/<int:store_id>/editor/luts/<str:key>/file/` ⇒ `EditorLutFileView` (GET) در `views_editor_pro2.py`
- `/api/v1/stores/<int:store_id>/editor/track/` ⇒ `EditorTrackView` (POST) در `views_editor_pro2.py`
- `/api/v1/stores/<int:store_id>/editor/multicam/sync/` ⇒ `EditorSyncView` (POST) در `views_editor_pro2.py`
- `/api/v1/stores/<int:store_id>/editor/matte/status/` ⇒ `MatteStatusView` (GET) در `views_editor_pro2.py`
- `/api/v1/stores/<int:store_id>/editor/mattes/` ⇒ `EditorMattesView` (GET، POST) در `views_editor_pro2.py`
- `/api/v1/stores/<int:store_id>/editor/mattes/<str:key>/` ⇒ `EditorMatteDetailView` (DELETE) در `views_editor_pro2.py`
- `/api/v1/stores/<int:store_id>/editor/render-where/` ⇒ `RenderWhereView` (GET) در `views_editor_pro2.py`
- `/api/v1/stores/<int:store_id>/editor/director/catalogue/` ⇒ `DirectorCatalogueView` (GET) در `views_director.py`
- `/api/v1/stores/<int:store_id>/editor/director/run/` ⇒ `DirectorRunView` (POST) در `views_director.py`
- `/api/v1/stores/<int:store_id>/editor/director/rerun/` ⇒ `DirectorRerunView` (POST) در `views_director.py`
- `/api/v1/stores/<int:store_id>/editor/director/apply/` ⇒ `DirectorApplyView` (POST) در `views_director.py`
- `/api/v1/stores/<int:store_id>/editor/director/drafts/` ⇒ `DirectorDraftsView` (GET) در `views_director.py`
- `/api/v1/stores/<int:store_id>/editor/director/drafts/<int:pk>/open/` ⇒ `DirectorDraftOpenView` (POST) در `views_director.py`
- … و 25 مسیرِ دیگر؛ فهرستِ کامل در فایل‌های `urls*.py`.

## تسک‌های Celery

- `apps.content.tasks.generate_captions_task` (`tasks.py`) — تولیدِ تسکِ زیرنویس‌ها. ورودی: job_id، product_id، platforms، tone = «»، objective = «»، image_id = None، …
- `apps.content.tasks.generate_video_script_task` (`tasks.py`) — تولیدِ تسکِ اسکریپتِ ویدیو. ورودی: job_id، product_id، total_duration = 30، objective = «»، language = «fa»؛
- `apps.content.tasks.generate_image_task` (`tasks.py`) — Image Studio (Phase 9): QwQ creative direction → FLUX via ComfyUI.
- `apps.content.tasks.generate_voice_task` (`tasks.py`) — Voice-over (Phase 13): per-scene TTS → timing-aware alignment → mix onto video.
- `apps.content.tasks.generate_video_task` (`tasks.py`) — Segment-by-segment Wan 2.2 generation with last-frame continuity (Phase 12).
- `apps.content.tasks.repurpose_video_task` (`tasks.py`) — Cut a finished video into every platform shape. `ایده‌ها.md` §10.
- `apps.content.tasks_audio.mix_sound_task` (`tasks_audio.py`) — تسکِ صدای میکس. ورودی: job_id، script_id، duck = True؛ خروجی: مقدارِ result \| dict با کلیدهای error.
- `apps.content.tasks_audio.retry_stale_failed_audio` (`tasks_audio.py`) — زمان‌بندی (beat): `300.0` — تلاش دوباره برایِ صدای ناموفقِ کهنه.
- `apps.content.tasks_director.director_task` (`tasks_director.py`) — تسکِ کارگردان. ورودی: job_id، payload؛ خروجی: dict با کلیدهای ok \| dict با کلیدهای error. مدل‌ها: Job، DirectorDraft؛
- `apps.content.tasks_director.director_fill_task` (`tasks_director.py`) — Run, later, the steps of the drafts that needed the processing server (captions, filler removal, voice-over).
- `apps.content.tasks_director.director_vision_task` (`tasks_director.py`) — The vision critique of the primary draft's preview, done later when a model that can look at pictures is available (it …
- `apps.content.tasks_editing.analyze_upload_task` (`tasks_editing.py`) — Measure one uploaded video, once. §8
- `apps.content.tasks_editing.edit_video_task` (`tasks_editing.py`) — Plan, render, look again. §9's loop, as a job.
- `apps.content.tasks_editing.repurpose_upload_task` (`tasks_editing.py`) — One video, every format the shop publishes to. §10
- `apps.content.tasks_editing.append_real_photo_task` (`tasks_editing.py`) — Put the shop's real photo at the end of a finished video. §26
- `apps.content.tasks_editing.build_subtitles_task` (`tasks_editing.py`) — Subtitles for a video we made ourselves. §8
- `apps.content.tasks_editing.add_music_task` (`tasks_editing.py`) — Lay the shop's own music under the narration. §7 (phase 22)
- `apps.content.tasks_editing.transcribe_upload_task` (`tasks_editing.py`) — Subtitles for video the shop filmed themselves. §8
- `apps.content.tasks_editing.make_proxy_task` (`tasks_editing.py`) — A small, browser-playable copy of a big (or browser-unfriendly) clip, for scrubbing in the «دستی» workspace.
- `apps.content.tasks_editing.render_project_task` (`tasks_editing.py`) — The «دستی» workspace's Export: timeline → one ffmpeg graph (stage one), then the program-wide tools through the …
- `apps.content.tasks_editing.preview_range_task` (`tasks_editing.py`) — «پیش‌نمایشِ دقیقِ این بازه»: the real graph for a few seconds at low resolution (waits for the render slot too).
- `apps.content.tasks_editing.collect_project_task` (`tasks_editing.py`) — «جمع‌کردنِ فایل‌های پروژه»: the project and every original it uses, in one zip under the project's export folder.
- `apps.content.tasks_editing.translate_captions_task` (`tasks_editing.py`) — Caption translation: the lines go to the shop's text model in batches (the processing server's Qwen when online, else …
- `apps.content.tasks_editing.captions_task` (`tasks_editing.py`) — Auto-captions for a stretch of a clip: speech → words (the node's `voice.asr`, else a clear message) → caption lines …
- `apps.content.tasks_editing.track_task` (`tasks_editing.py`) — Follow a point/region of a clip through source seconds s0..s1: on the processing node when it can (OpenCV there), else …
- `apps.content.tasks_editing.matte_task` (`tasks_editing.py`) — Background removal of source seconds s0..s1 of a clip: the node cuts a mask per frame (BiRefNet through the photo kit), …
- `apps.content.tasks_editing.sync_task` (`tasks_editing.py`) — Offsets (seconds) of several recordings of the same event relative to the first, from their sound (multicam).
- `apps.content.tasks_editing.sweep_editing_media` (`tasks_editing.py`) — Daily safety net for the editor's disk use: the work folder of a video that no longer exists (older than 3 days) and an …

زمان‌بندی‌ها در `backend/config/settings.py` ⇒ `CELERY_BEAT_SCHEDULE` اند.

## فرمان‌های مدیریتی

- `python manage.py autoedit_selftest` — آزمونِ پذیرشِ ویرایشِ خودکار روی گرهٔ GPU (services/editing/selftest_autoedit.py).
- `python manage.py director_drafts` — «کارگردان» drafts housekeeping.
- `python manage.py queue_autoedit_rerun` — ویرایشِ خودکارِ بهتر را برای ویدیوهایی که فروشگاه به‌تازگی آپلود کرده دوباره در صف می‌گذارد (بعد از استقرار یک بار؛ تکرارش بی‌خطر است).
- `python manage.py repair_caption_copy` — Repairs the visible copy errors of the AI caption drafts of one shop (the owner's flagship «چغر»), once and safely.
- `python manage.py seed_starter_music` — آهنگ‌های اولیه را همین حالا به کتابخانهٔ موسیقیِ یک فروشگاه می‌افزاید (ویرایشِ خودکار هم اولین باری که موسیقی لازم شود خودش همین کار را می‌کند).
- `python manage.py sweep_editing_media` — پس‌ماندِ ویدیوهای حذف‌شده را از پوشه‌های ویرایشگر پاک می‌کند (کارِ روزانه هم همین کار را می‌کند).

## آزمون‌ها

31 فایلِ آزمون با حدودِ 507 آزمون. اجرا (روی سرور، سنگین است ⇒ زیرِ قفل): 

```
cd /var/www/NM/upmarket/backend
flock -w 3600 /root/nm-heavy.lock ../venv/bin/python -X utf8 manage.py test apps.content --noinput
```

## اگر خواستید X را عوض کنید ⇐ این فایل‌ها

- قاعدهٔ کپشن ⇒ `caption_rules.py` (پرامپت و قاعده) و `caption_guard.py` (دروازهٔ پس از تولید).
- ابزارِ یک‌کلیکِ تازه در فضای کارِ «دستی» ⇒ `views_director.py` (ابزارها) یا `views_editor_pro*.py` (کاتالوگ).
- لحنِ صدا (فهرست، نگاشتِ موتورها، پردازش) ⇒ `services/audio/tone.py` و `tone_dsp.py`؛ تنظیمِ فروشگاه و پیش‌نمایش ⇒ `views_sound.py`؛ گفتارِ استودیو ⇒ `services/audio/studio.py`.
- نشانیِ تازه ⇒ `urls.py` + نمایِ مربوط؛ تسکِ تازه ⇒ `tasks*.py`.
- پاک‌سازیِ فایل‌های ویرایش ⇒ `media_cleanup.py` و فرمانِ `sweep_editing_media`.

## نکته‌های ایمنی

- هر فایلِ پایتون با یک docstring/کامنتِ سرفایل شروع می‌شود و هر کلاس/تابع توضیحِ خودش را دارد؛ پیش از تغییر همان‌ها را بخوانید و پس از تغییرِ رفتار، توضیح را هم درست کنید.
- بیشترِ فایل‌ها (نه همه) در سرِ خود یک «نقشهٔ فایل» دارند (اجزا و وابستگی‌ها؛ و «توسط» وقتی فایلِ دیگری آن را import می‌کند)؛ فایل‌هایی که اجزا/وابستگیِ خاصی ندارند (کوچک، مایگریشن، آزمونِ ساده) نقشه ندارند. با تغییرِ ساختار نقشه را به‌روز کنید.
- ابزارِ اثباتِ «فقط کامنت عوض شده»: `tools/check_comments_only.py`.
