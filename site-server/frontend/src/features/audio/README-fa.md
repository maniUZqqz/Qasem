# صدا — `frontend/src/features/audio`

بخشِ «صدا»: گفتار (TTS)، کلونِ صدا، افکت، موسیقی و کتابخانه؛ مدل‌های سنگین فقط روی نودِ پردازش اجرا می‌شوند. زیرپوشهٔ `pronunciation/` لایهٔ تلفظِ فارسی است.

## فایل‌ها

| فایل | کار |
|---|---|
| `AssetCard.tsx` | کارتِ یک صدای تولیدشده (گفتار/افکت/موسیقی) و هوکِ `useLiveAsset` که تا نهایی‌شدنِ کارِ نود هر ۳ ثانیه وضعیت را تازه می‌کند. |
| `AudioLayout.tsx` | قابِ بخشِ «صدا» (گفتار، کلونِ صدا، افکت، موسیقی، کتابخانه) و Context ِ `useAudio`؛ مدل‌های سنگین فقط روی نودِ GPU. |
| `AudioPages.tsx` | صفحه‌های زیرِ «صدا»: گفتار، افکت، موسیقی و کتابخانه (روی `Studios.tsx`). |
| `NodeAudioCard.tsx` | کارتِ «مدل‌های صدا» برای هر نودِ پردازش: روشن/خاموش، تست، نصب/دانلودِ مدل‌ها بی‌خط‌فرمان. |
| `Studios.tsx` | استودیوهای گفتار (SpeechStudio)، افکت (SfxStudio) و موسیقی (MusicStudio) با ساختنِ صدا روی نود. |
| `VideoSoundPanel.tsx` | انتخابِ گوینده/روایتِ ویدیوهای فروشگاه (صدای MOSS، صدای کلون‌شدهٔ فروشگاه، …) داخلِ سازندهٔ ویدیو. |
| `api.ts` | کلاینتِ API ِ صدا: موتورها، صداها، افکت‌ها، سبک‌های موسیقی و دارایی‌ها (بک‌اند services/audio). |
| `parts.tsx` | اجزای مشترکِ صدا: وضعیتِ موتور (`EngineStatus`)، انتخابِ صدا (`VoicePicker`) و `randomSeed`. |
| `useAuthAudio.ts` | هوکی که فایلِ صوتیِ محافظت‌شده را با توکن می‌خواند و blob URL می‌دهد (چون `<audio>` هدر نمی‌فرستد). |

## زیرپوشه‌ها

- `pronunciation/` — لایهٔ تلفظ (جزئیات: `pronunciation/README-fa.md`)

## API های بک‌اند که این پوشه صدا می‌زند (نمونه)

- `GET /stores/{}/`
- `POST {}test/`
- `POST /compute/nodes/{}/models/download/`
- `PATCH /stores/{}/voice/`
- `GET {}assets/?{}`
- `POST {}assets/`
- `GET {}assets/{}/`
- `PATCH {}assets/{}/`
- `POST {}assets/{}/retry/`
- `DELETE {}assets/{}/`

> نکته: این فایل با توضیحِ هر فایل در `docs/FILES-fa.md` و معماریِ کلی در `docs/ARCHITECTURE-fa.md` هماهنگ است. همهٔ تغییرِ این دستهٔ مستندسازی «فقط کامنت» بوده و با `tools/check_comments_only.py` اثبات شده است.
